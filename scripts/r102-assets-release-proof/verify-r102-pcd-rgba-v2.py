#!/usr/bin/env python3
"""R102 PCD RGBA exact OLD/current proof guard (read-only evidence)."""
import argparse
import hashlib
import itertools
import json
import re
from pathlib import Path

BASE = "b81ccdda7a5fadb7279e458c78d9221f6ff46bf8"
TREE = "657013538b8b25164c4825a58be728d27a81737f"
SOURCE_SHA = "b13564df878301c26944d47e6824c295cf11ed22f2c039769599a2af8a574f0f"
INSTALLED_SHA = "045bdad537817db38c80d086bb75199adc1f5fac8b849ca87c602ff1d1ea65a7"
OLD_WEB_SHA = "8d97b9930e15fc0d55fcd05b2b04b8e552fe3d15c7561f5cfb681b58aa82184b"
OLD_NATIVE = "PCD unsupported FIELDS entry"
ENCODINGS = ("ascii","binary","binary_compressed")
BOOL = (False,True)
FORMS = list(itertools.product(ENCODINGS,BOOL,BOOL,BOOL))
ENTRIES = ("CPU","GPU-capable CPU")
DOMAINS = {
    "mixed-rgb-first": "PCD rgb and rgba fields are mutually exclusive",
    "mixed-rgba-first": "PCD rgb and rgba fields are mutually exclusive",
    "mixed-normals-rgb-first": "PCD rgb and rgba fields are mutually exclusive",
    "mixed-normals-rgba-first": "PCD rgb and rgba fields are mutually exclusive",
    "duplicate-rgba": "PCD duplicate or excessive fields",
    "rgba-f": "PCD rgba requires scalar U TYPE",
    "rgba-i": "PCD rgba requires scalar U TYPE",
    "size8": "PCD requires scalar SIZE 4 fields and COUNT 1 (or omitted COUNT)",
    "count2": "PCD requires scalar SIZE 4 fields and COUNT 1 (or omitted COUNT)",
    "negative": "PCD invalid unsigned rgba word",
    "overflow": "PCD invalid unsigned rgba word",
    "fraction": "PCD invalid unsigned rgba word",
    "nonfinite-color": "PCD invalid unsigned rgba word",
    "nonfinite-xyz": "PCD nonfinite float field",
    "binary-short": "PCD binary body size mismatch",
    "nonfinite-normal": "PCD nonfinite position or normal",
    "lzf-prefix": "PCD compressed size prefix is truncated",
    "lzf-decoded": "PCD compressed decoded size mismatch",
    "lzf-history": "PCD compressed backreference exceeds available history",
    "lzf-literal": "PCD compressed literal is truncated",
}
REPLACEMENTS = (
    (b'"../src/index.ts"',b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)
NATIVE_PRIOR = "r102_prior_opaque_rgb_and_plain"
NATIVE_REDS = {
    "r102_rgba_ascii":"valid ascii",
    "r102_rgba_binary":"valid binary",
    "r102_rgba_lzf":"valid binary_compressed",
    "r102_rgba_specific_malformed_domains":"malformed",
    "r102_rgba_bounds_and_dense_lzf":"dense",
}

def sha(b):
    return hashlib.sha256(b).hexdigest()

def literal(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def unique(pairs):
    out={}
    for k,v in pairs:
        assert k not in out,k
        out[k]=v
    return out

def boolean(b):
    return str(b).lower()

def parse(raw):
    d=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
    assert literal(d)==raw
    return d

def packet(p):
    assert set(p)=={"bytes","sha256"} and type(p["bytes"]) is int and p["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",p["sha256"])

def installed_fixture(source):
    assert sha(source)==SOURCE_SHA
    result=source
    for a,b in REPLACEMENTS:
        assert result.count(a)==1 and result.count(b)==0
        result=result.replace(a,b)
    assert sha(result)==INSTALLED_SHA
    reverse=result
    for a,b in reversed(REPLACEMENTS):
        assert reverse.count(b)==1
        reverse=reverse.replace(b,a)
    assert reverse==source
    return result

def web_guard(mode,stdout,stderr,status):
    old=mode=="old"
    assert status==(1 if old else 0) and not stderr
    lines=stdout.splitlines()
    titles=[]
    for ent in ENTRIES:
        titles.append(ent+": R102 prior ordinary RGB U/F and plain unchanged")
        titles.extend(ent+f": R102 rgba {e} reverse={boolean(r)} normals={boolean(n)} opaque={boolean(o)}" for e,r,n,o in FORMS)
        titles.append(ent+": R102 rgba typed malformed domains and preserved limits")
    assert len(titles)==52 and lines.count("TAP version 13")==lines.count("1..52")==1
    summary={"tests":52,"suites":0,"pass":2 if old else 52,"fail":50 if old else 0,"cancelled":0,"skipped":0,"todo":0}
    for k,v in summary.items():
        assert [x for x in lines if x.startswith(f"# {k} ")]==[f"# {k} {v}"]
    assert [x.removeprefix("# Subtest: ") for x in lines if x.startswith("# Subtest: ")]==titles
    cases=[(i,*m.groups()) for i,x in enumerate(lines) if (m:=re.fullmatch(r"(ok|not ok) (\d+) - (.+)",x))]
    assert len(cases)==52
    for k,(i,tag,num,title) in enumerate(cases,1):
        red=old and k not in (1,27)
        assert (tag,num,title)==("not ok" if red else "ok",str(k),titles[k-1])
        block=lines[i:cases[k][0] if k<len(cases) else len(lines)]
        if red:
            sentinel="R102_PCD_RGBA_REQUIRED "+("malformed" if k in (26,52) else "valid")
            for s in ("  failureType: 'testCodeFailure'",f"  error: '{sentinel}'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'"):
                assert block.count(s)==1
        else:
            assert not any("failureType:" in x for x in block)
    rows=[x.removeprefix("# R102_PCD_RGBA_WEB ") for x in lines if x.startswith("# R102_PCD_RGBA_WEB ")]
    assert len(rows)==52
    data=[parse(x) for x in rows]
    new_sha=sha("\n".join(rows).encode())
    for i,ent in enumerate(ENTRIES):
        block=data[26*i:26*(i+1)]
        assert all(x["entry"]==ent for x in block)
        prior=block[0]
        assert prior["case"]=="prior" and prior["highByteDenials"]==6
        assert [(r["enc"],r["color"],r["kind"]) for r in prior["rows"]]==[(e,c,k) for e in ENCODINGS for c,k in (("","F"),("rgb","U"),("rgb","F"))]
        for r,form in zip(block[1:25],FORMS):
            assert r["case"]=="rgba" and (r["enc"],r["reverse"],r["normals"],r["opaque"])==form
            assert r["old"] is old and r["desired"] is not old and r["atomic"] is True
            for k in ("wire","oraclePacket","oracleGlb","oracleAccessor","oraclePly"):
                packet(r[k])
            assert r["oracleAccessor"]["bytes"]==128
            expected="4228e6a0a284a7409247244f8217b2bb888b5835dce6fbe4b095822f531c03b9" if not form[-1] else "d3665f7e6c9991d49db659380c8c0ec8f07e3c37676a91c33a9540293c2a9d50"
            assert r["oracleAccessor"]["sha256"]==expected
            assert r["error"]==(OLD_NATIVE if old else None)
            if not old:
                assert r.pop("glb")==r["oracleGlb"]
                assert r.pop("colorAccessor")==r["oracleAccessor"]
                assert r.pop("ply")==r["oraclePly"]
                assert r.pop("opaqueExport") is form[-1]
            r.update(old=True,desired=False,error=OLD_NATIVE)
        domain=block[-1]
        assert domain["case"]=="domain" and domain["atomic"] is True and domain["unchangedCaps"]==2
        assert [(v["name"]) for v in domain["rows"]]==list(DOMAINS)
        for row in domain["rows"]:
            assert row["old"] is old and row["desired"] is not old
            assert row["error"]==(OLD_NATIVE if old else DOMAINS[row["name"]])
            packet(row["wire"])
            row.update(old=True,desired=False,error=OLD_NATIVE)
    inverse=sha("\n".join(map(literal,data)).encode())
    assert inverse==OLD_WEB_SHA
    if old: assert new_sha==OLD_WEB_SHA
    return {"mode":mode,"tests":52,"passes":summary["pass"],"requiredRed":summary["fail"],"markerSha256":new_sha,"inverseOldMarkerSha256":inverse,"literalReplacements":6,"inverseExact":True}

def native_sentinels(output,old):
    # Exact complete panic lines, not substring counts. "valid binary" is a
    # prefix of "valid binary_compressed"; each is a distinct admitted red.
    prefix="R102_PCD_RGBA_REQUIRED "
    parsed=[]
    for line in output.splitlines():
        if prefix not in line:
            continue
        match=re.fullmatch(r"(?:assertion `left == right` failed: )?R102_PCD_RGBA_REQUIRED (.+)",line)
        assert match, f"Unexpected native sentinel line: {line!r}"
        parsed.append(match[1])
    assert sorted(parsed)==(sorted(NATIVE_REDS.values()) if old else []), parsed

def native_guard(mode,output,status,old_sha=None):
    old=mode=="old"
    assert status==(101 if old else 0)
    assert re.search(r"(?m)^running 6 tests$",output)
    summary=f"test result: {'FAILED' if old else 'ok'}. {1 if old else 6} passed; {5 if old else 0} failed; 0 ignored; 0 measured; 0 filtered out"
    assert output.count(summary)==1
    names=re.findall(r"(?m)^test (r102_[a-z0-9_]+) \.\.\.",output)
    assert len(names)==6 and set(names)=={NATIVE_PRIOR,*NATIVE_REDS}
    failure=re.findall(r"(?m)^    (r102_[a-z0-9_]+)$",output)
    assert sorted(failure)==(sorted(NATIVE_REDS) if old else [])
    native_sentinels(output,old)
    raw=re.findall(r"R102_PCD_RGBA_NATIVE [^\r\n]+",output)
    assert len(raw)==57
    # Prior rows never change; all other rows may only change the admitted
    # old red to the precise desired proof. The OLD hosted raw hash is
    # supplied to GREEN so fingerprints, caps and prior observations stay exact.
    prior=[x for x in raw if " case=prior " in x]
    high=[x for x in raw if " case=prior_high " in x]
    assert len(prior)==9 and len(high)==3
    for enc,c,k in [(enc,c,k) for enc in ENCODINGS for c,k in (("","F"),("rgb","U"),("rgb","F"))]:
        assert sum(bool(re.fullmatch(fr'R102_PCD_RGBA_NATIVE case=prior enc={enc} color="{c}" kind={k} wire=[0-9a-f]{{16}} retained=true',x)) for x in prior)==1
    for enc in ENCODINGS:
        assert sum(bool(re.fullmatch(fr"R102_PCD_RGBA_NATIVE case=prior_high enc={enc} u=[0-9a-f]{{16}} f=[0-9a-f]{{16}} retained=true",x)) for x in high)==1
    flags=f"old={boolean(old)} desired={boolean(not old)}"
    valid=[x for x in raw if " case=valid " in x]
    assert len(valid)==24
    for enc,r,n,o in FORMS:
        expect=fr"R102_PCD_RGBA_NATIVE case=valid enc={enc} reverse={boolean(r)} normals={boolean(n)} opaque={boolean(o)} wire=[0-9a-f]{{16}} {flags}"
        assert sum(bool(re.fullmatch(expect,x)) for x in valid)==1,expect
    domain=[x for x in raw if " case=domain " in x]
    assert len(domain)==20
    for name,want in DOMAINS.items():
        expect=fr'R102_PCD_RGBA_NATIVE case=domain name={name} wire=[0-9a-f]{{16}} {flags} error="{re.escape(OLD_NATIVE if old else want)}"'
        assert sum(bool(re.fullmatch(expect,x)) for x in domain)==1,expect
    dense=[x for x in raw if " case=dense " in x]
    assert len(dense)==1 and re.fullmatch(fr"R102_PCD_RGBA_NATIVE case=dense points=250000 decoded=7000000 wire=[0-9a-f]{{16}} {flags} unchanged_caps=4",dense[0])
    raw_sha=sha("\n".join(raw).encode())
    inverse=[]
    for line in raw:
        line=line.replace("old=false desired=true","old=true desired=false")
        if " case=domain " in line: line=re.sub(r'error=".*"$',f'error="{OLD_NATIVE}"',line)
        inverse.append(line)
    inv=sha("\n".join(inverse).encode())
    if old: assert inv==raw_sha and (old_sha is None or old_sha==raw_sha)
    else: assert old_sha and inv==old_sha
    return {"mode":mode,"tests":6,"passes":1 if old else 6,"requiredRed":5 if old else 0,"markerRows":57,"markerSha256":raw_sha,"inverseOldMarkerSha256":inv}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("old","green"))
    p.add_argument("lane",choices=("web","native"))
    p.add_argument("--stdout",type=Path,required=True)
    p.add_argument("--stderr",type=Path,required=True)
    p.add_argument("--status",type=Path,required=True)
    p.add_argument("--old-native-sha")
    args=p.parse_args()
    stdout=args.stdout.read_text();stderr=args.stderr.read_text();code=int(args.status.read_text())
    if args.lane=="web": result=web_guard(args.mode,stdout,stderr,code)
    else: result=native_guard(args.mode,stdout+"\n"+stderr,code,args.old_native_sha)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))

if __name__=="__main__":
    main()
