---
description: Turn REA findings into an implementation spec for OUR stack
argument-hint: <slug>
---

Read `docs/re/$ARGUMENTS/findings.md` and our codebase, then write
`docs/re/$ARGUMENTS/spec.md` from `docs/re/_templates/feature-spec.md`.

Requirements:
- Describe **behavior and contracts**, not their implementation: inputs, outputs,
  data shapes, events/IPC/API contracts, edge cases, performance expectations.
- Map each requirement to OUR architecture (frontend, API, DB, workers). Name the
  files/modules we'd touch.
- Mark every requirement that rests on an `inferred` or `unknown` finding, and say how
  we'd validate it (test, prototype, product decision).
- No third-party code, identifiers or strings copied into the spec.
- Finish with a test plan: acceptance tests written from observed behavior.

Show me the spec summary and the list of risky (inferred/unknown) requirements.
