#!/usr/bin/env python3
"""One genuine missing canonical tail using immutable original V2 TGZ."""
import struct,textwrap
from proof import *
from replay import overlay
T=E/"tail";ARCHIVE=OLD/"npm/tria-rs-web-1.0.0.tgz"
INVENTORY=E/"task-package-inventory.json";REPORT=E/"supplemental-package-report.json"
TAIL_PIN=dict(bytes=7543,sha256="99c2354ef4326a0f8b67a8f9aba237e9ec6132938d7031d8a42f6a0b5c75920d")
LESSONS=("verify-animation-export.py","verify-mesh-snapshot.py","verify-material-variant-lesson.py","verify-atomic-grouping.py","verify-unique-geometry.py","verify-texture-inspection.py","verify-scene-json-lesson.py","verify-normal-repair-lesson.py")
def projection():
    raw=b"".join(overlay().splitlines(keepends=True)[3752:3858]);need(M(raw)==TAIL_PIN,"exact original missing tail")
    # The fourteen current actual commands and all original semantic assertions
    # remain literal; only the inventory handoff and reporting are projected.
    old0=b'        task_report=Path(folder) / "task-package-report.json"\n        task_report.write_text(report_text)\n'
    new0=b'        task_report=inventory_path\n'
    old1=b"".join(raw.splitlines(keepends=True)[-3:])
    need(old1.startswith(b'        print(f"Verified packed consumer: ')and old1.endswith(b'        print("Byte-derived package/WASM report:",report_path)\n'),"exact original tail report descriptions")
    new1=b'        print(f"Verified current missing tail on original V2 canonical archive: {archive.name}")\n        print("Supplemental composed report; original V2 report absent:",report_path)\n'
    need(raw.count(old0)==raw.count(old1)==1,"original distinct tail projection anchors")
    proj=raw.replace(old0,new0,1).replace(old1,new1,1)
    need(proj.count(new0)==proj.count(new1)==1 and proj.replace(new1,old1,1).replace(new0,old0,1)==raw,"complete exact original tail inverse")
    code="def _tail_block():\n"+proj.decode()+"\n_tail_block()\n";compile(code,"<actual missing canonical tail>","exec")
    return raw,proj,code
def expected(work):
    stage=work/"package";consumer=work/"consumer";examples=consumer/"node_modules/@tria-rs/web/examples"
    a=[("entry-smoke",["node","run.mjs"],consumer),
       ("first-source",["node",str(stage/"examples/first.mjs"),str(work/"first-source")],stage),
       ("first-installed",["node",str(examples/"first.mjs"),str(consumer/"first-output")],consumer),
       ("wasm-size",["node",str(examples/"wasm-size.mjs")],consumer),
       ("ribbon",["node",str(examples/"ribbon.mjs"),str(R/"crates/tria-assets/fixtures/ribbon.glb"),str(consumer/"ribbon-output")],consumer),
       ("task-cards",["node",str(R/"scripts/pages-tasks/run-snippets.mjs"),str(consumer),str(INVENTORY)],consumer)]
    a.extend((n.removesuffix(".py"),[sys.executable,str(R/"scripts/pages-tasks"/n),str(consumer),str(INVENTORY)],consumer)for n in LESSONS)
    need(len(a)==14,"exact missing top-level actual commands");return a
def capture(name,argv,cwd):
    a=list(map(str,argv));v=subprocess.run(a,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    put(T/(name+".stdout"),v.stdout);put(T/(name+".stderr"),v.stderr);put(T/(name+".exit"),(str(v.returncode)+"\n").encode())
    row=dict(name=name,argv=a,cwd=str(cwd),exit=v.returncode,stdout=M(v.stdout),stderr=M(v.stderr))
    dump(T/(name+".command.json"),row)
    sys.stdout.buffer.write(v.stdout);sys.stdout.buffer.flush()
    sys.stderr.buffer.write(v.stderr);sys.stderr.buffer.flush()
    return v,row
class ActualTail:
    def __init__(self,work):self.want=expected(work);self.rows=[]
    def call(self,argv,cwd):
        i=len(self.rows);need(i<len(self.want),"no extra runtime")
        n,a,c=self.want[i];need(list(map(str,argv))==a and Path(cwd)==c,"exact original missing command order "+n)
        v,row=capture(n,a,c);self.rows.append(row)
        with (E/"tail.log").open("ab")as f:f.write(v.stdout)
        need(v.returncode==0 and not v.stderr,"actual missing tail success "+n);return v
    def run(self,argv,*,cwd,check):need(check is True,"original command check");return self.call(argv,cwd)
    def check_output(self,argv,*,cwd,text):need(text is True,"original measured text");return self.call(argv,cwd).stdout.decode()
def installed(consumer,d):
    raw=walk(consumer/"node_modules/@tria-rs/web")
    need(raw==d,"exact actual installed70 original canonical files");return {n:M(b)for n,b in raw.items()}
def host(ids):
    a=dict(runId=int(os.environ["GITHUB_RUN_ID"]),attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]),job=os.environ["GITHUB_JOB"],**ids)
    need(a["runId"]>0 and a["attempt"]>0 and a["job"]=="r99-shared-web-corrected-v3","actual current hosted identity");return a
