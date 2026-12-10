#!/usr/bin/env python3
"""Restricted Docker broker: only this service gets the user rootless socket.

The MCP manager communicates through private RPC, not via direct Docker access.
"""
import json, os, socket, subprocess, threading
import select
import re
import time
from pathlib import Path
import dev_source
import ise_proxy
import ise_staging
import ise_setup
import ise_acceptance
S="/rpc/panolab.sock"
W=os.environ["PANOLAB_WORKSPACE_HOST"]
REPO=os.environ["PANOLAB_REPO_HOST"]
CODEX_AUTH=os.environ["PANOLAB_CODEX_AUTH_HOST"]
# Rootless namespace UID 0 maps to the ordinary host owner, enabling
# existing private 0700 mounts without changing host permissions.
# Enforce rootless Engine identity before honoring this owner-mapped mode.
ROOTLESS_MODE=os.environ.get("PANOLAB_ROOTLESS_MODE") == "1"
SINGLE_TREE=os.environ.get("PANOLAB_SINGLE_TREE") == "1"
USB_PROFILE=os.environ.get("PANOLAB_DEV_USB_PROFILE", "disabled")
USB_CONFIG=os.environ.get("PANOLAB_CONFIG_DIR", "")
dev_source.usb_binds(USB_PROFILE, USB_CONFIG)
if USB_PROFILE != "disabled" and not (SINGLE_TREE and ROOTLESS_MODE):
    raise ValueError("USB profile requires rootless single-tree dev")
TRUSTED_MAINTENANCE=ROOTLESS_MODE and not SINGLE_TREE and os.environ.get("PANOLAB_TRUSTED_MAINTENANCE") == "1"
MAINTENANCE="panolab-direct-trusted-maintenance"
CONTAINER_DEV_USER="0:0" if ROOTLESS_MODE else "1000:1000"
DEV="panolab-direct-dev-1"
NAMES=(DEV,"panolab-direct-connect-setup-1","panolab-direct-connect-tunnel-1")
lock=threading.Lock()

def capture_ise_log_page(args, timeout):
    deadline = time.monotonic() + timeout
    limit = ise_proxy.MAX_LOG_RPC_OUTPUT
    output = bytearray()
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        try:
            while len(output) < limit:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
                    return dict(ok=False, error="timeout")
                chunk = os.read(process.stdout.fileno(), limit - len(output))
                if not chunk:
                    remaining = deadline - time.monotonic()
                    status = process.wait(timeout=max(0, remaining))
                    return dict(ok=status == 0, stdout=output.decode("ascii"))
                output.extend(chunk)
            return dict(ok=False, error="ISE_RPC_RESPONSE_TOO_LARGE")
        finally:
            if process.poll() is None:
                process.kill()


def command(args,timeout=120,*,ise_log_page=False):
    try:
        if ise_log_page:
            if (len(args) != 10 or args[:8] != ["docker","exec","--user","0:0",
                    ise_proxy.WORKER,"python","-c",ise_proxy.RPC_CLIENT] or
                    not ise_proxy.is_large_page(args[8], json.loads(args[9]))):
                return dict(ok=False, error="ISE_LOG_CAPTURE_REQUEST_INVALID")
            return capture_ise_log_page(args, timeout)
        p=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
        return dict(ok=p.returncode==0,exit_code=p.returncode,stdout=p.stdout[-24000:],stderr=p.stderr[-12000:])
    except subprocess.TimeoutExpired:
        return dict(ok=False,error="timeout")
    except Exception as e:
        return dict(ok=False,error=type(e).__name__)

