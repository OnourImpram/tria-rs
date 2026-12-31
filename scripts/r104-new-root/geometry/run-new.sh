#!/usr/bin/env bash
set -euo pipefail
W="$(realpath "$1")"
mkdir -p "$2"
E="$(realpath "$2")"
B=af32491d0322505f51a4ea17528c97a077cb59b8
BT=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
T=05674ee3f4062d4f632eee3b4aae661a9e7358b3
cd "$W"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
test "$(git rev-parse 'HEAD^{tree}')" = "$T"
git rev-parse HEAD 'HEAD^{tree}' HEAD^ 'HEAD^^{tree}' > "$E/checkout.txt"
git cat-file commit HEAD > "$E/lane.commit"
git diff-tree --no-commit-id --name-only -r HEAD > "$E/changed-paths.txt"
printf '%s\n' crates/tria-math/src/curve.rs crates/tria-math/tests/r104_catmull_repeated_neighbor.rs scripts/r104-catmull-reference.mjs scripts/verify-r104-catmull-neighbor.py | cmp - "$E/changed-paths.txt"
cat > "$E/source-pins.sha256" <<'PINS'
6e48cc7db4185f653a7d335ec8a5e238582c4ae796b60fd88a4b932c43760cd5  crates/tria-math/src/curve.rs
dd5f2861437630bce79161dc781b393ec1d467b6abb2fa7e41489ac516d3a891  crates/tria-math/tests/r104_catmull_repeated_neighbor.rs
778888b125a1cbf1f3f1e36c91a95b82e6fc7df43734c66adf44d2cf6fc0963e  scripts/r104-catmull-reference.mjs
e90cacae5363d8395b2f1a647e7994dec96573f4d49b085818346c5c17ffa00a  scripts/verify-r104-catmull-neighbor.py
PINS
sha256sum -c "$E/source-pins.sha256" > "$E/source-pins.log"
test "$(git rev-parse HEAD:crates/tria-math/src/curve.rs)" = 2d180b9e3ba3abb497a6f8d0d9d8d54473cf6c24
test "$(git rev-parse HEAD:crates/tria-math/tests/r104_catmull_repeated_neighbor.rs)" = d41aaa63869290913feb307339c6213ead9237bc
test "$(git rev-parse HEAD:scripts/r104-catmull-reference.mjs)" = 3bae4fbb5a790bac4e6d79292ed83373c8695399
test "$(git rev-parse HEAD:scripts/verify-r104-catmull-neighbor.py)" = c0139ad690b401bce701564759e7a73150979b6d
{
  rustc --version
  cargo --version
  python3 --version
} > "$E/tools.txt"
# The actual official reference and OLD controls were already captured once.
# Root independently joins retained admitted originals offline, not rerunning
# or downloading the reference for this candidate.
cat > "$E/prior-origin.json" <<'JSON'
{"mode":"current-only","oldRun":53018363322,"oldJob":164165084365,"oldArtifact":18350229540,"oldZipSha256":"ad649d900a496016297da2317579b9a3e464b869bb589667600714e90a92d0e1","oldLane":"fa3c3c1cd8d63349eec8ef0a57bd44176234788f","oldTree":"610c5c65916043ccd14aa00fef9568c799ed1e42","oldNativeStdoutSha256":"a960a4a11b01c2a9f4b8e2cb04a640b6e0cd68c72003023b3342a8ed08115d19","oldOfficialReferenceSha256":"dd887c280f23f8aea84590b74ca862ba7531e2dc5788e070a0e09e2112508fc1","officialTarSha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9","oldIndependentReceiptSha256":"28a4685f8bff212a162e0fdea366dd8b387b280beccd297da6be5fc64b318d6d","joinPendingOffline":true}
JSON
for profile in debug release; do
  mode=()
  if [[ "$profile" = release ]]; then mode=(--release); fi
  set +e
  cargo test --locked --manifest-path crates/tria-math/Cargo.toml --test r104_catmull_repeated_neighbor "${mode[@]}" -- --nocapture --test-threads=1 > "$E/$profile.stdout" 2> "$E/$profile.stderr"
  code=$?
  set -e
  printf '%s\n' "$code" > "$E/$profile.exit"
  test "$code" = 0
  python3 -B scripts/verify-r104-catmull-neighbor.py --mode corrected --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --exit "$E/$profile.exit" --output "$E/$profile.receipt.json" > "$E/$profile.guard.stdout" 2> "$E/$profile.guard.stderr"
  test ! -s "$E/$profile.guard.stderr"
done
python3 -B - "$E" <<'PY'
import pathlib,re,sys,json
e=pathlib.Path(sys.argv[1])
pattern=r'R104_RAW \w+ \w+ \d+ [a-f0-9]{8} [a-f0-9]{8} [a-f0-9]{8}'
a=sorted(re.findall(pattern,(e/'debug.stdout').read_text()))
b=sorted(re.findall(pattern,(e/'release.stdout').read_text()))
assert len(a)==len(b)==87 and a==b
for k in ('debug','release'):
    r=json.loads((e/(k+'.receipt.json')).read_text())
    assert r['mode']=='corrected' and r['exit']==0 and r['raw_rows']==87
    assert r['prior'] is None and r['reference'] is None
    assert len(r['results'])==6 and set(r['results'].values())=={'ok'}
(e/'native-raw-identical.txt').write_text('87 debug/release raw records literal equal\n')
PY
test -z "$(git status --porcelain --untracked-files=no)"
printf '%s\n' 'R104 CATMULL NEW: exact source, two actual green profiles, 87 literal profile words; original OLD/reference offline join pending' | tee "$E/complete.txt"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
