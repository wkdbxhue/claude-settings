---
name: model-context-harness
description: Use when substantial Codex repo work must survive context resets through a file-backed proposition/model state, when `.agentctx` is present or requested, or when a cycle needs validated handoff state before final response.
---

# Model Context Harness

## Overview

Treat context as a compact problem instance, not a chat summary. The durable
state is the repository plus `.agentctx/`; `boot.model` is the minimal feasible
next-cycle model generated from validated propositions, constraints,
assignments, artifacts, and infeasibility state.

Core invariant:

```text
ExitAllowed(k)
<=> ValidCommit(k)
    & ContextCoversDelta(k)
    & BootFeasible(k+1)
    & Dirty(k)=false
```

If this skill is active, prior chat is not durable memory.

## When to Use

Use this skill for:

- multi-step implementation, refactoring, research, specification, or writing work
- autonomous work where the next cycle may start with little chat history
- tasks that create or change requirements, decisions, constraints, code, docs, or artifacts
- any request to initialize, validate, pack, repair, or commit `.agentctx` state
- any repo that already contains `.agentctx/.dirty`

Do not use it for:

- greetings, short factual answers, or one-shot commands
- work where the user explicitly forbids file writes
- pure artifact inspection with no durable task-state change, unless `.dirty` is open

## Quick Reference

```text
ACTION              COMMAND
Initialize          python <skill>/scripts/init_context.py --root .
Begin cycle         python <skill>/scripts/begin_cycle.py --root . --task t_name
Commit cycle        python <skill>/scripts/commit_cycle.py --root .
Validate            python <skill>/scripts/validate_context.py --root .
Pack boot only      python <skill>/scripts/pack_boot.py --root .
```

For a Codex user-scoped install on this machine, `<skill>` is usually:

```text
/root/.codex/skills/model-context-harness
```

For a repo-local install, use the actual repo-local skill path. Do not assume
`.agents/skills` unless that directory is the active skill location.

## Directory Contract

```text
.agentctx/
  .dirty
  project/
    theory.model
    schema.model
  cycle/
    propositions.tsv
    constraints.tsv
    tasks.tsv
    artifacts.tsv
    assignments.tsv
    unsat.tsv
    boot.model
  staging/
    cycle-XXXX.delta
  commits/
    cycle-XXXX.commit.json
  journal/
    journal.jsonl
```

`project/` is invariant theory: predicate vocabulary, schema, and global
constraints. `cycle/` is the current model instance: active task, typed atoms,
artifact pointers, assignments, and unsat cores. `journal/` is audit only; it is
not default resume context.

## Required Workflow

1. Initialize if needed.

```bash
python /root/.codex/skills/model-context-harness/scripts/init_context.py --root .
```

2. Begin a bounded cycle before durable decisions or artifact changes.

```bash
python /root/.codex/skills/model-context-harness/scripts/begin_cycle.py --root . --task "<task-id>"
```

If `.agentctx/.dirty` already exists, continue or repair that cycle. Do not open
another cycle.

3. Work in one bounded unit: one design decision, file-change group,
implementation increment, validation pass, blocker analysis, or context
maintenance operation.

4. Write a delta proposal in `.agentctx/staging/cycle-XXXX.delta`.

Good delta atoms:

```text
PROP	p_memory_unit	project	hard	decision	ContextAtomType=PropositionAtom	src=user	deps=	ttl=inf	status=active
CONSTRAINT	c_exit_commit	project	hard	ExitAllowed(k)->ValidCommit(k)&BootFeasible(k+1)&not Dirty(k)	src=harness	deps=	status=active
TASK_STATUS	t_schema	done	output=references/model-format.md
ARTIFACT	a_model_format	reference	references/model-format.md	AUTO	model_format	active
NEXT	t_validator_rules
```

Use a no-op only when nothing durable changed:

```text
NOOP	No new propositions, constraints, decisions, artifacts, assignments, or task status changes.
NEXT	<next-task-id>
```

5. If validation is already failing, repair context state before adding new work.

Treat these as required maintenance, not optional cleanup:

- artifact hash mismatch: add an `ARTIFACT` row with `AUTO` or the current
  `sha256:<hash>` for the same artifact id/path
- obsolete proposition or artifact: upsert the same id with `status=inactive`
  or `status=stale`, and keep the replacement active fact/artifact explicit
- old `in_progress` task that is no longer active: close it with
  `TASK_STATUS <id> done|blocked|superseded output=<evidence-or-reason>`
- stale active task: set `NEXT` to the true next task so `active_task` does not
  keep resurrecting completed work
- over-budget `boot.model`: retire superseded atoms and heavy artifacts instead
  of raising the budget first

Maintenance delta example:

```text
@delta cycle=0047 task=repair_context_state
ARTIFACT	a_solver_script	script	scripts/run_solver.py	AUTO	current_script	active
PROP	p_old_batch	cycle	hard	fact	retired_stale_batch_fact	src=cycle-0047	deps=	ttl=inf	status=inactive
TASK_STATUS	t_old_batch	superseded	output=superseded_by=t_current_batch
TASK_STATUS	repair_context_state	done	output=.agentctx/cycle/boot.model
NEXT	t_current_batch
```

6. Commit through the validator/packer.

```bash
python /root/.codex/skills/model-context-harness/scripts/commit_cycle.py --root .
```

