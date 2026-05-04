#!/usr/bin/env python3
"""Begin a model-context-harness work cycle."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from common import append_journal, atomic_write, canonical_paths, ctx_root, ensure_dirs, file_hashes, next_cycle_id, read_json, write_json


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--task", required=True, help="Task id or compact task name")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    ensure_dirs(root)
    base = ctx_root(root)
    dirty = base / ".dirty"

    if dirty.exists():
        existing = read_json(dirty)
        print(f"dirty cycle already open: cycle={existing.get('cycle')} task={existing.get('task')}")
        print("commit or repair the existing cycle before starting another")
        return 2

    cycle = next_cycle_id(root)
    template = (
        f"@delta cycle={cycle} task={args.task}\n"
        "# Fill with proposition/model delta lines before commit.\n"
        "# PROP\tid\tscope\tmodality\ttype\tformula\tsource\tdeps\tttl\tstatus\n"
        "# CONSTRAINT\tid\tscope\tmodality\tformula\tsource\tdeps\tstatus\n"
        "# TASK\tid\tstatus\tpriority\tobjective\toutput\tdeps\n"
        "# TASK_STATUS\tid\tstatus\toutput=<path-or-note>\n"
        "# ARTIFACT\tid\tkind\tpath\thash\trole\tstatus\n"
        "# ASSIGN\tkey\tvalue\tsource\tstatus\n"
        "# UNSAT\tid\tcore=<ids>\treason=<text>\tstatus=active\n"
        "# NEXT\t<task-id>\n"
        "\n"
    )
    delta = base / "staging" / f"cycle-{cycle}.delta"
    atomic_write(delta, template)

    snapshot = file_hashes(canonical_paths(root))
    write_json(
        dirty,
        {
            "cycle": cycle,
            "task": args.task,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "delta": str(delta.relative_to(root)),
            "canonical_hashes_before": snapshot,
        },
    )
    append_journal(
        root,
        {
            "ts": datetime.now(timezone.utc).isoformat(),
            "cycle": cycle,
            "task": args.task,
            "event": "begin_cycle",
            "delta": str(delta.relative_to(root)),
        },
    )
    print(f"opened cycle {cycle}: {args.task}")
    print(f"delta: {delta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
