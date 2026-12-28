#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C CARGO_TERM_COLOR=never PYTHONDONTWRITEBYTECODE=1
normalized=$1
tree=$2
official=$3
expected_helper_manifest=$4
owner=scripts/r88-clearcoat-normal-corrected
out="$PWD/dist/r88-corrected-clearcoat-normal-proof"
test ! -e "$out"
mkdir -p "$out"
finish() {
  rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$out/runner.exit"
  (cd "$out" && find . -type f ! -name SHA256SUMS -printf '%P\0' | sort -z | xargs -0 sha256sum) > "$out/SHA256SUMS"
  exit "$rc"
}
trap finish EXIT
echo "$expected_helper_manifest  $owner/helper-pins.sha256" | sha256sum -c -
sha256sum -c "$owner/helper-pins.sha256" > "$out/helper-check.txt"
python -B "$owner/verify-source.py" --normalized "$normalized" --tree "$tree" --helper "$GITHUB_SHA" > "$out/source-check.json"
python -B "$owner/verify-official.py" "$official" > "$out/official-source.json"
python -B "$owner/oracle.py" --self-test > "$out/pure-oracle.json"
cmp "$owner/expected.json" "$out/pure-oracle.json"
cp "$owner/admitted-r87-origin.json" "$out/admitted-r87-origin.json"
cp "$owner/admitted-r88-old-origin.json" "$out/admitted-r88-old-origin.json"
cp "$owner/lineage.json" "$out/lineage.json"
cp "$owner/source.sha256" "$out/source.sha256"
cp "$owner/helper-pins.sha256" "$out/helper-pins.sha256"
rustc -Vv > "$out/rustc.txt"
cargo -V > "$out/cargo.txt"
python -B -c 'import os,json; print(json.dumps({k:os.environ[k] for k in ("GITHUB_SHA","GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT","GITHUB_JOB","RUNNER_OS","RUNNER_ARCH")},sort_keys=True,indent=2))' > "$out/host.json"
rc=0
cargo +1.101.0 fetch --locked --manifest-path Cargo.toml > "$out/fetch.stdout" 2> "$out/fetch.stderr" || rc=$?
printf '%s\n' "$rc" > "$out/fetch.exit"
test "$rc" = 0
for profile in debug release; do
  d="$out/$profile"
  mkdir -p "$d/clearcoat" "$d/anisotropy"
  args=()
  if test "$profile" = release; then args+=(--release); fi
  rc=0
  cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${args[@]}" --test r88_clearcoat_normal_api --no-run > "$d/api.stdout" 2> "$d/api.stderr" || rc=$?
  printf '%s\n' "$rc" > "$d/api.exit"
  rc=0
  TRIA_R88_CLEARCOAT_NORMAL_RAW="$d/clearcoat" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${args[@]}" --test r88_clearcoat_normal_legacy r88_legacy_clearcoat_scalar_and_baked_controls -- --exact --nocapture --test-threads=1 > "$d/legacy.stdout" 2> "$d/legacy.stderr" || rc=$?
  printf '%s\n' "$rc" > "$d/legacy.exit"
  rc=0
  TRIA_R88_CLEARCOAT_NORMAL_RAW="$d/clearcoat" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${args[@]}" --test r88_clearcoat_normal_desired r88_desired_clearcoat_normal_maps_and_atomic_admission -- --exact --nocapture --test-threads=1 > "$d/desired.stdout" 2> "$d/desired.stderr" || rc=$?
  printf '%s\n' "$rc" > "$d/desired.exit"
  for role in legacy desired; do
    case "$role" in legacy) filter=r87_legacy_anisotropy_scalar_and_baked_controls;; desired) filter=r87_desired_anisotropy_maps_and_atomic_admission;; esac
    rc=0
    TRIA_R87_ANISOTROPY_MAP_RAW="$d/anisotropy" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${args[@]}" --test "r87_anisotropy_map_$role" "$filter" -- --exact --nocapture --test-threads=1 > "$d/r87-$role.stdout" 2> "$d/r87-$role.stderr" || rc=$?
    printf '%s\n' "$rc" > "$d/r87-$role.exit"
  done
done
rc=0
python -B "$owner/verify.py" "$out" > "$out/verified.json" 2> "$out/verify.stderr" || rc=$?
printf '%s\n' "$rc" > "$out/verify.exit"
test "$rc" = 0
git status --porcelain --untracked-files=no > "$out/status-after.txt"
test ! -s "$out/status-after.txt"