def provenance(q,ids,a):
    return dict(schema="r99-supplemental-canonical-package-report-v1",originalV2WholeFailureRetained=True,originalV2StandardReportAbsent=True,originalV2Run=q["run"],originalV2Job=q["job"],originalV2Artifact=q["artifact"],originalV2Package=q["canonicalArchive"],archivedWitnessReceipt=M(read(E/"archived-witnesses.json")),archivedActualSourceTests=983,archivedActualInstalledTests=615,archivedActualInstalledBlocks=81,archivedActualStrictFixtures=70,archivedActualWitnesses=81,currentActualTailWitnesses=2,currentActualMissingTailCommands=14,currentHost=host(ids),oneOfflineInstallOfOriginalArchive=True,newPack=False,newWasmBuild=False,newTypeScriptEmission=False,newSourceRuntime=False,newInstalledRuntime=False,sourceStageMode="exact original actual packed build bytes, direct authored and V2 emitted source binding, no new source emission",notOriginalStandardReport=True)
def png(root,v,w,h):
    b=read(root/v["image"]);need(b.startswith(b"\x89PNG\r\n\x1a\n")and b[12:16]==b"IHDR"and struct.unpack(">II",b[16:24])==(w,h)and H(b)==v["pngSha256"],"actual raw PNG bytes and dimensions")
def toolspec():
    return (("node",["node","--version"],"v24.22.3"),("npm",["npm","--version"],"11.19.1"),("typescript",["node",str(R/"packages/tria-web/node_modules/typescript/bin/tsc"),"--version"],"Version 6.0.2"))
def install_command(consumer):return ["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",str(ARCHIVE)]
def run_tail(q,ids,d,inv,work):
    need(work.is_absolute()and work.resolve()==work and not work.is_relative_to(R)and not work.exists()and not T.exists(),"one new distinct tail work root")
    a=rd(E/"archived-witnesses.json");need(a["allExact"]and len(a["witnesses"])==81 and a["packageArchive"]==q["canonicalArchive"]and a["packageFiles"]=={n:M(b)for n,b in d.items()},"exact prior actual archived81")
    work.mkdir(parents=True);T.mkdir()
    stage=work/"package";consumer=work/"consumer";consumer.mkdir()
    for n,b in d.items():
        x=stage/safe(n);x.parent.mkdir(parents=True,exist_ok=True);put(x,b)
    need(walk(stage)==d,"exact original actual emitted source-stage view")
    put(consumer/"package.json",b'{"name":"tria-tarball-test","private":true,"type":"module"}')
    put(E/"tail.log",b"")
    versions={}
    for n,argv,want in toolspec():
        v,row=capture("tool-"+n,argv,R);need(v.returncode==0 and not v.stderr and v.stdout.decode().strip()==want,"actual pinned current setup "+n);versions[n]=want
    dump(E/"toolchain.json",versions)
    v,install=capture("offline-install",install_command(consumer),consumer)
    need(v.returncode==0,"actual one offline install")
    before=installed(consumer,d);dump(T/"installed-before.json",before)
    raw,proj,code=projection();put(T/"tail-original-source.txt",raw);put(T/"tail-executed-source.txt",proj)
    rep={**inv,"toolchain":versions,**a["witnesses"],"evidenceProvenance":provenance(q,ids,a)}
    need("firstCpuWitness"not in rep and "ribbonWitness"not in rep,"two missing current witness only")
    gate=ActualTail(work);ns=dict(ROOT=R,Path=Path,folder=work,stage=stage,consumer=consumer,archive=ARCHIVE,package_report=rep,inventory_path=INVENTORY,report_path=REPORT,subprocess=gate,sys=sys,json=json,hashlib=hashlib,check_png=png)
    exec(compile(code,"<exact current missing tail>","exec"),ns)
    need(len(gate.rows)==14 and read(REPORT)==(json.dumps(rep,indent=2)+"\n").encode(),"actual14 current commands and separate supplementary report")
    after=installed(consumer,d);need(after==before and walk(stage)==d,"actual installed unchanged and source stage literal");dump(T/"installed-after.json",after)
    rawroot=T/"raw";rawroot.mkdir()
    for n,p in (("first-source",work/"first-source"),("first-installed",consumer/"first-output"),("ribbon",consumer/"ribbon-output")):
        x=walk(p);wanted={"first.png","witness.json"}if n!="ribbon"else{"ribbon-0.0s.png","ribbon-0.5s.png","ribbon-1.0s.png","witness.json"}
        need(set(x)==wanted,"actual missing raw inventory "+n)
        for k,b in x.items():
            dest=rawroot/n/k;dest.parent.mkdir(parents=True,exist_ok=True);put(dest,b)
    put(rawroot/"run.mjs",read(consumer/"run.mjs"))
    dump(T/"commands.json",dict(allExact=True,host=host(ids),work=str(work),versions=versions,offlineInstall=install,commands=gate.rows,actualTailCommands=14,oneActualOfflineInstall=True,raw={n:M(b)for n,b in walk(rawroot).items()},sourceProjection=dict(original=M(raw),projected=M(proj),inverseExact=True),actualCombinedStdout=M(read(E/"tail.log")),installedBefore=M(read(T/"installed-before.json")),installedAfter=M(read(T/"installed-after.json"))))
    verify_tail(q,ids,d,inv,a,rd(REPORT));print("R99_WEB_V3_ACTUAL_TAIL_PASS 14 70")
