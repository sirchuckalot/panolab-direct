#!/usr/bin/env python3
"""Bounded content-addressed ISE staging using existing broker mounts.

The broker reads only the staging directory and publishes to the worker
project store. The worker's own project mount remains read-only. No Docker
helper or caller-controlled executable is used.
"""
import ise_proxy
BROKER = "panolab-direct-connect-docker-broker-1"

import hashlib,json,os,re,stat,shutil
NAME=re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
FILE=re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
PROJECT=re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,44}$")


# Scope: generated Verilog with literal $readmemh/$readmemb basenames.
# This is an input-closure check, not a general Verilog security parser.
TOKEN=re.compile(rb'//[^\r\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\$[A-Za-z_][A-Za-z0-9_$]*',re.S)
MEMREF=re.compile(rb'\s*\(\s*"([A-Za-z0-9][A-Za-z0-9_.-]{0,127}\.init)"\s*,')
INIT_DATA=re.compile(rb'[0-9A-Fa-f \t\r\n]*')
MAX_FILE=8*1024*1024
MAX_TOTAL=16*1024*1024
MAX_INIT=64

def check_memory_references(inputs,verilog,memory_init):
    references=set()
    for name in verilog:
        data=inputs[name]
        for token in TOKEN.finditer(data):
            if token.group() not in (b"$readmemh",b"$readmemb"):
                continue
            match=MEMREF.match(data,token.end())
            if not match or not FILE.fullmatch(match.group(1).decode("ascii")):
                raise ValueError("UNSUPPORTED_MEMORY_REFERENCE")
            references.add(match.group(1).decode("ascii"))
    if references!=set(memory_init):
        raise ValueError("MEMORY_INIT_REFERENCE_MISMATCH")
    for name in memory_init:
        if not INIT_DATA.fullmatch(inputs[name]):
            raise ValueError("INVALID_MEMORY_INIT_DATA")

def check_regular_at(parent,name,max_bytes):
    fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size<0 or info.st_size>max_bytes:
            raise ValueError("INVALID_PROJECT_FILE")
        with os.fdopen(fd,"rb",closefd=False) as stream:
            data=stream.read(max_bytes+1)
        if len(data)>max_bytes:
            raise ValueError("FILE_TOO_LARGE")
        return data
    finally:
        os.close(fd)

