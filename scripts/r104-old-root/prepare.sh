#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
BASE=af32491d0322505f51a4ea17528c97a077cb59b8
TREE=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
H="$ROOT/scripts/r104-old-root"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$TREE"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$BASE" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r104-old-root/*|scripts/r104-studio-context-events/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"
git worktree add --detach "$W" "$BASE"
case "$lane" in
cpu) patches=("$H/cpu/old-test.patch"); expected=93304e6b6fb7351f1e3e8f7e8fdee79fd8de0387;;
gpu) patches=("$H/gpu/old-test.patch"); expected=2749e994552c29d70e5e8bddb2b2f68abaa4e4a3;;
geometry) patches=("$H/geometry/old-test.patch"); expected=610c5c65916043ccd14aa00fef9568c799ed1e42;;
assets) patches=("$H/assets/native-old-only.patch"); expected=5a9f675479f8f5c7e4508ae8962d7c9ed19b35fe;;
sdk) patches=("$H/sdk/native-old-only.patch"); expected=111be54cc255cc0227c6a75710523e52da6ac5d7;;
web) patches=("$H/assets/native-old-only.patch" "$H/assets/web-old-only.patch" "$H/sdk/web-old-only.patch"); expected=a601f564d25c5038bc52ba4cea8c84659e23cc8e;;
studio) patches=(); expected="$TREE";;
*) exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index --whitespace=error "$p"; git -C "$W" apply --index --whitespace=error "$p"; done
if ((${#patches[@]})); then
 GIT_AUTHOR_DATE=2026-12-31T18:25:00Z GIT_COMMITTER_DATE=2026-12-31T18:25:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R104 frozen OLD $lane tests only"
 test "$(git -C "$W" rev-parse HEAD^)" = "$BASE"
 test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
else
 test "$(git -C "$W" rev-parse HEAD)" = "$BASE"
fi
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
