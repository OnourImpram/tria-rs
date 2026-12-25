#!/usr/bin/env python3
"""Independent R40 v2 joint actual SDK evidence audit.
Usage: audit.py JOINT.zip FRESH_R39.zip < exact-inputs.json
Read-only old actual artifact and exact original guard; no browser or compiler rerun.
"""
import hashlib,io,json,re,stat,sys,tarfile,zipfile
from pathlib import Path,PurePosixPath
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def manifest(z,count):
    names=z.namelist();assert len(names)==len(set(names))==len(set(n.casefold()for n in names))==count and z.testzip()is None
    for n in names:
        i=z.getinfo(n)
        assert n==PurePosixPath(n).as_posix()and not PurePosixPath(n).is_absolute()and ".."not in PurePosixPath(n).parts and "\\"not in n
        assert not i.is_dir()and stat.S_IFMT(i.external_attr>>16)in(0,stat.S_IFREG)
    rows=[(n.removeprefix("./"),h)for h,n in (l.split("  ",1)for l in z.read("SHA256SUMS").decode().splitlines())]
    m=dict(rows);assert len(rows)==len(m)==count-1 and set(m)==set(names)-{"SHA256SUMS"}
    assert all(re.fullmatch(r"[0-9a-f]{64}",h)and D(z.read(n))==h for n,h in rows)
    return m
class Tree:
    def __init__(self,files,path=""):self.files=files;self.path=path
    def __truediv__(self,name):return Tree(self.files,(self.path+"/"+str(name)).lstrip("/"))
    @property
    def name(self):return PurePosixPath(self.path).name
    def is_file(self):return self.path in self.files
    def is_dir(self):return any(n.startswith(self.path+"/")for n in self.files)
    def is_symlink(self):return False
    def iterdir(self):
        prefix=self.path+"/"if self.path else""
        return (self/n for n in sorted({x[len(prefix):].split("/")[0]for x in self.files if x.startswith(prefix)}))
    def read_bytes(self):return self.files[self.path]
