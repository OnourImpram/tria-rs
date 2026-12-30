#!/usr/bin/env python3
"""Pure strict R98 CPU source guard. Unbound definition may not run."""
import hashlib,json,os,pathlib,re,subprocess,sys
from pathlib import Path
ROOT=Path.cwd();HERE=Path(__file__).resolve().parent
P=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
EXACT_CROSS_OWNER=json.loads("{\"crates/tria-scene/src/scene.rs\":{\"after\":{\"bytes\":30166,\"sha256\":\"2dfd97a12d2bd6ad6559879bff804215d417e5f678ff8b9f73c49b25ccc67abc\"},\"before\":{\"bytes\":30079,\"sha256\":\"8b72d34f41840b595885a227b0eeb772402ef50186dff1753fe0ee7a64a42519\"},\"blob\":\"873650622e1fc04d202195be6a14354e43c7752a\",\"exactInverse\":true,\"literalSuffix\":\"\\n#[cfg(test)]\\nmod r98_world_matrix_controls;\\n\\n#[cfg(test)]\\nmod r98_world_matrix_tests;\\n\",\"status\":\"M\"},\"crates/tria-scene/src/scene/r98_world_matrix_controls.rs\":{\"after\":{\"bytes\":4053,\"sha256\":\"a164a3a98638ef92330f0253f31411bd0c986bd9f4a32bd63b73012a1e71191a\"},\"blob\":\"e8dd76ba2c510817bd4cb8522e42c780ee38d08e\",\"status\":\"A\"},\"crates/tria-scene/src/scene/r98_world_matrix_tests.rs\":{\"after\":{\"bytes\":8870,\"sha256\":\"462b9cc386f94d1868f73e08e6fb4e31acad447b2c94f8eba2ff90ca9d9ffc60\"},\"blob\":\"cd2e2f05e69594eee54e4be45e85f1dae5939a1e\",\"status\":\"A\"}}")
def need(v,m):
 if not v: raise ValueError(m)
def git(*a):
 return subprocess.check_output(['git',*a],cwd=ROOT,env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c,t,parents):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
 need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode() and [v[7:].decode()for v in h if v.startswith(b'parent ')]==parents,'exact raw identity '+c)
 return {'commit':c,'tree':t,'parents':parents,'raw':P(b)}
def manifest_rows(p):
 b=p.read_bytes();d={}
 for l in b.decode().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  (.+)',l);need(m and m[2] not in d,'literal unique manifest '+str(p));q=pathlib.PurePosixPath(m[2]);need(q.as_posix()==m[2]and not q.is_absolute()and '..'not in q.parts,'safe manifest path');d[m[2]]=m[1]
 need(b==''.join(f'{v}  {k}\n'for k,v in sorted(d.items())).encode(),'canonical manifest order '+str(p))
 return b,d
