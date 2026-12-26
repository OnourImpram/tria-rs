#!/usr/bin/env bash
# Use genuine full target slices already extracted by the cumulative native inventory.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence dir}")
H=$(realpath "${2:?helper dir}")
T=$(realpath "${3:?extracted target dir}")
DEBUG=$(realpath "${4:?genuine full debug log}")
DEBUG_RC=$(realpath "${5:?genuine full debug exit}")
RELEASE=$(realpath "${6:?genuine full release six log}")
RELEASE_RC=$(realpath "${7:?genuine full release six exit}")
fixture="$PWD/crates/tria-animation/tests/r66_clip_retime_desired.rs"
test "$(cat "$DEBUG_RC")" = 0 && test "$(cat "$RELEASE_RC")" = 0
test ! -e "$E"
mkdir -p "$E"
for profile in debug release; do
    if [[ "$profile" == debug ]]; then rc=$DEBUG_RC; else rc=$RELEASE_RC; fi
    for phase in legacy desired; do
        cp "$T/$profile-r66-clip-$phase.log" "$E/$phase-$profile.log"
        cp "$rc" "$E/$phase-$profile.exit"
    done
done
capture() {
    local stem=$1 rc; shift
    set +e
    "$@" >"$E/$stem.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" >"$E/$stem.exit"
}
capture guard python3 -B "$H/verify-r66-clip-retime.py" --mode corrected --dir "$E" --fixture "$fixture" --out "$E/guard.json"
test "$(cat "$E/guard.exit")" = 0 && test -s "$E/guard.json"
capture binding python3 -B "$H/verify-r66-clip-retime-corrected-binding.py" --dir "$E" --old-map "$H/r66-clip-retime-old-actual-map.json" --guard "$H/verify-r66-clip-retime.py" --fixture "$fixture" --debug-full "$DEBUG" --debug-exit "$DEBUG_RC" --release-full "$RELEASE" --release-exit "$RELEASE_RC" --out "$E/binding.json"
test "$(cat "$E/binding.exit")" = 0 && test -s "$E/binding.json"
