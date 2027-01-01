#!/usr/bin/env bash
set -euo pipefail
L=$(realpath "$1"); T="$2"; E=$(realpath -m "$3"); H=$(dirname "$(realpath "$0")")
B=0e579d037f6efdcce8376e1d4838f16261943333
test "$T" = dce48570de7a1907ece77fbf5490a3bf7acc0152
test ! -e "$E"; mkdir -p "$E"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = "$T"
test "$(git cat-file -p HEAD | sed -n 's/^parent //p')" = "$B"
test -z "$(git status --porcelain)"
printf '%s\n' "$(git rev-parse HEAD)" "$T" "$B" > "$E/source-origin.txt"
git cat-file -p HEAD > "$E/lane-commit.txt"
printf '%s\n' "1d9569408e6a08fd0c48421b1e58fc1c41a7e3f3b31c490365242cbf1747ccd7  crates/tria-render/src/raster.rs" "4ec915be51cea888d25d68a25d5054dfd1050cd0af110b1e3048142777358028  crates/tria-render/src/r107_raw_line_primitive_tests.rs" > "$E/frozen-SHA256SUMS"
sha256sum --strict -c "$E/frozen-SHA256SUMS"
printf '%s  %s\n' 60b0e8a2a2fa9bc5595b92cb5c467071587da13ebf4c124efdfeb9dd9bc051dd "$H/verify-old.py" | sha256sum --strict -c -
for profile in debug release; do
  mkdir "$E/$profile"
  flags=()
  if [[ "$profile" == release ]]; then flags+=(--release); fi
  set +e
  R107_RAW_LINE_RAW="$E/$profile" cargo test --locked -p tria-render --all-features --lib "${flags[@]}" r107_raw_line_primitive_tests:: -- --test-threads=1 --nocapture >"$E/$profile/combined.log" 2>&1
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/$profile/exit"
done
python3 "$H/verify-old.py" "$E" old > "$E/strict.json"
test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS)
