#!/usr/bin/env python3
"""Build-time test of opt-in remote maintenance route without starting broker."""
import ast
from pathlib import Path
import unittest

SOURCE=Path(__file__).with_name("broker.py")
if not SOURCE.is_file():
    SOURCE=Path("/usr/local/bin/panolab-broker.py")

class TrustedMaintenanceRouteTests(unittest.TestCase):
    def setUp(self):
        tree=ast.parse(SOURCE.read_text())
        fun=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="dispatch"]
        self.assertEqual(len(fun),1)
        unit=ast.Module(body=fun,type_ignores=[])
        seen=[]
        def check(_):seen.append("identity")
        def command(argv,timeout):
            seen.append((argv,timeout))
            return {"ok":True,"stdout":"trusted fixture"}
        self.context={
            "TRUSTED_MAINTENANCE":True,
            "MAINTENANCE":"panolab-direct-trusted-maintenance",
            "maintenance_identity":check,
            "command":command,
        }
        exec(compile(unit,"broker-dispatch-test","exec"),self.context)
        self.dispatch=self.context["dispatch"]
        self.seen=seen

    def test_fixed_maintenance_container_only(self):
        output=self.dispatch({"action":"exec","argv":["@maintenance","docker","ps"]})
        self.assertTrue(output["ok"])
        self.assertEqual(self.seen[0],"identity")
        self.assertEqual(self.seen[1],(
            ["docker","exec","--user","0:0","panolab-direct-trusted-maintenance","docker","ps"],170))

    def test_disabled_rejects_without_docker(self):
        self.context["TRUSTED_MAINTENANCE"]=False
        with self.assertRaisesRegex(ValueError,"disabled"):
            self.dispatch({"action":"exec","argv":["@maintenance","docker","ps"]})
        self.assertFalse(self.seen)

    def test_invalid_arguments_are_rejected(self):
        for args in (["@maintenance"],["@maintenance",""],["@maintenance","cmd","bad\x00name"],
                     ["@maintenance"]+["x"]*40):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    self.dispatch({"action":"exec","argv":args})
        self.assertFalse(self.seen)

class SingleTreeAdmissionTests(unittest.TestCase):
    def test_busy_rejects_mutations_and_maintenance(self):
        tree=ast.parse(SOURCE.read_text())
        funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in
               ("dispatch","single_tree_admission","managed_read")]
        import re
        ns={"SINGLE_TREE":True,"re":re,
            "engineering_idle":lambda:{"ok":False,"error":"ENGINEERING_BUSY"}}
        exec(compile(ast.Module(body=funcs,type_ignores=[]),"single-tree-test","exec"),ns)
        dispatch=ns["dispatch"]
        for request in ({"action":"exec","argv":["python3","test.py"]},
                        {"action":"ise_stage"},{"action":"ise_rpc","tool":"build_start"},
                        {"action":"exec","argv":["@ise14","build_start"]},
                        {"action":"engineering_idle"}):
            self.assertEqual(dispatch(request)["error"],"ENGINEERING_BUSY")
        for request in ({"action":"exec","argv":["@maintenance","docker","ps"]},
                        {"action":"lifecycle"},{"action":"create"}):
            self.assertEqual(dispatch(request)["error"],"OWNER_LOCAL_INFRASTRUCTURE_REQUIRED")
        self.assertIsNone(ns["single_tree_admission"]({"action":"exec","argv":
            ["python3","-B","/repo/agent/launcher.py","status","a"*32]}))
        self.assertIsNone(ns["single_tree_admission"]({"action":"ise_rpc","tool":"build_status"}))

class BitstreamReceiverTests(unittest.TestCase):
    def test_fixed_destination_and_no_overwrite(self):
        import hashlib, subprocess, sys, tempfile
        tree=ast.parse(SOURCE.read_text())
        assignment=next(n for n in tree.body if isinstance(n,ast.Assign)
                        and any(isinstance(t,ast.Name) and t.id=="BITSTREAM_RECEIVER" for t in n.targets))
        code=ast.literal_eval(assignment.value)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"build").mkdir()
            code=code.replace('os.open("/repo", directory)', 'os.open('+repr(tmp)+', directory)')
            data=b"verified bitstream"*1000
            digest=hashlib.sha256(data).hexdigest()
            job="1795652101955866441"
            def invoke(payload=data, j=job, d=digest):
                return subprocess.run([sys.executable,"-B","-c",code,j,d,str(len(data))],
                                      input=payload,capture_output=True)
            self.assertNotEqual(invoke(b"corrupt").returncode,0)
            self.assertNotEqual(invoke(j="../escape").returncode,0)
            self.assertEqual(invoke().stdout,b"EXPORTED\n")
            target=root/"build/ise-artifacts"/(job+".bit")
            self.assertEqual(target.read_bytes(),data)
            self.assertEqual(invoke().stdout,b"ALREADY_PRESENT\n")
            target.write_bytes(b"changed")
            self.assertNotEqual(invoke().returncode,0)
            self.assertEqual(target.read_bytes(),b"changed")
            target.unlink()
            target.symlink_to(root/"outside")
            self.assertNotEqual(invoke().returncode,0)
            self.assertFalse((root/"outside").exists())
            target.unlink()
            target.parent.rmdir()
            target.parent.symlink_to(root)
            self.assertNotEqual(invoke().returncode,0)
            self.assertFalse((root/(job+".bit")).exists())

if __name__=="__main__":
    unittest.main()
