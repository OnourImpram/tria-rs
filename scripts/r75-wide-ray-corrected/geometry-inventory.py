#!/usr/bin/env python3
"""Exact package-qualified geometry target inventory from genuine native Cargo logs."""
import argparse
import hashlib
import json
import pathlib
import re
import zipfile
H=lambda b:hashlib.sha256(b).hexdigest()
PRIOR_SHA="41d8c49cc4faa9cb7aae6319a31242f3d8c5ae67972fd2fb950b954331f15f82"
PRIOR_RECEIPT="72c097ff9bad4ae72d16866ec45556c9ce3589a59a00ed961e1b65d9442d273b"
HEADER=re.compile(r"^\s*(?:Running (?P<src>.+?) \((?P<exe>[^\n]+)\)|Doc-tests (?P<doc>\S+))\s*$",re.M)
RESULT=re.compile(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$",re.M)
def parse(raw,focused=False):
    s=raw.decode();heads=list(HEADER.finditer(s));results=list(RESULT.finditer(s))
    assert heads
    if focused:
        assert len(heads)==len(results)==len(re.findall(r"(?m)^test result:",s))
    out=[]
    for i,h in enumerate(heads):
        if h["doc"]:
            if focused:assert h["doc"]=="tria_geometry"
            if h["doc"]!="tria_geometry":continue
            src="Doc-tests tria_geometry"
        else:
            exe=h["exe"].replace("\\","/")
            if not focused and not re.search(r"/build/tria-geometry/[^/]+/out/",exe):continue
            src=h["src"].replace("\\","/")
            assert src.startswith(("unittests src/","tests/")),src
        block=s[h.end():heads[i+1].start() if i+1<len(heads) else len(s)]
        sums=list(RESULT.finditer(block));assert len(sums)==1,(src,len(sums))
        m=sums[0];passed,failed,ignored,measured,filtered=map(int,m.groups()[1:])
        assert m[1]=="ok" and failed==measured==filtered==0
        seg=block[:m.start()]
        names=re.findall(r"(?m)^test (.+?) \.\.\. (ok|ignored|FAILED)(?:[^\n]*)$",seg)
        assert len(names)==len(set(names))==passed+ignored
        assert sum(v=="ok" for _,v in names)==passed and sum(v=="ignored" for _,v in names)==ignored
        assert re.findall(r"(?m)^running (\d+) tests?\s*$",seg)==[str(passed+ignored)]
        out.append({"source":src,"passed":passed,"failed":failed,"ignored":ignored,"measured":measured,"filtered":filtered,"named":sorted(map(list,names))})
    assert len({g["source"] for g in out})==len(out) and out
    return sorted(out,key=lambda g:g["source"])
def totals(groups):return (sum(g["passed"] for g in groups),sum(g["failed"] for g in groups),sum(g["ignored"] for g in groups),len(groups))
def canonical(groups):return H("\n".join(json.dumps(g,sort_keys=True,separators=(",",":")) for g in sorted(groups,key=lambda x:x["source"])).encode())
def prior(path):
    raw=path.read_bytes();assert len(raw)==98063 and H(raw)==PRIOR_SHA
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==17
        rows={n:z.read(n) for n in z.namelist()};manifest=json.loads(rows["manifest.json"])
        assert len(manifest)==16 and set(manifest)==set(rows)-{"manifest.json"} and all(v=={"bytes":len(rows[n]),"sha256":H(rows[n])} for n,v in manifest.items())
        assert H(rows["receipt.json"])==PRIOR_RECEIPT
    out={"artifact":17938590145,"run":52014047244,"original_sha256":PRIOR_SHA,"receipt_sha256":PRIOR_RECEIPT,"profiles":{}}
    for ph in ("debug","release"):
        a=parse(rows[ph+".log"]);assert totals(a)==(178,0,0,29)
        out["profiles"][ph]={"raw_sha256":H(rows[ph+".log"]),"canonical_sha256":canonical(a),"groups":a}
    assert out["profiles"]["debug"]["groups"]==out["profiles"]["release"]["groups"]
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--prior",type=pathlib.Path,required=True);p.add_argument("--out",type=pathlib.Path,required=True);a=p.parse_args()
    a.out.write_text(json.dumps(prior(a.prior),sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
