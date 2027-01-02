#!/usr/bin/env python3
"""Verify only fresh V2 compatibility tests; do not rerun or relabel V1 frozen scope."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

FIXTURE_SHA = "6be3bdcb53cc4b52deb7551b3602b4695edfd70fe7ab8821132405363051832b"
FIXTURE_V1_SHA = "b521999e6aef330724a75a4115a293ea51d48b0e37c457f84871a4132639d14c"
V1_PAIR_GUARD = "642d7552a19c547615fb8ad28c173ceaab83fcef95d6c51474a967a583f5c065"
V2_TREE = "da21999ea17d5eec561ab2252282a62fa789aef2"
BASE = "216041ab156f258a369b1abb935aad893f6b170b"
V1_ORIGINAL_SHA = "fa4f187d56e18c2ffb28ecd3014758acf315319db539f4dec8184e9083ebef88"
V1_FROZEN_INDEPENDENT = "2f46f9641e8aacc57c2661a8a21c241b6b7275639f70c329cce8925b15877a67"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--v1-pair-guard", required=True, type=Path)
    p.add_argument("--v1-frozen-receipt", required=True, type=Path)
    p.add_argument("--debug", required=True, type=Path)
    p.add_argument("--release", required=True, type=Path)
    a = p.parse_args()
    root = a.root.resolve()
    assert sha((root / "crates/tria/tests/r114_mtl_mapd_compat.rs").read_bytes()) == FIXTURE_SHA
    assert sha(a.v1_pair_guard.read_bytes()) == V1_PAIR_GUARD
    assert sha(a.v1_frozen_receipt.read_bytes()) == V1_FROZEN_INDEPENDENT
    historic = json.loads(a.v1_frozen_receipt.read_bytes())
    assert historic["actualNativeOriginalSha256"] == V1_ORIGINAL_SHA
    assert historic["providerAssetRunExit"] == 1 and historic["providerPairExit"] == "not-run"
    assert historic["literalCurrentDebugReleaseEqual"] is True
    assert all(x["corrected"] == 12 and x["retainedLiteral"] == 11 for x in historic["profiles"])
    git = lambda *x: subprocess.check_output(["git", "-C", str(root), *x]).decode().strip()
    assert git("rev-parse", "HEAD^{tree}") == V2_TREE and git("rev-parse", "HEAD^") == BASE
    assert not git("status", "--porcelain")
    guard = runpy.run_path(str(a.v1_pair_guard), run_name="r114_original_pair_guard")
    # Exact unchanged supplemental observer logic from the pre-NEW V1 guard.
    current = {name: guard["compat"](directory, name)
               for name, directory in (("debug", a.debug), ("release", a.release))}
    assert current["debug"]["markerSha256"] == current["release"]["markerSha256"]
    print(json.dumps({"schema":"tria-r114-mapd-supplement-v2-current-only",
                      "sourceCommit":git("rev-parse","HEAD"),"sourceTree":V2_TREE,"base":BASE,
                      "fixtureSha256":FIXTURE_SHA,"previousFixtureSha256":FIXTURE_V1_SHA,
                      "v1ActualOriginalSha256":V1_ORIGINAL_SHA,"v1ProviderAssetRunExit":1,
                      "v1FrozenIndependentReceiptSha256":V1_FROZEN_INDEPENDENT,
                      "v1PairGuardSha256":V1_PAIR_GUARD,"currentSupplementProfiles":current,
                      "literalSupplementProfileParity":True,"frozenPrimaryRerun":False},
                     sort_keys=True))


if __name__ == "__main__":
    main()
