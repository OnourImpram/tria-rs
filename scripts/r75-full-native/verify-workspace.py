#!/usr/bin/env python3
"""R75 exact actual workspace guard: all retained R74 names, twelve new groups' tests and one supplemental asset test."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='a36f07a7518b4dc631627225895ff6f54f23f13c'
BASE_TREE='7b8f113a5c4f366cd998b1acbb37eab0e4617496'
TEST='ba75d9d6c4817d943e17d0e7dd5578691ad0b018'
TEST_TREE='c55d977e3bf45125f162f242ece00cec75e5e951'
PRE_FORMAT='db618f5321ab32db3543f560f79ed882ce6cdedd';PRE_FORMAT_TREE='382e46d2f1027c18528b8040b87d5606d9c46235' # bind exact actual preformat
NORMALIZED='fc25953a97a2f700d39788a3a2e126965c443ab2';NORMALIZED_TREE='485b9b51192dd42b12de63eee00551ab2f21b729' # bind exact normalized
FORMAT_ORIGINAL_SHA='5096b439d34cc5592f7916a60a8f36974b0cded71e1db17426f7ad822c7fa8d2';FORMAT_ROWS_SHA='67063a88841b0639f1edbbf2f23c16139e799f48068e578d5c399fae70363fef' # bind actual formatter archive and rows
PRIOR_NATIVE_TREE_SHA='031aa166309f6b445f9a2f25dfdb81ec7ee4a190c8ec70d09b8ea4b1e45ce569'
NATIVE_ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
PRIOR={'artifact':17938590145,'run':52014047244,'bytes':98063,'sha256':'41d8c49cc4faa9cb7aae6319a31242f3d8c5ae67972fd2fb950b954331f15f82','actual_product':'a1af536bb0e7460c4c549290f3ada5e76ba1eecd','actual_tree':'fd0145f132777c4c2d24d4f420025b2bc54166bb','debug_sha256':'e6a7a83afd66c31d54922163a1d24e3b98a1be8b175cf9aff08d7294369ae6bc','release_sha256':'bba2a59ad357394a5a09ff484e401841f6eee50408ad976df05111064acf0876','receipt_sha256':'72c097ff9bad4ae72d16866ec45556c9ce3589a59a00ed961e1b65d9442d273b'}
PRIOR_CANONICAL='f8cae818173d4ce4c55174d52d75858650373be22143b4c4de037dfab0fa757a'
NEW_GROUPS={
 ('tria-geometry','tests/r75_wide_ray_nearest.rs'):{
  'r75_bruteforce_selects_true_nearer_triangle_before_narrowing',
  'r75_healthy_closed_triangle_contacts',
  'r75_healthy_misses_and_generic_bounds_callback',
  'r75_healthy_true_ties_and_resolvable_depth',
  'r75_near_first_preserves_selected_attributes_and_true_point',
  'r75_split_bvh_selects_true_nearer_triangle_before_narrowing',
  'r75_widened_direct_point_on_near_layer'},
 ('tria-geometry','tests/r75_ply_bounded.rs'):{
  'r75_ply_bounded_exact_tiny_profile_and_each_preflight',
  'r75_ply_bounded_checks_both_seam_expansions',
  'r75_ply_bounded_default_web_profile_pinned'},
 ('tria-render','tests/r75_render_viewport_legacy.rs'):{'r75_legacy_full_viewport_charts_and_replace'},
 ('tria-render','tests/r75_render_viewport_desired.rs'):{'r75_desired_render_viewport_and_atomic_rejections'}
}
SUPPLEMENTAL_KEY=('tria-assets','tests/r32_glb_dependency_manifest.rs')
SUPPLEMENTAL_NAME='buffer_only_dependencies_reject_external_images_even_when_the_uri_aliases_a_buffer'
SUPPLEMENTAL_PRIOR_NAMES={
 'glb_bin_validation_checks_short_long_nonzero_and_missing_padding',
 'glb_logical_lower_bound_includes_bin_and_repeated_declarations',
 'glb_meshopt_fallback_placeholder_is_not_charged_as_bin',
 'glb_without_bin_external_buffers_work_and_nonfirst_embedded_buffer_rejects',
 'required_extension_rejection_precedes_bin_checks_and_json_metadata_stays_deferred'}
PROSPECTIVE_NATIVE_DELTA={'tria-assets':{'tests':1,'groups':0},'tria-geometry':{'tests':10,'groups':2},'tria-render':{'tests':2,'groups':2}}
COUNT_OLD=(1585,0,13,324)
COUNT_NEW=(1598,0,13,328)
PACKAGES={'tria':[356,0,1,65],'tria-animation':[50,0,0,17],'tria-assets':[215,0,0,30],'tria-audio':[4,0,0,2],'tria-camera':[42,0,0,9],'tria-extras':[9,0,0,2],'tria-geometry':[188,0,0,31],'tria-lod':[4,0,0,2],'tria-math':[21,0,0,3],'tria-particles':[5,0,0,2],'tria-physics':[301,0,5,64],'tria-render':[335,0,7,83],'tria-scene':[32,0,0,7],'tria-shader':[7,0,0,2],'tria-shadows':[3,0,0,2],'tria-splats':[23,0,0,5],'tria-text':[3,0,0,2]}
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
 # This binder creates pins only for an exact, explicitly selected canonical
 # normalized product commit. There is no floating branch or placeholder.
 assert all(x is not None for x in (NORMALIZED,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA)), 'unbound R75 helper cannot verify runtime'
 assert product==NORMALIZED and git(repo,'rev-parse',product+'^{tree}',PRE_FORMAT+'^{tree}').decode().splitlines()==[NORMALIZED_TREE,PRE_FORMAT_TREE]
 assert git(repo,'rev-parse',product+'^{commit}',BASE+'^{tree}',TEST+'^{tree}').decode().splitlines()==[product,BASE_TREE,TEST_TREE]
 assert parents(repo,product)==[PRE_FORMAT] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,TEST)==[BASE]
 old_native=git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 assert len(old_native.splitlines())==536 and H(old_native)==PRIOR_NATIVE_TREE_SHA
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==old_native
 native=git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 assert len(native.splitlines())==541 and native!=old_native
 test_native=git(repo,'ls-tree','-r',TEST,'--',*NATIVE_ROOTS)
 assert len(test_native.splitlines())==541 and H(test_native)=='aed4651980d0ff895026fe5f9a7bf4824fbf2df493b9175457f1e7cc4c848621'
 # Four separately named targets plus one shared viewport test support file.
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())=={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|{'crates/tria-render/tests/r75_render_viewport_support/mod.rs'}
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'prior_native_inventory_entries':536,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':541,'test_native_inventory_sha256':H(test_native),'current_native_inventory_entries':len(native.splitlines()),'current_native_inventory_sha256':H(native)}
def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins
 product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}').decode().splitlines()==[expected_helper,product,identity['product_tree'],PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 # No helper may add, remove, or change any native source or lock byte.
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r75-','scripts/r75-','scripts/verify-r75-'))) for x in diff),diff
 # AGENTS.md is a root doctest source even though it is outside NATIVE_ROOTS.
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
  assert line in (235,296)
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  anchor=['#[doc = include_str!("../../../AGENTS.md")]','struct AgentsGuide;']
  for token in anchor:assert old.count(token)==new.count(token)==1 and old.index(token)==new.index(token)
  old_doc=git(repo,'show',BASE+':AGENTS.md');new_doc=git(repo,'show',product+':AGENTS.md')
  assert old_doc==new_doc and H(old_doc)=='80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'
  return n
 if path not in maps:
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],('unverified prior doc source anchor',n)
 previous=maps[path][line]
 if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
 return m[1]+m[2]+str(previous)+m[4]
def retained(groups,repo,product):
 out=[];added={};maps={};shifts=[];supplemental=None
 for g in groups:
  key=(g['package'],g['source'])
  if key in NEW_GROUPS:
   assert key not in added and set(map(tuple,g['named']))=={(n,'ok') for n in NEW_GROUPS[key]} and g['passed']==len(NEW_GROUPS[key]) and g['ignored']==0 and g['subgroup']==0
   added[key]=sorted(NEW_GROUPS[key]);continue
  g=dict(g);names=[list(x) for x in g['named']]
  if key==SUPPLEMENTAL_KEY:
   assert supplemental is None and g['subgroup']==0 and g['passed']==6 and g['ignored']==g['failed']==g['measured']==g['filtered']==0
   assert len(names)==6 and set(map(tuple,names))=={(n,'ok') for n in SUPPLEMENTAL_PRIOR_NAMES|{SUPPLEMENTAL_NAME}},'exact retained R32 names'
   names.remove([SUPPLEMENTAL_NAME,'ok']);g['passed']-=1
   supplemental={'package':key[0],'source':key[1],'passed':1,'name':SUPPLEMENTAL_NAME,'retained_prior_names':sorted(SUPPLEMENTAL_PRIOR_NAMES)}
  if g['source'].startswith('Doc-tests '):names=[[map_doc(n,repo,product,maps,shifts),status] for n,status in names]
  g['named']=sorted(names);out.append(g)
 assert set(added)==set(NEW_GROUPS) and supplemental is not None
 assert totals(out)==COUNT_OLD and canonical(out)==PRIOR_CANONICAL,('retained prior canonical',canonical(out),totals(out))
 return {'retained_canonical_sha256':canonical(out),'new_groups':[{'package':p,'source':s,'names':v} for (p,s),v in sorted(added.items())],'supplemental_existing_group':supplemental,'verified_doc_anchor_shifts':shifts}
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
 result={'classification':'R75_actual_full_workspace_strict_pass' if good else 'R75_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':{**PRIOR,'package_qualified_named_sha256':PRIOR_CANONICAL},'profiles':profiles,'strict':strict,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles; separate GPU/WASM/Studio/game workspaces excluded. Every retained package-qualified named status exact after only exact four new groups and one approved supplemental test removed and exact unchanged doc comment line mapping. No broad performance claim.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
