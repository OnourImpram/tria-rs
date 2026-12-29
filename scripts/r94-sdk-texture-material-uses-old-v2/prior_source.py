#!/usr/bin/env python3
"""Verify independently admitted exact V1 partial original source, do not re-observe it."""
from common import *
from tap_transport import receipt as tap_receipt
def verify_prior_source(r,v,p,q):
    here=r/"scripts/r94-sdk-texture-material-uses-old-v2";b=(here/"prior-v1-partial-independent.json").read_bytes()
    need(M(b)==p["priorV1PartialIndependent"]==dict(bytes=213369,sha256="e759393dc004561c2588ed254a35f4219292df2b38ba044ff51d394cfb17d7c1"),"exact admitted independent V1 partial receipt")
    j=load(b);old=j["node"];need(j["run"]==52535583091 and j["helper"]=="2ed0851f086b6244fce3dbefab9ddbe9a65bbe33" and j["helperTree"]=="ad44865967da05d7140455ae8ad9968d3deb127c" and j["canonical"]==p["canonicalV1"] and j["canonicalTree"]==p["canonicalV1Tree"] and not j["wholeSdkCompleteOldProof"] and j["originalNativeAndNodeFailureRetained"],"exact V1 archived source and whole failure retained")
    f=files(v);need(len(f)==26 and {n:M(b)for n,b in f.items()}==old["members"] and old["original"]==dict(bytes=43533,sha256="68b7dde8f77ad20c18448aa58a68b6cd5b03ee0ad935886c99f904f65eefcd76"),"all26 original V1 expanded artifact bytes exact")
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"} and M(f["source-pin.json"])==old["sourcePin"]==p["priorV1NodeSourcePin"] and load(f["summary.json"])==old["summary"] and old["summary"]["classification"]=="inconclusive","exact V1 archived partial source/manifest")
    orig=load(f["source-pin.json"]);need(orig["head"]==j["helper"]and orig["tree"]==j["helperTree"]and orig["canonical"]==p["canonicalV1"]and orig["acceptedMain"]==p["acceptedMain"],"V1 native/Node actual provenance")
    for n in ("packages/tria-web/test/r94-texture-material-uses.test.mjs","packages/tria-web/test/r94-texture-material-uses.types.ts","scripts/verify-r94-texture-material-uses.py"):
        z=(r/n).read_bytes();need(M(z)==orig["fixtures"][n]==p["fixtures"][n]and z==direct(r,p["canonicalV1"],n)==direct(r,p["canonical"],n),"literal same source fixture/guard V1 to V2 "+n)
    need(load(f["prior-package.json"])==q and load(f["installed-before.json"])==q["priorPackageFiles"] and old["actualInstalledTests"]==0 and old["actualStrictChecks"]==0 and old["sourceActualComplete"] and old["originalWholeScopeFailure"],"exact prior V1 package / actual missing installed and strict")
    need(int(f["source.exit"])==1 and f["source.stderr"]==b""and load(f["source.command.json"])==old["rawSourceCommand"],"actual V1 old source raw command/exit")
    r0=tap_receipt(guard(r),f["source.stdout"],int(f["source.exit"]),"red")
    need(r0==old["sourceScopedGuard"] and r0["positive"]==2 and r0["guardedRed"]==6,"all eight actual V1 source raw rows through exact scoped transport; no source rerun")
    origin=dict(priorRun=j["run"],priorJob=162539901353,priorArtifactId=18150756387,priorOriginal=old["original"],priorManifest=old["manifest"],priorIndependentReceipt=M(b),priorCanonical=p["canonicalV1"],currentCanonical=p["canonical"],priorWholeConclusion="failure",actualPriorSourceOnly=True,newSourceRuntime=False,priorInstalledAndStrictMissing=True,priorRawSource=M(f["source.stdout"]),priorSourcePin=old["sourcePin"],all26ExpandedOriginalMembersExact=True)
    return r0,origin,{n:f["source."+n]for n in ("stdout","stderr","exit","command.json")}
