#!/usr/bin/env python3
"""Shared utilities for model-context-harness scripts."""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

CTX_DIR = ".agentctx"

PROP_HEADER = ["id", "scope", "modality", "type", "formula", "source", "deps", "ttl", "status"]
CONSTRAINT_HEADER = ["id", "scope", "modality", "formula", "source", "deps", "status"]
TASK_HEADER = ["id", "status", "priority", "objective", "output", "deps"]
ARTIFACT_HEADER = ["id", "kind", "path", "hash", "role", "status"]
ASSIGN_HEADER = ["key", "value", "source", "status"]
UNSAT_HEADER = ["id", "core", "reason", "status"]

CANONICAL_FILES = {
    "propositions": ("cycle/propositions.tsv", PROP_HEADER),
    "constraints": ("cycle/constraints.tsv", CONSTRAINT_HEADER),
    "tasks": ("cycle/tasks.tsv", TASK_HEADER),
    "artifacts": ("cycle/artifacts.tsv", ARTIFACT_HEADER),
    "assignments": ("cycle/assignments.tsv", ASSIGN_HEADER),
    "unsat": ("cycle/unsat.tsv", UNSAT_HEADER),
}


def ctx_root(root: Path) -> Path:
    return root / CTX_DIR


def ensure_dirs(root: Path) -> None:
    base = ctx_root(root)
    for rel in ["project", "cycle", "staging", "commits", "journal"]:
        (base / rel).mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)


def read_tsv(path: Path, header: Sequence[str]) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    rows: List[Dict[str, str]] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter="\t")
        first = True
        for parts in reader:
            if not parts or parts[0].startswith("#"):
                continue
            if first and parts == list(header):
                first = False
                continue
            first = False
            if len(parts) < len(header):
                parts = parts + [""] * (len(header) - len(parts))
            elif len(parts) > len(header):
                parts = parts[: len(header) - 1] + ["\t".join(parts[len(header) - 1 :])]
            rows.append(dict(zip(header, parts)))
    return rows


def write_tsv(path: Path, header: Sequence[str], rows: Iterable[Dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: List[str] = ["\t".join(header)]
    for row in rows:
        lines.append("\t".join(str(row.get(col, "")) for col in header))
    atomic_write(path, "\n".join(lines) + "\n")


def upsert(rows: List[Dict[str, str]], key: str, new_row: Dict[str, str]) -> Tuple[List[Dict[str, str]], str]:
    target = new_row.get(key, "")
    if not target:
        raise ValueError(f"missing key field {key!r} in row {new_row!r}")
    out = []
    action = "insert"
    replaced = False
    for row in rows:
        if row.get(key) == target:
            merged = dict(row)
            for k, v in new_row.items():
                if v != "":
                    merged[k] = v
            out.append(merged)
            replaced = True
            action = "update"
        else:
            out.append(row)
    if not replaced:
        out.append(new_row)
    return out, action


def load_all(root: Path) -> Dict[str, List[Dict[str, str]]]:
    base = ctx_root(root)
    data: Dict[str, List[Dict[str, str]]] = {}
    for name, (rel, header) in CANONICAL_FILES.items():
        data[name] = read_tsv(base / rel, header)
    return data


def write_json(path: Path, obj: object) -> None:
    atomic_write(path, json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def next_cycle_id(root: Path) -> str:
    commits = sorted((ctx_root(root) / "commits").glob("cycle-*.commit.json"))
    max_id = 0
    for p in commits:
        name = p.stem  # cycle-XXXX.commit
        raw = name.split(".")[0].replace("cycle-", "")
        try:
            max_id = max(max_id, int(raw))
        except ValueError:
            continue
    dirty = ctx_root(root) / ".dirty"
    if dirty.exists():
        try:
            d = read_json(dirty)
            raw = str(d.get("cycle", "0"))
            max_id = max(max_id, int(raw))
        except Exception:
            pass
    return f"{max_id + 1:04d}"


def approx_tokens(text: str) -> int:
    # Conservative approximation for English/code-like text.
    return max(1, (len(text) + 3) // 4)


def parse_kv_fields(fields: Sequence[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for field in fields:
        if "=" in field:
            k, v = field.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def append_journal(root: Path, event: dict) -> None:
    path = ctx_root(root) / "journal" / "journal.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


def file_hashes(paths: Iterable[Path]) -> Dict[str, str]:
    hashes: Dict[str, str] = {}
    for path in paths:
        if path.exists() and path.is_file():
            hashes[str(path)] = sha256_file(path)
    return hashes


def canonical_paths(root: Path) -> List[Path]:
    base = ctx_root(root)
    paths = [base / rel for rel, _ in CANONICAL_FILES.values()]
    paths.append(base / "cycle" / "boot.model")
    paths.append(base / "journal" / "journal.jsonl")
    return paths
