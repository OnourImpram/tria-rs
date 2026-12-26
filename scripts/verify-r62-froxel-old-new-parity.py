#!/usr/bin/env python3
"""Strict R62 scoped historical actual old/new full-buffer controls."""
import argparse
import hashlib
import json
from pathlib import Path

OLD_SHA = "ae9283befaa72842d768de5fff31cb71334eb1b9c4f2c934fd20403f660d2dcf"
DIRECTION = ("dir-plus-center", "dir-plus-xshift", "dir-plus-repeat",
             "dir-minus-center", "dir-minus-xshift")
TARGETS = {f"mode{mode}-{name}.rgba" for mode in (0, 1)
           for name in (*DIRECTION, "white-yshift")}


def H(b):
    return hashlib.sha256(b).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def compare(old_bytes, new_bytes):
    need(H(old_bytes) == OLD_SHA, "exact actual independently guarded old receipt")
    old, new = json.loads(old_bytes), json.loads(new_bytes)
    for r, classification, rc, red in ((old, "red", 101, 6), (new, "green", 0, 0)):
        need(r["verified"] is True and r["classification"] == classification
             and r["actualExit"] == rc and r["redTargets"] == red and r["rawFiles"] == 85,
             "actual strict complete old/new classification")
        need([r["modes"][str(m)]["rows"] for m in (0, 1, 2)] == [27, 27, 31],
             "actual all three mode row inventories")
        need(all(r["modes"][str(m)]["classification"] == "guarded_"+classification for m in (0, 1)),
             "exact Full1/Full4 old-red or corrected-green classifications")
        need(r["modes"]["2"]["classification"] == "healthy_downlevel"
             and r["modes"]["2"]["fallbackDifferingPixels"] > 0,
             "genuine actual complete downlevel fallback positive")
    before, after = old["raw"], new["raw"]
    need(before.keys() == after.keys() and len(before) == 85 and TARGETS <= before.keys()
         and len(TARGETS) == 12, "exact complete actual old/new buffers")
    changed = set()
    for n in sorted(before):
        for i in (before[n], after[n]):
            need(set(i) == {"bytes", "sha256"} and i["bytes"] == 65536
                 and len(i["sha256"]) == 64, "exact full raw byte/hash record "+n)
        if before[n] != after[n]:
            changed.add(n)
    need(changed == TARGETS, "exact old/new changed target inventory, missing="
         + str(sorted(TARGETS-changed)) + " unexpected=" + str(sorted(changed-TARGETS)))
    for mode in (0, 1):
        key = lambda n: f"mode{mode}-{n}.rgba"
        first = after[key(DIRECTION[0])]
        need(all(after[key(n)] == first for n in DIRECTION),
             "exact complete corrected orthographic signed phase/repeat/source images")
        need(after[key("white-yshift")] == after[key("white-center")] == before[key("white-center")],
             "corrected world-space below-ground attenuation exactly old healthy reference")
    need(old["actualAdapters"] == new["actualAdapters"], "same reported actual native adapter identity")
    return {"verified": True, "oldReceiptSha256": H(old_bytes), "newReceiptSha256": H(new_bytes),
            "rawCount": 85, "requiredChangedRgba": len(changed), "unchangedRgba": 85-len(changed),
            "changed": sorted(changed), "sameReportedAdapter": True,
            "scope": "Exact actual selected native old/new raw digest inventory after both independent same-run guards, not a physical-device or arbitrary scene/performance claim."}


def main():
    p=argparse.ArgumentParser()
    for n in ("old","new","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    try:
        r=compare(a.old.read_bytes(),a.new.read_bytes())
    except Exception as e:
        r={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    print(json.dumps(r,sort_keys=True))
    raise SystemExit(0 if r.get("verified") else 1)


if __name__=="__main__":
    main()
