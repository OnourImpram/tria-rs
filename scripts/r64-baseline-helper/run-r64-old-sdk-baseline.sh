#!/usr/bin/env bash
# Helper-only draft; not a tracked product source. Run only after root approval.
# Usage: run-r64-old-sdk-baseline.sh SOURCE_REPO EXPECTED_COMBINED_TREE ACCEPTED_TGZ ACCEPTED_REPORT PINNED_TSC_BIN FRESH_EVIDENCE_DIR
set -euo pipefail
[[ $# == 6 ]]
repo=$(realpath "$1")
tree=$2
archive=$(realpath "$3")
report=$(realpath "$4")
tsc=$(realpath "$5")
out=$(realpath -m "$6")
base=0ee78676809bbe507e9ff48d6924e01a017a0df1
[[ $(git -C "$repo" rev-parse HEAD^{tree}) == "$tree" ]]
[[ $(git -C "$repo" rev-parse "$base^{tree}") == f948f958f91e5d276e5efb52dd2dd5108f98a4da ]]
# Other test-only lanes may add native compile fixtures. The old SDK source and
# its genuine accepted raw modules must remain exact, not a new binding claim.
git -C "$repo" diff --quiet "$base" HEAD -- packages/tria-web/src packages/tria-web/wasm packages/tria-web/README.md packages/tria-web/package.json packages/tria-web/package-lock.json
git -C "$repo" diff --quiet HEAD -- packages/tria-web/src packages/tria-web/wasm packages/tria-web/README.md packages/tria-web/package.json packages/tria-web/package-lock.json packages/tria-web/test/r64-transform-snapshot.test.mjs packages/tria-web/test/r64-transform-snapshot.types.ts scripts/verify-r64-transform-snapshot.py
[[ $(node "$tsc" --version) == 'Version 6.0.2' ]]
[[ $(node --version) == v24.* ]]
[[ ! -e "$out" ]]
mkdir -p "$out/consumer"
printf '%s\n' "$(git -C "$repo" rev-parse HEAD)" "$tree" "$base" > "$out/source-pin.txt"
{ node --version; npm --version; node "$tsc" --version; } > "$out/actual-toolchain.txt"
source_test="$repo/packages/tria-web/test/r64-transform-snapshot.test.mjs"
type_test="$repo/packages/tria-web/test/r64-transform-snapshot.types.ts"
guard="$repo/scripts/verify-r64-transform-snapshot.py"
printf '%s  %s\n' 3295c2c4fbe3d679d4e6ef5a65d7ce5a05e91f8d4651fca948ba84f85ad8e3ce "$source_test" 61b560f31dd82227b931f2fbf6624a2b4d50480314457294278be89e77762ced "$type_test" 667fbf350374946adf2e8a8aa4b863795110e2b3961c8cdc35afdef28e5d8e09 "$guard" 3e96278d2f090bb0461a40bc0e5b7f0992965e793c53e62d84782961705820d0 "$archive" 70e88b800e12cb951c588f57e7b532959b9ee3d1ccc2afb387289207364d1e5e "$report" | sha256sum -c -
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
assert archive.stat().st_size==2696769 and r['archiveBytes']==2696769
assert h(archive.read_bytes())==r['archiveSha256']=='3e96278d2f090bb0461a40bc0e5b7f0992965e793c53e62d84782961705820d0'
assert h(report.read_bytes())=='70e88b800e12cb951c588f57e7b532959b9ee3d1ccc2afb387289207364d1e5e'
assert len(r['files'])==70 and r['unpackedBytes']==8335542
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
assert installed==actual and sum(row['bytes'] for row in installed)==8335542
target.write_text(json.dumps(installed,sort_keys=True,separators=(',',':'))+'\n')
PY
}
verify_package "$out/package-before.json"
python - "$source_test" "$consumer/r64-transform-snapshot.test.mjs" <<'PY'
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
assert restored==source and len(installed)==14459
assert hashlib.sha256(installed).hexdigest()=='7d6318c2e0fdcd3ec2c854939cde4c78bccabb9024395c10e5926b8db41361b7'
q.write_bytes(installed)
PY
cp "$type_test" "$consumer/r64-transform-snapshot.types.ts"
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
(cd "$repo/packages/tria-web" && run_captured source node --test --test-reporter=tap test/r64-transform-snapshot.test.mjs)
(cd "$consumer" && run_captured installed node --test --test-reporter=tap r64-transform-snapshot.test.mjs)
for resolution in Bundler NodeNext; do
  module=ESNext
  if [[ "$resolution" == NodeNext ]];then module=NodeNext;fi
  python - "$consumer/tsconfig.$resolution.json" "$module" "$resolution" <<'PY'
from pathlib import Path
import json,sys
path,module,resolution=sys.argv[1:]
Path(path).write_text(json.dumps({'compilerOptions':{'target':'ES2022','module':module,'moduleResolution':resolution,
    'lib':['ES2022','DOM'],'strict':True,'skipLibCheck':False,'noEmit':True,'types':[]},'files':['r64-transform-snapshot.types.ts']})+'\n')
PY
  (cd "$consumer" && run_captured "types-$resolution" node "$tsc" --pretty false --project "tsconfig.$resolution.json")
done
verify_package "$out/package-after.json"
cmp "$out/package-before.json" "$out/package-after.json"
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
assert source['positive']==installed['positive']==2 and source['guardedRed']==installed['guardedRed']==6
assert source['witnesses']==installed['witnesses']
ts=[get('types-'+mode+'.receipt.json') for mode in ('Bundler','NodeNext')]
assert all(x['classification']=='confirmed_guarded_red' and len(x['diagnostics'])==4 for x in ts)
assert ts[0]['diagnostics']==ts[1]['diagnostics']
before=(p/'package-before.json').read_bytes();after=(p/'package-after.json').read_bytes();assert before==after
result={'scope':'R64 genuine prior accepted actual WASM snapshot overload old baseline; no new native build',
        'sourceAndInstalledWitnessesExact':True,'sourceTests':8,'installedTests':8,
        'positiveEach':2,'guardedRedEach':6,'tsDiagnosticsEach':4,'strictTypeModes':['Bundler','NodeNext'],
        'sameArchiveAll70BeforeAfter':True,'inventorySha256':hashlib.sha256(before).hexdigest()}
(p/'joined-old.receipt.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
PY
