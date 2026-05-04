# Report template

Caveman Korean, ASCII alignment, no table borders. Match `/root/.claude/CLAUDE.md` communication rules.

## 1. Comparison table

    inst        MILP     {{parent_id}}   {{new_id}}   RPD%     d(new-parent)
    small-01    2.3160   2.2011          2.3319       +0.69    +0.1308
    small-04    2.0380   1.9541          1.9541       -4.12    +0.0000

Columns:
- `MILP`: from `report.baselines[*]` with `name=MILP`, read from its `path_glob/index.csv`
- `{{parent_id}}`: parent model's sweep result (previous registered frontier)
- `{{new_id}}`: this iteration
- `RPD%` = `100 * (new - MILP) / |MILP|`
- `d(new-parent)` = `new - parent`

## 2. Rho dump

    {{new_id}} small-01 rho: ['rho[AV1,3,L1,L6]', 'rho[AV3,2,L9,L0]', ...]
    {{new_id}} small-04 rho: [...]

Grep per-run solution.json `variables` keys starting with `rho[`.

## 3. Phase highlights

Two lines per instance, pulled from `results/{{experiment_id}}/runs/R###/model.log`. Candidate greps:

- `^Phase 3 warm-start WINS`
- `^Polish seed:`
- `^User MIP start violates`
- `^Restricted exact polish.*improved`
- `^Rolling-horizon forward window`

Example output:

    small-01   Phase 3 warm-start WINS (per-scen s3, z0=1.629)
               Restricted exact polish round 2 improved obj to 2.332
    small-04   User MIP start violates constraint R72103 by 1.000000000
               Rolling-horizon backward window 1 improved obj to 1.954103

## 4. One-line verdict

Compare `max(|RPD|)` vs `report.rpd_target`:

    verdict   small-01 pass, small-04 FAIL. acceptance: 1/2.

## 5. Next step proposal

Map verdict to an iteration decision, one sentence:

    pass           -> "full sweep 제안? (instances=..., expect ~{{N}}min)"
    partial        -> "small-04 원인 분석 후 M##### 추가 패치 제안"
    regression     -> "롤백 + Phase 0 재진단"
    infeasible     -> "Phase 0부터 재시작, 스코프 확대"

Ask the user before launching anything. Never auto-launch a full sweep.
