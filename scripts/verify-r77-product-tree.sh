#!/usr/bin/env bash
set -euo pipefail
# This template remains unbound until the exact normalized product tree is accepted.
P='88a99205b50cc00d1e4b1e67aa6510b03574ce84'
N='564c46d8a54854101d5ba71871e5a97ff385d162'
NT='7946872c87bc23b49f4fd1ddeb8403facb224c57'
PT='e6757a6cc2fa4f46369653482e0a66fbb64c17d2'
PRE='c38553d4f697e18642d35cbaf18cdf0d7092df4f'
PRET='15ddcadb9aaccaf1bfeaabe2f6616b7883bc52fc'
T='2e391e6c66dba52570a9d27afa7ab7ee95acef8a'
TT='b22202b6c3970cd533a9db6e6d639b03d819b934'
B='e49421299acf045a49c0c4cb439e5ef04e20bbf7'
BT='6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6'
H="$PWD/scripts/r77-root-corrected"
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:-$(git rev-parse HEAD)}"
test "$(git rev-list --parents -n1 HEAD)" = "$(git rev-parse HEAD) $P"
test "$(git rev-parse "$P^{tree}")" = "$PT"
test "$(git rev-list --parents -n1 "$T")" = "$T $B"
test "$(git rev-parse "$T^{tree}")" = "$TT"
test "$(git rev-parse "$B^{tree}")" = "$BT"
test "$(git rev-list --parents -n1 "$P")" = "$P $N"
test "$(git rev-parse "$N^{tree}")" = "$NT"
test "$(git rev-list --parents -n1 "$N")" = "$N $PRE"
test "$(git diff --name-only "$N" "$P")" = "crates/tria-geometry/src/formats.rs"
printf '%s  %s\n' '383a5e7039ca6039736c76710191faeada33f517934ece1e21f0c336034178d1' crates/tria-geometry/src/formats.rs | sha256sum -c -
test "$(git rev-parse "$PRE^{tree}")" = "$PRET"
test "$(git rev-list --parents -n1 "$PRE")" = "$PRE $T"
test "$(git diff --name-only "$PRE" "$N" | wc -l)" = 22
test "$(git diff --name-only "$B" "$P" | wc -l)" = 48
test "$(wc -l < "$H/product-source.sha256")" = 48
test -z "$(git status --porcelain --untracked-files=all)"
git diff --name-only "$P" HEAD | LC_ALL=C sort > "${RUNNER_TEMP:-/tmp}/r77-helper-actual-paths"
cmp "$H/paths.txt" "${RUNNER_TEMP:-/tmp}/r77-helper-actual-paths"
sha256sum -c "$H/product-source.sha256"
sha256sum -c "$H/helper-pins.sha256"
printf 'helper=%s\nhelper_tree=%s\nproduct=%s\nproduct_tree=%s\ntest=%s\ntest_tree=%s\nbase=%s\nbase_tree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$P" "$PT" "$T" "$TT" "$B" "$BT"
