#!/usr/bin/env python3
"""Exact accepted base, genuine old canonical/helper, integrated preformat and actual normalization."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r93-displacement-corrected'
BASE='5bfa7b5177bfd65b0f041a8860b88cca199b2974';BT='ba5f3385d6c52e75049a7021a6c65dd2a2d8e965'
CAN='da298ef4f01571925a1e71f38a782f47030ff03f';CT='545014c84392f1eb0de5906ec31ccf88ab3a7e4e'
OLD='afc3f194aa4f3c960c468c6716180bd9888e31b7';OT='d3f9b018ba1d721499a5c71622fb824c04caaed2'
PRE='3072031c3a5fe9d6f51536fbb5ae01f523f7ac5b';PT='9a88416d696a8870c6d2370b924a192014511809'
NORM='08f95888fa998e71b53ec1f8126ebb83161a8c0d';NT='c11579e969636ab19bb39c03b2a3ba5d9b100351'
PRIORN='89e33ade523c23ad17bd229116fc4e3b187abe44';PRIORH='fa593d41cded38fff385533891a76c9be7ed4b10'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c,t,parents):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode()and [x[7:].decode()for x in h if x.startswith(b'parent ')]==parents
def focus(ref):
 return sorted(n for n in git('ls-tree','-rz','--name-only',ref).decode().rstrip('\0').split('\0')if n.startswith(tuple('crates/tria-'+x+'/'for x in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(name):
 b=(P/name).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1)
  assert len(h)==64 and all(x in '0123456789abcdef'for x in h)and n not in d and n==pathlib.PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
 assert list(d)==sorted(d)
 return b,d
def snap(ref,rows):
 assert focus(ref)==list(rows)
 for n,h in rows.items():assert H(git('show',ref+':'+n))==h,n
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=all')
ident(BASE,BT,['c7e8fea3f25f7da723e5d6bace0705e51477e938','b1bc95a59b5ed1236f87f0302bf8b9237f093f79']);ident('b1bc95a59b5ed1236f87f0302bf8b9237f093f79',BT,['9c0ae3687e85d5e6bce3190360d865f2cb44898a']);ident('9c0ae3687e85d5e6bce3190360d865f2cb44898a','e42f39d484e021c33ee57fec6c1f0abef97ff491',['c7e8fea3f25f7da723e5d6bace0705e51477e938']);ident(CAN,CT,[BASE]);ident(OLD,OT,[CAN]);ident(PRE,PT,[CAN]);ident(NORM,NT,[PRE]);ident(head,ht,[NORM])
ab,a=manifest('base-source.sha256');cb,c=manifest('canonical-source.sha256');hb,h=manifest('historical-source.sha256');pb,p=manifest('preformat-source.sha256');nb,n=manifest('normalized-source.sha256')
assert pair(ab)=={'bytes':40429,'sha256':'9988d072390873bf9ea70a66b652ccbf02951968cdda4c1c780f81ac99cdee11'} and pair(cb)=={'bytes':41144,'sha256':'198846247e36cae7a0c5432e54317d28e13b706c584fb021e2b066ffed3f1c78'} and pair(hb)=={'bytes':40429,'sha256':'73446cd5688b266db9c8b0f8eb3f6c640908ddc46deb9c530765d444e068350d'}
assert pair(pb)=={'bytes':41256,'sha256':'5024d432fab56ddd4110b6749b7cdf0588d643aa19952071c368a55f06a79c52'} and pair(nb)=={'bytes':41256,'sha256':'37c6849dc1f148191690b4382774647dc699dde0ece6423960259382e68408b6'}
assert len(a)==len(h)==359 and len(c)==365 and len(p)==len(n)==366 and set(p)==set(n)and all(c[k]==v for k,v in a.items())
for ref,rows in [(BASE,a),(CAN,c),(OLD,c),(PRE,p),(NORM,n),(head,n),(PRIORN,h),(PRIORH,h)]:snap(ref,rows)
priorb=(P/'prior-r92.json').read_bytes();oldb=(P/'prior-r93-old.json').read_bytes()
assert pair(priorb)=={'bytes':279844,'sha256':'88d99230d32d035101b2834cd8008e2ea962a71f5761f6b54f1ae7d93c8e0529'} and pair(oldb)=={'bytes':186557,'sha256':'f7035fb0699bca490ff8c2dfbe5987eb6ecadfa9b262227644972901df03e87b'}
prior=json.loads(priorb);old=json.loads(oldb)
ident(PRIORN,prior['normalizedTree'],['036feecfc4a1b3cf7fd43d2291bbb44d9c8d7389']);ident(PRIORH,prior['helperTree'],[PRIORN])
assert prior['acceptedMain']['commit']==BASE and prior['oldSourceFocus']==pair(hb)and prior['acceptedSourceFocus']==pair(ab)and old['helper']=={'commit':OLD,'tree':OT}and old['canonical']=={'commit':CAN,'tree':CT}and old['priorR92']==pair(priorb) and old['source']['canonicalSource']==pair(cb)
repair='crates/tria-render/tests/r92_ibl_occlusion_support/mod.rs'
assert {k for k in a if a[k]!=h[k]}=={repair}
before=git('show',PRIORN+':'+repair);after=git('show',BASE+':'+repair)
oldline=b'        for i in 0..3 {\n            env.sh9.sh_coefficients[0][i] = (l00(c)[i] * multi(a, albedo(c)[i])) as f32;\n        }\n'
newline=b'        for (i, coefficient) in env.sh9.sh_coefficients[0].iter_mut().enumerate() {\n            *coefficient = (l00(c)[i] * multi(a, albedo(c)[i])) as f32;\n        }\n'
assert prior['soleSourceRepair']=={'path':repair,'before':pair(before),'after':pair(after),'literalInverse':True}and before.count(oldline)==after.count(newline)==1 and before.replace(oldline,newline)==after and after.replace(newline,oldline)==before
changesb=(P/'preformat-changes.json').read_bytes();assert pair(changesb)=={'bytes':432,'sha256':'60c3e434becd5814142a29f91fdef1bdfc88215c9492ba5f892f954eee542418'}
changes=json.loads(changesb)
expected={'crates/tria-geometry/src/pcd.rs':'fd957a0fc1a41e27da3c1611304942251bfef68a2d8eba8684e36df2f358c8ec','crates/tria-math/src/mat4.rs':'291a8805b02fb037b7a65d3e686db704c9c40249ae4840771c33c4e691fd3179','crates/tria-render/src/lib.rs':'f5a3f0247c6c5ea66b80f043c9780f587af93f5ca09866f510a221d4a32ab14f','crates/tria-render/src/vertex_displacement.rs':'3c51d070a9cd86b912dd041d1c13ceaaeec34eab8b616f21b2e1fe72501f7f32'}
assert changes==expected=={k:v for k,v in p.items()if c.get(k)!=v}and set(p)==set(c)|{'crates/tria-render/src/vertex_displacement.rs'}
fixtures={k for k in c if k.startswith(('crates/tria-render/tests/r93_displacement','crates/tria-render/tests/r92_ibl_occlusion'))}
assert len(fixtures)==8 and all(p[k]==c[k]for k in fixtures)
# Old genuine helper's canonical source/fixtures are exactly the observed archived source.
assert pair(git('show',OLD+':scripts/r93-displacement-old/source.sha256'))==pair(cb)
assert pair(git('show',OLD+':scripts/r93-displacement-old/fixture-pins.json'))==old['source']['fixturePins']
assert pair(git('show',OLD+':scripts/r93-displacement-old/cross-owner-pins.json'))==old['source']['crossOwnerPins']
fo=(P/'formatter-origin.json').read_bytes();assert H(fo)=='31850920972ceac1723c2ed178925c160750c7ad4c6bad5708e0fdf0e15736ef'
f=json.loads(fo);assert f['schema']=='tria-r93-cpu-displacement-corrected-formatter-origin-v1'and f['preformat']=={'commit':PRE,'tree':PT}and f['normalized']=={'commit':NORM,'tree':NT}and f['actualFormatterConclusion']=='success'and f['allActualFormatterRowsExact']is True
rootrows=(R/'scripts/r93-corrected-root/formatter-rows.json').read_bytes()
assert pair(rootrows)==f['rootRows'] and {k for k in p if p[k]!=n[k]}==set(f['focusedChangedRows'])
for k,v in f['focusedChangedRows'].items():
 assert v['before']==pair(git('show',PRE+':'+k))and v['after']==pair(git('show',NORM+':'+k))
for k,hv in n.items():
 fp=R/k;b=fp.read_bytes();assert fp.is_file()and not fp.is_symlink()and fp.resolve()==fp and H(b)==hv and b==git('show',NORM+':'+k)==git('show',head+':'+k)
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==git('rev-parse',NORM+':'+k).decode().strip()
print(json.dumps({'schema':'tria-r93-cpu-displacement-corrected-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':CAN,'tree':CT},'preformat':{'commit':PRE,'tree':PT},'normalized':{'commit':NORM,'tree':NT},'helper':{'commit':head,'tree':ht},'baseRows':359,'canonicalRows':365,'preformatRows':366,'normalizedRows':366,'baseSource':pair(ab),'canonicalSource':pair(cb),'historicalSource':pair(hb),'preformatSource':pair(pb),'normalizedSource':pair(nb),'preformatChanges':pair(changesb),'formatterOrigin':pair(fo),'priorOldHelper':{'commit':OLD,'tree':OT},'priorOldSourceLiteral':True,'priorSourceOnlyIteratorRepair':True,'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
