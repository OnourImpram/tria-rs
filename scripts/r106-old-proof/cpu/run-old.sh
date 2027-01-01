#!/usr/bin/env bash
set -euo pipefail
L=$(realpath "$1"); T="$2"; E=$(realpath -m "$3"); H=$(dirname "$(realpath "$0")")
B=827fcf19ead697b1dbd6f53f69fdf1b98658bb22
test "$T" = bba0e8b15bd735e6ba1d7c538bddf4e89de52065
test ! -e "$E"; mkdir -p "$E"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = "$T"
test "$(git cat-file -p HEAD | sed -n 's/^parent //p')" = "$B"
test -z "$(git status --porcelain)"
printf '%s\n' "$(git rev-parse HEAD)" "$T" "$B" > "$E/source-origin.txt"
git cat-file -p HEAD > "$E/lane-commit.txt"
printf '%s\n' "cbab2f8eaa1da2b1a55f5e592550128c0ad27ef8c83d01f89d36a4aca981ce69  crates/tria-render/src/raster.rs" "0546e24be603bd796ba2a33ceae61e0d1c87a0f1067a8718f081a05f1643e28f  crates/tria-render/src/r106_line_band_tests.rs" > "$E/frozen-SHA256SUMS"
sha256sum --strict -c "$E/frozen-SHA256SUMS"
printf '%s  %s\n' 178d602caf301b835650483b11afd91ea6dd68f8b3323caf61b448dab203d3ba "$H/verify-old.py" | sha256sum --strict -c -
for profile in debug release; do
  mkdir "$E/$profile"
  flags=()
  if [[ "$profile" == release ]]; then flags+=(--release); fi
  set +e
  R106_LINE_RAW="$E/$profile" cargo test --locked -p tria-render --all-features --lib "${flags[@]}" r106_line_band_tests:: -- --test-threads=1 --nocapture >"$E/$profile/combined.log" 2>&1
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/$profile/exit"
done
python3 "$H/verify-old.py" "$E" > "$E/strict.json"
test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS)
