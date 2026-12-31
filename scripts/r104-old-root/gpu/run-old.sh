#!/usr/bin/env bash
# One R104 isolated native software Vulkan OLD witness; no remote action.
set -euo pipefail
ROOT="$(cd "${1:?lane checkout}" && pwd)"
OUT="${2:?new evidence directory}"
D="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$OUT"; mkdir -p "$OUT/raw"; OUT="$(cd "$OUT" && pwd)"
cd "$ROOT"
BASE=af32491d0322505f51a4ea17528c97a077cb59b8
BT=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
OT=2749e994552c29d70e5e8bddb2b2f68abaa4e4a3
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$OT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
test "$(sha256sum "$D/old-test.patch" | cut -d' ' -f1)" = 00abafa183b89454f0bb5c705d38b8b885cd68604cdb6e0b3013480ff1c7709b
test "$(sha256sum "$D/verify-actual.py" | cut -d' ' -f1)" = f4920626d4281da8b6e5a7d7f1b2bd21d668913c2e636a2aef67c5ef54509de4
test "$(sha256sum crates/tria-wgpu/src/cache.rs | cut -d' ' -f1)" = aa0ae2a3371ddc3b4c46ceb0261483963b2e1de2afd87edb02171bd3845a7d78
test "$(sha256sum crates/tria-wgpu/src/gpu.rs | cut -d' ' -f1)" = d0f580463e158b475664f3fe030a4d9bceb25680288ab13499491b5d2308e924
test "$(sha256sum crates/tria-wgpu/src/r104_custom_uniform_tests.rs | cut -d' ' -f1)" = 7c7f396d60a0f3811699266110b0843db23075011cc25f3ffea0960140b6235e
git apply --reverse --check --whitespace=error "$D/old-test.patch"
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
export TRIA_R104_CUSTOM_RAW="$OUT/raw" TRIA_R104_EXPECT_OLD_RED=1
test -z "${RUST_TEST_THREADS:-}" || unset RUST_TEST_THREADS
python -B - "$OUT/metadata.json" "$icd" <<'PY'
import json,pathlib,subprocess,sys,hashlib
g=lambda *p:subprocess.check_output(['git',*p],text=True).strip()
paths=g('diff','--name-status','HEAD^','HEAD').splitlines()
assert paths==['M\tcrates/tria-wgpu/src/cache.rs','M\tcrates/tria-wgpu/src/gpu.rs','A\tcrates/tria-wgpu/src/r104_custom_uniform_tests.rs'],paths
p={'commit':g('rev-parse','HEAD'),'tree':g('rev-parse','HEAD^{tree}'),'parent':g('rev-parse','HEAD^'),'baseTree':g('rev-parse','HEAD^^{tree}'),'changedPaths':paths,'oldPatchSha256':'00abafa183b89454f0bb5c705d38b8b885cd68604cdb6e0b3013480ff1c7709b','oracleSha256':'f4920626d4281da8b6e5a7d7f1b2bd21d668913c2e636a2aef67c5ef54509de4','rustc':subprocess.check_output(['rustc','-Vv'],text=True),'cargo':subprocess.check_output(['cargo','-V'],text=True),'softwareIcd':sys.argv[2],'softwareIcdSha256':hashlib.sha256(pathlib.Path(sys.argv[2]).read_bytes()).hexdigest(),'selector':'gpu::r104_custom_uniform_tests::r104_actual_custom_uniform_slots','expectation':'known OLD queue redundant bytes and exact healthy controls, actual executable exits0 if verified; independent oracle distinguishes 18 target reds, 12 healthy, 156 files; not a literal test failure'}
pathlib.Path(sys.argv[1]).write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
PY
set +e
timeout --signal=TERM --kill-after=30s 15m cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r104_custom_uniform_tests::r104_actual_custom_uniform_slots -- --exact --nocapture --test-threads=1 > "$OUT/stdout.log" 2> "$OUT/stderr.log"
rc=$?
set -e
cat "$OUT/stdout.log"; cat "$OUT/stderr.log" >&2
printf '%s\n' "$rc" > "$OUT/exit.txt"
set +e
python -B "$D/verify-actual.py" "$OUT/raw" "$OUT/stdout.log" "$OUT/exit.txt" --old > "$OUT/independent-receipt.json" 2> "$OUT/oracle.stderr"
vrc=$?
set -e
printf '%s\n' "$vrc" > "$OUT/oracle.exit"
cat "$OUT/independent-receipt.json"; cat "$OUT/oracle.stderr" >&2
test -z "$(git status --porcelain --untracked-files=no)"
python -B - "$OUT" "$rc" "$vrc" <<'PY'
import hashlib,json,pathlib,sys,stat
root=pathlib.Path(sys.argv[1]);rc,vrc=map(int,sys.argv[2:]);manifest={}
for p in sorted(root.rglob('*')):
 if p.is_dir() and not p.is_symlink():continue
 assert stat.S_ISREG(p.lstat().st_mode),p
 n=p.relative_to(root).as_posix();b=p.read_bytes()
 manifest[n]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
if rc==vrc==0:
 receipt=json.loads((root/'independent-receipt.json').read_bytes())
 assert receipt['phase']=='OLD' and receipt['actualExit']==0 and receipt['oldExpectedRed']==18 and receipt['healthy']==12 and receipt['markerCount']==90
 assert len(receipt['rawFiles'])==156
 for n,info in receipt['rawFiles'].items():assert manifest['raw/'+n]==info
 assert manifest['oracle.stderr']['bytes']==0
 assert receipt['logSha256']==manifest['stdout.log']['sha256']
 assert len(manifest)==163,len(manifest)
(root/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
PY
test "$rc" = 0
test "$vrc" = 0
