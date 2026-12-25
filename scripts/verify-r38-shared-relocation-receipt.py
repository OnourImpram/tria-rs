#!/usr/bin/env python3
"""R38 test-only shared crate relocation receipt coverage diagnostic.

Use the accepted final source-distribution *inner ZIP*, its independently
verified size and SHA-256, and a new evidence directory. The original is
read-only. An exact report-only mutation happens in a disposable extracted
copy. No compiler, package manager, network, production mutation, or
authenticity assertion. The tested old gate is package.artifacts(), exhausted.
"""
import collections
import copy
import hashlib
import io
import json
import posixpath
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

# Independent canonical allowlist, pinned to the verified final R37 source.
SHARED = {
    "AGENTS.md": "AGENTS.md",
    "docs/scene.schema.json": "fixtures/scene.schema.json",
    "crates/tria-assets/fixtures/ribbon.glb": "fixtures/ribbon.glb",
    "crates/tria-assets/fixtures/gallery.glb": "fixtures/gallery.glb",
    "crates/tria-assets/fixtures/blender_shape_keys.glb": "fixtures/blender_shape_keys.glb",
    "crates/tria-assets/fixtures/draco_mixed_uv_color.glb": "fixtures/draco_mixed_uv_color.glb",
    "crates/tria-assets/fixtures/r13_basis_mixed.glb": "fixtures/r13_basis_mixed.glb",
    "crates/tria-render/tests/support/r28_point_shadow_seam.rs": "tests/support/r28_point_shadow_seam.rs",
    "crates/tria-render/tests/support/r29_raw_mask.rs": "tests/support/r29_raw_mask.rs",
}
REPORT = "dist/crate-check.json"
# Capture the opening token and closing quote; distinguish only literal source
# includes and #[path] module attributes exactly as the product supports.
INCLUDE = re.compile(r'(\binclude(?:_bytes|_str)?!\s*\(\s*")([^"\n]+)(")')
MODULE = re.compile(r'(#\s*\[\s*path\s*=\s*")([^"\n]+)("\s*\])')
ANY_INCLUDE = re.compile(r'\binclude(?:_bytes|_str)?!\s*\(')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def git_blob(b):
    return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()

def portable(n):
    p=PurePosixPath(n)
    return bool(p.parts) and n==p.as_posix() and not p.is_absolute() and ".." not in p.parts and "\\" not in n

def inventory(root):
    result={}
    for p in sorted(root.rglob("*")):
        assert not p.is_symlink()
        if p.is_file():
            b=p.read_bytes()
            result[p.relative_to(root).as_posix()]=[len(b),sha(b)]
        else:
            assert p.is_dir()
    return result

def report_occurrences(report):
    actual=collections.Counter()
    table=report.get("shared_includes")
    if not isinstance(table,dict):
        raise ValueError("missing shared_includes mapping")
    for crate,rows in table.items():
        if not isinstance(crate,str) or not isinstance(rows,list) or not rows:
            raise ValueError("invalid shared_includes crate or row inventory")
        for row in rows:
            if not isinstance(row,dict) or set(row)!={"file","source","local"}:
                raise ValueError("invalid exact shared_includes row")
            if not all(isinstance(row[k],str) and portable(row[k]) for k in row):
                raise ValueError("invalid shared_includes literal path")
            actual[(crate,row["file"],row["source"],row["local"])]+=1
    return actual

def independent_occurrences(root,source_names):
    """Derive all occurrence rows and exact rewritten consumer source bytes."""
    rows=collections.Counter(); rewrites={}
    for name in sorted(source_names):
        p=PurePosixPath(name)
        if len(p.parts)<3 or p.parts[0]!="crates" or p.suffix!=".rs":
            continue
        crate=p.parts[1];crate_prefix=f"crates/{crate}/"
        local_file=name.removeprefix(crate_prefix)
        text=(root/name).read_text(encoding="utf8")
        assert len(list(INCLUDE.finditer(text)))==len(list(ANY_INCLUDE.finditer(text))),name
        def relocate(match,module=False):
            target=posixpath.normpath(posixpath.join(posixpath.dirname(name),match[2]))
            assert portable(target) and target in source_names,(name,target)
            if target.startswith(crate_prefix):
                return match[0]
            assert target in SHARED,(name,target)
            dest=SHARED[target]
            assert not module or (target.endswith(".rs") and dest.endswith(".rs"))
            rows[(crate,local_file,target,dest)]+=1
            path=posixpath.relpath(dest,posixpath.dirname(local_file)or".")
            return match[1]+path+match[3]
        new=INCLUDE.sub(relocate,text)
        new=MODULE.sub(lambda m:relocate(m,True),new)
        if new!=text:
            rewrites[(crate,local_file)]=new.encode("utf8")
    return rows,rewrites

