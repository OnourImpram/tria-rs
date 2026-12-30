#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1 PYTHONDONTWRITEBYTECODE=1
H=scripts/r99-fresh-web-v3-host/proof.py
case "$1" in
 adopt) test "$#" = 2; python3 -B "$H" adopt --original "$2" ;;
 replay) test "$#" = 1; python3 -B "$H" replay ;;
 tail) test "$#" = 2; python3 -B "$H" tail --work "$2" ;;
 post) test "$#" = 1; python3 -B "$H" post ;;
 seal) test "$#" = 1; python3 -B "$H" seal ;;
 hard) test "$#" = 1; python3 -B "$H" hard ;;
 *) exit 99 ;;
esac
