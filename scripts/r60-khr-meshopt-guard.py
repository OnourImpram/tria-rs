#!/usr/bin/env python3
"""Guard only actual R60 native libtest output. No synthetic output is runtime evidence."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

WIRE = "./meshopt%20wire.bin"
FALL = "./meshopt%20fallback.bin"
KHR = 'Unsupported("required extension KHR_meshopt_compression")'
UNKNOWN = 'Unsupported("required extension TRIA_TEST_unknown")'
SOURCE = "MeshoptCubeTest.bin"
FALLBACK = "MeshoptCubeTestFallback.bin"
IMAGES = [f"row{i}.png" for i in range(5)] + [f"col{i}.png" for i in range(5)]


def names(items):
    return json.dumps(items, separators=(", ", ": "))


def probe(tag, manifest, load, calls):
    return f"R60 probe {tag}: manifest={manifest}; load={load}; calls={names(calls)}"


def ok(items):
    return f"Ok({names(items)})"


def err(value):
    return f"Err({value})"


def row(tag, m, a, calls):
    return probe(tag, m, a, calls)


def required(tag):
    return row(tag, err(KHR), KHR, [])


TINY = {
    "r60_prior_plain_exact_triangle_and_budget": (True, [
        row("plain", ok([FALL]), "Ok", [FALL]),
        row("plain-cap", err('Limit("external buffer bytes")'), 'Limit("external buffer bytes")', []),
        "R60 exact prior plain: exact triangle and budget54/53",
    ], []),
    "r60_prior_ext_v0_triangle_and_budget": (True, [
        row("ext-prior", ok([WIRE]), "Ok", [WIRE]),
        "R60 exact triangle ext-prior: 3 vertices, 3 indices, 3 exact RGBA, 1 binding",
        row("ext-cap", ok([WIRE]), 'Limit("meshopt decoded bytes")', [WIRE]),
        "R60 exact prior EXT: exact triangle and budget134/133",
    ], []),
    "r60_prior_optional_complete_fallback_remains_valid": (True, [
        row("optional-complete", ok([WIRE, FALL]), "Ok", [WIRE, FALL]),
        "R60 exact prior optional: triangle; ignored=true",
    ], []),
    "r60_prior_unknown_required_stops_before_resolver": (True, [
        row("unknown-required", err(UNKNOWN), UNKNOWN, []),
    ], []),
}
for name, tag in [
    ("r60_desired_required_tagged_v1_color", "required-tagged"),
    ("r60_desired_required_untagged_v1_color", "required-untagged"),
    ("r60_desired_required_embedded_glb", "required-glb"),
    ("r60_desired_disjoint_mixed_untagged", "mixed-untagged"),
    ("r60_desired_disjoint_mixed_tagged", "mixed-tagged"),
]:
    TINY[name] = (False, [required(tag)], [f"R60 desired {tag}: {KHR}"])
TINY["r60_desired_optional_tagged_external_fallback_not_requested"] = (
    False, [row("optional-source-only", ok([WIRE, FALL]), f'MissingResource("{FALL}")', [WIRE, FALL])],
    [f'R60 desired optional-source-only: MissingResource("{FALL}")'])
for name, tag in [
    ("r60_desired_reject_dual_namespace_on_buffer_view", "dual-view"),
    ("r60_desired_reject_dual_namespace_on_buffer", "dual-buffer"),
]:
    TINY[name] = (False, [
        row(tag, ok([WIRE]), "Ok", [WIRE]),
        f"R60 old dual witness {tag}: exact triangle, ignored KHR",
    ], [f"R60 desired {tag}: invalid dual namespace before resolver"])
TINY["r60_desired_exact_declared_and_decoded_budgets"] = (False, [
    required(f"budget{n}") for n in (111, 112, 165, 166)
], [f"left: {KHR}", 'right: Limit("external buffer bytes")'])
TINY["r60_desired_reject_malformed_descriptors_before_resolver"] = (False, [
    required(tag) for tag in (
        "parent-stride", "parent-span", "source-span", "output-count",
        "index-filter", "tagged-source", "wrong-flavor-tag", "plain-tagged-parent")
], ["R60 desired parent-stride: specific invalid layout before resolver"])
TINY["r60_desired_malformed_wire_fails_after_exact_dependency"] = (
    False, [required("bad-wire")], [f'called `Result::unwrap()` on an `Err` value: {KHR}'])
TINY["r60_desired_optional_tag_without_physical_fallback_rejected_early"] = (
    False, [row("optional-no-physical", ok([WIRE]), 'Invalid("missing GLB BIN chunk")', [WIRE])],
    ["R60 desired optional-no-physical: invalid absent optional fallback before resolver"])

# Avoid asserting renderer parity. The official assertion is native asset
# geometry/attributes/track equivalence to independent uncompressed bytes.
def shape(tag):
    return f"R60 official shape {tag}: 35 meshes/nodes/bindings, 640 vertices, 960 indices, 320 triangles, 20 COLOR_0, 10 images, 5 tracks"

OLD_NAMES = [SOURCE, FALLBACK, *IMAGES]
CORE = row("official-core", ok(OLD_NAMES), "Ok", OLD_NAMES)
OFFICIAL = {
    "r60_official_prior_optional_and_core_fallback": (True, [
        CORE, shape("core"), row("official-optional", ok(OLD_NAMES), "Ok", OLD_NAMES),
        shape("optional"), "R60 official optional comparison: attributes/tracks; ignored=true",
    ], []),
    "r60_official_desired_required_compressed_equivalent": (False, [
        CORE, shape("core"), required("official-required"),
    ], [f"R60 desired official-required: {KHR}"]),
}


def marker_lines(block):
    # With --nocapture and --test-threads=1 libtest prefixes the first probe
    # on the same line as the test name. Ignore only that framing prefix.
    return [m.group(0) for m in re.finditer(
        r"R60 (?:probe |exact |old dual witness |official (?:shape |optional comparison: |required comparison: )).+",
        block)]


def invalid_probe(tag):
    # The exact Invalid text is selected during product implementation, but
    # source admission and import must agree BEFORE any resolver invocation.
    quoted = r'Invalid\("[^"\n]+"\)'
    return rf'R60 probe {re.escape(tag)}: manifest=Err\(({quoted})\); load=\1; calls=\[\]'


def green_markers(name, prior_markers):
    literal = lambda value: re.escape(value)
    triangle = lambda tag: literal(
        f"R60 exact triangle {tag}: 3 vertices, 3 indices, 3 exact RGBA, 1 binding")
    if name in (
        "r60_prior_plain_exact_triangle_and_budget", "r60_prior_ext_v0_triangle_and_budget",
        "r60_prior_unknown_required_stops_before_resolver"):
        return [literal(x) for x in prior_markers]
    if name == "r60_prior_optional_complete_fallback_remains_valid":
        return [
            literal(row("optional-complete", ok([WIRE]), "Ok", [WIRE])),
            literal("R60 exact prior optional: triangle; ignored=false")]
    single = {
        "r60_desired_required_tagged_v1_color": "required-tagged",
        "r60_desired_required_untagged_v1_color": "required-untagged",
        "r60_desired_required_embedded_glb": "required-glb",
        "r60_desired_optional_tagged_external_fallback_not_requested": "optional-source-only",
        "r60_desired_disjoint_mixed_untagged": "mixed-untagged",
        "r60_desired_disjoint_mixed_tagged": "mixed-tagged",
    }
    if name in single:
        tag = single[name]
        deps = [] if tag == "required-glb" else [WIRE]
        return [literal(row(tag, ok(deps), "Ok", deps)), triangle(tag)]
    if name == "r60_desired_reject_dual_namespace_on_buffer_view":
        return [invalid_probe("dual-view")]
    if name == "r60_desired_reject_dual_namespace_on_buffer":
        return [invalid_probe("dual-buffer")]
    if name == "r60_desired_optional_tag_without_physical_fallback_rejected_early":
        return [invalid_probe("optional-no-physical")]
    if name == "r60_desired_exact_declared_and_decoded_budgets":
        return [
            literal(row("budget111", err('Limit("external buffer bytes")'), 'Limit("external buffer bytes")', [])),
            literal(row("budget112", ok([WIRE]), 'Limit("meshopt decoded bytes")', [WIRE])),
            literal(row("budget165", ok([WIRE]), 'Limit("meshopt decoded bytes")', [WIRE])),
            literal(row("budget166", ok([WIRE]), "Ok", [WIRE])),
            triangle("exact-budget"),
        ]
    if name == "r60_desired_reject_malformed_descriptors_before_resolver":
        return [invalid_probe(tag) for tag in (
            "parent-stride", "parent-span", "source-span", "output-count",
            "index-filter", "tagged-source", "wrong-flavor-tag", "plain-tagged-parent")]
    if name == "r60_desired_malformed_wire_fails_after_exact_dependency":
        return [literal(row("bad-wire", ok([WIRE]), 'Decode("invalid meshopt vertex header")', [WIRE]))]
    compressed_names = [SOURCE, *IMAGES]
    if name == "r60_official_prior_optional_and_core_fallback":
        return [literal(x) for x in [
            CORE, shape("core"), row("official-optional", ok(compressed_names), "Ok", compressed_names),
            shape("optional"), "R60 official optional comparison: attributes/tracks; ignored=false"]]
    if name == "r60_official_desired_required_compressed_equivalent":
        return [literal(x) for x in [
            CORE, shape("core"), row("official-required", ok(compressed_names), "Ok", compressed_names),
            shape("required"), "R60 official required comparison: attributes/tracks; no fallback fetch"]]
    raise ValueError(f"missing green oracle: {name}")

def classify(log, rc, expectations):
    names = re.findall(r"(?m)^test (r60_[a-z0-9_]+) \.\.\. ", log)
    headers = list(re.finditer(r"(?m)^test (r60_[a-z0-9_]+) \.\.\. ", log))
    problems = []
    if collections.Counter(names) != collections.Counter(expectations.keys()):
        problems.append("exact test-name inventory mismatch")
    parsed = {}
    for i, header in enumerate(headers):
        stop = headers[i + 1].start() if i + 1 < len(headers) else len(log)
        block = log[header.end():stop]
        end_of_tests = re.search(r"(?m)^failures:\s*$|^test result:", block)
        if end_of_tests:
            block = block[:end_of_tests.start()]
        status = re.findall(r"(?m)^(ok|FAILED)\s*$", block)
        if len(status) != 1:
            problems.append(f"missing/duplicate terminal row {header.group(1)}")
        parsed[header.group(1)] = (status, block, marker_lines(block))
    positives = sum(1 for positive, _, _ in expectations.values() if positive)
    negatives = len(expectations) - positives
    summary_pattern = (
        rf"test result: FAILED\. {positives} passed; {negatives} failed; "
        r"0 ignored; 0 measured; \d+ filtered out"
    )
    old_problems = list(problems)
    for name, (positive, markers, panic_needles) in expectations.items():
        statuses, block, actual = parsed.get(name, ([], "", []))
        if statuses != ["ok" if positive else "FAILED"]:
            old_problems.append(f"old result mismatch {name}")
        if actual != markers:
            old_problems.append(f"old marker mismatch {name}")
        panic_count = len(re.findall(r"(?m)^thread '.+' .+panicked at ", block))
        if panic_count != (0 if positive else 1):
            old_problems.append(f"old panic-count mismatch {name}")
        if not all(needle in block for needle in panic_needles):
            old_problems.append(f"old panic-cause mismatch {name}")
    if rc != 101 or len(re.findall(summary_pattern, log)) != 1:
        old_problems.append("old exit/summary mismatch")
    if not old_problems:
        return dict(classification="confirmed_guarded_red", passed=positives, failed=negatives,
                    test_count=len(expectations), markers=sum(len(v[1]) for v in expectations.values()),
                    problems=[], raw_sha256=hashlib.sha256(log.encode()).hexdigest())

    # Future no-gap is a separate classification. All exact test bodies must
    # run successfully, and every expected probe case must still be present.
    # Do not invent corrected Invalid diagnostics before the source exists.
    no_gap_problems = list(problems)
    for name, (_, prior_markers, _) in expectations.items():
        statuses, block, actual = parsed.get(name, ([], "", []))
        if statuses != ["ok"] or "panicked at " in block:
            no_gap_problems.append(f"corrected row mismatch {name}")
        patterns = green_markers(name, prior_markers)
        if len(actual) != len(patterns) or any(re.fullmatch(p, value) is None for p, value in zip(patterns, actual)):
            no_gap_problems.append(f"corrected exact marker mismatch {name}")
    green_pattern = rf"test result: ok\. {len(expectations)} passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out"
    if rc != 0 or len(re.findall(green_pattern, log)) != 1:
        no_gap_problems.append("corrected exit/summary mismatch")
    if not no_gap_problems:
        return dict(classification="confirmed_no_gap", passed=len(expectations), failed=0,
                    test_count=len(expectations), markers=sum(len(x[2]) for x in parsed.values()),
                    problems=[], raw_sha256=hashlib.sha256(log.encode()).hexdigest())
    return dict(classification="inconclusive", prior_problems=old_problems,
                corrected_problems=no_gap_problems,
                raw_sha256=hashlib.sha256(log.encode()).hexdigest())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("lane", choices=("tiny", "official"))
    p.add_argument("log", type=Path)
    p.add_argument("rc", type=int)
    p.add_argument("--receipt", type=Path)
    args = p.parse_args()
    raw = args.log.read_bytes()
    report = classify(raw.decode("utf-8"), args.rc, TINY if args.lane == "tiny" else OFFICIAL)
    report["raw_sha256"] = hashlib.sha256(raw).hexdigest()
    report["raw_bytes"] = len(raw)
    report["lane"] = args.lane
    report["exit"] = args.rc
    receipt = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.receipt:
        args.receipt.write_text(receipt)
    print(receipt, end="")
    return 0 if report["classification"] != "inconclusive" else 1


if __name__ == "__main__":
    raise SystemExit(main())
