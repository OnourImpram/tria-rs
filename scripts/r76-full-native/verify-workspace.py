#!/usr/bin/env python3
"""R76 exact actual workspace guard, all retained R75 names and nine new groups."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='bc8082719da9b2deb2783336d0fc2f43494197af'
BASE_TREE='da3490daade4c8552a3a8308cceedd94adedd483'
CANONICAL='a5a865a1052fef64a7c505fbda098dedaf4d0653';CANONICAL_TREE='14c53ff74ad55ea33d7cc46d821b01d5c5a4634a'
FIRST='a27fc36b393c02395fa652003d565f4d43f61a22';FIRST_TREE='3abb613992eb50de430a0fd84c2bb97e220b6509'
TEST='ebee6bd35da863a3934c46448e7513d8cd860882';TEST_TREE='3a1a97f45e9cb8a38019ab1c23db727bf7a0e4e9'
PRE_FORMAT='aa06725f88df3a55b2170b080cda7d7ff3af7955';PRE_FORMAT_TREE='20feba8c23a45f77e2f99ac86c53497ab904e577'
NORMALIZED='a5deffb5e4ad1ce30b02f61d3c11fc280b8462b8';NORMALIZED_TREE='70779d7cb054744ccf9e22df76123a0d575a5d99'
FORMAT_ORIGINAL_SHA='f7a8451f899a8f5a1657fcd0cedec6e8dcd7fdedbca725744f4f159bfea04e9c';FORMAT_ROWS_SHA='45b0fec5fdf3763cbabf593d894b7ef1dba5ab534449c442db3018f0841495ab'
PRIOR_NATIVE_TREE_SHA='407496b1c8d580205c1e32ae8e9c7993d20cc04a49617cc2ad767d711267bda1'
NATIVE_ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
NATIVE_SOURCE_CHAIN=[
 (BASE,BASE_TREE,541,PRIOR_NATIVE_TREE_SHA),
 (CANONICAL,CANONICAL_TREE,548,'da09b0091f9f8efd62dacf82b6af341204a31ab6b3b925f28fef5a26d1cb6982'),
 (FIRST,FIRST_TREE,551,'c032c22d4558908f423de2fbb7b84bbb9e1add7ffe3b5f2c1c5a2da45b52ac43'),
 (TEST,TEST_TREE,554,'6687f529d2470d2d51f860675663c943a19913417de354c8be9386c70c0ff623')]
PRIOR={'artifact':17942858616,'run':52028313955,'bytes':100196,'sha256':'480446dc160166a28c3cc63997e69de2531edf74ce7c4cc6a25d2905351fd6e2','actual_product':'fc25953a97a2f700d39788a3a2e126965c443ab2','actual_tree':'485b9b51192dd42b12de63eee00551ab2f21b729','debug_sha256':'980c0ce493518181eb536edadc8bb93a9f7a82c39856b4dc297c6a9ad6b872fe','release_sha256':'a88f7498f6734b57c58c4e8b93bcceabae043aa42fae683d3be3e3a036b61b05','receipt_sha256':'7dc4393c7ddb936c3075cd9a221960c41826c33dc8c5126fe5115b304abc34b1'}
PRIOR_CANONICAL='b1e680f7668a1ebef7de238cc648c659f6943728bd113135621ff947bfc6524f'
NEW_GROUPS={
 ('tria-geometry','tests/r76_all_triangle_ray_legacy.rs'):{'r76_legacy_nearest_and_individual_triangle_contacts'},
 ('tria-geometry','tests/r76_all_triangle_ray_desired.rs'):{'r76_desired_ordered_all_triangle_contacts'},
 ('tria-geometry','tests/r76_all_ray_max_distance_legacy.rs'):{'r76_legacy_representable_distance_rounding_boundary'},
 ('tria-geometry','tests/r76_all_ray_max_distance_desired.rs'):{'r76_desired_all_hit_representable_distance_rounding_boundary'},
 ('tria-geometry','tests/r76_all_ray_midpoint_legacy.rs'):{'r76_legacy_weighted_midpoint_rounds_finite'},
 ('tria-geometry','tests/r76_all_ray_midpoint_desired.rs'):{'r76_desired_all_hit_weighted_midpoint_rounds_finite'},
 ('tria-render','tests/r76_world_clip_volume_legacy.rs'):{'r76_legacy_single_plane_and_authored_volume_references'},
 ('tria-render','tests/r76_world_clip_volume_desired.rs'):{'r76_desired_multi_plane_volume_and_atomic_admission'},
 ('tria-render','tests/r76_world_clip_volume_api.rs'):set(),
}
SUPPORT_FILES={'crates/tria-geometry/tests/r76_all_ray_support/mod.rs','crates/tria-geometry/tests/r76_all_ray_max_support/mod.rs','crates/tria-geometry/tests/r76_all_ray_midpoint_support/mod.rs','crates/tria-render/tests/r76_section_volume_support/mod.rs'}
COUNT_OLD=(1598,0,13,328)
COUNT_NEW=(1606,0,13,337)
PACKAGES={'tria':[356,0,1,65],'tria-animation':[50,0,0,17],'tria-assets':[215,0,0,30],'tria-audio':[4,0,0,2],'tria-camera':[42,0,0,9],'tria-extras':[9,0,0,2],'tria-geometry':[194,0,0,37],'tria-lod':[4,0,0,2],'tria-math':[21,0,0,3],'tria-particles':[5,0,0,2],'tria-physics':[301,0,5,64],'tria-render':[337,0,7,86],'tria-scene':[32,0,0,7],'tria-shader':[7,0,0,2],'tria-shadows':[3,0,0,2],'tria-splats':[23,0,0,5],'tria-text':[3,0,0,2]}
HEADER=re.compile(r'^\s*(?:Running (?P<src>.+?) \((?P<exe>[^\n]+)\)|Doc-tests (?P<doc>\S+))\s*$',re.M)
RESULT=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$',re.M)
def canonical(groups):
 return H('\n'.join(sorted(json.dumps(g,sort_keys=True,separators=(',',':')) for g in groups)).encode())
def parse(raw):
 s=raw.decode();heads=list(HEADER.finditer(s));ends=list(RESULT.finditer(s))
 assert heads and len(heads)+1==len(ends)==len(re.findall(r'(?m)^test result:',s)), 'exact known rustdoc split only'
 groups=[]
 for i,h in enumerate(heads):
  block=s[h.end():heads[i+1].start() if i+1<len(heads) else len(s)]
  sums=list(RESULT.finditer(block));split=h['doc']=='tria_render';assert len(sums)==(2 if split else 1)
  if h['doc']:
   pkg=h['doc'].replace('_','-');src='Doc-tests '+h['doc']
  else:
   exe=h['exe'].replace('\\','/');m=re.search(r'/build/(tria(?:-[a-z]+)?)/[^/]+/out/',exe);assert m is not None,h.groupdict()
   pkg=m[1];src=h['src'].replace('\\','/')
  if split:assert [tuple(map(int,m.groups()[1:])) for m in sums]==[(12,0,0,0,0),(1,0,0,0,0)]
  begin=0
  for sub,m in enumerate(sums):
   passed,failed,ignored,measured,filtered=map(int,m.groups()[1:]);assert m[1]=='ok' and failed==measured==filtered==0
   seg=block[begin:m.start()];begin=m.end()
   names=re.findall(r'(?m)^test (.+?) \.\.\. (ok|ignored|FAILED)(?:[^\n]*)$',seg)
   assert len(names)==len(set(names))==passed+ignored,(pkg,src,passed,ignored)
   assert sum(status=='ok' for _,status in names)==passed and sum(status=='ignored' for _,status in names)==ignored
   assert re.findall(r'(?m)^running (\d+) tests?\s*$',seg)==[str(passed+ignored)],(pkg,src,sub)
   groups.append({'package':pkg,'source':src,'subgroup':sub,'passed':passed,'failed':failed,'ignored':ignored,'measured':measured,'filtered':filtered,'named':[list(x) for x in sorted(names)]})
 assert len({(g['package'],g['source'],g['subgroup']) for g in groups})==len(groups),'duplicate package/target'
 return groups
def totals(groups):
 return (sum(g['passed'] for g in groups),sum(g['failed'] for g in groups),sum(g['ignored'] for g in groups),len(groups))
def packages(groups):
 p=collections.defaultdict(lambda:[0,0,0,0])
 for g in groups:
  v=p[g['package']]
  v[0]+=g['passed'];v[1]+=g['failed'];v[2]+=g['ignored'];v[3]+=1
 return dict(sorted(p.items()))
def git(repo,*args):
 return subprocess.check_output(['git','-C',str(repo),*args])
def parents(repo,commit):
 return git(repo,'show','-s','--format=%P',commit).decode().split()
def bind(repo,product):
 assert all(x is not None for x in (NORMALIZED,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA)), 'unbound R76 helper cannot verify runtime'
 assert product==NORMALIZED and git(repo,'rev-parse',product+'^{tree}',PRE_FORMAT+'^{tree}').decode().splitlines()==[NORMALIZED_TREE,PRE_FORMAT_TREE]
 assert parents(repo,product)==[PRE_FORMAT] and parents(repo,PRE_FORMAT)==[TEST]
 prior=None;chain=[]
 for c,t,n,sha in NATIVE_SOURCE_CHAIN:
  assert git(repo,'rev-parse',c+'^{tree}').decode().strip()==t
  native=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS)
  assert len(native.splitlines())==n and H(native)==sha
  if prior is not None:assert parents(repo,c)==[prior]
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha));prior=c
 old_native=git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==old_native
 native=git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 assert len(native.splitlines())==554 and native!=old_native
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())=={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':541,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':554,'test_native_inventory_sha256':chain[-1]['native_inventory_sha256'],'current_native_inventory_entries':len(native.splitlines()),'current_native_inventory_sha256':H(native)}
def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins
 product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}','HEAD~5','HEAD~5^{tree}','HEAD~6','HEAD~6^{tree}').decode().splitlines()==[expected_helper,product,identity['product_tree'],PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,FIRST,FIRST_TREE,CANONICAL,CANONICAL_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r76-','scripts/r76-','scripts/verify-r76-'))) for x in diff),diff
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 return dict(identity,actual_helper=expected_helper,actual_helper_tree=git(repo,'rev-parse','HEAD^{tree}').decode().strip(),helper_only_delta=diff)
def map_doc(n,repo,product,maps,shifts):
 m=re.fullmatch(r'(.+?[.]rs)( - .*?[(]line )([0-9]+)([)].*)',n)
 if not m:return n
 path=m[1];line=int(m[3])
 if path=='crates/tria/src/lib.rs' and ' - AgentsGuide (line ' in n:
  # rustdoc reports line offsets into an included AGENTS.md (far beyond
  # lib.rs's physical lines). Both the include and the source anchor are
  # exact from prior actual accepted source; no generic unmapped exception.
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  anchor=['#[doc = include_str!("../../../AGENTS.md")]','struct AgentsGuide;']
  for token in anchor:assert old.count(token)==new.count(token)==1
  old_anchor=old.index(anchor[0])+1;new_anchor=new.index(anchor[0])+1
  assert old_anchor==126 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (235,296),('included AGENTS doctest anchor',line,previous)
  old_doc=git(repo,'show',BASE+':AGENTS.md');new_doc=git(repo,'show',product+':AGENTS.md')
  assert old_doc==new_doc and H(old_doc)=='80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'
  if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
  return m[1]+m[2]+str(previous)+m[4]
 if path not in maps:
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],('unverified prior doc source anchor',n)
 previous=maps[path][line]
 if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
 return m[1]+m[2]+str(previous)+m[4]
def retained(groups,repo,product):
 out=[];added={};maps={};shifts=[]
 for g in groups:
  key=(g['package'],g['source'])
  if key in NEW_GROUPS:
   assert key not in added and set(map(tuple,g['named']))=={(n,'ok') for n in NEW_GROUPS[key]} and g['passed']==len(NEW_GROUPS[key]) and g['ignored']==0 and g['subgroup']==0
   added[key]=sorted(NEW_GROUPS[key]);continue
  g=dict(g);names=[list(x) for x in g['named']]
  if g['source'].startswith('Doc-tests '):names=[[map_doc(n,repo,product,maps,shifts),status] for n,status in names]
  g['named']=sorted(names);out.append(g)
 assert set(added)==set(NEW_GROUPS)
 assert totals(out)==COUNT_OLD and canonical(out)==PRIOR_CANONICAL,('retained prior canonical',canonical(out),totals(out))
 return {'retained_canonical_sha256':canonical(out),'new_groups':[{'package':p,'source':s,'names':v} for (p,s),v in sorted(added.items())],'verified_doc_anchor_shifts':shifts}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path);p.add_argument('--helper');p.add_argument('--product');p.add_argument('--pins',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 r=a.repo;e=a.evidence
 if a.phase=='bind':
  assert a.product and not a.helper and not a.pins and e is None
  a.out.write_text(json.dumps(bind(r,a.product),sort_keys=True,indent=2)+'\n');return
 assert e is not None and a.helper and a.pins and not a.product
 identity=source_pin(r,a.helper,json.loads(a.pins.read_bytes()))
 product=identity['product']
 if a.phase=='inputs':
  a.out.write_text(json.dumps(identity,sort_keys=True,indent=2)+'\n');return
 assert json.loads((e/'lineage.json').read_bytes())==identity
 assert (e/'lineage.exit').read_bytes()==b'0\n' and (e/'versions.exit').read_bytes()==b'0\n'
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 profiles={}
 for profile in ('debug','release'):
  assert (e/f'{profile}.exit').read_bytes()==b'0\n';raw=(e/f'{profile}.log').read_bytes();groups=parse(raw);assert totals(groups)==COUNT_NEW
  per=packages(groups);assert per==PACKAGES,(per,PACKAGES)
  record=retained(groups,r,product)
  profiles[profile]={'passed':COUNT_NEW[0],'failed':COUNT_NEW[1],'ignored':COUNT_NEW[2],'groups':COUNT_NEW[3],'filtered':0,'logBytes':len(raw),'sha256':H(raw),'canonical_full_named_sha256':canonical(groups),'packages':per,**record}
 assert profiles['debug']['canonical_full_named_sha256']==profiles['release']['canonical_full_named_sha256']
 strict={n:{'exit':int((e/f'{n}.exit').read_text()),'bytes':(e/f'{n}.log').stat().st_size,'sha256':H((e/f'{n}.log').read_bytes())} for n in ('fmt','clippy')}
 good=all(row['exit']==0 for row in strict.values())
 result={'classification':'R76_actual_full_workspace_strict_pass' if good else 'R76_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':{**PRIOR,'package_qualified_named_sha256':PRIOR_CANONICAL},'profiles':profiles,'strict':strict,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles; separate GPU/WASM/Studio/game workspaces excluded. Every retained package-qualified named status exact after only exact nine new groups (eight tests and one zero-test compile-only target) removed and exact unchanged doc comment line mapping. No broad performance claim.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
