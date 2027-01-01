#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
W=$(realpath "$1"); E=$(realpath -m "$2"); H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
mkdir -p "$E/raw"; cd "$W"
test "$(git rev-parse HEAD^)" = 827fcf19ead697b1dbd6f53f69fdf1b98658bb22
test "$(git rev-parse HEAD^{tree})" = 252d83d3ca317cbce17698290ad61cf4e01e0782
test -z "$(git status --porcelain)"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
test "$(rustc -V | cut -d' ' -f2)" = 1.101.0
args=(cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r106_custom_instance_tests::r106_actual_custom_instance_uploads -- --ignored --exact --nocapture --test-threads=1)
printf '%q ' "${args[@]}" > "$E/command.txt"; printf '\n' >> "$E/command.txt"
rc=0; TRIA_R106_EXPECT_OLD_RED=1 TRIA_R106_CUSTOM_INSTANCE_RAW="$E/raw" "${args[@]}" > "$E/test.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/exit.txt"; cat "$E/test.log"; test "$rc" = 0
python3 -B "$H/verify-r106-custom-instance.py" --old --raw "$E/raw" --log "$E/test.log" --exit "$E/exit.txt" > "$E/strict-old.json"
cat "$E/strict-old.json"; test -z "$(git status --porcelain)"
