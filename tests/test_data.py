import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

from opsguard.data import (AcquisitionError, EventFeatures, ParseError, SourceSpec,
    acquire, collect, normalize_message, parse_line, SOURCES)


def fixture():
    """Entirely fictional miniature archive; no LogHub records."""
    lines = []
    for day in range(1, 22):
        for label, severity, message in [("-", "INFO", "routine heartbeat"),
                                         ("FIXTUREALERT", "FATAL", "simulated process failure")]:
            lines.append(f"{label} 1 2026.01.{day:02d} nodeA 2026-01-{day:02d}-12.30.01.000000 nodeB RAS APP {severity} {message}")
    return ("\n".join(lines) + "\n").encode()


class TestParser(unittest.TestCase):
    def test_feature_whitelist_label_invariance(self):
        raw = "- 1 2026.01.01 nodeA 2026-01-01-12.30.01.000000 nodeB RAS APP FATAL simulated event"
        a = parse_line(raw)
        b = parse_line(raw.replace("- 1 ", "TEST_TAG 1 ", 1))
        self.assertEqual((a.alert, b.alert), (0, 1))
        self.assertEqual(a.event, b.event)
        self.assertEqual(a.event, EventFeatures("FATAL", "RAS", "APP", "simulated event"))
        c = parse_line(raw.replace("nodeA", "privateA").replace("nodeB", "privateB"))
        self.assertEqual(c.event, a.event)

    def test_message_redaction(self):
        text = normalize_message("user a@example.org 192.0.2.10 0xabcdef token=fictional123 "
                                 "R01-M1-N0 path /private/example/log code 123")
        for private in ("a@example.org", "192.0.2.10", "0xabcdef", "fictional123",
                        "R01-M1-N0", "/private/example/log", "123"):
            self.assertNotIn(private.lower(), text)
        self.assertIn("credential", text)

    def test_invalid_line(self):
        for raw in ("not a log", "- 1 2026.02.30 node 2026-02-30-12.00.00.000000 node RAS APP INFO fake",
                    "- 1 2026.01.01 node 2026-01-02-12.00.00.000000 node RAS APP INFO fake"):
            with self.assertRaises(ParseError):
                parse_line(raw)


class TestAcquisition(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        self.data = fixture()
        self.spec = SourceSpec("sample", "https://fixture.invalid/log", "fixture.log", "sha256",
                               hashlib.sha256(self.data).hexdigest())

    def tearDown(self):
        self.temp.cleanup()

    def test_cache_checksum_and_provenance(self):
        (self.path / self.spec.filename).write_bytes(self.data)
        with patch.dict(SOURCES, {"sample": self.spec}):
            manifest = acquire("sample", self.path)
            self.assertEqual(manifest["sha256"], self.spec.expected_digest)
            self.assertTrue((self.path / "sample_provenance.json").exists())
            rows, info = collect("sample", self.path)
            self.assertEqual((len(rows), info["alerts"], info["malformed"]), (42, 21, 0))
            self.assertEqual(len(info["counts"]), 21)
            a, _ = collect("sample", self.path, .5, 42)
            b, _ = collect("sample", self.path, .5, 42)
            self.assertEqual(a, b)
            (self.path / self.spec.filename).write_bytes(b"tampered")
            with self.assertRaises(AcquisitionError):
                acquire("sample", self.path)

    def test_failed_download_is_not_adopted(self):
        err = urllib.error.HTTPError(self.spec.url, 403, "Forbidden", {}, None)
        with patch.dict(SOURCES, {"sample": self.spec}), patch(
                "opsguard.data.urllib.request.urlopen", side_effect=err):
            with self.assertRaisesRegex(AcquisitionError, "HTTP 403"):
                acquire("sample", self.path)
        self.assertFalse((self.path / self.spec.filename).exists())
        self.assertFalse((self.path / (self.spec.filename + ".part")).exists())
        self.assertFalse((self.path / "sample_provenance.json").exists())

    def test_mock_download(self):
        with patch.dict(SOURCES, {"sample": self.spec}), patch(
                "opsguard.data.urllib.request.urlopen", return_value=io.BytesIO(self.data)):
            manifest = acquire("sample", self.path)
        self.assertEqual(manifest["size_bytes"], len(self.data))
        self.assertEqual((self.path / self.spec.filename).read_bytes(), self.data)

    def test_full_zip_streamed_without_extracting_paths(self):
        archive_path = self.path / "BGL.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("../untrusted/BGL.log", self.data)
        spec = SourceSpec("full", "https://fixture.invalid/archive", "BGL.zip", "md5",
                          hashlib.md5(archive_path.read_bytes()).hexdigest())
        with patch.dict(SOURCES, {"full": spec}):
            acquire("full", self.path)
            rows, info = collect("full", self.path, 1.0)
        self.assertEqual(len(rows), 42)
        self.assertFalse((self.path.parent / "untrusted").exists())
        self.assertEqual(info["alerts"], 21)

    def test_unexpected_archive_member_fails(self):
        archive_path = self.path / "BGL.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("unexpected.log", self.data)
        spec = SourceSpec("full", "https://fixture.invalid/archive", "BGL.zip", "md5",
                          hashlib.md5(archive_path.read_bytes()).hexdigest())
        with patch.dict(SOURCES, {"full": spec}):
            acquire("full", self.path)
            with self.assertRaisesRegex(AcquisitionError, "unexpected BGL archive"):
                collect("full", self.path)
