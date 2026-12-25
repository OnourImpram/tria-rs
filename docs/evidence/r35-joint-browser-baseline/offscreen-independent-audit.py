#!/usr/bin/env python3
"""Independent byte-only R35 joint archive Offscreen type/worker audit.

Reads original diagnostic ZIP and already-transferred original fresh R34 ZIP.
No extraction, install, compiler or browser execution. Replays known exact
guard module after verifying its digest and independently rechecks archived
TypeScript resolution strings at unavailable original hosted install path.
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

def main(diagnostic, fresh):
    db=Path(diagnostic).read_bytes();fb=Path(fresh).read_bytes()
    assert len(db)==131039 and sha(db)=="87e344c9c97ce77e2f5beebef6b1f6ba29368dcc76d80e8dce9d3a07ff0dd110"
    assert len(fb)==4838628 and sha(fb)=="3d4c8cb8f4ac172a8a92ba3b99b57f5c64d833a31a808dd2d75d5b7b1da4441f"
    with zipfile.ZipFile(io.BytesIO(db)) as z,zipfile.ZipFile(io.BytesIO(fb)) as f:
        dm=read_manifest(z,143);fm=read_manifest(f,116)
        d=ReadOnlyTree({n:z.read(n) for n in z.namelist()})
        report=json.loads(f.read("npm/web-package-report.json"))
        assert z.read("npm-web-package-report.json")==f.read("npm/web-package-report.json")
        npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2415282 and sha(npm)==report["archiveSha256"]=="18c0a92cb9769fcce483d6dd3d143d493a787ef2e9d5c9c96f6597c38bf8ae15"
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz") as t:
            ms=t.getmembers();assert len(ms)==65
            files={}
            for x in ms:
                assert x.isfile() and x.name.startswith("package/") and x.name==PurePosixPath(x.name).as_posix() and ".." not in PurePosixPath(x.name).parts
                n=x.name.removeprefix("package/");assert n not in files
                files[n]=t.extractfile(x).read()
            actual={n:[len(b),sha(b)] for n,b in files.items()}
        expected={x["path"]:[x["bytes"],x["sha256"]] for x in report["files"]}
        assert len(expected)==len(report["files"])==65 and actual==expected
        assert sum(len(x) for x in files.values())==report["unpackedBytes"]
        installed=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
        assert installed["exactAllBytes"] is post["exactAllBytes"] is True and installed["members"]==post["members"]==65
        assert installed["packageMembers"]==actual and installed["archiveSha256"]==post["archiveSha256"]==sha(npm)
        # Execute only the exact independently authored known guard, never arbitrary archive code.
        parser=z.read("offscreen-guard.py")
        assert len(parser)==21729 and sha(parser)=="2b6e178a4bd5d83652bc62721c63928fbef4964631ae948558674c9c2473f71b"
        g={"__name__":"r35_known_guard"}
        exec(compile(parser,"<known-r35-offscreen-guard>","exec"),g)
        package=ReadOnlyTree(files)
        identity=g["verify_package"](package)
        assert identity==json.loads(z.read("installed-package-identity.json"))
        # Hosted absolute trace targets cannot be stat'ed here. Independently verify
        # exact canonical historical installed paths, package ID trace, and archive
        # bytes. All other guard functions replay unmodified.
        historical=PurePosixPath("/home/runner/work/_temp/r35-audited-consumer/node_modules/@tria-rs/web")
        seen_res=[]
        def resolution(log,_package):
            expected={"@tria-rs/web":"dist/index.d.ts","@tria-rs/web/gpu":"dist/gpu.d.ts"}
            rows=g["REGEX_RES"].findall(log)
            assert len(rows)==2 and {r[0] for r in rows}==set(expected)
            for spec,p in rows:
                relative=expected[spec]
                assert p==str(historical/relative) and relative in files
                assert f"with Package ID '@tria-rs/web/{relative}@1.0.0'." in log
                seen_res.append({"specifier":spec,"resolved":relative,"sha256":sha(files[relative])})
            return [{"specifier":spec,"resolved":expected[spec]} for spec,_ in rows]
        g["resolution"]=resolution
        typ=g["type_lane"](d/"offscreen-types",int(z.read("offscreen-types-exit.txt")),package,identity)
        worker=g["worker_lane"](d/"offscreen-worker",int(z.read("offscreen-worker-exit.txt")),identity)
        receipt=json.loads(z.read("offscreen-receipt.json"))
        assert typ==receipt["type"] and worker==receipt["worker"] and len(seen_res)==12
        assert receipt["classification"]=="confirmed_additive_type_gap" and receipt["classificationVerified"] is receipt["workerRuntimePass"] is True and receipt["typeTargetPass"] is False
        assert typ["node"]==worker["node"]=="v24.24.0" and worker["browser"]=="151.0.7922.34"
        assert typ["compiler"]=="Version 6.0.2" and len(typ["cases"])==6
        assert int(z.read("offscreen-parser-self-test.exit"))==int(z.read("offscreen-parser.exit"))==0
        joint=json.loads(z.read("joint-classification.json"))
        assert joint["verified"] is True and joint["offscreen"]==receipt["classification"] and joint["workerRuntimePass"] is True
        assert "OBSERVED_OFFSCREEN_TYPE_EXCLUSION" in z.read("offscreen-types.log").decode()
        assert "WORKER_CPU_OFFSCREEN_RUNTIME_SUPPORTED" in z.read("offscreen-worker.log").decode()
        assert z.read("fresh-binding-before.log")==z.read("fresh-binding-after.log")
        out={"schema":1,"verified":True,"scope":"Archive byte/guard replay only; no compiler/browser execution. Original hosted resolution verified via exact historical path and package identity.",
             "artifactId":17798884256,"runId":51663415808,"jobId":159697941501,"archiveBytes":len(db),"archiveSha256":sha(db),
             "archiveEntries":len(dm)+1,"archiveDigests":len(dm),"freshArchiveEntries":len(fm)+1,"freshArchiveSha256":sha(fb),"npmMembers":len(actual),"npmSha256":sha(npm),
             "guardSha256":sha(parser),"receiptSha256":sha(z.read("offscreen-receipt.json")),"jointSha256":sha(z.read("joint-classification.json")),
             "typeStatus":typ["status"],"typeOriginalExit":typ["originalExit"],"compiler":typ["compiler"],"node":typ["node"],
             "typeCaseResults":[{k:r[k] for k in ("mode","kind","exit","diagnostics","stdoutSha256","stderrSha256")} for r in typ["cases"]],
             "actualInstalledResolutionRows":seen_res,"workerStatus":worker["status"],"workerOriginalExit":worker["originalExit"],"browser":worker["browser"],"workers":worker["workers"],"pixelPhases":worker["pixelPhases"],"rawRgbaFiles":worker["rawRgbaFiles"],"actualServerRequests":worker["actualServerRequests"],"workerCases":worker["cases"],"workerFileSha256":worker["fileSha256"],
             "classification":receipt["classification"],"typeTargetPass":receipt["typeTargetPass"],"workerRuntimePass":receipt["workerRuntimePass"],"originalPackageUnchanged":True}
        print(json.dumps(out,indent=2))
if __name__=="__main__":main(*sys.argv[1:])
