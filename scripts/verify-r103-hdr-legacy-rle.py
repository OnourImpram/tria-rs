#!/usr/bin/env python3
"""R103 original/green native + real source/installed public HDR evidence guard."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

BASE = "ac966eebf065259d76d2672d8a2316fd93d3de56"
TREE = "45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096"
SOURCE_SHA = "32b3962e5028a51ac103396d7b3fd165b1b849be1ff2059de7859c76fbf43b73"
INSTALLED_SHA = "67f68d9085136b3a2b46a22d6de9cc13f5a515db5f6c2b9d0387f1369ca5c3ae"
NATIVE_SHA = "489b0650a34163a1b8297b3699196f6fb41ea63947dd482901fa65fcb66d121e"
OLD_WEB_SHA = "3f4805add2d14c29bb1014fad96e674785d7bab10839b84fc3646b7feb1388b7"
REPLACEMENTS = (
    (b'"../src/index.ts"',b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
)
ENTRIES = ("CPU", "GPU-capable CPU")
WEB_TITLES = (
    "existing flat adaptive direct pixels and atomic rejection",
    "equal-length legacy tokens are not literal pixels",
    "compact legacy rows and multibyte counts",
    "mixed legacy adaptive flat scanlines and orientation",
    "invalid old repeats deny atomically each scanline",
)
WEB_KINDS = (
    "healthy-adaptive-flat","healthy-truncated-flat","healthy-adaptive-width",
    "legacy-silent","legacy-compact","legacy-256-zero-digit","legacy-257-reset",
    "mixed-+","mixed--","mixed++","mixed+-","first-repeat","row-reset",
    "repeat-overrun","repeat-high-overrun","repeat-shift-overflow",
)
NEW_DENIALS = {
    "first-repeat":"invalid HDR legacy repeat without preceding pixel",
    "row-reset":"invalid HDR legacy repeat without preceding pixel",
    "repeat-overrun":"HDR legacy repeat exceeds scanline",
    "repeat-high-overrun":"HDR legacy repeat exceeds scanline",
    "repeat-shift-overflow":"HDR legacy repeat count overflow",
}
NATIVE_TESTS = {
    "healthy_adaptive_and_flat_mixed": ["adaptive-flat"],
    "healthy_flat_orientations": ["flat-+","flat--","flat++","flat+-"],
    "healthy_limits_and_truncation": ["exact-budget","encoded-budget","dimension-budget","pixel-budget","truncated-flat","truncated-adaptive","adaptive-width-mismatch","adaptive-overrun"],
    "legacy_compact_rows": ["legacy-compact"],
    "legacy_first_repeat_each_scanline_rejected": ["first-repeat","row-reset"],
    "legacy_mixed_orientations": ["mixed-+","mixed--","mixed++","mixed+-"],
    "legacy_multibyte_zero_and_shift_reset": ["legacy-256-zero-digit","legacy-257-reset"],
    "legacy_overrun_rejected": ["repeat-overrun","repeat-high-overrun"],
    "legacy_shift_overflow_rejected": ["repeat-shift-overflow"],
    "legacy_short_silent_corruption": ["legacy-silent"],
}
# Independent dyadic RGB bits and explicit expanded fixtures (not a decoder).
RGB = {"A":(1.5,.25,.125),"B":(.125,1.5,.25),"C":(.5,.25,3.),"Z":(0.,0.,0.)}
FLAT = "AZCBBCZA"
ADAPTIVE_FLAT = "AAAABBBB" + "BCAZAACB"
assert ADAPTIVE_FLAT == "AAAABBBB" + "BCAZAACB"
MIXED = "AAAABBBBCCCCZZZZABCZBZCA"
SHAPES = {
    **{k:(4,2,32,FLAT) for k in NATIVE_TESTS["healthy_flat_orientations"]},
    "adaptive-flat":(8,2,57,ADAPTIVE_FLAT),"exact-budget":(4,1,16,"ABCZ"),
    "legacy-silent":(4,1,16,"AABB"),"legacy-compact":(6,2,24,"AAABBBCCCCCC"),
    "legacy-256-zero-digit":(260,1,20,"A"*257+"B"*3),
    "legacy-257-reset":(263,1,20,"C"*258+"Z"*5),
    **{k:(8,3,73,MIXED) for k in NATIVE_TESTS["legacy_mixed_orientations"]},
}
NATIVE_OLD_ERRORS = {
    "legacy-compact":"truncated HDR scanline header",
    "legacy-256-zero-digit":"truncated flat HDR scanline",
    "legacy-257-reset":"truncated flat HDR scanline",
    **{k:"truncated flat HDR scanline" for k in NATIVE_TESTS["legacy_mixed_orientations"]},
}
NATIVE_DENIALS = {
    "encoded-budget":(4,1,16,"limit","encoded HDR bytes"),
    "dimension-budget":(4,1,16,"limit","HDR image dimensions"),
    "pixel-budget":(4,1,16,"limit","HDR image pixels"),
    "truncated-flat":(4,1,15,"decode","truncated flat HDR scanline"),
    "truncated-adaptive":(8,1,24,"decode","truncated HDR RLE value"),
    "adaptive-width-mismatch":(8,1,4,"decode","HDR scanline width mismatch"),
    "adaptive-overrun":(8,1,6,"decode","HDR RLE run exceeds scanline"),
    **{k:(w,h,n,"decode",NEW_DENIALS[k]) for k,w,h,n in (
        ("first-repeat",3,1,12),("row-reset",3,2,24),
        ("repeat-overrun",3,1,12),("repeat-high-overrun",4,1,16),
        ("repeat-shift-overflow",8,1,56),
    )},
}
def sha(data):
    return hashlib.sha256(data).hexdigest()

def literal(row):
    return json.dumps(row,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def unique(pairs):
    out={}
    for k,v in pairs:
        assert k not in out,k
        out[k]=v
    return out

def parsed(line,canonical=False):
    out=json.loads(line,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
    if canonical: assert literal(out)==line
    return out

def expected_file_bytes(w,h,payload):
    return len(f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {h} +X {w}\n".encode())+payload

def desired_bits(colors):
    value=0xcbf29ce484222325
    for c in colors:
        for n in RGB[c]:
            for b in struct.pack("<f",n):
                value=((value^b)*0x100000001b3)&0xffffffffffffffff
    return f"{value:016x}"

def installed_fixture(source):
    assert sha(source)==SOURCE_SHA
    result=source
    for a,b in REPLACEMENTS:
        assert result.count(a)==1 and result.count(b)==0
        result=result.replace(a,b)
    assert sha(result)==INSTALLED_SHA
    inverse=result
    for a,b in reversed(REPLACEMENTS):
        assert inverse.count(b)==1
        inverse=inverse.replace(b,a)
    assert inverse==source
    return result

def frame(p):
    assert set(p)=={"sha256","left","right"} and re.fullmatch("[0-9a-f]{64}",p["sha256"])
    for q in (p["left"],p["right"]):
        assert len(q)==4 and all(type(v) is int and 0<=v<=255 for v in q) and q[3]==255

# These exact old fields are independently observed from immutable R102
# source and the previously authenticated canonical package. The hosted
# old job must reproduce *every* row; a green inverse projection pins all
# independent frame, prior state and encoded-size evidence.
OLD_WEB_ACTUALS = {'healthy-adaptive-flat': {'actual': {'sha256': '9077218cf18c85c18f7f618e9a8a079b2e4ab57312989e960d1938a6a0ed2b7d',
                                      'left': [110, 4, 92, 255],
                                      'right': [125, 61, 124, 255]},
                           'state': 'equal',
                           'error': None,
                           'unchanged': False},
 'healthy-truncated-flat': {'actual': {'sha256': '58306786ed5af9793935d9320e3d0568615e2becd4a4d8798acc2bb9c61a245c',
                                       'left': [123, 88, 255, 255],
                                       'right': [85, 60, 194, 255]},
                            'state': 'denied',
                            'error': 'decoding failed: truncated flat HDR scanline',
                            'unchanged': True},
 'healthy-adaptive-width': {'actual': {'sha256': '58306786ed5af9793935d9320e3d0568615e2becd4a4d8798acc2bb9c61a245c',
                                       'left': [123, 88, 255, 255],
                                       'right': [85, 60, 194, 255]},
                            'state': 'denied',
                            'error': 'decoding failed: HDR scanline width mismatch',
                            'unchanged': True},
 'legacy-silent': {'actual': {'sha256': '23ccc8624870ca7d1e72feff40f1456d3884df21a04142b6e01e2049c2673191',
                              'left': [146, 67, 44, 255],
                              'right': [112, 46, 31, 255]},
                   'state': 'wrong',
                   'error': None,
                   'unchanged': False},
 'legacy-compact': {'actual': {'sha256': '59f0e72d133e2b20047e696e8aaba825ece2f9f11b17fd18f897536943306b3b',
                               'left': [23, 90, 35, 255],
                               'right': [41, 142, 60, 255]},
                    'state': 'error',
                    'error': 'decoding failed: truncated HDR scanline header',
                    'unchanged': True},
 'legacy-256-zero-digit': {'actual': {'sha256': '63aff7b7a1ab3a529c1d2f699323a69550471709d061215d4e4fa967b2ebb2e9',
                                      'left': [63, 202, 88, 255],
                                      'right': [41, 142, 60, 255]},
                           'state': 'error',
                           'error': 'decoding failed: truncated flat HDR scanline',
                           'unchanged': True},
 'legacy-257-reset': {'actual': {'sha256': '63aff7b7a1ab3a529c1d2f699323a69550471709d061215d4e4fa967b2ebb2e9',
                                 'left': [63, 202, 88, 255],
                                 'right': [41, 142, 60, 255]},
                      'state': 'error',
                      'error': 'decoding failed: truncated flat HDR scanline',
                      'unchanged': True},
 'mixed-+': {'actual': {'sha256': 'bf74c609087c419b247d3e659baa502421a878d30875e47e47db415078f9ee2b',
                        'left': [37, 130, 54, 255],
                        'right': [41, 142, 60, 255]},
             'state': 'error',
             'error': 'decoding failed: truncated flat HDR scanline',
             'unchanged': True},
 'mixed--': {'actual': {'sha256': 'bf74c609087c419b247d3e659baa502421a878d30875e47e47db415078f9ee2b',
                        'left': [37, 130, 54, 255],
                        'right': [41, 142, 60, 255]},
             'state': 'error',
             'error': 'decoding failed: truncated flat HDR scanline',
             'unchanged': True},
 'mixed++': {'actual': {'sha256': 'bf74c609087c419b247d3e659baa502421a878d30875e47e47db415078f9ee2b',
                        'left': [37, 130, 54, 255],
                        'right': [41, 142, 60, 255]},
             'state': 'error',
             'error': 'decoding failed: truncated flat HDR scanline',
             'unchanged': True},
 'mixed+-': {'actual': {'sha256': 'bf74c609087c419b247d3e659baa502421a878d30875e47e47db415078f9ee2b',
                        'left': [37, 130, 54, 255],
                        'right': [41, 142, 60, 255]},
             'state': 'error',
             'error': 'decoding failed: truncated flat HDR scanline',
             'unchanged': True},
 'first-repeat': {'actual': {'sha256': 'f16ee0b1c5ec1a76218d9d5fd8dce3d83c6107c0ca61cc958176426b3011261c',
                             'left': [7, 94, 28, 255],
                             'right': [61, 23, 13, 255]},
                  'state': 'accepted',
                  'error': None,
                  'unchanged': False},
 'row-reset': {'actual': {'sha256': '4e8cd123822f1eef75f515b8b2a921a3a0af484e773aad4c1c0eaf0f05133a5c',
                          'left': [69, 5, 2, 255],
                          'right': [103, 61, 34, 255]},
               'state': 'accepted',
               'error': None,
               'unchanged': False},
 'repeat-overrun': {'actual': {'sha256': '46796035bebb7affb451e238d923581fd5a30c62ddd03508f2e1b338d92a0319',
                               'left': [203, 132, 75, 255],
                               'right': [130, 55, 37, 255]},
                    'state': 'accepted',
                    'error': None,
                    'unchanged': False},
 'repeat-high-overrun': {'actual': {'sha256': 'ebff0dce487fdd97e167e2c61dc9c8328154404922b4f6189f6d24c1ac92abf3',
                                    'left': [146, 67, 44, 255],
                                    'right': [112, 46, 31, 255]},
                         'state': 'accepted',
                         'error': None,
                         'unchanged': False},
 'repeat-shift-overflow': {'actual': {'sha256': '05f8eeaf4723bfe5f0a9feb980ae8d62f1142afd5057f8b62df5009c02fcb4f3',
                                      'left': [39, 0, 0, 255],
                                      'right': [10, 2, 1, 255]},
                           'state': 'accepted',
                           'error': None,
                           'unchanged': False}}

def web_guard(mode,stdout,stderr,status):
    old=mode=="old"
    assert status==(1 if old else 0) and stderr==""
    lines=stdout.splitlines()
    assert lines.count("TAP version 13")==lines.count("1..10")==1
    summary={"tests":10,"suites":0,"pass":2 if old else 10,"fail":8 if old else 0,
             "cancelled":0,"skipped":0,"todo":0}
    for k,v in summary.items():
        assert [x for x in lines if x.startswith(f"# {k} ")]==[f"# {k} {v}"]
    titles=[f"{entry}: R103 {title}" for entry in ENTRIES for title in WEB_TITLES]
    assert [x.removeprefix("# Subtest: ") for x in lines if x.startswith("# Subtest: ")]==titles
    results=[(i,*m.groups()) for i,x in enumerate(lines) if (m:=re.fullmatch(r"(ok|not ok) (\d+) - (.+)",x))]
    assert len(results)==10
    for n,(i,tag,num,title) in enumerate(results,1):
        red=old and (n-1)%5!=0
        assert (tag,num,title)==("not ok" if red else "ok",str(n),titles[n-1])
        block=lines[i:results[n][0] if n<len(results) else len(lines)]
        if red:
            for s in ("  failureType: 'testCodeFailure'","  error: 'R103_HDR_REQUIRED'",
                          "  code: 'ERR_ASSERTION'","  name: 'AssertionError'"):
                assert block.count(s)==1,(s,title)
        else:
            assert not any("failureType:" in x for x in block)
    prefix="# R103_HDR_WEB "
    raw=[x.removeprefix(prefix) for x in lines if x.startswith(prefix)]
    assert len(raw)==32 and sum("R103_HDR_WEB" in x for x in lines)==32
    rows=[parsed(r,True) for r in raw];inverse=[]
    for i,(entry,kind) in enumerate((e,k) for e in ENTRIES for k in WEB_KINDS):
        r=rows[i]; assert (r["entry"],r["kind"])==(entry,kind)
        assert type(r["encodedBytes"]) is int and r["encodedBytes"]>0 and type(r["unchanged"]) is bool
        assert set(r)=={"entry","kind","encodedBytes","previous","actual","state","error","unchanged"}|({"desired"} if kind not in NEW_DENIALS and kind not in ("healthy-truncated-flat","healthy-adaptive-width") else set())
        for k in ("previous","actual","desired"):
            if k in r: frame(r[k])
        ref=OLD_WEB_ACTUALS[kind]
        if old or kind.startswith("healthy-"):
            assert all(r[k]==v for k,v in ref.items()),kind
        elif "desired" in r:
            assert r["state"]=="equal" and r["actual"]==r["desired"]!=r["previous"] and r["error"] is None and r["unchanged"] is False
        else:
            assert r["state"]=="denied" and r["actual"]==r["previous"] and r["unchanged"] is True
            assert r["error"]=="decoding failed: "+NEW_DENIALS[kind],kind
        p=dict(r);p.update(ref);inverse.append(literal(p))
    actual=sha("\n".join(raw).encode())
    assert sha("\n".join(inverse).encode())==OLD_WEB_SHA
    if old: assert actual==OLD_WEB_SHA
    assert [dict(r,entry=ENTRIES[1]) for r in rows[:16]]==rows[16:]
    return {"mode":mode,"passed":summary["pass"],"failed":summary["fail"],"markerRows":32,
            "markerSha256":actual,"inverseOldMarkerSha256":OLD_WEB_SHA,"markers":rows}

def native_guard(mode,stdout,stderr,status):
    old=mode=="old"
    assert status==(101 if old else 0)
    lines=stdout.splitlines()
    assert lines.count("running 10 tests")==1
    assert sum(x.startswith("test result: ") for x in lines)==1
    assert any(re.fullmatch(r"test result: "+(r"FAILED\. 3 passed; 7 failed" if old else r"ok\. 10 passed; 0 failed")+r"; 0 ignored; 0 measured; 0 filtered out; finished in [\d.]+s",x) for x in lines)
    groups=[(i,m.group(1)) for i,x in enumerate(lines) if (m:=re.match(r"^test ([a-z0-9_]+) \.\.\. (?:R103_HDR_NATIVE |$)",x))]
    assert [name for i,name in groups]==list(NATIVE_TESTS),groups
    rows=[];raw=[]
    for n,(start,name) in enumerate(groups):
        stop=groups[n+1][0] if n+1<len(groups) else len(lines)
        part=lines[start:stop]
        observed=[(i,m.group(1)) for i,x in enumerate(part) if (m:=re.fullmatch(r"(?:test [a-z0-9_]+ \.\.\. )?R103_HDR_NATIVE (\{.*\})",x))]
        assert len(observed)==len(NATIVE_TESTS[name]),name
        data=[parsed(s) for _,s in observed];raw.extend(s for _,s in observed)
        assert [r["case"] for r in data]==NATIVE_TESTS[name]
        end=[x for x in part[observed[-1][0]+1:] if x in ("ok","FAILED")]
        assert end==["FAILED" if old and name.startswith("legacy_") else "ok"],(name,end)
        rows.extend(data)
    assert len(rows)==26 and sum("R103_HDR_NATIVE" in x for x in lines)==26
    for r in rows:
        k=r["case"]
        if k in SHAPES:
            assert set(r)=={"case","width","height","encodedBytes","expected","desiredBits","actual","actualBits","error"}
            w,h,n,c=SHAPES[k]
            assert len(c)==w*h and (r["width"],r["height"],r["encodedBytes"])==(w,h,expected_file_bytes(w,h,n))
            assert r["expected"]=="equal" and r["desiredBits"]==desired_bits(c)
            wanted=("wrong" if k=="legacy-silent" else "error" if k in NATIVE_OLD_ERRORS else "equal") if old else "equal"
            assert r["actual"]==wanted,k
            if wanted=="error": assert r["actualBits"] is None and r["error"]=="decoding failed: "+NATIVE_OLD_ERRORS[k]
            else:
                assert r["error"] is None and re.fullmatch("[0-9a-f]{16}",r["actualBits"])
                assert (r["actualBits"]==r["desiredBits"])==(wanted=="equal")
        else:
            assert set(r)=={"case","encodedBytes","expected","actual","actualBits","error"}
            w,h,n,wanted,err=NATIVE_DENIALS[k]
            assert r["expected"]==wanted and r["encodedBytes"]==expected_file_bytes(w,h,n)
            if old and k in NEW_DENIALS:
                assert r["actual"]=="accepted" and r["error"] is None and re.fullmatch("[0-9a-f]{16}",r["actualBits"])
            else:
                assert r["actual"]==wanted and r["actualBits"] is None
                assert r["error"]==("decoding failed: " if wanted=="decode" else "asset limit exceeded: ")+err,k
    if old:
        assert stderr.count("R103_HDR_REQUIRED")==7
        got=re.findall(r"thread '([^']+)'[^\n]*panicked at",stderr)
        assert (set(got)=={n for n in NATIVE_TESTS if n.startswith("legacy_")} and len(got)==7),got
    else:
        assert "panicked at" not in stderr and "R103_HDR_REQUIRED" not in stderr
    return {"mode":mode,"passed":3 if old else 10,"failed":7 if old else 0,"markerRows":26,
            "markerSha256":sha("\n".join(raw).encode()),"markers":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="kind",required=True)
    s=sub.add_parser("installed");s.add_argument("source",type=Path);s.add_argument("target",type=Path)
    for k in ("native","web"):
        s=sub.add_parser(k);s.add_argument("mode",choices=["old","green"])
        for f in ("stdout","stderr","exit"):s.add_argument(f,type=Path)
    a=p.parse_args()
    if a.kind=="installed":
        a.target.write_bytes(installed_fixture(a.source.read_bytes()));return
    verify=native_guard if a.kind=="native" else web_guard
    result=verify(a.mode,a.stdout.read_text(),a.stderr.read_text(),int(a.exit.read_text()))
    print(literal(result))

if __name__=="__main__":
    main()
