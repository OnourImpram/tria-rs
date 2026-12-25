#!/usr/bin/env python3
"""Independent R41 exact final distribution and deterministic clean extracted repack.

Unresolved configuration is refused before creating any output. The exact
normalized producer source pins are known, not the eventual final archive.
Only existing artifact bytes, pure validators and no-build repack are used."""
import hashlib,io,json,stat,tarfile,zipfile,re,sys,subprocess,tomllib
from pathlib import Path,PurePosixPath
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(n):
 p=PurePosixPath(n)
 return bool(p.parts)and n==p.as_posix()and not p.is_absolute()and "\\"not in n and '..'not in p.parts
def manifest(b):
 rows=[(name,digest)for digest,name in(l.split('  ',1)for l in b.decode().splitlines())]
 assert len(rows)==len(dict(rows))and all(safe(n)and re.fullmatch(r"[0-9a-f]{64}",h)for n,h in rows)
 return dict(rows)
outer,out,repo,cfgfile=map(lambda x:Path(x).resolve(),sys.argv[1:])
cfg=json.loads(cfgfile.read_text())
assert cfg['schema']=='tria-r41-final-distribution-audit-v1' and cfg['ready'] is True, "UNRESOLVED: exact final source/provider pins required"
assert cfg['freshSource']=='695afb75262afed5602b714bb01743a6a91108cf'
assert cfg['freshTree']=='5ba9ce3fabbf25716f429e272d101bc98dfa3422'
assert all(isinstance(cfg[k],str)and re.fullmatch(r"[0-9a-f]{40}",cfg[k])for k in ('final','tree','parent'))
assert all(isinstance(cfg[k],str)and re.fullmatch(r"[0-9a-f]{64}",cfg[k])for k in ('outerSha256','checkoutManifestSha256','checkoutBundleSha256','sourceDigest','bindingSha256','stampSha256'))
assert all(type(cfg[k])is int and cfg[k]>0 for k in ('artifact','run','job','outerBytes','sourceRows','checkoutProjectBytes'))
assert len(cfg['rustCounters'])==3 and all(type(v)is int and v>0 for v in cfg['rustCounters'])
want_closures={
 'web':{'count':209,'sha256':'fd757f9829a6578de341ef776e404570d5c8d54247a4f1d9b525b1858edc9d23'},
 'studio':{'count':189,'sha256':'e6454188a665a46153a675f4247f76976c8af28bd0f8b6afe66c503099e37f64'},
 'crates':{'count':426,'sha256':'1cf53c29d6e2d5b43e8f5ff6f1725a9aab178f403854c118ee5f4000844fcf35'},
}
assert cfg['closures']==want_closures and cfg['stagePlan']=={'local':33,'external':26,'copies':13,'rewrites':14,'ordinary':393,'crateCount':19,'generated':75}
assert cfg['generatedRowsSha256']=='6cd1ae8813d9268f83e729dc06f7b923b2909f16d729887fd6b50ed0496cfdc7'
assert cfg['stagedManifestRowsSha256']=='506735a2e01c1894df0f8637df4b4cde3adfa15691336b25fce25307fec64423'
assert cfg['expectedNestedRowsSha256']=='dbf30743d0fbf184897481145f9d32d87f14fe9d7abd54cd2bb79981aaf4ca39'
assert outer.stat().st_size==cfg['outerBytes']and sha(outer.read_bytes())==cfg['outerSha256']
assert not out.exists(), "Use a new isolated output directory for a clean extracted repack"
out.mkdir()
with zipfile.ZipFile(outer)as z:
 assert z.namelist()==['tria-rs-source.zip']and z.testzip()is None
 entry=z.getinfo('tria-rs-source.zip')
 assert not entry.is_dir()and stat.S_IFMT(entry.external_attr>>16)in(0,stat.S_IFREG)
 inner=z.read('tria-rs-source.zip')
