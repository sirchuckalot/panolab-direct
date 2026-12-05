#!/usr/bin/env python3
"""Scoped ISE worker MCP calls and a read-only diagnostic through the broker.

No host shell, caller-supplied host paths, vendor license disclosure, Docker
network mutation or arbitrary Docker action. The worker bearer is read only
inside its own container. The worker's vendor-license Ethernet identity is
provided by a pre-existing, verified Docker-internal network.
"""
import base64
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import math
import re
import time

WORKER="panolab-direct-ise14-worker-1"
LICENSE_NETWORK="panolab-direct-ise14-license-internal"
TOOLS={"toolchain_info", "build_start", "build_status", "build_result", "build_cancel", "diagnose"}
NAME=re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
JOB=re.compile(r"^[0-9]{10,25}$")
ARTIFACTS={"xst.log","ngdbuild.log","map.log","par.log","trce.log","bitgen.log","design.bit","design.twr"}
TIMING_ARTIFACT = "design.twr"
PATH_SELECTOR = re.compile(r"design\.twr:paths:(0|[1-9][0-9]{0,3})")
PATH_PAGE_SIZE = 16
ROUTED_NAMES = ("design.ncd", "design.pcf", "design.twr", "design.bit")
ROUTED_IDENTITY = "design.twr:identity"
REFERENCE_SELECTOR = re.compile(
    r"design\.twr:reference:([01]{3}):([a-f0-9]{64}):([a-f0-9]{64}):([a-f0-9]{64}):([a-f0-9]{64})")
REFERENCE_CHECKER = Path("/usr/local/bin/timing_check.py")
CHUNK_BYTES = 8192
LOG_PAGE_BYTES = 49152
MAX_REPORT = 1024 * 1024
STAGES = ("xst", "ngdbuild", "map", "par", "trce", "bitgen")
LOG_ARTIFACTS = {stage + ".log" for stage in STAGES}
MAX_REPORT_BYTES = 4 * MAX_REPORT
MAX_REPORT_PAGES = 192
MAX_EVIDENCE = 24000
MAX_RPC_OUTPUT = 24000
MAX_LOG_RPC_OUTPUT = 73728
REQUEST_SECONDS = 110
STATES = {"running", "succeeded", "failed", "cancelled", "interrupted"}
DIGEST = re.compile(r"[a-f0-9]{64}")
LOG_MARKERS = (
    ("error:", "ERROR"), ("warning:", "WARNING"), ("license", "LICENSE_MENTION"),
    ("permission denied", "FILE_PERMISSION"), ("not found", "FILE_NOT_FOUND"),
    ("constraint", "CONSTRAINT"), ("timing", "TIMING"),
    ("placed", "PLACEMENT"), ("route", "ROUTING"),
)


def is_log_page(name, args):
    return (name == "build_result" and isinstance(args, dict) and
            set(args) == {"job_id", "artifact", "offset"} and
            isinstance(args["job_id"], str) and JOB.fullmatch(args["job_id"]) is not None and
            isinstance(args["artifact"], str) and args["artifact"] in LOG_ARTIFACTS and
            type(args["offset"]) == int and 0 <= args["offset"] < MAX_REPORT and
            args["offset"] % LOG_PAGE_BYTES == 0)


# Python 2.6-compatible: the worker container uses the CentOS 6 runtime.
# Never print bearer, worker environment, raw user input, or raw errors.
RPC_CLIENT=r'''
import json,re,sys,urllib2
def unique(pairs):
 data={}
 for key,value in pairs:
  if key in data: raise ValueError("duplicate response field")
  data[key]=value
 return data
def strict_loads(raw):
 try:
  return json.loads(raw,object_pairs_hook=unique)
 except TypeError:
  # The stock Python 2.6 decoder lacks object_pairs_hook. Validate the
  # document first, then check decoded keys in each object.
  if isinstance(raw,bytes): raw=raw.decode("utf-8")
  data=json.loads(raw)
  containers=[]
  for match in re.finditer(r'"[^"\\]*(?:\\.[^"\\]*)*"|[{}\[\]]',raw):
   token=match.group()
   if token=="{": containers.append(set())
   elif token=="[": containers.append(None)
   elif token in ("}","]"): containers.pop()
   elif key_colon.match(raw,match.end()):
    key=json.loads(token)
    if key in containers[-1]: raise ValueError("duplicate response field")
    containers[-1].add(key)
  return data
key_colon=re.compile(r'\s*:')
try:
 name=sys.argv[1]
 arguments=json.loads(sys.argv[2])
 log_page=(name=="build_result" and set(arguments)==set(("job_id","artifact","offset"))
           and arguments["artifact"] in ''' + repr(tuple(sorted(LOG_ARTIFACTS))) + r''')
 # MCP can carry both structuredContent and a text copy of the same page.
 wire_limit=147456 if log_page else 524288
 output_limit=''' + repr(MAX_LOG_RPC_OUTPUT) + r''' if log_page else ''' + repr(MAX_RPC_OUTPUT) + r'''
 token=open("/run/secrets/ise-worker-token","rb").read().strip()
 if not token.startswith(b"Bearer "): token=b"Bearer "+token
 if not isinstance(token,str): token=token.decode("ascii")
 payload=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                     "params":{"name":name,"arguments":arguments}})
 req=urllib2.Request("http://127.0.0.1:8765/mcp",data=payload,
    headers={"Authorization":token,"Content-Type":"application/json",
             "Accept":"application/json, text/event-stream",
             "MCP-Protocol-Version":"2025-06-18"})
 raw=urllib2.urlopen(req,timeout=20).read(wire_limit+1)
 if len(raw)>wire_limit:
  print(json.dumps({"ok":False,"category":"ISE_RPC_RESPONSE_TOO_LARGE"}));sys.exit(4)
 try:
  res=strict_loads(raw)
 except ValueError:
  print(json.dumps({"ok":False,"category":"MALFORMED_RESPONSE"}));sys.exit(4)
 if not isinstance(res,dict) or res.get("jsonrpc")!="2.0" or type(res.get("id"))!=int or res["id"]!=1:
  print(json.dumps({"ok":False,"category":"MALFORMED_RESPONSE"}));sys.exit(4)
 if res.get("error") or res.get("result",{}).get("isError"):
  details=[]
  error=res.get("error",{})
  if isinstance(error,dict): details.append(str(error.get("message","")))
  result=res.get("result",{})
  if isinstance(result,dict):
   for item in result.get("content",[]):
    if isinstance(item,dict) and item.get("type")=="text":
     details.append(str(item.get("text","")))
  msg=" ".join(details).lower()
  categories=(("permission denied","FILE_PERMISSION"),("operation not permitted","CAPABILITY_DENIED"),
   ("read-only file system","READ_ONLY_PATH"),("no such file or directory","MISSING_FILE"),
   ("missing project manifest","MISSING_MANIFEST"),("project path must be a real directory","PROJECT_DIR"),
   ("invalid project","INVALID_PROJECT"),("invalid top, part or source count","INVALID_MANIFEST"),
   ("invalid verilog source filename","INVALID_SOURCE"),("project file must be regular","INVALID_SOURCE"),
   ("worker busy","BUSY"),("unsupported build profile","BAD_PROFILE"),
   ("license unavailable","LICENSE_UNAVAILABLE"),("license path unset","LICENSE_UNAVAILABLE"),
   ("failed to persist job","PERSIST_FAILED"),("invalid arguments","BAD_ARGS"),
   ("unmarshal","BAD_ARGS"),("unknown tool","UNSUPPORTED_TOOL"),
   ("mkdir","MKDIR_FAILED"),("open ","FILE_OPEN_FAILED"))
  category="WORKER_REJECTED"
  for marker,code in categories:
   if marker in msg: category=code;break
  print(json.dumps({"ok":False,"category":category}))
  sys.exit(4)
 result=res.get("result",{})
 data=result.get("structuredContent")
 if data is None:
  text=result.get("content",[])
  if len(text)!=1 or text[0].get("type")!="text":
   print(json.dumps({"ok":False,"category":"MALFORMED_RESPONSE"}));sys.exit(4)
  data=strict_loads(text[0]["text"])
 if not isinstance(data,dict):
  print(json.dumps({"ok":False,"category":"MALFORMED_RESPONSE"}));sys.exit(4)
 if name=="build_result":
  tail=data.pop("log_tail","")
  if not isinstance(tail,basestring) or (log_page and tail):
   print(json.dumps({"ok":False,"category":"MALFORMED_RESPONSE"}));sys.exit(4)
  lower=tail.lower()
  data["log_categories"]=[category for word,category in ''' + repr(LOG_MARKERS) + r''' if word in lower]
 output=json.dumps({"ok":True,"data":data},sort_keys=True)
 if len(output)+1>=output_limit:
  print(json.dumps({"ok":False,"category":"ISE_RPC_RESPONSE_TOO_LARGE"}));sys.exit(4)
 print(output)
except urllib2.HTTPError as e:
 print(json.dumps({"ok":False,"category":"HTTP_"+str(e.code)}))
 sys.exit(4)
except Exception as e:
 print(json.dumps({"ok":False,"category":type(e).__name__.upper()}))
 sys.exit(4)
'''

