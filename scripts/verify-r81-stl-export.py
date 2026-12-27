#!/usr/bin/env python3
"""Fail-closed R81 STL export test-first classifications; no product implementation."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

MARK_NATIVE = "R81_STL_EXPORT_NATIVE "
MARK_WEB = "R81_STL_EXPORT_WEB "
MARK_OFFICIAL = "R81_STL_EXPORT_R188 "
NEED = "R81_STL_EXPORT_REQUIRED"
CAP = 8 * 1024 * 1024
FACETS = 167_770
FILE_BYTES = 8_388_584
NATIVE_NAMES = {
    "legacy": ("r81_stl_export_controls", "r81_stl_export_native_legacy_wire_reader_and_range_control"),
    "owned": ("r81_stl_export_tests", "r81_stl_export_native_owned_exact_local_and_range"),
    "denials": ("r81_stl_export_tests", "r81_stl_export_native_loss_and_domain_denials_are_atomic"),
    "records": ("r81_stl_export_tests", "r81_stl_export_native_bounded_exact_records_and_output"),
}
PRIOR_NATIVE = {
    "r69": {
        "r69_stl_controls": {"r69_stl_legacy_parser_literal_formats", "r69_stl_legacy_independent_geometry_and_cpu"},
        "r69_stl_import_tests": {"r69_stl_raw_literal_streams_resource_ownership", "r69_stl_raw_limits_and_atomic_denials"},
    },
    "r77": {
        "r77_ply_export_controls": {"r77_ply_export_native_legacy_exact_and_edit_control"},
        "r77_ply_export_tests": {"r77_ply_export_native_owned_exact_local_and_range", "r77_ply_export_native_loss_and_domain_denials_are_atomic", "r77_ply_export_native_bounded_record_counts_precede_output"},
    },
}
ENTRIES = ("CPU", "GPU-capable CPU")
CASES = {
    "legacy-control": "existing hard-normal STL reader, PLY export and range controls",
    "owned": "explicit local STL export with owned bytes and raw wire parity",
    "caps": "checked exact facet and file budgets before output",
    "denials": "malformed caps, stale IDs and unsupported stream denials",
}
GOLD = {
    "wire": "4fcd29ac29a1ebef033bbced7f2d297ae9fa4c3b4fa0c8e537cafbbd82d7d598",
    "edited": "6d228510f497d4ef915d809b4b035912b733014ca07bd82ffdf83f8937812f7f",
    "bytes": 234, "facets": 3, "maxBytes": FILE_BYTES, "maxFacets": FACETS,
    "maxSha256": "232b329476b4eddf2c0d1570064a4c6ef28c027e3b869726ba3c9cdb8e863e89",
}
PRIOR69 = {
    "R69_STL_NATIVE_PRIOR formats=5 colored_vertices=10 plain_vertices=8 indices=12 hard_normal=true colors_linear=true alpha=true malformed=5",
    "R69_STL_NATIVE_PRIOR route=manual_native geometry_only=true literal_reference=true rgba_depth_exact=true no_auto_node_material=true clone_and_in_use=true",
    "R69_STL_NATIVE_DESIRED case=streams forms=4 literal=true parser_exact=true geometry_only=true rgba_depth_exact=true independent_update=true fixed_normals=true release=true",
    "R69_STL_NATIVE_DESIRED case=limits malformed=5 bytes_exact=8388608 one_over=true error_exact=true atomic=true no_id_consumed=true",
}
NATIVE_NAME = re.compile(r"^test geometry::([a-z0-9_]+)::([a-z0-9_]+) \.\.\. (ok|FAILED|ignored)$", re.M)
RUN_RESULT = re.compile(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [\d.]+s$", re.M)


def need(value, message):
    if not value:
        raise ValueError(message)


def digest(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def wire(edited=False):
    a, c, d = (1., 2., 3.), (1., 5., 3.), (1., 2., 7.)
    b = (4., 2., 3.) if edited else (3., 2., 3.)
    faces = [((0., 0., 1.), c, a, b), ((0., 1., 0.), a, d, b), ((0., 0., -1.), c, b, a)]
    return b"Tria.rs binary".ljust(80, b"\0") + struct.pack("<I", 3) + b"".join(
        struct.pack("<12fH", *sum(f, ()), 0) for f in faces
    )


def one():
    b = wire()
    return b[:80] + struct.pack("<I", 1) + b[84:134]


def check_h64(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def fields(line, prefix):
    need(line.startswith(prefix), "marker prefix")
    words = line[len(prefix):].split()
    need(all("=" in w for w in words), "marker syntax")
    items = [w.split("=", 1) for w in words]
    d = dict(items)
    need(len(items) == len(d), "duplicate marker field")
    return d


def native_host(stdout, stderr, rc, phase, target="r81"):
    s, e = stdout.decode("utf-8"), stderr.decode("utf-8")
    if phase == "old-missing":
        need(target == "r81" and rc == 101 and not s.strip(), "actual native missing-API exit")
        errors = re.findall(r"(?m)^error\[(E\d{4})\]: (.+)$", e)
        need(len(errors) == 2 and {x[0] for x in errors} == {"E0432", "E0599"}, "exact two missing native symbols, not unrelated compile failure")
        d = dict(errors)
        need(d["E0432"] == "unresolved import \x60tria::geometry::to_stl_bounded\x60", "native bounded writer absence")
        need(re.fullmatch(r"no method named \x60export_geometry_stl\x60 found for .+ in the current scope", d["E0599"]), "raw native bridge absence")
        need("r81_stl_export_tests.rs" in e and not re.search(r"(?m)^error(?:\[(?!E0432\]|E0599\])[^]]+\])?: (?!could not compile)", e), "no unrelated native errors")
        return dict(classification="missing_additive_native_api_only", rc=rc, diagnostics=errors, raw={"stdout": digest(stdout), "stderr": digest(stderr)})
    need(phase in {"old-healthy", "corrected"} and rc == 0, "actual native runtime exit")
    need(not re.search(r"(?m)^error(?:\[.*\])?:", e), "native stderr unexpected error")
    if target == "r81":
        wanted = set(NATIVE_NAMES.values()) if phase == "corrected" else {NATIVE_NAMES["legacy"]}
    else:
        need(target in PRIOR_NATIVE, "native retained target")
        wanted = {(m, n) for m, names in PRIOR_NATIVE[target].items() for n in names}
    states = NATIVE_NAME.findall(s)
    need(len(states) == len(wanted) and {(m, n) for m, n, st in states if st == "ok"} == wanted, "exact passing named target")
    summaries = RUN_RESULT.findall(s)
    need(len(summaries) == 1 and summaries[0][:5] == ("ok", str(len(wanted)), "0", "0", "0"), "exact native summary")
    if target == "r69":
        rows = [l for l in s.splitlines() if l.startswith("R69_STL_NATIVE_")]
        need(len(rows) == 4 and set(rows) == PRIOR69, "retained R69 complete markers")
    elif target == "r77":
        rows = [l for l in s.splitlines() if l.startswith("R77_PLY_EXPORT_NATIVE ")]
        need(len(rows) == 4, "retained R77 markers")
        need(sum(l.startswith("R77_PLY_EXPORT_NATIVE control=legacy ") for l in rows) == 1, "R77 legacy")
        need(sum(l.startswith("R77_PLY_EXPORT_NATIVE corrected=owned ") for l in rows) == 1, "R77 owned")
        need("R77_PLY_EXPORT_NATIVE corrected=denials loss=17 domain=5 unchanged=true all_streams=true no_id_consumed=true" in rows, "R77 loss/atomic")
        need("R77_PLY_EXPORT_NATIVE corrected=records vertex_count=250001 index_count=750003 unchanged=true" in rows, "R77 exact record cap")
    else:
        rows = [l for l in s.splitlines() if l.startswith(MARK_NATIVE)]
        parsed = [fields(l, MARK_NATIVE) for l in rows]
        by = {x["case"]: x for x in parsed}
        expected = set(NATIVE_NAMES) if phase == "corrected" else {"legacy"}
        need(len(by) == len(parsed) and set(by) == expected, "exact native marker cases")
        for case in {"legacy", "owned"} & set(by):
            x = by[case]
            need(x["wire"] == wire().hex() and x["edited"] == wire(True).hex(), "all authored native wire bytes")
            need(re.fullmatch(r"[0-9a-f]{16}", x["rgba"]) and 0 < int(x["depth"]) <= 96 * 80 and int(x["glb"]) > 20, "actual native frame/depth/GLB")
        x = by["legacy"]
        need(set(x) == {"case","wire","edited","ply","rgba","depth","glb","topology","colored_legacy","empty_legacy","range"} and re.fullmatch("[0-9a-f]{16}", x["ply"]), "legacy payload")
        need(all(x[k] == "true" for k in ("topology","colored_legacy","empty_legacy","range")), "old writer/reader semantics")
        if phase == "corrected":
            x = by["owned"]
            need(set(x) == {"case","wire","edited","rgba","depth","glb","local","owned","range","reimport","no_render"}, "owned marker schema")
            need(all(x[k] == "true" for k in ("local","owned","range","reimport","no_render")), "corrected ownership")
            need(by["denials"] == dict(case="denials",losses="11",domain="5",native_and_raw="true",unchanged="true",retained_arcs="true",no_id_consumed="true"), "exact direct/raw denial inventory")
            need(by["records"] == dict(case="records",vertices="250000",vertex_over="250001",facets="167770",indices="503310",bytes="8388584",over_bytes="8388634",fnv="024ba6f96b59e8de",all_records_exact="true",unchanged="true"), "exact full bounded records")
    return dict(classification="native_runtime_pass", rc=rc, passed=len(wanted), namedTests=sorted("::".join(x) for x in wanted), markers=sorted(rows), raw={"stdout":digest(stdout),"stderr":digest(stderr)})


def node_host(stdout, stderr, rc, phase):
    s = stdout.decode("utf-8")
    need(phase in {"old","corrected"} and rc == (1 if phase == "old" else 0) and not stderr, "actual Node exit and empty stderr")
    need(s.startswith("TAP version 13\n"), "actual TAP reporter")
    wanted = [(entry + ": R81 " + text, key) for entry in ENTRIES for key, text in CASES.items()]
    taps = re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$", s)
    need(len(taps) == 8, "eight actual tests")
    for i, ((status, number, name), (title, key)) in enumerate(zip(taps, wanted, strict=True), 1):
        need(name == title and int(number) == i and status == ("ok" if phase == "corrected" or key == "legacy-control" else "not ok"), "exact actual TAP test status")
    summary = dict(re.findall(r"(?m)^# (tests|suites|pass|fail|cancelled|skipped|todo) (\d+)$", s))
    need(summary == {"tests":"8","suites":"0","pass":"2" if phase=="old" else "8","fail":"6" if phase=="old" else "0","cancelled":"0","skipped":"0","todo":"0"}, "exact actual TAP summary")
    need(len(re.findall(r"(?m)^\s+error: ['\"]?"+NEED+r"['\"]?\s*$", s)) == (6 if phase=="old" else 0), "only intended old missing API assertion")
    rows = [json.loads(l[len("# "+MARK_WEB):]) for l in s.splitlines() if l.startswith("# "+MARK_WEB)]
    need(len(rows)==8, "exact eight complete marker rows")
    by = {(x["entry"],x["case"]):x for x in rows}
    expected = {(entry,key if phase=="corrected" or key=="legacy-control" else key+"-absent") for entry in ENTRIES for key in CASES}
    need(set(by)==expected and len(by)==8, "exact marker inventory")
    for entry,key in expected:
        x=by[entry,key];g=x["gold"]
        need(all(g[k]==v for k,v in GOLD.items()) and set(g)==set(GOLD)|{"ply","rgba","rgbaBytes","glb","glbBytes"}, "literal wire and actual prior control schema")
        need(all(check_h64(g[k]) for k in ("ply","rgba","glb")) and g["rgbaBytes"]==96*80*4 and g["glbBytes"]>20, "actual prior image and scene hashes")
        need(g==by[entry,"legacy-control"]["gold"], "same-source control bytes")
        b={"entry":entry,"case":key,"gold":g}
        if key=="legacy-control":
            need(set(x)==set(b)|{"updatedGlb","updatedRgba","priorStlPly","rangeExact","cloneIndependent"} and all(check_h64(x[k]) for k in ("updatedGlb","updatedRgba")), "healthy range control full rows")
            need(all(x[k] is True for k in ("priorStlPly","rangeExact","cloneIndependent")) and x["updatedGlb"]!=g["glb"], "retained healthy range")
        elif phase=="old":
            need(x==dict(b,types=["undefined","undefined"],errorClass="TypeError",unchanged=True), "exact explicit public/raw absence and unchanged scene")
        elif key=="owned":
            need(x==dict(b,exactWire=True,local=True,rawExact=True,independent=True,rangeExact=True,reimport=True,retiredCopy=True,noRender=True), "corrected ownership")
        elif key=="caps":
            need(x==dict(b,faces=FACETS,indices=503310,oneOverBytes=8388634,exactCap=True,wholeBytes=True,unchanged=True), "corrected full file limit")
        elif key=="denials":
            need(x==dict(b,invalidJs=12,disposalRawCalls=0,nativeDenials=10,extraRawDenials=3,unchanged=True,noIdConsumed=True), "corrected exact denials")
    for key in (CASES if phase=="corrected" else ("legacy-control","owned-absent","caps-absent","denials-absent")):
        a=dict(by[ENTRIES[0],key]);b=dict(by[ENTRIES[1],key]);a.pop("entry");b.pop("entry")
        need(a==b,"both CPU-capable entry markers exact")
    return dict(classification="missing_additive_web_api_only" if phase=="old" else "web_runtime_pass",rc=rc,tests=8,passed=int(summary["pass"]),failed=int(summary["fail"]),markers=rows,raw={"stdout":digest(stdout),"stderr":digest(stderr)})


def types_host(stdout, stderr, rc, phase):
    need(not stderr, "TypeScript stderr empty")
    if phase=="corrected":
        need(rc==0 and not stdout, "corrected strict type compiler exit")
        return dict(classification="strict_types_pass",rc=rc,diagnostics=[],raw={"stdout":digest(stdout),"stderr":digest(stderr)})
    need(phase=="old" and rc in (1,2), "old strict missing API compiler exit")
    lines=stdout.decode("utf-8").splitlines()
    pattern=re.compile(r"^(?:.*[/\\])?r81-stl-export\.types\.ts\((4|5),\d+\): error TS(2339|2551): Property 'exportStl' does not exist on type 'Geometries'\.(?: Did you mean 'exportPly'\?)?$")
    ds=[pattern.fullmatch(l) for l in lines]
    need(len(lines)==2 and all(ds) and {m.group(1) for m in ds}=={"4","5"}, "only missing STL export at two positive strict type lines")
    return dict(classification="missing_additive_types_only",rc=rc,diagnostics=lines,raw={"stdout":digest(stdout),"stderr":digest(stderr)})


def official_host(stdout, stderr, rc):
    need(rc==0 and not stderr,"actual official r188 exit")
    rows=[json.loads(l[len(MARK_OFFICIAL):]) for l in stdout.decode("utf-8").splitlines() if l.startswith(MARK_OFFICIAL)]
    need(len(rows)==4 and len(stdout.decode("utf-8").splitlines())==4, "four actual upstream wire rows")
    expected={"indexed":wire(),"edited":wire(True),"single":one(),"nonindexed":wire()}
    for row in rows:
        case=row["case"];want=expected.pop(case);raw=bytes.fromhex(row["hex"])
        need(set(row)=={"case","revision","bytes","sha256","hex","count","payloadExact","semanticExact"} and row["revision"]=="188", "pinned actual upstream schema")
        need(row["bytes"]==len(raw)==len(want) and row["sha256"]==digest(raw)["sha256"] and raw[:80]==bytes(80), "complete actual upstream bytes and zero header")
        need(raw[80:84]==want[80:84] and row["count"]==struct.unpack_from("<I",want,80)[0], "actual facet count")
        for i in range(84,len(raw),50):
            need(struct.unpack_from("<12fH",raw,i)==struct.unpack_from("<12fH",want,i), "ordered upstream f32 normals/positions/attribute words")
        need(row["semanticExact"] is True and row["payloadExact"]==(raw[80:]==want[80:]), "honest payload sign-zero comparison")
    need(not expected,"all upstream cases exactly once")
    return dict(classification="official_r188_actual_valid_identity_mesh_wire_only",rc=rc,rows=rows,raw={"stdout":digest(stdout),"stderr":digest(stderr)})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--kind",choices=("native","node","types","official"),required=True)
    p.add_argument("--phase",default="old")
    p.add_argument("--target",default="r81")
    for n in ("stdout","stderr","exit","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();args=(a.stdout.read_bytes(),a.stderr.read_bytes(),int(a.exit.read_text().strip()))
    if a.kind=="native":r=native_host(*args,a.phase,a.target)
    elif a.kind=="official":r=official_host(*args)
    else:r={"node":node_host,"types":types_host}[a.kind](*args,a.phase)
    need(not a.out.exists(),"never overwrite actual classification")
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"classification":r["classification"],"rc":r["rc"]},sort_keys=True))
