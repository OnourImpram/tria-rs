#!/usr/bin/env bash
# Helper-only draft; not a tracked product source. Run only after root approval.
# Usage: run-r65-old-sdk-baseline.sh SOURCE_REPO EXPECTED_COMBINED_TREE ACCEPTED_TGZ ACCEPTED_REPORT PINNED_TSC_BIN FRESH_EVIDENCE_DIR
# ACCEPTED_TGZ and ACCEPTED_REPORT MUST come from the immutable actual
# R64 run51903659718/job160472713768/artifact17894917364 (r64-combined-fresh-web,
# helper996cf4e54cfc0794c187cfde3dbbf05903014353). Original ZIP 5319841 bytes
# SHA256 a766b4493e7909d8c10a9dfd2bbc9b487f2bc7570e1133b54f67bccec9ab0621.
# Official actions/download-artifact cross-run extraction must pin artifact ID/run.
# Native healthy control and missing-method compile-only lanes use exact local
# locked Cargo on a temporary hosted test-only checkout; no WASM regeneration.
set -euo pipefail
[[ $# == 6 ]]
repo=$(realpath "$1")
tree=$2
archive=$(realpath "$3")
report=$(realpath "$4")
tsc=$(realpath "$5")
out=$(realpath -m "$6")
base=22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b
[[ $(git -C "$repo" rev-parse HEAD^{tree}) == "$tree" ]]
[[ $(git -C "$repo" rev-parse "$base^{tree}") == 932a4155d861d4b64e1c8369b5b5869dfced3be6 ]]
# Other test-only lanes may add native compile fixtures. The old SDK source and
# its genuine accepted raw modules must remain exact, not a new binding claim.
git -C "$repo" diff --quiet "$base" HEAD -- packages/tria-web/src packages/tria-web/wasm packages/tria-web/README.md packages/tria-web/package.json packages/tria-web/package-lock.json
git -C "$repo" diff --quiet HEAD -- packages/tria-web/src packages/tria-web/wasm packages/tria-web/README.md packages/tria-web/package.json packages/tria-web/package-lock.json packages/tria-web/test/r65-texture-clone.test.mjs packages/tria-web/test/r65-texture-clone.types.ts scripts/verify-r65-texture-clone.py
[[ $(node "$tsc" --version) == 'Version 6.0.2' ]]
[[ $(node --version) == 'v24.22.3' ]]
[[ $(npm --version) == '11.19.1' ]]
[[ $(rustc --version) == 'rustc 1.101.0 '* ]]
[[ $(cargo --version) == 'cargo 1.101.0 '* ]]
git -C "$repo" diff --quiet HEAD -- crates/tria-wasm/src/textures.rs crates/tria-wasm/src/textures/r65_clone_controls.rs crates/tria-wasm/src/textures/r65_clone_tests.rs

[[ ! -e "$out" ]]
mkdir -p "$out/consumer"
printf '%s\n' "$(git -C "$repo" rev-parse HEAD)" "$tree" "$base" > "$out/source-pin.txt"
{ node --version; npm --version; node "$tsc" --version; rustc --version; cargo --version; } > "$out/actual-toolchain.txt"
source_test="$repo/packages/tria-web/test/r65-texture-clone.test.mjs"
type_test="$repo/packages/tria-web/test/r65-texture-clone.types.ts"
guard="$repo/scripts/verify-r65-texture-clone.py"
printf '%s  %s\n' cee9be1d9355715f407983d7b610025feaca8544271a59c3083734c88091ed2b "$source_test" b99d2c9bb6bf4e40b9da21c4fd7ef849c8d131e6a3c14ed8689949fef5cd5769 "$type_test" 0d3de1bf32394905c9d72e435d8cb340f1fb3cd1314e955295df08177dd642db "$guard" bcb4eadb3dad589be1cf5f2f1966fac614732363a397b032157fabd494da19ed "$archive" 8914cd0e0aabc30068445b411586c600bc085f58825fdf641abe141e82639cbd "$report" | sha256sum -c -
consumer="$out/consumer"
printf '{"private":true,"type":"module"}\n' > "$consumer/package.json"
# One actual local archive installation, no registry or dependency fallback.
(cd "$consumer" && npm install --offline --ignore-scripts --no-audit --no-fund --no-package-lock "$archive") > "$out/install.log" 2> "$out/install.stderr"
verify_package(){
  python - "$archive" "$report" "$consumer/node_modules/@tria-rs/web" "$1" <<'PY'
from pathlib import Path, PurePosixPath
import sys, json, hashlib, tarfile
archive,report,package,target=map(Path,sys.argv[1:])
h=lambda b:hashlib.sha256(b).hexdigest()
def info(path,b):return {'path':path,'bytes':len(b),'sha256':h(b)}
r=json.loads(report.read_bytes())
assert archive.stat().st_size==2708486 and r['archiveBytes']==2708486
assert h(archive.read_bytes())==r['archiveSha256']=='bcb4eadb3dad589be1cf5f2f1966fac614732363a397b032157fabd494da19ed'
assert h(report.read_bytes())=='8914cd0e0aabc30068445b411586c600bc085f58825fdf641abe141e82639cbd'
assert len(r['files'])==70 and r['unpackedBytes']==8369927
actual=[]
with tarfile.open(archive,'r:gz') as t:
    for m in t:
        assert m.isfile() and m.name.startswith('package/')
        p=m.name[len('package/'):]
        assert p and '..' not in PurePosixPath(p).parts and not p.startswith('/')
        actual.append(info(p,t.extractfile(m).read()))
actual.sort(key=lambda x:x['path'])
assert actual==r['files'] and len({i['path'] for i in actual})==70
assert package.is_dir() and not package.is_symlink()
installed=[]
for p in sorted(package.rglob('*')):
    assert not p.is_symlink()
    if p.is_dir():continue
    assert p.is_file()
    installed.append(info(p.relative_to(package).as_posix(),p.read_bytes()))
installed.sort(key=lambda row:row['path'])
assert installed==actual and sum(row['bytes'] for row in installed)==8369927
assert h(json.dumps([[r['path'],r['sha256']] for r in installed],separators=(',',':')).encode())=='6798c076602e5a504ec7bbacaba58916c52b660ba6d03322152b5e8b0fca45c7'
target.write_text(json.dumps(installed,sort_keys=True,separators=(',',':'))+'\n')
PY
}
verify_package "$out/package-before.json"
python - "$source_test" "$consumer/r65-texture-clone.test.mjs" <<'PY'
from pathlib import Path
import sys,hashlib
p,q=map(Path,sys.argv[1:])
source=p.read_bytes();installed=source
reps=(
 (b'"../src/index.ts"',b'"@tria-rs/web"'),
 (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
 (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
 (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
 (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
 (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
)
for a,b in reps:
    assert installed.count(a)==1 and installed.count(b)==0
    installed=installed.replace(a,b)
restored=installed
for a,b in reversed(reps):
    assert restored.count(b)==1
    restored=restored.replace(b,a)
assert restored==source and len(installed)==24706
assert hashlib.sha256(installed).hexdigest()=='d86526b1e3cef51b0912e48f86f4fcc133f9d04294113cd80fd137dc9976ae61'
q.write_bytes(installed)
PY
cp "$type_test" "$consumer/r65-texture-clone.types.ts"
run_captured(){
  local name=$1;shift
  local rc
  if "$@" > "$out/$name.log" 2> "$out/$name.stderr";then rc=0;else rc=$?;fi
  printf '%s\n' "$rc" > "$out/$name.exit"
}
classify(){
  local kind=$1 name=$2
  python -B "$guard" --kind "$kind" --mode red --log "$out/$name.log" --stderr "$out/$name.stderr" --exit "$out/$name.exit" --receipt "$out/$name.receipt.json"
}
# Execute all four actual lanes before classifying any one, so later raw is
# retained even if the first fixture shows a setup/parser problem.
(cd "$repo/packages/tria-web" && run_captured source node --test --test-reporter=tap test/r65-texture-clone.test.mjs)
(cd "$consumer" && run_captured installed node --test --test-reporter=tap r65-texture-clone.test.mjs)
for resolution in Bundler NodeNext; do
  module=ESNext
  if [[ "$resolution" == NodeNext ]];then module=NodeNext;fi
  python - "$consumer/tsconfig.$resolution.json" "$module" "$resolution" <<'PY'
from pathlib import Path
import json,sys
path,module,resolution=sys.argv[1:]
Path(path).write_text(json.dumps({'compilerOptions':{'target':'ES2022','module':module,'moduleResolution':resolution,
    'lib':['ES2022','DOM'],'strict':True,'skipLibCheck':False,'noEmit':True,'types':[]},'files':['r65-texture-clone.types.ts']})+'\n')
PY
  (cd "$consumer" && run_captured "types-$resolution" node "$tsc" --pretty false --project "tsconfig.$resolution.json")
done
verify_package "$out/package-after.json"
cmp "$out/package-before.json" "$out/package-after.json"
# Exact native test-only source and inverse. Old healthy controls compiled from
# the same test-only commit with ONLY the final missing-method module inclusion
# removed; restore byte-exact source before all negative compiles. No tests
# are skipped from the full negative source: it deliberately cannot compile.
native="$repo/crates/tria-wasm"
wrapper="$native/src/textures.rs"
printf '%s  %s\n' 47637361d2658c8785afa9b6f5a2af12547256bd72c7d32b7272f59c7546f52e "$wrapper" 9dc7ab87782e4dfa5cad1138470438898518d39f948eb62eac8e8a6702c367e3 "$native/src/textures/r65_clone_controls.rs" 401ea075ecd3c85455664067dfb08a200c7a0e38304e0cb67fb941dc610b4bbc "$native/src/textures/r65_clone_tests.rs" | sha256sum -c -
cp "$wrapper" "$out/native-wrapper-full.rs"
restore_native() { cp "$out/native-wrapper-full.rs" "$wrapper"; }
trap restore_native EXIT
python - "$wrapper" "$out/native-wrapper-full.rs" "$out/native-wrapper-control.rs" <<'PY_NATIVE'
from pathlib import Path
import sys,hashlib
wrapper,full,control=map(Path,sys.argv[1:])
raw=full.read_bytes();target=b"#[cfg(test)]\nmod r65_clone_tests;\n"
assert raw.count(target)==1 and raw.endswith(target) and wrapper.read_bytes()==raw
before=raw[:-len(target)];assert before+target==raw
wrapper.write_bytes(before);control.write_bytes(before)
print("exact inverse control projection",hashlib.sha256(before).hexdigest())
PY_NATIVE
for profile in debug release; do
  profile_flags=()
  [[ "$profile" != release ]] || profile_flags=(--release)
  for feature in base assets; do
    feature_flags=()
    [[ "$feature" != assets ]] || feature_flags=(--features assets)
    (cd "$repo" && run_captured "native-healthy-$profile-$feature" cargo test --locked --manifest-path "$native/Cargo.toml" --no-default-features "${feature_flags[@]}" "${profile_flags[@]}" --lib r65_texture_clone_legacy_controls -- --nocapture)
  done
done
restore_native
trap - EXIT
cmp "$wrapper" "$out/native-wrapper-full.rs"
git -C "$repo" diff --quiet HEAD -- crates/tria-wasm/src/textures.rs
for profile in debug release; do
  profile_flags=()
  [[ "$profile" != release ]] || profile_flags=(--release)
  for feature in base assets; do
    feature_flags=()
    [[ "$feature" != assets ]] || feature_flags=(--features assets)
    (cd "$repo" && run_captured "native-compile-$profile-$feature" cargo test --locked --manifest-path "$native/Cargo.toml" --no-default-features "${feature_flags[@]}" "${profile_flags[@]}" --lib --no-run --message-format=json)
  done
done
# Classify all actual lanes after collecting each raw stdout/stderr/exit.
for profile in debug release; do
  for feature in base assets; do
    classify native-host "native-healthy-$profile-$feature"
    classify native-compile "native-compile-$profile-$feature"
  done
done
classify node source
classify node installed
classify types types-Bundler
classify types types-NodeNext
python - "$out" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1]);get=lambda n:json.loads((p/n).read_bytes())
source=get('source.receipt.json');installed=get('installed.receipt.json')
assert source['classification']==installed['classification']=='confirmed_guarded_red'
assert source['positive']==installed['positive']==4 and source['guardedRed']==installed['guardedRed']==6
assert source['witnesses']==installed['witnesses']
ts=[get('types-'+mode+'.receipt.json') for mode in ('Bundler','NodeNext')]
assert all(x['classification']=='confirmed_guarded_red' and len(x['diagnostics'])==2 for x in ts)
assert ts[0]['diagnostics']==ts[1]['diagnostics']
before=(p/'package-before.json').read_bytes();after=(p/'package-after.json').read_bytes();assert before==after
native=[(get('native-healthy-'+profile+'-'+feature+'.receipt.json'),get('native-compile-'+profile+'-'+feature+'.receipt.json')) for profile in ('debug','release') for feature in ('base','assets')]
assert all(h['classification']=='old_healthy_control' and h['passed']==1 and c['classification']=='confirmed_guarded_red' and c['diagnostic']['code']=='E0599' and c['diagnostic']['line']==6 for h,c in native)
result={'scope':'R65 actual unchanged accepted WASM decoded texture clone old baseline and native host/compile-negative controls; no WASM regeneration',
        'sourceAndInstalledWitnessesExact':True, 'sourceTests':10,'installedTests':10,
         'positiveEach':4,'guardedRedEach':6,'tsDiagnosticsEach':2,'strictTypeModes':['Bundler','NodeNext'],
        'nativeHealthyProfiles':4,'nativeMissingCompileProfiles':4,'nativeHealthyTestsEach':1,'nativeMissingDiagnosticEach':1,'sameArchiveAll70BeforeAfter':True,'inventorySha256':hashlib.sha256(before).hexdigest()}
(p/'joined-old.receipt.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
PY
