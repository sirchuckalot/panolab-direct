package main

import (
 "context"
 "encoding/json"
 "encoding/base64"
 "net/http"
 "net/http/httptest"
 "strings"
 "testing"
)

const nativeTestToken = "native-test-token-only-for-unit-testing"
const nativeTestJob = "1796431554275610893"

func TestNativeISEDispatchNoFallback(t *testing.T) {
 for _,tc:=range []struct{tool string;args Out;configured,want bool}{
  {"build_start",Out{"Profile":"ise14-reference-timing"},false,true},
  {"build_start",Out{"Profile":"ise14-diagnostic-timing"},true,true},
  {"build_result",Out{"Artifact":"design.twr:identity"},false,true},
  {"build_result",Out{"Artifact":"timing-evidence"},true,true},
  {"build_status",Out{},true,true},
  {"build_cancel",Out{},true,true},
  {"build_start",Out{"Profile":"ise14-implementation"},true,true},
  {"build_start",Out{"Profile":nativeLiteXImplementationProfile},false,true},
  {"build_start",Out{"Profile":nativeLiteXT2Profile},false,true},
  {"build_start",Out{"Profile":nativeLiteXT3Profile},false,true},
  {"build_start",Out{"Profile":nativeLiteXT4Profile},false,true},
  {"build_result",Out{"Artifact":"design.twr"},true,false},
  {"diagnose",Out{},true,false},
 }{
  if got:=nativeISEDispatch(tc.tool,tc.args,tc.configured);got!=tc.want{t.Fatalf("dispatch %v = %v",tc,got)}
 }
}

func TestNativeISEAuthenticatedIdentityProjection(t *testing.T){
 profiles:=[]string{"ise14-implementation",nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile}
 calls:=0
 digest:=strings.Repeat("a",64)
 server:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  profile:=profiles[calls]
  calls++
  if r.URL.Path!="/mcp"||r.Method!="POST"||r.Header.Get("Authorization")!="Bearer "+nativeTestToken||
     r.Header.Get("MCP-Protocol-Version")!="2025-06-18"{t.Error("incorrect native HTTP request")}
  var req struct{Params struct{Name string;Arguments Out}}
  if err:=json.NewDecoder(r.Body).Decode(&req);err!=nil||req.Params.Name!="build_result"||
    req.Params.Arguments["job_id"]!=nativeTestJob||req.Params.Arguments["artifact"]!="design.twr:identity"{t.Error("incorrect native MCP request")}
  w.Header().Set("Content-Type","application/json")
  _=json.NewEncoder(w).Encode(Out{"jsonrpc":"2.0","id":1,"result":Out{"structuredContent":Out{
    "job_id":nativeTestJob,"state":"succeeded","exit_code":0,"profile":profile,
    "routed_sha256":Out{"design.ncd":digest,"design.pcf":digest,"design.twr":digest,"design.bit":digest},
    "chunk_base64":"private artifact","log_tail":"private log",
  },"content":[]any{}}})
 }))
 defer server.Close()
 p:=newNativeISEProxy(nativeTestToken)
 p.url=server.URL+"/mcp"
 for _,profile:=range []any{nil,nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile}{
  got,err:=p.call(context.Background(),"build_result",Out{"ID":nativeTestJob,"Artifact":"design.twr:identity"})
  if err!=nil||got["ok"]!=true||got["profile"]!=profile||!nativeIdentity(got["routed_sha256"]){t.Fatal("identity request rejected",err)}
  if got["chunk_base64"]!=nil||got["log_tail"]!=nil{t.Fatal("private content escaped")}
 }
 if _,err:=p.call(context.Background(),"build_result",Out{"ID":nativeTestJob,"Artifact":"design.bit"});err==nil{t.Fatal("raw artifact accepted")}
 if calls!=len(profiles){t.Fatal("invalid request reached worker")}
}

