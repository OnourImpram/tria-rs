#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); group=$2; E=$(realpath -m "$3")
test ! -e "$E"; mkdir -p "$E"
finish() {
 local rc=$?; trap - EXIT
 printf '%s\n' "$rc" > "$E/job.exit"
 if ! (cd "$E" || exit 1; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null); then
  rc=1; printf '%s\n' "$rc" > "$E/job.exit"
 fi
 exit "$rc"
}
trap finish EXIT
test "$GITHUB_EVENT_NAME" = push
test "$GITHUB_REF" = refs/heads/hezarfen/r112-native-gpu-new
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = a1798a619b5c45fdc63608cd39a7bdc0e00757b9
(cd "$P"; sha256sum --strict -c SHA256SUMS) > "$E/helper-pins.txt"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$E/host.txt"
printf '%s\n' "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_JOB" >> "$E/host.txt"
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never
rustc -Vv > "$E/rustc.txt"; cargo -Vv > "$E/cargo.txt"
test "$(rustc --version | cut -d' ' -f2)" = 1.101.0
test "$(cargo --version | cut -d' ' -f2)" = 1.101.0
case "$group" in native) kinds=(cpu geometry assets);; gpu) kinds=(gpu);; *) exit 2;; esac
if [[ "$group" = native ]]; then
 rc=0; cargo fetch --locked --manifest-path Cargo.toml > "$E/fetch.stdout" 2> "$E/fetch.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/fetch.exit"
 test "$rc" = 0
fi
result=0
for kind in "${kinds[@]}"; do
 L="$RUNNER_TEMP/r112-$kind"; O="$E/$kind"; mkdir "$O"
 rc=0; bash "$P/prepare-lane.sh" "$P" "$kind" "$L" > "$O/prepare.stdout" 2> "$O/prepare.stderr" || rc=$?
 printf '%s\n' "$rc" > "$O/prepare.exit"
 if [[ "$rc" != 0 ]]; then
  printf 'not-run\n' > "$O/run.exit"; result=1; continue
 fi
 rc=0
 case "$kind" in
  cpu) (cd "$L"; bash "$P/cpu/run.sh" "$L" "$O/proof" "$P/cpu/verify.py" && python3 -B "$P/cpu/verify-pair.py" "$P/cpu/actual-old-receipt.json" "$O/proof/debug/receipt.json" > "$O/proof/debug/pair.json" && python3 -B "$P/cpu/verify-pair.py" "$P/cpu/actual-old-receipt.json" "$O/proof/release/receipt.json" > "$O/proof/release/pair.json") > "$O/run.stdout" 2> "$O/run.stderr" || rc=$?;;
  geometry|assets) (cd "$L"; bash "$P/run-profile-lanes.sh" "$P" "$kind" "$O/proof") > "$O/run.stdout" 2> "$O/run.stderr" || rc=$?;;
  gpu) (cd "$L"; bash "$P/run-gpu.sh" "$P" "$O/proof") > "$O/run.stdout" 2> "$O/run.stderr" || rc=$?;;
 esac
 printf '%s\n' "$rc" > "$O/run.exit"
 if [[ "$rc" != 0 ]]; then result=1; fi
done
exit "$result"
