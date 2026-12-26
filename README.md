# Agent Engineering Toolkit

**Author and maintainer** · [Taahir Bhamjee](https://taahirbhamjee.space/) · [Project evidence](https://taahirbhamjee.space/evidence/)

When a coding agent says a task is complete, what did you actually receive? AET checks a delivery against the assignment you authorized. It tells you which files match known-good bytes, which only match the producer's receipt, and which evidence is missing.

Use AET when an assignment crosses a session, machine or reviewer boundary. The reviewer keeps the original task and obtains the actual files through an ordinary channel such as Git. The CLI works offline on Linux and macOS with Python 3.9 or newer. It requires no third-party Python packages, service, credentials or model subscription. Use a maintained Python version for new installations.

## What happens if the file matches but the code is wrong?

[Read the investigation](https://taahirbhamjee.space/writing/verified-handoff/) or inspect the [paired experiment](https://github.com/ntvrli-app/ai-agent-reliability-lab). In a separate synthetic control, a faulty program agreed with its receipt. The verifier returned exit code 3 and left the behaviour check to the reviewer.

## Five-minute quick start

From a trusted checkout of this repository, run the included catalog-label handoff.

```sh
python3 -m aet task examples/labels/task.json
python3 -m aet verify examples/labels/task.json examples/labels/receipt.json \
  examples/labels/originals --run attempt-1 \
  --pin 4fe45e4fecd7778f304e40cc472a1423a069a73697a9139a2e8485f9c73aae82
```

The result is `pinned-bytes-match`. The 19 original bytes in `labels.txt` match the author's expectation. The two named checks remain producer-reported. Compare the file with the input and decide whether the assignment is acceptable. The example includes both so you can inspect the evidence yourself.

To use AET outside the checkout, build a standalone Python zip application from trusted sources. Choose a new filename. The builder refuses to overwrite an existing one.

```sh
python3 tools/build_zipapp.py aet.pyz
python3 -I aet.pyz --version
```

Move the resulting file wherever you keep local tools. Invoke it with `python3 -I /path/to/aet.pyz` from any working directory. Keep the trusted application separate from incoming files.

### Change one letter

Run this from the repository root after the quick start. It edits a temporary copy of the sample, preserves the receipt and checks that the verifier rejects the change with exit code 1. The original files stay untouched.

```sh
python3 - <<'PY'
from pathlib import Path
import subprocess
import sys
import tempfile

sample = Path("examples/labels")
with tempfile.TemporaryDirectory() as directory:
    original = (sample / "originals" / "labels.txt").read_bytes()
    edited = original.replace(b"amber", b"Amber", 1)
    if original == edited or len(original) != len(edited):
        raise SystemExit("Expected a single same-length edit")
    (Path(directory) / "labels.txt").write_bytes(edited)
    result = subprocess.run([
        sys.executable, "-m", "aet", "verify",
        str(sample / "task.json"), str(sample / "receipt.json"),
        directory, "--run", "attempt-1",
        "--pin", "4fe45e4fecd7778f304e40cc472a1423a069a73697a9139a2e8485f9c73aae82",
    ])
    if result.returncode != 1:
        raise SystemExit(f"Unexpected verifier exit {result.returncode}")
    print("The verifier detected the edit.")
PY
```

## Prepare an assignment

Copy [the example task](examples/labels/task.json). Give the producer an objective, the input revision or digest, allowed actions, a stopping condition, observable checks and output filenames. Specify an independently known SHA-256 for any output with one correct byte representation. Set the digest to `null` for a design, patch or report requiring content review. Run `task` and keep the printed digest in your own review record before dispatch.

The producer executes the assignment using their chosen tools, checks the output, and records the observed statuses. This command describes the included successful delivery.

```sh
python3 -m aet receipt examples/labels/task.json --run attempt-1 \
  --check input-pin=pass --check normalized=pass --artifacts examples/labels/originals
```

All commands emit their results to stdout. To save a new receipt, redirect stdout to a fresh file **outside** the originals directory. Preserve each attempt separately. A retry gets a new run ID. Pass the expected ID to the reviewer independently.

## Read a verification result

| Verify exit | Result | Next action |
| --- | --- | --- |
| 0 | All original bytes match the task's pinned expectations | Review any runtime or qualitative claims, then record the human decision. |
| 1 | Invalid, inconsistent or missing evidence | Read stderr and request the missing or corrected evidence. Preserve the failed attempt. |
| 2 | Valid producer-reported blocked attempt | Review the blocker and decide whether to authorize another attempt. |
| 3 | Original bytes agree with the receipt. At least one file has no author pin | Inspect the files named in `receipt_only` against the task's descriptions. |
| 64 | Incorrect invocation | Run the command with `--help`. |

The output is JSON on a valid result, including exits 2 and 3. A successful `receipt` command records the producer's declaration and returns 0, including when it writes a blocked record.

[Codex walkthrough and blocked example](docs/workflow.md) · [Format and limits](docs/format.md) · [Design and research](docs/design.md) · [Verification record](docs/verification.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [v0.1.0 release notes](CHANGELOG.md)

Agent Engineering Toolkit is an independent project distributed under the [MIT License](LICENSE). The standalone zipapp includes the same license and copyright notice.