func TestNativeImplementationAdmission(t *testing.T){
 for _,profile:=range []string{"ise14-implementation",nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile}{
  got,err:=nativeISEArguments("build_start",Out{"Profile":profile,"Project":"fixture"})
  if err!=nil||got["profile"]!=profile||got["project"]!="fixture"{t.Fatal("profile not forwarded",got,err)}
  for _,bad:=range []Out{
   {"Profile":profile,"Project":"../fixture"},
   {"Profile":profile,"Project":"fixture","Flags":"-w"},
   {"Profile":profile+"-custom","Project":"fixture"},
   {"Profile":profile,"Project":"fixture:t2"},
   {"Profile":"ise14-implementation-litex-t1","Project":"fixture"},
   {"Profile":"ise14-implementation-litex-t5","Project":"fixture"},
  }{
   if _,err:=nativeISEArguments("build_start",bad);err==nil{t.Fatal("accepted invalid build",bad)}
  }
 }
}

func TestNativeISEInvalidTimingRequestRejected(t *testing.T){
 good:=nativeTestJob+":011:"+strings.Repeat(strings.Repeat("a",64)+":",3)+strings.Repeat("a",64)
 if _,err:=nativeISEArguments("build_start",Out{"Profile":"ise14-diagnostic-timing","Project":good});err!=nil{t.Fatal(err)}
 for _,bad:=range []string{"../secret",strings.Replace(good,":011:",":001:",1),good+":extra"}{
  if _,err:=nativeISEArguments("build_start",Out{"Profile":"ise14-diagnostic-timing","Project":bad});err==nil{t.Fatal("accepted invalid timing selector")}
 }
 if _,err:=nativeISEArguments("shell",Out{});err==nil{t.Fatal("accepted arbitrary tool")}
}

func TestNativeISERejectsMismatchedResult(t *testing.T){
 if _,err:=projectNativeISE("build_status",Out{"job_id":nativeTestJob},Out{"job_id":"1796431554275610894","state":"succeeded","exit_code":float64(0)});err==nil{
  t.Fatal("accepted mismatched job")
 }
 if _,err:=projectNativeISE("build_status",Out{"job_id":nativeTestJob},Out{"job_id":nativeTestJob,"state":"succeeded","exit_code":float64(1)});err==nil{
  t.Fatal("accepted invalid terminal status")
 }
}

func TestNativeISEDoesNotFollowRedirect(t *testing.T){
 calls:=0
 target:=httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter,*http.Request){calls++}))
 defer target.Close()
 redirect:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){http.Redirect(w,r,target.URL,http.StatusTemporaryRedirect)}))
 defer redirect.Close()
 p:=newNativeISEProxy(nativeTestToken)
 p.url=redirect.URL
 if _,err:=p.call(context.Background(),"build_status",Out{"ID":nativeTestJob});err==nil||calls!=0{t.Fatal("redirect accepted")}
}

func TestNativeRuntimeTimingEnvelope(t *testing.T){
 base:=nativeTestJob+":011:"+strings.Repeat(strings.Repeat("a",64)+":",3)+strings.Repeat("a",64)
 query:=base+":q1;depth=32;kind=period;source=foo/ram<2>;destination=bar*;slack_max_ps=-1;offset=0;limit=4"
 got,err:=nativeISEArguments("build_start",Out{"Profile":"ise14-diagnostic-timing","Project":query})
 if err!=nil||got["project"]!=query{t.Fatal("runtime query not forwarded",err)}
 if _,err=nativeISEArguments("build_start",Out{"Profile":"ise14-reference-timing","Project":query});err==nil{t.Fatal("runtime query accepted for reference")}
 for _,bad:=range []string{base+":q1;",base+":q1;source=foo\nbar",base+":q1;source=foo bar",base+":q1;source=foo:bar",base+":q1;source="+strings.Repeat("a",1200)}{
  if _,err=nativeISEArguments("build_start",Out{"Profile":"ise14-diagnostic-timing","Project":bad});err==nil{t.Fatal("invalid envelope accepted")}
 }
}

func TestNativeQueryVersionDiscovery(t *testing.T){
 data:=Out{"vendor":"Xilinx","toolchain_version":"ISE 14.7","programming_supported":false,
  "license_available":true,"ise_available":true,"profiles":[]any{"ise14-implementation",nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile,"ise14-reference-timing","ise14-diagnostic-timing"},
  "timing_query_version":"q1"}
 got,err:=projectNativeISE("toolchain_info",Out{},data)
 if err!=nil||got["timing_query_version"]!="q1"{t.Fatal("query version unavailable",err)}
 if profiles,ok:=got["profiles"].([]string);!ok||len(profiles)!=7||profiles[2]!=nativeLiteXT2Profile||profiles[3]!=nativeLiteXT3Profile||profiles[4]!=nativeLiteXT4Profile{t.Fatal("missing LiteX capability",got)}
 delete(data,"timing_query_version")
 got,err=projectNativeISE("toolchain_info",Out{},data)
 if err!=nil||got["timing_query_version"]!=nil{t.Fatal("legacy worker misrepresented",err)}
 data["profiles"]=append(data["profiles"].([]any),"ise14-implementation-litex-t5")
 if _,err=projectNativeISE("toolchain_info",Out{},data);err==nil{t.Fatal("unapproved capability accepted")}
}

