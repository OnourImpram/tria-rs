#!/usr/bin/env bash
set -Eeuo pipefail
owner=scripts/r98-collider-face-corrected
out="${1:?output path}"
prior="${2:?original old ZIP path}"
[[ ! -e "$out" ]]
mkdir -p "$out"
python3 -B "$owner/verify-source.py" >"$out/source.actual.json"
python3 -B "$owner/verify-corrected.py" "$prior" "$out" --prior-only
capture() {
    local label="$1"
    shift
    printf 'R98_ACTUAL_COMMAND %s ' "$label"
    printf '%q ' "$@"
    printf '\n'
    local rc
    if "$@" >"$out/$label.stdout" 2>"$out/$label.stderr"; then rc=0; else rc=$?; fi
    printf '%s\n' "$rc" >"$out/$label.status"
    cat "$out/$label.stdout"
    cat "$out/$label.stderr" >&2
    printf 'R98_ACTUAL_EXIT %s %s\n' "$label" "$rc"
}
capture fetch cargo fetch --locked
[[ "$(cat "$out/fetch.status")" == 0 ]]
for profile in debug release; do
    flags=()
    [[ "$profile" == debug ]] || flags+=(--release)
    base=(cargo test --locked --offline -p tria-physics "${flags[@]}")
    capture "$profile.compile" "${base[@]}" --test r98_collider_face_admission --no-run
    [[ "$(cat "$out/$profile.compile.status")" == 0 ]]
    capture "$profile.target" "${base[@]}" --test r98_collider_face_admission -- --nocapture --test-threads=1
    capture "$profile.retained0" "${base[@]}" --test r65_ordered_raycast_legacy -- --nocapture --test-threads=1
    capture "$profile.retained1" "${base[@]}" --test r69_mesh_surface_legacy -- --nocapture --test-threads=1
    capture "$profile.retained2" "${base[@]}" --test r69_mesh_surface_scaled_pose -- --nocapture --test-threads=1
    capture "$profile.retained3" "${base[@]}" --test r74_mesh_sweep_legacy -- --nocapture --test-threads=1
    capture "$profile.retained4" "${base[@]}" --test mesh meshes_stop_rays_and_refuse_what_is_not_a_surface -- --exact --nocapture --test-threads=1
    capture "$profile.retained5" "${base[@]}" --test mesh a_moving_mesh_carries_a_body -- --exact --nocapture --test-threads=1
done
python3 -B "$owner/verify-corrected.py" "$prior" "$out"
