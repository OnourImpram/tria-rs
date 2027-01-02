#!/usr/bin/env python3
"""Independent ordinary current actual guard; no browser or build execution."""
import hashlib,json,math,os,struct,subprocess,sys
from pathlib import Path
from collections import Counter
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='827fcf19ead697b1dbd6f53f69fdf1b98658bb22'
BT='63e7d0e4fb8154e955d89b589541c2beff28cde1'
BASE='scripts/r106-studio-gizmo-config/'
SPEC=[
 ('desktop-control','desktop','control'),('desktop-keys','desktop','keys'),('desktop-toolbar','desktop','toolbar'),
 ('mobile-control','mobile','control'),('mobile-keys','mobile','keys'),('desktop-escape','desktop','escape'),('mobile-cancel','mobile','cancel')]
ROWS={
 'control':['ready','held1','held2','released','idle-e','idle-x','idle-s','idle-g','clean','undone'],
 'keys':['ready','held1','key-x','key-e','key-s','key-g','held2','released','clean','undone'],
 'toolbar':['ready','held1','toolbar-space','toolbar-mode','toolbar-visibility','held2','released','clean','undone'],
 'escape':['ready','held1','released','clean'],'cancel':['ready','held1','released','clean']}
KEYS={'x':('Translate','Local'),'e':('Rotate','Local'),'s':('Scale','Local'),'g':('Translate','Local')}
PINS={'browser.cjs':'24cb062a7330d2a436f43932c53319b6fe928ae2c7e9484177298c4439dbcf97','prepare-old.py':'c82adb36994aab4389442557071b3026237f669bf44ef7665d2d4d68c2da0d35','accepted-origin.json':'3cb4df600a0390db64dad95cf7993edfeb4255ec12cd7733986fe4ff2e300845','accepted-binding.json':'77c4089825b30c550b9ab11ea04d68c7b03e38dc9953b98a33237fae4802ecdb','fixture.glb':'c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f'}
PINS.update({'current/browser.cjs':'d77c786094b01c97c9c90f99d889c942c08237c7a429ecc00b794589c0e0c8fc','current/prepare-new.py':'93af8eff90b01a5b77bfb5f1d11a7037fa1f088799c31436b33f6d2e1bf9be45','current/accepted-old.json':'3b878beb2bf1d397c1aebae552f252d5f25699e877d4fd2233007eb3b9573e18'})
PINS.update({'ordinary-browser.cjs':'7d539fa636b7303b6b9b1b52e35b4e0d99694cc956d7b427bae8a2fcef6fc7e9','prepare-ordinary.py':'1e6b2382dd3e7004f9d8361f0ec743a3bd38c628f0e75265bd8669f0ff7f7c54'})
PINS.update({'prepare-r109.py':'3b50278a0642ca25a0b4744abf796885d3a4c6b85685c0d60e5a3d4b8f314857'})
PINS.update({'prepare-r113.py':'36ce94c94cddbe84dc13099fd7a9b6c3945c40d418dafa4c3ae960fa779883e3','verify-r109.py':'1ceff8a849fe255d14a6c65d7927af8c19e762e0287f6127fe176ed5a6670af6','run-r109-current.sh':'776faf31b23f2e5d5b9d81dc271e1929ba86a09f63233d2cfd8f26d118675bcc'})
def need(x,m='assertion'):
    if not x:raise AssertionError(m)
