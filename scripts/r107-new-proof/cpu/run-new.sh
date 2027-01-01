#!/usr/bin/env bash
set -euo pipefail
L=$(realpath "$1"); T="$2"; E=$(realpath -m "$3"); H=$(dirname "$(realpath "$0")")
B=0e579d037f6efdcce8376e1d4838f16261943333
test "$T" = 9b6d310685165adb8c5c46370f36d803ae1214da
test ! -e "$E"; mkdir -p "$E"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = "$T"
test "$(git cat-file -p HEAD | sed -n 's/^parent //p')" = "$B"
test -z "$(git status --porcelain)"
printf '%s\n' "$(git rev-parse HEAD)" "$T" "$B" > "$E/source-origin.txt"
git cat-file -p HEAD > "$E/lane-commit.txt"
printf '%s\n' "5cb88adef02459387106b2b53be625aec109fca5f889235526435c568b051927  crates/tria-render/src/raster.rs" "4ec915be51cea888d25d68a25d5054dfd1050cd0af110b1e3048142777358028  crates/tria-render/src/r107_raw_line_primitive_tests.rs" "0ec5e78b184a13a4fb7cb2d59b61044fc84a4128410fdcad6bfb831d7e74fdb6  crates/tria-render/src/r107_raw_line_primitive_safety_tests.rs" > "$E/frozen-SHA256SUMS"
sha256sum --strict -c "$E/frozen-SHA256SUMS"
printf '%s  %s\n' 60b0e8a2a2fa9bc5595b92cb5c467071587da13ebf4c124efdfeb9dd9bc051dd "$H/verify-old.py" | sha256sum --strict -c -
printf '%s  %s\n' 8e6d9c0486424fd527cbd7b33c8ea5d13ce278bde483b16dc4710806272b63e5 "$H/verify-new.py" | sha256sum --strict -c -
for profile in debug release; do
  mkdir "$E/$profile"
  flags=()
  if [[ "$profile" == release ]]; then flags+=(--release); fi
  set +e
  R107_RAW_LINE_RAW="$E/$profile" cargo test --locked -p tria-render --all-features --lib "${flags[@]}" r107_raw_line_primitive_tests:: -- --test-threads=1 --nocapture >"$E/$profile/combined.log" 2>&1
  rc=$?
  printf '%s\n' "$rc" > "$E/$profile/exit"
  env -u R107_RAW_LINE_RAW cargo test --locked -p tria-render --all-features --lib "${flags[@]}" r107_raw_line_primitive_safety_tests:: -- --test-threads=1 --nocapture >"$E/$profile-supplement.log" 2>&1
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/$profile-supplement.exit"
done
python3 "$H/verify-new.py" "$E" > "$E/strict.json"
test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS)
