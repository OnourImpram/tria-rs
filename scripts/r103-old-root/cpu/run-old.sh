#!/usr/bin/env bash
set -euo pipefail
[[ $# = 2 ]]
helper=$(cd -- "$(dirname -- "$0")" && pwd)
checkout=$(cd -- "$1" && pwd)
mkdir -p -- "$2"
out=$(cd -- "$2" && pwd)
[[ -z $(ls -A -- "$out") ]]
python "$helper/verify-old.py" --source "$checkout" > "$out/source.json"
rustc -Vv > "$out/rustc.txt"
cargo -V > "$out/cargo.txt"
sha256sum "$helper/verify-old.py" "$helper/run-old.sh" > "$out/helper-sha.txt"
cd "$checkout"
for profile in debug release; do
    p="$out/$profile"; mkdir -p "$p/raw"
    cmd=(cargo test --locked -p tria-render --lib)
    if [[ "$profile" == release ]]; then cmd+=(--release); fi
    cmd+=(r103_raw_point_band_index -- --nocapture --test-threads=1)
    echo "${cmd[*]}" > "$p/command.txt"
    code=0
    TRIA_R103_RAW_POINT_BANDS_RAW="$p/raw" "${cmd[@]}" > "$p/stdout.txt" 2> "$p/stderr.txt" || code=$?
    echo "$code" > "$p/exit.txt"
    cat "$p/stdout.txt"
    tail -n 25 "$p/stderr.txt"
done
python "$helper/verify-old.py" "$checkout" "$out"
(cd "$out"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
