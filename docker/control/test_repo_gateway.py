"""Regression tests for the constrained repository branch workflow."""
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import repo_gateway as gateway


class BranchWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name) / "repo"
        self.root.mkdir()
        self.run_git("init", "-b", "development")
        self.run_git("config", "user.name", "Branch test")
        self.run_git("config", "user.email", "test@example.invalid")
        self.run_git("remote", "add", "origin", "https://github.com/sirchuckalot/panolab-direct.git")
        (self.root / "README.md").write_text("base\n")
        self.run_git("add", "README.md")
        self.run_git("commit", "-m", "base")
        self.base = self.run_git("rev-parse", "HEAD")
        self.remote = {"development": self.base, "pmc": self.base, "main": self.base}
        self.original_git = gateway.git
        self.p = patch.object(gateway, "ROOT", self.root)
        self.p.start()
        self.addCleanup(self.p.stop)
        self.commands = []
        self.p2 = patch.object(gateway, "git", side_effect=self.transport)
        self.p2.start()
        self.addCleanup(self.p2.stop)

    def run_git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args],
                                       stderr=subprocess.PIPE, text=True).strip()

    def transport(self, *args, **kwargs):
        self.commands.append(args)
        # Only network operations are replaced. Local Git operations use the
        # production gateway helper and an isolated test repository.
        if args[0] == "ls-remote":
            ref = args[-1]
            sha = self.remote.get(ref.removeprefix("refs/heads/"))
            return {"ok": sha is not None, "exit_code": 0 if sha else 2,
                    "stdout": sha + "\t" + ref + "\n" if sha else "", "stderr": ""}
        if args[0] == "fetch":
            ref = args[-1]
            name = ref.removeprefix("refs/heads/")
            if name not in self.remote:
                return {"ok": False, "exit_code": 1, "stdout": "", "stderr": ""}
            (self.root / ".git/FETCH_HEAD").write_text(self.remote[name] + "\n")
            return {"ok": True, "exit_code": 0, "stdout": "", "stderr": ""}
        if args[0] == "push":
            name = args[-1].removeprefix("HEAD:refs/heads/")
            self.remote[name] = self.run_git("rev-parse", "HEAD")
            return {"ok": True, "exit_code": 0, "stdout": "", "stderr": ""}
        return self.original_git(*args, **kwargs)

    def test_create_switch_push(self):
        answer = gateway.create_branch("applications")
        self.assertEqual(answer["branch"], "applications")
        self.assertFalse(answer["published"])
        with self.assertRaisesRegex(ValueError, "not synchronized"):
            gateway.switch_branch("development")
        self.assertTrue(gateway.push()["ok"])
        self.assertIn(("push", "origin", "HEAD:refs/heads/applications"), self.commands)
        self.assertEqual(gateway.switch_branch("development")["head"], self.base)
        self.assertEqual(gateway.switch_branch("pmc")["branch"], "pmc")
        self.assertEqual(gateway.status()["branch"], "pmc")

    def test_dirty_and_unpublished_rejected(self):
        (self.root / "README.md").write_text("dirty\n")
        with self.assertRaisesRegex(ValueError, "clean"):
            gateway.switch_branch("pmc")
        self.run_git("commit", "-am", "local")
        with self.assertRaisesRegex(ValueError, "not synchronized"):
            gateway.switch_branch("pmc")
        self.assertEqual(gateway.status()["branch"], "development")

    def test_main_protected(self):
        gateway.switch_branch("main")
        for f in (lambda: gateway.write_file("README.md", "new"),
                  lambda: gateway.commit(["README.md"], "new"),
                  gateway.push):
            with self.assertRaisesRegex(ValueError, "protected"):
                f()
        self.assertEqual(gateway.switch_branch("development")["branch"], "development")

    def test_unapproved_ref_rejected(self):
        for name in ("../main", "--detach", "refs/heads/pmc", "unapproved", None):
            with self.assertRaises(ValueError):
                gateway.switch_branch(name)
            with self.assertRaises(ValueError):
                gateway.create_branch(name)

    def test_target_fast_forward_and_divergence(self):
        self.run_git("branch", "pmc", self.base)
        (self.root / "README.md").write_text("new\n")
        self.run_git("commit", "-am", "new")
        new = self.run_git("rev-parse", "HEAD")
        self.remote["development"] = new
        self.remote["pmc"] = new
        self.assertEqual(gateway.switch_branch("pmc")["head"], new)
        gateway.switch_branch("development")
        self.remote["pmc"] = self.base
        with self.assertRaisesRegex(ValueError, "unpublished or divergent"):
            gateway.switch_branch("pmc")
        self.assertEqual(gateway.status()["branch"], "development")

    def test_prp_published_admission(self):
        with self.assertRaisesRegex(ValueError, "owner-approved PMC revision"):
            gateway.create_branch("prp")
        gateway.switch_branch("pmc")
        with self.assertRaisesRegex(ValueError, "owner-approved PMC revision"):
            gateway.create_branch("prp")
        self.remote["prp"] = self.base
        self.assertEqual(gateway.switch_branch("prp")["head"], self.base)
        self.assertEqual(gateway.status()["branch"], "prp")
        self.assertTrue(gateway.push()["ok"])
        self.assertIn(("push", "origin", "HEAD:refs/heads/prp"), self.commands)
        self.assertEqual(gateway.switch_branch("pmc")["head"], self.base)

    def test_ofl_published_admission(self):
        branch = "openfpgaloader-pano-g2-rev-b"
        with self.assertRaisesRegex(ValueError, "owner-approved PRP revision"):
            gateway.create_branch(branch)
        self.remote["prp"] = self.base
        gateway.switch_branch("prp")
        self.remote[branch] = self.base
        self.assertEqual(gateway.switch_branch(branch)["head"], self.base)
        self.assertEqual(gateway.status()["branch"], branch)
        self.assertTrue(gateway.push()["ok"])
        self.assertIn(("push", "origin", "HEAD:refs/heads/" + branch), self.commands)
        self.assertEqual(gateway.switch_branch("prp")["head"], self.base)

    def test_list_approved(self):
        result = gateway.branches()
        self.assertEqual(result["current"], "development")
        self.assertEqual([r["branch"] for r in result["branches"]], list(gateway.APPROVED_BRANCHES))
        self.assertFalse(result["branches"][0]["writable"])

if __name__ == "__main__":
    unittest.main()
