#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
W="$(realpath "$1")"; E="$(realpath -m "$2")"; H="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$E/raw"; cd "$W"
test "$(git rev-parse HEAD^)" = e962137a1b61ae4a4b923966d8e082dcef0f54ac
test "$(git rev-parse HEAD^{tree})" = d2186cd6e09e2bb5dae69a1301286279088a24fc
test -z "$(git status --porcelain)"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
test "$(rustc -V | cut -d' ' -f2)" = 1.101.0
args=(cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --lib gpu::r105_morph_upload_tests::r105_actual_morph_weight_uploads -- --exact --ignored --nocapture)
printf '%q ' "${args[@]}" > "$E/command.txt"; printf '\n' >> "$E/command.txt"
rc=0; TRIA_R105_EXPECT_OLD_RED=1 TRIA_R105_MORPH_EVIDENCE="$E/raw" "${args[@]}" > "$E/test.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/exit.txt"
cat "$E/test.log"
test "$rc" = 0
python3 -B "$H/verify-r105-morph.py" --old --raw "$E/raw" --log "$E/test.log" --exit "$E/exit.txt" > "$E/strict-old.json"
cat "$E/strict-old.json"
test -z "$(git status --porcelain)"