# Fixed receiver, executed only by the existing broker after verified MCP
# retrieval. No caller-supplied paths, shell, or new mount.
BITSTREAM_RECEIVER = r"""
import hashlib, os, re, stat, sys, secrets
job, digest, size_text = sys.argv[1:]
if not re.fullmatch(r"[0-9]{10,25}", job) or not re.fullmatch(r"[a-f0-9]{64}", digest):
    raise ValueError("invalid artifact identity")
size = int(size_text)
if not 0 < size <= 8 * 1024 * 1024:
    raise ValueError("invalid artifact size")
data = sys.stdin.buffer.read(size+1)
if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
    raise ValueError("artifact integrity failed")
directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
root = os.open("/repo", directory)
try:
    build = os.open("build", directory, dir_fd=root)
    try:
        try:
            os.mkdir("ise-artifacts", 0o700, dir_fd=build)
        except FileExistsError:
            pass
        dest = os.open("ise-artifacts", directory, dir_fd=build)
        try:
            name = job + ".bit"
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dest)
            except FileNotFoundError:
                fd = None
            if fd is not None:
                with os.fdopen(fd, "rb") as f:
                    info = os.fstat(f.fileno())
                    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                            info.st_size != size or info.st_mode & 0o077 or
                            hashlib.sha256(f.read(size+1)).hexdigest() != digest):
                        raise ValueError("existing artifact differs")
                print("ALREADY_PRESENT")
            else:
                tmp = ".export-" + secrets.token_hex(12)
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                             os.O_NOFOLLOW, 0o600, dir_fd=dest)
                try:
                    with os.fdopen(fd, "wb") as f:
                        f.write(data)
                        f.flush()
                        os.fsync(f.fileno())
                    # Atomic publication without replacing an existing file.
                    os.link(tmp, name, src_dir_fd=dest, dst_dir_fd=dest,
                            follow_symlinks=False)
                finally:
                    os.unlink(tmp, dir_fd=dest)
                os.fsync(dest)
                print("EXPORTED")
        finally:
            os.close(dest)
    finally:
        os.close(build)
finally:
    os.close(root)
"""


def publish_bitstream(job, artifact, data, deadline):
    if not SINGLE_TREE or not ROOTLESS_MODE or not verify_dev_sources(DEV):
        return ise_proxy.fail("ISE_EXPORT_DEVELOPMENT_NOT_ADMITTED")
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return ise_proxy.fail("ISE_RPC_DEADLINE")
    try:
        result = subprocess.run(
            ["docker", "exec", "-i", "--user", CONTAINER_DEV_USER, DEV,
             "python3", "-B", "-c", BITSTREAM_RECEIVER, job,
             artifact["sha256"], str(artifact["bytes"])],
            input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=min(30, remaining))
    except (OSError, subprocess.TimeoutExpired):
        return ise_proxy.fail("ISE_EXPORT_DESTINATION_UNAVAILABLE")
    if result.returncode or result.stdout.strip() not in (b"EXPORTED", b"ALREADY_PRESENT"):
        return ise_proxy.fail("ISE_EXPORT_DESTINATION_REJECTED")
    return {"ok":True, "tool":"build_result", "job_id":job, "state":"succeeded",
            "exit_code":0, "artifact":artifact,
            "path":"build/ise-artifacts/"+job+".bit",
            "already_present":result.stdout.strip()==b"ALREADY_PRESENT"}


def checked(name):
    if name not in NAMES:
        raise ValueError("container outside PanoLab allowlist")
    if not command(["docker","inspect",name],15)["ok"]:
        raise ValueError("container not present")
    return name

def repo_configured(name):
    if SINGLE_TREE:
        result = command(["docker", "inspect", "--format",
                          "{{json .Mounts}} {{json .HostConfig}}", name], 15)
        if not result["ok"]:
            raise ValueError("could not inspect USB dev configuration")
        mounts, end = json.JSONDecoder().raw_decode(result["stdout"])
        host = json.loads(result["stdout"][end:])
        return (W == REPO + "/build" and dev_source.single_tree_layout(
            mounts, host.get("Tmpfs") or {}, REPO, CODEX_AUTH,
            profile=USB_PROFILE, config=USB_CONFIG, host=host))
    result = command(["docker", "inspect", "--format",
                      "{{json .Mounts}} {{json .HostConfig.Tmpfs}}", name], 15)
    if not result["ok"]:
        raise ValueError("could not inspect dev mounts")
    mounts, end = json.JSONDecoder().raw_decode(result["stdout"])
    tmpfs=json.loads(result["stdout"][end:])
    return dev_source.mount_layout(mounts,tmpfs,REPO,W,CODEX_AUTH)