def assert_report_exact(actual,expected):
    missing=expected-actual;extra=actual-expected
    if missing or extra:
        raise ValueError(json.dumps({"missing":[[list(k),v]for k,v in sorted(missing.items())],
                                     "extra":[[list(k),v]for k,v in sorted(extra.items())]},sort_keys=True))

def independent_crate_bytes(root,source_names,package,expected,rewrites):
    """Exact canonical relocated copies, per-crate allowed members and literal rewrites."""
    unique={(crate,local,source)for crate,file,source,local in expected}
    assert sum(expected.values())==26 and len(unique)==13
    by_crate=collections.defaultdict(set)
    for crate,local,source in unique:
        by_crate[crate].add(local)
    actual_expected=package.expected_crates(root,source_names)
    assert len(actual_expected)==19
    copies=[]
    for archive_name,identity in sorted(actual_expected.items()):
        stem,pkg,version,required=identity
        # The crate report keys are workspace crate directory names. Here all
        # local package names match their directory names in the verified R37 tree.
        crate=pkg
        additions=by_crate.get(crate,set())
        with tarfile.open(root/archive_name,"r:gz")as t:
            members={}
            for entry in t.getmembers():
                assert entry.isfile()and entry.name.startswith(stem+"/")and portable(entry.name)
                local=entry.name.removeprefix(stem+"/");assert local not in members
                members[local]=entry
            # Existing generated normalized Cargo manifests/license/README
            # are in required; only exact mapped shared destinations may be extra.
            assert set(members)==set(required)|additions,(archive_name,sorted(set(members)^ (set(required)|additions)))
            for c,local,source in sorted(unique):
                if c!=crate:continue
                raw=t.extractfile(members[local]).read()
                canonical=(root/source).read_bytes()
                assert raw==canonical,(archive_name,local,source)
                copies.append({"crate":crate,"local":local,"source":source,"bytes":len(raw),"sha256":sha(raw)})
            for (c,source_file),want in sorted(rewrites.items()):
                if c==crate:
                    actual=t.extractfile(members[source_file]).read()
                    assert actual==want,(archive_name,source_file)
    assert len(copies)==13 and len({(r["crate"],r["local"],r["source"])for r in copies})==13
    return copies

