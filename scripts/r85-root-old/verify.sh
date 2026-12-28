#!/usr/bin/env bash
set -euo pipefail
echo '65587a8e150e9f44d2884ef49b35b1db89fd0101ecd2594745c2464df07303b5  scripts/r85-root-proof/root-gate.py' | sha256sum -c -
python3 -B scripts/r85-root-proof/root-gate.py --repo "$PWD" --mode hosted --source-map scripts/r85-root-proof/source-map.json --canonical d4a97a71d3aaa5f911c4e623ef005029332725a1 --helper "$GITHUB_SHA" --helper-map scripts/r85-root-proof/helper-map.json --helper-map-sha 'fa80d042c9a72e19653ab3cc0288e2e12e3c8ff21bf9de8c7cc3637e36bc75ac'
