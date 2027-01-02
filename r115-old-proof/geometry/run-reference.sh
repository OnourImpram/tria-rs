#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
P=$(realpath "$1"); O=$(realpath -m "$2")
test ! -e "$O"; mkdir "$O"
cd "$O"
archive=three-0.188.0.tgz
args=(curl --fail --silent --show-error --location --max-time 120 --output "$archive" 'https://registry.npmjs.org/three/-/three-0.188.0.tgz')
printf '%q ' "${args[@]}" > fetch.command; printf '\n' >> fetch.command
rc=0; "${args[@]}" > fetch.stdout 2> fetch.stderr || rc=$?
printf '%s\n' "$rc" > fetch.exit; test "$rc" = 0
test "$(wc -c < "$archive")" -eq 4490394
printf '%s  %s\n' '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9' "$archive" | sha256sum --strict -c > archive-pin.txt
tar -xOf "$archive" package/build/three.core.js > three.core.js
tar -xOf "$archive" package/package.json > package.json
test "$(wc -c < three.core.js)" -eq 1500994
printf '%s  %s\n' 'd1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7' three.core.js | sha256sum --strict -c > module-pin.txt
cp "$P/geometry/reference.mjs" .
node --version > node.txt
printf '%s\n' 'node reference.mjs' > command
rc=0; node reference.mjs > stdout 2> stderr || rc=$?
printf '%s\n' "$rc" > exit; test "$rc" = 0; test ! -s stderr
python3 -B - "$P/geometry/verify.py" <<'PYREF' > reference-receipt.json
import hashlib,json,runpy,sys
from pathlib import Path
h=lambda b:hashlib.sha256(b).hexdigest()
expected=runpy.run_path(sys.argv[1])["EXPECTED"]
raw=Path("stdout").read_bytes(); rows=[json.loads(x) for x in raw.decode().splitlines()]
assert rows==[{"label":n,"actual":v,"expected":v} for n,v in expected.items()]
print(json.dumps({"status":"PASS","scope":"official Three r188 authored structural traversal only; JS wider Number is not Rust f32 world overflow parity","rows":10,"stdoutSha256":h(raw),"archiveSha256":h(Path("three-0.188.0.tgz").read_bytes()),"coreSha256":h(Path("three.core.js").read_bytes()),"referenceSha256":h(Path("reference.mjs").read_bytes())},sort_keys=True))
PYREF
