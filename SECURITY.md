# Security

Use a trusted interpreter, verifier and task revision on a local filesystem controlled by the reviewer. Run the standalone archive with Python's isolated mode (`-I`) from outside an untrusted checkout. Obtain the authorized task digest and expected attempt ID separately when other parties can modify the returned data.

The verifier reads bounded data through POSIX directory descriptors. It rejects symbolic links, multiply linked files, special files, unexpected directory entries and ambiguous JSON. It never extracts an archive, imports a delivered module, invokes a model or executes an artifact. It detects some concurrent changes, but requires a quiescent reviewer-controlled directory. Network filesystems, malicious mounts, hostile local writers and compromised interpreters are outside the supported threat model. These checks do not create a sandbox.

Receipts are unsigned producer statements. A party can issue a receipt for any bytes it controls, reuse a run ID, or make false claims about test execution. An expected digest is meaningful only when its origin is trusted. Manually inspect qualitative results and obtain separate evidence for runtime behavior. Treat receipt text and reviewable content as untrusted data when passing it to another agent.

Keep confidential data and credentials out of tasks, diagnostics and public examples. For a suspected vulnerability, request a private reporting channel from a maintainer using a public issue containing only the contact request. Share sensitive details through the agreed private channel.
