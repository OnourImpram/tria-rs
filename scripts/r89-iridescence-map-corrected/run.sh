#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1 CARGO_TERM_COLOR=never RUSTUP_TOOLCHAIN=1.101.0 PYTHONDONTWRITEBYTECODE=1
root="$(pwd -P)"
owner="$root/scripts/r89-iridescence-map-corrected"
E="$root/dist/r89-iridescence-map-corrected-proof"
tar="$1"
test -f "$tar"
test ! -e "$E"
mkdir -p "$E"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$E/runner.exit"
  python3 -B - "$E" <<'PY' || rc=1
import hashlib,pathlib,sys
e=pathlib.Path(sys.argv[1]);files=sorted((p for p in e.rglob('*')if p.is_file() and p.name!='SHA256SUMS'),key=lambda p:p.relative_to(e).as_posix())
assert all(not p.is_symlink() for p in e.rglob('*'))
with (e/'SHA256SUMS').open('w',encoding='utf-8',newline='\n') as out:
 for p in files:
  n=p.relative_to(e).as_posix();assert '\n' not in n and '\r' not in n
  out.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+n+'\n')
PY
  exit "$rc"
}
trap finish EXIT
capture() {
  local n="$1" rc=0
  shift
  "$@" > "$E/$n.stdout" 2> "$E/$n.stderr" || rc=$?
  printf '%s\n' "$rc" > "$E/$n.exit"
}
cp "$owner/helper-pins.sha256" "$E/helper-pins.sha256"
sha256sum --strict -c "$owner/helper-pins.sha256" > "$E/helper-check.txt"
cp "$owner/source.sha256" "$E/source.sha256"
cp "$owner/admitted-r88-origin.json" "$E/admitted-r88-origin.json"
cp "$owner/admitted-r89-old-origin.json" "$E/admitted-r89-old-origin.json"
cp "$owner/formatter-origin.json" "$E/formatter-origin.json"
python3 -B "$owner/verify-source.py" > "$E/source-check.json"
cp "$owner/official-source.json" "$E/official-source.json"
python3 -B "$owner/verify-official.py" "$tar" > "$E/official-source-replay.txt"
python3 -B "$owner/oracle.py" --self-test > "$E/pure-oracle.json"
python3 -B - > "$E/host.json" <<'PY'
import json,os
keys=['GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS']
print(json.dumps({k:os.environ[k]for k in keys},sort_keys=True,indent=2))
PY
rustc -Vv > "$E/rustc.txt"
cargo -V > "$E/cargo.txt"
export CARGO_TARGET_DIR="$RUNNER_TEMP/r89-iridescence-map-corrected-cargo"
test ! -e "$CARGO_TARGET_DIR"
manifest="crates/tria-render/Cargo.toml"
capture fetch cargo fetch --locked --manifest-path "$manifest"
for profile in debug release; do
  mkdir -p "$E/$profile" "$E/primary/$profile" "$E/desired/$profile" "$E/retained/$profile/clearcoat"
  flags=()
  if [[ "$profile" == release ]]; then flags=(--release); fi
  capture "$profile/api" cargo test --locked --manifest-path "$manifest" "${flags[@]}" --test r89_iridescence_map_api --no-run
  capture "$profile/legacy" env TRIA_R89_IRIDESCENCE_MAP_RAW="$E/primary/$profile" cargo test --locked --manifest-path "$manifest" "${flags[@]}" --test r89_iridescence_map_legacy -- r89_legacy_iridescence_scalar_and_baked_controls --exact --nocapture --test-threads=1
  capture "$profile/desired" env TRIA_R89_IRIDESCENCE_MAP_RAW="$E/desired/$profile" cargo test --locked --manifest-path "$manifest" "${flags[@]}" --test r89_iridescence_map_desired -- r89_desired_iridescence_maps_and_atomic_admission --exact --nocapture --test-threads=1
  capture "$profile/r88-legacy" env TRIA_R88_CLEARCOAT_NORMAL_RAW="$E/retained/$profile/clearcoat" cargo test --locked --manifest-path "$manifest" "${flags[@]}" --test r88_clearcoat_normal_legacy -- r88_legacy_clearcoat_scalar_and_baked_controls --exact --nocapture --test-threads=1
  capture "$profile/r88-desired" env TRIA_R88_CLEARCOAT_NORMAL_RAW="$E/retained/$profile/clearcoat" cargo test --locked --manifest-path "$manifest" "${flags[@]}" --test r88_clearcoat_normal_desired -- r88_desired_clearcoat_normal_maps_and_atomic_admission --exact --nocapture --test-threads=1
done
git status --porcelain --untracked-files=no > "$E/status-after.txt"
rc=0
python3 -B "$owner/verify.py" "$E" > "$E/verified.json" 2> "$E/verify.stderr" || rc=$?
printf '%s\n' "$rc" > "$E/verify.exit"
cat "$E/verify.stderr"
test "$rc" -eq 0
cat "$E/verified.json"
