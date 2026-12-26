#!/usr/bin/env bash
# R62 renderer exact focused native recovery; root owns hosted execution.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
profile="${1:?debug or release}"
E=$(realpath -m "${2:?fresh evidence directory}")
mkdir -p "$E"
flags=()
case "$profile" in
    debug) ;;
    release) flags=(--release);;
    *) exit 2;;
esac
P=(cargo test --locked "${flags[@]}" -p tria-render)
capture() {
    local name=$1 rc; shift
    set +e
    "$@" > "$E/$name.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" > "$E/$name.exit"
    tail -5 "$E/$name.log" || true
}
# Keep both original raw inventories even if one subsequent guard fails.
mkdir -p "$E/legacy-raw" "$E/desired-raw"
capture legacy env TRIA_R62_NEAREST_EVIDENCE="$E/legacy-raw" \
    "${P[@]}" --test r62_cpu_nearest_mip_legacy \
    r62_legacy_nearest_level_zero_and_independent_mip_reference -- --exact --nocapture --test-threads=1
capture desired env TRIA_R62_NEAREST_EVIDENCE="$E/desired-raw" \
    "${P[@]}" --test r62_cpu_nearest_mip_desired \
    r62_desired_cpu_nearest_mip_policy -- --exact --nocapture --test-threads=1
capture private-unit "${P[@]}" --lib frame::tests::r62_nearest_mip_represented_ties_and_fallbacks \
    -- --exact --nocapture --test-threads=1
capture prior-gradient "${P[@]}" --lib raster::tests::perspective_mip_gradient_uses_local_quotient_and_relatives \
    -- --exact --nocapture --test-threads=1
capture prior-r43 "${P[@]}" --test r43_cpu_mip_sampling -- --nocapture --test-threads=1
for phase in legacy desired; do
    capture "$phase-guard" python3 -B "$H/verify-r62-cpu-nearest-mip.py" --phase "$phase" \
        --log "$E/$phase.log" --exit "$E/$phase.exit" --raw "$E/$phase-raw" --receipt "$E/$phase-receipt.json"
done
capture parity python3 -B "$H/verify-r62-nearest-mip-old-new.py" \
    --baseline "$H/r62-nearest-mip-baseline-raw-map.json" \
    --legacy "$E/legacy-receipt.json" --desired "$E/desired-receipt.json" \
    --r43-log "$E/prior-r43.log" --r43-exit "$E/prior-r43.exit" \
    --unit-log "$E/private-unit.log" --unit-exit "$E/private-unit.exit" \
    --gradient-log "$E/prior-gradient.log" --gradient-exit "$E/prior-gradient.exit" \
    --receipt "$E/parity-receipt.json"
for name in legacy desired private-unit prior-gradient prior-r43 legacy-guard desired-guard parity; do
    test "$(cat "$E/$name.exit")" = 0
done
printf 'R62_RENDER_CORRECTED profile=%s exits=8 raw_legacy=146 raw_desired=146\n' "$profile" > "$E/terminal.txt"
