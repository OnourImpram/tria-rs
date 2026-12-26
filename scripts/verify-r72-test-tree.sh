#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = 0a507219d79b7b5b16eea2b588d21fd1165615c2
test "$(git rev-parse 'HEAD~1^{tree}')" = c75ba58e6e47a09d49b376b093afcbae6341f95e
test "$(git rev-parse HEAD~2)" = 041c4a354b95fb56969fc8fb5ebc4992c8689754
test "$(git rev-parse 'HEAD~2^{tree}')" = 29e5caf04d22921650b47f0b8840fa7924159c11
test "$(git rev-parse HEAD~3)" = ae342d6f644eae3ef43e2767bb369f26e3e54556
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - <<'PYGUARD'
import subprocess
a=subprocess.check_output(['git','diff','--name-status','HEAD^','HEAD']).decode().splitlines()
assert a==['M\t.github/workflows/ci.yml', 'A\tscripts/r72-first-local-glb-old/origin.json', 'A\tscripts/r72-first-local-glb-old/verify-old.py', 'A\tscripts/r72-indexed-tga-old/extract-r72-r188-tga.py', 'A\tscripts/r72-indexed-tga-old/helper-pins.sha256', 'A\tscripts/r72-indexed-tga-old/run-r72-indexed-tga.sh', 'A\tscripts/r72-indexed-tga-old/source-pins.sha256', 'A\tscripts/r72-indexed-tga-old/verify-r72-indexed-tga.py', 'A\tscripts/r72-indexed-tga-old/verify-r72-official-r188-tga.mjs', 'A\tscripts/r72-indexed-tga-old/verify-r72-retained-tga.py', 'A\tscripts/r72-indexed-tga-old/wire-oracle.json', 'A\tscripts/r72-indexed-tga-old/wire_oracle.py', 'A\tscripts/r72-mask-alpha-order-old/run-lane.sh', 'A\tscripts/r72-mask-alpha-order-old/self-test-verifier.py', 'A\tscripts/r72-mask-alpha-order-old/source-and-helper.paths', 'A\tscripts/r72-mask-alpha-order-old/source-and-helper.sha256', 'A\tscripts/r72-mask-alpha-order-old/verify-old-manifest.py', 'A\tscripts/r72-mask-alpha-order-old/verify-r72-mask-alpha-order.py', 'A\tscripts/r72-outline-old/outline-oracle.py', 'A\tscripts/r72-outline-old/run-r72-outline.sh', 'A\tscripts/r72-outline-old/verify-r72-outline.py', 'A\tscripts/r72-sdk-localworld-old/r72-sdk-old-baseline.py', 'A\tscripts/r72-world-sprite-subview-old/fixture-pins.sha256', 'A\tscripts/r72-world-sprite-subview-old/helper-pins.sha256', 'A\tscripts/r72-world-sprite-subview-old/run-r72-world-sprite-subview.sh', 'A\tscripts/r72-world-sprite-subview-old/source-pins-old.sha256', 'A\tscripts/r72-world-sprite-subview-old/verify-r72-world-sprite-subview.py', 'A\tscripts/verify-r72-test-tree.sh'],a
PYGUARD
sha256sum -c <<'PIN'
db1c86d89dbb2fbb55dc7401cf235ec578a02c96d97720f4824a066d89e068a1  scripts/r72-first-local-glb-old/origin.json
1708bc98714d91a3fed7ea894bb3b11a8d728ca2c43bbbdc3dbc2f727ae4aac3  scripts/r72-first-local-glb-old/verify-old.py
ec8ebcff3771384067213e57a83b3f1028de878f9680f57e2b2b47ec2ffa3b99  scripts/r72-indexed-tga-old/extract-r72-r188-tga.py
8b682f7de481574f0016c72ff54e6d608d597359fef80667942abec1244c4798  scripts/r72-indexed-tga-old/helper-pins.sha256
6a3959dd63d9b63e65fd51029015727b9b842b9164bd41e1fed65c8c1221e34d  scripts/r72-indexed-tga-old/run-r72-indexed-tga.sh
c075fc337ec067001a9abe859ec5d4ec636c0accbb2f1292d7158944d756ee83  scripts/r72-indexed-tga-old/source-pins.sha256
036c6705f4d618a1ebb0f3c60285db7e2add2d7a04832f3cada46d0af972d2c3  scripts/r72-indexed-tga-old/verify-r72-indexed-tga.py
75e39bf1a000445200264cd54f4de8621409a8659516191f56686c828f9d5c0f  scripts/r72-indexed-tga-old/verify-r72-official-r188-tga.mjs
3cad4396278fe71ee78ea43da7825dcdac9054deeca4489c61a020267be2ac6c  scripts/r72-indexed-tga-old/verify-r72-retained-tga.py
057f30932f5bd2c7ebf0121a54cba94377fa9b6f7bc43e93aefb19ebf26653c4  scripts/r72-indexed-tga-old/wire-oracle.json
b3d468a3db7ae78d798dbf4eb39c3402d042ff64b49cd94fcf41f36447f844cc  scripts/r72-indexed-tga-old/wire_oracle.py
9a0e6c98349d9ce9fb7ee3d21ecd80a048c6eef5c0ab555f4d59bbd0d6adf4fe  scripts/r72-mask-alpha-order-old/run-lane.sh
371b6593a6ceef60e1e238549bf932c30ee4524d4ff59898cc9398978df2f393  scripts/r72-mask-alpha-order-old/self-test-verifier.py
d997231fb33a9be1b31d671e226c13a7253bd1917cc5b0db8a9adb1a24316107  scripts/r72-mask-alpha-order-old/source-and-helper.paths
e7691e40ee90b0ca8a3dd803fc8dd6d46f7521bac915115be1c54b0da1ac7592  scripts/r72-mask-alpha-order-old/source-and-helper.sha256
e5043631dcf4690089834268650735f31368dfcb3b3960f5baf50ffdac870032  scripts/r72-mask-alpha-order-old/verify-old-manifest.py
7183f0b1f44cad2561f90d8cc3c1c14217615641ac34441fcdecd1372b424c83  scripts/r72-mask-alpha-order-old/verify-r72-mask-alpha-order.py
701a42f2221c32e691d5c123082ddba0ea957ef681b5794b370d4552d1435bfe  scripts/r72-outline-old/outline-oracle.py
4f8befc74c957424fc7638ef29d6e8c3bcaa8dcadca1db15b54ad4e7ac7b45d7  scripts/r72-outline-old/run-r72-outline.sh
c42700fbbdcf4a03f1000abc1bcddbc30288d8ee85b68cd74be7eaa43e7abcfc  scripts/r72-outline-old/verify-r72-outline.py
d43177a9ce33e465d73174ca2498bcdcf789c9c841f2f56141b0168da7f1e7e7  scripts/r72-sdk-localworld-old/r72-sdk-old-baseline.py
1c3aeabbe2f4d7e4e4bcd0e779c59581072167d70dae7312f3616c25cdc433ea  scripts/r72-world-sprite-subview-old/fixture-pins.sha256
1ec9a4550ca683cd2aa469425b973811c491777a353ed8027556c0eb0ca81b12  scripts/r72-world-sprite-subview-old/helper-pins.sha256
abc10f5828af9521edd9e041f06fa76111bf1098da6476da6b7321b1b6de7755  scripts/r72-world-sprite-subview-old/run-r72-world-sprite-subview.sh
f3370f6eba93546a2bb310ee379008e601f48134150effcde60a1164a3383f3c  scripts/r72-world-sprite-subview-old/source-pins-old.sha256
88dea20e7d81904c175b72e99c0f9e432311dc2b92c2701663b2fc6a3d91bbf6  scripts/r72-world-sprite-subview-old/verify-r72-world-sprite-subview.py
PIN
printf 'exact R72 test-only and all helper bytes verified on %s\n' "$GITHUB_SHA"
