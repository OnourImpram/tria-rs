#!/usr/bin/env bash
# Dedicated lane-local old proof only; root assembles control branch.
set -euo pipefail
: "${GITHUB_WORKSPACE:?}" "${GITHUB_RUN_ID:?}" "${GITHUB_RUN_ATTEMPT:?}" "${GITHUB_JOB:?}" "${GITHUB_SHA:?}" "${RUNNER_TEMP:?}"
repo="$(cd "${1:?lane checkout path}" && pwd)"
out="$(realpath -m "${2:?unique output directory}")"
cd "$repo"
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$(dirname "$out")"
mkdir "$out" # do not overwrite/mix an old artifact
mkdir "$out/raw"
phase=source
finish() {
  local rc=$?
  trap - EXIT
  python3 -B - "$out" "$phase" "$rc" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]);phase=sys.argv[2];rc=int(sys.argv[3])
files={str(p.relative_to(root)):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(root.rglob('*')) if p.is_file() and p.name!='manifest.json'}
record={'schema':'tria-r100-native-draw-upload-old-artifact-v1','status':'OLD_NEGATIVE_CONTROLS_REPRODUCED' if rc==0 and phase=='complete' else 'OLD_PROOF_FAILED','lastPhase':phase,'exitCode':rc,'files':files}
with (root/'manifest.json').open('x') as f:f.write(json.dumps(record,sort_keys=True,indent=2)+'\n')
print(record['status'],len(files),'members pinned')
PY
  exit "$rc"
}
trap finish EXIT
python3 -B "$here/verify-old-source.py" --repo "$repo" --out "$out/source-receipt.json" 2>&1 | tee "$out/source-check.log"
phase=runtime
export XDG_RUNTIME_DIR="$RUNNER_TEMP/tria-r100-old-xdg"
mkdir -p -m 700 "$XDG_RUNTIME_DIR"
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -n "$icd" && test -f "$icd"
export WGPU_BACKEND=vulkan VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
unset VK_ADD_DRIVER_FILES VK_LOADER_DRIVERS_SELECT VK_LOADER_DRIVERS_DISABLE LIBGL_ALWAYS_SOFTWARE MESA_LOADER_DRIVER_OVERRIDE
{
  rustc -Vv
  cargo -V
  printf 'WGPU_BACKEND=%s\nVK_ICD_FILENAMES=%s\n' "$WGPU_BACKEND" "$VK_ICD_FILENAMES"
  sha256sum "$icd"
  dpkg-query -W mesa-vulkan-drivers
} | tee "$out/toolchain-and-icd.log"
export TRIA_R100_EXPECT_OLD_RED=1
export TRIA_R100_DRAW_UPLOAD_EVIDENCE="$out/raw"
phase=actual-test
set +e
timeout --signal=TERM --kill-after=15s 1500s cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --lib \
  gpu::r100_draw_upload_tests::r100_actual_sparse_draw_record_upload_and_trust -- \
  --ignored --exact --nocapture --test-threads=1 2>&1 | tee "$out/test.log"
st=("${PIPESTATUS[@]}")
set -e
printf '{"test_exit":%s,"tee_exit":%s}\n' "${st[0]}" "${st[1]}" > "$out/test-exit.json"
(( st[0]==0 && st[1]==0 )) || exit 1
phase=actual-raw-verification
python3 -B "$here/verify-trace.py" --old --evidence "$out/raw" 2>&1 | tee "$out/trace-check.log"
phase=actual-log-verification
python3 -B "$here/verify-old-log.py" --log "$out/test.log" --evidence "$out/raw" --out "$out/log-receipt.json" 2>&1 | tee "$out/log-check.log"
phase=complete
