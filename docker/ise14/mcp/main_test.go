package main

import (
 "context"
 "compress/gzip"
 "io"
 "errors"
 "encoding/base64"
 "encoding/json"
 "bytes"
 "os"
 "path/filepath"
 "reflect"
 "strings"
 "testing"
)

func TestBuildRejectsUnapprovedProfile(t *testing.T) {
 for _,profile:=range []string{"shell","ise14-implementation-litex-t1","ise14-implementation-litex-t5",litexT2Profile+" -w"}{
  _,_,err:=start(context.Background(),nil,StartInput{Profile:profile,Project:"counter"})
  if err==nil || !strings.Contains(err.Error(),"unsupported build profile"){t.Fatalf("%s: unexpected error: %v",profile,err)}
 }
}
func TestProjectNamesStayInsideApprovedRoot(t *testing.T) {
 for _,profile:=range []string{implementationProfile,litexImplementationProfile,litexT2Profile,litexT3Profile,litexT4Profile}{
  _,_,err:=start(context.Background(),nil,StartInput{Profile:profile,Project:"../counter"})
  if err==nil||err.Error()!="invalid project ID"{t.Fatalf("%s: unexpected admission result: %v",profile,err)}
 }
 for _,id:=range []string{"","../etc","/tmp/demo","counter;rm -rf /","bad name","counter:t2"}{
  if _,_,err:=loadProject(id);err==nil{t.Errorf("accepted unsafe project name %q",id)}
 }
}
func TestPrepareBuildFilesNoVendorExecution(t *testing.T) {
 dir:=t.TempDir();base:=filepath.Join(dir,"project");out:=filepath.Join(dir,"out")
 if err:=os.Mkdir(base,0700);err!=nil{t.Fatal(err)}
 if err:=os.Mkdir(out,0700);err!=nil{t.Fatal(err)}
 if err:=os.WriteFile(filepath.Join(base,"counter.v"),[]byte("module counter_top(); endmodule\n"),0600);err!=nil{t.Fatal(err)}
 p:=projectSpec{Top:"counter_top",Part:"xc6slx150-fgg484-2",Verilog:[]string{"counter.v"}}
 for _,tc:=range []struct{profile,want string}{
  {implementationProfile,"run\n-ifn design.prj\n-ifmt mixed\n-ofn design\n-ofmt NGC\n-p xc6slx150-fgg484-2\n-top counter_top\n-opt_mode Speed\n-opt_level 1\n"},
  {litexImplementationProfile,"run\n-ifn design.prj\n-top counter_top\n-ifmt MIXED\n-use_new_parser yes\n-opt_mode SPEED\n-register_balancing yes\n-ofn design.ngc\n-p xc6slx150-fgg484-2\n"},
  {litexT2Profile,"run\n-ifn design.prj\n-top counter_top\n-ifmt MIXED\n-use_new_parser yes\n-opt_mode SPEED\n-register_balancing yes\n-ofn design.ngc\n-p xc6slx150-fgg484-2\n"},
  {litexT3Profile,"run\n-ifn design.prj\n-top counter_top\n-ifmt MIXED\n-use_new_parser yes\n-opt_mode SPEED\n-register_balancing yes\n-ofn design.ngc\n-p xc6slx150-fgg484-2\n"},
  {litexT4Profile,"run\n-ifn design.prj\n-top counter_top\n-ifmt MIXED\n-use_new_parser yes\n-opt_mode SPEED\n-register_balancing yes\n-ofn design.ngc\n-p xc6slx150-fgg484-2\n"},
 }{
  if err:=prepare(out,base,p,tc.profile);err!=nil{t.Fatal(err)}
  raw,err:=os.ReadFile(filepath.Join(out,"design.xst"))
  if err!=nil||string(raw)!=tc.want{t.Fatalf("%s: incorrect XST text: %q (%v)",tc.profile,raw,err)}
 }
}
func TestRejectUnknownJobIDs(t *testing.T){
 for _,id:=range []string{"","../../etc","12;rm -rf /","123abc","999999999999999999"}{
  if _,err:=lookup(id);err==nil{t.Errorf("accepted ID %q",id)}
 }
}