(out/'original.zip').write_bytes(inner)
final=cfg['final']
git=lambda *a:subprocess.check_output(['git','-C',str(repo),*a])
assert git('cat-file','commit',final).decode().splitlines()[:2]==['tree '+cfg['tree'],'parent '+cfg['parent']]
assert git('rev-parse',cfg['freshSource']+'^{tree}').decode().strip()==cfg['freshTree']
# Exact parent-object walk works even if a shallow graft hides the chain.
cursor=final;path=[]
while cursor!=cfg['freshSource']:
 assert cursor not in path and len(path)<128
 path.append(cursor)
 header=git('cat-file','commit',cursor).split(b'\n\n',1)[0].splitlines()
 parents=[row[7:].decode()for row in header if row.startswith(b'parent ')]
 assert len(parents)==1
 cursor=parents[0]
assert path
source_bytes=git('show',final+':SHA256SUMS')
source=manifest(source_bytes);assert len(source)==cfg['sourceRows']+1 and sha(source_bytes)==cfg['checkoutManifestSha256']
checkout_bundle=git('show',final+':BUNDLE.json')
assert source.pop('BUNDLE.json')==sha(checkout_bundle)==cfg['checkoutBundleSha256']
checkout_counters=json.loads(checkout_bundle)
assert checkout_counters['project_files']==cfg['sourceRows'] and checkout_counters['project_bytes']==cfg['checkoutProjectBytes']
assert checkout_counters['vendor_files']==checkout_counters['vendor_bytes']==0
assert [checkout_counters[k]for k in ('rust_files','rust_lines','rust_bytes')]==cfg['rustCounters']
# Every and only source-manifest path is actually tracked in the exact tree.
tracked={}
for row in git('ls-tree','-r','--full-tree','-z',final).decode().rstrip('\0').split('\0'):
 raw,n=row.split('\t',1);mode,typ,obj=raw.split()
 assert safe(n)and typ=='blob'and mode in('100644','100755')and n not in tracked
 tracked[n]=(mode,obj)
assert set(tracked)==set(source)|{'BUNDLE.json','SHA256SUMS'}
sourceDigest=sha(''.join(f'{h}  {n}\n'for n,h in sorted(source.items())).encode())
assert len(source)==cfg['sourceRows']and sourceDigest==cfg['sourceDigest']
for name,h in source.items():
 b=git('show',final+':'+name)
 assert sha(b)==h and hashlib.sha1(('blob %d\0'%len(b)).encode()+b).hexdigest()==tracked[name][1]
