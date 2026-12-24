#!/usr/bin/env python3
"""Independent R35 actual GL2 archive audit, no browser, native, npm or renderer execution."""
import argparse,collections,hashlib,io,json,stat,subprocess,sys,tarfile,tempfile,zipfile
from pathlib import Path,PurePosixPath
from PIL import Image
D=lambda b:hashlib.sha256(b).hexdigest()
def need(v,msg):
    if not v:raise ValueError(msg)
def read_pic(raw,w,h):
    need(len(raw)==w*h*4,'physical RGBA size')
    i=4*((h//2)*w+w//2);c=list(raw[i:i+4]);coverage=sum(raw[j:j+4]!=b'\0\0\0\xff' for j in range(0,len(raw),4))
    need(0<coverage<w*h and all(abs(a-b)<=5 for a,b in zip(c,[0,0,255,255],strict=True)),'actual visible blue fixture')
    return {'sha256':D(raw),'covered':coverage,'center':c}
def audit(a):
    raw=a.archive.read_bytes();need(len(raw)==a.bytes and D(raw)==a.sha256,'original shared artifact size and SHA')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=set();fold=set()
        for x in z.infolist():
            n=x.filename;p=PurePosixPath(n.rstrip('/'))
            need(str(p)==n.rstrip('/') and not p.is_absolute() and '..' not in p.parts and '\\' not in n and n.casefold() not in fold,'safe normalized unique archive paths')
            fold.add(n.casefold());need(stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFDIR if x.is_dir() else stat.S_IFREG),'regular archive member')
            if not x.is_dir():names.add(n)
        need(z.testzip() is None and sum(x.file_size for x in z.infolist())<128*1024*1024,'CRC and bounded archive')
        manifest={}
        for line in z.read('SHA256SUMS').decode().splitlines():
            h,n=line.split('  ',1);n=n.removeprefix('./');need(n not in manifest and D(z.read(n))==h,'actual manifest member SHA');manifest[n]=h
        need(set(manifest)==names-{'SHA256SUMS'},'whole original manifest coverage')
        j=lambda n:json.loads(z.read(n))
        source=z.read('source.txt').decode().splitlines()
        need(source==['3b0b80c3c974041995f8697b73e53d21a54b755a','de41b9bbca8240f1620a4d86e080ac976961ba2f','41f1a71897c2fe1458b3f8b2890a969afdfcb90b','22401995b4d51289ae8817922d3a19b8eb685344','a1d4f39848511f132490359a2126d284608c3c60','ec776386c8eb1feddf6d395c3bf2e114313c3489'],'actual exact source/test/helper lineage')
        verified=j('original-package-verification.json')
        need(verified['artifact']=='3d4c8cb8f4ac172a8a92ba3b99b57f5c64d833a31a808dd2d75d5b7b1da4441f' and verified['zipMembers']==116 and verified['manifestRows']==115 and verified['npmSha256']=='18c0a92cb9769fcce483d6dd3d143d493a787ef2e9d5c9c96f6597c38bf8ae15' and verified['npmMembers']==65 and verified['exactPackageSourceAndRawOutputs'] is True,'actual original verified package')
        raw_fresh=a.fresh.read_bytes();need(len(raw_fresh)==4838628 and D(raw_fresh)==verified['artifact'],'original producer ZIP')
        with zipfile.ZipFile(io.BytesIO(raw_fresh)) as fresh:
            need(fresh.testzip() is None and fresh.read('npm/web-package-report.json')==z.read('npm-web-package-report.json'),'exact original report bytes')
            package=j('npm-web-package-report.json')
            tb=fresh.read('npm/'+package['archive']);need(D(tb)==verified['npmSha256'] and len(tb)==2415282,'original npm exact bytes')
            want={q['path']:[q['bytes'],q['sha256']] for q in package['files']}
            actual={}
            with tarfile.open(fileobj=io.BytesIO(tb),mode='r:gz') as tar:
                for q in tar.getmembers():
                    need(q.isfile() and q.name.startswith('package/'),'original regular npm members')
                    n=q.name.removeprefix('package/');need(n not in actual,'unique npm member')
                    b=tar.extractfile(q).read();actual[n]=[len(b),D(b)]
                need(actual==want and len(actual)==65,'all original packed bytes')
        r=j('installed-member-receipt.json')
        need(r['exactAllBytes'] is True and r['members']==65 and r['packageMembers']==actual and r['archiveSha256']==verified['npmSha256'],'actual installed before byte inventory')
        # Independently verify exact emitted delta and two full causal view maps.
        ci=j('causal-views-receipt.json')
        original={n:{'bytes':q[0],'sha256':q[1]} for n,q in actual.items()}
        need(ci['originalPackageMembers']==65 and ci['engineSourceRuntimeBodyUnchanged'] is True and ci['engineExecutableJSByteIdenticalWithoutJSDoc'] is True and ci['engineDtsOnlyJSDocAndCanvasUnion'] is True,'exact emitted source-only context proof')
        dist={n:q for n,q in original.items() if n.startswith('dist/')}
        new_dist=ci['fullDistInventory']
        changed={'dist/engine.js','dist/engine.js.map','dist/engine.d.ts','dist/gpu.js','dist/gpu.js.map'}
        need(set(new_dist)==set(dist) and len(new_dist)==ci['fullEmittedDistMembers'] and {n for n in dist if dist[n]!=new_dist[n]}==changed==set(ci['fullDistChanged']),'exact combined five-file emitted delta')
        emitted={}
        for n in changed:
            b=z.read('emission/'+Path(n).name);emitted[n]={'bytes':len(b),'sha256':D(b)}
            need(emitted[n]==new_dist[n],'actual archived full emitted bytes')
        gpu_source={'bytes':16666,'sha256':'bcc35bbf0acfd219c9e51e78dface3b4c091f9996cededcd4f1fa92487b60e65'}
        engine_source={'bytes':66807,'sha256':'8d294be51c283e74e4ee82d644341bd12c4125260ddfddbdf56d35c4e2371592'}
        wanted={'gpu':{'src/gpu.ts':gpu_source,'dist/gpu.js':emitted['dist/gpu.js'],'dist/gpu.js.map':emitted['dist/gpu.js.map']},
                'engine':{'src/engine.ts':engine_source,'dist/engine.js':emitted['dist/engine.js'],'dist/engine.js.map':emitted['dist/engine.js.map'],'dist/engine.d.ts':emitted['dist/engine.d.ts']}}
        for view,delta in wanted.items():
            v=ci['views'][view];expected_view={**original,**delta}
            need(v['members']==65 and v['packageMembers']==expected_view and set(v['changed'])==set(delta),'exact disjoint full 65-member causal view '+view)
        need(wanted['gpu'].keys().isdisjoint(wanted['engine'].keys()),'causal package overlays disjoint')
        need(ci['views']['gpu']['packageMembers']['src/engine.ts']==original['src/engine.ts'] and ci['views']['gpu']['packageMembers']['dist/engine.js']==original['dist/engine.js'],'GL2 causal package retains original CPU engine')
        need(all(ci['views'][v]['packageMembers'][n]==q for v in ('gpu','engine') for n,q in original.items() if n.startswith('wasm/')),'both exact original WASM/glue/binding')
        need(j('post-causal-views-receipt.json')=={'originalMembers':65,'originalUnchanged':True,'engineCausalViewUnchangedAfter':True,'gl2CausalViewUnchangedAfter':True},'actual original and both exact post-run rehash receipt')
        for log,count in [('focused-gl2-late-node.log',3),('combined-sdk.log',312)]:
            lines=z.read(log).decode().splitlines()
            need(f'# tests {count}' in lines and f'# pass {count}' in lines and all('# '+k+' 0' in lines for k in ('fail','skipped','cancelled','todo')),'actual strict Node controls '+log)
        need('Exact type-only 2D context AST verified' in z.read('engine-type-only-context-ast.log').decode(),'actual exact TypeScript-only AST proof')
        p='gl2-late/'
        need(D(z.read('gl2-corrected-guard.py'))=='cd22ce58bb501d2ba6c83963ac9a6e4cdc52b7029cdb5803a4d22297064c2138','exact authored external parser')
        report=j(p+'report.json');receipt=j('gl2-late-receipt.json')
        exit_code=int(z.read('gl2-late-exit.txt'));parser_exit=int(z.read('gl2-late-parser.exit'))
        need(receipt['classificationVerified'] is True and parser_exit==0 and receipt['originalExit']==exit_code,'actual exact independent classifier completed; no generic nonzero acceptance')
        need(report['schema']==1 and report['profile']=='default' and report['mode']=='headless' and '--use-angle=swiftshader' in report['flags'],'actual expected profile')
        cases=[];all_raw={}
        for which,q in zip(('late-invalid','late-valid','unchanged'),report['cases'],strict=True):
            stem=p+which+'/';need(q['case']==which and j(stem+'case-report.json')==q and q['controlsPass'] is True and q['barrierObserved'] is True and not q['pageErrors'] and not q.get('error'),'actual complete native row')
            i=q['initial'];g=q['readyGuard'];n=q['native'];b=q['queue'];t=q['settled'];bad=[i['actualMax']+1,1]
            need(i['invalid']==bad and g['invalid']==bad and g['rejection']['code']=='invalid_size' and g['returned'] is False and g['before']==g['after'],'typed safe ready precheck atomic')
            need(n['events'][0]['type']=='webglcontextlost' and n['events'][0]['isTrusted'] is True and n['events'][0]['defaultPrevented'] and n['events'][1]['type']=='webglcontextrestored' and n['events'][1]['isTrusted'] is True and len(n['events'])==2,'actual native trusted loss/return')
            need(b['barrier']['sdkState']=='restoring' and b['barrier']['nativeLost'] is False and b['barrier']['nativeEventCount']==2 and b['barrier']['callbackCount']==1 and b['observed'] is True,'actual manual restoring same-task barrier')
            rows={}
            for fr in q['frames']:
                name=fr['name'];w,h=fr['width'],fr['height'];need((w,h) in ((65,65),(97,65)) and fr['after']==fr['before']+2 and fr['backend']=='webgl2' and fr['fence']=='webgl2','safe actual frame and real fence')
                pics={}
                for kind in ('cpu','gpu'):
                    path=stem+name+'-'+kind+'.rgba';data=z.read(path)
                    pic=read_pic(data,w,h);need(pic=={k:v for k,v in fr[kind].items() if k!='pngSha256'},'actual frame raw metadata')
                    all_raw[path]=D(data);pics[kind]=D(data)
                png_path=stem+name+'.png';png=z.read(png_path)
                with Image.open(io.BytesIO(png)) as im:
                    need(im.format=='PNG' and im.size==(w,h) and im.convert('RGBA').tobytes()==z.read(stem+name+'-gpu.rgba'),'independent Pillow actual PNG decode full bytes')
                need(D(png)==fr['gpu']['pngSha256'],'actual PNG metadata')
                scene_path=stem+name+'.scene.json';ss=z.read(scene_path);need(D(ss)==fr['sceneSha256'] and isinstance(json.loads(ss),dict),'actual full scene')
                all_raw[png_path]=D(png);all_raw[scene_path]=D(ss)
                rows[name]={'extent':[w,h],'cpu':pics['cpu'],'gpu':pics['gpu'],'png':D(png),'frameCounts':[fr['before'],fr['after']],'sceneSha256':D(ss)}
            def equal(x,y):
                need(all(rows[x][k]==rows[y][k] for k in ('extent','cpu','gpu')),'same-backend full image relation '+x+'/'+y)
            equal('initial','ready-invalid-control')
            after=t['after']
            if which=='late-invalid':
                need(b['requested']==bad and b['attempted'] is True and b['returnedSame'] is True and b['rejection'] is None and b['afterQueue']['desired']==bad and b['afterQueue']['canvas']==[65,65],'actual late size only queued')
                need(t['outcome']['returned'] is False and t['outcome']['rejection']==g['rejection'] and after['desired']==bad and after['canvas']==after['buffer']==[65,65] and after['nativeLost'] is False and after['callbackCount']==1 and after['frameCount']==b['barrier']['frameCount'],'actual rejected late restore')
                if after['sdkState']=='ready' and after['error'] is None:
                    need(q['status']=='LATE_INVALID_FALSE_READY' and len(rows)==5,'actual specific false-ready');equal('false-ready-old-native-frame','initial')
                    classified='confirmed_guarded_red'
                else:
                    need(after['sdkState']=='lost' and after['error']==g['rejection'] and q['status']=='LATE_INVALID_REJECTED_ATOMICALLY' and len(rows)==4,'actual atomic lost rejection')
                    classified='no_gap_observed'
                need(q['recovery']['after']['sdkState']=='ready' and q['recovery']['after']['desired']==q['recovery']['after']['canvas']==[97,65],'actual valid rescue')
                equal('valid-recovery','fresh-reference')
            else:
                want=[97,65] if which=='late-valid' else [65,65]
                need(t['outcome']=={'returned':True,'rejection':None} and after['sdkState']=='ready' and after['error'] is None and after['desired']==after['canvas']==want,'actual separate healthy restore')
                need([c['kind'] for c in t['callbacks']]==['lost','restored'],'actual healthy callback sequence')
                equal('restored','fresh-reference')
                if which=='unchanged':equal('restored','initial')
            cases.append({'case':which,'status':q['status'],'maxTextureSize':i['actualMax'],'safeInvalidSize':bad,'readyGuard':g['rejection'],'realBarrier':b['barrier']['sdkState'],'settledState':after['sdkState'],'settledError':after['error'],'settledDesired':after['desired'],'settledCanvas':after['canvas'],'settledBuffer':after['buffer'],'callbackCount':after['callbackCount'],'frames':rows})
        need(len(cases)==3 and [x['status'] for x in cases[1:]]==['VALID_LATE_RESTORED','UNCHANGED_RESTORED'],'both actual healthy controls')
        need(classified=='no_gap_observed','corrected candidate requires actual atomic no-gap; prior red cannot pass')
        expected=12
        need(receipt['classification']==classified and receipt['targetPass']==(classified=='no_gap_observed') and (exit_code,report['pass'])==((1,False) if classified=='confirmed_guarded_red' else (0,True)),'independent outcome match')
        need(len(all_raw)==expected*4 and len([n for n in all_raw if n.endswith('.png')])==expected and receipt['actualPngFiles']==expected and receipt['actualRgbaFiles']==expected*2 and receipt['actualSceneFiles']==expected,'all complete actual PNG/RGBA/scene raw')
        need(D(a.parser.read_bytes())=='cd22ce58bb501d2ba6c83963ac9a6e4cdc52b7029cdb5803a4d22297064c2138','local independent exact authored parser')
        # Rerun the exact authored receipt offline on validated local scratch raw
        # data, not any code from the ZIP. Recompute and compare complete receipt.
        with tempfile.TemporaryDirectory(prefix='r35-gl2-read-only-audit-') as tmp:
            d=Path(tmp)
            for n in names:
                if n.startswith(p) or n in ('gl2-late-exit.txt','gl2-late.log'):
                    f=d/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(z.read(n))
            out=d/'receipt.json'
            run=subprocess.run([sys.executable,str(a.parser.resolve()),str(d/'gl2-late'),str(d/'gl2-late-exit.txt'),str(d/'gl2-late.log'),str(out)],capture_output=True,text=True)
            need(run.returncode==0 and out.read_bytes()==z.read('gl2-late-receipt.json'),'exact complete independent receipt rerun')
        # Compare independently to the immutable prior actual baseline on common stage names.
        prior=a.baseline.read_bytes();need(len(prior)==131039 and D(prior)=='87e344c9c97ce77e2f5beebef6b1f6ba29368dcc76d80e8dce9d3a07ff0dd110','original exact guarded-red archive')
        with zipfile.ZipFile(io.BytesIO(prior)) as old:
            oldr=json.loads(old.read('gl2-late-receipt.json'));need(old.testzip() is None and oldr['classification']=='confirmed_guarded_red' and oldr['targetPass'] is False,'actual prior guarded red')
            image_common={n: D(old.read(n))==h for n,h in all_raw.items() if n.endswith(('.png','.rgba')) and n in old.namelist()}
            need(len(image_common)==36,'12 common actual visual stages with PNG and CPU/GPU full arrays')
        joint=j('joint-classification.json');need(joint['verified'] is True and joint['gl2']=='no_gap_observed' and joint['offscreen']=='corrected_type_and_worker_verified' and joint['workerRuntimePass'] is True,'actual strict corrected joint classifier')
        return {'verified':True,'scope':'Actual corrected scoped TypeScript GL2 restoration resize on exact original R34 WASM, independent Pillow full raw and exact guard replay, no hardware or final integrated R35 claim','archiveBytes':len(raw),'archiveSha256':D(raw),'zipFiles':len(names),'manifestFiles':len(manifest),'manifestSha256':D(z.read('SHA256SUMS')),'workflowRun':a.run,'job':a.job,'artifactId':a.artifact_id,'boundCommit':source[-1],'originalNpmMembers':65,'classification':classified,'targetPass':classified=='no_gap_observed','originalExit':exit_code,'rawReportSha256':D(z.read(p+'report.json')),'receiptSha256':D(z.read('gl2-late-receipt.json')),'jointClassification':joint,'originalCompiledGpuDelta':wanted['gpu'],'originalCombinedDistDelta':sorted(changed),'causalViewsReceiptSha256':D(z.read('causal-views-receipt.json')),'priorGuardedRedArchiveSha256':D(prior),'commonImageByteIdentical':sum(image_common.values()),'commonImageFiles':len(image_common),'commonImageEquality':image_common,'actualPngFiles':expected,'actualRgbaFiles':expected*2,'actualSceneFiles':expected,'cases':cases,'rawSha256':all_raw}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('sha256');p.add_argument('bytes',type=int);p.add_argument('fresh',type=Path);p.add_argument('parser',type=Path);p.add_argument('baseline',type=Path);p.add_argument('run',type=int);p.add_argument('job',type=int);p.add_argument('artifact_id',type=int)
    try:out=audit(p.parse_args());print(json.dumps(out,indent=2))
    except Exception as exc:print(json.dumps({'verified':False,'error':str(exc) or type(exc).__name__},indent=2));sys.exit(1)
