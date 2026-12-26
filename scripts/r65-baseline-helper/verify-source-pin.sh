#!/usr/bin/env bash
set -euo pipefail
base=22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b
src=b46e34af1b4206fe902ed731c4e2dd95e547bcfe
[[ $(git rev-parse HEAD) = "$GITHUB_SHA" && $(git rev-parse HEAD^) = "$src" ]]
[[ $(git rev-parse "$src^{tree}") = 703ee8364758c9ecbaeed26d8e19ea0c5fea0182 ]]
[[ $(git rev-parse "$src^") = "$base" && $(git rev-parse "$base^{tree}") = 932a4155d861d4b64e1c8369b5b5869dfced3be6 ]]
[[ -z $(git status --porcelain --untracked-files=no) ]]
python3 - <<'PY'
import subprocess
G=lambda *a:subprocess.check_output(['git',*a]).decode().splitlines()
base='22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b'; src='b46e34af1b4206fe902ed731c4e2dd95e547bcfe'
expected={
'A\tcrates/tria-assets/tests/r65_mtl_emissive_map.rs',
'A\tcrates/tria-physics/tests/r65_ordered_raycast_desired.rs',
'A\tcrates/tria-physics/tests/r65_ordered_raycast_legacy.rs',
'A\tcrates/tria-physics/tests/r65_ordered_raycast_support/mod.rs',
'M\tcrates/tria-wasm/src/textures.rs',
'A\tcrates/tria-wasm/src/textures/r65_clone_controls.rs',
'A\tcrates/tria-wasm/src/textures/r65_clone_tests.rs',
'A\tcrates/tria-wgpu/tests/r65_cluster_jitter.rs',
'A\tcrates/tria/tests/r65_mtl_emissive_map.rs',
'A\tpackages/tria-web/test/r65-texture-clone.test.mjs',
'A\tpackages/tria-web/test/r65-texture-clone.types.ts',
'A\tscripts/r65-studio-notice/notice-browser.cjs',
'A\tscripts/r65-studio-notice/verify-notice.py',
'A\tscripts/r65-studio-skip/skip-browser.cjs',
'A\tscripts/r65-studio-skip/verify-skip.py',
'A\tscripts/verify-r65-texture-clone.py'}
a=G('diff','--name-status',base,src)
assert len(a)==16 and set(a)==expected,a
p='crates/tria-wasm/src/textures.rs'
get=lambda ref:subprocess.check_output(['git','show',ref+':'+p])
old=get(base); new=get(src)
assert new==old+b'\n#[cfg(test)]\nmod r65_clone_controls;\n#[cfg(test)]\nmod r65_clone_tests;\n'
b=G('diff','--name-status',src,'HEAD')
assert len(b)==12 and all(x=='M\t.github/workflows/ci.yml' or x=='A\t.github/workflows/r65-test-only.yml' or x.startswith('A\tscripts/r65-baseline-helper/') for x in b),b
PY
printf 'R65 baseline accepted=%s test_source=%s test_tree=%s helper=%s helper_tree=%s\n' "$base" "$src" "$(git rev-parse "$src^{tree}")" "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})"
