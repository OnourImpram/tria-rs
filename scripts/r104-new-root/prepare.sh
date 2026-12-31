#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
BASE=af32491d0322505f51a4ea17528c97a077cb59b8
TREE=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
H="$ROOT/scripts/r104-new-root"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$TREE"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$BASE" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r104-new-root/*|scripts/r104-studio-context-events/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"
git worktree add --detach "$W" "$BASE"
case "$lane" in
cpu) patches=("$H/cpu/product-only.patch" "$H/cpu/new-observer.patch"); expected=1a98cdf91417747ae0c872179d0282f7ca05c7c6;;
geometry) patches=("$H/geometry/old-test.patch" "$H/geometry/product-only.patch"); expected=05674ee3f4062d4f632eee3b4aae661a9e7358b3;;
gpu) patches=("$H/gpu/combined-from-B.patch"); expected=71a5c5779e22bb4fea3ad90dc23aa712fb7a7981;;
assets) patches=("$H/assets/native-old-only.patch" "$H/assets/product-only.patch"); expected=12dbe77b80bd76da603330a50dca99bc406f5c62;;
sdk) patches=("$H/sdk/native-old-only.patch" "$H/sdk/product-only.patch" "$H/sdk/native-new-tests.patch"); expected=cb54301047a1b3b10c74b970b2a6b41a29137de1;;
web) patches=("$H/assets/native-old-only.patch" "$H/assets/web-old-only.patch" "$H/sdk/web-old-only.patch" "$H/assets/product-only.patch" "$H/sdk/product-only.patch"); expected=9b8a68ef77636002fe724c0621df70cb3a034d6c;;
studio) patches=("$H/studio/product-only.patch"); expected=7f15a79fa41e59fdce1823d85d1fd04a2085d09b;;
*) exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index --whitespace=error "$p"; git -C "$W" apply --index --whitespace=error "$p"; done
if ((${#patches[@]})); then
 GIT_AUTHOR_DATE=2026-12-31T18:48:00Z GIT_COMMITTER_DATE=2026-12-31T18:48:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R104 isolated NEW $lane product with frozen proof"
 test "$(git -C "$W" rev-parse HEAD^)" = "$BASE"
 test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
else
 test "$(git -C "$W" rev-parse HEAD)" = "$BASE"
fi
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
