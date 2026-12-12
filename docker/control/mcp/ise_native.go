package main

// Direct native ISE MCP transport. The internal credential is mounted by
// the owner-local recipe, never supplied by a remote request. The endpoint,
// tool names, argument forms and returned evidence are bounded here.
import (
 "bytes"
 "context"
 "encoding/json"
 "encoding/base64"
 "strconv"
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
 nativeBridgeProfile = "ise14-implementation-spi-bridge"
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
 transport, configured := os.LookupEnv("PANOLAB_ISE_NATIVE_TRANSPORT")
 if configured && transport != "unix" && transport != "http" {
  return nil, errors.New("invalid PANOLAB_ISE_NATIVE_TRANSPORT: expected unix or http")
 }
 if transport == "unix" { return newNativeISEUnixProxy(nativeISESocket),nil }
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

func nativeISEDispatch(tool string,args Out) bool {
 if nativeTimingRequest(tool,args)||nativeBridgeRequest(tool,args){return true}
 if tool=="build_start" {
  switch args["Profile"] {
  case nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile:
   return true
  }
 }
 switch tool{
 case "toolchain_info","build_start","build_status","build_cancel":
  return true
 }
 return false
}

// Apply native worker admission and bounded result validation.
func callNativeISE(tool string,args Out)(*mcp.CallToolResult,Out,error){
 if directISE==nil{return nil,Out{"ok":false,"error":"NATIVE_ISE_NOT_CONFIGURED"},nil}
 if !beginEngineering(){return nil,Out{"ok":false,"error":"ENGINEERING_BUSY"},nil}
 defer endEngineering()
 if tool=="build_start"{
  // Serialize admission with other engineering operations in Manager.
  _,ready,err:=engineeringAdmission()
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
  case nativeBridgeProfile:
   if !nativeBridgeProject.MatchString(project){return nil,invalid}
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
   if len(args)!=2||!ok{return nil,invalid}
   if selector=="design.twr:identity"||selector=="timing-evidence"||selector=="bridge-metadata"{return Out{"job_id":id,"artifact":selector},nil}
   if strings.HasPrefix(selector,"bridge-diagnostics:"){
    if !nativeBridgeDiagnosticStages[strings.TrimPrefix(selector,"bridge-diagnostics:")]{return nil,invalid}
    return Out{"job_id":id,"artifact":selector},nil
   }
   name,offset,ok:=parseNativeBridgeSelector(selector)
   if !ok{return nil,invalid}
   return Out{"job_id":id,"artifact":"bridge-file:"+name,"offset":offset},nil
  }
  if len(args)==1{return Out{"job_id":id},nil}
 }
 return nil,invalid
}

func (p *nativeISEProxy) call(ctx context.Context,tool string,args Out)(Out,error){
 arguments,err:=nativeISEArguments(tool,args)
 if err!=nil{return nil,err}
 fields,err:=p.rawCall(ctx,tool,arguments,nativeISEResponseLimit)
 if err!=nil{return nil,err}
 out,err:=projectNativeISE(tool,arguments,fields)
 if err!=nil{return nil,err}
 encoded,err:=json.Marshal(out)
 if err!=nil||len(encoded)>nativeISEEvidenceLimit||(p.token!=""&&strings.Contains(string(encoded),p.token)){
  return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")
 }
 return out,nil
}

