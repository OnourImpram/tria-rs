#!/usr/bin/env python3
"""Independent ordinary current actual guard; no browser or build execution."""
import hashlib,json,math,os,struct,subprocess,sys
from pathlib import Path
from collections import Counter
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='0e579d037f6efdcce8376e1d4838f16261943333'
BT='10c59554dfed2a94ade304525ba84038a31d1d37'
BASE='scripts/r107-studio-gizmo-camera/'
SPEC=[
 ('desktop-control','desktop','control'),('desktop-wheel','desktop','wheel'),
 ('desktop-keys','desktop','keys'),('desktop-toolbar','desktop','toolbar'),
 ('mobile-control','mobile','control'),('mobile-keys','mobile','keys'),
 ('desktop-escape','desktop','escape'),('mobile-cancel','mobile','cancel')]
OPS={'wheel':['wheel'],'keys':['ArrowRight','ArrowUp','equal','minus','r'],'toolbar':['out','in','reset']}
BASE_ROWS=['ready','held1']
TAIL=['held2','released','clean','undone']
IDLE=['idle-orbit','idle-zoom','idle-reset']
ROWS={'control':BASE_ROWS+TAIL+IDLE,'escape':BASE_ROWS+['released','clean']+IDLE,'cancel':BASE_ROWS+['released','clean']+IDLE}
ROWS.update({k:BASE_ROWS+['act-'+v for v in vs]+TAIL for k,vs in OPS.items()})
PINS={'browser.cjs': '1f5325512db16a7179412ab0aaab5f2824fb9a09f548aa656296f2be4c068d13', 'prepare-old.py': 'e6e645fa14e3849d0ed9a5383efb134af70d4fa4c2d7e9e7967b26e2e0a5a978', 'accepted-origin.json': 'a0cfdcf7f91a58e391cc63c2f503ed4739358af799f79c0c35cc376e69c89615', 'accepted-binding.json': '26852bfe78461fb92d836b0707bc6298e1f647f5171f1dc8ea6ae3acf36a2682', 'fixture.glb': 'c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f'}
PINS.update({'current/browser.cjs': '1d4968e644dedb6dbdc92b9bc922fbe5be13e2328a9c30c54faeb56a4147d821', 'current/prepare-new.py': '29074e149f794d6084691c95a5c7b7d1847273a9ba631858952f01460c35a7dc', 'current/accepted-old.json': '5ddb34a9338ff39d18bf17c5a42e0a384e944de8de0eb8d29f2bb7992754faf9'})
PINS.update({'ordinary-browser.cjs': 'a98e06743a88a14b0c01dd61f80264590b04361a5c4213a2bdcd5943fb1ed2e6', 'prepare-ordinary.py': 'd4bf285bf3e3732743cdb11253f802ae9a776766bf4e6eb8123d36a4e6de98c2'})
PINS.update({'prepare-r109.py':'b214445f373f0724a47f141107b86466b353d715d11490f6ea737ed1dbc49631'})
PINS.update({'prepare-r113.py':'0d468eebeb4cae04edf1788fdd9fec911c453e27fe626f375ebdd1d87e457fa6','verify-r109.py':'6f4bd041c052cf29e65c409ca22efd87f2152441ed5599cfd0275809bc4ea1e5','run-r109-current.sh':'cbeabb9ac00f51dd718fdf6280e32c72b3fff437a151880c0f5d76f0829df371'})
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
def has(events,**wanted):return any(all(x.get(k)==v for k,v in wanted.items())for x in events)
def core(a,b):
    for k in ('studio','scene','playing','tree','selected','selectedId','picked','frame','backend','engine','address'):
        need(a[k]==b[k],'same current scene and stable selection '+k)
