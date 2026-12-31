#!/usr/bin/env bash
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
BASE=b81ccdda7a5fadb7279e458c78d9221f6ff46bf8
H="$ROOT/scripts/r102-new-root"
F="$RUNNER_TEMP/r102-format-worktree"
E="$RUNNER_TEMP/format-evidence"
mkdir -p "$E"
finish() { local rc=$?; trap - EXIT; if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi; exit "$rc"; }
trap finish EXIT
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$BASE"
test -z "$(git status --porcelain --untracked-files=no)"
# The original five-lane proof pins are retained; V2's Web correction is irrelevant to formatting.
sha256sum --strict -c "$H/helper-pins.sha256" > "$E/helpers.log"
git worktree add --detach "$F" "$BASE"
for p in "$H/cpu/r102-medium-band-old-proof.patch" "$H/cpu/r102-cpu-medium-band-product.patch" "$H/gpu/combined-from-B.patch" "$H/geometry/r102-lathe-frozen.patch" "$H/geometry/r102-lathe-product.patch" "$H/assets/r102-pcd-rgba-old-only.patch" "$H/sdk/r102-sdk-old-proof.patch" "$H/assets/r102-pcd-rgba-product.patch" "$H/sdk/r102-sdk-product.patch"; do
  git -C "$F" apply --check --index "$p"
  git -C "$F" apply --index "$p"
done
cd "$F"
rust=(crates/tria-geometry/src/advanced.rs crates/tria-geometry/src/pcd.rs crates/tria-geometry/tests/r102_lathe_profile_normals.rs crates/tria-render/src/r102_medium_band_index_tests.rs crates/tria-render/src/raster.rs crates/tria-wasm/src/geometry.rs crates/tria-wasm/src/geometry/r102_index_range_update_tests.rs crates/tria-wgpu/src/cache.rs crates/tria-wgpu/src/gpu.rs crates/tria-wgpu/src/r102_particle_upload_tests.rs crates/tria/tests/r102_pcd_rgba.rs)
printf '%s\n' "${rust[@]}" | sort > "$E/expected-paths.txt"
git diff --cached --name-only -- '*.rs' | sort | diff -u "$E/expected-paths.txt" -
sha256sum "${rust[@]}" > "$E/before.sha256"
git write-tree > "$E/unformatted-tree.txt"
rustc +1.101.0 -Vv > "$E/rustc.txt"
rustfmt +1.101.0 --version > "$E/rustfmt.txt"
cargo +1.101.0 fmt --manifest-path Cargo.toml --package tria-render --package tria-geometry --package tria
cargo +1.101.0 fmt --manifest-path crates/tria-wgpu/Cargo.toml
cargo +1.101.0 fmt --manifest-path crates/tria-wasm/Cargo.toml
cargo +1.101.0 fmt --manifest-path Cargo.toml --package tria-render --package tria-geometry --package tria -- --check
cargo +1.101.0 fmt --manifest-path crates/tria-wgpu/Cargo.toml -- --check
cargo +1.101.0 fmt --manifest-path crates/tria-wasm/Cargo.toml -- --check
git diff --name-only | sort > "$E/changed-paths.txt"
test -z "$(comm -13 "$E/expected-paths.txt" "$E/changed-paths.txt")"
git diff --binary --full-index > "$E/rustfmt.patch"
git diff --check
sha256sum "${rust[@]}" > "$E/after.sha256"
git add "${rust[@]}"
git write-tree > "$E/formatted-tree.txt"
test -z "$(git diff --name-only)"
printf '%s\n' "$GITHUB_SHA" "$BASE" > "$E/host.txt"
echo 'R102 actual format-only scope and checks passed' | tee "$E/complete.txt"
