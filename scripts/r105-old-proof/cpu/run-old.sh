#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
S="$(realpath "$1")"
T="$2"
E="$(realpath -m "$3")"
H="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
B=e962137a1b61ae4a4b923966d8e082dcef0f54ac
BT=5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0
mkdir -p "$E"
cd "$S"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
test "$(git diff --name-only "$B" HEAD)" = $'crates/tria-render/src/r105_splat_band_tests.rs\ncrates/tria-render/src/raster.rs'
printf '%s\n' 'f418f46c7f49441934ea1fbeedfd4338ef99ff9d3aa61063f52e6a99da2942e3  crates/tria-render/src/raster.rs' '2886aa98887420546239398835f0bd1cf84084120f244eeda1648f950a423a25  crates/tria-render/src/r105_splat_band_tests.rs' | sha256sum --strict -c -
printf '%s  %s\n' b7e627911d72c26506d9d8d82db6e4b0dca2f931fc197aa4fa3430550606eda7 "$H/verify-old.py" | sha256sum --strict -c -
git rev-parse HEAD HEAD^{tree} HEAD^ > "$E/source.txt"
git diff --name-only "$B" HEAD > "$E/source-delta.txt"
git cat-file commit HEAD > "$E/lane-commit.txt"
rustc -Vv > "$E/rustc.txt"
cargo -V > "$E/cargo.txt"
test "$(rustc -V | cut -d' ' -f2)" = 1.101.0
for profile in debug release; do
  P="$E/$profile"
  mkdir -p "$P/raw"
  args=(cargo test --locked -p tria-render --lib)
  if [[ "$profile" == release ]]; then args+=(--release); fi
  args+=(r105_splat_band_ -- --nocapture --test-threads=1)
  printf '%q ' "${args[@]}" > "$P/command.txt"
  printf '\n' >> "$P/command.txt"
  rc=0
  TRIA_R105_SPLAT_BANDS_RAW="$P/raw" "${args[@]}" > "$P/test.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$P/exit.txt"
  cat "$P/test.log"
done
test -z "$(git status --porcelain)"
python3 -B "$H/verify-old.py" "$E" > "$E/strict-old.json"
cat "$E/strict-old.json"
(cd "$E"; find . -type f ! -name ROOT-SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > ROOT-SHA256SUMS; sha256sum --strict -c ROOT-SHA256SUMS >/dev/null)
