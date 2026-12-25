#!/usr/bin/env python3
"""Independent parser-only R42 integrated fresh Web SDK artifact verification.
Usage: script ACTUAL_FRESH.zip PRIOR_R41_FRESH.zip EXACT_SOURCE_REPO PROVIDER.json
Provider must pin the successful actual helper, source commit/tree, run/job,
artifact ID, bytes, digest and attempt. No source changes, network, package
install, browser, compiler, Node or WASM execution.
"""
import base64,hashlib,io,json,re,stat,subprocess,sys,tarfile,tempfile,types,zipfile
from pathlib import Path,PurePosixPath
R41="af0a66214dbf975bb8ef6104b16689741ac92ee1"
EXPECTED_PRODUCER=('8eb61550a5901800500201fadea27e79eeaa9af8', '395158da24ab5766615806bd9d18a9085da942c6', '12f51612134a8a3b7e101f84be181c70328f38e9', '3c48c887c7f3c76d5230fc69c90554d81c1a1c3e', 'tria-r42-clippy-first-fresh-web')
R41_ZIP="6e1efb0207f045ab00dc81b7cf960f6eb3b86e449cab4440865c484fd578ae2d"
R41_REPORT="c73738c23a81acae8880173042124b7ed87efc46c322561878939dfc312789f2"
FIX="c43dece92ee56d9ff65f3d7456203fdc7f103ec5efeb8c07a8bf5112e5e50f1a"
GUARD="09d7068240e41043b22c96a81c63e9f8320d7f09286c0ecc11c94cb424085048"
ADAPTED="2739e8a04ab68a04c73a647b888a2e54e2cf5049ae435833b495eccd2cde990a"
MANUAL=[("18e07fb0e3449214a8aeeeb38ad762a128e21ca66fb358484517d9fc171af6cd",448,3648),
("2163c7f195ad5354f966b275d426eb6c28e6f45f76e763f774662068cc19da72",561,3535),
("2bd565009aecaf1427cf44cceb9fc5ee23450ccf248cc708182657302043e60e",784,3312)]
INSTALLED={"installed-transport":14,"installed-r32-disposed":2,"installed-r32-glb":7,"installed-r32-glb-abi":2,
"installed-r33-texture":14,"installed-r34-canvas":2,"installed-r34-orbit":2,"installed-r35-gl2-late":3,
"installed-r35-nearest":3,"installed-r36-css":2,"installed-r36-gpu":2,"installed-r37-animation":7,
"installed-r37-sun-shadow":10,"installed-r38-default-material":4,"installed-r38-legacy-owner":8,
"installed-r38-reentrant-loss-resize":2,"installed-r39-resolver-buffer":4,"installed-r41-geometry-edges":4,"installed-r42-model-url-options":6}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,why):
    if not v:raise AssertionError(why)
