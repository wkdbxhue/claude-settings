#!/usr/bin/env python3
"""Apply a staged delta, pack boot.model, validate, and clear .dirty."""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from common import (
    ARTIFACT_HEADER,
    ASSIGN_HEADER,
    CONSTRAINT_HEADER,
    PROP_HEADER,
    TASK_HEADER,
    UNSAT_HEADER,
    append_journal,
    canonical_paths,
    ctx_root,
    ensure_dirs,
    file_hashes,
    parse_kv_fields,
    read_json,
    read_tsv,
    sha256_file,
    upsert,
    write_json,
    write_tsv,
)
from pack_boot import build_boot
from validate_context import validate
from common import atomic_write, approx_tokens


class DeltaError(ValueError):
    pass


def parse_delta(path: Path) -> Dict[str, object]:
    if not path.exists():
        raise DeltaError(f"missing delta file: {path}")

    meta: Dict[str, str] = {}
    ops: List[Tuple[str, List[str], int]] = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@delta"):
            parts = line.split()
            for part in parts[1:]:
                if "=" in part:
                    k, v = part.split("=", 1)
                    meta[k] = v
            continue
        parts = raw.split("\t")
        op = parts[0].strip()
        fields = [p.strip() for p in parts[1:]]
        ops.append((op, fields, lineno))
    if not meta.get("cycle"):
        raise DeltaError("delta header missing cycle=<id>")
    if not meta.get("task"):
        raise DeltaError("delta header missing task=<id>")
    return {"meta": meta, "ops": ops}


def _expect(op: str, fields: List[str], n: int, lineno: int) -> None:
    if len(fields) < n:
        raise DeltaError(f"line {lineno}: {op} expects at least {n} fields, got {len(fields)}")


