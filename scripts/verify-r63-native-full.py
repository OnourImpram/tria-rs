#!/usr/bin/env python3
"""Preserve actual R63 full logs; derive only the explicitly enumerated R62 view."""
import argparse
import hashlib
import json
import re
from pathlib import Path

P = Path
H = lambda b: hashlib.sha256(b).hexdigest()
D = lambda rows: H("\n".join(sorted(rows)).encode())
J = lambda data: H(json.dumps(data, separators=(",", ":"), sort_keys=True).encode())
OLD_MARKER = r'R(?:[1-5]\d|60|61|62|[1-9])[_ /][^\n]+'
NEW_MARKER = r'R63[_ /][^\n]+'
SUMMARY = r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
HEADER = r'(?m)^[ \t]*(?:Running (?:unittests|tests/)[^\n]*|Doc-tests [^\n]*)\n'
TEST = r'(?m)^test (.+?) \.\.\. [^\n]*$'
PRIOR = {
    "debug-full": {
        "counts": [1406,0,13,0,0], "groups": 261, "named": 260,
        "markers": 6018, "marker_sha": "c8954866675dde341790e48735048361642b9683f64bff76e105b757b40832db",
        "named_sha": "eed8b2719092414c02de047d5fc40b43e6bba1cd7c191ae30d7619eaa86c544c",
        "tests": 1419, "test_names_sha": "64dca3e151e5db53f0ed90b50c72efc70fd3610a387802916814f98e6db754db",
        "source_log_sha": "aebc559cac6f62c9ed5b671fd5b4118540f488be375ceeb8b3f0289de0d758ee",
        "source_log_bytes": 1512485,
    },
    "release-six": {
        "counts": [810,0,12,0,0], "groups": 158, "named": 157,
        "markers": 5588, "marker_sha": "be37337623259699cc785ad4d475e8e0de3e83085f86f367768bf176b29a0d47",
        "named_sha": "94476490f15fbedde29622843404078f5b89cf89af9ec5afd19444434965b2b4",
        "tests": 822, "test_names_sha": "61741dfc8e999f81b264133ef9cc74d017f00857e60a3ad8b5af68acdaea0e52",
        "source_log_sha": "d3124a9cc4d354a51a518d21becddc520c804715ec3c80a083809bd1441e28a1",
        "source_log_bytes": 1391448,
    }
}
# These are reference summaries/digests recomputed directly from immutable R62
# native artifact 17888905734, SHA 06ec928d37a8db29c0ef9010ccee12f5402195f86758f96e20ad35b045f29ddb.
# New target acceptance still requires the scope-specific raw/official/owner guards.
TARGETS = {
    ("tria-render", "tests/r63_cpu_baked_lightmap_legacy.rs"):
        ("r63-lightmap-legacy", True, 1, 16, "74b43403c3c3119513c3aac1f9f11fd1c5f3ca8de07e0fca049dddb7d2836ba3",
         ["r63_legacy_baked_lightmap_gap"]),
    ("tria-render", "tests/r63_cpu_baked_lightmap_desired.rs"):
        ("r63-lightmap-desired", True, 1, 39, "9f434c05b28063ae82b9667084ea0b5a2e0f3a46b010ef722b956e17c4f0bf92",
         ["r63_desired_baked_lightmap_profile"]),
    ("tria-geometry", "tests/r63_closest_surface_legacy.rs"):
        ("r63-closest-legacy", True, 2, 15, "435a8967f7bb2399410c180d461edb145b28ef68d272cebe98b6271fccc5a77e",
         ["r63_legacy_analytic_reference_and_existing_ray","r63_legacy_branched_ray_and_unused_vertex"]),
    ("tria-geometry", "tests/r63_closest_surface.rs"):
        ("r63-closest-desired", True, 4, 35, "0b40d01d7d36c465c3f8922de75dbd6c5c0008f534b32058694eb1d2026265b2",
         ["r63_surface_face_edge_vertex_winding_and_cutoff","r63_surface_branched_ties_precise_nearer_and_unused",
          "r63_surface_degenerate_segments_and_points","r63_surface_domain_translation_scale_and_wide"]),
    ("tria-geometry", "tests/r63_closest_surface_rational.rs"):
        ("r63-closest-rational", True, 2, 2, "8a04d4db78fca5ed8818a8a05fba3abd4a4667c72367c9b807bdcd81522123a9",
         ["r63_surface_rational_zero_face_and_strict_adjacent_misses","r63_surface_rational_zero_segment_and_strict_adjacent_misses"]),
    ("tria-assets", "tests/r63_obj_line_continuation.rs"):
        ("r63-obj-asset", False, 9, 28, "edd0514cf4c81d19f0be798dd0597c7589adf77d80382e387f28b283c9c71f19",
         ["r63_prior_plain_topologies_and_literal_controls","r63_prior_per_statement_limits_and_malformed_controls",
          "r63_desired_face_lf_crlf_and_quad","r63_desired_line_continuation","r63_desired_point_continuation",
          "r63_desired_numeric_token_continuation","r63_desired_resolver_and_mixed_topology",
          "r63_desired_continued_limits","r63_desired_logical_diagnostics"]),
    ("tria", "tests/r63_obj_line_continuation.rs"):
        ("r63-obj-facade", False, 4, 15, None,
         ["r63_prior_ordinary_native_cpu_and_glb_controls","r63_desired_face_native_cpu_and_glb",
          "r63_desired_line_native_cpu_and_glb","r63_desired_point_native_cpu_and_glb"]),
}
PRIVATE_KEY = ("tria-render", "unittests src/lib.rs")
PRIVATE = "baked_lightmap::tests::r63_baked_lightmap_transform_domain"


