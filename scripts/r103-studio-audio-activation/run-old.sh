#!/usr/bin/env bash
# Old-only exact accepted original Pages HTML + source binding. No fresh build.
set -euo pipefail
[[ $# = 5 ]] || { echo 'usage: run-old.sh TEST_SOURCE BUILD_SOURCE PAGES BINDING EVIDENCE' >&2; exit 2; }
T="$(realpath "$1")"; B="$(realpath "$2")"; P="$(realpath "$3")"; BB="$(realpath "$4")"; E="$(realpath -m "$5")"
S="$T/scripts/r103-studio-audio-activation"
[[ ! -e "$E" ]]; mkdir -p "$E"
manifest(){ ( cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null ); }
finish(){ local rc=$?; trap - EXIT; manifest || rc=1; exit "$rc"; }
trap finish EXIT
cp "$S/old-baseline.json" "$E/origin.json"
python3 -B - "$T" "$B" "$E/expected-host.json" <<'PY'
import json,os,re,subprocess,sys
from pathlib import Path
def source(p):
 c,t=subprocess.check_output(['git','-C',p,'rev-parse','HEAD','HEAD^{tree}']).decode().splitlines()
 assert not subprocess.check_output(['git','-C',p,'status','--porcelain','--untracked-files=no'])
 return dict(commit=c,tree=t)
host,build=source(sys.argv[1]),source(sys.argv[2])
assert host['commit']==os.environ['GITHUB_SHA'] and build==dict(commit='ac966eebf065259d76d2672d8a2316fd93d3de56',tree='45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096')
assert subprocess.check_output(['git','-C',sys.argv[1],'rev-list','--parents','-n','1','HEAD']).decode().split()[1:]==[build['commit']]
run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
assert run>0 and attempt>0 and re.fullmatch('[A-Za-z0-9_-]+',job)
with Path(sys.argv[3]).open('x')as f:json.dump(dict(host=host,build=build,runner=dict(runId=run,attempt=attempt,job=job)),f,sort_keys=True,indent=2);f.write('\n')
PY
cd "$T"
rc=0
node "$S/browser.cjs" "$T" "$B" "$P" "$BB" "$E/origin.json" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr" || rc=$?
printf '%s\n' "$rc" > "$E/actual.exit"
[[ "$rc" == 1 && ! -s "$E/actual.stderr" ]]
rc=0
python3 -B "$S/verify.py" --expect old --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$BB" --origin "$E/origin.json" --expected-origin-sha e42d95de6add98d3d64775a661c42b63844a79b95af6744e41c102602d16f3d0 --expected-host "$E/expected-host.json" --evidence "$E/raw" > "$E/receipt.json" 2> "$E/verify.stderr" || rc=$?
printf '%s\n' "$rc" > "$E/verify.exit"
[[ "$rc" == 0 && ! -s "$E/verify.stderr" ]]
manifest
trap - EXIT
echo 'R103_AUDIO_OLD_HARD_PASS actual_old_red=6 healthy=2 desired=0 real_worklet_and_pcm=1'
