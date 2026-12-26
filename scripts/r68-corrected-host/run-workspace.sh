#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?new evidence directory}");test ! -e "$E";mkdir -p "$E"
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags=(--release)
 rc=0
 cargo test --locked --workspace --all-features --no-fail-fast "${flags[@]}" > "$E/$profile.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" > "$E/$profile.exit"
done
python3 -B - "$E" <<'PY' > "$E/receipt.json"
import pathlib,sys,hashlib,re,json
E=pathlib.Path(sys.argv[1]);rows={}
for p in ("debug","release"):
 raw=(E/f"{p}.log").read_bytes();text=raw.decode();rc=int((E/f"{p}.exit").read_text())
 matches=re.findall(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",text)
 assert rc==0 and matches and all(m[0]=="ok" and m[2]=="0" for m in matches)
 assert len(matches)==len([l for l in text.splitlines() if l.startswith("test result:")])
 passed=sum(int(m[1]) for m in matches);failed=sum(int(m[2]) for m in matches);ignored=sum(int(m[3]) for m in matches)
 assert (passed,failed,ignored,len(matches))==(1516,0,13,300),(p,passed,failed,ignored,len(matches))
 rows[p]={"groups":len(matches),"passed":passed,"failed":failed,"ignored":ignored,"filtered":sum(int(m[5]) for m in matches),"logBytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
print(json.dumps({"scope":"Actual locked all-features root workspace, both debug and release. Excludes separate GPU/WASM/Studio/game workspaces and ignored tests; no broad hardware claim.","profiles":rows},sort_keys=True,indent=2))
PY
