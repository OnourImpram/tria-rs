#!/usr/bin/env bash
set -euo pipefail
H="$(git rev-parse --show-toplevel)"
W="${1:?worktree}"; E="${2:?evidence}"; test ! -e "$W"; test ! -e "$E"; mkdir -p "$E"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
trap 'rc=$?; trap - EXIT; manifest || rc=1; exit "$rc"' EXIT
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = c3315d55e08ef72754263b25e907813270118c38
test "$(git rev-parse HEAD^^{tree})" = 9ce794927cb62b4504ac52f6ceac04d6a980f6d7
test "$(git rev-parse HEAD^^)" = 242ecd0ac4ac82b7bcf6e94d4425272bd0938d0e
test -z "$(git status --porcelain --untracked-files=no)"
git worktree add --detach "$W" HEAD^
git rev-parse HEAD HEAD^{tree} HEAD^ HEAD^^{tree} HEAD^^ > "$E/host-origin.txt"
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
(e/'before-inputs.json').write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
prior={n:hashlib.sha256(Path(n).read_bytes()).hexdigest() for n in sorted(WEB_REBUILD_FILES)}
assert len(prior)==13
(e/'prior-outputs.json').write_text(json.dumps(prior,sort_keys=True,indent=2)+'\n')
PY
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; wasm-bindgen --version > "$E/wasm-bindgen.txt"
test "$(cat "$E/wasm-bindgen.txt")" = 'wasm-bindgen 0.2.105'
grep -q '^release: 1.101.0$' "$E/rustc.txt"
# All relevant current lint groups are checked once, without any runtime tests.
# Retain independent command exit evidence and stop the binding build if any fails.
rc_all=0
mkdir -p "$E/lint"
for entry in core:Cargo.toml gpu:crates/tria-wgpu/Cargo.toml wasm:crates/tria-wasm/Cargo.toml studio:apps/studio/Cargo.toml game:apps/showcase-game/Cargo.toml; do
 name="${entry%%:*}"; path="${entry#*:}"
 for kind in fmt clippy wasm; do
  case "$kind" in
   fmt) cmd=(cargo fmt --manifest-path "$path" --all -- --check);;
   clippy) cmd=(cargo clippy --manifest-path "$path" --locked --workspace --all-features --all-targets -- -D warnings);;
   wasm) cmd=(cargo clippy --manifest-path "$path" --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings);;
  esac
  base="$E/lint/$name-$kind"
  printf '%s\n' "${cmd[*]}" > "$base.command"
  ret=0; "${cmd[@]}" > "$base.stdout" 2> "$base.stderr" || ret=$?
  printf '%s\n' "$ret" > "$base.exit"
  cat "$base.stdout"; tail -n 60 "$base.stderr"
  if ((ret != 0)); then rc_all=1; fi
 done
done
base="$E/lint/gpu-webgl-wasm"
cmd=(cargo clippy --manifest-path crates/tria-wgpu/Cargo.toml --locked --features webgl --lib --target wasm32-unknown-unknown -- -D warnings)
printf '%s\n' "${cmd[*]}" > "$base.command"
ret=0; "${cmd[@]}" > "$base.stdout" 2> "$base.stderr" || ret=$?
printf '%s\n' "$ret" > "$base.exit"; cat "$base.stdout"; tail -n 60 "$base.stderr"
if ((ret != 0)); then rc_all=1; fi
test "$rc_all" = 0
test "$(find "$E/lint" -maxdepth 1 -name '*.exit' | wc -l)" = 16
test -z "$(git status --porcelain --untracked-files=no)"
echo 'R103_V2_STRICT_LINT_HARD_PASS fmt=5 native=5 wasm=6'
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
receipt={'sourceCommit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'sourceTree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],text=True).strip(),'fresh':True,'inputSHA':inputs['sha256'],'inputCount':453,'stampCount':464,'boundOutputs':11,'generated':current,'changed':sorted(changed),'before':prior,'buildOnce':True}
(e/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt,sort_keys=True))
PY
manifest
trap - EXIT
echo 'R103_V2_INTEGRATED_BINDING_HARD_PASS inputs=453 stamp=464 outputs=11 generated=13 one_fresh_build=1'
