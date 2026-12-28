#!/usr/bin/env bash
set -euo pipefail
echo '9015a1e448cf126c11fc04a7107b6c60bfc200d12529de2f13ec3ef929f83a27  scripts/r86-root-proof/root-gate.py' | sha256sum -c -
python3 -B scripts/r86-root-proof/root-gate.py --repo "$PWD" --mode hosted --source-map scripts/r86-root-proof/source-map.json --canonical fcd97a0697c7ab134dd668456ab0715a26687915 --helper "$GITHUB_SHA" --helper-map scripts/r86-root-proof/helper-map.json --helper-map-sha "${TRIA_R86_HELPER_MAP_SHA:?missing exact helper map binding}"
