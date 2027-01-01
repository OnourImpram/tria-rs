#!/usr/bin/env bash
# Actual one scoped NEW software Vulkan test; caller owns exact base and test-only tree verification.
set -euo pipefail
[[ $# = 2 ]] || { echo 'usage: run-new.sh SOURCE EVIDENCE' >&2; exit 2; }
R="$(realpath "$1")"; E="$(realpath -m "$2")"; S="$(cd "$(dirname "$0")" && pwd -P)"
[[ ! -e "$E" ]]; mkdir -p "$E"
F=crates/tria-wgpu/tests/r110_custom_raw_topology.rs
[[ "$(sha256sum "$R/$F" | cut -d ' ' -f 1)" = 3bf0bf7eeafdf685b3252ed323e1856fd39d7fa728e263e3916973817ca53c2f ]]
[[ "$(sha256sum "$R/crates/tria-wgpu/src/scene.rs" | cut -d ' ' -f 1)" = 2f281fa9e4ed7032b405890e3f8cfcd4b13e20d6130848cb36793bbff47c0733 ]]
cd "$R"
{ git rev-parse HEAD 'HEAD^{tree}'; } > "$E/source.txt"
cmd=(cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r110_custom_raw_topology r110_visible_raw_custom_shader_topology_requires_typed_denial -- --exact --ignored --nocapture --test-threads=1)
printf '%s\n' "WGPU_BACKEND=vulkan ${cmd[*]}" > "$E/command.txt"
rc=0; WGPU_BACKEND=vulkan "${cmd[@]}" > "$E/stdout.log" 2> "$E/stderr.log" || rc=$?
printf '%s\n' "$rc" > "$E/exit.txt"
verify_rc=0; python3 -B "$S/verify-new.py" "$E/stdout.log" "$E/stderr.log" "$E/exit.txt" > "$E/receipt.json" 2> "$E/guard.stderr" || verify_rc=$?
printf '%s\n' "$verify_rc" > "$E/guard.exit"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null)
[[ "$verify_rc" = 0 && ! -s "$E/guard.stderr" ]]
