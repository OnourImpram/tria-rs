#!/usr/bin/env python3
"""Exact R76 immutable old manifest + current adjacent native GPU controls."""
import argparse
import hashlib
import json
import re
from pathlib import Path

H = lambda b: hashlib.sha256(b).hexdigest()
OLD_MANIFEST = "37f436f2de99ae7d99dd2a8e6dd53e19a9127e75cfa871e4b570bc2ea53d0b70"
OLD_RECEIPT = "accae42ffb544e603c75c07f9d4f3c6e26092c2ef9f1790dbd6a473153ac15ba"
ANCHORS = "84ca7245f4bc8c58f25022cefa95cacdb5dab16b4d3ab3585e31c977d21b145e"


def need(value, detail):
    if not value:
        raise AssertionError(detail)


def row(data):
    return {"bytes": len(data), "sha256": H(data)}


def output(path, value):
    need(not path.exists(), "fresh evidence output")
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def exact_inventory(root):
    need(root.is_dir() and not root.is_symlink(), "real directory")
    paths = {}
    for p in root.rglob("*"):
        need(not p.is_symlink() and (p.is_dir() or p.is_file()), "no links or special members")
        if p.is_file():
            n = p.relative_to(root).as_posix()
            need(n not in paths, "unique path")
            paths[n] = p
    return paths


def old_input(root, out):
    files = exact_inventory(root)
    need(len(files) == 247, "exact old provider inventory")
    manifest = files["SHA256SUMS"].read_bytes()
    need(H(manifest) == OLD_MANIFEST, "immutable old archive manifest")
    rows = {}
    for line in manifest.decode().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  \./(.+)", line)
        need(m and m[2] not in rows, "exact unique manifest")
        rows[m[2]] = m[1]
    need(len(rows) == 246 and set(rows) == set(files) - {"SHA256SUMS"}, "complete old manifest")
    for n, digest in rows.items():
        need(H(files[n].read_bytes()) == digest, "immutable old member " + n)
    receipt = files["receipt.json"].read_bytes()
    need(H(receipt) == OLD_RECEIPT, "exact admitted receipt")
    r = json.loads(receipt)
    need(r["verified"] and r["phase"] == "legacy" and r["unresolved"] == 21
         and r["healthyControls"] == 9 and r["actualTypedDenials"] == 0
         and r["rejectionSentinels"] == 54 and len(r["raw"]) == 234, "admitted old scope")
    need(files["terminal.txt"].read_bytes() == b"pure=0\nactual=101\ncompile=101\nguard=0\n", "old console exits")
    need({n.removeprefix("raw/") for n in rows if n.startswith("raw/")} == set(r["raw"]), "old raw map complete")
    need(all(row(files["raw/" + n].read_bytes()) == v for n, v in r["raw"].items()), "old raw bytes exact")
    output(out, {"verified": True, "artifact": 17946603624, "run": 52037667928,
                 "job": 160898814084, "providerOriginalBytes": 218183,
                 "providerOriginalSHA256": "a4257075faa92da4bdcc6051b75048b40b8ea42fa0e68198f8e2891b9e0b6841",
                 "manifestSHA256": H(manifest), "entries": len(rows),
                 "receiptSHA256": H(receipt), "rawCount": len(r["raw"])})


def markers(text, prefix):
    return re.findall(r"^(?:test [^\n]+ \.\.\. )?(" + prefix + r"_[^\n]+)", text, re.M)


def one_test(log, name):
    text = log.read_text()
    need("panicked at" not in text and re.search(r"^test result: ok\. 1 passed; 0 failed; 0 ignored;", text, re.M),
         "actual selected test success")
    need(re.search(r"^test " + re.escape(name) + r" \.\.\. (?:ok|R\d+_)", text, re.M),
         "exact selected test name")
    return text


def compare_markers(text, prefix, wanted):
    observed = markers(text, prefix)
    need(len(observed) == len(wanted), "complete actual marker chronology")
    for a, b in zip(observed, wanted):
        if "_ADAPTER " in b:
            # Do not infer a physical GPU or exact host CPU from a name.
            # Each tier/sample/role is exact; independently admit the current adapter.
            need(a.split(" AdapterInfo {", 1)[0] == b.split(" AdapterInfo {", 1)[0]
                 and re.search(r'name: "[^"\n]*llvmpipe[^"\n]*"', a, re.I)
                 and 'device_type: Cpu' in a and 'backend: Vulkan' in a
                 and 'driver: "llvmpipe"' in a, "genuine native software adapter")
        else:
            need(a == b, "exact behavioral marker " + b)
    return observed


