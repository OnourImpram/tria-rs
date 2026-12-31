#!/usr/bin/env bash
# Run only on the lane-local unpublished test-only proof commit.
set -euo pipefail
ROOT="$(cd "${1:?lane-local proof checkout}" && pwd)"
OUT="${2:?new external raw evidence directory}"
CONTROL="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$OUT"
mkdir -p "$OUT/raw"
OUT="$(cd "$OUT" && pwd)"
BASE=04604566bb3818e2dc8721cf27d21734ddabc000
BASE_TREE=067aa0537c9001a71e2251ed8ae2c8a498906c2a
PROOF_TREE=34348c7094e089c809130b720e2f0e62984bb5ce
cd "$ROOT"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^2 2>/dev/null || true)" = "HEAD^2" || test "$(git rev-list --parents -n 1 HEAD | wc -w)" = 2
test "$(git rev-parse HEAD^^{tree})" = "$BASE_TREE"
test "$(git rev-parse HEAD^{tree})" = "$PROOF_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(sha256sum "$CONTROL/old-test.patch" | cut -d' ' -f1)" = b026a9f9b62f0d636bcf3c5b424f69aa3576df95719e8af4a542f9ae357207e8
test "$(sha256sum "$CONTROL/phases.json" | cut -d' ' -f1)" = a192d78cbea1afaf0d2e44ed7e0f62562943bc04a44752b25504ed74444db4ae
git apply --reverse --check --whitespace=error "$CONTROL/old-test.patch"
python - "$OUT/metadata.json" <<'PY'
import json,pathlib,subprocess,sys
def git(*a):return subprocess.check_output(["git",*a],text=True).strip()
d=git("diff","--name-status","HEAD^","HEAD")
assert d.splitlines()==["M\tcrates/tria-wgpu/src/cache.rs","M\tcrates/tria-wgpu/src/gpu.rs","A\tcrates/tria-wgpu/src/r101_skin_phases.in","A\tcrates/tria-wgpu/src/r101_skin_upload_tests.rs"],d
p={"commit":git("rev-parse","HEAD"),"tree":git("rev-parse","HEAD^{tree}"),"parent":git("rev-parse","HEAD^"),"baseTree":git("rev-parse","HEAD^^{tree}"),"oldPatchSha256":"b026a9f9b62f0d636bcf3c5b424f69aa3576df95719e8af4a542f9ae357207e8","changedPaths":d.splitlines(),"rustc":subprocess.check_output(["rustc","-Vv"],text=True),"cargo":subprocess.check_output(["cargo","-V"],text=True)}
pathlib.Path(sys.argv[1]).write_text(json.dumps(p,indent=2,sort_keys=True)+"\n")
PY
export WGPU_BACKEND=vulkan
export TRIA_R101_EXPECT_OLD_RED=1 TRIA_R101_SKIN_EVIDENCE="$OUT/raw"
# Host configures stock Mesa software Vulkan and XDG runtime. Adapter assertions
# inside exact test fail closed if another device or negotiated Full4 is absent.
set +e
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r101_skin_upload_tests::r101_actual_skin_upload_matrix_rows -- --ignored --exact --nocapture --test-threads=1 > "$OUT/actual.log" 2>&1
rc=$?
set -e
cat "$OUT/actual.log"
printf '%s\n' "$rc" > "$OUT/exit.txt"
# Exit zero only if all positives, the sole intended red and original raw
# payload hashes pass independently. Provider always-upload evidence on failure.
python "$CONTROL/verify-actual.py" --evidence "$OUT" --phases "$CONTROL/phases.json" --expect old --exit "$rc" --receipt "$OUT/independent-receipt.json"

