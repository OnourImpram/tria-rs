#!/usr/bin/env bash
set -euo pipefail
P=3c2da034bcfe6bc2ac4752ecb0ccb05f0ad1e360
T=99541e6edfc2f82621150884c1874a64f652520c
B=35883656d2d52ea254f0543942811adbe2f772d0
BT=d7e97a46b1fe3a4027ec49dd830ad59256a9b29a
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-list --parents -n 1 HEAD)" = "$GITHUB_SHA $P"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$T"
test "$(git rev-list --parents -n 1 HEAD^)" = "$P $B"
test "$(git rev-parse 'HEAD~2^{tree}')" = "$BT"
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
a=subprocess.check_output(['git','diff','--name-status',sys.argv[1],'HEAD']).decode().splitlines()
expected=['M\t.github/workflows/ci.yml', 'A\tscripts/r73-gpu-authored-tangent-backface-old/run-lane.sh', 'A\tscripts/r73-gpu-authored-tangent-backface-old/self-test-verifier.py', 'A\tscripts/r73-gpu-authored-tangent-backface-old/source-and-helper.paths', 'A\tscripts/r73-gpu-authored-tangent-backface-old/source-and-helper.sha256', 'A\tscripts/r73-gpu-authored-tangent-backface-old/source-scope.json', 'A\tscripts/r73-gpu-authored-tangent-backface-old/verify-old-manifest.py', 'A\tscripts/r73-gpu-authored-tangent-backface-old/verify-r73-gpu-authored-tangent-backface.py', 'A\tscripts/r73-impulse-old/bind-r73-impulse-old.py', 'A\tscripts/r73-impulse-old/helper-pins.sha256', 'A\tscripts/r73-impulse-old/impulse-oracle.py', 'A\tscripts/r73-impulse-old/run-r73-impulse-old-bound.sh', 'A\tscripts/r73-impulse-old/run-r73-impulse.sh', 'A\tscripts/r73-impulse-old/source-pins.json', 'A\tscripts/r73-impulse-old/verify-r73-impulse.py', 'A\tscripts/r73-ply-aliases-old/extract-r73-r188-ply.py', 'A\tscripts/r73-ply-aliases-old/helper-pins.sha256', 'A\tscripts/r73-ply-aliases-old/run-r73-ply-aliases-old.sh', 'A\tscripts/r73-ply-aliases-old/source-pins.sha256', 'A\tscripts/r73-ply-aliases-old/verify-r73-official-r188-ply.mjs', 'A\tscripts/r73-ply-aliases-old/verify-r73-ply-aliases.py', 'A\tscripts/r73-ply-aliases-old/verify-r73-ply-retained.py', 'A\tscripts/r73-ply-aliases-old/wire-oracle.json', 'A\tscripts/r73-ply-aliases-old/wire_oracle.py', 'A\tscripts/r73-sdk-manual-morph-old/run-r73-manual-morph-old.py', 'A\tscripts/r73-world-line-subview-old/fixture-pins.sha256', 'A\tscripts/r73-world-line-subview-old/helper-pins.sha256', 'A\tscripts/r73-world-line-subview-old/run-r73-world-line-subview.sh', 'A\tscripts/r73-world-line-subview-old/source-pins-old.sha256', 'A\tscripts/r73-world-line-subview-old/verify-r73-world-line-subview.py', 'A\tscripts/verify-r73-old-test-tree.sh']
assert a==expected,(a,expected)
PYGUARD
sha256sum -c <<'PIN'
05fc78e20bab18ebf566e13d0ee565834839e4dd775a42001ef355ef631983a7  scripts/r73-gpu-authored-tangent-backface-old/run-lane.sh
b75f1db37265d0e3fecbd56676dfa390ff39a9ef6b854c0d4075b2e195bfa7bb  scripts/r73-gpu-authored-tangent-backface-old/self-test-verifier.py
4699fdb0377266cc4434afe26a345b39c61571b067ad8859e9e6f5e49cccfa96  scripts/r73-gpu-authored-tangent-backface-old/source-and-helper.paths
b0fae115496c4b69360c31dbca839feb551de1d9a506bbd742091e85459219f2  scripts/r73-gpu-authored-tangent-backface-old/source-and-helper.sha256
370aed78d9dde428ee77b1ef6d2d00d25c265c69ce12159befe1239faedea3f9  scripts/r73-gpu-authored-tangent-backface-old/source-scope.json
7c1213e4742c8af8d2251f1ec210dfa4c59e10bf2f35f2cd1be581810afa1e22  scripts/r73-gpu-authored-tangent-backface-old/verify-old-manifest.py
55d079a632041fb691ec1058b545a7df440507570a73c0e206fcca18c69c02c4  scripts/r73-gpu-authored-tangent-backface-old/verify-r73-gpu-authored-tangent-backface.py
ab9d6f1263c76a7a6e0094afe705ea78806de4d626ad9cb750d623135cf4f7ed  scripts/r73-impulse-old/bind-r73-impulse-old.py
79cbe56cbb578e0cd7a43412d21621b3924a9bdb85503b419350882e3bfeda6f  scripts/r73-impulse-old/helper-pins.sha256
15a3ef082369ff0ac6b3211d3a83267698846c1cd497963ff262e4ca4d3320ac  scripts/r73-impulse-old/impulse-oracle.py
693e402ee39d7b7709a26a6c7beb5d6948a7d5112c03dd35c0d21953e9c164f1  scripts/r73-impulse-old/run-r73-impulse-old-bound.sh
f459cc08f7d9f4d47300fe08e9a1ecc709113364380bbc9f8bc666044d7f62ef  scripts/r73-impulse-old/run-r73-impulse.sh
0005b0a4062cf57df5541ddbc85ceeb15cbfa621f87a0311b400e119c4394a9c  scripts/r73-impulse-old/source-pins.json
98256cf5253d256d60f43ee7ca2c19b09cecc11500b7d3ca3aacb28e87c34b33  scripts/r73-impulse-old/verify-r73-impulse.py
0b5aa86676fed0848f1e4fc61ec94709c4a0aad427aa11254efc0f3a736c60e1  scripts/r73-ply-aliases-old/extract-r73-r188-ply.py
e0664782bc5feec6cd75e3796c5eeca0617f602e6dc96c245acb5bcda9e8ffc0  scripts/r73-ply-aliases-old/helper-pins.sha256
0516066acf5dad221d3b11ded4d48074f1472f3049a7b9488cb13c073bc8e5b9  scripts/r73-ply-aliases-old/run-r73-ply-aliases-old.sh
d966e47ee97b012cb9ee7280f584480aaed17b0fef65eb9578ed9df53c7e43d1  scripts/r73-ply-aliases-old/source-pins.sha256
fa76a2eadfafc1215093dfff4566e7e01eb71b9a44219e4eeb50e5af11a0b50d  scripts/r73-ply-aliases-old/verify-r73-official-r188-ply.mjs
abd87cb70bd8a1e4ae748103e107067091687f5af09290163786f02d43f09c91  scripts/r73-ply-aliases-old/verify-r73-ply-aliases.py
ea335e0bf996020bc2dde8556a3d5e90c5bfce2eb6d49b4fcb0f33762ef59a00  scripts/r73-ply-aliases-old/verify-r73-ply-retained.py
0c3698e9255aef00716040e273f1b61615eea431d3a2a96ac0e96ff1a46713e8  scripts/r73-ply-aliases-old/wire-oracle.json
e69209ed9721865a9b5e5c532ed07bd7d832ae61fdf8f67fa10f57be4338d1e9  scripts/r73-ply-aliases-old/wire_oracle.py
dda1c9bb0422cfeb5027632ea11c637833d92d0038548d98f3c7e9d3cd67b754  scripts/r73-sdk-manual-morph-old/run-r73-manual-morph-old.py
93bfc0a12fd513ebf4241376aff3d8b83becc338fbcd358c75eea542b6b7ef96  scripts/r73-world-line-subview-old/fixture-pins.sha256
4d1ffb225cf659e0bad46a239df987d44388d6d4f0ff4b3647dcc2189bbea55d  scripts/r73-world-line-subview-old/helper-pins.sha256
e9948d99848eafdf3395dcb4ba665fb485ace42450d5511c6863bf3fd00b1fbd  scripts/r73-world-line-subview-old/run-r73-world-line-subview.sh
345a21565bf676943902cbefb75a73310a3ae1d0a8c69c406fc7ade536c675e7  scripts/r73-world-line-subview-old/source-pins-old.sha256
7c55ba762de82453e64767bd60b3a40280ff6a40e0e6f057c4e3b84b56c756f7  scripts/r73-world-line-subview-old/verify-r73-world-line-subview.py
PIN
printf 'accepted=%s test=%s tree=%s helper=%s\n' "$B" "$P" "$T" "$GITHUB_SHA"
