#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
B=0e579d037f6efdcce8376e1d4838f16261943333
BT=10c59554dfed2a94ade304525ba84038a31d1d37
H="$ROOT/scripts/r107-new-proof"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$B" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r107-new-proof/*|scripts/r107-studio-gizmo-camera/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"; git worktree add --detach "$W" "$B"
case "$lane" in
cpu) patches=("$H/cpu/combined.patch"); expected=9b6d310685165adb8c5c46370f36d803ae1214da;;
gpu) patches=("$H/gpu/combined.patch"); expected=1abfb84b593c9e1bfa472cfe307695945287f041;;
geometry) patches=("$H/geometry/combined.patch"); expected=f128def65ca6e055552f1e8d73358bf7f876e5c5;;
assets) patches=("$H/assets/native-old.patch" "$H/assets/product.patch"); expected=3a0d7f43cd82d1ff27dae9e6774cb536ebfaacb7;;
web) patches=("$H/assets/web-old.patch" "$H/web/sdk-old.patch" "$H/assets/product.patch" "$H/web/sdk-product.patch"); expected=175416396e9e729555469f78f3e510298540edb9;;
studio) patches=("$H/studio/product.patch"); expected=b08c3a0da8be2025facaed47e19689a3d3102045;;
*) echo "Unknown or unfrozen lane $lane"; exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index --whitespace=nowarn "$p"; git -C "$W" apply --index --whitespace=nowarn "$p"; done
GIT_AUTHOR_DATE=2027-01-01T04:24:00Z GIT_COMMITTER_DATE=2027-01-01T04:24:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R107 frozen NEW $lane exact candidate"
test "$(git -C "$W" rev-parse HEAD^)" = "$B"
test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
