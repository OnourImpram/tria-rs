#!/usr/bin/env python3
"""R102 strict old/corrected raw log guard. No renderer or compiler execution."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct

TOL = 2e-6
N = 8
STRIDE = 9
SMALL = 2.0 ** -24
LIP = 2.0 ** -22
LARGE = 2.0 ** 64
TARGETS = {
    "thin-lip": "r102_desired_thin_lip",
    "tiny-slope": "r102_desired_tiny_slope",
    "large-slope": "r102_desired_large_slope",
    "tiny-chord": "r102_desired_tiny_chord",
    "tiny-capsule": "r102_desired_tiny_capsule",
}
CONTROL_TESTS = {
    "r102_control_ordinary_profiles",
    "r102_control_ordinary_weighting",
    "r102_control_ambiguous_chords",
    "r102_control_vertical_cylinders",
    "r102_control_invalid_inputs",
}
CONTROLS = {
    "ordinary-cone": True,
    "ordinary-lip": True,
    "ordinary-slope": True,
    "ordinary-weighted": True,
    "duplicate-chord": True,
    "cusp-chord": True,
    "vertical-ordinary": True,
    "vertical-tiny": False,
}
DIRECT = {
    "thin-lip": [(1., 0.), (1. + LIP, 0.)],
    "tiny-slope": [(SMALL, 0.), (2. * SMALL, SMALL)],
    "large-slope": [(LARGE, 0.), (2. * LARGE, LARGE)],
    "tiny-chord": [(1., 0.), (1. + LIP, LIP), (1. + 2. * LIP, 2. * LIP)],
    "ordinary-cone": [(1., -1.), (0., 1.)],
    "ordinary-lip": [(1., 0.), (2., 0.)],
    "ordinary-slope": [(1., 0.), (2., 1.)],
    "ordinary-weighted": [(1., 0.), (2., 1.), (4., 2.), (5., 6.)],
    "duplicate-chord": [(1., -0.), (1., -0.)],
    "cusp-chord": [(1., 0.), (2., 1.), (1., 0.)],
    "vertical-ordinary": [(1., 0.), (1., 1.)],
    "vertical-tiny": [(SMALL, 0.), (SMALL, SMALL)],
}
CASES = set(DIRECT) | {"tiny-capsule", "capsule-ordinary-anchor"}
INVALID = {
    "empty": "InvalidPrimitive", "one": "InvalidPrimitive",
    "negative-radius": "InvalidPrimitive", "nan-radius": "InvalidPrimitive",
    "infinite-y": "InvalidPrimitive", "too-few-segments": "InvalidPrimitive",
    "budget": "TooManyVertices",
}
REF_CASES = {"thin-lip", "tiny-slope", "large-slope", "tiny-chord"}
REF_ARCHIVE = "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
REF_FILES = {
    "src/geometries/LatheGeometry.js": "1ec5f504eab419bf2f614d4171ffd5bac93be3a6bd75e2f0fa2b52011f73e52e",
    "build/three.module.js": "39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
    "build/three.core.js": "d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
    "package.json": "6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def strict_json(s):
    def unique(entries):
        result = {}
        for k, v in entries:
            need(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    return json.loads(s, object_pairs_hook=unique,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))


def word(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def value(n):
    return struct.unpack("<f", struct.pack("<I", n))[0]


def word_list(s, length=None):
    v = strict_json(s) if isinstance(s, str) else s
    need(type(v) is list and (length is None or len(v) == length)
         and all(type(x) is int and 0 <= x <= 0xffffffff for x in v), "literal u32 row")
    return v


def insert(table, key, v):
    need(key not in table, f"duplicate row {key}")
    table[key] = v


def test_status(stdout, stderr, old, expected_exit):
    # Rust --nocapture prints first marker after the test title on the same
    # line. Keep that output, and parse the actual libtest title/outcome.
    selected = set(TARGETS.values()) | CONTROL_TESTS
    statuses = {}
    current = None
    for line in stdout.splitlines():
        m = re.fullmatch(r"test (r102_[a-z_]+) \.\.\.(?:\s+(.*))?", line)
        if m:
            need(current is None and m[1] in selected and m[1] not in statuses,
                 "unexpected or duplicate libtest title")
            current = m[1]
            line = m[2] or ""
        if line in {"ok", "FAILED"}:
            need(current is not None, "unowned libtest outcome")
            statuses[current] = line
            current = None
    want = {n: ("FAILED" if old and n in TARGETS.values() else "ok") for n in selected}
    need(current is None and statuses == want, "exact ten named test outcomes")
    need(sum(line == "running 10 tests" for line in stdout.splitlines()) == 1, "exact test count")
    summary = ("test result: FAILED. 5 passed; 5 failed; 0 ignored; 0 measured; 0 filtered out;"
               if old else
               "test result: ok. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;")
    need(sum(line.startswith(summary) for line in stdout.splitlines()) == 1, "exact libtest summary")
    need(expected_exit == (101 if old else 0), "actual process exit")
    merged = stdout + "\n" + stderr
    sentinels = re.findall(r"^R102_LATHE_NORMAL_REQUIRED:([a-z-]+)\s*$", merged, re.MULTILINE)
    need(sorted(sentinels) == (sorted(TARGETS) if old else []), "exact expected panic sentinels")
    panic_titles = re.findall(r"^thread '([^']+)'(?: \(\d+\))? panicked at ", merged, re.MULTILINE)
    need(sorted(panic_titles) == (sorted(TARGETS.values()) if old else []), "only intended panics")
    return statuses


def parse_native(stdout):
    profiles, rows, indices, results, controls, invalid = {}, {}, {}, {}, {}, {}
    for line in stdout.splitlines():
        if "R102_LATHE_" not in line:
            continue
        # Ignore the expected sentinel only here; test_status checks it
        # separately in the actual stdout and stderr.
        line = line[line.index("R102_LATHE_"):]
        if line.startswith("R102_LATHE_NORMAL_REQUIRED:"):
            continue
        m = re.fullmatch(r"R102_LATHE_PROFILE case=([a-z-]+) rings=(\d+) radial=(\d+) words=(\[.*\])", line)
        if m:
            rings = int(m[2])
            need(m[1] in CASES and 2 <= rings <= 10 and int(m[3]) == N, "profile admission")
            insert(profiles, m[1], word_list(m[4], 2 * rings))
            continue
        m = re.fullmatch(r"R102_LATHE_RAW case=([a-z-]+) ring=(\d+) words=(\[.*\])", line)
        if m:
            insert(rows, (m[1], int(m[2])), word_list(m[3], 8 * STRIDE))
            continue
        m = re.fullmatch(r"R102_LATHE_INDEX case=([a-z-]+) words=(\[.*\])", line)
        if m:
            insert(indices, m[1], word_list(m[2]))
            continue
        m = re.fullmatch(r"R102_LATHE_RESULT case=([a-z-]+) expected=(\d+) matched=(\d+) desired=(true|false) legacy=(true|false)", line)
        if m:
            insert(results, m[1], (int(m[2]), int(m[3]), m[4] == "true", m[5] == "true"))
            continue
        m = re.fullmatch(r"R102_LATHE_CONTROL case=([a-z-]+) literal_old=(true|false)", line)
        if m:
            insert(controls, m[1], m[2] == "true")
            continue
        m = re.fullmatch(r"R102_LATHE_INVALID case=([a-z-]+) error=([A-Za-z]+)", line)
        if m:
            insert(invalid, m[1], m[2])
            continue
        raise ValueError("foreign or truncated R102 LATHE marker: " + line[:120])
    need(set(profiles) == set(indices) == CASES and set(results) == set(TARGETS)
         and controls == CONTROLS and invalid == INVALID, "complete exact case inventory")
    need(set(rows) == {(case, j) for case, p in profiles.items() for j in range(len(p)//2)}
         and len(rows) == 48, "complete 48 logical rings")
    return profiles, rows, indices, results, controls, invalid


def profile_values(profile):
    return [(value(profile[i]), value(profile[i+1])) for i in range(0, len(profile), 2)]


def direction(profile, j):
    a, b = profile[max(0, j-1)], profile[min(len(profile)-1, j+1)]
    dr, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dr, dy)
    return (dy / length, -dr / length) if length else (1., 0.)


def expected_normal(radial, axial, i, official=False):
    theta = (i / N) * math.tau
    return ((radial*math.sin(theta), axial, radial*math.cos(theta)) if official else
            (radial*math.cos(theta), axial, radial*math.sin(theta)))


def near_normal(words, want):
    n = tuple(value(x) for x in words[3:6])
    return (all(abs(a-b) <= TOL for a, b in zip(n, want, strict=True))
            and abs(math.sqrt(sum(x*x for x in n))-1.) <= TOL)


def geometry_indices(rings, official=False):
    indices = []
    if official:
        for i in range(N):
            for j in range(rings-1):
                a = j+i*rings
                b, c, d = a+rings, a+rings+1, a+1
                indices.extend([a, b, d, c, d, b])
    else:
        for j in range(rings-1):
            for i in range(N):
                a = j*STRIDE+i
                b = a+STRIDE
                indices.extend([a, b, a+1, b, b+1, a+1])
    return indices


def vertices(ring):
    return [ring[i:i+8] for i in range(0, len(ring), 8)]


def geometry(profile, case, rows, indices, official=False):
    p = profile_values(profile)
    need(all(math.isfinite(r) and math.isfinite(y) and r >= 0 for r,y in p), "finite represented profile")
    need(indices[case] == geometry_indices(len(p), official), f"exact index order {case}")
    for j, (r, y) in enumerate(p):
        for i, w in enumerate(vertices(rows[case, j])):
            x0, y0, z0, *_ = map(value, w)
            need(all(math.isfinite(value(k)) for k in w), f"finite raw row {case}")
            t = i/N*math.tau
            x, z = (r*math.sin(t), r*math.cos(t)) if official else (r*math.cos(t), r*math.sin(t))
            need(abs(x0-x) <= TOL*r and abs(z0-z) <= TOL*r and w[1] == word(y),
                 f"represented positions {case}/{j}/{i}")
            need(w[6:] == [word(i/N), word(j/(len(p)-1))], f"UV words {case}/{j}/{i}")


def validate_native(parsed, old):
    profiles, rows, indices, results, _, _ = parsed
    for case, sample in DIRECT.items():
        need(profiles[case] == [word(x) for p in sample for x in p], f"exact dyadic profile {case}")
    # Capsule points use f32 trigonometry, so admit the genuine represented
    # old authored profile only within a small analytic tolerance. Scaling
    # is an exact binary exponent relationship, not an epsilon comparison.
    cap = profile_values(profiles["capsule-ordinary-anchor"])
    need(len(cap) == 10 and len(profiles["tiny-capsule"]) == 20, "capsule ring count")
    for j in range(10):
        t = (j if j < 5 else j-5)/4
        theta = (-math.pi/2+t*math.pi/2) if j < 5 else t*math.pi/2
        want = (max(0., math.cos(theta)), (-1 if j<5 else 1)+math.sin(theta))
        need(all(abs(a-b) <= TOL for a,b in zip(cap[j],want,strict=True)), "capsule analytic profile")
    need(profiles["tiny-capsule"] == [word(value(w)*SMALL) for w in profiles["capsule-ordinary-anchor"]],
         "capsule exact power-of-two profile")
    for case, profile in profiles.items():
        geometry(profile, case, rows, indices)
        p = profile_values(profile)
        matches = 0
        for j in range(len(p)):
            for i, w in enumerate(vertices(rows[case,j])):
                if case == "tiny-capsule":
                    anchor = vertices(rows["capsule-ordinary-anchor",j])[i]
                    want = [value(k) for k in anchor[3:6]]
                    need(w[:3] == [word(value(k)*SMALL) for k in anchor[:3]] and w[6:] == anchor[6:],
                         "capsule actual position bit scale and same UV")
                else:
                    want = expected_normal(*direction(p,j),i)
                matches += int(near_normal(w,want))
                if old and case in TARGETS:
                    legacy = (0.,1.) if case == "large-slope" else (1.,0.)
                    need(near_normal(w,expected_normal(*legacy,i)), f"actual literal old direction class {case}")
        total = len(p)*STRIDE
        if case in TARGETS:
            need(results[case] == (total,matches,not old,old), f"actual analytic normal result {case}")
            need((matches < total) if old else (matches == total), f"exact expected normal admission {case}")
        else:
            need(matches == total, f"healthy analytic direction {case}")
    need(value(rows["capsule-ordinary-anchor",0][4]) < -.9 and
         value(rows["capsule-ordinary-anchor",9][4]) > .9, "positive cap direction controls")


def validate_reference(raw):
    profiles, rows, indices = {}, {}, {}
    meta = None
    done = False
    for line in raw.decode("utf-8").splitlines():
        m = re.fullmatch(r"R102_LATHE_R188_(META|PROFILE|ROW|INDEX) (\{.*\})", line)
        if m:
            obj = strict_json(m[2])
            need(not done, "reference rows after completion")
            kind = m[1]
            if kind == "META":
                need(meta is None, "duplicate reference identity")
                meta = obj
            elif kind == "PROFILE":
                need(set(obj) == {"case","rings","radial","words"}
                     and obj["case"] in REF_CASES and obj["radial"] == N
                     and obj["rings"] == len(DIRECT[obj["case"]]), "reference profile identity")
                insert(profiles,obj["case"],word_list(obj["words"],2*obj["rings"]))
            elif kind == "ROW":
                need(set(obj) == {"case","ring","words"} and type(obj["ring"]) is int, "reference row identity")
                insert(rows,(obj["case"],obj["ring"]),word_list(obj["words"],8*STRIDE))
            else:
                need(set(obj) == {"case","words"}, "reference index identity")
                insert(indices,obj["case"],word_list(obj["words"]))
        else:
            need(line == "R102_LATHE_R188_DONE cases=4 rings=9 raw_vertices=81" and not done,
                 "foreign reference log line")
            done = True
    need(meta == {"version":"0.188.0","revision":"188","archiveBytes":4490394,
                  "archiveSha256":REF_ARCHIVE,"files":REF_FILES} and done, "exact official r188 identity")
    need(set(profiles) == set(indices) == REF_CASES and
         set(rows) == {(case,j) for case in REF_CASES for j in range(len(DIRECT[case]))}
         and len(rows)==9,"exact official four cases nine rings")
    for case, profile in profiles.items():
        need(profile == [word(x) for p in DIRECT[case] for x in p], "exact reference represented input")
        geometry(profile,case,rows,indices,True)
        p = profile_values(profile)
        for j in range(len(p)):
            for i, w in enumerate(vertices(rows[case,j])):
                need(near_normal(w,expected_normal(*direction(p,j),i,True)),
                     f"official r188 actual meridian normal {case}/{j}/{i}")
    return {"source":meta,"cases":4,"rings":9,"vertices":81,"rawLog":pair(raw)}


def compare_previous(current, previous):
    cp, cr, ci, *_ = current
    pp, pr, pi, *_ = previous
    need(cp == pp and ci == pi and set(cr) == set(pr), "exact retained profiles/index buffers")
    normal_changes = 0
    exact_control_rows = 0
    for key, row in cr.items():
        case = key[0]
        before = pr[key]
        if case not in TARGETS and case != "vertical-tiny":
            need(row == before, f"literal retained ordinary row {key}")
            exact_control_rows += 1
        for a,b in zip(vertices(row),vertices(before),strict=True):
            need(a[:3] == b[:3] and a[6:] == b[6:], f"retained actual positions/UV {key}")
            if a[3:6] != b[3:6]:
                normal_changes += 1
    need(normal_changes > 0, "actual intended normal changes")
    return {"allPositionsUvAndIndexWordsLiteral":True,"ordinaryRowsLiteral":exact_control_rows,
            "normalWordsChangedVertices":normal_changes}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["old","corrected"], required=True)
    ap.add_argument("--stdout", type=Path, required=True)
    ap.add_argument("--stderr", type=Path, required=True)
    ap.add_argument("--exit", type=Path, required=True)
    ap.add_argument("--reference-log", type=Path)
    ap.add_argument("--old-stdout", type=Path)
    ap.add_argument("--old-stderr", type=Path)
    ap.add_argument("--old-exit", type=Path)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    old = args.mode == "old"
    raw_out, raw_err, ex = args.stdout.read_bytes(), args.stderr.read_bytes(), args.exit.read_bytes()
    need(ex == (b"101\n" if old else b"0\n"), "literal process exit file")
    stdout, stderr = raw_out.decode("utf-8"), raw_err.decode("utf-8")
    statuses = test_status(stdout,stderr,old,int(ex))
    parsed = parse_native(stdout)
    validate_native(parsed,old)
    ref = validate_reference(args.reference_log.read_bytes()) if args.reference_log else None
    prior_paths = [args.old_stdout,args.old_stderr,args.old_exit]
    need(all(p is None for p in prior_paths) or (not old and all(p is not None for p in prior_paths)),
         "all prior raw channels required together")
    prior = None
    if all(p is not None for p in prior_paths):
        before, err, code = [p.read_bytes() for p in prior_paths]
        need(code == b"101\n", "literal original OLD process exit")
        text = before.decode("utf-8")
        test_status(text,err.decode("utf-8"),True,101)
        previous = parse_native(text)
        validate_native(previous,True)
        prior = {"stdout":pair(before),"stderr":pair(err),"exit":pair(code),
                 **compare_previous(parsed,previous)}
    receipt = {"schema":"tria-r102-lathe-profile-raw-v1","mode":args.mode,
               "stdout":pair(raw_out),"stderr":pair(raw_err),"exit":pair(ex),
               "statuses":statuses,"rawMeshes":14,"rawRings":48,"rawVertices":432,
               "rawTriangles":544,"invalidControls":7,"officialReference":ref,
               "priorActualComparison":prior}
    args.output.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(f"R102_LATHE_GUARD {args.mode}: exact ten tests, 14 meshes, 48 rings, 432 vertices, 544 triangles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
