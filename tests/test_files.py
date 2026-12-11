import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from aet import files
from aet.contracts import Invalid


@unittest.skipUnless(os.name == "posix", "original-byte verification uses POSIX descriptors")
class EvidenceFilesTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name).resolve(strict=True)
        self.originals = self.root / "originals"
        self.originals.mkdir()

    def test_reads_exact_manifest_bytes_and_allows_limit(self):
        manifest = self.root / "task.json"
        payload = b" " * (files.MAX_MANIFEST - 2) + b"\r\n"
        manifest.write_bytes(payload)
        self.assertEqual(files.read_manifest(manifest), payload)
        with manifest.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaises(Invalid):
            files.read_manifest(manifest)

    def test_manifest_must_exist_and_be_a_single_link_regular_file(self):
        path = self.root / "manifest"
        with self.assertRaises(Invalid):
            files.read_manifest(path)
        with self.assertRaises(Invalid):
            files.read_manifest(self.originals)
        path.write_bytes(b"{}")
        os.link(path, self.root / "alias")
        with self.assertRaises(Invalid):
            files.read_manifest(path)

    def test_rejects_aliases_on_manifest_and_directory_paths(self):
        alias = self.root / "alias"
        alias.symlink_to(self.originals, target_is_directory=True)
        manifest = self.originals / "task.json"
        manifest.write_bytes(b"{}")
        link = self.root / "linked.json"
        link.symlink_to(manifest)
        for path in (link, alias / "task.json", self.originals / ".." / "originals" / "task.json"):
            with self.subTest(path=path.name), self.assertRaises(Invalid):
                files.read_manifest(path)
        with self.assertRaises(Invalid):
            files.measure_artifacts(alias, ["task.json"])

    def test_measures_binary_empty_and_multichunk_originals(self):
        payloads = {"zero.bin": b"", "original.bin": bytes(range(256)) * 600}
        for name, data in payloads.items():
            (self.originals / name).write_bytes(data)
        result = files.measure_artifacts(self.originals, payloads.keys())
        self.assertEqual(result, {
            name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            for name, data in payloads.items()
        })

    def test_exact_inventory_includes_hidden_files_and_directories(self):
        self.assertEqual(files.measure_artifacts(self.originals, []), {})
        with self.assertRaises(Invalid):
            files.measure_artifacts(self.originals, ["absent.bin"])
        (self.originals / ".extra").touch()
        with self.assertRaises(Invalid):
            files.measure_artifacts(self.originals, [])
        (self.originals / ".extra").unlink()
        (self.originals / "child").mkdir()
        with self.assertRaises(Invalid):
            files.measure_artifacts(self.originals, ["child"])

    def test_artifact_symlinks_hardlinks_and_pipes_rejected(self):
        original = self.root / "outside.bin"
        original.write_bytes(b"data")
        candidate = self.originals / "output"
        candidate.symlink_to(original)
        with self.assertRaises(Invalid):
            files.measure_artifacts(self.originals, ["output"])
        candidate.unlink()
        os.link(original, candidate)
        with self.assertRaises(Invalid):
            files.measure_artifacts(self.originals, ["output"])
        candidate.unlink()
        os.mkfifo(candidate)
        with self.assertRaises(Invalid):
            files.measure_artifacts(self.originals, ["output"])

    def test_rejects_nonportable_duplicates_and_excessive_names(self):
        groups = [["../file"], ["a", "a"], ["nul.txt"], ["trailing."],
                  ["A.txt"], ["nested/file"], "test", [str(i) for i in range(33)]]
        for names in groups:
            with self.subTest(names=names), self.assertRaises(Invalid):
                files.measure_artifacts(self.originals, names)

    def test_artifact_and_aggregate_byte_limits(self):
        first = self.originals / "a"
        second = self.originals / "b"
        first.write_bytes(b"123")
        second.write_bytes(b"456")
        with patch.object(files, "MAX_ARTIFACT", 3), patch.object(files, "MAX_TOTAL", 6):
            self.assertEqual(files.measure_artifacts(self.originals, ["a", "b"])["a"]["bytes"], 3)
            first.write_bytes(b"1234")
            with self.assertRaises(Invalid):
                files.measure_artifacts(self.originals, ["a", "b"])
            first.write_bytes(b"123")
            with patch.object(files, "MAX_TOTAL", 5), self.assertRaises(Invalid):
                files.measure_artifacts(self.originals, ["a", "b"])

    def test_diagnostics_do_not_echo_untrusted_names(self):
        (self.originals / "unexpected\nentry").touch()
        with self.assertRaises(Invalid) as failure:
            files.measure_artifacts(self.originals, [])
        self.assertNotIn("\n", str(failure.exception))
        self.assertNotIn(str(self.root), str(failure.exception))
