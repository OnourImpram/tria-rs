#!/usr/bin/env python3
"""Independent R84 two-phase evidence isolation and literal native image join."""
import argparse
import hashlib
import json
import re
from pathlib import Path

SIZE = 64
RAW_BYTES = SIZE * SIZE * 4
FULL = ("full1", "full4")
MODES = (*FULL, "tier1")
PHASES = ("legacy", "desired")
D = (0.25, 0.125, 0.0, 0.25)
LONE_OLD = (0.375, 0.1875, 0.25, 0.625)
LONE_NEW = (0.5, 0.25, 0.25, 0.75)
OPAQUE = (0.0, 1.0, 0.0, 1.0)
SHARED = (7/16, 7/32, 1/16, 13/16)
# Source CASES: authored dyadic color/alpha controls, independent of the
# candidate blend implementation. Keep the entire named inventory fixed.
CASES = {
    "lone": (1, LONE_OLD, LONE_NEW),
    "late-clamp": (3, (15/32, 0, 0, 29/32), (7/8, 0, 0, 1)),
    "equal-add-normal": (2, (9/32, 9/16, 0, 13/16), (5/16, 5/8, 0, 7/8)),
    "equal-normal-add": (2, (17/32, 5/16, 0, 13/16), (9/16, 5/8, 0, 1)),
    "shared-middle": (3, (15/32, 15/64, 1/32, 29/32), (9/16, 9/32, 1/16, 1)),
    "occluded-center": (2, LONE_OLD, LONE_NEW),
    "perspective": (1, LONE_OLD, LONE_NEW),
    "zero-alpha": (1, D, D),
    "hidden-bound": (1, LONE_OLD, LONE_OLD),
    "occluded-full": (2, OPAQUE, OPAQUE),
    "empty": (1, LONE_OLD, LONE_OLD),
    "ordinary-shared": (3, SHARED, SHARED),
}
DENIALS = {
    "ordinal": "InvalidDraw", "duplicate": "DuplicateDraw",
    "budget": "TooManyDraws",
    **dict.fromkeys(("texture", "mask", "nonblend", "optical", "lit",
                     "authored-custom", "vertex-color", "posed", "selected",
                     "caster", "reflected"), "UnsupportedDraw"),
    "post": "UnsupportedFrame", "invalid-frame": "Frame",
    "wrong-format": "InvalidTarget", "missing-render-usage": "InvalidTarget",
}
REPEATS = ("warm", "after-clear")
SENTINEL = bytes((i*m % 251) for i in range(SIZE*SIZE) for m in (3, 7, 11, 13))
PREFIX = "R84_GPU_ADDITIVE_"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def filename(mode, case, role):
    return f"{mode}-{case}-{role}.rgba"


def expected_names():
    out = set()
    for mode in MODES:
        for case in CASES:
            roles = ("ordinary", "reference-old", "empty")
            if mode in FULL:
                roles += ("reference-new", "actual")
                if case == "shared-middle":
                    roles += REPEATS
            out.update(filename(mode, case, role) for role in roles)
        rows = DENIALS if mode in FULL else {"tier1": "UnsupportedTier"}
        out.update(filename(mode, name, role) for name in rows for role in ("deny-before", "deny-after"))
        out.add(filename(mode, "ordinary", "after"))
    require(len(out) == 237, "oracle inventory count")
    return out


def changed_names():
    out = {filename(m, c, "actual") for m in FULL for c, (_, old, new) in CASES.items() if old != new}
    out |= {filename(m, "shared-middle", role) for m in FULL for role in REPEATS}
    require(len(out) == 18, "oracle changed inventory count")
    return out


def digest(data):
    return hashlib.sha256(data).hexdigest()


def phase_records(raw, phase, expected_phases):
    require(raw.is_dir() and not raw.is_symlink(), "raw root must be a regular directory")
    paths = list(raw.iterdir())
    require({p.name for p in paths} == set(expected_phases), "unexpected root phase/flat-path inventory")
    require(all(p.is_dir() and not p.is_symlink() for p in paths), "phase root type")
    directory = raw / phase
    files = list(directory.iterdir())
    require({p.name for p in files} == expected_names(), f"{phase} literal filename inventory")
    records = {}
    for p in files:
        require(p.is_file() and not p.is_symlink(), f"{phase}/{p.name} not a regular file")
        data = p.read_bytes()
        require(len(data) == RAW_BYTES, f"{phase}/{p.name} byte size")
        records[p.name] = data
    counts = {m: sum(n.startswith(m+"-") for n in records) for m in MODES}
    require(counts == {"full1": 99, "full4": 99, "tier1": 39}, f"{phase} per-mode inventory")
    return records