def verify_dev_sources(name):
    return repo_configured(name) and command(
        ["docker", "exec", "--user", CONTAINER_DEV_USER, name,
         "/bin/sh", "-ec", dev_source.SINGLE_TREE_PROBE if SINGLE_TREE else dev_source.PROBE], 30)["ok"]

def maintenance_identity(command_fn):
    # This is explicitly owner-trusted and temporary. The sidecar has the
    # ordinary user's rootless Docker socket, never host-root Docker.
    inspect=command_fn(["docker","inspect","--format",
       '{{.Name}}|{{.State.Running}}|{{index .Config.Labels "com.docker.compose.project"}}|{{.HostConfig.NetworkMode}}|{{.HostConfig.Privileged}}',
       MAINTENANCE],15)
    if not inspect.get("ok") or inspect.get("stdout","").strip()!=(
        "/"+MAINTENANCE+"|true|panolab-direct-external|none|false"):
        raise ValueError("trusted maintenance service unavailable or misconfigured")

# No new job database: consult the existing worker record and the actual
# development process namespace. The manager serializes request admission.
DEV_BUSY_PROBE = r"""
import os
me = os.getpid()
for name in os.listdir("/proc"):
    if not name.isdigit() or int(name) in (1, me):
        continue
    try:
        with open("/proc/"+name+"/stat") as stream:
            state = stream.read().rsplit(")",1)[1].split()[0]
        if state != "Z":
            print("busy")
            break
    except (IOError, IndexError):
        continue
else:
    print("idle")
"""
ISE_BUSY_PROBE = r"""
import os,json
root="/results/jobs"
ids=sorted([n for n in os.listdir(root) if n.isdigit() and
            os.path.isdir(os.path.join(root,n))],key=int)
if not ids:
    print(json.dumps({"job_id":"","state":"idle"}))
else:
    ident=ids[-1]
    f=open(os.path.join(root,ident,"job.json"))
    try:
        record=json.load(f)
    finally:
        f.close()
    if record.get("job_id")!=ident:
        raise ValueError("job record identity")
    print(json.dumps({"job_id":ident,"state":record["state"]}))
"""

def engineering_idle():
    # Owner-selected USB profiles retain ordinary serialized engineering admission.
    try:
        if not repo_configured(DEV):
            return {"ok":False,"error":"DEVELOPMENT_MOUNT_POLICY_FAILED"}
        dev=command(["docker","exec","--user",CONTAINER_DEV_USER,DEV,
                     "python3","-B","-c",DEV_BUSY_PROBE],15)
        state=dev.get("stdout","").strip()
        if not dev.get("ok") or state not in ("busy","idle"):
            return {"ok":False,"error":"ENGINEERING_STATE_UNAVAILABLE"}
        if state=="busy":
            return {"ok":False,"error":"ENGINEERING_BUSY"}
        ise_proxy.validate_worker(command)
        vendor=command(["docker","exec","--user","0:0",ise_proxy.WORKER,
                        "python","-c",ISE_BUSY_PROBE],15)
        if not vendor.get("ok"):
            return {"ok":False,"error":"ENGINEERING_STATE_UNAVAILABLE"}
        rec=json.loads(vendor["stdout"])
        if set(rec)!={"job_id","state"}:
            return {"ok":False,"error":"ENGINEERING_STATE_UNAVAILABLE"}
        if rec["state"]=="running":
            # The established worker status operation reconciles a stale
            # running record after an interrupted worker restart.
            status=ise_proxy.call_worker({"tool":"build_status",
                       "arguments":{"ID":rec["job_id"]}},command)
            if not status.get("ok"):
                return {"ok":False,"error":"ENGINEERING_STATE_UNAVAILABLE"}
            rec["state"]=status["state"]
        if rec["state"]=="running":
            return {"ok":False,"error":"ENGINEERING_BUSY"}
        if rec["state"] not in ("idle","succeeded","failed","cancelled","interrupted"):
            return {"ok":False,"error":"ENGINEERING_STATE_UNAVAILABLE"}
        return {"ok":True}
    except (OSError,ValueError,TypeError,KeyError):
        return {"ok":False,"error":"ENGINEERING_STATE_UNAVAILABLE"}

