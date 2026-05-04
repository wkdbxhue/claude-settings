#!/usr/bin/env python3
"""Generate .agentctx/cycle/boot.model from canonical atom files."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List

from common import approx_tokens, atomic_write, ctx_root, load_all, read_tsv, ASSIGN_HEADER


def _active(rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    inactive_statuses = {"inactive", "stale", "superseded", "retracted", "cancelled", "resolved"}
    return [r for r in rows if r.get("status", "active") not in inactive_statuses]


def _priority_value(p: str) -> int:
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    return order.get(p, 9)


def build_boot(root: Path, cycle: str = "unknown", budget: int = 3000) -> str:
    data = load_all(root)
    assignments = _active(data["assignments"])
    active_task = "unset"
    for row in assignments:
        if row.get("key") == "active_task":
            active_task = row.get("value") or active_task
        if row.get("key") == "boot_budget":
            try:
                budget = int(row.get("value", budget))
            except ValueError:
                pass

    props = _active(data["propositions"])
    constraints = _active(data["constraints"])
    tasks = _active(data["tasks"])
    artifacts = _active(data["artifacts"])
    unsat = _active(data["unsat"])

    # Sort for deterministic packing. Hard/project atoms first; ready/active P0 tasks first.
    props.sort(key=lambda r: (r.get("modality") != "hard", r.get("scope") != "project", r.get("id", "")))
    constraints.sort(key=lambda r: (r.get("modality") != "hard", r.get("scope") != "project", r.get("id", "")))
    tasks.sort(key=lambda r: (_priority_value(r.get("priority", "P9")), r.get("status") == "done", r.get("id", "")))
    artifacts.sort(key=lambda r: (r.get("role", ""), r.get("id", "")))

    sections: List[str] = []
    sections.append(f"@model v=1 cycle={cycle} budget={budget}")
    sections.append("\nOBJECTIVE")
    active_tasks = [t for t in tasks if t.get("id") == active_task]
    if active_tasks:
        t = active_tasks[0]
        sections.append(f"active_task={t.get('id')} status={t.get('status')} objective={t.get('objective')}")
    else:
        sections.append(f"active_task={active_task}")

    sections.append("\nASSIGNMENTS")
    for r in assignments:
        sections.append(f"{r.get('key')}={r.get('value')} source={r.get('source')}")

    sections.append("\nPROPOSITIONS")
    for r in props:
        sections.append(
            f"{r.get('id')}|{r.get('scope')}|{r.get('modality')}|{r.get('type')}|{r.get('formula')}|deps={r.get('deps')}"
        )

    sections.append("\nCONSTRAINTS")
    for r in constraints:
        sections.append(f"{r.get('id')}|{r.get('scope')}|{r.get('modality')}|{r.get('formula')}|deps={r.get('deps')}")

    sections.append("\nTASKS")
    for r in tasks:
        if r.get("status") != "done" or r.get("id") == active_task:
            sections.append(f"{r.get('id')}|{r.get('status')}|{r.get('priority')}|{r.get('objective')}|deps={r.get('deps')}")

    sections.append("\nARTIFACTS")
    for r in artifacts:
        sections.append(f"{r.get('id')}|{r.get('kind')}|{r.get('path')}|{r.get('hash')}|role={r.get('role')}")

    if unsat:
        sections.append("\nUNSAT")
        for r in unsat:
            sections.append(f"{r.get('id')}|core={r.get('core')}|reason={r.get('reason')}|status={r.get('status')}")

    sections.append("\nNEXT")
    sections.append(f"active_task={active_task}")

    # Enforce budget by dropping lower-yield sections in a safe order.
    text = "\n".join(sections).rstrip() + "\n"
    if approx_tokens(text) <= budget:
        return text

    # If over budget, prune artifacts then soft propositions/constraints then non-active tasks.
    def render(prune_level: int) -> str:
        out: List[str] = [f"@model v=1 cycle={cycle} budget={budget}", "\nOBJECTIVE"]
        out.append(f"active_task={active_task}")
        out.append("\nASSIGNMENTS")
        for r in assignments:
            out.append(f"{r.get('key')}={r.get('value')}")
        out.append("\nPROPOSITIONS")
        for r in props:
            if prune_level >= 2 and r.get("modality") != "hard":
                continue
            out.append(f"{r.get('id')}|{r.get('scope')}|{r.get('modality')}|{r.get('type')}|{r.get('formula')}")
        out.append("\nCONSTRAINTS")
        for r in constraints:
            if prune_level >= 2 and r.get("modality") != "hard":
                continue
            out.append(f"{r.get('id')}|{r.get('scope')}|{r.get('modality')}|{r.get('formula')}")
        out.append("\nTASKS")
        for r in tasks:
            if r.get("id") == active_task or r.get("status") in {"active", "ready", "blocked"}:
                out.append(f"{r.get('id')}|{r.get('status')}|{r.get('priority')}|{r.get('objective')}")
        if prune_level < 1:
            out.append("\nARTIFACTS")
            for r in artifacts:
                out.append(f"{r.get('id')}|{r.get('kind')}|{r.get('path')}|{r.get('hash')}|role={r.get('role')}")
        elif artifacts:
            out.append("\nARTIFACTS")
            for r in artifacts[:20]:
                out.append(f"{r.get('id')}|{r.get('path')}|{r.get('hash')}")
        if unsat:
            out.append("\nUNSAT")
            for r in unsat:
                out.append(f"{r.get('id')}|core={r.get('core')}|reason={r.get('reason')}")
        out.append("\nNEXT")
        out.append(f"active_task={active_task}")
        return "\n".join(out).rstrip() + "\n"

    for level in [1, 2, 3]:
        candidate = render(level)
        if approx_tokens(candidate) <= budget:
            return candidate
    return render(3)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--cycle", default="unknown")
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    root = Path(args.root).resolve()
    text = build_boot(root, cycle=args.cycle, budget=args.budget)
    out = Path(args.output).resolve() if args.output else ctx_root(root) / "cycle" / "boot.model"
    atomic_write(out, text)
    print(f"wrote {out} approx_tokens={approx_tokens(text)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