def pairs(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate JSON key '+k);d[k]=v
    return d
def J(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def read(p):
    need(p.is_file() and not p.is_symlink() and p.resolve()==p,'regular '+str(p));return p.read_bytes()
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(not git(r,'status','--porcelain','--untracked-files=no'),'clean source');return dict(commit=c,tree=t)
def hist(s,u,r=0):
    need(s['history']==dict(undoCount=u,redoCount=r,nextUndo='transform' if u else None,nextRedo='transform' if r else None) and (s['undo'],s['redo'])==(u>0,r>0),'native one-command history')
def cfg(s,m='Translate',sp='World',visible=True):
    native=s['native'];eff='Local' if m=='Scale' else sp
    need(native==dict(mode=m,requestedSpace=sp,effectiveSpace=eff,visible=visible,hasTarget=True),'native displayed mode/space')
    c=s['controls'];need(c['mode']['value']==dict(Translate='0',Rotate='1',Scale='2')[m] and c['space']['value']==('0' if sp=='World' else '1') and c['visible']['pressed']==str(visible).lower() and ('Effective axes: '+eff)in c['status'],'actual DOM and native config agree')
def f32(x):return struct.pack('<f',0.0 if x==0 else x)
def core(a,b):
    for k in ['studio','scene','t','yaw','pitch','zoom','playing','tree','selected','selectedId','picked','frame','backend','engine','address']:
        need(a[k]==b[k],'same current scene/camera/owner '+k)
def has(events,**wanted):return any(all(x.get(k)==v for k,v in wanted.items())for x in events)
def equal(a,b,kind='both'):
    if kind!='document':need(a['pix']==b['pix'],'literal same opaque RGBA')
    if kind!='pixel':need(a['docBytes']==b['docBytes'],'literal same scene document')
def different(a,b):need(a['pix']!=b['pix'],'literal different rendered pixels')
def translation(a,b):
    x,y=J(a['docBytes']),J(b['docBytes']);u,v=x['nodes'][0]['translation'],y['nodes'][0]['translation']
    need(abs(u[0]-v[0])<=1e-6 and abs(u[2]-v[2])<=1e-6 and abs(u[1]-v[1])>.01,'captured world translation Y only')
    y['nodes'][0]['translation']=u;need(x==y,'all other authored scene document bytes semantic equality');different(a,b)
def main():
    need(len(sys.argv)==6,'host source Pages binding evidence')
    t,b,p,bp,e=(Path(x).resolve()for x in sys.argv[1:]);s=t/BASE;host,source=ct(t),ct(b)
    runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
    need(host['commit']==os.environ['GITHUB_SHA'] and source==host and t==b and source['commit']!=B and runner['job']=='build' and runner['runId'] not in (53061508659,53068800268,53070617449),'exact same ordinary current source/host, not historical or isolated run')
    for n,h in PINS.items():need(read(s/n)==git(t,'show','HEAD:'+BASE+n) and H(read(s/n))==h,'frozen source '+n)
    need(read(s/'verify-r113.py')==git(t,'show','HEAD:'+BASE+'verify-r113.py')==read(Path(__file__).resolve()),'exact current R113 observer')
    old=J(read(s/'current/accepted-old.json'));need(old['schema']=='tria-r106-studio-gizmo-config-accepted-old-actual-v1' and old['source']==dict(commit=B,tree=BT) and old['host']['commit']=='bed186823ea8162343aa7a5730031e87d8acde48' and old['artifact']['id']==18373051222 and old['artifact']['digest']=='sha256:4dba9a017a94c492dcd161cdbecf87e5baa78391e5e99a519d8b907a3c43f4d5' and old['guardReplay']==dict(bytes=14475,sha256='a22b301cdc9721620c1059bf1d43fec4fa00810fc9143505b99d1413ed106508') and len(old['rows'])==57,'actual independently accepted immutable OLD reference')
    # All actual browser scenario code after provenance remains byte identical.
    x=read(s/'browser.cjs');y=read(s/'current/browser.cjs');z=read(s/'ordinary-browser.cjs');tag=b'const settle=';need(x.count(tag)==y.count(tag)==z.count(tag)==1 and x[x.index(tag):]==y[y.index(tag):]==z[z.index(tag):],'frozen old and isolated current actual browser scenarios unchanged')
    prep=read(e/'prepare.json');prepared=J(prep)
    replay=subprocess.run([sys.executable,'-B',str(s/'prepare-r113.py'),str(t),str(b),str(p),str(bp)],capture_output=True)
    need(replay.returncode==0 and replay.stdout==prep and not replay.stderr,'independent fresh current source closure replay')
    need(read(e/'prepare.exit')==b'0\n' and read(e/'prepare.stderr')==read(e/'browser.stderr')==b'' and read(e/'browser.exit')==b'0\n','intended current browser success, never setup failure')
    report=J(read(e/'browser.json'))
    want=dict(host=host,source=source,runner=runner,prepared=M(prep),compileOrigin=prepared['compileOrigin'],studio=prepared['studio'],acceptedOrigin=prepared['acceptedOrigin'],acceptedOld=prepared['acceptedOld'],fixture=prepared['fixture'],reusedCurrentPagesBuild=True,reusedAcceptedMain=False)
    need(report['schema']=='tria-r106-gizmo-config-browser-v1' and report['source']==want and report['browser']=='151.0.7922.34' and report['playwright']=='1.62.1' and report['fixture']==prepared['fixture'] and report['targetPassed'] is True and report['signals']==dict(errors=[],external=[],http=[]),'actual named current run')
    need([(x['name'],x['view'],x['kind'])for x in report['records']]==SPEC,'exact ordered case inventory')
    raw=e/'raw';used=set();cases={};proof={}
    def file(ref,n):
        need(ref['file']==n and n not in used,'unique raw '+n);used.add(n);data=read(raw/n);need(M(data)=={k:ref[k]for k in ('bytes','sha256')},'actual raw hash '+n);return data
    for record in report['records']:
        name,view,kind=(record[k]for k in ('name','view','kind'));r=J(file(record['trace'],name+'.trace.json'))
        need((r['name'],r['view'],r['kind'],r['size'])==(name,view,kind,dict(width=390,height=844)if view=='mobile'else dict(width=1440,height=900)),'actual per-context view')
        target=True if kind in ('keys','toolbar')else None
        need(record['target'] is target and r['target'] is target,'exact 3 corrected current and 4 healthy controls')
        need(list(r['caps'])==ROWS[kind],'literal ordered case row inventory')
        setup=r['actions']['setup'];need(setup['files']==[[dict(name='r106-gizmo-config.glb',bytes=1344)]] and setup['fixture']==prepared['fixture'],'exact native fixture')
        need(has(setup['events'],type='change',id='file',trusted=True) and all(has(setup['events'],type='click',id=z,trusted=True)for z in ('open','tab-tree','tab-inspector','gizmo-visible')),'actual trusted chooser and controls')
        selected=setup['selected'];need(selected['selected']=='R106Rotated' and selected['imported']['nodeId']==str(selected['selectedId']) and selected['imported']['current']['rotation'][2]>.59 and selected['imported']['current']['rotation'][3]>.79 and has(setup['events'],type='click',node=str(selected['selectedId']),trusted=True),'literal selected rotated node')
        ev=r['actions']['end'];owner=ev['owner'];ptr='touch' if view=='mobile'else 'mouse'
        need(ev['pointerType']==ptr and owner>0 and len(ev['points'])==3 and all(x['hit']=='CANVAS' for x in ev['points']),'actual admitted canvas drag points')
        need(len([x for x in ev['events']if x['type']=='pointerdown'])==1 and has(ev['events'],type='pointerdown',pointer=owner,pointerType=ptr,tag='CANVAS',trusted=True) and has(ev['events'],type='gotpointercapture',pointer=owner,trusted=True) and has(ev['events'],type='lostpointercapture',pointer=owner,trusted=True),'actual trusted capture lifecycle')
        need(has(ev['events'],type='pointermove',pointer=owner,pointerType=ptr,trusted=True),'actual pointer motion')
        for point in ev['points'][1:(2 if kind in ('escape','cancel') else 3)]:
            need(any(q['type']=='pointermove' and q['pointer']==owner and q['pointerType']==ptr and q['trusted'] and q['x'] is not None and abs(q['x']-point['x'])<=2 and abs(q['y']-point['y'])<=2 for q in ev['events']),'literal actual held move endpoint')
        need(has(ev['events'],type='pointercancel' if kind=='cancel' else 'pointerup',pointer=owner,pointerType=ptr,trusted=True),'actual terminal pointer event')
        if kind=='escape':
            need(has(ev['cancelEvents'],type='keydown',key='Escape',id='viewport',trusted=True) and has(ev['events'],type='focusout',id='viewport',owner=owner,captured=True,trusted=True),'actual viewport blur and Escape rollback')
        rows={};serial=-1;initial=None
        for key,row in r['caps'].items():
            s0=row['state'];pixel=file(row['pixel'],name+'-'+key+'.rgba');docBytes=file(row['document'],name+'-'+key+'.json');d=J(docBytes);w,h=s0['frame']['physical']
            need(0<w<=720 and 0<h<=720 and len(pixel)==w*h*4 and pixel[3::4]==b'\xff'*(w*h) and any(pixel[i:i+4]!=pixel[:4]for i in range(0,len(pixel),4)),'actual nonflat opaque full frame')
            need(s0['scene']==10 and s0['frame']['scene']=='10' and not s0['frame']['hidden'] and s0['frame']['gpuHidden'] and s0['backend']=='CPU · Rust/WASM' and s0['engine']=='cpu' and not any(s0[k]for k in ('playing','busy','dirty')) and s0['t']==0 and s0['selected']=='R106Rotated' and s0['picked']=='R106Rotated' and s0['serial']>=serial,'actual paused fenced local CPU frame')
            serial=s0['serial'];need(len(d['nodes'])==2 and [n['name']for n in d['nodes']]==['R106Rotated','R106Peer'] and [f32(v)for v in d['nodes'][0]['translation']]==[f32(v)for v in s0['imported']['current']['translation']],'literal export/native translation')
            if initial is None:initial=s0
            else:core(initial,s0)
            isheld=key.startswith(('held','key-','toolbar-'))
            need(s0['dragging'] is isheld and s0['captured'] is isheld and s0['owner']==(owner if isheld else None),'same admitted owner only')
            if isheld:
                cfg(s0);need(s0['controls']['mode']['disabled'] is True and s0['controls']['space']['disabled'] is True and s0['controls']['visible']['disabled'] is False and s0['controls']['visible']['aria']=='true' and s0['controls']['visible']['tabIndex']==0 and 'Finish the pointer gizmo edit before changing its mode, axes or visibility.' in s0['controls']['status'],'truthful native-disabled selectors, focusable locked button, explanatory status during same capture')
            hist(s0,1 if key in ('released','clean') and kind not in ('escape','cancel') or key.startswith('idle-') else 0,1 if key=='undone'else 0)
            rows[key]=dict(s=s0,pix=pixel,docBytes=docBytes,pixel=M(pixel),document=M(docBytes))
        ready,first,released,clean=(rows[k]for k in ('ready','held1','released','clean'))
        cfg(ready['s']);cfg(first['s']);translation(ready,first)
        need(first['s']['controls']['mode']['disabled'] and first['s']['controls']['space']['disabled'] and first['s']['controls']['visible']['aria']=='true','current locked controls while captured')
        need(not released['s']['controls']['mode']['disabled'] and not released['s']['controls']['space']['disabled'] and released['s']['controls']['visible']['aria']=='false','healthy release enables all')
        equal(released,clean,'document');need(not clean['s']['native']['visible'],'actual idle visibility action or prior hide')
        if kind in ('escape','cancel'):
            cfg(released['s']);equal(ready,released,'document')
        else:
            equal(rows['held2'],released,'document');equal(ready,rows['undone'],'document');need(not rows['undone']['s']['native']['visible'],'post-undo gizmo hidden')
        if kind=='keys':
            for k in KEYS:
                row=rows['key-'+k];cfg(row['s']);equal(first,row)
                need(has(r['actions'][k],type='keydown',key=k,id='viewport',trusted=True,owner=owner,captured=True),'actual key while same captured owner '+k)
            cfg(rows['held2']['s']);translation(first,rows['held2'])
        elif kind=='toolbar':
            for label,key,id in [('space','toolbar-space','gizmo-space'),('mode','toolbar-mode','gizmo-mode')]:
                row=rows[key];cfg(row['s']);equal(first,row)
                a=r['actions'][label];need(a['id']==id and a['blocked'] is True and not any(q['id']==id and q['type'] in ('input','change','keydown') for q in a['events']),'native-disabled select cannot accept a mutation')
                need(all(f['id'] not in ('gizmo-mode','gizmo-space') for f in a['route']),'actual keyboard traversal skips both native-disabled controls')
            space=r['actions']['space'];need(space['route'] and space['route'][-1]['id']=='gizmo-visible' and has(space['events'],type='keydown',key='Tab',trusted=True,owner=owner,captured=True),'actual first Tab route reaches visibility, skipping both locked selectors')
            yy=rows['toolbar-visibility'];cfg(yy['s']);equal(first,yy);cfg(rows['held2']['s']);translation(first,rows['held2'])
            need(has(r['actions']['visibility']['events'],type='keydown',id='gizmo-visible',key='Enter',owner=owner,trusted=True) and has(r['actions']['visibility']['events'],type='click',id='gizmo-visible',owner=owner,trusted=True),'actual trusted inert toolbar visibility activation')
            need(has(ev['events'],type='focusout',id='viewport',owner=owner,captured=True,trusted=True),'focus moved without cancel/drop')
        else:
            if kind=='control':
                translation(first,rows['held2']);prev=released
                for k,(m,sp) in {'e':('Rotate','World'),'x':('Rotate','Local'),'s':('Scale','Local'),'g':('Translate','Local')}.items():
                    row=rows['idle-'+k];cfg(row['s'],m,sp);equal(released,row,'document');different(prev,row);prev=row
                need(len(r['idle'])==4 and all(has(es,type='keydown',id='viewport',key=k,trusted=True,owner=None)for k,es in zip('exsg',r['idle'])),'healthy idle trusted mode/space changes')
        cases[name]=rows;proof[name]={'trace':M(read(raw/record['trace']['file'])),'target':target,'kind':kind,'view':view,'trustedOwner':owner,'pointerType':ptr,'rows':{n:{'pixel':v['pixel'],'document':v['document']}for n,v in rows.items()}}
    # Raw parity against each view's real no-key control. Not a modeled render.
    for view in ('desktop','mobile'):
        c=cases[view+'-control'];k=cases[view+'-keys'];canc=cases['desktop-escape' if view=='desktop'else 'mobile-cancel']
        for key in ('ready','held1'):equal(c[key],k[key]);equal(c[key],canc[key])
        for key in ('held2','released'):equal(c[key],k[key])
        equal(c['clean'],k['clean']);equal(c['undone'],k['undone']);equal(c['undone'],canc['clean'])
    c=cases['desktop-control'];t0=cases['desktop-toolbar']
    for key in ('ready','held1','held2','released','clean','undone'):equal(c[key],t0[key])
    for key in ('toolbar-space','toolbar-mode','toolbar-visibility'):equal(c['held1'],t0[key])
    # Every current actual frame/document must join the independently admitted
    # actual OLD raw bytes (same-name unaffected or designated no-key baseline).
    pc=dc=0;joined={}
    for case,rows in cases.items():
        for key,row in rows.items():
            n=case+'/'+key;oldRow=old['rows'][n]
            need(row['pixel']==oldRow['expectedPixel'] and row['document']==oldRow['expectedDocument'],'literal accepted OLD actual cross-run byte parity '+n)
            pchange=oldRow['pixelSource']!=n;dchange=oldRow['documentSource']!=n
            need((row['pixel']!=oldRow['oldPixel'])==pchange and (row['document']!=oldRow['oldDocument'])==dchange,'changed only intended prior frame/document '+n)
            pc+=pchange;dc+=dchange
            joined[n]={'pixel':row['pixel'],'document':row['document'],'pixelSource':oldRow['pixelSource'],'documentSource':oldRow['documentSource']}
    need(set(joined)==set(old['rows']) and (len(joined),pc,dc)==(57,18,3),'39 unaffected old same-name frames,18 corrected old baseline;54 same documents,3 corrected full translation')
    actual={f.name for f in raw.iterdir()};need(actual==used and len(actual)==121,'exact complete raw 57 documents+57 RGBA+7 traces')
    print(json.dumps(dict(schema='tria-r106-gizmo-config-independent-ordinary-v1',source=source,host=host,runner=runner,prepared=M(prep),fixture=prepared['fixture'],fixed=3,oldRed=0,healthy=4,rgba=57,documents=57,traces=7,rawFiles=121,proof=proof,acceptedOld=M(read(s/'current/accepted-old.json')),oldJoin=dict(pixelSameName=39,pixelCorrectedBaseline=18,documentSameName=54,documentCorrectedBaseline=3,rows=joined),actualCurrentFullMotionPreserved=True,actualCurrentFrozenConfiguration=True,sourceReadback=True,browserRerun=False,reusedCurrentPagesBuild=True),sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