def anchors(path):
    raw = path.read_bytes()
    need(H(raw) == ANCHORS, "exact historical actual anchor map")
    a = json.loads(raw)
    need(len(a["r74Capture"]["raw"]) == 19 and len(a["r74Capture"]["markers"]) == 29
         and len(a["r75Lut"]["raw"]) == 99 and len(a["r75Lut"]["markers"]) == 28,
         "exact retained scope")
    return a


def retained(a, capture_log, capture, lut_log, lut, cap_log, out):
    rows = {}
    for key, prefix, test, log, raw in (
        ("r74Capture", "R74_CAPTURE", "r74_display_capture_direct_monitor_and_atomic_rejections", capture_log, capture),
        ("r75Lut", "R75_LUT_PIPELINE", "display_lut::r75_pipeline_tests::r75_gpu_display_lut_pipeline_reuse", lut_log, lut),
    ):
        prior = a[key]
        actual = compare_markers(one_test(log, test), prefix, prior["markers"])
        files = exact_inventory(raw)
        need(set(files) == set(prior["raw"]), "complete retained raw inventory " + key)
        current = {n: row(p.read_bytes()) for n, p in sorted(files.items())}
        need(current == prior["raw"], "literal retained whole raw " + key)
        rows[key] = {"source": prior["source"], "raw": current, "actualMarkers": actual,
                     "actualLog": row(log.read_bytes()), "allHistoricalExact": True}
    one_test(cap_log, "display_viewport::tests::viewport_rectangle_cap_and_overflow")
    output(out, {"verified": True, "currentRawCount": 118, "R74CaptureCount": 19,
                 "R75LutCount": 99, "cap": row(cap_log.read_bytes()),
                 "anchorsSHA256": ANCHORS, "current": rows,
                 "qualification": "Actual selected native software Vulkan tests; all 118 whole RGBA match immutable prior admitted actual hashes. R74 debug desired only, R75 private pipeline creation and lifetime controls; no extra broad suite."})


def pure(a):
    failures = 0
    for key, prefix in (("r74Capture", "R74_CAPTURE"), ("r75Lut", "R75_LUT_PIPELINE")):
        lines = a[key]["markers"]
        s = "\n".join(lines)
        need(compare_markers(s, prefix, lines) == lines, "exact synthetic marker control")
        for bad in (
            "\n".join(lines[:-1]),
            s.replace("device_type: Cpu", "device_type: DiscreteGpu", 1),
            "\n".join(lines[:-1] + [lines[-1] + " false"]),
        ):
            try:
                compare_markers(bad, prefix, lines)
            except AssertionError:
                failures += 1
            else:
                raise AssertionError("bad synthetic marker accepted")
    need(failures == 6, "exact synthetic negatives")
    print(json.dumps({"pureOnly": True, "syntheticPositive": 2, "syntheticRejected": failures,
                      "retainedExpectedRaw": 118, "anchorsSHA256": ANCHORS}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--old", type=Path)
    p.add_argument("--anchors", type=Path)
    p.add_argument("--pure", action="store_true")
    p.add_argument("--capture-log", type=Path)
    p.add_argument("--capture", type=Path)
    p.add_argument("--lut-log", type=Path)
    p.add_argument("--lut", type=Path)
    p.add_argument("--cap-log", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.old:
        need(a.out and not a.anchors and not a.pure, "exact old-input command")
        old_input(a.old, a.out)
    else:
        need(a.anchors, "retained anchors")
        q = anchors(a.anchors)
        if a.pure:
            pure(q)
        else:
            need(all((a.capture_log, a.capture, a.lut_log, a.lut, a.cap_log, a.out)), "all current actual inputs")
            retained(q, a.capture_log, a.capture, a.lut_log, a.lut, a.cap_log, a.out)

if __name__ == "__main__":
    main()