func TestPersistedResultsSurviveWorkerRestartAndStreamChunks(t *testing.T){
 oldRoot:=root
 root=filepath.Join(t.TempDir(),"jobs")
 defer func(){root=oldRoot}()
 jobs.Lock();oldItems:=jobs.items;jobs.items=map[string]*job{};jobs.Unlock()
 defer func(){jobs.Lock();jobs.items=oldItems;jobs.Unlock()}()
 j:=&job{id:"123456",state:"succeeded",exit:0,project:"counter",profile:"ise14-implementation"}
 if err:=persistJob(j);err!=nil{t.Fatal(err)}
 payload:=bytes.Repeat([]byte("bitstream-data-"),10000)
 artifact:=filepath.Join(root,j.id,"design.bit")
 if err:=os.WriteFile(artifact,payload,0600);err!=nil{t.Fatal(err)}
 restored,err:=lookup(j.id)
 if err!=nil||restored.state!="succeeded"{t.Fatalf("restart restore failed: %v, %+v",err,restored)}
 var rebuilt []byte
 offset:=int64(0)
 for i:=0;i<10;i++{
  _,res,err:=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"design.bit",Offset:offset})
  if err!=nil{t.Fatal(err)}
  decoded,err:=base64.StdEncoding.DecodeString(res.ChunkBase64);if err!=nil{t.Fatal(err)}
  rebuilt=append(rebuilt,decoded...)
  offset=res.NextOffset
  if res.ChunkEOF{break}
 }
 if !bytes.Equal(rebuilt,payload){t.Fatal("artifact bytes lost during chunk transfer")}
 if _,_,err=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"../../etc/passwd"});err==nil{
  t.Fatal("accepted unsafe artifact filename")
 }
 if _,_,err=result(context.Background(),nil,JobInput{ID:j.id,Artifact:"design.bit",Offset:-1});err==nil{
  t.Fatal("accepted negative offset")
 }
}
func TestRestartMarksIncompleteJobInterrupted(t *testing.T){
 oldRoot:=root;root=filepath.Join(t.TempDir(),"jobs");defer func(){root=oldRoot}()
 jobs.Lock();oldItems:=jobs.items;jobs.items=map[string]*job{};jobs.Unlock()
 defer func(){jobs.Lock();jobs.items=oldItems;jobs.Unlock()}()
 j:=&job{id:"987654",state:"running",exit:-1,project:"counter",profile:"ise14-implementation"}
 if err:=persistJob(j);err!=nil{t.Fatal(err)}
 restored,err:=lookup(j.id)
 if err!=nil||restored.state!="interrupted"||restored.exit!=125{t.Fatalf("unexpected recovery: %v %+v",err,restored)}
}
func TestRejectSymlinkProjectInputs(t *testing.T){
 oldProjects:=projectsRoot;projectsRoot=t.TempDir();defer func(){projectsRoot=oldProjects}()
 base:=filepath.Join(projectsRoot,"counter")
 if err:=os.Mkdir(base,0700);err!=nil{t.Fatal(err)}
 if err:=os.WriteFile(filepath.Join(base,"build.json"),[]byte(`{"top":"counter_top","part":"xc6slx150-fgg484-2","verilog":["counter.v"],"ucf":""}`),0600);err!=nil{t.Fatal(err)}
 external:=filepath.Join(t.TempDir(),"hidden.v")
 if err:=os.WriteFile(external,[]byte("module hidden(); endmodule"),0600);err!=nil{t.Fatal(err)}
 if err:=os.Symlink(external,filepath.Join(base,"counter.v"));err!=nil{t.Fatal(err)}
 if _,_,err:=loadProject("counter");err==nil{t.Fatal("accepted symlink into external source tree")}
 if err:=os.Remove(filepath.Join(base,"counter.v"));err!=nil{t.Fatal(err)}
 if err:=os.WriteFile(filepath.Join(base,"counter.v"),[]byte("module counter_top(); endmodule"),0600);err!=nil{t.Fatal(err)}
 if _,_,err:=loadProject("counter");err!=nil{t.Fatalf("valid regular source rejected: %v",err)}
}

