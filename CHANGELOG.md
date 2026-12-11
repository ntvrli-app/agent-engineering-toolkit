# Changelog and release notes

## v0.1.0 candidate · unreleased

The first candidate checks a task, receipt and original output directory using a local Python command line. An author can pin known-good outputs or designate files for content review. Producers can record completed or blocked attempts. Reviewers get per-file byte evidence, a distinct review status and explicit limits on what was checked.

Includes a standalone zipapp builder, a synthetic catalog-label task with original delivery, a blocked example, a Codex review skill and offline regression tests. Source execution and packaging use the Python standard library. See the README for installation and usage.

The filesystem reader requires POSIX descriptor support. Native Windows, remote artifact retrieval, signed provenance and automatic skill discovery across hosts are outside the verified release scope. A human reviewer retains final acceptance. The candidate has no published package, release tag or approved distribution license.