def scope(c):
 tree=git('ls-tree','-r','--name-only','-z',c).decode().rstrip('\0').split('\0')
 return {n for n in tree if n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'} or n.endswith('/Cargo.toml') or n.startswith(tuple('crates/'+k+'/'for k in ('tria-camera','tria-geometry','tria-math','tria-render','tria-scene')))}
def blob(c,n):
 return git('show',c+':'+n)
def main():
 x=json.loads((HERE/'source-pins.json').read_bytes())
 need(x['status']=='BOUND','unbound helper must fail closed')
 base=x['acceptedMain'];ct=x['canonical'];head=git('rev-parse','HEAD').decode().strip()
 need(head==os.environ['GITHUB_SHA'] and re.fullmatch('[0-9a-f]{40}',head),'actual hosted checkout identity')
 need(not git('status','--porcelain','--untracked-files=no'),'no modified tracked bytes')
 base_id=ident(base['commit'],base['tree'],base['parents'])
 need(base_id['raw']=={'bytes':1205,'sha256':'c6f380227e9fbf2886c57e9737013198d37199e435d666514fe63aec1024f285'},'exact accepted-main raw pin')
 ct_id=ident(ct['commit'],ct['tree'],[base['commit']])
 ht=git('rev-parse','HEAD^{tree}').decode().strip();helper_id=ident(head,ht,[ct['commit']])
 b,old=manifest_rows(HERE/'base-source.sha256');a,cur=manifest_rows(HERE/'canonical-source.sha256')
 need(P(b)==x['baseManifest']=={'bytes':45346,'sha256':'30888d6bdf3deb6eb4f1495c306bd078e37a6280214298e6f08752eabd85e268'} and len(old)==401 and set(old)==scope(base['commit']),'complete R97 accepted focused closure')
 need(P(a)==x['canonicalManifest'] and set(cur)==scope(ct['commit'])==scope(head),'complete current canonical and helper focused closure')
 fixtures=json.loads((HERE/'fixture-pins.json').read_bytes());need(len(fixtures)==7,'seven exact CPU fixture paths')
 own={n for n,v in fixtures.items()if v['status']=='A'}
 cross=x['crossOwner'];cross_a={p for p,r in cross.items()if r['status']=='A'};cross_m={p for p,r in cross.items()if r['status']=='M'}
 need(cross==EXACT_CROSS_OWNER and len(own)==6 and not set(cross)&set(fixtures) and cross_m<=set(old) and not cross_a&set(old) and set(cur)==set(old)|own|cross_a,'only explicit own and scene test-only changes')
 n='crates/tria-render/src/raster.rs';r=fixtures[n]
 need(r['status']=='M' and r['literalSuffix']=='\n#[cfg(test)]\n#[path = "r98_static_frustum_tests.rs"]\nmod r98_static_frustum_tests;\n' and r['exactInverse'] is True,'exact test-only registration suffix')
 for path,h in old.items():
  v=blob(base['commit'],path);need(P(v)['sha256']==h,'literal accepted source '+path)
  if path==n:
   need(P(v)==r['before'] and P(v+r['literalSuffix'].encode())==r['after'] and blob(ct['commit'],path)==v+r['literalSuffix'].encode(),'only cfg(test) registration change')
  elif path in cross_m:
   p=cross[path];need(p['exactInverse']is True and P(v)==p['before'] and blob(ct['commit'],path)==v+p['literalSuffix'].encode() and P(blob(ct['commit'],path))==p['after'],'explicit scene cfg(test) registration inverse')
  else:need(cur[path]==h and blob(ct['commit'],path)==v,'unchanged accepted compiler source '+path)
 for path,p in fixtures.items():
  v=blob(ct['commit'],path)
  need(P(v)==p['after'] and hashlib.sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest()==p['blob'],'exact own frozen fixture '+path)
 for path,p in cross.items():
  v=blob(ct['commit'],path);need(P(v)==p['after'] and hashlib.sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest()==p['blob'],'exact independently approved cross-owner fixture '+path)
 for path,h in cur.items():
  v=blob(ct['commit'],path);need(blob(head,path)==v==(ROOT/path).read_bytes() and P(v)['sha256']==h,'literal current hosted compiler source '+path)
 hist=json.loads((HERE/'prior-r97-identity.json').read_bytes())
 need(hist['independentReceipt']=={'bytes':696983,'sha256':'142973a4811e8d59d9ae693dbb69f51dae05a318f070e29816deadbd7ecea222'} and hist['original']['run']==52657915662 and hist['original']['job']==162958963073 and hist['original']['artifact']==18201899174 and hist['original']['terminal']=='SUCCESS','previous corrected exact independent source/actual chain')
 print(json.dumps({'schema':'r98-old-cpu-current-source-v1','acceptedMain':base_id,'canonical':ct_id,'helper':helper_id,'baseRows':len(old),'currentRows':len(cur),'baseManifest':P(b),'currentManifest':P(a),'crossOwner':cross,'allCurrentGitAndDiskLiteral':True,'previousAdmittedActual':hist,'priorOriginalArchivePhysicallyRereadNow':False},sort_keys=True,indent=2))
if __name__=='__main__':main()
