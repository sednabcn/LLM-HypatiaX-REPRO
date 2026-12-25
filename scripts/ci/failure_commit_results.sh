#!/usr/bin/env bash
# Commit merged failure-dataset results to the running branch with push retries.
# usage: failure_commit_results.sh <experiment_id> <results_dir> <branch>
set -euo pipefail
EXP="$1"; RESULTS_DIR="$2"; BRANCH="$3"
DIR="${RESULTS_DIR}/$(python3 .github/scripts/result_subdir_map.py "$EXP")"
git config user.name "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"
if [[ "${EXP}" == "exp1_v4_failure" ]]; then
  git add -f "${DIR}/${V4C_SET:?}"
else
  git add -f "${DIR}"/*_results_seed*[0-9].json "${DIR}"/*_merge_report.json
fi
git commit -m "ci: ${EXP} merged results (per-seed files + merge report) [skip ci]"
for i in 1 2 3 4 5; do
  git rebase --abort 2>/dev/null || true
  if git pull --rebase -X ours origin "${BRANCH}" && git push origin HEAD:"${BRANCH}"; then exit 0; fi
  sleep $((i * 5))
done
echo "::error::Could not push merged ${EXP} results"; exit 1
