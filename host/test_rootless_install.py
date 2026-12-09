"""Execute the installer's embedded image check with a synthetic toolchain."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


class RootlessInstallTests(unittest.TestCase):
    def test_litex_bootstrap_receives_all_arguments_in_one_invocation(self):
        installer = Path(__file__).with_name("rootless-install.sh").read_text()
        script = re.search(
            r"--entrypoint /bin/sh panolab-direct-modern:local -ec\s+\\\s+'([^']+)'",
            installer,
        ).group(1)
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory)
            # Stub availability checks without requiring executable temp files.
            script = 'command() { [ "$1" = -v ]; }\n' + script
            script = script.replace("/opt/panolab", str(tools))
            self.assertIn("/usr/local/libexec/panolab/verify-openfpgaloader", script)
            script = script.replace("/usr/local/libexec/panolab/verify-openfpgaloader", "verify_ofl")
            script = 'verify_ofl() { [ "$VERIFY_OFL" = yes ]; }\n' + script
            script = re.sub(r"/usr/local/bin/codex(?:-code-mode-host)?", "/bin/sh", script)
            (tools / "litex").mkdir()
            (tools / "litex/env.sh").write_text("fixture")
            (tools / "recipes").mkdir()
            (tools / "recipes/litex-bootstrap.py").write_text(
                "import json, sys\nprint(json.dumps(sys.argv[1:]))\n"
            )
            bin_dir = tools / "bin"
            bin_dir.mkdir()
            (bin_dir / "python3").symlink_to(sys.executable)
            loader = bin_dir / "openFPGALoader"
            env = {**os.environ, "PATH": str(bin_dir), "VERIFY_OFL": "yes"}
            for version, native in ((None, False), ("v1.1.0", False), ("v1.2.0", False), ("v1.2.0", True)):
                with self.subTest(version=version, native=native):
                    env["VERIFY_OFL"] = "yes" if native else "no"
                    if version is not None:
                        loader.write_text(
                            '#!/bin/sh\n'
                            '[ "$#" -eq 1 ] && [ "$1" = --version ] || exit 2\n'
                            f'printf "%s\\n" "openFPGALoader {version}"\n'
                        )
                        loader.chmod(0o755)
                    result = subprocess.run(
                        ["/bin/sh", "-ec", script], env=env,
                        capture_output=True, text=True,
                    )
                    if version != "v1.2.0" or not native:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertEqual(result.stdout, "")
                    else:
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                        self.assertEqual(json.loads(result.stdout.splitlines()[-1]), [
                            "--prefix", str(tools / "litex"),
                            "--lock", str(tools / "recipes/litex-upstream.lock.json"),
                            "--requirements", str(tools / "recipes/litex-requirements.txt"),
                            "--verify-only",
                        ])
