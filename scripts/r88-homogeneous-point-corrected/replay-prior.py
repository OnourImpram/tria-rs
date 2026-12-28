#!/usr/bin/env python3
"""Pure replay of complete already independently admitted R88 old artifact; no old runtime."""
import contextlib,hashlib,io,json,re,runpy,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
def M(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def strict(raw):
 def pairs(xs):
  d={}
  for k,v in xs:
   assert k not in d,k;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def prior(root):
 root=Path(root)
 b=(HERE/"prior-independent.json").read_bytes()
 assert M(b)==dict(bytes=98618,sha256="48afa6af8b7a88dcc4dcbb7c6f924846c081ee09b2864b0489365de52f16967b")
 p=strict(b)
 assert p["allExact"] and p["all83ManifestRowsExact"] and p["allOwnerActualReceiptFieldsExact"] and p["runtimeRed12"] is True and p["healthy4"] is True and p["retained32"] is True and p["actualProfileRaw36"] is True
 assert p["provenance"]["run"]==52366770775 and p["provenance"]["helper"]=="246c56639c9040018415219f203e41f2070e6739"
 expected=p["all84RawMembers"]
 entries={x.relative_to(root).as_posix():M(x.read_bytes())for x in root.rglob("*")if x.is_file()and not x.is_symlink()}
 assert all(not x.is_symlink() for x in root.rglob("*"))and len(entries)==84 and entries==expected
 manifest={}
 for l in (root/"SHA256SUMS").read_text().splitlines():
  h,n=l.split("  ",1);n=n.removeprefix("./");assert n not in manifest and re.fullmatch("[0-9a-f]{64}",h);manifest[n]=h
 assert len(manifest)==83 and manifest=={n:v["sha256"]for n,v in entries.items()if n!="SHA256SUMS"}
 old=runpy.run_path(str(HERE/"old-verify.py"))
 out=io.StringIO()
 with contextlib.redirect_stdout(out):old["main"](str(root))
 replay=out.getvalue().encode();assert replay==(root/"verify.log").read_bytes()and strict(replay)==p["proof"]
 return p,dict(classification="exact_previous_actual_84_member_replay",independentReceipt=M(b),all84MembersLiteral=True,all83ManifestRowsExact=True,oldVerifierLiteralReplay=M(replay),oldRuntimeReexecuted=False,provenance=p["provenance"],priorRuntimeRed=12,priorHealthy=4,priorRetained=32,priorRawRows=36)
if __name__=="__main__":
 print(json.dumps(prior(sys.argv[1])[1],sort_keys=True,indent=2))
