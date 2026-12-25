#!/usr/bin/env python3
"""R40 test-first diagnostic for canonical generated nested-crate member bytes.

Input is only the exact accepted R39 inner ZIP. The original stays untouched.
Four separate same-size, nonfunctional changes are applied to disposable crate
copies: two license headings, the generated README, and the staged original
manifest description. Exactly the nested artifact and its two report output
hashes change per case. The retained R39 independent ordinary/shared oracle
must remain exact. No compiler, network, publish, or authenticity claim.
"""
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tarfile
import tempfile
import tomllib
import traceback
import zipfile

FINAL = "1f5a977e8ba2483683a30eb0477fcaf36140da16"
TREE = "66008101d278b87d60c81bd4cd431864d75f2cb4"
INNER_BYTES = 25611546
INNER_SHA = "4859a90cc1665e4d290f3cce4252e6fede515ec547e51b8b81730ab78ae6da0b"
MANIFEST_SHA = "96ae56404d45adac5f01356b69446915c461f7671b5a46cca04eafe681241b95"
SOURCE_COUNT = 3190
SOURCE_SHA = "800969d5282edcec296aa0b8e2cb40f7544f32c6a5ab453ac085d5c0e77e27c0"
NESTED_BYTES = 181910
NESTED_SHA = "be4762e515e660fab67e0b930f4a426994561442bcbdd9a8bf8a0e52e224ca7d"
REPORT_BYTES = 58601
REPORT_SHA = "171f4fdba68ac8737628f42698021aa0ef50afac7743c9a894b6e2d2d2e4b61a"
REPORT = "dist/crate-check.json"
CRATE = "tria-physics"
ARCHIVE = "dist/crates/tria-physics-1.0.0.crate"
STEM = "tria-physics-1.0.0"
OLD_ROW_SHA = "f6e55dc9159b3665c895881bce00fadeeb7c9fe21b30e304912cd4021fd22fee"
STAGED_ROWS_SHA = "659650a395dca54a5d2a16bdf247c3fd9d89c6ab1ab31b541fd4cfd06c880bb7"
OLD_COUNTS = {"canonical": 13, "canonical-license": 38, "generated-readme": 18,
              "ordinary": 367, "rewritten": 14}
