#!/usr/bin/env bash
# Actual current scoped NEW uses one same-job externally built current Pages.
set -euo pipefail
test "$#" = 5
T=$(realpath "$1"); C=$(realpath "$2"); P=$(realpath "$3"); binding=$(realpath "$4"); E=$(realpath -m "$5")
S="$T/scripts/r107-studio-gizmo-camera/current"
test ! -e "$E"; mkdir -p "$E"
export GIT_NO_LAZY_FETCH=1 GIT_TERMINAL_PROMPT=0
manifest(){ (cd "$E"; find . -type f -not -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
# Preserve the literal actual Pages distribution and its exact binding,
# including .nojekyll. Offline verification later needs these actual bytes,
# not merely recorded hashes or another compiler.
cp -a "$P" "$E/pages"
cp "$binding" "$E/studio-pages.build.json"
set +e
python -B "$S/prepare-new.py" "$T" "$C" "$E/pages" "$E/studio-pages.build.json" > "$E/prepare.json" 2> "$E/prepare.stderr"
a=$?;printf '%s\n' "$a" > "$E/prepare.exit"
set -e
test "$a" = 0
set +e
node "$S/browser.cjs" "$T" "$C" "$E/pages" "$E/prepare.json" "$E/raw" > "$E/browser.json" 2> "$E/browser.stderr"
b=$?;printf '%s\n' "$b" > "$E/browser.exit"
python -B "$S/verify-new.py" "$T" "$C" "$E/pages" "$E/studio-pages.build.json" "$E" > "$E/verify.json" 2> "$E/verify.stderr"
v=$?;printf '%s\n' "$v" > "$E/verify.exit"
set -e
test "$b" = 0 && test "$v" = 0
test ! -s "$E/prepare.stderr" && test ! -s "$E/browser.stderr" && test ! -s "$E/verify.stderr"
test "$(find "$E/raw" -type f | wc -l)" = 148
test "$(find "$E/pages" -type f | wc -l)" = 37 && test -f "$E/pages/.nojekyll"
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 195
echo 'R107_STUDIO_GIZMO_CAMERA_NEW_HARD_PASS fixed=4 old_red=0 healthy=4 rgba=70 documents=70 traces=8 raw=148 pixel_same=41 pixel_corrected_old_baseline=29 document_same=41 document_corrected_old_baseline=29 manifest=195 archive=196 actual_pages=37 reused_pages_build=1 direct_camera_inert=1'
trap - EXIT
