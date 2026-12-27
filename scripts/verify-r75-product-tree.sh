#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact actual helper checkout}"
test "$(git show -s --format=%P HEAD)" = 'fc25953a97a2f700d39788a3a2e126965c443ab2'
test "$(git rev-parse 'HEAD~1^{tree}')" = '485b9b51192dd42b12de63eee00551ab2f21b729'
test "$(git show -s --format=%P HEAD^)" = 'db618f5321ab32db3543f560f79ed882ce6cdedd'
test "$(git rev-parse 'HEAD~2^{tree}')" = '382e46d2f1027c18528b8040b87d5606d9c46235'
test "$(git show -s --format=%P HEAD~2)" = 'ba75d9d6c4817d943e17d0e7dd5578691ad0b018'
test "$(git rev-parse 'HEAD~3^{tree}')" = 'c55d977e3bf45125f162f242ece00cec75e5e951'
test "$(git show -s --format=%P HEAD~3)" = 'a36f07a7518b4dc631627225895ff6f54f23f13c'
test "$(git rev-parse 'HEAD~4^{tree}')" = '7b8f113a5c4f366cd998b1acbb37eab0e4617496'
test -z "$(git status --porcelain --untracked-files=all)"
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r75-root-fresh/paths.txt
printf "%s  %s\n" "021a57d3ac4445b2e0ba3374afa0f4bbd9ac2eda73fabe02c8c56cdd2b3302cb" scripts/r75-root-fresh/helper-pins.sha256 | sha256sum -c -
sha256sum -c scripts/r75-root-fresh/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2 HEAD~3 HEAD~4
