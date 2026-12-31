#!/usr/bin/env bash
set -euo pipefail
T="$1"; B="$2"; P="$3"; BIND="$4"; OUT="$5"
O="$T/scripts/r102-studio-legacy-import-transaction/old-baseline.json"
test ! -e "$OUT"; mkdir -p "$OUT"
python3 - "$OUT/expected-host.json" "$T" "$B" <<'PY'
import json,os,pathlib,subprocess,sys
p,t,b=sys.argv[1:]
def git(r,*a):return subprocess.check_output(['git','-C',r,*a],text=True).strip()
def rec(r):return {'commit':git(r,'rev-parse','HEAD'),'tree':git(r,'rev-parse','HEAD^{tree}')}
pathlib.Path(p).write_text(json.dumps({'host':rec(t),'build':rec(b),'runner':{'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}},sort_keys=True)+'\n')
PY
code=0
node "$T/scripts/r102-studio-legacy-import-transaction/browser.cjs" "$T" "$B" "$P" "$BIND" "$O" "$OUT/raw" > "$OUT/actual.json" 2> "$OUT/actual.stderr" || code=$?
printf '%s\n' "$code" > "$OUT/actual.exit"
test "$code" = 1; test ! -s "$OUT/actual.stderr"
python3 -B "$T/scripts/r102-studio-legacy-import-transaction/verify.py" --expect old --raw "$OUT/actual.json" --runner-exit "$OUT/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$BIND" --origin "$O" --expected-origin-sha "$(sha256sum "$O"|cut -d' ' -f1)" --expected-host "$OUT/expected-host.json" --evidence "$OUT/raw" > "$OUT/receipt.json"
