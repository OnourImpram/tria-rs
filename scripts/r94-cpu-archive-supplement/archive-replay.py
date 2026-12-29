#!/usr/bin/env python3
"""Read-only replay of exact failed prior CPU evidence. Never runs Cargo or renderer."""
import copy,hashlib,json,os,pathlib,re,shutil,subprocess,sys,tempfile
R=pathlib.Path.cwd().resolve();P=R/'scripts/r94-cpu-archive-supplement';OLD='8df185ea4204d18843762394486e2ca5784a3dd4';OT='f24696574c1403f57ccb4617ec4c9e389a0052d2';NORM='e00163c1a66841b53da345f77080dd4bcaa7f4b2';NT='11523de2f607d22a468859e495087d206b6a9c2e';V2='9fb36aa71b0a03410a38946e3b7bee393108e24b';V2T='dfed21349c95e31ea68528a1f3d76462adb663b0';EFFECTIVE='aa3764b2e4edfe97101aaeddc032ad12443b7c0e';EFFECTIVET='4ededecd8fa3e056465ec9056ee8e883754f4792';prefix='scripts/r94-classic-direct-corrected'
H=lambda b:hashlib.sha256(b).hexdigest();pin=lambda b:{'bytes':len(b),'sha256':H(b)}
def need(q,msg):
 if not q:raise AssertionError(msg)
def strict(b):
 def distinct(rows):
  d={}
  for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=distinct,parse_constant=lambda _:(_ for _ in()).throw(ValueError('nonfinite JSON')))
def g(root,*a):return subprocess.check_output(['git',*a],cwd=root,env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(root,c,t,parents):
 b=g(root,'cat-file','commit',c);s=b.split(b'\n\n',1)[0].splitlines()
 need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and s[0]==b'tree '+t.encode()and [x[7:].decode()for x in s if x.startswith(b'parent ')]==parents,'raw commit identity '+c)
 return {'commit':c,'tree':t,'parents':parents,'object':pin(b)}
def read_tree(E):
 files={}
 for q in E.rglob('*'):
  need(not q.is_symlink()and q.resolve()==q,'no alias '+str(q))
  if q.is_file():n=q.relative_to(E).as_posix();need(n not in files,'duplicate path');files[n]=pin(q.read_bytes())
  else:need(q.is_dir(),'regular file or directory only')
 return files
def parse_manifest(b):
 d={}
 for l in b.decode().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  (\./[A-Za-z0-9_./-]+)',l);need(m is not None,'strict exact SHA row');n=m[2][2:];p=pathlib.PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and not set(p.parts)&{'.','..'} and n not in d,'strict member path');d[n]=m[1]
 need(b==''.join(f'{h}  ./{n}\n'for n,h in d.items()).encode(),'canonical member manifest bytes')
 return d
