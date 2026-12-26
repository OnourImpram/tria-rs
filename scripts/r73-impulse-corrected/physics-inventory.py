#!/usr/bin/env python3
"""Read the complete actual tria-physics test named rows, including ignores."""
import argparse,hashlib,json,pathlib,re,zipfile
H=lambda b:hashlib.sha256(b).hexdigest()
HEADER=re.compile(r'^\s*(?:Running (?P<src>.+?) \((?P<exe>[^\n]+)\)|Doc-tests (?P<doc>\S+))\s*$',re.M)
RESULT=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$',re.M)
def canonical(groups):return H('\n'.join(sorted(json.dumps(g,sort_keys=True,separators=(',',':')) for g in groups)).encode())
def totals(groups):return tuple(sum(g[k] for g in groups) for k in ('passed','failed','ignored'))+(len(groups),)
def parse(raw,focused=False):
 s=raw.decode();heads=list(HEADER.finditer(s));ends=list(RESULT.finditer(s));assert heads
 assert len(ends)==len(re.findall(r'(?m)^test result:',s))
 if focused:assert len(heads)==len(ends)
 else:assert len(heads)+1==len(ends) # prior whole workspace known rustdoc split
 rows=[]
 for i,h in enumerate(heads):
  if not (h['doc']=='tria_physics' or (h['exe'] and re.search(r'/build/tria-physics/[^/]+/out/',h['exe'].replace('\\','/')))):
   assert not focused,h.groupdict()
   continue
  block=s[h.end():heads[i+1].start() if i+1<len(heads) else len(s)]
  sums=list(RESULT.finditer(block));assert len(sums)==1;m=sums[0]
  passed,failed,ignored,measured,filtered=map(int,m.groups()[1:]);assert m[1]=='ok' and failed==measured==filtered==0
  src='Doc-tests tria_physics' if h['doc'] else h['src'].replace('\\','/')
  seg=block[:m.start()]
  names=re.findall(r'(?m)^test (.+?) \.\.\. (ok|ignored|FAILED)(?:[^\n]*)$',seg)
  assert len(names)==len(set(names))==passed+ignored and sum(v=='ok' for _,v in names)==passed and sum(v=='ignored' for _,v in names)==ignored
  assert re.findall(r'(?m)^running (\d+) tests?\s*$',seg)==[str(passed+ignored)]
  rows.append({'package':'tria-physics','source':src,'subgroup':0,'passed':passed,'failed':failed,'ignored':ignored,'measured':measured,'filtered':filtered,'named':[list(x) for x in sorted(names)]})
 assert len({g['source'] for g in rows})==len(rows)
 return rows
def prior(archive):
 raw=archive.read_bytes();assert len(raw)==96485 and H(raw)=='2222cdb3c71ce7333e7e9eaf336657b660883ab321ee3c5c75111bfa44ea24b7'
 with zipfile.ZipFile(archive) as z:
  assert len(z.namelist())==len(set(z.namelist()))==17 and z.testzip() is None
  manifest=json.loads(z.read('manifest.json'));assert len(manifest)==16 and set(manifest)==set(z.namelist())-{'manifest.json'}
  assert all(len(z.read(n))==h['bytes'] and H(z.read(n))==h['sha256'] for n,h in manifest.items())
  assert all(z.read(n+'.exit')==b'0\n' for n in ('clippy','debug','fmt','guard','lineage','release','versions'))
  assert H(z.read('receipt.json'))=='a4d23717a5cc60fa36d658613f7039fe8e32dfaa537fec33d48f7c4be9f9f0f5'
  actual=json.loads(z.read('receipt.json'));assert actual['strict_all_actual_pass'] and actual['source']['product']=='a83d7370d6dda4a7782f1ff7c1e482c795d9323a'
  profiles={}
  for ph in ('debug','release'):
   b=z.read(ph+'.log');g=parse(b);assert totals(g)==(286,0,5,59)
   profiles[ph]={'whole_raw_sha256':H(b),'physics_named_sha256':canonical(g),'groups':sorted(g,key=lambda x:x['source'])}
  assert profiles['debug']['groups']==profiles['release']['groups']
  return {'classification':'previous_actual_R72_V2_root_workspace_physics_named_inventory','run':51990804756,'job':160748336975,'artifact':17929495928,'original_bytes':len(raw),'original_sha256':H(raw),'actual_receipt_sha256':H(z.read('receipt.json')),'actual_product':actual['source']['product'],'actual_product_tree':actual['source']['product_tree'],'accepted_main':'35883656d2d52ea254f0543942811adbe2f772d0','accepted_main_tree':'d7e97a46b1fe3a4027ec49dd830ad59256a9b29a','profiles':profiles}
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 a.out.write_text(json.dumps(prior(a.archive),sort_keys=True,indent=2)+'\n')
