// Native ISE timing jobs. No remote shell, Docker operations or arbitrary TRACE flags.
package main

import (
 "context"
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "errors"
 "fmt"
 "io"
 "os"
 "os/exec"
 "path/filepath"
 "regexp"
 "strconv"
 "strings"
 "syscall"
 "time"

 "github.com/modelcontextprotocol/go-sdk/mcp"
)

const (
 referenceProfile = "ise14-reference-timing"
 diagnosticProfile = "ise14-diagnostic-timing"
 implementationProfile = "ise14-implementation"
 litexImplementationProfile = "ise14-implementation-litex"
 litexT2Profile = "ise14-implementation-litex-t2"
 litexT3Profile = "ise14-implementation-litex-t3"
 litexT4Profile = "ise14-implementation-litex-t4"
 timingProgram = "/usr/local/lib/panolab-ise/reference_timing.py"
 timingEvidenceName = "timing-evidence.json"
 timingEvidenceLimit = 22000
 timingReportLimit = 1 << 20 // Original and reference acceptance reports.
 timingDiagnosticReportLimit = 8 << 20
 timingArtifactLimit = 128 << 20
)
var timingID = regexp.MustCompile("^[0-9]{10,25}$")
var timingDigest = regexp.MustCompile("^[0-9a-f]{64}$")
var timingFlags = regexp.MustCompile("^[01]{3}$")
var timingOriginalNames = []string{"design.ncd", "design.pcf", "design.twr", "design.bit"}

type timingRequest struct {
 original string
 flags string
 hashes map[string]string
 query string
}
func isImplementationProfile(profile string) bool {
 return profile == implementationProfile || isLiteXImplementationProfile(profile)
}

func isLiteXImplementationProfile(profile string) bool {
 switch profile {
 case litexImplementationProfile, litexT2Profile, litexT3Profile, litexT4Profile:
  return true
 }
 return false
}

func isTimingProfile(profile string) bool {
 return profile == referenceProfile || profile == diagnosticProfile
}
func parseTimingProject(project string) (timingRequest, error) {
 parts := strings.SplitN(project, ":", 7)
 if (len(parts) != 6 && len(parts) != 7) || !timingID.MatchString(parts[0]) ||
    !timingFlags.MatchString(parts[1]) ||
    (parts[1][2] == '1' && parts[1][1] != '1') {
  return timingRequest{}, errors.New("invalid timing project selector")
 }
 r := timingRequest{original: parts[0], flags: parts[1], hashes: map[string]string{}}
 for i,name := range timingOriginalNames {
  if !timingDigest.MatchString(parts[i+2]) { return timingRequest{}, errors.New("invalid timing digest") }
  r.hashes[name] = parts[i+2]
 }
 if len(parts)==7 {
  if err:=validateTimingQuery(parts[6]);err!=nil{return timingRequest{},err}
  r.query=parts[6]
 }
 return r,nil
}

