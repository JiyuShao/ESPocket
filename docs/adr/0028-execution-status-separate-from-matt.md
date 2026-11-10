# ADR-0028: Separate Execution Status from Matt ticket Status

- Status: `accepted`
- Recorded: 2026-11-08
- Origin: User decision to make the execution workflow understandable while
  preserving Matt's ticket and triage semantics.

## Decision

ESPocket keeps Matt's Markdown `Status:` as the authority for scope,
authorization, dependencies, and acceptance. The existing execution journal
adds a separate `Execution Status` state machine for concrete work packages.
The Orchestrator is the only writer of execution transitions; Tech Lead is a
read-only supervisor and recovery entrance.

The lifecycle is `todo → in_progress → awaiting_merge → awaiting_candidate →
awaiting_acceptance → acceptance_in_progress → completed`, with `blocked` as a
recoverable overlay. Candidate creation follows PR merge and the production
build. Device work is generated only after a fixed candidate and owns the
serial-port resource independently of Host work.

## Consequences

Matt status and execution status cannot contradict because they describe
different domains. `ready-for-agent` and `ready-for-human` are admission
constraints, not translated execution states. Host tasks can develop and review
in parallel, while integration and serial-device resources remain single-holder.

When a task reaches `awaiting_acceptance`, Host/integration preparation locks are
released so the next independent work can proceed. A device reservation may keep
its serial-port lock for the reserved acceptance window. `blocked` preserves
existing locks until the owner records a reconciled recovery or completion.

The state machine is additive: historical claims, deliveries, integrations,
builds, device leases, and ticket files are not rewritten. Existing records are
linked by ticket, candidate, device task, and evidence references.
