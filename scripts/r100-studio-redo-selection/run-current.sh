#!/usr/bin/env bash
# Actual ordinary Pages proof. No separate WASM/Studio build or npm installation.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 ROOT PAGES BINDING EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
[[ ! -e "$E" ]]; mkdir -p "$E/native-raw"
S="$R/scripts/r100-studio-redo-selection"
cd "$R"
python3 -B "$S/prepare-current.py" --root "$R" --pages "$P" --binding "$B" --out "$E" >"$E/prepare.stdout" 2>"$E/prepare.stderr"
[[ ! -s "$E/prepare.stderr" ]]
# Preserve the ordinary Pages cargo manifest, profile, flags and target dir.
# Earlier native reference gates already compiled the current test binary.
unset TRIA_R100_STUDIO_NATIVE_EVIDENCE
capture() {
  local stdout="$1" stderr="$2" status="$3"; shift 3
  local rc=0
  "$@" >"$stdout" 2>"$stderr" || rc=$?
  printf '%s\n' "$rc" >"$status"; [[ "$rc" = 0 ]]
}
native() {
  local log="$1" status="$2"; shift 2
  local rc=0
  "$@" >"$log" 2>&1 || rc=$?
  printf '%s\n' "$rc" >"$status"; [[ "$rc" = 0 ]]
}
native "$E/native-reference.log" "$E/native-reference.exit" env TRIA_R100_STUDIO_NATIVE_EVIDENCE="$E/native-raw" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r100_redo_selection_tests::r100_native_existing_redo_selection_reference_and_raw_observation -- --exact --nocapture --test-threads=1
native "$E/native-retained.log" "$E/native-retained.exit" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r100_redo_selection_tests::r100_native_retained_sibling_and_authored_visibility_controls -- --exact --nocapture --test-threads=1
native "$E/native-desired.log" "$E/native-desired.exit" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r100_redo_selection_tests::r100_native_desired_redo_reconciles_selected_root_and_descendant -- --exact --nocapture --test-threads=1
capture "$E/browser.json" "$E/browser.stderr" "$E/browser.exit" node "$S/browser.cjs" "$R" "$R" "$P" "$B" "$E/origin.json" "$E/browser-raw"
[[ ! -s "$E/browser.stderr" ]]
origin_sha="$(sha256sum "$E/origin.json" | cut -d' ' -f1)"
capture "$E/receipt.json" "$E/verify.stderr" "$E/verify.exit" python3 -B "$S/verify.py" --expect desired --raw "$E/browser.json" --runner-exit "$E/browser.exit" --test-source "$R" --build-source "$R" --host-source "$R" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$origin_sha" --expected-host "$E/expected-host.json" --evidence "$E/browser-raw" --native-evidence "$E/native-raw" --native-reference-log "$E/native-reference.log" --native-retained-log "$E/native-retained.log" --native-desired-log "$E/native-desired.log" --native-desired-exit "$E/native-desired.exit"
[[ ! -s "$E/verify.stderr" ]]
python3 -B - "$E" <<'PY'
import json,sys
from pathlib import Path
e=Path(sys.argv[1]);r=json.loads((e/'receipt.json').read_text())
assert r['schema']=='tria-r100-studio-redo-selection-independent-v1' and r['result']=='desired' and r['actualTargetPassed'] is True
assert r['native']==dict(rawFiles=33,referencePass=True,desiredPass=True,retainedSiblingAndVisibility=True)
assert r['rawBrowserFiles']==260 and len(r['lanes'])==2
assert all(x['rows']==26 and x['rawFiles']==130 and x['rootAndChildCleared'] is x['survivingPeerOverride'] is x['unaffectedSiblingPreserved'] is x['authoredVisibilityPreserved'] is True for x in r['lanes'])
assert r['source']['testOnly'] is None and r['source']['commit']==r['source']['buildCommit']==r['source']['hostCommit']
assert r['source']['tree']==r['source']['buildTree']==r['source']['hostTree']
assert all((e/n).read_bytes()==b'0\n' for n in ('native-reference.exit','native-retained.exit','native-desired.exit','browser.exit','verify.exit'))
assert len(list((e/'native-raw').iterdir()))==33 and len(list((e/'browser-raw').iterdir()))==260
meta={'origin.json','expected-host.json','prepare.stdout','prepare.stderr','native-reference.log','native-reference.exit','native-retained.log','native-retained.exit','native-desired.log','native-desired.exit','browser.json','browser.stderr','browser.exit','receipt.json','verify.stderr','verify.exit'}
assert len(meta)==16 and {x.name for x in e.iterdir()if x.is_file()}==meta
assert sum(x.is_file()for x in e.rglob('*'))==309
PY
( cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null )
test "$(wc -l < "$E/SHA256SUMS")" = 309
test -z "$(git status --porcelain --untracked-files=no)"
echo 'R100_PAGES_REDO_SELECTION_HARD_PASS native=33 browser=260 rows_per_lane=26 native_reference_tests=1 native_retained_tests=1 native_desired_tests=1 current_raw=293 manifest=309 archive=310'