def main(joint_path,fresh_path,inputs):
    j=Path(joint_path).read_bytes();f=Path(fresh_path).read_bytes()
    assert len(j)==271599 and D(j)=="4a1f4d318fca9354a3d53a371c9f9c1ea424dee579a25f7d99a6eb0ac1fddada"
    assert len(f)==4969057 and D(f)=="59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d"
    with zipfile.ZipFile(io.BytesIO(j))as z,zipfile.ZipFile(io.BytesIO(f))as p:
        m=manifest(z,262);fm=manifest(p,227);root=Tree({n:z.read(n)for n in z.namelist()})
        assert z.read("r40-helper-source.txt").decode().splitlines()==["313839afd488da2ce173b99179c699c881538dab","32630eabc5d459a6a2ebc59f3f13e7cc953883c6","12a70298ada421ade8bb8428d5a25030a4567495","af6a5be69725e9318cd0a280c5febd655d60339a","1f5a977e8ba2483683a30eb0477fcaf36140da16"]
        assert z.read("r40-helper-paths.txt").decode().splitlines()==[".github/workflows/ci.yml",".github/workflows/r40-joint-browser-baselines-v2.yml"]
        pinrows={row[4]:row[:4]for row in [l.split("\t")for l in z.read("r40-test-pins.tsv").decode().splitlines()]}
        for item in inputs["sdkSourcePins"]:
            name=item["path"];assert pinrows[name]==[item["mode"],item["git"],item["sha256"],str(item["bytes"])]
        guard=inputs["guard"].encode();assert len(guard)==23853 and G(guard)=="3678f08a0fa676d091f152520287689cd9b0b092"and D(guard)=="b3b1a8e1356462e4b001a2b381dffca34cf1ecc91ad76f750c3f2049f8a38880"
        inp=json.loads(z.read("input-receipt.json"))
        assert inp["boundCommit"]=="1f5a977e8ba2483683a30eb0477fcaf36140da16"and inp["boundTree"]=="66008101d278b87d60c81bd4cd431864d75f2cb4"
        assert (inp["buildRunId"],inp["buildJobId"],inp["artifactId"])==(51703811442,159831301524,17816762699)
        assert inp["buildSourceCommit"]=="04ffe8631f285cbea4fd8d1aba6966dad6e6412f"and inp["buildRunHead"]=="d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723"
        assert inp["artifactSha256"]==D(f)and inp["npmFiles"]==65 and inp["archiveFiles"]==227 and inp["archiveManifestFiles"]==226
        assert z.read("fresh-archive-SHA256SUMS")==p.read("SHA256SUMS")
        pkgraw=z.read("npm-package-report.json");assert pkgraw==p.read("npm/web-package-report.json")and D(pkgraw)=="b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655"
        npm=p.read("npm/tria-rs-web-1.0.0.tgz");assert len(npm)==2426951 and D(npm)=="9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7"==inp["npmArchiveSha256"]
        report=json.loads(pkgraw)
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz")as t:
            files={}
            for x in t.getmembers():
                assert x.isfile()and x.name.startswith("package/")and x.name==PurePosixPath(x.name).as_posix()and ".."not in PurePosixPath(x.name).parts
                name=x.name.removeprefix("package/");assert name not in files;files[name]=t.extractfile(x).read()
            actual={n:{"bytes":len(v),"sha256":D(v)}for n,v in files.items()}
            assert len(actual)==65 and actual=={x["path"]:{"bytes":x["bytes"],"sha256":x["sha256"]}for x in report["files"]}
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and binding["mode"]=="fresh_build"
        assert D(files["wasm/BUILD_BINDING.json"])==inp["bindingSha256"]=="33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092"
        assert binding["inputs"]["sha256"]==inp["bindingInputSha256"]=="acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c"
        assert z.read("BUILD_BINDING.json")==files["wasm/BUILD_BINDING.json"]and z.read("SOURCES.sha256")==files["wasm/SOURCES.sha256"]
        assert all(D(files[n.removeprefix("packages/tria-web/")])==h==D(p.read(n.removeprefix("packages/tria-web/")))for n,h in binding["outputs"].items())
        assert G(files["src/images.ts"])=="8bdfbd8c2221a47d8bac744d15f50b6eab0e02e1"and G(files["src/types.ts"])=="bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c"
        ns={"__name__":"exact_original_r40_guard"};exec(compile(guard,"<exact-original-guard>","exec"),ns)
        out={}
        for lane in ("browser","types"):
            stem="videoframe-"+lane;log=z.read(stem+".log");rc=int(z.read(stem+".exit"));guardrc=int(z.read(stem+"-guard.exit"))
            expected={"schema":1,"lane":lane,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
            try:expected.update(ns["validate_"+lane](root/stem,log,rc,pkgraw),classificationVerified=True,originalExit=rc,logSha256=D(log),reportSha256=D(z.read(stem+"/report.json")))
            except Exception as e:expected["error"]=str(e)or type(e).__name__
            assert json.loads(z.read(stem+"-receipt.json"))==expected
            assert guardrc==(0 if expected["classificationVerified"]else 1)
            out[lane]={"originalExit":rc,"guardExit":guardrc,"receiptSha256":D(z.read(stem+"-receipt.json")),"exactOriginalGuardReplay":True,**expected}
        assert out["browser"]["classification"]=="confirmed_guarded_red" and out["browser"]["originalExit"]==1 and out["browser"]["guardExit"]==0
        assert out["browser"]["actualBrowserCases"]==4 and out["browser"]["actualDirectTargets"]==8 and out["browser"]["actualRgba"]==66 and out["browser"]["actualScene"]==46
        assert out["types"]["classification"]=="confirmed_guarded_red"and out["types"]["actualCompilerCases"]==6 and out["types"]["actualTargetCalls"]==8 and out["types"]["actualPublicResolutionRows"]==12
        br=json.loads(z.read("videoframe-browser/report.json"));ty=json.loads(z.read("videoframe-types/report.json"))
        assert br["package"]==br["packageAfter"]==ty["package"]==ty["packageAfter"]
        assert br["package"]["files"]==actual and br["package"]["members"]==65
        assert br["browser"]=="151.0.7922.34"and br["node"]=="v24.22.3"
        witnesses=[]
        for r in br["cases"]:
            a=r["actual"]
            # Independently read actual admitted identities, frame metadata and
            # native raw counters beyond the original fail-closed guard replay.
            c=a["create"];u=a["update"];cl=a["closed"]
            assert c["raw"]==u["raw"]==cl["closedCreate"]["raw"]==cl["closedUpdate"]["raw"]=={"create":0,"update":0}
            assert c["fallback"]["raw"]==cl["next"]["raw"]=={"create":1,"update":0}
            assert c["metadataAfter"]==a["metadata"][0] and u["metadataAfter"]==a["metadata"][1]
            assert a["metadata"][1]["display"]==[6,2]
            assert a["metadata"][1]["coded"]==[2,2] and a["metadata"][1]["visible"]=={"x":0,"y":0,"width":2,"height":2}
            assert c["error"]==u["error"]==cl["closedCreate"]["error"]==cl["closedUpdate"]["error"]=={"name":"Error","message":"the image has no pixels yet, wait until it is loaded"}
            assert cl["nativeError"]["name"]=="InvalidStateError"
            assert c["directA"]["size"]==u["directB"]["size"]==[2,2]
            assert c["directA"]["id"]==u["directB"]["id"] and c["initial"]["id"]+1==c["directA"]["id"] and cl["next"]["value"]==c["directA"]["id"]+1
            assert c["directA"]["rgba"]["sha256"]==u["directB"]["rgba"]["sha256"] and a["controls"]["refB"]["rgba"]["sha256"]!=u["directB"]["rgba"]["sha256"]
            witnesses.append({"lane":r["name"],"metadata":a["metadata"],"directCreate":c["error"],"directUpdate":u["error"],"closedNative":cl["nativeError"],"rawFiles":len(r["rawFiles"]),"activeId":c["directA"]["id"],"nextId":cl["next"]["value"],"targetSize":u["directB"]["size"],"referenceSize":a["controls"]["refB"]["size"],"targetRgba":u["directB"]["rgba"]["sha256"],"referenceRgba":a["controls"]["refB"]["rgba"]["sha256"],"controlSourceA":a["sources"]["a"],"controlSourceB":a["sources"]["b"],"callerCleanup":a["cleanup"],"scope":a["runtime"]})
        assert len([n for n in z.namelist()if n.startswith("videoframe-browser/")and n.endswith(".rgba")])==66
        assert len([n for n in z.namelist()if n.startswith("videoframe-browser/")and n.endswith(".scene.json")])==46
        print(json.dumps({"verified":True,"schema":1,"scope":"Actual R40 v2 additive WebCodecs interoperability guarded baseline. Actual installed compiler target exclusion plus four real Window/dedicated-worker direct frame create/update rejections; native canvas references, existing source controls, caller frame retention and atomic closed/invalid behavior. No new product runtime/compiler execution; original guards replay read-only.", "run":51712240264,"job":159858895502,"artifact":17820121091,"artifactBytes":len(j),"artifactSha256":D(j),"archiveEntries":len(m)+1,"manifestRows":len(m),"manifestSha256":D(z.read("SHA256SUMS")),"priorFreshSha256":D(f),"priorFreshEntries":len(fm)+1,"npmMembers":len(actual),"bindingInputs":208,"bindingOutputs":11,"sdkSourcePins":inputs["sdkSourcePins"],"guardSourceSha256":D(guard),"actual":out,"genuineBrowserWitnesses":witnesses,"browserActualSdkReached":True,"browserActualNativePixelControlsReached":True},indent=2))
if __name__=="__main__":main(*sys.argv[1:],json.load(sys.stdin))
