# Model Context Format

This reference defines the compact model/proposition format used by the `model-context-harness` skill.

## Design goal

The harness treats context as a minimal mathematical/model instance, not as a narrative memory log.

A cycle context should preserve:

```text
objective + variables + propositions + constraints + assignments + artifact pointers + infeasibility state
```

It should not preserve:

```text
chat history + completed-work prose + long rationale + full artifact bodies
```

## TSV atom files

All canonical atom files are line-oriented TSV. `#` starts a comment line.

### propositions.tsv

Columns:

```text
id	scope	modality	type	formula	source	deps	ttl	status
```

Example:

```text
p_context_physical	project	hard	fact	ContextStorage=PhysicalFiles	src=user	deps=	ttl=inf	status=active
p_memory_unit	project	hard	decision	MemoryUnit=PropositionAtom	src=user	deps=p_token_efficiency	ttl=inf	status=active
```

Allowed `scope` values are flexible but should usually be:

```text
project | cycle | task | artifact
```

Allowed `modality` values:

```text
hard | soft | assumption | derived | candidate
```

Common `type` values:

```text
fact | requirement | decision | constraint | objective | variable | preference
```

### constraints.tsv

Columns:

```text
id	scope	modality	formula	source	deps	status
```

Example:

```text
c_exit_commit	project	hard	ExitAllowed(k)->ValidCommit(k)&BootFeasible(k+1)&not Dirty(k)	src=harness	deps=	active
```

### tasks.tsv

Columns:

```text
id	status	priority	objective	output	deps
```

Common statuses:

```text
ready | active | in_progress | blocked | done | superseded | cancelled
```

Priority should be compact:

```text
P0 | P1 | P2 | P3
```

### artifacts.tsv

Columns:

```text
id	kind	path	hash	role	status
```

Use `sha256:<hex>` for local artifact hashes when available.

### assignments.tsv

Columns:

```text
key	value	source	status
```

Examples:

```text
active_task	t_validator_rules	src=cycle-0042	active
ctx_format	model_text	src=harness	active
```

### unsat.tsv

Columns:

```text
id	core	reason	status
```

Example:

```text
u_boot_binary	p_readable,p_binary,p_binary_unreadable	Boot cannot be directly readable and opaque binary only.	active
```

## boot.model

`boot.model` is the minimal next-cycle packet. It is generated from canonical atom files by `pack_boot.py` or `commit_cycle.py`.

Recommended shape:

```text
@model v=1 cycle=0042 budget=3000

OBJECTIVE
...

ASSIGNMENTS
...

PROPOSITIONS
...

CONSTRAINTS
...

TASKS
...

ARTIFACTS
...

UNSAT
...

NEXT
active_task=...
```

The boot packet is prompt-visible. Do not make it opaque binary or compressed text unless the runtime guarantees tool-based decoding before model use.
