#!/usr/bin/env bash
# Root-owned hosted baseline only. Preserve old actual logs and exact guard receipts.
set -euo pipefail
E=$(realpath -m "${1:?new evidence directory}")
H=$(realpath "${2:-scripts}")
[[ ! -e "$E" ]]; mkdir -p "$E"
C=(cargo +1.101.0 test --locked --all-features)
exec_capture(){
    local name=$1 rc; shift
    if "$@" >"$E/$name.log" 2>&1; then rc=0; else rc=$?; fi
    printf '%s\n' "$rc" >"$E/$name.exit"
    printf 'R65_MTL_BASELINE_COMMAND %s exit=%s\n' "$name" "$rc"
}
classify(){
    local lane=$1 profile=$2 key="$1-$2" rc
    if python3 -B "$H/verify-r65-mtl-emissive-map.py" "$lane" "$E/$key.log" "$(cat "$E/$key.exit")" >"$E/$key-receipt.json" 2>"$E/$key-guard.stderr"; then rc=0; else rc=$?; fi
    printf '%s\n' "$rc" >"$E/$key-guard.exit"
}
# Freeze all two new fixtures and exact two retained R56 Kd fixtures.
exec_capture fixture-pins sha256sum -c - <<'PINS'
25beddc0e1358aa2327c59f10a282e288c9b64d64777bc03619cc73f58f3beb0  crates/tria-assets/tests/r65_mtl_emissive_map.rs
ccd858fc717eca1a1126cebb34e5a275e4543e035e5ee50caa5e978dae027885  crates/tria/tests/r65_mtl_emissive_map.rs
5e72e620de50e4fd5fded34009dd78ff38731f92a9f7f5a2aeb3b220c6bf1e02  crates/tria-assets/tests/r56_mtl_map_transform.rs
ce0695e5825f1453b5c0f026f3852897694319ae69b71eabbab37bdc234e9bbc  crates/tria/tests/r56_mtl_map_transform.rs
PINS
[[ $(cat "$E/fixture-pins.exit") == 0 ]]
for profile in debug release; do
    flags=(); [[ "$profile" != release ]] || flags=(--release)
    for lane in asset facade; do
        if [[ "$lane" == asset ]]; then pkg=tria-assets; else pkg=tria; fi
        exec_capture "$lane-$profile" "${C[@]}" "${flags[@]}" -p "$pkg" --test r65_mtl_emissive_map -- --nocapture --test-threads=1
        classify "$lane" "$profile"
        exec_capture "prior-$lane-$profile" "${C[@]}" "${flags[@]}" -p "$pkg" --test r56_mtl_map_transform -- --nocapture --test-threads=1
    done
