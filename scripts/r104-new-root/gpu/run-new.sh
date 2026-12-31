#!/usr/bin/env bash
# One R104 isolated native software Vulkan NEW witness; no remote action.
set -euo pipefail
ROOT="$(cd "${1:?lane checkout}" && pwd)"
OUT="${2:?new evidence directory}"
D="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$OUT"; mkdir -p "$OUT/raw"; OUT="$(cd "$OUT" && pwd)"
cd "$ROOT"
BASE=af32491d0322505f51a4ea17528c97a077cb59b8
BT=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
OT=71a5c5779e22bb4fea3ad90dc23aa712fb7a7981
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
test "$(sha256sum "$D/product-only.patch" | cut -d' ' -f1)" = 87e7988f5e73a32051656d706eac3b2fcb7292e8bf0df51052ec6877e0a4935f
test "$(sha256sum "$D/new-companion.patch" | cut -d' ' -f1)" = 3b9c932290b2d43537d3c9a927c8b75786e84f0d8842cba6cbe9d5f4e2946dbc
test "$(sha256sum "$D/product-with-new-companion.patch" | cut -d' ' -f1)" = a1f84ed567a9d6682888777d16449a5fe3bf5ac4c0247ec3f923d9fcaf91ac27
test "$(sha256sum "$D/combined-from-B.patch" | cut -d' ' -f1)" = b746362befaff352a564afa38279b6120a3d4cb7cd427ab47ddd8833a531e725
test "$(sha256sum crates/tria-wgpu/src/scene.rs | cut -d' ' -f1)" = b6b28aecea694c5b31441a7c0527ade209c1c8607af5037a1f0515b0c1ccd76f
git apply --reverse --check --whitespace=error "$D/combined-from-B.patch"
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
export TRIA_R104_CUSTOM_RAW="$OUT/raw"
unset TRIA_R104_EXPECT_OLD_RED
test -z "${RUST_TEST_THREADS:-}" || unset RUST_TEST_THREADS
python -B - "$OUT/metadata.json" "$icd" <<'PY'
import json,pathlib,subprocess,sys,hashlib
g=lambda *p:subprocess.check_output(['git',*p],text=True).strip()
paths=g('diff','--name-status','HEAD^','HEAD').splitlines()
assert paths==['M\tcrates/tria-wgpu/src/cache.rs','M\tcrates/tria-wgpu/src/gpu.rs','A\tcrates/tria-wgpu/src/r104_custom_uniform_tests.rs','M\tcrates/tria-wgpu/src/scene.rs'],paths
p={'commit':g('rev-parse','HEAD'),'tree':g('rev-parse','HEAD^{tree}'),'parent':g('rev-parse','HEAD^'),'baseTree':g('rev-parse','HEAD^^{tree}'),'changedPaths':paths,'oldPatchSha256':'00abafa183b89454f0bb5c705d38b8b885cd68604cdb6e0b3013480ff1c7709b','oracleSha256':'f4920626d4281da8b6e5a7d7f1b2bd21d668913c2e636a2aef67c5ef54509de4','rustc':subprocess.check_output(['rustc','-Vv'],text=True),'cargo':subprocess.check_output(['cargo','-V'],text=True),'softwareIcd':sys.argv[2],'softwareIcdSha256':hashlib.sha256(pathlib.Path(sys.argv[2]).read_bytes()).hexdigest(),'selector':'gpu::r104_custom_uniform_tests::r104_actual_custom_uniform_slots','companionSelector':'scene::tests::r104_custom_uniform_first_seen_handles_and_visibility_controls','productPatchSha256':'87e7988f5e73a32051656d706eac3b2fcb7292e8bf0df51052ec6877e0a4935f','companionPatchSha256':'3b9c932290b2d43537d3c9a927c8b75786e84f0d8842cba6cbe9d5f4e2946dbc','combinedPatchSha256':'b746362befaff352a564afa38279b6120a3d4cb7cd427ab47ddd8833a531e725','expectation':'actual corrected queue slot rows 18 target cases fixed, all 12 healthy, 156 actual files; same-run cold images and actual draw order exact; no physical or timing claim'}
pathlib.Path(sys.argv[1]).write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
PY
set +e
timeout --signal=TERM --kill-after=30s 15m cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib scene::tests::r104_custom_uniform_first_seen_handles_and_visibility_controls -- --exact --nocapture --test-threads=1 > "$OUT/companion.stdout" 2> "$OUT/companion.stderr"
crc=$?
printf '%s\n' "$crc" > "$OUT/companion.exit"
cat "$OUT/companion.stdout"; cat "$OUT/companion.stderr" >&2
timeout --signal=TERM --kill-after=30s 8m cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r104_custom_uniform_tests::r104_actual_custom_uniform_slots -- --exact --nocapture --test-threads=1 > "$OUT/stdout.log" 2> "$OUT/stderr.log"
rc=$?
set -e
cat "$OUT/stdout.log"; cat "$OUT/stderr.log" >&2
printf '%s\n' "$rc" > "$OUT/exit.txt"
set +e
python -B "$D/verify-actual.py" "$OUT/raw" "$OUT/stdout.log" "$OUT/exit.txt" > "$OUT/independent-receipt.json" 2> "$OUT/oracle.stderr"
vrc=$?
set -e
printf '%s\n' "$vrc" > "$OUT/oracle.exit"
cat "$OUT/independent-receipt.json"; cat "$OUT/oracle.stderr" >&2
test -z "$(git status --porcelain --untracked-files=no)"
python -B - "$OUT" "$rc" "$vrc" "$crc" <<'PY'
import hashlib,json,pathlib,sys,stat
root=pathlib.Path(sys.argv[1]);rc,vrc,crc=map(int,sys.argv[2:]);manifest={}
for p in sorted(root.rglob('*')):
 if p.is_dir() and not p.is_symlink():continue
 assert stat.S_ISREG(p.lstat().st_mode),p
 n=p.relative_to(root).as_posix();b=p.read_bytes()
 manifest[n]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
if rc==vrc==crc==0:
 import re
 companion=(root/'companion.stdout').read_text()
 assert len(re.findall(r"(?m)^running 1 test$",companion))==1
 assert len(re.findall(r"(?m)^test scene::tests::r104_custom_uniform_first_seen_handles_and_visibility_controls \.\.\. ok$",companion))==1
 assert len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; .+$",companion))==1
 receipt=json.loads((root/'independent-receipt.json').read_bytes())
 assert receipt['phase']=='NEW' and receipt['actualExit']==0 and receipt['oldExpectedRed']==0 and receipt['requiredTargetCases']==18 and receipt['healthy']==12 and receipt['markerCount']==90
 assert len(receipt['rawFiles'])==156
 for n,info in receipt['rawFiles'].items():assert manifest['raw/'+n]==info
 assert manifest['oracle.stderr']['bytes']==0
 assert receipt['logSha256']==manifest['stdout.log']['sha256']
 assert len(manifest)==166,len(manifest)
(root/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
PY
test "$rc" = 0
test "$vrc" = 0
test "$crc" = 0
