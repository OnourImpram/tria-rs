#!/usr/bin/env bash
# Real old Studio bytes are built from pristine R64, test code from current helper.
set -euo pipefail
BASE=$(realpath "${1:?accepted pristine source}")
PAGES=$(realpath "${2:?fresh built Pages}")
E=$(realpath "${3:?evidence directory}")
TEST="$PWD"
BINDING="$E/studio-pages.build.json"
mkdir -p "$E/notice" "$E/skip"
[[ -f "$BINDING" ]]
python3 - "$BASE" "$E/skip/expected-host.json" <<'PY'
import json,os,subprocess,sys
from pathlib import Path
base,out=sys.argv[1:]
g=lambda p,*a:subprocess.check_output(['git','-C',p,*a],text=True).strip()
v={'commit':g('.','rev-parse','HEAD'),'tree':g('.','rev-parse','HEAD^{tree}'),
'buildCommit':g(base,'rev-parse','HEAD'),'buildTree':g(base,'rev-parse','HEAD^{tree}'),
'buildRunId':int(os.environ['GITHUB_RUN_ID']),'buildAttempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'buildJob':os.environ['GITHUB_JOB']}
assert v['commit']==os.environ['GITHUB_SHA']
assert v['buildCommit']=='22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b' and v['buildTree']=='932a4155d861d4b64e1c8369b5b5869dfced3be6'
Path(out).write_text(json.dumps(v,sort_keys=True)+'\n')
PY
set +e
node scripts/r65-studio-notice/notice-browser.cjs "$BASE" "$PAGES/studio/index.html" "$BINDING" "$E/notice" > "$E/notice/actual.json" 2> "$E/notice/actual.stderr"
n=$?
node scripts/r65-studio-skip/skip-browser.cjs "$TEST" "$BASE" "$PAGES" "$BINDING" > "$E/skip/actual.json" 2> "$E/skip/actual.stderr"
s=$?
set -e
printf '%s\n' "$n" > "$E/notice/actual.exit"
printf '%s\n' "$s" > "$E/skip/actual.exit"
# Classify separately and retain both results even when one lane fails.
set +e
python3 -B scripts/r65-studio-notice/verify-notice.py --source "$BASE" --studio "$PAGES/studio/index.html" --binding "$BINDING" --raw "$E/notice/actual.json" --evidence "$E/notice" --runner-exit "$E/notice/actual.exit" --expect old --receipt "$E/notice/receipt.json" > "$E/notice/guard.log" 2> "$E/notice/guard.stderr"
ng=$?
python3 -B scripts/r65-studio-skip/verify-skip.py --raw "$E/skip/actual.json" --runner-exit "$E/skip/actual.exit" --test-source "$TEST" --build-source "$BASE" --pages "$PAGES" --binding "$BINDING" --expected-host "$E/skip/expected-host.json" --expect old > "$E/skip/receipt.json" 2> "$E/skip/guard.stderr"
sg=$?
set -e
printf '%s\n' "$ng" > "$E/notice/guard.exit"
printf '%s\n' "$sg" > "$E/skip/guard.exit"
printf 'notice runner=%s guard=%s; skip runner=%s guard=%s\n' "$n" "$ng" "$s" "$sg"
[[ "$ng" = 0 && "$sg" = 0 ]]
