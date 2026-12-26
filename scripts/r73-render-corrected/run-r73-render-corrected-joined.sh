#!/usr/bin/env bash
# Scoped primary + previous raw R72 proof. No workspace duplicate.
set -euo pipefail
test "$#" = 2
E=$(realpath -m "$1");H=$(realpath "$2")
test ! -e "$E";mkdir -p "$E"
finish() { local rc=$?;trap - EXIT;if ! (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS);then rc=1;fi;exit "$rc"; }
trap finish EXIT
: "${GITHUB_SHA:?exact helper}" "${TRIA_R73_EVIDENCE_PARENT_COMMIT:?exact normalized source}" "${TRIA_R73_EVIDENCE_PARENT_TREE:?exact normalized tree}"
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA $TRIA_R73_EVIDENCE_PARENT_COMMIT"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TRIA_R73_EVIDENCE_PARENT_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(rustc +1.101.0 -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"
git log -2 --format='%H %T %P' > "$E/checkout.txt"
(cd "$H" && sha256sum -c all-helper-pins.sha256) > "$E/all-helper-pins.log"
sha256sum -c "$H/retained-source-pins.sha256" > "$E/retained-source-pins.log"
sha256sum -c "$H/corrected-source-pins.sha256" > "$E/corrected-source-pins.log"
rc=0
bash "$H/run-r73-world-line-subview.sh" corrected "$E/line" "$H" "$H/old-line" > "$E/line.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/line.exit"
for profile in debug release; do
 R="$E/sprite/$profile";mkdir -p "$R/raw";flags=();[[ "$profile" == release ]] && flags=(--release)
 code=0
 TRIA_R72_SPRITE_RAW_DIR="$R/raw" cargo +1.101.0 test --locked --offline -p tria-render "${flags[@]}" --test r72_world_sprite_subview r72_world_sprite_perspective_subviews_preserve_projected_extent -- --exact --nocapture --test-threads=1 > "$R/run.log" 2>&1 || code=$?
 printf '%s\n' "$code" > "$R/run.exit"
 code=0
 python3 -B "$H/verify-r73-render-retained-and-joined.py" --mode retained --root "$R" --helper "$H" --profile "$profile" --out "$R/receipt.json" > "$R/guard.log" 2>&1 || code=$?
 printf '%s\n' "$code" > "$R/guard.exit"
done
rc=0
python3 -B "$H/verify-r73-render-retained-and-joined.py" --mode join --root "$E" --helper "$H" --out "$E/joined.json" > "$E/join.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/join.exit"
test "$rc" = 0