def managed_read(argv):
    return (isinstance(argv,list) and len(argv) in (5,7) and
            argv[:3]==["python3","-B","/repo/agent/launcher.py"] and
            argv[3] in ("status","result","tail") and
            isinstance(argv[4],str) and re.fullmatch("[0-9a-f]{32}",argv[4]) and
            (len(argv)==5 or (argv[3]=="tail" and argv[5]=="--bytes" and
                            isinstance(argv[6],str) and argv[6].isdigit())))

def single_tree_admission(r):
    a=r.get("action")
    if a=="engineering_idle":
        return engineering_idle()
    if a=="ise_stage" or (a=="ise_rpc" and r.get("tool")=="build_start"):
        return engineering_idle()
    if a=="ise_rpc" and r.get("tool")=="build_result":
        args=r.get("arguments")
        if isinstance(args,dict) and args.get("Artifact",args.get("artifact"))=="design.bit:export":
            return engineering_idle()
    if a=="exec":
        argv=r.get("argv")
        if not isinstance(argv,list) or not argv:
            return None
        if argv[0]=="@maintenance":
            return {"ok":False,"error":"OWNER_LOCAL_INFRASTRUCTURE_REQUIRED"}
        if argv[0]=="@ise14":
            if len(argv)>1 and argv[1] in ("stage","build_start"):
                return engineering_idle()
        elif argv[0] not in ("@setup","@ise-e2e") and not managed_read(argv):
            return engineering_idle()
    return None

