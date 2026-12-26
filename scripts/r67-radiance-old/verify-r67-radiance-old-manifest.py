#!/usr/bin/env python3
"""Fail-closed R67 old scoped evidence inventory, preserving partial originals."""
import argparse
import hashlib
import json
from pathlib import Path

MODES = ("full1", "full4", "tier1")
KINDS = ("point", "spot")
CASES = ("active", "ordinary", "zero_intensity", "zero_range", "outside_range", "low_radiance", "zero_color")
ROLES = ("dark", "reference-all", "reference-all-repeat", "reference-clustered",
         "reference-clustered-repeat", "factored-all", "factored-all-repeat",
         "factored-clustered", "factored-clustered-repeat")
N = 129 * 129 * 4
STEMS = ("source-check", "synthetic", "analytic", "cpu", "gpu", "guard")
EXITS = {k: ("101\n" if k == "gpu" else "0\n") for k in STEMS}


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hashes(root):
    result = {}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(), "unsafe evidence symlink")
        if p.is_file():
            raw = p.read_bytes()
            result[p.relative_to(root).as_posix()] = dict(bytes=len(raw), sha256=sha(raw))
        else:
            need(p.is_dir(), "unsafe evidence path")
    return result


def expected_inventory():
    raw = {f"{mode if mode == 'cpu' else 'gpu'}-raw/{mode}-{kind}-{case}-{role}.rgba"
           for mode in ("cpu", *MODES) for kind in KINDS for case in CASES for role in ROLES}
    meta = {f"{stem}.{ext}" for stem in STEMS for ext in ("log", "exit")}
    meta |= {"icd-path.txt", "icd.sha256", "icd.json", "rustc.txt", "cargo.txt",
             "mesa.txt", "verified.json", "terminal.txt"}
    need(len(raw) == 504 and len(meta) == 20, "exact raw/meta inventory counts")
    return raw, meta


def verify(root, pins, files):
    raw, meta = expected_inventory()
    need(set(files) == raw | meta, "complete exact 524 actual evidence paths before manifest")
    for stem, rc in EXITS.items():
        need((root/f"{stem}.exit").read_text() == rc, "exact selected exit: " + stem)
    rows = pins.read_text().splitlines()
    need(rows and len(rows) == len(set(rows)), "exact pinned source/helper manifest")
    names = []
    for line in rows:
        digest, name = line.split("  ", 1)
        need(len(digest) == 64 and all(c in "0123456789abcdef" for c in digest) and name,
             "strict source pin row")
        names.append(name)
    need(len(names) == len(set(names)), "unique source/helper pin paths")
    need((root/"source-check.log").read_text() == "".join(n+": OK\n" for n in names),
         "all exact source/helper pins checked before runtime")
    need((root/"synthetic.log").read_text() ==
         "R67_RADIANCE_SYNTHETIC_PASS positives=29 negatives=87; not native evidence\n",
         "pure parser only, complete synthetic gate")
    need((root/"terminal.txt").read_text() ==
         "R67_RADIANCE_OLD analytic=0 cpu=0 gpu=101 guard=0\n",
         "old terminal specific actual red, no arbitrary failure")
    rustc = (root/"rustc.txt").read_text()
    cargo = (root/"cargo.txt").read_text()
    need(rustc.startswith("rustc 1.101.0 ") and "release: 1.101.0\n" in rustc and
         cargo.startswith("cargo 1.101.0 "), "exact pinned native toolchain")
    icd = (root/"icd-path.txt").read_text().strip()
    need(icd.startswith("/usr/share/vulkan/icd.d/lvp_icd") and icd.endswith(".json"),
         "actual software Vulkan ICD path")
    need((root/"icd.sha256").read_text() == f"{sha((root/'icd.json').read_bytes())}  {icd}\n",
         "actual ICD bytes and recorded SHA")
    need(all(name in (root/"mesa.txt").read_text() for name in
             ("mesa-vulkan-drivers", "libvulkan1", "libgl1-mesa-dri")),
         "actual software Vulkan packages recorded")
    receipt = json.loads((root/"verified.json").read_bytes())
    need(receipt["verified"] is True and receipt["phase"] == "old" and
         (receipt["analyticRows"], receipt["cpuRows"], receipt["gpuRows"],
          receipt["gpuTargetRows"], receipt["gpuControls"], receipt["gpuRedRows"],
          receipt["rawCount"], receipt["rawBytes"], receipt["expectedRetained"]) ==
         (14,14,42,6,36,6,504,504*N,480), "exact old scoped primary classification")
    actual = {Path(n).name: files[n] for n in raw}
    need(len(actual) == 504 and all(x["bytes"] == N for x in actual.values()) and
         actual == receipt["raw"], "all complete current raw hashes exactly match primary guard")
    expected = sorted(f"{m}-{k}-active-{role}.rgba" for m in MODES for k in KINDS for role in ROLES[5:])
    need(len(expected) == 24 and receipt["expectedChangedOnCorrection"] == expected and
         len(receipt["adapters"]) == 3 and len(receipt["cpu"]) == 14 and len(receipt["gpu"]) == 42 and
         sum(x["old"] for x in receipt["gpu"]) == 6 and not any(x["old"] for x in receipt["cpu"]),
         "exact true old targets and positive/control inventory")
    return dict(primaryReceiptSha256=sha((root/"verified.json").read_bytes()),
                sourcePinsSha256=sha(pins.read_bytes()), sourcePinsCount=len(names),
                rawCount=504, rawBytes=504*N, gpuRedRows=6, gpuHealthyControls=36,
                analyticRows=14, cpuRows=14, cpuRawCount=126, gpuRawCount=378,
                expectedProductChangedRgba=24, expectedRetainedRgba=480)


def main():
    p = argparse.ArgumentParser()
    for n in ("root","pins","out"):
        p.add_argument("--"+n, type=Path, required=True)
    a = p.parse_args()
    need(a.root.is_dir() and not a.root.is_symlink() and
         a.out == a.root/"scope-manifest.json" and not a.out.exists(),
         "fresh isolated scoped evidence manifest")
    files = {}
    try:
        files = hashes(a.root)
        proof = verify(a.root, a.pins, files)
        result = dict(verified=True, complete=True, proof=proof, files=files)
    except Exception as e:
        # Inconclusive/partial old setup cannot be admitted. Preserve exactly
        # what exists and the failure classification for root diagnosis.
        result = dict(verified=False, complete=False, error=str(e), files=files)
    a.out.write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    print("R67_RADIANCE_OLD_MANIFEST", result["verified"], len(files))
    return 0 if result["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
