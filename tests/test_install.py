"""install.sh reads host/containers.json, so it must match the Compose files it was made from."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Install(unittest.TestCase):
    def test_containers_json_is_up_to_date(self):
        for name, known in json.loads((ROOT / "host/containers.json").read_text())["sources"].items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), known, name)

    def test_containers_may_use_the_whole_laptop(self):
        for name in ("host/containers.json", "host/compose.consolidated-ise.yaml", "host/ise14-bringup.py"):
            text = (ROOT / name).read_text()
            for limit in ("mem_limit", "cpus", "pids_limit", "--memory", "--pids-limit"):
                self.assertNotIn(limit, text, name)


if __name__ == "__main__":
    unittest.main()
