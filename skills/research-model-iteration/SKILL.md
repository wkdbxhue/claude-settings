---
name: research-model-iteration
description: Use when iterating on registry-tracked research models (MILP, heuristic, or hybrid) — covers the diagnose → clone → patch → smoke → report → decide loop, driven by a per-project .claude/project.yml. Triggers when the user asks to "improve", "patch", "iterate on", or "add M#####" (or equivalent prefix) in a repo that has a project.yml.
---

# Research Model Iteration

One opinionated 9-phase cycle for advancing a registry-tracked research model (heuristic or exact MILP) by a single commit-sized patch per iteration. Reads a project config at activation; refuses to run without one so behavior is never silently generic.

## Core principle

Diagnose from existing artifacts first. Do not hypothesize a fix, and do not fabricate classifications, without direct code/log reading. Every claim about a constraint, line number, or failure mode must cite a file:line or log:line.

## 0. Activation gate

Walk up from `cwd` to the first ancestor containing `.claude/project.yml`. Load it. Abort with a clear message if none is found and offer to copy `project-config-template.yml` into the target repo.

Required keys: `model.prefix`, `model.width`, `registries.model_registry`, `registries.config_registry`, `registries.experiment_registry`, `paths.results_dir`, `commands.launch`.

All further phases read values from project.yml — never hardcode paths in user-facing output.

## 1. Phase 0 — Diagnose

Required reads, in this order:
- every path listed in `paths.docs_core`
- tail of `registries.model_registry`, `registries.config_registry`, `registries.experiment_registry`
- the target outlier's existing run artifacts under `paths.results_dir/E#####/runs/R*/`

Do NOT run a new experiment at this phase. Only consider launching one when existing logs cannot answer the diagnostic question (document why in chat).

When the scope is broad (more than ~3 logs, or a multi-file code grep), spawn a single Explore subagent with a tight question. Direct reading otherwise.

## 2. Phase 1 — Hypothesize + verify inline

Form at most two hypotheses. For each:
- point to the exact file:line that would prove or refute it
- read the code directly; do not trust prior summaries
- if a hypothesis becomes untenable, drop it before moving on

Known anti-pattern: inventing case A/B/C/D classifications with no log evidence. Reject any such framing that does not map to a grep hit on the run log.

## 3. Phase 2 — Patch lineage

Pick the parent model. The default is the most recent `{{prefix}}{{width}}` row registered in `registries.model_registry` (`model.frontier_rule: max_registered`).

If the prior iteration added a fix the new patch depends on, CLONE FROM THAT one — never silently reach further back. Recovering a lost fix midway through is more expensive than cloning from the right parent.

## 4. Phase 3 — Clone + config

Use `clone-template.md`. Parameters: `prev_id`, `new_id`, registry paths, schema fields.

- `cp {{models_dir}}{{prev_id}}.py {{models_dir}}{{new_id}}.py`
- `sed -i 's/{{prev_id}}/{{new_id}}/g' {{models_dir}}{{new_id}}.py`
- `cp {{configs_dir}}{{prev_id}}.yml {{configs_dir}}{{new_id}}.yml`
- restrict the `instances:` list to the smoke set for this iteration
- append new keys used by this patch
- append rows to both registries: schema is what `head -1` shows; follow it verbatim. `config_registry` typically uses `<new_id>.yml` as `base_config`, not the parent id.

## 5. Phase 4 — Quality gate

Each on its own one-liner:
- `python3 -c "import ast; ast.parse(open('{{models_dir}}{{new_id}}.py').read())"` → must be silent
- `python3 -c "import yaml; yaml.safe_load(open('{{configs_dir}}{{new_id}}.yml'))" && echo OK`
- `PYTHONPATH=. python3 -c "from src.models.{{new_id}} import get_model; print('import OK')"` → import must succeed even if `get_model()` needs args

## 6. Phase 5 — Commit

Stage only the specific files touched. Never `git add .` while any process is writing under `paths.results_dir`. Commit trailer: `Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>` (or the active model). Do not push unless the user explicitly asks.

## 7. Phase 6 — Launch + Monitor

Run the `commands.launch` line in a detached tmux session named per `commands.tmux_session_name`. Tee to `commands.driver_log`.

After 3-5 seconds, verify the allocator-assigned experiment id by reading `tail -3 {{registries.experiment_registry}}`. Never infer the id from tmux output or local numbering.

Arm a Monitor tool with the filter in `monitor-filter.md`, parameterized by `monitor.phase_markers` and `monitor.error_markers`. Use `tail -qF -n 0` so tail's `==> file <==` headers do not show up. If the filter still triggers too frequently, tighten it; do not sleep-poll.

## 8. Phase 7 — Collect + report

Use `report-template.md`. Minimum content:
- ASCII table (no borders) comparing each instance across: `report.baselines[*]`, the parent model, the new model, RPD%, delta vs parent
- rho dump per instance for the new model
- 1-2 highlighted phase-log lines that explain the result (warm-start winner, polish improved/rejected, rolling-horizon improvement)
- one-line verdict against `report.rpd_target`

## 9. Phase 8 — Iterate decision

Pass on all smoke instances within `rpd_target` → recommend a full sweep; do not auto-launch.
Partial improvement → root-cause the remaining axis and return to Phase 1.
Regression vs parent → roll back the new model row from both registries, flag the commit for later revert decision, return to Phase 0 with the new log evidence.
Infeasible or no improvement → Phase 0 with expanded scope (often means the hypothesis was wrong).

## Guardrails (cross-check against `project.yml.guardrails`)

- Before declaring a running experiment stopped: require 3 signals — process check, file mtime/log growth, and `index.csv` or run-dir growth over repeated samples. A single snapshot lies.
- Never infer experiment ids. Only report ids read from `registries.experiment_registry` or an existing `E#####/` directory.
- Live experiment writing under `paths.results_dir` → `git add .` is a contamination risk. Add specific paths only and warn the user before syncing.
- Use Edit/Write tools for code changes. Never route patches through shell here-docs.
- Before asking the user about scope or model choices, first read the registries. If unambiguous, skip the question.

## Subagent policy

- No new custom subagent types. Reuse `Explore` for broad log classification or wide code grep when direct reading would exceed ~3 files.
- Direct implementation for all code edits. Do not dispatch a general-purpose subagent for patch work unless the user explicitly asks for delegation.
- Do not invoke `superpowers:subagent-driven-development` or similar agent orchestration skills unless the user requests them.

## When the skill does not apply

- Single-line typo fixes or documentation edits.
- Questions about the project that don't involve model iteration (e.g., explaining existing code).
- Work outside any repo with a `.claude/project.yml`.

In those cases, proceed normally without this skill.