// Runtime filters use a bounded data grammar. No free-form regex, path,
// shell, constraint file or vendor options can be supplied by the caller.
var queryName = regexp.MustCompile("^[A-Za-z_$][A-Za-z0-9_$<>\\[\\].()-]*$")
var querySegment = regexp.MustCompile("^[A-Za-z0-9_$<>\\[\\].()-]+$")
func validQueryName(name string)bool{
 if len(name)>256||queryPrivate.MatchString(name)||strings.Contains(name,"..")||strings.Contains(name,"$("){return false}
 segments:=strings.Split(name,"/")
 if len(segments)>16||len(segments[0])>128||!queryName.MatchString(segments[0]){return false}
 for _,s:=range segments[1:]{if len(s)>128||!querySegment.MatchString(s){return false}}
 return true
}
var queryPrivate = regexp.MustCompile("(?i)(^|/)(private|secrets?|credentials?|licenses?|tokens?|passwords?|home|etc|run|tmp|opt)(/|$)|secret|credential|password|bearer|token|license")
var queryNumber = regexp.MustCompile("^-?(0|[1-9][0-9]{0,9})$")
func validateTimingQuery(q string)error{
 bad:=errors.New("invalid runtime timing query")
 if len(q)>1200||!strings.HasPrefix(q,"q1;"){return bad}
 parts:=strings.Split(q[3:],";")
 if len(parts)>9{return bad}
 seen:=map[string]bool{}
 for _,part:=range parts{
  pair:=strings.Split(part,"=")
  if len(pair)!=2||seen[pair[0]]{return bad}
  k,v:=pair[0],pair[1]
  seen[k]=true
  switch k{
  case "clock","source","destination":
   if v=="*"{continue}
   name:=strings.TrimSuffix(v,"*")
   if !validQueryName(name){return bad}
  case "kind":
   switch v{case "all","period","offset_in","offset_out","from_to","other":default:return bad}
  case "depth","constraint","slack_max_ps","offset","limit":
   if !queryNumber.MatchString(v){return bad}
   n,err:=strconv.ParseInt(v,10,64)
   if err!=nil{return bad}
   var lo,hi int64
   switch k{
   case "depth":lo,hi=1,64
   case "constraint","offset":lo,hi=0,4096
   case "slack_max_ps":lo,hi=-1000000000,1000000000
   case "limit":lo,hi=1,12
   }
   if n<lo||n>hi{return bad}
  default:return bad
  }
 }
 return nil
}
func realTimingDir(path string) error {
 info,err:=os.Lstat(path)
 if err!=nil || !info.IsDir() { return errors.New("invalid timing directory") }
 resolved,err:=filepath.EvalSymlinks(path)
 if err!=nil || resolved!=path { return errors.New("invalid timing directory identity") }
 return nil
}
// O_NOFOLLOW and O_NONBLOCK avoid symlink and special-file traversal.
// The job store is private to the worker, not the staged-project mount.
func timingFile(path string, limit int64, capture bool) (string, []byte, error) {
 f,err:=os.OpenFile(path,os.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_NONBLOCK,0)
 if err!=nil {return "",nil,errors.New("timing artifact unavailable")}
 defer f.Close()
 before,err:=f.Stat()
 if err!=nil || !before.Mode().IsRegular() || before.Size()<=0 || before.Size()>limit {
  return "",nil,errors.New("invalid timing artifact")
 }
 st,ok:=before.Sys().(*syscall.Stat_t)
 if !ok || st.Nlink!=1 {return "",nil,errors.New("invalid timing artifact link")}
 hash:=sha256.New()
 var data []byte
 var n int64
 if capture {
  data,err=io.ReadAll(io.LimitReader(f,limit+1))
  n=int64(len(data))
  if err==nil {_,err=hash.Write(data)}
 } else {
  n,err=io.Copy(hash,io.LimitReader(f,limit+1))
 }
 after,e1:=f.Stat()
 named,e2:=os.Lstat(path)
 if err!=nil || e1!=nil || e2!=nil || n!=before.Size() ||
    !os.SameFile(before,after) || !os.SameFile(before,named) ||
    after.Size()!=n || named.Size()!=n ||
    !after.ModTime().Equal(before.ModTime()) || !named.ModTime().Equal(before.ModTime()) {
  return "",nil,errors.New("timing artifact changed")
 }
 return hex.EncodeToString(hash.Sum(nil)),data,nil
}
func routedIdentity(j job) (map[string]string,error) {
 if !timingID.MatchString(j.id) || !isImplementationProfile(j.profile) ||
    j.state!="succeeded" || j.exit!=0 {
  return nil,errors.New("successful implementation job required")
 }
 dir:=filepath.Join(root,j.id)
 if err:=realTimingDir(root);err!=nil{return nil,err}
 if err:=realTimingDir(dir);err!=nil{return nil,err}
 out:=map[string]string{}
 for _,name:=range timingOriginalNames {
  limit:=int64(timingArtifactLimit)
  if name=="design.twr" {limit=timingReportLimit}
  digest,_,err:=timingFile(filepath.Join(dir,name),limit,false)
  if err!=nil{return nil,err}
  out[name]=digest
 }
 return out,nil
}
func equalTimingHashes(a,b map[string]string) bool {
 if len(a)!=len(b){return false}
 for k,v:=range a{if b[k]!=v{return false}}
 return true
}
func timingOriginal(r timingRequest) (job,error) {
 j,err:=lookup(r.original)
 if err!=nil{return job{},err}
 actual,err:=routedIdentity(j)
 if err!=nil{return job{},err}
 if !equalTimingHashes(actual,r.hashes){return job{},errors.New("original timing digest mismatch")}
 return j,nil
}
// Fixed exit codes are the durable failure protocol; no raw child output is retained
// in the remote result. Old failed jobs remain readable as unclassified failures.
func timingFailureCode(exit int, state string) string {
 if state=="cancelled" {
  if exit==26{return "EXECUTION_TIMEOUT"}
  if exit==27{return "EXECUTION_CANCELLED"}
  return "UNCLASSIFIED_TIMING_FAILURE"
 }
 if state=="interrupted"{return "UNCLASSIFIED_TIMING_FAILURE"}
 if state!="failed"{return ""}
 switch exit {
 case 20:return "TRACE_FILE_LIMIT_EXCEEDED"
 case 21:return "REPORT_LIMIT_EXCEEDED"
 case 22:return "TRACE_EXECUTION_FAILED"
 case 23:return "REPORT_PARSE_FAILED"
 case 24:return "ARTIFACT_IDENTITY_MISMATCH"
 case 25:return "EVIDENCE_LIMIT_EXCEEDED"
 case 29:return "EVIDENCE_VALIDATION_FAILED"
 default:return "UNCLASSIFIED_TIMING_FAILURE"
 }
}

