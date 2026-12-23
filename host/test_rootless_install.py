"""Native tunnel unit and consolidated Compose contracts."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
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
