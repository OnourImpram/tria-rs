#!/usr/bin/env python3
"""Read one original old ZIP, and enforce new captures without rerunning it."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import zipfile

P = Path(__file__).resolve().parent
H = lambda b: hashlib.sha256(b).hexdigest()
pin = lambda b: {"bytes": len(b), "sha256": H(b)}
def need(value, context):
    if not value:
        raise AssertionError(context)
def canonical(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode()

class Memory:
    def __init__(self, files, name=""):
        self.files, self.name = files, name
    def __truediv__(self, name):
        return Memory(self.files, name)
    def read_bytes(self):
        return self.files[self.name]
    def is_file(self):
        return self.name in self.files
    def iterdir(self):
        return (Memory(self.files, name) for name in self.files)

def frozen_parser(source_pins):
    # Original verifier bytes are pinned separately and remain literal.
    # Supply only its original file interface in memory, never compiler
    # or native runtime execution. The current invocation uses the same
    # mathematical/raw guard against newly captured native outputs.
    source = (P / "verify.py").read_bytes()
    need(pin(source) == {"bytes": 12252, "sha256": "92636b65aedb3cc1193d82975e241b9784cd7772231051e1f6eed48ba235600d"}, "exact frozen original verifier")
    files = {
        "expected.json": (P / "expected.json").read_bytes(),
        "retained.json": (P / "retained.json").read_bytes(),
        "source-pins.json": source_pins,
    }
    need(pin(files["expected.json"]) == {"bytes": 12407, "sha256": "51e61cc88e036af4f9e3ca31e466ddd50e0f91d408c91a507f75fa240b1a7917"}, "exact frozen numerical oracle")
    need(pin(files["retained.json"]) == {"bytes": 12526, "sha256": "1dab4d7c868477e2463e4181841fb7cc14607d3564f37bc9d8e1640815c6fc8a"}, "exact frozen adjacent rows")
    anchor = b"P=pathlib.Path(__file__).resolve().parent"
    need(source.count(anchor) == 1, "exact memory interface anchor")
    adapted = source.replace(anchor, b"P=_memory_helper_path")
    namespace = {"__name__": "r98_frozen_archive_guard", "__file__": "verify.py", "_memory_helper_path": Memory(files)}
    exec(compile(adapted, "<literal frozen parser, in-memory archive interface>", "exec"), namespace)
    return namespace

def check_prior(path):
    origin_raw = (P / "prior-origin.json").read_bytes()
    need(pin(origin_raw) == {"bytes": 10689, "sha256": "8139b486957fb1d99ed087c1e860b0ddf85ef5540abd2bfb7d945c3009bcf257"}, "exact independent old actual origin")
    origin = json.loads(origin_raw)
    need(origin["status"] == "SUCCESS" and origin["run"] == 52680421024 and origin["job"] == 163032897483 and origin["artifact"] == 18211229369 and origin["archive"] == {"bytes": 30947, "sha256": "74334cfd6bf7850c03560fd6dd0b191e1ded8c54f68dc93f55d1b69c6d81ccd4"}, "exact old hosted artifact identity")
    raw = path.read_bytes()
    need(pin(raw) == origin["archive"], "original ZIP bytes, not locally reassembled directory")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == origin["memberCount"] == 54 and archive.testzip() is None, "all original CRC")
        names = [i.filename for i in entries]
        need(len(set(names)) == 54 and set(names) == set(origin["allMembers"]), "all original entries")
        need(all(not i.is_dir() and not stat.S_ISLNK(i.external_attr >> 16) and Path(i.filename).name == i.filename and i.filename not in (".", "..") for i in entries), "original flat regular files")
        files = {n: archive.read(n) for n in names}
    need({n: pin(b) for n, b in files.items()} == origin["allMembers"], "every original byte digest")
    previous_source = (P / "prior-source-pins.json").read_bytes()
    need(pin(previous_source) == {"bytes": 67393, "sha256": "ed3238321bce549083a2cd7e938c5628c4d23079d46d1d7e6324716058e903a4"}, "literal old source pins")
    need(json.loads(files["source.actual.json"]) == origin["source"] and pin(files["source.actual.json"]) == origin["sourceActual"], "literal old actual source receipt")
    need(origin["source"]["helper"] == origin["helper"]["commit"] == "b1ad7322931e9406515616c0775e513cdc41e2f2" and origin["source"]["canonical"] == origin["canonical"], "original direct source identity")
    guard = frozen_parser(previous_source)
    old = guard["verify"](Memory(files), "old")
    need(canonical(old) == files["verify.actual.json"] and pin(files["verify.actual.json"]) == origin["proof"], "literal old hosted receipt replay")
    need(guard["manifest"](Memory(files)) == files["manifest.sha256"] and pin(files["manifest.sha256"]) == origin["manifest"] and len(files["manifest.sha256"].splitlines()) == 53, "literal complete old original manifest")
    result = {
        "origin": pin(origin_raw), "run": origin["run"], "job": origin["job"], "artifact": origin["artifact"],
        "originalArchive": pin(raw), "allCRC": 54, "manifestRows": 53,
        "originalSource": origin["source"], "originalProof": origin["proof"],
        "originalManifest": origin["manifest"], "literalOldProofReplay": True,
        "originalNativeRuntimeRerun": False,
        "oldProfiles": {p: {"targetNames": len(v["target"]["names"]), "oldNamedRed": len(v["target"]["panics"]), "raw": len(v["target"]["raw"]), "retainedNames": sum(len(r["names"]) for r in v["retained"]), "retainedRaw": sum(len(r["raw"]) for r in v["retained"])} for p, v in old["profiles"].items()},
    }
    return old, result

def current_files(path):
    need(path.is_dir() and not path.is_symlink(), "safe current directory")
    files = {}
    for item in path.iterdir():
        need(item.is_file() and not item.is_symlink(), "current flat regular files")
        files[item.name] = item.read_bytes()
    return files

def verify_current(out, archive_path, hard):
    old, prior = check_prior(archive_path)
    source_pins = (P / "source-pins.json").read_bytes()
    source_info = json.loads(source_pins)
    need(source_info["status"] == "BOUND", "current source binding must be final")
    guard = frozen_parser(source_pins)
    files = current_files(out)
    captures = guard["files_expected"]()
    initial = captures | {"prior.actual.json"}
    final = initial | {"verify.actual.json", "manifest.sha256"}
    need(set(files) == (final if hard else initial), "complete current capture inventory, including archived original proof pin")
    need(files["prior.actual.json"] == canonical(prior), "literal old archive-only prior revalidation")
    actual = guard["verify"](Memory({n: files[n] for n in captures}), "corrected", old)
    need(all(v["target"]["exit"] == 0 and len(v["target"]["names"]) == 14 and not v["target"]["panics"] and len(v["target"]["raw"]) == 24 and len(v["oldCurrentJoin"]["changed"]) == 9 and v["oldCurrentJoin"]["retainedCount"] == 15 for v in actual["profiles"].values()), "exact current corrected joins")
    actual["priorActual"] = prior
    actual["scope"] = "Same selected debug/release groups on current hosted job, exact prior archived raw comparison across hosted jobs; no old runtime rerun or same-physical-host claim."
    proof = canonical(actual)
    files["verify.actual.json"] = proof
    manifest = "".join(H(files[n]) + "  " + n + "\n" for n in sorted(final - {"manifest.sha256"})).encode()
    need(len(final) == 55 and len(manifest.splitlines()) == 54, "complete current archive counts")
    if hard:
        source = subprocess.check_output([sys.executable, "-B", str(P / "verify-source.py")])
        need(source == files["source.actual.json"], "literal current direct source hard replay")
        need(proof == (out / "verify.actual.json").read_bytes(), "literal corrected actual proof replay")
        need(manifest == (out / "manifest.sha256").read_bytes(), "literal complete current manifest")
    else:
        (out / "verify.actual.json").write_bytes(proof)
        (out / "manifest.sha256").write_bytes(manifest)
    print("R98_FACE_CORRECTED_PROOF_PASS", 2, 14, 9, 15, 24, 10, 63, 55)

def main():
    a = argparse.ArgumentParser()
    a.add_argument("archive", type=Path)
    a.add_argument("out", type=Path)
    m = a.add_mutually_exclusive_group()
    m.add_argument("--prior-only", action="store_true")
    m.add_argument("--hard", action="store_true")
    ns = a.parse_args()
    if ns.prior_only:
        need(json.loads((P / "source-pins.json").read_bytes())["status"] == "BOUND", "current source binding must be final")
        _, prior = check_prior(ns.archive)
        (ns.out / "prior.actual.json").write_bytes(canonical(prior))
        print("R98_FACE_PRIOR_ACTUAL_EXACT", 54, 53, 2, 9, 5, 24, 10, 63)
    else:
        verify_current(ns.out, ns.archive, ns.hard)
if __name__ == "__main__":
    main()
