#!/usr/bin/env bash
set -euo pipefail
H="$(git rev-parse --show-toplevel)"
W="${1:?worktree}"; E="${2:?evidence}"; test ! -e "$W"; test ! -e "$E"; mkdir -p "$E"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
trap 'rc=$?; trap - EXIT; manifest || rc=1; exit "$rc"' EXIT
# The new helper's sole product parent differs from the authenticated V2
# source only by one exact crate-doc line in a single native integration test.
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-list --parents -n 1 HEAD | wc -w)" = 2
test "$(git rev-list --parents -n 1 HEAD^ | wc -w)" = 2
test "$(git rev-parse HEAD^)" = 22387e87515e6b4986a9fab3215f41976ab97612
test "$(git rev-parse HEAD^^{tree})" = c6aaadfdd4378b32bc2af395d1929b6877b6696e
test "$(git rev-parse HEAD^^)" = c3315d55e08ef72754263b25e907813270118c38
test "$(git rev-parse HEAD^^^{tree})" = 9ce794927cb62b4504ac52f6ceac04d6a980f6d7
test "$(git rev-parse HEAD^^^)" = 242ecd0ac4ac82b7bcf6e94d4425272bd0938d0e
test -z "$(git status --porcelain --untracked-files=no)"
test "$(git diff --name-status HEAD^^ HEAD^)" = "$(printf 'M\t%s' 'crates/tria-assets/tests/r103_hdr_legacy_rle.rs')"
test "$(git diff --name-status HEAD^ HEAD | sort)" = "$(printf 'M\t.github/workflows/ci.yml\nA\tscripts/r103-v3/prior-lint-receipt.json\nA\tscripts/r103-v3/run.sh' | sort)"
printf '%s  %s\n' 'de6d7c713bab56b4b5ce93f72a71ee8a723c06b5d17815f30a4d428b4b503222' "$H/scripts/r103-v3/prior-lint-receipt.json" | sha256sum --strict -c -
cp "$H/scripts/r103-v3/prior-lint-receipt.json" "$E/prior-lint-receipt.json"
python3 -B - "$E" <<'PY'
from pathlib import Path
import hashlib,json,subprocess,sys
e=Path(sys.argv[1]); s=lambda b:hashlib.sha256(b).hexdigest()
read=lambda rev,p:subprocess.check_output(['git','show',f'{rev}:{p}'])
p='crates/tria-assets/tests/r103_hdr_legacy_rle.rs'
old=read('HEAD^^',p); new=read('HEAD^',p)
assert len(old)==11372 and s(old)=='d1c1e0a61dbd1cdfcb022b7ce7e4dbafe864a355344e1f0fb8a6ef33150f185d'
prefix=b'//! Radiance RGBE legacy run-length decoding interoperability regressions.\n'
assert len(prefix)==75 and new==prefix+old and len(new)==11447 and s(new)=='328cd125b7b8f28723f31a002dbfaf270bf84750fb93ee6752251502427fa4bc'
mode=lambda rev:subprocess.check_output(['git','ls-tree',rev,'--',p]).split()[0]
assert mode('HEAD^^')==mode('HEAD^')==b'100644'
old_receipt=json.loads((e/'prior-lint-receipt.json').read_bytes())
assert old_receipt['run']==52959185815 and old_receipt['job']==163967551363
assert old_receipt['artifact']['id']==18327623098 and old_receipt['artifact']['sha256']=='d242a6dbd11549b4bbd37765b8dcf5f0a6c217e1b515deb1a448ff36d4832494'
assert old_receipt['source']=='c3315d55e08ef72754263b25e907813270118c38'
assert old_receipt['source_input']=='cc7590fb7d390d1b5cc68af295a7bdbab316a30e6ca0c26a688821d6a2047c24'
names={f'{n}-{k}' for n in ('core','gpu','wasm','studio','game') for k in ('fmt','clippy','wasm')}|{'gpu-webgl-wasm'}
assert set(old_receipt['lint'])==names and sum(v['exit']==0 for v in old_receipt['lint'].values())==15 and old_receipt['lint']['core-clippy']['exit']==101
assert all(v['exit']==0 for k,v in old_receipt['lint'].items() if k!='core-clippy')
print('R103_V3_DOC_ONLY_SOURCE_AND_V2_RECEIPT_PASS')
PY
git worktree add --detach "$W" HEAD^
git rev-parse HEAD HEAD^{tree} HEAD^ HEAD^^{tree} HEAD^^ HEAD^^^{tree} HEAD^^^ > "$E/host-origin.txt"
git -C "$W" rev-parse HEAD HEAD^{tree} HEAD^ > "$E/source-origin.txt"
cd "$W"
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$E" <<'PY'
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,'scripts')
from artifact_inputs import input_snapshot,WEB_REBUILD_FILES
from package import project
e=Path(sys.argv[1]);r=Path.cwd()
p=input_snapshot(r,{n for n,_ in project(rebuilding_web=True)},'web')
assert len(p['files'])==453 and p['sha256']=='cc7590fb7d390d1b5cc68af295a7bdbab316a30e6ca0c26a688821d6a2047c24'
assert 'crates/tria-assets/tests/r103_hdr_legacy_rle.rs' not in p['files']
(e/'before-inputs.json').write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
prior={n:hashlib.sha256(Path(n).read_bytes()).hexdigest() for n in sorted(WEB_REBUILD_FILES)}
assert len(prior)==13
(e/'prior-outputs.json').write_text(json.dumps(prior,sort_keys=True,indent=2)+'\n')
assert hashlib.sha256((e/'before-inputs.json').read_bytes()).hexdigest()=='0506a26b3affe4461321e7c9e42b422ec13023b8aae7cb8e6be0c886c16f3106'
assert hashlib.sha256((e/'prior-outputs.json').read_bytes()).hexdigest()=='0b549330f2c47f185eba9d1b1064d13b76a851475da4c28c8cbe987f3294e258'
PY
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; wasm-bindgen --version > "$E/wasm-bindgen.txt"
test "$(cat "$E/wasm-bindgen.txt")" = 'wasm-bindgen 0.2.105'
grep -q '^release: 1.101.0$' "$E/rustc.txt"
# The 15 unaffected V2 results stay historical; only the formerly failing
# exact native core command runs here. Do not relabel V2 or rerun its passes.
mkdir -p "$E/lint"
base="$E/lint/core-clippy"
cmd=(cargo clippy --manifest-path Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings)
printf '%s\n' "${cmd[*]}" > "$base.command"
ret=0; "${cmd[@]}" > "$base.stdout" 2> "$base.stderr" || ret=$?
printf '%s\n' "$ret" > "$base.exit"
cat "$base.stdout"; tail -n 100 "$base.stderr"; test "$ret" = 0
test "$(find "$E/lint" -maxdepth 1 -name '*.exit' | wc -l)" = 1
test -z "$(git status --porcelain --untracked-files=no)"
echo 'R103_V3_CURRENT_CORE_CLIPPY_PASS retained_v2_unchanged=15 actual_current=1'
code=0; python3 -B scripts/web_sources.py --build > "$E/build.stdout" 2> "$E/build.stderr" || code=$?
printf '%s\n' "$code" > "$E/build.exit"
cat "$E/build.stdout" "$E/build.stderr"; test "$code" = 0
code=0; python3 -B scripts/web_sources.py > "$E/verify.stdout" 2> "$E/verify.stderr" || code=$?
printf '%s\n' "$code" > "$E/verify.exit"; cat "$E/verify.stdout" "$E/verify.stderr"; test "$code" = 0
python3 -B - "$E" <<'PY'
import sys,json,hashlib,subprocess,shutil
from pathlib import Path
sys.path.insert(0,'scripts')
from package import project
from artifact_inputs import WEB_REBUILD_FILES,WEB_OUTPUT_NAMES,WEB_REPORT,WEB_STAMP,input_snapshot
from web_sources import verify_current
from verify_bundle import parse_manifest
e=Path(sys.argv[1]);r=Path.cwd(); names={n for n,_ in project()}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
bound=verify_current(r,names,require_tracked=True); prior=json.loads((e/'prior-outputs.json').read_bytes()); inputs=json.loads((e/'before-inputs.json').read_bytes())
assert bound['mode']=='fresh_build' and bound['inputs']==inputs and len(inputs['files'])==453
assert set(bound['outputs'])==WEB_OUTPUT_NAMES and len(bound['outputs'])==11
assert len(parse_manifest(Path(WEB_STAMP).read_bytes()))==464
current={n:sha(Path(n)) for n in sorted(WEB_REBUILD_FILES)}
changed={n for n in current if current[n]!=prior[n]}
assert changed==set(subprocess.check_output(['git','diff','--name-only'],text=True).splitlines())
assert len(current)==13 and all(current[n]==h for n,h in bound['outputs'].items())
for n in current:
 p=e/'generated'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(n,p)
receipt={'sourceCommit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'sourceTree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],text=True).strip(),'fresh':True,'inputSHA':inputs['sha256'],'inputCount':453,'stampCount':464,'boundOutputs':11,'generated':current,'changed':sorted(changed),'before':prior,'buildOnce':True,'actualCurrentCoreClippy':0,'retainedHistoricalV2Passes':15,'priorV2Run':52959185815,'priorV2Job':163967551363,'priorV2Artifact':18327623098,'priorV2ArtifactSHA':'d242a6dbd11549b4bbd37765b8dcf5f0a6c217e1b515deb1a448ff36d4832494','priorV2ReceiptSHA':'de6d7c713bab56b4b5ce93f72a71ee8a723c06b5d17815f30a4d428b4b503222'}
(e/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt,sort_keys=True))
PY
manifest
trap - EXIT
echo 'R103_V3_INTEGRATED_BINDING_HARD_PASS inputs=453 stamp=464 outputs=11 generated=13 one_fresh_build=1'
