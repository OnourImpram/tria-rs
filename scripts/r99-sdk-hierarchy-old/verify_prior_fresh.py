#!/usr/bin/env python3
"""Exact admitted MAIN ordinary canonical archive/report, adopted once; no new pack or build."""
import hashlib,io,json,tarfile,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(x,m):
    if not x:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
ARCHIVE="npm/tria-rs-web-1.0.0.tgz"
REPORT="npm/web-package-report.json"
def verify(r,prior):
    r=Path(r).resolve();prior=Path(prior).resolve();p=L((r/"scripts/r99-sdk-hierarchy-old/prior-r98-main-pins.json").read_bytes());base=p["origin"]["source"]
    need(p["schema"]=="tria-r99-exact-accepted-r98-main-canonical-scope-v1" and p["origin"]=={"artifact": {"bytes": 32637098, "sha256": "ae9ce7dc829448a280893f241d9db40a6361c84ec87cd8406f32c21d937159d8"}, "artifactId": 18223163245, "conclusion": "success", "diagnosticsDirectoryMembers": 281, "job": 163110470444, "log": {"bytes": 6858363, "sha256": "a983188e160e51c8cfaa94b93f7473396dfd221923190b0931abebed63ce35ae"}, "run": 52704164305, "source": "e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6", "tree": "acf18318eb029c753c62fce635bb7348dee7d4f6"}, "exact accepted prior actual MAIN identity")
    need(p["independentReceipt"]=={"bytes": 73778, "sha256": "0949b07be469cdb7a44a466662721450c3c0a3324c6b15a7cfec799726b6b987"} and p["priorCorrectedWebV3"]=={"bytes": 187375, "sha256": "2b8cb45f5a3f313de9f100034e199491be0c93c1be100af986f472a1f2ca8378"}, "exact two independently admitted scope seals")
    need(git(r,"rev-parse",base+"^{tree}").decode().strip()==p["origin"]["tree"],"exact direct accepted tree")
    # Provider original ZIP was physically audited previously; the action supplies the expanded
    # original directory. Inventory count is complete; only two Web members are read here.
    names=[]
    for f in sorted(prior.rglob("*")):
        need(not f.is_symlink(),"safe expanded prior directory")
        if f.is_file():names.append(f.relative_to(prior).as_posix())
    need(len(names)==len({n.casefold()for n in names})==281 and ARCHIVE in names and REPORT in names,"complete expanded prior directory count")
    v={n:(prior/n).read_bytes()for n in (ARCHIVE,REPORT)}
    need({n:M(b)for n,b in v.items()}==p["diagnosticsSelectedMembers"]=={"npm/tria-rs-web-1.0.0.tgz": {"bytes": 3406781, "sha256": "a7b73d8149cf90f6aa788e67f5260e0a51298492441ff1c0960755af26f00e2f"}, "npm/web-package-report.json": {"bytes": 3435455, "sha256": "23897674910b76125a8f3140c8581a458fb374bced7eddaae73e4a61e8d185f5"}}, "exact physically read canonical two members")
    report=L(v[REPORT]);need(report["toolchain"]==dict(node="v24.22.3",npm="11.19.1",typescript="Version 6.0.2") and report["name"]=="@tria-rs/web" and report["version"]=="1.0.0","actual prior canonical tools/package")
    pm={};payload={}
    with tarfile.open(fileobj=io.BytesIO(v[ARCHIVE]),mode="r:gz")as t:
        for f in t:
            n=f.name.removeprefix("package/")
            need(f.isfile() and f.name.startswith("package/") and all(x not in ("",".","..")for x in n.split("/")) and chr(92) not in n and n not in pm and n.casefold() not in {x.casefold()for x in pm},"safe distinct canonical member")
            b=t.extractfile(f).read();need(len(b)==f.size and M(b)==p["packageFiles"][n],"literal canonical bytes "+n);pm[n]=M(b);payload[n]=b
            if not n.startswith("dist/"):
                n0="packages/tria-web/"+n;need(b==git(r,"show",base+":"+n0)==(r/n0).read_bytes(),"literal accepted and test-only current package "+n)
    need(len(pm)==70 and pm==p["packageFiles"] and H(C(pm))==p["canonicalPackageMapSha256"] and len(report["files"])==70 and {x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in report["files"]}==pm and sum(x["bytes"]for x in pm.values())==report["unpackedBytes"],"all70 archive/report exact")
    w={k:x for k,x in report.items()if k.endswith("Witness")};types={k:x["types"]for k,x in w.items()if "types"in x}
    need(len(w)==80 and len(types)==68 and {k:H(C(x))for k,x in w.items()}==p["witnesses"] and types==p["strictTypes"] and all(x["resolutions"]==["Bundler","NodeNext"]for x in types.values()),"all previous actual canonical witnesses/strict includes both modes")
    ee=dict(scope="Actual pinned TypeScript source emission before isolated canonical npm pack",compiler="Version 6.0.2",sourceHashes={n:H(b)for n,b in sorted(payload.items())if n.startswith("src/")},outputHashes={n:H(b)for n,b in sorted(payload.items())if n.startswith("dist/")})
    need(ee==p["emission"] and M((json.dumps(ee,indent=2)+"\n").encode())==p["emissionRaw"] and len(ee["sourceHashes"])==10 and len(ee["outputHashes"])==30,"exact prior emission digest reconstructed from original actual canonical files, not new tsc")
    need(len(p["directWebInputs"])==425 and len(p["directWebOutputs"])==11,"complete previously admitted compiler maps")
    for n,h in p["directWebInputs"].items():need(H(git(r,"show",base+":"+n))==h,"exact accepted prior compiler input "+n)
    for n,h in p["directWebOutputs"].items():need(H(git(r,"show",base+":"+n))==h==H((r/n).read_bytes()),"exact accepted and still tracked current compiler output "+n)
    need(p["counts"]=={"sdkTests": 963, "installedTests": 595, "installedTapBlocks": 78, "strictTypeFixtures": 68, "witnesses": 80, "rawMarkerGroups": 67, "compilerInputs": 425, "compilerOutputs": 11, "stampRows": 436, "emitted": 30} and p["originalHistoricalWholeFailureRetained"] is True and p["priorV1V2WholeFailuresRetained"] is True and p["priorActualGpuStrictCarry"] is True, "prior ordinary admitted scope; original R98 V1 and V2 failures retained with actual V3 success")
    return dict(acceptedMainCanonicalIdentityExact=True,priorMain=p["origin"],priorRawMembers=2,diagnosticsDirectoryMembers=len(names),priorSelectedMembers=p["diagnosticsSelectedMembers"],priorArchive=M(v[ARCHIVE]),priorReport=M(v[REPORT]),priorPackageArchivePath=ARCHIVE,priorReportPath=REPORT,priorPackageFiles=pm,priorCounts=p["counts"],priorCompilerMapSha256=H(C(p["directWebInputs"])),priorCompilerOutputMapSha256=H(C(p["directWebOutputs"])),priorEmission=p["emissionRaw"],priorCanonicalStrictTypeFixtures=len(types),priorCanonicalWitnesses=len(w),priorOrdinaryActualComplete=True,priorHistoricalWholeFailureRetained=True,priorCorrectedWebV3=p["priorCorrectedWebV3"],priorV1V2WholeFailuresRetained=True,priorActualGpuStrictCarry=True,priorOldHistoricalOriginalPartial=p["oldHistoricalOriginalPartial"],noPriorStandaloneEmissionReread=True,noFreshPriorWebBuild=True,noPriorPack=True)
