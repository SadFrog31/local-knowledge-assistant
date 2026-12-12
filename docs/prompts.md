# Codex task prompts

Open this repository as Codex's working directory. Use one thread per coherent milestone; retain the same thread while debugging that milestone.

## Kickoff — M0
Read AGENTS.md, docs/status.md, and docs/project.md. Inspect the repository and local environment, using docs/development.md as a checklist. Verify the exact Ollama model tag, available GPU memory, and WSL connectivity where possible. If a check cannot run, report that rather than guessing. Propose a small M1 plan, package layout, data contracts, and observable acceptance criteria. Do not write application code or install dependencies until the milestone plan is approved. Update docs/status.md with verified findings and unresolved blockers.

## Resume — approved milestone
Read AGENTS.md and docs/status.md. Task: [milestone or concrete outcome]. Acceptance criteria: [observable checks]. This milestone is approved; proceed with routine implementation decisions. Read only the specification sections and code needed, expanding scope when a dependency requires it. Complete approved work without routine reconfirmation. Review the diff, run appropriate checks, keep README.md accurate and update docs/status.md within 200 words. At milestone boundaries, recommend a fresh session with this Resume prompt when useful. Report changes, verification, limitations, and the next action.

## Debug
Read AGENTS.md and docs/status.md. Problem: [reproduction command, expected behavior, actual output]. Reproduce the failure, identify its cause, add a meaningful regression test where applicable, and make the smallest sufficient fix. Avoid unrelated refactoring. Run relevant checks and update the status notes.

## Handoff
Update docs/status.md within 200 words: current milestone, completed work, important decisions, exact verification commands/results, blockers, and one concrete next action. Replace stale notes. Do not copy the chat transcript or private logs.
