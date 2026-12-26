"""R71 test-only independent actual reversible Studio edit actions guard."""
import argparse,hashlib,json,math,re,subprocess,sys,tempfile
from copy import deepcopy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual standalone CPU Studio reversible scene edit actions and native history controls; no renderer or screen-reader claim'
FILES=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','scripts/r71-studio-edit-actions/edit-actions-browser.cjs','scripts/r71-studio-edit-actions/verify-edit-actions.py')
VIEWS=(('desktop',1440,900),('mobile',390,844))
IDS=('hide-selected','undo-edit','redo-edit')
LABELS=('Hide selected (undoable)','Undo','Redo')
GROUP='scene-edit-actions';HELP='scene-edit-help'
HELP_TEXT='Hides the selected node in the current scene. Undo restores it.'
NATIVE=('delete-empty','undo-empty','redo-empty','root-select','child-select','hide','undo','redo','undo-again','redo-shift','restore','switch')
TARGET=('disabled-hide-selected','disabled-undo-edit','disabled-redo-edit','root-select','child-select','hide','undo','redo','restore','switch')
SHADER=('Live Shader Stage','Shader Plinth','Shader Knot','Shader Sphere','Displaced Wave Sheet')
NOSCRIPT='This is a real Rust/WebAssembly rendering studio. Enable JavaScript and WebAssembly to load and use it.'
def keys(x,v):assert isinstance(x,dict) and set(x)==set(v),(set(x),set(v))
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def reg(p):
 assert p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),p
 return p.read_bytes()
def selected(s):return [n['id'] for n in s['tree'] if n['selected']]
def stage(s):return [(n['id'],n['name'],n['depth'],n['visible']) for n in s['tree']]
def scope(name):return (f'Selected node: {name}. Only its direct eligible shaded draws; not descendants. Unlit and custom shaders are excluded. A node may have no eligible draws.' if name else 'No selection: all eligible shaded scene draws. Unlit and custom shaders are excluded.')
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def focus(f):
 keys(f,('id','nodeId','tag','path','focusVisible','documentHasFocus','rect','viewport','scrollWidth','outlineWidth','outlineStyle'))
 assert all(isinstance(f[k],str) for k in ('id','tag','path','outlineStyle')) and f['path'].startswith('html')
 assert f['nodeId'] is None or type(f['nodeId']) is int and f['nodeId']>=0
 assert all(type(f[k]) is bool for k in ('focusVisible','documentHasFocus'))
 keys(f['rect'],('x','y','w','h'));assert all(finite(v) for v in f['rect'].values())
 assert len(f['viewport'])==2 and all(finite(v) and v>0 for v in f['viewport']) and type(f['scrollWidth']) is int and 1<=f['scrollWidth']<=f['viewport'][0]+1
 assert finite(f['outlineWidth'])
def active(f,id=None,node=None,keyboard=False):
 focus(f);assert f['documentHasFocus']
 if keyboard:assert f['focusVisible']
 if id is not None:assert f['id']==id and f['nodeId'] is None
 if node is not None:assert f['nodeId']==node and f['tag']=='BUTTON'
def edit_ui(e,desired,sel,hist,pane,mobile):
 keys(e,('groupCount','helpCount','groupRole','groupLabel','helpText','visible','controls'))
 if not desired:
  assert e=={'groupCount':0,'helpCount':0,'groupRole':None,'groupLabel':None,'helpText':None,'visible':False,'controls':[{'id':id,'count':0} for id in IDS]};return
 assert (e['groupCount'],e['helpCount'],e['groupRole'],e['groupLabel'],e['helpText'],e['visible'])==(1,1,'group','Scene edit actions',HELP_TEXT,pane)
 for c,id,label,available in zip(e['controls'],IDS,LABELS,(bool(sel),hist['undo'],hist['redo']),strict=True):
  keys(c,('id','count','tag','type','text','describedBy','ariaDisabled','nativeDisabled','visible','rect','fontSize','outlineWidth'))
  assert (c['id'],c['count'],c['tag'],c['type'],c['text'],c['ariaDisabled'],c['nativeDisabled'],c['visible'])==(id,1,'BUTTON','button',label,str(not available).lower(),False,pane)
  assert HELP in c['describedBy'].split()
  keys(c['rect'],('x','y','w','h'));assert all(finite(v) for v in c['rect'].values()) and finite(c['fontSize']) and finite(c['outlineWidth'])
  if pane:assert c['rect']['w']>0 and c['rect']['h']>0 and (not mobile or c['rect']['h']>=44)