def load(b):return json.loads(b,parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def safe(n):return n==PurePosixPath(n).as_posix()and not n.startswith("/")and ".."not in n.split("/")and "\\"not in n
def exactzip(raw):
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=z.namelist();need(len(names)==len(set(names))==len({n.casefold()for n in names})and all(safe(n)for n in names),"unique safe ZIP paths")
        need(all(not x.is_dir()and stat.S_IFMT(x.external_attr>>16)in (0,stat.S_IFREG)for x in z.infolist())and z.testzip()is None,"regular files and full CRC")
        files={n:z.read(n)for n in names}
    rows={}
    for line in files["SHA256SUMS"].decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  (?:\./)?(.+)",line)
        need(m is not None and safe(m[2])and m[2]not in rows,"unique complete ZIP manifest rows")
        rows[m[2]]=m[1]
    need(set(rows)==set(files)-{"SHA256SUMS"}and all(sha(files[n])==h for n,h in rows.items()),"every full SHA256SUMS row verified")
    return files,{"files":len(files),"manifestRows":len(rows),"manifestSha256":sha(files["SHA256SUMS"]),"bytes":len(raw),"sha256":sha(raw)}
def npm(files):
    report_raw=files["npm/web-package-report.json"];r=load(report_raw)
    tar=files["npm/tria-rs-web-1.0.0.tgz"];need(r["name"]=="@tria-rs/web" and r["version"]=="1.0.0"and r["archiveBytes"]==len(tar)and r["archiveSha256"]==sha(tar),"actual exact npm archive declaration")
    member={}
    with tarfile.open(fileobj=io.BytesIO(tar),mode="r:gz")as t:
        for x in t.getmembers():
            p=x.name.removeprefix("package/");need(x.name=="package/"+p and safe(p),"exact safe npm path")
            if x.isdir():continue
            need(x.isfile()and p not in member,"regular unique npm member");member[p]=t.extractfile(x).read()
    rows={x["path"]:x for x in r["files"]}
    need(len(member)==len(rows)==len(r["files"])==65 and set(member)==set(rows),"actual exact 65 package members")
    need(all(rows[n]=={"path":n,"bytes":len(b),"sha256":sha(b)}for n,b in member.items()),"all npm raw bytes/reported hashes")
    need(sum(map(len,member.values()))==r["unpackedBytes"],"exact unpacked bytes")
    return member,r,report_raw,{"tarBytes":len(tar),"tarSha256":sha(tar),"reportSha256":sha(report_raw),"members":65,"unpackedBytes":r["unpackedBytes"],"toolchain":r["toolchain"]}
def git(repo,*args):return subprocess.check_output(["git","-C",str(repo),*args])
def source_file(repo,commit,path):return git(repo,"show",f"{commit}:{path}")
def binding(files,pkg,repo,source):
    raw=files["wasm/BUILD_BINDING.json"];b=load(raw)
    need(raw==pkg["wasm/BUILD_BINDING.json"]and b["schema"]=="tria-build-input-binding-v1"and b["kind"]=="web"and b["mode"]=="fresh_build","exact actual fresh bound package")
    ins=b["inputs"];outs=b["outputs"]
    need(len(ins["files"])==209 and len(outs)==11,"actual Web209/11 closure")
    need(ins["sha256"]==sha(json.dumps(dict(sorted(ins["files"].items())),separators=(",",":")).encode()),"canonical input digest")
    for path,h in ins["files"].items():need(sha(source_file(repo,source,path))==h,"exact normalized source input "+path)
    for path,h in outs.items():
        need(path.startswith("packages/tria-web/"),"canonical output path");n=path.removeprefix("packages/tria-web/")
        need(sha(files[n])==h and files[n]==pkg[n],"actual exact generated producer/package output "+n)
    stamp=files["wasm/SOURCES.sha256"];need(stamp==pkg["wasm/SOURCES.sha256"],"exact producer/package stamp")
    rows={}
    for line in stamp.decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  (.+)",line);need(m and m[2]not in rows,"unique stamp row");rows[m[2]]=m[1]
    need(rows=={**ins["files"],**outs},"combined 209+11 exact checksum stamp")
    inv=load(files["evidence/web-binding-inventory.json"])
    need(inv["mode"]=="fresh_build"and inv["verified_exact_source"]==source and inv["bound_input_sha256"]==ins["sha256"]and inv["inputs"]==209 and inv["outputs"]==11,"actual source-bound inventory")
    # Every non-generated published source/example/metadata path must match
    # normalized source, not a stale compiled package or worktree.
    for n,v in pkg.items():
        if n.startswith("dist/")or n.startswith("wasm/")or "packages/tria-web/"+n in outs:continue
        need(v==source_file(repo,source,"packages/tria-web/"+n),"exact non-generated package source "+n)
    return {"inputFiles":209,"outputFiles":11,"bindingSha256":sha(raw),"inputSha256":ins["sha256"],"stampSha256":sha(stamp),"allSourceInputsActualExact":True}
def uleb(b,i,end):
    value=0;shift=0
    for _ in range(5):
        need(i<end,"truncated Wasm LEB");v=b[i];i+=1;value|=(v&127)<<shift
        if not v&128:need(value<=0xffffffff,"u32 Wasm");return value,i
        shift+=7
    raise AssertionError("overflow Wasm LEB")
def wasm_exports(b):
    need(b[:8]==b"\0asm\x01\0\0\0","actual Wasm module signature")
    i=8;exports={}
    while i<len(b):
        sec=b[i];i+=1;n,i=uleb(b,i,len(b));end=i+n;need(end<=len(b),"complete Wasm section")
        if sec==7:
            count,j=uleb(b,i,end)
            for _ in range(count):
                k,j=uleb(b,j,end);need(j+k+1<=end,"complete Wasm export")
                name=b[j:j+k].decode();j+=k;kind=b[j];j+=1;idx,j=uleb(b,j,end)
                need(name not in exports,"unique export");exports[name]=(kind,idx)
            need(j==end,"complete export section")
        i=end
    return exports
def tap(log,count,plan=None):
    lines=log.decode().splitlines();plan=count if plan is None else plan
    need(lines.count("TAP version 13")==1 and lines.count(f"1..{plan}")==1,"exact TAP top-level plan")
    summary={"tests":count,"suites":0,"pass":count,"fail":0,"cancelled":0,"skipped":0,"todo":0}
    for k,n in summary.items():need([l for l in lines if l.startswith("# "+k+" ")]==[f"# {k} {n}"],"exact TAP summary "+k)
    need(not any(re.match(r"^not ok \d+ - ",l)for l in lines),"no failed TAP test")
    return summary
def adapt(src):
    pairs=[(b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
    need(len(src)==11464 and sha(src)==FIX,"exact original fixture");a=src
    for old,new in pairs:need(a.count(old)==1 and a.count(new)==0,"unique four imports/URLs");a=a.replace(old,new)
    inv=a
    for old,new in reversed(pairs):need(inv.count(new)==1,"unique inverse");inv=inv.replace(new,old)
    need(inv==src and len(a)==11492 and sha(a)==ADAPTED,"exact inverse adapted bytes");return a
# Exact additional parser-only owner functions; merged into the R41-audit-derived
# R42 draft by a local byte-anchor transform, not imported by product code.
R42_FIX="a8c64c37774fcb57e2f2c03409272142a3a75b6c81855d734b26a18f8c1278b0"
R42_GUARD="af1ad8205e9ac2059110b7e8e5492f8eb32450f594f99b2638acfbed6a0f251b"
R42_ADAPTED="50075537ff110d307d101bfa047fcc886008294572081437314a3684dbb616e4"
R42_MODEL="749c8e76195df78ff2534af12a4fb3bc441329527d3aa46b9eaf5a00a536cb69"
R42_FIXTURES={'gltf':{'bytes':717,'sha256':'76e4ea8203a55ee38a0e6be8331d7e57b40fe8ae2e1ed656bf3f666bfb0754d0'},'glb':{'bytes':676,'sha256':'7081c9ce5ca4b2148f5d7f9b5760501e49ce7e9551eb0c1f651c33e7fe358bf7'}}
R42_IMAGES={'origin':(36,'1533f09a2968a24a39de8f03d41d22b273102d7a8bea45a709b528e83a032341'),'placed':(16,'6e29cc0eb0f45c5b03a595b2c40db0451eb59a9aa9383a085c47ceb9375570b1'),'hidden':(0,'df894663e850afa3619ed3d3825d9d1c6520f15fcd76aac25c4407c405fa8cfe')}
R42_PAIRS=[(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),(b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
R42_SUCCESS_FILES=("focused-r42-model-url-options.log","focused-r42-model-url-options.exit","focused-r42-model-url-options-guard.exit","focused-r42-model-url-options-receipt.json","installed-r42-model-url-options.test.mjs","installed-r42-model-url-options-adaptation.json","installed-r42-model-url-options-resolution.json","installed-r42-model-url-options.log","installed-r42-model-url-options.exit","installed-r42-model-url-options-guard.exit","installed-r42-model-url-options-receipt.json","installed-r42-post-inventory.json")
def adapt_r42(src):
    need(len(src)==13473 and sha(src)==R42_FIX,"exact R42 original source fixture")
    a=src
    for x,y in R42_PAIRS:need(a.count(x)==1 and a.count(y)==0,"unique three R42 installed literal edits");a=a.replace(x,y)
    inv=a
    for x,y in reversed(R42_PAIRS):need(inv.count(y)==1,"R42 exact inverse literal");inv=inv.replace(y,x)
    need(inv==src and len(a)==13500 and sha(a)==R42_ADAPTED,"exact R42 installed adapter and inverse");return a
def original_guard_r42(module,raw,rc,stored,want):
    actual=module.runtime(raw.decode(),rc)
    receipt={'schema':1,'classification':'inconclusive','classificationVerified':False,'targetPass':False,'logSha256':sha(raw)};receipt.update(actual)
    need((json.dumps(receipt,indent=2)+'\n').encode()==stored,"original R42 raw strict guard replay byte-identical")
    need(receipt['classification']==want and receipt['classificationVerified']is True and receipt['targetPass']is(rc==0)and receipt['originalExit']==rc,"actual R42 exact classification/exit")
    need(receipt['fixture']==R42_FIXTURES and (receipt['positiveTests'],receipt['targetTests'],receipt['fullRgbaBuffers'],receipt['fullSceneDocuments'])==(2,4,26,26),"actual complete R42 independent input/scene/full-RGBA controls")
    need(receipt['tapSummary']=={'tests':6,'suites':0,'pass':6 if rc==0 else 2,'fail':0 if rc==0 else 4,'cancelled':0,'skipped':0,'todo':0},"actual exact R42 TAP outcome")
    return receipt
def independent_r42_frames(log):
    # Independent byte reconstruction from actual pixel center world positions
    # at fixed camera depth, not original guard expected_rgba or another render.
    import math
    rows={};raw_records=[]
    for line in log.decode().splitlines():
        if not line.startswith('# R42_MODEL_URL_OPTIONS_WITNESS '):continue
        w=load(base64.b64decode(line.split(' ',2)[2],validate=True));key=(w['format'],w['case'],w['label']);need(key not in rows,"unique R42 actual full record")
        c=w['record'];rgba=base64.b64decode(c['rgba'],validate=True);scene=base64.b64decode(c['scene'],validate=True);bounds=c['bounds'];want=bytearray()
        for y in range(32):
            for x in range(32):
                xx=((x+.5)/16-1)*4*math.tan(math.pi/6);yy=(1-(y+.5)/16)*4*math.tan(math.pi/6)
                red=c['visible'] and bounds['min'][0]<xx<bounds['max'][0] and bounds['min'][1]<yy<bounds['max'][1];want.extend((255 if red else 0,0,0,255))
        name='hidden'if not c['visible']else'placed'if c['world']==[1,0,0]else'origin'
        need(len(rgba)==4096 and rgba==bytes(want)and (c['red'],sha(rgba))==R42_IMAGES[name] and c['rgbaSha256']==sha(rgba),"actual independent R42 complete analytic pixels and known SHA")
        need(c['before']['sceneSha256']==c['after']['sceneSha256']==sha(scene)and c['before']['frame']==0 and c['after']['frame']==1,"actual full scene digest, no hidden draw")
        nodes=load(scene)['nodes'];need(len(nodes)==3 and nodes[1]['name']==c['name']and nodes[1].get('parent')==c['above'],"actual independent scene identity/root parent")
        rows[key]=c;raw_records.append(w)
    need(len(rows)==26,"26 complete independent actual R42 raw records")
    return rows,raw_records
def r35_strict_type_replay(files,prior):
    # Retained six public Offscreen declarations independently checked from
    # exact actual raw compiler logs + original config/source, same package.
    e=lambda n:files['evidence/'+n];r=load(e('installed-r35-offscreen-types-receipt.json'))
    need(r['compiler']=='6.0.2' and (r['positiveCases'],r['negativeCases'],r['publicResolutionRows'])==(4,2,12),"retained six actual Offscreen declaration cases")
    need([(x['mode'],x['kind'],x['exit'])for x in r['cases']]==[(m,k,2 if k=='invalid'else 0)for m in ('bundler','nodenext')for k in ('html','offscreen','invalid')],"retained exact six compiler exits/order")
    expected={'@tria-rs/web':'dist/index.d.ts','@tria-rs/web/gpu':'dist/gpu.d.ts'};roots=set()
    for row in r['cases']:
        mode,kind=row['mode'],row['kind'];name=f'r35-offscreen-type-{kind}.ts';prefix=f'installed-r35-offscreen-{mode}-{kind}'
        src=e('installed-'+name);cfg=e(prefix+'.tsconfig.json');stdout=e(prefix+'.stdout.log');stderr=e(prefix+'.stderr.log')
        need(src==prior['evidence/installed-'+name] and cfg==prior['evidence/'+prefix+'.tsconfig.json'],"exact retained accepted R35 type fixture/config bytes")
        need([sha(x)for x in (src,cfg,stdout,stderr)]==[row[k]for k in ('sourceSha256','configSha256','stdoutSha256','stderrSha256')],"actual raw compiler receipt digests")
        cfgj=load(cfg);co=cfgj['compilerOptions'];need(cfgj['include']==[name]and co=={'target':'ES2022','lib':['ES2022','DOM','ESNext.Disposable'],'module':'ESNext'if mode=='bundler'else'NodeNext','moduleResolution':'Bundler'if mode=='bundler'else'NodeNext','strict':True,'skipLibCheck':False,'noEmit':True,'types':[]},"exact retained strict TypeScript options")
        log=(stdout+stderr).decode();errs=[]
        for line in log.splitlines():
            if not re.search(r'\berror TS\d+:',line):continue
            m=re.fullmatch(r'(.+)\((\d+),(\d+)\): error TS(\d+): (.*)',line);need(m is not None,"exact compiler diagnostic line")
            errs.append({'file':Path(m[1]).name,'line':int(m[2]),'column':int(m[3]),'code':int(m[4]),'message':m[5]})
        need(errs==row['diagnostics'],"actual exact raw Offscreen diagnostics")
        if kind=='invalid':
            need(len(errs)==2,"exact two structural invalid cases")
            for pos,d in zip((4,5),errs):
                need(d['file']==name and d['line']==pos and d['column']==src.decode().splitlines()[pos-1].rfind('target')+1 and d['code']==2345 and re.fullmatch(r"Argument of type '\{ width: number; height: number; \}' is not assignable to parameter of type 'HTMLCanvasElement \| OffscreenCanvas'\.",d['message']),"precise retained TS2345")
        else:need(errs==[],"healthy installed declaration case")
        raw_res=re.findall(r"Module name '(@tria-rs/web(?:/gpu)?)' was successfully resolved to '([^']+)'",log)
        need(len(raw_res)==2 and {s for s,p in raw_res}==set(expected),"two genuine installed public resolutions")
        norm=[]
        for spec,path in raw_res:
            suffix='/node_modules/@tria-rs/web/'+expected[spec];need(path.endswith(suffix) and path.startswith('/')and '..'not in path.split('/'),"not source resolver escape")
            roots.add(path[:-len(expected[spec])]);norm.append({'specifier':spec,'member':expected[spec]})
        need(norm==row['resolutions'],"raw installed path trace equals actual receipt")
    need(len(roots)==1,"all six Offscreen cases same exact installed package directory")
    return r

def r42_owner(files,prior,pkg,report,repo,source):
    e=lambda n:files['evidence/'+n];j=lambda n:load(e(n))
    need(all('evidence/'+n in files for n in R42_SUCCESS_FILES),"all twelve exact R42 successful evidence paths")
    need(not any('evidence/'+n in files for n in ('focused-r42-model-url-options-guard.log','installed-r42-model-url-options-guard.log')),"no duplicate guard stdout in successful evidence")
    src=source_file(repo,source,'packages/tria-web/test/r42-model-url-options.test.mjs');guard=source_file(repo,source,'scripts/verify-r42-model-url-options.py')
    need(len(guard)==18742 and sha(guard)==R42_GUARD,"exact original R42 unchanged guard bytes")
    module=types.ModuleType('r42_guard');exec(compile(guard,'r42-geometry-options-guard.py','exec'),module.__dict__)
    a=adapt_r42(src);need(a==e('installed-r42-model-url-options.test.mjs'),"actual exact installed R42 adapted fixture bytes")
    want={'archiveSha256':report['archiveSha256'],'installedMembers':65,'sourceBytes':13473,'sourceSha256':R42_FIX,'adaptedBytes':13500,'adaptedSha256':R42_ADAPTED,'inverseExact':True,'literalReplacements':3,'declaredTests':6}
    need(j('installed-r42-model-url-options-adaptation.json')==want,"actual exact R42 adapter receipt")
    res=j('installed-r42-model-url-options-resolution.json');want_map={'@tria-rs/web/gpu':'dist/gpu.js','@tria-rs/web/wasm/tria_wasm_gpu.js':'wasm/tria_wasm_gpu.js','@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm':'wasm/tria_wasm_gpu_bg.wasm'};rows=res['rows']
    need(res['node']==report['toolchain']['node'] and len(rows)==3 and {r['specifier']:r['member']for r in rows}==want_map and all(r['bytes']==len(pkg[r['member']])and r['sha256']==sha(pkg[r['member']])for r in rows),"actual exact three installed asset entry/glue/WASM resolution bytes")
    # The already measured local baseline and source correction are separate
    # from this newly hosted actual source+installed package replay.
    local=[];local_rows=[]
    for n,h,size,count,logname,exitname,recname,want,rc in (
      ('baseline-original.zip','30df39ee5268cc877dbafb9ed97ae69e4d538d3e505e0527caa1eaa954ac3e2b',59791,13,'r42-model-url-options.log','r42-model-url-options.exit','r42-model-url-options-receipt.json','confirmed_guarded_red',1),
      ('corrected-source-original.zip','da53b25748c506e2fa7df98507effb37449e123202c93d26cae3eacbd492aae9',43445,11,'r42-model-url-options-source.log','r42-model-url-options-source.exit','r42-model-url-options-source-receipt.json','no_gap_observed',0)):
        raw=source_file(repo,source,'docs/evidence/r42-model-url-options-local/'+n);need(len(raw)==size and sha(raw)==h,"exact prior local canonical archive "+n);lf,li=exactzip(raw);need(li['files']==count and int(lf[exitname])==rc and int(lf['guard.exit'])==0,"prior original exact local exits/manifest")
        r=original_guard_r42(module,lf[logname],rc,lf[recname],want);lr,_=independent_r42_frames(lf[logname]);local_rows.append(lr)
        local.append({'archive':li,'classification':want,'originalExit':rc,'guardExit':0,'receiptSha256':sha(lf[recname]),'actualFullAnalyticRgba':26})
        if rc==1:
            need(lf['installed-r42-model-url-options.test.mjs']==a and lf['web-package-report.json']==prior['npm/web-package-report.json'],"original exact installed previous-package baseline binding")
            before,after=load(lf['installed-pre.json']),load(lf['installed-post.json']);need(before['files']==after['files']=={v['path']:v for v in load(lf['web-package-report.json'])['files']} and len(before['files'])==65 and after['sameAllBytesBeforeAfter']is True,"prior actual installed exact65 before/after")
        else:
            need(tap(lf['prior-model-transport-source.log'],41)['pass']==41 and int(lf['prior-model-transport-source.exit'])==0,"prior actual local scoped41 controls")
            need(load(lf['wasm-pre.json'])['files']==load(lf['wasm-post.json'])['files'],"prior actual local unchanged R41 WASM")
    unchanged=[k for k in local_rows[0]if k[1]=='controls'or(k[1]=='getters'and k[2].startswith('direct-'))or(k[1]=='default'and k[2]=='url-absent')]
    need(len(unchanged)==20 and all(local_rows[0][k]==local_rows[1][k]for k in unchanged),"original exact 20 unaffected local actual controls")
    receipts=[];actual=[]
    for label in ('focused-r42-model-url-options','installed-r42-model-url-options'):
        log=e(label+'.log');rc=int(e(label+'.exit'));need(rc==0 and int(e(label+'-guard.exit'))==0,"actual hosted fresh R42 original and guard exits")
        r=original_guard_r42(module,log,rc,e(label+'-receipt.json'),'no_gap_observed');hrows,raw_records=independent_r42_frames(log)
        need(r['variants']==['control','green','green','control','green','green'],"actual corrected both format classifications")
        # Node differs between local and hosted. Require exact entire *semantic*
        # observation and full raw/scene bytes; chunk partition need not be
        # fixed across Node versions. Within hosted source/install require all.
        for k in hrows:
            stable=lambda x:{n:v for n,v in x.items()if n!='progress'}
            need(stable(hrows[k])==stable(local_rows[1][k]),"actual corrected local/hosted full raw and semantic parity "+str(k))
        receipts.append(r);actual.append((hrows,raw_records))
    need(receipts[0]['witnesses']==receipts[1]['witnesses'] and actual[0]==actual[1],"actual hosted source and installed entire full raw witness byte/value equality")
    old_post=j('installed-r41-post-inventory.json');post=j('installed-r42-post-inventory.json')
    need(old_post['archiveSha256']==report['archiveSha256']and post['archiveSha256']==report['archiveSha256'] and post['installedMembers']==65 and post['sameAllBytesAfterAll98NodeCasesAndTwelveNamedTypeCompilerCases']is True and post['sourceAndInstalledR42WitnessesExact']is True and (post['newR42NodeCases'],post['newR42FullRgbaBuffersPerView'],post['newR42FullSceneDocumentsPerView'],post['newR42ModuleResolutions'])==(6,26,26,3),"actual exact final 65 installed member rehash after all98 +12 cases")
    compact_rows=[{'format':k[0],'case':k[1],'label':k[2],'name':v['name'],'parent':v['above'],'world':v['world'],'visible':v['visible'],'nativeLights':v['raw']['lights'],'red':v['red'],'rgbaSha256':v['rgbaSha256'],'sceneSha256':v['after']['sceneSha256']}for k,v in actual[0][0].items()]
    return {'priorLocalActual':local,'prior20UnchangedControlsExact':True,'source':{'receiptSha256':sha(e('focused-r42-model-url-options-receipt.json')),'logSha256':receipts[0]['logSha256'],'tapSummary':receipts[0]['tapSummary']},'installed':{'receiptSha256':sha(e('installed-r42-model-url-options-receipt.json')),'logSha256':receipts[1]['logSha256'],'tapSummary':receipts[1]['tapSummary']},'fullRgbaEach':26,'fullScenesEach':26,'actualStrictOriginalGuardReplayedBoth':True,'sourceAndInstalledFullRawWitnessesExact':True,'localHostedSemanticAndRawEquality':True,'newInstalledResolutions':rows,'installedAdaptation':want,'post':post,'actualRows':compact_rows}

def main(argv):
    current,prior,repo,provider=map(Path,argv);meta=load(provider.read_bytes())
    need(EXPECTED_PRODUCER is not None,"UNBOUND R42 actual provider: root must supply exact successful source/helper pins before audit")
    need(meta["conclusion"]=="success"and meta["artifactName"].startswith("tria-r42-clippy-first-fresh-web")and meta["attempt"]>=1,"actual successful exact producer provider")
    source=meta["source"];tree=meta["sourceTree"];helper=meta["head"]
    need((source,tree,helper,meta["helperTree"],meta["artifactName"])==EXPECTED_PRODUCER,"exact authorized fresh R42 producer and helper rather than failed/stale attempts")
    need(git(repo,"rev-parse",source+"^{tree}").decode().strip()==tree and subprocess.run(["git","-C",str(repo),"merge-base","--is-ancestor",R41,source]).returncode==0,"accepted R41 ancestry, exact normalized source")
    raw=current.read_bytes();need(len(raw)==meta["bytes"]and sha(raw)==meta["sha256"],"single provider artifact outer digest")
    files,zipinv=exactzip(raw);old_raw=prior.read_bytes();need(sha(old_raw)==R41_ZIP and len(old_raw)==5069148,"exact prior actual producer")
    old,old_inv=exactzip(old_raw);old_pkg,old_report,old_rb,prior_npm=npm(old)
    need(sha(old_rb)==R41_REPORT and old_inv["files"]==286 and old_inv["manifestRows"]==285 and old_inv["manifestSha256"]=="7b4cf6d8929b2050ec0e6c2a38e5e480e26aab261e4e91efc4229958af0a4ea8","actual prior accepted R41 report and manifest")
    pkg,report,rb,npm_inv=npm(files)
    need(files["source-commit.txt"].decode().strip()==source,"actual fresh source identity")
    lines=files["evidence/source.txt"].decode().splitlines();need(lines[:4]==[helper,meta["helperTree"],source,tree],"actual helper/producer receipt")
    need(set(files["evidence/helper-paths.txt"].decode().splitlines())=={".github/workflows/ci.yml",meta["workflow"]},"temporary helper-only paths")
    bi=binding(files,pkg,repo,source)
    dist_delta=sorted(n for n in pkg if n.startswith("dist/")and pkg[n]!=old_pkg[n])
    need(set(pkg)==set(old_pkg)and dist_delta==["dist/models.js","dist/models.js.map"],"exact R42 model-only emitted SDK delta")
    need(sorted(n for n in pkg if n.startswith("src/")and pkg[n]!=old_pkg[n])==["src/models.ts"]and len(pkg["src/models.ts"])==10898 and sha(pkg["src/models.ts"])==R42_MODEL,"exact corrected published model TS source only")
    need(all(pkg[n]==old_pkg[n]for n in ("dist/models.d.ts","dist/engine.d.ts","dist/engine.js","dist/engine.js.map","dist/types.d.ts")),"public model declaration unchanged, retained R41 geometry declarations/emission")
    need(sha(source_file(repo,source,"packages/tria-web/tsconfig.json"))=="8c556da3e8185816a118a4e1b8f422d85e200f8b0ad8b4cd5c6c22c2ac9a0404" and sha(source_file(repo,source,"packages/tria-web/package-lock.json"))=="c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037" and report["toolchain"]["typescript"]=="Version 6.0.2","exact retained strict TS options/compiler pin")
    need(pkg["dist/images.js"]==old_pkg["dist/images.js"]and pkg["dist/images.js.map"]==old_pkg["dist/images.js.map"]and pkg["dist/asset-transport.js"]==old_pkg["dist/asset-transport.js"],"prior R39/R40 exact unchanged runtime emission")
    need(b"edges(id: GeometryId, angleRadians?: number): GeometryId;"in pkg["dist/engine.d.ts"]and b" | HTMLVideoElement | VideoFrame;"in pkg["dist/types.d.ts"],"actual public installed declaration, retained VideoFrame")
    e=lambda n:files["evidence/"+n];j=lambda n:load(e(n))
    raw_receipt=j("r41-edges-raw-exports.json")["rows"];need(len(raw_receipt)==2,"two actual fresh raw module smoke rows")
    raw_rows=[]
    for i,suffix in enumerate(("","_gpu")):
        m="tria_wasm"+suffix
        full=pkg[f"wasm/{m}_bg.wasm"];exports=wasm_exports(full)
        need(exports.get("triaengine_geometry_edges",(None,))[0]==0 and b"geometry_edges(id: number, angle_radians: number): number;"in pkg[f"wasm/{m}.d.ts"]and b"geometry_edges("in pkg[f"wasm/{m}.js"],"actual raw module export/declaration/glue")
        row=raw_receipt[i]
        need(row["entry"]==("base"if i==0 else"asset-module")and row["module"]==f"./wasm/{m}_bg.wasm"and row["wasmBytes"]==len(full)and row["wasmSha256"]==sha(full),"actual raw module bytes same packed binding")
        need(row["rawExport"]=="triaengine_geometry_edges"and row["sourceInfo"]==[4,6,-1,-1,0,1,1,0]and row["lineInfo"]==[8,8,-1,-1,0,1,1,0]and row["ids"]==list(range(row["ids"][0],row["ids"][0]+3))and row["exactF64Rejections"]==5 and all(row[k]is True for k in ("nonTriangleRejected","retiredRejected","snapshotSurvivesSourceRemoval","priorStateUnchanged")),"actual direct raw f64/outline/ownership controls")
        raw_rows.append({"entry":row["entry"],"bytes":len(full),"sha256":sha(full),"exportIndex":exports["triaengine_geometry_edges"][1]})
    host=e("r41-host-raw-geometry-edges.log").decode()
    expected_names={"geometry::tests::r41_edges_are_independent_local_border_and_crease_geometry","geometry::tests::r41_edges_reject_before_geometry_allocation_or_scene_mutation"}
    need(set(re.findall(r"(?m)^test (geometry::tests::r41_edges_\w+) \.\.\. ok\s*$",host))==expected_names and len(re.findall(r"(?m)^test geometry::tests::r41_edges_\w+ \.\.\. ok\s*$",host))==2,"actual two native raw tests")
    need(re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",host)==[("2","0","0","0","70")],"exact native actual count")
    for name in ("r35-host-raw-nearest.log","r40-host-raw-secondary-uv.log"):
        need(re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",e(name).decode())==[("1","0","0","0","71")],"retained exact host fixture "+name)
    aggregate=tap(e("sdk.log"),364,348);installed_counts={n:tap(e(n+".log"),c)for n,c in INSTALLED.items()};need(sum(INSTALLED.values())==98,"98 actual installed tests")
    src=source_file(repo,source,"packages/tria-web/test/r41-geometry-edges.test.mjs")
    g=source_file(repo,source,"scripts/verify-r41-geometry-edges.py");need(sha(g)==GUARD,"exact corrected guard")
    module=types.ModuleType("guard");exec(compile(g,"r41-geometry-edges-guard.py","exec"),module.__dict__)
    a=adapt(src);need(a==e("installed-r41-geometry-edges.test.mjs"),"exact actual installed fixture adaptation")
    ar=j("installed-r41-geometry-edges-adaptation.json");need(ar["archiveSha256"]==report["archiveSha256"] and ar["sourceSha256"]==sha(src)and ar["adaptedSha256"]==sha(a) and ar["inverseExact"]is True and ar["literalReplacements"]==4 and ar["installedMembers"]==65,"actual installed adaptation receipt")
    res=j("installed-r41-geometry-edges-resolution.json")["rows"]
    expected={"@tria-rs/web":"dist/index.js","@tria-rs/web/gpu":"dist/gpu.js","@tria-rs/web/wasm/tria_wasm_bg.wasm":"wasm/tria_wasm_bg.wasm","@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm":"wasm/tria_wasm_gpu_bg.wasm"}
    need(len(res)==4 and {r["specifier"]:r["member"]for r in res}==expected and all(r["bytes"]==len(pkg[r["member"]])and r["sha256"]==sha(pkg[r["member"]])for r in res),"actual package resolution exact four members")
    runtime=[]
    for label in ("focused-r41-geometry-edges","installed-r41-geometry-edges"):
        log=e(label+".log");rc=int(e(label+".exit"))
        result=module.runtime(log.decode(),rc)
        receipt={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False};receipt.update(result,logSha256=sha(log))
        need(module.jsonbytes(receipt)==e(label+"-receipt.json")and receipt["classification"]=="no_gap_observed"and receipt["targetPass"]is True and rc==0 and receipt["fullRgbaBuffers"]==14,"actual strict independent corrected runtime receipt "+label)
        for i in (0,2):
            manual,target=result["witnesses"][i:i+2]
            need([(manual[k]["sha256"],manual[k]["red"],manual[k]["black"])for k in ("manual","diagonal","filled")]==MANUAL,"retained exact original actual manual RGBA controls")
            need(all(target[k]["sha256"]==MANUAL[0][0]for k in ("before","actual","unchanged","snapshot")),"actual exact new derived line vs independent reference")
        runtime.append(receipt)
    need(runtime[0]["witnesses"]==runtime[1]["witnesses"],"source and installed entire actual witness equality")
    pref="evidence/installed-r41-geometry-edges-types/"
    compiler={n.removeprefix(pref):v for n,v in files.items()if n.startswith(pref)}
    need(len(compiler)==29,"complete actual strict compiler files")
    with tempfile.TemporaryDirectory()as tmp:
        dst=Path(tmp)
        for n,b in compiler.items():need(safe(n)and "/"not in n,"safe compiler receipt");(dst/n).write_bytes(b)
        tr=module.types(dst);trc=int(e("installed-r41-geometry-edges-types.exit"))
        need(tr["classification"]=="no_gap_observed"and trc==0 and [r["exit"]for r in tr["cases"]]==[0,0,2,0,0,2],"actual independent installed strict declaration result")
    runner={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}; runner.update(tr)
    need(module.jsonbytes(runner)==compiler["run-summary.json"]==e("installed-r41-geometry-edges-types.log"),"actual original type runner byte identical")
    type_receipt={**runner,"originalExit":trc}
    need(module.jsonbytes(type_receipt)==e("installed-r41-geometry-edges-types-receipt.json"),"actual independent type receipt byte identical")
    # Retained historical R39 ownership check independently, not just counts.
    rg=source_file(repo,source,"scripts/verify-r39-custom-resolver-buffer-ownership.py");rmod=types.ModuleType("r39guard");exec(compile(rg,"r39-guard.py","exec"),rmod.__dict__)
    old_rows=[]
    for label in ("focused-r39-resolver-buffer","installed-r39-resolver-buffer"):
        log=e(label+".log");rc=int(e(label+".exit"));r=rmod.classify(log.decode(),rc);old_rows.append(r)
        wanted={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False};wanted.update(r,logSha256=sha(log))
        need(load(e(label+"-receipt.json"))==wanted and r["classification"]=="no_gap_observed"and r["returnedBytesTotal"]==72 and r["witnesses"][3]["rawAttempts"]==0,"retained actual prior R39 resolver")
    need(old_rows[0]["witnesses"]==old_rows[1]["witnesses"],"retained exact source/installed prior ownership")
    prior_post=j("installed-r39-post-inventory.json")
    post=j("installed-r41-post-inventory.json")
    need(prior_post["installedMembers"]==65 and prior_post["sameAllBytesAfterAll88NodeCasesAndSixTypeCompilerCases"]is True,"retained prior checkpoint")
    need(post["installedMembers"]==65 and post["sameAllBytesAfterAll92NodeCasesAndTwelveNamedTypeCompilerCases"]is True and post["sourceAndInstalledR41WitnessesExact"]is True and post["newR41NodeCases"]==4 and post["newR41NamedTypeCases"]==6 and post["newR41PublicDeclarationResolutionRows"]==12 and post["archiveSha256"]==report["archiveSha256"],"actual package65 post all owner controls")
    offscreen=r35_strict_type_replay(files,old)
    new=r42_owner(files,old,pkg,report,repo,source)
    tsc=e("typescript.log").decode();need("> @tria-rs/web@1.0.0 build"in tsc and "> tsc"in tsc and not re.search(r"\berror TS\d+:|npm ERR!",tsc),"actual strict TypeScript build raw log")
    smoke=e("enhanced-consumer-smoke.log").decode().splitlines();need(smoke==["ab85d598d66a8068875ad1ec3980154b1ddff40eb02c290221d93c7001fc7f55  scripts/npm_consumer_types.ts","Packed strict declarations passed: Bundler","Packed strict declarations passed: NodeNext"],"retained actual generic installed strict declaration smoke")
    ni=j("npm-inventory.json");need(ni["members"]==65 and ni["exactTsDistChangedMembers"]==dist_delta and ni["priorR41ReportSha256"]==R41_REPORT and ni["actualTsDistOutputs"]=={n:[len(pkg[n]),sha(pkg[n])]for n in dist_delta},"actual emitted package comparison receipt")
    return dict(schema=1,scope="Independent R42 original fresh package/archive parser-only verification: actual hosted SDK/new model URL options, retained R41 raw edges and installed type/owner controls; CPU both relevant entries, no browser or hardware GPU claim, no runtime rerun",
        provider=meta,archive=zipinv,priorArchive=old_inv,npm=npm_inv,priorNpm=prior_npm,binding=bi,exactTsDistDelta=dist_delta,rawAbi=raw_rows,
        nativeTests=sorted(expected_names),sourceSdk=aggregate,installedTests=sum(INSTALLED.values()),installedPerTest=installed_counts,
        priorR39ResolverReplayed=True,priorR40ImageEmissionExact=True,actualFocusedSource=runtime[0],actualInstalled=runtime[1],
        actualStrictInstalledTypes=type_receipt,retainedR35OffscreenStrictTypes=offscreen,retainedR41PackagePost=post,r42ModelUrlOptions=new,packagePost=new["post"],allExact=True)
if __name__=="__main__":
    try:print(json.dumps(main(sys.argv[1:]),indent=2))
    except Exception as ex:print(json.dumps({"allExact":False,"error":str(ex)or type(ex).__name__},indent=2));raise
