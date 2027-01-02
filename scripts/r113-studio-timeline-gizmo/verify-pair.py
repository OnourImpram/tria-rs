#!/usr/bin/env python3
"""Compare genuine current NEW against immutable actual OLD stable camera/pose controls."""
import hashlib,json,sys
from pathlib import Path
pin,source,raw=map(Path,sys.argv[1:])
P=json.loads(pin.read_bytes())
assert P["schema"]=="tria-r113-studio-old-pair-v1"
assert P["originalSHA256"]=="7181b1d85b567f587542809f07d50123477b46b22d70fc8e52fbb44e8a713bae"
assert P["rawReceiptSHA256"]=="d623ba1bb20bf14f0c999b06c76673f2a794c6f306c0896e6386b6cb59a05407"
assert [c["kind"] for c in P["comparisons"]]==["scrub","playback"]
assert all(c["frozen"] is False and c["same"] is False and abs(c["dy"])>1e-4 for c in P["comparisons"])
rows=[json.loads(l.split("R113_TIMELINE_ROW ",1)[1]) for l in source.read_text().splitlines() if l.startswith("# R113_TIMELINE_ROW ")]
before=P["controlledRows"]
assert [r["label"] for r in rows]==[r["label"] for r in before]==["held-scrub","held-playback","idle-local","nonlocal","cancel"]
assert rows[2:]==before[2:],"three healthy controlled source rows exact"
for old,new in zip(before[:2],rows[:2]):
    assert old["before"]==new["before"],"same admitted native camera"
    assert old["at"]["t"]==new["at"]["t"] and old["moved"]["t"]==new["moved"]["t"]
    assert old["at"]["last"]["yaw"]!=old["before"]["last"]["yaw"]==new["at"]["last"]["yaw"]
    assert old["moved"]["moves"][-1]["yaw"]!=new["moved"]["moves"][-1]["yaw"]==new["before"]["last"]["yaw"]
    assert old["released"]["last"]==new["released"]["last"],"normal post-release camera restored"
r=json.loads((raw/"receipt.json").read_bytes())
assert r["phase"]=="new" and r["passed"] is True
assert r["comparisons"]==[{"kind":"scrub","frozen":True,"dy":0,"same":True},{"kind":"playback","frozen":True,"dy":0,"same":True}]
assert [c["kind"] for c in P["cases"]]==[c["kind"] for c in r["cases"]]==["control","scrub","playback","cancel"]
compare=0
for old,new in zip(P["cases"],r["cases"]):
    assert old["points"]==new["pointer"]["points"] and old["rect"]==new["pointer"]["rect"],"same viewport and endpoints"
    names=["ready","held1"]+(["held2","released","undone","idle-before","idle-after"] if old["kind"]=="control" else [])
    assert set(old["caps"])==set(names)
    for name in names:
        x=old["caps"][name];y=new["caps"][name]
        path=raw/y["document"]["file"]
        b=path.read_bytes()
        assert hashlib.sha256(b).hexdigest()==y["document"]["sha256"] and len(b)==y["document"]["bytes"]
        doc=json.loads(b)
        assert doc["camera"]==x["camera"],(old["kind"],name,"OLD exact native camera")
        assert hashlib.sha256(json.dumps(doc["nodes"],sort_keys=True,separators=(",",":")).encode()).hexdigest()==x["nodesSHA256"],(old["kind"],name,"OLD exact authored nodes")
        compare+=1
assert compare==13
# Camera/pose are the cross-version oracle; prior pixels are provenance, current pixels independently verified by verify-current.py.
# Playback timing and target pixels intentionally not paired literally across runs.
print(json.dumps({"schema":"tria-r113-studio-timeline-ordinary-pair-v1","oldOriginalSHA256":P["originalSHA256"],"oldReceiptSHA256":P["rawReceiptSHA256"],"oldDelta":P["comparisons"],"newDelta":r["comparisons"],"stableNativeCameraPosePairs":compare,"healthyControlledRows":3,"scope":"same endpoint camera/pose and live timeline without physical GPU claim"},sort_keys=True))
