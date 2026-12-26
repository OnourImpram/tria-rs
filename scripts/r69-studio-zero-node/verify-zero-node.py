"""R69 independent strict actual zero NodeId hierarchy selection comparator."""
import argparse,hashlib,json,math,re,subprocess,sys,tempfile
from copy import deepcopy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual standalone CPU Studio first raw NodeId zero hierarchy selection and native keyboard/pointer controls; no GPU or screen-reader claim'
FILES=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','scripts/r69-studio-zero-node/zero-node-browser.cjs','scripts/r69-studio-zero-node/verify-zero-node.py')
VIEWS=(('desktop',1440,900),('mobile',390,844))
SHADER=('Live Shader Stage','Shader Plinth','Shader Knot','Shader Sphere','Displaced Wave Sheet')
TABS=('tab-scenes','tab-inspector','tab-tree')
KINDS=('zero-enter','clear-enter','zero-space','clear-space','zero-pointer','clear-pointer','child-enter','clear-child','reentered-root','clear-reentered-root')
def keys(x,v):assert isinstance(x,dict) and set(x)==set(v),(set(x),set(v))
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def reg(p):
 assert p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),p
 return p.read_bytes()
def address(a):
 keys(a,('path','search','hash','historyLength','navigationEntries','timeOrigin'))
 assert (a['path'],a['search'],a['hash'])==('/tria-rs/studio/','?scene=live-shader-graph&keep=opaque%20value','#cpu')
 assert type(a['historyLength']) is int and a['historyLength']>=1 and a['navigationEntries']==1 and isinstance(a['timeOrigin'],(int,float)) and a['timeOrigin']>0

def focus(f,id=None,node=None,keyboard=False):
 keys(f,('id','nodeId','tag','path','focusVisible','documentHasFocus','rect','viewport','scrollWidth','outlineWidth','outlineStyle'))
 assert isinstance(f['id'],str) and isinstance(f['tag'],str) and isinstance(f['path'],str) and f['path'].startswith('html')
 assert f['nodeId'] is None or type(f['nodeId']) is int and f['nodeId']>=0
 assert all(type(f[k]) is bool for k in ('focusVisible','documentHasFocus'))
 keys(f['rect'],('x','y','w','h'));assert all(type(v) in (int,float) and math.isfinite(v) for v in f['rect'].values())
 assert len(f['viewport'])==2 and all(type(v) in (int,float) and v>0 for v in f['viewport']) and type(f['scrollWidth']) is int and f['scrollWidth']>=1
 assert type(f['outlineWidth']) in (int,float) and math.isfinite(f['outlineWidth']) and isinstance(f['outlineStyle'],str)
 if id is not None:assert f['id']==id and f['nodeId'] is None and f['documentHasFocus']
 if node is not None:assert f['nodeId']==node and f['tag']=='BUTTON' and f['documentHasFocus']
 if keyboard:assert f['focusVisible'] and f['documentHasFocus']
def row_focus(s,id,keyboard=True):
 f=s['active'];focus(f,node=id,keyboard=keyboard)
 assert [r['id'] for r in s['rows'] if r['tabIndex']==0]==[id]
 x=f['rect'];w,h=f['viewport']
 assert x['h']>=44 and x['w']>=44 and x['x']>=-1 and x['y']>=-1 and x['x']+x['w']<=w+1 and x['y']+x['h']<=h+1
 if keyboard:assert f['outlineWidth']>=2 and f['outlineStyle'] not in ('none','hidden')
