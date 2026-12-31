#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
W="$(realpath "$1")"; E="$(realpath -m "$2")"; H="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
B=e962137a1b61ae4a4b923966d8e082dcef0f54ac
BT=5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0
T=54417055dbc7bbb1b32fbd110e7a5a7c3fe885aa
test ! -e "$E/raw"; mkdir -p "$E/raw"; cd "$W"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
printf '%s\n' \
 'e9635cdfeb3686c3710c77428e3fa9ddf340757b0a157effaddef714a6e14992  crates/tria-wgpu/src/cache.rs' \
 '8c2b624b0e1863b66e3b0fad8df76ff70b551d39cfa4ffce08c3a293e543a530  crates/tria-wgpu/src/gpu.rs' \
 'ee8d5ce1973fb0c909559a42d9260ff69f5d12c69ae8290ec69f60c879b5ac52  crates/tria-wgpu/src/r105_morph_upload_tests.rs' | sha256sum --strict -c -
printf '%s  %s\n' f69010a39e09ec62fb90b89c028f75b11838d3c394b570c26ee12688adc7b2ad "$H/verify-r105-morph.py" | sha256sum --strict -c -
git rev-parse HEAD HEAD^{tree} HEAD^ > "$E/source.txt"
git diff --name-only "$B" HEAD > "$E/source-delta.txt"
test "$(cat "$E/source-delta.txt")" = $'crates/tria-wgpu/src/cache.rs\ncrates/tria-wgpu/src/gpu.rs\ncrates/tria-wgpu/src/r105_morph_upload_tests.rs'
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
test "$(rustc -V | cut -d' ' -f2)" = 1.101.0
args=(cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --lib gpu::r105_morph_upload_tests::r105_actual_morph_weight_uploads -- --exact --ignored --nocapture)
printf '%q ' "${args[@]}" > "$E/command.txt"; printf '\n' >> "$E/command.txt"
unset TRIA_R105_EXPECT_OLD_RED
rc=0; TRIA_R105_MORPH_EVIDENCE="$E/raw" "${args[@]}" > "$E/test.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/exit.txt"
cat "$E/test.log"
test "$rc" = 0
python3 -B "$H/verify-r105-morph.py" --raw "$E/raw" --log "$E/test.log" --exit "$E/exit.txt" > "$E/strict-new.json"
cat "$E/strict-new.json"
test -z "$(git status --porcelain)"
