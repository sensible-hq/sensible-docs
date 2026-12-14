#!/usr/bin/env bash
# Post the docs triage digest to Slack, covering every PR opened since the last successful run.
# Windows Task Scheduler runs this Mondays and Thursdays and catches up after a missed run, so the
# window grows to cover the gap. PRs already posted are skipped, so overlap is harmless.
# Needs DOCS_TRIAGE_SLACK_WEBHOOK and TYPESAFE_API_KEY in the environment and a gh login.
set -euo pipefail

state=~/.cache/docs_triage
mkdir -p "$state"
now=$(date +%s)
last=$(cat "$state/last_run" 2>/dev/null || echo $((now - 4 * 86400)))
days=$(python3 -c "print(round(($now - $last) / 86400 + 0.1, 2))")

echo "$(date -Is) looking back $days days"
cd "$(dirname "$0")/../.."
SLACK_WEBHOOK_URL="$DOCS_TRIAGE_SLACK_WEBHOOK" python3 scripts/docs_triage/triage.py --slack --since-days "$days"
echo "$now" > "$state/last_run"