func timingProcessExit(ctx context.Context, err error) int {
 if errors.Is(ctx.Err(),context.DeadlineExceeded){return 26}
 if errors.Is(ctx.Err(),context.Canceled){return 27}
 if err==nil{return 0}
 var exitErr *exec.ExitError
 if errors.As(err,&exitErr){
  code:=exitErr.ExitCode()
  if code>=20&&code<=25{return code}
 }
 return 28
}

func runTimingJob(ctx context.Context, dir string, j *job, r timingRequest) error {
 mode:="reference"
 if j.profile==diagnosticProfile {mode="diagnostic"}
 args:=[]string{"-c", ". /opt/Xilinx/14.7/ISE_DS/settings64.sh && exec \"$@\"", "panolab-timing",
  "/usr/bin/python", "-B", timingProgram,mode,r.original,j.id,r.flags}
 for _,n:=range timingOriginalNames{args=append(args,r.hashes[n])}
 if r.query!=""{args=append(args,r.query)}
 cmd:=exec.CommandContext(ctx,"/bin/bash",args...)
 cmd.Dir=dir
 cmd.SysProcAttr=&syscall.SysProcAttr{Setpgid:true}
 cmd.Cancel=func() error {
  if cmd.Process==nil{return os.ErrProcessDone}
  err:=syscall.Kill(-cmd.Process.Pid,syscall.SIGKILL)
  if errors.Is(err,syscall.ESRCH){return os.ErrProcessDone}
  return err
 }
 // Child stdout/stderr cannot reach the agent; fixed evidence is written
 // separately by the installed analysis implementation.
 cmd.Stdout=io.Discard
 cmd.Stderr=io.Discard
 if err:=cmd.Run();err!=nil{return err}
 return nil
}
func startTiming(ctx context.Context, in StartInput) (*mcp.CallToolResult,StartOutput,error) {
 r,err:=parseTimingProject(in.Project)
 if err!=nil{return nil,StartOutput{},err}
 if r.query!=""&&in.Profile!=diagnosticProfile{return nil,StartOutput{},errors.New("runtime query requires diagnostic profile")}
 if _,err=timingOriginal(r);err!=nil{return nil,StartOutput{},err}
 for _,p:=range []string{timingProgram,"/usr/bin/python","/opt/Xilinx/14.7/ISE_DS/settings64.sh"}{
  if info,e:=os.Stat(p);e!=nil||!info.Mode().IsRegular(){return nil,StartOutput{},errors.New("native timing runtime unavailable")}
 }
 jobs.Lock()
 if !observeLicenseLocked(){jobs.Unlock();return nil,StartOutput{},errors.New("license unavailable")}
 for _,j:=range jobs.items{
  if j.state=="running"{jobs.Unlock();return nil,StartOutput{},errors.New("worker busy")}
 }
 id:=fmt.Sprintf("%d",time.Now().UnixNano())
 dir:=filepath.Join(root,id)
 if err=os.Mkdir(dir,0700);err!=nil{jobs.Unlock();return nil,StartOutput{},err}
 jobctx,cancelFn:=context.WithTimeout(context.Background(),2*time.Minute)
 j:=&job{id:id,state:"running",exit:-1,project:in.Project,profile:in.Profile,cancel:cancelFn}
 if err=persistJob(j);err!=nil{cancelFn();jobs.Unlock();return nil,StartOutput{},err}
 jobs.items[id]=j
 jobs.Unlock()
 go func(){
  defer cancelFn()
  rc:=timingProcessExit(jobctx,runTimingJob(jobctx,dir,j,r))
  if rc==0 {
   if _,err:=readTimingEvidence(*j);err!=nil{rc=29}
  }
  // Timing diagnostics never establish a new licensed implementation proof.
  finishJob(jobctx,j,rc,false,0)
 }()
 return nil,StartOutput{ID:id,State:"running"},nil
}
func readTimingEvidence(j job) (map[string]any,error) {
 if !timingID.MatchString(j.id)||!isTimingProfile(j.profile){return nil,errors.New("invalid timing job")}
 r,err:=parseTimingProject(j.project)
 if err!=nil{return nil,err}
 if r.query!=""&&j.profile!=diagnosticProfile{return nil,errors.New("invalid timing query profile")}
 if _,err=timingOriginal(r);err!=nil{return nil,err}
 dir:=filepath.Join(root,j.id)
 if err=realTimingDir(dir);err!=nil{return nil,err}
 _,data,err:=timingFile(filepath.Join(dir,timingEvidenceName),timingEvidenceLimit,true)
 if err!=nil{return nil,err}
 var evidence map[string]any
 if json.Unmarshal(data,&evidence)!=nil || evidence==nil ||
    evidence["job_id"]!=j.id || evidence["original_job_id"]!=r.original ||
    evidence["flags"]!=r.flags {
  return nil,errors.New("invalid timing evidence identity")
 }
 if (r.query!=""&&evidence["query"]!=r.query)||(r.query==""&&evidence["query"]!=nil){return nil,errors.New("timing query evidence mismatch")}
 original,ok:=evidence["original_sha256"].(map[string]any)
 if !ok||len(original)!=len(r.hashes){return nil,errors.New("invalid timing evidence digests")}
 for name,expected:=range r.hashes{
  if original[name]!=expected{return nil,errors.New("invalid timing evidence digest")}
 }
 checker,ok:=evidence["checker_sha256"].(string)
 if !ok||!timingDigest.MatchString(checker){return nil,errors.New("invalid checker identity")}
 switch j.profile {
 case referenceProfile:
  if evidence["schema"]!="panolab-g2-reference-timing-v1" ||
     (evidence["status"]!="REFERENCE_CHECK_PASS" && evidence["status"]!="REVIEW_REQUIRED"){
   return nil,errors.New("invalid reference verdict")
  }
  if evidence["status"]=="REFERENCE_CHECK_PASS"{
   alt,ok:=evidence["alternate_sha256"].(map[string]any)
   if !ok||len(alt)!=3{return nil,errors.New("missing alternate report hashes")}
   for _,name:=range []string{"mii.twr","design-duty.twr","mii-duty.twr"}{
    actual,_,err:=timingFile(filepath.Join(dir,"analysis",name),timingReportLimit,false)
    if err!=nil||alt[name]!=actual{return nil,errors.New("alternate report digest mismatch")}
   }
  }
 case diagnosticProfile:
  if evidence["schema"]!="panolab-ise-diagnostic-timing-v1"||evidence["status"]!="DIAGNOSTIC_ONLY"{
   return nil,errors.New("invalid diagnostic verdict")
  }
  actual,_,err:=timingFile(filepath.Join(dir,"analysis","design.twr"),timingDiagnosticReportLimit,false)
  if err!=nil||evidence["report_sha256"]!=actual{return nil,errors.New("diagnostic report digest mismatch")}
 }
 return evidence,nil
}
