#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
B=e962137a1b61ae4a4b923966d8e082dcef0f54ac
BT=5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0
H="$ROOT/scripts/r105-old-proof"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$B" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r105-old-proof/*|scripts/r105-studio-modifier-keys/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"; git worktree add --detach "$W" "$B"
case "$lane" in
cpu) patches=("$H/cpu/old.patch"); expected=2658d0f2ec558d013fee9034464698c75c622b06;;
gpu) patches=("$H/gpu/old.patch"); expected=d2186cd6e09e2bb5dae69a1301286279088a24fc;;
geometry) patches=("$H/geometry/old.patch"); expected=d9555f24da29cefa544f2b869571f62200c984c7;;
assets) patches=("$H/assets/native-old.patch"); expected=c5dd3ad915a3a6f99c815de2328780ccde821aa4;;
web) patches=("$H/assets/web-old.patch" "$H/sdk/old.patch"); expected=493becf481c007d66a84b36ddc8906f212db2b53;;
studio) patches=(); expected="$BT";;
*) echo "Unknown or unfrozen lane $lane"; exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index --whitespace=error "$p"; git -C "$W" apply --index --whitespace=error "$p"; done
if ((${#patches[@]})); then
 GIT_AUTHOR_DATE=2026-12-31T21:29:00Z GIT_COMMITTER_DATE=2026-12-31T21:29:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R105 frozen OLD $lane tests only"
 test "$(git -C "$W" rev-parse HEAD^)" = "$B"
 test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
else test "$(git -C "$W" rev-parse HEAD)" = "$B"; fi
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
