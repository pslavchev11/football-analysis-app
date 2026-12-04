---
description: Investigate how a feature works inside a shipped app with REA
argument-hint: <absolute target path> -- <feature question>
---

Investigate this with REA: $ARGUMENTS

1. Delegate the analysis to the **rea-analyst** subagent. Give it the exact target
   path and the feature question, and a short slug for `docs/re/<slug>/`.
2. When it returns, show me the answer, the ledger table and the open unknowns.
3. If an unknown blocks the question, propose ONE focused follow-up probe and ask
   before running anything that launches or attaches to a process.

Do not modify application source in this step.
