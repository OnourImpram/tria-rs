#!/usr/bin/env bash
set -euo pipefail
P=3259ddbd97185b38937e6a4092c664ae9dc3d1c7
T=9b8468472b7879eb351ee8fc948ea79e98000b54
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD~2)" = 5e06d1cb5979f8d8a77f642a133db3b4bd663ca4
test "$(git rev-parse 'HEAD~2^{tree}')" = cb95479883a3ec3360e9d04d59d655f642b135e6
test "$(git rev-parse HEAD~3)" = ae342d6f644eae3ef43e2767bb369f26e3e54556
test "$(git rev-parse 'HEAD~3^{tree}')" = 4edae9efadc62cfbaf841abb26247d7116b969e6
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
p=sys.argv[1]
a=subprocess.check_output(['git','diff','--name-status',p,'HEAD']).decode().splitlines()
expected=['M\t.github/workflows/ci.yml', 'A\tscripts/r71-fresh-host/old-installed.receipt.json', 'A\tscripts/r71-fresh-host/old-source.receipt.json', 'A\tscripts/r71-fresh-host/strict.py', 'A\tscripts/r71-sdk-drawlayers-corrected/r71-drawlayers-corrected-proof.py', 'A\tscripts/verify-r71-product-tree.sh']
assert a==expected,(a,expected)
PYGUARD
sha256sum -c <<'PIN'
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r71-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r71-fresh-host/old-source.receipt.json
969795684c46e3e4c3712f10462b515e2b210fc054856c05cd6f61ea8f1355ff  scripts/r71-fresh-host/strict.py
c95f402093999d0e85d06c7b0c1c13f598a8cdcc32c26403a2f87f4c66d052dc  scripts/r71-sdk-drawlayers-corrected/r71-drawlayers-corrected-proof.py
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
