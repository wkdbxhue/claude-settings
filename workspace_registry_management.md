# Workspace Registry Management

Purpose
- Document active registry/discovery flow for `src/models/`, `src/config/`, and `results/`.
- Separate runtime truth from metadata CSVs.

Scope
- Workspace: `/home/202602-iuam/workspace`
- Entry point: `main.py`

Runtime Truth

Area                    Source of truth                        Used by runtime?   Notes
models                  `src/models/*.py`                      yes                Module valid if file exposes `get_model()`
configs                 `src/config/*.yml`                    yes                Config-backed model key discovered from filename stem
experiments             `results/experiment_registry.csv`      yes                Next `E.....` batch ID allocated from this CSV
paper manifests         `results/paper.yml`, `paper_ab.yml`   no                 Reporting manifests for `dashboard.py`, not experiment launch registry
archived models/configs `.archive/src/models`, `.archive/src/config` no          Not scanned by `main.py`

How `main.py` Works
- `_discover_available_models(config_dir)` scans:
  - `src/config/*.yml`
  - `src/models/*.py` with `get_model()`
- Selected model key may come from config file, model module, or both.
- `_next_experiment_id()` scans `results/experiment_registry.csv`.
- `_append_registry()` appends one row per launched batch.

Metadata Registries

File                                Role                                Runtime critical?   Drift risk
`src/models/model_registry.csv`     Human-facing model lineage/notes     no                  yes
`src/config/config_registry.csv`    Human-facing config lineage/notes    no                  yes
`results/experiment_registry.csv`   Batch history + ID allocator         yes                 yes, high

Interpretation Rules
- If model/config file exists in active tree and `main.py` can discover it, runtime sees it even if metadata CSV missing/stale.
- If metadata CSV lists model/config but file moved to `.archive`, runtime does not see it.
- `results/experiment_registry.csv` mismatch is dangerous: wrong next ID, ambiguous experiment history.

Current Management Pattern

Action                         Required updates
add model file                 add `src/models/<name>.py`; optional but recommended: update `model_registry.csv`
add config file                add `src/config/<name>.yml`; optional but recommended: update `config_registry.csv`
launch experiment              `main.py` updates `results/experiment_registry.csv` automatically
archive model/config           move file out of active tree; then update metadata CSVs if keeping inventories clean
manual merged/copy batch       create self-contained `results/E.....`; add explicit registry row in `results/experiment_registry.csv`
paper reporting change         update `paper.yml` or `paper_ab.yml`; no effect on launcher discovery

Naming Scope

Case                           Naming rule
heuristic development variants use provisional `M#####` model/config keys
official promoted heuristics   use descriptive standalone names
exact MILP family variants     keep descriptive names such as `milp_t`, `milp_tb`, `milp_td`, `milp_tdb`

Operational Rules
- Treat active file tree as runtime truth for models/configs.
- Treat `results/experiment_registry.csv` as authoritative for official experiment IDs.
- Never infer official batch ID from tmux name, local numbering guess, or planned sequence.
- After archive/move/rename under `src/models` or `src/config`, update metadata CSVs deliberately if documentation cleanliness matters.
- Before removing parent/wrapper modules, check reverse dependencies of all kept files.
- For manual merged batches, use copy-only self-contained runs.

When To Consult This Note
- Model exists vs registry row disagree.
- Config exists vs registry row disagree.
- Archive cleanup planning.
- Experiment ID / batch provenance questions.
- `paper.yml` vs `paper_ab.yml` vs launcher behavior confusion.

Quick Triage

Question                                 Check first
why model key launchable?                `src/config/<key>.yml` and `src/models/<key>.py`
why model key missing?                   file absent from active tree or no `get_model()`
why next experiment ID odd?              `results/experiment_registry.csv`
why dashboard table stale?               `results/paper*.yml` source batches
why registry CSV stale after archive?    metadata CSVs are not runtime-maintained
