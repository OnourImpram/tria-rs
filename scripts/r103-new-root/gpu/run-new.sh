#!/usr/bin/env bash
# Exact isolated R103 native Full splat product witness; no remote action.
set -euo pipefail
ROOT="$(cd "${1:?lane checkout}" && pwd)"
OUT="${2:?new evidence directory}"
D="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$OUT"; mkdir -p "$OUT/raw"; OUT="$(cd "$OUT" && pwd)"
cd "$ROOT"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
BT=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
OT=5c509891e9388c0635cab4f1cb2cde972d95419a
PT=d7604cc531ab32bbf3478fd28eadf688e50b64de
OP=5a1f758b6b8ae308bf5a35a7af766260d2d9eb1bda8cc9016138cd803c663ea2
PP=745dfbc8922d7158177ba37241b53cd97b0a237e12411338e8e7d3f923b653ec
CP=647e73e778a8b7830ca4c7fc4f6a5b01885ca2e23069409d5c903ecb73bcc521
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$PT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
test "$(sha256sum "$D/old-test.patch" | cut -d' ' -f1)" = "$OP"
test "$(sha256sum "$D/product-after-frozen.patch" | cut -d' ' -f1)" = "$PP"
test "$(sha256sum "$D/combined-from-B.patch" | cut -d' ' -f1)" = "$CP"
test "$(sha256sum "$D/verify-actual.py" | cut -d' ' -f1)" = e7186327dbb9582732afbca6ec0734e12ec34b9d35ff9e1a80e0bbae4df04a11
test "$(sha256sum crates/tria-wgpu/src/r103_splat_upload_tests.rs | cut -d' ' -f1)" = 3b0656a097294e46f78f82e9b3090b1636dbfef299005888b448720b5a6561f9
git apply --reverse --check --whitespace=error "$D/combined-from-B.patch"
git apply --reverse --check --whitespace=error "$D/product-after-frozen.patch"
I="$(mktemp -d)"
trap 'rm -f "$I/index" "$I/index.lock"; rmdir "$I"' EXIT
GIT_INDEX_FILE="$I/index" git read-tree "$BASE"
GIT_INDEX_FILE="$I/index" git apply --cached --whitespace=error "$D/old-test.patch"
test "$(GIT_INDEX_FILE="$I/index" git write-tree)" = "$OT"
GIT_INDEX_FILE="$I/index" git apply --cached --whitespace=error "$D/product-after-frozen.patch"
test "$(GIT_INDEX_FILE="$I/index" git write-tree)" = "$PT"
GIT_INDEX_FILE="$I/index" git read-tree "$BASE"
GIT_INDEX_FILE="$I/index" git apply --cached --whitespace=error "$D/combined-from-B.patch"
test "$(GIT_INDEX_FILE="$I/index" git write-tree)" = "$PT"
python -B - "$OUT/metadata.json" "$OP" "$PP" "$CP" <<'PY'
import json,pathlib,subprocess,sys
g=lambda *p:subprocess.check_output(['git',*p],text=True).strip()
paths=g('diff','--name-status','HEAD^','HEAD').splitlines()
assert paths==['M\tcrates/tria-wgpu/src/cache.rs','M\tcrates/tria-wgpu/src/gpu.rs','A\tcrates/tria-wgpu/src/r103_splat_upload_tests.rs'],paths
p={'commit':g('rev-parse','HEAD'),'tree':g('rev-parse','HEAD^{tree}'),'parent':g('rev-parse','HEAD^'),'baseTree':g('rev-parse','HEAD^^{tree}'),'changedPaths':paths,'oldPatchSha256':sys.argv[2],'productPatchSha256':sys.argv[3],'combinedPatchSha256':sys.argv[4],'rustc':subprocess.check_output(['rustc','-Vv'],text=True),'cargo':subprocess.check_output(['cargo','-V'],text=True)}
pathlib.Path(sys.argv[1]).write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
PY
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
export TRIA_R103_SPLAT_EVIDENCE="$OUT/raw"
unset TRIA_R103_EXPECT_OLD_RED
set +e
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r103_splat_upload_tests::r103_actual_splat_instance_rows -- --ignored --exact --nocapture --test-threads=1 > "$OUT/actual.log" 2>&1
rc=$?
set -e
cat "$OUT/actual.log"; printf '%s\n' "$rc" > "$OUT/exit.txt"
python -B "$D/verify-actual.py" --evidence "$OUT" --expect desired --exit "$rc" --receipt "$OUT/independent-receipt.json"