func TestSimulatedSixStageISEPipelineAndUCF(t *testing.T){
 dir:=t.TempDir()
 p:=projectSpec{Part:"xc6slx150-fgg484-2",Top:"counter_top",UCF:"board.ucf"}
 for _,tc:=range []struct{profile string; mapArgs,parArgs []string}{
  {implementationProfile,
   []string{"map","-w","-p",p.Part,"-o","design_map.ncd","design.ngd","design.pcf"},
   []string{"par","-w","design_map.ncd","design.ncd","design.pcf"}},
  {litexImplementationProfile,
   []string{"map","-ol","high","-w","-p",p.Part,"-o","design_map.ncd","design.ngd","design.pcf"},
   []string{"par","-ol","high","-w","design_map.ncd","design.ncd","design.pcf"}},
  {litexT2Profile,
   []string{"map","-ol","high","-w","-t","2","-p",p.Part,"-o","design_map.ncd","design.ngd","design.pcf"},
   []string{"par","-ol","high","-w","design_map.ncd","design.ncd","design.pcf"}},
  {litexT3Profile,
   []string{"map","-ol","high","-w","-t","3","-p",p.Part,"-o","design_map.ncd","design.ngd","design.pcf"},
   []string{"par","-ol","high","-w","design_map.ncd","design.ncd","design.pcf"}},
  {litexT4Profile,
   []string{"map","-ol","high","-w","-t","4","-p",p.Part,"-o","design_map.ncd","design.ngd","design.pcf"},
   []string{"par","-ol","high","-w","design_map.ncd","design.ncd","design.pcf"}},
 }{
  var got [][]string
  fake:=func(ctx context.Context,location,stage string,args ...string)error{
   got=append(got,append([]string{stage},args...))
   if stage=="bitgen"{
    return os.WriteFile(filepath.Join(location,"design.bit"),[]byte("synthetic bitstream"),0600)
   }
   return nil
  }
  if err:=runBuildWith(context.Background(),dir,p,tc.profile,fake);err!=nil{t.Fatal(err)}
  want:=[][]string{
   {"xst","-ifn","design.xst","-ofn","design.syr"},
   {"ngdbuild","-p",p.Part,"-uc","design.ucf","design.ngc","design.ngd"},
   tc.mapArgs,tc.parArgs,
   {"trce","-v","3","design.ncd","-o","design.twr","design.pcf"},
   {"bitgen","-w","design.ncd","design.bit"},
  }
  if !reflect.DeepEqual(got,want){t.Fatalf("%s: stage argv = %v, want %v",tc.profile,got,want)}
 }
}
func TestSimulatedISEPipelineStopsOnFailure(t *testing.T){
 dir:=t.TempDir()
 var called []string
 fake:=func(ctx context.Context,location,stage string,args ...string)error{
  called=append(called,stage)
  if stage=="map"{return errors.New("synthetic MAP failure")}
  return nil
 }
 err:=runBuildWith(context.Background(),dir,projectSpec{Part:"xc6slx150-fgg484-2"},implementationProfile,fake)
 if err==nil||!strings.Contains(err.Error(),"map"){t.Fatalf("missing MAP failure: %v",err)}
 if strings.Join(called,",")!="xst,ngdbuild,map"{t.Fatalf("later stages executed after failure: %v",called)}
 if _,err:=os.Stat(filepath.Join(dir,"design.bit"));!os.IsNotExist(err){t.Fatal("fake bitstream unexpectedly present")}
}

func TestVendorExecutableUsesPinnedAbsoluteISEBinaryOnly(t *testing.T){
 for _,name:=range []string{"xst","ngdbuild","map","par","trce","bitgen"}{
  got,err:=vendorExecutable(name)
  expected:=filepath.Join("/opt/Xilinx/14.7/ISE_DS/ISE/bin/lin64",name)
  if err!=nil||got!=expected{t.Fatalf("stage %q: got %q, err=%v",name,got,err)}
 }
 for _,name:=range []string{"../xst","/bin/sh","bash","xst -h",""}{
  if _,err:=vendorExecutable(name);err==nil{t.Errorf("accepted unsafe vendor executable %q",name)}
 }
}

