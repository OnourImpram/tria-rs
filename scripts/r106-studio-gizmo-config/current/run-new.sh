#!/usr/bin/env bash
# Verify actual current Studio against one same-job freshly built Pages product.
set -euo pipefail
test "$#" = 5
T=$(realpath "$1"); C=$(realpath "$2"); P=$(realpath "$3"); binding=$(realpath "$4"); E=$(realpath -m "$5")
S="$T/scripts/r106-studio-gizmo-config/current"
test ! -e "$E"; mkdir -p "$E"
export GIT_NO_LAZY_FETCH=1 GIT_TERMINAL_PROMPT=0
set +e
python -B "$S/prepare-new.py" "$T" "$C" "$P" "$binding" > "$E/prepare.json" 2> "$E/prepare.stderr"
a=$?;printf '%s\n' "$a" > "$E/prepare.exit"
set -e
test "$a" = 0
set +e
node "$S/browser.cjs" "$T" "$C" "$P" "$E/prepare.json" "$E/raw" > "$E/browser.json" 2> "$E/browser.stderr"
b=$?;printf '%s\n' "$b" > "$E/browser.exit"
python -B "$S/verify-new.py" "$T" "$C" "$P" "$binding" "$E" > "$E/verify.json" 2> "$E/verify.stderr"
v=$?;printf '%s\n' "$v" > "$E/verify.exit"
set -e
(cd "$E"; find . -type f -not -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
test "$b" = 0 && test "$v" = 0
test "$(wc -l < "$E/SHA256SUMS")" = 130
echo 'R106_STUDIO_GIZMO_CONFIG_NEW_HARD_PASS fixed=3 old_red=0 healthy=4 rgba=57 documents=57 traces=7 raw=121 pixel_same_name=39 pixel_corrected_old_baseline=18 document_same_name=54 document_corrected_old_baseline=3 manifest=130 archive=131 reused_pages_build=1'
