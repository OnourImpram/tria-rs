#!/usr/bin/env bash
set -euo pipefail
repo="$(realpath "$1")"; d="$(realpath -m "$2")"; guard="$(realpath "$3")"
test ! -e "$d"
mkdir -p "$d"
cd "$repo"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$d/gate.exit"
  if ! (cd "$d" || exit 1; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null); then
    rc=1
    printf '%s\n' "$rc" > "$d/gate.exit"
  fi
  exit "$rc"
}
trap finish EXIT
test "$(git rev-parse HEAD^)" = d2ce05970fe1e72fd85031e0190c756adf1bfb98
test "$(git rev-parse HEAD^{tree})" = d61bbaf9f6698311e912f0d29abb17c98ba5de4a
git rev-parse HEAD HEAD^{tree} HEAD^ > "$d/source-origin.txt"
git status --porcelain --untracked-files=all > "$d/source-status.txt"
test ! -s "$d/source-status.txt"
printf '%s  %s\n' \
  '9534314ace00996dd909fc74ad8230accd0ca1fe6313533c2916408685295a63' crates/tria-render/src/culling.rs \
  'd83b59abb1dcf5c9a913c9726cc2e39f5370bc2f1b3f650b5ab48a11c3048ab1' crates/tria-render/src/frame.rs \
  '20ec4850902d6b61c5867f224cc481cbb88aaad16d77f59cde44bb274c6f01e4' crates/tria-render/src/r109_pose_memo_tests.rs \
  'e5dd249f34215fe5e4e7d3018f738c47f3629dadc484bf04789c87bf34696888' "$guard" \
  > "$d/source-inputs.sha256"
sha256sum --strict -c "$d/source-inputs.sha256"
rustc -Vv > "$d/toolchain.txt"
cargo -V >> "$d/toolchain.txt"
export CARGO_TERM_COLOR=never
for profile in debug release; do
  p="$d/$profile"; mkdir -p "$p/raw"
  flags=()
  if test "$profile" = release; then flags=(--release); fi
  export TRIA_R109_POSE_EVIDENCE="$p/raw"
  rc=0
  cargo test --locked -p tria-render --lib "${flags[@]}" r109_pose_memo_tests:: -- --nocapture --test-threads=1 > "$p/stdout.log" 2> "$p/stderr.log" || rc=$?
  printf '%s\n' "$rc" > "$p/test.exit"
  cat "$p/stdout.log"; cat "$p/stderr.log" >&2
  verified=0
  python3 -B "$guard" --phase old --profile "$profile" --stdout "$p/stdout.log" --stderr "$p/stderr.log" --exit "$p/test.exit" --raw "$p/raw" > "$p/receipt.json" 2> "$p/oracle.stderr" || verified=$?
  printf '%s\n' "$verified" > "$p/oracle.exit"
  cat "$p/oracle.stderr" >&2; cat "$p/receipt.json"
done
for profile in debug release; do
  test "$(cat "$d/$profile/oracle.exit")" = 0
  test ! -s "$d/$profile/oracle.stderr"
done
python3 - "$d" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/'debug/receipt.json').read_text());b=json.loads((p/'release/receipt.json').read_text())
assert a['rows']==b['rows'] and a['raw']==b['raw'] and a['phase']==b['phase']=='old'
print(json.dumps({'status':'PASS','actualProfiles':2,'rawPerProfile':len(a['raw']),'exactCrossProfile':True},sort_keys=True))
PY
