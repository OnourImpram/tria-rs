#!/usr/bin/env bash
set -euo pipefail
P=6a3780d0ab6e2833c5ecc208707b63fa663c771c
T=5ff561ed33390800b1a9ad3131e17ce6afd556ae
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD~2)" = 0a507219d79b7b5b16eea2b588d21fd1165615c2
test "$(git rev-parse 'HEAD~2^{tree}')" = c75ba58e6e47a09d49b376b093afcbae6341f95e
test "$(git rev-parse HEAD~3)" = 041c4a354b95fb56969fc8fb5ebc4992c8689754
test "$(git rev-parse 'HEAD~3^{tree}')" = 29e5caf04d22921650b47f0b8840fa7924159c11
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
a=subprocess.check_output(['git','diff','--name-status',sys.argv[1],'HEAD']).decode().splitlines()
expected=['M\t.github/workflows/ci.yml', 'A\tscripts/r72-full-native/current-pins.json', 'A\tscripts/r72-full-native/run-workspace.sh', 'A\tscripts/r72-full-native/verify-workspace.py', 'A\tscripts/r72-indexed-tga-corrected/extract-r72-r188-tga.py', 'A\tscripts/r72-indexed-tga-corrected/helper-pins.sha256', 'A\tscripts/r72-indexed-tga-corrected/old-native.json', 'A\tscripts/r72-indexed-tga-corrected/old-reference-source.json', 'A\tscripts/r72-indexed-tga-corrected/old-reference.json', 'A\tscripts/r72-indexed-tga-corrected/old-retained.json', 'A\tscripts/r72-indexed-tga-corrected/r71-ktx2-prior/prior-orientation.json', 'A\tscripts/r72-indexed-tga-corrected/r71-ktx2-prior/prior-retained.json', 'A\tscripts/r72-indexed-tga-corrected/r71-ktx2-prior/verify-r71-ktx2-orientation.py', 'A\tscripts/r72-indexed-tga-corrected/r71-ktx2-prior/verify-r71-ktx2-retained.py', 'A\tscripts/r72-indexed-tga-corrected/r71-ktx2-prior/verify-retained-in-r72.py', 'A\tscripts/r72-indexed-tga-corrected/r71-ktx2-prior/wire-oracle.json', 'A\tscripts/r72-indexed-tga-corrected/r71-ktx2-prior/wire_oracle.py', 'A\tscripts/r72-indexed-tga-corrected/run-r72-indexed-tga-corrected.sh', 'A\tscripts/r72-indexed-tga-corrected/source-pins.sha256', 'A\tscripts/r72-indexed-tga-corrected/verify-r72-indexed-tga-transition.py', 'A\tscripts/r72-indexed-tga-corrected/verify-r72-indexed-tga.py', 'A\tscripts/r72-indexed-tga-corrected/verify-r72-official-r188-tga.mjs', 'A\tscripts/r72-indexed-tga-corrected/verify-r72-retained-tga.py', 'A\tscripts/r72-indexed-tga-corrected/wire-oracle.json', 'A\tscripts/r72-indexed-tga-corrected/wire_oracle.py', 'A\tscripts/r72-mask-alpha-order-corrected/normalized-scope.json', 'A\tscripts/r72-mask-alpha-order-corrected/replay-r72-old.py', 'A\tscripts/r72-mask-alpha-order-corrected/retained-inventory.json', 'A\tscripts/r72-mask-alpha-order-corrected/run-lane.sh', 'A\tscripts/r72-mask-alpha-order-corrected/self-test-verifier.py', 'A\tscripts/r72-mask-alpha-order-corrected/source-and-helper.paths', 'A\tscripts/r72-mask-alpha-order-corrected/source-and-helper.sha256', 'A\tscripts/r72-mask-alpha-order-corrected/verify-corrected-manifest.py', 'A\tscripts/r72-mask-alpha-order-corrected/verify-r72-mask-alpha-order.py', 'A\tscripts/r72-mask-alpha-order-corrected/verify-retained.py', 'A\tscripts/r72-outline-corrected/current-pins.json', 'A\tscripts/r72-outline-corrected/make_current_pins.py', 'A\tscripts/r72-outline-corrected/old-original.zip', 'A\tscripts/r72-outline-corrected/outline-oracle.py', 'A\tscripts/r72-outline-corrected/prior-geometry-actual.json', 'A\tscripts/r72-outline-corrected/run-r72-outline-corrected.sh', 'A\tscripts/r72-outline-corrected/run-r72-outline.sh', 'A\tscripts/r72-outline-corrected/verify-r72-outline-corrected.py', 'A\tscripts/r72-outline-corrected/verify-r72-outline.py', 'A\tscripts/r72-sdk-localworld-corrected/r72-localworld-corrected-proof.py', 'A\tscripts/r72-world-sprite-subview-corrected/fixture-pins.sha256', 'A\tscripts/r72-world-sprite-subview-corrected/helper-pins.sha256', 'A\tscripts/r72-world-sprite-subview-corrected/prior-old/debug/receipt.json', 'A\tscripts/r72-world-sprite-subview-corrected/prior-old/release/receipt.json', 'A\tscripts/r72-world-sprite-subview-corrected/prior-provenance.json', 'A\tscripts/r72-world-sprite-subview-corrected/run-r72-world-sprite-subview-corrected.sh', 'A\tscripts/r72-world-sprite-subview-corrected/run-r72-world-sprite-subview.sh', 'A\tscripts/r72-world-sprite-subview-corrected/source-pins-old.sha256', 'A\tscripts/r72-world-sprite-subview-corrected/verify-r72-world-sprite-subview-corrected-join.py', 'A\tscripts/r72-world-sprite-subview-corrected/verify-r72-world-sprite-subview.py', 'A\tscripts/verify-r72-product-tree.sh']
assert a==expected,(a,expected)
PYGUARD
sha256sum -c <<'PIN'
d4758d3285425ab47f0dabe66769bf449628ebabf058118ce035858e1f038afa  scripts/r72-full-native/current-pins.json
ee86cb60f25032c1abd1496324880fc917bffb7862818b47552baea6c59a9cbe  scripts/r72-full-native/run-workspace.sh
fb24731a940fa5711c7e5d42fc57dfac1d6d9f60e696d6a932515eb48f15f1ab  scripts/r72-full-native/verify-workspace.py
ec8ebcff3771384067213e57a83b3f1028de878f9680f57e2b2b47ec2ffa3b99  scripts/r72-indexed-tga-corrected/extract-r72-r188-tga.py
3244118a81a234c09bc1cf67aa3f462929455eb1e555341442e8c146e52daa83  scripts/r72-indexed-tga-corrected/helper-pins.sha256
7d7b674c51e6685e726d929e4f77a174d41cf8561aa2c43f7f47f50a5ba5a069  scripts/r72-indexed-tga-corrected/old-native.json
b9d7790ee242e5a69d331981e823df4611d7ad43651531ad9ef106c0897319a0  scripts/r72-indexed-tga-corrected/old-reference-source.json
86aca9d89797af106eba7d87a5a549ca53a1691dc8d5d0698e107260ae3bc8a9  scripts/r72-indexed-tga-corrected/old-reference.json
dbcc0fe8bafa1f94a03ac81d559185a7f1c1fc340475cd623d5714cb8594d001  scripts/r72-indexed-tga-corrected/old-retained.json
7356c679d6045bc3c59cdbea7312b1a6b0f8908478e238c5676cc893652fe8ff  scripts/r72-indexed-tga-corrected/r71-ktx2-prior/prior-orientation.json
c18cd057b406a326e33afc24a597d124c12d1ce3896cbbb301d192c59129f9be  scripts/r72-indexed-tga-corrected/r71-ktx2-prior/prior-retained.json
5da137896cc736ed55c2401799c1ef612a5c9e49603005986ee2ce6ad1805554  scripts/r72-indexed-tga-corrected/r71-ktx2-prior/verify-r71-ktx2-orientation.py
e30815f536e783a914e35d557965d95536080a0faf76e3cec3db566b22b335c7  scripts/r72-indexed-tga-corrected/r71-ktx2-prior/verify-r71-ktx2-retained.py
b16b1988b52544b6f0e3787186789a1b04039b11a995e5fe45cc94231c94f0d9  scripts/r72-indexed-tga-corrected/r71-ktx2-prior/verify-retained-in-r72.py
b48c6b9fbdef90da280b40814608d6b2f1bfae07aa4db63f959a466810e256a6  scripts/r72-indexed-tga-corrected/r71-ktx2-prior/wire-oracle.json
dfe2493e1339c69382b2683a5b78550db449b765364939e80f49cd1f07672537  scripts/r72-indexed-tga-corrected/r71-ktx2-prior/wire_oracle.py
e89143ded19f5e4f12bba02979ea0b329fefab4e75b3ed5f872b199f9c39089d  scripts/r72-indexed-tga-corrected/run-r72-indexed-tga-corrected.sh
628d453bc2045f3584e64ef07541f5726e6a3510fad2f2cf11ec354ed8e3ab68  scripts/r72-indexed-tga-corrected/source-pins.sha256
5568bd832df559b89be4f24d38a88a00e43f85dcb89e811efc834d400158d171  scripts/r72-indexed-tga-corrected/verify-r72-indexed-tga-transition.py
036c6705f4d618a1ebb0f3c60285db7e2add2d7a04832f3cada46d0af972d2c3  scripts/r72-indexed-tga-corrected/verify-r72-indexed-tga.py
75e39bf1a000445200264cd54f4de8621409a8659516191f56686c828f9d5c0f  scripts/r72-indexed-tga-corrected/verify-r72-official-r188-tga.mjs
3cad4396278fe71ee78ea43da7825dcdac9054deeca4489c61a020267be2ac6c  scripts/r72-indexed-tga-corrected/verify-r72-retained-tga.py
057f30932f5bd2c7ebf0121a54cba94377fa9b6f7bc43e93aefb19ebf26653c4  scripts/r72-indexed-tga-corrected/wire-oracle.json
b3d468a3db7ae78d798dbf4eb39c3402d042ff64b49cd94fcf41f36447f844cc  scripts/r72-indexed-tga-corrected/wire_oracle.py
00372b262e8e8e5e862631fd2867a2768eecb61c6d8e0b359ba316f56f6ebebe  scripts/r72-mask-alpha-order-corrected/normalized-scope.json
5eef7f0579afdc2a3ef92d11d1a03f8510182486b388c686cdf64381d498b1af  scripts/r72-mask-alpha-order-corrected/replay-r72-old.py
f62b8ac89ea85729fa4f95954a9ae80c87cee9f008c8c1bfe278fcd7cf9f0569  scripts/r72-mask-alpha-order-corrected/retained-inventory.json
73ebae77e710f6490df3479b0838763ea33da1d69636d102097f05c2015198ae  scripts/r72-mask-alpha-order-corrected/run-lane.sh
371b6593a6ceef60e1e238549bf932c30ee4524d4ff59898cc9398978df2f393  scripts/r72-mask-alpha-order-corrected/self-test-verifier.py
874d396d19acebf67493eab50c3076ff0c04429daebeaa7798008279baeeb46f  scripts/r72-mask-alpha-order-corrected/source-and-helper.paths
1fff837967c4f92cfc8c62b7c981583236b12ea9bad2ca67bd0cc3fe8fb5d87e  scripts/r72-mask-alpha-order-corrected/source-and-helper.sha256
44afc75458be8263f2635b418b999f198e3bcf8108bbfa53297fcd423b5317e2  scripts/r72-mask-alpha-order-corrected/verify-corrected-manifest.py
7183f0b1f44cad2561f90d8cc3c1c14217615641ac34441fcdecd1372b424c83  scripts/r72-mask-alpha-order-corrected/verify-r72-mask-alpha-order.py
6a41711f617eca8509fe48c7bf4d9bb6e78b3fff4b59858b02b21e8812142bc4  scripts/r72-mask-alpha-order-corrected/verify-retained.py
58b119edb4d9e206c82eef518301c4859f3f7466f8e7aa94730a70c7887b717d  scripts/r72-outline-corrected/current-pins.json
cd36aad7834a6a23faa157496d27c103f81776b516a12506c1eb678e776c455a  scripts/r72-outline-corrected/make_current_pins.py
dc2e5d31ce9fb2f27b73292727afe023b29d9ddd3009ffe2dfeb5765f1149a08  scripts/r72-outline-corrected/old-original.zip
701a42f2221c32e691d5c123082ddba0ea957ef681b5794b370d4552d1435bfe  scripts/r72-outline-corrected/outline-oracle.py
8b7556d94a711c3c479c061bee18afaf3f22a6ef8d8b4005d0ba53e191190018  scripts/r72-outline-corrected/prior-geometry-actual.json
b86c8c853660da81a8baba0874ae0d05e3d349c931aa07ef2a5886473390e305  scripts/r72-outline-corrected/run-r72-outline-corrected.sh
4f8befc74c957424fc7638ef29d6e8c3bcaa8dcadca1db15b54ad4e7ac7b45d7  scripts/r72-outline-corrected/run-r72-outline.sh
1bed92048737a2194aad482e94985540d84ebd831e01d79b1728aeed62ad1060  scripts/r72-outline-corrected/verify-r72-outline-corrected.py
c42700fbbdcf4a03f1000abc1bcddbc30288d8ee85b68cd74be7eaa43e7abcfc  scripts/r72-outline-corrected/verify-r72-outline.py
b114a86cf8483177161cf686529b70b35026c0eeef1603a5512459adb7493dcc  scripts/r72-sdk-localworld-corrected/r72-localworld-corrected-proof.py
c507acd05c56c9ea7df381f071a7c6cb021d6fef2bd75ddaf49adecef6b1dec3  scripts/r72-world-sprite-subview-corrected/fixture-pins.sha256
b2b1d9cf6f06d471bcc446d170f374e087d6005f9eda941bd173d98152562e90  scripts/r72-world-sprite-subview-corrected/helper-pins.sha256
c8c990834439c3767bf842e0c17f16f62a70b9283e12c8f772631c9c1970e7cd  scripts/r72-world-sprite-subview-corrected/prior-old/debug/receipt.json
c8c990834439c3767bf842e0c17f16f62a70b9283e12c8f772631c9c1970e7cd  scripts/r72-world-sprite-subview-corrected/prior-old/release/receipt.json
de699fd7ebd5af240f99a489c9155d93c3984222f6ba9ba7743078bb20d42477  scripts/r72-world-sprite-subview-corrected/prior-provenance.json
b8d3dbadc6a3bec0302080eef821b72a27fd10ce59f2387a2b1377489fed4929  scripts/r72-world-sprite-subview-corrected/run-r72-world-sprite-subview-corrected.sh
abc10f5828af9521edd9e041f06fa76111bf1098da6476da6b7321b1b6de7755  scripts/r72-world-sprite-subview-corrected/run-r72-world-sprite-subview.sh
f3370f6eba93546a2bb310ee379008e601f48134150effcde60a1164a3383f3c  scripts/r72-world-sprite-subview-corrected/source-pins-old.sha256
3f891f991e8101953a56fadfa42c8eb1667c7a9171d45815d0bd21ef56b57a37  scripts/r72-world-sprite-subview-corrected/verify-r72-world-sprite-subview-corrected-join.py
88dea20e7d81904c175b72e99c0f9e432311dc2b92c2701663b2fc6a3d91bbf6  scripts/r72-world-sprite-subview-corrected/verify-r72-world-sprite-subview.py
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
