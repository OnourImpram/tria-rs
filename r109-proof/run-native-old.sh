#!/usr/bin/env bash
set -euo pipefail
B=d2ce05970fe1e72fd85031e0190c756adf1bfb98
T=0100b5101e6cbe2db2de37ffacd7ca805128206b
L=$(realpath "$1")
O=$(realpath -m "$2")
test ! -e "$O"
mkdir "$O"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = "$T"
test "$(git show -s --format=%P HEAD)" = "$B"
test -z "$(git status --porcelain --untracked-files=no)"
printf '%s\n' 'e033bceda63f7a7411d476398c90603b1f4214c529a9fd17629e3c9b624652ef  crates/tria/tests/r109-bmp32-bgrx.tsv' '305952f5178b826be47bf65cfd2f602760095fc152b6226f4297387943b9354c  crates/tria/tests/r109_bmp32_bgrx.rs' '9310ceeb12934d19d716d14d19b167c5e4945b9bbcfc4a9b86df4e321160a28e  scripts/verify-r109-bmp32-bgrx.py' '091ffefd6f688f318d56224f26119048ded09ad0c19ec54466ee9c31caad389d  crates/tria/tests/r87_bmp24.rs' | sha256sum -c -
git rev-parse HEAD HEAD^{tree} > "$O/checkout.txt"
git show -s --format=%P HEAD > "$O/parents.txt"
git diff --name-status "$B" HEAD > "$O/changes.txt"
for file in Cargo.toml crates/tria-assets/src/image_decoders.rs crates/tria-assets/src/model.rs; do
  test "$(sha256sum "$file" | cut -d' ' -f1)" = "$(git show "$B:$file" | sha256sum | cut -d' ' -f1)"
done
cargo -V > "$O/cargo-version.txt"
rustc -Vv > "$O/rustc-version.txt"
status=0
for profile in debug release; do
  args=()
  if [[ $profile = release ]]; then args+=(--release); fi
  result=0
  cargo test --locked -p tria --all-features "${args[@]}" --test r109_bmp32_bgrx -- --nocapture --test-threads=1 > "$O/$profile.stdout" 2> "$O/$profile.stderr" || result=$?
  printf '%s\n' "$result" > "$O/$profile.exit"
  python3 -B scripts/verify-r109-bmp32-bgrx.py --repo "$L" --scope native --phase old --stdout "$O/$profile.stdout" --stderr "$O/$profile.stderr" --exit "$O/$profile.exit" > "$O/$profile.receipt.json" || status=1
done
python3 -B - "$O" <<'PY' || status=1
import sys,json
from pathlib import Path
p=Path(sys.argv[1]);a,b=[json.loads((p/(k+".receipt.json")).read_bytes()) for k in ("debug","release")]
assert a["status"]==b["status"]=="PASS"
assert a["markerSha256"]==b["markerSha256"] and a["rows"]==b["rows"] and a["modelRowsRaw"]==b["modelRowsRaw"] and a["terminalRows"]==b["terminalRows"]
print("R109 old native debug/release exact literal controls verified.")
PY
test -z "$(git status --porcelain --untracked-files=no)"
exit "$status"
