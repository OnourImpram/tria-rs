#!/usr/bin/env bash
set -euo pipefail
P=1105ffa48558997abfd95c08361d503d0f90591f
T=e97584520b66627d8913ee5940cb3ced49f77afc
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
expected=['M\t.github/workflows/ci.yml', 'A\tscripts/r71-authored-tangent-backface-corrected/fixture-pins.sha256', 'A\tscripts/r71-authored-tangent-backface-corrected/helper-pins.sha256', 'A\tscripts/r71-authored-tangent-backface-corrected/prior-old/debug/receipt.json', 'A\tscripts/r71-authored-tangent-backface-corrected/prior-old/release/receipt.json', 'A\tscripts/r71-authored-tangent-backface-corrected/prior-provenance.json', 'A\tscripts/r71-authored-tangent-backface-corrected/run-r71-authored-tangent-backface-corrected.sh', 'A\tscripts/r71-authored-tangent-backface-corrected/run-r71-authored-tangent-backface.sh', 'A\tscripts/r71-authored-tangent-backface-corrected/source-pins-old.sha256', 'A\tscripts/r71-authored-tangent-backface-corrected/verify-r71-authored-tangent-backface-corrected-join.py', 'A\tscripts/r71-authored-tangent-backface-corrected/verify-r71-authored-tangent-backface.py', 'A\tscripts/r71-full-native/current-pins.json', 'A\tscripts/r71-full-native/run-workspace.sh', 'A\tscripts/r71-full-native/verify-workspace.py', 'A\tscripts/r71-ktx2-orientation-corrected/helper-pins.sha256', 'A\tscripts/r71-ktx2-orientation-corrected/old-orientation-receipt.json', 'A\tscripts/r71-ktx2-orientation-corrected/old-retained-receipt.json', 'A\tscripts/r71-ktx2-orientation-corrected/run-r71-ktx2-orientation-corrected.sh', 'A\tscripts/r71-ktx2-orientation-corrected/source-pins.sha256', 'A\tscripts/r71-ktx2-orientation-corrected/verify-r71-ktx2-orientation.py', 'A\tscripts/r71-ktx2-orientation-corrected/verify-r71-ktx2-retained.py', 'A\tscripts/r71-ktx2-orientation-corrected/verify-r71-ktx2-transition.py', 'A\tscripts/r71-ktx2-orientation-corrected/wire-oracle.json', 'A\tscripts/r71-ktx2-orientation-corrected/wire_oracle.py', 'A\tscripts/r71-shared-view-corrected/replay-r70-old.py', 'A\tscripts/r71-shared-view-corrected/replay-r71-old.py', 'A\tscripts/r71-shared-view-corrected/run-lane.sh', 'A\tscripts/r71-shared-view-corrected/self-test-verifier.py', 'A\tscripts/r71-shared-view-corrected/source-and-helper.paths', 'A\tscripts/r71-shared-view-corrected/source-and-helper.sha256', 'A\tscripts/r71-shared-view-corrected/verify-corrected-manifest.py', 'A\tscripts/r71-shared-view-corrected/verify-r70-baked-residency.py', 'A\tscripts/r71-shared-view-corrected/verify-r71-shared-views.py', 'A\tscripts/r71-world-surface-corrected/analytic-fraction.py', 'A\tscripts/r71-world-surface-corrected/current-pins.json', 'A\tscripts/r71-world-surface-corrected/make_current_pins.py', 'A\tscripts/r71-world-surface-corrected/old-original.zip', 'A\tscripts/r71-world-surface-corrected/prior-geometry-actual.json', 'A\tscripts/r71-world-surface-corrected/run-r71-world-surface-corrected.sh', 'A\tscripts/r71-world-surface-corrected/run-r71-world-surface.sh', 'A\tscripts/r71-world-surface-corrected/verify-r71-world-surface-corrected.py', 'A\tscripts/r71-world-surface-corrected/verify-r71-world-surface.py', 'A\tscripts/verify-r71-product-tree.sh']
assert a==expected,(a,expected)
PYGUARD
sha256sum -c <<'PIN'
4b1c8659c5d0da38bcb4f9ca33df8276e17c2a9b78ea8a36806286d02eff4d66  scripts/r71-authored-tangent-backface-corrected/fixture-pins.sha256
aaa2a5f436ddaaed607108dfc4dff8ca0d503e6218c0204c435ee5685ba97253  scripts/r71-authored-tangent-backface-corrected/helper-pins.sha256
1d1a3a221b5a22ce91a33e997c0d1f6d5770bf704beb307e6b794c874951d234  scripts/r71-authored-tangent-backface-corrected/prior-old/debug/receipt.json
14c0ca6a321c791c1534c1f34fe64cfc40a9ffcf663582e59f23721ff5b1c82d  scripts/r71-authored-tangent-backface-corrected/prior-old/release/receipt.json
696f75146b86ac8b87572ab07864a05cbc8c54efca662bfa02f78c4f115c8b9d  scripts/r71-authored-tangent-backface-corrected/prior-provenance.json
4f866376282b3223a7664444630dd84aca804728364cd11338ba284a1dd5fc21  scripts/r71-authored-tangent-backface-corrected/run-r71-authored-tangent-backface-corrected.sh
5e79046e28c23e2df6f2c70385e63f4cf708e96515dd21a45f246964568e396b  scripts/r71-authored-tangent-backface-corrected/run-r71-authored-tangent-backface.sh
b67f75d7c5f2a667080ffef0a18adba2857a951c083e1d9dfd0d96cfb1796ac2  scripts/r71-authored-tangent-backface-corrected/source-pins-old.sha256
a8df7a126446e94d7fd169cbbebc0c7ef68f42ce55a550f8a192f3fa6e580e99  scripts/r71-authored-tangent-backface-corrected/verify-r71-authored-tangent-backface-corrected-join.py
1b658784b7f484a056b5a1c0cd957f47b92cc457044b3020a2fa70c33898b330  scripts/r71-authored-tangent-backface-corrected/verify-r71-authored-tangent-backface.py
100a93b7b39f7a91aba29b029ff8ba06ce405a7ef23951315dd71ee1c526d221  scripts/r71-full-native/current-pins.json
ee86cb60f25032c1abd1496324880fc917bffb7862818b47552baea6c59a9cbe  scripts/r71-full-native/run-workspace.sh
90e236027f7995e7d3341f625b512963f7b97fd3f3f7ac422ffcb2d65ba739ea  scripts/r71-full-native/verify-workspace.py
a011452a82fd96fdc4a294b1f5cccab5ae3020c38aeda1d32a3877992871fd34  scripts/r71-ktx2-orientation-corrected/helper-pins.sha256
79bed1d60b075188cb2f1fa36568edba22c91c0c41ab6c8b452513fa98500301  scripts/r71-ktx2-orientation-corrected/old-orientation-receipt.json
08ebf8d4a349f2687e1fa81c724e717dae8fe289dd99ccb1f3856a76e7a37d53  scripts/r71-ktx2-orientation-corrected/old-retained-receipt.json
c85f4dabc4a487d6f83c5caa963e05918b3421fbcec3c0283dc88be92e9dda51  scripts/r71-ktx2-orientation-corrected/run-r71-ktx2-orientation-corrected.sh
bb901cff82f1b2d19d1d13ed350d07aef5ead7a524c881162a3c077bca3cf801  scripts/r71-ktx2-orientation-corrected/source-pins.sha256
5da137896cc736ed55c2401799c1ef612a5c9e49603005986ee2ce6ad1805554  scripts/r71-ktx2-orientation-corrected/verify-r71-ktx2-orientation.py
e30815f536e783a914e35d557965d95536080a0faf76e3cec3db566b22b335c7  scripts/r71-ktx2-orientation-corrected/verify-r71-ktx2-retained.py
b5626083ea25864d7024e06c4576f124f50d28bad0553685d6fd812f4f873080  scripts/r71-ktx2-orientation-corrected/verify-r71-ktx2-transition.py
b48c6b9fbdef90da280b40814608d6b2f1bfae07aa4db63f959a466810e256a6  scripts/r71-ktx2-orientation-corrected/wire-oracle.json
dfe2493e1339c69382b2683a5b78550db449b765364939e80f49cd1f07672537  scripts/r71-ktx2-orientation-corrected/wire_oracle.py
9262437cb871568cdc23e317a0235e3f3e6fef87866c0e9516ccf309fa802c15  scripts/r71-shared-view-corrected/replay-r70-old.py
91f3619b05db8d6173692891fbbd0ccf8a89a3cd590ef07322b1fea8eff4b7d4  scripts/r71-shared-view-corrected/replay-r71-old.py
e422df5f0197a60addbcc80472071741c635557e7ad9c456fbc98fd1009563a6  scripts/r71-shared-view-corrected/run-lane.sh
db2889e774d4bef69e68e18d08a277ddeb148fe4fa7d6a8b19a6da50be1714d6  scripts/r71-shared-view-corrected/self-test-verifier.py
51a685e39db83be17a6d6dac3dcc4f8bbcb5f6008ce58e572d394f91fc9be0c0  scripts/r71-shared-view-corrected/source-and-helper.paths
19e2dff297e32b9bd452795ddc76e617118facc3270c00f845aff25d631c1a47  scripts/r71-shared-view-corrected/source-and-helper.sha256
57a6c249f98f068fa23e6f3f15c0e1461a71ba2df807b14881f17c55aa30fde3  scripts/r71-shared-view-corrected/verify-corrected-manifest.py
41975fbc2f5c9bbb1274af1f5dea7be760d1e69e29f5bf196a0a34d173a195a5  scripts/r71-shared-view-corrected/verify-r70-baked-residency.py
9f118370a4f8b80bba4a2a3da91a9b7b8ec7bfe83d4fba8fcf96528f133e6183  scripts/r71-shared-view-corrected/verify-r71-shared-views.py
3dd1a5930e1049581b077ddfe11ad382922e1476dd7207161017c6c741000915  scripts/r71-world-surface-corrected/analytic-fraction.py
5130f7f1e97958a17e6db86e1babc27c6b7e07f42f79bb1bce1ac6914efd3524  scripts/r71-world-surface-corrected/current-pins.json
8848636a325986bd24b368ae79c11a42bfc82497203c99cb5ce340ccc6a8529c  scripts/r71-world-surface-corrected/make_current_pins.py
2bb0d0616b89d5027a888162c9d46b83526bacd76aaa4384810f2025a1d2bd06  scripts/r71-world-surface-corrected/old-original.zip
35244906aa482d3e531b7fda2ee3a5f420cc5a390baa3c11c7481ec34cb2e38d  scripts/r71-world-surface-corrected/prior-geometry-actual.json
f1b89ed043bacf5d737a1e5405fa4c6e046309e8d81e0c23bdbb48020f997b6d  scripts/r71-world-surface-corrected/run-r71-world-surface-corrected.sh
2b32d52a9c76812f239e9bd6bef2d14f0975bc83089dc1d357e3cdf6b8344916  scripts/r71-world-surface-corrected/run-r71-world-surface.sh
4e6bafccde467365b8e1980db1d0eb46c5cdd4fa7f622e7bf3b88550539cbe04  scripts/r71-world-surface-corrected/verify-r71-world-surface-corrected.py
3f9599cca5b641384c7cbb5ca2c0af59e03437c65523b03b452e91faf3db7c5e  scripts/r71-world-surface-corrected/verify-r71-world-surface.py
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