def C(s):return {k:s[k]for k in ('yaw','pitch','zoom','t')}
def cam(r):return r['document']['camera']
def body(r):return {k:v for k,v in r['document'].items()if k!='camera'}
def same_scene(a,b):need(body(a)==body(b),'authored document excluding camera stays identical')
def same_camera(a,b):need(C(a['s'])==C(b['s']) and cam(a)==cam(b),'exact current camera pose')
def same_pixel(a,b):need(a['pix']==b['pix'],'literal same opaque RGBA')
def same_doc(a,b):need(a['docBytes']==b['docBytes'],'literal same full native SceneDocument')
def different_pixel(a,b):need(a['pix']!=b['pix'],'literal different rendered pixels')
def camera_controls(s,locked=False):
    c=s['cameraControls'];need(set(c)=={'out','in','reset'},'exact camera button inventory')
    need(all(not q['disabled'] and q['tabIndex']==0 and (q['aria']=='true')is locked for q in c.values()),'focusable camera buttons expose current availability')
def expected_camera(s,act,reset):
    v=C(s);clamp=lambda x,a,b:max(a,min(b,x))
    if act=='wheel':v['zoom']=clamp(v['zoom']*math.exp(.16),.22,3.6)
    elif act=='ArrowRight':v['yaw']-=14*.0085
    elif act=='ArrowLeft':v['yaw']+=14*.0085
    elif act=='ArrowUp':v['pitch']=clamp(v['pitch']+12*.0085,-1.5,1.5)
    elif act=='equal':v['zoom']=clamp(v['zoom']*.85,.22,3.6)
    elif act in ('minus','out'):v['zoom']=clamp(v['zoom']*1.18,.22,3.6)
    elif act=='in':v['zoom']=clamp(v['zoom']*(1/1.18),.22,3.6)
    elif act in ('r','reset'):return C(reset)
    else:raise AssertionError('unknown camera action '+act)
    return v
def approx_camera(s,want):
    need(set(want)=={'yaw','pitch','zoom','t'} and all(math.isfinite(x)for x in want.values()) and all(abs(s[k]-v)<1e-12 for k,v in want.items()),'literal JS camera action formula')
def changed_camera(a,b):
    need(C(a['s'])!=C(b['s']) and cam(a)!=cam(b),'actual current JS camera and exported native camera changed')
    same_scene(a,b);different_pixel(a,b)
def motion_only(a,b,allow_same=False):
    x,y=J(a['docBytes']),J(b['docBytes']);u,v=x['nodes'][0]['translation'],y['nodes'][0]['translation']
    need(x['nodes'][0]['parent'] is y['nodes'][0]['parent'] is None,'root node oracle only')
    need(abs(u[0]-v[0])<=1e-6 and abs(u[2]-v[2])<=1e-6,'captured world Y axis only')
    y['nodes'][0]['translation']=u;need(x==y,'same camera and every other authored value during motion')
    if not allow_same:need(abs(u[1]-v[1])>.01,'material held motion');different_pixel(a,b)
def f64v(a):return [float(x)for x in a]
def sub(a,b):return [x-y for x,y in zip(a,b)]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def unit(a):
    m=math.hypot(*a);need(math.isfinite(m)and m>0,'finite direction')
    return [x/m for x in a]
def finite_rect(r):
    need(set(r)=={'x','y','width','height'} and all(math.isfinite(v)for v in r.values()) and r['width']>0 and r['height']>0,'actual finite viewport rectangle')
def axis_parameter(camera,origin,event,rect):
    # Independent double precision geometric oracle. Native
    # PerspectiveCamera::ray_from_ndc starts at near plane; moving the
    # origin along this same perspective line does not change the closest
    # parameter on the fixed world Y axis. No native/source matrix calls.
    finite_rect(rect);need(all(math.isfinite(event[k])for k in ('x','y')),'finite actual pointer')
    nx=2*(event['x']-rect['x'])/rect['width']-1
    ny=1-2*(event['y']-rect['y'])/rect['height']
    eye=f64v(camera['eye']);target=f64v(camera['target']);up=f64v(camera['up'])
    forward=unit(sub(target,eye));right=unit(cross(forward,up));vertical=cross(right,forward)
    t=math.tan(camera['fov_y']/2);a=camera['aspect']
    ray=unit([forward[i]+right[i]*nx*t*a+vertical[i]*ny*t for i in range(3)])
    axis=[0.,1.,0.];b=dot(axis,ray);w=sub(origin,eye);den=1-b*b
    need(den>1e-5,'nonparallel actual world-axis ray')
    return (b*dot(ray,w)-dot(axis,w))/den
