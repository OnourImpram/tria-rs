#!/usr/bin/env bash
# Exact R103 SDK-only frozen and supplemental native green proof.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 CARGO_TERM_COLOR=never
ROOT="$(cd "${1:?exact lane}" && pwd)"
OUT="${2:?new evidence}"
D="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$OUT"; mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
cd "$ROOT"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
BT=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
LT=feffacfb581b7fe27c21c96de96232ac892237b4
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse "$BASE^{tree}")" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$LT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$OUT" <<'PY'
import hashlib,json,pathlib,shutil,subprocess,sys
out=pathlib.Path(sys.argv[1]);root=pathlib.Path.cwd();S=lambda b:hashlib.sha256(b).hexdigest();G=lambda *a:subprocess.check_output(['git',*a],text=True).strip()
expected={
 'crates/tria-wasm/src/textures.rs':('M','f2893793898f57cb151e9549d61e7c16beac075a9a2bde363569db20b5df172b'),
 'crates/tria-wasm/src/textures/r103_texture_read_region_tests.rs':('A','2f5012f2c14b0553c6dd33fa2b023275ad99a35b8d49c37999e310eb33c408d8'),
 'crates/tria-wasm/tests/r103_texture_read_region_legacy.rs':('A','2cf1d99326ab526ca81a2933c6e1a38e36d7f874e5effd0376545ce6af6ac5ab'),
 'packages/tria-web/README.md':('M','40b339bbb6341449a3ef416b46744f7429d0bc8e120bcbdffc02063522e74d9f'),
 'packages/tria-web/src/engine.ts':('M','09aa36ab06106c20af9de04d7109001cf9b86c235dcd5c453c964593e674c66e'),
 'packages/tria-web/src/types.ts':('M','d862d0697d357e8aaedc3bff5afe4a34626300932f15a640fe51a225a76ac5a7'),
 'packages/tria-web/test/r103-texture-read-region.test.mjs':('A','e0e632bc08941c51e6c03b528d3cf32d64c1245c702e5dd0fc709bdfc9017297'),
 'packages/tria-web/test/r103-texture-read-region.types.ts':('A','20e30410d475bebc23f1ed3b508c593b589a154c6fe00203ebef02640f92428a'),
 'scripts/verify-r103-texture-read-region.py':('A','a6a8413e27c51b1a8f2c4fbd2e945b4ed0b0a055f650341fe9271673171c4205'),
}
assert G('diff','--name-status','HEAD^','HEAD').splitlines()==[v[0]+'\t'+p for p,v in sorted(expected.items())]
for p,(_,h) in expected.items():
 b=(root/p).read_bytes();assert S(b)==h,p;q=out/'changed-source'/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
(out/'provenance.json').write_text(json.dumps({'base':G('rev-parse','HEAD^'),'baseTree':G('rev-parse','HEAD^^{tree}'),'lane':G('rev-parse','HEAD'),'laneTree':G('rev-parse','HEAD^{tree}'),'changedFiles':expected,'frozenPatchSHA256':'db0370816c5f87edccee1f96d8f1ca2c8f8012fbc7f674bdf3ef9feddb51a01c','productPatchSHA256':'ba15f26ad04e618cd00ca6f01debbfb1b36c57d3794792cf0edbfd115e49a639','oldNativeArtifact':18324298248,'oldWebArtifact':18324870888},sort_keys=True,indent=2)+'\n')
PY
rustc -Vv > "$OUT/rustc.txt"; cargo -V > "$OUT/cargo.txt"
grep -q '^rustc 1\.101\.0 ' "$OUT/rustc.txt"
grep -q '^cargo 1\.101\.0 ' "$OUT/cargo.txt"
ok=1
for profile in debug release; do
  for suite in legacy selected; do
    P="$OUT/$profile/$suite";mkdir -p "$P"
    cmd=(cargo test --manifest-path crates/tria-wasm/Cargo.toml --locked)
    [[ "$profile" == debug ]] || cmd+=(--release)
    if [[ "$suite" == legacy ]];then
      cmd+=(--test r103_texture_read_region_legacy -- --exact r103_existing_whole_snapshot_cannot_inspect_large_legal_atlas --nocapture --test-threads=1)
    else
      cmd+=(--lib textures::r103_texture_read_region_tests:: -- --nocapture --test-threads=1)
    fi
    printf '%s\n' "${cmd[*]}" > "$P/command.txt"
    rc=0; "${cmd[@]}" > "$P/stdout.txt" 2> "$P/stderr.txt" || rc=$?
    printf '%s\n' "$rc" > "$P/exit.txt";cat "$P/stdout.txt";cat "$P/stderr.txt"
    if [[ "$suite" == legacy ]];then
      python3 -B scripts/verify-r103-texture-read-region.py green "$P/stdout.txt" "$P/stderr.txt" "$rc" --native > "$P/receipt.json" || ok=0
    else
      python3 -B "$D/verify-native-new.py" "$P/stdout.txt" "$P/stderr.txt" "$P/exit.txt" > "$P/receipt.json" || ok=0
    fi
  done
done
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$OUT";find . -type f ! -name SHA256SUMS -print0|sort -z|xargs -0 sha256sum > SHA256SUMS;sha256sum --strict -c SHA256SUMS >/dev/null)
test "$ok" = 1
cmp "$OUT/debug/legacy/receipt.json" "$OUT/release/legacy/receipt.json"
cmp "$OUT/debug/selected/receipt.json" "$OUT/release/selected/receipt.json"
echo "R103_NATIVE_TEXTURE_REGION_NEW_HARD_PASS profiles=2 legacy=2 selected=6 total=8"
