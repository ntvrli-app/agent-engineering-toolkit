# v0.1.0 verification record

## Licensed build · 12 December 2026

The standalone archive now includes the root [MIT License](../LICENSE). Two local Python 3.12.16 builds produced identical 20,987-byte archives with SHA-256 `42aaddce79ca583b25add16f51cedba446399aa731c058bc6aa5306c2d5004b8`. All six Python entries were byte-identical to the earlier build. The 35 tests passed, including an exact comparison of the packaged notice with the source license. The completed and blocked examples returned exits 0 and 2 respectively.

## Earlier implementation review · 11 December 2026

The code under review is [8e730a9](https://github.com/ntvrli-app/agent-engineering-toolkit/commit/8e730a9a597f409ec35e6f09e7b14edfd82d25d3). A separate reviewer used a fresh local clone without Git object sharing, a detached checkout and a Python 3.9.6 environment without pip or installed third-party distributions on macOS. This record describes observed results from 11 December 2026.

| Check | Observation |
| --- | --- |
| Automated controls | All 35 tests passed. Coverage includes strict contracts, filesystem boundaries and functional CLI calls from outside the checkout. |
| Standalone build | Two builds produced identical 19,830-byte archives. SHA-256: `39fec449760b7a3a28ff5681b54149a7b90889c1713fd20101dc64e985fdbf73`. Version output was `0.1.0`. |
| Original catalog delivery | The reviewer followed the explicit skill file, independently normalized the pinned input and compared all 19 output bytes. Exit 0. Task, run and output pins matched. |
| Blocked delivery | The included blocked fixture returned exit 2 with both producer checks marked `not-run`. It can be reviewed without an originals directory. |
| Negative controls | Wrong task pin, wrong attempt, changed same-length file, missing originals and unexpected entries rejected. An unpinned file with a valid receipt requires content review. |
| Remediation | Review found two defects. Aggregate size is now capped in both receipt validation and file measurement. The builder publishes the complete file atomically and preserves a clean retry after a write error. Independent checks and regression tests passed. |

To reproduce, run the README quick start, build the zipapp twice into fresh paths, and run `python3 -m unittest discover -s tests -v`. The current [hosted checks](https://github.com/ntvrli-app/agent-engineering-toolkit/actions/workflows/check.yml) cover Python 3.9 and 3.14 on Ubuntu 24.04. The first workflow used a moving Ubuntu image that lacked Python 3.9. Pinning the runner image makes that interpreter available.

The test suite exercises a verifier. The separate sample handoff demonstrates one producer and one reviewer using a synthetic task. These results provide no comparative measure of agent success, time saved or adoption. The tested skill route used an explicit path. Native Windows filesystem verification and automatic discovery remain outside this evidence.
