#!/usr/bin/env bash
# Run exact frozen notice fixture against a fresh, clean, integrated candidate Studio.
set -euo pipefail
[[ "$#" = 9 ]] || { echo 'usage: RUN test-source build-source studio-html binding evidence source-sha tree-sha studio-input-sha studio-input-count' >&2; exit 2; }
TEST=$(realpath "$1"); BASE=$(realpath "$2"); STUDIO=$(realpath "$3"); BINDING=$(realpath "$4")
mkdir -p "$5"; E=$(realpath "$5"); H=$(dirname "$(realpath "$0")")
[[ -z "$(find "$E" -mindepth 1 -maxdepth 1 -print -quit)" ]]
: "${GITHUB_SHA:?actual hosted helper SHA}" "${GITHUB_RUN_ID:?}" "${GITHUB_RUN_ATTEMPT:?}" "${GITHUB_JOB:?}"
[[ "$(git -C "$TEST" rev-parse HEAD)" = "$GITHUB_SHA" ]]
[[ "$(git -C "$BASE" rev-parse HEAD)" = "$6" && "$(git -C "$BASE" rev-parse HEAD^{tree})" = "$7" ]]
[[ -z "$(git -C "$BASE" status --porcelain --untracked-files=no)" && -z "$(git -C "$TEST" status --porcelain --untracked-files=no)" ]]
python3 -B - "$TEST" "$BASE" "$STUDIO" "$BINDING" "$E" "$6" "$7" "$8" "$9" <<'PY'
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
T,S,html,bind,E=map(Path,sys.argv[1:6]);commit,tree,sha,count=sys.argv[6:];H=lambda b:hashlib.sha256(b).hexdigest()
assert re.fullmatch(r'[0-9a-f]{40}',commit) and re.fullmatch(r'[0-9a-f]{40}',tree) and re.fullmatch(r'[0-9a-f]{64}',sha) and int(count)>0
G=lambda p,*a:subprocess.check_output(['git','-C',str(p),*a]);assert commit!='22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b' and tree!='932a4155d861d4b64e1c8369b5b5869dfced3be6'
fixture={'scripts/r65-studio-notice/notice-browser.cjs':'b3c8dbc6d8c21be6a96a27da66f77fafcb5a0fe0fdcd2e052392a7aa5aa3d184','scripts/r65-studio-notice/verify-notice.py':'3d7b36e1cacddad376c0b927ea95209cb3ef5e5b35ce13f30ba496748f2b85b2'}
for n,h in fixture.items():assert H(G(T,'show','HEAD:'+n))==H((T/n).read_bytes())==h
sys.path.insert(0,str(S/'scripts'));from artifact_inputs import input_snapshot,verify_binding
names=set(G(S,'ls-files','-z').decode().split('\0')[:-1]);b=bind.read_bytes();binding=json.loads(b);snap=input_snapshot(S,names,'studio');assert binding['mode']=='fresh_build' and snap==binding['inputs'] and snap['sha256']==sha and len(snap['files'])==int(count)
for n,h in snap['files'].items():assert H(G(S,'show',commit+':'+n))==H((S/n).read_bytes())==h
verify_binding(S,names,'studio',binding,{'dist/Tria-Studio.html':html})
assert H(html.read_bytes())==binding['outputs']['dist/Tria-Studio.html']
v={'schema':'tria-r65-notice-corrected-source-pin-v1','source':{'commit':commit,'tree':tree,'inputSha256':sha,'inputCount':int(count),'templateSha256':snap['files']['apps/studio/index.html']},'testSource':{'commit':G(T,'rev-parse','HEAD').decode().strip(),'tree':G(T,'rev-parse','HEAD^{tree}').decode().strip(),'fixtures':fixture},'host':{'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']},'built':{'htmlSha256':H(html.read_bytes()),'bindingSha256':H(b),'embeddedWasmSha256':binding['embedded_wasm_sha256']},'freshBinding':True}
(E/'source-preflight.json').write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
PY
set +e
node "$TEST/scripts/r65-studio-notice/notice-browser.cjs" "$BASE" "$STUDIO" "$BINDING" "$E" > "$E/actual.json" 2> "$E/actual.stderr"
r=$?
printf '%s\n' "$r" > "$E/actual.exit"
python3 -B "$TEST/scripts/r65-studio-notice/verify-notice.py" --source "$BASE" --studio "$STUDIO" --binding "$BINDING" --raw "$E/actual.json" --evidence "$E" --runner-exit "$E/actual.exit" --expect desired --receipt "$E/receipt.json" > "$E/guard.log" 2> "$E/guard.stderr"
g=$?
printf '%s\n' "$g" > "$E/guard.exit"
t=125
if [[ "$r" = 0 && "$g" = 0 ]]; then
 python3 -B "$H/verify-r65-notice-transition.py" "$H/old-notice-map.json" "$E/actual.json" "$E/receipt.json" "$E/source-preflight.json" "$E/transition.json" > "$E/transition.log" 2> "$E/transition.stderr"
 t=$?
fi
printf '%s\n' "$t" > "$E/transition.exit"
set -e
printf 'notice runner=%s guard=%s transition=%s\n' "$r" "$g" "$t"
[[ "$r" = 0 && "$g" = 0 && "$t" = 0 ]]
