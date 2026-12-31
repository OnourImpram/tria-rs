#!/usr/bin/env bash
set -euo pipefail
[[ $# = 2 ]]
helper=$(cd -- "$(dirname -- "$0")" && pwd)
checkout=$(cd -- "$1" && pwd)
mkdir -p -- "$2"
out=$(cd -- "$2" && pwd)
[[ -z $(ls -A -- "$out") ]]
python "$helper/verify-new.py" --source "$checkout" > "$out/source.json"
rustc -Vv > "$out/rustc.txt"
cargo -V > "$out/cargo.txt"
sha256sum "$helper/verify-new.py" "$helper/run-new-current.sh" > "$out/helper-sha.txt"
cd "$checkout"
for profile in debug release; do
    p="$out/$profile"; mkdir -p "$p/raw"
    cmd=(cargo test --locked -p tria-render --lib)
    if [[ "$profile" == release ]]; then cmd+=(--release); fi
    frozen=("${cmd[@]}" r103_raw_point_band_index -- --nocapture --test-threads=1)
    echo "${frozen[*]}" > "$p/command.txt"
    code=0
    TRIA_R103_RAW_POINT_BANDS_RAW="$p/raw" "${frozen[@]}" > "$p/stdout.txt" 2> "$p/stderr.txt" || code=$?
    echo "$code" > "$p/exit.txt"
    cat "$p/stdout.txt"; tail -n 25 "$p/stderr.txt"
    safety=("${cmd[@]}" r103_point_band_index_safety -- --nocapture --test-threads=1)
    echo "${safety[*]}" > "$p/safety-command.txt"
    code=0
    "${safety[@]}" > "$p/safety-stdout.txt" 2> "$p/safety-stderr.txt" || code=$?
    echo "$code" > "$p/safety-exit.txt"
    cat "$p/safety-stdout.txt"; tail -n 25 "$p/safety-stderr.txt"
done
python "$helper/verify-new.py" "$checkout" "$out"
(cd "$out"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
