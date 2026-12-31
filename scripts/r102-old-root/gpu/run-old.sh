#!/usr/bin/env bash
# Root canonical old native host only: no product patch or remote writes.
set -euo pipefail
ROOT="$(cd "${1:?lane-local exact old test-only checkout}" && pwd)"
OUT="${2:?new external evidence directory}"
CONTROL="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$OUT"
mkdir -p "$OUT/raw"
OUT="$(cd "$OUT" && pwd)"
BASE=b81ccdda7a5fadb7279e458c78d9221f6ff46bf8
BASE_TREE=657013538b8b25164c4825a58be728d27a81737f
PROOF_TREE=710bdf9245b360ae1c089d4c7c10d9af040e0c46
PATCH=e976f9d9f2b403c47bb6373a25eea78802b24fcb83e3e860239cccdc2abd8808
cd "$ROOT"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-list --parents -n 1 HEAD | wc -w)" = 2
test "$(git rev-parse HEAD^^{tree})" = "$BASE_TREE"
test "$(git rev-parse HEAD^{tree})" = "$PROOF_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(sha256sum "$CONTROL/old-test.patch" | cut -d' ' -f1)" = "$PATCH"
test "$(sha256sum "$CONTROL/phases.json" | cut -d' ' -f1)" = 3a3712382fe7e91d214795f9c02ca59dcb8861476fc33dfbddc46b053485a3cf
test "$(sha256sum "$CONTROL/verify-actual.py" | cut -d' ' -f1)" = 50ba60a59b891297424f7af3945434635bb0cd8e30859dc1a77bf5d1389ac242
test "$(sha256sum crates/tria-wgpu/src/r102_particle_upload_tests.rs | cut -d' ' -f1)" = e40873793bc250f5ef38e9eef5d312fcc3ccc497a57a16c096ffc63ff8de7998
test "$(sha256sum crates/tria-wgpu/src/r102_particle_phases.in | cut -d' ' -f1)" = fbda5ea4f322314fedb0d31cc61a8afc956b55d0da4e5bc96f6f2ccd634419cf
git apply --reverse --check --whitespace=error "$CONTROL/old-test.patch"
PIN_DIR="$(mktemp -d)"
trap 'rm -f "$PIN_DIR/index" "$PIN_DIR/index.lock"; rmdir "$PIN_DIR"' EXIT
GIT_INDEX_FILE="$PIN_DIR/index" git read-tree "$BASE"
GIT_INDEX_FILE="$PIN_DIR/index" git apply --cached --whitespace=error "$CONTROL/old-test.patch"
test "$(GIT_INDEX_FILE="$PIN_DIR/index" git write-tree)" = "$PROOF_TREE"
python -B - "$OUT/metadata.json" "$PATCH" <<'PY'
import json,pathlib,subprocess,sys
def git(*a):return subprocess.check_output(['git',*a],text=True).strip()
changes=git('diff','--name-status','HEAD^','HEAD').splitlines()
assert changes==['M\tcrates/tria-wgpu/src/cache.rs','M\tcrates/tria-wgpu/src/gpu.rs','A\tcrates/tria-wgpu/src/r102_particle_phases.in','A\tcrates/tria-wgpu/src/r102_particle_upload_tests.rs'],changes
p={'commit':git('rev-parse','HEAD'),'tree':git('rev-parse','HEAD^{tree}'),'parent':git('rev-parse','HEAD^'),'baseTree':git('rev-parse','HEAD^^{tree}'),'oldPatchSha256':sys.argv[2],'changedPaths':changes,'rustc':subprocess.check_output(['rustc','-Vv'],text=True),'cargo':subprocess.check_output(['cargo','-V'],text=True)}
pathlib.Path(sys.argv[1]).write_text(json.dumps(p,indent=2,sort_keys=True)+'\n')
PY
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
export TRIA_R102_PARTICLE_EVIDENCE="$OUT/raw" TRIA_R102_EXPECT_OLD_RED=1
set +e
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r102_particle_upload_tests::r102_actual_particle_instance_rows -- --ignored --exact --nocapture --test-threads=1 > "$OUT/actual.log" 2>&1
rc=$?
set -e
cat "$OUT/actual.log"
printf '%s\n' "$rc" > "$OUT/exit.txt"
python -B "$CONTROL/verify-actual.py" --evidence "$OUT" --phases "$CONTROL/phases.json" --expect old --exit "$rc" --receipt "$OUT/independent-receipt.json"