def snapshot(records):
    return {"phase": "legacy", "count": len(records), "bytesPerFile": RAW_BYTES,
            "sha256": {n: digest(b) for n, b in sorted(records.items())}}


def reference(case, desired, data):
    # Do not impose an absolute RGB rounding model: the original actual
    # native test verifies the authored ordering and exact alpha and literal
    # covered geometry, which this independent verifier repeats.
    rgba = CASES[case][2 if desired else 1]
    first = tuple(data[:4])
    require(first[3] == int(rgba[3] * 255 + 0.5), f"{case} alpha")
    for i, (value, code) in enumerate(zip(rgba[:3], first[:3])):
        require((code == 0 if value == 0 else code == 255 if value == 1 else 1 <= code <= 254),
                f"{case} RGB range")
        for ov, oc in zip(rgba[i+1:3], first[i+1:3]):
            require((code > oc) - (code < oc) == (value > ov) - (value < ov), f"{case} RGB ordering")
    for i in range(SIZE * SIZE):
        x, y = i % SIZE, i // SIZE
        expected = (0, 255, 0, 255) if case == "occluded-center" and 16 <= x < 48 and 16 <= y < 48 else first
        require(tuple(data[4*i:4*i+4]) == expected, f"{case} full pixel {i}")


def gap_pixels(a, b):
    return sum(a[i:i+4] != b[i:i+4] for i in range(0, RAW_BYTES, 4))


def assert_images(phase, records):
    for m in MODES:
        get = lambda case, role: records[filename(m, case, role)]
        for c, (_, old, new) in CASES.items():
            a = get(c, "ordinary")
            require(a == get(c, "reference-old") == get(c, "empty"), f"{phase}/{m}/{c} legacy controls")
            reference(c, False, a)
            if m in FULL:
                b = get(c, "reference-new")
                reference(c, True, b)
                expected = 0 if old == new else 3072 if c == "occluded-center" else 4096
                require(gap_pixels(a, b) == expected, f"{phase}/{m}/{c} independent reference gap")
                actual = get(c, "actual")
                require(actual == (a if phase == "legacy" else b), f"{phase}/{m}/{c} actual literal")
                if c == "shared-middle":
                    require(all(get(c, role) == actual for role in REPEATS), f"{phase}/{m} repeated actual")
        denials = DENIALS if m in FULL else {"tier1": "UnsupportedTier"}
        for d in denials:
            require(get(d, "deny-before") == get(d, "deny-after") == SENTINEL, f"{phase}/{m}/{d} atomic sentinel")
        require(get("ordinary", "after") == get("lone", "ordinary"), f"{phase}/{m} ordinary restored")


def test_log(evidence, name, function, filtered):
    require((evidence / f"{name}.exit").read_text().strip() == "0", f"{name} test exit")
    log = (evidence / f"{name}.log").read_text()
    require(re.findall(r"^running (\d+) tests?$", log, re.M) == ["1"], f"{name} selected test count")
    require(re.findall(r"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; (\d+) filtered out;", log, re.M)
            == [("1", "0", "0", str(filtered))], f"{name} result")
    require(re.findall(r"^test (\w+) \.\.\. ", log, re.M) == [function], f"{name} exact named test")
    require(not any(x in log for x in ("NOT RUN:", "panicked at", "could not compile", "error[E")),
            f"{name} missing or failed actual execution")
    return log


