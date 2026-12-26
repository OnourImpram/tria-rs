#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
P=${2:?product source}; T=${3:?product tree}; B=${4:?accepted base}
test ! -e "$E"
mkdir -p "$E/before" "$E/after"
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test -z "$(git status --porcelain --untracked-files=no)"
git diff --name-status "$B" "$P" > "$E/product-delta.tsv"
git diff --name-only "$B" "$P" -- '*.rs' > "$E/allowed-rust.txt"
test -s "$E/allowed-rust.txt"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; rustfmt --version > "$E/rustfmt.txt"
while IFS= read -r p; do
  test -f "$p"; mkdir -p "$E/before/$(dirname "$p")" "$E/after/$(dirname "$p")"
  cp "$p" "$E/before/$p"
done < "$E/allowed-rust.txt"
manifests=(Cargo.toml crates/tria-wgpu/Cargo.toml crates/tria-wasm/Cargo.toml apps/studio/Cargo.toml apps/showcase-game/Cargo.toml)
for i in "${!manifests[@]}"; do
  cargo fmt --manifest-path "${manifests[$i]}" --all > "$E/format-$i.log" 2>&1
  printf '0\n' > "$E/format-$i.exit"
done
git diff --name-only > "$E/formatted-paths.txt"
while IFS= read -r p; do grep -Fx "$p" "$E/allowed-rust.txt" >/dev/null; done < "$E/formatted-paths.txt"
while IFS= read -r p; do cp "$p" "$E/after/$p"; done < "$E/allowed-rust.txt"
for i in "${!manifests[@]}"; do
  cargo fmt --manifest-path "${manifests[$i]}" --all -- --check > "$E/check-$i.log" 2>&1
  printf '0\n' > "$E/check-$i.exit"
done
git diff --binary > "$E/rustfmt.patch"
git diff --check
python3 -B - "$E" "$P" "$T" "$B" <<'PY'
import hashlib,json,pathlib,sys
e=pathlib.Path(sys.argv[1]); h=lambda b:hashlib.sha256(b).hexdigest()
allowed=(e/'allowed-rust.txt').read_text().splitlines(); changed=(e/'formatted-paths.txt').read_text().splitlines()
rows={}
for p in allowed:
 before=(e/'before'/p).read_bytes(); after=(e/'after'/p).read_bytes()
 assert (before!=after)==(p in changed)
 rows[p]={'beforeBytes':len(before),'beforeSha256':h(before),'afterBytes':len(after),'afterSha256':h(after),'changed':before!=after}
files={p.relative_to(e).as_posix():{'bytes':len(p.read_bytes()),'sha256':h(p.read_bytes())} for p in sorted(e.rglob('*')) if p.is_file()}
(e/'manifest.json').write_text(json.dumps({'source':sys.argv[2],'tree':sys.argv[3],'base':sys.argv[4],'rows':rows,'files':files},indent=2,sort_keys=True)+'\n')
PY
