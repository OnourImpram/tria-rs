#!/usr/bin/env python3
"""Exact failed V1 artifact and successful unchanged Studio strict scope reuse; no runtime."""
import argparse,pathlib,hashlib,json,subprocess
P=pathlib.Path;H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(x,m):
 if not x:raise ValueError(m)
def strict(b):
 def pairs(items):
  d={}
  for k,v in items:need(k not in d,'duplicate '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs)
def main():
 p=argparse.ArgumentParser()
 for n in ('repo','prior','out'):p.add_argument('--'+n,type=P,required=True)
 a=p.parse_args();r=a.repo.resolve();prior=a.prior.resolve();out=a.out.resolve();here=r/'scripts/r86-fresh-host'
 need(not prior.is_relative_to(r) and out==r/'dist/r86-combined-fresh-web','exact isolated prior and scoped outputs')
 oldraw=(here/'prior-web-v1-partial.json').read_bytes();need(M(oldraw)==dict(bytes=10572,sha256='a54d658c36bf7b9727805823a712e1a990582b6fcee4fa072c62e038c267ed82'),'exact reconstructed independent V1 failed partial')
 old=strict(oldraw);need(old['historicalIndependentReceipt']==dict(bytes=13361,sha256='293921c8a1041a075cb781a2b4b6fe81e22c7bb61201090ed31e63b60a47c006') and old['reconstructedFromExactOriginalNotClaimingHistoricalReceiptByteIdentity'] and old['origin']==dict(run=52303935266,job=161757419808,artifact=18053862031,conclusion='failure') and old['original']==dict(bytes=2879957,sha256='7130c3f77e2643a89962ea73d7f5207cdab8c78fdb0a2a9410bd315d431cb97f') and old['allOriginalBytesExact'] and not old['allWholeJobSuccess'] and old['standaloneClippyActualExit']==101 and old['studioStrictAll3ActualExit0'] and all(old[k] is False for k in ('newWebCompileExecuted','newSourceSdkExecuted','newStrictTsExecuted','newCanonicalPackageExecuted','newGeneratedOutputs')),'truthful original failure before any compile')
 rows={}
 for f in sorted(prior.rglob('*')):
  need(not f.is_symlink(),'unsafe prior artifact path')
  if f.is_file():rows[f.relative_to(prior).as_posix()]=f.read_bytes()
 need(len(rows)==len(set(n.casefold() for n in rows))==43 and {n:M(v)for n,v in rows.items()}==old['allArchiveMembers'],'all43 original V1 partial artifact files exact')
 G=lambda *x:subprocess.check_output(['git','-C',str(r),*x])
 head,tree=G('rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n2='114ed26fba04ca16999b1865a6e39e922297e5a2';n1='bc802e78a9ed8dee4db80cac616c31d847eb4355';path='crates/tria-wasm/src/geometry/r86_closest_surface_tests.rs'
 need(G('rev-parse','HEAD^','HEAD~2').decode().splitlines()==[n2,n1] and G('rev-parse',n2+'^{tree}').decode().strip()=='2508314374001187b5841f25475cdde93e07bd4b' and G('rev-parse',n1+'^{tree}').decode().strip()==old['normalizedTree'],'exact source child')
 need(G('diff','--name-status',n1,n2).decode().splitlines()==['M\t'+path],'sole lint-only fixture')
 v1=G('show',n1+':'+path);v2=G('show',n2+':'+path)
 x=b'    let invalid: [(u32, &[f32], f32, u32, &[f32]); 15] = [\n'
 y=b"    type InvalidCase<'a> = (u32, &'a [f32], f32, u32, &'a [f32]);\n    let invalid: [InvalidCase<'_>; 15] = [\n"
 need(v1.count(x)==1 and v2.count(y)==1 and v2.replace(y,x,1)==v1 and M(v2)==dict(bytes=4822,sha256='57fba9aec2932dd0c68c79e50c07bead6b807405f63543ff6e1545b530ec569a') and (r/path).read_bytes()==G('show','HEAD:'+path)==v2,'literal test-only type alias inverse')
 wasm={n:v for n,v in rows.items()if n.startswith('packages/tria-web/wasm/')};base='3f928c115d7b200ce60cceada805025ab216a18b'
 need(len(wasm)==10 and all(v==G('show',base+':'+n)==G('show',n2+':'+n)==G('show','HEAD:'+n)==(r/n).read_bytes()for n,v in wasm.items()),'10 V1 generated files remain exactly accepted prior R85, no new compile')
 E='dist/r86-combined-fresh-web/';owner={n.removeprefix(E+'closest-surface/'):v for n,v in rows.items()if n.startswith(E+'closest-surface/')}
 need(strict(owner['summary.json'])==old['ownerPartialSummary'] and strict(owner['manifest.json'])['files']=={n:M(v)for n,v in owner.items()if n!='manifest.json'},'original owner did not admit current runtime')
 clippy=rows[E+'standalone-clippy.log'].decode();need(rows[E+'standalone-clippy.exit']==b'101\n' and rows[E+'standalone-clippy-tee.exit']==b'0\n' and 'src/geometry/r86_closest_surface_tests.rs:85:18' in clippy and '-D clippy::type-complexity' in clippy and M(clippy.encode())==old['standaloneClippyDiagnostic']['rawLog'],'actual original sole strict failure retained')
 studio={n.removeprefix(E):v for n,v in rows.items()if n.startswith(E+'studio-')}
 need(len(studio)==10 and {n:M(v)for n,v in studio.items()}==old['studioStrictOriginalMembers'],'exact V1 actual Studio strict successful raw')
 for n in ('studio-fmt','studio-clippy','studio-wasm-clippy'):need(studio[n+'.exit']==studio[n+'-tee.exit']==b'0\n','exact old successful Studio strict exit')
 out.mkdir(parents=True,exist_ok=True);s=out/'studio-prior-strict';s.mkdir()
 for n,v in studio.items():(s/n).write_bytes(v)
 result=dict(schema='tria-r86-web-v1-partial-reused-v1',allExact=True,prior=old['origin'],priorOriginal=old['original'],priorIndependentReceipt=M(oldraw),priorHistoricalIndependentReceipt=old['historicalIndependentReceipt'],priorAllRawMembers=43,priorJobFailureRetained=True,priorStandaloneClippyExit=101,priorWebGeneratedOnlyR85Exact=True,priorNewWebCompile=False,priorNewSdkOrPack=False,priorStudioStrictActualSuccess=True,priorStudioStrictMembers={n:M(v)for n,v in studio.items()},newStudioStrictExecuted=False,sourceAliasOnlyExact=True,current=dict(helper=head,tree=tree,normalized=n2,priorNormalized=n1))
 f=out/'web-v1-partial-reused.json';need(not f.exists(),'fresh reuse receipt');f.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(f.read_text(),end='')
if __name__=='__main__':main()
