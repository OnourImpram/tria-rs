#!/usr/bin/env bash
set -euo pipefail
E=$1
mkdir -p "$E"
rustc -Vv > "$E/rustc.txt"
rustfmt --version > "$E/rustfmt.txt"
for m in Cargo.toml crates/tria-wgpu/Cargo.toml crates/tria-wasm/Cargo.toml apps/studio/Cargo.toml apps/showcase-game/Cargo.toml; do
  cargo fmt --manifest-path "$m" --all
done
for m in Cargo.toml crates/tria-wgpu/Cargo.toml crates/tria-wasm/Cargo.toml apps/studio/Cargo.toml apps/showcase-game/Cargo.toml; do
  cargo fmt --manifest-path "$m" --all -- --check
done
git diff --check
git diff --cached --quiet
test -z "$(git ls-files --others --exclude-standard)"
test -z "$(git diff --summary)"
# Only Rust source changes are permitted; no config, fixture or product data changes.
python3 - "$E" <<'PY'
import subprocess, pathlib, json, sys, hashlib
out=pathlib.Path(sys.argv[1]); paths=subprocess.check_output(['git','diff','--name-only','-z']).decode().split('\0'); paths=[p for p in paths if p]
allowed=set(subprocess.check_output(['git','diff','--name-only','-z','3eba41b06b3085bb5ca7ee531adf694d3da95d39','HEAD~1']).decode().split('\0'))
assert all(p.endswith('.rs') and p in allowed for p in paths),paths
rows=[]
for p in paths:
 old=subprocess.check_output(['git','show',f'HEAD:{p}']); new=pathlib.Path(p).read_bytes()
 rows.append({'path':p,'before_sha256':hashlib.sha256(old).hexdigest(),'after_sha256':hashlib.sha256(new).hexdigest(),'before_bytes':len(old),'after_bytes':len(new)})
(out/'format-map.json').write_text(json.dumps(rows,indent=2)+'\n')
(out/'format.patch').write_bytes(subprocess.check_output(['git','diff','--binary','--full-index','--',*paths]) if paths else b'')
PY
(cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum) > "$E/SHA256SUMS"
