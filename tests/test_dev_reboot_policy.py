"""Offline contracts for consolidated development and retired lifecycle entry points."""

import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "host"
COMPOSE = ROOT / "build/native-tunnel-stage-tests/docker-compose"
REPO = "/synthetic/repo"
AUTH = "/synthetic/codex-auth"
CONFIG = "/synthetic/config"
SOCKET = "/synthetic/dev-mcp"
TMPFS = {
    "/tmp": "rw,nosuid,nodev,size=256m",
    "/home": "rw,nosuid,nodev,size=64m",
    "/repo/.git": "ro,nosuid,nodev,noexec,size=64k",
}


class DevelopmentComposeContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = {
            "PATH": "/usr/bin:/bin",
            "DOCKER_HOST": "unix:///nonexistent/panolab-test-daemon",
            "PANOLAB_REPO_HOST": REPO,
            "PANOLAB_CODEX_AUTH_HOST": AUTH,
            "PANOLAB_CONFIG_DIR": CONFIG,
            "PANOLAB_DEV_MCP_HOST": SOCKET,
            "PANOLAB_MODERN_BASE_IMAGE": "modern@sha256:" + "1" * 64,
        }
        version = subprocess.check_output([COMPOSE, "version", "--short"], env=env, text=True)
        if version.strip().removeprefix("v") != "2.40.3":
            raise AssertionError(f"Expected standalone Compose v2.40.3, got {version.strip()}")
        rendered = subprocess.check_output(
            [COMPOSE, "--project-directory", HOST, "--env-file", "/dev/null",
             "-f", HOST / "compose.consolidated-development.yaml", "config", "--format", "json"],
            env=env, text=True,
        )
        cls.service = json.loads(rendered)["services"]["development"]

    def test_restart_policy(self):
        self.assertEqual(self.service["container_name"], "panolab-direct-dev-1")
        self.assertEqual(self.service["restart"], "unless-stopped")

    def test_startup_execs_native_development_server(self):
        options, script = self.service["command"]
        self.assertEqual(options, "-ec")
        self.assertEqual(self.service["entrypoint"], ["/bin/sh"])
        # Docker init reaps detached Codex supervisors and orphaned children.
        self.assertIs(self.service["init"], True)
        self.assertEqual(self.service["environment"]["CODEX_HOME"], "/tmp/panolab-codex")
        self.assertEqual(script.strip().splitlines()[-1],
                         "exec /usr/local/bin/panolab-manager serve-development")
        subprocess.run(["/bin/sh", "-n"], input=script.replace("$$", "$"), text=True, check=True)

    def test_exact_bind_mounts(self):
        expected = {
            "/repo": (REPO, False, "rprivate"),
            "/codex-auth": (AUTH, True, "rprivate"),
            "/repo/third_party": (REPO + "/third_party", True, "rprivate"),
            "/repo/projects/rescue": (REPO + "/projects/rescue", True, "rprivate"),
            "/repo/research": (REPO + "/research", True, "rprivate"),
            "/dev/bus/usb": ("/dev/bus/usb", True, "rprivate"),
            "/run/panolab-usb/xusb_emb.hex": (CONFIG + "/xusb_emb.hex", True, "rprivate"),
            "/run/panolab-dev-mcp": (SOCKET, False, "rprivate"),
        }
        volumes = self.service["volumes"]
        self.assertEqual(len(volumes), len(expected))
        actual = {}
        for mount in volumes:
            self.assertEqual(mount["type"], "bind")
            options = mount["bind"]
            self.assertIs(options.get("create_host_path", False), False)
            actual[mount["target"]] = (
                mount["source"], mount.get("read_only", False),
                options.get("propagation", "rprivate"),
            )
        self.assertEqual(actual, expected)

    def test_exact_tmpfs_mounts_include_read_only_git_mask(self):
        self.assertCountEqual(self.service["tmpfs"],
                              [f"{target}:{options}" for target, options in TMPFS.items()])

    def test_root_filesystem_and_runtime_protections(self):
        self.assertIs(self.service["read_only"], True)
        self.assertEqual(self.service["cap_drop"], ["ALL"])
        self.assertEqual(self.service["security_opt"], ["no-new-privileges:true"])
        self.assertEqual(self.service["network_mode"], "bridge")
        self.assertEqual(self.service["pids_limit"], 256)
        self.assertEqual(self.service["working_dir"], "/repo")
        for option in ("privileged", "cap_add", "devices", "device_cgroup_rules", "gpus"):
            with self.subTest(option=option):
                self.assertFalse(self.service.get(option))