The agent writes deltas. The commit path applies canonical TSV state, regenerates
`boot.model`, writes the commit certificate, appends the journal, and clears
`.dirty`. Do not hand-edit generated `boot.model` to fix missing state; record
the missing fact in the delta and regenerate.

7. Validate before final response.

```bash
python /root/.codex/skills/model-context-harness/scripts/validate_context.py --root .
```

Do not claim durable completion while `.agentctx/.dirty` exists or validation
fails.

If validation fails, the final response should report the failure only after a
repair attempt or a concrete blocker. Do not ignore hash mismatches because the
dirty cycle is closed; closed dirty state is not the same as valid context.

## Model Context Policy

Represent durable state as typed atoms:

```text
PROP = id, scope, modality, type, formula, source, deps, ttl, status
```

Prefer formulas over prose:

```text
ContentHeavy(x)->Referenced(x)&not Inlined(x)
ArtifactChanged(a,k)->ContextMentions(Hash(a,k),k)
DecisionMade(d,k)->PropositionRecorded(d,k)
ContradictionDetected(u,k)->UnsatCoreRecorded(u,k)
```

`boot.model` is a minimal feasible instance:

```text
min token_cost(S)
subject to active objective included
           relevant hard constraints included
           dependency closure included
           required artifacts referenced
           no active contradiction
           token budget respected
```

Use hard constraints for requirements that must hold. Use objectives only to
choose among feasible states, for example minimizing token cost or stale carried
history.

## Context Maintenance

Run this maintenance gate whenever a repo already has `.agentctx/`, before
starting major new work, and before final response:

```bash
python /root/.codex/skills/model-context-harness/scripts/validate_context.py --root .
```

Respond to failures this way:

```text
FAILURE                         REQUIRED ACTION
artifact hash mismatch           refresh ARTIFACT with AUTO/current sha256
missing active artifact           mark missing/stale or add correct path
boot over budget                  inactivate superseded atoms/artifacts first
old in_progress task              close as done/blocked/superseded
dirty cycle open                  continue or repair that cycle, do not start another
```

Prune by status, not deletion. Historical rows may stay in TSVs for audit, but
`boot.model` must carry only the active decision-relevant state for the next
task. If inactive or stale atoms still appear in `boot.model`, add a maintenance
delta that inactivates the right ids and repacks before continuing.

Old `in_progress` rows are context bugs unless they are the current `NEXT` task.
Resolve each one explicitly:

```text
TASK_STATUS	t_old_work	superseded	output=superseded_by=t_new_work
TASK_STATUS	t_blocked_work	blocked	output=waiting_for=<artifact-or-user-decision>
TASK_STATUS	t_finished_work	done	output=<artifact-path>
```

## Infeasibility

When requirements conflict, record an unsat core instead of silently choosing:

```text
UNSAT	u_binary_readable	core=p_boot_readable,p_boot_binary,p_binary_not_readable	reason=Boot cannot be directly LLM-readable and opaque-binary-only.	status=active
NEXT	t_repair_boot_format
```

Pack the next boot with the unsat core and a repair task.

## Common Mistakes

```text
MISTAKE                         FIX
Final answer with .dirty open    Commit or repair until validate passes
Manual boot.model edit           Encode the fact in delta; rerun commit
Narrative journal as handoff      Use PROP/CONSTRAINT/TASK/ARTIFACT atoms
README install path assumption    Use active Codex skill path, usually /root/.codex/skills
No-op by doing nothing            Write NOOP delta plus commit certificate
Artifact changed, hash stale      Add ARTIFACT with AUTO or current sha256
Stale facts bloating boot         Mark superseded ids inactive/stale and repack
Old in_progress survives          TASK_STATUS done/blocked/superseded before exit
Long rationale in boot            Reference artifact; carry only decision-relevant atoms
Hard requirement as objective     Record it as hard proposition or constraint
```

## Deployment Evidence

This revision was advanced under `superpowers:writing-skills`.

RED observations:

- Generic durable-handoff scenarios already passed without the skill; agents
  chose file-backed context over chat summaries. The skill should not spend most
  tokens teaching that obvious point.
- The deployment-review scenario blocked the original package because it had no
  RED/GREEN evidence, no quick reference, no common mistakes section, workflow
  wording in the description, and `.agents/skills` install guidance that did not
  match this Codex host.

GREEN acceptance criteria:

- agents choose `/root/.codex/skills/model-context-harness` for user-scoped Codex install
- agents refuse to hand-edit generated `boot.model`
- agents block deployment unless pressure evidence and operator sections exist
- executable smoke cycle passes: init, begin, delta, commit, validate
- real-workspace maintenance covers artifact hash repair, boot pruning, and
  stale `in_progress` task resolution before final handoff

## Script Summary

- `scripts/init_context.py`: create `.agentctx/` and seed project theory
- `scripts/begin_cycle.py`: create `.dirty` and a staging delta template
- `scripts/commit_cycle.py`: apply delta, pack boot, certify commit, clear dirty
- `scripts/pack_boot.py`: generate compact next-cycle `boot.model`
- `scripts/validate_context.py`: validate state, budget, duplicate IDs, hashes, dirty state

Read `references/model-format.md` and `references/delta-examples.md` when
authoring deltas or repairing validation failures.
