import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools.check_bundle import check, CHUNK, Rejected


def sha(data):
    return hashlib.sha256(data).hexdigest()


class TestBundle(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "private-sentinel.zip"
        self.data = b"Z" * (CHUNK + 7)

    def build(self, other=b"notes", name="notes.txt", mode=zipfile.ZIP_STORED):
        with zipfile.ZipFile(self.path, "w", compression=mode) as bundle:
            with bundle.open("nested/payload.bin", "w", force_zip64=True) as payload:
                payload.write(self.data)
            bundle.writestr(name, other)
        return dict(bytes=self.path.stat().st_size, bundle_sha256=sha(self.path.read_bytes()),
                    member_sha256=sha(self.data))

    def test_exact_and_no_extraction(self):
        descriptor = self.build()
        original = self.path.read_bytes()
        with patch.object(zipfile.ZipFile, "extract", side_effect=AssertionError), \
             patch.object(zipfile.ZipFile, "extractall", side_effect=AssertionError):
            result = check(self.path, descriptor)
        self.assertEqual(result["execution_authority"], "NONE")
        self.assertEqual(list(self.root.iterdir()), [self.path])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertNotIn("payload", json.dumps(result))

    def test_outer_pin_precedes_archive_parser(self):
        descriptor = self.build()
        descriptor["bundle_sha256"] = "0" * 64
        with patch("zipfile.ZipFile", side_effect=AssertionError):
            with self.assertRaisesRegex(Rejected, "bundle_mismatch"):
                check(self.path, descriptor)

    def test_missing_and_duplicate_content(self):
        with self.assertRaisesRegex(Rejected, "member_absent"):
            check(self.path, dict(self.build(), member_sha256=sha(b"unknown")))
        with self.assertRaisesRegex(Rejected, "ambiguous_member"):
            check(self.path, self.build(other=self.data))

    def test_stored_regular_members_only(self):
        for name in ("../outside", "/absolute", "nested/PAYLOAD.BIN", "nested//file"):
            with self.assertRaises(Rejected):
                check(self.path, self.build(name=name))
        with self.assertRaisesRegex(Rejected, "unsupported_compression"):
            check(self.path, self.build(mode=zipfile.ZIP_DEFLATED))

    def test_cli_withholds_names_and_digests(self):
        descriptor = self.build()
        path = self.root / "descriptor.json"
        for text, code in ((json.dumps(descriptor), 0), ("bad", 1),
                           ('{"bytes":1,' + json.dumps(descriptor)[1:], 1)):
            path.write_text(text)
            proc = subprocess.run([sys.executable, "-m", "tools.check_bundle", str(self.path), str(path)],
                                  text=True, capture_output=True)
            self.assertEqual(proc.returncode, code)
            self.assertNotIn("private-sentinel", proc.stdout + proc.stderr)
            self.assertNotIn(descriptor["member_sha256"], proc.stdout + proc.stderr)
            self.assertIn("result", json.loads(proc.stdout))
