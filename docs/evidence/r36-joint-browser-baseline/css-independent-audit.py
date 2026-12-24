#!/usr/bin/env python3
"""Independent byte-only R36 actual CSS content-box guarded baseline audit.
Usage: python3 audit.py R36_JOINT.zip R35_FRESH_WEB.zip
Reconstruct exact known classifier on raw archive, no new product/browser runtime.
"""
import hashlib, io, json, re, stat, sys, tarfile, zipfile
from pathlib import Path, PurePosixPath

def sha(b): return hashlib.sha256(b).hexdigest()
def read_manifest(z, count):
    names=z.namelist()
    assert len(names)==len(set(names))==len(set(n.casefold() for n in names))==count and z.testzip() is None
    for n in names:
        i=z.getinfo(n)
        assert n==PurePosixPath(n).as_posix() and not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts and "\\" not in n
        assert not i.is_dir() and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG)
    rows=[(n.removeprefix("./"),h) for h,n in (l.split("  ",1) for l in z.read("SHA256SUMS").decode().splitlines())]
    m=dict(rows)
    assert len(rows)==len(m)==count-1 and set(m)==set(names)-{"SHA256SUMS"}
    assert all(re.fullmatch(r"[0-9a-f]{64}",h) and sha(z.read(n))==h for n,h in rows)
    return m

class ReadOnlyTree:
    def __init__(self, files, path=""):
        self.files=files
        self.path=path
    def __truediv__(self,name): return type(self)(self.files,(self.path+"/"+str(name)).lstrip("/"))
    @property
    def name(self): return PurePosixPath(self.path).name
    def is_file(self): return self.path in self.files
    def is_symlink(self): return False
    def is_dir(self): return any(n.startswith(self.path+"/" if self.path else "") for n in self.files)
    def iterdir(self):
        prefix=self.path+"/" if self.path else ""
        return (self/name for name in sorted({n[len(prefix):].split("/")[0] for n in self.files if n.startswith(prefix)}))
    def read_bytes(self): return self.files[self.path]