func TestTimingReportPagesFitProjectionAndRestoreExactBytes(t *testing.T) {
 oldRoot := root
 root = t.TempDir()
 t.Cleanup(func() { root = oldRoot })
 j := &job{id: "1795652101955866441", state: "succeeded", project: "counter", profile: "ise14-implementation"}
 if err := persistJob(j); err != nil { t.Fatal(err) }
 t.Cleanup(func() {
  jobs.Lock()
  delete(jobs.items, j.id)
  jobs.Unlock()
 })
 payload := bytes.Repeat([]byte("R"), 71042)
 if err := os.WriteFile(filepath.Join(root, j.id, "design.twr"), payload, 0600); err != nil { t.Fatal(err) }
 var rebuilt []byte
 for offset := int64(0); offset < int64(len(payload)); {
  _, page, err := result(context.Background(), nil, JobInput{ID: j.id, Artifact: "design.twr", Offset: offset})
  if err != nil { t.Fatal(err) }
  raw, err := json.Marshal(page)
  if err != nil || len(raw) >= 24000 { t.Fatalf("unsafe page size: %d (%v)", len(raw), err) }
  fragment, err := base64.StdEncoding.DecodeString(page.ChunkBase64)
  want := min(8192, len(payload)-int(offset))
  if err != nil || len(fragment) != want || page.ChunkOffset != offset ||
   page.NextOffset != offset+int64(want) || page.ChunkEOF != (page.NextOffset == int64(len(payload))) {
   t.Fatalf("invalid page at offset %d: %v", offset, err)
  }
  rebuilt = append(rebuilt, fragment...)
  offset = page.NextOffset
 }
 if !bytes.Equal(rebuilt, payload) { t.Fatal("timing report changed in transfer") }
}

func TestLicenseProofRequiresCurrentSuccessfulPersistedBuild(t *testing.T) {
 oldRoot := root
 root = t.TempDir()
 t.Cleanup(func() { root = oldRoot })
 reset := func() {
  jobs.Lock()
  defer jobs.Unlock()
  jobs.license = licenseIdentity{}
  jobs.licenseGeneration = 0
  jobs.licenseJob = ""
 }
 reset()
 t.Cleanup(reset)
 path := filepath.Join(t.TempDir(), "test-license")
 t.Setenv("XILINXD_LICENSE_FILE", path)
 writeLicense := func(content string) {
  t.Helper()
  if err := os.WriteFile(path, []byte(content), 0600); err != nil { t.Fatal(err) }
 }
 expect := func(status, id string) {
  t.Helper()
  _, got, err := toolchain(context.Background(), nil, Empty{})
  if err != nil || got.ToolchainVersion != "ISE 14.7" ||
   got.License != (status != "unavailable") || got.LicenseValidated != (id != "") ||
   got.LicenseValidationStatus != status || got.LicenseValidationJob != id {
   t.Fatalf("license status = %+v, %v", got, err)
  }
 }
 generation := func() uint64 {
  jobs.Lock()
  defer jobs.Unlock()
  if !observeLicenseLocked() { t.Fatal("test license unavailable") }
  return jobs.licenseGeneration
 }
 complete := func(ctx context.Context, id string, rc int, gen uint64) {
  t.Helper()
  finishJob(ctx, &job{id: id, state: "running", profile: litexImplementationProfile}, rc, true, gen)
 }
 ctx := context.Background()
 expect("unavailable", "")
 writeLicense("synthetic fixture A")
 expect("not_yet_validated", "")
 initial := generation()
 complete(ctx, "1000000001", 1, initial)
 expect("not_yet_validated", "")
 cancelled, cancelJob := context.WithCancel(ctx)
 cancelJob()
 complete(cancelled, "1000000002", 0, initial)
 expect("not_yet_validated", "")
 if err := os.WriteFile(filepath.Join(root, "1000000003"), nil, 0600); err != nil { t.Fatal(err) }
 complete(ctx, "1000000003", 0, initial)
 expect("not_yet_validated", "")
 writeLicense("synthetic fixture B")
 complete(ctx, "1000000004", 0, initial)
 expect("not_yet_validated", "")
 current := generation()
 complete(ctx, "1000000005", 0, current)
 expect("validated", "1000000005")
 complete(ctx, "1000000006", 1, current)
 expect("validated", "1000000005")
 reset()
 if j, err := lookup("1000000005"); err != nil || j.state != "succeeded" || j.profile != litexImplementationProfile {
  t.Fatalf("successful job was not persisted: %v", err)
 }
 t.Cleanup(func() {
  jobs.Lock()
  delete(jobs.items, "1000000005")
  jobs.Unlock()
 })
 expect("not_yet_validated", "")
 complete(ctx, "1000000007", 0, generation())
 expect("validated", "1000000007")
 if err := os.Remove(path); err != nil { t.Fatal(err) }
 expect("unavailable", "")
 writeLicense("synthetic fixture B")
 expect("not_yet_validated", "")
}

