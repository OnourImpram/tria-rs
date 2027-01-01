#!/usr/bin/env bash
set -euo pipefail
L=$(realpath "$1"); T="$2"; E=$(realpath -m "$3"); H=$(dirname "$(realpath "$0")")
B=827fcf19ead697b1dbd6f53f69fdf1b98658bb22
test "$T" = 955adb2750fd2ce0dda49b94845e7d65293d3db7
test ! -e "$E"; mkdir -p "$E"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = "$T"
test "$(git cat-file -p HEAD | sed -n 's/^parent //p')" = "$B"
test -z "$(git status --porcelain)"
printf '%s\n' "$(git rev-parse HEAD)" "$T" "$B" > "$E/source-origin.txt"
git cat-file -p HEAD > "$E/lane-commit.txt"
printf '%s\n' "23d6e5ccaeb2dd7604f5df32a2131bcaa88284c319fc77c7812347de0d6e482f  crates/tria-render/src/raster.rs" "0546e24be603bd796ba2a33ceae61e0d1c87a0f1067a8718f081a05f1643e28f  crates/tria-render/src/r106_line_band_tests.rs" "a404c7aa7161ec857b6809b107c3dfb556857dad2edaa806c9acdf8d6fa05797  crates/tria-render/src/r106_line_band_safety_tests.rs" > "$E/frozen-SHA256SUMS"
sha256sum --strict -c "$E/frozen-SHA256SUMS"
printf '%s  %s\n' 96dea6d85c48bcc777d80a69c485f29630a0c934f61b7f1ecae760443d279b6e "$H/verify-new.py" | sha256sum --strict -c -
for profile in debug release; do
  mkdir "$E/$profile"
  flags=()
  if [[ "$profile" == release ]]; then flags+=(--release); fi
  set +e
  R106_LINE_RAW="$E/$profile" cargo test --locked -p tria-render --all-features --lib "${flags[@]}" r106_line_band -- --test-threads=1 --nocapture >"$E/$profile/combined.log" 2>&1
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/$profile/exit"
done
python3 "$H/verify-new.py" "$E" > "$E/strict.json"
test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS)
