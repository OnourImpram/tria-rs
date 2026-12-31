#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
TREE=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
H="$ROOT/scripts/r103-old-root"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$TREE"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$BASE" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r103-old-root/*|scripts/r103-studio-audio-activation/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"
git worktree add --detach "$W" "$BASE"
case "$lane" in
cpu) patches=("$H/cpu/r103-raw-point-bands-old-proof.patch"); expected=c2c87ef2e497b94041af98f49b89ffab0d67eb86;;
gpu) patches=("$H/gpu/old-test.patch"); expected=5c509891e9388c0635cab4f1cb2cde972d95419a;;
geometry) patches=("$H/geometry/r103-torus-knot-frozen.patch"); expected=f4541f2c62202e21dbc6f7d7c8ef7706cbda7b57;;
assets) patches=("$H/assets/r103-assets-old-only.patch"); expected=2d606838259151366076c265c9abb321324a1838;;
sdk) patches=("$H/sdk/r103-texture-read-region-frozen.patch"); expected=6a06b444c360289546f9cbccfd15c1ec6adbaff7;;
web) patches=("$H/assets/r103-assets-old-only.patch" "$H/sdk/r103-texture-read-region-frozen.patch"); expected=2e1437cc2d7e1eb621c1b1ff10f6af7a64b997cf;;
studio) patches=(); expected="$TREE";;
*) exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index "$p"; git -C "$W" apply --index "$p"; done
if ((${#patches[@]})); then
 GIT_AUTHOR_DATE=2026-12-31T10:49:00Z GIT_COMMITTER_DATE=2026-12-31T10:49:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R103 frozen OLD $lane tests only"
 test "$(git -C "$W" rev-parse HEAD^)" = "$BASE"
 test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
else
 test "$(git -C "$W" rev-parse HEAD)" = "$BASE"
fi
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