func TestMemoryInitManifestAndPrepare(t *testing.T){
 old:=projectsRoot;projectsRoot=t.TempDir();t.Cleanup(func(){projectsRoot=old})
 base:=filepath.Join(projectsRoot,"demo");out:=t.TempDir()
 if err:=os.Mkdir(base,0700);err!=nil{t.Fatal(err)}
 data:=map[string][]byte{
  "build.json":[]byte("{\"top\":\"demo\",\"part\":\"xc6slx150-fgg484-2\",\"verilog\":[\"design.v\"],\"ucf\":\"\",\"memory_init\":[\"rom.init\",\"empty.init\"]}"),
  "design.v":[]byte("module demo; reg [7:0] rom[0:1],ram[0:1]; initial begin $readmemh(\"rom.init\",rom); $readmemb(\"empty.init\",ram); end // $readmemh(bad,rom)\nendmodule\n"),
  "rom.init":[]byte("12\nab\n"),"empty.init":{},
 }
 for n,b:=range data{if err:=os.WriteFile(filepath.Join(base,n),b,0600);err!=nil{t.Fatal(err)}}
 p,found,err:=loadProject("demo");if err!=nil||found!=base{t.Fatalf("load: %v",err)}
 if err=prepare(out,base,p,implementationProfile);err!=nil{t.Fatal(err)}
 for _,n:=range []string{"design.v","rom.init","empty.init"}{
  got,err:=os.ReadFile(filepath.Join(out,n));if err!=nil||!bytes.Equal(got,data[n]){t.Fatalf("copy %s: %v",n,err)}
 }
 prj,err:=os.ReadFile(filepath.Join(out,"design.prj"));if err!=nil||string(prj)!="verilog work design.v\n"{t.Fatalf("data included as HDL: %s %v",prj,err)}
}

func TestMemoryInitRejectsMalformedManifest(t *testing.T){
 prefix:="{\"top\":\"demo\",\"part\":\"xc6slx150-fgg484-2\",\"verilog\":[\"design.v\"],\"ucf\":\"\""
 for _,suffix:=range []string{",\"memory_init\":null}",",\"memory_init\":\"rom.init\"}",",\"memory_init\":[],\"memory_init\":[]}",",\"unknown\":[]}", "} {}"}{
  if _,err:=decodeProject([]byte(prefix+suffix));err==nil{t.Errorf("accepted %s",suffix)}
 }
 if _,err:=decodeProject([]byte(prefix+"}"));err!=nil{t.Fatalf("legacy manifest: %v",err)}
}