COUNTS = {**OLD_COUNTS, "staged-original-manifest": 19}
PINS = {
    "scripts/package.py": "af6fbb0f429c124f058f911cd13c702b88e524935ab7f2bdf369368b84ba5870",
    "scripts/crate_bundle.py": "6643c6f130aa7c3ca89f3a5e2bb4a24b8ca9d10cf57b2c8fe63ad8406b2a01bc",
    "scripts/verify_bundle.py": "6a86f13572650d21f41ee4371977f5dc269f427aa029f9469a51f7962792fd13",
    "scripts/artifact_inputs.py": "7433ee28888450c97a0ba28b0e4072f4746fe4fc924e12fc17bb428f99a5775a",
    "scripts/verify-r39-crate-source-content.py": "431a6f3d9a969f576d89023a0f91b73a4eaef4d5afec42b21c90472a5f5a6494",
    "scripts/verify-r38-shared-relocation-receipt.py": "52c6884120305140086f84991dc09ca00f8faf69e989ea11c25da0a948a98402",
    "LICENSE-MIT": "ce0b3dcc5df905217e8b20e903ee0f817e824da5b3d532b145a68571ef4f9227",
    "LICENSE-APACHE": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    "crates/tria-physics/Cargo.toml": "7ec174448105f031eda9b9ab08c679e19cefef7e3aa0fd3004636c9ed7b0af04",
}
TARGETS = [
    ("LICENSE-MIT", "canonical-license", "LICENSE-MIT", 1077,
     "ce0b3dcc5df905217e8b20e903ee0f817e824da5b3d532b145a68571ef4f9227",
     b"MIT License\n", b"MIT license\n"),
    ("LICENSE-APACHE", "canonical-license", "LICENSE-APACHE", 11358,
     "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
     b"                                 Apache License\n", b"                                 Apache license\n"),
    ("README.md", "generated-readme", "crates/tria-physics/Cargo.toml", 201,
     "f378a305d0a3415bafc63d5974c3f18761ab3ffdb174e53c36cd6c91e01dda38",
     b"See the distribution for the API guide", b"See the distribution for the API Guide"),
    ("Cargo.toml.orig", "staged-original-manifest", "crates/tria-physics/Cargo.toml", 466,
     "7161d2244abc2fbdc625f718198cd9ecd014f086457ab51d29480ac04e4641c5",
     b"3D rigid-body physics and collision", b"3D rigid-body Physics and collision"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest_rows(rows):
    return sha(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())


def safe(name):
    path = PurePosixPath(name)
    return (bool(path.parts) and path.as_posix() == name and not path.is_absolute()
            and ".." not in path.parts and "\\" not in name)


def inventory(root):
    found = {}
    for p in sorted(root.rglob("*")):
        assert not p.is_symlink()
        if p.is_file():
            data = p.read_bytes()
            found[p.relative_to(root).as_posix()] = [len(data), sha(data)]
        else:
            assert p.is_dir()
    return found


def unpack_original(archive, folder):
    assert archive.stat().st_size == INNER_BYTES
    raw = archive.read_bytes()
    assert sha(raw) == INNER_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == len({n.casefold() for n in names}) == 3214
        assert z.testzip() is None
        assert all(safe(n) and n.startswith("tria-rs/") and not z.getinfo(n).is_dir()
                   and stat.S_IFMT(z.getinfo(n).external_attr >> 16) in (0, stat.S_IFREG)
                   for n in names)
        manifest = z.read("tria-rs/SHA256SUMS")
        assert sha(manifest) == MANIFEST_SHA
        rows = [(n, h) for h, n in (line.split("  ", 1) for line in manifest.decode().splitlines())]
        listed = dict(rows)
        assert len(rows) == len(listed) == 3213
        assert set(listed) == {n.removeprefix("tria-rs/") for n in names} - {"SHA256SUMS"}
        assert all(safe(n) and re.fullmatch(r"[0-9a-f]{64}", h)
                   and sha(z.read("tria-rs/" + n)) == h for n, h in rows)
        source = {n: h for n, h in rows if n != "BUNDLE.json" and not n.startswith("dist/")}
        assert len(source) == SOURCE_COUNT
        assert sha("".join(f"{h}  {n}\n" for n, h in sorted(source.items())).encode()) == SOURCE_SHA
        generated = set(listed) - set(source) - {"BUNDLE.json"}
        assert len(generated) == 22 and {REPORT, ARCHIVE, "dist/Tria-Studio.html",
                                        "dist/Tria-Studio.html.build.json"} <= generated
        assert all(source[n] == h and sha(z.read("tria-rs/" + n)) == h for n, h in PINS.items())
        z.extractall(folder)
    root = folder / "tria-rs"
    saved = inventory(root)
    assert set(saved) == set(listed) | {"SHA256SUMS"}
    assert all(saved[n][1] == h for n, h in listed.items())
    return root, set(source), generated, saved


def stage_original_manifest(raw, version):
    """Independent line-based, exact sanctioned local dependency pin insertion.

    Only the beginning of a literal Tria dependency assignment can change.
    Preserve every other character, including whitespace, comments and current
    dependency path. Fail closed if the actual source does not match this shape.
    """
    text = raw.decode("utf8")
    assert raw == text.encode("utf8") and "\r" not in text and version == "1.0.0"
    lines = text.splitlines(keepends=True)
    inserted = []
    for i, line in enumerate(lines):
        key, sep, tail = line.partition("=")
        if not sep or not re.fullmatch(r"tria(?:-[a-z]+)?[ \t]*", key):
            continue
        if not tail.lstrip(" \t").startswith("{"):
            continue
        offset = len(key) + len(sep)
        offset += len(tail) - len(tail.lstrip(" \t")) + 1
        rest = line[offset:]
        offset += len(rest) - len(rest.lstrip(" \t"))
        # This is the sole actual builder exception for source-local Tria
        # dependencies. Other declarations (including package identity) stay.
        if not re.match(r"path[ \t]*=", line[offset:]):
            continue
        assert '"' + "=" + version + '"' not in line
        replacement = 'version = "=' + version + '", '
        lines[i] = line[:offset] + replacement + line[offset:]
        inserted.append((i + 1, offset, replacement))
    staged = "".join(lines).encode("utf8")
    reverse = lines.copy()
    for ln, off, extra in inserted:
        s = reverse[ln - 1]
        assert s[off:off + len(extra)] == extra
        reverse[ln - 1] = s[:off] + s[off + len(extra):]
    assert "".join(reverse).encode("utf8") == raw
    before = tomllib.loads(text)
    actual = tomllib.loads(staged.decode())
    safe_changes = copy.deepcopy(before)
    def pin_local_tables(table):
        count = 0
        for key, val in table.items():
            if not isinstance(val, dict):
                continue
            if (re.fullmatch(r"tria(?:-[a-z]+)?", key)
                    and "path" in val and "version" not in val):
                val["version"] = "=" + version
                count += 1
            else:
                count += pin_local_tables(val)
        return count
    # All package metadata and non-Tria dependencies are unchanged. The
    # recursive pass includes the one target-specific dependency table.
    assert pin_local_tables(safe_changes) == len(inserted)
    assert actual == safe_changes
    return staged, len(inserted)


def extend_oracle(root, identities, expected, oracle):
    """Verify actual R39 archive-generated staged originals independently."""
    workspace = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf8"))["workspace"]["package"]
    stage_rows = []
    for archive, stem in sorted(identities.items()):
        crate = stem.removesuffix("-" + workspace["version"])
        assert stem == crate + "-" + workspace["version"]
        source = "crates/" + crate + "/Cargo.toml"
        raw = (root / source).read_bytes()
        staged, changes = stage_original_manifest(raw, workspace["version"])
        members, _ = oracle["tar_members"]((root / archive).read_bytes(), stem)
        assert members["Cargo.toml.orig"] == staged
        stage_rows.append({"crate": crate, "sourceBytes": len(raw),
                           "sourceSha256": sha(raw), "insertions": changes,
                           "stageBytes": len(staged), "stageSha256": sha(staged)})
        assert "Cargo.toml.orig" not in expected[archive]
        expected[archive]["Cargo.toml.orig"] = {
            "data": staged, "category": "staged-original-manifest", "source": source}
    assert len(stage_rows) == 19 and sum(r["insertions"] for r in stage_rows) == 66
    assert digest_rows(stage_rows) == STAGED_ROWS_SHA
    return stage_rows


def mutate_nested(oracle, data, local, old, new):
    assert len(old) == len(new) and old != new
    previous, metadata = oracle["tar_members"](data, STEM)
    assert len(previous) == len(metadata) == 53 and previous[local] == old
    out = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as dst:
                for m in t.getmembers():
                    b = new if m.name == STEM + "/" + local else t.extractfile(m).read()
                    dst.addfile(copy.copy(m), io.BytesIO(b))
    result = out.getvalue()
    after, meta_after = oracle["tar_members"](result, STEM)
    assert metadata == meta_after and set(after) == set(previous)
    assert [member for member in previous if previous[member] != after[member]] == [local]
    assert after[local] == new and after["Cargo.toml"] == previous["Cargo.toml"]
    return result, metadata


def exact_denial(local):
    return "Generated crate member bytes differ in tria-physics-1.0.0.crate: " + local


def classify_receipts(cases, original):
    assert [r["member"] for r in cases] == [row[0] for row in TARGETS]
    assert original["accepted"] and original["count"] == 22
    accepted = [r["mutantGate"] == original for r in cases]
    denials = [r["mutantGate"] == {"accepted": False, "type": "ValueError",
                                  "message": exact_denial(r["member"])} for r in cases]
    if all(accepted):
        return "confirmed_guarded_red", False, 1
    if all(denials):
        return "no_gap_observed", True, 0
    raise ValueError("Mixed, unrelated, partial or unexpected product gate outcomes")


def self_test():
    original = {"accepted": True, "count": 22, "members": ["synthetic-only"]}
    cases = [{"member": row[0], "mutantGate": original.copy()} for row in TARGETS]
    assert classify_receipts(cases, original) == ("confirmed_guarded_red", False, 1)
    green = [{"member": row[0], "mutantGate": {"accepted": False, "type": "ValueError",
                                              "message": exact_denial(row[0])}} for row in TARGETS]
    assert classify_receipts(green, original) == ("no_gap_observed", True, 0)
    negatives = 0
    for changed in (cases[:-1], list(reversed(cases)), green[:-1] + cases[-1:],
                    green[:-1] + [{"member": TARGETS[-1][0], "mutantGate": {
                        "accepted": False, "type": "ValueError", "message": "stale binding"}}],
                    cases[:-1] + [{"member": TARGETS[-1][0], "mutantGate": {
                        "accepted": True, "count": 21, "members": ["partial"]}}]):
        try:
            classify_receipts(changed, original)
        except (ValueError, AssertionError):
            negatives += 1
        else:
            raise AssertionError("synthetic incorrect guard pass")
    raw = b'[dependencies]\ntria-math = { path = "../tria-math" }\nother = { path = "../other" }\n'
    staged, changes = stage_original_manifest(raw, "1.0.0")
    assert changes == 1 and staged == raw.replace(b'{ path = "../tria-math"', b'{ version = "=1.0.0", path = "../tria-math"')
    assert b'other = { path = "../other" }' in staged
    print(json.dumps({"scope": "pure synthetic classifier and staged manifest parser only",
                      "acceptedBranches": 2, "rejectedControls": negatives,
                      "stagedManifestControl": True}, indent=2))


def run(archive, evidence):
    assert not evidence.exists() and evidence.parent.is_dir()
    evidence.mkdir()
    receipt = {"classification": "inconclusive", "classificationVerified": False,
               "targetPass": False, "final": FINAL, "tree": TREE,
               "innerBytes": INNER_BYTES, "innerSha256": INNER_SHA,
               "scope": "disposable local canonical generated member/source consistency; no authenticity claim"}
    returned = 2
    try:
        with tempfile.TemporaryDirectory(prefix="tria-r40-generated-members-") as tmp:
            root, names, generated, saved = unpack_original(archive, Path(tmp))
            sys.dont_write_bytecode = True
            sys.path.insert(0, str(root / "scripts"))
            import package
            import verify_bundle
            assert verify_bundle.verify_archive(archive) == 3213
            assert {n for n, path in package.project(root)} == names
            r38 = {"__name__": "independent_r38_occurrence_oracle"}
            r39 = {"__name__": "independent_r39_content_oracle"}
            for env, filename in ((r38, "verify-r38-shared-relocation-receipt.py"),
                                  (r39, "verify-r39-crate-source-content.py")):
                code = (root / "scripts" / filename).read_bytes()
                assert sha(code) == PINS["scripts/" + filename]
                exec(compile(code, filename, "exec"), env)
            ids, want, occurrences, rewrites = r39["derive_independent_inventory"](root, names, generated, r38)
            previous, bad, counts = r39["compare_exact"](root, ids, want)
            assert bad == [] and len(previous) == 450 and counts == OLD_COUNTS
            assert digest_rows(previous) == OLD_ROW_SHA
            stage_rows = extend_oracle(root, ids, want, r39)
            original_rows, bad, counts = r39["compare_exact"](root, ids, want)
            assert bad == [] and len(original_rows) == 469 and counts == COUNTS
            assert [r for r in original_rows if r["category"] != "staged-original-manifest"] == previous
            original_gate = r39["gate"](package, root, names)
            assert original_gate["accepted"] and set(original_gate["members"]) == generated
            original_report = (root / REPORT).read_bytes()
            original_nested = (root / ARCHIVE).read_bytes()
            assert len(original_report) == REPORT_BYTES and sha(original_report) == REPORT_SHA
            assert len(original_nested) == NESTED_BYTES and sha(original_nested) == NESTED_SHA
            old_report = json.loads(original_report)
            assert (json.dumps(old_report, indent=2) + "\n").encode() == original_report
            assert original_report.count(NESTED_SHA.encode()) == 2
            members, original_metadata = r39["tar_members"](original_nested, STEM)
            assert len(members) == len(original_metadata) == 53
            assert sha(members["Cargo.toml"]) == "09ff2b9db040d7fbf869e462fa5dc85a5874c74c9b669fb9e11d24fcf4ccb1ca"
            (evidence / "original-crate-check.json").write_bytes(original_report)
            cases = []
            for local, category, source, size, digest, old_anchor, new_anchor in TARGETS:
                assert len(old_anchor) == len(new_anchor)
                target = members[local]
                assert len(target) == size and sha(target) == digest
                assert want[ARCHIVE][local] == {"data": target, "category": category, "source": source}
                assert target.count(old_anchor) == 1 and target.count(new_anchor) == 0
                changed = target.replace(old_anchor, new_anchor)
                assert len(changed) == size and changed.replace(new_anchor, old_anchor) == target
                mutant, metadata = mutate_nested(r39, original_nested, local, target, changed)
                assert metadata == original_metadata and sha(mutant) != NESTED_SHA
                new_report = copy.deepcopy(old_report)
                new_report["sha256"][CRATE] = sha(mutant)
                new_report["binding"]["outputs"][ARCHIVE] = sha(mutant)
                r39["compare_report_delta"](old_report, new_report, NESTED_SHA, sha(mutant))
                mutant_report = (json.dumps(new_report, indent=2) + "\n").encode()
                assert len(mutant_report) == REPORT_BYTES
                assert mutant_report == original_report.replace(NESTED_SHA.encode(), sha(mutant).encode())
                (evidence / (local + "-mutant-crate-check.json")).write_bytes(mutant_report)
                try:
                    (root / ARCHIVE).write_bytes(mutant)
                    (root / REPORT).write_bytes(mutant_report)
                    current = inventory(root)
                    assert set(current) == set(saved)
                    assert {n for n in current if current[n] != saved[n]} == {ARCHIVE, REPORT}
                    assert {n for n, path in package.project(root)} == names
                    after, mismatch, tally = r39["compare_exact"](root, ids, want)
                    only = {"archive": ARCHIVE, "member": local, "source": source,
                            "category": category, "expectedBytes": size, "expectedSha256": digest,
                            "actualBytes": size, "actualSha256": sha(changed)}
                    assert mismatch == [only] and tally == COUNTS and len(after) == 469
                    assert [r for r in after if r not in original_rows] == [only]
                    mutant_gate = r39["gate"](package, root, names)
                finally:
                    (root / ARCHIVE).write_bytes(original_nested)
                    (root / REPORT).write_bytes(original_report)
                assert inventory(root) == saved
                restored, restored_bad, tally = r39["compare_exact"](root, ids, want)
                assert restored == original_rows and restored_bad == [] and tally == COUNTS
                restored_gate = r39["gate"](package, root, names)
                assert restored_gate == original_gate
                assert archive.stat().st_size == INNER_BYTES and sha(archive.read_bytes()) == INNER_SHA
                cases.append({
                    "member": local, "category": category, "originalAnchor": old_anchor.decode(),
                    "mutantAnchor": new_anchor.decode(), "mutantGate": mutant_gate,
                    "restoredGate": restored_gate, "mismatch": mismatch,
                    "onlyChangedExtractedFiles": [ARCHIVE, REPORT],
                    "onlyReportSemanticChanges": ["sha256." + CRATE, "binding.outputs." + ARCHIVE],
                    "mutantNested": {"bytes": len(mutant), "sha256": sha(mutant)},
                    "mutantReport": {"bytes": len(mutant_report), "sha256": sha(mutant_report)},
                    "mutantByteRowsSha256": digest_rows(after),
                    "expectedDenial": exact_denial(local), "originalInventoryRestored": True,
                    "originalArchiveUnchanged": True,
                })
            receipt.update(originalGate=original_gate, cases=cases,
                           completeOriginalByteRowsSha256=digest_rows(original_rows),
                           originalR39ByteRowsSha256=digest_rows(previous),
                           exactSourceMemberCount=len(original_rows), categoryCounts=counts,
                           stageManifestRowsSha256=digest_rows(stage_rows), stageManifestCount=19,
                           stageVersionInsertions=66, exactSourceCount=SOURCE_COUNT,
                           sourceDigest=SOURCE_SHA, expectedCrateInventories=len(ids),
                           sharedOccurrences=sum(occurrences.values()), rewrittenConsumers=len(rewrites),
                           nestedMemberCount=len(members), nestedMetadataSha256=digest_rows(original_metadata),
                           originalNested={"bytes": NESTED_BYTES, "sha256": NESTED_SHA},
                           originalReport={"bytes": REPORT_BYTES, "sha256": REPORT_SHA},
                           originalInnerUnchanged=True, allRestoredOriginalInventory=True)
            (evidence / "exact-source-member-rows.json").write_text(
                json.dumps(original_rows, indent=2) + "\n", encoding="utf8")
            (evidence / "staged-original-manifest-rows.json").write_text(
                json.dumps(stage_rows, indent=2) + "\n", encoding="utf8")
            classification, target_pass, returned = classify_receipts(cases, original_gate)
            receipt.update(classification=classification, classificationVerified=True, targetPass=target_pass)
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        traceback.print_exc()
    finally:
        (evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")
        print(json.dumps(receipt, indent=2))
    return returned


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        assert len(sys.argv) == 3, "usage: verify-r40-generated-crate-member-content.py ACCEPTED_R39_INNER.zip NEW_EVIDENCE_DIR"
        sys.exit(run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()))
