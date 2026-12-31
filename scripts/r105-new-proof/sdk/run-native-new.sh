#!/usr/bin/env bash
# R105 NEW direct native unit gate; preserve both actual profiles before validating.
set -euo pipefail
test "$#" = 2
L="$(realpath "$1")"; E="$(realpath -m "$2")"
test ! -e "$E"; mkdir -p "$E"
cd "$L"
test "$(git rev-parse HEAD^)" = e962137a1b61ae4a4b923966d8e082dcef0f54ac
test "$(git rev-parse HEAD^{tree})" = c09f3bb8583a0afd4a2a1e1d1fee17491ec235a8
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^ HEAD^{tree} HEAD^^{tree} > "$E/origin.txt"
git diff --name-status HEAD^ HEAD >> "$E/origin.txt"
cat > "$E/source-pins.sha256" <<'EOF'
22f40a94d5c3eaf4f048e21ce2f7b2e5f2f5bdb5cc7bfb4cf2909af0af8c99dc  crates/tria-wasm/src/graph.rs
7b6b1c03d241676d988bf751336298babe9fd69d717431e425732c06e6fe8992  crates/tria-wasm/src/graph/r105_node_direction_tests.rs
e52eefbafc004924fa922a7dbec3516531a0f9a39e798558985a5c235d5324e2  packages/tria-web/src/engine.ts
EOF
sha256sum --strict -c "$E/source-pins.sha256"
rustc --version > "$E/rustc.stdout"; cargo --version > "$E/cargo.stdout"
grep -q '^rustc 1\.101\.0 ' "$E/rustc.stdout"; grep -q '^cargo 1\.101\.0 ' "$E/cargo.stdout"
for profile in debug release; do
  extra=(); if [[ "$profile" = release ]]; then extra=(--release); fi
  args=(cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml -p tria-wasm --lib "${extra[@]}" r105_node_direction_native_ -- --nocapture --test-threads=1)
  printf '%q ' "${args[@]}" > "$E/$profile.argv"; printf '\n' >> "$E/$profile.argv"
  code=0; "${args[@]}" > "$E/$profile.stdout" 2> "$E/$profile.stderr" || code=$?
  printf '%s\n' "$code" > "$E/$profile.exit"
  cat "$E/$profile.stdout"
  if [[ "$code" != 0 ]]; then cat "$E/$profile.stderr" >&2; fi
done
python3 -B - "$E" <<'PY'
import hashlib, json, re, sys
from pathlib import Path
e=Path(sys.argv[1])
names=[
 'r105_node_direction_native_extremes_and_singular_forward',
 'r105_node_direction_native_fail_closed_invalid_world',
 'r105_node_direction_native_hierarchy_and_owned_result',
]
markers=[
 'extreme_inputs=3 large_translation=true point_loss=true singular_nonzero=true collapsed_zero_denied=true singular_inverse_denied=true subnormal_product=true inverse_unrepresentable=true unchanged=true',
 'invalid_inputs=16 retired_missing=4 invalid_world=2 unchanged=true complete_frame=true',
 'hierarchy=3 inverse_oracles=2 live_scale=true translation_independent=true normal_distinct=true id_zero=true owned=true unchanged=true complete_frame=true',
]
rows={}
for p in ('debug','release'):
 out=(e/(p+'.stdout')).read_text(); err=(e/(p+'.stderr')).read_text()
 assert (e/(p+'.exit')).read_text()=='0\n',p
 assert len(re.findall(r'^running 3 tests$',out,re.M))==1,p
 assert re.findall(r'^test graph::r105_node_direction_tests::(r105_node_direction_native_\w+) \.\.\.',out,re.M)==names,p
 assert re.findall(r'R105_NODE_DIRECTION_NATIVE ([^\n]+)',out)==markers,p
 assert len(re.findall(r'^test result: ok\. 3 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in .+$',out,re.M))==1,p
 assert len(re.findall(r'^test result:',out,re.M))==1,p
 assert not re.search(r'^error(?:\[|:)',err,re.M),p
 rows[p]={'exit':0,'tests':names,'markers':markers,'stdoutSha':hashlib.sha256(out.encode()).hexdigest(),'stderrSha':hashlib.sha256(err.encode()).hexdigest()}
(e/'native-receipt.json').write_text(json.dumps(rows,indent=2,sort_keys=True)+'\n')
print('R105_NEW_SDK_NATIVE_HARD_PASS debug_and_release exact_three_named_cases')
PY
sha256sum --strict -c "$E/source-pins.sha256"
test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS)
