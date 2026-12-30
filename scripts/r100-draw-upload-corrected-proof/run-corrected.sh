#!/usr/bin/env bash
# Dedicated isolated lane-local corrected proof; not a publish/release job.
set -euo pipefail
: "${GITHUB_WORKSPACE:?}" "${GITHUB_RUN_ID:?}" "${GITHUB_RUN_ATTEMPT:?}" "${GITHUB_JOB:?}" "${GITHUB_SHA:?}" "${RUNNER_TEMP:?}"
repo="$(cd "${1:?lane checkout path}" && pwd)"
out="$(realpath -m "${2:?unique output directory}")"
cd "$repo"
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$(dirname "$out")"
mkdir "$out"
mkdir "$out/raw" "$out/r79-raw"
phase=source
finish() {
  local rc=$?
  trap - EXIT
  python3 -B - "$out" "$phase" "$rc" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]);phase=sys.argv[2];rc=int(sys.argv[3])
files={str(p.relative_to(root)):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(root.rglob('*')) if p.is_file() and p.name!='manifest.json'}
record={'schema':'tria-r100-native-draw-upload-corrected-artifact-v1','status':'CORRECTED_FULL1_FULL4_AND_R79_GO' if rc==0 and phase=='complete' else 'CORRECTED_PROOF_FAILED','lastPhase':phase,'exitCode':rc,'files':files}
with (root/'manifest.json').open('x') as f:f.write(json.dumps(record,sort_keys=True,indent=2)+'\n')
print(record['status'],len(files),'members pinned')
PY
  exit "$rc"
}
trap finish EXIT
python3 -B "$here/verify-corrected-source.py" --repo "$repo" --out "$out/source-receipt.json" 2>&1 | tee "$out/source-check.log"
phase=runtime
export XDG_RUNTIME_DIR="$RUNNER_TEMP/tria-r100-corrected-gpu-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
icd="${icds[0]}"
export WGPU_BACKEND=vulkan VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
unset VK_ADD_DRIVER_FILES VK_LOADER_DRIVERS_SELECT VK_LOADER_DRIVERS_DISABLE LIBGL_ALWAYS_SOFTWARE MESA_LOADER_DRIVER_OVERRIDE TRIA_R100_EXPECT_OLD_RED TRIA_R79_EXPECT_OLD_RED
{
  rustc -Vv
  cargo -V
  printf 'WGPU_BACKEND=%s\nVK_ICD_FILENAMES=%s\n' "$WGPU_BACKEND" "$VK_ICD_FILENAMES"
  sha256sum "$icd"
  dpkg-query -W mesa-vulkan-drivers
} | tee "$out/toolchain-and-icd.log"
capture() {
  local prefix=$1 limit=$2
  shift 2
  set +e
  timeout --signal=TERM --kill-after=15s "${limit}s" "$@" 2>&1 | tee "$out/$prefix.log"
  local st=("${PIPESTATUS[@]}")
  set -e
  printf '{"test_exit":%s,"tee_exit":%s}\n' "${st[0]}" "${st[1]}" > "$out/$prefix-exit.json"
  (( st[0]==0 && st[1]==0 ))
}
phase=unit-tests
capture unit 1500 cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --lib draw_upload::tests:: -- --nocapture --test-threads=1
phase=actual-test
export TRIA_R100_DRAW_UPLOAD_EVIDENCE="$out/raw"
capture test 270 cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --lib gpu::r100_draw_upload_tests::r100_actual_sparse_draw_record_upload_and_trust -- --ignored --exact --nocapture --test-threads=1
unset TRIA_R100_DRAW_UPLOAD_EVIDENCE
phase=actual-raw-verification
python3 -B "$here/verify-trace.py" --evidence "$out/raw" 2>&1 | tee "$out/trace-check.log"
phase=actual-log-verification
python3 -B "$here/verify-corrected-log.py" --unit-log "$out/unit.log" --log "$out/test.log" --evidence "$out/raw" --out "$out/log-receipt.json" 2>&1 | tee "$out/log-check.log"
phase=r79-material-tier1-regression
export TRIA_R79_MATERIAL_UPLOAD_EVIDENCE="$out/r79-raw"
capture r79 390 cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --lib gpu::r79_material_upload_tests::r79_actual_material_upload_dirty_rows -- --ignored --exact --nocapture --test-threads=1
unset TRIA_R79_MATERIAL_UPLOAD_EVIDENCE
phase=r79-raw-and-log-verification
python3 -B "$here/verify-r79.py" --log "$out/r79.log" --evidence "$out/r79-raw" --out "$out/r79-receipt.json" 2>&1 | tee "$out/r79-check.log"
phase=complete