func TestMemoryInitInputRejections(t *testing.T){
 base:=t.TempDir()
 p:=projectSpec{Top:"demo",Part:"xc6slx150-fgg484-2",Verilog:[]string{"design.v"},MemoryInit:[]string{"rom.init"}}
 source:=filepath.Join(base,"design.v");rom:=filepath.Join(base,"rom.init")
 write:=func(path string,b []byte){t.Helper();if err:=os.WriteFile(path,b,0600);err!=nil{t.Fatal(err)}}
 write(source,[]byte("module demo; initial $readmemh(\"rom.init\",rom); endmodule"))
 write(rom,[]byte("ff\n"))
 reject:=func(q projectSpec){t.Helper();if _,err:=validateInputs(base,q);err==nil{t.Fatalf("accepted invalid inputs: %+v",q)}}
 for _,names:=range [][]string{nil,{"../rom.init"},{"rom.v"},{"rom.init","rom.init"},{"rom.init","missing.init"},make([]string,65)}{
  q:=p;q.MemoryInit=names;reject(q)
 }
 for _,s:=range []string{"module demo; initial $readmemh(filename,rom); endmodule","module demo; initial $readmemh(\"../rom.init\",rom); endmodule","module demo; endmodule"}{
  write(source,[]byte(s));reject(p)
 }
 write(source,[]byte("module demo; initial $readmemh(\"rom.init\",rom); endmodule"))
 write(rom,[]byte("not hex"));reject(p)
 write(rom,bytes.Repeat([]byte("0"),maxProjectFile+1));reject(p)
 write(rom,[]byte("ff\n"))
 if err:=os.Remove(rom);err!=nil{t.Fatal(err)};reject(p)
 external:=filepath.Join(t.TempDir(),"outside");write(external,[]byte("ff"))
 if err:=os.Symlink(external,rom);err!=nil{t.Fatal(err)};reject(p)
 if err:=os.Remove(rom);err!=nil{t.Fatal(err)}
 if err:=os.Link(external,rom);err!=nil{t.Fatal(err)};reject(p)
}

