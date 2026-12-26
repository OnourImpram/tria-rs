#!/usr/bin/env bash
set -euo pipefail
P=fc26e3abacc2515e476b041dee568710e8231e1b
T=491dbeae77bb045123793d92f1a2d93a55ffc55a
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
P=sys.argv[1]
d=set(subprocess.check_output(['git','diff','--name-status',P,'HEAD']).decode().splitlines())
expected={'A\t.github/workflows/r68-combined-build.yml',
'A\tscripts/r68-fresh-host/old-installed.receipt.json',
'A\tscripts/r68-fresh-host/old-source.receipt.json',
'A\tscripts/r68-fresh-host/strict.py',
'A\tscripts/r68-sdk-corrected/r68-sdk-corrected-proof.py',
'A\tscripts/r68-studio-wgsl-host/run-r68-corrected-studio.sh',
'A\tscripts/verify-r68-product-tree.sh',
'M\t.github/workflows/ci.yml'}
assert d==expected,(sorted(d),sorted(expected))
PYGUARD
sha256sum -c <<'PIN'
d32f7a9908775a01d635f47735bafc4cb83af93494293e764e898b3d3785b05e  .github/workflows/r68-combined-build.yml
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r68-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r68-fresh-host/old-source.receipt.json
3abe90190b57a271db81f185cc52caf3df1e33385e41c29cbde6d0fb5477c7eb  scripts/r68-fresh-host/strict.py
c443e800133fd7e6846061d37b2f883f56e2b90a5829f750e0468478aceab044  scripts/r68-studio-wgsl-host/run-r68-corrected-studio.sh
14d3001379b0d9af199cf7c18051c1d114c3128481d330a394760317fa8ea10e  scripts/r68-sdk-corrected/r68-sdk-corrected-proof.py
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
