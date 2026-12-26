"""Independent permanent Pages gate for the actual R64 CPU hierarchy oracle.

The original old/desired classifier is unmodified. Only its desired branch may
pass here. Bind the raw evidence to the same current fresh built Studio and
direct Git inputs, then join every desktop/mobile observation to the standard
Pages report. No runtime mock, hardware or screen-reader certification.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from importlib.util import module_from_spec, spec_from_file_location

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from artifact_inputs import verify_binding
from package import STUDIO, project, validate_studio

SPEC = spec_from_file_location("hierarchy_guard", HERE / "verify-hierarchy-keyboard.py")
GUARD = module_from_spec(SPEC)
SPEC.loader.exec_module(GUARD)
NAME = "studio-hierarchy-report.json"
SCHEMA = "tria-pages-studio-hierarchy-v1"
# Freeze the exact actual old+corrected oracle bytes. If an intentional change
# to scene structure, navigation semantics or this oracle is reviewed later,
# update these pins together with the independent proof.
FIXTURES = {
    "browser": ("scripts/r64-studio-hierarchy/hierarchy-keyboard-browser.cjs",
                "175d56bf8c47b15d7f0f40c54842a8f8f88732cedfe71c580147da7846fcebc7"),
    "guard": ("scripts/r64-studio-hierarchy/verify-hierarchy-keyboard.py",
              "e06b82226bdff0841808c0774f09e4314804531895d07a86f025d7fa2141069b"),
}
PINNED = {name: digest for name, (_, digest) in FIXTURES.items()}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def regular(path):
    assert path.is_file() and not path.is_symlink() and path.resolve() == path.absolute(), str(path)
    return path.read_bytes()


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def strict_json(data):
    def pairs(items):
        d = {}
        for k, v in items:
            assert k not in d, "Duplicate JSON key: " + k
            d[k] = v
        return d
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def verify_observations(raw, report, studio):
    r = strict_json(raw)
    GUARD.keys(r, ("schema", "scope", "studio", "fixtures", "playwright",
                   "browser", "views", "signals", "targetPassed"))
    assert r["schema"] == SCHEMA and r["scope"] == GUARD.SCOPE
    assert r["studio"] == studio and r["fixtures"] == PINNED
    assert r["playwright"] == "1.62.1"
    assert isinstance(r["browser"], str) and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", r["browser"])
    assert r["browser"] == report["browser"]
    assert r["signals"] == {"errors": [], "external": [], "http": []}
    assert report["status"] == "passed" and report["errors"] == report["externalRequests"] == report["httpFailures"] == []
    assert r["targetPassed"] is True and isinstance(r["views"], list)
    assert len(r["views"]) == len(GUARD.VIEWS) == 2
    views = [GUARD.inspect_view(v, *spec) for v, spec in zip(r["views"], GUARD.VIEWS, strict=True)]
    assert all(v["classification"] == "desired" for v in views), "Old or mixed hierarchy syndrome"
    expected = {
        "name": NAME, "bytes": len(raw), "sha256": sha(raw),
        "studioSha256": studio["sha256"], "views": ["desktop", "mobile"],
        "keyboardDirections": sum(v["keyboardRows"] for v in views),
        "nativeHealthyControls": len(views) * 4, "targetPassed": True,
    }
    assert expected["keyboardDirections"] == 12 and expected["nativeHealthyControls"] == 8
    assert report["hierarchyKeyboard"] == expected, "Standard Pages report/raw hierarchy mismatch"
    return {"scope": GUARD.SCOPE, "classification": "observed_no_gap",
            "raw": expected, "browser": r["browser"], "playwright": r["playwright"],
            "views": views}


def verify_pages(pages, evidence, studio_report):
    studio_path = pages / "studio/index.html"
    studio_bytes = regular(studio_path)
    studio = {"bytes": len(studio_bytes), "sha256": sha(studio_bytes)}
    binding_bytes = regular(studio_report)
    binding = strict_json(binding_bytes)
    names = {name for name, _ in project()}
    verify_binding(ROOT, names, "studio", binding, {STUDIO: studio_path})
    assert binding["embedded_wasm_sha256"] == validate_studio(studio_path)
    for name, digest in binding["inputs"]["files"].items():
        assert sha(git("show", "HEAD:" + name)) == sha(regular(ROOT / name)) == digest, name
    for name, digest in FIXTURES.values():
        assert sha(git("show", "HEAD:" + name)) == sha(regular(ROOT / name)) == digest, name
    # Ordinary Pages source provenance also includes the exact invoking tests.
    for name in ("scripts/test_pages_browser.cjs", "scripts/r64-studio-hierarchy/verify-pages-hierarchy.py"):
        assert git("show", "HEAD:" + name) == regular(ROOT / name), name
    raw = regular(evidence / NAME)
    report_bytes = regular(evidence / "report.json")
    result = verify_observations(raw, strict_json(report_bytes), studio)
    result.update(
        sourceCommit=git("rev-parse", "HEAD").decode().strip(),
        sourceTree=git("rev-parse", "HEAD^{tree}").decode().strip(),
        studio=studio, studioBindingSha256=sha(binding_bytes),
        studioInputCount=len(binding["inputs"]["files"]),
        studioInputSha256=binding["inputs"]["sha256"],
        embeddedWasmSha256=binding["embedded_wasm_sha256"],
        pagesReportSha256=sha(report_bytes), fixtures=PINNED,
    )
    return result


def self_test():
    # Pure parser controls only; these do not assert actual browser execution.
    GUARD.self_test()
    studio = {"bytes": 123, "sha256": "1" * 64}
    source, _ = GUARD.synthetic(True)
    raw = {k: v for k, v in source.items() if k != "source"}
    raw.update(schema=SCHEMA, studio=studio, fixtures=PINNED)

    def encode(value):
        return (json.dumps(value) + "\n").encode()

    def report_for(b):
        return {"browser": raw["browser"], "status": "passed", "errors": [],
                "externalRequests": [], "httpFailures": [],
                "hierarchyKeyboard": {"name": NAME, "bytes": len(b), "sha256": sha(b),
                  "studioSha256": studio["sha256"], "views": ["desktop", "mobile"],
                  "keyboardDirections": 12, "nativeHealthyControls": 8, "targetPassed": True}}

    good = encode(raw)
    report = report_for(good)
    assert verify_observations(good, report, studio)["classification"] == "observed_no_gap"

    def reject(mutate, *, alter_report=None):
        data = deepcopy(raw)
        mutate(data)
        b = encode(data)
        main = report_for(b)
        if alter_report:
            alter_report(main)
        try:
            verify_observations(b, main, studio)
        except (AssertionError, KeyError, TypeError, ValueError):
            return
        raise AssertionError("Permanent hierarchy guard admitted malformed or old observation")

    old, _ = GUARD.synthetic(False)
    reject(lambda r: r.update(views=old["views"]))  # exact old views even with forged true
    reject(lambda r: r["views"].__setitem__(1, old["views"][1]))  # mixed old/new
    reject(lambda r: r["views"].pop())
    reject(lambda r: r["views"].reverse())
    reject(lambda r: r.update(targetPassed=False))
    reject(lambda r: r["signals"]["external"].append("unexpected"))
    reject(lambda r: r["views"][0]["navigation"][0]["event"].update(prevented=False))
    reject(lambda r: r["views"][1]["access"].update(minHeight=43))
    reject(lambda r: r.update(studio={**studio, "sha256": "2" * 64}))
    reject(lambda r: r.update(fixtures={**PINNED, "guard": "3" * 64}))
    reject(lambda r: None, alter_report=lambda r: r["hierarchyKeyboard"].update(sha256="4" * 64))
    reject(lambda r: None, alter_report=lambda r: r.update(browser="not actual browser"))
    reject(lambda r: None, alter_report=lambda r: r["httpFailures"].append("unexpected"))
    reject(lambda r: None, alter_report=lambda r: r.update(status="failed"))
    try:
        verify_observations(b'{"schema":"duplicate",' + good[1:], report, studio)
    except (AssertionError, ValueError):
        pass
    else:
        raise AssertionError("Duplicate hierarchy key admitted")
    print("Permanent hierarchy parser-only: 1 valid desired, 15 malformed/old/mixed rejected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("pages", type=Path, nargs="?")
    parser.add_argument("evidence", type=Path, nargs="?")
    parser.add_argument("studio_report", type=Path, nargs="?")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        assert args.pages and args.evidence and args.studio_report
        print(json.dumps(verify_pages(args.pages.absolute(), args.evidence.absolute(),
                                      args.studio_report.absolute()), indent=2))
