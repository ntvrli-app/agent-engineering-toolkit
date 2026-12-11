# v1 file formats

Use the [task](../examples/labels/task.json), [completed receipt](../examples/labels/receipt.json) and [blocked receipt](../examples/labels/blocked.json) as concrete templates. Both documents are UTF-8 JSON objects. Field sets are closed. Duplicate keys, fractional numbers, non-finite values, malformed encoding and nesting beyond 16 levels are rejected.

## Task

| Field | Value |
| --- | --- |
| `schema`, `id` | Literal `aet.task/v1` and a task slug. |
| `objective`, `context`, `authority`, `stop` | Required narrative strings. Include trusted input references, the allowed work and when to stop. |
| `checks` | Object mapping each check slug to a human-readable criterion. |
| `artifacts` | Object mapping each expected filename to an object with `description` and `sha256`. Supply a lowercase 64-character hex digest or JSON `null` for reviewer judgment. |

## Receipt

| Field | Value |
| --- | --- |
| `schema`, `task_id`, `task_sha256` | Literal `aet.receipt/v1`, the task ID and SHA-256 of the exact supplied task bytes. Line-ending or whitespace changes create a new revision. |
| `run_id` | Slug for this attempt. Reviewers can compare it with a separately supplied value using `--run`. |
| `outcome`, `blocker` | `completed` with JSON null, or `blocked` with a reason. A failed required check can be preserved in a blocked receipt. |
| `checks` | Exactly the task's check IDs. Each has an explicit producer-reported status of `pass`, `fail` or `not-run`. Completion requires all to be `pass`. |
| `artifacts` | For completion, exactly the declared filenames, each with integer `bytes` and a SHA-256. For a blocked receipt, an empty object. |

Slugs start with a lowercase ASCII letter or digit and may also contain hyphens. Filenames can additionally contain dots and underscores after the first character. Filenames may not end in a dot or use reserved device names. Both are at most 80 characters. Required text fits in 2,048 characters, includes non-whitespace content and excludes control and formatting characters, surrogates and line/paragraph separators.

Each task has 1–32 checks and 1–32 artifacts. Manifest size is limited to 128 KiB each. Original files are limited to 16 MiB each and 64 MiB per delivery. The directory inventory is exact, including hidden entries. Use a physical local directory with single-link regular files, no symbolic directory components and no concurrent writers. Put manifests outside the originals directory. On macOS, paths beginning with the system aliases `/tmp` or `/var` may be rejected. Use the physical path of a trusted review directory. Native Windows filesystem verification is unsupported.

The versioned JSON and documented CLI form the stable interfaces for this candidate. The Python package's implementation modules may change. A future schema version must have an explicit migration and retain fixtures for existing versions.
