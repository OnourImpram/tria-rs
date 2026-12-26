#!/usr/bin/env bash
set -euo pipefail
P=f184a1015109a2084a1bac33cc34e37d2efdce84
T=9cb4c6dbaabda2939f5c74d997570e00cfc91e73
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD~2)" = 83f50fac3d87320e7d33f4b38a6668b9a54afab0
test "$(git rev-parse 'HEAD~2^{tree}')" = e040e9f7cfc4d60a2d04212b218f2bb2054ac347
test "$(git rev-parse HEAD~3)" = 042bf7c56f2f27e3ab9621a4dc979e3dc6dccc7f
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
P=sys.argv[1]
d=set(subprocess.check_output(['git','diff','--name-status',P,'HEAD']).decode().splitlines())
expected=set(['M\t.github/workflows/ci.yml', 'A\t.github/workflows/r70-combined-build.yml', 'A\tscripts/r70-fresh-host/old-installed.receipt.json', 'A\tscripts/r70-fresh-host/old-source.receipt.json', 'A\tscripts/r70-fresh-host/strict.py', 'A\tscripts/r70-sdk-rawray-corrected/r70-rawray-corrected-proof.py', 'A\tscripts/r70-studio-material-scope-host/run-r70-corrected-studio.sh', 'A\tscripts/verify-r70-product-tree.sh'])
assert d==expected,(sorted(d),sorted(expected))
PYGUARD
sha256sum -c <<'PIN'
b7e601fbfdc26b8d22be41287ec496ef762dfcc532463b351554a2c0c8ca8e68  .github/workflows/ci.yml
a887210880c82d751da89e086f6dcb568c15bdfd14f0e20991a1386ebb4c9c47  .github/workflows/r70-combined-build.yml
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r70-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r70-fresh-host/old-source.receipt.json
af01f855bf18d84e96c00d5beee56058e55c1cfda2c2605ba83defb15f060dfb  scripts/r70-fresh-host/strict.py
0679766a071cea7f74573e6ec0648c19c19e9b5c1d51ff8bf91e0db44373eb0e  scripts/r70-sdk-rawray-corrected/r70-rawray-corrected-proof.py
f948a36ff76de46603ec32088e968c88fc0b30cc49b2ba9dc6f09180694bdca8  scripts/r70-studio-material-scope-host/run-r70-corrected-studio.sh
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
