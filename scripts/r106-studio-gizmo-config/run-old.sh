#!/usr/bin/env bash
# Only actual old browser on the already accepted R105 Pages distribution.
set -euo pipefail
test "$#" = 5
T=$(realpath "$1"); B=$(realpath "$2"); P=$(realpath "$3"); binding=$(realpath "$4"); E=$(realpath -m "$5")
S="$T/scripts/r106-studio-gizmo-config"
test ! -e "$E"; mkdir -p "$E"
export GIT_NO_LAZY_FETCH=1 GIT_TERMINAL_PROMPT=0
set +e
python -B "$S/prepare-old.py" "$T" "$B" "$P" "$binding" > "$E/prepare.json" 2> "$E/prepare.stderr"
a=$?; printf '%s\n' "$a" > "$E/prepare.exit"
set -e
test "$a" = 0
set +e
node "$S/browser.cjs" "$T" "$B" "$P" "$E/prepare.json" "$E/raw" > "$E/browser.json" 2> "$E/browser.stderr"
b=$?; printf '%s\n' "$b" > "$E/browser.exit"
python -B "$S/verify-browser.py" "$T" "$B" "$P" "$binding" "$E" > "$E/verify.json" 2> "$E/verify.stderr"
v=$?; printf '%s\n' "$v" > "$E/verify.exit"
set -e
(cd "$E"; find . -type f -not -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
test "$b" = 1 && test "$v" = 0
test "$(wc -l < "$E/SHA256SUMS")" = 130
echo 'R106_STUDIO_GIZMO_CONFIG_OLD_HARD_PASS old_red=3 healthy=4 rgba=57 documents=57 traces=7 raw=121 manifest=130 archive=131 reused_accepted_main=1'