def dispatch(r):
    a=r.get("action")
    if globals().get("SINGLE_TREE",False):
        admitted=single_tree_admission(r)
        if admitted is not None and (a=="engineering_idle" or not admitted.get("ok")):
            return admitted
    if a=="status":
        return command(["docker","ps","-a","--filter","name=panolab-direct","--format","{{.Names}} {{.Status}}"],20)
    if a in ("build","pull","create","attach_checkout"):
        return {"ok":False,"error":"OWNER_LOCAL_INFRASTRUCTURE_REQUIRED"}
    if a=="lifecycle":
        if globals().get("SINGLE_TREE",False):
            return {"ok":False,"error":"OWNER_LOCAL_INFRASTRUCTURE_REQUIRED"}
        op=r.get("operation")
        if op not in ("start","stop","restart"):
            raise ValueError("unsupported lifecycle action")
        name=checked(r.get("container"))
        if name==NAMES[2] and op=="stop":
            raise ValueError("refusing to stop the only remote tunnel; use restart instead")
        return command(["docker",op,name],90)
    if a=="logs":
        return command(["docker","logs","--tail","100",checked(r.get("container"))],30)
    if a=="ise_e2e":
        if r.get("operation") not in ("status","result"):
            return {"ok":False,"error":"OWNER_LOCAL_INFRASTRUCTURE_REQUIRED"}
        return ise_acceptance.interface(r["operation"],r.get("id"))
    if a=="exec" and isinstance(r.get("argv"),list) and r["argv"][:1]==["@ise-e2e"]:
        argv=r["argv"]
        if len(argv)==3 and argv[1] in ("status","result"):
            return ise_acceptance.interface(argv[1],argv[2])
        return {"ok":False,"error":"OWNER_LOCAL_INFRASTRUCTURE_REQUIRED"}
    if a=="ise_setup":
        # Setup is on-demand and not part of routine vendor compilation.
        # This path uses the ordinary manager's authenticated setup proxy;
        # no temporary maintenance service, installer action or Docker shell.
        return ise_setup.call_setup(r,command)
    if a=="exec" and isinstance(r.get("argv"),list) and r["argv"][:1]==["@setup"]:
        argv=r["argv"]
        if len(argv)!=2:
            raise ValueError("invalid setup inspection request")
        return ise_setup.call_setup({"operation":argv[1]},command)
    if a=="ise_rpc":
        return ise_proxy.call_worker(r,command,export=publish_bitstream if SINGLE_TREE else None)
    if a=="ise_stage":
        return ise_staging.stage_project(r.get("project"),command,W,os.environ["PANOLAB_DATA_DIR"])
    if a=="exec" and isinstance(r.get("argv"),list) and r["argv"][:1]==["@maintenance"]:
        if not TRUSTED_MAINTENANCE:
            raise ValueError("temporary trusted remote maintenance is disabled")
        argv=r["argv"][1:]
        if (not 1<=len(argv)<=32 or
            any(not isinstance(x,str) or not x or len(x)>8192 or "\x00" in x for x in argv)):
            raise ValueError("invalid trusted maintenance command")
        maintenance_identity(command)
        # Intentionally broad access ONLY inside the explicitly opted-in,
        # offline, rootless trusted maintenance sidecar. Never host root.
        return command(["docker","exec","--user","0:0",MAINTENANCE]+argv,170)
    if a=="exec" and isinstance(r.get("argv"),list) and r["argv"][:1]==["@ise14"]:
        # Compatibility shim for the existing remote dev_exec connector schema.
        # Only approved ISE tools and project staging are accepted here.
        argv=r["argv"]
        if not 2<=len(argv)<=4:
            raise ValueError("invalid ISE compatibility action")
        tool=argv[1]
        arguments={}
        if tool=="stage" and len(argv)==3:
            return ise_staging.stage_project(argv[2],command,W,os.environ["PANOLAB_DATA_DIR"])
        if tool=="build_start" and len(argv)==3:
            arguments={"Profile":"ise14-implementation","Project":argv[2]}
        elif tool in ("build_status","build_cancel","build_result") and len(argv)==3:
            arguments={"ID":argv[2]}
        elif tool=="build_result" and len(argv)==4:
            arguments={"ID":argv[2],"Artifact":argv[3]}
        elif tool in ("toolchain_info","diagnose") and len(argv)==2:
            arguments={}
        else:
            raise ValueError("ISE compatibility call has invalid arguments")
        return ise_proxy.call_worker({"tool":tool,"arguments":arguments},command)
    if a=="exec":
        checked(DEV)
        if not verify_dev_sources(DEV):
            raise ValueError("Development source mount admission failed")
        argv=r.get("argv")
        if not isinstance(argv,list) or not 1<=len(argv)<=20 or any(not isinstance(x,str) or len(x)>4096 or not x or "\x00" in x for x in argv):
            raise ValueError("invalid command arguments")
        user=r.get("user","dev")
        if user not in ("dev","root"):
            raise ValueError("unsupported dev user")
        return command(["docker","exec","--user","0:0" if user=="root" else CONTAINER_DEV_USER,DEV]+argv,180)
    raise ValueError("unknown action")

def handle(conn):
    with conn:
        try:
            conn.settimeout(185)
            raw=b""
            while not raw.endswith(b"\n"):
                b=conn.recv(4096)
                if not b: return
                raw+=b
                if len(raw)>65536: raise ValueError("request too large")
            with lock:
                answer=dispatch(json.loads(raw))
        except Exception as e:
            answer={"ok":False,"error":str(e)[:250]}
        conn.sendall((json.dumps(answer)+"\n").encode())

if ROOTLESS_MODE:
    engine=command(["docker","info","--format","{{json .SecurityOptions}}"],20)
    if not engine.get("ok") or '"name=rootless"' not in engine.get("stdout",""):
        raise SystemExit("PANOLAB_ROOTLESS_MODE requires a verified rootless Docker daemon")
os.makedirs("/rpc",exist_ok=True)
if os.path.exists(S): os.unlink(S)
sock=socket.socket(socket.AF_UNIX)
sock.bind(S)
os.chmod(S,0o666)
sock.listen(8)
while True:
    conn,_=sock.accept()
    threading.Thread(target=handle,args=(conn,),daemon=True).start()
