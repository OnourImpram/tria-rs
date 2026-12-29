#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1
test "$#" = 3
R="$1"; E="$2"; P="$3"; cd "$R"
B="$E/studio-pages.build.json"
test ! -e "$E"; test ! -e "$P"; mkdir -p "$E"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$E/runner.exit"
  if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then
    rc=1
    printf '1\n' > "$E/runner.exit"
  fi
  exit "$rc"
}
trap finish EXIT
python3 -B scripts/r91-studio-authored-base-color-corrected-host/verify.py pre --root "$R" --evidence "$E"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; node --version > "$E/node.txt"; npm --version > "$E/npm.txt"; wasm-bindgen --version > "$E/wasm-bindgen.txt"
grep -Fxq 'release: 1.101.0' "$E/rustc.txt"
grep -Fxq 'v24.22.3' "$E/node.txt"; grep -Fxq '11.19.1' "$E/npm.txt"
grep -Fxq 'wasm-bindgen 0.2.105' "$E/wasm-bindgen.txt"
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
# The one shared host's sole fresh Studio/Pages producer; no second Studio build.
capture "$E/pages.build.stdout" "$E/pages.build.stderr" "$E/pages.build.exit" python3 -B scripts/build_pages.py --output "$P" --report "$B"
cat "$E/pages.build.stdout" "$E/pages.build.stderr"
test "$(cat "$E/pages.build.exit")" = 0
python3 -B scripts/r91-studio-authored-base-color-corrected-host/verify.py binding --root "$R" --evidence "$E" --pages "$P"
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R91_BASE_COLOR_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r91_authored_base_color_tests::r91_native_base_color_existing_history_linear_reference -- --exact --nocapture --test-threads=1
cat "$E/native.stdout" "$E/native.stderr"
test "$(cat "$E/native.exit")" = 0
python3 -B - "$R" "$E" <<'PY'
import json,hashlib,subprocess,sys,os
from pathlib import Path
from types import SimpleNamespace
root,e=map(Path,sys.argv[1:]);host=json.loads((e/'expected-host.json').read_bytes())
g=lambda *a:subprocess.check_output(['git','-C',str(root),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
c,t=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')
pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read_regular(p):
 assert p.is_file()and not p.is_symlink()and p.resolve()==p,p
 return p.read_bytes()
def strict(b):
 def f(items):
  d={}
  for k,v in items:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=f,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def write_json(p,obj):
 assert not p.exists();p.write_bytes((json.dumps(obj,sort_keys=True,indent=2)+'\n').encode())
NATIVE_ROWS=['before','roughness-edited','roughness-undo','roughness-redo','roughness-restored','temporary','temporary-reset','reference-edited','reference-undo','reference-redo','fresh']
WIRE={'r91-base-color.glb':{'bytes':1444,'sha256':'8e16013fd705ca52dcfa08c3e0e9d347ffec5056db9c15ba60d260032253f741'},'r91-animated.glb':{'bytes':1876,'sha256':'952c9716f5b3746442087271d8fa92f0f07e5f725dbb06fb5382afa0a771eb7e'},'r91-unsupported.glb':{'bytes':2300,'sha256':'91a2256440f2f9df8b833581a5d15e40cddf0b09befd90518497279f86a8b3f0'}}
def native(a,host):
 E=a.evidence.resolve();N=E/'native';expected={f'{n}.{ext}'for n in NATIVE_ROWS for ext in ('rgba','json','glb')}|{'oracle.json'}|set(WIRE)
 assert len(expected)==37 and {p.name for p in N.iterdir()}==expected
 assert read_regular(E/'native.exit')==b'0\n'
 rows=read_regular(E/'native.stdout').decode().splitlines()
 assert [l.split('R91_BASE_COLOR_NATIVE ',1)[1]for l in rows if 'R91_BASE_COLOR_NATIVE ' in l]==NATIVE_ROWS
 ob=read_regular(N/'oracle.json');assert [l.split('R91_BASE_COLOR_CONTROL ',1)[1].encode()for l in rows if 'R91_BASE_COLOR_CONTROL ' in l]==[ob]
 assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1
 o=strict(ob);assert o['rows']==NATIVE_ROWS and all(o[k] is True for k in ('oneExistingHistoryCommand','nativeReferenceOnly','uniqueAndSharedHandlesExact','temporaryOverrideNotAuthored','oldRoughnessHistoryExact','earlierFrameImmutable','completeUndoRedoExact','animatedStaticExportDenied','unsupportedBindingsAdmitted'))
 f={n:pair(read_regular(N/n))for n in sorted(expected)}
 assert {k:f[k]for k in WIRE}==WIRE
 ori={'schema':'tria-r91-native-base-color-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}}
 p=E/'native-origin.json'
 if a.phase=='native':write_json(p,ori)
 else:assert read_regular(p)==(json.dumps(ori,sort_keys=True,indent=2)+'\n').encode()
 return ori
native(SimpleNamespace(evidence=e,phase='native'),host)
PY
node --check scripts/r91-studio-authored-base-color/browser.cjs
python3 -B scripts/r91-studio-authored-base-color/verify.py --self-test | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r91-studio-authored-base-color/browser.cjs "$R" "$R" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r91-studio-authored-base-color/verify.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f 1)" --evidence "$E/raw"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B scripts/r91-studio-authored-base-color-corrected-host/verify.py post --root "$R" --evidence "$E"
