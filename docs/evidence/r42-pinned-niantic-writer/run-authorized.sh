#!/usr/bin/env bash
# Draft commands only. Execute solely after root authorizes the isolated R42 witness.
# No network, dependency installation, Apple code/data, branch or workflow.
set -euo pipefail
[[ ${TRIA_R42_ALLOW_ISOLATED_EXECUTION:-} == YES ]] || {
  echo "R42 witness not authorized" >&2; exit 2;
}
[[ $# == 3 ]] || { echo "usage: $0 PINNED_SPZ_DIR ISOLATED_DETACHED_TRIA_DIR NEW_RUN_DIR" >&2; exit 2; }
[[ ${TRIA_R42_EXPECTED_SOURCE:-} =~ ^[0-9a-f]{40}$ ]] || { echo "exact Tria source pin required" >&2; exit 2; }
draft=$(cd -- "$(dirname -- "$0")" && pwd -P)
spz=$(cd -- "$1" && pwd -P)
tria=$(cd -- "$2" && pwd -P)
run=$(realpath -m -- "$3")
[[ ! -e "$run" ]] || { echo "fresh output directory required" >&2; exit 2; }
[[ "$run" != "$tria" && "$run" != "$tria/"* && "$run" != "$spz" && "$run" != "$spz/"* ]] || {
  echo "run directory must be outside both source trees" >&2; exit 2;
}
[[ $(git -C "$tria" rev-parse HEAD) == "$TRIA_R42_EXPECTED_SOURCE" ]]
if git -C "$tria" symbolic-ref --quiet HEAD; then
  echo "explicit isolated detached checkout required" >&2; exit 2
fi
[[ -z $(git -C "$tria" status --porcelain=v1 --untracked-files=all) ]]
probe="$tria/crates/tria-splats/tests/r42_pinned_niantic_spz_interop.rs"
[[ ! -e "$probe" ]]
for tool in c++ python3 timeout sha256sum cargo; do command -v "$tool" >/dev/null; done

# All source retrieval must occur separately under root's explicit authority.
# Check each exact immutable upstream blob and MIT LICENSE before compilation.
prepare_json=$(python3 "$draft/witness.py" prepare "$run")
printf '%s\n' "$prepare_json" > "$run/prepare.json"
python3 "$draft/witness.py" check-source "$spz" > "$run/source-pins.json"
printf '%s\n' "$TRIA_R42_EXPECTED_SOURCE" > "$run/tria.expected"
git -C "$tria" rev-parse HEAD > "$run/tria.before"
git -C "$tria" status --porcelain=v1 --untracked-files=all > "$run/tria.status.before"
c++ --version > "$run/compiler.txt"
if command -v pkg-config >/dev/null; then
  pkg-config --modversion zlib libzstd > "$run/libraries.txt" 2>&1 || :
fi
sha256sum "$draft/writer.cc" "$draft/witness.py" "$draft/r42_pinned_niantic_spz_interop.rs" > "$run/draft-inputs.sha256"

# Three exact pinned MIT translation units. No CMake FetchContent, pip, torch,
# or automatic dependency substitution. Missing compiler/libraries => stop.
rc=0
timeout 120s c++ -std=c++17 -O2 -pthread -I"$spz/src/cc" \
  "$draft/writer.cc" "$spz/src/cc/load-spz.cc" "$spz/src/cc/splat-c-types.cc" \
  "$spz/src/cc/splat-types.cc" -lz -lzstd -o "$run/writer" > "$run/compile.log" 2>&1 || rc=$?
printf '%d\n' "$rc" > "$run/compile.exit"
[[ "$rc" == 0 ]]
sha256sum "$run/writer" > "$run/writer.sha256"

rc=0
(ulimit -v 262144; timeout 20s "$run/writer" "$run/fixtures/input.ply" "$run/outputs") \
  > "$run/writer.log" 2>&1 || rc=$?
printf '%d\n' "$rc" > "$run/writer.exit"
[[ "$rc" == 0 ]]
python3 "$draft/witness.py" verify-writer "$run" > "$run/writer-receipt.json"
python3 "$draft/witness.py" check-source "$spz" > "$run/source-pins.after.json"
cmp "$run/source-pins.json" "$run/source-pins.after.json"

# Ephemeral probe only, no git index/ref changes. Existing clean detached source
# must be restored after the one test. Don't run this on a shared checkout/cache.
cleanup() { rm -f -- "$probe"; }
trap cleanup EXIT
cp -- "$draft/r42_pinned_niantic_spz_interop.rs" "$probe"
cmp "$draft/r42_pinned_niantic_spz_interop.rs" "$probe"
sha256sum "$probe" > "$run/native-probe.sha256"
rc=0
(
  cd -- "$tria"
  TRIA_R42_SPZ_DIR="$run" CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 \
    cargo test --locked --offline -p tria-splats --test r42_pinned_niantic_spz_interop -- --nocapture --test-threads=1
) > "$run/native.log" 2>&1 || rc=$?
printf '%d\n' "$rc" > "$run/native.exit"
cleanup
trap - EXIT
git -C "$tria" rev-parse HEAD > "$run/tria.after"
git -C "$tria" status --porcelain=v1 --untracked-files=all > "$run/tria.status.after"
cmp "$run/tria.before" "$run/tria.after"
[[ ! -s "$run/tria.status.before" && ! -s "$run/tria.status.after" ]]
[[ "$rc" == 0 ]]
python3 "$draft/witness.py" verify-native "$run" --expected-tria-source "$TRIA_R42_EXPECTED_SOURCE" > "$run/native-receipt.json"

# Exact artifact provenance. Keep genuine outputs and receipts; the external
# compiled binary can be retained locally only, not promoted to release source.
(cd -- "$run"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