# Read-only health signals for troubleshooting a rejected build_start. No
# license contents, tokens, path strings or vendor logs are returned.
WORKER_PROBE=r'''
import os,json,stat
def regular(p):
 try: return stat.S_ISREG(os.stat(p).st_mode)
 except OSError: return False
def directory(p):
 try: return stat.S_ISDIR(os.stat(p).st_mode)
 except OSError: return False
fields={
 "project_directory":directory("/projects/panolab_ise_smoke"),
 "project_manifest_readable":os.access("/projects/panolab_ise_smoke/build.json",os.R_OK) and regular("/projects/panolab_ise_smoke/build.json"),
 "project_verilog_readable":os.access("/projects/panolab_ise_smoke/design.v",os.R_OK) and regular("/projects/panolab_ise_smoke/design.v"),
 "project_constraints_readable":os.access("/projects/panolab_ise_smoke/design.ucf",os.R_OK) and regular("/projects/panolab_ise_smoke/design.ucf"),
 "results_directory":directory("/results/jobs"),
 "results_writable":os.access("/results/jobs",os.W_OK),
 "ise_settings_readable":os.access("/opt/Xilinx/14.7/ISE_DS/settings64.sh",os.R_OK),
 "license_file_readable":os.access("/licenses/Xilinx.lic",os.R_OK)
}
print(json.dumps(fields,sort_keys=True))
'''

def fail(category):
    return {"ok":False,"error":str(category)[:80]}

def validate_tool(request):
    name=request.get("tool")
    if name not in TOOLS:
        raise ValueError("ISE_TOOL_OUTSIDE_ALLOWLIST")
    args=request.get("arguments",{})
    if not isinstance(args,dict):
        raise ValueError("INVALID_ARGUMENT_SHAPE")
    if name in ("toolchain_info","diagnose"):
        if args:
            raise ValueError("UNEXPECTED_INFO_ARGS")
        return name,{}
    if name=="build_start":
        profile=args.get("Profile",args.get("profile"))
        project=args.get("Project",args.get("project"))
        if set(args)-{"Profile","Project","profile","project"} or profile!="ise14-implementation" or not isinstance(project,str) or not NAME.fullmatch(project):
            raise ValueError("INVALID_BUILD_REQUEST")
        return name,{"profile":profile,"project":project}
    jobid=args.get("ID",args.get("job_id"))
    if not isinstance(jobid,str) or not JOB.fullmatch(jobid):
        raise ValueError("INVALID_JOB_ID")
    if name in ("build_status","build_cancel"):
        if set(args)-{"ID","job_id"}:
            raise ValueError("UNEXPECTED_JOB_ARGS")
        return name,{"job_id":jobid}
    if name=="build_result":
        if set(args)-{"ID","job_id","Artifact","artifact"}:
            raise ValueError("UNEXPECTED_RESULT_ARGS")
        if {"ID","job_id"} <= args.keys() or {"Artifact","artifact"} <= args.keys():
            raise ValueError("UNEXPECTED_RESULT_ARGS")
        artifact=args.get("Artifact",args.get("artifact",""))
        if not isinstance(artifact, str):
            raise ValueError("INVALID_RESULT_ARGUMENTS")
        reference = REFERENCE_SELECTOR.fullmatch(artifact)
        if (artifact not in ("", TIMING_ARTIFACT, ROUTED_IDENTITY) and
                not PATH_SELECTOR.fullmatch(artifact) and not reference):
            raise ValueError("INVALID_RESULT_ARGUMENTS")
        if reference and reference[1][2] == "1" and reference[1][1] != "1":
            raise ValueError("INVALID_REFERENCE_PROFILE")
        return name,{"job_id":jobid,"artifact":artifact}
    raise ValueError("UNKNOWN_TOOL")

# This is an installed, fixed worker-side program, not a caller-supplied
# command. Only a terminal numeric job and the fixed board profile/digests
# are accepted. The board checker is baked into the owner-built broker.
# Python 2.6 compatible, including the worker's legacy JSON decoder.
ROUTED_RUNNER = r'''
import base64,hashlib,json,os,re,signal,stat,subprocess,sys
ROOT="/results/jobs"
NAMES=("design.ncd","design.pcf","design.twr","design.bit")
VIEWS=("mii","design-duty","mii-duty")
LIMIT=128*1024*1024
REPORT_LIMIT=1024*1024
class Deadline(Exception): pass
def alarm(signum,frame): raise Deadline()
def need(condition):
    if not condition: raise ValueError("invalid evidence")
def directory(path):
    need(os.path.realpath(path)==path and stat.S_ISDIR(os.lstat(path).st_mode))
def regular(path,limit=LIMIT):
    info=os.lstat(path)
    need(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and 0<info.st_size<=limit)
    return info
def read(path,limit):
    before=regular(path,limit)
    f=open(path,"rb")
    try:
        info=os.fstat(f.fileno())
        need((info.st_dev,info.st_ino,info.st_size)==(before.st_dev,before.st_ino,before.st_size))
        data=f.read(limit+1)
        need(len(data)==before.st_size)
        return data
    finally:
        f.close()
def hashes(path,names):
    result={}
    for name in names:
        result[name]=hashlib.sha256(read(os.path.join(path,name),
                 REPORT_LIMIT if name.endswith(".twr") else LIMIT)).hexdigest()
    return result
def run():
    req=json.loads(sys.argv[1])
    job=req["job_id"]
    need(re.match(r"^[0-9]{10,25}$",job) is not None)
    need(req["mode"] in ("identity","reference"))
    need(type(req["seconds"])==int and 0<req["seconds"]<=80)
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(req["seconds"])
    directory(ROOT)
    original=os.path.join(ROOT,job)
    directory(original)
    record=json.loads(read(os.path.join(original,"job.json"),8192))
    for key in ("job_id","state","exit_code","project","profile"):
        need(record[key]==req[key])
    need(record["state"]=="succeeded" and record["exit_code"]==0 and
         record["profile"]=="ise14-implementation")
    observed=hashes(original,NAMES)
    need(observed["design.bit"]==req["metadata"]["design.bit"] and
         observed["design.twr"]==req["metadata"]["design.twr"])
    if req["mode"]=="identity":
        return {"status":"ROUTED_IDENTITY","original_sha256":observed}
    need(observed==req["expected"])
    flags=req["flags"]
    need(re.match(r"^[01]{3}$",flags) is not None and
         (flags[2]=="0" or flags[1]=="1"))
    # The checker code is an immutable broker image input, never request data.
    source=base64.b64decode(CHECKER_SOURCE_B64)
    checker_hash=hashlib.sha256(source).hexdigest()
    namespace={"__name__":"panolab_g2_timing_check"}
    exec(compile(source,"panolab_g2_timing_check.py","exec"),namespace)
    analysis=os.path.join(ROOT,job+"-reference")
    saved=os.path.join(analysis,"reference.json")
    alt=None
    if os.path.lexists(analysis):
        directory(analysis)
        prior=json.loads(read(saved,8192))
        need(set(prior)==set(("original_sha256","alternate_sha256","flags")))
        need(prior["original_sha256"]==observed and prior["flags"]==flags)
        alt=prior["alternate_sha256"]
        need(isinstance(alt,dict) and set(alt)==set(v+".twr" for v in VIEWS))
        need(hashes(analysis,tuple(v+".twr" for v in VIEWS))==alt)
        for name in ("design.ncd","design.pcf")+tuple(v+".pcf" for v in VIEWS):
            regular(os.path.join(analysis,name))
    def trace(args,cwd,stdout,stderr):
        need(cwd==analysis and any(args==["trce","-v","5","design.ncd","-o",
                                      v+".twr",v+".pcf"] for v in VIEWS))
        # Only the existing six-stage ISE environment and the fixed TRACE
        # executable; the board checker supplies the exact view arguments.
        command=["/bin/bash","-c",'. /opt/Xilinx/14.7/ISE_DS/settings64.sh && exec "$@"',
                 "panolab-reference","/opt/Xilinx/14.7/ISE_DS/ISE/bin/lin64/trce"]+args[1:]
        child=subprocess.Popen(command,cwd=cwd,stdout=stdout,stderr=stderr,preexec_fn=os.setsid)
        try:
            rc=child.wait()
        finally:
            if child.poll() is None:
                try: os.killpg(child.pid,signal.SIGKILL)
                except OSError: pass
                child.wait()
        need(rc==0)
        regular(os.path.join(analysis,args[5]),REPORT_LIMIT)
        return rc
    result=namespace["verify"](original,analysis,observed,alt,
                  flags[0]=="1",flags[1]=="1",alt is None,flags[2]=="1",
                  run_trace=trace,checker_sha256=checker_hash)
    need(hashes(original,NAMES)==observed)
    if alt is None and result.get("alternate_sha256") is not None:
        # Save only the immutable digest record for repeat verification.
        # An interrupted collection is never overwritten or silently reused.
        data={"original_sha256":observed,"alternate_sha256":result["alternate_sha256"],"flags":flags}
        fd=os.open(saved,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        f=os.fdopen(fd,"w")
        try:
            json.dump(data,f,sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        finally:
            f.close()
    # The trusted broker projects checker findings into fixed categories;
    # this private transport is not the agent-facing response.
    return result
try:
    answer=run()
    print(json.dumps({"ok":True,"data":answer},sort_keys=True))
except Deadline:
    print(json.dumps({"ok":False,"category":"ISE_REFERENCE_TIMEOUT"}))
except Exception:
    print(json.dumps({"ok":False,"category":"ISE_REFERENCE_EVIDENCE_INVALID"}))
finally:
    signal.alarm(0)
'''


def routed_metadata(metadata, identity):
    if (metadata["state"] != "succeeded" or metadata["exit_code"] != 0 or
            identity.get("profile") != "ise14-implementation" or
            not isinstance(identity.get("project"), str) or not NAME.fullmatch(identity["project"])):
        raise ValueError("ISE_REFERENCE_JOB_NOT_COMPLETE")
    artifacts = {a["name"]: a for a in metadata["artifacts"]}
    if any(name not in artifacts or not artifacts[name]["bytes"]
           for name in ("design.twr", "design.bit")):
        raise ValueError("ISE_REFERENCE_ARTIFACT_MISSING")
    return {name: artifacts[name]["sha256"] for name in ("design.twr", "design.bit")}


