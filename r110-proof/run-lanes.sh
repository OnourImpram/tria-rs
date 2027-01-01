#!/usr/bin/env bash
# Execute independently admitted lanes once. Always preserve partial raw results.
set -euo pipefail
test "$#" = 1
group="$1"
here="$(cd "$(dirname "$0")" && pwd)"
host="$(git -C "$here" rev-parse --show-toplevel)"
case "$group" in native) lanes=(cpu geometry assets);; gpu) lanes=(gpu);; *) exit 2;; esac
out="$GITHUB_WORKSPACE/r110-old-evidence"
work="$RUNNER_TEMP/r110-$group-lane"
mkdir -p "$out"
git -C "$host" rev-parse HEAD HEAD^{tree} HEAD^ > "$out/host-source.txt"
rustc --version --verbose > "$out/rustc-version.txt"
cargo --version --verbose > "$out/cargo-version.txt"
rustup show active-toolchain > "$out/active-toolchain.txt"
test "$(rustc --version | cut -d' ' -f2)" = 1.101.0
test "$(cargo --version | cut -d' ' -f2)" = 1.101.0
(cd "$host"; sha256sum --strict -c r110-proof/SHA256SUMS) > "$out/helper-checks.txt"
if [[ "$group" = gpu ]]; then
    test -f "$VK_ICD_FILENAMES"
    test "$VK_ICD_FILENAMES" = "$VK_DRIVER_FILES"
    test "$WGPU_BACKEND" = vulkan
    printf '%s\n' "$VK_ICD_FILENAMES" > "$out/software-icd-path.txt"
    sha256sum "$VK_ICD_FILENAMES" > "$out/software-icd.sha256"
fi
rc=0
for lane in "${lanes[@]}"; do
    mkdir -p "$out/$lane"
    prep=0
    bash "$here/prepare-lane.sh" "$lane" "$work" "$out/$lane/source" > "$out/$lane/prepare.stdout" 2> "$out/$lane/prepare.stderr" || prep=$?
    printf '%s\n' "$prep" > "$out/$lane/prepare.exit"
    if [[ "$prep" = 0 ]]; then
        run=0
        bash "$here/$lane/run-old.sh" "$work" "$out/$lane/actual" > "$out/$lane/run.stdout" 2> "$out/$lane/run.stderr" || run=$?
        printf '%s\n' "$run" > "$out/$lane/run.exit"
        git -C "$work" status --porcelain > "$out/$lane/end-source-status.txt"
        git -C "$work" rev-parse HEAD HEAD^{tree} HEAD^ > "$out/$lane/end-source-origin.txt"
        if [[ "$run" != 0 || -s "$out/$lane/end-source-status.txt" ]] || ! cmp -s "$out/$lane/source/lane-origin.txt" "$out/$lane/end-source-origin.txt"; then rc=1; fi
    else
        printf 'not-run\n' > "$out/$lane/run.exit"
        rc=1
    fi
    # The target directory lies outside this worktree, reusing locked
    # dependencies and one stable source path across native lane commits.
    if [[ -e "$work" ]]; then
        if ! git -C "$host" worktree remove --force "$work" > "$out/$lane/cleanup.stdout" 2> "$out/$lane/cleanup.stderr"; then rc=1; fi
    fi
    if [[ -e "$work" ]]; then
        rc=1
        break
    fi
done
printf '%s\n' "$rc" > "$out/lanes.exit"
exit "$rc"
