#!/usr/bin/env python3
"""Independent complete raw and actual command gate for R87 native anisotropy maps."""
from pathlib import Path
import argparse,hashlib,json,re,struct,sys
from analytic import CASES,PERSPECTIVE,UNCHANGED,expected,pure
H=lambda b:hashlib.sha256(b).hexdigest()
def strict(b):
 def rows(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=rows)
def marker(log,tag):return [s[s.index(tag):].strip() for s in log.splitlines() if tag in s]
def status(p,name,want):
 assert (p/(name+'.exit')).read_bytes()==f'{want}\n'.encode(),name
 a=(p/(name+'.stdout')).read_text();b=(p/(name+'.stderr')).read_text()
 return a,b
DENIALS=strict((Path(__file__).parent/'denials.json').read_bytes())
assert len(DENIALS)==len(set(DENIALS))==76 and all(x.startswith('invalid-') for x in DENIALS)
BAKED=[c for c in CASES if c not in PERSPECTIVE]
OLD=['legacy-'+q for c in CASES for q in ([c,'baked-'+c] if c in BAKED else [c])]+['legacy-invalid-camera']
NEW=['desired-'+c for c in CASES]+['desired-empty','desired-worker-clamp','desired-alternating-prior-sheen']+DENIALS
assert len(OLD)==55 and len(NEW)==107
def oracle(role):
 if role=='legacy-invalid-camera' or role in DENIALS:
  return bytes((19,29,53,83))*4096, [0x7fc02345]*4096, False, True
 if role in ('desired-empty',):case,mapped='pattern',False
 elif role in ('desired-worker-clamp','desired-alternating-prior-sheen'):case,mapped='pattern',True
 elif role.startswith('legacy-baked-'):case,mapped=role[13:],True
 elif role.startswith('legacy-'):case,mapped=role[7:],False
 else:assert role.startswith('desired-');case,mapped=role[8:],True
 rgba,depth,_=expected(case,mapped)
 return rgba,depth,case in PERSPECTIVE,False
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--self-test',action='store_true');p.add_argument('--phase',choices=['old','corrected'])
 p.add_argument('--root',type=Path);p.add_argument('--old-pins',type=Path);p.add_argument('--retained-pins',type=Path)
 a=p.parse_args()
 if a.self_test:
  r=pure();assert len(r)==28 and sum(x['changedPixels']==0 for x in r)==3
  assert min(x['minMargin'] for x in r)>0.001
  assert expected('pattern',True)[0]==expected('alpha-decoy',True)[0]==expected('antipodal',True)[0]
  assert expected('turn-quarter',True)[0]==expected('model-quarter',True)[0]
  assert expected('zero-blue',True)[0]==expected('zero-authored',True)[0]
  for role in OLD+NEW:
   rgba,depth,_,_=oracle(role);assert len(rgba)==16384 and len(depth)==4096
  print(json.dumps(dict(cases=r,oldLabels=len(OLD),newLabels=len(NEW),denials=len(DENIALS),oldOwnRaw=440,newOwnRaw=856,correctedOwnRaw=1296),sort_keys=True,indent=2))
  return
 assert a.phase and a.root and a.retained_pins
 corrected=a.phase=='corrected';root=a.root
 oldmap={};newmap={};allraw={};retained={}
 # The immediately prior R86 own complete raw receipt is bound only after its
 # accepted main. No broad predecessor re-run is necessary for this scope.
 historical=strict(a.retained_pins.read_bytes())
 assert historical['phase']=='corrected' and historical['actualRaw']==5224 and historical['ownRaw']==1592 and historical['allRgbaExact'] and historical['allDepthAnalytic']
 prior_map={n.replace('/sheen/','/r86/',1):v for n,v in historical['rawSha256'].items() if '/sheen/' in n}
 assert len(prior_map)==1592
 for profile in ('debug','release'):
  q=root/profile
  out,err=status(q,'legacy',0);assert 'test result: ok. 1 passed; 0 failed;' in out
  want=[f'R87_ANISOTROPY_LEGACY case={label} workers={w} attachments=exact' for w in (1,4) for label in OLD]
  assert marker(out,'R87_ANISOTROPY_LEGACY ')==want
  assert marker(out,'R87_ANISOTROPY_LEGACY_TERMINAL ')==['R87_ANISOTROPY_LEGACY_TERMINAL cases=28 baked=26 images=110 raw_buffers=220 constructors=4 uv=2 tangent=2']
  out,err=status(q,'api',0 if corrected else 101)
  if corrected:
   assert not re.search(r'(?m)^error(?:\[|:)',err)
  else:
   messages=re.findall(r'(?m)^error\[(E\d+)\]: (.+)$',err)
   assert len(messages)==1 and messages[0][0]=='E0599' and 'render_with_anisotropy_maps' in messages[0][1] and 'no method named' in messages[0][1]
   assert len(re.findall(r'(?m)^\s*--> .*r87_anisotropy_map_api\.rs:6:20$',err))==1
   assert len(re.findall(r'(?m)^error:',err))==1 and 'could not compile' in err
  if corrected:
   out,err=status(q,'desired',0);assert 'test result: ok. 1 passed; 0 failed;' in out
   assert marker(out,'R87_ANISOTROPY_DESIRED ')==[f'R87_ANISOTROPY_DESIRED case={label} workers={w} attachments=exact' for w in (1,4) for label in NEW]
   assert marker(out,'R87_ANISOTROPY_DENIAL ')==[f'R87_ANISOTROPY_DENIAL case={label} workers={w} typed=exact atomic=exact' for w in (1,4) for label in DENIALS]
   assert marker(out,'R87_ANISOTROPY_DESIRED_TERMINAL ')==['R87_ANISOTROPY_DESIRED_TERMINAL cases=28 baked=26 positives=31 denials=76']
  else:assert not any((q/('desired.'+x)).exists() for x in ('stdout','stderr','exit'))
  out,_=status(q,'scalar-anisotropy',0)
  assert 'surface::tests::anisotropy_stretches_the_highlight_along_one_direction' in out and 'test result: ok. 1 passed; 0 failed;' in out
  for command in ('r86-legacy','r86-desired'):
   out,_=status(q,command,0);assert 'test result: ok. 1 passed; 0 failed;' in out
  for f in (q/'r86').iterdir():
   assert f.is_file() and not f.is_symlink() and f.stat().st_size==16384
   n=f.relative_to(root).as_posix();assert n in prior_map and H(f.read_bytes())==prior_map[n]
   retained[n]=H(f.read_bytes())
  raw=q/'anisotropy';labels=OLD+(NEW if corrected else [])
  assert {p.name for p in raw.iterdir()}=={f'{label}-w{w}.{ext}' for label in labels for w in (1,4) for ext in ('rgba','depth')}
  for label in labels:
   rgba,depth,persp,sentinel=oracle(label)
   for w in (1,4):
    c=raw/f'{label}-w{w}.rgba';z=raw/f'{label}-w{w}.depth'
    assert all(v.is_file() and not v.is_symlink() for v in (c,z))
    cb=c.read_bytes();zb=z.read_bytes()
    assert cb==rgba,(profile,label,w,'color')
    assert len(zb)==16384
    if sentinel:assert zb==struct.pack('<I',0x7fc02345)*4096
    elif persp:
     assert all(abs(x[0]-y)<2e-7 for x,y in zip(struct.iter_unpack('<f',zb),depth,strict=True)),(profile,label,w,'depth')
    else:assert zb==b''.join(struct.pack('<f',d) for d in depth)
    for f,b in [(c,cb),(z,zb)]:
     n=f.relative_to(root).as_posix();allraw[n]=H(b);(oldmap if label in OLD else newmap)[n]=H(b)
    if w==4:
     assert cb==(raw/f'{label}-w1.rgba').read_bytes() and zb==(raw/f'{label}-w1.depth').read_bytes(),(profile,label,'worker equivalence')
    if corrected and label.startswith('desired-') and label[8:] in CASES:
     case=label[8:]
     assert zb==(raw/f'legacy-{case}-w{w}.depth').read_bytes()
     if case in BAKED:
      assert cb==(raw/f'legacy-baked-{case}-w{w}.rgba').read_bytes()
      assert zb==(raw/f'legacy-baked-{case}-w{w}.depth').read_bytes()
 assert retained==prior_map
 assert len(oldmap)==440 and len(newmap)==(856 if corrected else 0)
 for n,h in allraw.items():
  if n.startswith('debug/'):assert allraw['release/'+n.removeprefix('debug/')]==h
 if corrected:
  assert a.old_pins
  o=strict(a.old_pins.read_bytes());assert o['phase']=='old' and o['oldRawSha256']==oldmap and o['retainedR86Sha256']==retained and o['soleMissingApiBoth'] is True
 else:assert a.old_pins is None
 assert (root/'status-before.txt').read_bytes()==(root/'status-after.txt').read_bytes()==b''
 print(json.dumps(dict(schema='tria-r87-anisotropy-map-actual-v1',phase=a.phase,allRgbaExact=True,allDepthAnalytic=True,allWorkerProfilesExact=True,soleMissingApiBoth=not corrected,oldExactJoin=corrected,oldRawSha256=oldmap,newRawSha256=newmap,retainedR86Sha256=retained,rawOwn=len(allraw),rawRetained=len(retained),rawTotal=len(allraw)+len(retained),typedDenials=304 if corrected else 0,allAnalyticCaseCounts=pure()),sort_keys=True,indent=2))
if __name__=='__main__':main()
