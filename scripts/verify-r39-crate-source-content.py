#!/usr/bin/env python3
"""R39 test-first diagnostic for nested crate/source content consistency.

Only the accepted R38 inner source-distribution ZIP is an input. The original
is never changed. A same-size comment replacement in one self-authored Rust
fixture is made in a disposable nested .crate, then only its two report output
SHA fields are updated. The product gate is package.artifacts(), not a claim
about authenticity or about verifying a stale outer ZIP manifest. No compiler,
network, package-manager call, product code change or archive publication.
"""
from collections import Counter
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

FINAL = "69b8a755554b7fd90c144fede2c0e7d691866d0d"
TREE = "3890c8cd37ad6c0988068bda9f99a21178ca29c3"
INNER_BYTES = 23653780
INNER_SHA = "0ca4794d4a4f1cca1fa145d660b72ce939fcc0556cb6d77803690be6dd19b76e"
ORIGINAL_NESTED_SHA = "dcc0d14ae851744485ca4afc5ddcc3e765b9ab0c1e93b5a6197d41de3527963d"
ORIGINAL_REPORT_SHA = "63ef579a363a48153402a9d9c535f02013ee2d60db64e2de1e21db56252248bc"
MANIFEST_SHA = "4bc8d2b82c6eee60f0f8b3152eba75ec3639f7e7a0b31cafe1e6d97f4b8e1330"
SOURCE_SHA = "54790ca90595b57e85702484eaab495e87515fdc5d145e91eeb9b0733734fdd1"
SOURCE_COUNT = 2839
REPORT = "dist/crate-check.json"
ARCHIVE = "dist/crates/tria-physics-1.0.0.crate"
CRATE = "tria-physics"
LOCAL = "tests/r38_distance_joint_zero_gap.rs"
MEMBER = CRATE + "-1.0.0/" + LOCAL
SOURCE = "crates/" + CRATE + "/" + LOCAL
TARGET_SHA = "d1a4a3ef80e05f2780c2050a61725a954862eac07db04dbfa3a40293fae82723"
TARGET_BLOB = "c5be46c21cabd7de9275e99c79e9ae3a25cbf119"
OLD_LINE = b"//! Distinct finite body centers give an ordinary movable separation\n"
NEW_LINE = b"//! Distinct finite body centers give an explicit movable separation\n"
EXPECTED_DENIAL = (
    "Tracked crate member bytes differ in tria-physics-1.0.0.crate: "
    "tests/r38_distance_joint_zero_gap.rs"
)
PINS = {
    "scripts/package.py": "b8623cca8707e8629b8c79889dec292a967e60feddd5cb1ffab70286cdbd5c29",
    "scripts/crate_bundle.py": "6643c6f130aa7c3ca89f3a5e2bb4a24b8ca9d10cf57b2c8fe63ad8406b2a01bc",
    "scripts/verify_bundle.py": "6a86f13572650d21f41ee4371977f5dc269f427aa029f9469a51f7962792fd13",
    "scripts/artifact_inputs.py": "7433ee28888450c97a0ba28b0e4072f4746fe4fc924e12fc17bb428f99a5775a",
    "scripts/verify-r38-shared-relocation-receipt.py": "52c6884120305140086f84991dc09ca00f8faf69e989ea11c25da0a948a98402",
    SOURCE: TARGET_SHA,
}
MANIFEST_EXCEPTIONS = {"Cargo.toml", "Cargo.toml.orig", "Cargo.lock"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(("blob %d\0" % len(data)).encode() + data).hexdigest()


def safe(name):
    p = PurePosixPath(name)
    return (bool(p.parts) and p.as_posix() == name and not p.is_absolute()
            and ".." not in p.parts and "\\" not in name)


def digest_rows(rows):
    return sha(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())


def inventory(root):
    result = {}
    for p in sorted(root.rglob("*")):
        assert not p.is_symlink()
        if p.is_file():
            data = p.read_bytes()
            result[p.relative_to(root).as_posix()] = [len(data), sha(data)]
        else:
            assert p.is_dir()
    return result


def unpack_original(archive, folder):
    raw = archive.read_bytes()
    assert len(raw) == INNER_BYTES and sha(raw) == INNER_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == 2863
        assert len({n.casefold() for n in names}) == len(names) and z.testzip() is None
        assert all(safe(n) and n.startswith("tria-rs/") and not z.getinfo(n).is_dir()
                   and stat.S_IFMT(z.getinfo(n).external_attr >> 16) in (0, stat.S_IFREG)
                   for n in names)
        manifest = z.read("tria-rs/SHA256SUMS")
        assert sha(manifest) == MANIFEST_SHA
        rows = [(n, h) for h, n in (line.split("  ", 1)
                                   for line in manifest.decode().splitlines())]
        listed = dict(rows)
        assert len(rows) == len(listed) == 2862
        assert all(safe(n) and re.fullmatch(r"[0-9a-f]{64}", h) for n, h in rows)
        assert set(listed) == {n.removeprefix("tria-rs/") for n in names} - {"SHA256SUMS"}
        assert all(sha(z.read("tria-rs/" + n)) == h for n, h in rows)
        source = {n: h for n, h in rows if n != "BUNDLE.json" and not n.startswith("dist/")}
        assert len(source) == SOURCE_COUNT
        assert sha("".join(f"{h}  {n}\n" for n, h in sorted(source.items())).encode()) == SOURCE_SHA
        generated = set(listed) - set(source) - {"BUNDLE.json"}
        assert len(generated) == 22 and {
            "dist/Tria-Studio.html", "dist/Tria-Studio.html.build.json", REPORT
        } <= generated
        assert all(source[n] == h for n, h in PINS.items())
        for n, h in PINS.items():
            assert sha(z.read("tria-rs/" + n)) == h
        z.extractall(folder)
    root = folder / "tria-rs"
    saved = inventory(root)
    assert set(saved) == set(listed) | {"SHA256SUMS"}
    assert all(saved[n][1] == h for n, h in listed.items())
    return root, set(source), generated, saved


def derive_independent_inventory(root, source_names, generated, occurrence_module):
    """Expected exact source bytes apart from explicit Cargo-generated manifests."""
    occurrences, rewrites = occurrence_module["independent_occurrences"](root, source_names)
    assert sum(occurrences.values()) == 26 and len(rewrites) == 14
    report = json.loads((root / REPORT).read_bytes())
    occurrence_module["assert_report_exact"](
        occurrence_module["report_occurrences"](report), occurrences)
    canonical = {(c, local, src) for c, f, src, local in occurrences}
    assert len(canonical) == 13
    workspace = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf8"))["workspace"]["package"]
    identities = {}
    expected = {}
    generated_manifests = set()
    for n in sorted(source_names):
        p = PurePosixPath(n)
        if len(p.parts) != 3 or p.parts[0] != "crates" or p.name != "Cargo.toml":
            continue
        crate = p.parts[1]
        pkg = tomllib.loads((root / n).read_text(encoding="utf8"))["package"]
        assert pkg["name"] == crate
        version = pkg["version"]
        if isinstance(version, dict):
            assert version == {"workspace": True}
            version = workspace["version"]
        stem = crate + "-" + version
        name = "dist/crates/" + stem + ".crate"
        prefix = "crates/" + crate + "/"
        assert name in generated and name not in identities
        identities[name] = stem
        want = {}
        def add(local, data, category, given):
            assert safe(local)
            if local in want:
                assert want[local]["data"] == data
            want[local] = {"data": data, "category": category, "source": given}
        for f in sorted(source_names):
            if not f.startswith(prefix):
                continue
            local = f.removeprefix(prefix)
            if local in MANIFEST_EXCEPTIONS:
                continue
            key = crate, local
            data = rewrites.get(key, (root / f).read_bytes())
            add(local, data, "rewritten" if key in rewrites else "ordinary", f)
        for c, local, src in sorted(canonical):
            if c == crate:
                add(local, (root / src).read_bytes(), "canonical", src)
        for lic in ("LICENSE-MIT", "LICENSE-APACHE"):
            add(lic, (root / lic).read_bytes(), "canonical-license", lic)
        if "README.md" not in want:
            desc = pkg["description"]
            if isinstance(desc, dict):
                assert desc == {"workspace": True}
                desc = workspace["description"]
            data = (f"# {crate}\n\n{desc}.\n\nPart of Tria.rs {version}. "
                    "See the distribution for the API guide, tests and implementation limits.\n").encode()
            add("README.md", data, "generated-readme", n)
        expected[name] = want
        generated_manifests.update((name, local) for local in ("Cargo.toml", "Cargo.toml.orig"))
    assert len(identities) == len(expected) == 19 and len(generated_manifests) == 38
    assert set(identities) == {n for n in generated if n.startswith("dist/crates/")}
    return identities, expected, occurrences, rewrites


def tar_members(data, stem):
    members = {}
    meta = []
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        for m in t.getmembers():
            assert m.isfile() and safe(m.name) and m.name.startswith(stem + "/")
            local = m.name.removeprefix(stem + "/")
            assert local not in members
            b = t.extractfile(m).read()
            assert len(b) == m.size
            members[local] = b
            meta.append([m.name, m.size, m.mode, m.uid, m.gid, m.uname, m.gname,
                         m.mtime, m.type.hex(), m.linkname, m.pax_headers])
    return members, meta


def compare_exact(root, identities, expected):
    rows = []
    mismatch = []
    status = Counter()
    for name, stem in sorted(identities.items()):
        actual, meta = tar_members((root / name).read_bytes(), stem)
        want = expected[name]
        assert set(actual) == set(want) | {"Cargo.toml", "Cargo.toml.orig"}, name
        for local, row in sorted(want.items()):
            b = row["data"]
            g = actual[local]
            pin = {"archive": name, "member": local, "source": row["source"],
                   "category": row["category"], "expectedBytes": len(b),
                   "expectedSha256": sha(b), "actualBytes": len(g), "actualSha256": sha(g)}
            rows.append(pin)
            status[row["category"]] += 1
            if b != g:
                mismatch.append(pin)
    assert status["rewritten"] == 14 and status["canonical"] == 13
    assert status["canonical-license"] == 38 and status["ordinary"] > 300
    return rows, mismatch, dict(sorted(status.items()))


def mutate_nested(data, stem, old, new):
    """Repack exactly one member, retaining actual tar order and semantic metadata."""
    assert len(old) == len(new) and old != new
    previous, meta_before = tar_members(data, stem)
    assert previous[LOCAL] == old
    out = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as dst:
                for m in t.getmembers():
                    b = new if m.name == MEMBER else t.extractfile(m).read()
                    dst.addfile(copy.copy(m), io.BytesIO(b))
    result = out.getvalue()
    actual, meta_after = tar_members(result, stem)
    assert meta_after == meta_before and set(actual) == set(previous)
    assert [local for local in previous if previous[local] != actual[local]] == [LOCAL]
    assert actual[LOCAL] == new and sha(result) != sha(data)
    return result, meta_before, previous


def compare_report_delta(old, new, old_sha, new_sha):
    expected = copy.deepcopy(old)
    assert expected["sha256"][CRATE] == expected["binding"]["outputs"][ARCHIVE] == old_sha
    expected["sha256"][CRATE] = new_sha
    expected["binding"]["outputs"][ARCHIVE] = new_sha
    assert expected == new and old != new


def load_validator(root):
    """Exact original validator import. A later correction needs a separate audited overlay."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root / "scripts"))
    import package
    import verify_bundle
    return package, verify_bundle


def gate(package, root, source_names):
    """Consume all artifacts; an exception after a partial generator is not a pass."""
    try:
        actual = list(package.artifacts(root, source_names))
    except ValueError as error:
        return {"accepted": False, "type": type(error).__name__, "message": str(error)}
    assert len(actual) == len({n for n, p in actual}) == 22
    return {"accepted": True, "count": 22, "members": sorted(n for n, p in actual)}


def run(archive, evidence):
    evidence.mkdir()
    receipt = {"classification": "inconclusive", "classificationVerified": False,
               "targetPass": False, "final": FINAL, "tree": TREE,
               "innerBytes": INNER_BYTES, "innerSha256": INNER_SHA,
               "scope": "disposable local nested crate/source content consistency; no authenticity claim"}
    rc = 2
    try:
        with tempfile.TemporaryDirectory(prefix="tria-r39-crate-source-") as tmp:
            root, source_names, generated, saved = unpack_original(archive, Path(tmp))
            package, verify_bundle = load_validator(root)
            assert verify_bundle.verify_archive(archive) == 2862
            assert {n for n, p in package.project(root)} == source_names
            oracle = {"__name__": "independent_r38_occurrence_oracle"}
            exec(compile((root / "scripts/verify-r38-shared-relocation-receipt.py").read_bytes(),
                         "exact-r38-independent-oracle", "exec"), oracle)
            identities, expected, occurrences, rewrites = derive_independent_inventory(
                root, source_names, generated, oracle)
            rows, mismatch, counts = compare_exact(root, identities, expected)
            assert mismatch == []
            original_gate = gate(package, root, source_names)
            assert original_gate["accepted"] and set(original_gate["members"]) == generated
            original_report = (root / REPORT).read_bytes()
            assert sha(original_report) == ORIGINAL_REPORT_SHA
            old_report = json.loads(original_report)
            original_nested = (root / ARCHIVE).read_bytes()
            assert len(original_nested) == 177585 and sha(original_nested) == ORIGINAL_NESTED_SHA
            target = (root / SOURCE).read_bytes()
            assert len(target) == 16525 and sha(target) == TARGET_SHA and blob(target) == TARGET_BLOB
            assert len(OLD_LINE) == len(NEW_LINE) and target.count(OLD_LINE) == 1
            assert target.count(NEW_LINE) == 0
            assert expected[ARCHIVE][LOCAL]["category"] == "ordinary"
            changed = target.replace(OLD_LINE, NEW_LINE)
            assert len(changed) == len(target) and changed.replace(NEW_LINE, OLD_LINE) == target
            mutant_nested, meta, original_members = mutate_nested(
                original_nested, identities[ARCHIVE], target, changed)
            assert len(original_members) == len(meta) == 52
            new_report = copy.deepcopy(old_report)
            new_report["sha256"][CRATE] = sha(mutant_nested)
            new_report["binding"]["outputs"][ARCHIVE] = sha(mutant_nested)
            compare_report_delta(old_report, new_report, sha(original_nested), sha(mutant_nested))
            mutant_report = (json.dumps(new_report, indent=2) + "\n").encode()
            (evidence / "original-crate-check.json").write_bytes(original_report)
            (evidence / "mutant-crate-check.json").write_bytes(mutant_report)
            try:
                (root / ARCHIVE).write_bytes(mutant_nested)
                (root / REPORT).write_bytes(mutant_report)
                current = inventory(root)
                assert set(current) == set(saved)
                assert {n for n in current if current[n] != saved[n]} == {ARCHIVE, REPORT}
                assert {n for n, p in package.project(root)} == source_names
                after, bad, after_counts = compare_exact(root, identities, expected)
                assert counts == after_counts and len(after) == len(rows)
                assert len(bad) == 1
                only = bad[0]
                assert only == {"archive": ARCHIVE, "member": LOCAL, "source": SOURCE,
                                "category": "ordinary", "expectedBytes": len(target),
                                "expectedSha256": sha(target), "actualBytes": len(changed),
                                "actualSha256": sha(changed)}
                assert [r for r in after if r not in rows] == bad
                mutant_gate = gate(package, root, source_names)
                if mutant_gate["accepted"]:
                    assert mutant_gate == original_gate
                else:
                    assert mutant_gate == {"accepted": False, "type": "ValueError",
                                           "message": EXPECTED_DENIAL}
            finally:
                (root / ARCHIVE).write_bytes(original_nested)
                (root / REPORT).write_bytes(original_report)
            assert inventory(root) == saved
            restored, restored_bad, restored_counts = compare_exact(root, identities, expected)
            assert restored == rows and restored_bad == [] and restored_counts == counts
            restored_gate = gate(package, root, source_names)
            assert restored_gate == original_gate
            assert len(archive.read_bytes()) == INNER_BYTES and sha(archive.read_bytes()) == INNER_SHA
            passed = not mutant_gate["accepted"]
            receipt.update(
                classification="no_gap_observed" if passed else "confirmed_guarded_red",
                classificationVerified=True, targetPass=passed, originalGate=original_gate,
                mutantGate=mutant_gate, restoredGate=restored_gate,
                fullExactSourceCount=SOURCE_COUNT, sourceDigest=SOURCE_SHA,
                expectedCrateInventories=len(identities), exactSourceMemberCount=len(rows),
                categoryCounts=counts, completeOriginalByteRowsSha256=digest_rows(rows),
                completeMutantByteRowsSha256=digest_rows(after),
                sharedOccurrenceCount=sum(occurrences.values()),
                rewrittenConsumerCount=len(rewrites), exactCanonicalCopies=counts["canonical"],
                mismatch=bad, changedExtractedFiles=sorted([ARCHIVE, REPORT]),
                targetBlob=TARGET_BLOB, targetOriginalLine=OLD_LINE.decode().rstrip("\n"),
                targetMutantLine=NEW_LINE.decode().rstrip("\n"),
                originalNested={"bytes": len(original_nested), "sha256": sha(original_nested)},
                mutantNested={"bytes": len(mutant_nested), "sha256": sha(mutant_nested)},
                nestedMembers=len(original_members), nestedMetadataSha256=digest_rows(meta),
                originalReport={"bytes": len(original_report), "sha256": sha(original_report)},
                mutantReport={"bytes": len(mutant_report), "sha256": sha(mutant_report)},
                onlyReportSemanticChanges=["sha256." + CRATE, "binding.outputs." + ARCHIVE],
                restoredOriginalInventory=True, originalInnerUnchanged=True,
                expectedDenial=EXPECTED_DENIAL,
            )
            (evidence / "exact-source-member-rows.json").write_text(
                json.dumps(rows, indent=2) + "\n", encoding="utf8")
            rc = 0 if passed else 1
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        traceback.print_exc()
    finally:
        (evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n",
                                               encoding="utf8")
        print(json.dumps(receipt, indent=2))
    return rc


if __name__ == "__main__":
    assert len(sys.argv) == 3, "usage: verify-r39-crate-source-content.py ACCEPTED_R38_INNER.zip NEW_EVIDENCE_DIR"
    sys.exit(run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()))
