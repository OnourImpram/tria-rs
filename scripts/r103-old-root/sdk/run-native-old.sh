#!/usr/bin/env bash
set -euo pipefail
W="$(realpath "${1:?lane}")"; E="$(realpath -m "${2:?evidence}")"; test ! -e "$E"; mkdir -p "$E"
test "$(git -C "$W" rev-parse HEAD^)" = ac966eebf065259d76d2672d8a2316fd93d3de56
test "$(git -C "$W" rev-parse HEAD^{tree})" = 6a06b444c360289546f9cbccfd15c1ec6adbaff7
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
(cd "$W"; sha256sum crates/tria-wasm/tests/r103_texture_read_region_legacy.rs scripts/verify-r103-texture-read-region.py) > "$E/fixture.sha256"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
cd "$W"
ok=1
for profile in debug release; do
  P="$E/$profile";mkdir "$P"
  cmd=(cargo test --manifest-path crates/tria-wasm/Cargo.toml --locked)
  [[ "$profile" == debug ]] || cmd+=(--release)
  cmd+=(--test r103_texture_read_region_legacy -- --exact r103_existing_whole_snapshot_cannot_inspect_large_legal_atlas --nocapture --test-threads=1)
  printf '%s\n' "${cmd[*]}" > "$P/command.txt"
  rc=0; "${cmd[@]}" > "$P/stdout.txt" 2> "$P/stderr.txt" || rc=$?
  printf '%s\n' "$rc" > "$P/exit.txt";cat "$P/stdout.txt";tail -n 25 "$P/stderr.txt"
  python3 -B scripts/verify-r103-texture-read-region.py old "$P/stdout.txt" "$P/stderr.txt" "$rc" --native > "$P/receipt.json" || ok=0
done
(cd "$E";find . -type f ! -name SHA256SUMS -print0|sort -z|xargs -0 sha256sum > SHA256SUMS)
test "$ok" = 1
echo "R103_NATIVE_LEGACY_ATLAS_OLD_HARD_PASS profiles=2"
