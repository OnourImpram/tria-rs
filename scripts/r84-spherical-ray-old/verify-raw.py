#!/usr/bin/env python3
"""Reject any incomplete or misclassified native old witness. Corrected phase
reuses the same analytic oracle, requiring retained raw bits versus immutable old."""
import argparse
import hashlib
import json
import re
from pathlib import Path

if not __debug__:
    raise RuntimeError("strict assertions required")
H = Path(__file__).resolve().parent
O = json.loads((H/"oracle.json").read_bytes())
RETAINED = json.loads((H/"retained-tests.json").read_bytes())
SHA = lambda b: hashlib.sha256(b).hexdigest()
NORM = re.compile(r"([0-9]+):((?:[0-9a-f]{8}/){6}[0-9a-f]{8})")
ROW = "R84_SPHERICAL_RAY "
OVERLAP = "R84_SPHERICAL_OVERLAP "
INVALID = "R84_SPHERICAL_INVALID "
FAILURE = "R84_SPHERICAL_RAY_EXPECTED_FAILURE"


def decode(s):
    if s == "-":
        return []
    result = []
    for item in s.split(","):
        m = NORM.fullmatch(item)
        assert m, item
        words = m[2].split("/")
        assert len(words) == 7
        assert all((int(w, 16) & 0x7f800000) != 0x7f800000 for w in words), item
        result.append((int(m[1]), words))
    return result


def canonical(s):
    result = []
    for body, words in decode(s):
        result.append(str(body) + ":" + "/".join(
            "00000000" if w == "80000000" else w for w in words))
    return ",".join(result) or "-"


def pack(hits):
    return ",".join(str(i)+":"+"/".join(w) for i,w in hits) or "-"


def fields(line, prefix):
    suffix = line.split(prefix, 1)[1]
    words = suffix.split()
    assert all(v.count("=") == 1 for v in words), suffix
    values = dict(v.split("=",1) for v in words)
    assert len(values) == len(words)
    return values


def record(root, profile, test, wanted_phase):
    s = root / f"{profile}-{test}"
    cmd = Path(str(s)+".command").read_text().strip()
    rc = Path(str(s)+".exit").read_text().strip()
    raw = Path(str(s)+".log").read_bytes()
    text = raw.decode()
    release = " --release" if profile == "release" else ""
    expected_cmd = f"cargo test --locked -p tria-physics --all-features{release} --test r84_spherical_ray_origin -- {test} --exact --nocapture --test-threads=1"
    assert cmd == expected_cmd, (test,cmd)
    old_red = wanted_phase == "old" and test in O["red"]
    assert rc == ("101" if old_red else "0"), (profile,test,rc)
    assert text.count("running 1 test") == 1
    assert re.search(rf"(?m)^test {re.escape(test)} \.\.\.", text), test
    if old_red:
        assert re.search(r"test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 10 filtered out;", text), (test,text[-500:])
        assert text.count("panicked at") == 1 and text.count(FAILURE) == 1
        assert "left: 16" in text and "right: 0" in text, test
        assert re.search(rf"(?m)^    {re.escape(test)}$", text), test
        assert 'error: test failed' in text
    else:
        assert re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 10 filtered out;", text), test
        assert "panicked at" not in text and FAILURE not in text
    assert not re.search(r"error\[E[0-9]+\]|could not compile|SIG(?:SEGV|ABRT|KILL)",text)
    ray = {}
    overlap = {}
    invalid = {}
    for line in text.splitlines():
        if ROW in line:
            f = fields(line, ROW)
            assert set(f) == {"key","first","filtered","all","excluded","only","expected","visited","state","ok"}
            key = f.pop("key")
            assert key in O["tests"][test] and key not in ray, key
            expected = O["tests"][test][key]
            assert canonical(f["expected"]) == expected["corrected"], (key,f)
            assert canonical(f["all"]) == expected[wanted_phase], (key, f)
            assert f["state"] == "true" and f["ok"] == ("false" if old_red else "true")
            actual = decode(f["all"])
            assert len(set(a for a,_ in actual)) == len(actual)
            assert f["first"] == f["filtered"] == pack(actual[:1])
            assert f["only"] == pack([(i,w) for i,w in actual if i == 0])
            assert f["excluded"] == pack([(i,w) for i,w in actual if i != 0][:1])
            assert f["visited"] == ("0,1" if key.startswith("mixed/") else "0")
            ray[key] = f
        if OVERLAP in line:
            f = fields(line, OVERLAP)
            assert set(f) == {"key","contained","count","state"}
            k = f.pop("key")
            assert k in O["overlap"] and k not in overlap
            wanted = O["overlap"][k]
            assert f == {"contained":str(wanted).lower(),"count":str(int(wanted)),"state":"true"}
            overlap[k] = f
        if INVALID in line:
            f = fields(line, INVALID)
            assert set(f) == {"key","hits","predicates","state"}
            k = f.pop("key")
            assert k in O["invalid"] and k not in invalid
            assert f == {"hits":"0","predicates":"0","state":"true"}
            invalid[k] = f
    assert set(ray) == set(O["tests"][test]), (test, set(ray)^set(O["tests"][test]))
    assert set(overlap) == (set(O["overlap"]) if test == "r84_exact_point_overlap_independent_of_ray_origin" else set())
    assert set(invalid) == (set(O["invalid"]) if test == "r84_shape_center_fallback_invalid_inputs_and_positive_height" else set())
    return {"ray":ray,"overlap":overlap,"invalid":invalid,"exit":int(rc),"log_sha256":SHA(raw)}


