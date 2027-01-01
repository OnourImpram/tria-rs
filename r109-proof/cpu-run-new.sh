#!/usr/bin/env bash
set -euo pipefail
# Inputs: $1 isolated exact lane repo root; $2 fresh evidence root; $3 frozen verification script.
repo="$(realpath "$1")"
d="$(realpath -m "$2")"
oracle="$(realpath "$3")"
test ! -e "$d"
mkdir -p "$d"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$d/gate.exit"
  if ! (cd "$d" || exit 1; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null); then
    rc=1
    printf '%s\n' "$rc" > "$d/gate.exit"
  fi
  exit "$rc"
}
trap finish EXIT
cd "$repo"
test "$(git rev-parse HEAD^)" = d2ce05970fe1e72fd85031e0190c756adf1bfb98
test "$(git rev-parse HEAD^{tree})" = 76b1ee8e7b2811db1a7f4f1d3fd63e5c236859b8
printf '%s  %s\n' 'f6e1f02b03a519e5bc4d0b5043bcf0231431a2720dec65979461d093dd82cf0f' "$oracle" | sha256sum --strict -c -
printf '%s  %s\n' \
 '4d59721af8b0b1881fe6460751975c84c9090279db7d9ea11dba7fe72a1885d7' 'crates/tria-render/tests/r109_particle_pixel_api.rs' \
 '4f0ecd1a7f59831c5997ef302f981e67c6b8b95b6c3e8732c564c49a25cefd63' 'crates/tria-render/tests/r109_particle_pixel_legacy.rs' \
 '7923a8153042fb55c17517445d8eabb0f9ba21448cefb1655f36572b72bda250' 'crates/tria-render/tests/r109_particle_pixel_support/mod.rs' | sha256sum --strict -c -
printf '%s  %s\n' \
 '80adcaced783d2c2685da06e63e0bc39c25102dc09be957a47d93b7575ccf293' 'crates/tria-render/src/frame.rs' \
 '9f1f10383adf0ee240044550bd3ca3a835bc1b2e945d55c1182f3bdb07d67f85' 'crates/tria-render/src/raster.rs' \
 '18a1cf6fb9c04caff5e2f67bc8e663fdb5059ffc8943728100828ad6c9cdab36' 'crates/tria-render/src/lib.rs' \
 '71ada62749eabd6b388253b4e9ecc89e83c074c2669db6043c83db4200489ddb' 'crates/tria/src/lib.rs' | sha256sum --strict -c -
git rev-parse HEAD HEAD^{tree} HEAD^ > "$d/source-origin.txt"
git status --porcelain --untracked-files=all > "$d/source-status.txt"
test ! -s "$d/source-status.txt"
rustc -Vv > "$d/toolchain.txt"
cargo -V >> "$d/toolchain.txt"
export CARGO_TERM_COLOR=never
for profile in debug release; do
  p="$d/$profile"
  mkdir -p "$p/raw"
  flags=()
  if test "$profile" = release; then flags=(--release); fi
  legacy=0
  export TRIA_R109_PARTICLE_RAW="$p/raw"
  cargo test --locked -p tria-render --test r109_particle_pixel_legacy "${flags[@]}" -- --nocapture --test-threads=1 > "$p/legacy.log" 2>&1 || legacy=$?
  printf '%s\n' "$legacy" > "$p/legacy.exit"
  cat "$p/legacy.log"
  api=0
  cargo test --locked -p tria-render --test r109_particle_pixel_api "${flags[@]}" -- --nocapture --test-threads=1 > "$p/api.log" 2>&1 || api=$?
  printf '%s\n' "$api" > "$p/api.exit"
  cat "$p/api.log"
  unset TRIA_R109_PARTICLE_RAW
done
verified=0
python3 -B "$oracle" "$d" > "$d/independent-receipt.json" 2> "$d/oracle.stderr" || verified=$?
printf '%s\n' "$verified" > "$d/oracle.exit"
cat "$d/oracle.stderr" >&2
test "$verified" = 0
test ! -s "$d/oracle.stderr"
cat "$d/independent-receipt.json"
