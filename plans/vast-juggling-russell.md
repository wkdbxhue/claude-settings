# Plan: Apply backup workstation changes to current workspace

## Context
`/home/202602-iuam/20260407.tar.gz` is a snapshot of the user's remote workstation, where `main.py` and the results-directory management were refactored. The current container workspace (`/home/202602-iuam/workspace`) is older and lacks that refactor (we already saw symptoms: results land in timestamp dirs like `20260406_milp_t_..._m_02/`, no `experiment_registry.csv`, no `--comment/--cores` flags, old CPU-affinity logic).

The user wants only the *real diff* between backup and current applied — scoped to `main.py` and config/model/results management. The backup also contains a huge sandbox of new heuristic yml/py files; those are out of scope unless the user opts in.

## What changed in the backup (semantic diffs only — CRLF-only diffs ignored)

### A. Core refactor — results directory management (MUST APPLY)
1. **`main.py`** — large refactor (~440 lines diff). Key behavior changes:
   - Replaces timestamp-based batch dir names (`20260406_milp_t_..._m`) with **registry-based experiment IDs**: `results/E00001/`, `E00002/`, …
   - Adds `_next_experiment_id()` and `_append_registry()` helpers; auto-creates and appends to `results/experiment_registry.csv` (columns: `experiment_id, created_at, batch_dir, models, instances, comment`).
   - New CLI flags:
     - `--comment "<text>"` → recorded into the registry row.
     - `--cores {odd,even,all}` → restrict pinning to odd/even physical cores (lets two experiments share one box without contention).
   - CPU pinning refactor:
     - Removes the old `_physical_core_affinity_cpus()` (with its inline Windows ctypes blob) in favor of a cleaner `_one_cpu_per_physical_core()` (Linux sysfs `core_id`/`physical_package_id`-based, plus a separate Windows path).
     - Workers (`run_trial`) now also set `OMP_NUM_THREADS / MKL_NUM_THREADS / OPENBLAS_NUM_THREADS / NUMEXPR_NUM_THREADS` to `len(pinned_cores)` and call `psutil.Process().cpu_affinity(pinned_cores)` first thing.
     - Scheduler tracks `available_cores: list[int]` instead of `running_cpu_sum + affinity list` pair; cleaner pop/extend.
   - Adds `experiment_id` and `cpu_pinning` blocks to `batch.json`.
   - Renames worker arg `affinity_cpus` → `pinned_cores`.
   - Replaces silent `pass` on model-import failure with `logging.warning(...)` so missing-deps surface (this would have caught the earlier `gurobipy` issue immediately).

2. **`scripts/migrate_to_eid.py`** *(new file)* — one-shot dry-run/`--apply` tool that walks existing timestamp-named result dirs and renames them to `E#####`, appending rows to `experiment_registry.csv`. Use this to retrofit pre-refactor batches (including the `20260406_milp_t_milp_td_milp_ts_milp_tds_m_02/` we just produced).

3. **`scripts/run_registered_main.py`** *(new file)* — thin wrapper that calls `main.py` and registers the resulting batch (alternative entrypoint when you want to enforce registry creation). Optional; the refactored `main.py` already auto-registers, so this is mainly useful if some legacy invocation path bypasses `main.py`.

### B. Small hardening cleanups (LOW priority, safe to apply together)
4. **`src/utils/process_results.py`** — drops two `try/except Exception` wrappers around `v.X` and `model.ObjVal`. Lets real Gurobi errors surface instead of silently producing empty solutions.
5. **`src/utils/base_model.py`** — drops one `try/except` around `self._shadow_model.update()`.
6. **`analyze.py`** — drops several defensive `try/except` wrappers; extends `is_medium_group()` to also accept `bench_l/large`; changes `MEDIUM_OBJECTIVE_REFERENCE_MODEL` from `"paper_adv_decomp"` to `"ialns_d_opt"`.
7. **`dashboard.py`** — same defensive `try/except` cleanup pattern (not yet diffed in detail; verify before copy).