def selected(s):return [x['id'] for x in s['tree'] if x['selected']]
def tab(s):return next(x['id'] for x in s['tabs'] if x['selected']=='true')
def sem_tree(s):return [{k:n[k] for k in ('name','depth','visible')} for n in s['tree']]
def state(s,scene,sel=None):
 keys(s,('scene','name','picked','nativeName','tree','rows','tabs','camera','engine','backend','forcedCpu','forcedWebGl2','controls','address','guideCount','downloadCount','licenseOpen','active'))
 assert (s['scene'],s['name'])==(scene,'Live Shader Graph' if scene==7 else 'Physical PBR Matrix')
 assert (s['engine'],s['backend'],s['forcedCpu'],s['forcedWebGl2'],s['guideCount'],s['downloadCount'],s['licenseOpen'])==('cpu','CPU · Rust/WASM',True,False,1,1,False)
 address(s['address']);assert s['controls']=={'light':'-16','elev':'49','speed':'1'}
 keys(s['camera'],('yaw','pitch','zoom','time','playing'));assert s['camera']=={'yaw':0.44 if scene==7 else 0.08,'pitch':0.28 if scene==7 else 0.08,'zoom':1,'time':0,'playing':False}
 assert len(s['tree'])==(5 if scene==7 else 37) and len(s['rows'])==len(s['tree'])
 ids=[]
 for n,r in zip(s['tree'],s['rows'],strict=True):
  keys(n,('id','name','depth','visible','selected'));keys(r,('id','text','selected','level','tabIndex'))
  assert type(n['id']) is int and n['id']>=0 and type(n['depth']) is int and n['depth']>=0 and isinstance(n['name'],str) and n['name'] and type(n['visible']) is type(n['selected']) is bool
  assert (r['id'],r['text'],r['selected'],r['level'])==(n['id'],n['name']+('' if n['visible'] else ' (culled)'),str(n['selected']).lower(),n['depth']+1)
  assert type(r['tabIndex']) is int and r['tabIndex'] in (0,-1);ids.append(n['id'])
 assert len(set(ids))==len(ids) and sum(r['tabIndex']==0 for r in s['rows'])==1
 if scene==7:assert tuple(n['name'] for n in s['tree'])==SHADER and [n['depth'] for n in s['tree']]==[0,1,1,1,1] and all(n['visible'] for n in s['tree'])
 assert len(selected(s))<=1
 name=next((n['name'] for n in s['tree'] if n['selected']),'')
 assert s['nativeName']==name and s['picked']==(name or '—')
 if sel is not None:assert selected(s)==sel
 assert len(s['tabs'])==3
 for t,id in zip(s['tabs'],TABS,strict=True):
  keys(t,('id','selected','tabIndex','hidden'));assert t['id']==id and t['selected'] in ('true','false') and type(t['hidden']) is bool
  assert t['tabIndex']==(0 if t['selected']=='true' else -1) and t['hidden'] is (t['selected']=='false')
 assert sum(t['selected']=='true' for t in s['tabs'])==1
 focus(s['active'])
def invariant(a,b):
 for k in ('scene','name','camera','engine','backend','forcedCpu','forcedWebGl2','controls','address','guideCount','downloadCount','licenseOpen'):
  assert a[k]==b[k],k
 assert [{k:n[k] for k in ('id','name','depth','visible')} for n in a['tree']]==[{k:n[k] for k in ('id','name','depth','visible')} for n in b['tree']]
def nav(n,id):
 keys(n,('trace','active'));assert isinstance(n['trace'],list) and 1<=len(n['trace'])<=192
 for f in n['trace']:focus(f)
 assert len({(f['path'],f['documentHasFocus']) for f in n['trace']})==len(n['trace'])
 assert n['active']==n['trace'][-1];focus(n['active'],id=id,keyboard=True)
def entry(e,base):
 keys(e,('nav','end','clear','root'))
 nav(e['nav'],'tab-scenes');nav(e['clear'],'clear-pick')
 for k in ('end','root'):state(e[k],7,[]);invariant(base,e[k]);assert tab(e[k])=='tab-tree'
 focus(e['end']['active'],id='tab-tree',keyboard=True);row_focus(e['root'],base['tree'][0]['id'])
class Evidence:
 def __init__(self,d):self.d=d.resolve();self.seen=set()
 def frame(self,q,n,scene):
  keys(q,('scene','serial','w','h','file','bytes','sha256'));assert q['scene']==scene and all(type(q[k]) is int and q[k]>0 for k in ('serial','w','h'))
  assert q['file']==n and n not in self.seen and re.fullmatch('[a-z0-9-]+[.]rgba',n)
  b=reg(self.d/n);assert pair(b)=={k:q[k] for k in ('bytes','sha256')} and len(b)==q['w']*q['h']*4 and len(set(memoryview(b).cast('I')))>32
  self.seen.add(n);return b
 def finish(self):assert self.seen=={p.name for p in self.d.iterdir()} and len(self.seen)==26