func TestNativeTimingFailureProjection(t *testing.T){
 args:=Out{"job_id":nativeTestJob,"artifact":"timing-evidence"}
 for _,tc:=range []struct{exit float64;state,reason string}{
  {20,"failed","TRACE_FILE_LIMIT_EXCEEDED"},{21,"failed","REPORT_LIMIT_EXCEEDED"},
  {22,"failed","TRACE_EXECUTION_FAILED"},{23,"failed","REPORT_PARSE_FAILED"},
  {24,"failed","ARTIFACT_IDENTITY_MISMATCH"},{25,"failed","EVIDENCE_LIMIT_EXCEEDED"},
  {26,"cancelled","EXECUTION_TIMEOUT"},{27,"cancelled","EXECUTION_CANCELLED"},
  {29,"failed","EVIDENCE_VALIDATION_FAILED"},{1,"failed","UNCLASSIFIED_TIMING_FAILURE"},
  {125,"interrupted","UNCLASSIFIED_TIMING_FAILURE"},
 }{
  data:=Out{"job_id":nativeTestJob,"state":tc.state,"exit_code":tc.exit,
   "profile":"ise14-diagnostic-timing","timing_failure":tc.reason,
   "log_tail":"private log","project":"private selector","chunk_base64":"private artifact"}
  got,err:=projectNativeISE("build_result",args,data)
  if err!=nil||got["ok"]!=true||got["timing_failure"]!=tc.reason||
     got["timing_evidence"]!=nil||got["log_tail"]!=nil||got["project"]!=nil||got["chunk_base64"]!=nil{
   t.Fatal("failure projection rejected or leaked",tc,got,err)
  }
  data["timing_failure"]="/private/arbitrary error"
  if _,err=projectNativeISE("build_result",args,data);err==nil{t.Fatal("accepted arbitrary reason")}
  data["timing_failure"]=tc.reason
  data["timing_evidence"]=Out{"status":"DIAGNOSTIC_ONLY"}
  if _,err=projectNativeISE("build_result",args,data);err==nil{t.Fatal("accepted failure evidence")}
  delete(data,"timing_evidence")
  data["profile"]="ise14-implementation"
  if _,err=projectNativeISE("build_result",args,data);err==nil{t.Fatal("accepted non-timing failure")}
 }
}

