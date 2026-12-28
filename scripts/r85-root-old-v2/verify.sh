#!/usr/bin/env bash
set -euo pipefail
echo '66d342372849c221a1c18547eafb6e24159faaaef1fbe739e07306280f93c27b  scripts/r85-root-proof-v2/root-gate.py' | sha256sum -c -
python3 -B scripts/r85-root-proof-v2/root-gate.py --repo "$PWD" --mode hosted --source-map scripts/r85-root-proof-v2/source-map.json --canonical e00dd0023de51a1d83e3312cd6192a28834837be --helper "$GITHUB_SHA" --helper-map scripts/r85-root-proof-v2/helper-map.json --helper-map-sha 'fca0f5c7b2c56dd13058ce2cb0c10ba1700ed3464f86fda98f74a0ef7941ddd9'
