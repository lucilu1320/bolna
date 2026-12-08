#!/usr/bin/env bash
# Before/after: each scenario runs on master's code, then on this working tree, back to back so API speed drifts
# alike for both. Same agent, voice, model, temperature and caller recordings; only the Bolna code differs.
#   demo/run_all.sh                    every scenario
#   demo/run_all.sh loan interrupted   some of them
#   RUNS=3 demo/run_all.sh             each pair 3 times: timing varies run to run (mostly the LLM), so compare.py
#                                      reports the median; the last run's calls are the ones kept for listening
set -euo pipefail
cd "$(dirname "$0")/.."

BEFORE="$(mktemp -d)"
trap 'rm -rf "$BEFORE"' EXIT
git archive master | tar -x -C "$BEFORE"
case "${RUNS:-1}" in '' | *[!0-9]* | 0) echo "RUNS must be a positive whole number" >&2; exit 1 ;; esac
# Only the scenarios being recorded lose their earlier runs.
for scenario in "${@:-loan driving routine interrupted}"; do
  for scenario_name in $scenario; do
    rm -rf demo/out/runs/*/"$scenario_name"
  done
done

for run in $(seq 1 "${RUNS:-1}"); do
  for scenario in "${@:-loan driving routine interrupted}"; do
    for scenario_name in $scenario; do
      mkdir -p "demo/out/$scenario_name"
      BOLNA_ROOT="$BEFORE" .venv/bin/python demo/run_call.py "$scenario_name" before >"demo/out/$scenario_name/before.log" 2>&1
      .venv/bin/python demo/run_call.py "$scenario_name" after >"demo/out/$scenario_name/after.log" 2>&1
      for label in before after; do
        mkdir -p "demo/out/runs/$run/$scenario_name/$label"
        cp "demo/out/$scenario_name/$label/report.json" "demo/out/runs/$run/$scenario_name/$label/"
      done
      echo "done: $scenario_name (run $run)"
    done
  done
done