def oracle(ready,first,last,previous,g):
    orig=f64v(ready['document']['nodes'][0]['translation'])
    start=axis_parameter(cam(ready),orig,g['down'],g['rect'])
    out=[]
    for i,r,before in [(1,first,ready)]+([(2,last,previous)]if last is not None else []):
        m=g['motion'][i-1];need(m['index']==i,'ordered actual native move endpoint')
        now=axis_parameter(cam(before),orig,m['event'],m['rect'])
        frozen=axis_parameter(cam(ready),orig,m['event'],m['rect'])
        predicted=orig[1]+now-start;intended=orig[1]+frozen-start
        actual=r['document']['nodes'][0]['translation'][1]
        need(abs(actual-predicted)<5e-4,'native authored translation matches independent actual current-camera ray')
        out.append(dict(index=i,actual=actual,currentCameraPredicted=predicted,frozenCameraPredicted=intended,currentError=abs(actual-predicted),cameraDrivenDifference=predicted-intended))
    return out
def action_events(ev,act,owner,view):
    captured=owner is not None
    if act=='wheel':
        need(len(ev)==1 and has(ev,type='wheel',trusted=True,owner=owner,captured=captured,deltaY=160,deltaMode=0,prevented=True),'actual trusted wheel and app consumption')
    elif act in ('out','in','reset'):
        need(has(ev,type='click',id=act,trusted=True,owner=owner,captured=captured),'actual trusted camera button')
        if captured or view=='desktop':need(has(ev,type='keydown',id=act,key='Enter',trusted=True,owner=owner,captured=captured),'actual trusted Enter activation')
    else:
        key={'equal':'=','minus':'-'}.get(act,act)
        need(len(ev)==1 and has(ev,type='keydown',id='viewport',key=key,trusted=True,owner=owner,captured=captured,prevented=True),'actual trusted viewport camera key')
