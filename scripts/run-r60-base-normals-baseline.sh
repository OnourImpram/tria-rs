#!/usr/bin/env bash
# Invoked from exact pinned hosted checkout. Helper-only material; no product writes.
set -euo pipefail
if [[ $# != 5 ]]; then
  echo 'Usage: run-baseline.sh EVIDENCE_DIR GUARD.py COMPARATOR.mjs THREE_ARCHIVE THREE_MODULE' >&2
  exit 2
fi
E=$(realpath -m "$1")
G=$(realpath "$2")
C=$(realpath "$3")
T=$(realpath "$4")
M=$(realpath "$5")
mkdir -p "$E"
for profile in debug release; do
  release=()
  if [[ $profile == release ]]; then release=(--release); fi
  raw="$E/$profile-raw"
  mkdir "$raw"
  for pkg in geometry render; do
    p="$E/$profile-$pkg"
    if TRIA_R60_NORMAL_DIR="$raw" cargo test --locked "${release[@]}" -p "tria-$pkg" --test r60_base_normals_legacy -- --nocapture --test-threads=1 >"$p-legacy.log" 2>&1; then
      rc=0
    else
      rc=$?
    fi
    printf '%s\n' "$rc" >"$p-legacy.exit"
    if cargo test --locked "${release[@]}" -p "tria-$pkg" --test r60_base_normals --no-run --message-format=json >"$p-missing.jsonl" 2>"$p-missing.stderr"; then
      rc=0
    else
      rc=$?
    fi
    printf '%s\n' "$rc" >"$p-missing.exit"
  done
  # Always preserve exact comparator stdout/stderr and actual exit, even setup failures.
  if node "$C" "$T" "$M" "$E/$profile-geometry-legacy.log" >"$E/$profile-r188.json" 2>"$E/$profile-r188.stderr"; then
    rc=0
  else
    rc=$?
  fi
  printf '%s\n' "$rc" >"$E/$profile-r188.exit"
done
if python3 "$G" "$E" >"$E/baseline.json" 2>"$E/baseline.stderr"; then
  rc=0
else
  rc=$?
fi
printf '%s\n' "$rc" >"$E/baseline.exit"
# Require successful independent old runtime and missing API classification, then comparator.
[[ $rc == 0 ]]
[[ $(cat "$E/debug-r188.exit") == 0 && $(cat "$E/release-r188.exit") == 0 ]]
