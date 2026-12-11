# A handoff using Codex

**Author.** Review the trusted toolkit code or build the zipapp from a reviewed revision. Use the quick start to freeze your task and keep its digest and expected run ID in your own record. Supply an input revision and a permitted return route. Provide only the access your assignment needs.

**Producer.** Give Codex the task and input through your usual checkout. For the sample, create a fresh checkout or working copy and assign an empty originals directory. Keep the demonstration receipt and expected output out of the producer's input when evaluating independent execution. A suitable instruction is:

> Read the assigned catalog-labels task and the pinned input. Write the requested output into the empty originals directory. Record what you actually checked using the receipt command and run ID attempt-2. If the input differs or delivery is blocked, return the blocked receipt. Return the original files and receipt through the agreed project branch.

A project's existing sandbox, approval policy and branch permissions govern execution. The task's `authority` field communicates scope to the producer. The toolkit does not grant or enforce host permissions.

If the input cannot be retrieved, a producer can record the attempt with:

```sh
python3 -m aet receipt examples/labels/task.json --run attempt-2 \
  --blocked "The pinned input was unavailable." \
  --check input-pin=not-run --check normalized=not-run
```

Save that output as a new receipt. The included blocked fixture can be reviewed immediately:

```sh
python3 -m aet verify examples/labels/task.json examples/labels/blocked.json --run attempt-2
```

Expect exit 2. Omit the directory when no originals were delivered. If you supply one for a blocked attempt it must exist and be empty. Preserve partial work separately.

**Reviewer.** Retrieve the actual output tree from the producer revision using your approved channel. Retain the independently frozen task from the author. Use a trusted installed verifier or a separate trusted checkout. Run the README verification command with your paths, pin and expected attempt. Missing originals leave the handoff unverified. For a genuinely open-ended deliverable, put `null` in the task's artifact digest before dispatch. A consistent return yields exit 3 and identifies exactly what to inspect.

For agent-assisted review, explicitly reference `.agents/skills/review-aet-handoff/SKILL.md`. On hosts where the skill appears in the selector, invoke `$review-aet-handoff`. Availability depends on the checkout and host. An explicit file reference works for an agent that can read the repo.

**Decision.** Record the task digest, producer revision or return reference, run ID, verifier output, any independently observed behavioral checks, the reviewer and their decision in your normal review system. Provide evidence for run identity there when needed. A user-chosen run ID and an unsigned receipt can be copied. The CLI has no replay ledger.
