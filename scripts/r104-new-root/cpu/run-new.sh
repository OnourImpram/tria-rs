#!/usr/bin/env bash
set -euo pipefail
# Run only on an isolated clean direct-B lane checkout. Inputs are the
# absolute lane directory, an unused absolute output directory, and verifier.
test "$#" -eq 3
lane="$(realpath "$1")"
out="$(realpath -m "$2")"
verify="$(realpath "$3")"
base=af32491d0322505f51a4ea17528c97a077cb59b8
base_tree=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
case "$out/" in "$lane/"*) echo 'Evidence must be outside source' >&2; exit 1;; esac
test ! -e "$out"
mkdir -p "$out"
finalize() {
    local rc=$?
    set +e
    cd "$out"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS
    exit "$rc"
}
trap finalize EXIT
test "$(sha256sum "$verify" | cut -d ' ' -f1)" = 30c83589498873bd93c4a5250fb51f268d02cb69ab11b7d0f850803988014278
cd "$lane"
test "$(git rev-parse HEAD^)" = "$base"
test "$(git rev-parse "$base^{tree}")" = "$base_tree"
test "$(git rev-parse HEAD^{tree})" = 1a98cdf91417747ae0c872179d0282f7ca05c7c6
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$out/source.txt"
git cat-file commit HEAD > "$out/lane.commit"
git diff-tree --no-commit-id --name-only -r HEAD | sort > "$out/changed-paths.txt"
printf '%s\n' crates/tria-render/src/r104_particle_band_safety_tests.rs crates/tria-render/src/r104_particle_band_tests.rs crates/tria-render/src/raster.rs | sort | diff -u - "$out/changed-paths.txt"
test "$(git rev-parse HEAD:crates/tria-render/src/raster.rs)" = d15f2a4056837a197ce00104d445981fccd16471
test "$(git rev-parse HEAD:crates/tria-render/src/r104_particle_band_tests.rs)" = 983d7a185fcbc5e3c49e7432e8aba63bcb5024c0
test "$(git rev-parse HEAD:crates/tria-render/src/r104_particle_band_safety_tests.rs)" = cc1acd4ae445042aa44cac4aa9064755d21c5e49
echo '72a1b82bf0d653146ec388cc42296dfd54e0045aec2833637faf6d60e7a422f8  crates/tria-render/src/raster.rs' > "$out/source.sha256"
echo '0b0a6c9914102c6327698235ba3006e356e81b9235a70370c23b7d5f3ae3812d  crates/tria-render/src/r104_particle_band_tests.rs' >> "$out/source.sha256"
echo '92333c41fdbde168bc39881429b43f285a95dfcab8beb88d580234439c09eb38  crates/tria-render/src/r104_particle_band_safety_tests.rs' >> "$out/source.sha256"
sha256sum -c "$out/source.sha256"
rustc +1.101.0 -Vv > "$out/rustc.txt"
cargo +1.101.0 -V > "$out/cargo.txt"
grep -q '^release: 1\.101\.0$' "$out/rustc.txt"
grep -q '^cargo 1\.101\.0 ' "$out/cargo.txt"
# Retained exact original OLD bytes are joined independently offline.
printf '%s\n' 'old_run=53018363322' 'old_job=164165084311' 'old_artifact=18351931563' 'old_zip_sha256=e390538d335c52cffbb105959a82ee95388f121f7f5aea488324238c592b6efe' 'old_receipt_sha256=2534a5e42f59015cccd52be3b15fa6cab4a449649e9557d28703209bd59ea7aa' > "$out/prior-origin.txt"
for profile in debug release; do
    mkdir -p "$out/$profile/raw"
    flags=()
    if [[ "$profile" == release ]]; then flags+=(--release); fi
    set +e
    TRIA_R104_PARTICLE_BANDS_RAW="$out/$profile/raw" timeout 25m cargo +1.101.0 test --locked -p tria-render --lib "${flags[@]}" r104_particle_band_ -- --nocapture --test-threads=1 > "$out/$profile/test.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" > "$out/$profile/exit"
    cat "$out/$profile/test.log"
done
test -z "$(git status --porcelain)"
python3 "$verify" \
    --debug-log "$out/debug/test.log" --debug-exit "$out/debug/exit" --debug-raw "$out/debug/raw" \
    --release-log "$out/release/test.log" --release-exit "$out/release/exit" --release-raw "$out/release/raw" \
    --output "$out/strict-receipt.json"