def address(a):
 keys(a,('path','search','hash','historyLength','navigationEntries','timeOrigin'))
 assert (a['path'],a['search'],a['hash'])==('/tria-rs/studio/','?scene=physical-pbr-matrix&keep=opaque%20value','#cpu')
 assert type(a['historyLength']) is int and a['historyLength']>=1 and a['navigationEntries']==1 and finite(a['timeOrigin']) and a['timeOrigin']>0
def state(s,desired,scene,expected_stage,sel,history,mobile):
 keys(s,('scene','name','picked','nativeName','tree','rows','history','selectedTab','edits','material','camera','engine','backend','forcedCpu','forcedWebGl2','context','address','guideCount','wgslCount','skipCount','licenseOpen','active'))
 assert (s['scene'],s['name'])==(scene,'Physical PBR Matrix' if scene==1 else 'Live Shader Graph')
 assert (s['engine'],s['backend'],s['forcedCpu'],s['forcedWebGl2'],s['guideCount'],s['wgslCount'],s['skipCount'],s['licenseOpen'])==('cpu','CPU · Rust/WASM',True,False,1,1,1,False)
 assert s['camera']=={'yaw':.08 if scene==1 else .44,'pitch':.08 if scene==1 else .28,'zoom':1,'time':0,'playing':False}
 keys(s['context'],('light','elev','speed','notice','noticeHidden'));assert (s['context']['light'],s['context']['elev'],s['context']['speed'])==('-16','49','1') and isinstance(s['context']['notice'],str) and type(s['context']['noticeHidden']) is bool
 address(s['address']);focus(s['active'])
 assert s['selectedTab'] in ('tab-scenes','tab-inspector','tab-tree')
 assert s['history']==history and all(type(v) is bool for v in s['history'].values()) and selected(s)==sel
 assert stage(s)==expected_stage and len(s['tree'])==len(s['rows']) and len(set(n['id'] for n in s['tree']))==len(s['tree'])
 for n,r in zip(s['tree'],s['rows'],strict=True):
  keys(n,('id','name','depth','visible','selected'));keys(r,('id','text','selected','level','tabIndex'))
  assert type(n['id']) is int and n['id']>=0 and type(n['depth']) is int and n['depth']>=0 and isinstance(n['name'],str) and n['name'] and type(n['visible']) is type(n['selected']) is bool
  assert (r['id'],r['text'],r['selected'],r['level'])==(n['id'],n['name']+('' if n['visible'] else ' (culled)'),str(n['selected']).lower(),n['depth']+1)
  assert type(r['tabIndex']) is int and r['tabIndex'] in (0,-1)
 assert sum(r['tabIndex']==0 for r in s['rows'])==1
 name=next((n['name'] for n in s['tree'] if n['selected']),'')
 assert s['nativeName']==name and s['picked']==(name or '—') and s['material']=={'enabled':False,'scope':scope(name)}
 edit_ui(s['edits'],desired,sel,history,s['selectedTab']=='tab-tree',mobile)
def history(undo=False,redo=False):return {'undo':undo,'redo':redo}
def transition(k,base,scene,sel,hist,visible):
 if k in ('delete-empty','undo-empty','redo-empty') or k.startswith('disabled-'):
  assert not sel and hist==history() and visible;return scene,sel,hist,visible
 if k=='root-select':assert visible and hist==history();return scene,[0],hist,visible
 if k=='child-select':assert sel==[0] and visible;return scene,[base[2][0]],hist,visible
 if k=='hide':assert sel==[base[2][0]] and visible and hist==history();return scene,[],history(True,False),False
 if k in ('undo','undo-again','restore'):assert sel==[] and not visible and hist==history(True,False);return scene,[],history(False,True),True
 if k in ('redo','redo-shift'):assert sel==[] and visible and hist==history(False,True);return scene,[],history(True,False),False
 if k=='switch':assert scene==1 and not sel and visible and hist==history(False,True);return 7,[],history(),True
 raise AssertionError(k)
class Evidence:
 def __init__(self,d):self.d=d.resolve();self.seen=set()
 def frame(self,q,n,scene):
  keys(q,('scene','serial','w','h','file','bytes','sha256'));assert q['scene']==scene and q['file']==n and n not in self.seen and re.fullmatch('[a-z0-9-]+[.]rgba',n)
  assert all(type(q[k]) is int and q[k]>0 for k in ('serial','w','h'))
  b=reg(self.d/n);assert pair(b)=={k:q[k] for k in ('bytes','sha256')} and len(b)==q['w']*q['h']*4 and len(set(memoryview(b).cast('I')))>32
  self.seen.add(n);return b
 def finish(self,count):assert self.seen=={p.name for p in self.d.iterdir()} and len(self.seen)==count
