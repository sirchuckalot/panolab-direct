"""Artifact exchange regressions using an isolated build directory."""

import base64
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import artifact


class ArtifactTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="/repo/build")
        self.addCleanup(temp.cleanup)
        self.build = Path(temp.name)
        self.store = self.build / "artifacts"
        override = patch.object(artifact, "BUILD", self.build)
        override.start()
        self.addCleanup(override.stop)

    def cli(self, *args, ok=True):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), patch("sys.argv", ["artifact.py", *map(str, args)]):
            try:
                code = artifact.main()
            except SystemExit as exit_:
                code = exit_.code
        self.assertEqual(code, 0 if ok else 2, err.getvalue())
        return json.loads(out.getvalue()) if ok else err.getvalue()

    def begin(self, name, data, digest=None):
        return self.cli("begin", name, len(data), digest or artifact.sha(data))["id"]

    def put(self, artifact_id, offset, data, **kwargs):
        return self.cli("put", artifact_id, offset, base64.b64encode(data).decode(), **kwargs)

    def test_chunk_round_trip_and_retries(self):
        data = bytes(range(256)) * 50
        artifact_id = self.begin("fixture.bin", data)
        self.cli("get", artifact_id, 0, ok=False)
        self.put(artifact_id, artifact.UPLOAD, data[artifact.UPLOAD:2 * artifact.UPLOAD], ok=False)
        self.cli("finish", artifact_id, ok=False)
        for offset in range(0, len(data), artifact.UPLOAD):
            part = data[offset:offset + artifact.UPLOAD]
            result = self.put(artifact_id, offset, part)
            self.assertEqual(result["next_offset"], offset + len(part))
            self.assertEqual(self.put(artifact_id, offset, part), result)
        self.assertEqual(self.begin("fixture.bin", data), artifact_id)
        complete = self.cli("finish", artifact_id)
        self.assertEqual(self.cli("finish", artifact_id), complete)
        self.assertEqual(self.cli("info", artifact_id), complete)
        downloaded = bytearray()
        while len(downloaded) < len(data):
            part = self.cli("get", artifact_id, len(downloaded))
            self.assertLessEqual(len(part["data"]), 16000)
            downloaded.extend(base64.b64decode(part["data"], validate=True))
            self.assertEqual(len(downloaded), part["next_offset"])
        self.assertEqual(downloaded, data)
        self.assertEqual(self.cli("get", artifact_id, len(data))["data"], "")
        self.cli("get", artifact_id, len(data) + 1, ok=False)
        self.cli("abort", artifact_id, ok=False)
        self.put(artifact_id, 0, b"!" * artifact.UPLOAD, ok=False)
        self.assertEqual(self.cli("info", artifact_id), complete)

    def test_malformed_input_and_hash_failure_cleanup(self):
        data = b"abc"
        artifact_id = self.begin("data", data, digest="0" * 64)
        for value in ["!!??", "A" * 3004, "YWJj=", "YR=="]:
            self.cli("put", artifact_id, 0, value, ok=False)
        self.put(artifact_id, 1, data, ok=False)
        self.put(artifact_id, 0, data)
        self.cli("finish", artifact_id, ok=False)
        self.assertFalse((self.store / artifact_id).exists())
        for name in ("../data", "/data", ".hidden", "sub/data", "a" * 97):
            self.cli("begin", name, 1, "0" * 64, ok=False)
        self.cli("get", "../files", 0, ok=False)
        self.cli("begin", "data", -1, "0" * 64, ok=False)
        self.cli("begin", "data", artifact.FILE_LIMIT + 1, "0" * 64, ok=False)

    def test_symlink_and_hardlink_rejection(self):
        outside = self.build / "outside"
        outside.mkdir()
        self.store.symlink_to(outside, target_is_directory=True)
        self.cli("begin", "data", 1, "0" * 64, ok=False)
        self.store.unlink()
        artifact_id = self.begin("data", b"x")
        entry = self.store / artifact_id
        partial = entry / "partial"
        partial.unlink()
        target = outside / "target"
        target.write_bytes(b"x")
        partial.symlink_to(target)
        self.put(artifact_id, 0, b"x", ok=False)
        self.cli("finish", artifact_id, ok=False)
        partial.unlink()
        os.link(target, partial)
        self.cli("finish", artifact_id, ok=False)
        self.cli("abort", artifact_id)
        self.assertEqual(target.read_bytes(), b"x")
        entry.symlink_to(outside, target_is_directory=True)
        self.cli("info", artifact_id, ok=False)

    def test_quotas_abort_and_expiry(self):
        with patch.object(artifact, "STORE_LIMIT", 4), patch.object(artifact, "ITEM_LIMIT", 2):
            first = self.begin("first", b"1234")
            self.cli("begin", "second", 1, "0" * 64, ok=False)
            second = self.begin("second", b"")
            self.cli("begin", "third", 0, "0" * 64, ok=False)
            self.cli("finish", second)
            self.assertEqual(self.cli("abort", first), self.cli("abort", first))
            first = self.begin("first", b"1234")
            old = time.time() - artifact.EXPIRY - 10
            pending = self.store / first
            for path in [*pending.iterdir(), pending]:
                os.utime(path, (old, old))
            self.assertEqual(self.cli("gc"), {"items": 1, "reserved_bytes": 0})
            self.assertFalse(pending.exists())
            self.assertEqual(self.cli("info", second)["size"], 0)

    def test_interrupted_chunk_and_publication_retry(self):
        data = b"abc"
        artifact_id = self.begin("data", data)
        entry = self.store / artifact_id
        partial = entry / "partial"
        partial.write_bytes(b"a")
        self.put(artifact_id, 0, data)
        os.link(partial, entry / "file-data")
        self.cli("finish", artifact_id)
        self.assertFalse(partial.exists())
        self.assertEqual(self.cli("info", artifact_id)["sha256"], artifact.sha(data))

    def test_owner_manifest_selects_exact_files(self):
        source = self.build / "artifact-inbox" / "batch"
        source.mkdir(parents=True)
        data = b"fixture"
        path = source / "file.webp"
        path.write_bytes(data)
        (source / "unselected").write_bytes(b"ignore this")
        manifest = source / "batch.json"
        item = dict(name=path.name, size=len(data), sha256=artifact.sha(data))
        manifest.write_text(json.dumps([item]))
        result = self.cli("import", source.name, manifest.name)
        self.assertEqual(self.cli("import", source.name, manifest.name), result)
        identity, published = artifact.load(result["artifacts"][0]["id"], self.build)
        self.assertEqual(published.read_bytes(), data)
        self.assertEqual(identity, result["artifacts"][0])
        self.assertEqual(len(list(self.store.iterdir())), 1)
        for broken in [dict(item, size=len(data) - 1), dict(item, sha256="a" * 64),
                       dict(item, name="../file.webp")]:
            manifest.write_text(json.dumps([broken]))
            self.cli("import", source.name, manifest.name, ok=False)
        manifest.write_text('[{"name":"file.webp","name":"file.webp","size":7,"sha256":"x"}]')
        self.cli("import", source.name, manifest.name, ok=False)
        manifest.write_text(json.dumps([item]))
        path.rename(source / "actual.webp")
        path.symlink_to("actual.webp")
        self.cli("import", source.name, manifest.name, ok=False)
        (source.parent / "link").symlink_to(source, target_is_directory=True)
        self.cli("import", "link", manifest.name, ok=False)

    def test_stream_interruption_quota_inventory_and_range(self):
        data = bytes(range(256)) * 90
        item = dict(name="original.bin", size=len(data), sha256=artifact.sha(data))
        self.assertEqual(self.cli("list"), {"artifacts": [], "next_after": None})
        with artifact.store(self.build, create=True) as root:
            with self.assertRaisesRegex(ValueError, "incomplete"):
                artifact.receive_stream(root, item, io.BytesIO(data[:10]))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                artifact.receive_stream(root, item, io.BytesIO(data + b"x"))
            self.assertEqual(artifact.inventory(root), (0, 0))
            artifact_id = artifact.begin(root, item)
        self.assertEqual(self.cli("list")["artifacts"][0]["state"], "pending")
        self.put(artifact_id, 0, data[:artifact.UPLOAD])
        orphan = self.store / artifact_id / "receive.tmp"
        orphan.write_bytes(b"abandoned")
        self.assertEqual(self.cli("gc"), {"items": 1, "reserved_bytes": len(data)})
        self.assertFalse(orphan.exists())
        with artifact.store(self.build, create=True) as root:
            with self.assertRaisesRegex(ValueError, "incomplete"):
                artifact.receive_stream(root, item, io.BytesIO(data[:10]))
            self.assertEqual((self.store / artifact_id / "partial").read_bytes(), data[:artifact.UPLOAD])
            result = artifact.receive_stream(root, item, io.BytesIO(data))
            self.assertEqual(artifact.receive_stream(root, item, io.BytesIO(data)), result)
            with patch.dict(os.environ, {"PANOLAB_ARTIFACT_FILE_BYTES": str(len(data)),
                                         "PANOLAB_ARTIFACT_STORE_BYTES": str(len(data))}):
                with self.assertRaises(artifact.StoreQuota):
                    artifact.receive_stream(root, dict(item, name="different.bin"), io.BytesIO(data))
        self.assertEqual(self.cli("list")["artifacts"], [dict(result, state="published")])
        self.assertEqual(self.cli("list", "--after", artifact_id)["artifacts"], [])
        first = self.cli("get-range", artifact_id, 0)
        with patch.object(artifact, "verify_stream", side_effect=AssertionError("range rehashed file")):
            next_range = self.cli("get-range", artifact_id, first["next_offset"])
        received = base64.b64decode(first["data"]) + base64.b64decode(next_range["data"])
        self.assertEqual(received, data)
        self.assertEqual(artifact.sha(received), result["sha256"])

    def test_recovers_published_staging_without_discarding_unique_data(self):
        data = b"known original bytes"
        for index in range(3):
            name = f"stream-{index}.bin"
            artifact_id = self.begin(name, data)
            self.put(artifact_id, 0, data)
            entry = self.store / artifact_id
            (entry / "receive.tmp").write_bytes(data)
            # Power loss after the atomic final rename, before partial removal.
            (entry / "receive.tmp").rename(entry / f"file-{name}")
        legacy = self.begin("legacy.bin", data)
        self.put(legacy, 0, data)
        entry = self.store / legacy
        os.link(entry / "partial", entry / "file-legacy.bin")
        for _ in range(2):
            self.assertEqual(self.cli("gc"), {"items": 4, "reserved_bytes": 4 * len(data)})
            for folder in self.store.iterdir():
                self.assertEqual(len(list(folder.iterdir())), 2)
                self.assertEqual(next(folder.glob("file-*")).read_bytes(), data)

        item = dict(name="legacy.bin", size=len(data), sha256=artifact.sha(data))
        with artifact.store(self.build, create=True) as root:
            # A duplicate streams into the hash only. No staging file is opened.
            original_regular = artifact.regular
            def no_stage(fd, name, *args, **kwargs):
                self.assertNotEqual(name, "receive.tmp")
                return original_regular(fd, name, *args, **kwargs)
            with patch.object(artifact, "regular", side_effect=no_stage):
                self.assertEqual(artifact.receive_stream(root, item, io.BytesIO(data))["id"], legacy)

        final = entry / "file-legacy.bin"
        partial = entry / "partial"
        partial.write_bytes(b"unique")
        self.cli("gc", ok=False)
        self.assertEqual(partial.read_bytes(), b"unique")
        partial.write_bytes(data)
        final.write_bytes(b"x" * len(data))
        self.cli("gc", ok=False)
        self.assertEqual(partial.read_bytes(), data)
        self.assertEqual(final.read_bytes(), b"x" * len(data))
        final.unlink()
        os.link(partial, final)
        final.write_bytes(b"z" * len(data))
        self.cli("finish", legacy, ok=False)
        self.assertEqual(final.stat().st_nlink, 2)
        self.assertEqual(partial.read_bytes(), b"z" * len(data))

    def test_pending_conflict_and_lower_limit_keep_existing_bytes(self):
        data = b"known original bytes"
        item = dict(name="original.bin", size=len(data), sha256=artifact.sha(data))
        artifact_id = self.begin(item["name"], data)
        self.put(artifact_id, 0, b"x" * len(data))
        entry = self.store / artifact_id
        with artifact.store(self.build, create=True) as root:
            with self.assertRaisesRegex(ValueError, "staging differs"):
                artifact.receive_stream(root, item, io.BytesIO(data))
        self.assertEqual((entry / "partial").read_bytes(), b"x" * len(data))
        self.assertFalse((entry / "receive.tmp").exists())
        (entry / "partial").write_bytes(data)
        self.cli("finish", artifact_id)
        with patch.dict(os.environ, {"PANOLAB_ARTIFACT_FILE_BYTES": str(len(data) - 1)}):
            self.cli("begin", item["name"], len(data), item["sha256"], ok=False)
            self.assertEqual(self.cli("info", artifact_id)["sha256"], item["sha256"])
            self.assertEqual(self.cli("gc")["reserved_bytes"], len(data))

    def test_modified_publication_is_rejected(self):
        artifact_id = self.begin("data", b"x")
        self.put(artifact_id, 0, b"x")
        self.cli("finish", artifact_id)
        entry = self.store / artifact_id
        (entry / "file-data").write_bytes(b"y")
        self.cli("get", artifact_id, 0, ok=False)
        self.cli("finish", artifact_id, ok=False)
        self.assertEqual((entry / "file-data").read_bytes(), b"y")


if __name__ == "__main__":
    unittest.main()