REFERENCE_METRICS = {
    "timing_errors", "setup_score", "hold_score", "sys_paths", "sys_slack_ns",
    "rx_paths", "rx_hold_errors", "rx_setup_slack_ns", "mii_paths", "mii_slack_ns",
    "gmii_paths", "gmii_skew_ns", "icap_nets", "icap_max_route_ns",
    "video_c0_outputs", "video_paths", "video_slack_ns",
} | {clock + suffix for clock in ("TSclk125", "TSeth_clocks_rx", "TSeth_clocks_tx", "TSeth_tx_clk")
     for suffix in ("_paths", "_slack_ns")} | {
    "gray_" + direction + suffix for direction in ("sys_video", "video_sys")
    for suffix in ("_paths", "_max_ns", "_slack_ns")
}


def reference_finding(item):
    """Project only checker-owned finding categories and fixed numeric facts."""
    if not isinstance(item, dict):
        raise ValueError("ISE_REFERENCE_RESPONSE_INVALID")
    if set(item) == {"profile"}:
        return {"scope": "profile", "category": "profile_review_required"}
    if set(item) != {"view", "reason"} or item["view"] not in ("design", "mii", "design-duty", "mii-duty"):
        raise ValueError("ISE_REFERENCE_RESPONSE_INVALID")
    reason = item["reason"]
    if not isinstance(reason, str):
        raise ValueError("ISE_REFERENCE_RESPONSE_INVALID")
    result = {"scope": item["view"], "category": "view_review_required"}
    match = re.fullmatch(r"nonzero timing errors/score: \(([0-9]+), ([0-9]+), ([0-9]+), ([0-9]+)\)", reason)
    if match:
        result.update(category="nonzero_timing_errors_or_score",
                      timing_errors=int(match[1]), timing_score=int(match[2]),
                      setup_score=int(match[3]), hold_score=int(match[4]))
    elif reason.startswith("constraint has failures:"):
        result["category"] = "constraint_failed"
    elif reason.startswith("missing") or reason.startswith("zero path coverage"):
        result["category"] = "coverage_missing"
    return result


def routed_result(metadata, identity, selector, command, deadline):
    expected_meta = routed_metadata(metadata, identity)
    match = REFERENCE_SELECTOR.fullmatch(selector)
    flags = match[1] if match else None
    expected = dict(zip(ROUTED_NAMES, match.groups()[1:])) if match else None
    if expected and any(expected[name] != digest for name, digest in expected_meta.items()):
        return fail("ISE_REFERENCE_METADATA_MISMATCH")
    remaining = int(deadline - time.monotonic()) - 5
    if remaining <= 0:
        return fail("ISE_RPC_DEADLINE")
    request = {key: identity[key] for key in ("job_id", "state", "exit_code", "project", "profile")}
    request.update(mode="reference" if match else "identity", seconds=min(80, remaining),
                   metadata=expected_meta, flags=flags, expected=expected)
    try:
        checker = REFERENCE_CHECKER.read_bytes()
    except OSError:
        return fail("ISE_REFERENCE_CHECKER_UNAVAILABLE")
    if not 0 < len(checker) <= 65536:
        return fail("ISE_REFERENCE_CHECKER_INVALID")
    checker_hash = hashlib.sha256(checker).hexdigest()
    # Encode only the installed checker, not user text, in the fixed program.
    program = "CHECKER_SOURCE_B64 = " + repr(base64.b64encode(checker).decode("ascii")) + "\n" + ROUTED_RUNNER
    run = command(["docker", "exec", "--user", "0:0", WORKER, "python", "-c",
                   program, json.dumps(request, sort_keys=True)], min(remaining + 4, 85))
    if time.monotonic() >= deadline or run.get("error") == "timeout":
        return fail("ISE_REFERENCE_TIMEOUT")
    if not run.get("ok") or len((run.get("stdout") or "").encode("utf-8")) >= MAX_RPC_OUTPUT:
        return fail("ISE_REFERENCE_RESPONSE_INVALID")
    try:
        reply = json.loads(run["stdout"], object_pairs_hook=unique_keys)
        if reply.get("ok") is False and reply.get("category") in (
                "ISE_REFERENCE_TIMEOUT", "ISE_REFERENCE_EVIDENCE_INVALID"):
            return fail(reply["category"])
        data = reply["data"]
        if reply.get("ok") is not True or not isinstance(data, dict):
            raise ValueError()
        actual = data["original_sha256"]
        if (set(actual) != set(ROUTED_NAMES) or
                any(not isinstance(v, str) or not DIGEST.fullmatch(v) for v in actual.values()) or
                any(actual[name] != digest for name, digest in expected_meta.items())):
            raise ValueError()
        answer = {"ok": True, "tool": "build_result", "job_id": metadata["job_id"],
                  "state": metadata["state"], "original_sha256": actual, "status": data["status"]}
        if not match:
            if set(data) != {"status", "original_sha256"} or data["status"] != "ROUTED_IDENTITY":
                raise ValueError()
            return answer
        if (actual != expected or data["checker_sha256"] != checker_hash or
                data["schema"] != "panolab-g2-reference-timing-v1" or
                data["status"] not in ("REFERENCE_CHECK_PASS", "REVIEW_REQUIRED") or
                any(data[name] is not (flags[i] == "1") for i, name in enumerate(("icap", "video", "terminal")))):
            raise ValueError()
        views = data["views"]
        all_views = {"design", "mii", "design-duty", "mii-duty"}
        if (not isinstance(views, dict) or set(views) - all_views or
                any(not isinstance(metrics, dict) or len(metrics) > 64 or
                    any(k not in REFERENCE_METRICS or type(v) not in (int, float) or not math.isfinite(v)
                        for k, v in metrics.items()) for metrics in views.values())):
            raise ValueError()
        alt = data["alternate_sha256"]
        if alt is not None and (not isinstance(alt, dict) or set(alt) != {v + ".twr" for v in all_views - {"design"}} or
                                any(not isinstance(v, str) or not DIGEST.fullmatch(v) for v in alt.values())):
            raise ValueError()
        if not isinstance(data["findings"], list) or len(data["findings"]) > 8:
            raise ValueError()
        findings = [reference_finding(item) for item in data["findings"]]
        skipped = data.get("alternate_collection")
        if alt is None:
            if skipped != "SKIPPED_ORIGINAL_FINDING" or not findings or set(views) - {"design"}:
                raise ValueError()
        elif skipped is not None:
            raise ValueError()
        if data["status"] == "REFERENCE_CHECK_PASS" and (alt is None or findings or set(views) != all_views):
            raise ValueError()
        if data["status"] == "REVIEW_REQUIRED" and not findings:
            raise ValueError()
        answer.update(checker_sha256=checker_hash, flags=flags, alternate_sha256=alt,
                      views=views, findings=findings, alternate_collection=skipped or "VERIFIED")
        if len(json.dumps(answer)) > MAX_EVIDENCE:
            raise ValueError()
        return answer
    except (ValueError, KeyError, TypeError, AttributeError):
        return fail("ISE_REFERENCE_RESPONSE_INVALID")


def validate_worker(command):
    show=command(["docker","inspect","--format",
                  '{{.Name}}|{{.State.Running}}|{{index .Config.Labels "panolab.managed"}}|{{.HostConfig.NetworkMode}}|{{.HostConfig.Privileged}}|{{.HostConfig.ReadonlyRootfs}}|{{.Config.User}}',WORKER],15)
    if not show.get("ok"):
        raise ValueError("ISE_WORKER_UNAVAILABLE")
    fields=show.get("stdout","").strip().split("|")
    if (len(fields)!=7 or fields[0]!="/"+WORKER or
            fields[1:3]!=["true","true"] or
            fields[4:]!=["false","true","0:0"] or
            fields[3] not in ("none",LICENSE_NETWORK)):
        raise ValueError("ISE_WORKER_SECURITY_CONTRACT_FAILED")
    if fields[3]==LICENSE_NETWORK:
        # The licensed vendor tool requires an Ethernet hostid; use a
        # named Docker-INTERNAL network, never host/LAN/Internet access.
        net=command(["docker","network","inspect","--format",
                     '{{.Internal}}|{{index .Labels "panolab.managed"}}',
                     LICENSE_NETWORK],15)
        if not net.get("ok") or net.get("stdout","").strip()!="true|true":
            raise ValueError("ISE_LICENSE_NETWORK_NOT_INTERNAL")
        attached=command(["docker","inspect","--format",
                          "{{json .NetworkSettings.Networks}}",WORKER],15)
        if not attached.get("ok"):
            raise ValueError("ISE_WORKER_NETWORK_INSPECT_FAILED")
        try:
            active=json.loads(attached["stdout"])
        except (ValueError,TypeError):
            raise ValueError("ISE_WORKER_NETWORK_INSPECT_INVALID")
        nic=active.get(LICENSE_NETWORK) if isinstance(active,dict) else None
        if (not isinstance(active,dict) or set(active)!={LICENSE_NETWORK} or
                not isinstance(nic,dict) or
                not isinstance(nic.get("MacAddress"),str) or
                len(nic["MacAddress"].split(":"))!=6):
            raise ValueError("ISE_WORKER_NETWORK_IDENTITY_FAILED")
    mounts=command(["docker","inspect","--format","{{json .Mounts}}",WORKER],15)
    if not mounts.get("ok"):
        raise ValueError("ISE_WORKER_MOUNTS_UNAVAILABLE")
    try:
        allmounts=json.loads(mounts["stdout"])
    except (ValueError,TypeError,KeyError):
        raise ValueError("ISE_WORKER_MOUNTS_INVALID")
    binds={m.get("Destination"):(m.get("RW"),m.get("Type"))
           for m in allmounts if m.get("Type")=="bind"}
    needed={"/opt/Xilinx":(False,"bind"),"/licenses/Xilinx.lic":(False,"bind"),
            "/projects":(False,"bind"),"/results":(True,"bind"),
            "/run/secrets/ise-worker-token":(False,"bind")}
    extras={(m.get("Type"),m.get("Destination")) for m in allmounts
            if m.get("Type")!="bind"}
    if binds!=needed or not extras<={("tmpfs","/tmp"),("tmpfs","/home/ise")}:
        raise ValueError("ISE_WORKER_MOUNT_POLICY_FAILED")
    security=command(["docker","inspect","--format",
                      "{{json .HostConfig.CapDrop}}|{{json .HostConfig.SecurityOpt}}",WORKER],15)
    if not security.get("ok"):
        raise ValueError("ISE_WORKER_SECURITY_OPTIONS_MISSING")
    try:
        cap,options=security["stdout"].strip().split("|",1)
        cap=json.loads(cap)
        options=json.loads(options)
    except (ValueError,TypeError,KeyError):
        raise ValueError("ISE_WORKER_SECURITY_OPTIONS_INVALID")
    if (not isinstance(cap,list) or
            "all" not in [str(x).lower() for x in cap] or
            not isinstance(options,list) or
            not any(x in ("no-new-privileges:true","no-new-privileges") for x in options)):
        raise ValueError("ISE_WORKER_SECURITY_OPTIONS_FAILED")

