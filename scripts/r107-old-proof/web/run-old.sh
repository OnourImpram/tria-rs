#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
L=$(realpath "$1"); D=$(realpath "$2"); E=$(realpath -m "$3")
H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
test "$(git -C "$L" rev-parse HEAD^)" = 0e579d037f6efdcce8376e1d4838f16261943333
test "$(git -C "$L" rev-parse HEAD^{tree})" = b34bd19732bc18f7cf0eeb0f98eb6c8b6f99b0e7
test ! -e "$E"; mkdir -p "$E"; test -z "$(git -C "$L" status --porcelain)"
python3 -B "$H/web/extract-canonical.py" "$D" "$E"
C=$(mktemp -d "$RUNNER_TEMP/r107-web-consumer.XXXXXX"); printf '{"private":true,"type":"module"}\n' > "$C/package.json"
(cd "$L/packages/tria-web"; npm ci --ignore-scripts --no-audit --no-fund) > "$E/compiler-install.stdout" 2> "$E/compiler-install.stderr"
(cd "$C"; npm install --offline --ignore-scripts --no-audit --no-fund --no-save --no-package-lock "$E/canonical-old-main.tgz") > "$E/canonical-install.stdout" 2> "$E/canonical-install.stderr"
test -z "$(git -C "$L" status --porcelain)"
rca=0; rcs=0
python3 -B "$H/assets/run-assets-web-old.py" --lane "$L" --tree b34bd19732bc18f7cf0eeb0f98eb6c8b6f99b0e7 --consumer "$C" --canonical "$E/canonical-old-main.tgz" --out "$E/assets-web" > "$E/assets-helper.stdout" 2> "$E/assets-helper.stderr" || rca=$?
printf '%s\n' "$rca" > "$E/assets-helper.exit"
python3 -B "$H/sdk/run-sdk-web-old.py" --lane "$L" --tree b34bd19732bc18f7cf0eeb0f98eb6c8b6f99b0e7 --consumer "$C" --compiler "$L/packages/tria-web/node_modules/typescript/bin/tsc" --out "$E/sdk" --canonical "$E/canonical-old-main.tgz" > "$E/sdk-helper.stdout" 2> "$E/sdk-helper.stderr" || rcs=$?
printf '%s\n' "$rcs" > "$E/sdk-helper.exit"
cat "$E/assets-helper.stdout" "$E/sdk-helper.stdout"; cat "$E/assets-helper.stderr" "$E/sdk-helper.stderr" >&2
test "$rca" = 0; test "$rcs" = 0
test -s "$E/assets-web/source.receipt.json"; test -s "$E/assets-web/installed.receipt.json"
test -z "$(git -C "$L" status --porcelain)"
echo 'R107_SHARED_WEB_OLD_HARD_PASS assets_and_sdk exact accepted canonical reused once'