func TestNativeBridgeAdmission(t *testing.T){
 project:="bridge-aaaaaaaaaaaa"
 args:=Out{"Profile":nativeBridgeProfile,"Project":project}
 if !nativeISEDispatch("build_start",args,false){t.Fatal("bridge dispatch fallback")}
 if got,err:=nativeISEArguments("build_start",args);err!=nil||got["project"]!=project||got["profile"]!=nativeBridgeProfile{t.Fatal("bridge admission",got,err)}
 for _,bad:=range []Out{
  {"Profile":nativeBridgeProfile,"Project":"unstaged"},
  {"Profile":nativeBridgeProfile,"Project":"../bridge-aaaaaaaaaaaa"},
  {"Profile":nativeBridgeProfile,"Project":project,"Flags":"-g UnusedPin:Pullup"},
  {"Profile":nativeBridgeProfile+"-custom","Project":project},
 }{if _,err:=nativeISEArguments("build_start",bad);err==nil{t.Fatal("unsafe build admitted",bad)}}
 for _,selector:=range []string{"bridge-metadata","bridge-file:design.bit.gz:0","bridge-file:design.bgn:8192"}{
  args:=Out{"ID":nativeTestJob,"Artifact":selector}
  if !nativeISEDispatch("build_result",args,false){t.Fatal("bridge export fallback")}
  if _,err:=nativeISEArguments("build_result",args);err!=nil{t.Fatal("valid export rejected",selector,err)}
 }
 for _,selector:=range []string{"bridge-file:design.bit:0","bridge-file:bitgen.log:0","bridge-file:../../license:0","bridge-file:design.bgn:-8192","bridge-file:design.bgn:1","bridge-file:design.bgn:1048576","bridge-file:design.bgn:0000","bridge-file:design.bgn:0:extra"}{
  args:=Out{"ID":nativeTestJob,"Artifact":selector}
  if !nativeISEDispatch("build_result",args,false){t.Fatal("unsafe selector escaped native route")}
  if _,err:=nativeISEArguments("build_result",args);err==nil{t.Fatal("unsafe selector accepted",selector)}
 }
}
func TestNativeBridgeProjection(t *testing.T){
 digest:=strings.Repeat("a",64)
 project:="bridge-"+digest[:12]
 artifact:=func(name,media string,size float64)map[string]any{
  return map[string]any{"name":name,"sha256":digest,"bytes":size,"media_type":media}
 }
 metadata:=[]any{
  artifact("design.bit","application/octet-stream",1000000),
  artifact("design.bit.gz","application/gzip",8195),
  artifact("design.bgn","text/plain",3000),
  artifact("design.twr","text/plain",1024),
 }
 data:=Out{"job_id":nativeTestJob,"state":"succeeded","exit_code":float64(0),"project":project,
  "profile":nativeBridgeProfile,"bridge_source_sha256":digest,"artifacts":metadata,"log_tail":"private log"}
 args:=Out{"job_id":nativeTestJob,"artifact":"bridge-metadata"}
 got,err:=projectNativeISE("build_result",args,data)
 if err!=nil||got["bridge_source_sha256"]!=digest||got["log_tail"]!=nil{t.Fatal("metadata invalid",got,err)}
 data["artifacts"]=metadata[:3]
 if _,err=projectNativeISE("build_result",args,data);err==nil{t.Fatal("missing required report accepted")}
 data["artifacts"]=metadata
 data["profile"]="ise14-implementation"
 if _,err=projectNativeISE("build_result",args,data);err==nil{t.Fatal("ordinary profile export accepted")}
 data["profile"]=nativeBridgeProfile
 data["project"]="bridge-bbbbbbbbbbbb"
 if _,err=projectNativeISE("build_result",args,data);err==nil{t.Fatal("wrong source identity accepted")}
 data["project"]=project
 data["artifacts"]=[]any{metadata[1]}
 args=Out{"job_id":nativeTestJob,"artifact":"bridge-file:design.bit.gz","offset":int64(8192)}
 data["chunk_offset"]=float64(8192);data["next_offset"]=float64(8195);data["chunk_eof"]=true
 data["chunk_base64"]=base64.StdEncoding.EncodeToString([]byte{1,2,3})
 got,err=projectNativeISE("build_result",args,data)
 if err!=nil||got["chunk_base64"]!="AQID"||got["log_tail"]!=nil{t.Fatal("valid page rejected",got,err)}
 for _,bad:=range []struct{key string;value any}{
  {"chunk_base64","AAAAAA=="},{"chunk_base64","!!!!"},{"chunk_offset",float64(0)},
  {"next_offset",float64(8194)},{"chunk_eof",false},{"job_id","1796431554275610894"},
 }{
  old:=data[bad.key];data[bad.key]=bad.value
  if _,err=projectNativeISE("build_result",args,data);err==nil{t.Fatal("bad page accepted",bad)}
  data[bad.key]=old
 }
 data["artifacts"]=[]any{artifact("design.bgn","text/plain",8195)}
 if _,err=projectNativeISE("build_result",args,data);err==nil{t.Fatal("wrong artifact accepted")}
}