def apply_delta(root: Path, delta: Dict[str, object]) -> Dict[str, object]:
    base = ctx_root(root)
    changes: Dict[str, int] = {
        "props": 0,
        "constraints": 0,
        "tasks": 0,
        "task_status": 0,
        "artifacts": 0,
        "assignments": 0,
        "unsat": 0,
        "noop": 0,
        "notes": 0,
    }
    next_task = None

    props = read_tsv(base / "cycle" / "propositions.tsv", PROP_HEADER)
    constraints = read_tsv(base / "cycle" / "constraints.tsv", CONSTRAINT_HEADER)
    tasks = read_tsv(base / "cycle" / "tasks.tsv", TASK_HEADER)
    artifacts = read_tsv(base / "cycle" / "artifacts.tsv", ARTIFACT_HEADER)
    assignments = read_tsv(base / "cycle" / "assignments.tsv", ASSIGN_HEADER)
    unsat = read_tsv(base / "cycle" / "unsat.tsv", UNSAT_HEADER)
    notes: List[str] = []

    for op, fields, lineno in delta["ops"]:  # type: ignore[index]
        if op == "PROP":
            _expect(op, fields, 9, lineno)
            row = dict(zip(PROP_HEADER, fields[:9]))
            props, _ = upsert(props, "id", row)
            changes["props"] += 1
        elif op == "CONSTRAINT":
            _expect(op, fields, 7, lineno)
            row = dict(zip(CONSTRAINT_HEADER, fields[:7]))
            constraints, _ = upsert(constraints, "id", row)
            changes["constraints"] += 1
        elif op == "TASK":
            _expect(op, fields, 6, lineno)
            row = dict(zip(TASK_HEADER, fields[:6]))
            tasks, _ = upsert(tasks, "id", row)
            changes["tasks"] += 1
        elif op == "TASK_STATUS":
            _expect(op, fields, 2, lineno)
            task_id = fields[0]
            status = fields[1]
            kv = parse_kv_fields(fields[2:])
            found = False
            for row in tasks:
                if row.get("id") == task_id:
                    row["status"] = status
                    if "output" in kv:
                        row["output"] = kv["output"]
                    found = True
            if not found:
                tasks.append(
                    {
                        "id": task_id,
                        "status": status,
                        "priority": "P1",
                        "objective": task_id,
                        "output": kv.get("output", ""),
                        "deps": "",
                    }
                )
            changes["task_status"] += 1
        elif op == "ARTIFACT":
            _expect(op, fields, 6, lineno)
            row = dict(zip(ARTIFACT_HEADER, fields[:6]))
            # If hash is AUTO and path exists, fill sha256.
            if row.get("hash") in {"AUTO", "auto", "sha256:AUTO"}:
                p = (root / row.get("path", "")).resolve()
                if p.exists() and p.is_file():
                    row["hash"] = sha256_file(p)
            artifacts, _ = upsert(artifacts, "id", row)
            changes["artifacts"] += 1
        elif op == "ASSIGN":
            _expect(op, fields, 4, lineno)
            row = dict(zip(ASSIGN_HEADER, fields[:4]))
            assignments, _ = upsert(assignments, "key", row)
            changes["assignments"] += 1
        elif op == "UNSAT":
            _expect(op, fields, 3, lineno)
            kv = parse_kv_fields(fields[1:])
            row = {
                "id": fields[0],
                "core": kv.get("core", fields[1] if len(fields) > 1 else ""),
                "reason": kv.get("reason", fields[2] if len(fields) > 2 else ""),
                "status": kv.get("status", "active"),
            }
            unsat, _ = upsert(unsat, "id", row)
            changes["unsat"] += 1
        elif op == "NEXT":
            _expect(op, fields, 1, lineno)
            next_task = fields[0]
            row = {"key": "active_task", "value": next_task, "source": f"src=cycle-{delta['meta']['cycle']}", "status": "active"}  # type: ignore[index]
            assignments, _ = upsert(assignments, "key", row)
            changes["assignments"] += 1
        elif op == "NOOP":
            _expect(op, fields, 1, lineno)
            notes.append("NOOP: " + fields[0])
            changes["noop"] += 1
        elif op == "NOTE":
            _expect(op, fields, 1, lineno)
            notes.append(fields[0])
            changes["notes"] += 1
        else:
            raise DeltaError(f"line {lineno}: unsupported delta op {op!r}")

    if sum(v for k, v in changes.items() if k not in {"notes"}) == 0:
        raise DeltaError("delta contains no durable changes and no NOOP")
    if next_task is None:
        raise DeltaError("delta must include NEXT <task-id>")

    write_tsv(base / "cycle" / "propositions.tsv", PROP_HEADER, props)
    write_tsv(base / "cycle" / "constraints.tsv", CONSTRAINT_HEADER, constraints)
    write_tsv(base / "cycle" / "tasks.tsv", TASK_HEADER, tasks)
    write_tsv(base / "cycle" / "artifacts.tsv", ARTIFACT_HEADER, artifacts)
    write_tsv(base / "cycle" / "assignments.tsv", ASSIGN_HEADER, assignments)
    write_tsv(base / "cycle" / "unsat.tsv", UNSAT_HEADER, unsat)

    return {"changes": changes, "next_task": next_task, "notes": notes}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--keep-dirty-on-fail", action="store_true", default=True)
    args = parser.parse_args()

    root = Path(args.root).resolve()
    ensure_dirs(root)
    base = ctx_root(root)
    dirty_path = base / ".dirty"

    if not dirty_path.exists():
        print("ERROR: no .agentctx/.dirty; begin a cycle first")
        return 2

    dirty = read_json(dirty_path)
    cycle = str(dirty.get("cycle"))
    task = str(dirty.get("task"))
    delta_path = root / str(dirty.get("delta", f".agentctx/staging/cycle-{cycle}.delta"))

    before_hashes = file_hashes(canonical_paths(root))
    try:
        delta = parse_delta(delta_path)
        meta = delta["meta"]  # type: ignore[assignment]
        if meta.get("cycle") != cycle:  # type: ignore[union-attr]
            raise DeltaError(f"delta cycle {meta.get('cycle')} does not match dirty cycle {cycle}")  # type: ignore[union-attr]
        result = apply_delta(root, delta)

        boot_text = build_boot(root, cycle=cycle, budget=args.budget)
        atomic_write(base / "cycle" / "boot.model", boot_text)

        # Validate with dirty allowed first; dirty is cleared only after commit cert is written.
        ok, report = validate(root, allow_dirty=True, default_budget=args.budget)
        if not ok:
            raise DeltaError("validation failed after applying delta: " + json.dumps(report["errors"], ensure_ascii=False))

        after_hashes = file_hashes(canonical_paths(root))
        changed_files = [p for p, h in after_hashes.items() if before_hashes.get(p) != h]
        commit = {
            "cycle": cycle,
            "task": task,
            "committed_at": datetime.now(timezone.utc).isoformat(),
            "delta": str(delta_path.relative_to(root)) if delta_path.is_relative_to(root) else str(delta_path),
            "changes": result["changes"],
            "next_task": result["next_task"],
            "notes": result["notes"],
            "boot_model": str((base / "cycle" / "boot.model").relative_to(root)),
            "boot_approx_tokens": approx_tokens(boot_text),
            "validation": report,
            "changed_files": changed_files,
            "hashes_after": after_hashes,
        }
        commit_path = base / "commits" / f"cycle-{cycle}.commit.json"
        write_json(commit_path, commit)

        append_journal(
            root,
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "cycle": cycle,
                "task": task,
                "event": "commit_cycle",
                "commit": str(commit_path.relative_to(root)),
                "boot_approx_tokens": approx_tokens(boot_text),
                "next_task": result["next_task"],
            },
        )

        dirty_path.unlink()
        ok2, report2 = validate(root, allow_dirty=False, default_budget=args.budget)
        if not ok2:
            print("ERROR: post-commit validation failed")
            print(json.dumps(report2, indent=2, ensure_ascii=False, sort_keys=True))
            return 1

        print(f"committed cycle {cycle}: {task}")
        print(f"commit: {commit_path}")
        print(f"boot approx tokens: {approx_tokens(boot_text)}")
        return 0
    except Exception as exc:
        print(f"ERROR: commit failed: {exc}")
        append_journal(
            root,
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "cycle": cycle,
                "task": task,
                "event": "commit_failed",
                "error": str(exc),
            },
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
