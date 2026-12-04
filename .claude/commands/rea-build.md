---
description: Implement a feature from a REA-derived spec, tests first
argument-hint: <slug>
---

Implement the feature specified in `docs/re/$ARGUMENTS/spec.md`.

Work only from `spec.md` and our own code — do NOT open `findings.md`, `.rea/`
Evidence or any REA tool in this step (clean-room boundary).

1. Write the acceptance tests from the spec's test plan first; run them and confirm they fail.
2. Implement in small commits following our existing conventions.
3. Run the full test suite, lint and type-check.
4. Update `spec.md` with a "Built" section: what shipped, deviations, follow-ups.
