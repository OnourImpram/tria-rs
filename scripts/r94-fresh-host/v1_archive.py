#!/usr/bin/env python3
"""Exact failed V1 actual expanded original and scoped strict carry, no prior rebuild."""
import hashlib,json,os,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
R="dist/r94-combined-fresh-web/"
def prior_map(here):
    b=(here/"prior-r94-fresh-v1-partial-independent.json").read_bytes()
    need(M(b)==dict(bytes=610645,sha256="ae87e011f26ff6c3f1f5ed089b24bd5e503d9551b32d3ef9662e3cf00edf0d2d"),"exact independently admitted V1 failed shared actual receipt")
    v=L(b);o=v["origin"];s=v["actualScope"]
    need(v["allActualAvailableEvidenceExact"]and not v["wholeCurrentProviderSuccess"]and v["globalStrictAbsent"]and v["actualNewWebBuild"]and v["actualNewCanonicalPack"]and not v["actualSourceSdkWholePass"]and v["crc"]==56 and len(v["members"])==56 and len(v["generated"])==10 and len(v["packageFiles"])==70 and len(v["witnesses"])==72 and len(v["strictTypes"])==60 and len(v["rawMarkerGroups"])==58 and len(v["lessons"])==9,"actual source failure and genuine prior build/pack/markers, not full success")
    need(o==dict(run=52544644691,job=162571055644,artifactId=18156010036,attempt=1,helper="8df185ea4204d18843762394486e2ca5784a3dd4",helperTree="f24696574c1403f57ccb4617ec4c9e389a0052d2",artifact=dict(bytes=6717584,sha256="fbfd289d2bc0df4e2e105fefb9f1e88744229521b143c09f1408a294fb7f040e"),log=dict(bytes=4151437,sha256="1b49120a81d7ca2edb183d0cb2288fe5316af5bda48ab348bc9f15b13060df6a"),conclusion="failure"),"exact original failed provider identity")
    need([s[k]for k in ("sourceExit","sourceTeeExit","sourceTests","sourcePassed","sourceFailed","canonicalPackExit","actualSdkFocusedSourceStrictExecuted","actualPlyFocusedSourceStrictExecuted")]==[1,0,899,898,1,0,0,0]and s["failureName"]=="the published types have a comment everywhere and no any"and s["missingPublishedDeclarationComments"]==["types.d.ts:     readonly materialId: MaterialId;","types.d.ts:     readonly slots: readonly TextureMaterialSlot[];"]and s["canonicalPackAll531Passed"]and s["canonicalInstalledStrict60BothModes"]and not s["actualSdkObserverExecuted"]and s["actualPlyObserverFailedBeforeStrict"]and not s["actualGlobalStrictExecuted"],"literal failed V1 actual and absent owner scopes")
    return v
def expanded(here,source):
    v=prior_map(here);d={}
    for p in sorted(source.rglob("*")):
        need(not p.is_symlink(),"unsafe V1 original raw member")
        if p.is_file():d[p.relative_to(source).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d})==56 and {n:M(b)for n,b in d.items()}==v["members"],"all56 exact previous failed V1 expanded original")
    A=lambda n:d[R+n]
    need(A("sdk.exit")==b"1\n"and A("sdk-tee.exit")==b"0\n"and all(A(n+".exit")==A(n+"-tee.exit")==b"0\n"for n in ("build","verify","tsc","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","gpu-clippy","standalone-fmt","standalone-clippy")),"literal previous actual source failure and strict GPU/WASM/build/pack success")
    need(R+"strict-receipt.json"not in d and not any(n.startswith(R+"texture-material-uses/")for n in d)and L(A("ply-edge-export/failure.json"))==v["actualPlyPartial"]["failure"]and M(A("ply-edge-export/manifest.json"))==v["actualPlyPartial"]["manifest"]and M(A("ply-edge-export/failure-traceback.txt"))==v["actualPlyPartial"]["traceback"],"exact previous partial PLY and missing SDK/global receipts")
    need(M(A("npm/tria-rs-web-1.0.0.tgz"))==v["archive"]and M(A("npm/web-package-report.json"))==v["report"]and M(A("sdk-emission.json"))==v["emission"]and L(d["packages/tria-web/wasm/BUILD_BINDING.json"])==v["binding"]and all(M(d[n])==p for n,p in v["generated"].items()),"all actual previous producer raw/package/generated exact")
    report=L(A("npm/web-package-report.json"));need({k:H(C(x))for k,x in report.items()if k.endswith("Witness")}==v["witnesses"]and {x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in report["files"]}==v["packageFiles"],"all72 previous actual packed witnesses and 70 literal package rows")
    return v,d
def carry_value(here,v,d,pins,head):
    source=pins["v2Recovery"]
    need(source["fixtureOnly"]["after"]["sha256"]=="3c02231ea663f9edd0304b122bc65365fe66c8543428d9f114c3baa4490833a2"and source["docOnly"]["after"]["sha256"]=="1620e4bdad92b8856fcf1893301ac98fb6da8e0ce1afa4c1c3421b3b9c028212"and source["gpuStrictSourceUnchanged"],"exact approved V2 repairs outside GPU strict inputs")
    return dict(schema="tria-r94-corrected-v2-prior-shared-v1-carry",allExact=True,currentHelper=head,currentSource=pins["chain"][0],priorOrigin=v["origin"],independentPriorReceipt=M((here/"prior-r94-fresh-v1-partial-independent.json").read_bytes()),all56PriorExpandedRawExact=True,priorCompressedOriginalPinHistoricallyVerified=True,originalV1WholeFailureRetained=True,priorActualSourcePassed=898,priorActualSourceTotal=899,priorSourceFailure=v["actualScope"]["failureName"],priorExactMissingDocFields=v["actualScope"]["missingPublishedDeclarationComments"],priorActualCanonicalPackSuccess=True,priorNoFocusedOwnerSourceStrict=True,priorNoGlobalStrictReceipt=True,priorGpuStrictFiles={n:M(d[R+n])for n in ("gpu-clippy.log","gpu-clippy.exit","gpu-clippy-tee.exit")},gpuStrictSourceClosure=pins["gpuStrictClosure"],newGpuStrictRun=False,priorGpuStrictActualReused=True,priorR93ActualOriginalVerificationCarriedFromV1=True,noRepeatedR93PriorDownload=True)
