"""Strict, offline validation of AET v1 JSON tasks and producer receipts."""

import hashlib
import json
import re
import unicodedata


MAX_MANIFEST_BYTES = 128 * 1024
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_ENTRIES = 32
MAX_TEXT_LENGTH = 2048
MAX_DEPTH = 16

_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,79}")
_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,79}")
_DEVICE = re.compile(r"(?:aux|con|nul|prn|com[0-9]|lpt[0-9])")
_DIGEST = re.compile(r"[a-f0-9]{64}")
_TASK_FIELDS = {"schema", "id", "objective", "context", "authority", "stop", "checks", "artifacts"}
_RECEIPT_FIELDS = {
    "schema", "task_id", "task_sha256", "run_id", "outcome", "blocker", "checks", "artifacts",
}


class Invalid(ValueError):
    """The input cannot be used as AET verification evidence."""


def sha256(raw: bytes) -> str:
    """Hash the exact supplied bytes without decoding or reserializing them."""
    return hashlib.sha256(raw).hexdigest()


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise Invalid("JSON object contains a duplicate key")
        obj[key] = value
    return obj


def _reject_noninteger(_):
    raise Invalid("only integer numbers are supported in v1 documents")


def _integer(token):
    # All v1 integer fields fit in eight decimal digits.
    if len(token) > 9:
        raise Invalid("integer exceeds the v1 numeric range")
    return int(token)


def _check_nesting(text):
    # Bound nesting before entering the recursive standard-library decoder.
    depth = 0
    quoted = escaped = False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "{[":
            depth += 1
            if depth > MAX_DEPTH:
                raise Invalid("JSON nesting exceeds 16 levels")
        elif char in "}]":
            depth -= 1
            if depth < 0:
                raise Invalid("invalid JSON structure")


def parse(raw: bytes) -> dict:
    """Read a bounded UTF-8 JSON object with unambiguous keys and numbers."""
    if not isinstance(raw, bytes) or len(raw) > MAX_MANIFEST_BYTES:
        raise Invalid("document must be bytes within the 128 KiB limit")
    try:
        text = raw.decode("utf-8")
        _check_nesting(text)
        obj = json.loads(
            text, object_pairs_hook=_unique_object, parse_constant=_reject_noninteger,
            parse_float=_reject_noninteger, parse_int=_integer,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise Invalid("expected a well-formed UTF-8 JSON object") from None
    if type(obj) is not dict:
        raise Invalid("document must contain a JSON object")
    return obj


def _fields(obj, expected, location):
    if type(obj) is not dict or obj.keys() != expected:
        raise Invalid(f"{location} contains missing or unexpected fields")


def _text(value, location):
    if type(value) is not str or not value.strip() or len(value) > MAX_TEXT_LENGTH:
        raise Invalid(f"{location} needs 1 to 2048 characters with visible text")
    if any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value):
        raise Invalid(f"{location} contains a forbidden control or separator")


def _slug(value, location):
    if type(value) is not str or not _SLUG.fullmatch(value):
        raise Invalid(f"{location} must be a lowercase ASCII identifier of 1 to 80 characters")


def validate_artifact_name(name) -> None:
    if type(name) is not str or not _NAME.fullmatch(name) or name.endswith("."):
        raise Invalid("artifact name must be a portable, flat lowercase filename of 1 to 80 characters")
    if _DEVICE.fullmatch(name.split(".", 1)[0]):
        raise Invalid("artifact name uses a reserved device name")


def _digest(value, location):
    if type(value) is not str or not _DIGEST.fullmatch(value):
        raise Invalid(f"{location} must be a lowercase hex SHA-256 digest")


def _entries(value, location):
    if type(value) is not dict or not 1 <= len(value) <= MAX_ENTRIES:
        raise Invalid(f"{location} must contain 1 to 32 entries")


def validate_task(task) -> None:
    """Validate the complete task before using any declared names or expectations."""
    _fields(task, _TASK_FIELDS, "task")
    if task["schema"] != "aet.task/v1":
        raise Invalid("unsupported task schema version")
    _slug(task["id"], "task ID")
    for key in ("objective", "context", "authority", "stop"):
        _text(task[key], key)
    _entries(task["checks"], "task checks")
    for check_id, description in task["checks"].items():
        _slug(check_id, "check ID")
        _text(description, "check description")
    _entries(task["artifacts"], "task artifacts")
    for name, expected in task["artifacts"].items():
        validate_artifact_name(name)
        _fields(expected, {"description", "sha256"}, "artifact expectation")
        _text(expected["description"], "artifact description")
        if expected["sha256"] is not None:
            _digest(expected["sha256"], "expected artifact digest")


def validate_receipt(task, task_raw: bytes, receipt) -> None:
    """Bind a producer's report to the original task and check its declarations.

    The caller still needs to compare retrieved files and review behavioral claims.
    """
    validate_task(task)
    if parse(task_raw) != task:
        raise Invalid("task object differs from supplied task bytes")
    _fields(receipt, _RECEIPT_FIELDS, "receipt")
    if receipt["schema"] != "aet.receipt/v1":
        raise Invalid("unsupported receipt schema version")
    if receipt["task_id"] != task["id"]:
        raise Invalid("receipt task ID differs from the task")
    if receipt["task_sha256"] != sha256(task_raw):
        raise Invalid("receipt digest differs from exact task bytes")
    _slug(receipt["run_id"], "run ID")
    checks = receipt["checks"]
    _fields(checks, task["checks"].keys(), "receipt checks")
    for status in checks.values():
        if status not in ("pass", "fail", "not-run"):
            raise Invalid("unknown reported check status")

    if receipt["outcome"] == "blocked":
        _text(receipt["blocker"], "blocker")
        _fields(receipt["artifacts"], set(), "blocked receipt artifacts")
        return
    if receipt["outcome"] != "completed" or receipt["blocker"] is not None:
        raise Invalid("completed receipt requires a completed outcome and a null blocker")
    if any(status != "pass" for status in checks.values()):
        raise Invalid("completed receipt requires all reported checks to pass")
    _fields(receipt["artifacts"], task["artifacts"].keys(), "receipt artifacts")
    total = 0
    for name, reported in receipt["artifacts"].items():
        _fields(reported, {"bytes", "sha256"}, "reported artifact")
        size = reported["bytes"]
        if type(size) is not int or not 0 <= size <= MAX_ARTIFACT_BYTES:
            raise Invalid("artifact byte count must be an integer from 0 to 16777216")
        total += size
        if total > MAX_TOTAL_BYTES:
            raise Invalid("reported artifact sizes exceed the 64 MiB delivery limit")
        _digest(reported["sha256"], "reported artifact digest")
        expected_digest = task["artifacts"][name]["sha256"]
        if expected_digest is not None and reported["sha256"] != expected_digest:
            raise Invalid("reported digest differs from pinned artifact digest")
