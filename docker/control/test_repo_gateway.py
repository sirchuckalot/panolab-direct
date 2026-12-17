"""Regression tests for the constrained repository branch workflow."""
import hashlib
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

    def test_heading_provenance(self):
        path = self.root / "README.md"
        data = "# Intro\r\n## Part\r\né\r\n### Child\r\n```md\r\n## Part\r\n```\r\n## End".encode()
        path.write_bytes(data)
        self.run_git("commit", "-am", "sections")
        request = {"action": "read", "path": "README.md", "heading": "## Part"}
        self.assertEqual(gateway.dispatch(request), {
            "heading": request["heading"],
            "path": "README.md", "commit": self.run_git("rev-parse", "HEAD"),
            "sha256": hashlib.sha256(data).hexdigest(), "start_line": 2, "end_line": 7,
            "content": data.decode().split("\r\n", 1)[1][:-6]})
        self.assertEqual(gateway.dispatch(dict(request, heading="## End"))["end_line"], 8)
        for heading in ("## Par", "## part", "", 12):
            with self.assertRaises(ValueError):
                gateway.dispatch(dict(request, heading=heading))
        path.write_bytes(data + b"!")
        for staged in (False, True):
            if staged:
                self.run_git("add", "README.md")
            with self.assertRaisesRegex(ValueError, "differs"):
                gateway.dispatch(request)
        self.assertEqual(gateway.read_file("README.md"),
                         {"path": "README.md", "content": data.decode() + "!"})

    def test_heading_limits(self):
        path = self.root / "README.md"
        for content, reason in (("# A\n# A\n", "ambiguous"), ("# A\n" + "é"*32768, "too large")):
            path.write_text(content)
            self.run_git("commit", "-am", "fixture")
            with self.assertRaisesRegex(ValueError, reason):
                gateway.read_file("README.md", "# A")
        with self.assertRaises(ValueError):
            gateway.read_file("../README.md", "# A")
        (self.root / "link.md").symlink_to(path)
        with self.assertRaisesRegex(ValueError, "symlink"):
            gateway.read_file("link.md", "# A")
        with patch.object(gateway, "MAX_FILE", 4), self.assertRaisesRegex(ValueError, "too large"):
            gateway.read_file("README.md", "# A")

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

    def test_source_lifecycle_and_nonforce_publication(self):
        self.run_git("switch", "-c", "platform")
        legacy = ["docker/compose.git-push.yaml", "docker/compose.manage.yaml"]
        removed = legacy + ["OLD-NOTES.md", "docker/compose.obsolete.yaml"]
        for name in removed:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("old source\n")
        recipe = "docker/compose.setup.yaml"
        (self.root / recipe).write_text("previous setup recipe\n")
        self.run_git("add", "--", *removed, recipe)
        self.run_git("commit", "-m", "previous recipes")
        remote = pathlib.Path(self.tmp.name) / "remote.git"
        self.run_git("init", "--bare", str(remote))
        self.run_git("push", str(remote), "HEAD:refs/heads/platform")
        for name in legacy:
            with self.assertRaises(ValueError):
                gateway.commit([name], "legacy recipe still present")
        for name in removed:
            (self.root / name).unlink()
        additions = ["BUILDING.md", "check-source.sh", "docker/compose.development.yml"]
        modified = ["README.md", recipe]
        for name in additions + modified:
            gateway.write_file(name, "current source\n")
        for name in legacy:
            with self.assertRaises(ValueError):
                gateway.write_file(name, "restore legacy recipe")
        listed = {entry["name"] for entry in gateway.list_files(".")["entries"]}
        self.assertTrue(set(additions + modified) <= listed)
        self.assertTrue(listed.isdisjoint(removed))
        with self.assertRaisesRegex(ValueError, "clean"):
            gateway.push()
        result = gateway.commit(removed + additions + modified, "refresh source and recipes")
        self.assertTrue(result["ok"], result)
        self.assertTrue(gateway.status()["clean"])
        changed = self.run_git("diff", "--name-status", "--no-renames", "HEAD^", "HEAD")
        self.assertEqual(set(changed.splitlines()), {
            *("D\t" + name for name in removed),
            *("A\t" + name for name in additions),
            *("M\t" + name for name in modified),
        })

        def local_push(*args, **kwargs):
            if args[0] != "push":
                return self.original_git(*args, **kwargs)
            self.assertEqual(args, ("push", "origin", "HEAD:refs/heads/platform"))
            self.assertTrue(kwargs["push_auth"])
            # Substitute only the destination and permit the fixture's local
            # transport. The production branch, refspec and push stay intact.
            return self.original_git("-c", "protocol.file.allow=always",
                                     "push", str(remote), args[-1], timeout=kwargs["timeout"])

        with patch.object(gateway, "git", side_effect=local_push):
            self.assertTrue(gateway.push()["ok"])
            self.assertEqual(self.run_git("ls-remote", str(remote)),
                             result["head"] + "\trefs/heads/platform")
            self.run_git("reset", "--hard", "HEAD^")
            gateway.write_file("README.md", "divergent source\n")
            self.assertTrue(gateway.commit(["README.md"], "divergent revision")["ok"])
            self.assertFalse(gateway.push()["ok"])
            self.assertEqual(self.run_git("ls-remote", str(remote)),
                             result["head"] + "\trefs/heads/platform")
            self.run_git("remote", "set-url", "origin", "https://example.invalid/repo")
            with self.assertRaisesRegex(ValueError, "unexpected Git origin"):
                gateway.push()

    def test_unsafe_selection_never_stages(self):
        (self.root / ".gitignore").write_text("build/\n*.bit\n")
        tracked = ["docs/generated.bit", "docker/ise14/installed/secret.txt",
                   "docs/auth.json", "projects/rescue/old.txt", "third_party/pinned.txt",
                   "docs/.hidden", "docs/link"]
        for name in tracked:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name == "docs/link":
                path.symlink_to(self.root / "README.md")
            else:
                path.write_text("fixture\n")
        self.run_git("add", "-f", "--", ".gitignore", *tracked)
        self.run_git("commit", "-m", "legacy tracked fixtures")
        for name in tracked:
            (self.root / name).unlink()
        (self.root / "docs/outside").symlink_to(self.root.parent, target_is_directory=True)
        gateway.write_file("docs/keep.md", "unselected file\n")
        gateway.write_file("README.md", "working change\n")
        for name in tracked + [
            ".git/config", "../outside.md", "/etc/passwd", "docs/outside/new.txt",
            "docker/private/compose.yaml", "private.yaml", "docs/new.key",
            "docs/*.md", "docs", "docker/compose.git-push.yaml", "build/output.txt",
        ]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                gateway.commit(["README.md", name], "unsafe selection")
        self.assertEqual(self.run_git("diff", "--cached", "--name-only"), "")
        with self.assertRaisesRegex(ValueError, "1 and 20"):
            gateway.commit(["README.md"] * 21, "too many paths")
        self.run_git("add", "--", "README.md")
        with self.assertRaisesRegex(ValueError, "existing staged changes"):
            gateway.commit(["README.md"], "preserve staging")
        self.assertEqual(self.run_git("diff", "--cached", "--name-only"), "README.md")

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


    def test_platform_published_admission(self):
        with self.assertRaisesRegex(ValueError, "owner-approved OFL revision"):
            gateway.create_branch("platform")
        self.remote["platform"] = self.base
        self.assertEqual(gateway.switch_branch("platform")["head"], self.base)
        self.assertEqual(gateway.status()["branch"], "platform")
        self.assertTrue(gateway.push()["ok"])
        self.assertIn(("push", "origin", "HEAD:refs/heads/platform"), self.commands)
        self.assertEqual(gateway.switch_branch("development")["head"], self.base)

    def ofl_fixture(self):
        """Tiny synthetic Git fixture; never edits the actual upstream tree."""
        source = gateway.OFL_SNAPSHOT + "/src/src/board.hpp"
        license_path = gateway.OFL_SNAPSHOT + "/LICENSE"
        manifest, meta = gateway.OFL_MUTABLE_METADATA
        for name, content in ((source, "pristine board\n"), (license_path, "Apache fixture\n")):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
        def sha(path):
            return hashlib.sha256((self.root / path).read_bytes()).hexdigest()
        (self.root / manifest).write_text(sha(source) + "  src/board.hpp\n")
        pristine = (f'name = "openfpgaloader"\n'
                    f'origin = "https://github.com/trabucayre/openFPGALoader.git"\n'
                    f'revision = "ea44bb1beab9057da40815ef34df3e5b05938e76"\n'
                    f'snapshot = "ea44bb1beab9057da40815ef34df3e5b05938e76"\n'
                    f'license = "Apache-2.0"\nlicense_file = "LICENSE"\n'
                    f'license_sha256 = "{sha(license_path)}"\n'
                    f'file_count = 1\nfile_manifest_sha256 = "{sha(manifest)}"\n')
        (self.root / meta).write_text(pristine)
        other = "third_party/xc3sprog/legacy/src/reference.cpp"
        (self.root / other).parent.mkdir(parents=True)
        (self.root / other).write_text("legacy fixture\n")
        self.run_git("add", "--", source, license_path, manifest, meta, other)
        self.run_git("commit", "-m", "pristine fixture")
        head = self.run_git("rev-parse", "HEAD")
        self.remote["development"] = head
        self.remote[gateway.OFL_BRANCH] = head
        return source, manifest, meta, pristine, other

    def test_ofl_mutation_is_branch_and_path_scoped(self):
        source, manifest, meta, _, other = self.ofl_fixture()
        for name in (source, manifest, meta):
            with self.assertRaisesRegex(ValueError, "PROTECTED_OR_GENERATED_PATH"):
                gateway.write_file(name, "forbidden")
            with self.assertRaisesRegex(ValueError, "PROTECTED_OR_GENERATED_PATH"):
                gateway.commit([name], "forbidden")
        gateway.switch_branch(gateway.OFL_BRANCH)
        for name in (other, "third_party/registry.toml",
                     gateway.OFL_SNAPSHOT+"/LICENSE", gateway.OFL_SNAPSHOT+"/src/generated.bit",
                     gateway.OFL_SNAPSHOT+"-sibling/src/src/board.hpp",
                     "projects/rescue/README.md", "research/example.txt",
                     "build/generated.txt", gateway.OFL_SNAPSHOT+"/src/../LICENSE"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    gateway.write_file(name, "forbidden")
                with self.assertRaises(ValueError):
                    gateway.commit([name], "forbidden")
        self.assertEqual((self.root / other).read_text(), "legacy fixture\n")
        self.assertEqual(gateway.write_file(source, "Pano board\n")["written"], source)
        self.assertEqual(gateway.read_file(source)["content"], "Pano board\n")

    def test_platform_inherits_ofl_source_authority(self):
        source, manifest, meta, _, other = self.ofl_fixture()
        self.remote["platform"] = self.remote[gateway.OFL_BRANCH]
        gateway.switch_branch("platform")
        self.assertEqual(gateway.write_file(source, "platform correction\n")["written"], source)
        for name in (other, "third_party/registry.toml", gateway.OFL_SNAPSHOT+"/LICENSE",
                     "projects/rescue/README.md", "research/example.txt"):
            with self.assertRaises(ValueError):
                gateway.write_file(name, "forbidden")
        with self.assertRaisesRegex(ValueError, "pristine import"):
            gateway.commit([source], "missing metadata")

    def test_ofl_source_commit_requires_complete_verified_manifest(self):
        source, manifest, meta, pristine, _ = self.ofl_fixture()
        gateway.switch_branch(gateway.OFL_BRANCH)
        gateway.write_file(source, "Pano board\n")
        with self.assertRaisesRegex(ValueError, "pristine import"):
            gateway.commit([source], "missing metadata")
        self.assertEqual(self.run_git("diff", "--cached", "--name-only"), "")
        sha = hashlib.sha256((self.root / source).read_bytes()).hexdigest()
        new_manifest = sha + "  src/board.hpp\n"
        gateway.write_file(manifest, new_manifest)
        old_manifest_sha = pristine.split('file_manifest_sha256 = "')[1].split('"')[0]
        new_meta = pristine.replace(old_manifest_sha, hashlib.sha256(new_manifest.encode()).hexdigest())
        new_meta += ('local_modifications = true\n'
                     'local_base_commit = "70ec1d1abc3ba87b331f122833a86b5e2e01212c"\n')
        gateway.write_file(meta, new_meta.replace("github.com/trabucayre/", "github.com/other/"))
        with self.assertRaisesRegex(ValueError, "identity and license"):
            gateway.commit([source, manifest, meta], "wrong origin")
        gateway.write_file(meta, new_meta)
        with self.assertRaisesRegex(ValueError, "Select all changed"):
            gateway.commit([source, manifest], "partial metadata")
        self.assertEqual(self.run_git("diff", "--cached", "--name-only"), "")
        gateway.write_file(source, "tampered board\n")
        with self.assertRaisesRegex(ValueError, "source integrity mismatch"):
            gateway.commit([source, manifest, meta], "bad source")
        gateway.write_file(source, "Pano board\n")
        result = gateway.commit([source, manifest, meta], "verified source revision")
        self.assertTrue(result["ok"], result)
        self.assertTrue(gateway.status()["clean"])
        self.assertTrue(gateway.push()["ok"])
        gateway.switch_branch("development")
        self.assertEqual(gateway.read_file(source)["content"], "pristine board\n")
        with self.assertRaisesRegex(ValueError, "PROTECTED_OR_GENERATED_PATH"):
            gateway.write_file(source, "forbidden")

    def test_list_approved(self):
        result = gateway.branches()
        self.assertEqual(result["current"], "development")
        self.assertEqual([r["branch"] for r in result["branches"]], list(gateway.APPROVED_BRANCHES))
        self.assertFalse(result["branches"][0]["writable"])

if __name__ == "__main__":
    unittest.main()