def read_inputs(source,project):
    if not PROJECT.fullmatch(project):
        raise ValueError("INVALID_PROJECT_ID")
    # Open *each* directory without following an attacker-controlled symlink.
    root=os.open(source,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        staging=os.open("ise-staging",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root)
        try:
            folder=os.open(project,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=staging)
            try:
                raw=check_regular_at(folder,"build.json",8192)
                def unique(pairs):
                    d={}
                    for key,value in pairs:
                        if key in d:raise ValueError("DUPLICATE_MANIFEST_KEY")
                        d[key]=value
                    return d
                p=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
                if not isinstance(p,dict) or set(p) not in ({"top","part","verilog","ucf"},{"top","part","verilog","ucf","memory_init"}):
                    raise ValueError("UNSUPPORTED_PROJECT_SCHEMA")
                if (not isinstance(p["top"],str) or not NAME.fullmatch(p["top"])
                        or p["part"]!="xc6slx150-fgg484-2"
                        or type(p["verilog"])!=list or not 1<=len(p["verilog"])<=64):
                    raise ValueError("INVALID_FPGA_TARGET")
                verilog=p["verilog"]
                for name in verilog:
                    if not isinstance(name,str) or not FILE.fullmatch(name) or not name.endswith(".v"):
                        raise ValueError("INVALID_VERILOG_NAME")
                if len(set(verilog))!=len(verilog):
                    raise ValueError("DUPLICATE_VERILOG")
                memory_init=p.get("memory_init",[])
                if type(memory_init)!=list or len(memory_init)>MAX_INIT:
                    raise ValueError("INVALID_MEMORY_INIT_LIST")
                for name in memory_init:
                    if not isinstance(name,str) or not FILE.fullmatch(name) or not name.endswith(".init"):
                        raise ValueError("INVALID_MEMORY_INIT_NAME")
                ucf=p["ucf"]
                if ucf:
                    if not isinstance(ucf,str) or not FILE.fullmatch(ucf) or not ucf.endswith(".ucf"):
                        raise ValueError("INVALID_UCF_NAME")
                elif ucf!="":
                    raise ValueError("INVALID_UCF_NAME")
                allnames=["build.json"]+verilog+([ucf] if ucf else [])+memory_init
                if len(set(allnames))!=len(allnames):
                    raise ValueError("DUPLICATE_PROJECT_FILE")
                inputs={"build.json":raw}
                for name in allnames[1:]:
                    remaining=MAX_TOTAL-sum(map(len,inputs.values()))
                    inputs[name]=check_regular_at(folder,name,min(MAX_FILE,remaining))
                check_memory_references(inputs,verilog,memory_init)
                return inputs
            finally:os.close(folder)
        finally:os.close(staging)
    finally:os.close(root)

def publish(source,target,project):
    inputs=read_inputs(source,project)
    h=hashlib.sha256()
    for name in sorted(inputs):
        body=inputs[name]
        h.update(name.encode("utf-8")+b"\0"+str(len(body)).encode("ascii")+b"\0"+body)
    digest=h.hexdigest()
    name=project+"-"+digest[:12]
    root=os.open(target,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        try:
            candidate=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root)
        except FileNotFoundError:
            candidate=None
        if candidate is not None:
            try:
                if set(os.listdir(candidate))!=set(inputs):
                    raise ValueError("STAGED_REVISION_MISMATCH")
                for file,data in inputs.items():
                    if check_regular_at(candidate,file,8*1024*1024)!=data:
                        raise ValueError("STAGED_REVISION_MISMATCH")
            finally:os.close(candidate)
            return {"ok":True,"project":name,"sha256":digest,"already_staged":True}
        tmp="."+name+"-"+str(os.getpid())+".tmp"
        os.mkdir(tmp,0o700,dir_fd=root)
        work=os.open(tmp,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root)
        try:
            for file,data in inputs.items():
                f=os.open(file,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=work)
                try:
                    with os.fdopen(f,"wb",closefd=False) as writer:
                        writer.write(data)
                        writer.flush()
                    os.fsync(f)
                finally:os.close(f)
            os.fsync(work)
        except BaseException:
            os.close(work)
            shutil.rmtree(tmp,dir_fd=root)
            raise
        else:os.close(work)
        try:
            os.rename(tmp,name,src_dir_fd=root,dst_dir_fd=root)
        except BaseException:
            shutil.rmtree(tmp,dir_fd=root)
            raise
        os.fsync(root)
        return {"ok":True,"project":name,"sha256":digest,"already_staged":False}
    finally:os.close(root)

def stage_project(project, command, workspace_host, data_host):
    if not isinstance(project,str) or not PROJECT.fullmatch(project):
        return ise_proxy.fail("INVALID_PROJECT_ID")
    try:
        ise_proxy.validate_worker(command)
        expected=data_host+"/ise-work/worker/projects"
        def mount_matches(container, target, source, writable):
            result=command(["docker","inspect","--format","{{json .Mounts}}",container],15)
            if not result.get("ok"):
                return False
            entries=[m for m in json.loads(result["stdout"]) if m.get("Destination")==target]
            return (len(entries)==1 and entries[0].get("Type")=="bind" and
                    entries[0].get("Source")==source and entries[0].get("RW") is writable)
        if not mount_matches(ise_proxy.WORKER,"/projects",expected,False):
            return ise_proxy.fail("ISE_PROJECT_MOUNT_CHANGED")
        if (not mount_matches(BROKER,"/repo/build/ise-staging",workspace_host+"/ise-staging",False)
                or not mount_matches(BROKER,"/ise-projects",expected,True)):
            return ise_proxy.fail("ISE_BROKER_STAGING_MOUNT_CHANGED")
        return publish("/repo/build","/ise-projects",project)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        category=str(exc) if isinstance(exc,ValueError) and re.fullmatch("[A-Z_]+",str(exc)) else type(exc).__name__.upper()
        return ise_proxy.fail(category[:64])
    except Exception:
        return ise_proxy.fail("ISE_STAGE_INTERNAL_ERROR")
