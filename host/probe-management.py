import json,sys,urllib.request,urllib.error,time
token=open('/run/secrets/mcp-bearer').read().strip()
url='http://manager:8767/mcp'
def call(obj,auth=True):
    hdr={'Content-Type':'application/json',
         'Accept':'application/json, text/event-stream',
         'MCP-Protocol-Version':'2025-06-18'}
    if auth: hdr['Authorization']=token
    req=urllib.request.Request(url,data=json.dumps(obj).encode(),headers=hdr,method='POST')
    with urllib.request.urlopen(req,timeout=10) as res:
        return res.status,json.load(res)
init={'jsonrpc':'2.0','id':1,'method':'initialize','params':{
    'protocolVersion':'2025-06-18','capabilities':{},
    'clientInfo':{'name':'panolab-laptop-local-acceptance','version':'1'}}}
for attempt in range(12):
    try:
        code,obj=call(init)
        assert code==200 and obj.get('result',{}).get('serverInfo',{}).get('name')=='panolab-manager'
        break
    except (urllib.error.URLError,AssertionError):
        if attempt==11: raise
        time.sleep(1)
try:
    call(init,False)
except urllib.error.HTTPError as e:
    if e.code!=401: raise
else:
    raise RuntimeError('Anonymous MCP call was accepted')
native_ise = sys.argv[1:] == ["--native-ise"]
tools = ('lab_status','repo_status','ise_toolchain_info') if native_ise else ('lab_status','repo_status')
for i,tool in enumerate(tools,2):
    code,obj=call({'jsonrpc':'2.0','id':i,'method':'tools/call',
                  'params':{'name':tool,'arguments':{}}})
    result = obj.get('result', {})
    assert code == 200 and not obj.get('error') and not result.get('isError'), tool
    details = result.get("structuredContent")
    if details is None:
        details = json.loads(result["content"][0]["text"])
    if tool == "lab_status":
        assert details.get("ok") is True and details.get("exit_code") == 0, tool
    elif tool == "ise_toolchain_info":
        assert details.get("ok") is True and details.get("ise_available") is True, tool
        assert details.get("license_available") is True and details.get("programming_supported") is False, tool
        assert set(details.get("profiles", [])) == {"ise14-implementation", "ise14-implementation-litex",
                                                   "ise14-implementation-litex-t2", "ise14-implementation-litex-t3",
                                                   "ise14-implementation-litex-t4", "ise14-reference-timing",
                                                   "ise14-diagnostic-timing", "ise14-implementation-spi-bridge"}, tool
        assert details.get("timing_query_version") == "q1", tool
        assert details.get("bridge_artifact_version") == "b1", tool
        assert details.get("bridge_diagnostic_version") == "d1", tool
    elif len(sys.argv) > 1 and not native_ise:
        assert details.get("branch") == "development" and details.get("head") == sys.argv[1], tool
        assert details.get("clean") is True, tool
    else:
        assert details.get("head") and not details.get("git_error"), tool
print('PASS: private authenticated MCP, anonymous request rejected, status and repo tools')
if native_ise:
    print("PASS: authenticated direct ISE MCP advertises all six implementation profiles, both timing profiles, q1 timing queries, b1 bridge export and d1 failed-bridge diagnostics")
