#!/usr/bin/env bash
# Sourced by proof-only jobs on one dedicated control branch; never pushes.
set -euo pipefail
export LC_ALL=C
expected_base=cbb08792f5fd235deb08765d616d39da9b6d7da5
expected_base_tree=17cec5b0d434d328a4d15879d3483603a9ee7715

sha_pin() {
    local file="$1" expected="$2"
    printf '%s  %s\n' "$expected" "$file" | sha256sum -c -
}

begin_lane() {
    local lane="$1"
    test "$BASE" = "$expected_base"
    test "$BASE_TREE" = "$expected_base_tree"
    test "$GITHUB_REF" = refs/heads/proof/r100-corrected-native-v1
    test "$(git -C "$GITHUB_WORKSPACE" rev-parse HEAD)" = "$GITHUB_SHA"
    test "$(git -C "$GITHUB_WORKSPACE" show -s --format=%P HEAD)" = "$BASE"
    test "$(git -C "$GITHUB_WORKSPACE" rev-parse "$BASE^{tree}")" = "$BASE_TREE"
    test -z "$(git -C "$GITHUB_WORKSPACE" status --porcelain --untracked-files=no)"
    # Only the dedicated CI replacement and control payload are on the host.
    git -C "$GITHUB_WORKSPACE" diff --name-only "$BASE" HEAD | while IFS= read -r path; do
        case "$path" in
            .github/workflows/ci.yml|scripts/r100-corrected-native/*|scripts/r100-draw-upload-corrected-proof/*)
                ;;
            *)
                printf 'Unapproved proof host path: %s\n' "$path" >&2
                exit 1
                ;;
        esac
    done
    host_tree="$(git -C "$GITHUB_WORKSPACE" rev-parse HEAD^{tree})"
    printf 'R100_CORRECTED_HOST commit=%s tree=%s parent=%s base_tree=%s\n' \
        "$GITHUB_SHA" "$host_tree" "$BASE" "$BASE_TREE"
    git worktree add --detach "$lane" "$BASE"
    test "$(git -C "$lane" rev-parse HEAD)" = "$BASE"
    test "$(git -C "$lane" rev-parse HEAD^{tree})" = "$BASE_TREE"
    test -z "$(git -C "$lane" status --porcelain --untracked-files=all)"
}

apply_pinned() {
    local lane="$1" patch="$2" sha="$3"
    sha_pin "$patch" "$sha"
    git -C "$lane" apply --check "$patch"
    git -C "$lane" apply "$patch"
}

check_tree() {
    local lane="$1" expected="$2"
    git -C "$lane" add -A
    # Literal frozen unified-diff payloads include context-line whitespace.
    # They are bound by exact hashes/tree, not edited to satisfy source lint.
    git -C "$lane" diff --cached --check -- . ':(exclude)scripts/r100-draw-upload-corrected-proof/*.patch'
    local actual
    actual="$(git -C "$lane" write-tree)"
    printf 'R100_CORRECTED_STAGED_TREE expected=%s actual=%s\n' "$expected" "$actual"
    test "$actual" = "$expected"
}

finish_lane() {
    local lane="$1" expected="$2" name="$3"
    check_tree "$lane" "$expected"
    git -C "$lane" -c user.name='Tria local CI proof' -c user.email='ci-proof@invalid.example' commit \
        -m "R100 corrected $name evidence (lane-local; unpublished)"
    test "$(git -C "$lane" show -s --format=%P HEAD)" = "$BASE"
    test "$(git -C "$lane" rev-parse HEAD^{tree})" = "$expected"
    test -z "$(git -C "$lane" status --porcelain --untracked-files=all)"
    printf 'R100_CORRECTED_LANE name=%s commit=%s tree=%s parent=%s\n' \
        "$name" "$(git -C "$lane" rev-parse HEAD)" "$expected" "$BASE"
    git -C "$lane" diff --name-status "$BASE" HEAD
}
