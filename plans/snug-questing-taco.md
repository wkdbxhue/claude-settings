# Plan: Branch-and-Cut-and-Bound (BC&B) algorithm for IUAM-MILP

## Context

E00005 batch (medium instances, 3600s TL) shows that **all four MILP variants
(milp_t / milp_td / milp_ts / milp_tds) hit the time limit on every instance**
with gaps 130–270%. milp_td produces tighter bounds than milp_t on every
solved instance (6/6) but the incumbent quality is mixed (4/6), confirming
the classic phenomenon: extra static cuts shrink LP relaxation but slow node
throughput, so under a hard time-limit the *incumbent* may regress while the
*bound* improves.

To break out of this regime we need to (a) keep the model lean at the root
to preserve node throughput, and (b) inject the structurally strong
inequalities **only where they actually cut off the current LP solution**.
That is exactly what a Branch-and-Cut-and-Bound design provides via Gurobi's
callback API. No callback infrastructure currently exists in the codebase
(`grep` for `cbCut`/`cbLazy`/`LazyConstraints` returns empty), so this is a
greenfield addition.

The intended outcome: a new model variant `milp_bc` that (i) starts from the
`milp_tds` formulation with the heaviest constraint families *removed*,
(ii) re-injects them lazily through callbacks, and (iii) optionally adds
data-driven user cuts derived from dominance reasoning. Success metric:
better incumbent at the same time limit on bench_m_030..050, ideally with
strictly smaller gap than `milp_tds`.

## Problem recap (from `docs/formulations/milp.md`)

Intermodal Urban Air Mobility routing. Decision variables of interest for
cut design:

- `x_{d,i,j}`, `y_{d,i,j,k}` — demand routing on non-UAM / scheduled arcs
- `z_{v,i,j,f}` — UAM arc usage by vehicle `v` at flight slot `f`
- `dep_{v,f}`, `arr_{v,f}` — flight timing
- `ser_{v,d,f}`, `w_{v,d,i,j,f}` — McCormick of `ser·z`
- `n_{v,i,j,f}`, `q_{v,d,i,j,f}` — passenger count + cost-share McCormick
- `δ^{arr}_{v,v',f,f'}`, `δ^{dep}_{v,v',f,f'}` — vertiport congestion ordering

The two **dominant constraint families by count** are:

1. **Vertiport congestion separation (constraint family VI, milp.md:563–610)** —
   four big-M ordering constraints for *every* pair `(v,f), (v',f')` with
   `v<v'`. O(|V|²|F|²). These are the textbook lazy-cut targets: in any LP
   relaxation only a tiny fraction are tight.
2. **McCormick blocks for `w` and `q` (milp.md:430–535)** — three
   inequalities per `(v,d,i,j,f)`. Cannot be made fully lazy (needed for
   correctness) but the *upper* envelope inequalities can be added as user
   cuts on demand.

## Design

### 1. Base model: `src/models/milp_bc.py`

Clone `src/models/milp_tds.py` (full dominance + symmetry + Prop 8). Reuse
`build_*` helpers from `milp_tds.py` directly — do not copy. Modifications:

- **Skip family VI at build time.** Do not create the four ordering
  constraints. Keep `δ^{arr}`, `δ^{dep}` variables, but only those whose
  index pair survives reachability preprocessing.
- Set `model.Params.LazyConstraints = 1`.
- Set `model.Params.PreCrush = 1` (required for user cuts).
- Register `model._cb_state` dict carrying instance data needed by callbacks
  (vehicle list, vertiport adjacency, big-M values, dominance tables).

### 2. Lazy separator: vertiport congestion (correctness-critical)

Trigger: `where == GRB.Callback.MIPSOL`.

```
for each vertiport p:
  query incumbent arr_{v,f}, dep_{v,f} for flights touching p
  for every unordered pair (v,f), (v',f') in p:
    if |arr_{v,f} - arr_{v',f'}| < min_separation_arr:
        add lazy cut: the 4 ordering big-M constraints for that pair
    same for dep
```

Implementation: a `_separate_congestion(model, where)` function. Reuse the
existing sparse adjacency in `milp_tds.py:638` so we iterate only over real
vertiport pairs. Use `model.cbLazy(...)`.

This is the core cut family that turns a quadratic static block into an
on-demand stream — exactly the pattern that improves incumbent quality
under a TL.

### 3. User cuts: dominance-derived clique / cover (bound-strengthening)

Trigger: `where == GRB.Callback.MIPNODE` AND
`cbGet(GRB.Callback.MIPNODE_STATUS) == GRB.OPTIMAL`.

Three families, each implemented as a separator that calls `model.cbCut`:

