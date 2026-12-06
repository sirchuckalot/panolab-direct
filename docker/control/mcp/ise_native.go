package main

// Direct native ISE MCP transport. The internal credential is mounted by
// the owner-local recipe, never supplied by a remote request. The endpoint,
// tool names, argument forms and returned evidence are bounded here.
import (
 "bytes"
 "context"
 "encoding/json"
 "errors"
 "io"
 "mime"
 "net/http"
 "os"
 "regexp"
 "strings"
 "time"

 "github.com/modelcontextprotocol/go-sdk/mcp"
)

const (
 nativeLiteXImplementationProfile = "ise14-implementation-litex"
 nativeLiteXT2Profile = "ise14-implementation-litex-t2"
 nativeLiteXT3Profile = "ise14-implementation-litex-t3"
 nativeLiteXT4Profile = "ise14-implementation-litex-t4"
)

const nativeISEURL = "http://panolab-direct-ise14-worker-1:8765/mcp"
const nativeISESecret = "/run/secrets/ise-worker-token"
const nativeISEResponseLimit = 64 << 10
const nativeISEEvidenceLimit = 24000

var nativeISEID = regexp.MustCompile("^[0-9]{10,25}$")
var nativeISEDigest = regexp.MustCompile("^[a-f0-9]{64}$")
var nativeISEProject = regexp.MustCompile("^[A-Za-z][A-Za-z0-9_-]{0,63}$")
var nativeISETimingProject = regexp.MustCompile("^[0-9]{10,25}:(000|010|011|100|110|111)(:[a-f0-9]{64}){4}$")
var nativeISEQueryEnvelope = regexp.MustCompile("^[A-Za-z0-9_$<>\\[\\].()*/;=\\-]+$")
var nativeISEToken = regexp.MustCompile("^[A-Za-z0-9_-]{32,128}$")
var directISE *nativeISEProxy

type nativeISEProxy struct {
 url string
 token string
 client *http.Client
}

func newNativeISEProxy(token string) *nativeISEProxy {
 return &nativeISEProxy{url:nativeISEURL, token:token, client:&http.Client{
  Transport:&http.Transport{Proxy:nil, DisableCompression:true},
  Timeout:30*time.Second,
  CheckRedirect:func(*http.Request,[]*http.Request)error{return http.ErrUseLastResponse},
 }}
}

func loadNativeISEProxy() (*nativeISEProxy,error) {
 if os.Getenv("PANOLAB_ISE_NATIVE")!="1"{return nil,nil}
 info,err:=os.Lstat(nativeISESecret)
 if err!=nil||!info.Mode().IsRegular()||info.Mode().Perm()!=0600||info.Size()>130{
  return nil,errors.New("native ISE credential unavailable or unsafe")
 }
 raw,err:=os.ReadFile(nativeISESecret)
 token:=strings.TrimSpace(string(raw))
 if err!=nil||!nativeISEToken.MatchString(token){return nil,errors.New("native ISE credential invalid")}
 return newNativeISEProxy(token),nil
}

func nativeTimingRequest(tool string,args Out)bool{
 switch tool{
 case "build_start":
  return args["Profile"]=="ise14-reference-timing"||args["Profile"]=="ise14-diagnostic-timing"
 case "build_result":
  return args["Artifact"]=="design.twr:identity"||args["Artifact"]=="timing-evidence"
 }
 return false
}

func nativeISEDispatch(tool string,args Out,configured bool) bool {
 if nativeTimingRequest(tool,args){return true}
 if tool=="build_start" {
  switch args["Profile"] {
  case nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile:
   return true
  }
 }
 if !configured{return false}
 switch tool{
 case "toolchain_info","build_start","build_status","build_cancel":
  return true
 }
 return false
}

// There is no fallback after a native operation is selected. Older result
// projections and staging retain their existing owners until separately
// migrated and qualified; neither can execute the new timing profiles.
func callNativeISE(tool string,args Out)(*mcp.CallToolResult,Out,error){
 if directISE==nil{return nil,Out{"ok":false,"error":"NATIVE_ISE_NOT_CONFIGURED"},nil}
 if !beginEngineering(){return nil,Out{"ok":false,"error":"ENGINEERING_BUSY"},nil}
 defer endEngineering()
 if tool=="build_start" && singleTree{
  // Preserve the established lab-wide single-engineering-job admission.
  // This existing state check does not run TRACE or forward the new job.
  _,ready,err:=brokerRPC(Out{"action":"engineering_idle"})
  if err!=nil{return nil,Out{"ok":false,"error":"ENGINEERING_STATE_UNAVAILABLE"},nil}
  if ready["ok"]!=true{return nil,ready,nil}
 }
 data,err:=directISE.call(context.Background(),tool,args)
 if err!=nil{return nil,Out{"ok":false,"error":err.Error()},nil}
 return nil,data,nil
}

