#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
B=0e579d037f6efdcce8376e1d4838f16261943333
BT=10c59554dfed2a94ade304525ba84038a31d1d37
H="$ROOT/scripts/r107-old-proof"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$B" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r107-old-proof/*|scripts/r107-studio-gizmo-camera/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"; git worktree add --detach "$W" "$B"
case "$lane" in
cpu) patches=("$H/cpu/old.patch"); expected=dce48570de7a1907ece77fbf5490a3bf7acc0152;;
gpu) patches=("$H/gpu/old.patch"); expected=0c7a11bb33c3b8aabf0d6e134706d066107c9e2f;;
geometry) patches=("$H/geometry/old.patch"); expected=a66da4272d9c2c86022732b935cce4011f7693c8;;
assets) patches=("$H/assets/native-old.patch"); expected=8f4dad647dba73bcb257348d6363b797dc670d0a;;
web) patches=("$H/assets/web-old.patch" "$H/sdk/old.patch"); expected=b34bd19732bc18f7cf0eeb0f98eb6c8b6f99b0e7;;
sdk-native) patches=("$H/sdk/old.patch"); expected=da2a66eac5d9888318a54d7c52f2b2b1a99a459c;;
studio) patches=(); expected="$BT";;
*) echo "Unknown or unfrozen lane $lane"; exit 2;;
esac
# Exact frozen test-only patch bytes, no whitespace normalization.
for p in "${patches[@]}"; do git -C "$W" apply --check --index --whitespace=nowarn "$p"; git -C "$W" apply --index --whitespace=nowarn "$p"; done
if ((${#patches[@]})); then
 GIT_AUTHOR_DATE=2027-01-01T04:02:00Z GIT_COMMITTER_DATE=2027-01-01T04:02:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R107 frozen OLD $lane tests only"
 test "$(git -C "$W" rev-parse HEAD^)" = "$B"
 test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
else test "$(git -C "$W" rev-parse HEAD)" = "$B"; fi
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
