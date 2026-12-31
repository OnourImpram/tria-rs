#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
B=e962137a1b61ae4a4b923966d8e082dcef0f54ac
BT=5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0
H="$ROOT/scripts/r105-new-proof"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$B" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r105-new-proof/*|scripts/r105-studio-modifier-keys/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"; git worktree add --detach "$W" "$B"
case "$lane" in
cpu) patches=("$H/cpu/combined.patch"); expected=ef851c88719588f638516dd8c27120cda5c92dcf;;
geometry) patches=("$H/geometry/old.patch" "$H/geometry/product.patch"); expected=1595bb1f37cdb619cb8332d622ad04235c8ca34b;;
assets) patches=("$H/assets/native-old.patch" "$H/assets/product.patch"); expected=2c27af865ab3eec6d8d6f4405ae97b47ce7bbb42;;
sdk) patches=("$H/sdk/product.patch" "$H/sdk/native-supp.patch"); expected=c09f3bb8583a0afd4a2a1e1d1fee17491ec235a8;;
web) patches=("$H/assets/web-old.patch" "$H/sdk/old.patch" "$H/assets/product.patch" "$H/sdk/product.patch"); expected=914edec0b561dffa995175c4aedea61bd4425d34;;
gpu) patches=("$H/gpu/combined.patch"); expected=54417055dbc7bbb1b32fbd110e7a5a7c3fe885aa;;
studio) patches=("$H/studio/product.patch"); expected=4365a220c75166e19f65375b0b0345500288260a;;
*) echo "Unknown or unfrozen lane $lane"; exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index --whitespace=error "$p"; git -C "$W" apply --index --whitespace=error "$p"; done
if ((${#patches[@]})); then
 GIT_AUTHOR_DATE=2026-12-31T21:29:00Z GIT_COMMITTER_DATE=2026-12-31T21:29:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R105 isolated NEW $lane product with frozen proof"
 test "$(git -C "$W" rev-parse HEAD^)" = "$B"
 test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
else test "$(git -C "$W" rev-parse HEAD)" = "$B"; fi
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
