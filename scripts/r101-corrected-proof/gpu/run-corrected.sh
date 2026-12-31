#!/usr/bin/env bash
# Strict corrected witness; original test-only fixture remains frozen.
set -euo pipefail
ROOT="$(cd "${1:?lane-local corrected proof checkout}" && pwd)"
OUT="${2:?new external evidence directory}"
CONTROL="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$OUT"
mkdir -p "$OUT/raw"
OUT="$(cd "$OUT" && pwd)"
BASE=04604566bb3818e2dc8721cf27d21734ddabc000
BASE_TREE=067aa0537c9001a71e2251ed8ae2c8a498906c2a
PRODUCT_TREE=e5f7981569928dccd331c028be7d4350dd7643ff
PROOF_TREE=2dc39a76ee0d248c95949d0735c2406705983a19
cd "$ROOT"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-list --parents -n 1 HEAD | wc -w)" = 2
test "$(git rev-parse HEAD^^{tree})" = "$BASE_TREE"
test "$(git rev-parse HEAD^{tree})" = "$PROOF_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(sha256sum "$CONTROL/product.patch" | cut -d' ' -f1)" = 38a0daab93933a353b3d9d462978c04dba0c5240857cfdac1e47a0a400678023
test "$(sha256sum "$CONTROL/corrected-observer.patch" | cut -d' ' -f1)" = 6b9220b6d2197e98669fc73421caaf09387441f55322b8227b1dd9c440b375c9
test "$(sha256sum "$CONTROL/phases.json" | cut -d' ' -f1)" = a192d78cbea1afaf0d2e44ed7e0f62562943bc04a44752b25504ed74444db4ae
test "$(sha256sum "$CONTROL/verify-actual.py" | cut -d' ' -f1)" = 766e41da34f6aa16ee051da4b0ef16e83b9633252539c6b8a8b5734d188a3779
test "$(sha256sum "$CONTROL/old-actual-receipt.json" | cut -d' ' -f1)" = e2a84a8c12c622011631df715876b49d4c0429937c70f82aee193c6541ba327c
test "$(sha256sum crates/tria-wgpu/src/r101_skin_upload_tests.rs | cut -d' ' -f1)" = 5c6cf2396b5dd86cf09c48aaf17d1968bbff343e90dd96ba3ce5288629b8a52e
test "$(sha256sum crates/tria-wgpu/src/r101_skin_phases.in | cut -d' ' -f1)" = a6465469c6bf0b329220c9483038b4267c9b60e8202426020e0b56cd3e726027
git apply --reverse --check --whitespace=error "$CONTROL/corrected-observer.patch"
# Independently replay both committed patches into a temporary external Git
# index. Verify the intermediate product tree without touching actual HEAD.
PIN_DIR="$(mktemp -d)"
trap 'rm -f "$PIN_DIR/index" "$PIN_DIR/index.lock"; rmdir "$PIN_DIR"' EXIT
GIT_INDEX_FILE="$PIN_DIR/index" git read-tree "$BASE"
GIT_INDEX_FILE="$PIN_DIR/index" git apply --cached --whitespace=error "$CONTROL/product.patch"
test "$(GIT_INDEX_FILE="$PIN_DIR/index" git write-tree)" = "$PRODUCT_TREE"
GIT_INDEX_FILE="$PIN_DIR/index" git apply --cached --whitespace=error "$CONTROL/corrected-observer.patch"
test "$(GIT_INDEX_FILE="$PIN_DIR/index" git write-tree)" = "$PROOF_TREE"
python - "$OUT/metadata.json" <<'PY'
import json,pathlib,subprocess,sys
def git(*a):return subprocess.check_output(["git",*a],text=True).strip()
changes=git("diff","--name-status","HEAD^","HEAD").splitlines()
assert changes==["M\tcrates/tria-wgpu/src/cache.rs","M\tcrates/tria-wgpu/src/draw_upload.rs","M\tcrates/tria-wgpu/src/gpu.rs","A\tcrates/tria-wgpu/src/r101_skin_phases.in","A\tcrates/tria-wgpu/src/r101_skin_upload_tests.rs"],changes
p={"commit":git("rev-parse","HEAD"),"tree":git("rev-parse","HEAD^{tree}"),"parent":git("rev-parse","HEAD^"),"baseTree":git("rev-parse","HEAD^^{tree}"),"productTree":"e5f7981569928dccd331c028be7d4350dd7643ff","productPatchSha256":"38a0daab93933a353b3d9d462978c04dba0c5240857cfdac1e47a0a400678023","observerPatchSha256":"6b9220b6d2197e98669fc73421caaf09387441f55322b8227b1dd9c440b375c9","oldProofCommit":"342bac267228bba7e51e1dcd91972f290fbd9ff7","oldArtifact":{"id":18301178561,"bytes":2647131,"sha256":"d9e0851a9210b4e4f25ebca88edf835df0ad49aeb9b5e2a09accead25999849a"},"oldProviderLog":{"bytes":82208,"sha256":"c843390441b8388ae5b82041f77fb3e55bf7db47fc866132cb3cd2071ae6c83f"},"changedPaths":changes,"rustc":subprocess.check_output(["rustc","-Vv"],text=True),"cargo":subprocess.check_output(["cargo","-V"],text=True)}
pathlib.Path(sys.argv[1]).write_text(json.dumps(p,indent=2,sort_keys=True)+"\n")
PY
export WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
unset TRIA_R101_EXPECT_OLD_RED
export TRIA_R101_SKIN_EVIDENCE="$OUT/raw"
set +e
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r101_skin_upload_tests::r101_actual_skin_upload_matrix_rows -- --ignored --exact --nocapture --test-threads=1 > "$OUT/actual.log" 2>&1
rc=$?
set -e
cat "$OUT/actual.log"
printf '%s\n' "$rc" > "$OUT/exit.txt"
python "$CONTROL/verify-actual.py" --evidence "$OUT" --phases "$CONTROL/phases.json" --expect desired --exit "$rc" --receipt "$OUT/independent-receipt.json"
set +e
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib draw_upload::tests::native_skin_matrix_mirror_preserves_exact_64_byte_rows_and_cap -- --exact --nocapture --test-threads=1 > "$OUT/unit.log" 2>&1
urc=$?
set -e
cat "$OUT/unit.log"
printf '%s\n' "$urc" > "$OUT/unit.exit"
test "$urc" = 0
python "$CONTROL/verify-corrected.py" --evidence "$OUT" --old-receipt "$CONTROL/old-actual-receipt.json" --receipt "$OUT/comparison-receipt.json"

