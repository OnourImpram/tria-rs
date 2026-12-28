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
python3 -B scripts/r89-studio-local-scale-corrected-host/verify.py pre --root "$R" --evidence "$E"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; node --version > "$E/node.txt"; npm --version > "$E/npm.txt"; wasm-bindgen --version > "$E/wasm-bindgen.txt"
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
# The one shared host's sole fresh Studio/Pages producer; no second Studio build.
capture "$E/pages.build.stdout" "$E/pages.build.stderr" "$E/pages.build.exit" python3 -B scripts/build_pages.py --output "$P" --report "$B"
cat "$E/pages.build.stdout" "$E/pages.build.stderr"
test "$(cat "$E/pages.build.exit")" = 0
python3 -B scripts/r89-studio-local-scale-corrected-host/verify.py binding --root "$R" --evidence "$E" --pages "$P"
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R89_LOCAL_SCALE_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r89_local_scale_tests::r89_native_positive_local_scale_existing_history_and_subtree_reference -- --exact --nocapture --test-threads=1
cat "$E/native.stdout" "$E/native.stderr"
test "$(cat "$E/native.exit")" = 0
python3 -B - "$R" "$E" <<'PY'
import hashlib,json,subprocess,sys,os
from pathlib import Path
root,e=map(Path,sys.argv[1:]);host=json.loads((e/'expected-host.json').read_bytes())
g=lambda *a:subprocess.check_output(['git','-C',str(root),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'});c,t=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')
pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
n=e/'native';rows=('before','scaled','undo','redo','restore','translated','translation-undo','translation-redo','translation-restore','clear','fresh')
wire={"static":{"bytes":2324,"sha256":"15e2326f997f4a290c3a500221feb710a1108c02ce42357bac0cfa103df4239f"},"zero":{"bytes":2324,"sha256":"7f1513c1c02a6424b4efb648e8719d0fa77f2b9375fb1f390d7c94f8e1000d0f"},"negative":{"bytes":2328,"sha256":"84dc69f14af74ef339078a38ca403387364f67a69be6fe9999b58715eee0deb5"},"animated":{"bytes":2768,"sha256":"395077a7ccc2d834aaba826fea4b20b65ec52cd3c7d25d4d58fb669d802dc820"}}
wanted={f'{k}.{x}' for k in rows for x in ('rgba','json','glb')}|{'oracle.json'}|{f'r89-local-scale-{k}.glb' for k in wire}
assert len(wanted)==38 and {p.name for p in n.iterdir()}==wanted and all(p.is_file() and not p.is_symlink() for p in n.iterdir())
ls=(e/'native.stdout').read_text().splitlines()
assert [x.split('R89_SCALE_NATIVE ',1)[1] for x in ls if 'R89_SCALE_NATIVE ' in x]==list(rows)
oracle=(n/'oracle.json').read_bytes();o=json.loads(oracle)
assert [x.split('R89_SCALE_CONTROL ',1)[1].encode() for x in ls if 'R89_SCALE_CONTROL ' in x]==[oracle]
assert o['rows']==list(rows) and all(o[k] is True for k in ('oneExistingHistoryCommand','nativeReferenceOnly','completeSubtreeEdgeWitnesses','allFourSourceVariantsAdmitted','exactUnrelatedDocumentAndBindings','fullRestoreExact'))
assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}
assert {k:files[f'r89-local-scale-{k}.glb'] for k in wire}==wire
ori={'schema':'tria-r89-native-local-scale-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}
(e/'native-origin.json').write_text(json.dumps(ori,sort_keys=True,indent=2)+'\n')
PY
node --check scripts/r89-studio-local-scale/scale-browser.cjs
python3 -B scripts/r89-studio-local-scale/verify-scale.py --self-test | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r89-studio-local-scale/scale-browser.cjs "$R" "$R" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r89-studio-local-scale/verify-scale.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f 1)" --evidence "$E/raw"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B scripts/r89-studio-local-scale-corrected-host/verify.py post --root "$R" --evidence "$E"
