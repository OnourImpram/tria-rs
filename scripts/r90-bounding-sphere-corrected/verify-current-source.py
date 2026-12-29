#!/usr/bin/env python3
"""Exact accepted/canonical/preformat/normalized focused source closure; no product execution."""
import json,os,runpy,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
O=runpy.run_path(str(HERE/"verify-old-source.py"));P=json.loads((HERE/"current-pins.json").read_bytes()); S=O["PINS"]
info=O["info"];git=O["git"];text=O["text"];commit=O["commit"];snap=O["snap"];blob=O["blob"]
def verify(repo):
    assert P["status"]=="bound_exact_actual_formatter_normalized", "unbound helper cannot claim actual"
    base,bt,c,ct,o,ot,p,pt,n,nt=(P[k]for k in ("acceptedBase","acceptedBaseTree","canonical","canonicalTree","oldHelper","oldHelperTree","preformat","preformatTree","normalized","normalizedTree"))
    assert (base,bt,c,ct)==tuple(S[k]for k in ("acceptedBase","acceptedBaseTree","canonical","canonicalTree"))
    assert P["oldFocusedClosure"]==S["projectedCanonicalClosure"]
    old=O["preflight"](repo);assert old==snap(repo,c)
    commit(repo,base,bt);commit(repo,c,ct,base);commit(repo,o,ot,c);commit(repo,p,pt,c);commit(repo,n,nt,p)
    assert snap(repo,o)==old and snap(repo,p)==P["preformatSnapshot"] and snap(repo,n)==P["normalizedSnapshot"]
    assert P["preformatSnapshot"]["files"]["crates/tria-math/src/curve.rs"]==P["productCurve"]
    a,b,d=(v["files"]for v in (old,P["preformatSnapshot"],P["normalizedSnapshot"]))
    assert set(a)==set(b)==set(d)and len(a)==41
    assert {k for k in a if a[k]!=b[k]}==set(P["focusedProductDelta"])<=set(P["allowedFocusedProductPaths"])and "crates/tria-math/src/curve.rs"in P["focusedProductDelta"]
    assert {k for k in b if b[k]!=d[k]}==set(P["focusedFormatterDelta"])<=set(P["allowedFocusedFormattingPaths"])
    f=S["fixture"]["path"];assert b[f]==a[f] and P["currentFixture"]==d[f]
    assert P["formatterReceipt"] and P["formatterRows"] and all(re.fullmatch("[a-f0-9]{64}",P[k]["sha256"]) for k in ("formatterReceipt","formatterRows"))
    h=text(repo,"rev-parse","HEAD");ht=text(repo,"rev-parse","HEAD^{tree}");assert h==os.environ["GITHUB_SHA"];commit(repo,h,ht,n)
    assert not git(repo,"status","--porcelain","--untracked-files=no") and snap(repo,h)==P["normalizedSnapshot"]
    for k,v in d.items():
        q=repo/k;b0=git(repo,"show",n+":"+k);assert q.is_file()and not q.is_symlink() and q.read_bytes()==b0==git(repo,"show",h+":"+k) and {**info(b0),"mode":v["mode"],"git_blob":blob(b0)}==v
    return dict(classification="actual_corrected_exact_focused_source",actualHostedSource=True,helper=h,helperTree=ht,**P)
if __name__=="__main__":
    assert len(sys.argv)==1
    print(json.dumps(verify(Path.cwd()),sort_keys=True,indent=2))