func nativeISEArguments(tool string,args Out)(Out,error){
 invalid:=errors.New("INVALID_NATIVE_ISE_ARGUMENTS")
 switch tool{
 case "toolchain_info":
  if len(args)==0{return Out{},nil}
 case "build_start":
  profile,pok:=args["Profile"].(string)
  project,jok:=args["Project"].(string)
  if len(args)!=2||!pok||!jok{return nil,invalid}
  switch profile{
  case "ise14-implementation",nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile:
   if !nativeISEProject.MatchString(project){return nil,invalid}
  case "ise14-reference-timing":
   if !nativeISETimingProject.MatchString(project){return nil,invalid}
  case "ise14-diagnostic-timing":
   parts:=strings.SplitN(project,":q1;",2)
   if !nativeISETimingProject.MatchString(parts[0]){return nil,invalid}
   // The native worker owns the semantic query grammar. The Manager
   // bounds the envelope and allows only data characters, not commands.
   if len(parts)==2&&(len(parts[1])==0||len(parts[1])>1197||!nativeISEQueryEnvelope.MatchString(parts[1])){return nil,invalid}
  default:return nil,invalid
  }
  return Out{"profile":profile,"project":project},nil
 case "build_status","build_cancel","build_result":
  id,ok:=args["ID"].(string)
  if !ok||!nativeISEID.MatchString(id){return nil,invalid}
  if tool=="build_result"{
   selector,ok:=args["Artifact"].(string)
   if len(args)!=2||!ok||(selector!="design.twr:identity"&&selector!="timing-evidence"){return nil,invalid}
   return Out{"job_id":id,"artifact":selector},nil
  }
  if len(args)==1{return Out{"job_id":id},nil}
 }
 return nil,invalid
}

