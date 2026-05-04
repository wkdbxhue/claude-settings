#!/usr/bin/env python3
"""Validate .agentctx state for the model-context-harness skill."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

from common import CANONICAL_FILES, approx_tokens, ctx_root, read_tsv, sha256_file


def _check_duplicates(rows: List[Dict[str, str]], key: str, label: str, errors: List[str]) -> None:
    seen = set()
    for row in rows:
        val = row.get(key, "")
        if not val:
            errors.append(f"{label}: missing {key} in row {row}")
        elif val in seen:
            errors.append(f"{label}: duplicate {key}={val}")
        seen.add(val)


def _parse_budget(boot: str, default: int) -> int:
    m = re.search(r"budget=(\d+)", boot[:200])
    if not m:
        return default
    return int(m.group(1))


def validate(root: Path, allow_dirty: bool = False, default_budget: int = 3000) -> Tuple[bool, Dict[str, object]]:
    base = ctx_root(root)
    errors: List[str] = []
    warnings: List[str] = []
    metrics: Dict[str, object] = {}

    if not base.exists():
        errors.append("missing .agentctx directory")
        return False, {"errors": errors, "warnings": warnings, "metrics": metrics}

    dirty = base / ".dirty"
    if dirty.exists() and not allow_dirty:
        errors.append("dirty cycle is open; commit or repair before exit")

    canonical_rows: Dict[str, List[Dict[str, str]]] = {}
    for name, (rel, header) in CANONICAL_FILES.items():
        path = base / rel
        if not path.exists():
            errors.append(f"missing canonical file: {rel}")
            continue
        rows = read_tsv(path, header)
        canonical_rows[name] = rows
        metrics[f"{name}_rows"] = len(rows)
        if name == "assignments":
            _check_duplicates(rows, "key", name, errors)
        else:
            _check_duplicates(rows, "id", name, errors)

    assignments = canonical_rows.get("assignments", [])
    active_task = ""
    for row in assignments:
        if row.get("key") == "active_task" and row.get("status", "active") == "active":
            active_task = row.get("value", "")

    for row in canonical_rows.get("tasks", []):
        if row.get("status") == "in_progress" and row.get("id") != active_task:
            errors.append(
                "old in_progress task is not active_task: "
                f"{row.get('id')} (active_task={active_task or 'unset'})"
            )

    boot = base / "cycle" / "boot.model"
    if not boot.exists():
        errors.append("missing cycle/boot.model")
    else:
        text = boot.read_text(encoding="utf-8")
        tokens = approx_tokens(text)
        budget = _parse_budget(text, default_budget)
        metrics["boot_approx_tokens"] = tokens
        metrics["boot_budget"] = budget
        if not text.startswith("@model"):
            errors.append("boot.model must start with @model")
        if tokens > budget:
            errors.append(f"boot.model over budget: approx_tokens={tokens} budget={budget}")

    # Validate local artifact hashes if path exists and hash is sha256.
    art_path = base / "cycle" / "artifacts.tsv"
    if art_path.exists():
        rows = read_tsv(art_path, CANONICAL_FILES["artifacts"][1])
        for row in rows:
            path_raw = row.get("path", "")
            h = row.get("hash", "")
            status = row.get("status", "")
            if not path_raw or status in {"external", "missing", "stale"}:
                continue
            p = (root / path_raw).resolve()
            if p.exists() and p.is_file() and h.startswith("sha256:"):
                actual = sha256_file(p)
                if actual != h:
                    errors.append(f"artifact hash mismatch for {path_raw}: expected {h}, actual {actual}")
            elif p.exists() and p.is_file() and not h:
                warnings.append(f"artifact has no hash: {path_raw}")
            elif not p.exists() and status == "active":
                warnings.append(f"active artifact path does not exist locally: {path_raw}")

    commits = list((base / "commits").glob("cycle-*.commit.json")) if (base / "commits").exists() else []
    metrics["commit_count"] = len(commits)

    return len(errors) == 0, {"errors": errors, "warnings": warnings, "metrics": metrics}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    ok, report = validate(root, allow_dirty=args.allow_dirty, default_budget=args.budget)
    if args.json:
        print(json.dumps({"ok": ok, **report}, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print("PASS" if ok else "FAIL")
        for e in report["errors"]:
            print(f"ERROR: {e}")
        for w in report["warnings"]:
            print(f"WARN: {w}")
        print(json.dumps(report["metrics"], indent=2, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
