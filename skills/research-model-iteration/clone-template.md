# Clone template

Copy-paste commands for Phase 3 (clone + config) of `research-model-iteration`. Placeholders in `{{…}}` are substituted from `project.yml` plus the parent id `prev_id` and new id `new_id` you pick in Phase 2.

Every block is idempotent per-invocation; re-run after fixing a step without cleanup as long as the previous step did not commit.

## 1. Module clone

    cp {{models_dir}}{{prev_id}}.py {{models_dir}}{{new_id}}.py
    sed -i 's/{{prev_id}}/{{new_id}}/g' {{models_dir}}{{new_id}}.py

Verify zero residual references to the parent:

    grep -n "{{prev_id}}" {{models_dir}}{{new_id}}.py   # expect no output

## 2. Config clone

    cp {{configs_dir}}{{prev_id}}.yml {{configs_dir}}{{new_id}}.yml

Edit the new file:
- replace the top `instances:` line with this iteration's smoke set only
- append the new config keys this patch introduces (under the existing `combinations:` block, grouped by a short comment)

## 3. Registry rows

Inspect schema first:

    head -1 {{model_registry}}
    head -1 {{config_registry}}

Then append one row to each. The `config_registry` convention in this project uses `{{new_id}}.yml` as `base_config`, not the parent model id; follow `head -1` output verbatim.

    printf '{{new_id}},{{prev_id}},<one-line description>\n' >> {{model_registry}}
    printf '{{new_id}},{{new_id}}.yml,<short changed_params summary>\n' >> {{config_registry}}

## 4. Syntax + import smoke

    python3 -c "import ast; ast.parse(open('{{models_dir}}{{new_id}}.py').read())"
    python3 -c "import yaml; yaml.safe_load(open('{{configs_dir}}{{new_id}}.yml'))" && echo OK
    PYTHONPATH=. python3 -c "from src.models.{{new_id}} import get_model; print('import OK')"

All three must succeed before committing. `get_model()` may raise `TypeError` for missing args — that still counts as a successful import.

## 5. Commit

Stage only the paths you touched. Never `git add .` while a process is writing under `{{results_dir}}`.

    git add {{models_dir}}{{new_id}}.py {{configs_dir}}{{new_id}}.yml {{model_registry}} {{config_registry}}

Commit message pattern:

    {{new_id}}: <one-line summary of the patch>

    <optional paragraph with reasoning>

    Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>

Use a HEREDOC for multi-paragraph messages so formatting survives.
