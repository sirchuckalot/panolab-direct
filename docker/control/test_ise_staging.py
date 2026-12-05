#!/usr/bin/env python3
"""In-image tests for immutable ISE input revisions, no Docker required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import ise_staging

publish=ise_staging.publish

class StagingContract(unittest.TestCase):
    def setUp(self):
        self._tmp=TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root=Path(self._tmp.name)
        self.src=self.root/"workspace"
        self.dst=self.root/"out"
        self.project=self.src/"ise-staging"/"smoke"
        self.project.mkdir(parents=True)
        self.dst.mkdir()
        self.manifest={"top":"demo","part":"xc6slx150-fgg484-2",
                       "verilog":["design.v"],"ucf":"design.ucf"}
        (self.project/"build.json").write_text(json.dumps(self.manifest))
        (self.project/"design.v").write_text("module demo(input clk,output led);assign led=clk;endmodule\n")
        (self.project/"design.ucf").write_text('NET "clk" LOC = "Y13";\n')
    def stage(self):
        return publish(str(self.src),str(self.dst),"smoke")
    def test_versioned_copy_and_idempotence(self):
        a=self.stage()
        self.assertTrue(a["ok"])
        self.assertEqual(self.stage()["project"],a["project"])
        self.assertTrue(self.stage()["already_staged"])
        (self.project/"design.v").write_text("module demo(input clk,output led);assign led=~clk;endmodule\n")
        b=self.stage()
        self.assertNotEqual(a["project"],b["project"])
        self.assertIn("led=clk",(self.dst/a["project"]/"design.v").read_text())
    def test_reject_symlink_and_traversal(self):
        (self.project/"design.v").unlink()
        (self.project/"design.v").symlink_to("/etc/passwd")
        with self.assertRaises(OSError):self.stage()
        with self.assertRaises(ValueError):publish(str(self.src),str(self.dst),"../bad")
    def test_reject_duplicate_keys_and_wrong_device(self):
        (self.project/"build.json").write_text('{"top":"demo","top":"dup","part":"xc6slx150-fgg484-2","verilog":["design.v"],"ucf":"design.ucf"}')
        with self.assertRaisesRegex(ValueError,"DUPLICATE_MANIFEST_KEY"):self.stage()
        self.manifest["part"]="xc6slx100-fgg484-2"
        (self.project/"build.json").write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError,"INVALID_FPGA_TARGET"):self.stage()
    def test_broker_orchestrator_mount_allowlist(self):
        import ise_proxy
        from unittest.mock import patch
        calls=[]
        def fake_command(argv,timeout):
            calls.append(argv)
            assert argv[:4]==["docker","inspect","--format","{{json .Mounts}}"]
            expected="/external-data/ise-work/worker/projects"
            if argv[-1]==ise_proxy.WORKER:
                mounts=[{"Type":"bind","Destination":"/projects","Source":expected,"RW":False}]
            else:
                mounts=[{"Type":"bind","Destination":"/ise-projects","Source":expected,"RW":True},
                        {"Type":"bind","Destination":"/repo/build/ise-staging","Source":"/agent-workspace/ise-staging","RW":False}]
            return {"ok":True,"stdout":json.dumps(mounts)}
        with patch.object(ise_proxy,"validate_worker",return_value=None), patch.object(ise_staging,"publish",side_effect=lambda s,t,p:publish(str(self.src),str(self.dst),p)) as staged:
            result=ise_staging.stage_project("smoke",fake_command,"/agent-workspace","/external-data")
        self.assertTrue(result["ok"],result)
        staged.assert_called_once_with("/repo/build","/ise-projects","smoke")
        self.assertTrue(all(cmd[1]=="inspect" for cmd in calls))

    def test_reject_hardlink_and_fifo(self):
        import os
        file=self.project/"design.v"
        extra=self.project/"extra"
        os.link(file,extra)
        with self.assertRaisesRegex(ValueError,"INVALID_PROJECT_FILE"):self.stage()
        extra.unlink(); file.unlink()
        os.mkfifo(file)
        with self.assertRaisesRegex(ValueError,"INVALID_PROJECT_FILE"):self.stage()

    def test_broker_rejects_staging_into_changed_worker_mount(self):
        import ise_proxy
        from unittest.mock import patch
        def fake(argv,timeout):
            if argv[:3]==["docker","inspect","--format"]:
                return {"ok":True,"stdout":json.dumps([{
                    "Type":"bind", "Destination":"/projects","Source":"/other","RW":False}])}
            raise AssertionError("unsafe operation attempted")
        with patch.object(ise_proxy,"validate_worker",return_value=None):
            result=ise_staging.stage_project("smoke",fake,"/agent-workspace","/external-data")
        self.assertEqual(result,{"ok":False,"error":"ISE_PROJECT_MOUNT_CHANGED"})

    def test_broker_rejects_wrong_staging_mount_modes(self):
        import ise_proxy
        from unittest.mock import patch
        expected="/external-data/ise-work/worker/projects"
        for source_rw,output_rw in ((True,True),(False,False)):
            def fake(argv,timeout):
                mounts=([{"Type":"bind","Destination":"/projects","Source":expected,"RW":False}]
                        if argv[-1]==ise_proxy.WORKER else
                        [{"Type":"bind","Destination":"/ise-projects","Source":expected,"RW":output_rw},
                         {"Type":"bind","Destination":"/repo/build/ise-staging","Source":"/agent-workspace/ise-staging","RW":source_rw}])
                return {"ok":True,"stdout":json.dumps(mounts)}
            with self.subTest(source_rw=source_rw,output_rw=output_rw):
                with patch.object(ise_proxy,"validate_worker"),patch.object(ise_staging,"publish") as staged:
                    result=ise_staging.stage_project("smoke",fake,"/agent-workspace","/external-data")
                    self.assertEqual(result,{"ok":False,"error":"ISE_BROKER_STAGING_MOUNT_CHANGED"})
                    staged.assert_not_called()

    def test_staging_requested_project_id_is_bounded(self):
        for invalid in ("../private","bad path","x"*48):
            self.assertFalse(ise_staging.PROJECT.fullmatch(invalid))

    def init_fixture(self):
        self.manifest["memory_init"]=["rom.init","empty.init"]
        (self.project/"build.json").write_text(json.dumps(self.manifest))
        (self.project/"design.v").write_text('module demo; reg [7:0] rom[0:1], ram[0:1]; initial begin $readmemh("rom.init",rom); $readmemh("empty.init",ram); end endmodule\n')
        (self.project/"rom.init").write_bytes(b"12\nab\n")
        (self.project/"empty.init").write_bytes(b"")

    def test_memory_init_exact_bytes_and_digest(self):
        self.init_fixture()
        a=self.stage()
        self.assertEqual((self.dst/a["project"]/"rom.init").read_bytes(),b"12\nab\n")
        self.assertEqual((self.dst/a["project"]/"empty.init").read_bytes(),b"")
        self.assertTrue(self.stage()["already_staged"])
        (self.project/"rom.init").write_bytes(b"34\nab\n")
        self.assertNotEqual(a["sha256"],self.stage()["sha256"])

    def test_memory_init_invalid_declarations(self):
        self.init_fixture()
        for names in (None,"rom.init",["../rom.init"],["a.v"],["rom.init","rom.init"],["rom.init"],["rom.init","empty.init","unused.init"],["x.init"]*65,[{}]):
            with self.subTest(names=names):
                self.manifest["memory_init"]=names
                (self.project/"build.json").write_text(json.dumps(self.manifest))
                with self.assertRaises((ValueError,OSError)):self.stage()

    def test_memory_init_missing_and_unsafe_file(self):
        import os
        self.init_fixture()
        f=self.project/"rom.init"
        f.unlink()
        with self.assertRaises(OSError):self.stage()
        f.symlink_to("/etc/passwd")
        with self.assertRaises(OSError):self.stage()
        f.unlink()
        f.write_text("ff\n")
        os.link(f,self.project/"alias")
        with self.assertRaises(ValueError):self.stage()
        (self.project/"alias").unlink();f.unlink();os.mkfifo(f)
        with self.assertRaises(ValueError):self.stage()

    def test_memory_init_bounds_and_data(self):
        self.init_fixture()
        f=self.project/"rom.init"
        f.write_bytes(b"0"*(ise_staging.MAX_FILE+1))
        with self.assertRaises(ValueError):self.stage()
        f.write_bytes(b"not a memory word\n")
        with self.assertRaisesRegex(ValueError,"INVALID_MEMORY_INIT_DATA"):self.stage()
        f.write_bytes(b"0"*ise_staging.MAX_FILE)
        (self.project/"empty.init").write_bytes(b"0"*ise_staging.MAX_FILE)
        with self.assertRaises(ValueError):self.stage()

    def test_memory_reference_profile(self):
        self.init_fixture()
        f=self.project/"design.v"
        for ref in ('../rom.init','/rom.init','rom.v'):
            f.write_text('module demo; initial $readmemh("'+ref+'",rom); endmodule')
            with self.assertRaisesRegex(ValueError,"UNSUPPORTED_MEMORY_REFERENCE"):self.stage()
        f.write_text('module demo; initial $readmemh(filename,rom); endmodule')
        with self.assertRaisesRegex(ValueError,"UNSUPPORTED_MEMORY_REFERENCE"):self.stage()
        f.write_text('module demo; initial $readmemh("rom.init",rom); endmodule')
        with self.assertRaisesRegex(ValueError,"MEMORY_INIT_REFERENCE_MISMATCH"):self.stage()
        f.write_text('module demo; initial begin $readmemh("rom.init",rom); $readmemb("empty.init",ram); end // $readmemh("bad",rom)\n/* $readmemh(variable,rom) */ endmodule')
        self.assertTrue(self.stage()["ok"])

    def test_legacy_manifest_rejects_undeclared_readmem(self):
        (self.project/"design.v").write_text('module demo; initial $readmemh("rom.init",rom); endmodule')
        with self.assertRaisesRegex(ValueError,"MEMORY_INIT_REFERENCE_MISMATCH"):self.stage()

if __name__=="__main__":
    unittest.main()