def filtered_result(name,data):
    if not isinstance(data,dict):
        return fail("INVALID_WORKER_RESULT")
    if name=="toolchain_info":
        proof = data.get("license_validation_job_id")
        validated = (data.get("license_available") is True and
                     data.get("license_validated") is True and
                     data.get("license_validation_status") == "validated" and
                     isinstance(proof, str) and JOB.fullmatch(proof) is not None)
        available = data.get("license_available") is True
        return {"ok":True,"tool":name,"vendor":str(data.get("vendor",""))[:40],
                "version":str(data.get("toolchain_version",""))[:80],
                "ise_available":data.get("ise_available") is True,
                "license_available":data.get("license_available") is True,
                "license_validated":validated,
                "license_validation_status":("validated" if validated else
                                             "not_yet_validated" if available else "unavailable"),
                **({"license_validation_job_id":proof} if validated else {}),
                "programming_supported":data.get("programming_supported") is True}
    if name=="build_start":
        job=data.get("job_id","")
        if not isinstance(job,str) or not JOB.fullmatch(job):
            return fail("INVALID_NEW_JOB_ID")
        return {"ok":True,"tool":name,"job_id":job,"state":str(data.get("state",""))[:24]}
    if name in ("build_status","build_cancel"):
        return {"ok":True,"tool":name,"job_id":str(data.get("job_id",""))[:32],
                "state":str(data.get("state",""))[:24],"exit_code":data.get("exit_code",-1)}
    # Return only bounded metadata; never return raw vendor logs or bitstream content.
    if not valid_job_result(data):
        return fail("ISE_RESULT_INVALID")
    artifacts = []
    seen = set()
    supplied = data.get("artifacts")
    if not isinstance(supplied, list) or len(supplied) > len(ARTIFACTS):
        return fail("ISE_RESULT_INVALID")
    for artifact in supplied:
        if not isinstance(artifact, dict):
            return fail("ISE_RESULT_INVALID")
        name_value, size, digest = (artifact.get(key) for key in ("name", "bytes", "sha256"))
        if (not isinstance(name_value, str) or name_value not in ARTIFACTS or
                name_value in seen or type(size) != int or size < 0 or
                not isinstance(digest, str) or not DIGEST.fullmatch(digest)):
            return fail("ISE_RESULT_INVALID")
        seen.add(name_value)
        artifacts.append({"name": name_value, "bytes": size, "sha256": digest})
    categories = data.get("log_categories")
    if categories is None:
        # Allow metadata from an older worker response during rolling updates.
        tail = str(data.get("log_tail", "")).lower()
        categories = [category for word, category in LOG_MARKERS if word in tail]
    if not isinstance(categories, list):
        return fail("ISE_RESULT_INVALID")
    return {"ok":True,"tool":name,"job_id":data["job_id"],"state":data["state"],
            "exit_code":data["exit_code"],"artifacts":artifacts,
            "logs_truncated":bool(data.get("logs_truncated",False)),
            "log_categories":[category for _, category in LOG_MARKERS if category in categories]}


def valid_job_result(data):
    return (isinstance(data.get("job_id"), str) and JOB.fullmatch(data["job_id"]) and
            isinstance(data.get("state"), str) and data["state"] in STATES and
            type(data.get("exit_code")) == int and -1 <= data["exit_code"] < 2**31 and
            (data["state"] != "succeeded" or data["exit_code"] == 0))


def report_page_size(artifact):
    return CHUNK_BYTES if artifact == TIMING_ARTIFACT else LOG_PAGE_BYTES


def timing_result(metadata, identity, command, deadline):
    if (not isinstance(identity.get("project"), str) or not NAME.fullmatch(identity["project"]) or
            identity.get("profile") != "ise14-implementation"):
        return fail("ISE_RESULT_INVALID")
    if metadata["state"] == "running":
        return fail("ISE_TIMING_JOB_NOT_COMPLETE")
    artifacts = {item["name"]: item for item in metadata["artifacts"]}
    artifact = artifacts.get(TIMING_ARTIFACT)
    if artifact is None:
        return fail("ISE_TIMING_ARTIFACT_MISSING")
    reports = [artifact] + [artifacts[stage + ".log"] for stage in STAGES
                            if stage + ".log" in artifacts]
    if not artifact["bytes"] or any(report["bytes"] > MAX_REPORT for report in reports):
        return fail("ISE_TIMING_ARTIFACT_SIZE_INVALID")
    if (sum(report["bytes"] for report in reports) > MAX_REPORT_BYTES or
            sum((report["bytes"] + report_page_size(report["name"]) - 1) //
                report_page_size(report["name"]) for report in reports) > MAX_REPORT_PAGES):
        return fail("ISE_REPORT_BUDGET_EXCEEDED")
    content = verified_report(artifact, metadata, identity, command, deadline)
    if isinstance(content, dict):
        return content
    try:
        evidence = parse_timing_report(content)
    except ValueError:
        return fail("ISE_TIMING_REPORT_UNRECOGNIZED")
    answer = dict(metadata, timing={"artifact": artifact, "schema_version": 1, **evidence})
    resources = {}
    stages = dict.fromkeys(STAGES)
    for stage in STAGES:
        report = artifacts.get(stage + ".log")
        if report is None:
            continue
        content = verified_report(report, metadata, identity, command, deadline)
        if isinstance(content, dict):
            return content
        try:
            facts = parse_implementation_report(content, stage)
        except ValueError:
            return fail("ISE_UTILIZATION_REPORT_UNRECOGNIZED")
        if stage in ("map", "par"):
            resources[stage] = {"artifact": report, "utilization": facts.pop("utilization"),
                                "warning_count": facts["observed_counts"]["warning"]}
        stages[stage] = {"artifact": report, **facts}
    answer["implementation_resources"] = resources
    answer["implementation_stages"] = stages
    answer["implementation_evidence_status"] = (
        "complete" if all(stage is not None and stage["artifact"]["bytes"] and
                          not stage["diagnostic_ids_truncated"] for stage in stages.values())
        and all(stage in resources and resources[stage]["utilization"] for stage in ("map", "par"))
        else "incomplete"
    )
    if time.monotonic() >= deadline:
        return fail("ISE_RPC_DEADLINE")
    if len(json.dumps(answer)) > MAX_EVIDENCE:
        for stage in stages.values():
            if stage is None:
                continue
            context = stage["diagnostic_context"]
            if context["samples"]:
                context["sample_truncated_count"] += sum(
                    sample["count"] for group in context["samples"].values() for sample in group
                )
                context["samples"] = {}
                context["status"] = "incomplete"
        if len(json.dumps(answer)) > MAX_EVIDENCE:
            return fail("ISE_TIMING_EVIDENCE_TOO_LARGE")
    return answer


# Only typed TRACE facts from the hash-verified report cross the boundary.
# Endpoint names are logical netlist identifiers, never host paths or raw lines.
HDL_ENDPOINT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$<>\[\].()-]{0,127}(?:/[A-Za-z0-9_$<>\[\].()-]{1,128}){0,15}")
PRIVATE_ENDPOINT = re.compile(r"(?:^|/)(?:private|secrets?|credentials?|licenses?|tokens?|passwords?|home|etc|run|tmp|opt)(?:/|$)|(?:secret|credential|password|bearer|token|license)", re.I)
PATH_ENDPOINT = re.compile(r"(Source|Destination):[ \t]+([^ \t]+)(?:[ \t]+\(([A-Za-z0-9_ -]{1,40})\))?")
PATH_DELAY = re.compile(r"Data Path Delay:[ \t]*" + r"([0-9]{1,9}(?:\.[0-9]{1,9})?)\s*(ns|ps)(?:[ \t]+\(Levels of Logic = ([0-9]{1,4})\))?", re.I)
PATH_CLOCK = re.compile(r"(Source|Destination) Clock:[ \t]+([^ \t]+)(?:[ \t]+(?:rising|falling) at [+-]?[0-9]{1,9}(?:\.[0-9]{1,9})?ns)?", re.I)


