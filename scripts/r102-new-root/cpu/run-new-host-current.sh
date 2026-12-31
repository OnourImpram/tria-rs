#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 2 ]]; then
    echo "usage: run-new-host-current.sh CHECKOUT OUTPUT" >&2
    exit 2
fi
helper=$(cd -- "$(dirname -- "$0")" && pwd)
checkout=$(cd -- "$1" && pwd)
mkdir -p -- "$2"
out=$(cd -- "$2" && pwd)
[[ -z $(ls -A -- "$out") ]]
python "$helper/verify-new.py" --source "$checkout" > "$out/source.json"
rustc --version > "$out/rustc.txt"
cargo --version > "$out/cargo.txt"
sha256sum "$helper/verify-new.py" "$helper/run-new-host-current.sh" > "$out/helper-sha.txt"
cd "$checkout"
for profile in debug release; do
    p="$out/$profile"
    mkdir -p "$p/raw"
    cmd=(cargo test --locked -p tria-render --lib)
    if [[ "$profile" == release ]]; then cmd+=(--release); fi
    cmd+=(r102_medium_band_index -- --nocapture --test-threads=1)
    echo "${cmd[*]}" > "$p/command.txt"
    code=0
    TRIA_R102_MEDIUM_BANDS_RAW="$p/raw" "${cmd[@]}" > "$p/stdout.txt" 2> "$p/stderr.txt" || code=$?
    echo "$code" > "$p/exit.txt"
    cat "$p/stdout.txt"
    tail -n 25 "$p/stderr.txt"
done
# Hosted execution validates the exact candidate and current raw records only.
# Final admission requires independent root-side literal comparison against
# the original OLD ZIP using the unchanged, full verify-new.py.
python - "$helper/verify-new.py" "$out" <<'PYVERIFY'
import pathlib
import runpy
import sys

v = runpy.run_path(sys.argv[1])
proof = pathlib.Path(sys.argv[2])
debug, debug_raw = v["profile_result"](proof / "debug")
release, release_raw = v["profile_result"](proof / "release")
assert debug_raw == release_raw, "literal raw debug/release mismatch"
print("R102_MEDIUM_NEW_HOST_CURRENT_VERIFIED", 2, 2, 19, 38)
PYVERIFY
(
    cd "$out"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
)
