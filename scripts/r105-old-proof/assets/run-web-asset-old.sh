#!/usr/bin/env bash
# Test-only R105 public Web old admission; shared canonical consumer is preinstalled by root.
set -euo pipefail
lane=$(realpath "$1")
consumer=$(realpath "$2")
out=$(realpath -m "$3")
base=e962137a1b61ae4a4b923966d8e082dcef0f54ac
test "$(git -C "$lane" rev-parse HEAD^)" = "$base"
test -z "$(git -C "$lane" status --porcelain --untracked-files=no)"
test ! -e "$out"
mkdir -p "$out"
cd "$lane"
cat > "$out/frozen-files.sha256" <<'EOF'
70918259bbf91686b6fae9076459009d84fa40d9d9e07e11d2c53793c9bf0f98  crates/tria-assets/fixtures/r105-morph-quantization.json
5cb87e1576538fb5049e458449b395d9be67cd01356491964d20de8e97833441  packages/tria-web/test/r105-morph-quantization.test.mjs
8337dcc30bfbdef47a21ed064c2d700f7e5bc1f533e5da813ce389795b6dd2cc  scripts/verify-r105-morph-quantization.py
EOF
sha256sum -c "$out/frozen-files.sha256"
cmp "$lane/packages/tria-web/wasm/tria_wasm_gpu_bg.wasm" "$consumer/node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"
cmp "$lane/packages/tria-web/wasm/BUILD_BINDING.json" "$consumer/node_modules/@tria-rs/web/wasm/BUILD_BINDING.json"
python - "$lane" "$consumer" "$out" <<'PY'
import hashlib,json,sys
from pathlib import Path
lane,consumer,out=map(Path,sys.argv[1:])
name="r105-morph-quantization.test.mjs"
source=(lane/"packages/tria-web/test"/name).read_bytes()
pairs=(
 (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
 (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
 (b'"../../../crates/tria-assets/fixtures/r105-morph-quantization.json"',b'"./r105-morph-quantization.json"'),
)
installed=source
for old,new in pairs:
 assert installed.count(old)==1 and installed.count(new)==0
 installed=installed.replace(old,new,1)
inverse=installed
for old,new in reversed(pairs):
 assert inverse.count(new)==1
 inverse=inverse.replace(new,old,1)
assert inverse==source
fixture=consumer/name;corpus=consumer/"r105-morph-quantization.json"
assert not fixture.exists() and not corpus.exists()
wire=(lane/"crates/tria-assets/fixtures/r105-morph-quantization.json").read_bytes()
fixture.write_bytes(installed);corpus.write_bytes(wire)
(out/"source.test.mjs").write_bytes(source);(out/"installed.test.mjs").write_bytes(installed)
record={k:{"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()}for k,v in (("source",source),("installed",installed),("corpus",wire))}
(out/"fixture-transform.json").write_text(json.dumps(record,sort_keys=True)+"\n")
PY
{
 git rev-parse HEAD HEAD^ HEAD^{tree} HEAD^^{tree}
 git diff-tree --no-commit-id --name-status -r HEAD
 node --version
} > "$out/origin.txt"
python scripts/verify-r105-morph-quantization.py --repo "$lane" --phase fixtures > "$out/fixture-oracle.json"
for route in source installed; do
 f="$lane/packages/tria-web/test/r105-morph-quantization.test.mjs"
 if [[ "$route" == installed ]]; then f="$consumer/r105-morph-quantization.test.mjs"; fi
 set +e
 node --test --test-reporter=tap "$f" > "$out/$route.stdout" 2> "$out/$route.stderr"
 code=$?
 set -e
 printf '%s\n' "$code" > "$out/$route.exit"
 python scripts/verify-r105-morph-quantization.py --repo "$lane" --phase old --mode web --stdout "$out/$route.stdout" --stderr "$out/$route.stderr" --exit "$out/$route.exit" --receipt "$out/$route.receipt.json" --raw "$out/$route.raw"
 test "$(sha256sum "$out/$route.raw"|cut -d' ' -f1)" = 1bc4fd3c19f8a86f25e7382682c2f79440896fc9f63c04fce654de7d7c60fa66
done
cmp "$out/source.raw" "$out/installed.raw"
sha256sum -c "$out/frozen-files.sha256"
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$out"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS;sha256sum -c SHA256SUMS)
