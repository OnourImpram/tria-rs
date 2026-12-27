#!/usr/bin/env python3
"""Pure parser negative controls; synthetic marker strings, no Rust execution."""
import json,runpy
from pathlib import Path
h=Path(__file__).parent
m=runpy.run_path(str(h/"verify.py"))
o=json.loads((h/"oracle.expected.json").read_bytes())
for key in ("priorMarkers","oldDesiredMarkers","correctedDesiredMarkers"):
    rows=o[key];m["check_markers"](m["parse_markers"](("test fixture ... "+"\n".join(rows)+"\n").encode()),rows)
def reject(fn):
    try:fn()
    except AssertionError:return
    raise AssertionError("negative did not reject")
a=o["oldDesiredMarkers"];b=o["correctedDesiredMarkers"]
checks=[
 lambda:m["check_markers"](a[:-1],a),
 lambda:m["check_markers"](a+[a[0]],a),
 lambda:m["check_markers"]([a[1],*a[1:]],a),
 lambda:m["check_markers"](b,a),
 lambda:m["check_markers"](a,b),
 lambda:m["check_markers"]([a[0]+" bad",*a[1:]],a),
 lambda:m["check_markers"]([*a[:-1],"R81_UNKNOWN"],a),
]
for f in checks:reject(f)
print("PURE parser selftest PASS 7 negative controls; no actual Rust execution")
