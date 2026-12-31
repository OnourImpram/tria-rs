#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
W="$(realpath "$1")"; E="$(realpath -m "$2")"
B=e962137a1b61ae4a4b923966d8e082dcef0f54ac
BT=5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0
T=1595bb1f37cdb619cb8332d622ad04235c8ca34b
mkdir -p "$E"; cd "$W"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
test "$(git diff --name-only "$B" HEAD)" = $'crates/tria-math/src/mat3.rs\ncrates/tria-math/tests/r105_mat3_quat_scale.rs\nscripts/verify-r105-mat3-quat-scale.py'
printf '%s\n' \
  'a29a5c60808105289f0afbfd3076ebe8df7f825bb405af9f8267689dac590cb6  crates/tria-math/src/mat3.rs' \
  'f1cc254220fbfe0d7a9b87e4967108dcc33233aae403f15e4dbb18a33c850e15  crates/tria-math/tests/r105_mat3_quat_scale.rs' \
  '3aef0ca134735b4e4c3604664e32ed725828d1dce1af63fbf7f3805507b7e11b  scripts/verify-r105-mat3-quat-scale.py' | sha256sum --strict -c -
git rev-parse HEAD HEAD^{tree} HEAD^ > "$E/source.txt"
git cat-file commit HEAD > "$E/lane-commit.txt"
git diff --name-status "$B" HEAD > "$E/source-delta.txt"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
test "$(rustc -V | cut -d' ' -f2)" = 1.101.0
for profile in debug release; do
  P="$E/$profile"; mkdir -p "$P"
  args=(cargo test -p tria-math --test r105_mat3_quat_scale --locked)
  if [[ "$profile" == release ]]; then args+=(--release); fi
  args+=(-- --nocapture --test-threads=1)
  printf '%q ' "${args[@]}" > "$P/command.txt"; printf '\n' >> "$P/command.txt"
  rc=0; "${args[@]}" > "$P/stdout.txt" 2> "$P/stderr.txt" || rc=$?
  printf '%s\n' "$rc" > "$P/exit.txt"
  cat "$P/stdout.txt"; cat "$P/stderr.txt" >&2
  test "$rc" = 0
  ! grep -Eq '^error\[E[0-9]+\]|^error: could not compile|panicked at' "$P/stderr.txt"
  python3 -B scripts/verify-r105-mat3-quat-scale.py new "$P/stdout.txt" "$P/exit.txt" "$P/receipt.json"
  cat "$P/receipt.json"
done
test -z "$(git status --porcelain)"
# Runtime durations can vary; the four actual matrix word rows must not.
python3 -B - "$E" <<'PY'
import json, pathlib, sys
p=pathlib.Path(sys.argv[1])
a,b=(json.loads((p/x/"receipt.json").read_text()) for x in ("debug","release"))
assert a["target_rows"]==b["target_rows"] and a["healthy_controls"]==b["healthy_controls"]
print("R105_MAT3_NEW_BOTH_PROFILES_LITERAL_MATRIX_WORDS_PASS")
PY
