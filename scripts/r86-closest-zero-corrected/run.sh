#!/usr/bin/env bash
set -euo pipefail
E="$(realpath -m "${1:?new output directory}")"
H="$(realpath "${2:?exact scoped helper}")"
T="$(realpath "${3:?official archive}")"
O="$(realpath "${4:?admitted V2 replay artifact}")"
test ! -e "$E"
mkdir "$E"
archive() {
  python3 -B - "$E" <<'PY'
import hashlib,json,pathlib,sys
r=pathlib.Path(sys.argv[1]);rows={p.name:{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(r.iterdir()) if p.is_file() and p.name!="manifest.json"}
(r/"manifest.json").write_text(json.dumps(rows,sort_keys=True,indent=2)+"\n")
PY
}
trap archive EXIT
run() {
  local name="$1" expected="$2"; shift 2
  { printf '%s\t' "$name"; printf '%q ' "$@"; printf '\n'; } >>"$E/commands.log"
  local rc=0
  "$@" >"$E/$name.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" >"$E/$name.exit"
  if [[ "$rc" != "$expected" ]]; then cat "$E/$name.log"; printf 'Unexpected exit %s for %s (expected %s)\n' "$rc" "$name" >&2; exit 1; fi
}
run source 0 python3 -B "$H/verify-source.py"
run versions 0 bash -c 'rustc -Vv && cargo -V && rustfmt -V && cargo clippy -V && node -v && test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)" && test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)" && test "$(node -v)" = "v24.22.3"'
run prior 0 python3 -B "$H/verify-corrected.py" prior "$O" "$T" "$E/prior.json"
run fetch 0 cargo fetch --locked
test "$(wc -c <"$T" | tr -d ' ')" = 4490394
printf '%s  %s\n' '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9' "$T" | sha256sum --check --strict >"$E/official-archive.log"
printf '0\n' >"$E/official-archive.exit"
official="$(mktemp -d)"
tar -xzf "$T" --strip-components=1 -C "$official"
run official 0 node "$H/official.mjs" "$official"
rm -rf -- "$official"
target=r86_closest_surface_exact_zero
tests=(
 r86_desired_exact_axis_edge
 r86_desired_exact_diagonal_degenerate_segment
 r86_desired_exact_diagonal_face
 r86_desired_exact_extreme_tilted_face
 r86_desired_exact_horizontal_face
 r86_desired_exact_tilted_face_and_bvh_tie
 r86_prior_ambiguous_outside_certificates
 r86_prior_invalid_query_topology_and_world_preflight
 r86_prior_ordinary_zero_and_positive_cutoff
)
for profile in debug release; do
  flags=(); [[ "$profile" == release ]] && flags=(--release)
  for t in "${tests[@]}"; do
    run "$profile-$t" 0 cargo test --locked --offline -p tria-geometry --all-features "${flags[@]}" --test "$target" -- "$t" --exact --nocapture --test-threads=1
  done
  run "$profile-retained" 0 cargo test --locked --offline -p tria-geometry --all-features "${flags[@]}" --test r63_closest_surface --test r63_closest_surface_legacy --test r63_closest_surface_rational --test r71_world_surface_desired --test r71_world_surface_legacy -- --nocapture --test-threads=1
done
run guard 0 python3 -B "$H/verify-corrected.py" corrected "$E" "$O" "$T" "$E/receipt.json"
cat "$E/receipt.json"