### C. Out of scope unless user opts in
- **New `M00001`–`M00011` MILP models + matching yml** under `src/models/` and `src/config/`. These look like a new MILP variant series; *not* what the user has been running (`milp_t / milp_td / milp_ts / milp_tds`). Mention to user before importing.
- **Hundreds of new heuristic yml/py files** (`ialns_*`, `best*`, `crit_*`, `gap*`, `bestmed_*`, `bestov*`, `bundlebest`, `clustering_mixin.py`, etc.) plus updates to `src/models/engine/*.py`, `src/models/dominance_*.py`, `src/utils/{plot_utils,styles,table_utils,analyze_results}.py`, several `scripts/build_paper_*` and `generate_benchmark_*`, and updated paper/formulation docs. These are the workstation experimental sandbox — unrelated to the directory management refactor. Skip unless explicitly requested.
- **`docs/experiment_registry_20260406_hold_retest.csv`**, `docs/architecture.md`, `docs/code_review_20260404.md`, `docs/ialns_variant_review_plan.md`, `param_tuning.md` — documentation only; copy if the user wants the workstation docs.
- Updated `instances/small/bench_s_00X_*.json` files differ but `instances/medium/*` are byte-identical, so the medium runs we care about will not change.

## Critical files to modify
- Replace whole-file: `/home/202602-iuam/workspace/main.py` ← `/tmp/backup_extract/main.py`
- Add new file: `/home/202602-iuam/workspace/scripts/migrate_to_eid.py` ← `/tmp/backup_extract/scripts/migrate_to_eid.py`
- Add new file: `/home/202602-iuam/workspace/scripts/run_registered_main.py` ← `/tmp/backup_extract/scripts/run_registered_main.py` *(optional)*
- Replace whole-file (small cleanups): `src/utils/process_results.py`, `src/utils/base_model.py`, `analyze.py`, `dashboard.py` *(optional but cheap)*

The user previously made a small fix to `main.py` (mtime 14:07, after our earlier kill). That fix is *not* in the backup snapshot (mtime 04:25). **Before overwriting `main.py`, diff the user's local fix against the backup and merge it forward** so we don't lose it. (If the local edit is purely cosmetic or the user confirms it can be discarded, just overwrite.)

## Execution steps (after approval)
1. Diff `workspace/main.py` against `backup/main.py` once more, identify the user's 14:07 local fix, and reapply it on top of the backup version.
2. Overwrite `main.py` with the backup version (with the user's local fix re-applied).
3. Copy `scripts/migrate_to_eid.py` (and optionally `scripts/run_registered_main.py`).
4. Optionally overwrite `process_results.py`, `base_model.py`, `analyze.py`, `dashboard.py`.
5. Run `python scripts/migrate_to_eid.py` (dry run) to inspect plan; then `--apply` if user wants old `20260406_*_m_02/` retrofitted into `E00001` etc.
6. Re-launch the experiment: `python main.py --non-interactive --medium milp_t milp_td milp_ts milp_tds --comment "medium MILP scaled-instances re-run"`.

## Verification
- After step 2: `python main.py --help` should show `--comment` and `--cores`.
- After step 6: a new `results/E00001/` (or next free ID) directory should appear, plus a row in `results/experiment_registry.csv`.
- Each `runs/R*/params.json` and `batch.json` should still be written; `batch.json` should now contain `experiment_id` and `cpu_pinning` blocks.
- Worker pinning sanity check: `taskset -p <worker pid>` should report a single-core mask matching one entry of `cpu_pinning.core_ids`.
- Confirm the old monitoring approach (poll `runs/R*/solution.json` for `metadata.objective`) still works — the refactor does not touch `process_results.save_results()` output schema.

## Open question for user
Should the new `M00001`–`M00011` MILP series (and their yml configs) be brought over too? They appear to be a newer MILP variant family on the workstation; if they are the "scaled instances" angle, I can include them. Otherwise I'll leave them out to keep the current `milp_t/td/ts/tds` ablation surface clean.
