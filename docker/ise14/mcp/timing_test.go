package main

import (
 "context"
 "encoding/json"
 "os"
 "os/exec"
 "path/filepath"
 "strings"
 "strconv"
 "testing"
 "time"
)

func timingFixture(t *testing.T) (job,timingRequest) {
 t.Helper()
 oldRoot:=root
 root=t.TempDir()
 t.Cleanup(func(){root=oldRoot})
 jobs.Lock()
 oldItems:=jobs.items
 jobs.items=map[string]*job{}
 jobs.Unlock()
 t.Cleanup(func(){jobs.Lock();jobs.items=oldItems;jobs.Unlock()})
 j:=job{id:"1000000001",state:"succeeded",exit:0,profile:implementationProfile,project:"fixture"}
 if err:=persistJob(&j);err!=nil{t.Fatal(err)}
 for _,name:=range timingOriginalNames{
  if err:=os.WriteFile(filepath.Join(root,j.id,name),[]byte(name),0600);err!=nil{t.Fatal(err)}
 }
 hashes,err:=routedIdentity(j)
 if err!=nil{t.Fatal(err)}
 return j,timingRequest{original:j.id,flags:"000",hashes:hashes}
}
func timingSelector(r timingRequest) string {
 fields:=[]string{r.original,r.flags}
 for _,name:=range timingOriginalNames{fields=append(fields,r.hashes[name])}
 return strings.Join(fields,":")
}
func TestNativeTimingSelectorAndAdmission(t *testing.T) {
 j,r:=timingFixture(t)
 good:=timingSelector(r)
 parsed,err:=parseTimingProject(good)
 if err!=nil || parsed.original!=j.id || !equalTimingHashes(parsed.hashes,r.hashes){t.Fatal("valid selector rejected",err)}
 for _,bad:=range []string{
  "", "../private", strings.Replace(good,":000:",":001:",1),
  strings.Replace(good,j.id,"/etc/passwd",1), good+":extra",
  strings.Replace(good,r.hashes["design.ncd"],"bad",1),
 }{
  if _,err:=parseTimingProject(bad);err==nil{t.Fatal("accepted invalid selector")}
 }
 if _,err=timingOriginal(r);err!=nil{t.Fatal(err)}
 for _,profile:=range []string{litexImplementationProfile,litexT2Profile,litexT3Profile,litexT4Profile}{
  j.profile=profile
  if err:=persistJob(&j);err!=nil{t.Fatal(err)}
  jobs.Lock()
  delete(jobs.items,j.id)
  jobs.Unlock()
  if _,err=timingOriginal(r);err!=nil{t.Fatal("retained LiteX implementation rejected",err)}
  _,out,err:=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"design.twr:identity"})
  if err!=nil||out.Profile!=profile||!equalTimingHashes(out.RoutedSHA256,r.hashes){
   t.Fatal("invalid retained LiteX identity",out,err)
  }
 }
 r.hashes["design.ncd"]=strings.Repeat("a",64)
 if _,err=timingOriginal(r);err==nil{t.Fatal("accepted mismatched original digest")}
}
func TestNativeRoutedIdentityReadOnly(t *testing.T) {
 j,r:=timingFixture(t)
 before,err:=os.ReadFile(filepath.Join(root,j.id,"job.json"))
 if err!=nil{t.Fatal(err)}
 _,out,err:=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"design.twr:identity"})
 if err!=nil||!equalTimingHashes(out.RoutedSHA256,r.hashes)||out.ChunkBase64!=""||out.Logs!=""{t.Fatal("invalid identity response",err)}
 after,err:=os.ReadFile(filepath.Join(root,j.id,"job.json"))
 if err!=nil||string(before)!=string(after){t.Fatal("identity read modified record")}
 for _,offset:=range []int64{-1,1}{
  if _,_,err=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"design.twr:identity",Offset:offset});err==nil{t.Fatal("accepted invalid offset")}
 }
 target:=filepath.Join(root,j.id,"design.ncd")
 saved:=filepath.Join(root,"private-fixture")
 if err:=os.Rename(target,saved);err!=nil{t.Fatal(err)}
 if err:=os.Symlink(saved,target);err!=nil{t.Fatal(err)}
 if _,err:=routedIdentity(j);err==nil{t.Fatal("accepted symlink")}
 if err:=os.Remove(target);err!=nil{t.Fatal(err)}
 if err:=os.Link(saved,target);err!=nil{t.Fatal(err)}
 if _,err:=routedIdentity(j);err==nil{t.Fatal("accepted hardlink")}
}
func TestNativeTimingEvidenceReadOnlyAndDigestBound(t *testing.T){
 _,r:=timingFixture(t)
 j:=job{id:"1000000002",state:"succeeded",exit:0,profile:referenceProfile,project:timingSelector(r)}
 if err:=persistJob(&j);err!=nil{t.Fatal(err)}
 dir:=filepath.Join(root,j.id)
 data:=map[string]any{
  "schema":"panolab-g2-reference-timing-v1","status":"REVIEW_REQUIRED",
  "job_id":j.id,"original_job_id":r.original,"flags":r.flags,
  "checker_sha256":strings.Repeat("b",64),"original_sha256":r.hashes,
  "alternate_collection":"SKIPPED_ORIGINAL_FINDING",
 }
 raw,err:=json.Marshal(data)
 if err!=nil{t.Fatal(err)}
 if err=os.WriteFile(filepath.Join(dir,timingEvidenceName),raw,0600);err!=nil{t.Fatal(err)}
 _,out,err:=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"timing-evidence"})
 if err!=nil||out.TimingEvidence["status"]!="REVIEW_REQUIRED"||out.ChunkBase64!=""{t.Fatal("invalid timing evidence response",err)}
 if _,_,err=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"analysis/design.twr"});err==nil{t.Fatal("raw analysis exposed")}
 data["status"]="REFERENCE_CHECK_PASS"
 raw,err=json.Marshal(data)
 if err!=nil{t.Fatal(err)}
 if err=os.WriteFile(filepath.Join(dir,timingEvidenceName),raw,0600);err!=nil{t.Fatal(err)}
 if _,_,err=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"timing-evidence"});err==nil{t.Fatal("accepted missing alternate reports")}
}