func (p *nativeISEProxy) rawCall(ctx context.Context,tool string,arguments Out,limit int64)(Out,error){
 payload,err:=json.Marshal(Out{"jsonrpc":"2.0","id":1,"method":"tools/call",
  "params":Out{"name":tool,"arguments":arguments}})
 if err!=nil{return nil,errors.New("INVALID_NATIVE_ISE_ARGUMENTS")}
 req,err:=http.NewRequestWithContext(ctx,http.MethodPost,p.url,bytes.NewReader(payload))
 if err!=nil{return nil,errors.New("NATIVE_ISE_UNAVAILABLE")}
 if p.token!=""{req.Header.Set("Authorization","Bearer "+p.token)}
 req.Header.Set("Content-Type","application/json")
 req.Header.Set("Accept","application/json, text/event-stream")
 req.Header.Set("MCP-Protocol-Version","2025-06-18")
 resp,err:=p.client.Do(req)
 if err!=nil{return nil,errors.New("NATIVE_ISE_UNAVAILABLE")}
 defer resp.Body.Close()
 if resp.StatusCode!=http.StatusOK{return nil,errors.New("NATIVE_ISE_UNAVAILABLE")}
 mediaType,_,err:=mime.ParseMediaType(resp.Header.Get("Content-Type"))
 if err!=nil||mediaType!="application/json"{return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")}
 raw,err:=io.ReadAll(io.LimitReader(resp.Body,limit+1))
 if err!=nil||int64(len(raw))>limit||ctx.Err()!=nil{return nil,errors.New("INVALID_NATIVE_ISE_RESPONSE")}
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
 return fields,nil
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
   switch v{case "ise14-implementation",nativeLiteXImplementationProfile,nativeLiteXT2Profile,nativeLiteXT3Profile,nativeLiteXT4Profile,nativeBridgeProfile,"ise14-reference-timing","ise14-diagnostic-timing":allowed=append(allowed,v.(string));default:return nil,bad}
  }
  out["profiles"]=allowed
  if version,ok:=data["timing_query_version"].(string);ok&&version=="q1"{out["timing_query_version"]=version}
  bridgeAvailable:=false
  for _,profile:=range allowed{if profile==nativeBridgeProfile{bridgeAvailable=true}}
  if bridgeAvailable!=(data["bridge_artifact_version"]=="b1"){return nil,bad}
  if bridgeAvailable{out["bridge_artifact_version"]="b1"}
  if data["bridge_diagnostic_version"]!=nil{
   if !bridgeAvailable||data["bridge_diagnostic_version"]!="d1"{return nil,bad}
   out["bridge_diagnostic_version"]="d1"
  }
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
 if selector,ok:=args["artifact"].(string);ok&&strings.HasPrefix(selector,"bridge-diagnostics:"){
  return projectNativeBridgeDiagnostic(selector,data,out)
 }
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
 if selector,ok:=args["artifact"].(string);ok&&(selector=="bridge-metadata"||strings.HasPrefix(selector,"bridge-file:")){
  return projectNativeBridge(args,data,out)
 }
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

var nativeBridgeProject=regexp.MustCompile("^[A-Za-z][A-Za-z0-9_-]{0,44}-[a-f0-9]{12}$")
var nativeBridgeOffset=regexp.MustCompile("^(0|[1-9][0-9]{0,7})$")
const nativeBridgePage=8192
const nativeBridgeBitLimit=8<<20
var nativeBridgeReports=map[string]bool{"design.bgn":true,"design.twr":true,"design.pad":true,"design_pad.txt":true,"design_pad.csv":true,"design.par":true,"design_map.mrp":true}

func nativeBridgeRequest(tool string,args Out)bool{
 if tool=="build_start"{return args["Profile"]==nativeBridgeProfile}
 if tool=="build_result"{
  s,ok:=args["Artifact"].(string)
  return ok&&(s=="bridge-metadata"||strings.HasPrefix(s,"bridge-file:")||strings.HasPrefix(s,"bridge-diagnostics:"))
 }
 return false
}
func nativeBridgeLimit(name string)int64{
 if name=="design.bit"{return nativeBridgeBitLimit}
 if name=="design.bit.gz"{return nativeBridgeBitLimit+65536}
 if nativeBridgeReports[name]{return 1<<20}
 return 0
}
func parseNativeBridgeSelector(selector string)(string,int64,bool){
 parts:=strings.Split(selector,":")
 if len(parts)!=3||parts[0]!="bridge-file"||parts[1]=="design.bit"||nativeBridgeLimit(parts[1])==0||!nativeBridgeOffset.MatchString(parts[2]){return "",0,false}
 offset,err:=strconv.ParseInt(parts[2],10,64)
 if err!=nil||offset<0||offset>=nativeBridgeLimit(parts[1])||offset%nativeBridgePage!=0{return "",0,false}
 return parts[1],offset,true
}
func nativeBridgeMetadata(v any)(Out,bool){
 a,ok:=v.(map[string]any)
 if !ok{return nil,false}
 name,nok:=a["name"].(string)
 hash,hok:=a["sha256"].(string)
 size,sok:=a["bytes"].(float64)
 media,mok:=a["media_type"].(string)
 if !nok||!hok||!sok||!mok||!nativeISEDigest.MatchString(hash)||size<=0||size>float64(nativeBridgeLimit(name))||size!=float64(int64(size)){return nil,false}
 want:="text/plain"
 if name=="design.bit"{want="application/octet-stream"}else if name=="design.bit.gz"{want="application/gzip"}
 if media!=want{return nil,false}
 return Out{"name":name,"sha256":hash,"bytes":size,"media_type":media},true
}
func projectNativeBridge(args,data,out Out)(Out,error){
 bad:=errors.New("INVALID_NATIVE_ISE_RESPONSE")
 if data["profile"]!=nativeBridgeProfile||data["state"]!="succeeded"||data["exit_code"]!=float64(0){return nil,bad}
 source,sok:=data["bridge_source_sha256"].(string)
 project,pok:=data["project"].(string)
 if !sok||!nativeISEDigest.MatchString(source)||!pok||!nativeBridgeProject.MatchString(project)||!strings.HasSuffix(project,"-"+source[:12]){return nil,bad}
 entries,ok:=data["artifacts"].([]any)
 if !ok||len(entries)==0||len(entries)>len(nativeBridgeReports)+2{return nil,bad}
 artifacts:=[]Out{}
 seen:=map[string]bool{}
 for _,entry:=range entries{
  a,valid:=nativeBridgeMetadata(entry)
  if !valid{return nil,bad}
  name:=a["name"].(string)
  if seen[name]{return nil,bad}
  seen[name]=true
  artifacts=append(artifacts,a)
 }
 out["profile"]=nativeBridgeProfile
 out["project"]=project
 out["bridge_source_sha256"]=source
 out["artifacts"]=artifacts
 selector:=args["artifact"].(string)
 if selector=="bridge-metadata"{
  for _,name:=range []string{"design.bit","design.bit.gz","design.bgn","design.twr"}{if !seen[name]{return nil,bad}}
  if data["chunk_base64"]!=nil||data["next_offset"]!=nil||data["chunk_offset"]!=nil||data["chunk_eof"]!=nil{return nil,bad}
  return out,nil
 }
 name:=strings.TrimPrefix(selector,"bridge-file:")
 offset,ok:=args["offset"].(int64)
 if !ok||len(artifacts)!=1||!seen[name]||name=="design.bit"||offset<0||offset%nativeBridgePage!=0{return nil,bad}
 size:=int64(artifacts[0]["bytes"].(float64))
 if offset>=size{return nil,bad}
 end:=min(offset+nativeBridgePage,size)
 if start,exists:=data["chunk_offset"];(exists&&start!=float64(offset))||(!exists&&offset!=0){return nil,bad}
 if data["next_offset"]!=float64(end){return nil,bad}
 if eof,exists:=data["chunk_eof"];(exists&&eof!=(end==size))||(!exists&&end==size){return nil,bad}
 encoded,ok:=data["chunk_base64"].(string)
 if !ok||len(encoded)!=4*int((end-offset+2)/3){return nil,bad}
 raw,err:=base64.StdEncoding.Strict().DecodeString(encoded)
 if err!=nil||int64(len(raw))!=end-offset||base64.StdEncoding.EncodeToString(raw)!=encoded{return nil,bad}
 out["chunk_offset"]=offset
 out["next_offset"]=end
 out["chunk_eof"]=end==size
 out["chunk_base64"]=encoded
 return out,nil
}

var nativeBridgeDiagnosticStages=map[string]bool{"xst.log":true,"ngdbuild.log":true,"map.log":true,"par.log":true,"trce.log":true,"bitgen.log":true}
var nativeBridgeDiagnosticCategories=map[string]bool{"HDLCompiler":true,"Xst":true,"NgdBuild":true,"Map":true,"Par":true,"Route":true,"Place":true,"Timing":true,"PhysDesignRules":true,"Bitgen":true,"ConstraintSystem":true,"unclassified":true}
var nativeBridgeDiagnosticTerms=map[string]bool{"maxdelay":true,"timespec":true,"period":true,"tnm_net":true,"timegrp":true,"pads":true,"from":true,"to":true,"net":true,"constraint":true,"syntax":true,"not found":true,"does not exist":true,"not supported":true,"not allowed":true,"invalid":true,"unrecognized":true,"illegal":true,"cannot":true,"could not":true,"failed":true,"unknown":true,"unmatched":true,"no matching":true,"empty":true,"expected":true,"ignored":true,"error":true}
func diagnosticInteger(v any,max float64)(float64,bool){
 n,ok:=v.(float64)
 return n,ok&&n>=0&&n<=max&&n==float64(int64(n))
}
func projectNativeBridgeDiagnostic(selector string,data,out Out)(Out,error){
 bad:=errors.New("INVALID_NATIVE_ISE_RESPONSE")
 name:=strings.TrimPrefix(selector,"bridge-diagnostics:")
 if !nativeBridgeDiagnosticStages[name]||data["profile"]!=nativeBridgeProfile||data["state"]!="failed"{return nil,bad}
 exit,ok:=data["exit_code"].(float64)
 if !ok||exit<=0{return nil,bad}
 source,sok:=data["bridge_source_sha256"].(string)
 project,pok:=data["project"].(string)
 if !sok||!nativeISEDigest.MatchString(source)||!pok||!nativeBridgeProject.MatchString(project)||!strings.HasSuffix(project,"-"+source[:12]){return nil,bad}
 artifacts,ok:=data["artifacts"].([]any)
 if !ok||len(artifacts)!=1{return nil,bad}
 a,ok:=artifacts[0].(map[string]any)
 if !ok||a["name"]!=name||a["media_type"]!="text/plain"{return nil,bad}
 digest,ok:=a["sha256"].(string)
 size,sizeOK:=diagnosticInteger(a["bytes"],1<<20)
 if !ok||!nativeISEDigest.MatchString(digest)||!sizeOK||size==0{return nil,bad}
 e,ok:=data["bridge_diagnostics"].(map[string]any)
 if !ok{return nil,bad}
 count,countOK:=diagnosticInteger(e["error_count"],1<<20)
 truncated,tok:=e["truncated"].(bool)
 entries,rok:=e["records"].([]any)
 if !countOK||!tok||!rok||len(entries)>32||float64(len(entries))!=min(count,32)||truncated!=(count>32){return nil,bad}
 records:=[]Out{}
 for _,entry:=range entries{
  rec,ok:=entry.(map[string]any)
  if !ok{return nil,bad}
  category,cok:=rec["category"].(string)
  code,codeOK:=diagnosticInteger(rec["code"],999999)
  line,lineOK:=diagnosticInteger(rec["ucf_line"],9999999)
  terms,tok:=rec["terms"].([]any)
  if !cok||!nativeBridgeDiagnosticCategories[category]||!codeOK||!lineOK||!tok||len(terms)>len(nativeBridgeDiagnosticTerms)||(category=="unclassified"&&(code!=0||line!=0||len(terms)!=0)){return nil,bad}
  safe:=[]string{}
  seen:=map[string]bool{}
  for _,value:=range terms{
   term,ok:=value.(string)
   if !ok||!nativeBridgeDiagnosticTerms[term]||seen[term]{return nil,bad}
   seen[term]=true;safe=append(safe,term)
  }
  records=append(records,Out{"category":category,"code":code,"ucf_line":line,"terms":safe})
 }
 out["profile"]=nativeBridgeProfile;out["project"]=project;out["bridge_source_sha256"]=source
 out["artifacts"]=[]Out{{"name":name,"sha256":digest,"bytes":size,"media_type":"text/plain"}}
 out["bridge_diagnostics"]=Out{"error_count":count,"truncated":truncated,"records":records}
 return out,nil
}