func TestBridgeProfileAdmissionAndIdentity(t *testing.T){
 dir:=t.TempDir()
 raw:=[]byte(`{"top":"spiOverJtag","part":"xc6slx150-fgg484-2","verilog":["bridge.v"],"ucf":"bridge.ucf"}`)
 p,err:=decodeProject(raw);if err!=nil{t.Fatal(err)}
 inputs:=map[string][]byte{"build.json":raw,"bridge.v":[]byte("module spiOverJtag(); endmodule\n"),"bridge.ucf":[]byte("CONFIG VCCAUX = 2.5;\n")}
 digest:=bridgeSourceIdentity(inputs)
 base:=filepath.Join(dir,"bridge-"+digest[:12])
 out:=filepath.Join(dir,"out")
 for _,path:=range []string{base,out}{if err=os.Mkdir(path,0700);err!=nil{t.Fatal(err)}}
 for name,body:=range inputs{if err=os.WriteFile(filepath.Join(base,name),body,0600);err!=nil{t.Fatal(err)}}
 if err=prepare(out,base,p,bridgeImplementationProfile);err!=nil{t.Fatal(err)}
 stored,err:=os.ReadFile(filepath.Join(out,"bridge-source.sha256"))
 if err!=nil||string(stored)!=digest{t.Fatal("source identity mismatch",err)}
 var stages [][]string
 runner:=func(_ context.Context,location,stage string,args ...string)error{
  stages=append(stages,append([]string{stage},args...))
  if stage=="bitgen"{return os.WriteFile(filepath.Join(location,"design.bit"),[]byte("synthetic"),0600)}
  return nil
 }
 if err=runBuildWith(context.Background(),out,p,bridgeImplementationProfile,runner);err!=nil{t.Fatal(err)}
 if len(stages)!=6||!reflect.DeepEqual(stages[5],[]string{"bitgen","-w","-g","UnusedPin:Pullnone","-g","StartUpClk:JtagClk","design.ncd","design.bit"}){t.Fatal("incorrect fixed BitGen profile",stages)}
 for _,bad:=range []projectSpec{
  {Top:"counter",Part:p.Part,UCF:p.UCF},
  {Top:p.Top,Part:"xc6slx100-fgg484-2",UCF:p.UCF},
  {Top:p.Top,Part:p.Part},
  {Top:p.Top,Part:p.Part,UCF:p.UCF,MemoryInit:[]string{"data.init"}},
 }{
  if validBridgeProject(bad){t.Fatal("invalid target accepted",bad)}
  n:=len(stages)
  if err=runBuildWith(context.Background(),out,bad,bridgeImplementationProfile,runner);err==nil||len(stages)!=n{t.Fatal("invalid bridge reached vendor")}
 }
 if err=os.WriteFile(filepath.Join(base,"bridge.v"),[]byte("changed"),0600);err!=nil{t.Fatal(err)}
 if err=prepare(out,base,p,bridgeImplementationProfile);err==nil{t.Fatal("changed staged source accepted")}
}
func TestBridgeArtifactExportIntegrityAndBounds(t *testing.T){
 dir:=t.TempDir()
 source:=strings.Repeat("a",64)
 payload:=bytes.Repeat([]byte("synthetic bitstream "),6000)
 files:=map[string][]byte{"bridge-source.sha256":[]byte(source),"design.bit":payload,
 "design.bgn":bytes.Repeat([]byte("synthetic report\n"),1500),"design.twr":[]byte("synthetic timing")}
 for name,body:=range files{if err:=os.WriteFile(filepath.Join(dir,name),body,0600);err!=nil{t.Fatal(err)}}
 if err:=captureBridgeArtifacts(dir);err!=nil{t.Fatal(err)}
 j:=job{id:"1796431554275610893",state:"succeeded",exit:0,project:"bridge-"+source[:12],profile:bridgeImplementationProfile}
 meta,err:=bridgeResult(j,JobInput{Artifact:"bridge-metadata"},dir)
 if err!=nil||meta.BridgeSourceSHA256!=source||len(meta.Artifacts)!=4{t.Fatal("metadata",meta,err)}
 for _,name:=range []string{"design.bit.gz","design.bgn","design.twr"}{
  var resultBytes []byte
  var offset int64
  for {
   page,err:=bridgeResult(j,JobInput{Artifact:"bridge-file:"+name,Offset:offset},dir)
   if err!=nil||page.ChunkOffset!=offset||page.NextOffset<=offset||len(page.Artifacts)!=1||page.Artifacts[0].Name!=name{t.Fatal("bad page",err)}
   decoded,err:=base64.StdEncoding.DecodeString(page.ChunkBase64);if err!=nil{t.Fatal(err)}
   resultBytes=append(resultBytes,decoded...)
   offset=page.NextOffset
   if page.ChunkEOF{break}
   if len(resultBytes)>bridgeBitLimit+65536{t.Fatal("unbounded export")}
  }
  actual,err:=os.ReadFile(filepath.Join(dir,name));if err!=nil||!bytes.Equal(actual,resultBytes){t.Fatal("export changed bytes",err)}
  if name=="design.bit.gz"{
   z,err:=gzip.NewReader(bytes.NewReader(resultBytes));if err!=nil{t.Fatal(err)}
   unpacked,err:=io.ReadAll(z);z.Close()
   if err!=nil||!bytes.Equal(unpacked,payload){t.Fatal("gzip did not restore exact bitstream")}
  }
 }
 for _,in:=range []JobInput{
  {Artifact:"bridge-file:design.bit"},{Artifact:"bridge-file:../license"},
  {Artifact:"bridge-file:bitgen.log"},{Artifact:"bridge-file:design.bgn",Offset:1},
  {Artifact:"bridge-file:design.bgn",Offset:-8192},{Artifact:"bridge-file:design.bgn",Offset:1<<20},
  {Artifact:"bridge-metadata",Offset:8192},
 }{if _,err:=bridgeResult(j,in,dir);err==nil{t.Fatal("bad request accepted",in)}}
 bad:=j;bad.profile=implementationProfile
 if _,err:=bridgeResult(bad,JobInput{Artifact:"bridge-metadata"},dir);err==nil{t.Fatal("ordinary profile export accepted")}
 bad=j;bad.state="running"
 if _,err:=bridgeResult(bad,JobInput{Artifact:"bridge-metadata"},dir);err==nil{t.Fatal("nonterminal export accepted")}
 if err=os.WriteFile(filepath.Join(dir,"design.bgn"),[]byte("changed"),0600);err!=nil{t.Fatal(err)}
 for _,in:=range []JobInput{{Artifact:"bridge-metadata"},{Artifact:"bridge-file:design.bgn"}}{
  if _,err:=bridgeResult(j,in,dir);err==nil{t.Fatal("changed artifact accepted")}
 }
 if err=os.Remove(filepath.Join(dir,"design.bgn"));err!=nil{t.Fatal(err)}
 if err=captureBridgeArtifacts(dir);err==nil{t.Fatal("missing actual BitGen report accepted")}
}

