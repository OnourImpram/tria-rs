#!/usr/bin/env bash
set -euo pipefail
P=60a10f2b744f7b5b259ef07b70d119d06e500a26
T=1256e6c5e671ada0ef17ad48a9004042ea4668a3
A=ae342d6f644eae3ef43e2767bb369f26e3e54556
AT=4edae9efadc62cfbaf841abb26247d7116b969e6
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD~2)" = "$A"
test "$(git rev-parse "$A^{tree}")" = "$AT"
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
actual = set(subprocess.check_output(['git','diff','--name-status',sys.argv[1],'HEAD']).decode().splitlines())
expected = set(['M\t.github/workflows/ci.yml', 'A\t.github/workflows/r71-old-scopes.yml', 'A\tscripts/r71-authored-tangent-backface-old/fixture-pins.sha256', 'A\tscripts/r71-authored-tangent-backface-old/helper-pins.sha256', 'A\tscripts/r71-authored-tangent-backface-old/run-r71-authored-tangent-backface.sh', 'A\tscripts/r71-authored-tangent-backface-old/source-pins-old.sha256', 'A\tscripts/r71-authored-tangent-backface-old/verify-r71-authored-tangent-backface.py', 'A\tscripts/r71-ktx2-orientation-old/helper-pins.sha256', 'A\tscripts/r71-ktx2-orientation-old/run-r71-ktx2-orientation-old.sh', 'A\tscripts/r71-ktx2-orientation-old/source-pins.sha256', 'A\tscripts/r71-ktx2-orientation-old/verify-r71-ktx2-orientation.py', 'A\tscripts/r71-ktx2-orientation-old/verify-r71-ktx2-retained.py', 'A\tscripts/r71-ktx2-orientation-old/wire-oracle.json', 'A\tscripts/r71-ktx2-orientation-old/wire_oracle.py', 'A\tscripts/r71-sdk-drawlayers-old/r71-sdk-old-baseline.py', 'A\tscripts/r71-shared-view-old/run-lane.sh', 'A\tscripts/r71-shared-view-old/self-test-verifier.py', 'A\tscripts/r71-shared-view-old/source-and-helper.paths', 'A\tscripts/r71-shared-view-old/source-and-helper.sha256', 'A\tscripts/r71-shared-view-old/verify-old-manifest.py', 'A\tscripts/r71-shared-view-old/verify-r71-shared-views.py', 'A\tscripts/r71-world-surface-old/analytic-fraction.py', 'A\tscripts/r71-world-surface-old/run-r71-world-surface.sh', 'A\tscripts/r71-world-surface-old/verify-r71-world-surface.py', 'A\tscripts/verify-r71-exact-old-root.sh'])
assert actual == expected, (sorted(actual), sorted(expected))
PYGUARD
sha256sum -c <<'PIN'
ad444d8b33133d1f48ac3f0038c87b03e16b68c2c33e91ca92008b3f263dc840  .github/workflows/ci.yml
f8cc9aa4f3abc01118f2e83e271b7f1858690a0ea7d7c8f3b92eb3f2bc1ad8a3  .github/workflows/r71-old-scopes.yml
60d547af5be322cce6485f24a819b39989048e281a956c068ec62616fb359c51  scripts/r71-authored-tangent-backface-old/fixture-pins.sha256
2131892a03aae27620661ec326720bfed68025cddaab7f3f8fca5c7c97ee3400  scripts/r71-authored-tangent-backface-old/helper-pins.sha256
5e79046e28c23e2df6f2c70385e63f4cf708e96515dd21a45f246964568e396b  scripts/r71-authored-tangent-backface-old/run-r71-authored-tangent-backface.sh
b67f75d7c5f2a667080ffef0a18adba2857a951c083e1d9dfd0d96cfb1796ac2  scripts/r71-authored-tangent-backface-old/source-pins-old.sha256
1b658784b7f484a056b5a1c0cd957f47b92cc457044b3020a2fa70c33898b330  scripts/r71-authored-tangent-backface-old/verify-r71-authored-tangent-backface.py
5391b7bba3ef28c694f5d1cba503ba9c2c896dcf37bc4a0647bd6d492be01cf2  scripts/r71-ktx2-orientation-old/helper-pins.sha256
f17557fb6efd0e614f9e22f3381545512d5a5ce81d4ce6ea08b7a4258112abb2  scripts/r71-ktx2-orientation-old/run-r71-ktx2-orientation-old.sh
b880d52f5b01401d430891fc39a9968307a25fa6c1b776cfb53a50811c20bcc6  scripts/r71-ktx2-orientation-old/source-pins.sha256
5da137896cc736ed55c2401799c1ef612a5c9e49603005986ee2ce6ad1805554  scripts/r71-ktx2-orientation-old/verify-r71-ktx2-orientation.py
e30815f536e783a914e35d557965d95536080a0faf76e3cec3db566b22b335c7  scripts/r71-ktx2-orientation-old/verify-r71-ktx2-retained.py
b48c6b9fbdef90da280b40814608d6b2f1bfae07aa4db63f959a466810e256a6  scripts/r71-ktx2-orientation-old/wire-oracle.json
dfe2493e1339c69382b2683a5b78550db449b765364939e80f49cd1f07672537  scripts/r71-ktx2-orientation-old/wire_oracle.py
9d5050d5d61e93258704390d35a2f074941e6f6d706bac7319fa77d8d1409119  scripts/r71-sdk-drawlayers-old/r71-sdk-old-baseline.py
74524e28390b1ec01004953d85f74aa9955c13c3b0a18c3b3978d322edb257de  scripts/r71-shared-view-old/run-lane.sh
db2889e774d4bef69e68e18d08a277ddeb148fe4fa7d6a8b19a6da50be1714d6  scripts/r71-shared-view-old/self-test-verifier.py
19b9f9b7fe00e220e851f5c2f442bea8b2c059faaea672f0f90252cee0843c5d  scripts/r71-shared-view-old/source-and-helper.paths
fddff778c605d6807fae78bae37f226ecd34431d0721084421efccd175caaf4b  scripts/r71-shared-view-old/source-and-helper.sha256
76e0c7237ec1ee85eadffe9241c18f2695df99f62ff5950d3f5a4a3d5f845335  scripts/r71-shared-view-old/verify-old-manifest.py
9f118370a4f8b80bba4a2a3da91a9b7b8ec7bfe83d4fba8fcf96528f133e6183  scripts/r71-shared-view-old/verify-r71-shared-views.py
3dd1a5930e1049581b077ddfe11ad382922e1476dd7207161017c6c741000915  scripts/r71-world-surface-old/analytic-fraction.py
2b32d52a9c76812f239e9bd6bef2d14f0975bc83089dc1d357e3cdf6b8344916  scripts/r71-world-surface-old/run-r71-world-surface.sh
3f9599cca5b641384c7cbb5ca2c0af59e03437c65523b03b452e91faf3db7c5e  scripts/r71-world-surface-old/verify-r71-world-surface.py
PIN
printf 'exact old test-only=%s tree=%s base=%s helper=%s
' "$P" "$T" "$A" "$GITHUB_SHA"
