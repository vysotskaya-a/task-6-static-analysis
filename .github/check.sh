#!/usr/bin/env bash
set -euo pipefail

title=$1
shift
printf '\n## %s\n\n```text\n$ %s\n' "$title" "$*" >> "$REPORT"
if "$@" 2>&1 | tee -a "$REPORT"; then
    status=0
else
    status=$?
fi
printf '\n```\n\nКод возврата — %d\n' "$status" >> "$REPORT"
exit "$status"
