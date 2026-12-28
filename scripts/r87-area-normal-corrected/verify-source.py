#!/usr/bin/env python3
"""Bind corrected runtime source exactly after independent actual formatter admission."""
import hashlib,json,pathlib,re,subprocess,sys,runpy
assert __debug__
D=pathlib.Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{'bytes':len(b),'sha256':H(b)}
S=('Cargo.toml','Cargo.lock','crates/tria-geometry','crates/tria-math')
M='crates/tria-geometry/src/mesh.rs';F='crates/tria-geometry/tests/r87_area_normal_residual.rs'
DOC='docs/RECOMPUTED_SMOOTH_NORMALS.md'
def strict(raw):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def verify(repo,helper):
 g=lambda *a:subprocess.check_output(['git','-C',str(repo),*a])
 pinraw=(D/'binding.json').read_bytes();pin=strict(pinraw);assert pin['schema']=='tria-r87-area-normal-corrected-source-binding-v1'
 assert b'__' not in pinraw,'not yet bound'
 def identity(c):
  raw=g('cat-file','commit',c);assert hashlib.sha1(b'commit '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==c
  rows=raw.split(b'\n\n',1)[0].decode().splitlines();assert rows[0].startswith('tree ')
  tree=rows[0][5:];assert g('rev-parse',c+'^{tree}').decode().strip()==tree
  return dict(commit=c,tree=tree,parents=[r[7:] for r in rows if r.startswith('parent ')])
 blob=lambda c,p:g('show',c+':'+p)
 scope=lambda c:g('ls-tree','-r',c,'--',*S)
 projection=lambda c:{'entries':len(scope(c).splitlines()),'sha256':H(scope(c))}
 path_delta=lambda a,b:g('diff','--name-status',a,b,'--',*S).decode().splitlines()
 B,C,O,P,N=(pin[k]['commit'] for k in ('base','canonical','oldHelper','preformat','normalized'))
 assert all(re.fullmatch('[a-f0-9]{40}',c) for c in (B,C,O,P,N,helper))
 for key,c in [('base',B),('canonical',C),('oldHelper',O),('preformat',P),('normalized',N)]:assert identity(c)==pin[key],key
 assert pin['canonical']['parents']==[B] and pin['oldHelper']['parents']==[C] and pin['preformat']['parents']==[C] and pin['normalized']['parents']==[P]
 h=identity(helper);assert h['parents']==[N] and g('rev-parse','HEAD').decode().strip()==helper
 assert not g('status','--porcelain','--untracked-files=no')
 assert projection(C)==projection(O)==pin['canonicalProjection'] and scope(C)==scope(O)
 assert path_delta(C,P)==['M\t'+M] and path_delta(P,N)==pin['normalizedDelta']
 assert set(pin['normalizedDelta'])<={'M\t'+M,'M\t'+F}
 assert projection(N)==projection(helper)==pin['normalizedProjection'] and scope(N)==scope(helper)
 assert not path_delta(N,helper)
 # Recheck the root map that was independently tied to the actual formatter
 # archive before source binding, including literal geometry before/after pins.
 rows_raw=(repo/'scripts/r87-corrected-root/formatter-rows.json').read_bytes()
 assert R(rows_raw)==pin['formatter']['rows']
 rows=strict(rows_raw);assert len(rows)==22 and len({r['path'] for r in rows})==22
 for name in (M,F):
  row=[r for r in rows if r['path']==name];assert len(row)==1
  row=row[0]
  for side,c in [('before',P),('after',N)]:
   assert R(blob(c,name))=={'bytes':row[side+'_bytes'],'sha256':row[side]}
   assert g('rev-parse',c+':'+name).decode().strip()==row[side+'_blob']
 assert R(blob(C,F))=={k:pin['fixtureBefore'][k] for k in ('bytes','sha256')} and g('rev-parse',C+':'+F).decode().strip()==pin['fixtureBefore']['blob']
 assert blob(C,F)==blob(P,F)==blob(O,F)
 for name,row in pin['preformatProduct'].items():
  assert R(blob(C,name))=={k:row['before'][k] for k in ('bytes','sha256')}
  assert R(blob(P,name))=={k:row['after'][k] for k in ('bytes','sha256')}
  assert g('rev-parse',P+':'+name).decode().strip()==row['after']['blob']
 for name,row in pin['normalizedPins'].items():
  assert blob(N,name)==blob(helper,name)==(repo/name).read_bytes()
  assert R(blob(N,name))=={k:row[k] for k in ('bytes','sha256')}
  assert g('rev-parse',N+':'+name).decode().strip()==row['blob']
 # All original scope pins, oracle, runner, old classifier and official source are literal.
 old=runpy.run_path(str(D/'verify-old-source.py'))
 assert old['predict'](repo,B)==scope(C)==scope(O)
 for path,(size,digest) in old['PINS'].items():
  assert R(blob(B,path))==R(blob(C,path))==R(blob(O,path))=={'bytes':size,'sha256':digest}
  if path not in (M,DOC):assert blob(C,path)==blob(N,path)==blob(helper,path)==(repo/path).read_bytes()
 for name in ('expected.json','oracle.py','official.mjs','read-official.py','run-proof.sh','verify-raw.py','verify-old-source.py'):
  oldname='verify-source.py' if name=='verify-old-source.py' else name
  assert (D/name).read_bytes()==blob(O,'scripts/r87-area-normal-old/'+oldname),name
 delta=g('diff','--name-status',N,helper).decode().splitlines()
 assert delta and all(x=='M\t.github/workflows/ci.yml' or (x.startswith('A\t') and x.split('\t',1)[1].startswith('scripts/r87-')) for x in delta)
 return dict(classification='R87_exact_corrected_source_only',binding=R(pinraw),base=pin['base'],canonical=pin['canonical'],oldHelper=pin['oldHelper'],preformat=pin['preformat'],normalized=pin['normalized'],helper=h,
             normalizedProjection=pin['normalizedProjection'],normalizedPins=pin['normalizedPins'],formatter=pin['formatter'],helperOnlyDelta=delta)
if __name__=='__main__':
 assert len(sys.argv)==3
 print(json.dumps(verify(pathlib.Path(sys.argv[1]).resolve(),sys.argv[2]),sort_keys=True,indent=2))
