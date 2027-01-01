#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
W=$(realpath "$1"); E=$(realpath -m "$2"); H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
mkdir -p "$E"; test ! -e "$E/raw"; mkdir "$E/raw"; cd "$W"
test "$(git rev-parse HEAD^)" = 827fcf19ead697b1dbd6f53f69fdf1b98658bb22
test "$(git rev-parse HEAD^{tree})" = 13a612dd62c446293678b2c76299d55d09461cbc
test -z "$(git status --porcelain)"
test "$(sha256sum crates/tria-wgpu/src/cache.rs | cut -d' ' -f1)" = 29b54ec346921096d635303dab5bb89b41dca3f90438e7ed7b7afad838846043
test "$(sha256sum crates/tria-wgpu/src/gpu.rs | cut -d' ' -f1)" = 9f9ecc91a71976acbd5dea6634338eceafe0e763fa876590e12e4c79a4c9f22b
test "$(sha256sum crates/tria-wgpu/src/r106_custom_instance_tests.rs | cut -d' ' -f1)" = 37e28e1d4d62ae09635e4adeca5afb2696bd3ea55457b8961d684e50dec88ebd
test "$(sha256sum "$H/verify-r106-custom-instance.py" | cut -d' ' -f1)" = 9ffff359d7cfa7fa8c5990429c02b066aa1a3e15312483b46c612037434177ed
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
test "$(rustc -V | cut -d' ' -f2)" = 1.101.0
export CARGO_TERM_COLOR=never
unset TRIA_R106_EXPECT_OLD_RED
args=(cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r106_custom_instance_tests::r106_actual_custom_instance_uploads -- --ignored --exact --nocapture --test-threads=1)
printf '%q ' "${args[@]}" > "$E/command.txt"; printf '\n' >> "$E/command.txt"
rc=0; TRIA_R106_CUSTOM_INSTANCE_RAW="$E/raw" "${args[@]}" > "$E/test.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/exit.txt"; cat "$E/test.log"; test "$rc" = 0
python3 -B "$H/verify-r106-custom-instance.py" --raw "$E/raw" --log "$E/test.log" --exit "$E/exit.txt" > "$E/strict-new.json"
cat "$E/strict-new.json"; test -z "$(git status --porcelain)"
