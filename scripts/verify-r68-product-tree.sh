#!/usr/bin/env bash
set -euo pipefail
P=4c54263a9705bcf60e897881162e5fdd80475183
T=f0e9cacd9f126ae9a4d2767af2beaa27f6627abd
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
'A\tscripts/r68-studio-wgsl-host/run-r68-corrected-studio-v3.sh',
'A\tscripts/verify-r68-product-tree.sh',
'M\t.github/workflows/ci.yml'}
assert d==expected,(sorted(d),sorted(expected))
PYGUARD
sha256sum -c <<'PIN'
e1da240028bf56bf2596ac7c49f9652d0c003fc8adaf3f2dd7f93c9bd4848f23  .github/workflows/r68-combined-build.yml
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r68-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r68-fresh-host/old-source.receipt.json
3abe90190b57a271db81f185cc52caf3df1e33385e41c29cbde6d0fb5477c7eb  scripts/r68-fresh-host/strict.py
02e410567c2f89ae3db08d9346116ba13ba7702ce0c711341052ed173fba9c70  scripts/r68-studio-wgsl-host/run-r68-corrected-studio-v3.sh
14d3001379b0d9af199cf7c18051c1d114c3128481d330a394760317fa8ea10e  scripts/r68-sdk-corrected/r68-sdk-corrected-proof.py
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
