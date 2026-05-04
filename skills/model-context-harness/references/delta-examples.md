# Delta Examples

A delta proposal is written by Codex in `.agentctx/staging/cycle-XXXX.delta` before a context commit.

## Basic delta

```text
@delta cycle=0042 task=t_schema
PROP	p_memory_unit	project	hard	decision	MemoryUnit=PropositionAtom	src=cycle-0042	deps=	ttl=inf	status=active
CONSTRAINT	c_carry_relevant	project	hard	Carry(p)->Relevant(p,ActiveTask)	src=cycle-0042	deps=p_memory_unit	status=active
TASK_STATUS	t_schema	done	output=references/model-format.md
NEXT	t_validator_rules
```

## Artifact update

```text
@delta cycle=0043 task=t_write_docs
ARTIFACT	a_spec	doc	docs/context-harness.md	sha256:0123456789abcdef...	primary_spec	active
PROP	p_spec_written	cycle	derived	fact	Artifact(a_spec)=Written	src=cycle-0043	deps=	ttl=5	status=active
TASK_STATUS	t_write_docs	done	output=docs/context-harness.md
NEXT	t_implement_validator
```

## No-op delta

Use only when the cycle inspected state but found no durable state change.

```text
@delta cycle=0044 task=t_inspect
NOOP	No new propositions, constraints, decisions, artifacts, assignments, unsat cores, or task-state changes.
NEXT	t_implement_validator
```

## Unsat delta

```text
@delta cycle=0045 task=t_check_feasibility
UNSAT	u_boot_encoding	core=p_boot_readable,p_boot_opaque_binary,p_opaque_not_readable	reason=Boot cannot be both prompt-readable and opaque-binary-only.
TASK_STATUS	t_check_feasibility	done	output=.agentctx/cycle/unsat.tsv
NEXT	t_relax_encoding_constraint
```

## Context maintenance delta

Use when validation reports stale hashes, old active work, or boot bloat.

```text
@delta cycle=0046 task=repair_context_state
ARTIFACT	a_solver_script	script	scripts/run_solver.py	AUTO	current_script	active
PROP	p_old_batch	cycle	hard	fact	retired_stale_batch_fact	src=cycle-0046	deps=	ttl=inf	status=inactive
ARTIFACT	a_old_log	log	results/old_batch/tmux.log	AUTO	old_batch	stale
TASK_STATUS	t_old_batch	superseded	output=superseded_by=t_current_batch
TASK_STATUS	repair_context_state	done	output=.agentctx/cycle/boot.model
NEXT	t_current_batch
```

## Supported line types

```text
PROP	id	scope	modality	type	formula	source	deps	ttl	status
CONSTRAINT	id	scope	modality	formula	source	deps	status
TASK	id	status	priority	objective	output	deps
TASK_STATUS	id	status	output=<path-or-note>
ARTIFACT	id	kind	path	hash	role	status
ASSIGN	key	value	source	status
UNSAT	id	core=<ids>	reason=<text>	status=<active|resolved>
NEXT	<task-id>
NOOP	<reason>
NOTE	<short audit note>
```
