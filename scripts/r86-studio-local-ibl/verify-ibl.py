"""Strict R86 test-only source-bound local HDR adoption/restore controls and native reference."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,io,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual Studio local environment adoption and original lighting restoration without scene replacement, exact history preservation and native-owned persistent source status, no renderer/GPU/physics claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r86_local_ibl_tests.rs','scripts/r86-studio-local-ibl/ibl-browser.cjs','scripts/r86-studio-local-ibl/verify-ibl.py')
def strict(raw):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def provenance(a,d):
 T,B,P=(x.resolve() for x in (a.test_source,a.build_source,a.pages))
 G=lambda r,*x:subprocess.check_output(['git','-C',str(r),*x])
 tc,tt=G(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();bc,bt=G(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert not G(T,'status','--porcelain','--untracked-files=no') and not G(B,'status','--porcelain','--untracked-files=no')
 assert all(re.fullmatch('[0-9a-f]{40}',x) for x in (tc,tt,bc,bt))
 s=d['source'];assert (s['commit'],s['tree'],s['buildCommit'],s['buildTree'])==(tc,tt,bc,bt)
 assert type(s['runId']) is int and s['runId']>0 and type(s['attempt']) is int and s['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',s['job'])
 assert set(s['files'])==set(NATIVE+TEST)
 for n in NATIVE+TEST:
  r=B if n in NATIVE else T;b=(r/n).read_bytes()
  assert pair(b)==s['files'][n] and b==G(r,'show','HEAD:'+n),n
 studio=(P/'studio/index.html').read_bytes();bb=a.binding.read_bytes();b=strict(bb)
 assert b['schema']=='tria-build-input-binding-v1' and b['kind']=='studio' and b['mode']=='fresh_build' and len(studio)<=8*1024*1024
 files=b['inputs']['files'];assert H(json.dumps(dict(sorted(files.items())),separators=(',',':')).encode())==b['inputs']['sha256']
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as f:wasm=f.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r86-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'

WIRES={"glb":{"bytes":1416,"sha256":"31ca3dc060e6c6e0712931d8c5ba3f2e9e819941080104c07276f2b6f14a4e2a"},"a":{"bytes":77,"sha256":"2ba11f5ea38eb298ecd1aacc29071de88ec3061c3ab1c4e16c1b2d1c31ccd7af"},"b":{"bytes":77,"sha256":"ed109ce17734224b15048e2281ef9b8dc1abdd775fae7a436747d13f42ccecf0"},"bad":{"bytes":46,"sha256":"0ee4b37076e7886363d47c19d664f11bc1d93dc3c9d7339820d5aa4c3c2d5292"}}

NAMES=['R86IblRoot','R86IblEdit','R86IblReference']
BEFORE=[-.75,0,0];EDITED=[-.75,.25,0]
NATIVE_ROWS=['before','edited','prior','hdr-a','a-low','hdr-b-low','b-target','invalid','reference-restored','reference-redo','reference-undo']
BASE_ROWS=['before','edited','prior','hdr-a','a-low','b-low','b-target','notice-expired','invalid','camera-reset','redo-current','undo-current','fresh']
WIRE_NAMES={'glb':'r86-local-ibl.glb','a':'r86-local-a.hdr','b':'r86-local-b.hdr','bad':'r86-local-bad.hdr'}
POS=[(0.5,0.,0.),(-0.5,0.,0.),(0.,0.5,0.),(0.,-0.5,0.),(0.,0.,0.5),(0.,0.,-0.5)]
IND=[4,0,2,4,2,1,4,1,3,4,3,0,5,2,0,5,1,2,5,3,1,5,0,3]
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def f32(x):assert type(x) in (int,float) and isfinite(x);return struct.pack('<f',x)
def samef(x,y):assert f32(x)==f32(y),(x,y)
def idval(x):assert type(x) is int and 0<x<2**53;return x
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert j['asset']['version']=='2.0' and not j.get('animations') and not j.get('skins') and not j.get('images')
 return j,b[28+n:]
def glb_meshes(b,pos,authored=False):
 j,data=glb_chunks(b);ns=j['nodes']
 assert [n['name'] for n in ns]==NAMES+([] if authored else ['sun'])
 assert ns[0].get('children')==[1,2] and 'mesh' not in ns[0]
 for n,p in zip(ns[1:3],[pos,[.75,0,0]],strict=True):
  assert n.get('translation',[0,0,0])==p and n.get('scale',[1,1,1])==[1,1,1] and n.get('rotation',[0,0,0,1])==[0,0,0,1]
  assert 'skin' not in n and not n.get('weights')
 def get(idx,dim,types,cnt):
  a=j['accessors'][idx];assert a['componentType'] in types and a['type']=={1:'SCALAR',3:'VEC3'}[dim] and a['count']==cnt and not a.get('sparse') and not a.get('normalized')
  v=j['bufferViews'][a['bufferView']];fmt={5126:'f',5123:'H',5125:'I',5121:'B'}[a['componentType']]
  size=struct.calcsize('<'+fmt*dim);stride=v.get('byteStride',size);off=v.get('byteOffset',0)+a.get('byteOffset',0)
  assert v['buffer']==0 and stride>=size and off>=v.get('byteOffset',0) and off+(cnt-1)*stride+size<=len(data) and off+(cnt-1)*stride+size<=v.get('byteOffset',0)+v['byteLength']
  return [struct.unpack_from('<'+fmt*dim,data,off+i*stride) for i in range(cnt)]
 for i,n in enumerate(ns[1:3]):
  m=j['meshes'][n['mesh']];assert len(m['primitives'])==1;pr=m['primitives'][0]
  assert pr.get('mode',4)==4 and not pr.get('targets')
  assert get(pr['attributes']['POSITION'],3,{5126},6)==POS and get(pr['attributes']['NORMAL'],3,{5126},6)==[tuple(x*2 for x in p) for p in POS]
  assert get(pr['indices'],1,{5121,5123,5125},24)==[(x,) for x in IND]
  mat=j['materials'][pr['material']];assert mat.get('alphaMode','OPAQUE')=='OPAQUE' and not mat.get('doubleSided',False) and 'KHR_materials_unlit' not in mat.get('extensions',{})
  p=mat['pbrMetallicRoughness'];assert p['baseColorFactor']==([.875,.5,.25,1] if i==0 else [.5,.5,.5,1]) and p['metallicFactor']==([.75,.5][i]) and p['roughnessFactor']==([.125,.5][i])
 if not authored:
  sun=ns[3];assert sun['extensions']['KHR_lights_punctual']['light']==0 and 'mesh' not in sun and not sun.get('children')
  assert j['extensions']['KHR_lights_punctual']['lights'][0]['type']=='directional'
 return j,data
def document(b,pos,hdr):
 d=strict(b);assert d['version']=='1.0.0' and [n['name'] for n in d['nodes']]==NAMES
 for i,p in [(1,pos),(2,[.75,0,0])]:
  n=d['nodes'][i];assert n['parent']==0 and n['translation']==p and n['rotation']==[0,0,0,1] and n['scale']==[1,1,1] and n['visible'] is True
 assert (d.get('sky') is None)==hdr
 return d
def noenv(d):return {k:v for k,v in d.items() if k not in ('sky','environment')}
def envdoc(d):return {k:d.get(k) for k in ('sky','environment')}
def envomit(rows,custom):
 assert isinstance(rows,list) and all(type(o) is dict and set(o)=={'code','path','message'} and all(isinstance(v,str) and v for v in o.values()) for o in rows)
 found=[x for x in rows if x['code']=='environment_image']
 assert found==([{'code':'environment_image','path':'stage','message':'the HDR environment image is not stored'}] if custom else [])
 return [o for o in rows if o['code']!='environment_image']
def raw_env(e,stage,intensity):
 assert set(e)=={'map','light','settingIntensity','omissions'};samef(e['settingIntensity'],intensity)
 m=e['map'];assert type(m) is dict and set(m)=={'source','intensity','sh'}
 samef(m['intensity'],intensity);samef(m['sh']['intensity'],intensity)
 assert len(m['sh']['coeff'])==9 and all(len(v)==3 and all(type(x) in (int,float) and isfinite(x) for x in v) for v in m['sh']['coeff'])
 src=m['source']
 if stage=='original':
  assert src['kind']=='procedural'
  # The decoded native f32 values can be long JSON decimal expansions; compare
  # represented bits to the procedural constants rather than allowing a tolerance.
  assert set(src)=={'kind','zenith','horizon','ground'}
  for k,v in [('zenith',[.18,.24,.34]),('horizon',[.34,.36,.4]),('ground',[.08,.075,.07])]:
   assert [f32(x) for x in src[k]]==[f32(x) for x in v]
  if e['light'] is not None:samef(e['light']['intensity'],intensity)
 else:
  a=[.5,.75,7.] if stage=='b' else [7.,.75,.5]
  z=[.75,1.,6.25] if stage=='b' else [6.25,1.,.75]
  assert src=={'kind':'hdr','width':4,'height':2,'linearRgb':(a+z)*4}
  assert e['light']==m['sh']
 envomit(e['omissions'],stage!='original')
def tree(rows,ids):
 assert [x['id'] for x in rows]==ids and [x['name'] for x in rows]==NAMES and [x['depth'] for x in rows]==[0,1,1]
 assert all(x['visible'] is True for x in rows) and [x['id'] for x in rows if x['selected'] is True]==[ids[1]]
 assert ids==sorted(set(ids)) and all(idval(x) for x in ids)
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw);ids=o['ids']
 assert len(ids)==3 and ids==sorted(set(ids)) and all(idval(i) for i in ids)
 assert o=={'schema':'tria-r86-native-local-ibl-reference-v1','viewport':[128,96],'ids':ids,'nativeReferenceOnly':True,'manualTwoOptionRestoreExact':True,'validTwoHdrs':True,'invalidAtomic':True,'preservedRedo':True,'rows':NATIVE_ROWS}
 ob=a.native_origin.read_bytes();assert H(ob)==a.expected_native_origin_sha;origin=strict(ob)
 assert origin['schema']=='tria-r86-native-local-ibl-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb','tree.json','env.json')}|set(WIRE_NAMES.values())|{'oracle.json'}
 assert len(names)==60 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 data={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in data.items()}
 assert d['nativeWires']==WIRES
 for k,n in WIRE_NAMES.items():assert pair(data[n])==WIRES[k]
 glb_meshes(data[WIRE_NAMES['glb']],BEFORE,True)
 stage=['original','original','original','a','a','b','b','b','original','original','original']
 ints=[.8,.8,.8,.8,.4,.4,.8,.8,.8,.8,.8]
 rows={}
 for n,source,intensity in zip(NATIVE_ROWS,stage,ints,strict=True):
  b,j,g,t,e=(data[n+'.'+x] for x in ('rgba','json','glb','tree.json','env.json'));pos=EDITED if n in ('edited','reference-redo') else BEFORE
  healthy_pixels(b,128,96);doc=document(j,pos,source!='original');glb_meshes(g,pos);tree(strict(t),ids);raw_env(strict(e),source,intensity);rows[n]=(b,j,g,t,e)
 p=rows['prior'];assert rows['before']==p==rows['reference-restored']==rows['reference-undo']
 assert rows['edited']==rows['reference-redo'] and rows['edited'][0]!=p[0] and rows['edited'][2]!=p[2] and rows['invalid']==rows['b-target']
 for k in ('hdr-a','a-low','hdr-b-low','b-target','invalid'):
  row=rows[k];assert noenv(strict(p[1]))==noenv(strict(row[1])) and row[2:4]==p[2:4]
 assert rows['hdr-a'][0]!=p[0] and rows['hdr-a'][0]!=rows['a-low'][0]!=rows['hdr-b-low'][0] and rows['b-target'][0]!=p[0] and rows['b-target'][0]!=rows['hdr-a'][0]
 return {'files':60,'completeCpuRgba':11,'completeNativeEnvironmentJson':11,'nativeReferenceOnly':True,'manualTwoOptionRestoreExact':True,'validTwoHdrs':True,'invalidAtomic':True,'preservedRedo':True,'ids':ids}
def source_state(s,want,custom,visible=False):
 c=s['iblControls']
 if not want:
  assert [s['iblNative'],s['restoreMethod'],c['group'],c['status'],c['button']]==[None,False,False,None,None];return
 assert s['restoreMethod'] is True and c['group'] and not c['hidden'] and c['role']=='group' and c['label']=='Local environment lighting'
 assert s['iblNative']=={'custom':custom,'width':4 if custom else None,'height':2 if custom else None}
 st=c['status'];b=c['button'];assert st['role']=='status' and st['live']=='polite'
 assert ('Local HDR/EXR lighting' if custom else 'Scene original lighting') in st['text']
 if custom:assert re.search(r'4\s*[×x]\s*2',st['text']) and re.search(r'image (?:is )?not (?:included|stored)',st['text'],re.I)
 assert b['id']=='restore-local-ibl' and b['tag']=='BUTTON' and b['type']=='button' and b['text']=='Restore original lighting' and 'local-ibl-status' in b['describedBy'].split()
 assert b['disabled'] is False and b['tabIndex']==(0 if custom else -1) and b['ariaDisabled']==str(custom is False).lower()
 if visible:assert c['visible'] and b['visible'] and b['rect']['w']>=44 and b['rect']['h']>=44
def state(s,ids,pos,undo,redo):
 assert s['scene']==10 and s['staticExport'] and not s['playing'] and not s['busy'] and s['engine']=='cpu' and s['backend']=='CPU · Rust/WASM' and s['clips']==[]
 tree(s['tree'],ids);assert [x['id'] for x in s['hierarchy']]==ids and [x['label'] for x in s['hierarchy']]==NAMES
 assert s['nativeName']==s['picked']==NAMES[1] and s['local']['nodeId']==str(ids[1]) and s['local']['translation']==pos
 assert s['gizmo']['hasTarget'] and not s['gizmo']['visible']
 assert (s['undo'],s['redo'])==(undo,redo) and type(s['serial']) is int and s['serial']>0
def steady(a,b,intensity=False,history=True):
 for k in ('scene','t','yaw','pitch','zoom','playing','backend','engine','staticExport','address','physical','clips','gizmo','tree','nativeName','picked','scope','local'):exact(a[k],b[k])
 x=dict(a['settings']);y=dict(b['settings'])
 if intensity:x.pop('ibl');y.pop('ibl')
 exact(x,y)
 if history:assert (a['undo'],a['redo'])==(b['undo'],b['redo'])
def same(a,b,pixels=True):
 assert a[1:]==b[1:]
 if pixels:assert a[0]==b[0]
def trusted_click(e,id,view):
 assert e['id']==id and e['trusted'] is True and (e['detail']==0 if view=='desktop' else e['detail']>0)
def verify(a,d):
 want=a.expect=='desired';assert a.runner_exit.read_bytes()==(b'0\n' if want else b'1\n')
 assert d['schema']=='tria-r86-studio-local-ibl-v1' and d['scope']==SCOPE and d['targetPassed'] is want and d['signals']=={'errors':[],'external':[],'http':[]}
 assert d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 def get(desc,name):
  assert desc['file']==name and name not in seen
  p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={'bytes':desc['bytes'],'sha256':desc['sha256']};seen.add(name);return b
 for lane,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (lane['view'],lane['w'],lane['h'],lane['want'])==(view,w,h,want)
  assert lane['skip']['id']=='studio-skip-viewport' and lane['skip']['focusVisible'] is True and lane['downloadCount']==6
  ids=lane['ids'];fresh_ids=lane['freshIds'];assert len(ids)==len(fresh_ids)==3 and fresh_ids[0]>ids[-1]
  for group in (ids,fresh_ids):assert group==sorted(set(group)) and all(idval(x) for x in group)
  assert lane['file']==lane['freshFile']==[{'name':WIRE_NAMES['glb'],'bytes':WIRES['glb']['bytes']}]
  caps=lane['caps'];assert set(caps)==set(BASE_ROWS)|({'restored','inactive'} if want else set())
  acts=lane['actions'];start=len(seen);rows={};docs={}
  for n,v in caps.items():
   s=v['state'];stem=view+'-'+n
   pix=get(v['pixels'],stem+'.rgba');j=get(v['document'],stem+'.json');g=get(v['asset'],stem+'.glb')
   wh=[v['pixels']['w'],v['pixels']['h']];assert wh==s['physical'] and s['serial']==v['pixels']['serial'];healthy_pixels(pix,*wh)
   pos=EDITED if n in ('edited','redo-current') else BEFORE
   hist=(True,False) if n in ('edited','redo-current') else ((False,False) if n in ('before','fresh') else (False,True))
   state(s,fresh_ids if n=='fresh' else ids,pos,*hist)
   custom=n in ('hdr-a','a-low','b-low','b-target','notice-expired','invalid','camera-reset') or (not want and n in ('redo-current','undo-current'))
   docs[n]=document(j,pos,custom);glb_meshes(g,pos);source_state(s,want,custom,n in ('before','hdr-a','notice-expired','invalid','restored','inactive','fresh'))
   envomit(v['omissions'],custom);rows[n]=(pix,j,g)
  p=rows['prior'];same(rows['before'],p);assert rows['edited'][0]!=p[0] and rows['edited'][2]!=p[2]
  d0=docs['prior'];de=json.loads(json.dumps(docs['edited']));de['nodes'][1]['translation']=BEFORE;exact(d0,de)
  for k in ('hdr-a','a-low','b-low','b-target','notice-expired','invalid','camera-reset'):
   exact(noenv(d0),noenv(docs[k]));assert rows[k][2]==p[2];assert envomit(caps[k]['omissions'],True)==envomit(caps['prior']['omissions'],False)
  for k in ('hdr-a','b-target'):assert rows[k][0]!=p[0]
  assert rows['hdr-a'][0]!=rows['a-low'][0]!=rows['b-low'][0] and rows['b-target'][0]!=rows['hdr-a'][0]
  for k in ('notice-expired','invalid','camera-reset'):same(rows['b-target'],rows[k])
  for k in ('notice-expired','invalid'):assert caps[k]['state']['serial']==caps['b-target']['state']['serial']
  for k in ('hdr-a','b-target','notice-expired','invalid','camera-reset'):steady(caps['prior']['state'],caps[k]['state'])
  for k in ('a-low','b-low'):steady(caps['prior']['state'],caps[k]['state'],True)
  assert float(caps['prior']['state']['settings']['ibl'])==float(caps['hdr-a']['state']['settings']['ibl'])==float(caps['b-target']['state']['settings']['ibl'])==.8
  assert float(caps['a-low']['state']['settings']['ibl'])==float(caps['b-low']['state']['settings']['ibl'])==.4
  assert caps['b-low']['state']['notice']['hidden'] is False and caps['notice-expired']['state']['notice']['hidden'] is True and acts['noticeTransition']=={'afterLoadVisible':True,'expiredHidden':True}
  assert 'Could not load asset:' in caps['invalid']['state']['notice']['text']
  for act,k in [('hdrA','a'),('hdrB','b'),('invalid','bad')]:
   x=acts[act];assert x['selected']==[{'name':WIRE_NAMES[k],'bytes':WIRES[k]['bytes']}] and x['valid'] is (k!='bad');trusted_click(x['event'],'load-hdr',view)
  for name,value in [('initialIntensity','0.80'),('low','0.40'),('target','0.80')]:assert acts[name]=={'value':value,'focused':'ibl','actualKeyboard':True}
  assert acts['inactiveTab']['next']['id']=='tonemap' and acts['inactiveTab']['prev']['id']=='ibl' and acts['inactiveTab']['next']['focusVisible'] and acts['inactiveTab']['prev']['focusVisible']
  assert acts['cameraReset']['activation']==('touch' if view=='mobile' else 'keyboard')
  assert lane['legacyTab']['next']['tag']=='SUMMARY' and lane['legacyTab']['clear']['id']=='clear-pick'
  if want:
   same(rows['restored'],p);same(rows['inactive'],p);same(rows['undo-current'],p);same(rows['redo-current'],rows['edited'])
   assert caps['restored']['state']['serial']>caps['camera-reset']['state']['serial'] and caps['inactive']['state']['serial']==caps['restored']['state']['serial']
   steady(caps['prior']['state'],caps['restored']['state']);trusted_click(acts['restore']['event'],'restore-local-ibl',view)
   assert acts['inactiveDenied'] is False
   if view=='desktop':assert acts['restore']['leave']['next']['id']=='tonemap' and acts['restore']['leave']['prev']['id']=='ibl'
   else:assert acts['restore']['leave'] is None
  else:
   assert acts['restore'] is None and acts['inactiveDenied'] is None
   same(rows['undo-current'],rows['camera-reset']);assert rows['redo-current'][0]!=rows['camera-reset'][0]
   assert envdoc(docs['redo-current'])==envdoc(docs['camera-reset']);dd=json.loads(json.dumps(docs['redo-current']));dd['nodes'][1]['translation']=BEFORE;exact(dd,docs['camera-reset'])
   assert rows['redo-current'][2]!=rows['camera-reset'][2]
  same(rows['fresh'],rows['before'])
  assert all(acts[k]['activation']==('touch' if view=='mobile' else 'keyboard') for k in ('preUndo','redo','undo'))
  for x,n,k,t in zip(lane['downloads'],['before','before','custom','custom','restored' if want else 'still-custom','restored' if want else 'still-custom'],[1,2]*3,['json','glb']*3,strict=True):
   base='before' if n=='before' else ('notice-expired' if n=='custom' else ('restored' if want else 'camera-reset'))
   assert x['filename']=='Tria-Studio-local-asset.'+t and x['activation']==('touch' if view=='mobile' else 'keyboard')
   assert get(x,view+'-'+n+'-download.'+t)==rows[base][k] and x['before']['serial']==x['after']['serial']
  assert len(seen)-start==(51 if want else 45)
  views.append({'view':view,'nativeSelectedId':ids[1],'freshSelectedId':fresh_ids[1],'actualTarget':want,'rawFiles':len(seen)-start,'actualHdrLoads':2,'actualMalformedDenials':1,'noticeExpiryObserved':True,'originalStateAndRedoPreserved':want,'nativeOwnedSourceStatus':want,'retainedDownloads':6})
 assert len(d['lanes'])==2 and len(d['noJs'])==2
 for x,(view,w,h) in zip(d['noJs'],VIEWS,strict=True):assert x=={'view':view,'w':w,'h':h,'skipHidden':True,'findHidden':True,'iblHidden':True,'gizmoHidden':True}
 assert len(seen)==(102 if want else 90) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_reversible_local_ibl_and_persistent_source_status' if want else 'observed_local_hdr_adoption_without_restore_or_persistent_source_status','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 def denied(fn):
  try:fn()
  except (AssertionError,ValueError,struct.error):return
  raise AssertionError('invalid pure observation admitted')
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):denied(lambda:healthy_pixels(b,w,h))
 for b in (b'',b'glTF'+b'\0'*24):denied(lambda:glb_chunks(b))
 for id in (False,0,2**53):denied(lambda:idval(id))
 denied(lambda:envomit([],True));denied(lambda:envomit([{'code':'environment_image','path':'stage','message':'the HDR environment image is not stored'}],False))
 assert 11*5+5==60 and 2*(13*3+6)==90 and 2*(15*3+6)==102
 print('R86 parser-only: malformed buffers, GLBs, identity and omission transitions denied; exact inventory; no actual runtime claim.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 for n in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+n)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,n.replace('-','_')) is not None for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
