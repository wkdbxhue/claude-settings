# Operator Guide

## Minimal cycle

```bash
python .agents/skills/model-context-harness/scripts/init_context.py --root .
python .agents/skills/model-context-harness/scripts/begin_cycle.py --root . --task t_initial
# do work
# edit .agentctx/staging/cycle-XXXX.delta
python .agents/skills/model-context-harness/scripts/commit_cycle.py --root .
python .agents/skills/model-context-harness/scripts/validate_context.py --root .
```

## Exit gate

A supervisor can treat the following as the hard exit gate:

```bash
python .agents/skills/model-context-harness/scripts/validate_context.py --root .
test ! -f .agentctx/.dirty
test -f .agentctx/cycle/boot.model
ls .agentctx/commits/*.commit.json >/dev/null
```

## Recommended integration

For strict automation, do not let the agent write canonical context directly. Let it write only `.agentctx/staging/cycle-XXXX.delta`; then run `commit_cycle.py` outside the agent turn.

## No-op policy

No-op cycles are valid only when the delta contains `NOOP` and still specifies `NEXT`.
