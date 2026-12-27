#!/usr/bin/env python3
"""Exact normalized R77 affine source binding and hosted helper identity."""
import argparse,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='e49421299acf045a49c0c4cb439e5ef04e20bbf7';BASE_TREE='6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6'
TEST='2e391e6c66dba52570a9d27afa7ab7ee95acef8a';TEST_TREE='b22202b6c3970cd533a9db6e6d639b03d819b934'
PRE='c38553d4f697e18642d35cbaf18cdf0d7092df4f';PRE_TREE='15ddcadb9aaccaf1bfeaabe2f6616b7883bc52fc';NORM='564c46d8a54854101d5ba71871e5a97ff385d162';NORM_TREE='7946872c87bc23b49f4fd1ddeb8403facb224c57'
ROOTS=('Cargo.toml','Cargo.lock','crates/tria-math','crates/tria-geometry')
OLD_CLOSURE='c719e503d08a0aa2d5bca9643e3f205d4e57544961abcb286f8adc3182330b9b';TEST_CLOSURE='813e063985771c14301d404fc6aa17505ee871c8b26de100cd78d78cae489969'
TOOL='crates/tria-geometry/src/tools.rs';FORMATS='crates/tria-geometry/src/formats.rs';LIB='crates/tria-geometry/src/lib.rs';FIX='crates/tria-geometry/tests/r77_reflected_affine_bake.rs';DOC='docs/POSITION_MORPH_AFFINE_BAKE.md'
OLD={FORMATS:'936f3a1378201aab03cb086afd3f3dbb005dcb75ed5ee9d34b6c258b9324359d',LIB:'f1acf695099992edf7c365281874efa15d1e22675d28d6152d95326e1ede7510',TOOL:'6f6abead9b7cfed0f14f4b46236ed03c0aa9f47ff3ff2ef2900552f2645d08b5',FIX:'a29deffb3983d2e59ecdd7ea9fc69d5fba48bf87888f5791ad8f01c47ca74729',DOC:'e48d3e79a82d3a71b9a7a4b7538aae0ab92732f4c5cfe73d2ac8355ed715c1a6'}
PRODUCT={FORMATS:'afd1b9445b27c9db69e203a7d13dbec97c4099e830757a3517a89d6bc243d0c6',LIB:'81257150b35902f2ae05a97ccb0b88d817b52c809071fa2a77a68cb683b90f05',TOOL:'a7e93eed7f73dabbd00317818b3b1754a82294d346dbe8aa263848f2a03ab04f',DOC:'7b30a2b6747d01ee10b013617c294fb94d220c72efd2a55aa8f241b62cc89231'}
UNCHANGED={'crates/tria-math/src/mat4.rs':'e517ff52b4aa664b7c8f0e74dbd45b4b0fe5298cf7716b3edcbb2feb5a805296','crates/tria-math/src/vec3.rs':'d5929c091070495c80bb399a8060d02057e47697b08b1d4dc57bf5c931842629'}
NORM_PINS={'crates/tria-geometry/src/formats.rs': '666237c45212fd2ecd42445bb1381619bb534dd913fd4cf88e83bebcb2b096ca', 'crates/tria-geometry/src/lib.rs': '81257150b35902f2ae05a97ccb0b88d817b52c809071fa2a77a68cb683b90f05', 'crates/tria-geometry/src/tools.rs': '1fe483b90939138ebd9b797b972d0ae2a79f5e5874b3f3c8ff46d49a6112a4a5', 'crates/tria-geometry/tests/r77_reflected_affine_bake.rs': 'bfe1217ca7e2d95f88e9482247b19a0df3a1dab202b31bd008fa0991067aedb7', 'docs/POSITION_MORPH_AFFINE_BAKE.md': '7b30a2b6747d01ee10b013617c294fb94d220c72efd2a55aa8f241b62cc89231'};NORM_CLOSURE='79a30e92ee0ff983ef45e92f40f250439f1e1eba8de36fd9d7d5425db17fa568'

REPAIR='88a99205b50cc00d1e4b1e67aa6510b03574ce84';REPAIR_TREE='e6757a6cc2fa4f46369653482e0a66fbb64c17d2';REPAIR_CLOSURE='740462910e4fb29d2f996fc6c3a961045405dabc193b58e4b2fa63c41d0b5c86'
REPAIR_FORMATS_SHA='383a5e7039ca6039736c76710191faeada33f517934ece1e21f0c336034178d1';V1_FORMATS_SHA='666237c45212fd2ecd42445bb1381619bb534dd913fd4cf88e83bebcb2b096ca'
V1_FAILED_HELPER='e8d25eb75f211ea5cb17281c6a6a36077e9e87f1';V1_FAILED_HELPER_TREE='a9c103e3e0d48271aadf8cfdda11144289618a16'
V1_FAILED_AFFINE={'bytes':25536,'sha256':'126ec1f388f55ffe0ed5727cd59d19477997ea1b7529bcb258e831fc5179ffda'}
V1_FAILED_FULL={'bytes':8365,'sha256':'77b6260f2c84c578f5e87a07811b88d645e7f977fc9e0c82cb8596a9c5322ba5'}
REPAIR_PATH='crates/tria-geometry/src/formats.rs'
def verify_repair(repo,normalized):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (REPAIR,REPAIR_TREE)) and re.fullmatch('[0-9a-f]{64}',REPAIR_CLOSURE or ''),'unbound R77 V2 repair'
 assert git(repo,'rev-parse',REPAIR+'^{tree}').decode().strip()==REPAIR_TREE and parents(repo,REPAIR)==[normalized]
 assert git(repo,'diff','--name-status',normalized,REPAIR).decode().splitlines()==['M\t'+REPAIR_PATH]
 before=git(repo,'show',normalized+':'+REPAIR_PATH);after=git(repo,'show',REPAIR+':'+REPAIR_PATH)
 call=b'let mut out = ply_header(mesh, faces).into_bytes();';decl=b'fn ply_header(mesh: &MeshData, faces: &[[u32; 3]]) -> String {'
 assert before.count(call)==2 and before.count(decl)==1 and H(before)==V1_FORMATS_SHA and H(after)==REPAIR_FORMATS_SHA
 assert before.replace(call,call.replace(b'ply_header',b'ply_export_header')).replace(decl,decl.replace(b'ply_header',b'ply_export_header'))==after
 return dict(repair=REPAIR,repair_tree=REPAIR_TREE,repair_parent=normalized,repair_path=REPAIR_PATH,repair_before_sha256=H(before),repair_after_sha256=H(after),repair_literal_writer_identifier_sites=3,v1_failure_preserved=dict(helper=V1_FAILED_HELPER,helper_tree=V1_FAILED_HELPER_TREE,affine=V1_FAILED_AFFINE,full=V1_FAILED_FULL,root_error='E0428 duplicate ply_header before native runtime'))

