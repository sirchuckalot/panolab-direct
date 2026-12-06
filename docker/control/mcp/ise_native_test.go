package main

import (
 "context"
 "encoding/json"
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
  {"build_result",Out{"Artifact":"design.twr"},true,false},
  {"diagnose",Out{},true,false},
 }{
  if got:=nativeISEDispatch(tc.tool,tc.args,tc.configured);got!=tc.want{t.Fatalf("dispatch %v = %v",tc,got)}
 }
}

func TestNativeISEAuthenticatedIdentityProjection(t *testing.T){
 calls:=0
 digest:=strings.Repeat("a",64)
 server:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  calls++
  if r.URL.Path!="/mcp"||r.Method!="POST"||r.Header.Get("Authorization")!="Bearer "+nativeTestToken||
     r.Header.Get("MCP-Protocol-Version")!="2025-06-18"{t.Error("incorrect native HTTP request")}
  var req struct{Params struct{Name string;Arguments Out}}
  if err:=json.NewDecoder(r.Body).Decode(&req);err!=nil||req.Params.Name!="build_result"||
    req.Params.Arguments["job_id"]!=nativeTestJob||req.Params.Arguments["artifact"]!="design.twr:identity"{t.Error("incorrect native MCP request")}
  w.Header().Set("Content-Type","application/json")
  _=json.NewEncoder(w).Encode(Out{"jsonrpc":"2.0","id":1,"result":Out{"structuredContent":Out{
    "job_id":nativeTestJob,"state":"succeeded","exit_code":0,"profile":"ise14-implementation",
    "routed_sha256":Out{"design.ncd":digest,"design.pcf":digest,"design.twr":digest,"design.bit":digest},
    "chunk_base64":"private artifact","log_tail":"private log",
  },"content":[]any{}}})
 }))
 defer server.Close()
 p:=newNativeISEProxy(nativeTestToken)
 p.url=server.URL+"/mcp"
 got,err:=p.call(context.Background(),"build_result",Out{"ID":nativeTestJob,"Artifact":"design.twr:identity"})
 if err!=nil||got["ok"]!=true||!nativeIdentity(got["routed_sha256"]){t.Fatal("identity request rejected",err)}
 if got["chunk_base64"]!=nil||got["log_tail"]!=nil{t.Fatal("private content escaped")}
 if _,err=p.call(context.Background(),"build_result",Out{"ID":nativeTestJob,"Artifact":"design.bit"});err==nil{t.Fatal("raw artifact accepted")}
 if calls!=1{t.Fatal("invalid request reached worker")}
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
  "license_available":true,"ise_available":true,"profiles":[]any{"ise14-implementation","ise14-reference-timing","ise14-diagnostic-timing"},
  "timing_query_version":"q1"}
 got,err:=projectNativeISE("toolchain_info",Out{},data)
 if err!=nil||got["timing_query_version"]!="q1"{t.Fatal("query version unavailable",err)}
 delete(data,"timing_query_version")
 got,err=projectNativeISE("toolchain_info",Out{},data)
 if err!=nil||got["timing_query_version"]!=nil{t.Fatal("legacy worker misrepresented",err)}
}
