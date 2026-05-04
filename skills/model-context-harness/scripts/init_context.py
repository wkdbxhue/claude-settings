#!/usr/bin/env python3
"""Initialize .agentctx for the model-context-harness skill."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from common import (
    ARTIFACT_HEADER,
    ASSIGN_HEADER,
    CANONICAL_FILES,
    CONSTRAINT_HEADER,
    PROP_HEADER,
    TASK_HEADER,
    UNSAT_HEADER,
    append_journal,
    atomic_write,
    ctx_root,
    ensure_dirs,
    write_tsv,
)

DEFAULT_THEORY = """@theory v=1

SETS
Cycle File Artifact Task Proposition Constraint

PREDICATES
Updated(file_set,cycle)
Generated(file,cycle)
Dirty(cycle)
ValidCommit(cycle)
BootFeasible(cycle)
Carry(proposition,boot)
Relevant(proposition,task)
Depends(proposition,proposition)
Contradicts(proposition,proposition)
ContentHeavy(artifact)
Referenced(artifact)
Inlined(artifact)

INVARIANTS
ExitAllowed(k)->ValidCommit(k)&BootFeasible(k+1)&not Dirty(k)
ContentHeavy(x)->Referenced(x)&not Inlined(x)
PriorChat(k)->InvalidMemory(k+1)
Done(t,k)->not Carry(DetailOf(t),Boot(k+1))
"""

DEFAULT_SCHEMA = """@schema v=1

CANONICAL_ATOMS
PROP id scope modality type formula source deps ttl status
CONSTRAINT id scope modality formula source deps status
TASK id status priority objective output deps
ARTIFACT id kind path hash role status
ASSIGN key value source status
UNSAT id core reason status

DELTA_LINES
PROP\tid\tscope\tmodality\ttype\tformula\tsource\tdeps\tttl\tstatus
CONSTRAINT\tid\tscope\tmodality\tformula\tsource\tdeps\tstatus
TASK\tid\tstatus\tpriority\tobjective\toutput\tdeps
TASK_STATUS\tid\tstatus\toutput=<path-or-note>
ARTIFACT\tid\tkind\tpath\thash\trole\tstatus
ASSIGN\tkey\tvalue\tsource\tstatus
UNSAT\tid\tcore=<ids>\treason=<text>\tstatus=active
NEXT\t<task-id>
NOOP\t<reason>
"""

SEED_PROPS = [
    {
        "id": "p_context_physical",
        "scope": "project",
        "modality": "hard",
        "type": "fact",
        "formula": "ContextStorage=PhysicalFiles",
        "source": "harness",
        "deps": "",
        "ttl": "inf",
        "status": "active",
    },
    {
        "id": "p_prior_chat_invalid",
        "scope": "project",
        "modality": "hard",
        "type": "constraint",
        "formula": "PriorChat(k)->InvalidMemory(k+1)",
        "source": "harness",
        "deps": "",
        "ttl": "inf",
        "status": "active",
    },
    {
        "id": "p_atom_proposition",
        "scope": "project",
        "modality": "hard",
        "type": "decision",
        "formula": "ContextAtomType=PropositionAtom",
        "source": "harness",
        "deps": "",
        "ttl": "inf",
        "status": "active",
    },
]

SEED_CONSTRAINTS = [
    {
        "id": "c_exit_commit",
        "scope": "project",
        "modality": "hard",
        "formula": "ExitAllowed(k)->ValidCommit(k)&BootFeasible(k+1)&not Dirty(k)",
        "source": "harness",
        "deps": "",
        "status": "active",
    },
    {
        "id": "c_content_no_inline",
        "scope": "project",
        "modality": "hard",
        "formula": "ContentHeavy(x)->Referenced(x)&not Inlined(x)",
        "source": "harness",
        "deps": "",
        "status": "active",
    },
]

SEED_ASSIGNMENTS = [
    {"key": "ctx_format", "value": "model_text", "source": "harness", "status": "active"},
    {"key": "boot_budget", "value": "3000", "source": "harness", "status": "active"},
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--force", action="store_true", help="Overwrite seed files if present")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    ensure_dirs(root)
    base = ctx_root(root)

    for rel, header in CANONICAL_FILES.values():
        path = base / rel
        if args.force or not path.exists():
            write_tsv(path, header, [])

    prop_path = base / "cycle" / "propositions.tsv"
    constraint_path = base / "cycle" / "constraints.tsv"
    assign_path = base / "cycle" / "assignments.tsv"

    if args.force or prop_path.stat().st_size <= len("\t".join(PROP_HEADER)) + 2:
        write_tsv(prop_path, PROP_HEADER, SEED_PROPS)
    if args.force or constraint_path.stat().st_size <= len("\t".join(CONSTRAINT_HEADER)) + 2:
        write_tsv(constraint_path, CONSTRAINT_HEADER, SEED_CONSTRAINTS)
    if args.force or assign_path.stat().st_size <= len("\t".join(ASSIGN_HEADER)) + 2:
        write_tsv(assign_path, ASSIGN_HEADER, SEED_ASSIGNMENTS)

    theory_path = base / "project" / "theory.model"
    schema_path = base / "project" / "schema.model"
    if args.force or not theory_path.exists():
        atomic_write(theory_path, DEFAULT_THEORY)
    if args.force or not schema_path.exists():
        atomic_write(schema_path, DEFAULT_SCHEMA)

    boot = base / "cycle" / "boot.model"
    if args.force or not boot.exists():
        atomic_write(
            boot,
            "@model v=1 cycle=0000 budget=3000\n\n"
            "OBJECTIVE\nInitialize model context harness.\n\n"
            "PROPOSITIONS\n"
            "p_context_physical project hard fact ContextStorage=PhysicalFiles\n"
            "p_atom_proposition project hard decision ContextAtomType=PropositionAtom\n\n"
            "CONSTRAINTS\n"
            "c_exit_commit project hard ExitAllowed(k)->ValidCommit(k)&BootFeasible(k+1)&not Dirty(k)\n\n"
            "NEXT\nactive_task=unset\n",
        )

    append_journal(
        root,
        {
            "ts": datetime.now(timezone.utc).isoformat(),
            "event": "init_context",
            "root": str(root),
        },
    )
    print(f"initialized {base}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
