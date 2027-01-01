#!/usr/bin/env bash
# Actual ordinary Pages proof of the narrowly guarded user header exports.
# Reuse the sole existing bound current Studio and installed Playwright.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 ROOT PAGES BINDING EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
[[ ! -e "$E" ]]; mkdir -p "$E"
S="$R/scripts/r101-studio-export-gesture"
cd "$R"
capture() {
  local stdout="$1" stderr="$2" status="$3"; shift 3
  local rc=0
  "$@" >"$stdout" 2>"$stderr" || rc=$?
  printf '%s\n' "$rc" >"$status"; [[ "$rc" = 0 ]]
}
python3 -B "$S/prepare-current.py" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --out "$E" >"$E/prepare.stdout" 2>"$E/prepare.stderr"
[[ ! -s "$E/prepare.stderr" ]]
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$S/browser.cjs" "$R" "$R" "$P" "$B" "$E/origin.json" "$E/raw"
[[ ! -s "$E/actual.stderr" ]]
origin_sha="$(sha256sum "$E/origin.json" | cut -d' ' -f1)"
capture "$E/receipt.json" "$E/verify.stderr" "$E/verify.exit" python3 -B "$S/verify-r109.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$origin_sha" --expected-host "$E/expected-host.json" --evidence "$E/raw"
[[ ! -s "$E/verify.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);r=json.loads((e/'receipt.json').read_text())
b=(e/'actual.json').read_bytes();a=json.loads(b);o=json.loads((e/'origin.json').read_text());h=json.loads((e/'expected-host.json').read_text())
assert r['schema']=='tria-r101-studio-export-gesture-receipt-v1' and r['classification']=='confirmed_header_export_gesture_guard' and r['result']=='desired' and r['actualTargetPassed'] is a['targetPassed'] is True and r['actualRunnerExit']==0
assert r['source']==a['source'] and r['source']['isOld'] is False
assert r['statusSchema']=='r109-authored-metallic-23' and r['statusObserver']==dict(bytes=(Path('scripts/r101-studio-export-gesture/verify-r109.py')).stat().st_size,sha256=hashlib.sha256(Path('scripts/r101-studio-export-gesture/verify-r109.py').read_bytes()).hexdigest())
assert r['source']['host']==r['source']['build']==h['host']==h['build']==o['source']
assert r['source']['runner']==r['source']['compileOrigin']==h['runner']==o['compileOrigin']
assert r['source']['built']==o['studio'] and r['raw']==dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
assert r['rawFiles']==200 and r['snapshotFiles']==182 and r['downloads']==18 and r['noJs']==2 and len(r['lanes'])==2
assert [x['view']for x in r['lanes']]==['desktop','mobile']
for x in r['lanes']:
    assert x['rows']==14 and x['snapshotFiles']==91 and x['downloads']==9
    assert x['heldWholeJsonDenied'] is x['heldWholeGlbDenied'] is x['retainedBranchDenied'] is x['reportPreserved'] is x['cancelRestored'] is x['committedOneUndo'] is True
    assert x['heldDocument']!=x['initialDocument'] and x['heldGlb']!=x['initialGlb'] and x['heldPngExact']['bytes']>0
assert all((e/n).read_bytes()==b'0\n'for n in ('actual.exit','verify.exit'))
assert all((e/n).read_bytes()==b''for n in ('prepare.stderr','actual.stderr','verify.stderr'))
meta={'origin.json','expected-host.json','prepare.stdout','prepare.stderr','actual.json','actual.stderr','actual.exit','receipt.json','verify.stderr','verify.exit'}
assert len(meta)==10 and {x.name for x in e.iterdir()if x.is_file()}==meta
assert len(list((e/'raw').iterdir()))==200 and sum(x.is_file()for x in e.rglob('*'))==210
PY
( cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null )
test "$(wc -l < "$E/SHA256SUMS")" = 210
test -z "$(git status --porcelain --untracked-files=no)"
echo 'R101_PAGES_HEADER_EXPORT_GESTURE_HARD_PASS browser=200 snapshots=182 downloads=18 rows_per_lane=14 nojs=2 manifest=210 archive=211'
