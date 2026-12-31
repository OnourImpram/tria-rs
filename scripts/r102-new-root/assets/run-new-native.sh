#!/usr/bin/env bash
set -euo pipefail
W="$(realpath "$1")"; E="$(realpath -m "$2")"; G="$(realpath "$3")"; OLD_DEBUG="$(realpath "$4")"; OLD_RELEASE="$(realpath "$5")"
H="$(cd -- "$(dirname -- "$0")" && pwd)"
test ! -e "$E"; mkdir -p "$E"
cd "$W"
python3 -B "$H/verify-new-native.py" --source "$W" > "$E/source.json"
printf '%s  %s\n' d1ff6bb11a6ae60f8c4acc2a19e218f7a962fdbab6b49f65389f10b530d40b23 "$G" \
 50a60072c1f251be4d7b637412569458f0ceb5bc993075ac611c9a834592aa3a "$OLD_DEBUG" \
 fef9e3e7d3fa436442a4399433f6e2c9dafb5a6dc6d7468a02dbbe5b0956dde5 "$OLD_RELEASE" | sha256sum --strict -c -
rustc -Vv > "$E/rustc.txt"
cargo -V > "$E/cargo.txt"
for profile in debug release; do
 flags=(); if [[ "$profile" = release ]]; then flags+=(--release); fi
 code=0
 cmd=(cargo test --locked -p tria --all-features --test r102_pcd_rgba "${flags[@]}" -- --test-threads=1 --nocapture)
 printf '%s\n' "${cmd[*]}" > "$E/$profile.command"
 "${cmd[@]}" > "$E/$profile.stdout" 2> "$E/$profile.stderr" || code=$?
 printf '%s\n' "$code" > "$E/$profile.exit"
 python3 -B "$G" green native --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --status "$E/$profile.exit" --old-native-sha ed31eb16b1941a1c7f251374989e4c9e7efaf7f0b5e59decfaccf880b837b17e > "$E/$profile-receipt.json"
done
for route in geometry facade; do
 if [[ "$route" = geometry ]]; then
  cmd=(cargo test --locked -p tria-geometry --all-features --test r89_pcd_export --test r89_pcd_export_controls --test r93_pcd_organized -- --test-threads=1)
 else
  cmd=(cargo test --locked -p tria --all-features --test r78_pcd_desired --test r78_pcd_legacy --test r80_pcd_lzf -- --test-threads=1)
 fi
 code=0
 printf '%s\n' "${cmd[*]}" > "$E/prior-$route.command"
 "${cmd[@]}" > "$E/prior-$route.stdout" 2> "$E/prior-$route.stderr" || code=$?
 printf '%s\n' "$code" > "$E/prior-$route.exit"
 test "$code" = 0
done
python3 -B "$H/verify-new-native.py" --source "$W" --guard "$G" --old-debug "$OLD_DEBUG" --old-release "$OLD_RELEASE" --output "$E" > "$E/new-joined-receipt.json"
