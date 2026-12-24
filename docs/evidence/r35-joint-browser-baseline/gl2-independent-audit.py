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
        need(source==['2d7ee115ffa8daf053c70b7762d314ad3e509651','18f3aec29f4da3c11aac9562f1ca0327dd340eaf','a1d4f39848511f132490359a2126d284608c3c60','9f28f1d3273f5cc3b6a7306800899a1ad7bc67c1','ec776386c8eb1feddf6d395c3bf2e114313c3489'],'actual exact source/test/helper lineage')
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
        # The exact hosted post-audit receipt attests all65 rehashes; its
        # deliberately compact shape has no repeated member map.
        r=j('post-installed-member-receipt.json')
        need(r=={'members':65,'exactAllBytes':True,'archiveSha256':verified['npmSha256']},'actual installed after exact rehash receipt')
        p='gl2-late/'
        need(D(z.read('gl2-late-guard.py'))=='99c999e620fc76d62f75f8cd8e7fff4b410a10991ec5eea145f2f396ac187e5d','exact authored external parser')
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
        expected=13 if classified=='confirmed_guarded_red' else 12
        need(receipt['classification']==classified and receipt['targetPass']==(classified=='no_gap_observed') and (exit_code,report['pass'])==((1,False) if classified=='confirmed_guarded_red' else (0,True)),'independent outcome match')
        need(len(all_raw)==expected*4 and len([n for n in all_raw if n.endswith('.png')])==expected and receipt['actualPngFiles']==expected and receipt['actualRgbaFiles']==expected*2 and receipt['actualSceneFiles']==expected,'all complete actual PNG/RGBA/scene raw')
        need(D(a.parser.read_bytes())=='99c999e620fc76d62f75f8cd8e7fff4b410a10991ec5eea145f2f396ac187e5d','local independent exact authored parser')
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
        return {'verified':True,'scope':'Actual software-native GL2 restoration resize, independent Pillow full raw and exact guard replay, no hardware/runtime claim beyond hosted','archiveBytes':len(raw),'archiveSha256':D(raw),'zipFiles':len(names),'manifestFiles':len(manifest),'manifestSha256':D(z.read('SHA256SUMS')),'workflowRun':51663415808,'job':159697941501,'boundCommit':source[-1],'originalNpmMembers':65,'classification':classified,'targetPass':classified=='no_gap_observed','originalExit':exit_code,'rawReportSha256':D(z.read(p+'report.json')),'receiptSha256':D(z.read('gl2-late-receipt.json')),'jointClassification':j('joint-classification.json'),'actualPngFiles':expected,'actualRgbaFiles':expected*2,'actualSceneFiles':expected,'cases':cases,'rawSha256':all_raw}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('sha256');p.add_argument('bytes',type=int);p.add_argument('fresh',type=Path);p.add_argument('parser',type=Path)
    try:out=audit(p.parse_args());print(json.dumps(out,indent=2))
    except Exception as exc:print(json.dumps({'verified':False,'error':str(exc) or type(exc).__name__},indent=2));sys.exit(1)
