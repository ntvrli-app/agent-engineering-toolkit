from contextlib import contextmanager, redirect_stderr
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools import build_zipapp

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "labels"
PIN = "4fe45e4fecd7778f304e40cc472a1423a069a73697a9139a2e8485f9c73aae82"


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        cls.root = Path(cls.work.name).resolve()
        cls.app = cls.root / "aet.pyz"
        subprocess.run([sys.executable, ROOT / "tools/build_zipapp.py", cls.app], check=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(self.temp.cleanup)
        self.delivery = Path(self.temp.name) / "delivery"
        shutil.copytree(EXAMPLE, self.delivery)
        self.task = self.delivery / "task.json"
        self.receipt = self.delivery / "receipt.json"
        self.files = self.delivery / "originals"

    def cli(self, code, *args):
        result = subprocess.run([sys.executable, "-I", self.app, *args], cwd=self.temp.name,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr)
        if code in (1, 64):
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            return
        return json.loads(result.stdout)

    def produce(self):
        return self.cli(0, "receipt", self.task, "--run", "attempt-1", "--artifacts", self.files,
                        "--check", "input-pin=pass", "--check", "normalized=pass")

    def test_task_pin_and_independently_computed_example(self):
        raw = (self.delivery / "input.txt").read_bytes()
        self.assertIn(hashlib.sha256(raw).hexdigest(), json.loads(self.task.read_bytes())["context"])
        expected = sorted({line.strip().lower() for line in raw.splitlines() if line.strip()})
        self.assertEqual(b"\n".join(expected) + b"\n", (self.files / "labels.txt").read_bytes())
        self.assertEqual(self.cli(0, "task", self.task)["task_sha256"], PIN)

    def test_working_producer_and_repeatable_reviewer(self):
        self.assertEqual(self.produce(), json.loads(self.receipt.read_bytes()))
        args = ("verify", self.task, self.receipt, self.files, "--pin", PIN, "--run", "attempt-1")
        result = self.cli(0, *args)
        self.assertEqual(result, self.cli(0, *args))
        self.assertEqual(result["matched_task_pins"], ["labels.txt"])
        self.assertEqual(result["acceptance"], "requires-human-decision")

    def test_producer_must_report_each_check_once(self):
        args = ("receipt", self.task, "--run", "attempt-1", "--artifacts", self.files)
        self.cli(1, *args)
        self.cli(1, *args, "--check", "input-pin=pass", "--check", "input-pin=pass")
        self.cli(1, *args, "--check", "input-pin=pass", "--check", "normalized=fail")

    def test_unpinned_original_needs_content_review(self):
        task = json.loads(self.task.read_bytes())
        task["artifacts"]["labels.txt"]["sha256"] = None
        self.task.write_text(json.dumps(task))
        self.receipt.write_text(json.dumps(self.produce()))
        result = self.cli(3, "verify", self.task, self.receipt, self.files)
        self.assertEqual(result["status"], "needs-content-review")
        self.assertEqual(result["receipt_only"], ["labels.txt"])
        (self.files / "labels.txt").write_bytes(b"incorrect bytes")
        self.cli(1, "verify", self.task, self.receipt, self.files)

    def test_blocked_standalone_and_empty_directory(self):
        args = ("receipt", self.task, "--run", "attempt-2", "--blocked", "The pinned input was unavailable.",
                "--check", "input-pin=not-run", "--check", "normalized=not-run")
        blocked = self.delivery / "blocked.json"
        self.assertEqual(self.cli(0, *args), json.loads(blocked.read_bytes()))
        result = self.cli(2, "verify", self.task, blocked, "--run", "attempt-2")
        self.assertEqual(result["status"], "blocked")
        self.cli(1, "verify", self.task, blocked, self.files)
        empty = self.delivery / "empty"
        empty.mkdir()
        self.cli(2, "verify", self.task, blocked, empty)

    def test_invalid_original_and_attempt_identity(self):
        args = ("verify", self.task, self.receipt, self.files)
        self.cli(1, *args, "--run", "different")
        self.cli(1, *args, "--pin", "0" * 64)
        self.cli(1, "verify", self.task, self.receipt)
        with self.task.open("ab") as f:
            f.write(b" ")
        self.cli(1, *args)

    def test_changed_missing_and_unexpected_files(self):
        args = ("verify", self.task, self.receipt, self.files)
        (self.files / ".extra").touch()
        self.cli(1, *args)
        (self.files / ".extra").unlink()
        original = self.files / "labels.txt"
        original.write_bytes(b"A" * original.stat().st_size)
        self.cli(1, *args)
        original.unlink()
        self.cli(1, *args)

    def test_usage_exit_is_distinct_from_a_blocked_receipt(self):
        self.cli(64, "verify")

    def test_standalone_archive_is_reproducible_and_refuses_overwrite(self):
        dest = self.delivery / "copy.pyz"
        args = [sys.executable, ROOT / "tools/build_zipapp.py", dest]
        subprocess.run(args, check=True)
        self.assertEqual(dest.read_bytes(), self.app.read_bytes())
        with zipfile.ZipFile(dest) as archive:
            self.assertEqual(archive.read("LICENSE"), (ROOT / "LICENSE").read_bytes())
            self.assertEqual(set(archive.namelist()), {
                "LICENSE", "__main__.py", "aet/__init__.py", "aet/__main__.py", "aet/cli.py",
                "aet/contracts.py", "aet/files.py",
            })
        self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.assertEqual(dest.read_bytes(), self.app.read_bytes())

    def test_failed_build_never_publishes_partial_archive(self):
        destination = self.delivery / "new.pyz"
        temporary = tempfile.NamedTemporaryFile

        @contextmanager
        def full_disk(**options):
            with temporary(**options) as pending:
                class LimitedWriter:
                    def write(self, data):
                        pending.write(data[:8])
                        raise OSError("out of space")
                yield LimitedWriter()

        with patch.object(build_zipapp.tempfile, "NamedTemporaryFile", full_disk), \
                patch.object(sys, "argv", ["build_zipapp.py", str(destination)]), \
                redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            build_zipapp.build()
        self.assertEqual(stopped.exception.code, 1)
        self.assertFalse(destination.exists())
