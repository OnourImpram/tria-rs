#!/usr/bin/env python3
"""Isolated Mac diagnostic on one exact prior failed Studio HTML. No product build."""
import argparse,base64,gzip,hashlib,html,importlib.util,json,os,pathlib,re,shutil,stat,subprocess,sys,tempfile,zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent
pin=json.loads((HERE/'product.json').read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
def git(root,*args):return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()
def checked_copy(src,dst,expected=None):
 b=src.read_bytes()
 if expected:assert sha(b)==expected,src
 dst.write_bytes(b);return sha(b)
def prepare(root,host,original,out,runner):
 assert git(root,'rev-parse','HEAD')==pin['source'] and git(root,'rev-parse','HEAD^{tree}')==pin['tree']
 assert git(root,'rev-parse','HEAD^')==pin['parent'] and not git(root,'status','--porcelain','--untracked-files=no')
 assert git(host,'rev-parse','HEAD^')==pin['source']
 host_diff=git(host,'diff','--name-status','HEAD^','HEAD').splitlines()
 expected=['M\t.github/workflows/ci.yml',*[f'A\tscripts/r100-macos-terrain/{n}' for n in ('cold.cjs','passive.cjs','product.json','run.py')]]
 assert sorted(host_diff)==sorted(expected),host_diff
 assert original.stat().st_size==pin['priorArchiveBytes'] and sha(original.read_bytes())==pin['priorArchiveSha256']
 with zipfile.ZipFile(original) as z:
  names=z.namelist();assert len(names)==len(set(names))==25
  assert all(not n.startswith('/') and '\\' not in n and all(x not in ('','.','..') for x in n.split('/')) for n in names)
  assert all(not i.is_dir() and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) for i in z.infolist())
  raw=z.read('Tria-Studio.html'); binding_raw=z.read('Tria-Studio.html.build.json')
  diagnostics=json.loads(z.read('test-macos-webkit/studio-failure-diagnostics.json'))
  assert len(raw)==pin['originalHtmlBytes'] and sha(raw)==pin['originalHtmlSha256']==diagnostics['artifactSha256']
  assert sha(binding_raw)==pin['originalBindingSha256']
  assert diagnostics['firstLoss']['reason']=='destroyed' and diagnostics['firstLoss']['state']['gpu']['serial']==29 and diagnostics['firstLoss']['state']['gpu']['scene']=='9'
  assert diagnostics['firstError'] is None and diagnostics['requestedScene']==9
  (out/'prior-failure.json').write_text(json.dumps(diagnostics,indent=2)+'\n')
 b=json.loads(binding_raw)
 assert b['inputs']['sha256']==pin['originalStudioInputSha256'] and len(b['inputs']['files'])==pin['originalStudioInputCount']
 assert b['compiled_wasm_sha256']==pin['compiledWasmSha256'] and b['embedded_wasm_sha256']==pin['embeddedWasmSha256']
 (runner/'dist').mkdir();(runner/'dist/Tria-Studio.html').write_bytes(raw)
 (runner/'dist/Tria-Studio.html.build.json').write_bytes(binding_raw)
 (out/'Tria-Studio.html').write_bytes(raw);(out/'Tria-Studio.html.build.json').write_bytes(binding_raw)
 sys.path.insert(0,str(root/'scripts'));import artifact_inputs as ai
 names=git(root,'ls-files').splitlines()
 ai.verify_binding(root,names,'studio',b,{'dist/Tria-Studio.html':runner/'dist/Tria-Studio.html'})
 # Exact self-contained template reconstruction: match original template,
 # only its designated embedded glue and Wasm fields differ.
 template=(root/'apps/studio/index.html').read_text()
 template=template.replace('/*NODE_EDITOR*/',(root/'apps/studio/node_editor.js').read_text().replace('</script',r'<\/script'))
 template=template.replace('__NOTICES__',html.escape((root/'docs/STUDIO-LICENSES.txt').read_text()))
 a,rest=template.split('/*GLUE*/');between,tail=rest.split('__WASM__')
 text=raw.decode();assert text.startswith(a) and text.endswith(tail)
 middle=text[len(a):len(text)-len(tail)];parts=middle.split(between);assert len(parts)==2
 glue,encoded=parts;assert glue and re.fullmatch(r'[A-Za-z0-9+/]+={0,2}',encoded)
 decoded=gzip.decompress(base64.b64decode(encoded,validate=True))
 assert decoded.startswith(b'\x00asm') and sha(decoded)==pin['embeddedWasmSha256']
 # Copy only exact tracked harness files to a private runner directory.
 for n,h in pin['originalHarness'].items():checked_copy(root/'scripts'/n,runner/n,h)
 for n in ('cold.cjs','passive.cjs'):checked_copy(HERE/n,runner/n)
 original_js=(runner/'browser-smoke.cjs').read_text()
 assert sha(original_js.encode())==pin['originalHarness']['browser-smoke.cjs']
 overlays=[
  ("const {browserLaunchOptions}=require('./browser-launch.cjs');",
   "const {browserLaunchOptions}=require('./browser-launch.cjs');\nconst terrainDiagnostic=require('./passive.cjs');"),
  ("    browser=await playwright[browserName].launch(launch.options);",
   "    browser=await playwright[browserName].launch(launch.options);\n    assert.equal(browser.version(),'26.5');"),
  ("    await installStudioGpuFence(page);",
   "    await installStudioGpuFence(page);\n    await terrainDiagnostic.install(page);"),
  ("    const report = {\n      version: '1.0.0',",
   "    terrainDiagnostic.assertNoLoss(await terrainDiagnostic.capture(page));\n    const report = {\n      version: '1.0.0',"),
  ("  } finally {\n    try { if (browser) await browser.close(); }",
   "  } finally {\n    if(page&&!webPackage) await terrainDiagnostic.save(page,resolve(output,'terrain-trace.json'));\n    try { if (browser) await browser.close(); }")
 ]
 modified=original_js
 for old,new in overlays:
  assert modified.count(old)==1;modified=modified.replace(old,new)
 inverse=modified
 for old,new in reversed(overlays):
  assert inverse.count(new)==1;inverse=inverse.replace(new,old)
 assert inverse==original_js
 (runner/'sequential.cjs').write_text(modified)
 (out/'sequential-overlay.cjs').write_text(modified)
 receipt={'source':pin['source'],'tree':pin['tree'],'host':git(host,'rev-parse','HEAD'),'hostTree':git(host,'rev-parse','HEAD^{tree}'),
  'originalArchiveSha256':pin['priorArchiveSha256'],'originalHtmlSha256':sha(raw),'originalBindingSha256':sha(binding_raw),
  'sourceClosure':b['inputs'],'embeddedWasmSha256':sha(decoded),'embeddedGlueSha256':sha(glue.encode()),'compiledWasmSha256':b['compiled_wasm_sha256'],
  'literalTemplateMatched':True,'harnessOriginalSha256':pin['originalHarness'],'sequentialOverlaySha256':sha(modified.encode()),'overlayInsertions':len(overlays),'inverseExact':True,
  'controlFiles':{p.name:sha(p.read_bytes()) for p in HERE.iterdir() if p.is_file()}}
 (out/'source-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
 return receipt
def main():
 p=argparse.ArgumentParser();p.add_argument('--source',type=P,required=True);p.add_argument('--host',type=P,required=True)
 p.add_argument('--original',type=P,required=True);p.add_argument('--out',type=P,required=True);p.add_argument('--prepare-only',action='store_true')
 args=p.parse_args();root=args.source.resolve();host=args.host.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
 with tempfile.TemporaryDirectory(prefix='r100-terrain-') as temp:
  runner=P(temp);receipt=prepare(root,host,args.original.resolve(),out,runner)
  if args.prepare_only:return
  env={**os.environ,'NODE_PATH':str(host/'node_modules'),'TRIA_BROWSER':'webkit','TRIA_EXPECT_BACKEND':'^WebGPU · 4× MSAA$'}
  for key in ('TRIA_MOBILE','TRIA_HASH','TRIA_PAGE','TRIA_HTTP','TRIA_FLAT_CONTROL','TRIA_CHROMIUM_PROFILE','CHROME_BIN'):
   env.pop(key,None)
  tools=subprocess.check_output(['node','-p',"JSON.stringify({node:process.version,playwright:require('playwright/package.json').version,platform:process.platform,arch:process.arch})"],cwd=host,env=env,text=True)
  meta=json.loads(tools);assert meta=={'node':'v24.24.0','playwright':'1.62.1','platform':'darwin','arch':'arm64'},meta
  webkit_path=subprocess.check_output(['node','-p',"require('playwright').webkit.executablePath()"],cwd=host,env=env,text=True).strip()
  assert 'webkit-2336' in webkit_path and P(webkit_path).is_file(),webkit_path
  (out/'tools.json').write_text(json.dumps({**meta,'webkitExecutable':webkit_path,'runnerImageOS':os.getenv('ImageOS'),'runnerImageVersion':os.getenv('ImageVersion')},indent=2)+'\n')
  statuses={}
  # Independent fresh process and browser for each; preserve both even if one
  # fails. No reruns, fallbacks or test gate relaxation.
  for label,script in [('cold','cold.cjs'),('sequential','sequential.cjs')]:
   dest=out/label;dest.mkdir()
   with (out/f'{label}.log').open('wb') as f:
    proc=subprocess.run(['node',str(runner/script),str(dest)],cwd=runner,env=env,stdout=f,stderr=subprocess.STDOUT)
   statuses[label]=proc.returncode
   (out/f'{label}.exit').write_text(str(proc.returncode)+'\n')
   print(f'{label} actual diagnostic exit={proc.returncode}',flush=True)
  (out/'status.json').write_text(json.dumps(statuses,indent=2)+'\n')
  assert sha((runner/'dist/Tria-Studio.html').read_bytes())==receipt['originalHtmlSha256']
  assert sha((runner/'dist/Tria-Studio.html.build.json').read_bytes())==receipt['originalBindingSha256']
  assert not git(root,'status','--porcelain','--untracked-files=no')
  # A failed trial remains failed. Provider job nonzero if either real gate fails.
  return 0 if all(v==0 for v in statuses.values()) else 1
if __name__=='__main__':raise SystemExit(main())