func TestRuntimeTimingQuerySelector(t *testing.T){
 _,r:=timingFixture(t)
 base:=timingSelector(r)
 good:="q1;depth=32;kind=offset_in;source=eth_rx_data<6>;clock=eth_rx_clk;slack_max_ps=0;limit=2;offset=1"
 parsed,err:=parseTimingProject(base+":"+good)
 if err!=nil||parsed.query!=good{t.Fatal("valid query rejected",err)}
 for _,bad:=range []string{"q1;","q1;depth=0","q1;depth=65","q1;limit=13","q1;depth=2;depth=3","q1;source=../private","q1;source=foo$(id)","q1;source=foo*bar","q1;file=/etc/passwd","q1;kind=arbitrary","q1;offset=-1","q1;depth=01","q1;source=secret","q1;source="+strings.Repeat("a",129)}{
  if _,err:=parseTimingProject(base+":"+bad);err==nil{t.Fatal("accepted invalid query",bad)}
 }
 if _,_,err:=startTiming(context.Background(),StartInput{Profile:referenceProfile,Project:base+":"+good});err==nil{t.Fatal("reference accepted runtime query")}
}

func TestRuntimeTimingEvidenceBindsAdmittedQuery(t *testing.T){
 _,r:=timingFixture(t)
 q:="q1;depth=32;source=other/ram*;limit=1"
 j:=job{id:"1000000002",state:"succeeded",exit:0,profile:diagnosticProfile,project:timingSelector(r)+":"+q}
 if err:=persistJob(&j);err!=nil{t.Fatal(err)}
 dir:=filepath.Join(root,j.id)
 analysis:=filepath.Join(dir,"analysis")
 if err:=os.Mkdir(analysis,0700);err!=nil{t.Fatal(err)}
 report:=filepath.Join(analysis,"design.twr")
 if err:=os.WriteFile(report,[]byte("fixture report"),0600);err!=nil{t.Fatal(err)}
 digest,_,err:=timingFile(report,timingReportLimit,false)
 if err!=nil{t.Fatal(err)}
 data:=map[string]any{
  "schema":"panolab-ise-diagnostic-timing-v1","status":"DIAGNOSTIC_ONLY",
  "job_id":j.id,"original_job_id":r.original,"flags":r.flags,
  "checker_sha256":strings.Repeat("b",64),"original_sha256":r.hashes,
  "report_sha256":digest,"query":q,
 }
 write:=func(){raw,err:=json.Marshal(data);if err!=nil{t.Fatal(err)};if err=os.WriteFile(filepath.Join(dir,timingEvidenceName),raw,0600);err!=nil{t.Fatal(err)}}
 write()
 got,err:=readTimingEvidence(j)
 if err!=nil||got["query"]!=q{t.Fatal("bound query evidence rejected",err)}
 data["query"]="q1;depth=1"
 write()
 if _,err=readTimingEvidence(j);err==nil{t.Fatal("mismatched query evidence accepted")}
}

