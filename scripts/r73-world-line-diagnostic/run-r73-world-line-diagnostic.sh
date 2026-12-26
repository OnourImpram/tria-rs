#!/usr/bin/env bash
# Temporary targeted diagnostic. Original selected runtime still fails, not admission.
set -euo pipefail
test "$#" = 2
E=$(realpath -m "$1");H=$(realpath "$2")
test ! -e "$E";mkdir -p "$E"
finish() { local rc=$?;trap - EXIT;if ! (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS);then rc=1;fi;exit "$rc"; }
trap finish EXIT
: "${GITHUB_SHA:?exact diagnostic helper}" "${TRIA_R73_DIAGNOSTIC_SOURCE_COMMIT:?exact diagnostic source}" "${TRIA_R73_DIAGNOSTIC_SOURCE_TREE:?exact diagnostic source tree}"
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA $TRIA_R73_DIAGNOSTIC_SOURCE_COMMIT"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TRIA_R73_DIAGNOSTIC_SOURCE_TREE"
test "$(git rev-list --parents -n1 HEAD^)" = "$TRIA_R73_DIAGNOSTIC_SOURCE_COMMIT 3c2da034bcfe6bc2ac4752ecb0ccb05f0ad1e360"
test "$(git rev-parse 'HEAD~2^{tree}')" = "99541e6edfc2f82621150884c1874a64f652520c"
test "$(git rev-parse HEAD~3)" = "35883656d2d52ea254f0543942811adbe2f772d0"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(rustc +1.101.0 -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"
git log -4 --format='%H %T %P' > "$E/checkout.txt"
{ rustc +1.101.0 -Vv;cargo +1.101.0 -V;uname -a; } > "$E/toolchain.log"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
sha256sum -c "$H/source-pins-old.sha256" > "$E/source-pins-old.log"
(cd "$H" && sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
for profile in debug release; do
 R="$E/$profile";mkdir -p "$R/raw";flags=();[[ "$profile" == release ]] && flags=(--release)
 rc=0
 TRIA_R73_LINE_RAW_DIR="$R/raw" cargo +1.101.0 test --locked --offline -p tria-render "${flags[@]}" --test r73_world_line_subview r73_world_line_perspective_subviews_preserve_projected_width -- --exact --nocapture --test-threads=1 > "$R/run.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" > "$R/run.exit"
done
rc=0;python3 -B "$H/verify-r73-vnw-diagnostic.py" --root "$E" --out "$E/diagnostic.json" > "$E/diagnostic.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/diagnostic.exit"
test "$rc" = 0