def retained(root, profile, name, tests):
    s = root / f"{profile}-retained-{name}"
    command = Path(str(s)+".command").read_text().strip()
    rc = Path(str(s)+".exit").read_text().strip()
    raw = Path(str(s)+".log").read_bytes()
    text = raw.decode()
    release = " --release" if profile == "release" else ""
    assert command == f"cargo test --locked -p tria-physics --all-features{release} --test {name} -- --nocapture --test-threads=1"
    assert rc == "0" and "panicked at" not in text
    found = re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\.", text)
    assert len(found) == len(set(found)) == len(tests) and set(found) == set(tests), (name,found)
    assert re.search(rf"test result: ok\. {len(tests)} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;", text), name
    # Retain every deterministic test stdout payload, including historical
    # raw debug lines without an R-number marker. Exclude only harness
    # chronology/timing and standalone success words.
    region=text.split(f"running {len(tests)} test",1)
    assert len(region)==2
    body=region[1].split("\ntest result: ",1)
    assert len(body)==2
    markers=[]
    for line in body[0].splitlines()[1:]:
        line=re.sub(r"^test [A-Za-z0-9_]+ \.\.\. ?", "", line)
        if line not in ("", "ok"):
            markers.append(line)
    return {"tests":sorted(found),"markers":markers,"log_sha256":SHA(raw)}


def profile(root, label, phase):
    rows = {t:record(root,label,t,phase) for t in O["tests"]}
    controls = {name:retained(root,label,name,tests) for name,tests in RETAINED.items()}
    assert sum(len(r["ray"]) for r in rows.values()) == 180
    assert sum(len(r["overlap"]) for r in rows.values()) == 20
    assert sum(len(r["invalid"]) for r in rows.values()) == 5
    assert sum(len(c["tests"]) for c in controls.values()) == 53
    assert sum(r["exit"]==101 for r in rows.values()) == (7 if phase=="old" else 0)
    return {"rows":rows,"retained":controls}


def semantic(p):
    return {"rows":{k:{n:v for n,v in r.items() if n!="log_sha256"}
                    for k,r in p["rows"].items()},
            "retained":{k:{n:v for n,v in r.items() if n!="log_sha256"}
                        for k,r in p["retained"].items()}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--phase", choices=["old","corrected"], required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--prior", type=Path)
    a = p.parse_args()
    profiles = {k:profile(a.root,k,a.phase) for k in ("debug","release")}
    assert semantic(profiles["debug"]) == semantic(profiles["release"])
    if a.phase == "corrected":
        assert a.prior is not None
        old = {k:profile(a.prior,k,"old") for k in ("debug","release")}
        for k in ("debug","release"):
            before, after = semantic(old[k]), semantic(profiles[k])
            assert before["retained"] == after["retained"]
            for test in O["healthy"]:
                assert before["rows"][test] == after["rows"][test], (test,k)
            for test in O["red"]:
                for key, row in after["rows"][test]["ray"].items():
                    prior = before["rows"][test]["ray"][key]
                    assert prior["expected"] == row["expected"]
                    assert prior["visited"] == row["visited"] and prior["state"] == row["state"]
    else:
        assert a.prior is None
    print(json.dumps({"status":"strict_actual_"+a.phase,"profiles":profiles,
        "per_profile":{"ray_rows":180,"healthy_ray_rows":68,"intended_wrong_ray_rows":112,
        "overlap_rows":20,"invalid_rows":5,"retained_named_tests":53,"retained_targets":15,
        "wrong_named_tests":7 if a.phase=="old" else 0,
        "healthy_named_tests":4 if a.phase=="old" else 11}},sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