func TestFailedBridgeDiagnostics(t *testing.T){
 dir:=t.TempDir()
 source:=strings.Repeat("a",64)
 log:=[]byte("ERROR:ConstraintSystem:59 - Constraint <NET drck MAXDELAY = 10 ns> [bridge.ucf(16)]: NET not found.\nERROR:NgdBuild:989 - Failed to process constraints.\nWARNING:Security:43 - /private/license.lic\nERROR:Security:44 - private-token-example\n")
 for name,body:=range map[string][]byte{"bridge-source.sha256":[]byte(source),"ngdbuild.log":log}{
  if err:=os.WriteFile(filepath.Join(dir,name),body,0600);err!=nil{t.Fatal(err)}
 }
 j:=job{id:"1796629619661393563",state:"failed",exit:2,project:"bridge-"+source[:12],profile:bridgeImplementationProfile}
 in:=JobInput{Artifact:"bridge-diagnostics:ngdbuild.log"}
 out,err:=bridgeDiagnosticResult(j,in,dir)
 if err!=nil||out.BridgeSourceSHA256!=source||len(out.Artifacts)!=1||out.Artifacts[0]!=bridgeArtifactIdentity("ngdbuild.log",log){t.Fatal("identity failed",out,err)}
 e:=out.BridgeDiagnostics
 if e==nil||e.ErrorCount!=3||e.Truncated||len(e.Records)!=3||e.Records[0].Category!="ConstraintSystem"||e.Records[0].Code!=59||e.Records[0].UCFLine!=16{t.Fatal("diagnostic facts missing",e)}
 if e.Records[2].Category!="unclassified"||e.Records[2].Code!=0||len(e.Records[2].Terms)!=0{t.Fatal("security diagnostic leaked",e)}
 encoded,_:=json.Marshal(out)
 for _,private:=range []string{"private-token-example","/private/license","Constraint <NET","drck"}{
  if bytes.Contains(encoded,[]byte(private)){t.Fatal("raw diagnostic content escaped")}
 }
 for _,bad:=range []JobInput{{Artifact:"bridge-diagnostics:../license"},{Artifact:"bridge-diagnostics:design.bit"},{Artifact:"bridge-diagnostics:ngdbuild.log",Offset:1}}{
  if _,err:=bridgeDiagnosticResult(j,bad,dir);err==nil{t.Fatal("invalid diagnostic admitted",bad)}
 }
 for _,state:=range []string{"running","succeeded","cancelled","interrupted"}{
  other:=j;other.state=state
  if _,err:=bridgeDiagnosticResult(other,in,dir);err==nil{t.Fatal("invalid state admitted",state)}
 }
 other:=j;other.profile=implementationProfile
 if _,err:=bridgeDiagnosticResult(other,in,dir);err==nil{t.Fatal("ordinary job admitted")}
 if err=os.Remove(filepath.Join(dir,"ngdbuild.log"));err!=nil{t.Fatal(err)}
 if err=os.Symlink("bridge-source.sha256",filepath.Join(dir,"ngdbuild.log"));err!=nil{t.Fatal(err)}
 if _,err:=bridgeDiagnosticResult(j,in,dir);err==nil{t.Fatal("symlink admitted")}
 many:=extractBridgeDiagnostics([]byte(strings.Repeat("ERROR:NgdBuild:1 - failed\n",33)))
 if many.ErrorCount!=33||len(many.Records)!=32||!many.Truncated{t.Fatal("record bound not enforced")}
}
