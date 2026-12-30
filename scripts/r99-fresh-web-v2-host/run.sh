#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1 PYTHONDONTWRITEBYTECODE=1
export LC_ALL=C.UTF-8
E="$PWD/dist/r99-combined-fresh-web-v2"
H=scripts/r99-fresh-web-v2-host/proof.py
observe(){
  local name="$1"; shift
  local q=()
  test ! -e "$E/$name.argv.json"
  python3 -B -c 'import json,sys; from pathlib import Path; Path(sys.argv[1]).write_text(json.dumps(sys.argv[2:],indent=2)+"\n")' "$E/$name.argv.json" "$@"
  set +e
  "$@" 2>&1 | tee "$E/$name.log"
  q=("${PIPESTATUS[@]}")
  set -e
  printf '%s\n' "${q[0]}" >"$E/$name.exit"
  printf '%s\n' "${q[1]}" >"$E/$name-tee.exit"
  test "${q[0]}" = 0 && test "${q[1]}" = 0
}
case "${1:-}" in
  adopt) test "$#" = 2; python3 -B "$H" adopt --original "$2"; observe verify-only python3 -B scripts/web_sources.py ;;
  source) test "$#" = 1; observe tsc node packages/tria-web/node_modules/typescript/bin/tsc -p packages/tria-web
    python3 -B "$H" emission
    observe sdk node --test --test-reporter=spec packages/tria-web/test/*.test.mjs scripts/test_browser_evidence.cjs scripts/test_studio_gpu_diagnostics.cjs ;;
  consumer) test "$#" = 1; test "$(cat "$E/tsc.exit")" = 0; test "$(cat "$E/tsc-tee.exit")" = 0; test -f "$E/sdk-emission.json"
    observe npm-consumer python3 -B scripts/r99-sdk-web-v2/consumer-overlay.py --out "$E/npm" --evidence "$E/npm-overlay" ;;
  seal) test "$#" = 1; python3 -B "$H" seal ;;
  verify-seal) test "$#" = 1; python3 -B "$H" verify-seal ;;
  post) test "$#" = 1; python3 -B "$H" post ;;
  hard) test "$#" = 1; python3 -B "$H" hard ;;
  *) exit 99 ;;
esac
