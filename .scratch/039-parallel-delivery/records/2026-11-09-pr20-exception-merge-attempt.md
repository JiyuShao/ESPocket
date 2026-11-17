# 2026-11-09 PR20 exception merge attempt

Tech Lead explicitly authorized a one-time exception: PR20 may merge as a historical workflow-state snapshot while retaining known documentation-closure gaps. The snapshot is historical evidence only; it must not become an execution rule, task-admission source, production code baseline, candidate identity, or device result. The approved narrow manifest remains unchanged and no device operation is authorized.

The PR body prepared for this exception is `/private/tmp/pr20-exception-body.md`. It documents the 205-test non-device pass, the full-suite process-inspection blocker, and `user_disabled / ci_passed=false`.

A fresh protected GitHub read/write attempt was made before any remote mutation. It failed with `error[dns]: GitHub DNS lookup failed`. Therefore the remote PR description was not updated, no branch was pushed, and no merge SHA exists. Cached prior evidence still identifies PR20 as `develop` base with `main` head, but it is not fresh enough to authorize a remote mutation.

Resume condition: restore GitHub DNS, re-read PR20 base/head and current state, update the description with the prepared body, then merge through the protected project delivery path. Do not force-push, retarget, or bypass the protected path.
