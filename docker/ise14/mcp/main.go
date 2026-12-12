// PanoLab ISE 14.7 MCP build worker: generic, project-driven compilation.
// Test designs, smoke procedures, and test pass/fail decisions belong to the MCP client.
package main

import (
 "context"
 "bytes"
 "compress/gzip"
 "sort"
 "reflect"
 "strconv"
 "syscall"
 "crypto/sha256"
 "crypto/subtle"
 "encoding/base64"
 "encoding/hex"
 "encoding/json"
 "errors"
 "fmt"
 "io"
 "log"
 "net/http"
 "os"
 "os/exec"
 "path/filepath"
 "regexp"
 "strings"
 "sync"
 "time"

 "github.com/modelcontextprotocol/go-sdk/mcp"
)

type Empty struct{}
type Info struct {
 Name string `json:"name"`
 InterfaceVersion string `json:"interface_version"`
 InstanceID string `json:"instance_id"`
 Vendor string `json:"vendor"`
 ToolchainVersion string `json:"toolchain_version"`
 Profiles []string `json:"profiles"`
 TimingQueryVersion string `json:"timing_query_version,omitempty"`
 BridgeArtifactVersion string `json:"bridge_artifact_version,omitempty"`
 BridgeDiagnosticVersion string `json:"bridge_diagnostic_version,omitempty"`
 ISE bool `json:"ise_available"`
 License bool `json:"license_available"`
 LicenseValidated bool `json:"license_validated"`
 LicenseValidationStatus string `json:"license_validation_status"`
 LicenseValidationJob string `json:"license_validation_job_id,omitempty"`
 Programming bool `json:"programming_supported"`
 EngineeringBusy *bool `json:"engineering_busy,omitempty"`
 WorkerDiagnostics map[string]bool `json:"worker_diagnostics,omitempty"`
}
type StartInput struct { Profile string `json:"profile"`; Project string `json:"project"` }
type StartOutput struct { ID string `json:"job_id"`; State string `json:"state"` }
type JobInput struct { ID string `json:"job_id"`; Artifact string `json:"artifact,omitempty"`; Offset int64 `json:"offset,omitempty"` }
type Status struct { ID string `json:"job_id"`; State string `json:"state"`; ExitCode int `json:"exit_code"` }
type Artifact struct { Name string `json:"name"`; SHA256 string `json:"sha256"`; Bytes int64 `json:"bytes"`; MediaType string `json:"media_type"` }
type BuildResult struct { ID string `json:"job_id"`; State string `json:"state"`; ExitCode int `json:"exit_code"`; Project string `json:"project"`; Profile string `json:"profile"`; Logs string `json:"log_tail"`; LogsTruncated bool `json:"logs_truncated"`; Artifacts []Artifact `json:"artifacts"`; ChunkBase64 string `json:"chunk_base64,omitempty"`; ChunkOffset int64 `json:"chunk_offset,omitempty"`; NextOffset int64 `json:"next_offset,omitempty"`; ChunkEOF bool `json:"chunk_eof,omitempty"`; RoutedSHA256 map[string]string `json:"routed_sha256,omitempty"`; TimingEvidence map[string]any `json:"timing_evidence,omitempty"`; TimingFailure string `json:"timing_failure,omitempty"`; BridgeSourceSHA256 string `json:"bridge_source_sha256,omitempty"`; BridgeDiagnostics *bridgeDiagnosticEvidence `json:"bridge_diagnostics,omitempty"` }
type projectSpec struct { Top string `json:"top"`; Part string `json:"part"`; Verilog []string `json:"verilog"`; UCF string `json:"ucf"`; MemoryInit []string `json:"memory_init,omitempty"` }
type job struct { id, state, project, profile string; exit int; cancel context.CancelFunc }
type jobRecord struct { ID string `json:"job_id"`; State string `json:"state"`; Exit int `json:"exit_code"`; Project string `json:"project"`; Profile string `json:"profile"` }
var jobs = struct {sync.Mutex; items map[string]*job; license licenseIdentity; licenseGeneration uint64; licenseJob string}{items:map[string]*job{}}
var root="/results/jobs"
var projectsRoot="/projects"
var safeName=regexp.MustCompile(`^[A-Za-z][A-Za-z0-9_-]{0,63}$`)
var safeFile=regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$`)
var allowedParts=map[string]bool{"xc6slx150-fgg484-2":true}

var artifactNames=map[string]bool{"xst.log":true,"ngdbuild.log":true,"map.log":true,"par.log":true,"trce.log":true,"bitgen.log":true,"design.bit":true,"design.twr":true}
func persistJob(j *job)error{
 rec:=jobRecord{ID:j.id,State:j.state,Exit:j.exit,Project:j.project,Profile:j.profile}
 b,err:=json.Marshal(rec);if err!=nil{return err}
 dir:=filepath.Join(root,j.id)
 if err=os.MkdirAll(dir,0700);err!=nil{return err}
 tmp:=filepath.Join(dir,"job.json.tmp")
 if err=os.WriteFile(tmp,b,0600);err!=nil{return err}
 return os.Rename(tmp,filepath.Join(dir,"job.json"))
}
const maxProjectFile = 8*1024*1024
const maxProjectTotal = 16*1024*1024
const maxMemoryInit = 64
func readProjectFile(base,name string)([]byte,error){
 if !safeFile.MatchString(name){return nil,errors.New("invalid project filename")}
 // Linux worker: no symlinks, FIFOs, devices or hard links.
 fd,err:=syscall.Open(filepath.Join(base,name),syscall.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_NONBLOCK|syscall.O_CLOEXEC,0)
 if err!=nil{return nil,err}
 file:=os.NewFile(uintptr(fd),name)
 defer file.Close()
 info,err:=file.Stat();if err!=nil{return nil,err}
 st,ok:=info.Sys().(*syscall.Stat_t)
 if !ok||!info.Mode().IsRegular()||st.Nlink!=1||info.Size()>maxProjectFile{return nil,errors.New("invalid project file")}
 data,err:=io.ReadAll(io.LimitReader(file,maxProjectFile+1))
 if err!=nil{return nil,err}
 if len(data)>maxProjectFile||int64(len(data))!=info.Size(){return nil,errors.New("project file size changed")}
 return data,nil
}

// Strict top-level schema; preserve the existing four-key manifests.
// Reject duplicate or unknown keys rather than accepting JSON ambiguity.
func decodeProject(raw []byte)(projectSpec,error){
 var p projectSpec
 if len(raw)>8192{return p,errors.New("manifest too large")}
 d:=json.NewDecoder(bytes.NewReader(raw))
 token,err:=d.Token()
 if err!=nil||token!=json.Delim('{'){return p,errors.New("invalid project manifest")}
 seen:=map[string]bool{}
 for d.More(){
  key,err:=d.Token();if err!=nil{return p,err}
  name,ok:=key.(string);if !ok||seen[name]{return p,errors.New("duplicate manifest key")}
  seen[name]=true
  var field json.RawMessage
  if err=d.Decode(&field);err!=nil{return p,err}
  if bytes.Equal(bytes.TrimSpace(field),[]byte("null")){return p,errors.New("null manifest field")}
  switch name {
  case "top":err=json.Unmarshal(field,&p.Top)
  case "part":err=json.Unmarshal(field,&p.Part)
  case "verilog":err=json.Unmarshal(field,&p.Verilog)
  case "ucf":err=json.Unmarshal(field,&p.UCF)
  case "memory_init":err=json.Unmarshal(field,&p.MemoryInit)
  default:return p,errors.New("unknown manifest key")
  }
  if err!=nil{return p,err}
 }
 if token,err=d.Token();err!=nil||token!=json.Delim('}'){return p,errors.New("invalid project manifest end")}
 if _,err=d.Token();err!=io.EOF{return p,errors.New("trailing manifest data")}
 for _,key:=range []string{"top","part","verilog","ucf"}{if !seen[key]{return p,errors.New("missing manifest key")}}
 return p,nil
}

var verilogToken=regexp.MustCompile("(?s)//[^\\r\\n]*|/\\*.*?\\*/|\"(?:\\\\.|[^\"\\\\])*\"|\\$[A-Za-z_][A-Za-z0-9_$]*")
var memoryReference=regexp.MustCompile("^[ \\t\\r\\n\\f\\v]*\\([ \\t\\r\\n\\f\\v]*\"([A-Za-z0-9][A-Za-z0-9_.-]{0,127}\\.init)\"[ \\t\\r\\n\\f\\v]*,")
var memoryData=regexp.MustCompile("^[0-9A-Fa-f \\t\\r\\n]*$")

// Scope is the literal-basename generated HDL profile; this is not a
// general Verilog parser or a new permission for arbitrary source access.
func validateInputs(base string,p projectSpec)(map[string][]byte,error){
 if !safeName.MatchString(p.Top)||!allowedParts[p.Part]||len(p.Verilog)==0||len(p.Verilog)>64||len(p.MemoryInit)>maxMemoryInit{
  return nil,errors.New("invalid top, part or source count")
 }
 names:=[]string{}
 seen:=map[string]bool{"build.json":true}
 add:=func(name,suffix string)error{
  if !safeFile.MatchString(name)||!strings.HasSuffix(name,suffix)||seen[name]{return errors.New("invalid or duplicate project filename")}
  seen[name]=true;names=append(names,name);return nil
 }
 for _,name:=range p.Verilog{if err:=add(name,".v");err!=nil{return nil,err}}
 if p.UCF!=""{if err:=add(p.UCF,".ucf");err!=nil{return nil,err}}
 declared:=map[string]bool{}
 for _,name:=range p.MemoryInit{if err:=add(name,".init");err!=nil{return nil,err};declared[name]=true}
 inputs:=map[string][]byte{}
 // Include manifest in the existing aggregate budget, when present.
 total:=0
 if data,err:=readProjectFile(base,"build.json");err==nil{total=len(data)}else if !os.IsNotExist(err){return nil,err}
 for _,name:=range names{
  data,err:=readProjectFile(base,name);if err!=nil{return nil,err}
  total+=len(data);if total>maxProjectTotal{return nil,errors.New("project exceeds aggregate limit")}
  inputs[name]=data
 }
 refs:=map[string]bool{}
 for _,name:=range p.Verilog{
  data:=inputs[name]
  for _,token:=range verilogToken.FindAllIndex(data,-1){
   word:=string(data[token[0]:token[1]])
   if word!="$readmemh"&&word!="$readmemb"{continue}
   match:=memoryReference.FindSubmatch(data[token[1]:])
   if len(match)!=2||!safeFile.Match(match[1]){return nil,errors.New("unsupported memory reference")}
   ref:=string(match[1])
   if !declared[ref]{return nil,errors.New("undeclared memory initialization file")}
   refs[ref]=true
  }
 }
 if len(refs)!=len(declared){return nil,errors.New("unused memory initialization file")}
 for name:=range declared{if !memoryData.Match(inputs[name]){return nil,errors.New("invalid memory initialization data")}}
 return inputs,nil
}

// License identity and proof are private and process-local. All observations
// and proof updates are serialized with the job state.
type licenseIdentity struct {
 info os.FileInfo
 digest [sha256.Size]byte
}

func readLicenseIdentity(path string) licenseIdentity {
 const maxBytes = 1024 * 1024
 before, err := os.Lstat(path)
 if err != nil || !before.Mode().IsRegular() || before.Size() > maxBytes {
  return licenseIdentity{}
 }
 f, err := os.Open(path)
 if err != nil {
  return licenseIdentity{}
 }
 defer f.Close()
 opened, err := f.Stat()
 if err != nil || !sameLicenseFile(before, opened) {
  return licenseIdentity{}
 }
 hash := sha256.New()
 size, err := io.Copy(hash, io.LimitReader(f, maxBytes+1))
 after, statErr := os.Lstat(path)
 if err != nil || statErr != nil || size != before.Size() || !sameLicenseFile(before, after) {
  return licenseIdentity{}
 }
 var digest [sha256.Size]byte
 copy(digest[:], hash.Sum(nil))
 return licenseIdentity{info: before, digest: digest}
}

func sameLicenseFile(a, b os.FileInfo) bool {
 return b.Mode().IsRegular() && os.SameFile(a, b) &&
  a.Size() == b.Size() && a.Mode() == b.Mode() && a.ModTime().Equal(b.ModTime())
}

func observeLicenseLocked() bool {
 current := readLicenseIdentity(os.Getenv("XILINXD_LICENSE_FILE"))
 previous := jobs.license
 if (current.info == nil) != (previous.info == nil) ||
  (current.info != nil && previous.info != nil &&
   (!sameLicenseFile(previous.info, current.info) || previous.digest != current.digest)) {
  jobs.licenseGeneration++
  jobs.licenseJob = ""
 }
 jobs.license = current
 return current.info != nil
}

func toolchain(ctx context.Context,r *mcp.CallToolRequest,in Empty)(*mcp.CallToolResult,Info,error){
 _,ise:=os.Stat("/opt/Xilinx/14.7/ISE_DS/settings64.sh")
 instanceID,_:=os.Hostname()
 jobs.Lock()
 available := observeLicenseLocked()
 proof := jobs.licenseJob
 busy := false
 for _, job := range jobs.items {
  if job.state == "running" {
   busy = true
   break
  }
 }
 jobs.Unlock()
 diagnostics := workerDiagnostics()
 validation := "not_yet_validated"
 if !available {
  validation = "unavailable"
 } else if proof != "" {
  validation = "validated"
 }
 return nil,Info{Name:"panolab-ise14",InterfaceVersion:"1.0",InstanceID:instanceID,Vendor:"Xilinx",ToolchainVersion:"ISE 14.7",Profiles:[]string{implementationProfile,litexImplementationProfile,litexT2Profile,litexT3Profile,litexT4Profile,bridgeImplementationProfile,referenceProfile,diagnosticProfile},TimingQueryVersion:"q1",BridgeArtifactVersion:"b1",BridgeDiagnosticVersion:"d1",ISE:ise==nil,License:available,LicenseValidated:proof!="",LicenseValidationStatus:validation,LicenseValidationJob:proof,Programming:false,EngineeringBusy:&busy,WorkerDiagnostics:diagnostics},nil
}

func workerDiagnostics() map[string]bool {
 const smoke = "/projects/panolab_ise_smoke"
 const readable = 4
 const writable = 2
 directory := func(path string) bool {
  info, err := os.Stat(path)
  return err == nil && info.IsDir()
 }
 regularReadable := func(path string) bool {
  info, err := os.Stat(path)
  return err == nil && info.Mode().IsRegular() && syscall.Access(path, readable) == nil
 }
 return map[string]bool{
  "project_directory": directory(smoke),
  "project_manifest_readable": regularReadable(smoke + "/build.json"),
  "project_verilog_readable": regularReadable(smoke + "/design.v"),
  "project_constraints_readable": regularReadable(smoke + "/design.ucf"),
  "results_directory": directory(root),
  "results_writable": syscall.Access(root, writable) == nil,
  "ise_settings_readable": syscall.Access("/opt/Xilinx/14.7/ISE_DS/settings64.sh", readable) == nil,
  "license_file_readable": syscall.Access("/licenses/Xilinx.lic", readable) == nil,
 }
}

func loadProject(name string)(projectSpec,string,error){
 if !safeName.MatchString(name){return projectSpec{},"",errors.New("invalid project ID")}
 base:=filepath.Join(projectsRoot,name)
 info,err:=os.Lstat(base);if err!=nil{return projectSpec{},"",err}
 if !info.IsDir(){return projectSpec{},"",errors.New("project path must be a real directory")}
 raw,err:=readProjectFile(base,"build.json")
 if err!=nil{return projectSpec{},"",fmt.Errorf("missing project manifest: %w",err)}
 p,err:=decodeProject(raw);if err!=nil{return p,"",err}
 if _,err=validateInputs(base,p);err!=nil{return p,"",err}
 return p,base,nil
}
func prepare(dir,base string,p projectSpec,profile string)error{
 if !isBuildProfile(profile){return errors.New("unsupported build profile")}
 inputs,err:=validateInputs(base,p);if err!=nil{return err}
 if profile==bridgeImplementationProfile {
  if err=prepareBridgeIdentity(dir,base,p,inputs);err!=nil{return err}
 }
 var prj strings.Builder
 for _,name:=range p.Verilog{
  data:=inputs[name]
  if err=os.WriteFile(filepath.Join(dir,name),data,0600);err!=nil{return err}
  fmt.Fprintf(&prj,"verilog work %s\n",name)
 }
 if p.UCF!=""{
  data:=inputs[p.UCF]
  if err=os.WriteFile(filepath.Join(dir,"design.ucf"),data,0600);err!=nil{return err}
 }
 for _,name:=range p.MemoryInit{if err:=os.WriteFile(filepath.Join(dir,name),inputs[name],0600);err!=nil{return err}}
 if err:=os.WriteFile(filepath.Join(dir,"design.prj"),[]byte(prj.String()),0600);err!=nil{return err}
 xst:=fmt.Sprintf("run\n-ifn design.prj\n-ifmt mixed\n-ofn design\n-ofmt NGC\n-p %s\n-top %s\n-opt_mode Speed\n-opt_level 1\n",p.Part,p.Top)
 if isLiteXImplementationProfile(profile) {
  xst=fmt.Sprintf("run\n-ifn design.prj\n-top %s\n-ifmt MIXED\n-use_new_parser yes\n-opt_mode SPEED\n-register_balancing yes\n-ofn design.ngc\n-p %s\n",p.Top,p.Part)
 }
 return os.WriteFile(filepath.Join(dir,"design.xst"),[]byte(xst),0600)
}
var vendorStages=map[string]bool{"xst":true,"ngdbuild":true,"map":true,"par":true,"trce":true,"bitgen":true}
func vendorExecutable(stage string)(string,error){
 if !vendorStages[stage] {return "",errors.New("unsupported vendor stage")}
 return filepath.Join("/opt/Xilinx/14.7/ISE_DS/ISE/bin/lin64",stage),nil
}

func vendorCommand(ctx context.Context, args ...string) *exec.Cmd {
	cmd := exec.CommandContext(ctx, "/bin/bash", args...)
	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	cmd.Cancel = func() error {
		if cmd.Process == nil {
			return os.ErrProcessDone
		}
		err := syscall.Kill(-cmd.Process.Pid, syscall.SIGKILL)
		if errors.Is(err, syscall.ESRCH) {
			return os.ErrProcessDone
		}
		return err
	}
	return cmd
}

func runStage(ctx context.Context,dir,stage string,args ...string)error{
 // Only the six pinned, known ISE executable paths may be launched.
 // Source the 14.7 environment locally within the SAME container.
 executable,err:=vendorExecutable(stage)
 if err!=nil{return err}
 code:=`. /opt/Xilinx/14.7/ISE_DS/settings64.sh && exec "$@"`
 argv:=append([]string{"-c",code,"panolab-stage",executable},args...)
 cmd:=vendorCommand(ctx,argv...);cmd.Dir=dir
 f,err:=os.OpenFile(filepath.Join(dir,stage+".log"),os.O_CREATE|os.O_TRUNC|os.O_WRONLY,0600)
 if err!=nil{return err};defer f.Close()
 cmd.Stdout=f;cmd.Stderr=f
 return cmd.Run()
}
func runBuildWith(ctx context.Context,dir string,p projectSpec,profile string,stageRunner func(context.Context,string,string,...string)error)error{
 if !isBuildProfile(profile){return errors.New("unsupported build profile")}
 mapPAROptions:=[]string{"-w"}
 if isLiteXImplementationProfile(profile) {mapPAROptions=[]string{"-ol","high","-w"}}
 mapOptions:=mapPAROptions
 switch profile {
 case litexT2Profile:
  mapOptions=append(mapOptions,"-t","2")
 case litexT3Profile:
  mapOptions=append(mapOptions,"-t","3")
 case litexT4Profile:
  mapOptions=append(mapOptions,"-t","4")
 }
 bitgenArgs:=[]string{"-w","design.ncd","design.bit"}
 if profile==bridgeImplementationProfile {
  if !validBridgeProject(p){return errors.New("invalid bridge target")}
  bitgenArgs=[]string{"-w","-g","UnusedPin:Pullnone","-g","StartUpClk:JtagClk","design.ncd","design.bit"}
 }
 ngdArgs:=[]string{"-p",p.Part}
 if p.UCF!=""{ngdArgs=append(ngdArgs,"-uc","design.ucf")}
 ngdArgs=append(ngdArgs,"design.ngc","design.ngd")
 stages:=[]struct{name string;args []string}{
  {"xst",[]string{"-ifn","design.xst","-ofn","design.syr"}},
  {"ngdbuild",ngdArgs},
  {"map",append(mapOptions,"-p",p.Part,"-o","design_map.ncd","design.ngd","design.pcf")},
  {"par",append(mapPAROptions,"design_map.ncd","design.ncd","design.pcf")},
  {"trce",[]string{"-v","3","design.ncd","-o","design.twr","design.pcf"}},
  {"bitgen",bitgenArgs},
 }
 for _,step:=range stages {
  if err:=stageRunner(ctx,dir,step.name,step.args...);err!=nil{return fmt.Errorf("%s: %w",step.name,err)}
 }
 info,err:=os.Lstat(filepath.Join(dir,"design.bit"))
 if err!=nil{return err};if !info.Mode().IsRegular() || info.Size()==0{return errors.New("generated bitstream is missing, nonregular or empty")}
 return nil
}
func start(ctx context.Context,r *mcp.CallToolRequest,in StartInput)(*mcp.CallToolResult,StartOutput,error){
 if isTimingProfile(in.Profile){return startTiming(ctx,in)}
 if !isBuildProfile(in.Profile){return nil,StartOutput{},errors.New("unsupported build profile")}
 p,base,err:=loadProject(in.Project);if err!=nil{return nil,StartOutput{},err}
 if in.Profile==bridgeImplementationProfile && (!bridgeProjectName.MatchString(in.Project)||!validBridgeProject(p)){return nil,StartOutput{},errors.New("invalid bridge project")}
 if _,err=os.Stat("/opt/Xilinx/14.7/ISE_DS/settings64.sh");err!=nil{return nil,StartOutput{},errors.New("ISE environment unavailable")}
 jobs.Lock()
 if !observeLicenseLocked() {
  jobs.Unlock()
  return nil,StartOutput{},errors.New("license unavailable")
 }
 for _,j:=range jobs.items{if j.state=="running"{jobs.Unlock();return nil,StartOutput{},errors.New("worker busy")}}
 id:=fmt.Sprintf("%d",time.Now().UnixNano())
 jobctx,cancelFn:=context.WithTimeout(context.Background(),20*time.Minute)
 j:=&job{id:id,state:"running",exit:-1,project:in.Project,profile:in.Profile,cancel:cancelFn}
 jobs.items[id]=j
 jobs.Unlock()
 dir:=filepath.Join(root,id)
 if err=os.MkdirAll(dir,0700);err==nil {err=prepare(dir,base,p,j.profile)}
 if err==nil{err=persistJob(j)}
 if err!=nil{cancelFn();jobs.Lock();delete(jobs.items,id);jobs.Unlock();return nil,StartOutput{},err}
 go func(){
  defer cancelFn()
  jobs.Lock()
  licenseAvailable := observeLicenseLocked()
  generation := jobs.licenseGeneration
  jobs.Unlock()
  if !licenseAvailable {
   finishJob(jobctx, j, 1, false, generation)
   return
  }
  err:=runBuildWith(jobctx,dir,p,j.profile,runStage)
  if err==nil && j.profile==bridgeImplementationProfile {err=captureBridgeArtifacts(dir)}
  rc:=0;if err!=nil{rc=1;var e *exec.ExitError;if errors.As(err,&e){rc=e.ExitCode()}}
  finishJob(jobctx, j, rc, true, generation)
 }()
 return nil,StartOutput{ID:id,State:"running"},nil
}
func finishJob(ctx context.Context, j *job, rc int, licenseAvailable bool, generation uint64) {
 jobs.Lock()
 defer jobs.Unlock()
 available := observeLicenseLocked()
 j.exit = rc
 // Use a single terminal cancellation snapshot for state and exit code.
 ctxErr:=ctx.Err()
 if isTimingProfile(j.profile)&&ctxErr!=nil{j.exit=timingProcessExit(ctx,nil)}
 switch {
 case ctxErr != nil:
  j.state = "cancelled"
 case rc == 0:
  j.state = "succeeded"
 default:
  j.state = "failed"
 }
 if err := persistJob(j); err != nil {
  j.state = "failed"
  j.exit = 125
  log.Print("failed to persist job: ", err)
  return
 }
 if j.state == "succeeded" && isBuildProfile(j.profile) && licenseAvailable && available && generation == jobs.licenseGeneration {
  jobs.licenseJob = j.id
 }
}

func lookup(id string)(job,error){
 if id==""||strings.Trim(id,"0123456789")!=""{return job{},errors.New("invalid job ID")}
 jobs.Lock();defer jobs.Unlock()
 j,ok:=jobs.items[id];if ok{return *j,nil}
 raw,err:=os.ReadFile(filepath.Join(root,id,"job.json"));if err!=nil{return job{},errors.New("unknown job")}
 var rec jobRecord
 if err=json.Unmarshal(raw,&rec);err!=nil||rec.ID!=id{return job{},errors.New("corrupt job history")}
 restored:=job{id:rec.ID,state:rec.State,exit:rec.Exit,project:rec.Project,profile:rec.Profile}
 if restored.state=="running"{
  restored.state="interrupted";restored.exit=125
  if err:=persistJob(&restored);err!=nil{log.Print("failed to persist interrupted job: ",err)}
 }
 jobs.items[id]=&restored
 return restored,nil
}
func status(ctx context.Context,r *mcp.CallToolRequest,in JobInput)(*mcp.CallToolResult,Status,error){
 j,err:=lookup(in.ID);if err!=nil{return nil,Status{},err}
 return nil,Status{ID:j.id,State:j.state,ExitCode:j.exit},nil
}
func openArtifact(path string) (*os.File, os.FileInfo, error) {
 before, err := os.Lstat(path)
 if err != nil {
  return nil, nil, err
 }
 if !before.Mode().IsRegular() {
  return nil, nil, errors.New("artifact must be a regular file")
 }
 file, err := os.Open(path)
 if err != nil {
  return nil, nil, err
 }
 info, err := file.Stat()
 if err != nil || !info.Mode().IsRegular() || !os.SameFile(before, info) {
  file.Close()
  return nil, nil, errors.New("invalid artifact identity")
 }
 return file, info, nil
}

func result(ctx context.Context,r *mcp.CallToolRequest,in JobInput)(*mcp.CallToolResult,BuildResult,error){
 j,err:=lookup(in.ID);if err!=nil{return nil,BuildResult{},err}
 out:=BuildResult{ID:j.id,State:j.state,ExitCode:j.exit,Project:j.project,Profile:j.profile,Artifacts:[]Artifact{}}
 dir:=filepath.Join(root,j.id)
 if strings.HasPrefix(in.Artifact,"bridge-diagnostics:") {
  out,err=bridgeDiagnosticResult(j,in,dir)
  return nil,out,err
 }
 if in.Artifact=="bridge-metadata" || strings.HasPrefix(in.Artifact,"bridge-file:") {
  out,err=bridgeResult(j,in,dir)
  return nil,out,err
 }
 if in.Artifact=="design.twr:identity"{
  if in.Offset!=0{return nil,BuildResult{},errors.New("invalid identity offset")}
  out.RoutedSHA256,err=routedIdentity(j)
  if err!=nil{return nil,BuildResult{},err}
  return nil,out,nil
 }
 if isTimingProfile(j.profile){
  if in.Offset!=0 || (in.Artifact!="" && in.Artifact!="timing-evidence"){
   return nil,BuildResult{},errors.New("unknown timing artifact")
  }
  if j.state=="succeeded"{
   out.TimingEvidence,err=readTimingEvidence(j)
   if err!=nil{return nil,BuildResult{},err}
  } else {
   out.TimingFailure=timingFailureCode(j.exit,j.state)
   if in.Artifact!=""&&out.TimingFailure==""{return nil,BuildResult{},errors.New("timing evidence unavailable")}
  }
  return nil,out,nil
 }
 // Chunk queries avoid regenerating artifact hashes for every page.
 if in.Artifact!=""{
  if !artifactNames[in.Artifact]{return nil,BuildResult{},errors.New("unknown artifact")}
  if in.Offset<0{return nil,BuildResult{},errors.New("negative artifact offset")}
  f,info,err:=openArtifact(filepath.Join(dir,in.Artifact));if err!=nil{return nil,BuildResult{},err}
  defer f.Close()
  if in.Offset>info.Size(){return nil,BuildResult{},errors.New("invalid artifact offset")}
  chunkLimit := 49152 // Preserve paging for direct clients of other artifacts.
  if in.Artifact == "design.twr" {
   chunkLimit = 8192 // 10,924 base64 bytes plus framing fit the report projection cap.
  }
  b:=make([]byte,chunkLimit)
  n,err:=f.ReadAt(b,in.Offset)
  if err!=nil&&!errors.Is(err,io.EOF){return nil,BuildResult{},err}
  out.ChunkBase64=base64.StdEncoding.EncodeToString(b[:n])
  out.ChunkOffset=in.Offset
  out.NextOffset=in.Offset+int64(n)
  out.ChunkEOF=out.NextOffset>=info.Size()
 }
 if in.Artifact!=""{return nil,out,nil}
 // The MCP client defines pass/fail test criteria. No baked-in smoke assertion.
 for _,name:=range []string{"xst.log","ngdbuild.log","map.log","par.log","trce.log","bitgen.log","design.bit","design.twr"}{
  f,_,err:=openArtifact(filepath.Join(dir,name));if err!=nil{continue}
  h:=sha256.New()
  n,copyErr:=io.Copy(h,f)
  if copyErr!=nil {
   f.Close()
   continue
  }
  mime:="text/plain";if strings.HasSuffix(name,".bit"){mime="application/octet-stream"}
  out.Artifacts=append(out.Artifacts,Artifact{Name:name,SHA256:hex.EncodeToString(h.Sum(nil)),Bytes:n,MediaType:mime})
  if strings.HasSuffix(name,".log"){
   const limit = 4096
   if n > limit { out.LogsTruncated = true }
   start := max(0, n-limit)
   b := make([]byte, n-start)
   if _, err := f.ReadAt(b, start); err == nil {
    out.Logs += name+":\n"+string(b)+"\n"
   }
  }
  f.Close()
 }
 if len(out.Logs)>32768{out.LogsTruncated=true;out.Logs=out.Logs[len(out.Logs)-32768:]}

 return nil,out,nil
}
// Fixed bridge build profile and artifact export. Keep the five existing
// native tools, existing staging, process, license and job boundaries.
const bridgeImplementationProfile = "ise14-implementation-spi-bridge"
const bridgeBitLimit = 8 << 20
const bridgeReportLimit = 1 << 20
const bridgePageSize = 8192
var bridgeProjectName = regexp.MustCompile("^[A-Za-z][A-Za-z0-9_-]{0,44}-[a-f0-9]{12}$")
var bridgeReportNames = []string{"design.bgn","design.twr","design.pad","design_pad.txt","design_pad.csv","design.par","design_map.mrp"}
var bridgeRequired = []string{"design.bit","design.bit.gz","design.bgn","design.twr"}

func isBuildProfile(profile string) bool {
 return isImplementationProfile(profile) || profile==bridgeImplementationProfile
}
func validBridgeProject(p projectSpec) bool {
 return p.Top=="spiOverJtag" && p.Part=="xc6slx150-fgg484-2" && p.UCF!="" && len(p.MemoryInit)==0
}
func bridgeSourceIdentity(inputs map[string][]byte) string {
 names:=make([]string,0,len(inputs))
 for name:=range inputs{names=append(names,name)}
 sort.Strings(names)
 h:=sha256.New()
 for _,name:=range names{
  body:=inputs[name]
  fmt.Fprintf(h,"%s%c%d%c",name,0,len(body),0)
  h.Write(body)
 }
 return hex.EncodeToString(h.Sum(nil))
}
func prepareBridgeIdentity(dir,base string,p projectSpec,inputs map[string][]byte) error {
 name:=filepath.Base(base)
 if !bridgeProjectName.MatchString(name)||!validBridgeProject(p){return errors.New("invalid staged bridge project")}
 raw,err:=readProjectFile(base,"build.json");if err!=nil{return err}
 current,err:=decodeProject(raw)
 if err!=nil||!reflect.DeepEqual(current,p){return errors.New("bridge manifest changed")}
 inputs["build.json"]=raw
 digest:=bridgeSourceIdentity(inputs)
 if !strings.HasSuffix(name,"-"+digest[:12]){return errors.New("bridge staging identity mismatch")}
 total:=0
 for _,body:=range inputs{total+=len(body)}
 if total>maxProjectTotal{return errors.New("bridge source exceeds limit")}
 return os.WriteFile(filepath.Join(dir,"bridge-source.sha256"),[]byte(digest),0600)
}
type bridgeManifest struct {
 SourceSHA256 string `json:"source_sha256"`
 Artifacts []Artifact `json:"artifacts"`
}
func bridgeArtifactLimit(name string) int64 {
 if name=="design.bit"{return bridgeBitLimit}
 if name=="design.bit.gz"{return bridgeBitLimit+65536}
 for _,report:=range bridgeReportNames{if name==report{return bridgeReportLimit}}
 return 0
}
func readBridgeArtifact(dir,name string)([]byte,error) {
 limit:=bridgeArtifactLimit(name)
 if limit==0{return nil,errors.New("unknown bridge artifact")}
 f,info,err:=openArtifact(filepath.Join(dir,name));if err!=nil{return nil,err}
 defer f.Close()
 if info.Size()<=0||info.Size()>limit{return nil,errors.New("bridge artifact size invalid")}
 data,err:=io.ReadAll(io.LimitReader(f,limit+1))
 if err!=nil||int64(len(data))!=info.Size(){return nil,errors.New("bridge artifact read failed")}
 return data,nil
}
func bridgeArtifactIdentity(name string,data []byte) Artifact {
 media:="text/plain"
 if name=="design.bit"{media="application/octet-stream"}else if name=="design.bit.gz"{media="application/gzip"}
 return Artifact{Name:name,SHA256:fmt.Sprintf("%x",sha256.Sum256(data)),Bytes:int64(len(data)),MediaType:media}
}
func captureBridgeArtifacts(dir string) error {
 source,err:=readProjectFile(dir,"bridge-source.sha256")
 if err!=nil||!timingDigest.Match(source){return errors.New("bridge source identity missing")}
 raw,err:=readBridgeArtifact(dir,"design.bit");if err!=nil{return err}
 if len(raw)>bridgeBitLimit{return errors.New("bridge bitstream exceeds limit")}
 var compressed bytes.Buffer
 gz,err:=gzip.NewWriterLevel(&compressed,gzip.BestCompression);if err!=nil{return err}
 if _,err=gz.Write(raw);err!=nil{gz.Close();return err}
 if err=gz.Close();err!=nil{return err}
 if err=os.WriteFile(filepath.Join(dir,"design.bit.gz"),compressed.Bytes(),0600);err!=nil{return err}
 m:=bridgeManifest{SourceSHA256:string(source),Artifacts:[]Artifact{
  bridgeArtifactIdentity("design.bit",raw),
  bridgeArtifactIdentity("design.bit.gz",compressed.Bytes()),
 }}
 for _,name:=range bridgeReportNames{
  body,err:=readBridgeArtifact(dir,name)
  if os.IsNotExist(err)&&name!="design.bgn"&&name!="design.twr"{continue}
  if err!=nil{return err}
  m.Artifacts=append(m.Artifacts,bridgeArtifactIdentity(name,body))
 }
 encoded,err:=json.Marshal(m);if err!=nil{return err}
 return os.WriteFile(filepath.Join(dir,"bridge-artifacts.json"),encoded,0600)
}
func readBridgeManifest(j job,dir string)(bridgeManifest,error) {
 var m bridgeManifest
 raw,err:=readProjectFile(dir,"bridge-artifacts.json")
 if err!=nil||len(raw)>8192||json.Unmarshal(raw,&m)!=nil||!timingDigest.MatchString(m.SourceSHA256)||
    !bridgeProjectName.MatchString(j.project)||!strings.HasSuffix(j.project,"-"+m.SourceSHA256[:12]){
  return m,errors.New("invalid bridge artifact manifest")
 }
 seen:=map[string]bool{}
 for _,a:=range m.Artifacts {
  if seen[a.Name]||bridgeArtifactLimit(a.Name)==0||a.Bytes<=0||
     a.Bytes>bridgeArtifactLimit(a.Name)||!timingDigest.MatchString(a.SHA256){return m,errors.New("invalid bridge artifact identity")}
  seen[a.Name]=true
 }
 for _,name:=range bridgeRequired{if !seen[name]{return m,errors.New("required bridge artifact missing")}}
 return m,nil
}
func bridgeResult(j job,in JobInput,dir string)(BuildResult,error) {
 out:=BuildResult{ID:j.id,State:j.state,ExitCode:j.exit,Project:j.project,Profile:j.profile,Artifacts:[]Artifact{}}
 if j.profile!=bridgeImplementationProfile||j.state!="succeeded"||j.exit!=0{
  return out,errors.New("successful bridge job required")
 }
 m,err:=readBridgeManifest(j,dir);if err!=nil{return out,err}
 out.BridgeSourceSHA256=m.SourceSHA256
 if in.Artifact=="bridge-metadata"{
  if in.Offset!=0{return out,errors.New("invalid bridge metadata offset")}
  for _,a:=range m.Artifacts{
   data,err:=readBridgeArtifact(dir,a.Name)
   if err!=nil||bridgeArtifactIdentity(a.Name,data)!=a{return out,errors.New("bridge artifact changed")}
  }
  out.Artifacts=m.Artifacts
  return out,nil
 }
 name:=strings.TrimPrefix(in.Artifact,"bridge-file:")
 // Raw bitstream identity is recorded, but the standard gzip artifact is
 // the only bitstream transfer path. Reports are fixed build-owned names.
 if name=="design.bit"||bridgeArtifactLimit(name)==0{return out,errors.New("unsupported bridge export")}
 for _,a:=range m.Artifacts{
  if a.Name!=name{continue}
  data,err:=readBridgeArtifact(dir,name)
  if err!=nil||bridgeArtifactIdentity(name,data)!=a{return out,errors.New("bridge artifact changed")}
  if in.Offset<0||in.Offset>=a.Bytes||in.Offset%bridgePageSize!=0{return out,errors.New("invalid bridge offset")}
  end:=min(in.Offset+bridgePageSize,a.Bytes)
  out.Artifacts=[]Artifact{a}
  out.ChunkBase64=base64.StdEncoding.EncodeToString(data[in.Offset:end])
  out.ChunkOffset=in.Offset
  out.NextOffset=end
  out.ChunkEOF=end==a.Bytes
  return out,nil
 }
 return out,errors.New("bridge artifact unavailable")
}

// Failed bridge diagnostics expose typed facts, not raw log text, paths,
// license notices, source snippets or arbitrary identifiers. Existing
// retained jobs can be inspected without repeating vendor execution.
var bridgeDiagnosticStages=map[string]bool{"xst.log":true,"ngdbuild.log":true,"map.log":true,"par.log":true,"trce.log":true,"bitgen.log":true}
var bridgeDiagnosticHead=regexp.MustCompile(`^ERROR:[ \t]*(?:(HDLCompiler|Xst|NgdBuild|Map|Par|Route|Place|Timing|PhysDesignRules|Bitgen|ConstraintSystem):([0-9]{1,6})(?:[ \t:-]|$))?`)
var bridgeDiagnosticLine=regexp.MustCompile(`(?i)\b(?:bridge|design)\.ucf(?:(?:\()([0-9]{1,7})\)|(?:["']?[ \t]+(?:line[ \t]+)?)([0-9]{1,7}))`)
var bridgeDiagnosticWords=[]string{"maxdelay","timespec","period","tnm_net","timegrp","pads","from","to","net","constraint","syntax","not found","does not exist","not supported","not allowed","invalid","unrecognized","illegal","cannot","could not","failed","unknown","unmatched","no matching","empty","expected","ignored","error"}
type bridgeDiagnosticRecord struct {
 Category string `json:"category"`
 Code int `json:"code"`
 UCFLine int `json:"ucf_line"`
 Terms []string `json:"terms"`
}
type bridgeDiagnosticEvidence struct {
 ErrorCount int `json:"error_count"`
 Records []bridgeDiagnosticRecord `json:"records"`
 Truncated bool `json:"truncated"`
}
func extractBridgeDiagnostics(data []byte) bridgeDiagnosticEvidence {
 out:=bridgeDiagnosticEvidence{Records:[]bridgeDiagnosticRecord{}}
 for _,line:=range strings.Split(string(data),"\n"){
  line=strings.TrimSpace(line)
  if !strings.HasPrefix(line,"ERROR:"){continue}
  out.ErrorCount++
  if len(out.Records)>=32{out.Truncated=true;continue}
  rec:=bridgeDiagnosticRecord{Category:"unclassified",Terms:[]string{}}
  if match:=bridgeDiagnosticHead.FindStringSubmatch(line);len(match)==3&&match[1]!=""{
   rec.Category=match[1];rec.Code,_=strconv.Atoi(match[2])
   detail:=line[len(match[0]):]
   if len(detail)<=4096{
    if loc:=bridgeDiagnosticLine.FindStringSubmatch(detail);len(loc)==3{
     rec.UCFLine,_=strconv.Atoi(loc[1]+loc[2])
    }
    detail=strings.ToLower(detail)
    for _,term:=range bridgeDiagnosticWords{
     // Match words, not substrings of arbitrary identifiers.
     if regexp.MustCompile(`\b`+regexp.QuoteMeta(term)+`\b`).MatchString(detail){rec.Terms=append(rec.Terms,term)}
    }
   }
  }
  out.Records=append(out.Records,rec)
 }
 return out
}
func bridgeDiagnosticResult(j job,in JobInput,dir string)(BuildResult,error){
 out:=BuildResult{ID:j.id,State:j.state,ExitCode:j.exit,Project:j.project,Profile:j.profile,Artifacts:[]Artifact{}}
 name:=strings.TrimPrefix(in.Artifact,"bridge-diagnostics:")
 if j.profile!=bridgeImplementationProfile||j.state!="failed"||j.exit<=0||in.Offset!=0||!bridgeDiagnosticStages[name]{
  return out,errors.New("failed bridge diagnostic required")
 }
 source,err:=readProjectFile(dir,"bridge-source.sha256")
 if err!=nil||!timingDigest.Match(source)||!bridgeProjectName.MatchString(j.project)||!strings.HasSuffix(j.project,"-"+string(source[:12])){
  return out,errors.New("bridge source identity missing")
 }
 f,info,err:=openArtifact(filepath.Join(dir,name))
 if err!=nil{return out,err}
 defer f.Close()
 if info.Size()<=0||info.Size()>bridgeReportLimit{return out,errors.New("invalid diagnostic log size")}
 data,err:=io.ReadAll(io.LimitReader(f,bridgeReportLimit+1))
 if err!=nil||int64(len(data))!=info.Size(){return out,errors.New("diagnostic log read failed")}
 evidence:=extractBridgeDiagnostics(data)
 out.BridgeSourceSHA256=string(source)
 out.Artifacts=[]Artifact{bridgeArtifactIdentity(name,data)}
 out.BridgeDiagnostics=&evidence
 return out,nil
}

func cancel(ctx context.Context,r *mcp.CallToolRequest,in JobInput)(*mcp.CallToolResult,Status,error){
 if _,err:=lookup(in.ID);err!=nil{return nil,Status{},err}
 jobs.Lock();defer jobs.Unlock()
 j:=jobs.items[in.ID]
 if j.state=="running"&&j.cancel!=nil{j.cancel()}
 return nil,Status{ID:j.id,State:j.state,ExitCode:j.exit},nil
}
func main(){
 if err:=os.MkdirAll(root,0700);err!=nil{log.Fatal(err)}
 s:=mcp.NewServer(&mcp.Implementation{Name:"panolab-ise14",Version:"0.2.0"},nil)
 mcp.AddTool(s,&mcp.Tool{Name:"toolchain_info",Description:"Read ISE toolchain and build profile availability"},toolchain)
 mcp.AddTool(s,&mcp.Tool{Name:"build_start",Description:"Run a staged ISE implementation or fixed native same-route timing analysis job"},start)
 mcp.AddTool(s,&mcp.Tool{Name:"build_status",Description:"Read job state"},status)
 mcp.AddTool(s,&mcp.Tool{Name:"build_result",Description:"Read implementation metadata, routed identities or bounded native timing job evidence"},result)
 mcp.AddTool(s,&mcp.Tool{Name:"build_cancel",Description:"Cancel an active build"},cancel)
 transport:=os.Getenv("PANOLAB_MCP_TRANSPORT")
 if transport=="stdio"{
  if err:=s.Run(context.Background(),&mcp.StdioTransport{});err!=nil{log.Fatal(err)}
  return
 }
 m:=mcp.NewStreamableHTTPHandler(func(r *http.Request)*mcp.Server{return s},&mcp.StreamableHTTPOptions{Stateless:true,JSONResponse:true})
 if transport=="unix"{
  listener,err:=listenISEUnix(iseSocketDirectory)
  if err!=nil{log.Fatal(err)}
  srv:=&http.Server{Handler:iseUnixHandler(m),ReadHeaderTimeout:5*time.Second}
  log.Fatal(srv.Serve(listener))
 }
 if transport!=""&&transport!="http"{log.Fatal("invalid PANOLAB_MCP_TRANSPORT: expected stdio, unix or http")}
 token:=os.Getenv("PANOLAB_MCP_TOKEN")
 if len(token)<32{log.Fatal("PANOLAB_MCP_TOKEN must contain at least 32 characters for HTTP mode")}
 mux:=http.NewServeMux()
 mux.HandleFunc("/mcp",func(w http.ResponseWriter,r *http.Request){
  got:=strings.TrimPrefix(r.Header.Get("Authorization"),"Bearer ")
  if subtle.ConstantTimeCompare([]byte(got),[]byte(token))!=1{http.Error(w,"unauthorized",http.StatusUnauthorized);return}
  m.ServeHTTP(w,r)
 })
 srv:=&http.Server{Addr:":8765",Handler:mux,ReadHeaderTimeout:5*time.Second}
 log.Fatal(srv.ListenAndServe())
}
