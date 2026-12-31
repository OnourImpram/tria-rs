#!/usr/bin/env bash
set -euo pipefail
W="$(realpath "$1")"; E="$(realpath -m "$2")"; G="$(realpath "$3")"
test ! -e "$E"; mkdir -p "$E"
cd "$W"
test "$(git rev-parse HEAD^)" = b81ccdda7a5fadb7279e458c78d9221f6ff46bf8
test "$(git rev-parse HEAD^{tree})" = ea2932f46435dc45cd68cec2fff4df95a4af5678
test -z "$(git status --porcelain --untracked-files=no)"
printf '%s  %s\n' 775fedec42fcb936f8a06b49610db4e5cb361c4154176225f7c6e103bbefdcee crates/tria/tests/r102_pcd_rgba.rs \
 b13564df878301c26944d47e6824c295cf11ed22f2c039769599a2af8a574f0f packages/tria-web/test/r102-pcd-rgba.test.mjs \
 1d751d1afe5a357f62caac7e6e2feedee89f7621a6c791661534dc651cc622ed scripts/verify-r102-pcd-rgba.py \
 d1ff6bb11a6ae60f8c4acc2a19e218f7a962fdbab6b49f65389f10b530d40b23 "$G" | sha256sum --strict -c -
code=0
cargo test --locked -p tria --all-features --test r102_pcd_rgba --release -- --test-threads=1 --nocapture > "$E/release.stdout" 2> "$E/release.stderr" || code=$?
printf '%s\n' "$code" > "$E/release.exit"
python3 -B "$G" old native --stdout "$E/release.stdout" --stderr "$E/release.stderr" --status "$E/release.exit" --old-native-sha ed31eb16b1941a1c7f251374989e4c9e7efaf7f0b5e59decfaccf880b837b17e > "$E/release-receipt.json"
