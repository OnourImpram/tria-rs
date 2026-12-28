#!/usr/bin/env bash
set -euo pipefail
echo 'fd02ce8d420e581eef1af35ba26850902fa9cd5312ce83de8f438436f4368a21  scripts/r86-root-proof/root-gate.py' | sha256sum -c -
python3 -B scripts/r86-root-proof/root-gate.py --repo "$PWD" --mode hosted --source-map scripts/r86-root-proof/source-map.json --canonical d8573f7b834a13e6554901a1245949b29e8a1321 --helper "$GITHUB_SHA" --helper-map scripts/r86-root-proof/helper-map.json --helper-map-sha "${TRIA_R86_HELPER_MAP_SHA:?missing exact helper map binding}"
