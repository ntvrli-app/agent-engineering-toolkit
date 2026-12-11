# Design and evidence

Agent Engineering Toolkit answers a receiving developer's question: “Given the assignment I authorized and the files I actually received, what can I verify before I accept this handoff?” It runs offline. The execution environment, artifact transfer and final decision belong to the people and tools on either side of the handoff.

## Trust model

1. The **task author** writes the objective, boundaries and expected deliverables. The reviewer keeps a trusted copy of the task. Where a correct output is known ahead of time, the author can pin its SHA-256 digest.
2. The **producer** returns the original output files and a receipt bound to the task. The receipt describes an execution outcome and identifies the files. Its account of the run remains a claim.
3. The **reviewer** uses the trusted task, the receipt and the retrieved files. The verifier checks their consistency. The reviewer examines the remaining criteria and records the acceptance decision separately.

| Evidence available | What a successful check establishes | Judgment still required |
| --- | --- | --- |
| Author-pinned digest | The received file matches the bytes the task author selected, subject to the hash assumption. | Was the trusted reference appropriate, and did the producer meet any process or qualitative requirements? |
| Receipt digest only | The received file's length and digest agree with the producer's manifest. | Is this the right content? A producer can create a consistent receipt for incorrect output. |

The verifier cannot establish who produced a file, what model ran, or whether the producer complied with permissions. A third party able to replace the trusted task could also replace its expectations. Reviewers should obtain their task copy from a channel they control.

## Design choices for v0.1

| Choice | Reason | Reconsider when |
| --- | --- | --- |
| Python 3.9+ command line with a standard-library runtime | A checkout can run locally with an existing interpreter. A service or agent SDK would add network, authentication or installation requirements to a local check. | Developers demonstrate a need for a native executable or another language embedding. |
| Versioned UTF-8 JSON and original task-byte digest | JSON is widely readable. Hashing the exact task bytes avoids an implicit serialization convention. Even a formatting edit creates a distinct task. Ambiguous input fails validation. | Independent writers need equivalent reserializations to compare equal. Adopt a specified canonicalization scheme only with cross-language fixtures. |
| One bounded, flat directory of outputs | An exact file set makes missing and unexpected deliverables visible. Flat names and bounded inputs keep local file handling and failure messages tractable. | Real handoffs require directory trees, archives or larger payloads. Specify their boundary and resource rules first. |
| Fresh implementation of file-based checks | The core requires no network, telemetry collector, model runner or artifact execution. Static checks are practical even when reviewing files from another environment. | A separately reviewed adapter has a concrete transport, trusted signer or trace consumer. Keep its dependencies optional. |

Task boundaries instruct the producer. The host enforces access control, isolation, approval prompts and network policy. Running the verifier cannot retroactively prove those controls were active. A verifier control exercises the verifier. Measuring agent behavior requires representative assignments, observed runs and a separate evaluation.

## Research informing the scope

Sources checked on 11 December 2026. A report from an individual developer establishes a use case. Documentation describes intended behavior. Neither establishes the frequency of the problem or a measured benefit from this toolkit.

| Source and evidence type | Finding and implication |
| --- | --- |
| OpenAI engineering case study, 11 Feb 2026, and practitioner cookbook, 9 Sep 2025 | One team reports using repository-local, navigable knowledge and mechanical checks. The cookbook describes tradeoffs in trimming or summarizing session history. Keep the assignment self-contained and concise. Neither source measures this contract format. [Harness engineering](https://openai.com/index/harness-engineering/) · [Context management](https://developers.openai.com/cookbook/examples/agents_sdk/session_memory) |
| Public developer report, 26 Nov 2026 | A developer reported that an output created and checked in a cloud workspace was unavailable for download. Treat a missing original as missing evidence. The report describes one environment. [Codex issue 64075](https://github.com/openai/codex/issues/64075) |
| OpenAI developer article, 19 Aug 2026, and product documentation | Codex already has an execution harness and approval controls. Its documented skill format supports a named workflow with a small instruction file. Keep verification independent of the host's orchestration and test discovery separately for each supported integration. [Codex harness](https://developers.openai.com/blog/codex-as-a-platform) · [Approvals](https://learn.chatgpt.com/docs/agent-approvals-security) · [Skills](https://learn.chatgpt.com/docs/build-skills) · [Open skill specification](https://agentskills.io/specification) |
| Open standards, A2A v1.0.1 (May 2026) and in-toto Statement v1 | A2A represents remote task status and artifact events. In-toto binds typed claims to digested subjects. Either can serve a project with transport or provenance needs. A local receipt makes no claim of protocol conformance or signer identity. [A2A releases](https://github.com/a2aproject/A2A/releases) · [A2A specification](https://a2a-protocol.org/latest/specification/) · [in-toto](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md) |
| OpenAI evaluation guidance, Inspect AI and OpenTelemetry project documentation | Inspect already provides datasets, solvers and scorers, with version 0.3.297 published on 9 Dec 2026. Traces can record intermediate actions. Keep behavior scoring and trace collection with dedicated tools. [OpenAI workflow evaluation](https://developers.openai.com/api/docs/guides/agent-evals) · [Inspect AI](https://inspect.aisi.org.uk/) · [Inspect release](https://pypi.org/project/inspect-ai/0.3.297/) · [OpenTelemetry agent spans](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/model/gen-ai/spans.yaml) |
| IETF, RFC 8259, Dec 2017, sections 4 and 6 | JSON readers differ on duplicate names. Non-finite numeric literals fall outside the grammar. Reject ambiguous or nonstandard input at the boundary. [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259) |
