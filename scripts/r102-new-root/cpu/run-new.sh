#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 3 ]]; then
    echo "usage: run-new.sh CHECKOUT OUTPUT ORIGINAL_OLD_ZIP" >&2
    exit 2
fi
helper=$(cd -- "$(dirname -- "$0")" && pwd)
checkout=$(cd -- "$1" && pwd)
mkdir -p -- "$2"
out=$(cd -- "$2" && pwd)
old_archive=$(realpath -- "$3")
[[ -z $(ls -A -- "$out") ]]
python "$helper/verify-new.py" --source "$checkout" > "$out/source.json"
rustc --version > "$out/rustc.txt"
cargo --version > "$out/cargo.txt"
sha256sum "$helper/verify-new.py" "$helper/run-new.sh" > "$out/helper-sha.txt"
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
python "$helper/verify-new.py" "$checkout" "$out" "$old_archive"
(
    cd "$out"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
)