class AccessBaseContract(unittest.TestCase):
    def test_git_base_must_be_explicit(self):
        command = [COMPOSE, "--project-directory", HOST, "--env-file", "/dev/null",
                   "-f", HOST / "compose.consolidated-access.yaml",
                   "config", "--format", "json"]
        env = {
            "PATH": "/usr/bin:/bin",
            "DOCKER_HOST": "unix:///nonexistent/panolab-test-daemon",
            "PANOLAB_REPO_HOST": REPO,
            "PANOLAB_DATA_DIR": "/synthetic/data",
            "PANOLAB_DEV_MCP_HOST": SOCKET,
        }
        absent = subprocess.run(command, env=env, capture_output=True, text=True)
        self.assertNotEqual(absent.returncode, 0)
        self.assertIn("PANOLAB_CONSOLIDATION_GIT_IMAGE", absent.stderr)
        image = "panolab-qualified-gateway:fixture"
        model = json.loads(subprocess.check_output(
            command, env=dict(env, PANOLAB_CONSOLIDATION_GIT_IMAGE=image), text=True))
        self.assertEqual(model["services"]["manager-consolidated"]["build"]["args"]["GIT_IMAGE"],
                         image)


class OwnerLocalLifecycleContract(unittest.TestCase):
    def setUp(self):
        scratch = Path(self.enterContext(tempfile.TemporaryDirectory()))
        # Expose only the commands needed to resolve and enter the launcher.
        (scratch / "bash").symlink_to("/bin/bash")
        (scratch / "dirname").symlink_to("/usr/bin/dirname")
        self.env = {"PATH": str(scratch), "HOME": str(scratch), "XDG_RUNTIME_DIR": str(scratch)}
        self.scratch = scratch

    def assert_refused(self, command, diagnostic):
        result = subprocess.run(["/bin/bash", *command], env=self.env, cwd=self.scratch,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 9, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr.strip(), diagnostic)
        self.assertCountEqual(self.scratch.iterdir(),
                              [self.scratch / "bash", self.scratch / "dirname"])

    def test_retired_installer_lifecycle_refuses_before_operations(self):
        modes = ((), ("--install",), ("--upgrade-dev",), ("--activate-dev-usb",),
                 ("--activate-single-tree",), ("--activate-native-ise",),
                 ("--refresh-native-ise",), ("--refresh-ise-export",),
                 ("--refresh-repo-gateway",))
        for args in modes:
            with self.subTest(args=args):
                self.assert_refused(
                    [ROOT / "panolab-install.sh", *args],
                    "PANOLAB ROOTLESS BLOCKED: Legacy service lifecycle retired. "
                    "See host/compose.consolidated-*.yaml and docs/GETTING_STARTED.md.",
                )

    def test_retired_direct_replacement_refuses_before_operations(self):
        self.assert_refused(
            [HOST / "upgrade-dev-image.sh", REPO, SOCKET, "/synthetic/workspace", AUTH],
            "Legacy development replacement is retired. See host/compose.consolidated-development.yaml.",
        )


class ActiveLayoutContract(unittest.TestCase):
    def test_owner_local_single_tree_checks_reject_invalid_layouts(self):
        # The read-only upgrade preflight still uses this validator for the
        # single-tree profiles. Its mount set predates the consolidated socket.
        spec = importlib.util.spec_from_file_location("dev_source", ROOT / "docker/control/dev_source.py")
        source = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(source)

        def bind(src, target, writable=False):
            return dict(Type="bind", Source=src, Destination=target, RW=writable,
                        Propagation="rprivate")

        mounts = [
            bind(REPO, "/repo", True),
            bind(AUTH, "/codex-auth"),
            bind(REPO + "/third_party", "/repo/third_party"),
            bind(REPO + "/projects/rescue", "/repo/projects/rescue"),
            bind(REPO + "/research", "/repo/research"),
            bind("/dev/bus/usb", "/dev/bus/usb"),
            bind(CONFIG + "/xusb_emb.hex", "/run/panolab-usb/xusb_emb.hex"),
        ]
        host = dict(Privileged=False, ReadonlyRootfs=True, NetworkMode="bridge",
                    CapDrop=["ALL"], SecurityOpt=["no-new-privileges:true"])

        def admitted(layout, configuration=host):
            return source.single_tree_layout(layout, TMPFS, REPO, AUTH, profile="xilinx",
                                             config=CONFIG, host=configuration)

        self.assertTrue(admitted(mounts))
        for name, layout in {
            "unexpected workspace": mounts + [bind(REPO + "/build", "/workspace", True)],
            "writable auth": [mounts[0], dict(mounts[1], RW=True), *mounts[2:]],
            "wrong checkout": [dict(mounts[0], Source="/synthetic/other-checkout"), *mounts[1:]],
            "missing research": mounts[:4] + mounts[5:],
            "writable research": [*mounts[:4], dict(mounts[4], RW=True), *mounts[5:]],
            "wrong research": [*mounts[:4], dict(mounts[4], Source=REPO + "/other-research"),
                               *mounts[5:]],
        }.items():
            with self.subTest(layout=name):
                self.assertFalse(admitted(layout))
        self.assertFalse(admitted(mounts, dict(host, ReadonlyRootfs=False)))


if __name__ == "__main__":
    unittest.main()