def main(diag,fresh_path):
    raw=Path(diag).read_bytes();fresh=Path(fresh_path).read_bytes()
    assert len(raw)==93580 and sha(raw)=="85717b45f544ce1596f7cab44cafd685734262568d8c901b4f0577e09871331e"
    assert len(fresh)==4872600 and sha(fresh)=="a0e8db3228bf7ef3ea221a9efa83b741f6a99234112d98d12534adfc336853db"
    with zipfile.ZipFile(io.BytesIO(raw))as z,zipfile.ZipFile(io.BytesIO(fresh))as f:
        zm=read_manifest(z,len(z.namelist()));fm=read_manifest(f,153)
        report=json.loads(f.read("npm/web-package-report.json"))
        assert z.read("npm-web-package-report.json")==f.read("npm/web-package-report.json")
        npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2417726 and sha(npm)==report["archiveSha256"]=="3ea3fd123000b83b670d0c7d937e215ef593d95be9a2deb8e1a13b8d0543747a"
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz")as t:
            ms=t.getmembers();assert len(ms)==65
            files={}
            for x in ms:
                assert x.isfile()and x.name.startswith("package/")and x.name==PurePosixPath(x.name).as_posix()and ".."not in PurePosixPath(x.name).parts
                n=x.name.removeprefix("package/");assert n not in files;files[n]=t.extractfile(x).read()
        iv={n:[len(b),sha(b)]for n,b in files.items()}
        assert iv=={r["path"]:[r["bytes"],r["sha256"]]for r in report["files"]}and len(iv)==65
        assert sum(len(b)for b in files.values())==report["unpackedBytes"]
        installed=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
        assert installed["packageMembers"]==iv and installed["exactAllBytes"]is post["exactAllBytes"]is True and installed["members"]==post["members"]==65
        assert installed["archiveSha256"]==post["archiveSha256"]==sha(npm)
        assert z.read("fresh-binding-before.log")==z.read("fresh-binding-after.log")
        source=files["src/engine.ts"];assert hashlib.sha1(b"blob "+str(len(source)).encode()+b"\0"+source).hexdigest()=="3e3dce26cdabf2c98616b99c2d5f209b436b22d1"
        assert sha(source)=="8d294be51c283e74e4ee82d644341bd12c4125260ddfddbdf56d35c4e2371592"
        assert sha(files["dist/engine.js"])=="91d8bcb1235b12a0b6a63601d2d76ec8f2c5d97db49e53eeb4aaa87b1cfd2ed6"
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="7e0fa5a5094841c0eef5a87693b0516e927624ebdd26e1509030347c682c1790"
        for n,h in binding["outputs"].items():assert iv[n.removeprefix("packages/tria-web/")][1]==h==sha(f.read(n.removeprefix("packages/tria-web/")))
        # Only independently known guard bytes are executed.
        parser=z.read("css-content-box-guard.py")
        assert len(parser)==15978 and sha(parser)=="d9c1baf6ec45492127a4ae9e2135a18eaf367e7c6551e044a66da1bb1e648c5c"
        g={"__name__":"independent_known_css_content_box_guard"};exec(compile(parser,"<known-r36-css-guard>","exec"),g)
        reference=g["REFERENCE"];p=reference["final"]
        assert p["archiveSha256"]==sha(fresh)and p["npmSha256"]==sha(npm)and p["npmReportSha256"]==sha(f.read("npm/web-package-report.json"))
        assert p["engineJsSha256"]==iv["dist/engine.js"][1]and p["bindingSha256"]==iv["wasm/BUILD_BINDING.json"][1]
        assert p["cpuWasmSha256"]==iv["wasm/tria_wasm_bg.wasm"][1]and p["assetWasmSha256"]==iv["wasm/tria_wasm_gpu_bg.wasm"][1]
        pins={"reference":reference,"npmMembers":65,"engineBlob":reference["engineBlob"],"engineJs":p["engineJsSha256"],"wasm":{"cpu":p["cpuWasmSha256"],"asset":p["assetWasmSha256"]},"binding":p["bindingSha256"]}
        css=json.loads(z.read("css-content-box/report.json"));receipt=json.loads(z.read("css-content-box-receipt.json"));joint=json.loads(z.read("joint-classification.json"))
        assert css["package"]==pins and css["fixture"]==g["FIXTURE"]
        assert css["status"]=="OBSERVED_CONTENT_BOX_QUERY_MISMATCH"and css["pass"]is False and css["errors"]==[]and not css.get("error")and not css.get("cleanupError")
        assert css["browser"]==receipt["browser"]=="151.0.7922.34"and css["node"]==receipt["node"]=="v24.24.0"
        assert int(z.read("css-content-box-exit.txt"))==receipt["originalExit"]==1 and int(z.read("css-guard-exit.txt"))==int(z.read("css-guard-pure-selftest-exit.txt"))==0
        assert receipt["classification"]=="confirmed_guarded_red"and receipt["classificationVerified"]is True and receipt["targetPass"]is False
        assert [r["entry"]for r in css["cases"]]==list(g["ENTRIES"])
        expected_raw={"report.json"}|{e+"-case.json"for e in g["ENTRIES"]}|{e+"-"+k+".rgba"for e in g["ENTRIES"]for k in g["RAW"]}
        assert len(expected_raw)==17 and {n.removeprefix("css-content-box/")for n in z.namelist()if n.startswith("css-content-box/")}==expected_raw
        assert receipt["fileSha256"]=={n:sha(z.read("css-content-box/"+n))for n in sorted(expected_raw)}
        guards=[];cases=[]
        for e,row in zip(g["ENTRIES"],css["cases"]):
            assert row==json.loads(z.read("css-content-box/"+e+"-case.json"))
            images={k:z.read("css-content-box/"+e+"-"+k+".rgba")for k in g["RAW"]}
            guard=g["validate_case"](row,images,e,css["origin"]);guards.append(guard)
            assert guard["classification"]=="confirmed_guarded_red"and guard["nonblank"]==232 and all(sha(b)=="41e120de5ccccbf16038fef62e15ca8b9699767e5dc1abe06b7bbbb7b68a18db"for b in images.values())
            assert all(x["old"]is True and x["good"]is False for x in guard["rows"])
            cases.append({"entry":e,"layout":row["layouts"],"direct":row["direct"],"queries":{n:row["queries"][n]for n in ("plain","padded","borderBox","zeroContent","zeroPlain")},"frameBefore":row["before"]["frame"],"frameAfterQueries":row["afterQueries"]["frame"],"frameAfterExplicitRender":row["afterRender"]["frame"],"guard":guard})
        assert guards==receipt["guards"]and receipt["actualEntries"]==2 and receipt["rawRgbaFiles"]==14 and receipt["actualRequests"]==len(css["requests"])==23
        functional=lambda rows:[x for x in rows if x["url"]!="/favicon.ico"]
        assert functional(css["requests"])==functional([r for c in css["cases"]for r in c["requests"]])
        assert json.loads(z.read("css-content-box.log").decode().splitlines()[-1])=={"status":"OBSERVED_CONTENT_BOX_QUERY_MISMATCH","pass":False,"cases":2}
        assert joint["cssContentBox"]=={"classification":"confirmed_guarded_red","targetPass":False,"originalExit":1,"entries":2,"rgba":14}
        result={"schema":1,"verified":True,"classification":"confirmed_guarded_red","targetPass":False,"originalExit":1,"scope":"Independent original archive-only replay, no new product/browser execution","run":51672379023,"job":159727667182,"artifact":17803242028,"archiveBytes":len(raw),"archiveSha256":sha(raw),"archiveEntries":len(zm)+1,"manifestDigests":len(zm),"freshArchiveEntries":len(fm)+1,"npmMembers":65,"npmArchiveSha256":sha(npm),"bindingInputs":208,"bindingOutputs":11,"actualEntries":2,"rawRgbaFiles":14,"actualServerRequests":23,"browser":css["browser"],"node":css["node"],"guardSha256":sha(parser),"receiptSha256":sha(z.read("css-content-box-receipt.json")),"jointSha256":sha(z.read("joint-classification.json")),"caseResults":cases}
        print(json.dumps(result,indent=2))
if __name__=="__main__":main(*sys.argv[1:])
