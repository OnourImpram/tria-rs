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
 raw=archive.read_bytes();assert len(raw)==98278 and H(raw)=='b74835e8b459b8a1b08a797f4c4388ac248fdd11f2b5f830b26e8a5145899c7f'
 with zipfile.ZipFile(archive) as z:
  assert len(z.namelist())==len(set(z.namelist()))==17 and z.testzip() is None
  manifest=json.loads(z.read('manifest.json'));assert len(manifest)==16 and set(manifest)==set(z.namelist())-{'manifest.json'}
  assert all(len(z.read(n))==h['bytes'] and H(z.read(n))==h['sha256'] for n,h in manifest.items())
  assert all(z.read(n+'.exit')==b'0\n' for n in ('clippy','debug','fmt','guard','lineage','release','versions'))
  assert H(z.read('receipt.json'))=='534b21dd8add4981cfd644d7d7ab34bd20123770e89bd95867f9754847e9b7c3'
  actual=json.loads(z.read('receipt.json'));assert actual['strict_all_actual_pass'] and actual['source']['product']=='b1047254ed17639074ad47a3ed8b97ddc547c6cb' and actual['source']['product_tree']=='7d4739e9fc502775976f703417cb003490c5f341'
  profiles={}
  for ph in ('debug','release'):
   b=z.read(ph+'.log');g=parse(b);assert totals(g)==(295,0,5,62)
   assert canonical(g)=='935e09f1185f87bfb0e479c3dc05554b7b0d9b54355afb2a7422e564631b7854'
   assert H(b)==actual['profiles'][ph]['sha256']
   assert actual['profiles'][ph]['canonical_full_named_sha256']=='cddf7a6083f31646209cbab853859a456862b1e58afd3b5087384e0d19d193bf'
   profiles[ph]={'whole_raw_sha256':H(b),'physics_named_sha256':canonical(g),'groups':sorted(g,key=lambda x:x['source'])}
  assert profiles['debug']['groups']==profiles['release']['groups']
  return {'classification':'previous_actual_R73_root_workspace_physics_named_inventory','run':52001533068,'job':160782685026,'artifact':17933292268,'original_bytes':len(raw),'original_sha256':H(raw),'actual_receipt_sha256':H(z.read('receipt.json')),'actual_product':actual['source']['product'],'actual_product_tree':actual['source']['product_tree'],'accepted_main':'5e122ade9efb7abe5ef9bd2a938e724250654223','accepted_main_tree':'8d645586dd5270f3a0ac2424be136fc445060fb7','profiles':profiles}
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 a.out.write_text(json.dumps(prior(a.archive),sort_keys=True,indent=2)+'\n')
