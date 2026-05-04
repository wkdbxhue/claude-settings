# Monitor filter

Launch the Monitor tool with this command template. Use `tail -qF -n 0` so tail's `==> file <==` headers do not trigger events and so the file-wait behavior recovers across run dir rotation.

## Standard template

    cd {{project_root}} && tail -qF -n 0 {{results_dir}}{{experiment_id}}/runs/R*/model.log 2>/dev/null \
      | grep -E --line-buffered "{{monitor.phase_markers}}|{{monitor.error_markers}}"

Notes:
- Drop the driver_log from the tail list if you only need per-run events. Driver log is usually empty (pipe buffering) until the batch finishes.
- If events arrive faster than you want, tighten the filter first; do not silence the monitor.
- The Monitor tool suppresses noisy streams automatically. If you see a suppression message, restart with a stricter pattern.

## Proven patterns

Phase markers for the AVSR heuristic family:

    "^Phase [0-9]|^DAH-VND-v2 complete|^Polish seed|^Polish strengthen|^Rolling-horizon forward|^Rolling-horizon backward|warm-start WINS|portfolio done|av-cov|restricted exact polish.*improved|Experiment Suite Complete"

Error markers (keep broad — silence is not success):

    "Traceback|Killed|OOM|FAILED|^User MIP start violates"

## Anti-patterns

Never include bare run-id patterns like `R000001|R000002` in the filter — they match tail's file-switch headers and flood the stream.

Never rely on the driver log alone. It buffers until flush and can miss phase transitions for hours.

Never call `tmux capture-pane` as a poll loop. Use Monitor.

## Verifying progress mid-experiment

When asked "how long has this been running", never sleep-poll; read these three signals in one Bash call:

- `date` (current time)
- `ls -la {{results_dir}}{{experiment_id}}/runs/R*/model.log` (mtime per run)
- `tail -3 {{results_dir}}{{experiment_id}}/index.csv` (rows committed)

Combine all three into a short ASCII table in the reply. If mtime is stale and process check returns empty, report stopped; if either signal is alive, report running.
