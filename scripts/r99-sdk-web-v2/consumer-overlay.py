#!/usr/bin/env python3
"""One proof-only canonical consumer execution, immutable product script, exact inverse."""
import argparse,hashlib,json,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
ORIGINAL=dict(bytes=254450,sha256="f1f18528bdee70d1162402ca5a0d5be84d7f20ef7285a26b1b5e0c735cfae97d")
FUNCTION=dict(bytes=3282,sha256="1403d1096b76fe49a99a1d3e2cd53b2d32d4dea1c136348ff06ae0eaa00b13c9")
ANCHOR=b"def static_branch_glb_spec_projection(stdout, titles):\n"
HOOK_ANCHOR=b'        package_report["hierarchySnapshotWitness"]["types"]=packed_types["r99-hierarchy-snapshot.types.ts"]\n'
HOOK=b'        package_report["hierarchyTranslationConsistencyWitness"]=check_packed_hierarchy_translation_consistency(stage,consumer)\n'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def project(raw,fn):
    need(M(raw)==ORIGINAL and M(fn)==FUNCTION,"exact immutable original canonical consumer and proof-only function")
    need(raw.count(ANCHOR)==raw.count(HOOK_ANCHOR)==1 and fn.count(b"def check_packed_hierarchy_translation_consistency(")==1 and b"hierarchyTranslationConsistencyWitness"not in raw and HOOK not in raw,"sole exact two proof-only insertions")
    out=raw.replace(ANCHOR,fn+ANCHOR,1).replace(HOOK_ANCHOR,HOOK_ANCHOR+HOOK,1)
    need(out.count(fn+ANCHOR)==out.count(HOOK_ANCHOR+HOOK)==1 and out.replace(HOOK_ANCHOR+HOOK,HOOK_ANCHOR,1).replace(fn+ANCHOR,ANCHOR,1)==raw,"full exact inverse to unchanged product canonical consumer")
    compile(out,"<explicit proof-only canonical overlay>","exec")
    return out
def main():
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);a.add_argument("--evidence",type=Path,required=True);a=a.parse_args()
    out=a.out.resolve();e=a.evidence.resolve();need(Path.cwd().resolve()==ROOT and out.name=="npm"and e.name=="npm-overlay"and out.parent==e.parent==ROOT/"dist/r99-combined-fresh-web-v2"and not e.exists()and not out.exists(),"sole isolated current canonical consumer output")
    orig=ROOT/"scripts/npm_consumer.py";raw=orig.read_bytes();fn=(HERE/"supplemental-witness.py.txt").read_bytes();x=project(raw,fn);e.mkdir(parents=True)
    overlay=e/"consumer.overlay.py";overlay.write_bytes(x)
    completed=False;status=1
    try:
        sys.path.insert(0,str(orig.parent))
        sys.argv=[str(orig),"--out",str(out)]
        exec(compile(x,str(overlay),"exec"),{"__name__":"__main__","__file__":str(orig),"__package__":None,"__cached__":None})
        completed=True;status=0
    except SystemExit as exc:
        status=exc.code if isinstance(exc.code,int) else (0 if exc.code is None else 1)
        completed=status==0
        raise
    finally:
        unchanged=orig.read_bytes()==raw
        receipt=dict(original=ORIGINAL,function=FUNCTION,hook=M(HOOK),overlay=M(x),literalInsertions=2,
            inverseExact=True,originalTrackedUnchanged=unchanged,oneCanonicalConsumerInvocation=True,
            supplementalPlacement="after original hierarchy eight, before branch eight",
            actualCompleted=completed,consumerReturnCode=status)
        (e/"overlay-receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
        need(unchanged and overlay.read_bytes()==x,"original product script and proof-only overlay remain literal")
if __name__=="__main__":main()
