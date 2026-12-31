# R101 Studio: whole-scene header exports during a captured gizmo edit

## Contract and evidence boundary

The accepted R100 Studio currently edits the native Stage during pointer motion,
but records a single history transaction only on pointer-up. Cancel restores the
frozen transform. The browser's selected-branch action and native branch writer
already deny a held drag; the whole-scene header JSON/GLB buttons currently do not.
A real keyboard activation while the viewport retains pointer capture can
therefore download a never-committed preview. This is a user-facing browser
transaction-boundary gap, not a native serialization limitation.

The test observes two actual Chromium/Playwright 1.62.1 CPU/WASM lanes, at
1440×900 and a 390×844 touch viewport with an external keyboard. It uses the
already admitted R97 1,312-byte authored two-triangle wire; a trusted file chooser,
selection and actual pointer/admission/translation are required. Desktop uses
mouse down/move and trusted Escape after returning keyboard focus to viewport.
Mobile uses genuine CDP touchStart/touchMove/touchCancel and trusted keyboard
Tab/Shift+Tab/Enter/Space while capture remains. No synthesized DOM click,
prototype patch, native product mutation or fallback fixture is used to produce
the gesture. Passive listeners record actual trusted keys and clicks, including
pointer owner and capture at activation.

Expected **old red** (not a claim of an executed result): both header downloads
actually occur in both lanes, exactly equal the held native whole-scene JSON and
GLB bytes and differ from the pre-gesture authored bytes. The previously
user-opened omissions report is closed by the old leaked JSON activation.
Both cancelled renders return to exact pre-gesture authored state; the later
actual pointer-up commits one transform and one Undo exactly restores it.

Expected **desired green**: while held, both header buttons remain keyboard
focusable with aria-disabled=true and the existing described help explains
"Finish the pointer gizmo edit before exporting the scene." Actual trusted
activation produces no download and signals that existing notice, without
clearing or replacing the last successful JSON omissions report. After end or
cancel the original JSON scope and GLB native readiness text return, and actual
idle/cancelled/committed downloads have exact matching native bytes.

Retained positives in both classifications: built-in GLB denial and built-in
JSON, idle JSON/GLB/selected-branch download, exact held native diagnostic
JSON/packet/whole GLB, native branch writer and browser branch control denial
during owner capture, actual held PNG download with decoded RGBA parity,
actual cancellation and committed export; no new live region, changed focus,
network request, HTTP/JS failure, or address mutation. Existing inert JS-disabled
markup remains. Per lane: 14 raw snapshots, 91 raw capture files, either 11 old
or 9 desired actual downloads; overall 204 old or 200 desired raw files.
The held diagnostics deliberately remain possible; they are not user header
downloads. A partial leak, incorrect gesture, altered prior control or setup
failure is never classified as the intended red.

## Hosted old proof (test-only; no redundant build)

- B: clean exact accepted main `04604566bb3818e2dc8721cf27d21734ddabc000`, tree
  `067aa0537c9001a71e2251ed8ae2c8a498906c2a`.
- H/T: actual clean test-only direct child of B; `HEAD == GITHUB_SHA`. H's
  product template remains byte-for-byte B. Root-owned combined old helper
  can add other lane tests/CI registration, but B is separately immutable and
  source for the complete 332-input actual Studio build binding.
- P: only the exact already accepted main Pages original HTML, from original
  artifact 18286685448 (actual compile run 52857702425, attempt 1, build);
  binding from original browser archive 18285978842, both exact in
  `old-baseline.json`. The orchestrator may transport these verified bytes in
  one common producer; it must authenticate transport separately. **Do not
  substitute a fresh build, PR HTML, or Linux packaged Studio.**
- The old origin argument is literally H's frozen `old-baseline.json`.
  The independent guard checks original pins, actual source/HTML/WASM closure,
  exact host checkout and actual runner identity. Genuine current proof later
  uses the identical observation + verifier, with a separately authenticated
  fresh current origin (schema
  `tria-r101-studio-export-gesture-current-origin-v1`, mode
  `fresh_for_observation`, source, compileOrigin and studio fields).

Run in the actual hosted job with Playwright installed, no fixture runtime
before root admits this frozen source. Produce expected host from actual source
metadata, not from the observed report. Example, with absolute variables
T, B, P, BIND and E (E exists, raw subdirectory does not):

```bash
S="$T/scripts/r101-studio-export-gesture"
O="$S/old-baseline.json"
python -B - "$T" "$B" "$E/expected-host.json" <<'PYHOST'
import json,os,subprocess,sys
T,B,E=sys.argv[1:]
def ct(r):
    c,t=subprocess.check_output(['git','-C',r,'rev-parse','HEAD','HEAD^{tree}']).decode().splitlines()
    return dict(commit=c,tree=t)
h,b=ct(T),ct(B)
assert h['commit']==os.environ['GITHUB_SHA']
with open(E,'x') as f:
    json.dump(dict(host=h,build=b,runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])),f,sort_keys=True,indent=2);f.write('\n')
PYHOST
set +e
node "$S/browser.cjs" "$T" "$B" "$P" "$BIND" "$O" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr"
actual=$?
set -e
printf '%s\n' "$actual" > "$E/actual.exit"
test "$actual" = 1
test ! -s "$E/actual.stderr"
python -B "$S/verify.py" --expect old --raw "$E/actual.json" \
  --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" \
  --pages "$P" --binding "$BIND" --origin "$O" \
  --expected-origin-sha "$(sha256sum "$O" | cut -d' ' -f1)" \
  --expected-host "$E/expected-host.json" --evidence "$E/raw" > "$E/receipt.json"
```

Independent verifier parses every exact raw byte (strict JSON, complete GLB
chunk framing, CRC and non-interlaced PNG unfiltering/decoded pixel parity).
Expected result `observed_uncommitted_scene_header_download`, false target,
actual exit 1. Exit 2/setup failure, a partial result or missing evidence cannot
pass. Preserve full originals and actual provider log. No actual new browser
test is claimed by syntax/parser-only review of this draft.