def trusted(a,view,target,node,key,pointer):
 es=a['events'];assert isinstance(es,list) and es
 for e in es:
  keys(e,('type','target','nodeId','key','detail','pointerType','trusted','prevented'))
  assert e['trusted'] is True and type(e['prevented']) is bool and e['type'] in ('keydown','pointerdown','click')
  assert e['target']==target and e['nodeId']==node
 click=[e for e in es if e['type']=='click'];assert len(click)==1
 if pointer:
  downs=[e for e in es if e['type']=='pointerdown'];assert len(downs)==1 and downs[0]['pointerType']=='mouse'
  assert not any(e['type']=='keydown' for e in es) and isinstance(click[0]['detail'],int) and click[0]['detail']>=1
 else:
  keydowns=[e for e in es if e['type']=='keydown'];assert len(keydowns)==1 and keydowns[0]['key']==(' ' if key=='Space' else key) and not keydowns[0]['prevented']
  assert click[0]['detail']==0 and not any(e['type']=='pointerdown' for e in es)
def inspect(raw,rc,d):
 r=strict(raw);keys(r,('schema','scope','source','playwright','browser','lanes','noJs','signals','targetPassed'))
 assert (r['schema'],r['scope'],r['playwright'])==('tria-r69-studio-zero-node-v1',SCOPE,'1.62.1')
 assert re.fullmatch('[0-9]+[.][0-9]+[.][0-9]+[.][0-9]+',r['browser']) and r['signals']=={'errors':[],'external':[],'http':[]}
 target=[selected(a['after']) for l in r['lanes'] for a in l['actions'] if a['kind'].startswith('zero-')]
 assert len(target)==6 and (all(x==[] for x in target) or all(x==[0] for x in target)),target
 desired=target==[[0]]*6;assert r['targetPassed'] is desired and rc==int(not desired)
 ev=Evidence(d);rows=[]
 for l,(view,w,h) in zip(r['lanes'],VIEWS,strict=True):
  keys(l,('view','w','h','initial','initialFrame','first','viewport','entry','actions','childFocus','away','awayFrame','home','homeFrame','reentry'))
  assert (l['view'],l['w'],l['h'])==(view,w,h)
  initial=l['initial'];state(initial,7,[]);assert [n['id'] for n in initial['tree']]==list(range(5)) and tab(initial)=='tab-scenes' and initial['active']['tag']=='BODY'
  focus(l['first'],id='studio-skip-viewport',keyboard=True);focus(l['viewport'],id='viewport',keyboard=True)
  base=ev.frame(l['initialFrame'],view+'-initial.rgba',7)
  entry(l['entry'],initial);state(l['childFocus'],7,[]);invariant(initial,l['childFocus']);row_focus(l['childFocus'],1)
  away=l['away'];home=l['home'];state(away,1,[]);state(home,7,[])
  assert tab(away)==tab(home)=='tab-scenes' and away['address']==home['address']==initial['address']
  a_ids={n['id'] for n in away['tree']};h_ids={n['id'] for n in home['tree']};i_ids={n['id'] for n in initial['tree']}
  assert len(a_ids)==37 and len(h_ids)==5 and not (i_ids&a_ids or i_ids&h_ids or a_ids&h_ids) and home['tree'][0]['id']>0
  assert sem_tree(home)==sem_tree(initial)
  awayb=ev.frame(l['awayFrame'],view+'-away.rgba',1);homeb=ev.frame(l['homeFrame'],view+'-home.rgba',7)
  assert awayb!=base and homeb==base;entry(l['reentry'],home)
  last_sel=[];prior_serial=l['initialFrame']['serial'];positive=0
  for a,kind in zip(l['actions'],KINDS,strict=True):
   keys(a,('kind','key','pointerId','before','after','events','pixels'));assert a['kind']==kind
   s=a['before'];t=a['after'];state(s,7,last_sel);state(t,7);anchor=home if kind.endswith('reentered-root') else initial
   invariant(anchor,s);invariant(s,t);assert tab(s)==tab(t)=='tab-tree'
   if kind=='reentered-root':assert a['pixels']['serial']>l['homeFrame']['serial']
   assert a['pixels']['serial']>prior_serial;prior_serial=a['pixels']['serial']
   if kind.startswith('clear-'):
    assert a['key']=='Enter' and a['pointerId'] is None
    focus(s['active'],id='clear-pick',keyboard=True);focus(t['active'],id='clear-pick',keyboard=True)
    trusted(a,view,'clear-pick',None,'Enter',False);target_sel=[]
   else:
    key={'zero-enter':'Enter','zero-space':'Space','zero-pointer':None,'child-enter':'Enter','reentered-root':'Enter'}[kind]
    assert a['key']==key
    id=1 if kind=='child-enter' else home['tree'][0]['id'] if kind=='reentered-root' else 0
    pointer=kind=='zero-pointer';assert a['pointerId']==(id if pointer else None)
    if not pointer:row_focus(s,id)
    else:focus(s['active'],id='clear-pick',keyboard=True)
    row_focus(t,id,keyboard=not pointer);trusted(a,view,'',id,key,pointer)
    target_sel=[] if kind.startswith('zero-') and not desired else [id]
   assert selected(t)==target_sel
   b=ev.frame(a['pixels'],view+'-'+kind+'.rgba',7)
   if kind=='child-enter':assert b!=base;positive+=1
   else:assert b==base
   assert (a['pixels']['w'],a['pixels']['h'])==(l['initialFrame']['w'],l['initialFrame']['h'])
   last_sel=target_sel
  assert positive==1 and not last_sel
  rows.append({'view':view,'zeroTargetKeyboard':2,'zeroTargetPointer':1,'zeroSelected':desired,'positiveChildHighlight':True,'positiveReenteredRoot':home['tree'][0]['id'],'clearActions':5,'rawRgba':13,'fullFramesExactControls':True})
 for n,(view,w,h) in zip(r['noJs'],VIEWS,strict=True):
  assert n=={'view':view,'w':w,'h':h,'treeRows':0,'treeHidden':True,'skipHidden':True,'guideCount':1,'activeTab':'tab-scenes','noscript':'This is a real Rust/WebAssembly rendering studio. Enable JavaScript and WebAssembly to load and use it.'}
 ev.finish()
 return {'scope':SCOPE,'classification':'observed_native_zero_node_selection' if desired else 'confirmed_guarded_old_zero_node_selection_gap','runnerExit':rc,'raw':pair(raw),'browser':r['browser'],'playwright':r['playwright'],'rows':rows,'targetActions':6,'actualTargetSelected':6 if desired else 0,'healthyChildAndReentered':4,'clearControls':10,'rawRgba':26,'noJsControls':2,'allExact':True}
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
    assert oi["schema"]=="tria-r69-studio-build-origin-v1" and oi["source"]=={"commit":r["buildCommit"],"tree":r["buildTree"]} and oi["studio"]==built
    if a.expect=="old":
        assert oi["mode"]=="reused_verified_main_pages" and oi["compileOrigin"]["runId"]!=r["runId"]
        for n in ("deploymentArtifact","browserArtifact"):
            v=oi["compileOrigin"][n];assert v["artifact"]>0 and v["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",v["sha256"])
    else:
        assert oi["mode"]=="fresh_for_observation" and oi["compileOrigin"]=={k:r[k] for k in ("runId","attempt","job")}
    return r,oi

