#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 2 ]]; then
    echo "usage: run-old.sh CHECKOUT OUTPUT" >&2
    exit 2
fi
helper=$(cd -- "$(dirname -- "$0")" && pwd)
checkout=$(cd -- "$1" && pwd)
mkdir -p -- "$2"
out=$(cd -- "$2" && pwd)
[[ -z $(ls -A -- "$out") ]]
python "$helper/verify-old.py" --source "$checkout" > "$out/source.json"
rustc --version > "$out/rustc.txt"
cargo --version > "$out/cargo.txt"
sha256sum "$helper/verify-old.py" "$helper/run-old.sh" > "$out/helper-sha.txt"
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
python "$helper/verify-old.py" "$checkout" "$out"
(
    cd "$out"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
)