def event_guard(a,lane,mobile,sel):
 keys(a,('kind','command','sceneButton','touch','render','before','after','events','pixels'));k=a['kind'];e=a['events'];assert e
 for x in e:
  keys(x,('type','target','nodeId','sceneButton','key','ctrl','meta','shift','detail','pointerType','trusted','prevented'))
  assert x['trusted'] is True and all(type(x[n]) is bool for n in ('ctrl','meta','shift','prevented')) and x['type'] in ('keydown','pointerdown','click')
 downs=[x for x in e if x['type']=='keydown'];clicks=[x for x in e if x['type']=='click'];ptr=[x for x in e if x['type']=='pointerdown']
 if k=='switch':
  assert a['sceneButton']==7 and a['command'] is a['touch'] is None and a['render'] and not downs and len(clicks)==1 and clicks[0]['detail']>=1 and len(ptr)==1
  assert all(x['sceneButton']==7 and x['nodeId'] is None for x in e);return
 assert a['sceneButton'] is None
 if k in ('root-select','child-select'):
  assert a['command']=='Enter' and a['touch'] is None and a['render'] and len(downs)==len(clicks)==1 and not ptr
  assert downs[0]['key']=='Enter' and not downs[0]['prevented'] and clicks[0]['detail']==0 and len(sel)==1
  assert all(x['target']=='' and x['nodeId']==sel[0] for x in e);return
 if lane=='native':
  spec={'delete-empty':('Delete','Delete',False,False,False),'undo-empty':('Control+z','z',True,False,False),'redo-empty':('Control+y','y',True,False,False),
        'hide':('Delete','Delete',False,False,True),'undo':('Control+z','z',True,False,True),'redo':('Control+y','y',True,False,True),'undo-again':('Control+z','z',True,False,True),
        'redo-shift':('Control+Shift+z','z',True,True,True),'restore':('Control+z','z',True,False,True)}
  cmd,key,ctrl,shift,render=spec[k];assert a['command']==cmd and a['touch'] is None and a['render'] is render and not clicks and not ptr
  assert all(x['target']=='viewport' and x['nodeId'] is None and x['sceneButton'] is None for x in e)
  assert [x['key'] for x in downs]==(['Control','Shift',key] if shift else ['Control',key] if ctrl else [key])
  q=downs[-1];assert (q['key'],q['ctrl'],q['shift'],q['meta'],q['prevented'])==(key,ctrl,shift,False,True)
  assert all(not x['prevented'] for x in downs[:-1]);return
 id=k.removeprefix('disabled-') if k.startswith('disabled-') else {'hide':'hide-selected','undo':'undo-edit','redo':'redo-edit','restore':'undo-edit'}[k]
 assert all(x['target']==id and x['nodeId'] is None and x['sceneButton'] is None for x in e)
 assert a['render'] is not k.startswith('disabled-')
 if a['touch'] is not None:
  assert mobile and a['touch']==id and a['command'] is None and not downs and len(clicks)==len(ptr)==1 and ptr[0]['pointerType']=='touch' and clicks[0]['detail']>=1
 else:
  assert not ptr and len(downs)==len(clicks)==1 and not downs[0]['prevented'] and clicks[0]['detail']==0
  command='Enter' if k.startswith('disabled-') or k in ('hide','redo') else 'Space'
  assert a['command']==command and downs[0]['key']==(' ' if command=='Space' else 'Enter')
