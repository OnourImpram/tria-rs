#!/usr/bin/env bash
set -euo pipefail
P=41dfe0842c1d3c91715a3e259ae5cb032506e0b1
T=c42efac77537849a1b7aa4ad964341bad074a5f3
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
P=sys.argv[1]
d=set(subprocess.check_output(['git','diff','--name-status',P,'HEAD']).decode().splitlines())
expected=set(['A\t.github/workflows/r69-combined-build.yml', 'A\tscripts/r69-fresh-host/old-installed.receipt.json', 'A\tscripts/r69-fresh-host/old-source.receipt.json', 'A\tscripts/r69-fresh-host/strict.py', 'A\tscripts/r69-sdk-camera-corrected/r69-camera-corrected-proof.py', 'A\tscripts/r69-sdk-stl-corrected/fixture-pins.sha256', 'A\tscripts/r69-sdk-stl-corrected/old-native-joined.json', 'A\tscripts/r69-sdk-stl-corrected/old-node-joined.json', 'A\tscripts/r69-sdk-stl-corrected/verify-r69-stl-corrected.py', 'A\tscripts/r69-studio-zero-node-host/run-r69-corrected-studio.sh', 'A\tscripts/verify-r69-product-tree.sh', 'M\t.github/workflows/ci.yml'])
assert d==expected,(sorted(d),sorted(expected))
PYGUARD
sha256sum -c <<'PIN'
c557d250764da84e4c412bf500b97e50f8bc0fa7fa4a9adfde7830e5106c3b79  .github/workflows/r69-combined-build.yml
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r69-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r69-fresh-host/old-source.receipt.json
4164a8fece8a05646fab69da821bcfbba60581c75c663f3faba55760aebc893f  scripts/r69-fresh-host/strict.py
7c7fa416911e209ea5994903d122cbc977bcc713c889dace53ffda6ee9418d86  scripts/r69-sdk-camera-corrected/r69-camera-corrected-proof.py
ece0707ebb403207b1f5b4ca932b359cd4ba1fa776bcd80313e5dbdf65fec496  scripts/r69-sdk-stl-corrected/fixture-pins.sha256
760b2c99c2bba1d35396d1bde178587683c88f4de5de0474efb85ce37d46adff  scripts/r69-sdk-stl-corrected/old-native-joined.json
0c51ffa077b3fe2e593c75792f74128000efb9f2c4d6638549c30147ff2bc46b  scripts/r69-sdk-stl-corrected/old-node-joined.json
4a8e8ba3a92ad9bdef02fd167421ca51a448d848953d71769e511fa4b7a8baa6  scripts/r69-sdk-stl-corrected/verify-r69-stl-corrected.py
6659aef29edd1eeaa4a66e9479b9ab2b79f78410b7c5548ab0193c9a308bb31f  scripts/r69-studio-zero-node-host/run-r69-corrected-studio.sh
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
