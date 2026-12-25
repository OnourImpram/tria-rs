#!/usr/bin/env bash
set -euo pipefail
E=${1:?evidence directory}; FRESH=${2:?official artifact directory}
mkdir -p "$E"; E=$(realpath "$E")
repo=$PWD
P="$FRESH/dist/r59-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz"
REPORT="$FRESH/dist/r59-combined-fresh-web/npm/web-package-report.json"
test "$(wc -c < "$P")" -eq 2678808
printf '%s  %s\n' c7fee5eaf5d6c079f506ad30530ae219e63601653b5efff767947140a0df82ed "$P" 3fca5e79e07839b873d74810168a74effadb997053d2bc94df633ac693148ae3 "$REPORT" | sha256sum -c -
C="$RUNNER_TEMP/r60-sdk-consumer"
mkdir -p "$C/node_modules/@tria-rs/web"
tar -xzf "$P" -C "$C/node_modules/@tria-rs/web" --strip-components=1
cp packages/tria-web/test/r60-texture-readpixels.types.ts "$C/"
printf '{"type":"module"}\n' > "$C/package.json"
python3 - "$C" "$REPORT" > "$E/type-inventory-before.txt" <<'PY'
import hashlib,json,pathlib,sys
pkg=pathlib.Path(sys.argv[1])/"node_modules/@tria-rs/web"
report=json.loads(pathlib.Path(sys.argv[2]).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
rows=[{"path":p.relative_to(pkg).as_posix(),"bytes":len(b),"sha256":sha(b)} for p in sorted(pkg.rglob("*")) if p.is_file() for b in [p.read_bytes()]]
assert rows==report["files"] and len(rows)==70
print(sha(json.dumps([[r["path"],r["sha256"]] for r in rows],separators=(",",":")).encode()))
PY
npm ci --prefix packages/tria-web --ignore-scripts > "$E/npm-ci.log" 2>&1
TS="$repo/packages/tria-web/node_modules/typescript/bin/tsc"
node "$TS" --version > "$E/tsc-version.txt"
for mode in Bundler NodeNext; do
  python3 - "$C" "$mode" <<'PY'
import pathlib,json,sys
c=pathlib.Path(sys.argv[1]);mode=sys.argv[2]
opts={"target":"ES2022","module":"ESNext" if mode=="Bundler" else "NodeNext","moduleResolution":mode,"lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]}
(c/"tsconfig.json").write_text(json.dumps({"compilerOptions":opts,"files":["r60-texture-readpixels.types.ts"]}))
PY
  set +e
  (cd "$C" && node "$TS" --project "$C/tsconfig.json" --pretty false) > "$E/types-$mode.log" 2>&1
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/types-$mode.exit"
done
for mode in base assets; do
  args=(); if [[ "$mode" == assets ]]; then args=(--features assets); fi
  set +e
  cargo test --manifest-path crates/tria-wasm/Cargo.toml --locked --no-default-features "${args[@]}" --lib --no-run --message-format=json r60_ > "$E/native-$mode.log" 2> "$E/native-$mode.stderr"
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/native-$mode.exit"
done
python3 scripts/verify-r60-sdk-compile-red.py "$E" "$REPORT" "$P" "$C" | tee "$E/verified.json"