def same_address(a,b):assert a['address']==b['address']
def inspect(raw,rc,d):
 r=strict(raw);keys(r,('schema','scope','source','playwright','browser','native','targets','noJs','signals','targetPassed'))
 assert (r['schema'],r['scope'],r['playwright'])==('tria-r71-studio-edit-actions-v1',SCOPE,'1.62.1') and re.fullmatch('[0-9]+[.][0-9]+[.][0-9]+[.][0-9]+',r['browser'])
 assert r['signals']=={'errors':[],'external':[],'http':[]}
 absence=[l['absent'] for l in r['targets']];assert len(absence)==2 and absence in ([True,True],[False,False]) and all(type(v) is bool for v in absence)
 desired=not absence[0];assert r['targetPassed'] is desired and rc==int(not desired)
 ev=Evidence(d);reports=[];native_frames={}
 for lane,lanes,kinds in (('native',r['native'],NATIVE),('target',r['targets'],TARGET)):
  for l,(view,w,h) in zip(lanes,VIEWS,strict=True):
   expect=('view','w','h','initial','initialFrame','first','viewport','actions','controls')+(() if lane=='native' else ('absent',)+(('after',) if desired else ()))
   keys(l,expect);assert (l['view'],l['w'],l['h'])==(view,w,h);mobile=w<500
   initial=l['initial'];base=stage(initial);assert len(base)==37 and tuple(n[0:2] for n in base[:3])==((0,'Physical PBR Matrix'),(1,'Transmission Backdrop'),(2,'EON Copper · Rough 0.00'))
   assert base[2][2]==base[3][2]==1
   sel=[];hist=history();scene=1;visible=True;current=base
   state(initial,desired,scene,current,sel,hist,mobile);assert initial['active']['tag']=='BODY'
   active(l['first'],id='studio-skip-viewport',keyboard=True);active(l['viewport'],id='viewport')
   base_frame=ev.frame(l['initialFrame'],f'{view}-{lane}-initial.rgba',scene);frames={'initial':base_frame}
   controls=l['controls'];actual_kinds=tuple(a['kind'] for a in l['actions'])
   if lane=='target' and not desired:
    assert actual_kinds==() and l['absent'];state(controls,False,1,base,[],history(),mobile)
    assert controls['selectedTab']=='tab-tree' and base_frame==native_frames[view]['initial'];continue
   assert actual_kinds==kinds
   previous=initial;serial=l['initialFrame']['serial']
   for a in l['actions']:
    k=a['kind'];before,after=a['before'],a['after'];state(before,desired,scene,current,sel,hist,mobile);same_address(previous,before)
    scene,sel,hist,visible=transition(k,base,scene,sel,hist,visible)
    if scene==1:current=base if visible else [n for n in base if n[0]!=base[2][0]]
    else:
     current=stage(after);assert len(current)==5 and tuple(n[1] for n in current)==SHADER and not {n[0] for n in current}&{n[0] for n in base}
    state(after,desired,scene,current,sel,hist,mobile);same_address(before,after);event_guard(a,lane,mobile,sel)
    if k in ('root-select','child-select'):active(before['active'],node=sel[0],keyboard=True);active(after['active'],node=sel[0],keyboard=True)
    elif k!='switch' and lane=='native':active(before['active'],id='viewport');active(after['active'],id='viewport')
    elif k!='switch':
     id=k.removeprefix('disabled-') if k.startswith('disabled-') else {'hide':'hide-selected','undo':'undo-edit','redo':'redo-edit','restore':'undo-edit'}[k]
     active(before['active'],id=id,keyboard=True);active(after['active'],id=id,keyboard=a['touch'] is None)
    if k=='hide':assert after['context']['notice']=='Node hidden (Ctrl+Z to restore).'
    if k in ('undo','undo-again','restore'):assert after['context']['notice']=='Undo applied.'
    if k in ('redo','redo-shift'):assert after['context']['notice']=='Redo applied.'
    f=ev.frame(a['pixels'],f'{view}-{lane}-{k}.rgba',scene)
    assert (a['pixels']['w'],a['pixels']['h'])==(l['initialFrame']['w'],l['initialFrame']['h']) and (a['pixels']['serial']>serial if a['render'] else a['pixels']['serial']==serial)
    frames[k]=f;serial=a['pixels']['serial'];previous=after
   # The native tombstone is reversible, and no-history/selection-denial is
   # causally a no-op on the full renderer output, not a synthetic mock.
   for k in ('root-select','undo','restore'):assert frames[k]==base_frame,k
   assert frames['child-select']!=base_frame and frames['hide']!=base_frame and frames['hide']!=frames['child-select'] and frames['redo']==frames['hide'] and frames['switch']!=base_frame
   if lane=='native':
    for k in ('delete-empty','undo-empty','redo-empty','undo-again'):assert frames[k]==base_frame,k
    assert frames['redo-shift']==frames['hide'];state(controls,desired,1,base,[],history(False,True),mobile);assert controls['selectedTab']=='tab-tree'
    native_frames[view]=frames
   else:
    for k in ('disabled-hide-selected','disabled-undo-edit','disabled-redo-edit'):assert frames[k]==base_frame,k
    for k in ('initial','root-select','child-select','hide','undo','redo','restore','switch'):assert frames[k]==native_frames[view][k],k
    state(l['after'],desired,7,current,[],history(),mobile);assert l['after']['selectedTab']=='tab-tree'
   reports.append({'view':view,'lane':lane,'fullFrames':len(frames),'historyAndNativeSelectionExact':True,'allRestoreFramesByteExact':True,'targetButtonParity':lane=='target'})
 no=[]
 for q,(view,w,h) in zip(r['noJs'],VIEWS,strict=True):
  assert q=={'view':view,'w':w,'h':h,'groupCount':int(desired),'counts':[int(desired)]*3,'groupVisible':False,'treeHidden':True,'skipHidden':True,'noscript':NOSCRIPT};no.append(q)
 count=48 if desired else 28;ev.finish(count)
 return {'scope':SCOPE,'classification':'observed_native_reversible_edit_actions' if desired else 'confirmed_guarded_old_edit_actions_absence','runnerExit':rc,'raw':pair(raw),'browser':r['browser'],'playwright':r['playwright'],'nativeLanes':2,'targetStates':6,'actualTargetButtons':6 if desired else 0,'desiredTouchAndKeyboardParity':desired,'noJsControls':len(no),'rawRgba':count,'rows':reports,'allExact':True}