def endpoint_name(value):
    if (len(value) <= 256 and HDL_ENDPOINT.fullmatch(value) and
            not PRIVATE_ENDPOINT.search(value) and ".." not in value):
        return value
    return None


def parse_failing_paths(content):
    """Return reported negative data-path samples, not all failing endpoints.

    TRACE verbosity may omit paths. Missing or withheld details remain explicit.
    """
    summary = parse_timing_report(content)
    index = 0
    current = None
    records = []
    incomplete = 0
    failing_constraints = {c["index"] for c in summary["constraints"] if c.get("timing_errors", 0) > 0}

    def finish():
        nonlocal current, incomplete
        if current is not None:
            complete = bool(current.get("source") and current.get("destination"))
            # An untyped Slack value is not itself a path classification.
            # Admit only a paired logical endpoint sample in a failing group.
            if current["kind"] != "untyped" or complete:
                if not complete:
                    incomplete += 1
                records.append(current)
        current = None

    for raw in content.decode("utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line.lower().startswith("timing constraint:"):
            finish()
            index += 1
            continue
        if re.fullmatch(r"(?:Timing\s+)?Summary(?:\s+of\s+Timing\s+Analysis)?\s*[:.]*", line, re.I) or line.lower() == "data sheet report:":
            finish()
            index = 0
            continue
        if line.startswith("Slack"):
            finish()
            if not index:
                continue
            typed = SLACK.match(line)
            plain = UNTYPED_SLACK.fullmatch(line) if len(line) <= 160 else None
            if typed:
                value, kind = ns(*typed.groups()[1:]), typed[1].lower()
            elif plain and SLACK_FORM_KEYS.get(plain[3]) == "worst_reported_data_path_slack_ns":
                value, kind = ns(plain[1], plain[2]), "data_path"
            elif plain and plain[3] not in SLACK_FORM_KEYS and index in failing_constraints:
                value, kind = ns(plain[1], plain[2]), "untyped"
            elif index in failing_constraints and (bare := re.fullmatch(r"Slack:[ \t]*"+TIME, line)):
                value, kind = ns(*bare.groups()), "untyped"
            else:
                continue
            if value < 0:
                current = {"constraint_index": index, "slack_ns": format(value, "f"),
                           "kind": kind}
            continue
        if current is None:
            continue
        match = PATH_ENDPOINT.fullmatch(line)
        if match:
            name = endpoint_name(match[2])
            key = match[1].lower()
            if key in current:
                raise ValueError("duplicate path endpoint")
            current[key] = name
            # Primitive labels are a fixed enumeration, not free-form report text.
            if name is not None and match[3] in ("FF", "RAM", "ROM", "PAD", "LATCH", "LUT", "DSP", "IOB"):
                current[key + "_type"] = match[3]
        elif match := PATH_DELAY.fullmatch(line):
            record_fact(current, "data_path_delay_ns", format(ns(match[1], match[2]), "f"))
            if match[3] is not None:
                record_fact(current, "logic_levels", int(match[3]))
        elif match := PATH_CLOCK.fullmatch(line):
            record_fact(current, match[1].lower() + "_clock", endpoint_name(match[2]))
    finish()
    return summary, records, incomplete


def timing_paths_result(metadata, identity, command, deadline, page):
    if (not isinstance(identity.get("project"), str) or not NAME.fullmatch(identity["project"]) or
            identity.get("profile") != "ise14-implementation"):
        return fail("ISE_RESULT_INVALID")
    if metadata["state"] == "running":
        return fail("ISE_TIMING_JOB_NOT_COMPLETE")
    artifact = next((a for a in metadata["artifacts"] if a["name"] == TIMING_ARTIFACT), None)
    if artifact is None:
        return fail("ISE_TIMING_ARTIFACT_MISSING")
    if not 0 < artifact["bytes"] <= MAX_REPORT:
        return fail("ISE_TIMING_ARTIFACT_SIZE_INVALID")
    content = verified_report(artifact, metadata, identity, command, deadline)
    if isinstance(content, dict):
        return content
    try:
        summary, records, incomplete = parse_failing_paths(content)
    except ValueError:
        return fail("ISE_TIMING_REPORT_UNRECOGNIZED")
    start = page * PATH_PAGE_SIZE
    if page and start >= len(records):
        return fail("ISE_TIMING_PATH_PAGE_OUT_OF_RANGE")
    answer = {"ok": True, "tool": "build_result", "job_id": metadata["job_id"],
              "state": metadata["state"], "artifact": artifact, "schema_version": 1,
              "reported_timing_errors": summary["overall"]["timing_errors"],
              "reported_path_samples": len(records), "incomplete_path_samples": incomplete,
              "coverage": "reported_samples_only",
              "page": page, "next_page": page + 1 if start + PATH_PAGE_SIZE < len(records) else None,
              "paths": records[start:start + PATH_PAGE_SIZE]}
    if time.monotonic() >= deadline:
        return fail("ISE_RPC_DEADLINE")
    if len(json.dumps(answer)) > MAX_EVIDENCE:
        return fail("ISE_TIMING_EVIDENCE_TOO_LARGE")
    return answer


PAGE_FIELDS = {
    "job_id", "state", "exit_code", "project", "profile", "artifacts",
    "chunk_offset", "next_offset", "chunk_eof", "chunk_base64",
    "logs_truncated", "log_categories",
}


def verified_report(artifact, metadata, identity, command, deadline):
    size = artifact["bytes"]
    content = bytearray()
    args = {"job_id": metadata["job_id"], "artifact": artifact["name"]}
    page_size = report_page_size(artifact["name"])
    for offset in range(0, size, page_size):
        reply = worker_rpc("build_result", dict(args, offset=offset), command, deadline)
        if not reply["ok"]:
            return reply
        page = reply["data"]
        end = min(offset + page_size, size)
        # Go omits the first zero offset and false EOF. The worker does not
        # echo the name. Each correlated request pins it, and the final digest
        # binds all returned bytes to that exact named metadata entry.
        start = page.get("chunk_offset", 0)
        next_offset = page.get("next_offset")
        eof = page.get("chunk_eof", False)
        encoded = page.get("chunk_base64")
        if (page.keys() - PAGE_FIELDS or page.get("logs_truncated", False) is not False or
                page.get("log_categories") != [] or not valid_job_result(page) or
                any(page.get(key) != identity.get(key)
                    for key in ("job_id", "state", "exit_code", "project", "profile")) or
                page.get("artifacts") != [] or
                type(start) != int or start != offset or
                type(next_offset) != int or next_offset != end or
                type(eof) != bool or eof != (end == size) or
                not isinstance(encoded, str) or len(encoded) != 4 * ((end - offset + 2) // 3)):
            return fail("ISE_TIMING_CHUNK_INVALID")
        try:
            decoded = base64.b64decode(encoded, validate=True)
        except ValueError:
            return fail("ISE_TIMING_CHUNK_INVALID")
        if len(decoded) != end - offset or base64.b64encode(decoded).decode("ascii") != encoded:
            return fail("ISE_TIMING_CHUNK_INVALID")
        content.extend(decoded)
    if len(content) != size or hashlib.sha256(content).hexdigest() != artifact["sha256"]:
        return fail("ISE_TIMING_ARTIFACT_INTEGRITY_FAILED")
    return content


RESOURCE_NAMES = {
    "Slice Registers": "slice_registers",
    "Slice LUTs": "slice_luts",
    "LUT Flip Flop pairs used": "lut_flip_flop_pairs",
    "BUFG/BUFGMUXs": "bufg_bufgmux",
    "DSP48A1s": "dsp48a1",
    "RAMB16BWERs": "ramb16bwer",
    "RAMB8BWERs": "ramb8bwer",
    "Occupied Slices": "occupied_slices",
    "bonded IOBs": "bonded_iobs",
    "DCM/DCM_CLKGENs": "dcm_dcm_clkgen",
    "PLLs": "plls",
    "BUFIO2/BUFIO2_2CLKs": "bufio2",
    "BUFPLL/BUFPLL_MCBs": "bufpll",
    "BSCANs": "bscan",
    "ICAPs": "icap",
    "MCBs": "mcb",
    "IODELAY2s": "iodelay2",
    "OSERDES2s": "oserdes2",
    "ISERDES2s": "iserdes2",
}
RESOURCE_COUNT = r"(?:[0-9]{1,10}|[0-9]{1,3}(?:,[0-9]{3}){1,3})"
RESOURCE_ROW = re.compile(
    rf"({RESOURCE_COUNT})(?:[ 	]+out of[ 	]+({RESOURCE_COUNT})[ 	]+([0-9]{{1,3}})%)?"
)


DIAGNOSTIC = re.compile(
    r"^(WARNING|ERROR):[ \t]*(?:(HDLCompiler|Xst|NgdBuild|Map|Par|Route|Place|Timing|"
    r"PhysDesignRules|Bitgen|ConstraintSystem):([0-9]{1,6})(?=[ \t:-]|$))?"
)
DIAGNOSTIC_TOTAL = re.compile(
    r"Number of (errors|warnings)[ \t]*:[ \t]*([0-9]{1,10})[ \t]+"
    r"\([ \t]*([0-9]{1,10}) filtered\)"
)
SECURITY_NOTICE = re.compile(
    r"WARNING:Security:(?=([0-9]{2}))(?:42[ \t]+- Your software subscription period has lapsed\."
    r"|43[ \t]+- No license file was found in the standard Xilinx license\b"
    r"|44[ \t]+- Since no license file was found,)"
)
XST_PROPERTY_NOTICE = re.compile(
    r'WARNING:Xst - Value "[^"\r\n]*" of property "[^"\r\n]*" is not applicable\. '
    r'List of valid values is "[^"\r\n]*"'
)
ROUTING_PHASE = re.compile(r"Phase[ \t]+([0-9]{1,3})[ \t]*:[ \t]*([0-9]{1,10}) unrouted;.*")
MAX_DIAGNOSTIC_IDS = 32



# Match the verified first-line forms only. Captures other than the
# explicit numeric sample fields are never copied into the response.
OBJECT = r'[^ \t\r\n]{1,256}'
SOURCE_LINE = r'"[^"\r\n]{1,512}" Line [0-9]{1,7}: '
TIMING_PATH = r'Timing constraint PATH "[^"\r\n]{1,256}"'
FF_CONSTANT = r' has a constant value of [01] in block ' + OBJECT + r'\. This FF/Latch will be trimmed during the optimization process\.'
DIAGNOSTIC_FORMS = {
    "xst": {
        ("HDLCompiler", "1016"): ("hdl_port_unconnected", SOURCE_LINE + r'Port CLKFBDCM is not connected to this instance'),
        ("HDLCompiler", "1127"): ("hdl_unused_assignment", SOURCE_LINE + rf'Assignment to {OBJECT} ignored, since the identifier is never used'),
        ("HDLCompiler", "413"): ("hdl_width_truncation", SOURCE_LINE + r'Result of (?P<expression_bits>[0-9]{1,7})-bit expression is truncated to fit in (?P<target_bits>[0-9]{1,7})-bit target\.'),
        ("HDLCompiler", "634"): ("hdl_net_undriven", SOURCE_LINE + rf'Net {OBJECT} does not have a driver\.'),
        ("HDLCompiler", "872"): ("hdl_initial_value_used", SOURCE_LINE + rf'Using initial value of {OBJECT} since it is never assigned'),
        ("Xst", "1293"): ("xst_constant_trim", rf'FF/Latch {OBJECT}' + FF_CONSTANT),
        ("Xst", "1426"): ("xst_init_hinders_cleanup", rf'The value init of the FF/Latch {OBJECT} hinder the constant cleaning in the block {OBJECT}\.'),
        ("Xst", "1710"): ("xst_uninitialized_constant_trim", rf'FF/Latch {OBJECT} \(without init value\)' + FF_CONSTANT),
        ("Xst", "1895"): ("xst_dependent_constant_trim", rf'Due to other FF/Latch trimming, FF/Latch {OBJECT} \(without init value\)' + FF_CONSTANT),
        ("Xst", "2404"): ("xst_grouped_uninitialized_constant", rf'FFs/Latches {OBJECT} \(without init value\) have a constant value of 0 in block {OBJECT}\.'),
        ("Xst", "2677"): ("xst_unconnected_sequential_node", rf'Node {OBJECT} of sequential type is unconnected in block {OBJECT}\.'),
        ("Xst", "2848"): ("xst_property_ignored_on_primary_port", r'User-defined property "[^"\r\n]{1,256}"true"[^"\r\n]{1,256}" for signal' + OBJECT + rf' in unit {OBJECT} is ignored: not applicable to primary ports'),
        ("Xst", "2999"): ("xst_unconnected_signal_tied_to_init", r"Signal '[^'\r\n]{1,256}', unconnected in block '[^'\r\n]{1,256}', is tied to its initial value\."),
        ("Xst", "3035"): ("xst_index_range_mismatch", rf'Index value\(s\) does not match array range for signal {OBJECT}, simulation mismatch\.'),
        ("Xst", "647"): ("xst_unused_input", rf'Input {OBJECT} is never used\. This port will be preserved and left unconnected if it belongs to a top-level block or it belongs to a sub-block and the hierarchy of this sub-block is preserved\.'),
        ("Xst", "653"): ("xst_undriven_signal_tied_to_ground", rf'Signal {OBJECT} is used but never assigned\. This sourceless signal will be automatically connected to value GND\.'),
    },
    "map": {
        ("Timing", "3223"): ("timing_path_tig_ignored", TIMING_PATH + r' TIG ignored during timing analysis\.'),
    },
    "par": {
        ("Timing", "3223"): ("timing_path_tig_ignored", TIMING_PATH + r' TIG; ignored during timing analysis\.'),
        ("Par", "283"): ("par_loadless_signal_summary", r'There are (?P<loadless_signals>[0-9]{1,7}) loadless signals in this design\. This design will cause Bitgen to issue DRC warnings\.'),
        ("Par", "288"): ("par_signal_without_load", rf'The signal {OBJECT} has no load\.  PAR will not attempt to route this signal\.'),
    },
    "trce": {
        ("Timing", "3223"): ("timing_path_diagnostic_header", TIMING_PATH),
    },
    "bitgen": {
        ("PhysDesignRules", "1441"): ("drc_pin_configuration_header", r'Issue with pin connections and/or configuration'),
        ("PhysDesignRules", "2410"): ("drc_bram_9k_header", r'This design is using one or more 9K Block RAMs'),
        ("PhysDesignRules", "367"): ("drc_signal_header", rf'The signal {OBJECT} is'),
    },
}
DIAGNOSTIC_FORMS = {
    stage: {key: (name, re.compile(r'[ \t]+-[ \t]+' + pattern))
            for key, (name, pattern) in forms.items()}
    for stage, forms in DIAGNOSTIC_FORMS.items()
}
MAX_CONTEXT_SAMPLES_PER_FORM = 2
MAX_CONTEXT_LINE = 1024


def parse_implementation_report(content, stage):
    if (content and not content.endswith(b"\n")) or b"\0" in content:
        raise ValueError("incomplete stage report")
    utilization = {}
    totals = {}
    counts = dict.fromkeys(("warning", "error"), 0)
    unidentified = counts.copy()
    categories = {}
    identifiers = {}
    identifiers_truncated = False
    context = {}
    context_missing = counts.copy()
    detail_missing = counts.copy()
    samples = {}
    samples_truncated = 0
    verified_forms = DIAGNOSTIC_FORMS.get(stage, {})
    phases = {}
    fully_routed = False
    for line in content.decode("utf-8", errors="replace").split("\n"):
        line = line.strip()
        if match := DIAGNOSTIC.match(line):
            severity, category, code = match.groups()
            severity = severity.lower()
            counts[severity] += 1
            form = None
            if stage in ("map", "par", "bitgen") and (notice := SECURITY_NOTICE.match(line)):
                category, code = "Security", notice[1]
                form = "security_notice_" + code
                detail_missing[severity] += 1
            elif stage == "xst" and XST_PROPERTY_NOTICE.fullmatch(line):
                form = "xst_property_value_not_applicable"
                detail_missing[severity] += 1
            elif (severity == "warning" and len(line) <= MAX_CONTEXT_LINE and
                  (rule := verified_forms.get((category, code))) and
                  (details := rule[1].fullmatch(line, match.end()))):
                form = rule[0]
                if form != "par_loadless_signal_summary":
                    detail_missing[severity] += 1
                if fields := details.groupdict():
                    values = tuple(int(value) for value in fields.values())
                    group = samples.setdefault(form, {})
                    if values in group:
                        group[values]["count"] += 1
                    elif len(group) < MAX_CONTEXT_SAMPLES_PER_FORM:
                        group[values] = {**dict(zip(fields, values)), "count": 1}
                    else:
                        samples_truncated += 1
            if form is None:
                context_missing[severity] += 1
            else:
                context[form] = context.get(form, 0) + 1
            if category is None:
                unidentified[severity] += 1
            else:
                category_key = (severity, category)
                categories[category_key] = categories.get(category_key, 0) + 1
                key = (severity, category, int(code))
                if key in identifiers or len(identifiers) < MAX_DIAGNOSTIC_IDS:
                    identifiers[key] = identifiers.get(key, 0) + 1
                else:
                    identifiers_truncated = True
        if match := DIAGNOSTIC_TOTAL.fullmatch(line):
            severity, total, filtered = match.groups()
            record_fact(totals, severity[:-1], {"total": int(total), "filtered": int(filtered)})
        if stage == "par":
            if match := ROUTING_PHASE.fullmatch(line):
                phase, unrouted = map(int, match.groups())
                record_fact(phases, phase, unrouted)
            if line == "Updating file: design.ncd with current fully routed design.":
                fully_routed = True
        if stage not in ("map", "par"):
            continue
        label, _, value = line.partition(":")
        key = RESOURCE_NAMES.get(label.removeprefix("Number of "))
        if key is None or not label.startswith("Number of "):
            continue
        match = RESOURCE_ROW.fullmatch(value.strip())
        if match is None:
            raise ValueError("invalid utilization row")
        used, total, percent = (int(field.replace(",", "")) if field is not None else None
                                for field in match.groups())
        row = {"used": used}
        if total is not None:
            if not total or used > total or percent > 100:
                raise ValueError("inconsistent utilization row")
            row.update(available=total, percent=percent)
        record_fact(utilization, key, row)
    context_incomplete = (not content or any(context_missing.values()) or
                          any(detail_missing.values()) or samples_truncated or
                          any(totals[key]["total"] != counts[key] for key in totals))
    facts = {
        "observed_counts": counts if content else dict.fromkeys(counts),
        "unidentified_counts": unidentified if content else dict.fromkeys(counts),
        "reported_counts": {severity: totals.get(severity) for severity in counts},
        "diagnostic_categories": [{"severity": severity, "category": category, "count": count}
                                  for (severity, category), count in sorted(categories.items())],
        "diagnostic_ids": [{"severity": severity, "category": category, "id": code, "count": count}
                           for (severity, category, code), count in sorted(identifiers.items())],
        "diagnostic_ids_truncated": identifiers_truncated,
        "diagnostic_context": {
            "status": "incomplete" if context_incomplete else "complete",
            "form_counts": context,
            "missing_counts": context_missing if content else dict.fromkeys(counts),
            "detail_missing_counts": detail_missing if content else dict.fromkeys(counts),
            "samples": {form: list(group.values()) for form, group in samples.items()},
            "sample_truncated_count": samples_truncated if content else None,
        },
    }
    if stage in ("map", "par"):
        facts["utilization"] = utilization
    if stage == "par":
        last_phase = max(phases, default=None)
        unrouted = phases.get(last_phase)
        # The message can describe an intermediate saved design. Require
        # corroborating final-phase evidence before reporting full routing.
        status = ("unrouted" if unrouted else
                  "fully_routed" if unrouted == 0 and fully_routed else "unknown")
        facts["routing"] = {"status": status, "last_reported_phase": last_phase,
                            "last_reported_unrouted": unrouted}
    return facts


# TRACE -v reports contain per-constraint details followed by an overall summary.
COUNT = r"([0-9]{1,10})"
TIME = r"([+-]?[0-9]{1,9}(?:\.[0-9]{1,9})?)\s*(ns|ps)"
ERRORS = re.compile(
    rf"{COUNT} timing errors? detected\.?(?:\s*\(\s*{COUNT} setup errors?\s*,"
    rf"\s*{COUNT} hold errors?(?:\s*,\s*{COUNT} component switching limit errors?)?\s*\))?\.?$", re.I)
COMPONENT_ERRORS = re.compile(
    rf"{COUNT} timing errors? detected\. \({COUNT} component switching limit errors?\)", re.I)
ANALYZED = re.compile(
    rf"{COUNT} paths? analyzed,\s*{COUNT} endpoints? analyzed,\s*{COUNT} failing endpoints?\.?", re.I)
CONSTRAINT = re.compile(
    r"Timing constraint:\s*(?:[^=]{1,256}=\s*)?"
    r"(PERIOD|OFFSET|FROM|MAXDELAY|TIG)\b(.*)", re.I)
TIMESPEC = r"TS[A-Za-z0-9_]{1,62}"
CLOCK_GROUP = r"(?:PRD[A-Za-z0-9_]{1,61}|crg_clkout)"
NAMED_PERIOD = re.compile(
    rf'Timing constraint:[ \t]+({TIMESPEC})[ \t]*=[ \t]*PERIOD[ \t]+TIMEGRP[ \t]+"({CLOCK_GROUP})"[ \t]+(.{{1,100}})'
)
DERIVED_PERIOD = re.compile(rf"({TIMESPEC})[ \t]*/[ \t]*([0-9]{{1,9}}(?:\.[0-9]{{1,9}})?);?")
PATH_TIG = re.compile(rf'Timing constraint:[ \t]+PATH[ \t]+"({TIMESPEC}_path)"[ \t]+TIG;')
CONSTRAINT_TIME = re.compile(rf"(?<![\w.]){TIME}(?=[\s;]|$)", re.I)
SLACK = re.compile(rf"Slack\s*\((setup|hold) path\)\s*:\s*{TIME}(?=\s|$)", re.I)
UNTYPED_SLACK = re.compile(rf"Slack:[ \t]*{TIME}[ \t]+\((.*)\)")
SLACK_FORM_KEYS = {
    "requirement - (data path - clock path skew + uncertainty)": "worst_reported_data_path_slack_ns",
    "period - (min low pulse limit / (low pulse / period))": "worst_reported_component_low_pulse_slack_ns",
    "period - (min high pulse limit / (high pulse / period))": "worst_reported_component_high_pulse_slack_ns",
    "period - min period limit": "worst_reported_component_period_slack_ns",
}
MAXIMUM_FREQUENCY = re.compile(
    r"\(Maximum frequency:\s*([0-9]{1,9}(?:\.[0-9]{1,9})?)\s*MHz\)", re.I)
MINIMUM_PERIOD = re.compile(rf"Minimum period(?:\s+is\s+|\s*:\s*){TIME}(?=\s|[.(\x7b]|$)", re.I)
COVERAGE = re.compile(
    rf"Constraints cover\s+{COUNT} paths?,\s+{COUNT} nets?,?\s+and\s+{COUNT} connections?\.?", re.I)
TIMING_SCORE = re.compile(rf"Timing (?:errors\s*:\s*{COUNT}\s+)?(?:score\s*:\s*){COUNT}"
                          rf"(?:\s*\(\s*Setup/Max\s*:\s*{COUNT}\s*,\s*Hold\s*:\s*{COUNT}\s*\))?", re.I)
TIMING_CONCLUSIONS = {
    "all constraints were met.": True,
    "not all constraints were met.": False,
    "timing constraints are not met.": False,
}
DATA_SHEET_SEPARATOR = re.compile(r"-{3,256}")
DATA_SHEET_UNITS = "all values displayed in nanoseconds (ns)"
DATA_SHEET_BODY_LIMIT = 8
DATA_SHEET_NAME = r"[\w./<>\[\]$()-]{1,256}"
DATA_SHEET_DELAY = r"[+-]?[0-9]{1,9}\.[0-9]{1,9}(?:\([RFX]\))?"
DATA_SHEET_TABLE_LINE = re.compile(
    rf"(?:[-+|]{{3,256}}"
    rf"|(?:Clock to (?:Setup|Hold) on destination clock|Setup/Hold to clock) {DATA_SHEET_NAME}"
    rf"|Clock {DATA_SHEET_NAME} to Pad|Pad to Pad"
    rf"|\|\s*Src:Rise\|\s*Src:Fall\|\s*Src:Rise\|\s*Src:Fall\|"
    rf"|Source Clock\s*\|Dest:Rise\|Dest:Rise\|Dest:Fall\|Dest:Fall\|"
    rf"|\|?\s*(?:(?:Source (?:Clock|Pad)|Destination Pad|Setup to|Hold to|"
    rf"Src/Dest|(?:Rise|Fall)/(?:Rise|Fall)|clk \(edge\)|to PAD|Delay)?\s*\|\s*){{1,5}}"
    rf"|(?P<row>\|?\s*{DATA_SHEET_NAME}\s*\|(?:\s*{DATA_SHEET_NAME}\s*\|)?"
    rf"(?:\s*(?:N/A)?\s*\|){{0,3}}\s*{DATA_SHEET_DELAY}\s*\|"
    rf"(?:\s*(?:{DATA_SHEET_DELAY}|N/A)?\s*\|){{0,3}}))",
    re.I,
)


def ns(value, unit):
    return Decimal(value).scaleb(-3 if unit.lower() == "ps" else 0)


def record_fact(section, key, value):
    if key in section and section[key] != value:
        raise ValueError("conflicting timing facts")
    section[key] = value


def parse_timing_report(content):
    overall = {}
    constraints = []
    current = None
    in_summary = False
    saw_header = False
    saw_no_constraints = False
    preceding_conclusions = set()
    data_sheet_lines = None
    data_sheet_valid = False
    data_sheet_has_row = False
    for line in content.decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        conclusion = TIMING_CONCLUSIONS.get(line.lower())
        if re.match(r"Release\s+14\.7\s+Trace\b", line, re.I):
            saw_header = True
        if re.fullmatch(r"(?:Timing\s+)?Summary(?:\s+of\s+Timing\s+Analysis)?\s*[:.]*", line, re.I):
            # TRACE can put a Data Sheet report between its conclusion and summary.
            if line.lower() == "timing summary:":
                for preceding_conclusion in preceding_conclusions:
                    record_fact(overall, "vendor_reported_all_constraints_met", preceding_conclusion)
            if in_summary or (re.fullmatch(r"Timing\s+summary:", line, re.I) and
                              (data_sheet_lines is None or (data_sheet_valid and data_sheet_has_row))):
                for preceding_conclusion in preceding_conclusions:
                    record_fact(overall, "all_constraints_met", preceding_conclusion)
            current = None
            in_summary = True
            preceding_conclusions.clear()
            data_sheet_lines = None
            continue
        if data_sheet_lines is not None:
            data_sheet_lines += 1
            if conclusion is not None and preceding_conclusions - {conclusion}:
                raise ValueError("conflicting timing facts")
            if data_sheet_lines == 1:
                valid_line = DATA_SHEET_SEPARATOR.fullmatch(line)
            elif data_sheet_lines == 2:
                valid_line = line.lower() == DATA_SHEET_UNITS
            else:
                valid_line = (data_sheet_lines <= DATA_SHEET_BODY_LIMIT + 1 and
                              len(line) <= 256 and DATA_SHEET_TABLE_LINE.fullmatch(line))
                if valid_line and valid_line["row"]:
                    data_sheet_has_row = True
            data_sheet_valid = data_sheet_valid and bool(valid_line)
        elif line.lower() == "data sheet report:":
            data_sheet_lines = 0
            data_sheet_valid = True
            data_sheet_has_row = False
            current = None
            in_summary = False
            continue
        elif conclusion is None:
            if in_summary:
                for preceding_conclusion in preceding_conclusions:
                    record_fact(overall, "all_constraints_met", preceding_conclusion)
            preceding_conclusions.clear()
        else:
            preceding_conclusions.add(conclusion)
        if line.lower().startswith("timing constraint:"):
            preceding_conclusions.clear()
            in_summary = False
            if len(constraints) == 64:
                raise ValueError()
            match = CONSTRAINT.fullmatch(line)
            kind = match[1].lower() if match else "other"
            if re.match(r"Timing constraint:\s*Default period analysis\b", line, re.I):
                kind = "default_period"
            path = PATH_TIG.fullmatch(line)
            if path:
                kind = "tig"
            current = {"index": len(constraints) + 1, "type": kind}
            constraints.append(current)
            if path:
                current["path_group"] = path[1]
            if period := NAMED_PERIOD.fullmatch(line):
                current.update(timespec=period[1], clock_group=period[2])
                if relation := DERIVED_PERIOD.fullmatch(period[3]):
                    divisor = Decimal(relation[2])
                    if divisor <= 0:
                        raise ValueError("invalid period divisor")
                    current.update(reference_timespec=relation[1], frequency_ratio=divisor)
            if kind in ("period", "offset"):
                # Ignore quoted clock/group names when finding the target.
                value = CONSTRAINT_TIME.search(re.sub(r'"[^"]*"', '""', match[2]))
                if value:
                    current["requested_" + kind + "_ns"] = ns(*value.groups())
            continue
        target = current if current is not None else overall
        if (match := ERRORS.fullmatch(line)) and (current is not None or in_summary):
            for key, value in zip(("timing_errors", "setup_errors", "hold_errors",
                                   "component_switching_limit_errors"), match.groups()):
                if value is None:
                    continue
                record_fact(target, key, int(value))
        if (match := COMPONENT_ERRORS.fullmatch(line)) and (current is not None or in_summary):
            record_fact(target, "timing_errors", int(match[1]))
            record_fact(target, "component_switching_limit_errors", int(match[2]))
        if (match := ANALYZED.fullmatch(line)) and (current is not None or in_summary):
            for key, value in zip(("paths_analyzed", "endpoints_analyzed", "failing_endpoints"), match.groups()):
                record_fact(target, key, int(value))
        if current is not None:
            key = None
            if match := SLACK.match(line):
                key = "worst_reported_" + match[1].lower() + "_slack_ns"
                value = ns(*match.groups()[1:])
            elif len(line) <= 160 and (match := UNTYPED_SLACK.fullmatch(line)):
                key = SLACK_FORM_KEYS.get(match[3])
                value = ns(match[1], match[2])
            if key is not None:
                current[key] = min(current.get(key, value), value)
        if (match := MINIMUM_PERIOD.match(line)) and (current is not None or in_summary):
            value = ns(*match.groups())
            previous = target.get("minimum_period_ns")
            if previous is None or value >= previous:
                if previous != value:
                    target.pop("maximum_frequency_mhz", None)
                target["minimum_period_ns"] = value
                if frequency := MAXIMUM_FREQUENCY.search(line):
                    target["maximum_frequency_mhz"] = frequency[1]
        if re.fullmatch(r"No timing constraints (?:were |are )?found\.?", line, re.I):
            saw_no_constraints = True
        if in_summary:
            if match := COVERAGE.fullmatch(line):
                for key, value in zip(("covered_paths", "covered_nets", "covered_connections"), match.groups()):
                    record_fact(overall, key, int(value))
            if match := TIMING_SCORE.fullmatch(line):
                errors, score, setup_score, hold_score = match.groups()
                if errors is not None:
                    record_fact(overall, "timing_errors", int(errors))
                record_fact(overall, "timing_score", int(score))
                if setup_score is not None:
                    record_fact(overall, "setup_score", int(setup_score))
                    record_fact(overall, "hold_score", int(hold_score))
    if in_summary:
        for preceding_conclusion in preceding_conclusions:
            record_fact(overall, "all_constraints_met", preceding_conclusion)
    if (not saw_header or "timing_errors" not in overall or
            not content.endswith(b"\n") or b"\0" in content):
        raise ValueError("incomplete TRACE report")
    named = {}
    for constraint in constraints:
        if "timespec" in constraint:
            name = constraint["timespec"]
            if name in named:
                raise ValueError("duplicate timespec")
            named[name] = constraint
    absolute_periods = {name: constraint["requested_period_ns"]
                        for name, constraint in named.items()
                        if "requested_period_ns" in constraint and "reference_timespec" not in constraint}
    for constraint in constraints:
        reference = absolute_periods.get(constraint.get("reference_timespec"))
        if reference is not None and reference > 0:
            constraint["requested_period_ns"] = reference / constraint["frequency_ratio"]
    explicit = [c for c in constraints if c["type"] not in ("default_period", "tig")]
    if not explicit:
        state = ("unconstrained" if saw_no_constraints or constraints or
                 overall.get("covered_paths") == 0 else "unknown")
    elif (not overall.get("covered_paths") or "timing_score" not in overall or
          "all_constraints_met" not in overall or
          any(not c.get("paths_analyzed") or c.get("timing_errors") is None or
              c["type"] == "other" or
              (c["type"] in ("period", "offset") and f'requested_{c["type"]}_ns' not in c)
              for c in explicit)):
        state = "incomplete"
    else:
        state = "constrained"
    conclusion = overall.pop("all_constraints_met", None)
    if conclusion is not None:
        record_fact(overall, "vendor_reported_all_constraints_met", conclusion)
    if state == "constrained":
        observed_violation = any(
            c["timing_errors"] > 0 or c.get("failing_endpoints", 0) > 0 or
            any(value < 0 for key, value in c.items() if key.endswith("_slack_ns"))
            for c in explicit
        )
        if conclusion != (overall["timing_errors"] == 0 and overall["timing_score"] == 0) or (
                conclusion and observed_violation):
            raise ValueError("contradictory timing conclusion")
        overall["all_constraints_met"] = conclusion
    # Missing counts are unknown. Timing scores are penalties in the report,
    # and are never used to infer a setup or hold error count.
    for key in ("setup_errors", "hold_errors", "component_switching_limit_errors"):
        overall.setdefault(key, None)
    for section in [overall, *constraints]:
        for key, value in section.items():
            if isinstance(value, Decimal):
                section[key] = format(value, "f")
    return {"constraint_status": state, "overall": overall, "constraints": constraints}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate response key")
        result[key] = value
    return result


def worker_rpc(name, args, command, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return fail("ISE_RPC_DEADLINE")
    docker = ["docker","exec","--user","0:0",WORKER,"python","-c",
              RPC_CLIENT,name,json.dumps(args,sort_keys=True)]
    log_page = is_log_page(name, args)
    timeout = min(45, remaining)
    run = command(docker, timeout, ise_log_page=True) if log_page else command(docker, timeout)
    if time.monotonic() >= deadline:
        return fail("ISE_RPC_DEADLINE")
    if run.get("error") == "timeout":
        return fail("ISE_RPC_TIMEOUT")
    if run.get("error") == "ISE_RPC_RESPONSE_TOO_LARGE":
        return fail("ISE_RPC_RESPONSE_TOO_LARGE")
    raw = run.get("stdout") or ""
    if len(raw.encode("utf-8")) >= (MAX_LOG_RPC_OUTPUT if log_page else MAX_RPC_OUTPUT):
        return fail("ISE_RPC_RESPONSE_TOO_LARGE")
    try:
        reply = json.loads(raw, object_pairs_hook=unique_keys)
    except (ValueError, TypeError):
        return fail("ISE_RPC_UNREADABLE")
    if not isinstance(reply, dict):
        return fail("ISE_RPC_UNREADABLE")
    if reply.get("ok") is False:
        category = reply.get("category")
        if isinstance(category, str) and re.fullmatch(r"[A-Z][A-Z_0-9]{0,63}", category):
            return fail(category)
        return fail("ISE_RPC_ERROR")
    if reply.get("ok") is not True or not run.get("ok") or not isinstance(reply.get("data"), dict):
        return fail("ISE_RPC_ERROR")
    return reply


def call_worker(request,command):
    try:
        name,args=validate_tool(request)
        deadline = time.monotonic() + REQUEST_SECONDS

        def bounded_command(argv, timeout, **options):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ValueError("ISE_RPC_DEADLINE")
            return command(argv, min(timeout, remaining), **options)

        validate_worker(bounded_command)
        if name=="diagnose":
            check=bounded_command(["docker","exec","--user","0:0",WORKER,"python","-c",WORKER_PROBE],20)
            try:
                signals=json.loads((check.get("stdout") or "").strip())
            except (ValueError,TypeError):
                return fail("ISE_WORKER_DIAGNOSTIC_UNAVAILABLE")
            approved={"project_directory","project_manifest_readable","project_verilog_readable",
                      "project_constraints_readable","results_directory","results_writable",
                      "ise_settings_readable","license_file_readable"}
            if set(signals)!=approved or any(type(x)!=bool for x in signals.values()):
                return fail("ISE_WORKER_DIAGNOSTIC_INVALID")
            return dict({"ok":True,"tool":"diagnose"},**signals)
        selector = args.pop("artifact") if name == "build_result" else ""
        timing = selector == TIMING_ARTIFACT
        paths = PATH_SELECTOR.fullmatch(selector)
        reply = worker_rpc(name, args, bounded_command, deadline)
        if not reply["ok"]:
            return reply
        data = reply["data"]
        result = filtered_result(name, data)
        if name == "build_result" and result["ok"]:
            if result["job_id"] != args["job_id"]:
                return fail("ISE_RESULT_JOB_MISMATCH")
            if selector == ROUTED_IDENTITY or REFERENCE_SELECTOR.fullmatch(selector):
                return routed_result(result, data, selector, bounded_command, deadline)
            if paths:
                return timing_paths_result(result, data, bounded_command, deadline, int(paths[1]))
            if timing:
                return timing_result(result, data, bounded_command, deadline)
        return result
    except ValueError as exc:
        return fail(str(exc))
    except Exception:
        return fail("ISE_PROXY_INTERNAL_ERROR")
