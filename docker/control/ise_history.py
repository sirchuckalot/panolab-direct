"""Read bounded historical ISE acceptance records from the fixed read-only mount."""
import json
import os
import re
from pathlib import Path

RUN_ROOT = Path("/rpc/ise-e2e")
RUN_ID = re.compile(r"^[0-9a-f]{12}$")


class AcceptanceError(RuntimeError):
    pass


def load_state(run_id):
    p=RUN_ROOT / (run_id + ".json")
    if not p.is_file() or p.is_symlink():
        return None
    with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise AcceptanceError("RUN_RECORD_TOO_LARGE")
    data=json.loads(raw)
    if data.get("id")!=run_id:
        raise AcceptanceError("CORRUPT_RUN_RECORD")
    return data

def read_result(operation, run_id):
    if operation in ("status","result"):
        if not isinstance(run_id,str) or not RUN_ID.fullmatch(run_id):
            return {"ok":False,"error":"INVALID_RUN_ID"}
        data=load_state(run_id)
        if data is None:return {"ok":False,"error":"UNKNOWN_RUN"}
        result={"ok":True,"id":run_id,"status":data.get("status"),"phase":data.get("phase"),
                "disposed":data.get("disposed") is True}
        if operation=="result" and data.get("status") in ("passed","failed","cleanup_failed"):
            for name in ("archive_verified","install_verified","build_verified",
                         "vendor_job_id","bitstream_bytes","bitstream_sha256",
                         "fixture_sha256","artifact_sha256","error_category","cleanup_error"):
                if name in data:result[name]=data[name]
        return result
    return {"ok":False,"error":"UNSUPPORTED_ACCEPTANCE_OPERATION"}