def counts(s):
    rows = re.findall(SUMMARY, s)
    assert rows and all(r[0] == "ok" for r in rows)
    return [sum(int(r[i]) for r in rows) for i in range(1,6)], len(rows)


def split(s):
    matches = list(re.finditer(HEADER, s))
    assert matches
    blocks = {}
    order = []
    for i, match in enumerate(matches):
        header = match.group(0)
        if re.match(r'\s*Running (unittests|tests/)', header):
            m = re.search(r'Running (.+?) \(.*?/build/(tria(?:-[^/]+)?)/[^/]+/out/', header)
            assert m, header
            key = (m.group(2), m.group(1))
        else:
            key = (header.split()[-1].replace("_","-"), "doc-tests")
        assert key not in blocks, key
        data = s[match.start():matches[i+1].start() if i+1<len(matches) else len(s)]
        blocks[key] = data
        order.append(key)
    return s[:matches[0].start()], blocks, order


def canonical(s):
    _, blocks, _ = split(s)
    rows = []
    for k, b in sorted(blocks.items()):
        res = re.findall(SUMMARY,b)
        assert res and all(row[0]=="ok" for row in res),k
        rows.append([k[0],k[1],[[int(v) for v in r[1:]] for r in res],sorted(re.findall(OLD_MARKER,b))])
    names=[re.sub(r' \(line \d+\)', ' (line)', n) for n in re.findall(TEST,s)]
    # Existing doc-test line numbers legitimately shift as source grows.
    return len(rows),J(rows),len(names),D(names)


def old_private_block(body):
    match = re.findall(r"(?m)^test "+re.escape(PRIVATE)+r" \.\.\. ok\n",body)
    assert len(match)==1 and len(re.findall(NEW_MARKER,body))==0
    previous = body.replace(match[0],"",1)
    running = re.findall(r"(?m)^running (\d+) tests\n",body)
    assert len(running)==1 and int(running[0])>1
    n=int(running[0])
    previous=previous.replace(f"running {n} tests\n",f"running {n-1} tests\n",1)
    result=re.findall(SUMMARY,body)
    assert len(result)==1 and result[0][0]=="ok" and int(result[0][1])>1
    passed=int(result[0][1])
    previous=previous.replace(f"test result: ok. {passed} passed;",f"test result: ok. {passed-1} passed;",1)
    assert len(re.findall(TEST,previous))==len(re.findall(TEST,body))-1
    return previous


