#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
B=827fcf19ead697b1dbd6f53f69fdf1b98658bb22
BT=63e7d0e4fb8154e955d89b589541c2beff28cde1
H="$ROOT/scripts/r106-new-proof"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$B" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r106-new-proof/*|scripts/r106-studio-gizmo-config/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"; git worktree add --detach "$W" "$B"
case "$lane" in
cpu) patches=("$H/cpu/combined.patch"); expected=955adb2750fd2ce0dda49b94845e7d65293d3db7;;
geometry) patches=("$H/geometry/old.patch" "$H/geometry/product.patch"); expected=bc50496cf288cab9a0dd14276feb97ce15672985;;
assets) patches=("$H/assets/native-old.patch" "$H/assets/product.patch"); expected=4d5bba04ca0714d64d36edae3e812ce7d34e3838;;
sdk) patches=("$H/sdk/old.patch" "$H/sdk/product.patch" "$H/sdk/native-supp.patch"); expected=d068f265236a1fd502357b96d8c8117a44fb2ded;;
web) patches=("$H/assets/web-old.patch" "$H/sdk/old.patch" "$H/assets/product.patch" "$H/sdk/product.patch"); expected=11daf2feff6d8cd40be45d8fd07c2504c1349c42;;
gpu) patches=("$H/gpu/combined.patch"); expected=13a612dd62c446293678b2c76299d55d09461cbc;;
studio) patches=("$H/studio/product.patch"); expected=39224e2dc02c04f87efddf939c4ae5a66b45de55;;
*) echo "Unknown or unfrozen lane $lane"; exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index --whitespace=nowarn "$p"; git -C "$W" apply --index --whitespace=nowarn "$p"; done
if ((${#patches[@]})); then
 GIT_AUTHOR_DATE=2027-01-01T01:30:00Z GIT_COMMITTER_DATE=2027-01-01T01:30:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R106 isolated NEW $lane product with frozen proof"
 test "$(git -C "$W" rev-parse HEAD^)" = "$B"
 test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
else test "$(git -C "$W" rev-parse HEAD)" = "$B"; fi
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
