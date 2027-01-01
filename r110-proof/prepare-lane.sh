#!/usr/bin/env bash
# Worktree materialization. Only a locally created direct merged-main test commit.
set -euo pipefail
test "$#" = 3
kind="$1"
case "$kind" in cpu|geometry|assets|gpu) ;; *) exit 2;; esac
work="$(realpath -m "$2")"
evidence="$(realpath -m "$3")"
here="$(cd "$(dirname "$0")" && pwd)"
host="$(git -C "$here" rev-parse --show-toplevel)"
base=268f35794147bcc4b288dacc5303aee5c48ebc65
base_tree=8410b4e77de159791f5b6b0c06bde1a6b67aae04
test "$(git -C "$host" rev-parse HEAD^)" = "$base"
test "$(git -C "$host" rev-parse "$base^{tree}")" = "$base_tree"
test ! -e "$work"
test ! -e "$evidence"
mkdir -p "$evidence"
expected="$(awk -v lane="$kind" '$1==lane { print $2 }' "$here/lane-trees.tsv")"
test "${#expected}" = 40
git -C "$host" worktree add --detach "$work" "$base"
git -C "$work" apply --index "$here/$kind/lane.patch"
if [[ "$kind" = assets ]]; then git -C "$work" apply --index "$here/assets/observer.patch"; fi
tree="$(git -C "$work" write-tree)"
test "$tree" = "$expected"
git -C "$work" diff --cached --check "$base"
export GIT_AUTHOR_NAME='Tria R110 isolated proof' GIT_AUTHOR_EMAIL='r110-proof@invalid'
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2027-01-01T00:00:00+00:00' GIT_COMMITTER_DATE='2027-01-01T00:00:00+00:00'
commit="$(printf 'R110 isolated OLD test-only %s\n' "$kind" | git -C "$work" commit-tree "$tree" -p "$base")"
git -C "$work" reset --hard "$commit"
test "$(git -C "$work" rev-parse HEAD^)" = "$base"
test "$(git -C "$work" rev-parse HEAD^{tree})" = "$expected"
test -z "$(git -C "$work" status --porcelain)"
git -C "$work" rev-parse HEAD HEAD^{tree} HEAD^ > "$evidence/lane-origin.txt"
git -C "$work" cat-file commit HEAD > "$evidence/lane-commit-object.txt"
git -C "$work" diff-tree --no-commit-id --name-status -r HEAD > "$evidence/lane-paths.txt"
git -C "$work" status --porcelain > "$evidence/lane-status.txt"
