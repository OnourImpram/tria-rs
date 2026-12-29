#!/usr/bin/env python3
"""Read-only replay of an immutable actual CPU archive; no observed runtime is repeated."""
import hashlib,json,os,pathlib,re,shutil,subprocess,sys
P=pathlib.Path
H=lambda b:hashlib.sha256(b).hexdigest()
root=P.cwd(); E=P(sys.argv[1]).resolve(); out=P(sys.argv[2]).resolve(); helper='0aa3a94d5da6ee08b0080fe04f8872b22152246b'; tree='aacf8c2cea5d39516aaab2123ce5f357cf4bda41'; base=root/'scripts/r93-displacement-corrected'; supp=root/'scripts/r93-displacement-archive-supplement'
def g(*a):return subprocess.check_output(['git',*a])
def identity(c,t):
 b=g('cat-file','commit',c); assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and b.startswith(b'tree '+t.encode()+b'\n');return b
head=g('rev-parse','HEAD').decode().strip(); assert head==os.environ['GITHUB_SHA'];assert g('rev-parse','HEAD^').decode().strip()==helper;identity(helper,tree)
assert not g('status','--porcelain','--untracked-files=all')
expected={'.github/workflows/ci.yml':'M','scripts/r93-displacement-archive-supplement/parser-only.patch':'A','scripts/r93-displacement-archive-supplement/replay.py':'A','scripts/r93-displacement-archive-supplement/verify-repaired.py':'A'}
assert dict((p,k)for k,p in (l.split('\t',1)for l in g('diff','--name-status','--no-renames',helper,'HEAD').decode().splitlines()))==expected
original=(base/'verify.py').read_bytes();fixed=(supp/'verify-repaired.py').read_bytes();assert H(original)=='90969d5710f4d685bf7088b716b1cf6486284b208f09d0fc10f0719cde41bb7a' and H(fixed)=='c36bc56847a41b39fdabca05a4f1cf580da5206868d70bfee51573b119e7ad68'
assert H((supp/'parser-only.patch').read_bytes())=='a1b91d7980a4b0057587a33a8ece794c1d5009d19a8db98d5c39905675ffe7dc'; assert g('show',helper+':scripts/r93-displacement-corrected/verify.py')==original
# Exact old owner files remain present. No original verifier or fixture is modified.
for line in (base/'helper-pins.sha256').read_text().splitlines():
 sha,n=line.split('  ',1);assert H((root/n).read_bytes())==sha and (root/n).read_bytes()==g('show',helper+':'+n),n
raw=(E/'SHA256SUMS').read_bytes();assert len(raw)==297853 and H(raw)=='1757ce80c8789fcf7da2cbdd294fa6976ca059740e720b537438915cec5a7e67'
manifest={}
for line in raw.decode().splitlines():
 sha,marked=line.split('  ',1);p=P(marked);n=p.as_posix();assert marked=='./'+n and re.fullmatch('[0-9a-f]{64}',sha) and n not in manifest and not p.is_absolute() and '..' not in p.parts and n!='SHA256SUMS';manifest[n]=sha
files={p.relative_to(E).as_posix() for p in E.rglob('*') if p.is_file()};assert len(manifest)==2509 and files==set(manifest)|{'SHA256SUMS'} and all(not p.is_symlink() for p in E.rglob('*'))
for n,sha in manifest.items():assert H((E/n).read_bytes())==sha,n
assert (E/'runner.exit').read_bytes()==b'0\n' and (E/'verify.exit').read_bytes()==b'1\n' and (E/'verified.json').read_bytes()==b''
assert H((E/'verify.stderr').read_bytes())=='e0ca9af95ed6bb4325ad10baa9a1d59c4fc929b19795417e334edfa0122fb6ee' and (E/'verify.stderr').read_bytes().endswith(b'AssertionError: produced actual profile API executable\n')
assert H((E/'host.json').read_bytes())=='bb6698202ecab4700780cf23a30be8f771cb04bf37bb91fd0eef13b43b1e959d' and json.loads((E/'host.json').read_bytes())['GITHUB_RUN_ID']=='52507580669'
# Recreate only the pre-final manifest input. Original is unchanged, including failure and upload metadata.
out.mkdir();proj=out.parent/'r93-cpu-prefinal';proj.mkdir()
for n in sorted(files-{'SHA256SUMS','verify.exit'}):
 dest=proj/n;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(E/n,dest);assert H(dest.read_bytes())==manifest[n]