def provenance(raw,a):
    r=strict(raw)["source"];keys(r,("commit","tree","buildCommit","buildTree","runId","attempt","job","files","built","origin"))
    host=strict(reg(a.expected_host.resolve()))
    assert {k:r[k] for k in ("commit","tree","buildCommit","buildTree","runId","attempt","job")}==host
    assert all(re.fullmatch("[0-9a-f]{40}",host[k]) for k in ("commit","tree","buildCommit","buildTree"))
    assert all(type(host[k]) is int and host[k]>0 for k in ("runId","attempt")) and re.fullmatch("[A-Za-z0-9_-]+",host["job"])
    T,B,P=a.test_source.resolve(),a.build_source.resolve(),a.pages.resolve()
    G=lambda d,*x:subprocess.check_output(["git","-C",str(d),*x])
    for d,c,t in ((T,r["commit"],r["tree"]),(B,r["buildCommit"],r["buildTree"])):
        assert G(d,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[c,t] and not G(d,"status","--porcelain","--untracked-files=no")
    assert set(r["files"])==set(FILES)
    for n,pin in r["files"].items():
        root=B if n.startswith("apps/") else T
        b=reg(root/n);assert b==G(root,"show","HEAD:"+n) and pair(b)==pin,n
    sys.path.insert(0,str(B/"scripts"))
    from artifact_inputs import verify_binding
    from package import project,validate_studio,STUDIO
    p=P/"studio/index.html";b=reg(p);bb=reg(a.binding.resolve());binding=strict(bb)
    verify_binding(B,{n for n,_ in project(B)},"studio",binding,{STUDIO:p})
    assert validate_studio(p)==binding["embedded_wasm_sha256"]
    for n,h in binding["inputs"]["files"].items():assert H(G(B,"show","HEAD:"+n))==h,n
    built={**pair(b),"bindingSha256":H(bb),"bindingBytes":len(bb),"embeddedWasmSha256":binding["embedded_wasm_sha256"],"inputCount":len(binding["inputs"]["files"]),"inputSha256":binding["inputs"]["sha256"]}
    assert built==r["built"]
    ob=reg(a.origin.resolve());oi=strict(ob)
    assert re.fullmatch("[0-9a-f]{64}",a.expected_origin_sha) and H(ob)==a.expected_origin_sha and r["origin"]==pair(ob)
    assert oi["schema"]=="tria-r71-studio-build-origin-v1" and oi["source"]=={"commit":r["buildCommit"],"tree":r["buildTree"]} and oi["studio"]==built
    if a.expect=="old":
        assert oi["mode"]=="reused_verified_main_pages" and oi["compileOrigin"]["runId"]!=r["runId"]
        for n in ("deploymentArtifact","browserArtifact"):
            v=oi["compileOrigin"][n];assert v["artifact"]>0 and v["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",v["sha256"])
    else:
        assert oi["mode"]=="fresh_for_observation" and oi["compileOrigin"]=={k:r[k] for k in ("runId","attempt","job")}
    return r,oi

def self_test():
 # Pure model checks only. No native result is admitted or generated here.
 b=[(0,'Root',0,True),(1,'A',1,True),(2,'B',1,True)]
 m=(1,[],history(),True)
 for k in ('delete-empty','undo-empty','redo-empty','root-select','child-select','hide','undo','redo','undo-again','redo-shift','restore','switch'):
  m=transition(k,b,*m)
 assert m==(7,[],history(),True)
 e={'groupCount':1,'helpCount':1,'groupRole':'group','groupLabel':'Scene edit actions','helpText':HELP_TEXT,'visible':True,
    'controls':[{'id':id,'count':1,'tag':'BUTTON','type':'button','text':label,'describedBy':HELP,'ariaDisabled':'true','nativeDisabled':False,'visible':True,'rect':{'x':10,'y':10,'w':80,'h':44},'fontSize':14,'outlineWidth':2} for id,label in zip(IDS,LABELS,strict=True)]}
 edit_ui(e,True,[],history(),True,True)
 old={'groupCount':0,'helpCount':0,'groupRole':None,'groupLabel':None,'helpText':None,'visible':False,'controls':[{'id':id,'count':0} for id in IDS]}
 edit_ui(old,False,[],history(),True,True)
 n=0
 def reject(fn):
  nonlocal n
  try:fn()
  except (AssertionError,KeyError,ValueError,TypeError):n+=1;return
  raise AssertionError('malformed edit state admitted')
 reject(lambda:transition('hide',b,1,[],history(),True))
 reject(lambda:transition('hide',b,1,[0],history(),True))
 reject(lambda:transition('undo',b,1,[],history(),True))
 reject(lambda:transition('redo',b,1,[],history(True,False),False))
 reject(lambda:transition('switch',b,1,[],history(True,False),True))
 for key,val in [('groupCount',2),('helpText','Delete forever'),('visible',False),('groupLabel','')]:
  q=deepcopy(e);q[key]=val;reject(lambda:edit_ui(q,True,[],history(),True,True))
 for key,val in [('ariaDisabled','false'),('nativeDisabled',True),('describedBy','wrong'),('text','Delete permanently'),('count',2)]:
  q=deepcopy(e);q['controls'][0][key]=val;reject(lambda:edit_ui(q,True,[],history(),True,True))
 q=deepcopy(e);q['controls'][0]['rect']['h']=43;reject(lambda:edit_ui(q,True,[],history(),True,True))
 reject(lambda:edit_ui(old,True,[],history(),True,True))
 reject(lambda:edit_ui(e,False,[],history(),True,True))
 reject(lambda:edit_ui(e,True,[0],history(),True,True)) # valid ID zero requires enabled hide.
 assert n==18,n
 # Literal Playwright Control+Shift+z emits lower-case ASCII z; do not
 # accept a different terminal key or absent Shift in this exact fixture.
 def down(key,shift,prevented):
  return {'type':'keydown','target':'viewport','nodeId':None,'sceneButton':None,'key':key,'ctrl':True,'meta':False,'shift':shift,'detail':0,'pointerType':None,'trusted':True,'prevented':prevented}
 shift_redo={'kind':'redo-shift','command':'Control+Shift+z','sceneButton':None,'touch':None,'render':True,'before':{},'after':{},'events':[down('Control',False,False),down('Shift',True,False),down('z',True,True)],'pixels':{}}
 event_guard(shift_redo,'native',False,[])
 q=deepcopy(shift_redo);q['events'][-1]['key']='Z';reject(lambda:event_guard(q,'native',False,[]))
 q=deepcopy(shift_redo);q['events'][-1]['shift']=False;reject(lambda:event_guard(q,'native',False,[]))
 assert n==20,n
 print('Parser-only R71 edit action state machine checks: exact native history progression; 20 malformed/unsafe controls rejected; no actual browser claim.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true')
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence'):p.add_argument('--'+n,type=Path)
 p.add_argument('--expect',choices=('old','desired'));p.add_argument('--expected-origin-sha');a=p.parse_args()
 if a.self_test:self_test();return
 assert all(getattr(a,n.replace('-','_')) is not None for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','expect','expected-origin-sha'))
 raw=reg(a.raw.resolve());rc=reg(a.runner_exit.resolve());assert rc in (b'0\n',b'1\n')
 r=inspect(raw,int(rc),a.evidence);assert r['classification']==('confirmed_guarded_old_edit_actions_absence' if a.expect=='old' else 'observed_native_reversible_edit_actions')
 r['source'],r['compileOrigin']=provenance(raw,a);print(json.dumps(r,indent=2))
if __name__=='__main__':main()
