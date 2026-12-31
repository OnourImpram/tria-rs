#!/usr/bin/env bash
set -euo pipefail
test "$#" = 4
L="$(realpath "$1")"; D="$(realpath "$2")"; THREE="$(realpath "$3")"; E="$(realpath -m "$4")"
H="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
test "$(git -C "$L" rev-parse HEAD^)" = e962137a1b61ae4a4b923966d8e082dcef0f54ac
test "$(git -C "$L" rev-parse HEAD^{tree})" = 493becf481c007d66a84b36ddc8906f212db2b53
test ! -e "$E"; mkdir -p "$E"
test -z "$(git -C "$L" status --porcelain)"
python3 -B "$H/web/extract-canonical.py" "$D" "$E"
printf '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9  %s\n' "$THREE" | sha256sum --strict -c -
C="$(mktemp -d "$RUNNER_TEMP/r105-web-consumer.XXXXXX")"
printf '{"private":true,"type":"module"}\n' > "$C/package.json"
(cd "$L/packages/tria-web"; npm ci --ignore-scripts --no-audit --no-fund) > "$E/compiler-install.stdout" 2> "$E/compiler-install.stderr"
(cd "$C"; npm install --offline --ignore-scripts --no-audit --no-fund --no-save --no-package-lock "$E/canonical-old-main.tgz") > "$E/canonical-install.stdout" 2> "$E/canonical-install.stderr"
test -z "$(git -C "$L" status --porcelain)"
rca=0; rcs=0
bash "$H/assets/run-web-asset-old.sh" "$L" "$C" "$E/assets-web" > "$E/assets-helper.stdout" 2> "$E/assets-helper.stderr" || rca=$?
printf '%s\n' "$rca" > "$E/assets-helper.exit"
python3 -B "$H/sdk/run-sdk-old.py" --lane "$L" --tree 493becf481c007d66a84b36ddc8906f212db2b53 --consumer "$C" --compiler "$L/packages/tria-web/node_modules/typescript/bin/tsc" --out "$E/sdk" --canonical "$E/canonical-old-main.tgz" --three-archive "$THREE" > "$E/sdk-helper.stdout" 2> "$E/sdk-helper.stderr" || rcs=$?
printf '%s\n' "$rcs" > "$E/sdk-helper.exit"
cat "$E/assets-helper.stdout" "$E/sdk-helper.stdout"
cat "$E/assets-helper.stderr" "$E/sdk-helper.stderr" >&2
test "$rca" = 0; test "$rcs" = 0
test -s "$E/sdk/sdk-receipt.json"; test -s "$E/assets-web/source.receipt.json"; test -s "$E/assets-web/installed.receipt.json"
test -z "$(git -C "$L" status --porcelain)"
echo 'R105_SHARED_WEB_OLD_HARD_PASS assets_and_sdk exact accepted canonical reused once'