def main():
 need(len(sys.argv)==4,'original extracted archive, historical source checkout, output directory');actual,oldroot,out=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:]);need(actual.is_dir()and oldroot.is_dir()and not out.exists()and not out.is_relative_to(actual)and not out.is_relative_to(oldroot),'separate original/source/output')
 originb=(P/'origin.json').read_bytes();o=strict(originb);need(o['schema']=='tria-r94-cpu-corrected-archive-supplement-origin-v1'and o['original']['terminal']=='FAILURE'and o['original']['runnerExit']==0 and o['original']['verifierExit']==1 and o['original']['hardTerminalFailure'] is True and (o['original']['run'],o['original']['job'],o['original']['artifact'])==(52544644691,162571322579,18154197713)and o['original']['zip']=={'bytes':586168,'sha256':'9bd66fbb330d709724ba4a29125582ffb56887a9c45df903e0f1af1417e4ab7b'},'exact separate historical failure')
 head,headtree=g(R,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(head==os.environ['GITHUB_SHA']and not g(R,'status','--porcelain','--untracked-files=all'),'current clean helper')
 current=ident(R,head,headtree,[EFFECTIVE]);effective=ident(R,EFFECTIVE,EFFECTIVET,[V2]);v2=ident(R,V2,V2T,[NORM]);norm=ident(R,NORM,NT,['0552894606e4dd8cc866a47a5c5e21cd0e2738ab']);old=ident(R,OLD,OT,[NORM]);need(old==o['originalSourceHelper']and norm==o['originalNormalized']and o['correctedV2Canonical']=={'commit':V2,'tree':V2T,'soleParent':NORM}and o['effectiveCorrectedV2']=={'commit':EFFECTIVE,'tree':EFFECTIVET,'soleParent':V2},'source lineage')
 need(g(oldroot,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[OLD,OT]and not g(oldroot,'status','--porcelain','--untracked-files=all'),'separate clean historical source')
 changed='crates/tria-wasm/src/geometry/r94_ply_edge_export_tests.rs';need(g(R,'diff','--name-status','--no-renames',NORM,V2).decode().splitlines()==['M\t'+changed],'sole unrelated fixture change')
 before=g(R,'show',NORM+':'+changed);after=g(R,'show',V2+':'+changed);a=b'    let before = state(&e);\n    let image = frame(&mut e);\n';b=b'    let image = frame(&mut e);\n    let before = state(&e);\n';need(len(before)==len(after)==4709 and pin(before)=={'bytes':4709,'sha256':'d5a9d8d5a40d947d72af44cf970d74ab17499d0541552a1e0be570296851d059'}and pin(after)=={'bytes':4709,'sha256':'3c02231ea663f9edd0304b122bc65365fe66c8543428d9f114c3baa4490833a2'}and before.count(a)==1 and before.replace(a,b,1)==after and after==(R/changed).read_bytes(),'exact authorized fixture inverse')
 typedoc='packages/tria-web/src/types.ts';need(g(R,'diff','--name-status','--no-renames',V2,EFFECTIVE).decode().splitlines()==['M\t'+typedoc],'sole additional unrelated TypeScript documentation change')
 tb=g(R,'show',V2+':'+typedoc);ta=g(R,'show',EFFECTIVE+':'+typedoc)
 olddoc=b'export interface TextureMaterialUse {\n  readonly materialId: MaterialId;\n  readonly slots: readonly TextureMaterialSlot[];\n}';newdoc=b'export interface TextureMaterialUse {\n  /** Live registered material ID. */\n  readonly materialId: MaterialId;\n  /** Authored slots referencing this exact texture view, in fixed order. */\n  readonly slots: readonly TextureMaterialSlot[];\n}'
 need(pin(tb)=={'bytes':49191,'sha256':'8ef5507669e88ea1cb8054d3949986fc68ca721e03508dd6c651a65c23ed00a4'}and pin(ta)=={'bytes':49306,'sha256':'1620e4bdad92b8856fcf1893301ac98fb6da8e0ce1afa4c1c3421b3b9c028212'}and tb.count(olddoc)==1 and tb.replace(olddoc,newdoc,1)==ta and ta==(R/typedoc).read_bytes(),'exact TypeScript comment-only inverse')
 original_files=read_tree(actual);manifest=(actual/'SHA256SUMS').read_bytes();rows=parse_manifest(manifest);need(pin(manifest)==o['original']['manifest']and len(original_files)==1703 and len(rows)==1702 and set(rows)==set(original_files)-{'SHA256SUMS'}and all(original_files[n]['sha256']==h for n,h in rows.items()),'exact complete downloaded original artifact bytes')
 read=lambda n:(actual/n).read_bytes();need(read('runner.exit')==b'0\n'and read('verify.exit')==b'1\n'and read('verified.json')==b''and pin(read('verify.stderr'))==o['originalFailedVerifier']and pin(read('verified.json'))==o['originalEmptyVerified']and read('verify.stderr').decode().endswith('AssertionError: actual prior old admitted separate, no old desired run\n'),'original archived failure and successful native runner literal')
 need(read('source-check-before.json')==read('source-check-after.json')and pin(read('source-check-before.json'))==o['originalSourceCheck']and read('status-after.txt')==b'','archived source before/after')
 hold=oldroot/prefix;oldpins=(hold/'helper-pins.sha256').read_bytes();need(pin(oldpins)==o['originalOwnerManifest']and oldpins==read('helper-pins.sha256'),'historical owner pin')
 owner={}
 for l in oldpins.decode().splitlines():
  h,n=l.split('  ',1);q=oldroot/n;raw=q.read_bytes();need(n.startswith(prefix+'/')and n not in owner and q.is_file()and not q.is_symlink()and H(raw)==h and raw==g(oldroot,'show',OLD+':'+n),'exact historical owner '+n);owner[n]=pin(raw)
 need(len(owner)==19 and read('helper-check.txt')==''.join(n+': OK\n'for n in owner).encode(),'all prior owner inputs literal')
 for n in ('base-source.sha256','canonical-source.sha256','preformat-source.sha256','normalized-source.sha256','preformat-changes.json','formatter-origin.json','official-source.json','prior-r93.json','prior-r94-old.json','carryforward.json','fixture-pins.json','cross-owner-pins.json'):need(read(n)==(hold/n).read_bytes(),'actual archive historical helper input '+n)
 focus=lambda root,ref:sorted(n for n in g(root,'ls-tree','-rz','--name-only',ref).decode().rstrip('\0').split('\0')if n.startswith(tuple('crates/tria-'+x+'/'for x in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
 source={n:h for h,n in(l.split('  ',1)for l in read('normalized-source.sha256').decode().splitlines())};need(len(source)==374 and list(source)==focus(R,NORM)==focus(R,V2)==focus(R,EFFECTIVE)==focus(R,head)==focus(oldroot,OLD)and changed not in source and typedoc not in source,'complete selected scope, one fixture outside compiled closure')
 for n,h in source.items():
  x=(oldroot/n).read_bytes();need(H(x)==h and x==(R/n).read_bytes()==g(R,'show',V2+':'+n)==g(R,'show',EFFECTIVE+':'+n)==g(R,'show',head+':'+n)==g(oldroot,'show',OLD+':'+n),'exact CPU current/previous source '+n)
 host=strict(read('host.json'));need(host['GITHUB_SHA']==OLD and host['GITHUB_RUN_ID']=='52544644691'and host['GITHUB_JOB']=='r94-classic-direct-corrected'and host['GITHUB_RUN_ATTEMPT']=='1','original hosted identity, never current runtime')
 senv={**os.environ,'GITHUB_SHA':OLD,'PYTHONDONTWRITEBYTECODE':'1','GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'}
 exact_source=subprocess.run([sys.executable,'-B',str(hold/'verify-source.py')],cwd=oldroot,env=senv,capture_output=True,check=True);need(not exact_source.stderr and exact_source.stdout==read('source-check-before.json'),'original source verifier exact pure replay')
 # Retain actual source and helper files on the original checkout; only reconstructed independent pure verifier is altered externally.
 original=(hold/'verify.py').read_bytes();repaired=(P/'repaired-verifier.py').read_bytes();patch=(P/'verifier-only.patch').read_bytes();need(pin(original)==o['repair']['originalVerifier']and pin(repaired)==o['repair']['repairedVerifier']and pin(patch)==o['repair']['patch'],'precise independent repair pins')
 delta=subprocess.run(['git','apply','--check',str(P/'verifier-only.patch')],cwd=oldroot,capture_output=True);need(delta.returncode==0 and not delta.stdout and not delta.stderr,'strict original patch apply check')
 # Prove exact narrow textual inverse; not a generic new verifier.
 bad="old['members']==old['crcMembers']==1438";good="isinstance(old['members'],dict) and len(old['members'])==old['crcMembers']==1438";rs=repaired.decode();start=rs.index('def old_members_exact(old,prior):\n');stop=rs.index('def main(E):\n',start);need(rs.count(good)==1 and rs.count(' old_members_exact(old,prior)\n')==1 and (rs[:start]+rs[stop:]).replace(good,bad).replace(' old_members_exact(old,prior)\n','').encode()==original,'exact old verifier inverse')
 out.mkdir(parents=True);(out/'origin.json').write_bytes(originb);(out/'original-SHA256SUMS').write_bytes(manifest);(out/'original-verify.stderr').write_bytes(read('verify.stderr'));(out/'original-verify.exit').write_bytes(read('verify.exit'));(out/'original-verified.json').write_bytes(read('verified.json'));(out/'original-source-check.json').write_bytes(exact_source.stdout)
 (out/'verifier-only.patch').write_bytes(patch)
 env={**senv,'GITHUB_WORKSPACE':host['GITHUB_WORKSPACE'],'CARGO_TARGET_DIR':host['CARGO_TARGET_DIR']}
 with tempfile.TemporaryDirectory(prefix='r94-cpu-pure-archive-')as tmp:
  temp=pathlib.Path(tmp);prefinal=temp/'prefinal';shutil.copytree(actual,prefinal,symlinks=False);(prefinal/'SHA256SUMS').unlink();(prefinal/'verify.exit').unlink()
  saved=read_tree(prefinal);need(saved=={n:v for n,v in original_files.items()if n not in('SHA256SUMS','verify.exit')}and len(saved)==1701,'immutable exact prefinal projection')
  ext=temp/'repaired-owner';shutil.copytree(hold,ext,symlinks=False);(ext/'verify.py').write_bytes(repaired)
  failed=subprocess.run([sys.executable,'-B',str(hold/'verify.py'),str(prefinal)],cwd=oldroot,env=env,capture_output=True);need(failed.returncode==1 and failed.stdout==b'' and failed.stderr.decode().endswith('AssertionError: actual prior old admitted separate, no old desired run\n'),'original failed guard reproduced, no native runtime')
  replay=subprocess.run([sys.executable,'-B',str(ext/'verify.py'),str(prefinal)],cwd=oldroot,env=env,capture_output=True);need(replay.returncode==0 and replay.stderr==b''and pin(replay.stdout)==o['repair']['repairedReceipt'],'exact corrected pure archived receipt')
  actualproof=strict(replay.stdout);x=o['expectedActual'];need(actualproof['actualApiBothGreenCompileOnly'] and actualproof['actualLegacyBothGreen'] and actualproof['actualDesiredAtomicBothGreen'] and actualproof['actualR93BothLegacyDesiredAtomicGreen']and actualproof['actualOldRawLiteral']==x['oldRawLiteral']and actualproof['actualDesiredNewRaw']==x['desiredRaw']and actualproof['actualR93RawLiteral']==x['retainedR93RawLiteral']and actualproof['actualTypedDenials']==x['typedDenials']and actualproof['actualMarkersPerProfile']==x['markersPerProfile']and actualproof['observed']['completeRawCount']==x['ownRaw'],'all prior genuine assertions')
  (out/'original-replay.exit').write_text(str(failed.returncode)+'\n');(out/'original-replay.stderr').write_bytes(failed.stderr);(out/'original-replay.stdout').write_bytes(failed.stdout);(out/'repaired-receipt.json').write_bytes(replay.stdout);(out/'repaired-replay.exit').write_text(str(replay.returncode)+'\n');(out/'repaired-replay.stderr').write_bytes(replay.stderr)
  # Same eight strict dictionary/pin negatives as independently admitted local replay.
  sys.path.insert(0,str(ext));import verify
  oldprior=strict(read('prior-r94-old.json'));prior=strict(read('prior-r93.json'));verify.old_members_exact(oldprior,prior);neg=[]
  def reject(name,mut):
   a=copy.deepcopy(oldprior);b=copy.deepcopy(prior);mut(a,b)
   try:verify.old_members_exact(a,b)
   except (AssertionError,KeyError,TypeError,ValueError):neg.append(name)
   else:raise AssertionError(name)
  first=next(iter(oldprior['oldRaw']));adj=next(iter(prior['currentRaw']));cap=next(iter(oldprior['oldCaptures']))
  for name,mut in [('scalar-inventory',lambda a,b:a.update(members=1438)),('missing-member',lambda a,b:a['members'].pop('SHA256SUMS')),('wrong-same-size-key',lambda a,b:a['members'].update(fake=a['members'].pop('SHA256SUMS'))),('wrong-member-sha',lambda a,b:a['members']['primary/'+first].update(sha256='0'*64)),('wrong-raw-schema',lambda a,b:a['members']['primary/'+first].update(bytes=True)),('wrong-manifest',lambda a,b:a['manifest'].update(sha256='0'*64)),('wrong-capture',lambda a,b:a['members'][cap].update(bytes=1)),('wrong-adjacent',lambda a,b:b['currentRaw'][adj].update(sha256='0'*64))]:reject(name,mut)
  need(len(neg)==8 and read_tree(prefinal)==saved and read_tree(actual)==original_files,'all eight negatives; all archived inputs unchanged')
  (out/'repair-negatives.json').write_text(json.dumps({'negatives':neg,'allDenied':True,'nativeRuntime':False},sort_keys=True,indent=2)+'\n')
 need(not g(oldroot,'status','--porcelain','--untracked-files=all')and not g(R,'status','--porcelain','--untracked-files=all'),'both source worktrees unchanged')
 carry={'originalSourceHelper':old,'normalizedV1':norm,'normalizedV2FixtureIntermediary':v2,'normalizedEffectiveV2':effective,'currentSupplementHelper':current,'oneApprovedUncompiledCrossOwnerTypeDoc':{'path':typedoc,'before':pin(tb),'after':pin(ta)},'oneApprovedUncompiledCrossOwnerFixture':{'path':changed,'before':pin(before),'after':pin(after)},'all374CpuSourcePathsGitAndDiskLiteral':True,'sourceManifest':pin(read('normalized-source.sha256')),'sourceBeforeAfterReplay':pin(exact_source.stdout),'newNativeRuntime':False}
 (out/'source-carryforward.json').write_text(json.dumps(carry,sort_keys=True,indent=2)+'\n')
 pre=read_tree(out);need(len(pre)==15,'exact supplemental prefinal output inventory');receipt={'schema':'tria-r94-cpu-archived-corrected-proof-supplement-v1','origin':pin(originb),'historicalRun':52544644691,'historicalJob':162571322579,'historicalArtifact':18154197713,'historicalOriginalTerminal':'FAILURE','historicalRunnerExit':0,'historicalVerifierExit':1,'historicalOriginalZip':o['original']['zip'],'archivedMembers':1703,'archivedManifestMembers':1702,'immutablePrefinalMembers':1701,'originalGuardReproducedExit':1,'repairedGuardExit':0,'repairedReceipt':o['repair']['repairedReceipt'],'actualRaw':1628,'actualOwnRaw':704,'actualOldRawLiteral':456,'actualNewRaw':248,'actualR93RawLiteral':924,'actualTypedDenials':224,'actualMarkersPerProfile':382,'currentSourceCarryforward':pin((out/'source-carryforward.json').read_bytes()),'currentNativeRuntime':False,'nativeRerun':False,'repairNegatives':8,'outputMembersBeforeReceipt':pre}
 (out/'archive-supplement.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');files=read_tree(out);need(len(files)==16,'exact supplemental before checksum count');(out/'SHA256SUMS').write_text(''.join(f"{files[n]['sha256']}  ./{n}\n"for n in sorted(files)))
 print('R94_CPU_ARCHIVE_SUPPLEMENT_EXACT',1703,1702,1701,1628,224,382,16,flush=True)
if __name__=='__main__':main()
