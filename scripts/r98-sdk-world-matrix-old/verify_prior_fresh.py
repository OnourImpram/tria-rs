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
    r=Path(r).resolve();prior=Path(prior).resolve();p=L((r/"scripts/r98-sdk-world-matrix-old/prior-r97-main-pins.json").read_bytes());base=p["origin"]["source"]
    need(p["schema"]=="tria-r98-exact-accepted-r97-main-canonical-scope-v1" and p["origin"]=={'artifact': {'bytes': 32574184, 'sha256': '21ac673ccbcb0876745930ae9a546d3c1f5f03e5585b8becc7bdc811a124624a'}, 'artifactId': 18207914367, 'conclusion': 'success', 'diagnosticsDirectoryMembers': 281, 'job': 162998955688, 'log': {'bytes': 6628130, 'sha256': 'a8c3bb34e8b6f11049b0df7cd8e0fb29b0d03205e5307f31cfe33ad0d6af3dd8'}, 'run': 52670077497, 'source': '461e4883af1b18bb211d16abf94818899ffabd11', 'tree': 'c61b7de3ba830896114483296b9b1de8b1bd1b1b'}, "exact accepted prior actual MAIN identity")
    need(p["independentReceipt"]==dict(bytes=70707,sha256="d11f978e985fe489f817a9bbd336c86ab5da1f1e9cc50ed753b8256acae14005") and p["independentMemberMap"]==dict(bytes=233684,sha256="a112d8d6440608725efffdef58cf4429b307ec1da6c40d9aea586f15c1adaaf9"),"exact prior independent scope seals")
    need(git(r,"rev-parse",base+"^{tree}").decode().strip()==p["origin"]["tree"],"exact direct accepted tree")
    # Provider original ZIP was physically audited previously; the action supplies the expanded
    # original directory. Inventory count is complete; only two Web members are read here.
    names=[]
    for f in sorted(prior.rglob("*")):
        need(not f.is_symlink(),"safe expanded prior directory")
        if f.is_file():names.append(f.relative_to(prior).as_posix())
    need(len(names)==len({n.casefold()for n in names})==281 and ARCHIVE in names and REPORT in names,"complete expanded prior directory count")
    v={n:(prior/n).read_bytes()for n in (ARCHIVE,REPORT)}
    need({n:M(b)for n,b in v.items()}==p["diagnosticsSelectedMembers"]=={ARCHIVE:dict(bytes=3395130,sha256="2918158ee07b14903a2d4ee8f33cd83ae644fba087186acc209daf998fd2a600"),REPORT:dict(bytes=3246348,sha256="0fad20355a76cb4e094d7d71a7486775f0b31d2d898e7ec433e29a46118574af")},"exact physically read canonical two members")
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
    need(len(w)==78 and len(types)==66 and {k:H(C(x))for k,x in w.items()}==p["witnesses"] and types==p["strictTypes"] and all(x["resolutions"]==["Bundler","NodeNext"]for x in types.values()),"all previous actual canonical witnesses/strict includes both modes")
    ee=dict(scope="Actual pinned TypeScript source emission before isolated canonical npm pack",compiler="Version 6.0.2",sourceHashes={n:H(b)for n,b in sorted(payload.items())if n.startswith("src/")},outputHashes={n:H(b)for n,b in sorted(payload.items())if n.startswith("dist/")})
    need(ee==p["emission"] and M((json.dumps(ee,indent=2)+"\n").encode())==p["emissionRaw"] and len(ee["sourceHashes"])==10 and len(ee["outputHashes"])==30,"exact prior emission digest reconstructed from original actual canonical files, not new tsc")
    need(len(p["directWebInputs"])==413 and len(p["directWebOutputs"])==11,"complete previously admitted compiler maps")
    for n,h in p["directWebInputs"].items():need(H(git(r,"show",base+":"+n))==h,"exact accepted prior compiler input "+n)
    for n,h in p["directWebOutputs"].items():need(H(git(r,"show",base+":"+n))==h==H((r/n).read_bytes()),"exact accepted and still tracked current compiler output "+n)
    need(p["counts"]==dict(sdkTests=947,installedTests=579,installedTapBlocks=76,strictTypeFixtures=66,witnesses=78,rawMarkerGroups=64,compilerInputs=413,compilerOutputs=11,stampRows=424,emitted=30) and p["originalHistoricalWholeFailureRetained"] is True,"prior ordinary admitted scope and historical original failure retained")
    return dict(acceptedMainCanonicalIdentityExact=True,priorMain=p["origin"],priorRawMembers=2,diagnosticsDirectoryMembers=len(names),priorSelectedMembers=p["diagnosticsSelectedMembers"],priorArchive=M(v[ARCHIVE]),priorReport=M(v[REPORT]),priorPackageArchivePath=ARCHIVE,priorReportPath=REPORT,priorPackageFiles=pm,priorCounts=p["counts"],priorCompilerMapSha256=H(C(p["directWebInputs"])),priorCompilerOutputMapSha256=H(C(p["directWebOutputs"])),priorEmission=p["emissionRaw"],priorCanonicalStrictTypeFixtures=len(types),priorCanonicalWitnesses=len(w),priorOrdinaryActualComplete=True,priorHistoricalWholeFailureRetained=True,priorTargetedRecoveryActual=p["targetedRecoveryActual"],priorOldHistoricalOriginalPartial=p["oldHistoricalOriginalPartial"],noPriorStandaloneEmissionReread=True,noFreshPriorWebBuild=True,noPriorPack=True)