func (p *nativeISEProxy) call(ctx context.Context,tool string,args Out)(Out,error){
 arguments,err:=nativeISEArguments(tool,args)
 if err!=nil{return nil,err}
 payload,err:=json.Marshal(Out{"jsonrpc":"2.0","id":1,"method":"tools/call",
  "params":Out{"name":tool,"arguments":arguments}})
 if err!=nil{return nil,errors.New("INVALID_NATIVE_ISE_ARGUMENTS")}
 req,err:=http.NewRequestWithContext(ctx,http.MethodPost,p.url,bytes.NewReader(payload))
 if err!=nil{return nil,errors.New("NATIVE_ISE_UNAVAILABLE")}
 req.Header.Set("Authorization","Bearer "+p.token)
 req.Header.Set("Content-Type","application/json")
 req.Header.Set("Accept","application/json, text/event-stream")
 req.Header.Set("MCP-Protocol-Version","2025-06-18")
 resp,err:=p.client.Do(req)
 if err!=nil{return nil,errors.New("NATIVE_ISE_UNAVAILABLE")}
 defer resp.Body.Close()
 if resp.StatusCode!=http.StatusOK{return nil,errors.New("NATIVE_ISE_UNAVAILABLE")}
 mediaType,_,err:=mime.ParseMediaType(resp.Header.Get("Content-Type"))
 if err!=nil||mediaType!="application/json"{return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")}
 raw,err:=io.ReadAll(io.LimitReader(resp.Body,nativeISEResponseLimit+1))
 if err!=nil||len(raw)>nativeISEResponseLimit||ctx.Err()!=nil{return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")}
 var reply struct{
  Version string `json:"jsonrpc"`
  ID int `json:"id"`
  Error json.RawMessage `json:"error"`
  Result *mcp.CallToolResult `json:"result"`
 }
 if json.Unmarshal(raw,&reply)!=nil||reply.Version!="2.0"||reply.ID!=1{
  return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")
 }
 if len(reply.Error)!=0||reply.Result==nil||reply.Result.IsError{
  return nil,errors.New("NATIVE_ISE_REJECTED")
 }
 if reply.Result.InputRequests!=nil{return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")}
 fields,ok:=reply.Result.StructuredContent.(map[string]any)
 if !ok{return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")}
 out,err:=projectNativeISE(tool,arguments,fields)
 if err!=nil{return nil,err}
 encoded,err:=json.Marshal(out)
 if err!=nil||len(encoded)>nativeISEEvidenceLimit||strings.Contains(string(encoded),p.token){
  return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")
 }
 return out,nil
}

func validNativeState(state any)bool{
 switch state{
 case "running","succeeded","failed","cancelled","interrupted":return true
 }
 return false
}
func validNativeExit(exit any,state any)bool{
 n,ok:=exit.(float64)
 return ok&&n>=-1&&n<2147483648&&n==float64(int64(n))&&(state!="succeeded"||n==0)
}
func nativeIdentity(data any)bool{
 m,ok:=data.(map[string]any)
 if !ok||len(m)!=4{return false}
 for _,name:=range []string{"design.ncd","design.pcf","design.twr","design.bit"}{
  v,ok:=m[name].(string)
  if !ok||!nativeISEDigest.MatchString(v){return false}
 }
 return true
}

// Only fixed worker failure categories may cross the Manager boundary.
func nativeTimingFailure(exit float64,state any)string{
 if state=="cancelled"{
  switch exit{case 26:return "EXECUTION_TIMEOUT";case 27:return "EXECUTION_CANCELLED"}
  return "UNCLASSIFIED_TIMING_FAILURE"
 }
 if state=="interrupted"{return "UNCLASSIFIED_TIMING_FAILURE"}
 if state!="failed"{return ""}
 switch exit{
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
func projectNativeISE(tool string,args,data Out)(Out,error){
 bad:=errors.New("INVALID_NATIVE_ISE_RESPONSE")
 out:=Out{"ok":true,"tool":tool}
 if tool=="toolchain_info"{
  if data["vendor"]!="Xilinx"||data["toolchain_version"]!="ISE 14.7"||data["programming_supported"]!=false{return nil,bad}
  available,aok:=data["license_available"].(bool)
  ise,iok:=data["ise_available"].(bool)
  if !aok||!iok{return nil,bad}
  proof,pok:=data["license_validation_job_id"].(string)
  validated:=available&&data["license_validated"]==true&&data["license_validation_status"]=="validated"&&pok&&nativeISEID.MatchString(proof)
  out["vendor"]="Xilinx";out["version"]="ISE 14.7";out["ise_available"]=ise
  out["license_available"]=available;out["license_validated"]=validated;out["programming_supported"]=false
  out["license_validation_status"]="not_yet_validated"
  if !available{out["license_validation_status"]="unavailable"}else if validated{out["license_validation_status"]="validated";out["license_validation_job_id"]=proof}
  profiles,ok:=data["profiles"].([]any)
  if !ok{return nil,bad}
  allowed:=[]string{}
  for _,v:=range profiles{
   switch v{case "ise14-implementation",nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile,"ise14-reference-timing","ise14-diagnostic-timing":allowed=append(allowed,v.(string));default:return nil,bad}
  }
  out["profiles"]=allowed
  if version,ok:=data["timing_query_version"].(string);ok&&version=="q1"{out["timing_query_version"]=version}
  return out,nil
 }
 id,ok:=data["job_id"].(string)
 state:=data["state"]
 if !ok||!nativeISEID.MatchString(id)||!validNativeState(state){return nil,bad}
 if tool!="build_start"&&id!=args["job_id"]{return nil,bad}
 out["job_id"]=id;out["state"]=state
 if tool=="build_start"{
  if state!="running"{return nil,bad}
  return out,nil
 }
 if !validNativeExit(data["exit_code"],state){return nil,bad}
 out["exit_code"]=data["exit_code"]
 if tool!="build_result"{return out,nil}
 if state!="succeeded"||data["exit_code"]!=float64(0){
  if args["artifact"]!="timing-evidence"||
     (data["profile"]!="ise14-reference-timing"&&data["profile"]!="ise14-diagnostic-timing")||
     data["timing_evidence"]!=nil||data["exit_code"].(float64)<=0{return nil,bad}
  reason:=nativeTimingFailure(data["exit_code"].(float64),state)
  if reason==""||data["timing_failure"]!=reason{return nil,bad}
  out["timing_failure"]=reason
  return out,nil
 }
 if data["timing_failure"]!=nil{return nil,bad}
 // The native worker's structured results are the authority. Never
 // expose raw chunks, logs, arbitrary metadata or the private request.
 switch args["artifact"]{
 case "design.twr:identity":
  switch data["profile"]{
  case "ise14-implementation":
  case nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile:
   out["profile"]=data["profile"]
  default:return nil,bad
  }
  if !nativeIdentity(data["routed_sha256"]){return nil,bad}
  out["routed_sha256"]=data["routed_sha256"]
 case "timing-evidence":
  e,ok:=data["timing_evidence"].(map[string]any)
  if !ok||e["job_id"]!=id||!nativeIdentity(e["original_sha256"]){return nil,bad}
  original,ok:=e["original_job_id"].(string)
  if !ok||!nativeISEID.MatchString(original)||original==id{return nil,bad}
  checker,ok:=e["checker_sha256"].(string)
  if !ok||!nativeISEDigest.MatchString(checker){return nil,bad}
  switch data["profile"]{
  case "ise14-reference-timing":
   if e["schema"]!="panolab-g2-reference-timing-v1"||(e["status"]!="REFERENCE_CHECK_PASS"&&e["status"]!="REVIEW_REQUIRED"){return nil,bad}
  case "ise14-diagnostic-timing":
   if e["schema"]!="panolab-ise-diagnostic-timing-v1"||e["status"]!="DIAGNOSTIC_ONLY"||e["coverage"]!="reported_samples_only"{return nil,bad}
  default:return nil,bad
  }
  out["timing_evidence"]=e
 default:return nil,bad
 }
 return out,nil
}
