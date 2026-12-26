#!/usr/bin/env bash
set -euo pipefail
P=4c54263a9705bcf60e897881162e5fdd80475183
T=f0e9cacd9f126ae9a4d2767af2beaa27f6627abd
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$T"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(git rev-parse "$P:crates/tria/tests/inspect_oracle.rs")" = 922e41e6323c8a38e3a227b2ff4404a39e51ddde
printf '%s  %s\n' '0d2e1a66aa3f1d8358e246cd220031d64daae78b9ea625762a1fce0ccce92971' crates/tria/src/inspect.rs | sha256sum -c -
python3 -B - <<'PY'
import subprocess
assert set(subprocess.check_output(['git','diff','--name-status','fc26e3abacc2515e476b041dee568710e8231e1b','HEAD^']).decode().splitlines())=={'M\tapps/studio/index.html','M\tcrates/tria/src/inspect.rs'}
assert set(subprocess.check_output(['git','diff','--name-status','HEAD^','HEAD']).decode().splitlines())=={'M\t.github/workflows/ci.yml','A\tscripts/r68-v3-native-host/lineage.sh','A\tscripts/r68-v3-native-host/run-workspace.sh'}
PY
git log -2 --format='%H %T %P'
