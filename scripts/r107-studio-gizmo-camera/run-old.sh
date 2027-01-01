#!/usr/bin/env bash
# Actual OLD only: no compile, deployment or public live access.
set -euo pipefail
test "$#" = 5
T=$(realpath "$1"); B=$(realpath "$2"); P=$(realpath "$3"); binding=$(realpath "$4"); E=$(realpath -m "$5")
S="$T/scripts/r107-studio-gizmo-camera"
test ! -e "$E"; mkdir -p "$E"
export GIT_NO_LAZY_FETCH=1 GIT_TERMINAL_PROMPT=0
manifest(){ (cd "$E"; find . -type f -not -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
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
test "$b" = 1 && test "$v" = 0
test ! -s "$E/prepare.stderr" && test ! -s "$E/browser.stderr" && test ! -s "$E/verify.stderr"
test "$(find "$E/raw" -type f | wc -l)" = 148
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 157
echo 'R107_STUDIO_GIZMO_CAMERA_OLD_HARD_PASS old_red=4 healthy=4 rgba=70 documents=70 traces=8 raw=148 manifest=157 archive=158 reused_accepted_main=1 actual_authored_divergence=nonzero'
trap - EXIT
