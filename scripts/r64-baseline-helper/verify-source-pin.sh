#!/usr/bin/env bash
set -euo pipefail
base=0ee78676809bbe507e9ff48d6924e01a017a0df1
src=76904d2c9dff05afc4605378f7449f673e6ac0c5
[[ $(git rev-parse HEAD) = "$GITHUB_SHA" && $(git rev-parse HEAD^) = "$src" ]]
[[ $(git rev-parse "$src^{tree}") = c6da7ada767c9254e96a85d1884aabbc458a6ebb && $(git rev-parse "$src^") = "$base" && $(git rev-parse "$base^{tree}") = f948f958f91e5d276e5efb52dd2dd5108f98a4da ]]
[[ $(git diff --name-only "$base" "$src" | wc -l) = 21 ]]
[[ $(git status --porcelain --untracked-files=no | wc -l) = 0 ]]
python3 - <<'PY'
import subprocess
G=lambda *a:subprocess.check_output(['git',*a]).decode().splitlines()
base='0ee78676809bbe507e9ff48d6924e01a017a0df1'; src='76904d2c9dff05afc4605378f7449f673e6ac0c5'
a=G('diff','--name-status',base,src);assert len(a)==21 and all(x.startswith('A\t') for x in a)
b=G('diff','--name-status',src,'HEAD');assert len(b)==13 and all(x=='M\t.github/workflows/ci.yml' or x=='A\t.github/workflows/r64-test-only.yml' or x.startswith('A\tscripts/r64-baseline-helper/') for x in b),b
PY
printf 'R64 baseline accepted=%s test_source=%s test_tree=%s helper=%s helper_tree=%s\n' "$base" "$src" "$(git rev-parse "$src^{tree}")" "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})"
