#!/usr/bin/env python3
"""Exact R89 PCD corrected source and complete previous actual receipt bindings."""
import hashlib,json,subprocess,sys,os
from pathlib import Path
M=lambda b:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
H=lambda b:hashlib.sha256(b).hexdigest()
SCOPE="scripts/r89-pcd-export-corrected"
BASE="6ed7ff8397fcfb49ac061867947e83d28545a8fa"
CAN="d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8"
CAN_TREE="a138bd11f7e29c1367d6334f38cf85deaedae2f7"
NORM="1cfb06fede2560e01318de2a7a3b3037e6d89ab9"
NORM_TREE="50e5ba0f9e5bd730c4901b4101b9b379332f3b8e"
NORM_V2="d60b65b47bbbe375428fbf4fb1bb555793285b6c"
NORM_V2_TREE="8be8c8f30de706397113b7b48e51dd4a33bb1dbf"
NORM_V1="9daa6348d09721a5ddeb38f68c4fcae11f565c62"
NORM_V1_TREE="5c453b746fa07a1f0628af83652980dfc6c01550"
PRE="6b340d4ee74f9d0097dcd62edd864ec7e601d2c7"
PRE_TREE="3300cbbf66c3a91f10fef434c15ce70a05235cc8"
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def status(r):return git(r,"status","--porcelain","--untracked-files=all")
def files(root):
    out={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member")
        if p.is_file():out[p.relative_to(root).as_posix()]=p.read_bytes()
        else:need(p.is_dir(),"unsafe raw file type")
    need(len(out)==len({n.casefold()for n in out}),"casefold distinct raw members");return out
def capture(out,n,argv,cwd):
    argv=list(map(str,argv));x=subprocess.run(argv,cwd=cwd,env={**os.environ,"CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","PYTHONDONTWRITEBYTECODE":"1"},stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    (out/(n+".stdout")).write_bytes(x.stdout);(out/(n+".stderr")).write_bytes(x.stderr);(out/(n+".exit")).write_text(str(x.returncode)+"\n")
    dump(out/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=x.returncode));return x.stdout,x.stderr,x.returncode
def finalize(o,lane):dump(o/"manifest.json",dict(scope="R89 corrected PCD "+lane+" genuine actual",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def source(r,web=False):
    p=load((r/SCOPE/"source-pins.json").read_bytes());head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(p["normalized"]==NORM and p["normalizedTree"]==NORM_TREE and p["preformat"]==PRE and p["preformatTree"]==PRE_TREE and p["canonical"]==CAN and p["canonicalTree"]==CAN_TREE and p["base"]==BASE,"exact corrected lineage pins")
    need(web,"targeted V3 Web only; previously admitted corrected native and Studio are not rerun")
    need(p["normalizedV1"]==NORM_V1 and p["normalizedV1Tree"]==NORM_V1_TREE,"exact original formatter normalized V1 anchor")
    delta=p["normalizedV2TestOnly"];rel="crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_support/mod.rs"
    removed=b'const BLACK: [u8; 4] = [0, 0, 0, 255];\nconst GREEN: [u8; 4] = [0, 255, 0, 255];\n'
    before,after=direct(r,NORM_V1,rel),direct(r,NORM_V2,rel)
    need(git(r,"diff","--name-only",NORM_V1,NORM_V2).decode().splitlines()==[rel] and before.count(removed)==1 and before.replace(removed,b"",1)==after and len(before)-len(after)==80 and delta==dict(path=rel,before=M(before),after=M(after),removedBytes=80,exactTwoUnusedConstants=True),"only exact unrelated GPU test lint deletions")
    need(p["freshWebRecovery"]=={'firstFreshWebRun': 52410332349, 'firstFreshWebJob': 162120517625, 'firstFreshWebArtifact': 18097707136, 'firstFreshWebHelper': '903cb3d8632b032103a713687e43dacdd8941578', 'firstFreshWebHelperTree': '2d936c9924f8fb22f6cb8522942e2b5770235490', 'firstFreshWebOriginal': {'bytes': 2919695, 'sha256': 'd425b9c48ab4f6f98364211835d586e5ae843cb89b310546682acc5d6c6f14dc'}, 'firstFreshWebProviderLog': {'bytes': 178875, 'sha256': '948402527e3f892a78b9f5b29aa28548940b0d0892c1a68d73b173dd69ef7073'}, 'firstFreshWebProviderConclusion': 'failure', 'firstFreshWebR88InheritedTenOnly': True, 'firstFreshWebCurrentProducerExecuted': False, 'priorCorrectedNativeRun': 52410332349, 'priorCorrectedNativeJob': 162120517410, 'priorCorrectedNativeArtifact': 18096818897, 'priorCorrectedNativeOriginal': {'bytes': 73104, 'sha256': 'a5967c507b102c01c38402906fadd088f1096284804d59a38bf7f6e42803c8c0'}, 'priorCorrectedNativeIndependent': {'bytes': 599660, 'sha256': '38bbc89ab46d1dcaac917402f93328c69562d8dc083e1bd0a0e76064612f366f'}, 'priorCorrectedNativeTests': 22, 'priorCorrectedNativeProviderConclusion': 'success', 'priorCorrectedNativeNoRerun': True},"exact actual V1 failed Web/no new producer and independently passed native22 retained")
    need(p["normalizedV2"]==NORM_V2 and p["normalizedV2Tree"]==NORM_V2_TREE,"exact second corrected attempt normalized V2 anchor")
    delta3=p["normalizedV3TestOnly"];fixture="crates/tria-wasm/src/geometry/r89_pcd_export_controls.rs"
    unused=b'use super::*;\n'
    before3,after3=direct(r,NORM_V2,fixture),direct(r,NORM,fixture)
    need(git(r,"diff","--name-only",NORM_V2,NORM).decode().splitlines()==[fixture] and before3.count(unused)==1 and before3.replace(unused,b"",1)==after3 and len(before3)-len(after3)==14 and delta3==dict(path=fixture,before=M(before3),after=M(after3),removedBytes=14,exactOnlyUnusedImport=True),"only exact proven unused test import deletion, no assertions changed")
    need(p["secondFreshWebFailure"]=={'run': 52412225115, 'job': 162126848402, 'artifact': 18100240023, 'helper': '49dd109ed020a4f999cb62294c0ad0b0a83bc12f', 'helperTree': 'cd6f31cbaf5b5784e9a6e451a1fb6db33c7b8de4', 'normalizedV2': 'd60b65b47bbbe375428fbf4fb1bb555793285b6c', 'normalizedV2Tree': '8be8c8f30de706397113b7b48e51dd4a33bb1dbf', 'providerConclusion': 'failure', 'original': {'bytes': 2937168, 'sha256': 'eaf0559212c16932c6c463f678d569961c5a63d2166ed40af32c5cfc3226937c'}, 'providerLog': {'bytes': 285024, 'sha256': 'a791798b4576f7ce391a79567a071981d3047a312ba7b86859d79eb2ba4f6564'}, 'independentPartial': {'bytes': 11248, 'sha256': '24e7b6036791b9f6a8dc641f166701025dcd30ffcb90c4bb8c75c6b6d6618233'}, 'all35Crc': True, 'all10Inherited': True, 'standaloneFmt': 0, 'standaloneClippy': 101, 'pcdPartial': {'manifest': 3, 'memberMap': {'manifest.json': {'bytes': 477, 'sha256': 'd21612d864fc7c3db231d9272bb63569de10e281a70265c2f91bdc8748333ebf'}, 'prior-binding.json': {'bytes': 643, 'sha256': '190a186a5a18a72aee205ab7047751850dd7dded7f3d8c8803c0d050304aba38'}, 'source-pin.json': {'bytes': 8994, 'sha256': '574f0191dd0f1ef2eccb01be888abb4a2d954964e8fa2bc5c650cdc54b2a2229'}, 'summary.json': {'bytes': 210, 'sha256': 'ae50ec230bece5501749bb98cd71fdce631cc580f90e856378da5390da602ff8'}}, 'priorBinding': {'bytes': 643, 'sha256': '190a186a5a18a72aee205ab7047751850dd7dded7f3d8c8803c0d050304aba38'}, 'rawFiles': 4, 'sourcePin': {'bytes': 8994, 'sha256': '574f0191dd0f1ef2eccb01be888abb4a2d954964e8fa2bc5c650cdc54b2a2229'}, 'summary': {'classification': 'inconclusive', 'error': "[Errno 2] No such file or directory: '/home/runner/work/tria-rs/tria-rs/dist/r89-combined-fresh-web/sdk.log'", 'lane': 'web', 'type': 'FileNotFoundError'}}, 'actualNewWebCompile': False, 'actualNewSdkRuntime': False, 'actualNewNpmPack': False, 'actualNewPcdRuntime': False, 'actualNewPcdTypes': False, 'actualStudioSeparateNoRerun': True, 'priorCorrectedNativeNoRerun': True},"literal V2 actual partial Clippy101, both old scope joins only/no new producer; no native or Studio repeat")
    need(git(r,"show","-s","--format=%P",p["secondFreshWebFailure"]["helper"]).decode().strip()==NORM_V2 and git(r,"rev-parse",p["secondFreshWebFailure"]["helper"]+"^{tree}").decode().strip()==p["secondFreshWebFailure"]["helperTree"],"exact failed V2 historical helper source identity")
    for rev,parent,t in ((head,NORM,tree),(NORM,NORM_V2,NORM_TREE),(NORM_V2,NORM_V1,NORM_V2_TREE),(NORM_V1,PRE,NORM_V1_TREE),(PRE,CAN,PRE_TREE),(CAN,BASE,CAN_TREE)):
        need(git(r,"show","-s","--format=%P",rev).decode().strip()==parent and git(r,"rev-parse",rev+"^{tree}").decode().strip()==t,"exact sole parent/tree "+rev)
    for n,v in p["oldFixtures"].items():need(M(direct(r,CAN,n))==v,"exact immutable old fixture "+n)
    need(len(p["normalizedInputs"])==23 and fixture in p["normalizedInputs"],"exact same scope, one lint-only changed fixture")
    for n,v in p["normalizedInputs"].items():
        now=direct(r,NORM,n);prev=direct(r,NORM_V2,n)
        need(M(now)==v and (r/n).read_bytes()==now==direct(r,head,n) and prev==direct(r,NORM_V1,n) and (now==after3 and prev==before3 if n==fixture else now==prev),"exact normalized scoped source or literal lint-only test delta "+n)
    changed=status(r).decode().splitlines()
    if web:need(all(x.startswith(" M packages/tria-web/wasm/")and x[3:]in p["generatedPaths"]for x in changed),"only current actual generated ten outputs can differ")
    else:need(not changed,"native/official corrected source clean")
    return dict(head=head,tree=tree,normalized=NORM,normalizedTree=NORM_TREE,preformat=PRE,preformatTree=PRE_TREE,canonical=CAN,canonicalTree=CAN_TREE,base=BASE,oldFixtures=p["oldFixtures"],normalizedInputs=p["normalizedInputs"],formatter=p["formatter"],generatedPaths=p["generatedPaths"],normalizedV1=NORM_V1,normalizedV1Tree=NORM_V1_TREE,normalizedV2TestOnly=delta,freshWebRecovery=p["freshWebRecovery"],normalizedV2=NORM_V2,normalizedV2Tree=NORM_V2_TREE,normalizedV3TestOnly=delta3,secondFreshWebFailure=p["secondFreshWebFailure"])
def guard(r):
    p=r/"scripts/verify-r89-pcd-export.py";g={"__name__":"r89_frozen_expected"};exec(compile(p.read_bytes(),str(p),"exec"),g);return g
def receipt(r,name,pin):
    b=(r/SCOPE/name).read_bytes();need(M(b)==pin,"exact independently admitted actual receipt "+name);return load(b)
NATIVE_PIN=dict(bytes=175101,sha256="abf1ea77cbbcbe37d91f6202822d3b9d03bc2a4550587e9ebd75a95f457c2375")
NODE_PIN=dict(bytes=212181,sha256="6cee4eadf3902e40a5cd9c58af55e4d69570a560be3ae2ba785f48a87f9dce58")
HIST_PIN=dict(bytes=23394,sha256="849dbfeaec1ffc069735204b65e55f30dfecbe1b7d6d3fd6596dd167d8aedac3")
def previous_native(r,old):
    v=receipt(r,"prior-native-independent.json",NATIVE_PIN);rows=files(old)
    need(v["originalProviderConclusion"]=="failure"and v["all12Actual"]and not v["nativeRerun"]and v["all86Crc"]and v["all85Manifest"]and v["wholeImportMetadataOnlyRecovered"]==["core-debug-missing","core-release-missing"]and v["restoration"]["exact"]and v["restoration"]["clean"],"original whole failure retained and independently admitted actual all12 scope")
    need(len(rows)==86 and {n:M(b)for n,b in rows.items()}==v["memberMap"]and load(rows["manifest.json"])["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"}and load(rows["summary.json"])==v["originalSummary"]and load(rows["source-pin.json"])==v["source"],"exact admitted original actual all86 expanded raw")
    return v
def previous_web(r,v1dir,v2dir,setupdir):
    from tap_transport import replay_web
    g=guard(r);v=receipt(r,"prior-node-v2-independent.json",NODE_PIN);hist=receipt(r,"prior-node-v1-official-independent.json",HIST_PIN)
    need(v["allExact"]and v["providerConclusion"]=="success"and v["v1FailureRetained"]and v["allEightV1SourceMarkersLiteralV2"]and hist["nodePartial"]["providerWholeConclusion"]=="failure"and hist["nodePartial"]["installedRuntimeNotRun"]and hist["nodePartial"]["strictTypeScriptNotRun"]and hist["official"]["providerConclusion"]=="success","exact prior actual V1 failure and V2 recovery/official positive")
    sets=[]
    for path,pin,count in ((v1dir,hist["nodePartial"]["original"]["members"],28),(v2dir,v["actualNode"]["memberMap"],60),(setupdir,v["actualSetup"]["memberMap"],21)):
        rows=files(path);need(len(rows)==count and {n:M(b)for n,b in rows.items()}==pin and load(rows["manifest.json"])["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"},"all exact actual previous expanded raw members");sets.append(rows)
    v1,v2,setup=sets
    need(load(v1["summary.json"])==hist["nodePartial"]["originalSummary"]and load(v2["summary.json"])==dict(classification="confirmed_guarded_red",lane="node",failedGuards=[])and load(setup["summary.json"])==dict(classification="no_gap_observed",lane="setup",failedGuards=[]),"literal prior V1/V2 status distinction")
    prior=[]
    for rows,n in ((v1,"source"),(v2,"source"),(v2,"installed")):
        x=replay_web(g,rows[n+".stdout"],rows[n+".stderr"],int(rows[n+".exit"]),"old")
        prior.append(x["markers"])
    need(prior[0]==prior[1]==prior[2]==v["actualMarkers"],"literal all8 previous actual source/installed and V1 source markers")
    for n in ("source-type-Bundler","source-type-NodeNext","installed-type-Bundler","installed-type-NodeNext"):
        out=g["types"](v2[n+".stdout"].decode(),v2[n+".stderr"].decode(),int(v2[n+".exit"]),"old")
        need(out==load(v2[n+".receipt.json"]),"exact prior actual strict two errors "+n)
    need(load(v2["installed-before.json"])==load(v2["installed-after.json"])==v["priorCanonical"]["packageFiles"] and len(v["priorCanonical"]["packageFiles"])==70,"exact prior installed70")
    return v,hist
def previous_official(r,old):
    v=receipt(r,"prior-node-v1-official-independent.json",HIST_PIN)["official"];rows=files(old)
    need(v["providerConclusion"]=="success"and v["actualTwoPositive"]and v["noExporterParity"]and v["noRendererParity"]and len(rows)==15 and {n:M(b)for n,b in rows.items()}==v["original"]["members"],"exact genuine prior PCD official original all15")
    need(load(rows["manifest.json"])["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"}and load(rows["official-source.json"])==v["officialSource"],"exact original official manifest/raw source")
    file="scripts/r89-pcd-export-official.mjs";need((r/file).read_bytes()==direct(r,CAN,file),"unchanged authentic official parser reference script; no rerun")
    g=guard(r);result=g["official"](rows["oracle.stdout"].decode(),rows["oracle.stderr"].decode(),int(rows["oracle.exit"]))
    need(result==v["actualReference"]==load(rows["oracle.receipt.json"]),"pure exact replay of genuine old two positive parser rows")
    return dict(original=v["original"]["original"],sharedTar=v["sharedTarOriginal"]["original"],officialSource=v["officialSource"],actualTwoPositive=True,oldActualOnly=True,newOfficialRuntime=False)
