#!/usr/bin/env python3
"""One fresh Web source binding, separate from already verified R101 runtime/pack."""
import hashlib,json,os,pathlib,shutil,subprocess,sys
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=False)
H=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def g(*a):return subprocess.check_output(['git','-C',str(root),*a],text=True).strip()
source=g('rev-parse','HEAD');tree=g('rev-parse','HEAD^{tree}');host=os.environ['GITHUB_SHA'];assert g('rev-list','--parents','-n','1',host).split()==[host,source];assert not g('status','--porcelain','--untracked-files=no')
sys.path.insert(0,str(root/'scripts'));from artifact_inputs import WEB_OUTPUT_NAMES,WEB_STAMP,WEB_REPORT,input_snapshot
names=set(g('ls-files').splitlines());allowed=set(WEB_OUTPUT_NAMES)|{WEB_STAMP,WEB_REPORT};assert len(allowed)==13
inputs=input_snapshot(root,names,'web');assert len(inputs['files'])==445 and inputs['sha256']=='e3615bf349234cd88b8b08d6f3d42082348cf2cc2ab19b79ea4ed4ee9fa9644c';old={n:H(root/n) for n in sorted(allowed)}
prior=json.loads((root/WEB_REPORT).read_bytes());assert prior['mode']=='fresh_build' and prior['inputs']['sha256']=='474136a163cc2af1ec011c5ee43837c59d67ec57745f305b2e54d551a9631222'
assert old=={'packages/tria-web/LICENSE-APACHE': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 'packages/tria-web/LICENSE-MIT': 'ce0b3dcc5df905217e8b20e903ee0f817e824da5b3d532b145a68571ef4f9227', 'packages/tria-web/THIRD_PARTY.txt': 'e5086056e265f24a36828bde26fba798727fe70befb58d3e9bda284e5fa1cd6a', 'packages/tria-web/wasm/BUILD_BINDING.json': 'e8709d398e532b5ad75c6f33197c1bf4942d408bced00252ca4668029471be38', 'packages/tria-web/wasm/SOURCES.sha256': 'fd2444cc2acc50934be3ba275164bccbd33821b84d0e2a7b8082366ac9895ff5', 'packages/tria-web/wasm/tria_wasm.d.ts': '00f5ea8209bb70f5754fe74b748c958409e86f07ce45e31f3efdeede4c5a399a', 'packages/tria-web/wasm/tria_wasm.js': '53952a45291b55f3e8d084f41585de91b9f5c1ad3ab5004d5189c3defc250d17', 'packages/tria-web/wasm/tria_wasm_bg.wasm': 'd5ad5db09e2ebaab42922169e9abf865e40f7cd48d6bf0bb60fb6177c85d781b', 'packages/tria-web/wasm/tria_wasm_bg.wasm.d.ts': '908c1fd4b9305b819920c709cee3f0f7d171351339a85b92d5991d75699c3e20', 'packages/tria-web/wasm/tria_wasm_gpu.d.ts': '656b4caf3e03fcca1b4fd05ac03c57dfeb34740904e27770bad7622ad19a7088', 'packages/tria-web/wasm/tria_wasm_gpu.js': '2284e252646bbd6fcee61258cdc333b020e4cda85793aa427fcca653f4048c44', 'packages/tria-web/wasm/tria_wasm_gpu_bg.wasm': '5db5e2b9de20bed9b7a9dffc4503995a8a2aa602a2e86a2aa381e56906c3dc7d', 'packages/tria-web/wasm/tria_wasm_gpu_bg.wasm.d.ts': 'cbe280dd56709f1b71d7fad2dc7ecf1e49c3f4283189fb239963f7810a5c9f1c'}
assert prior['outputs']=={n:old[n] for n in WEB_OUTPUT_NAMES}
def call(label,argv):
 p=subprocess.run(argv,cwd=root,capture_output=True);(out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr);(out/(label+'.exit')).write_text(str(p.returncode)+'\n');print(label,'exit',p.returncode,flush=True)
 if p.returncode: print(p.stdout.decode(errors='replace')[-2500:]);print(p.stderr.decode(errors='replace')[-2500:]);raise SystemExit(p.returncode)
call('fresh-web-build',[sys.executable,'-B','scripts/web_sources.py','--build']);call('fresh-web-binding-check',[sys.executable,'-B','scripts/web_sources.py'])
assert set(g('diff','--name-only','HEAD').splitlines())<=allowed
binding=json.loads((root/WEB_REPORT).read_bytes());assert binding['inputs']==inputs==input_snapshot(root,names,'web');new={n:H(root/n) for n in sorted(allowed)}
assert binding['mode']=='fresh_build' and binding['outputs']=={n:new[n] for n in WEB_OUTPUT_NAMES}
assert binding['tools']['rustc'].startswith('rustc 1.101.0 ') and binding['tools']['wasm-bindgen']=='wasm-bindgen 0.2.105'
for n in sorted(allowed):
 p=out/'generated'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/n,p);assert H(p)==new[n]
receipt=dict(commit=source,tree=tree,host=host,hostTree=g('rev-parse',host+'^{tree}'),hostParent=source,runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'],inputCount=len(inputs['files']),inputSha256=inputs['sha256'],old=old,outputs=new,identical=[n for n in sorted(allowed) if old[n]==new[n]],changed=[n for n in sorted(allowed) if old[n]!=new[n]])
(out/'source.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print('fresh binding exact',len(old), 'generated files',len(receipt['identical']),'literal to prior,' ,len(receipt['changed']),'changed; no npm pack or runtime executed',flush=True)
