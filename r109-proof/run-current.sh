#!/usr/bin/env bash
set -euo pipefail
# repo, same-run fresh Pages, binding, already admitted extracted V3 OLD, absent evidence, exact prepare helper
L=$(realpath "$1"); Q=$(realpath "$2"); B=$(realpath "$3"); OLD=$(realpath "$4"); O=$(realpath -m "$5"); PREP=$(realpath "$6")
test ! -e "$O"; mkdir -p "$O"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$O/gate.exit"
  if ! (cd "$O" || exit 1; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null); then
    rc=1; printf '%s\n' "$rc" > "$O/gate.exit"
  fi
  exit "$rc"
}
trap finish EXIT
# Use a separate prepare result directory so the exact fresh empty predicate
# is not defeated by opening the outer log redirections.
mkdir "$O/source"
python3 -B "$PREP" "$L" "$Q" "$B" "$OLD" "$O/source" > "$O/prepare.stdout" 2> "$O/prepare.stderr"
test ! -s "$O/prepare.stderr"
HTML=$(cat "$O/prepare.stdout")
test "${#HTML}" = 64
cd "$L"
node --check scripts/r109-studio-authored-metallic/browser.cjs
rc=0
node scripts/r109-studio-authored-metallic/browser.cjs "$L" "$Q" "$O/desired" "$HTML" desired > "$O/desired.stdout" 2> "$O/desired.stderr" || rc=$?
printf '%s\n' "$rc" > "$O/desired.exit"
test "$rc" = 0
test ! -s "$O/desired.stderr"
verified=0
python3 -B scripts/r109-studio-authored-metallic/verify.py --raw "$O/desired" --pages "$Q" --fixture-dir "$L/scripts/r109-studio-authored-metallic" --native "$O/source/historical-native-v1/native" --expect desired --runner-exit "$rc" > "$O/receipt.json" 2> "$O/verify.stderr" || verified=$?
printf '%s\n' "$verified" > "$O/verify.exit"
test "$verified" = 0
test ! -s "$O/verify.stderr"
