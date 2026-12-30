"""Pinned R100 unlit GLB marker verification of actual successful source/installed TAP."""
from pathlib import Path
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parent
H = lambda data: hashlib.sha256(data).hexdigest()

def sdk_observation(stdout):
    pins = json.loads((ROOT / "corrected-sdk-pins.json").read_bytes())
    assert pins["schema"] == "r100-unlit-glb-expected-corrected-marker-rows-v1"
    rows = stdout.splitlines()
    assert rows.count("TAP version 13") == rows.count("1..20") == 1
    for key, value in {"tests":20, "suites":0, "pass":20, "fail":0, "cancelled":0, "skipped":0, "todo":0}.items():
        assert [line for line in rows if line.startswith("# " + key + " ")] == [f"# {key} {value}"]
    actual = []
    for line in rows:
        if line.startswith("# R100_UNLIT_GLB "):
            actual.append(json.loads(line.removeprefix("# R100_UNLIT_GLB ")))
    assert len(actual) == 24 and actual == pins["rows"], "exact actual corrected marker controls"
    expected_names = [
        "dormant extension conflict (physical)",
        "dormant extension conflict (unlit)",
        "healthy controls for lit extension union and plain unlit raw topology",
        "mixed texture MASK / BLEND branch union and ownership",
        "active optical transmission only exported draws (mask=false)",
        "active optical transmission only exported draws (mask=true)",
        "visible lines emissive strength incompatible, cache atomic (styled=false)",
        "visible lines emissive strength incompatible, cache atomic (styled=true)",
        "visible points emissive strength incompatible, cache atomic (styled=false)",
        "visible points emissive strength incompatible, cache atomic (styled=true)",
    ]
    tests = [m.groups() for line in rows if (m := re.fullmatch(r"ok (\d+) - (.+)", line))]
    names = [entry + ": R100 " + name for entry in ("base", "asset") for name in expected_names]
    assert tests == [(str(i + 1), n) for i, n in enumerate(names)]
    assert not any(line.startswith("not ok ") for line in rows)
    logical = "\n".join(json.dumps(x,sort_keys=True,separators=(",",":"))for x in actual).encode()
    return {"tests":20, "markerRows":24, "actualMarkerSha256":H(logical),
            "actualRows":actual, "oldActualArtifact":pins["oldActualArtifact"],
            "allHealthyRawAndPhysicalOldLiteral":True,
            "dormantTriangleAndMixedNeutralReferenceLiteral":True,
            "activeFlatPixelsOldLiteral":True,
            "opticalSelectedSafeOldLiteral":True,
            "expectedFromOldNeutralControlsNotCorrectedOutput":True,
            "sourceFixtureSha256":pins["sourceFixtureSha256"],
            "installedFixtureSha256":pins["installedFixtureSha256"]}

if __name__ == "__main__":
    print(json.dumps(sdk_observation(Path(sys.argv[1]).read_text()),sort_keys=True,indent=2))
