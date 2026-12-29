#!/usr/bin/env python3
"""Pure verification of one exact independently admitted original old artifact; no native rerun."""
import json, os, runpy, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
O=runpy.run_path(str(HERE/"verify-old.py"))
info=O["info"];strict=O["strict"]
P=strict((HERE/"prior-old.json").read_bytes())
def encoded(x):return(json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def result(root):
    entries=list(root.iterdir())
    assert len(entries)==57 and all(p.is_file()and not p.is_symlink()for p in entries)
    files={p.name:p.read_bytes()for p in entries}
    assert {n:info(b)for n,b in files.items()}==P["members"]
    origin=P["origin"]
    assert origin["scopeJobConclusion"]=="success"and origin["wholeOldWorkflowConclusion"]=="failure"and origin["wholeFailureNotWaived"]is True
    prev=os.environ.get("GITHUB_SHA")
    try:
        os.environ["GITHUB_SHA"]=origin["helper"]
        receipt=O["manifest"](root)
    finally:
        if prev is None:os.environ.pop("GITHUB_SHA",None)
        else:os.environ["GITHUB_SHA"]=prev
    assert receipt==P["manifest"]
    scope=strict(files["verify.log"])
    assert scope["actualRuntimeRed"]==36 and scope["actualHealthy"]==10 and scope["actualRawRows"]==114 and scope["actualRetained"]==52 and scope["retainedR89Rows"]==48 and scope["retainedR88Rows"]==36 and scope["actualNativeRuntime"]is True
    assert scope["source"]["helper"]==origin["helper"]and scope["source"]["helperTree"]==origin["helperTree"]and scope["source"]["canonical"]==origin["canonical"]and scope["source"]["canonicalTree"]==origin["canonicalTree"]
    out=dict(classification="exact_independently_admitted_r90_old_original_pure_replay",origin=origin,manifest=receipt,all57MemberDigests=info(encoded(P["members"])),oldScope=scope,oldRuntimeRerun=False)
    assert info(encoded(out))==P["priorResult"]
    return out
if __name__=="__main__":
    assert len(sys.argv)==2
    sys.stdout.buffer.write(encoded(result(Path(sys.argv[1]))))