a. **Dominance clique on demand routing.** Reuse the dominance partial
   order computed by `milp_td`'s preprocessing
   (`docs/paperwork/dominance_preprocessing_section.md`, Propositions 1–4).
   For any chain `i₁ ≻ i₂ ≻ … ≻ iₖ` of dominated alternatives for a
   single demand, the inequality `Σ x_{d,i_t,*} ≤ 1` is valid and often
   cuts fractional solutions where the LP picks two dominated arcs.
   Separate by computing each chain's LP sum and adding only if `> 1+ε`.

b. **Capacity cover on `n_{v,i,j,f}`.** For arcs where the LP relaxation
   has `Σ_d w_{v,d,i,j,f} > Cap_v`, lift to a cover inequality on the
   demand subset. Use the standard Gu–Nemhauser–Savelsbergh lifting.

c. **No-trailing-reposition violation cut.** Proposition 8 in milp_tds is
   currently *static*. Add it lazily instead: only enforce
   `rep_{v,f} ≤ Σ z_{v,j,k,f'>f}` for the specific `(v,f)` whose LP value
   violates it. Static count is O(|V|·|F|), most are slack.

### 4. Custom branching priorities

Set `BranchPriority` on variables:

| Variable family | Priority |
|---|---|
| `z_{v,i,j,f}` (vehicle flight assignment) | 100 |
| `δ^{arr}`, `δ^{dep}` | 80 |
| `ser_{v,d,f}` | 60 |
| `x_{d,i,j}`, `y_{d,i,j,k}` | 20 |

Rationale: fixing flight schedules collapses most of the timing big-Ms,
which then makes congestion separation cheap.

### 5. Warm start

Reuse the heuristic incumbent from `alns_final` (existing model in
`src/models/`). Pass solution via `model.NumStart=1; model.Start = ...` for
the `z`, `x`, `y` variables. Falls back to no warm-start if heuristic
unavailable.

## Files to create / modify

| File | Action |
|---|---|
| `src/models/milp_bc.py` | **NEW.** Imports build helpers from `milp_tds.py`. |
| `src/models/__init__.py` | Register `milp_bc` in the model dispatch table. |
| `src/config/*.yml` | Add `milp_bc` config block (TimeLimit, α, callback toggles). |
| `docs/algorithms/milp_bc.md` | **NEW.** Brief description of the BC&B design — separators, cut families, branching. |

No changes to `main.py` / `resume.py` / `analyze.py` are required; they
discover models via the registry.

## Reuse map (do not reimplement)

- `src/models/milp_tds.py` (build_variables, build_demand_flow,
  build_flight_management, build_mccormick_w, build_mccormick_q,
  build_budget, build_dominance_preprocessing) — call directly.
- `docs/paperwork/dominance_preprocessing_section.md` Propositions 1–4 —
  the dominance partial order needed for separator (3a) is already
  computed by `milp_td`/`milp_tds` preprocessing; expose it via the
  preprocessor return value, do not recompute in the callback.
- `docs/formulations/milp_tight_big_m.md` — `M^{time}` formula reused as-is.

## Verification

1. **Correctness on small instances.** Run
   `main.py --non-interactive --small milp_bc milp_tds --comment "BC&B vs static"`
   on `bench_s_*`. Compare optimal objectives — they MUST match `milp_tds`
   to floating-point tolerance on every instance that `milp_tds` solves to
   optimality. Any mismatch ⇒ invalid lazy cut, fix before proceeding.

2. **Bound + incumbent on medium.** Run new batch
   `main.py --non-interactive --medium milp_bc milp_tds milp_t` and compare
   in `analyze.py`:
   - root LP bound (should be ≥ milp_tds root bound, since user cuts only
     strengthen)
   - incumbent at TL (target: ≤ milp_tds incumbent on ≥ 5/9 instances)
   - end-of-run gap (target: < milp_tds gap on ≥ 5/9 instances)

3. **Callback hygiene.** Inspect Gurobi log for
   `Lazy constraints: N` and `User cuts: M` lines; both should be > 0.
   Callback wall time should be < 10% of total runtime — if higher, the
   separators are not sparse enough.

4. **Reproducibility.** Run with `PYTHONHASHSEED=0` (CLAUDE.md requirement
   even though this is exact, callbacks may iterate over Python sets).

## Out of scope

- New valid inequality *theory* — we only operationalize already-proven
  Propositions 1–10 from existing docs.
- Decomposition (Benders / column generation) — this plan stays
  monolithic; decomposition is a separate research direction.
- Parallel callbacks — Gurobi handles thread safety; no manual locking.