func TestNativeBridgeCapabilityDiscovery(t *testing.T){
 data:=Out{"vendor":"Xilinx","toolchain_version":"ISE 14.7","programming_supported":false,
  "license_available":true,"ise_available":true,
  "profiles":[]any{"ise14-implementation",nativeBridgeProfile},"bridge_artifact_version":"b1"}
 got,err:=projectNativeISE("toolchain_info",Out{},data)
 if err!=nil||got["bridge_artifact_version"]!="b1"||got["bridge_diagnostic_version"]!=nil{t.Fatal("bridge capability missing or invented",err)}
 data["bridge_diagnostic_version"]="d1"
 got,err=projectNativeISE("toolchain_info",Out{},data)
 if err!=nil||got["bridge_diagnostic_version"]!="d1"{t.Fatal("diagnostic capability missing",err)}
 data["bridge_diagnostic_version"]="arbitrary"
 if _,err=projectNativeISE("toolchain_info",Out{},data);err==nil{t.Fatal("unsupported diagnostic version accepted")}
 delete(data,"bridge_diagnostic_version")
 delete(data,"bridge_artifact_version")
 if _,err=projectNativeISE("toolchain_info",Out{},data);err==nil{t.Fatal("unversioned bridge advertised")}
 data["profiles"]=[]any{"ise14-implementation"}
 data["bridge_artifact_version"]="b1"
 if _,err=projectNativeISE("toolchain_info",Out{},data);err==nil{t.Fatal("export without bridge profile advertised")}
}

func TestNativeBridgeFailedDiagnostic(t *testing.T){
 selector:="bridge-diagnostics:ngdbuild.log"
 args:=Out{"ID":nativeTestJob,"Artifact":selector}
 if !nativeISEDispatch("build_result",args,false){t.Fatal("diagnostic fallback")}
 request,err:=nativeISEArguments("build_result",args)
 if err!=nil||request["artifact"]!=selector{t.Fatal("diagnostic admission",err)}
 for _,bad:=range []string{"bridge-diagnostics:../license","bridge-diagnostics:design.bit","bridge-diagnostics:ngdbuild.log:0"}{
  args:=Out{"ID":nativeTestJob,"Artifact":bad}
  if !nativeISEDispatch("build_result",args,false){t.Fatal("unsafe diagnostic fallback")}
  if _,err:=nativeISEArguments("build_result",args);err==nil{t.Fatal("unsafe diagnostic admitted")}
 }
 digest:=strings.Repeat("a",64)
 rec:=map[string]any{"category":"ConstraintSystem","code":float64(59),"ucf_line":float64(16),"terms":[]any{"maxdelay","not found"},"private":"must not be forwarded"}
 evidence:=map[string]any{"error_count":float64(1),"truncated":false,"records":[]any{rec}}
 artifact:=map[string]any{"name":"ngdbuild.log","sha256":digest,"bytes":float64(1569),"media_type":"text/plain","private":"must not be forwarded"}
 data:=Out{"job_id":nativeTestJob,"state":"failed","exit_code":float64(2),"project":"bridge-"+digest[:12],"profile":nativeBridgeProfile,"bridge_source_sha256":digest,
  "artifacts":[]any{artifact},"bridge_diagnostics":evidence,"log_tail":"private raw log","chunk_base64":"private raw bytes"}
 got,err:=projectNativeISE("build_result",request,data)
 if err!=nil{t.Fatal("valid diagnostic rejected",err)}
 raw,_:=json.Marshal(got)
 if strings.Contains(string(raw),"private")||strings.Contains(string(raw),"chunk_base64")||got["state"]!="failed"{t.Fatal("invalid projection",got)}
 for _,bad:=range []struct{key string;value any}{
  {"state","running"},{"state","succeeded"},{"exit_code",float64(0)},{"profile","ise14-implementation"},{"project","bridge-bbbbbbbbbbbb"},{"job_id","1796431554275610894"},
 }{
  old:=data[bad.key];data[bad.key]=bad.value
  if _,err:=projectNativeISE("build_result",request,data);err==nil{t.Fatal("invalid diagnostic identity",bad)}
  data[bad.key]=old
 }
 for _,bad:=range []struct{key string;value any}{
  {"category","Security"},{"terms",[]any{"/private/license"}},{"terms",[]any{"net","net"}},{"code",float64(-1)},{"ucf_line",float64(1.5)},
 }{
  old:=rec[bad.key];rec[bad.key]=bad.value
  if _,err:=projectNativeISE("build_result",request,data);err==nil{t.Fatal("invalid diagnostic record",bad)}
  rec[bad.key]=old
 }
 artifact["name"]="bitgen.log"
 if _,err:=projectNativeISE("build_result",request,data);err==nil{t.Fatal("wrong stage accepted")}
 artifact["name"]="ngdbuild.log"
 evidence["error_count"]=float64(2)
 if _,err:=projectNativeISE("build_result",request,data);err==nil{t.Fatal("incomplete record count accepted")}
}
