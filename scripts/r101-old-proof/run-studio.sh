#!/usr/bin/env bash
set -euo pipefail
T="$GITHUB_WORKSPACE"
B="$RUNNER_TEMP/baseline"
P="$RUNNER_TEMP/pages"
BIND="$T/scripts/r101-old-proof/studio-pages.build.json"
E="$RUNNER_TEMP/evidence"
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
