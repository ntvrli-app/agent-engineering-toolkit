"""Acceptance controls for v1 contracts, independent of the CLI and filesystem."""

import copy
import json
import unittest

from aet.contracts import Invalid, parse, sha256, validate_artifact_name, validate_receipt, validate_task


def encode(obj):
    return json.dumps(obj, ensure_ascii=True).encode("utf-8")


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.task = {
            "schema": "aet.task/v1", "id": "text-1", "objective": "Create a text file.",
            "context": "The expected content is one empty line.",
            "authority": "Write a single text file.", "stop": "Stop if the input is absent.",
            "checks": {"newline": "Confirm the one-byte LF ending."},
            "artifacts": {"answer.txt": {"sha256": sha256(b"\n"), "description": "Single LF."}},
        }
        self.raw = encode(self.task)
        self.receipt = {
            "schema": "aet.receipt/v1", "task_id": "text-1", "task_sha256": sha256(self.raw),
            "run_id": "attempt-1", "outcome": "completed", "blocker": None,
            "checks": {"newline": "pass"}, "artifacts": {"answer.txt": {"bytes": 1, "sha256": sha256(b"\n")}},
        }

    def test_exact_task_and_completed_receipt(self):
        self.assertEqual(parse(self.raw), self.task)
        validate_task(self.task)
        validate_receipt(self.task, self.raw, self.receipt)

    def test_task_with_review_only_artifact(self):
        self.task["artifacts"]["answer.txt"]["sha256"] = None
        self.raw = encode(self.task)
        self.receipt["task_sha256"] = sha256(self.raw)
        validate_receipt(self.task, self.raw, self.receipt)

    def test_well_formed_blocked_report(self):
        self.receipt.update(outcome="blocked", blocker="Input unavailable.", artifacts={})
        for status in ("fail", "not-run", "pass"):
            with self.subTest(status=status):
                self.receipt["checks"]["newline"] = status
                validate_receipt(self.task, self.raw, self.receipt)

    def test_json_rejects_ambiguous_and_invalid_values(self):
        bad = [
            b'{"a":0,"a":1}', b'{"nested":{"a":0,"a":1}}', b'{}\xff', b'\xef\xbb\xbf{}',
            b'{"n":NaN}', b'{"n":Infinity}', b'{"n":-Infinity}', b'{"n":1e500}',
            b'{"n":1.0}', b'{"n":12345678901234567890}', b'{"broken":', b'{} {}',
            b'[]', b'null', b'"plain"', b'{"s":' + b"[" * 16 + b"0" + b"]" * 16 + b"}",
        ]
        for index, raw in enumerate(bad):
            with self.subTest(case=index), self.assertRaises(Invalid):
                parse(raw)

    def test_brackets_and_escaped_quotes_are_data(self):
        obj = {"text": '{}[]' * 40 + '\\"[{'}
        self.assertEqual(parse(encode(obj)), obj)

    def test_document_size_limit(self):
        maximum = 128 * 1024
        self.assertEqual(parse(b"{}" + b" " * (maximum - 2)), {})
        with self.assertRaises(Invalid):
            parse(b"{}" + b" " * (maximum - 1))

    def test_task_required_fields_and_version(self):
        for key in self.task:
            shortened = self.task.copy()
            del shortened[key]
            with self.subTest(key=key), self.assertRaises(Invalid):
                validate_task(shortened)
        for changed in (dict(self.task, schema="aet.task/v2"), dict(self.task, approve=True)):
            with self.assertRaises(Invalid):
                validate_task(changed)

    def test_task_identifiers_and_text_validation(self):
        for invalid_id in ("", "Upper", "-id", "a" * 81, "a/b", "x\n", 1):
            with self.subTest(identifier=invalid_id), self.assertRaises(Invalid):
                validate_task(dict(self.task, id=invalid_id))
        for bad_text in ("", " ", "\x00", "a\x7fb", "line\u2028break", "x\u202e", "\ud800", "x" * 2049):
            with self.assertRaises(Invalid):
                validate_task(dict(self.task, context=bad_text))
        validate_task(dict(self.task, context="Confirm café totals in 東京."))

    def test_flat_portable_artifact_names(self):
        for valid in ("notes-v1.2.md", "log_1", "9", "console", "a" * 80):
            validate_artifact_name(valid)
        for bad in ("", "../a", "a/b", "a\\b", ".git", "A.txt", "a.", "nul", "con.log",
                    "lpt9.csv", "com1.foo.bar", "a:b", "a b", "ß", "a" * 81):
            with self.subTest(name=bad), self.assertRaises(Invalid):
                validate_artifact_name(bad)

    def test_entry_limits_are_enforced(self):
        for field in ("checks", "artifacts"):
            value = next(iter(self.task[field].values()))
            for size in (0, 33):
                with self.subTest(field=field, size=size), self.assertRaises(Invalid):
                    validate_task(dict(self.task, **{field: {f"a{i}": value for i in range(size)}}))
            validate_task(dict(self.task, **{field: {f"a{i}": value for i in range(32)}}))

    def test_pin_is_exact_including_whitespace(self):
        with self.assertRaisesRegex(Invalid, "exact task bytes"):
            validate_receipt(self.task, self.raw + b"\n", self.receipt)
        with self.assertRaisesRegex(Invalid, "task object differs"):
            validate_receipt(dict(self.task, authority="Changed."), self.raw, self.receipt)

    def test_completed_claim_and_blocker_consistency(self):
        for changes in (
            {"schema": "aet.receipt/v2"}, {"task_id": "other"}, {"run_id": "Bad"},
            {"run_id": None}, {"checks": {}}, {"checks": {"newline": "fail"}}, {"checks": {"newline": []}},
            {"checks": {"newline": "pass", "extra": "pass"}}, {"outcome": "accepted"},
            {"blocker": "Unexpected."}, {"artifacts": {}}, {"unknown": True},
            {"outcome": "blocked", "blocker": "Stopped."}, {"outcome": "blocked", "artifacts": {}},
        ):
            with self.subTest(fields=tuple(changes)), self.assertRaises(Invalid):
                validate_receipt(self.task, self.raw, dict(self.receipt, **changes))

    def test_completed_receipt_byte_counts(self):
        report = self.receipt["artifacts"]["answer.txt"]
        for invalid_size in (-1, True, 1.0, "1", 16777217):
            report["bytes"] = invalid_size
            with self.subTest(value=invalid_size), self.assertRaises(Invalid):
                validate_receipt(self.task, self.raw, self.receipt)
        for valid_size in (0, 16777216):
            report["bytes"] = valid_size
            validate_receipt(self.task, self.raw, self.receipt)

    def test_completed_receipt_total_byte_limit(self):
        names = ["one", "two", "three", "four", "tail"]
        self.task["artifacts"] = {name: {"description": "Part.", "sha256": None} for name in names}
        self.raw = encode(self.task)
        self.receipt["task_sha256"] = sha256(self.raw)
        self.receipt["artifacts"] = {
            name: {"bytes": 16 * 1024 * 1024, "sha256": "0" * 64} for name in names
        }
        tail = self.receipt["artifacts"]["tail"]
        tail["bytes"] = 0
        validate_receipt(self.task, self.raw, self.receipt)
        tail["bytes"] = 1
        with self.assertRaisesRegex(Invalid, "64 MiB"):
            validate_receipt(self.task, self.raw, self.receipt)

    def test_digest_shape_and_pin_consistency(self):
        for digest in ("A" * 64, "g" * 64, "", None, "0" * 64):
            with self.subTest(digest=digest), self.assertRaises(Invalid):
                self.receipt["artifacts"]["answer.txt"]["sha256"] = digest
                validate_receipt(self.task, self.raw, self.receipt)
        expected = copy.deepcopy(self.task)
        expected["artifacts"]["answer.txt"]["sha256"] = {}
        with self.assertRaises(Invalid):
            validate_task(expected)

    def test_errors_omit_untrusted_values(self):
        sentinel = "sensitive-example"
        for fn in (lambda: parse(f'{{"{sentinel}":1,"{sentinel}":2}}'.encode()),
                   lambda: validate_task(dict(self.task, **{sentinel: True})),
                   lambda: validate_artifact_name(sentinel + "/nested")):
            with self.assertRaises(Invalid) as exc:
                fn()
            self.assertNotIn(sentinel, str(exc.exception))


if __name__ == "__main__":
    unittest.main()