def assert_markers(log, phase):
    expected = []
    adapter_expected = {(m, role): ("WebGpuFull" if m in FULL else "WebGl2Downlevel",
                                   4 if m == "full4" else 1)
                        for m in MODES for role in ("actual", "reference")}
    adapters = {}
    for m in MODES:
        for c, (instances, old, new) in CASES.items():
            if m in FULL:
                g = 0 if old == new else 3072 if c == "occluded-center" else 4096
                expected.append(f"ROW mode={m} case={c} target={str(old != new).lower()} gap={g if phase == 'legacy' else 0} expected_gap={g} exact=true empty=true instances={instances} draws={instances}")
                if c == "shared-middle":
                    expected.extend(f"REPEAT mode={m} stage={role} exact=true instances=3 draws=3" for role in REPEATS)
            else:
                expected.append(f"TIER1 mode={m} case={c} ordinary=true empty=true instances={instances} draws={instances}")
        rows = DENIALS if m in FULL else {"tier1": "UnsupportedTier"}
        for d, want in rows.items():
            observed = "not-called" if phase == "legacy" else want
            expected.append(f"DENIAL mode={m} case={d} expected={want} observed={observed} unchanged=true")
        target = 7 if m in FULL else 0
        unresolved = target if phase == "legacy" else 0
        healthy, denials, raw = (5, 18, 99) if m in FULL else (12, 1, 39)
        expected.append(f"MODE mode={m} targets={target} unresolved={unresolved} healthy={healthy} denials={denials} raw={raw}")
    expected.append(f"DONE phase={phase} targets=14 unresolved={14 if phase == 'legacy' else 0} healthy=22 denials=37 raw=237")
    actual = []
    for line in log.splitlines():
        if PREFIX not in line:
            continue
        marker = line.split(PREFIX, 1)[1]
        if marker.startswith("ADAPTER "):
            m = re.fullmatch(r'ADAPTER mode=(\w+) role=(\w+) tier=(\w+) samples=(\d+) (AdapterInfo \{.*\})', marker)
            require(m is not None, f"{phase}: malformed adapter row")
            mode, role, tier, samples, info = m.groups()
            key = mode, role
            require(key not in adapters and adapter_expected.get(key) == (tier, int(samples)), f"{phase}: adapter role/tier")
            require(re.search(r'name: "[^"]*llvmpipe[^"]*"', info, re.I) is not None and
                    re.search(r'\bdevice_type:\s*Cpu\b', info) is not None and
                    re.search(r'\bbackend:\s*Vulkan\b', info) is not None, f"{phase}: expected software Vulkan adapter")
            adapters[key] = info
        else:
            actual.append(marker)
    require(set(adapters) == set(adapter_expected), f"{phase}: six adapter rows")
    require(actual == expected, f"{phase}: expected exact ordered native row/mode/done inventory")
    return {"/".join(k): v for k, v in adapters.items()}


def verify(evidence):
    raw = evidence / "raw"
    require((evidence / "legacy-snapshot.exit").read_text().strip() == "0", "legacy snapshot exit")
    require(not (evidence / "legacy-snapshot.stderr").read_bytes(), "legacy snapshot stderr")
    legacy = phase_records(raw, "legacy", PHASES)
    desired = phase_records(raw, "desired", PHASES)
    before = json.loads((evidence / "legacy-inventory.json").read_text())
    require(before == snapshot(legacy), "legacy bytes replaced after desired phase")
    pure = test_log(evidence, "exclusive", "r84_evidence_phase_isolation_and_exclusive_create", 1)
    require(PREFIX not in pure, "pure exclusive-create test must not need GPU evidence")
    adapters = {}
    for phase, records in (("legacy", legacy), ("desired", desired)):
        log = test_log(evidence, phase, f"r84_gpu_additive_blend_{phase}", 0 if phase == "legacy" else 1)
        adapters[phase] = assert_markers(log, phase)
        assert_images(phase, records)
    changed = {n for n in legacy if legacy[n] != desired[n]}
    require(changed == changed_names(), "cross-phase filenames differ from the seven changed cases and two shared-middle repeats per Full mode")
    require(len(legacy) - len(changed) == 219, "cross-phase unchanged count")
    return {"status": "PASS", "softwareAdapter": "llvmpipe CPU Vulkan (not physical GPU)",
            "phaseFiles": {p: 237 for p in PHASES}, "modeFilesPerPhase": {"full1": 99, "full4": 99, "tier1": 39},
            "bytesPerFile": RAW_BYTES, "totalFiles": 474, "same": 219,
            "changed": sorted(changed), "legacyFrozen": True,
            "adapters": adapters, "rawSha256": {p: {n: digest(b) for n, b in sorted(records.items())}
                                               for p, records in (("legacy", legacy), ("desired", desired))}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("snapshot", "verify"))
    p.add_argument("evidence", type=Path)
    a = p.parse_args()
    if a.mode == "snapshot":
        result = snapshot(phase_records(a.evidence / "raw", "legacy", ("legacy",)))
    else:
        result = verify(a.evidence)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
