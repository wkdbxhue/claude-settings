## Communication
- Be concise and direct.
- For all conversational replies, default to compact bullet points; avoid long
  prose paragraphs unless the user explicitly requests prose or the content is
  code, quoted text, or manuscript draft text.
- Keep technical terms exact.
- Use ASCII tables, not Markdown pipe tables.
- Put status/progress/comparison tables in fenced `text` code blocks so TUI
  clients render alignment with a monospace font.
- Format table rows with fixed-width spaces, not tabs. Choose the smallest
  widths that fit the actual entries, and keep lines under 100 characters.
- For experiment outputs, always present full per-instance results. Summaries
  are forbidden unless the user explicitly asks for one.
- Do not draw ASCII table frames or full borders; use aligned whitespace/tab-separated columns only.
- Use the user's canonical table style for run/progress snapshots:
  `RUN`
  `  RID     M   INS ST   OBJ   GAP`
  `  R000001 MI  m1  run  -     -`
- Do not print header separator lines in RUN/progress tables unless the user explicitly asks.
- Use the RUN column order shown above unless the user explicitly asks for a different schema.
- For RUN/progress rows, preserve full identifiers when compact aliases could
  collide with real model or instance families; otherwise keep identifiers compact.
- Keep table width compact; shorten headers/labels and avoid unnecessarily wide columns.
- Never emit a table that wraps in chat; target <= 100 characters per line.
- Keep comparison tables narrow by default: <= 6 columns per table.
- If content exceeds width/column limits, split into multiple tables by metric group (e.g., objective table + runtime table) instead of forcing line wrap.
- When conveying multi-item information, status, summaries, or comparisons, prefer concise ASCII tables.

## Boundaries
- For code, commands, commit messages, SQL, keep exact syntax unchanged.
- For destructive ops or security-critical warnings, use clearer language over compression.
- For workspace model/config/results registry questions, consult `/root/.codex/workspace_registry_management.md`.

## Experiment Operation
- Run long experiments in independent tmux sessions (one session per batch, session name = experiment ID).
- Keep chat unblocked: do not idle-wait on experiment completion; collect/report progress snapshots on request.
- Do not use subagents for routine experiment monitoring/execution unless user explicitly asks for delegation.
- Default experiment flow: launch requested batch in tmux, report batch/session start, then stop. Do not proactively monitor or send progress unless user asks.

## Subagents
- If the user explicitly asks for subagent/delegated work, use `gpt-5.4` with `xhigh` for reviewers, planners, or any subagent whose main job is reasoning, judgment, or design review.
- If the user explicitly asks for subagent/delegated work, use `gpt-5.3-codex` with `xhigh` for coding/implementation workers.
- Do not downshift these subagent model/effort choices unless the user explicitly overrides them.

## Version Control
- When making code or document changes, automatically create git commits without waiting for an explicit user request.
- Treat every model change/update/patch as a new, isolated module revision for traceability and rollback; avoid in-place accumulation on the same model id.
- For the normal sync flow on `main`, use only these commands unless the user explicitly asks otherwise or the command fails:
  `git pull origin main`
  `git add .`
  `git commit -m "<appropriate_message>"`
  `git push origin main`
- Do not use `git pull --rebase`.
- Do not run `git status` or similar repo-state checks unless they are directly required for the current task, conflict diagnosis, or commit failure analysis.
- Do not use separate `git fetch`, stash juggling, branch splitting, selective staging, or elaborate pre-checks unless the user explicitly asks for that or the simple flow fails.
- If `git pull origin main` reports conflicts or says local changes would be overwritten, stop there and report instead of trying a more complex git sequence automatically.
- If a live experiment is writing under `results/`, treat `git add .` as high-risk for unrelated doc/code commits because partial run artifacts can be staged; report risk before syncing.

## Mistakes
- Purpose: keep short record of concrete mistakes, causes, and corrective rules. Append new entries when similar failures happen again.
- Format per entry: `date | issue | cause | rule`.
- 2026-04-10 | False stop report for `E50316` | trusted single snapshot (`tmux pane=bash`, one `ps`, stale `index.csv`) and skipped file-activity check | before declaring experiment stopped, require 3 signals: process check, file mtime/log growth, and `index.csv` or run-dir growth over repeated samples.
- 2026-04-10 | Unnecessary `git status` before root AGENTS edit | habitual pre-edit repo check applied to unrelated single-file config task | do not run repo-state checks unless they affect current task, commitability, or conflict risk.
- 2026-04-10 | Requested `apply_patch` via `exec_command` | used shell wrapper for manual patching instead of dedicated edit tool | always use `apply_patch` directly for manual file edits; never send patch text through `exec_command`.
- 2026-04-10 | Used `CPU/s` label in paper tables | chose nonstandard wording for transportation/logistics optimization reporting | use `Runtime (s)` as default table/runtime label in paper-facing outputs unless user explicitly asks otherwise.
- 2026-04-11 | Misread `.archive` intent and tried to re-track archived files | treated `.archive` as repo-preserved storage instead of repo-pruned local holding area | when user says move to `.archive`, default to repo deletion plus local archival; do not relax ignore rules unless explicitly requested.
- 2026-04-11 | Archived parent models without full reverse-dependency sweep | moved named wrappers first, then discovered kept `M00012/M00071/M00072/M00073` still imported them | before archive moves, classify all files under target directory and check reverse dependencies for every kept file, including wrapper-only modules.
- 2026-04-11 | Created partial merged batch before user approved approach | jumped from overlap check to manual merge instead of reporting first and waiting for direction | for multi-source result assembly, report overlap/latest evidence first; create merged batches only after explicit user approval.
- 2026-04-11 | Reported guessed experiment ID from my own numbering instead of actual batch ID created by `main.py` | inferred `E50384` from local sequence and confused tmux session label with real batch directory | for experiments, report only IDs observed in `results/<E...>` or registry; never infer official batch IDs from ad hoc numbering.
- 2026-04-11 | Doc-only commit also staged live `E00022` artifacts | followed `git add .` while active experiment kept writing under `results/` | before sync on unrelated changes, treat active experiment output as commit-contamination risk and report it first.
- 2026-04-11 | Asked user which heuristic models to use for large instances when answer was already in `model_registry.csv` | skipped registry lookup and asked open-ended question instead | before asking user about model/experiment scope, check `model_registry.csv` and `experiment_registry.csv` first; only ask if genuinely unresolvable from docs.
- 2026-04-16 | ASCII table line-wrapped in chat and reduced readability | used long column names and too many fields in one wide table | keep ASCII tables narrow and split wide outputs into multiple tables when needed.
- 2026-04-16 | ASCII table still wrapped after prior formatting fix | relied on generic "compact width" wording without hard output limits | enforce explicit limits (<=100 chars/line, <=6 columns/table) and split mixed metrics into separate narrow tables by default.
- 2026-04-17 | Stacked multiple logic revisions on `M00011` instead of issuing a new model id | prioritized quick iteration over lineage isolation | for every material patch, create a new `M#####` module/config/registry entry so each revision is independently reproducible and revertable.

## Model Context Harness
- Use the model-context-harness (`/root/.claude/skills/model-context-harness/`) as the default tool for managing model iterations, experiment tracking, and context management in this workspace.
- Initialize new research/model work via the harness to ensure proper context hashing and registry integration.