def verify_tail(q,ids,d,inv,a,b):
    c=rd(T/"commands.json");need(c["allExact"]and c["host"]==host(ids)and c["actualTailCommands"]==14 and c["oneActualOfflineInstall"]is True and len(c["commands"])==14,"actual missing tail receipt")
    w=Path(c["work"]);need(w.is_absolute()and not w.is_relative_to(R),"distinct actual tail work root")
    def rec(n,argv,cwd):
        v=rd(T/(n+".command.json"));need(v==dict(name=n,argv=list(map(str,argv)),cwd=str(cwd),exit=0,stdout=M(read(T/(n+".stdout"))),stderr=M(read(T/(n+".stderr"))))and read(T/(n+".exit"))==b"0\n","exact actual command/process "+n);return v
    versions={}
    for n,argv,want in toolspec():
        rec("tool-"+n,argv,R);need(read(T/("tool-"+n+".stdout")).decode().strip()==want and not read(T/("tool-"+n+".stderr")),"actual pinned setup");versions[n]=want
    need(versions==c["versions"]==rd(E/"toolchain.json"),"actual current tool versions")
    need(rec("offline-install",install_command(w/"consumer"),w/"consumer")==c["offlineInstall"],"one actual offline install receipt")
    rows=[rec(n,argv,cwd)for n,argv,cwd in expected(w)]
    need(rows==c["commands"]and all(not read(T/(v["name"]+".stderr"))for v in rows),"all14 genuine current command outcomes")
    log=b"".join(read(T/(v["name"]+".stdout"))for v in rows);need(read(E/"tail.log")==log and M(log)==c["actualCombinedStdout"],"exact actual combined stdout")
    need(read(T/"entry-smoke.stdout")==b"@tria-rs/web: tarball import, WASM init, 48x48 render passed\n@tria-rs/web/gpu: tarball import, WASM init, 48x48 render passed\n","both actual public entry CPU smoke")
    need(rd(T/"installed-before.json")==rd(T/"installed-after.json")=={n:M(v)for n,v in d.items()}and c["installedBefore"]==M(read(T/"installed-before.json"))and c["installedAfter"]==M(read(T/"installed-after.json")),"actual all70 before/after")
    raw,proj,code=projection();need(read(T/"tail-original-source.txt")==raw and read(T/"tail-executed-source.txt")==proj and c["sourceProjection"]==dict(original=M(raw),projected=M(proj),inverseExact=True),"exact original tail projection inverse")
    rawroot=T/"raw";raws=walk(rawroot);need({n:M(v)for n,v in raws.items()}==c["raw"]and len(raws)==9,"exact current actual PNG/JSON and run.mjs raw")
    # Exact run.mjs source comes from the unchanged original included tail code.
    tree=__import__("ast").parse(code)
    calls=[n for n in __import__("ast").walk(tree)if isinstance(n,__import__("ast").Call)and isinstance(n.func,__import__("ast").Attribute)and n.func.attr=="write_text"and isinstance(n.args[0],__import__("ast").Constant)and "48x48 render passed"in str(n.args[0].value)]
    need(len(calls)==1 and read(rawroot/"run.mjs")==calls[0].args[0].value.encode(),"actual run.mjs exact original source")
    first=rd(rawroot/"first-installed/witness.json");need(first==rd(rawroot/"first-source/witness.json")and read(rawroot/"first-source/first.png")==read(rawroot/"first-installed/first.png")and first==load(read(T/"first-source.stdout"))==load(read(T/"first-installed.stdout")),"actual current first source/installed raw exact")
    png(rawroot/"first-source",first,192,144);png(rawroot/"first-installed",first,192,144)
    ribbon=rd(rawroot/"ribbon/witness.json");need(ribbon==load(read(T/"ribbon.stdout"))and len(ribbon["poses"])==3,"three actual ribbon witnesses")
    for p in ribbon["poses"]:png(rawroot/"ribbon",p,192,144)
    sizes=load(read(T/"wasm-size.stdout"))
    need(b=={**inv,"toolchain":versions,**a["witnesses"],"evidenceProvenance":provenance(q,ids,a),"firstCpuWitness":first,"wasm":sizes,"ribbonWitness":ribbon}and len([k for k in b if k.endswith("Witness")])==83,"original81 archived and two current actual tail supplemental report")
    return dict(allExact=True,actualTailCommands=14,oneActualOfflineInstall=True,rawFiles=9,all70InstalledExact=True,actualFirstSourceInstalledExact=True,actualRibbonPoses=3,actualCommands=M(read(T/"commands.json")),actualCombinedStdout=M(log),supplementalReport=M(read(REPORT)),taskInventory=M(read(INVENTORY)))