def main():
    p=argparse.ArgumentParser()
    p.add_argument("log",type=P)
    p.add_argument("exit",type=P)
    p.add_argument("--profile",choices=tuple(PRIOR),required=True)
    p.add_argument("--extract",type=P,required=True)
    p.add_argument("--prior-view",type=P,required=True)
    p.add_argument("--receipt",type=P,required=True)
    a=p.parse_args()
    assert a.exit.read_bytes()==b"0\n"
    raw=a.log.read_bytes(); s=raw.decode()
    release=a.profile=="release-six"; label="release" if release else "debug"
    prior=PRIOR[a.profile]
    expect={k:v for k,v in TARGETS.items() if not release or v[1]}
    new_count=sum(t[2] for t in expect.values())+1
    new_markers=sum(t[3] for t in expect.values())
    assert (new_count,len(expect),new_markers)==((11,5,107) if release else (24,7,150))
    full_counts,full_groups=counts(s)
    wanted=prior["counts"].copy();wanted[0]+=new_count
    assert full_counts==wanted and full_groups==prior["groups"]+len(expect),(full_counts,full_groups)
    prefix,blocks,order=split(s)
    assert len(blocks)==prior["named"]+len(expect)
    assert (set(expect)|{PRIVATE_KEY})<=set(blocks)
    all_new=re.findall(NEW_MARKER,s); assert len(all_new)==new_markers
    old_rows=re.findall(OLD_MARKER,s)
    assert len(old_rows)==prior["markers"] and D(old_rows)==prior["marker_sha"]
    a.extract.mkdir(parents=True,exist_ok=True)
    receipts={};seen_new=[];parts=[prefix]
    for k in order:
        body=blocks[k]
        if k in expect:
            name,_,passed,markers,digest,names=expect[k]
            assert re.findall(SUMMARY, body)==[("ok",str(passed),"0","0","0","0")]
            assert sorted(re.findall(TEST,body))==sorted(names),k
            assert not re.findall(OLD_MARKER,body),k
            rows=re.findall(NEW_MARKER,body)
            assert len(rows)==markers and (digest is None or D(rows)==digest),(k,len(rows),D(rows))
            seen_new+=rows
            data=body.encode();out=a.extract/f"{label}-{name}.log";out.write_bytes(data)
            assert raw.count(data)==1
            receipts[name]={"passed":passed,"markers":markers,"marker_sha":D(rows),"raw_bytes":len(data),"raw_sha":H(data),"independent_owner_guard_required":True}
        elif k==PRIVATE_KEY:
            data=body.encode();out=a.extract/f"{label}-r63-lightmap-private-lib.log";out.write_bytes(data)
            assert raw.count(data)==1
            receipts["r63-lightmap-private"]={"passed_delta":1,"exact_new_test":PRIVATE,"raw_bytes":len(data),"raw_sha":H(data)}
            parts.append(old_private_block(body))
        else:
            assert not re.findall(NEW_MARKER,body),k
            parts.append(body)
    assert sorted(seen_new)==sorted(all_new)
    old="".join(parts);old_raw=old.encode()
    assert counts(old)==(prior["counts"],prior["groups"])
    assert not re.findall(NEW_MARKER,old)
    named,named_sha,tests,test_names_sha=canonical(old)
    assert (named,named_sha,tests,test_names_sha)==(prior["named"],prior["named_sha"],prior["tests"],prior["test_names_sha"]),(named,named_sha,tests,test_names_sha)
    assert re.findall(OLD_MARKER,old)==old_rows
    assert a.log.read_bytes()==raw  # Original actual log is immutable.
    a.prior_view.write_bytes(old_raw)
    result={"schema":"tria-r63-native-full-exact-prior-view-v1","profile":a.profile,
        "classification":"exact_prior_canonical_and_new_target_inventory",
        "actual_raw_sha256":H(raw),"actual_raw_bytes":len(raw),"actual_exit":0,
        "full_counts":full_counts,"full_groups":full_groups,"full_named":len(blocks),
        "new_passed":new_count,"new_markers":new_markers,"new_marker_sha":D(all_new),"new_targets":receipts,
        "prior_actual_artifact":17888905734,"prior_actual_archive_sha256":"06ec928d37a8db29c0ef9010ccee12f5402195f86758f96e20ad35b045f29ddb",
        "prior_actual_log_sha256":prior["source_log_sha"],"prior_actual_log_bytes":prior["source_log_bytes"],
        "prior_view_sha256":H(old_raw),"prior_view_bytes":len(old_raw),"prior_counts":prior["counts"],
        "prior_groups":prior["groups"],"prior_named":named,"prior_marker_count":len(old_rows),
        "prior_marker_sha":D(old_rows),"prior_named_canonical_sha":named_sha,
        "prior_test_name_count":tests,"prior_test_name_sha":test_names_sha,
        "scope":"Derived prior-only validation view, not a historical or independently executed runtime. New target blocks and one exact private pass removed; private summary/running count adjusted, raw originals retained."}
    a.receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="new_targets"},sort_keys=True))

if __name__=="__main__":
    main()