assert sum(p.is_file() for p in proj.rglob('*'))==2508
# Pin preserved actual archive paths, not a newly observed Cargo runtime.
env={**os.environ,'GITHUB_WORKSPACE':'/home/runner/work/tria-rs/tria-rs','RUNNER_TEMP':'/home/runner/work/_temp','PYTHONPATH':str(base),'PYTHONDONTWRITEBYTECODE':'1'}
def run(label,cmd):
 r=subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE);(out/(label+'.stdout')).write_bytes(r.stdout);(out/(label+'.stderr')).write_bytes(r.stderr);(out/(label+'.exit')).write_text(str(r.returncode)+'\n');return r
r=run('original-replay',['python3','-B',str(base/'verify.py'),str(proj)]);assert r.returncode==1 and not r.stdout and r.stderr.endswith(b'AssertionError: produced actual profile API executable\n')
for label,flag,want in [('original-parser-gates','--self-test',b'R93_DISPLACEMENT_CORRECTED_PARSER_PURE_PASS negatives=13 actual_runtime=false\n'),('path-repair-gates','--path-repair-self-test',b'R93_DISPLACEMENT_ARCHIVED_CARGO_PATH_REPAIR_PURE_PASS negatives=10 actual_runtime=false\n')]:
 r=run(label,['python3','-B',str(supp/'verify-repaired.py'),flag]);assert r.returncode==0 and r.stdout==want and not r.stderr
r=run('repaired-replay',['python3','-B',str(supp/'verify-repaired.py'),str(proj)]);assert r.returncode==0 and not r.stderr and len(r.stdout)==282429 and H(r.stdout)=='590bf2fdc4b8751ff1f5d17d8a6ac557694a61d5df40959ac55eaa34c07ac6b8';x=json.loads(r.stdout);assert x['actualDesiredRaw']==324 and x['actualR93LegacyRawLiteral']==600 and x['actualR92RawLiteral']==1520 and x['actualTypedDenials']==92
# No original actual content changed by any replay.
assert H((E/'SHA256SUMS').read_bytes())==H(raw)
for n,sha in manifest.items():assert H((E/n).read_bytes())==sha,n
receipt={'schema':'tria-r93-cpu-archived-parser-supplement-v1','classification':'Pure interpretation repair of original hosted failure; no build, runtime, or re-observation','originalRun':52507580669,'originalJob':162445144603,'originalArtifact':18138876655,'originalArchiveBytes':814994,'originalArchiveSha256':'bddb22f90ae816dd7f5bbf1ba7157079b5815fce06e0914797b2b434e0d7bdb2','originalManifestSha256':H(raw),'originalMembers':2510,'originalHostedConclusion':'failure','originalVerifierExit':1,'originalRunnerExit':0,'projectedPreFinalMembers':2508,'projectionRemovedOnly':['SHA256SUMS','verify.exit'],'originalVerifierSha256':H(original),'repairedVerifierSha256':H(fixed),'repairedPureExit':0,'repairedReceiptSha256':H(r.stdout),'repairedReceiptBytes':len(r.stdout),'originalFailurePreserved':True,'originalArchiveUnchanged':True,'actualRuntimeRepeated':False}
(out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');members=sorted(out.iterdir());assert len(members)==13
(out/'SHA256SUMS').write_text(''.join(f'{H(p.read_bytes())}  {p.name}\n' for p in members));print('R93_CPU_ARCHIVED_PARSER_SUPPLEMENT_PASS 2510 2508 2444 92',flush=True)
