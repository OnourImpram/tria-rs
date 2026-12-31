#!/usr/bin/env bash
set -euo pipefail
W="$1"; E="$2"; NPM="$3"; TSC="$4"; C="$5"
test ! -e "$E"; test ! -e "$C"; mkdir -p "$E" "$C/node_modules/@tria-rs/web"
test "$(wc -c < "$NPM")" = 3445401
echo "7e795c4bf8b5f9d8d4d93ee1ced6de767fd26d3a39494e60af4d670c29b03ca7  $NPM" | sha256sum --strict -c -
tar --strip-components=1 -xzf "$NPM" -C "$C/node_modules/@tria-rs/web"
printf '{"type":"module"}\n' > "$C/package.json"
cd "$W"
node --version > "$E/node-version.txt"
node "$TSC" --version | tee "$E/ts-version.txt"
grep -Fx 'Version 6.0.2' "$E/ts-version.txt"
python3 -B - "$W" "$C" <<'PY'
import importlib.util,pathlib,sys
w,c=map(pathlib.Path,sys.argv[1:])
def module(path,name):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
assets=module(w/'scripts/verify-r102-pcd-rgba.py','assets')
sdk=module(w/'scripts/verify-r102-index-range-update.py','sdk')
for name,fn in [('r102-pcd-rgba.test.mjs',assets.installed_fixture),('r102-index-range-update.test.mjs',sdk.installed),('r102-index-range-update.types.ts',lambda b:sdk.installed(b,types=True))]:
 p=(w/'packages/tria-web/test'/name)
 (c/name).write_bytes(fn(p.read_bytes()))
PY
for entry in source installed; do
 dir="$W/packages/tria-web/test"; if [[ "$entry" = installed ]]; then dir="$C"; fi
 for scope in sdk assets; do
  file=r102-index-range-update.test.mjs
  if [[ "$scope" = assets ]]; then file=r102-pcd-rgba.test.mjs; fi
  p="$E/$scope-$entry"; code=0
  node --test --test-reporter=tap "$dir/$file" > "$p.stdout" 2> "$p.stderr" || code=$?
  printf '%s\n' "$code" > "$p.exit"
  if [[ "$scope" = sdk ]]; then
   python3 -B scripts/verify-r102-index-range-update.py old "$p.stdout" "$p.stderr" "$code" > "$p.receipt.json"
  else
   python3 -B scripts/verify-r102-pcd-rgba.py old web --stdout "$p.stdout" --stderr "$p.stderr" --status "$p.exit" > "$p.receipt.json"
  fi
 done
 for route in Bundler NodeNext; do
  p="$E/types-$entry-$route"
  python3 - "$p.config.json" "$dir/r102-index-range-update.types.ts" "$route" <<'PY'
import json,pathlib,sys
p,source,route=sys.argv[1:]
conf={'compilerOptions':{'target':'ES2022','module':'ESNext' if route=='Bundler' else 'NodeNext','moduleResolution':route,'lib':['ES2022','DOM'],'strict':True,'skipLibCheck':False,'noEmit':True,'types':[],'allowImportingTsExtensions':True},'files':[source]}
pathlib.Path(p).write_text(json.dumps(conf)+'\n')
PY
  code=0; node "$TSC" --pretty false -p "$p.config.json" > "$p.stdout" 2> "$p.stderr" || code=$?
  printf '%s\n' "$code" > "$p.exit"
  python3 -B scripts/verify-r102-index-range-update.py old "$p.stdout" "$p.stderr" "$code" --types > "$p.receipt.json"
 done
done
