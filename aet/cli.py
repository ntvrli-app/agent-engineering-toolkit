"""Command-line entry point. Only data on stdout is intended for downstream tools."""
import argparse
import json
import sys

from . import __version__
from .contracts import Invalid, parse, sha256, validate_receipt, validate_task
from .files import measure_artifacts, read_manifest


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(64, "Invalid command arguments. Use --help for syntax.\n")


def arguments(argv):
    cli = Parser(prog="aet", description="Verify original deliverables against a frozen assignment.")
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(dest="command", required=True)
    task = commands.add_parser("task", help="validate a task and print its exact-byte digest")
    task.add_argument("task")
    receipt = commands.add_parser("receipt", help="describe producer-reported results as JSON on stdout")
    receipt.add_argument("task")
    receipt.add_argument("--run", required=True, help="producer's unique attempt identifier")
    receipt.add_argument("--check", action="append", default=[], metavar="ID=STATUS",
                         help="declare each observed check as pass, fail or not-run")
    receipt.add_argument("--artifacts", metavar="DIR", help="directory of complete original outputs")
    receipt.add_argument("--blocked", metavar="REASON", help="record a stopped attempt")
    verify = commands.add_parser("verify", help="independently measure an original delivery")
    verify.add_argument("task")
    verify.add_argument("receipt")
    verify.add_argument("artifacts", nargs="?", help="exact directory of originals (required for completion)")
    verify.add_argument("--pin", help="expected task SHA-256 from the author")
    verify.add_argument("--run", help="expected attempt identifier from reviewer records")
    return cli.parse_args(argv)


def checked_statuses(entries):
    checks = {}
    for entry in entries:
        name, separator, status = entry.partition("=")
        if not separator or name in checks:
            raise Invalid("use one --check ID=STATUS per required check")
        checks[name] = status
    return checks


def make_receipt(task, raw, args):
    blocked = args.blocked is not None
    if blocked and args.artifacts is not None:
        raise Invalid("keep partial files separate from a blocked receipt")
    if not blocked and args.artifacts is None:
        raise Invalid("a completed receipt requires --artifacts DIR")
    receipt = {
        "schema": "aet.receipt/v1", "task_id": task["id"], "task_sha256": sha256(raw),
        "run_id": args.run, "outcome": "blocked" if blocked else "completed",
        "blocker": args.blocked, "checks": checked_statuses(args.check),
        "artifacts": {} if blocked else measure_artifacts(args.artifacts, task["artifacts"]),
    }
    validate_receipt(task, raw, receipt)
    return receipt


def inspect_delivery(task, raw, args):
    if args.pin is not None and args.pin != sha256(raw):
        raise Invalid("trusted task pin differs from the supplied task")
    receipt = parse(read_manifest(args.receipt))
    validate_receipt(task, raw, receipt)
    if args.run is not None and args.run != receipt["run_id"]:
        raise Invalid("unexpected attempt identifier")
    report = {
        "task_id": task["id"], "task_sha256": sha256(raw), "run_id": receipt["run_id"],
        "reported_checks": receipt["checks"], "acceptance": "requires-human-decision",
    }
    if receipt["outcome"] == "blocked":
        if args.artifacts is not None:
            measure_artifacts(args.artifacts, ())
        return {**report, "status": "blocked", "reported_blocker": receipt["blocker"]}, 2
    if args.artifacts is None:
        raise Invalid("a completed receipt requires the original artifact directory")
    originals = measure_artifacts(args.artifacts, task["artifacts"])
    if originals != receipt["artifacts"]:
        raise Invalid("original file size or digest differs from the receipt")
    pinned, unpinned = [], []
    for name, expectation in sorted(task["artifacts"].items()):
        if expectation["sha256"] is None:
            unpinned.append(name)
        else:
            pinned.append(name)
    return {
        **report, "status": "needs-content-review" if unpinned else "pinned-bytes-match",
        "originals": originals, "matched_task_pins": pinned, "receipt_only": unpinned,
    }, 3 if unpinned else 0


def main(argv=None):
    args = arguments(argv)
    try:
        raw = read_manifest(args.task)
        task = parse(raw)
        validate_task(task)
        code = 0
        if args.command == "task":
            result = {"task_id": task["id"], "task_sha256": sha256(raw)}
        elif args.command == "receipt":
            result = make_receipt(task, raw, args)
        else:
            result, code = inspect_delivery(task, raw, args)
        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True))
        return code
    except Invalid as exc:
        print(f"Invalid evidence: {exc}", file=sys.stderr)
    except OSError as exc:
        # Input paths can contain sensitive names or terminal controls.
        print(f"File operation failed ({type(exc).__name__}). Check paths and permissions.", file=sys.stderr)
    return 1