func TestTimingFailureDurableAndNoRawEvidence(t *testing.T){
 _,r:=timingFixture(t)
 j:=job{id:"1000000002",state:"failed",exit:20,profile:diagnosticProfile,project:timingSelector(r)}
 if err:=persistJob(&j);err!=nil{t.Fatal(err)}
 // The durable job record, not an in-memory log, owns the classification.
 _,out,err:=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"timing-evidence"})
 if err!=nil||out.TimingFailure!="TRACE_FILE_LIMIT_EXCEEDED"||out.TimingEvidence!=nil||
    out.Logs!=""||out.ChunkBase64!=""{t.Fatal("failed job classification missing or leaked",err)}
 for _,tc:=range []struct{exit int;state,want string}{
  {21,"failed","REPORT_LIMIT_EXCEEDED"},{22,"failed","TRACE_EXECUTION_FAILED"},
  {23,"failed","REPORT_PARSE_FAILED"},{24,"failed","ARTIFACT_IDENTITY_MISMATCH"},
  {25,"failed","EVIDENCE_LIMIT_EXCEEDED"},{29,"failed","EVIDENCE_VALIDATION_FAILED"},
  {26,"cancelled","EXECUTION_TIMEOUT"},{27,"cancelled","EXECUTION_CANCELLED"},
  {1,"failed","UNCLASSIFIED_TIMING_FAILURE"},{125,"interrupted","UNCLASSIFIED_TIMING_FAILURE"},
  {0,"succeeded",""},{-1,"running",""},
 }{
  if got:=timingFailureCode(tc.exit,tc.state);got!=tc.want{t.Fatalf("failure %v = %q",tc,got)}
 }
}
func TestTimingChildExitProtocol(t *testing.T){
 for _,code:=range []int{20,21,22,23,24,25,1,28,127}{
  err:=exec.Command("sh","-c","exit "+strconv.Itoa(code)).Run()
  want:=code
  if code<20||code>25{want=28}
  if got:=timingProcessExit(context.Background(),err);got!=want{t.Fatalf("child exit %d: got %d",code,got)}
 }
}
func TestTimingDeadlineAndCancelClassifications(t *testing.T){
 expired,cancel:=context.WithDeadline(context.Background(),time.Now().Add(-time.Second))
 defer cancel()
 if got:=timingProcessExit(expired,nil);got!=26{t.Fatal("deadline not classified",got)}
 cancelled,stop:=context.WithCancel(context.Background())
 stop()
 if got:=timingProcessExit(cancelled,nil);got!=27{t.Fatal("cancellation not classified",got)}
 if got:=timingProcessExit(context.Background(),nil);got!=0{t.Fatal("success changed",got)}
}
func TestDiagnosticReportBudgetSeparateFromOriginal(t *testing.T){
 old,r:=timingFixture(t)
 j:=job{id:"1000000002",state:"succeeded",exit:0,profile:diagnosticProfile,project:timingSelector(r)}
 if err:=persistJob(&j);err!=nil{t.Fatal(err)}
 dir:=filepath.Join(root,j.id)
 analysis:=filepath.Join(dir,"analysis")
 if err:=os.Mkdir(analysis,0700);err!=nil{t.Fatal(err)}
 report:=filepath.Join(analysis,"design.twr")
 if err:=os.WriteFile(report,[]byte(strings.Repeat("x",timingReportLimit+1)),0600);err!=nil{t.Fatal(err)}
 digest,_,err:=timingFile(report,timingDiagnosticReportLimit,false)
 if err!=nil{t.Fatal(err)}
 data:=map[string]any{"schema":"panolab-ise-diagnostic-timing-v1","status":"DIAGNOSTIC_ONLY",
  "job_id":j.id,"original_job_id":r.original,"flags":r.flags,
  "checker_sha256":strings.Repeat("b",64),"original_sha256":r.hashes,"report_sha256":digest}
 raw,err:=json.Marshal(data)
 if err!=nil{t.Fatal(err)}
 if err=os.WriteFile(filepath.Join(dir,timingEvidenceName),raw,0600);err!=nil{t.Fatal(err)}
 if _,err=readTimingEvidence(j);err!=nil{t.Fatal("large bounded diagnostic rejected",err)}
 if err=os.Truncate(report,timingDiagnosticReportLimit+1);err!=nil{t.Fatal(err)}
 if _,err=readTimingEvidence(j);err==nil{t.Fatal("oversized diagnostic accepted")}
 if err=os.Truncate(filepath.Join(root,old.id,"design.twr"),timingReportLimit+1);err!=nil{t.Fatal(err)}
 if _,err=routedIdentity(old);err==nil{t.Fatal("oversized original accepted")}
}
