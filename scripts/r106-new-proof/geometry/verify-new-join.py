"""Join current R106 native guard with the already admitted original OLD proof."""
import hashlib
import json
import sys
from pathlib import Path

OLD = "64ba9de532a03f0219c1262f2e953c31641c816a3375d4ba9465b4dff0ec3b1d"
REF = "796abe99bdd64e6f61b778a23045d6399d82b4649c9fc8bde9415eff99653a71"
ZERO = dict(XYZ=2, YXZ=2, ZXY=1, ZYX=0, YZX=0, XZY=1)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def join(old_file, new_file):
    old_raw, new_raw = old_file.read_bytes(), new_file.read_bytes()
    assert sha(old_raw) == OLD
    old, new = json.loads(old_raw), json.loads(new_raw)
    assert (old["mode"], new["mode"]) == ("old", "new")
    for q in (old, new):
        assert (q["targetRows"], q["healthyRows"]) == (24, 60)
        assert q["referenceSha256"] == REF
        assert len(q["records"]) == 84
    previous = {r["key"]: r for r in old["records"]}
    current = {r["key"]: r for r in new["records"]}
    assert set(previous) == set(current) == {
        f"{case}:{order}:{sign}"
        for case in ("gap", "boundary", "ordinary", "outer", "inner", "singular", "clamp")
        for order in ZERO
        for sign in (-1, 1)
    }
    targets = {}
    healthy = 0
    for key, o in previous.items():
        n = current[key]
        assert n["source"] == o["source"] and n["referenceError"] == o["referenceError"], key
        case, order, _ = key.split(":")
        if case in ("gap", "boundary"):
            assert o["angles"][ZERO[order]] == "00000000"
            assert n["angles"][ZERO[order]] not in ("00000000", "80000000")
            assert n["actualError"] < 1e-4 < o["actualError"], key
            targets[key] = dict(oldError=o["actualError"], newError=n["actualError"],
                                officialError=n["referenceError"])
        else:
            assert n["angles"] == o["angles"] and n["actualError"] == o["actualError"], key
            healthy += 1
    assert len(targets) == 24 and healthy == 60
    return dict(schema="tria-r106-euler-new-prior-actual-join-v1", status="GO",
                previousStrictSha256=sha(old_raw), currentStrictSha256=sha(new_raw),
                retainedOfficialReferenceSha256=REF, targetRows=24,
                unchangedHealthyRows=healthy, exactSourceRows=84, targets=targets)


if __name__ == "__main__":
    assert len(sys.argv) == 3
    print(json.dumps(join(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True))
