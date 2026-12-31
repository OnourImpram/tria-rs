#!/usr/bin/env bash
# One exact isolated test-only OLD run; no remote action.
set -euo pipefail
ROOT="$(cd "${1:?lane checkout}" && pwd)"
OUT="${2:?new evidence directory}"
D="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$OUT"; mkdir -p "$OUT/raw"; OUT="$(cd "$OUT" && pwd)"
cd "$ROOT"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
BT=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
OT=5c509891e9388c0635cab4f1cb2cde972d95419a
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$OT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
test "$(sha256sum "$D/old-test.patch" | cut -d' ' -f1)" = 5a1f758b6b8ae308bf5a35a7af766260d2d9eb1bda8cc9016138cd803c663ea2
test "$(sha256sum "$D/verify-actual.py" | cut -d' ' -f1)" = e7186327dbb9582732afbca6ec0734e12ec34b9d35ff9e1a80e0bbae4df04a11
test "$(sha256sum crates/tria-wgpu/src/r103_splat_upload_tests.rs | cut -d' ' -f1)" = 3b0656a097294e46f78f82e9b3090b1636dbfef299005888b448720b5a6561f9
git apply --reverse --check --whitespace=error "$D/old-test.patch"
python -B - "$OUT/metadata.json" <<'PY'
import json,pathlib,subprocess,sys
g=lambda *p:subprocess.check_output(['git',*p],text=True).strip()
paths=g('diff','--name-status','HEAD^','HEAD').splitlines()
assert paths==['M\tcrates/tria-wgpu/src/cache.rs','M\tcrates/tria-wgpu/src/gpu.rs','A\tcrates/tria-wgpu/src/r103_splat_upload_tests.rs'],paths
p={'commit':g('rev-parse','HEAD'),'tree':g('rev-parse','HEAD^{tree}'),'parent':g('rev-parse','HEAD^'),'baseTree':g('rev-parse','HEAD^^{tree}'),'changedPaths':paths,'oldPatchSha256':'5a1f758b6b8ae308bf5a35a7af766260d2d9eb1bda8cc9016138cd803c663ea2','rustc':subprocess.check_output(['rustc','-Vv'],text=True),'cargo':subprocess.check_output(['cargo','-V'],text=True)}
pathlib.Path(sys.argv[1]).write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
PY
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
export TRIA_R103_SPLAT_EVIDENCE="$OUT/raw" TRIA_R103_EXPECT_OLD_RED=1
set +e
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r103_splat_upload_tests::r103_actual_splat_instance_rows -- --ignored --exact --nocapture --test-threads=1 > "$OUT/actual.log" 2>&1
rc=$?
set -e
cat "$OUT/actual.log"; printf '%s\n' "$rc" > "$OUT/exit.txt"
python -B "$D/verify-actual.py" --evidence "$OUT" --expect old --exit "$rc" --receipt "$OUT/independent-receipt.json"