done
# Fetch one immutable MIT official archive, never execute or extract unpinned data.
# Only these five necessary members are materialized; archive itself remains
# temporary, while complete provider and member pin receipts stay in evidence.
REF=$(mktemp -d "${RUNNER_TEMP:?}/r65-mtl-r188.XXXXXX")
exec_capture official-download curl --fail --silent --show-error --location 'https://registry.npmjs.org/three/-/three-0.188.0.tgz' -o "$REF/three.tgz"
[[ $(cat "$E/official-download.exit") == 0 ]]
exec_capture official-archive-pin bash -c 'set -e; test "$(wc -c < "$1")" = 4490394; printf "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9  %s\n" "$1" | sha256sum -c -' _ "$REF/three.tgz"
[[ $(cat "$E/official-archive-pin.exit") == 0 ]]
exec_capture official-extract tar -xzf "$REF/three.tgz" -C "$REF" package/examples/jsm/loaders/MTLLoader.js package/build/three.module.js package/build/three.core.js package/package.json package/LICENSE
[[ $(cat "$E/official-extract.exit") == 0 ]]
exec_capture official-members bash -c 'set -e; cd "$1"; test "$(find . -type f -printf "%P\n" | LC_ALL=C sort)" = "$(printf "%s\n" LICENSE build/three.core.js build/three.module.js examples/jsm/loaders/MTLLoader.js package.json | LC_ALL=C sort)"; test "$(wc -c < examples/jsm/loaders/MTLLoader.js)" = 11636; sha256sum -c -' _ "$REF/package" <<'PINS'
19ea5563d215d4b2bb4ac2f8d84a6f2cb208d0ef560c7c4946e09ac6c29a919e  examples/jsm/loaders/MTLLoader.js
39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d  build/three.module.js
d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7  build/three.core.js
6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196  package.json
8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc  LICENSE
PINS
[[ $(cat "$E/official-members.exit") == 0 ]]
exec_capture official-reference node "$H/r65-official-r188-mtl-emissive-map.mjs" "$REF/package" "$REF/three.tgz"
exec_capture joined python3 -B - "$E" <<'PY'
from pathlib import Path
import hashlib,json,re,sys
E=Path(sys.argv[1]); H=lambda b:hashlib.sha256(b).hexdigest(); D=lambda rows:H('\n'.join(sorted(rows)).encode())
expected={
 'asset':{'prior':7,'markers':38,'new':(1,6,35),'prior_names':[
  'ordinary_literal_map_names_and_untransformed_geometry_remain_exact',
  'complete_triplets_resolve_exact_literal_and_convert_bottom_left_uv',
  'short_and_unknown_options_keep_prior_omission_without_texture_requests',
  'malformed_complete_prefix_reports_mtl_line_before_image_request',
  'last_accepted_map_replaces_uv_transform_and_unknown_does_not_clear_it',
  'transformed_unresolved_image_retains_exact_external_uri',
  'transformed_map_debits_existing_entry_and_image_byte_budgets']},
 'facade':{'prior':2,'markers':6,'new':(2,1,3),'prior_names':[
  'independent_baked_ordinary_map_proves_texture_and_pixel_witness',
  'complete_mtl_options_match_independent_baked_uv_and_ordinary_glb_reimport']},
}
for n in ('fixture-pins','official-download','official-archive-pin','official-extract','official-members','official-reference'):
 assert (E/(n+'.exit')).read_bytes()==b'0\n',n
reference=json.loads((E/'official-reference.log').read_bytes());assert reference['classification']=='official_r188_scoped_mtl_emissive_reference' and reference['revision']=='188' and len(reference['cases'])==9
results={}
for lane,spec in expected.items():
 profiles={}
 for profile in ('debug','release'):
  key=f'{lane}-{profile}';prior=f'prior-{key}'
  assert (E/(key+'.exit')).read_bytes()==b'101\n'
  assert (E/(key+'-guard.exit')).read_bytes()==b'0\n'
  assert (E/(prior+'.exit')).read_bytes()==b'0\n'
  raw=(E/(key+'.log')).read_bytes(); receipt=json.loads((E/(key+'-receipt.json')).read_bytes())
  assert receipt['classification']=='confirmed_guarded_red' and receipt['lane']==lane and receipt['exit']==101 and receipt['raw_sha256']==H(raw) and receipt['raw_bytes']==len(raw)
  assert tuple(receipt[k] for k in ('passed','failed','markers'))==spec['new'] and receipt['tests']==sum(spec['new'][:2])
  old=(E/(prior+'.log')).read_bytes(); s=old.decode(); names=re.findall(r'(?m)^test ([a-z_]+) \.\.\. ',s)
  assert sorted(names)==sorted(spec['prior_names']) and len(names)==spec['prior']
  assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',s)==[('ok',str(spec['prior']),'0','0','0','0')]
  assert not re.search(r'(?m)^thread .*panicked at |^error(?:\[E\d+\])?:',s)
  markers=re.findall(r'R56 [^\r\n]+',s);assert len(markers)==spec['markers'],(key,len(markers))
  profiles[profile]={'raw_sha256':H(raw),'guard_rows':receipt['rows'],'guard_marker_sha':receipt['marker_sha_no_lf'],'prior_log_sha256':H(old),'prior_markers':sorted(markers),'prior_marker_sha':D(markers),'prior_passed':spec['prior']}
 assert profiles['debug']['guard_rows']==profiles['release']['guard_rows']
 assert profiles['debug']['prior_markers']==profiles['release']['prior_markers']
 results[lane]=profiles
print(json.dumps({'classification':'all_r65_mtl_guarded_old_and_retained_r56_actual_controls','official_reference_sha256':H((E/'official-reference.log').read_bytes()),'results':results},sort_keys=True,indent=2))
PY
[[ $(cat "$E/joined.exit") == 0 ]] || { cat "$E/joined.log" >&2; exit 1; }