def self_test():
 # Synthetic classification fixtures only, never an actual browser claim.
 def synthetic(d,desired):
  width,height=8,8
  def fc(id='',node=None,k=True,tag='BUTTON'):
   return {'id':id,'nodeId':node,'tag':tag,'path':'html>'+str(id or node),'focusVisible':k,'documentHasFocus':True,'rect':{'x':10,'y':10,'w':80,'h':48},'viewport':[390,844],'scrollWidth':390,'outlineWidth':2,'outlineStyle':'solid'}
  def st(scene,first,sel=(),active=None,tabname='tab-tree'):
   names=SHADER if scene==7 else tuple('PBR '+str(i) for i in range(37))
   tr=[{'id':first+i,'name':n,'depth':0 if i==0 else 1,'visible':True,'selected':first+i in sel} for i,n in enumerate(names)]
   a=active or fc(id='clear-pick');tabstop=a['nodeId'] if a['nodeId'] is not None else first
   rows=[{'id':n['id'],'text':n['name'],'selected':str(n['selected']).lower(),'level':n['depth']+1,'tabIndex':0 if n['id']==tabstop else -1} for n in tr]
   name=next((n['name'] for n in tr if n['selected']),'')
   return {'scene':scene,'name':'Live Shader Graph' if scene==7 else 'Physical PBR Matrix','picked':name or '—','nativeName':name,'tree':tr,'rows':rows,
    'tabs':[{'id':k,'selected':str(k==tabname).lower(),'tabIndex':0 if k==tabname else -1,'hidden':k!=tabname} for k in TABS],
    'camera':{'yaw':0.44 if scene==7 else 0.08,'pitch':0.28 if scene==7 else 0.08,'zoom':1,'time':0,'playing':False},'engine':'cpu','backend':'CPU · Rust/WASM','forcedCpu':True,'forcedWebGl2':False,
    'controls':{'light':'-16','elev':'49','speed':'1'},'address':{'path':'/tria-rs/studio/','search':'?scene=live-shader-graph&keep=opaque%20value','hash':'#cpu','historyLength':1,'navigationEntries':1,'timeOrigin':1},
    'guideCount':1,'downloadCount':1,'licenseOpen':False,'active':a}
  def n(id):return {'trace':[fc(id)],'active':fc(id)}
  def ent(first):return {'nav':n('tab-scenes'),'clear':n('clear-pick'),'end':st(7,first,active=fc('tab-tree')),'root':st(7,first,active=fc(node=first))}
  def fr(view,name,scene,serial,shade=0):
   b=bytes((i+shade)%251 for i in range(width*height*4));f=view+'-'+name+'.rgba';(d/f).write_bytes(b)
   return {'scene':scene,'serial':serial,'w':width,'h':height,'file':f,**pair(b)}
  def events(id,target,key,pointer,view):
   def e(t,k=None,detail=None,pt=None):return {'type':t,'target':target,'nodeId':id,'key':k,'detail':detail,'pointerType':pt,'trusted':True,'prevented':False}
   return [e('pointerdown',detail=0,pt='mouse'),e('click',detail=1)] if pointer else [e('keydown',' ' if key=='Space' else key,detail=0),e('click',detail=0)]
  lanes=[];no=[]
  for view,w,h in VIEWS:
   initial=st(7,0,active=fc(id='',k=False,tag='BODY'),tabname='tab-scenes')
   away=st(1,5,tabname='tab-scenes');home=st(7,42,tabname='tab-scenes');actions=[];last=[];serial=1
   for kind in KINDS:
    if kind=='reentered-root':serial=12
    old=42 if kind.endswith('reentered-root') else 0;pointer=kind=='zero-pointer'
    if kind.startswith('clear-'):
     key='Enter';id=None;target='clear-pick';sel=[];bf=af=fc(target)
    else:
     key={'zero-enter':'Enter','zero-space':'Space','zero-pointer':None,'child-enter':'Enter','reentered-root':'Enter'}[kind]
     id=1 if kind=='child-enter' else old;target='';sel=[] if kind.startswith('zero-') and not desired else [id]
     bf=fc('clear-pick') if pointer else fc(node=id);af=fc(node=id,k=not pointer)
    serial+=1
    actions.append({'kind':kind,'key':key,'pointerId':id if pointer else None,'before':st(7,old,last,bf),'after':st(7,old,sel,af),'events':events(id,target,key,pointer,view),'pixels':fr(view,kind,7,serial,1 if kind=='child-enter' else 0)})
    last=sel
   lanes.append({'view':view,'w':w,'h':h,'initial':initial,'initialFrame':fr(view,'initial',7,1),'first':fc('studio-skip-viewport'),'viewport':fc('viewport',tag='DIV'),'entry':ent(0),'actions':actions,'childFocus':st(7,0,active=fc(node=1)),'away':away,'awayFrame':fr(view,'away',1,10,2),'home':home,'homeFrame':fr(view,'home',7,12),'reentry':ent(42)})
   no.append({'view':view,'w':w,'h':h,'treeRows':0,'treeHidden':True,'skipHidden':True,'guideCount':1,'activeTab':'tab-scenes','noscript':'This is a real Rust/WebAssembly rendering studio. Enable JavaScript and WebAssembly to load and use it.'})
  return {'schema':'tria-r69-studio-zero-node-v1','scope':SCOPE,'source':{},'playwright':'1.62.1','browser':'151.0.0.1','lanes':lanes,'noJs':no,'signals':{'errors':[],'external':[],'http':[]},'targetPassed':desired}
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp);enc=lambda r:json.dumps(r).encode()
  old=synthetic(d,False);assert inspect(enc(old),1,d)['classification']=='confirmed_guarded_old_zero_node_selection_gap'
  new=synthetic(d,True);assert inspect(enc(new),0,d)['classification']=='observed_native_zero_node_selection'
  count=0
  def reject(fn,r=new,rc=0):
   nonlocal count
   q=deepcopy(r);fn(q)
   try:inspect(enc(q),rc,d)
   except (AssertionError,KeyError,ValueError,TypeError,FileNotFoundError):count+=1;return
   raise AssertionError('Malformed fixture admitted')
  reject(lambda x:x['lanes'][0]['actions'][0]['after']['tree'][0].update(selected=False))
  reject(lambda x:x['lanes'][1]['actions'][2]['after'].update(nativeName='bad'))
  reject(lambda x:x['lanes'][0]['actions'][0]['after']['rows'][0].update(selected='false'))
  reject(lambda x:x['lanes'][0]['actions'][4]['events'][0].update(trusted=False))
  reject(lambda x:x['lanes'][0]['actions'][4]['events'][0].update(pointerType='touch'))
  reject(lambda x:x['lanes'][0]['actions'][0]['after']['camera'].update(yaw=1))
  reject(lambda x:x['lanes'][0]['actions'][0]['after']['address'].update(hash='#auto'))
  reject(lambda x:x['lanes'][0]['actions'][1]['after']['active'].update(id='viewport'))
  reject(lambda x:x['lanes'][0]['actions'][0]['after']['rows'][1].update(tabIndex=0))
  reject(lambda x:x['lanes'][0]['actions'][0]['after']['tree'][1].update(id=0))
  reject(lambda x:x['lanes'][0]['home']['tree'][0].update(id=0))
  reject(lambda x:x['lanes'][0]['actions'][0]['pixels'].update(sha256='0'*64))
  reject(lambda x:x['lanes'][0]['actions'][0]['pixels'].update(file='desktop-clear-enter.rgba'))
  reject(lambda x:x['noJs'][0].update(treeRows=1))
  reject(lambda x:x['signals']['errors'].append('x'))
  reject(lambda x:x.update(targetPassed=False))
  reject(lambda x:None,old,0)
  reject(lambda x:x['lanes'][0]['actions'][0]['after']['tree'][0].update(selected=True),old,1)
  assert count==18,count
 print('Parser-only R69 zero-node checks: exact old/desired branches; 18 malformed/mixed rejected; no actual browser claim.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true')
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence'):p.add_argument('--'+n,type=Path)
 p.add_argument('--expect',choices=('old','desired'));p.add_argument('--expected-origin-sha')
 a=p.parse_args()
 if a.self_test:self_test();return
 assert all(getattr(a,n.replace('-','_')) is not None for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','expect','expected-origin-sha'))
 raw=reg(a.raw.resolve());rc=reg(a.runner_exit.resolve());assert rc in (b'0\n',b'1\n')
 r=inspect(raw,int(rc),a.evidence);assert r['classification']==('confirmed_guarded_old_zero_node_selection_gap' if a.expect=='old' else 'observed_native_zero_node_selection')
 r['source'],r['compileOrigin']=provenance(raw,a);print(json.dumps(r,indent=2))
if __name__=='__main__':main()
