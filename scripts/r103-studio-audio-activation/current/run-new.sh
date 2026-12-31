#!/usr/bin/env bash
# Targeted R103 NEW actual browser, one official fresh Studio build, no prior artifact.
set -euo pipefail
[[ $# = 3 ]] || { echo 'usage: run-new.sh TEST_SOURCE TARGETED_PRODUCT_SOURCE EVIDENCE' >&2; exit 2; }
T="$(realpath "$1")"; B="$(realpath "$2")"; E="$(realpath -m "$3")"
S="$T/scripts/r103-studio-audio-activation"; C="$S/current"
[[ ! -e "$E" ]]; mkdir -p "$E"
P="$E/build/pages"; BB="$E/build/studio-pages.build.json"
manifest(){ ( cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null ); }
finish(){ local rc=$?; trap - EXIT; manifest || rc=1; exit "$rc"; }
trap finish EXIT
capture(){
 local stdout="$1" stderr="$2" status="$3"; shift 3
 local rc=0; "$@" >"$stdout" 2>"$stderr" || rc=$?
 printf '%s\n' "$rc" > "$status"; [[ "$rc" == 0 ]]
}
cd "$T"
capture "$E/source-prepare.stdout" "$E/source-prepare.stderr" "$E/source-prepare.exit" python3 -B "$C/prepare-current.py" --stage source --test-source "$T" --build-source "$B" --pages "$P" --binding "$BB" --out "$E"
[[ ! -s "$E/source-prepare.stderr" ]]
rustc -Vv > "$E/rustc.txt"; cargo --version > "$E/cargo.txt"; wasm-bindgen --version > "$E/wasm-bindgen.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"; python3 --version > "$E/python.txt"
grep -Fx 'release: 1.101.0' "$E/rustc.txt"
test "$(cat "$E/wasm-bindgen.txt")" = 'wasm-bindgen 0.2.105'
test "$(cat "$E/node.txt")" = v24.22.3
test "$(cat "$E/npm.txt")" = 11.19.1
node -e 'if(require("playwright/package.json").version!=="1.62.1")process.exit(1);console.log(require("playwright/package.json").version)' > "$E/playwright.txt"
# One official builder invocation in the exact targeted product checkout.
# Rust build stderr is retained as normal compiler output, not browser stderr.
(cd "$B"; capture "$E/build.stdout" "$E/build.stderr" "$E/build.exit" python3 -B scripts/studio.py --output "$P/studio/index.html" --report "$BB")
capture "$E/build-prepare.stdout" "$E/build-prepare.stderr" "$E/build-prepare.exit" python3 -B "$C/prepare-current.py" --stage built --test-source "$T" --build-source "$B" --pages "$P" --binding "$BB" --out "$E"
[[ ! -s "$E/build-prepare.stderr" ]]
capture "$E/source-controls.actual.json" "$E/source-controls.stderr" "$E/source-controls.exit" node "$C/source-controls.cjs" "$B/apps/studio/index.html"
[[ ! -s "$E/source-controls.stderr" ]]
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$S/browser.cjs" "$T" "$B" "$P" "$BB" "$E/origin.json" "$E/raw"
[[ ! -s "$E/actual.stderr" ]]
origin_sha="$(sha256sum "$E/origin.json" | cut -d' ' -f1)"
capture "$E/receipt.json" "$E/verify.stderr" "$E/verify.exit" python3 -B "$S/verify.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$BB" --origin "$E/origin.json" --expected-origin-sha "$origin_sha" --expected-host "$E/expected-host.json" --evidence "$E/raw"
[[ ! -s "$E/verify.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);load=lambda n:json.loads((e/n).read_bytes())
r=load('receipt.json');a=load('actual.json');o=load('origin.json');s=load('source-controls.actual.json');b=load('build-receipt.json')
assert r['schema']=='tria-r103-studio-audio-activation-independent-v1' and r['classification']=='confirmed_audio_activation_retry_and_pending_ownership'
assert r['actualTargetPassed']is a['targetPassed']is True and r['actualRunnerExit']==a['oldRedCount']==r['oldRedCount']==0
assert r['fixedCount']==a['fixedCount']==6 and r['healthyCount']==a['healthyCount']==2
assert r['source']==a['source'] and r['source']['isOld']is False and r['source']['built']==o['studio']==b['studio']
assert r['source']['compileOrigin']==o['compileOrigin']==b['compileOrigin']
assert s['sourceSha256']==r['source']['files']['apps/studio/index.html']['sha256'] and s['total']==len(s['passes'])==24
assert s['scope']=='exact corrected source handler with controlled stubs; no browser/audio output claim'
assert hashlib.sha256((e/'source-controls.actual.json').read_bytes()).hexdigest()=='c75154f4414112f448d7fdba83c96b0c1764c025c1de48d1be928e1a0e1a5bc1'
for n in ('source-prepare','build','build-prepare','source-controls','actual','verify'):assert (e/(n+'.exit')).read_bytes()==b'0\n'
for n in ('source-prepare','build-prepare','source-controls','actual','verify'):assert (e/(n+'.stderr')).read_bytes()==b''
assert len(list((e/'raw').iterdir()))==r['rawFiles'] and r['rawFiles']>=8
assert all(q['status']=='healthy' or q['status'].startswith('fixed_') for q in r['observations'])
assert sum(q['status']=='healthy' for q in r['observations'])==2
assert len({(q['view'],q['kind'])for q in r['observations']})==8
assert b['freshBuild']is True and b['actualBuildExit']==0
PY
test -z "$(git status --porcelain --untracked-files=no)"
test -z "$(git -C "$B" status --porcelain --untracked-files=no)"
manifest
trap - EXIT
echo 'R103_AUDIO_NEW_HARD_PASS actual_fixed=6 healthy=2 old_red=0 pure_source_controls=24 real_worklet_and_pcm=1 one_fresh_studio_build=1'
