"""Historical acceptance results remain available through native access."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import ise_direct
import ise_history


class HistoryContract(unittest.TestCase):
    def test_status_and_result_filter_saved_record(self):
        run = "0123456789ab"
        with TemporaryDirectory() as directory, patch.object(ise_history, "RUN_ROOT", Path(directory)):
            path = Path(directory) / (run + ".json")
            path.write_text(json.dumps({
                "id": run, "status": "passed", "phase": "finished", "disposed": True,
                "bitstream_sha256": "c" * 64, "secret": "private", "hostid": "private",
            }))
            request = {"action": "ise_e2e_read", "operation": "status", "id": run}
            status = ise_direct.dispatch(request)
            self.assertEqual(status, {"ok": True, "id": run, "status": "passed",
                                      "phase": "finished", "disposed": True})
            result = ise_direct.dispatch(dict(request, operation="result"))
            self.assertEqual(result, dict(status, bitstream_sha256="c" * 64))
            self.assertEqual(ise_direct.dispatch(dict(request, id="../outside"))["error"], "INVALID_RUN_ID")
            self.assertEqual(ise_direct.dispatch(dict(request, operation="start"))["error"],
                             "UNSUPPORTED_ACCEPTANCE_OPERATION")
            path.write_text(json.dumps({"id": "000000000000"}))
            self.assertEqual(ise_direct.dispatch(request)["error"], "CORRUPT_RUN_RECORD")