def main():
    archive=Path(sys.argv[1]).resolve(); size=int(sys.argv[2]); digest=sys.argv[3]
    evidence=Path(sys.argv[4]).resolve();assert not evidence.exists();evidence.mkdir()
    receipt={"classification":"inconclusive","classificationVerified":False}
    try:
        raw=archive.read_bytes();assert len(raw)==size and sha(raw)==digest
        with tempfile.TemporaryDirectory(prefix="tria-r38-shared-receipt-")as tmp:
            tmp=Path(tmp);orig=tmp/"original";orig.mkdir()
            with zipfile.ZipFile(io.BytesIO(raw))as z:
                names=z.namelist();assert len(names)==2523 and len(names)==len(set(names)) and z.testzip()is None
                assert all(portable(n)and n.startswith("tria-rs/")and not z.getinfo(n).is_dir()
                           and stat.S_IFMT(z.getinfo(n).external_attr>>16)in(0,stat.S_IFREG)for n in names)
                z.extractall(orig)
            root=orig/"tria-rs"
            # Exact originals are self-authored release tools. Verify the two
            # tool blobs before importing only read-only validation functions.
            assert git_blob((root/"scripts/package.py").read_bytes())=="26ea434ad9f9819b111a1fe824c52a21de8a6ee4"
            assert git_blob((root/"scripts/crate_bundle.py").read_bytes())=="9aaee6d114d4d5b1ede606541915226076bd85ac"
            assert git_blob((root/"scripts/verify_bundle.py").read_bytes())=="065a8d7c3b3750cb05d9a981a5fd1becc226952d"
            assert git_blob((root/"scripts/artifact_inputs.py").read_bytes())=="6ba838d1948fd9be17e870beaaf50797e4bfc6b6"
            sys.dont_write_bytecode=True
            sys.path.insert(0,str(root/"scripts"))
            import package,verify_bundle,crate_bundle
            assert package.SHARED==SHARED and verify_bundle.verify_archive(archive)==2522
            source_names={n for n,_ in package.project(root)}
            assert len(source_names)==2499
            expected,rewrites=independent_occurrences(root,source_names)
            assert sum(expected.values())==26
            original_report=(root/REPORT).read_bytes();report=json.loads(original_report)
            assert_report_exact(report_occurrences(report),expected)
            copies=independent_crate_bytes(root,source_names,package,expected,rewrites)
            preflight=crate_bundle.preflight_shared_includes(root,source_names)
            assert preflight["external_literal_includes"]==26
            assert preflight["shared_destinations"]=={
                f"crates/{c}/{l}":s for c,l,s in {(c,l,s)for c,f,s,l in expected}}
            # Actual old gate: consume every generated artifact returned by the
            # same release packaging function. Existing generated output
            # integrity gates must pass on the untouched original first.
            original_artifacts=list(package.artifacts(root,source_names))
            assert len(original_artifacts)==22
            assert len({n for n,p in original_artifacts})==22
            original_inventory=inventory(root)
            # Deterministic single occurrence removal, without changing any
            # actual nested bytes, input/output bindings or gate status.
            mutant_report=copy.deepcopy(report)
            crate=sorted(mutant_report["shared_includes"])[0]
            removed=mutant_report["shared_includes"][crate].pop(0)
            if not mutant_report["shared_includes"][crate]:
                del mutant_report["shared_includes"][crate]
            comparable=copy.deepcopy(mutant_report)
            comparable["shared_includes"]=report["shared_includes"]
            assert comparable==report
            mutant_bytes=(json.dumps(mutant_report,indent=2)+"\n").encode()
            mutant=tmp/"mutant";shutil.copytree(root,mutant)
            (mutant/REPORT).write_bytes(mutant_bytes)
            assert set(inventory(mutant))==set(original_inventory)
            delta={k for k,v in inventory(mutant).items()if v!=original_inventory[k]}
            assert delta=={REPORT}
            assert inventory(root)==original_inventory and sha(archive.read_bytes())==digest
            # package.project intentionally excludes build outputs from the
            # archived source subset. The report is one such generated output.
            assert {n for n,_ in package.project(mutant)}==source_names
            missing=expected-report_occurrences(mutant_report);extra=report_occurrences(mutant_report)-expected
            row=(crate,removed["file"],removed["source"],removed["local"])
            assert missing==collections.Counter({row:1}) and not extra
            # Canonical source and nested crate bytes are intact, so independently
            # checking copy bytes still succeeds. Only the receipt completeness fails.
            assert independent_crate_bytes(mutant,source_names,package,expected,rewrites)==copies
            receipt.update({"originalArchiveSha256":digest,"originalArchiveBytes":size,
                            "originalSourceFiles":len(source_names),"originalArtifactCount":22,
                            "sharedOccurrences":26,"canonicalCopies":copies,
                            "expectedRows":[[list(k),v]for k,v in sorted(expected.items())],
                            "rewrittenConsumerFiles":len(rewrites),"mutationOnly":REPORT,
                            "originalReportSha256":sha(original_report),"mutantReportSha256":sha(mutant_bytes),
                            "removedOccurrence":list(row),"removedCount":1,
                            "originalAndMutantBinaryOutputsIdentical":True,
                            "originalArchiveAndSourceUnchanged":True})
            (evidence/"original-crate-check.json").write_bytes(original_report)
            (evidence/"mutant-crate-check.json").write_bytes(mutant_bytes)
            try:
                candidate=list(package.artifacts(mutant,source_names))
                assert len(candidate)==22 and {n for n,p in candidate}=={n for n,p in original_artifacts}
                receipt["classification"]="confirmed_report_coverage_gap"
                receipt["classificationVerified"]=True
                receipt["mutantOldArtifactGate"]="accepted"
            except ValueError as exc:
                # An independent exact report rejection is a no-gap only when
                # the product gate actually identifies the missing relocation,
                # not a generic parse, binding, or archive failure.
                message=str(exc)
                receipt["mutantOldArtifactGate"]="rejected"
                receipt["mutantOldArtifactError"]=message
                if "shared" in message.lower() and ("include" in message.lower()or"relocat" in message.lower()) and (removed["source"] in message or removed["local"] in message):
                    receipt["classification"]="no_gap_observed"
                    receipt["classificationVerified"]=True
            assert inventory(root)==original_inventory and sha(archive.read_bytes())==digest
    finally:
        (evidence/"receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print(json.dumps(receipt,indent=2))
    return 0 if receipt["classificationVerified"] else 1

if __name__=="__main__":
    sys.exit(main())
