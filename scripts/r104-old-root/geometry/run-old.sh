#!/usr/bin/env bash
set -euo pipefail
W="$(realpath "$1")"
mkdir -p "$2"
E="$(realpath "$2")"
B=af32491d0322505f51a4ea17528c97a077cb59b8
BT=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
T=610c5c65916043ccd14aa00fef9568c799ed1e42
cd "$W"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
test "$(git rev-parse 'HEAD^{tree}')" = "$T"
git rev-parse HEAD 'HEAD^{tree}' HEAD^ 'HEAD^^{tree}' > "$E/checkout.txt"
git cat-file commit HEAD > "$E/lane.commit"
git diff-tree --no-commit-id --name-only -r HEAD > "$E/changed-paths.txt"
printf '%s\n' crates/tria-math/tests/r104_catmull_repeated_neighbor.rs scripts/r104-catmull-reference.mjs scripts/verify-r104-catmull-neighbor.py | cmp - "$E/changed-paths.txt"
cat > "$E/source-pins.sha256" <<'PINS'
325fa9b758fd848d717a885d711bfb3e79cdd232cdc297f3eb1a889d3e0c7c18  crates/tria-math/src/curve.rs
dd5f2861437630bce79161dc781b393ec1d467b6abb2fa7e41489ac516d3a891  crates/tria-math/tests/r104_catmull_repeated_neighbor.rs
778888b125a1cbf1f3f1e36c91a95b82e6fc7df43734c66adf44d2cf6fc0963e  scripts/r104-catmull-reference.mjs
e90cacae5363d8395b2f1a647e7994dec96573f4d49b085818346c5c17ffa00a  scripts/verify-r104-catmull-neighbor.py
PINS
sha256sum -c "$E/source-pins.sha256" > "$E/source-pins.log"
test "$(git rev-parse HEAD:crates/tria-math/tests/r104_catmull_repeated_neighbor.rs)" = d41aaa63869290913feb307339c6213ead9237bc
test "$(git rev-parse HEAD:scripts/r104-catmull-reference.mjs)" = 3bae4fbb5a790bac4e6d79292ed83373c8695399
test "$(git rev-parse HEAD:scripts/verify-r104-catmull-neighbor.py)" = c0139ad690b401bce701564759e7a73150979b6d
{
  rustc --version
  cargo --version
  node --version
  python3 --version
} > "$E/tools.txt"
# Prefer a common pre-acquired tar if supplied; only this lane otherwise
# downloads the single exact official input. No npm installation or rerun.
tar="${R104_THREE_TAR:-}"
if [[ -z "$tar" ]]; then
  tar="$RUNNER_TEMP/r104-three-0.188.0.tgz"
  curl --fail --silent --show-error --location --max-time 120 --output "$tar" 'https://registry.npmjs.org/three/-/three-0.188.0.tgz'
fi
tar="$(realpath "$tar")"
printf '%s  %s\n' '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9' "$tar" | sha256sum -c > "$E/reference-tar.log"
set +e
node scripts/r104-catmull-reference.mjs "$tar" > "$E/reference.stdout" 2> "$E/reference.stderr"
code=$?
set -e
printf '%s\n' "$code" > "$E/reference.exit"
test "$code" = 0
test ! -s "$E/reference.stderr"
for profile in debug release; do
  mode=()
  if [[ "$profile" = release ]]; then mode=(--release); fi
  set +e
  cargo test --locked --manifest-path crates/tria-math/Cargo.toml --test r104_catmull_repeated_neighbor "${mode[@]}" -- --nocapture --test-threads=1 > "$E/$profile.stdout" 2> "$E/$profile.stderr"
  code=$?
  set -e
  printf '%s\n' "$code" > "$E/$profile.exit"
  test "$code" = 101
  python3 -B scripts/verify-r104-catmull-neighbor.py --mode old --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --exit "$E/$profile.exit" --reference "$E/reference.stdout" --output "$E/$profile.receipt.json" > "$E/$profile.guard.stdout" 2> "$E/$profile.guard.stderr"
  test ! -s "$E/$profile.guard.stderr"
done
# All 87 points are captured as literal float words in each profile.
python3 -B - "$E" <<'PY'
import pathlib,re,sys
e=pathlib.Path(sys.argv[1])
pattern=r'R104_RAW \w+ \w+ \d+ [a-f0-9]{8} [a-f0-9]{8} [a-f0-9]{8}'
a=sorted(re.findall(pattern,(e/'debug.stdout').read_text()))
b=sorted(re.findall(pattern,(e/'release.stdout').read_text()))
assert len(a)==len(b)==87 and a==b
(e/'native-raw-identical.txt').write_text('87 debug/release raw records literal equal\n')
PY
test -z "$(git status --porcelain --untracked-files=no)"
printf '%s\n' 'R104 CATMULL OLD: exact source, two actual expected-red profiles, pinned official oracle, 87 literal profile words' | tee "$E/complete.txt"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