def git(r,*args):return subprocess.check_output(['git','-C',str(r),*args])
def parents(r,c):return git(r,'show','-s','--format=%P',c).decode().split()
def delta(r,a,b):return git(r,'diff','--name-status',a,b,'--',*ROOTS).decode().splitlines()
def normalized_binding(r):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (PRE,PRE_TREE,NORM,NORM_TREE)),'unbound normalized R77'
 assert git(r,'rev-parse',BASE+'^{tree}',TEST+'^{tree}',PRE+'^{tree}',NORM+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE,PRE_TREE,NORM_TREE]
 assert parents(r,TEST)==[BASE] and parents(r,PRE)==[TEST] and parents(r,NORM)==[PRE]
 old=git(r,'ls-tree','-r',BASE,'--',*ROOTS);test=git(r,'ls-tree','-r',TEST,'--',*ROOTS);norm=git(r,'ls-tree','-r',NORM,'--',*ROOTS)
 assert len(old.splitlines())==78 and H(old)==OLD_CLOSURE and len(test.splitlines())==79 and H(test)==TEST_CLOSURE
 assert delta(r,BASE,TEST)==['A\t'+FIX] and delta(r,TEST,PRE)==['M\t'+FORMATS,'M\t'+LIB,'M\t'+TOOL]
 fmt=delta(r,PRE,NORM);assert set(fmt)<=set(['M\t'+FORMATS,'M\t'+LIB,'M\t'+TOOL,'M\t'+FIX])
 assert len(norm.splitlines())==79 and H(norm)==NORM_CLOSURE
 assert NORM_PINS and set(NORM_PINS)=={FORMATS,LIB,TOOL,FIX,DOC}
 rows={}
 for path in (FORMATS,LIB,TOOL,FIX,DOC,*UNCHANGED):
  selected=(BASE,TEST,PRE,NORM) if path!=FIX else (TEST,PRE,NORM)
  b={c:git(r,'show',c+':'+path) for c in selected}
  if path in UNCHANGED:assert all(H(v)==UNCHANGED[path] for v in b.values())
  else:
   assert H(b[TEST])==OLD[path] and H(b[PRE])==(OLD[FIX] if path==FIX else PRODUCT[path]) and H(b[NORM])==NORM_PINS[path]
   if path!=FIX:assert b[BASE]==b[TEST]
   if path==DOC:assert b[PRE]==b[NORM]
  rows[path]={c:dict(bytes=len(v),sha256=H(v),blob=git(r,'rev-parse',c+':'+path).decode().strip()) for c,v in b.items()}
 return dict(base=BASE,base_tree=BASE_TREE,test=TEST,test_tree=TEST_TREE,preformat=PRE,preformat_tree=PRE_TREE,normalized=NORM,normalized_tree=NORM_TREE,geometry_closure_entries=79,geometry_closure_sha256=NORM_CLOSURE,product_delta=delta(r,TEST,PRE),formatter_delta=fmt,rows=rows)
def bind(r):
 a=normalized_binding(r);repair=verify_repair(r,NORM)
 current=git(r,'ls-tree','-r',REPAIR,'--',*ROOTS);assert len(current.splitlines())==79 and H(current)==REPAIR_CLOSURE
 assert delta(r,NORM,REPAIR)==['M\t'+FORMATS]
 return dict(a,**repair,product=REPAIR,product_tree=REPAIR_TREE,current_geometry_closure_entries=79,current_geometry_closure_sha256=REPAIR_CLOSURE)
def verify(r,helper,h):
 assert h.resolve()==(r/'scripts/r77-affine-bake-corrected').resolve()
 a=bind(r);assert a==json.loads((h/'normalized-source-pins.json').read_bytes())
 assert git(r,'rev-parse','HEAD','HEAD^','HEAD^^{tree}').decode().splitlines()==[helper,REPAIR,REPAIR_TREE] and parents(r,'HEAD')==[REPAIR]
 assert not git(r,'status','--porcelain','--untracked-files=all')
 assert git(r,'ls-tree','-r','HEAD','--',*ROOTS)==git(r,'ls-tree','-r',REPAIR,'--',*ROOTS)
 delta=git(r,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert delta and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r77-','scripts/r77-','scripts/verify-r77-'))) for x in delta)
 return dict(a,actual_helper=helper,actual_helper_tree=git(r,'rev-parse','HEAD^{tree}').decode().strip(),helper_delta=delta)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':assert not a.helper and not a.helper_dir;result=bind(a.repo)
 else:assert a.helper and a.helper_dir;result=verify(a.repo,a.helper,a.helper_dir)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