assert sum(len(git('show',final+':'+n))for n in source)==cfg['checkoutProjectBytes']
assert 'BUNDLE.json' not in source and 'SHA256SUMS'not in source
with zipfile.ZipFile(io.BytesIO(inner))as z:
 allNames=z.namelist()
 assert len(allNames)==cfg['sourceRows']+24==len(set(allNames))==len({n.casefold()for n in allNames})and z.testzip()is None
 assert all(safe(n)and n.startswith('tria-rs/')and not z.getinfo(n).is_dir()and stat.S_IFMT(z.getinfo(n).external_attr>>16)in(0,stat.S_IFREG)for n in allNames)
 names={n.removeprefix('tria-rs/')for n in allNames};read=lambda n:z.read('tria-rs/'+n)
 md=manifest(read('SHA256SUMS'));assert len(md)==len(names)-1 and set(md)==names-{'SHA256SUMS'}
 assert all(sha(read(n))==h for n,h in md.items())
 assert {n:md[n]for n in source}==source
 extra=set(md)-set(source)-{'BUNDLE.json'}
 crates={n for n in extra if re.fullmatch(r'dist/crates/tria(?:-[a-z]+)?-1\.0\.0\.crate',n)}
 assert len(crates)==19 and extra==crates|{'dist/Tria-Studio.html','dist/Tria-Studio.html.build.json','dist/crate-check.json'}
 counters=json.loads(read('BUNDLE.json'))
 assert counters['project_files']==cfg['sourceRows']+22 and counters['vendor_files']==counters['vendor_bytes']==0
 assert [counters[k]for k in ('rust_files','rust_lines','rust_bytes')]==cfg['rustCounters']
 assert counters['project_bytes']==sum(len(read(n))for n in md if n!='BUNDLE.json')
 web=json.loads(read('packages/tria-web/wasm/BUILD_BINDING.json'));studio=json.loads(read('dist/Tria-Studio.html.build.json'));cr=json.loads(read('dist/crate-check.json'));cb=cr['binding']
 for b,kind,nout in [(web,'web',11),(studio,'studio',1),(cb,'crates',19)]:
  want=cfg['closures'][kind]
  assert b['kind']==kind and b['mode']=='fresh_build'and len(b['inputs']['files'])==want['count']and b['inputs']['sha256']==want['sha256']==sha(json.dumps(b['inputs']['files'],sort_keys=True,separators=(',',':')).encode())
  assert len(b['outputs'])==nout and all(sha(read(n))==h for n,h in {**b['inputs']['files'],**b['outputs']}.items())
  assert set(b['inputs']['files'])<=set(source)
  assert all(sha(git('show',cfg['freshSource']+':'+n))==h==source[n]for n,h in b['inputs']['files'].items()), ('bound input changed after normalized producer',kind)
 assert sha(read('packages/tria-web/wasm/BUILD_BINDING.json'))==cfg['bindingSha256']and sha(read('packages/tria-web/wasm/SOURCES.sha256'))==cfg['stampSha256']
 gates={'tria-doctests','tria-cli-tests','wasm-assets-tests','wgpu-viewer-compile','wgpu-point-shadow-seam-compile','wgpu-raw-mask-compile'}
 assert cr['archive_includes']==cr['extracted_consumer']=='passed'and set(cr['archive_gates'])==gates and set(cr['archive_gates'].values())=={'passed'}
 root=out/'tria-rs'
 assert not root.exists();z.extractall(out)
 assert {p.relative_to(root).as_posix()for p in root.rglob('*')if p.is_file()}==names
 assert all(not p.is_symlink()and p.is_file()and sha(p.read_bytes())==sha(read(n))for n in names for p in [root/n])

 # Derive exact expected Rust literal occurrences and rewrites from source,
 # independently of the newly corrected product receipt gate.
 guard=read('scripts/verify-r38-shared-relocation-receipt.py')
 assert sha(guard)=='52c6884120305140086f84991dc09ca00f8faf69e989ea11c25da0a948a98402'
 ns={'__name__':'independent_audit_only'}
 exec(compile(guard,'exact-r38-independent-original-oracle','exec'),ns)
 expected,rewrites=ns['independent_occurrences'](root,set(source))
 actual=ns['report_occurrences'](cr)
 ns['assert_report_exact'](actual,expected)
 assert sum(expected.values())==26 and len(rewrites)==14
 sys.dont_write_bytecode=True
 sys.path.insert(0,str(root/'scripts'))
 import package
 assert sha(read('scripts/package.py'))=='b8a3169bc5e0e3c05703fa7d4eac683b6c941cec7b0b43125e9702b881d4eeea'
 assert {n for n,p in package.project(root)}==set(source)
 # Cross-derive package-required source files directly from the exact manifest.
 workspace=tomllib.loads(read('Cargo.toml').decode())['workspace']['package']
 independent={}
 for n in sorted(source):
  p=PurePosixPath(n)
  if len(p.parts)!=3 or p.parts[0]!='crates'or p.name!='Cargo.toml':continue
  pkg=tomllib.loads(read(n).decode())['package']
  version=pkg['version']
  if isinstance(version,dict):assert version=={'workspace':True};version=workspace['version']
  stem=pkg['name']+'-'+version;prefix=p.parent.as_posix()+'/'
  required={v.removeprefix(prefix)for v in source if v.startswith(prefix)}
  required.discard('Cargo.lock');required|={'Cargo.toml.orig','LICENSE-MIT','LICENSE-APACHE','README.md'}
  independent['dist/crates/'+stem+'.crate']=(stem,pkg['name'],version,required)
 assert independent==package.expected_crates(root,set(source))and len(independent)==19
 copies=ns['independent_crate_bytes'](root,set(source),package,expected,rewrites)
 assert len(copies)==13
 # R40 retains the R39 independent ordinary and sanctioned source-derived
 # nested member, not only a selected fixture or the product gate.
 content_oracle=read('scripts/verify-r39-crate-source-content.py')
 assert sha(content_oracle)=='431a6f3d9a969f576d89023a0f91b73a4eaef4d5afec42b21c90472a5f5a6494'
 cns={'__name__':'independent_r39_content_oracle'}
 exec(compile(content_oracle,'exact-r39-content-oracle','exec'),cns)
 ids,member_want,occurs2,rewrites2=cns['derive_independent_inventory'](root,set(source),extra,ns)
 assert len(ids)==19 and occurs2==expected and rewrites2==rewrites
 content_rows,content_bad,content_counts=cns['compare_exact'](root,ids,member_want)
 assert content_bad==[]
 assert content_counts=={'canonical':13,'canonical-license':38,'generated-readme':18,'ordinary':379,'rewritten':14}
 assert len(content_rows)==462
 # R40 extends the R39 oracle with the exact linewise staged Cargo.toml.orig
 # insertion. The test-only module is imported only as pure functions;
 # never invoke its old-R39 disposable mutation driver on this archive.
 generated_oracle=read('scripts/verify-r40-generated-crate-member-content.py')
 assert sha(generated_oracle)=='47a56044e1b40dc9e928e34c07e4a1127561154cf869c95df54d4308b87bf8b4'
 r40ns={'__name__':'independent_r40_generated_oracle'}
 exec(compile(generated_oracle,'exact-r40-independent-generated-oracle','exec'),r40ns)
 # Reuse the exact independent linewise staging function but do not call
 # R40's old archive-specific digest assertion: the SPZ crate manifest now
 # has a real new flate2 dependency, changing its original member bytes.
 staged_rows=[]
 for archive,stem in sorted(ids.items()):
  crate=stem.removesuffix('-'+workspace['version'])
  assert stem==crate+'-'+workspace['version']
  source_name='crates/'+crate+'/Cargo.toml'
  raw=read(source_name)
  staged,changes=r40ns['stage_original_manifest'](raw,workspace['version'])
  members,_=cns['tar_members']((root/archive).read_bytes(),stem)
  assert members['Cargo.toml.orig']==staged
  staged_rows.append({'crate':crate,'sourceBytes':len(raw),'sourceSha256':sha(raw),
                      'insertions':changes,'stageBytes':len(staged),'stageSha256':sha(staged)})
  assert 'Cargo.toml.orig' not in member_want[archive]
  member_want[archive]['Cargo.toml.orig']={'data':staged,'category':'staged-original-manifest','source':source_name}
 assert len(staged_rows)==19 and sum(r['insertions']for r in staged_rows)==66
 assert r40ns['digest_rows'](staged_rows)==cfg['stagedManifestRowsSha256']
 content_rows,content_bad,content_counts=cns['compare_exact'](root,ids,member_want)
 assert content_bad==[]
 assert content_counts=={'canonical':13,'canonical-license':38,'generated-readme':18,'ordinary':379,'rewritten':14,'staged-original-manifest':19}
 assert len(content_rows)==481 and content_counts['ordinary']+content_counts['rewritten']==393
 # Bind beforehand-derived exact expected-only rows, independently of actual
 # Cargo-produced nested archive bytes and their comparison receipt.
 expected_only=[{k:v for k,v in r.items() if k not in {'actualBytes','actualSha256'}} for r in content_rows]
 assert cns['digest_rows'](expected_only)==cfg['expectedNestedRowsSha256']
 generated_kinds={'canonical-license','generated-readme','staged-original-manifest'}
 independently_generated=[{'archive':r['archive'],'member':r['member'],'bytes':r['expectedBytes'],'sha256':r['expectedSha256']}for r in content_rows if r['category']in generated_kinds]
 assert len(independently_generated)==75
 assert sha(json.dumps(independently_generated,sort_keys=True,separators=(',',':')).encode())==cfg['generatedRowsSha256']
 product_expected=package.expected_generated_crate_members(root,set(source),independent)
 product_rows=[{'archive':n,'member':k,'bytes':len(v),'sha256':sha(v)}for n,m in sorted(product_expected.items())for k,v in sorted(m.items())]
 assert product_rows==independently_generated
 # All 393 ordinary/rewritten, 13 canonical relocated and 75 generated
 # members are independently verified against actual packed bytes.
 # Current and retained named native fixture bytes are present inside actual
 # nested archives. A rewritten shared include file uses the independent bytes.
 fixtures=[
  ('tria-physics','tests/r35_frozen_kinematic_motion.rs'),('tria-render','tests/r35_particle_pixel_center_coverage.rs'),('tria','tests/r35_exact_nearest_sampler.rs'),('tria-wasm','src/engine_tests.rs'),
  ('tria-physics','tests/r36_capsule_mesh_interior_edge.rs'),('tria-assets','tests/r36_mesh_extras_any_json.rs'),('tria-wgpu','tests/r36_mirrored_tangent_frame.rs'),
  ('tria-physics','tests/r37_capsule_box_flat_contact_tie.rs'),('tria','tests/r37_obj_vertex_color_fidelity.rs'),('tria-wgpu','tests/r37_orthographic_mesh_view_ray.rs'),
  ('tria-physics','tests/r38_distance_joint_zero_gap.rs'),('tria','tests/r38_gltf_default_material.rs'),('tria-wgpu','tests/r38_static_small_tangent.rs'),
  ('tria-wgpu','tests/r38_static_small_tangent_compat.rs'),('tria-wgpu','tests/wave0_webgl2_spike.rs'),
  ('tria-physics','tests/r39_spherical_plane_translation.rs'),('tria-wgpu','tests/r39_particle_low_opacity.rs'),
  ('tria','tests/r39_obj_smoothing_material_seam.rs'),('tria','tests/r39_obj_smoothing_unequal_area.rs'),
  ('tria-wgpu','src/gpu.rs'),
  ('tria-physics','src/lib.rs'),('tria-physics','tests/r40_filtered_raycast.rs'),('tria-physics','tests/r40_raycast_legacy_controls.rs'),
  ('tria','tests/r40_gltf_dual_uv_slots.rs'),('tria-wgpu','tests/r40_dual_uv_sampling.rs'),
  ('tria-wgpu','tests/r40_orthographic_transparency_order.rs'),('tria-wasm','src/lib.rs'),
  ('tria-wasm','src/gpu.rs'),('tria-wgpu','src/presenter.rs'),('tria-wgpu','src/scene.rs'),
  ('tria-render','src/frame.rs'),('tria-render','src/raster.rs'),
  ('tria-physics','src/contact_impulse.rs'),('tria-physics','tests/r41_box_plane_position_overshoot.rs'),
  ('tria-wgpu','tests/r41_skin_normal_transform.rs'),('tria-wgpu','shaders/clustered_pbr_v5.wgsl'),
  ('tria-wgpu','shaders/advanced_v6.wgsl'),('tria-wasm','src/geometry.rs'),
  ('tria-splats','src/spz.rs'),('tria-splats','src/lib.rs'),
  ('tria-splats','tests/r41_spz_v3_baseline.rs'),('tria-splats','tests/r41_spz_v3_decode.rs'),
  ('tria-splats','tests/support/r41_spz_v3.rs'),('tria-splats','tests/support/r41_spz_v3_decode_contract.rs')]
 for crate,member in fixtures:
  path='dist/crates/'+crate+'-1.0.0.crate'
  with tarfile.open(fileobj=io.BytesIO(read(path)),mode='r:gz')as tar:
   full=crate+'-1.0.0/'+member
   assert tar.getmember(full).isfile()
   expected_bytes=rewrites.get((crate,member),read('crates/'+crate+'/'+member))
   assert tar.extractfile(full).read()==expected_bytes,full
 # Verify the actual new product validation gate and both archive/extracted
 # verifiers before deterministic repacking. No compiler or source mutation.
 product_artifacts=list(package.artifacts(root,set(source)))
 assert len(product_artifacts)==22 and {n for n,p in product_artifacts}==extra
 assert all(p.is_file()and p.read_bytes()==read(n)for n,p in product_artifacts)
 from crate_bundle import preflight_shared_includes
 preflight=preflight_shared_includes(root,set(source))
 assert (preflight['local_literal_includes'],preflight['external_literal_includes'],len(preflight['shared_destinations']))==(33,26,13)
 assert sha(read('scripts/verify_bundle.py'))=='5a7d325da545b60eac61ec20e69b1b841aba705ece9c751dee493243a7ba9d9d'
 subprocess.run([sys.executable,'-B',str(root/'scripts/verify_bundle.py'),str(out/'original.zip')],cwd=root,check=True)
 subprocess.run([sys.executable,'-B','scripts/verify_bundle.py'],cwd=root,check=True)
 subprocess.run([sys.executable,'-B','scripts/web_sources.py'],cwd=root,check=True)
 repack=out/'repack.zip'
 subprocess.run([sys.executable,'-B','scripts/package.py',str(repack)],cwd=root,check=True)
 assert repack.read_bytes()==inner
 # A deterministic repack may only create its separate output, not alter the
 # extracted source or the immutable originals.
 assert (out/'original.zip').read_bytes()==inner and sha(outer.read_bytes())==cfg['outerSha256']
 assert {p.relative_to(root).as_posix()for p in root.rglob('*')if p.is_file()}==names
 assert all(not (root/n).is_symlink()and (root/n).read_bytes()==read(n)for n in names)
 print(json.dumps({'scope':'Exact provider original and clean extracted repack, no build or runtime','final':final,'tree':cfg['tree'],'artifact':cfg['artifact'],'run':cfg['run'],'job':cfg['job'],'outerBytes':cfg['outerBytes'],'outerSha256':cfg['outerSha256'],'innerBytes':len(inner),'innerSha256':sha(inner),'entries':len(allNames),'manifestRows':len(md),'manifestSha256':sha(read('SHA256SUMS')),'sourceRows':len(source),'sourceDigest':sourceDigest,'counters':counters,'archiveGates':cr['archive_gates'],'sharedOccurrences':sum(expected.values()),'exactCanonicalCopies':copies,'rewrittenConsumerFiles':len(rewrites),'perCrateExactInventories':len(independent),'validatedProductArtifacts':22,'independentNestedByteRows':len(content_rows),'independentNestedByteCounts':content_counts,'generatedCanonicalRows':75,'generatedCanonicalRowsSha256':cfg['generatedRowsSha256'],'stagedOriginalManifestRows':19,'stagedManifestInsertionCount':66,'stagedRowsSha256':r40ns['digest_rows'](staged_rows),'ordinaryAndRewrittenRows':393,'independentNestedRowsSha256':cns['digest_rows'](content_rows),'expectedNestedRowsSha256':cfg['expectedNestedRowsSha256'],'strictBindings':{'web':[209,11],'studio':[189,1],'crates':[426,19]},'nativeFixtureArchiveBytes':fixtures,'byteIdenticalRepack':True},indent=2))
