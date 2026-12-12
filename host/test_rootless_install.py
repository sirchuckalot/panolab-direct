"""Offline native tunnel staging and consolidated Compose contracts."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest


class RootlessInstallTests(unittest.TestCase):
    def test_native_tunnel_unit_selects_global_control_plane(self):
        unit = Path(__file__).with_name("panolab-tunnel.service").read_text()
        commands = [line.removeprefix("ExecStart=") for line in unit.splitlines()
                    if line.startswith("ExecStart=")]
        self.assertEqual(len(commands), 1)
        args = shlex.split(commands[0])
        self.assertEqual(args[1], "run")
        for flag, expected in (
            ("--control-plane.residency", "global"),
            ("--control-plane.base-url", "https://api.openai.com"),
        ):
            self.assertEqual(
                [arg for arg in args[2:] if arg.partition("=")[0] == flag],
                [f"{flag}={expected}"],
            )

    def test_native_tunnel_staging_isolated_and_idempotent(self):
        host = Path(__file__).resolve().parent
        installer = (host / "rootless-install.sh").read_text()
        archive = "tunnel-client-runtime-v0.0.21-linux-amd64.zip"
        fixture = b"synthetic download"
        pin = "fa53182b766aeaceb652d86aee291c48daf7b90b5d73586dba370f4c1801325e"
        self.assertIn(f"local expected={pin}", installer)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "host").mkdir()
            (root / "bin").mkdir()
            (root / "fixture").write_bytes(fixture)
            (root / "host/rootless-install.sh").write_text(
                installer.replace(pin, hashlib.sha256(fixture).hexdigest())
            )
            entry = root / "panolab-install.sh"
            entry.write_text((host.parent / entry.name).read_text())
            for name, script in {
                "id": "echo 1000\n",
                "uname": 'case "$1" in -s) echo Linux;; -m) echo x86_64;; *) exit 99;; esac\n',
                "docker": 'touch "$FIXTURE_ROOT/docker-called"; exit 99\n',
                "curl": (
                    'echo download >> "$FIXTURE_ROOT/downloads"\n'
                    'while [ "$1" != --output ]; do shift; done\n'
                    'cp "$FIXTURE_ROOT/fixture" "$2"\n'
                ),
            }.items():
                tool = root / "bin" / name
                tool.write_text("#!/bin/sh\n" + script)
                tool.chmod(0o755)
            env = {**os.environ, "PATH": f"{root / 'bin'}:{os.environ['PATH']}", "FIXTURE_ROOT": directory}

            def stage():
                return subprocess.run(
                    ["bash", str(entry), "--stage-native-tunnel"],
                    env=env, capture_output=True, text=True,
                )

            staged = root / "build/native-tunnel-v0.0.21" / archive
            for _ in range(2):
                result = stage()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(staged.read_bytes(), fixture)
            self.assertEqual((root / "downloads").read_text(), "download\n")
            staged.write_bytes(b"tampered")
            result = stage()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Staged archive checksum mismatch", result.stderr)
            self.assertEqual(staged.read_bytes(), b"tampered")
            staged.unlink()
            (root / "fixture").write_bytes(b"bad download")
            result = stage()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Downloaded archive checksum mismatch", result.stderr)
            self.assertEqual(list(staged.parent.iterdir()), [])
            staged.symlink_to(root / "fixture")
            self.assertIn("Unsafe staged archive", stage().stderr)
            self.assertFalse((root / "docker-called").exists())

    def test_retired_lifecycle_modes_refuse_before_docker(self):
        launcher = Path(__file__).with_name("rootless-install.sh")
        modes = ("--install", "--upgrade-dev", "--activate-dev-usb", "--activate-single-tree",
                 "--activate-native-ise", "--refresh-native-ise", "--refresh-ise-export",
                 "--refresh-repo-gateway")
        for mode in modes:
            with self.subTest(mode=mode):
                result = subprocess.run(["/bin/bash", str(launcher), mode],
                                        env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
                self.assertEqual(result.returncode, 9, result.stderr)
                self.assertIn("host/compose.consolidated-", result.stderr)


class NativeComposeTests(unittest.TestCase):
    def test_consolidated_runtime_model(self):
        host = Path(__file__).resolve().parent
        compose = host.parent / "build/native-tunnel-stage-tests/docker-compose"
        if not compose.is_file():
            self.skipTest("standalone Compose v2.40.3 fixture is unavailable")
        env = {
            "PATH": "/usr/bin:/bin",
            "DOCKER_HOST": "unix:///nonexistent/panolab-test-daemon",
            "PANOLAB_REPO_HOST": "/synthetic/repo",
            "PANOLAB_DATA_DIR": "/synthetic/data",
            "PANOLAB_CONFIG_DIR": "/synthetic/config",
            "PANOLAB_DEV_MCP_HOST": "/synthetic/dev-mcp",
            "PANOLAB_CODEX_AUTH_HOST": "/synthetic/codex-auth",
            "PANOLAB_CONSOLIDATION_GIT_IMAGE": "gateway@sha256:" + "3" * 64,
            "PANOLAB_MODERN_BASE_IMAGE": "modern@sha256:" + "1" * 64,
            "PANOLAB_ISE_BASE_IMAGE": "ise@sha256:" + "2" * 64,
            "PANOLAB_ISE_WORKER_MAC": "02:00:00:00:00:02",
        }
        version = subprocess.check_output([compose, "version", "--short"], env=env, text=True)
        self.assertEqual(version.strip().removeprefix("v"), "2.40.3")
        command = [compose, "--project-directory", host, "--env-file", "/dev/null"]
        for role in ("access", "development", "ise"):
            command.extend(("-f", host / f"compose.consolidated-{role}.yaml"))
        rendered = subprocess.check_output([*command, "config", "--format", "json"], env=env, text=True)
        services = json.loads(rendered)["services"]
        self.assertEqual(set(services), {"manager-consolidated", "development", "ise"})
        for service, target in (("manager-consolidated", "access"),
                                ("development", "development"), ("ise", "ise")):
            self.assertEqual(services[service]["build"]["dockerfile"], "control/Native.Dockerfile")
            self.assertEqual(services[service]["build"]["target"], target)
            self.assertTrue(services[service]["image"].endswith(":native-candidate"))
        access, dev, ise = (services[name] for name in ("manager-consolidated", "development", "ise"))
        self.assertEqual(access["container_name"], "panolab-direct-mcp-access")
        self.assertEqual(access["build"]["args"]["GIT_IMAGE"], env["PANOLAB_CONSOLIDATION_GIT_IMAGE"])
        self.assertEqual(access["environment"]["PANOLAB_MANAGER_INGRESS"], "unix")
        self.assertEqual(ise["environment"]["PANOLAB_MCP_TRANSPORT"], "http")
        self.assertEqual(set(ise["networks"]), {"ise-native"})
        self.assertEqual(dev["entrypoint"], ["/bin/sh"])
        self.assertIn("serve-development", dev["command"][-1])

        def mounts(service):
            return {mount["target"]: mount for mount in service["volumes"]}

        access_mounts, dev_mounts, ise_mounts = map(mounts, (access, dev, ise))
        self.assertEqual(access_mounts["/run/panolab-mcp"]["source"], "/var/lib/panolab-mcp/ingress")
        self.assertTrue(access_mounts["/run/panolab-dev-mcp"]["read_only"])
        self.assertFalse(dev_mounts["/run/panolab-dev-mcp"].get("read_only", False))
        self.assertEqual(access_mounts["/run/panolab-dev-mcp"]["source"],
                         dev_mounts["/run/panolab-dev-mcp"]["source"])
        self.assertTrue(access_mounts["/repo/build/ise-staging"]["read_only"])
        self.assertEqual(access_mounts["/ise-projects"]["source"], ise_mounts["/projects"]["source"])
        self.assertTrue(ise_mounts["/projects"]["read_only"])
        self.assertTrue(access_mounts["/run/panolab-git-auth"]["read_only"])
        history = access_mounts["/rpc/ise-e2e"]
        self.assertTrue(history["read_only"])
        self.assertEqual(history["volume"]["subpath"], "ise-e2e")
        self.assertNotIn("docker.sock", rendered)
        self.assertNotIn("panolab.sock", rendered)


if __name__ == "__main__":
    unittest.main()
