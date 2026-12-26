#!/usr/bin/env python3
"""Fail-closed old scoped native resource evidence, with immutable partial inventory."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

H = Path(__file__).resolve().parent
PRIMARY = runpy.run_path(str(H/"verify-r68-shadow-only-maps.py"))
MODES, ROLES, N = PRIMARY["MODES"], PRIMARY["ROLES"], PRIMARY["N"]
STEMS = ("identity-check", "source-check", "synthetic", "gpu", "guard")
EXITS = {k: ("101\n" if k == "gpu" else "0\n") for k in STEMS}
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


def need(ok, why):
    if not ok:
        raise AssertionError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hashes(root):
    files = {}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(), "unsafe evidence symlink")
        if p.is_file():
            raw = p.read_bytes()
            files[p.relative_to(root).as_posix()] = dict(bytes=len(raw), sha256=sha(raw))
        else:
            need(p.is_dir(), "unsafe evidence path")
    return files


def expected_inventory():
    raw = {f"raw/{mode}-{role}.rgba" for mode, _, _ in MODES for role in ROLES}
    meta = {f"{stem}.{ext}" for stem in STEMS for ext in ("log", "exit")}
    meta |= {"source-identity.txt", "expected-source.txt", "helper-tree.txt", "source-pins.sha256",
             "icd-path.txt", "icd.sha256", "icd.json", "rustc.txt", "cargo.txt", "mesa.txt",
             "verified.json", "terminal.txt"}
    need((len(raw),len(meta)) == (78,22), "exact old scope raw and metadata inventory")
    return raw, meta


def verify(root, pins, files):
    raw, meta = expected_inventory()
    need(set(files) == raw | meta, "all exact 100 old evidence paths before manifest")
    for stem, rc in EXITS.items():
        need((root/f"{stem}.exit").read_text() == rc, "exact selected exit: "+stem)
    source = (root/"source-identity.txt").read_text()
    keys = ("helper","test","testTree","base","baseTree")
    lines = source.splitlines()
    need(len(lines)==len(keys) and all(line.startswith(k+"=") and HEX40.fullmatch(line[len(k)+1:])
         for k,line in zip(keys,lines)) and source.endswith("\n"), "strict source lineage pin fields")
    need(source == (root/"expected-source.txt").read_text() and
         (root/"identity-check.log").read_bytes() == b"", "exact direct helper/test/base source identities")
    helper_tree = (root/"helper-tree.txt").read_text()
    need(helper_tree.endswith("\n") and HEX40.fullmatch(helper_tree[:-1]), "exact actual helper tree")
    need((root/"source-pins.sha256").read_bytes()==pins.read_bytes(), "exact original source/helper pin list")
    names = []
    for line in pins.read_text().splitlines():
        digest, name = line.split("  ", 1)
        p = Path(name)
        need(HEX64.fullmatch(digest) and name and not p.is_absolute() and ".." not in p.parts and
             not name.startswith("./"), "strict pinned source/helper path")
        names.append(name)
    need(names and len(names)==len(set(names)), "unique exact source/helper pins")
    need((root/"source-check.log").read_text()=="".join(n+": OK\n" for n in names),
         "all exact source/helper pins checked before old runtime")
    need((root/"synthetic.log").read_text()=="R68_SHADOW_MAP_SYNTHETIC_PASS positives=4 negatives=14; not native evidence\n",
         "complete pure parser proof only")
    need((root/"terminal.txt").read_text()=="R68_SHADOW_MAP_OLD gpu=101 guard=0\n",
         "old terminal intended red after complete controls")
    rustc, cargo = (root/"rustc.txt").read_text(), (root/"cargo.txt").read_text()
    need(rustc.startswith("rustc 1.101.0 ") and "release: 1.101.0\n" in rustc and
         cargo.startswith("cargo 1.101.0 "), "exact native toolchain")
    icd = (root/"icd-path.txt").read_text().strip()
    need(icd.startswith("/usr/share/vulkan/icd.d/lvp_icd") and icd.endswith(".json"),
         "actual software Vulkan ICD path")
    need((root/"icd.sha256").read_text()==f"{sha((root/'icd.json').read_bytes())}  {icd}\n",
         "actual exact ICD bytes")
    need(all(n in (root/"mesa.txt").read_text() for n in
             ("mesa-vulkan-drivers","libvulkan1","libgl1-mesa-dri")), "actual Mesa package inventory")
    receipt = json.loads((root/"verified.json").read_bytes())
    # Run frozen independent source again on exact raw/log, not receipt claims.
    replay = PRIMARY["verify"]((root/"gpu.log").read_text(), root/"raw", "old", 101)
    need(receipt==replay and (root/"verified.json").read_text()==json.dumps(replay,sort_keys=True,indent=2)+"\n",
         "byte-exact independent primary old receipt replay")
    need(receipt["verified"] is True and receipt["phase"]=="old" and
         (receipt["oldModes"],receipt["rawCount"],receipt["rawBytes"],
          receipt["logicalMipBytesPerMap"],receipt["coldSideMapCount"],
          receipt["coldSideLogicalBytes"],receipt["expectedCorrectedRetained"])==
         (3,78,78*N,21844,64,1398016,78), "exact old resource classification")
    actual = {Path(n).name:files[n] for n in raw}
    need(len(actual)==78 and all(x["bytes"]==N for x in actual.values()) and
         actual==receipt["raw"], "all complete actual RGBA hashes")
    need(len(receipt["rows"])==78 and len(receipt["adapters"])==3, "all three selected modes")
    return dict(
        primaryReceiptSha256=sha((root/"verified.json").read_bytes()),
        sourcePinsSha256=sha(pins.read_bytes()), sourcePinsCount=len(names),
        source=dict(line.split("=",1) for line in lines), helperTree=helper_tree.strip(),
        rawCount=78, rawBytes=78*N, oldModes=3, coldUploads=65,
        coldSideMaps=64, coldSideLogicalBytes=1398016, expectedRetainedRgba=78,
        qualification="Actual native allocation descriptors and logical payload, not driver memory or latency.")


def main():
    p=argparse.ArgumentParser()
    for arg in ("root","pins","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    need(a.root.is_dir() and not a.root.is_symlink() and
         a.out==a.root/"scope-manifest.json" and not a.out.exists(), "fresh isolated manifest")
    files={}
    try:
        files=hashes(a.root)
        result=dict(verified=True,complete=True,proof=verify(a.root,a.pins,files),files=files)
    except Exception as e:
        result=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R68_SHADOW_MAP_OLD_MANIFEST",result["verified"],len(files))
    return 0 if result["verified"] else 1


if __name__=="__main__":
    raise SystemExit(main())
