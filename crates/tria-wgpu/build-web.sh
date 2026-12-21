#!/usr/bin/env sh
# Run from any directory. Requires rustup's wasm32-unknown-unknown standard
# library and the wasm-bindgen CLI matching the pinned dependency.
set -eu
cd "$(dirname "$0")"
case "$(wasm-bindgen --version)" in
  'wasm-bindgen 0.2.105') ;;
  *) echo 'Install wasm-bindgen-cli 0.2.105 to match Cargo.lock.' >&2; exit 1 ;;
esac
target_dir="${CARGO_TARGET_DIR:-target}"
cargo build --locked --release --lib --features demo --target wasm32-unknown-unknown --target-dir "$target_dir"
wasm-bindgen --target web --out-dir web/pkg "$target_dir/wasm32-unknown-unknown/release/tria_wgpu.wasm"
echo 'Serve this crate with python3 -m http.server 8000 --bind 127.0.0.1 --directory web'