def raw_meta(r):return {'pixel':M(r['pix']),'document':M(r['docBytes'])}
def main():
    need(len(sys.argv)==6,'host source Pages binding evidence')
    t,b,p,bp,e=(Path(x).resolve()for x in sys.argv[1:]);s=t/BASE;host,source=ct(t),ct(b)
    runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
    need(host['commit']==os.environ['GITHUB_SHA'] and source==host and t==b and source['commit']!=B and runner['job']=='build' and runner['runId'] not in (53081204523,53086399598,53087668724,53089081155),'exact same ordinary current source/host, not historical or isolated run')
    for n,h in PINS.items():need(read(s/n)==git(t,'show','HEAD:'+BASE+n) and H(read(s/n))==h,'frozen source '+n)
    need(read(s/'verify-r113.py')==git(t,'show','HEAD:'+BASE+'verify-r113.py')==read(Path(__file__).resolve()),'exact current R113 observer')
    old=J(read(s/'current/accepted-old.json'))
    need(old['schema']=='tria-r107-studio-gizmo-camera-accepted-old-actual-v1' and old['source']==dict(commit=B,tree=BT) and old['host']['commit']=='954d4b3fec2174e0a813c2ff24a87f531aa7adb2' and old['artifact']=={'id':18381500300,'digest':'sha256:0a142ca27c8ed13bd7f08ea5798438389a4018b20cc853ea34ad662340eb85d2','bytes':919153,'runId':53087668724,'jobId':164391714415} and old['guardReplay']==dict(bytes=22985,sha256='2ce03386b0d4a1c6f54df86793d7c988e5ac714bcb52a362b64e3edbf30cc0d4') and old['strictReceipt']==dict(bytes=3153,sha256='96b5e2672fe45ee7391c68aa7280cde2082265308a0590640dac5997c5c1ef3e') and len(old['rows'])==70,'actual independently admitted immutable OLD V2, not V1 setup')
    prior_browser,current_browser,ordinary_browser=read(s/'browser.cjs'),read(s/'current/browser.cjs'),read(s/'ordinary-browser.cjs')
    tag=b'const settle=';need(all(x.count(tag)==1 for x in (prior_browser,current_browser,ordinary_browser)) and prior_browser[prior_browser.index(tag):]==current_browser[current_browser.index(tag):]==ordinary_browser[ordinary_browser.index(tag):],'frozen real browser scenario code byte-identical')
    prep=read(e/'prepare.json');prepared=J(prep)
    replay=subprocess.run([sys.executable,'-B',str(s/'prepare-r113.py'),str(t),str(b),str(p),str(bp)],capture_output=True)
    need(replay.returncode==0 and replay.stdout==prep and not replay.stderr,'independent exact fresh current source closure replay')
    need(read(e/'prepare.exit')==b'0\n' and read(e/'prepare.stderr')==read(e/'browser.stderr')==b'' and read(e/'browser.exit')==b'0\n','intended current browser success, never setup failure')
    report=J(read(e/'browser.json'))
    want=dict(host=host,source=source,runner=runner,prepared=M(prep),compileOrigin=prepared['compileOrigin'],studio=prepared['studio'],acceptedOrigin=prepared['acceptedOrigin'],acceptedOld=prepared['acceptedOld'],fixture=prepared['fixture'],reusedCurrentPagesBuild=True,reusedAcceptedMain=False)
    need(report['schema']=='tria-r107-gizmo-camera-browser-v1' and report['source']==want and report['browser']=='151.0.7922.34' and report['playwright']=='1.62.1' and report['fixture']==prepared['fixture'] and report['targetPassed'] is True and report['signals']==dict(errors=[],external=[],http=[]),'actual named current run')
    need([(x['name'],x['view'],x['kind'])for x in report['records']]==SPEC,'exact eight ordered cases')
    raw=e/'raw';used=set();cases={};proof={};rawCount=0
    def file(ref,n):
        need(ref['file']==n and n not in used,'unique raw '+n);used.add(n);data=read(raw/n);need(M(data)=={k:ref[k]for k in ('bytes','sha256')},'actual raw hash '+n);return data
    for record in report['records']:
        name,view,kind=(record[k]for k in ('name','view','kind'));r=J(file(record['trace'],name+'.trace.json'))
        need((r['name'],r['view'],r['kind'],r['size'])==(name,view,kind,dict(width=390,height=844)if view=='mobile'else dict(width=1440,height=900)),'actual per-context view')
        want_target=True if kind in OPS else None
        need(record['target'] is want_target and r['target'] is want_target,'four corrected camera targets, four healthy')
        need(list(r['caps'])==ROWS[kind],'literal ordered case row inventory')
        setup=r['actions']['setup'];need(setup['files']==[[dict(name='r107-gizmo-camera.glb',bytes=1344)]] and setup['fixture']==prepared['fixture'],'exact on-disk native fixture')
        need(has(setup['events'],type='change',id='file',trusted=True) and all(has(setup['events'],type='click',id=z,trusted=True)for z in ('open','tab-tree','tab-inspector','gizmo-visible')),'actual trusted chooser and controls')
        selected=setup['selected'];need(selected['selected']=='R106Rotated' and selected['imported']['nodeId']==str(selected['selectedId']) and selected['imported']['current']['rotation'][2]>.59 and selected['imported']['current']['rotation'][3]>.79 and has(setup['events'],type='click',node=str(selected['selectedId']),trusted=True),'literal selected rotated root node')
        initial=setup['visible'];pre=r['actions']['preCamera'];need(C(pre['before'])==C(initial),'fresh initial camera')
        approx_camera(pre['one'],expected_camera(pre['before'],'ArrowRight',initial));approx_camera(pre['two'],expected_camera(pre['one'],'minus',initial))
        need(len(pre['events'])==2 and has(pre['events'],type='keydown',key='ArrowRight',id='viewport',trusted=True,owner=None,captured=False,prevented=True)and has(pre['events'],type='keydown',key='-',id='viewport',trusted=True,owner=None,captured=False,prevented=True),'actual non-default camera established before capture')
        need(C(pre['two'])!=C(initial),'meaningful reset target');camera_controls(initial)
        ev=r['actions']['end'];owner=ev['owner'];ptr='touch' if view=='mobile'else 'mouse';cancel=kind in ('escape','cancel')
        need(ev['pointerType']==ptr and owner>0 and len(ev['points'])==3 and all(x['hit']=='CANVAS' for x in ev['points']),'actual admitted canvas drag points');finite_rect(ev['rect'])
        need(len([x for x in ev['events']if x['type']=='pointerdown'])==1 and has(ev['events'],type='pointerdown',pointer=owner,pointerType=ptr,tag='CANVAS',trusted=True) and has(ev['events'],type='gotpointercapture',pointer=owner,trusted=True) and has(ev['events'],type='lostpointercapture',pointer=owner,trusted=True),'actual trusted capture lifecycle')
        need(ev['down']in ev['events'] and ev['down']['type']=='pointerdown' and ev['down']['pointer']==owner and ev['down']['trusted'] and ev['down']['pointerType']==ptr,'actual initial captured ray')
        need(abs(ev['down']['x']-ev['points'][0]['x'])<=2 and abs(ev['down']['y']-ev['points'][0]['y'])<=2,'actual start endpoint')
        need(len(ev['motion'])==(1 if cancel else 2),'exact admitted actual move count')
        for i,m in enumerate(ev['motion'],1):
            q=m['event'];point=ev['points'][i];finite_rect(m['rect'])
            need(m['index']==i and q in ev['events'] and q['type']=='pointermove' and q['pointer']==owner and q['pointerType']==ptr and q['trusted'] and abs(q['x']-point['x'])<=2 and abs(q['y']-point['y'])<=2,'actual fixed move endpoint')
        need(has(ev['events'],type='pointercancel' if kind=='cancel'else 'pointerup',pointer=owner,pointerType=ptr,trusted=True),'actual terminal pointer event')
        if kind=='escape':need(has(ev['cancelEvents'],type='keydown',key='Escape',id='viewport',trusted=True,prevented=True)and has(ev['events'],type='focusout',id='viewport',owner=owner,captured=True,trusted=True),'actual viewport blur and Escape rollback')
        rows={};serial=-1;initial_row=None
        for key,row in r['caps'].items():
            ss=row['state'];pixel=file(row['pixel'],name+'-'+key+'.rgba');db=file(row['document'],name+'-'+key+'.json');d=J(db);w,h=ss['frame']['physical']
            need(0<w<=720 and 0<h<=720 and len(pixel)==w*h*4 and pixel[3::4]==b'\xff'*(w*h) and any(pixel[i:i+4]!=pixel[:4]for i in range(0,len(pixel),4)),'actual nonflat opaque full frame')
            need(ss['scene']==10 and ss['frame']['scene']=='10' and not ss['frame']['hidden'] and ss['frame']['gpuHidden'] and ss['backend']=='CPU · Rust/WASM' and ss['engine']=='cpu' and not any(ss[k]for k in ('playing','busy','dirty'))and ss['t']==0 and ss['selected']=='R106Rotated' and ss['picked']=='R106Rotated' and ss['serial']>=serial,'actual paused fenced CPU frame')
            serial=ss['serial'];finite_rect(ss['rect']);need(len(d['nodes'])==2 and [n['name']for n in d['nodes']]==['R106Rotated','R106Peer'] and all(n['parent']is None for n in d['nodes']),'literal two-root fixture')
            for field in ('translation','rotation','scale'):need([f32(v)for v in d['nodes'][0][field]]==[f32(v)for v in ss['imported']['current'][field]],'literal native pose '+field)
            if initial_row is None:initial_row=ss
            else:core(initial_row,ss)
            isheld=key.startswith(('held','act-'));need(ss['dragging'] is isheld and ss['captured'] is isheld and ss['owner']==(owner if isheld else None),'actual same captured owner')
            hist(ss,1 if key in ('released','clean')and not cancel else 0,1 if key=='undone'or(key.startswith('idle-')and not cancel)else 0)
            camera_controls(ss,isheld) # Focusable camera buttons truthfully locked for owner.
            # Existing R106 gizmo configuration lock must remain healthy, not
            # regress as a side effect of the new camera-only scenario.
            cfg(ss,visible=key not in ('clean','undone')and not key.startswith('idle-'))
            if isheld:need(ss['controls']['mode']['disabled'] and ss['controls']['space']['disabled'] and ss['controls']['visible']['aria']=='true','R106 captured configuration still locked')
            rows[key]=dict(s=ss,pix=pixel,docBytes=db,document=d)
        ready,first,released,clean=(rows[k]for k in ('ready','held1','released','clean'))
        need(C(ready['s'])==C(pre['two']),'actual ready camera');same_camera(ready,first);motion_only(ready,first)
        actions=r['actions']['camera'];ops=OPS.get(kind,[]);need([a['act']for a in actions]==ops,'exact independent camera action inventory')
        previous=first
        for a,act in zip(actions,ops):
            current=rows['act-'+act];need(a['frozen']is True,'actual current camera action inert')
            action_events(a['events'],act,owner,view)
            predicted=expected_camera(previous['s'],act,initial);approx_camera(a['expected'],predicted);same_camera(previous,current);same_doc(previous,current);same_pixel(previous,current)
            previous=current
        if cancel:
            same_camera(ready,released);same_doc(ready,released)
        else:
            last=rows['held2'];same_camera(previous,last);motion_only(previous,last)
            need(last['s']['serial']>previous['s']['serial'],'actual second pointer frame fenced')
            same_doc(last,released)
            same_camera(clean,rows['undone']);same_scene(ready,rows['undone'])
        same_doc(released,clean);need(not clean['s']['native']['visible'],'actual idle gizmo hide')
        oracles=oracle(ready,first,None if cancel else rows['held2'],previous,ev)
        if kind=='control' or cancel:
            cur=clean if cancel else rows['undone'];idle=r['actions']['idle']
            for k,act in [('orbit','ArrowLeft'),('zoom','wheel'if view=='desktop'else 'out'),('reset','reset')]:
                q=rows['idle-'+k];action_events(idle[k]['events'],act,None,view)
                approx_camera(q['s'],expected_camera(cur['s'],act,initial));changed_camera(cur,q);need(q['s']['serial']>cur['s']['serial'],'actual healthy idle camera frame')
                cur=q
            need(C(cur['s'])==C(initial),'actual healthy reset returns default camera')
        cases[name]=dict(r=r,rows=rows)
        proof[name]={'view':view,'kind':kind,'target':want_target,'trace':record['trace'],'raw':{k:raw_meta(v)for k,v in rows.items()},'oracles':oracles,'owner':owner,'pointerType':ptr,'cameraActions':[{k:a[k]for k in ('act','frozen','expected')}for a in actions]}
        rawCount+=len(rows)
    need(rawCount==70 and len(used)==148 and {p.name for p in raw.iterdir()}==used,'exact70 RGBA +70 documents +8 traces, no other raw files')
    comparisons=[]
    for record in report['records']:
        if record['target']is None:continue
        name,view=record['name'],record['view'];base=view+'-control';a,b=cases[base],cases[name]
        x,y=a['r']['actions']['end'],b['r']['actions']['end'];need(x['points']==y['points']and x['rect']==y['rect'],'identical planned pointer path with same initial view')
        # Actual delivered coordinates, relative viewport and fixed physical
        # dimensions must match, not merely the intended Playwright path.
        need([x['down'][k]for k in ('x','y')]==[y['down'][k]for k in ('x','y')],'actual same down endpoint')
        for u,v in zip(x['motion'],y['motion']):need(u['rect']==v['rect']and [u['event'][k]for k in ('x','y')]==[v['event'][k]for k in ('x','y')],'actual same endpoint and viewport')
        for k in ('ready','held1'):same_doc(a['rows'][k],b['rows'][k]);same_pixel(a['rows'][k],b['rows'][k])
        c,d=a['rows']['held2'],b['rows']['held2'];pose=body(c)==body(d);camera=cam(c)==cam(d);dy=d['document']['nodes'][0]['translation'][1]-c['document']['nodes'][0]['translation'][1]
        need(camera and pose and dy==0,'current identical camera and actual authored pose along same trajectory')
        for k in ('held2','released','clean','undone'):same_doc(a['rows'][k],b['rows'][k]);same_pixel(a['rows'][k],b['rows'][k])
        pred=proof[name]['oracles'][1];baseline=proof[base]['oracles'][1]
        need(abs(pred['frozenCameraPredicted']-baseline['actual'])<5e-4,'frozen-view independent geometric oracle agrees actual unaffected baseline')
        need(abs(dy-pred['cameraDrivenDifference'])<1e-8 and abs(pred['currentCameraPredicted']-pred['frozenCameraPredicted'])<1e-8,'current ray stays frozen under direct camera controls')
        comparisons.append(dict(target=name,baseline=base,sameCamera=camera,samePose=pose,dy=dy,sceneDiverged=not pose,actualDisplacementDifference=abs(dy)))
    need(report['comparisons']==comparisons and len(comparisons)==4,'independent literal browser comparisons')
    need(all(not q['sceneDiverged'] and q['sameCamera'] and q['samePose'] and q['actualDisplacementDifference']==0 for q in comparisons),'all four corrected actual identical authored displacements')
    joined={};pc=dc=0
    for case,data in cases.items():
        for key,row in data['rows'].items():
            name=case+'/'+key;ref=old['rows'][name];m=raw_meta(row)
            need(m['pixel']==ref['expectedPixel'] and m['document']==ref['expectedDocument'],'literal accepted old actual baseline or same-name control join '+name)
            pchange=m['pixel']!=ref['oldPixel'];dchange=m['document']!=ref['oldDocument']
            need(pchange is ref['pixelChanged'] and dchange is ref['documentChanged'],'only intended old changed bytes '+name)
            pc+=pchange;dc+=dchange
            joined[name]={**m,'pixelSource':ref['pixelSource'],'documentSource':ref['documentSource'],'pixelChanged':pchange,'documentChanged':dchange}
    need(set(joined)==set(old['rows']) and (len(joined),pc,dc)==(70,29,29) and old['rawJoinCounts']=={'pixelSame':41,'pixelChanged':29,'documentSame':41,'documentChanged':29},'41 unchanged and29 corrected actual old pixel/document hashes each')
    print(json.dumps(dict(schema='tria-r107-gizmo-camera-independent-ordinary-v1',host=host,source=source,runner=runner,compileOrigin=prepared['compileOrigin'],acceptedOrigin=prepared['acceptedOrigin'],browser=M(read(e/'browser.json')),prepare=M(prep),fixed=4,oldRed=0,healthy=4,rgba=70,documents=70,traces=8,rawFiles=148,actualAuthoredDivergenceCount=0,comparisons=comparisons,proof=proof,acceptedOld=M(read(s/'current/accepted-old.json')),oldJoin={'pixelSame':41,'pixelCorrectedBaseline':29,'documentSame':41,'documentCorrectedBaseline':29,'rows':joined},actualCurrentDirectCameraInert=True,actualCurrentFullMotionPreserved=True,reusedCurrentPagesBuild=True,sourceReadback=True,browserRerun=False),sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
