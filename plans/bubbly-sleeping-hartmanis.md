# Plan: Research-model iteration skill (Hybrid scope)

## Context

Across this session we ran the same research cycle multiple times:

    diagnose outlier → hypothesize root cause → clone M##### base → patch + registry rows
    → ast/yaml lint → commit specific paths → tmux launch → Monitor filter → collect +
    ASCII-Korean report → decide next iteration

Recurring friction that a codified skill would prevent: reviewer-invented case classifications (case A/B/C/D that didn't match the actual bug), missing-F3 propagation when M31 cloned from M29 instead of M30, Monitor filter matching `==>` tail headers, guessing experiment IDs before reading `experiment_registry.csv`. These mirror `/root/.claude/CLAUDE.md` Mistakes entries that the skill should enforce at the start of each iteration.

User preference is hybrid scope: the skill body is a general research-iteration skeleton, and project-specific details (model prefix, registry paths, docs references, tmux naming) live in a per-project config file that the skill loads at activation. This keeps the skill reusable if the user starts a sibling research repo while still producing avsr-specific behavior when invoked from `/home/202508-avsr/workspace`.

## Decisions

    decision                                 choice                                               rationale
    scope                                    hybrid (general skeleton + per-project config)       user-confirmed. Avoids rewrite when a second research project arrives
    skill name                               research-model-iteration                             matches generalized scope; avoids avsr-specific naming
    skill dir                                /root/.claude/skills/research-model-iteration/       user-global; no plugin scaffolding needed
    project config location                  <project-root>/.claude/project.yml                   colocated with the project it configures; already a file path convention in this repo
    fallback when no project config          skill prompts user to create one from template, refuses to proceed with generic guesses  prevents silent misconfiguration
    granularity                              single skill, 8 phases inside                        avoids orchestration overhead
    subagent creation                        none new                                             Explore covers broad log sweeps; direct implementation per user instruction
    language                                 CAVEMAN Korean for user-facing output; English for code references  matches CLAUDE.md default

## Files to create

    path                                                                                 role
    /root/.claude/skills/research-model-iteration/SKILL.md                               main skill body (general 8-phase cycle, reads project.yml)
    /root/.claude/skills/research-model-iteration/project-config-template.yml            template users copy into <project>/.claude/project.yml
    /root/.claude/skills/research-model-iteration/clone-template.md                      cp+sed macro parameterized by {{model_prefix}} / {{registry_paths}}
    /root/.claude/skills/research-model-iteration/monitor-filter.md                      proven tail -qF + grep -E patterns
    /root/.claude/skills/research-model-iteration/report-template.md                     ASCII caveman Korean comparison table skeleton
    /home/202508-avsr/workspace/.claude/project.yml                                      avsr-specific config so skill runs immediately in this repo

Each template references config keys using {{curly_braces}}; the skill does the substitution per-invocation. No changes to CLAUDE.md, todo.md, AGENTS.md, `/root/.claude/workspace_registry_management.md`.

## project.yml schema

    model:
      prefix:            M                          # e.g. M, HR, EXP
      width:             5                          # digits after prefix (M00031 → width=5)
      current_frontier:  M00029                     # or a rule like "max existing M#####"
      frontier_rule:     max_registered             # or "explicit" if current_frontier is pinned
    registries:
      model_registry:    src/models/model_registry.csv
      config_registry:   src/config/config_registry.csv
      experiment_registry: results/experiment_registry.csv
    paths:
      models_dir:        src/models/
      configs_dir:       src/config/
      results_dir:       results/
      docs_core:         [todo.md, AGENTS.md, docs/milp_strengthening.md]
    commands:
      launch: |
        GRB_LICENSE_FILE=/home/gurobi.lic PYTHONHASHSEED=0 python3 main.py {{model_id}} --non-interactive --comment "{{comment}}"
      tmux_session_name: "{{model_id}}"
      driver_log: "results/_{{model_id}}_driver.log"
    monitor:
      phase_markers:     "^Phase [0-9]|^DAH-VND-v2 complete|^Polish seed|^Polish strengthen|^Rolling-horizon|^User MIP start|Experiment Suite Complete"
      error_markers:     "Traceback|Killed|OOM|FAILED"
    report:
      baselines:
        - name: MILP
          path_glob: results/E00001/
          model_name_col: milp_stochastic_reloc
        - name: M29
          path_glob: results/E50067/
      rpd_target: 2.0
    guardrails:
      live_experiment_check: true
      three_signal_stop_check: true
      registry_lookup_before_asking: true

The avsr project.yml will fill these verbatim with the values this session has already been using.

## SKILL.md structure

Frontmatter:

    ---
    name: research-model-iteration
    description: Use when iterating on registry-tracked research models (MILP, heuristic, or hybrid) — covers diagnose → clone → patch → smoke → report → decide loop, driven by a per-project .claude/project.yml. Triggers when the user asks to "improve", "patch", "iterate on", or "add M#####" (or equivalent prefix) in a repo that has a project.yml.
    ---

Body sections:

    0. Activation gate                  walk from cwd up to first .claude/project.yml; if absent,
                                        refuse and offer to copy the template
    1. Phase 0 — Diagnose               required reads: project.yml.paths.docs_core, latest rows
                                        of project.yml.registries.* , target run's existing logs.
                                        Spawn Explore when >3 logs or broad code grep needed.
    2. Phase 1 — Hypothesize + verify   never trust classifications without direct code read;
                                        log file:line evidence for each claim. Example failure
                                        to avoid: inventing "case A/B/C/D" without confirming
                                        constraint index.
    3. Phase 2 — Patch lineage          new model descends from the most recent frontier per
                                        project.yml.model.frontier_rule. If the prior iteration
                                        added a patch you rely on, clone from THAT one.
    4. Phase 3 — Clone + config         cp + sed {{prev_id}} → {{new_id}} for module, cp + edit
                                        for config. Append rows to BOTH registries; schema read
                                        with head -1 (config_registry may use self-config name,
                                        not parent id).
    5. Phase 4 — Quality gate           ast.parse + yaml.safe_load + import smoke.
    6. Phase 5 — Commit                 git add <specific paths>; never git add . while any
                                        experiment writes results_dir. Commit trailer includes
                                        Co-Authored-By.
    7. Phase 6 — Launch + Monitor       tmux new-session -d -s {{tmux_session_name}} with
                                        driver_log tee. Verify allocated experiment id via
                                        tail -3 experiment_registry. Monitor tool with filter
                                        from monitor-filter.md, parameterized by
                                        project.yml.monitor.
    8. Phase 7 — Collect + report       csv + json helpers populate baseline comparison table
                                        (MILP / frontier / new). Include rho dump + 1-2
                                        phase-log highlights.
    9. Phase 8 — Iterate decision       pass → propose full sweep; partial → next axis;
                                        regression → roll back; infeasible → Phase 0.

Guardrails block (enforced by project.yml.guardrails flags):

    - Before declaring experiment stopped: 3 signals required (process check, file mtime,
      index/run-dir growth over repeated samples).
    - Never infer E##### ids from local numbering. Only report ids observed in registries.
    - If any process is writing under results_dir, treat git add . as contamination risk.
      Stage specific paths only and warn the user.
    - Use Edit/Write tools for code changes. Never route patches through shell here-docs.
    - Before asking the user about scope/models/experiments, first read the registries. If
      unambiguous, skip the question.

Subagent policy block:

    - No new custom subagent types.
    - Use Explore when scope is broad — multi-log classification or wide code grep.
    - Direct implementation for all code edits. Do not dispatch general-purpose subagents
      for patch work unless the user asks for delegation.

## Critical references

    <project-root>/.claude/project.yml                                                    per-project config loaded by skill
    /home/202508-avsr/workspace/todo.md                                                   project mission + current frontier (avsr)
    /home/202508-avsr/workspace/AGENTS.md                                                 registry rules + naming (avsr)
    /home/202508-avsr/workspace/docs/milp_strengthening.md                                valid-inequality / presolve proofs (avsr)
    /root/.claude/CLAUDE.md                                                               global CAVEMAN + Mistakes rules
    /root/.claude/workspace_registry_management.md                                        workspace registry admin
    /root/.claude/plugins/cache/claude-plugins-official/superpowers/5.0.7/skills/writing-skills/SKILL.md  skill authoring conventions

## Verification

    1. Skill discovery                     /help (or session start) lists research-model-iteration
    2. Activation gate                     Skill invoke from cwd without .claude/project.yml → refusal + template offer
    3. avsr activation                     Skill invoke from /home/202508-avsr/workspace loads project.yml and shows first-phase checklist
    4. Template sanity                     copy project-config-template.yml → fill values → yaml.safe_load succeeds
    5. Filter sanity                       tail -qF -n 0 <model.log> | grep -E <monitor.phase_markers> on a completed run emits expected markers, omits ==> file <== headers
    6. Clone template dry-run              macro substitution yields valid cp + sed + registry commands for a scratch model id
    7. Guardrail cross-check               every CLAUDE.md Mistakes bullet maps to a skill guardrail bullet or a project.yml.guardrails flag
    8. Fallback project                    create a minimal sibling .claude/project.yml with different prefix (e.g., HR###) → skill runs with HR prefix correctly

## Open items for follow-up

- If and when a second research repo appears, revisit whether project.yml.commands.launch needs templating for non-Gurobi solvers or non-main.py entrypoints.
- Consider adding `version:` to the skill frontmatter once the schema stabilizes.
- Plugin-style deployment (/root/.claude/plugins/.../skills/) becomes relevant only if the skill is shared across users.
