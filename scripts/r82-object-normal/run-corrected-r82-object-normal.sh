#!/usr/bin/env bash
set -eu
out="$1"
helper="$2"
rc=0
bash "$helper/run-r82-object-normal.sh" corrected "$out" "$helper" || rc=$?
if [[ ! -d "$out" ]]; then
  if [[ "$rc" == 0 ]]; then exit 1; fi
  exit "$rc"
fi
printf '%s\n' "$rc" > "$out/corrected-runner.exit"
join_rc=1
if [[ "$rc" == 0 ]]; then
  join_rc=0
  python3 "$helper/compare-old-r82-object-normal.py" --old "$helper/old-raw-pins.json" --current "$out/verified.json" > "$out/old-join.json" 2>"$out/old-join.stderr" || join_rc=$?
  cat "$out/old-join.stderr" >&2
  cat "$out/old-join.json"
fi
printf '%s\n' "$join_rc" > "$out/old-join.exit"
(
  cd "$out"
  find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
)
if [[ "$rc" != 0 ]]; then exit "$rc"; fi
exit "$join_rc"
