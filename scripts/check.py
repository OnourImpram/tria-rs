#!/usr/bin/env python3
"""Run project gates. Saves machine-readable results and includes ignored GPU tests on request."""
import argparse,json,os,platform,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WASM='wasm32-unknown-unknown'

# These three compressed texture formats are optional device features. Treat
# advertised+sampled and unadvertised+verified fallback as separate outcomes;
# never reinterpret an unrelated required GPU skip as an optional capability.
_COMPRESSION_MARKER='COMPRESSION_CAPABILITY'
_COMPRESSION_PATTERN=re.compile(r'(?:test [^\r\n]+ \.\.\. )?COMPRESSION_CAPABILITY tier=(full|downlevel) family=(bc7|etc2|astc) advertised=(true|false) result=(sampled-exact|fallback-exact)$')

def compression_capabilities(output):
    expected={(tier,family) for tier in ('full','downlevel') for family in ('bc7','etc2','astc')}
    seen={}
    for line in output.splitlines():
        if _COMPRESSION_MARKER not in line:
            continue
        # The first marker may follow a libtest "test name ... " prefix,
        # but a merged/duplicated line or malformed marker must not count.
        match=_COMPRESSION_PATTERN.fullmatch(line.strip())
        if line.count(_COMPRESSION_MARKER)!=1 or not match:
            raise ValueError('Malformed compression capability evidence')
        tier,family,advertised,result=match.groups()
        key=(tier,family)
        if key in seen:
            raise ValueError(f'Duplicate compression capability evidence: {tier}/{family}')
        advertised=advertised=='true'
        if result!=('sampled-exact' if advertised else 'fallback-exact'):
            raise ValueError(f'Compression capability outcome is inconsistent: {tier}/{family}')
        seen[key]={'tier':tier,'family':family,'advertised':advertised,'result':result}
    if set(seen)!=expected:
        raise ValueError('Missing compression capability evidence: '+str(sorted(expected-set(seen))))
    rows=[seen[key] for key in sorted(seen)]
    return {'cases':rows,'sampled_exact':sum(row['advertised'] for row in rows),
            'fallback_exact':sum(not row['advertised'] for row in rows)}

def windows_command_units(arguments):
    """Conservative Windows process command-line size, including its final NUL."""
    return len(subprocess.list2cmdline(arguments).encode('utf-16-le'))//2+1


def windows_format_plan(root, manifest):
    """Mirror cargo fmt --all's local workspace recursion, one package per invocation.

    Cargo metadata is authoritative for package membership, all local dependency
    kinds (including optional/target-specific paths), and declared/auto targets.
    Do not guess Rust module roots or enumerate arbitrary source files: each
    package-specific cargo fmt still selects its own targets and edition.
    """
    root=Path(root).resolve()
    def source_file(path):
        path=Path(path).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f'Invalid local Rustfmt input: {path}')
        return path
    pending=[source_file(manifest)]
    visited=set()
    packages={}
    while pending:
        current=pending.pop(0)
        if current in visited:
            continue
        data=json.loads(subprocess.check_output(['cargo','metadata','--format-version','1','--no-deps',
                                                '--locked','--manifest-path',str(current)],cwd=root))
        members=data['workspace_members']
        rows=data['packages']
        ids=[pkg['id'] for pkg in rows]
        workspace=source_file(Path(data['workspace_root'])/'Cargo.toml')
        if (data['version']!=1 or data['resolve'] is not None or not members or len(members)!=len(set(members))
                or len(ids)!=len(set(ids)) or set(ids)!=set(members)):
            raise ValueError(f'Incomplete local Rustfmt metadata: {current}')
        manifests={source_file(pkg['manifest_path']) for pkg in rows}
        if len(manifests)!=len(rows) or current not in manifests|{workspace}:
            raise ValueError(f'Unexpected local Rustfmt workspace: {current}')
        if len({pkg['name'] for pkg in rows})!=len(rows):
            raise ValueError(f'Ambiguous local Rustfmt packages: {current}')
        # cargo fmt --all includes all members of every reached workspace, not
        # only the member named by the dependency that led to that workspace.
        visited.update(manifests|{workspace})
        for pkg in rows:
            source=source_file(pkg['manifest_path'])
            if source.name!='Cargo.toml' or pkg['source'] is not None or source in packages:
                raise ValueError(f'Invalid or duplicate local Rustfmt package: {source}')
            name=pkg['name']
            targets=pkg['targets']
            if not name or not targets:
                raise ValueError(f'Missing local Rustfmt targets: {source}')
            paths=sorted(str(source_file(target['src_path'])) for target in targets)
            # Cargo canonicalizes paths; allow up to eight UTF-16 units of
            # extended-prefix overhead per target (even if already present)
            # and 2048 units for the executable and formatter options. Count
            # all targets together, regardless of edition, for an upper bound.
            # Never silently pass an individually oversized package.
            command=['cargo','fmt','--manifest-path',str(source),'--package',name,'--','--check']
            units=windows_command_units([os.environ.get('RUSTFMT','rustfmt'),'--edition','2024','--check',*paths])+8*len(paths)+2048
            if units>32767 or windows_command_units(command)>32767:
                raise ValueError(f'Local Rustfmt package exceeds Windows command-line budget: {source} ({units} UTF-16 units)')
            packages[source]={'package':name,'manifest':source.relative_to(root).as_posix(),
                              'targets':sorted(Path(path).relative_to(root).as_posix() for path in paths),
                              'estimated_utf16_upper_bound':units,'command':command}
            for dep in pkg['dependencies']:
                path=dep.get('path')
                if path is not None:
                    pending.append(source_file(Path(path)/'Cargo.toml'))
                elif dep.get('source') is None:
                    raise ValueError(f'Missing local Rustfmt dependency path: {source} ({dep.get("name")})')
    if not packages:
        raise ValueError('No local Rustfmt packages')
    return sorted(packages.values(),key=lambda pkg:(pkg['package'],pkg['manifest']))


def run_windows_format_plan(plan, *, cwd, env):
    """Run every bounded Cargo fmt command in one existing report gate, failing on the first error."""
    if not plan:
        raise ValueError('No local Rustfmt commands')
    outputs=[]
    steps=[]
    for pkg in plan:
        result=subprocess.run(pkg['command'],cwd=cwd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
        outputs.append(result.stdout)
        steps.append({'package':pkg['package'],'manifest':pkg['manifest'],'command':pkg['command'],'exit':result.returncode})
        if result.returncode:
            break
    return subprocess.CompletedProcess([row['command'] for row in steps],steps[-1]['exit'],stdout=''.join(outputs)),steps


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--group',choices=('all','core','gpu','wasm','studio','game'),default='all')
    p.add_argument('--adapter',action='store_true',help='Also require a working native GPU or software Vulkan adapter')
    p.add_argument('--require-vulkan-parity',action='store_true',help='Require Tier 0 Vulkan lane; save per-scene CPU/GPU metrics next to the report')
    p.add_argument('--window',action='store_true',help='Open the winit window for three frames')
    p.add_argument('--report',type=Path,default=ROOT/'dist/check.json')
    opts=p.parse_args()
    if opts.require_vulkan_parity and not (opts.adapter and opts.group in ('all','gpu')):
        p.error('--require-vulkan-parity requires --adapter and --group gpu/all')
    results={'rustc':subprocess.check_output(['rustc','--version'],text=True).strip(),
             'platform':platform.system()+' '+platform.machine(),'checks':[]}
    def run(name,cmd,extra=None,format_manifest=None):
        print('Checking',name,flush=True)
        env={**os.environ,**(extra or {})}
        if format_manifest is None:
            r=subprocess.run(cmd,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
            row={'name':name,'command':' '.join(['python3',*cmd[1:]] if cmd[0]==sys.executable else cmd),'exit':r.returncode}
        else:
            plan=windows_format_plan(ROOT,ROOT/format_manifest)
            # Keep the complete actual metadata target inventory and exact
            # executed subcommands visible, even for the native jobs that do
            # not upload the ordinary check.json report.
            print('Rustfmt package plan '+json.dumps(plan,sort_keys=True),flush=True)
            r,steps=run_windows_format_plan(plan,cwd=ROOT,env=env)
            print('Rustfmt package exits '+json.dumps(steps,sort_keys=True),flush=True)
            row={'name':name,'command':'cargo fmt per package (see format_steps)','exit':r.returncode,
                 'format_plan':plan,'format_steps':steps}
        if extra:row['environment']=extra
        tests=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;',r.stdout)
        if tests:
            row.update(zip(('passed','failed','ignored'),(sum(map(int,k)) for k in zip(*tests))))
            row['tests']=[v.strip() for v in re.findall(r'^test (.+?) \.\.\. ok$',r.stdout,flags=re.M)]
        if name=='native-window':row['output']=[s for s in r.stdout.splitlines() if s.startswith('Presented ')]
        if opts.require_vulkan_parity and name=='adapter-tests':
            row['skipped_capabilities']=[s.strip() for s in r.stdout.splitlines() if 'NOT RUN:' in s]
            if r.returncode==0:
                try:
                    row['optional_compression']=compression_capabilities(r.stdout)
                except ValueError as error:
                    row['compression_evidence_error']=str(error)
        results['checks'].append(row)
        opts.report.parent.mkdir(parents=True,exist_ok=True)
        opts.report.write_text(json.dumps(results,indent=2)+'\n',encoding='utf8')
        if r.returncode:
            print(r.stdout)
            raise SystemExit(r.returncode)
        if row.get('skipped_capabilities'):
            raise SystemExit('Required adapter tests skipped: '+str(row['skipped_capabilities']))
        if row.get('compression_evidence_error'):
            print(r.stdout)
            raise SystemExit(row['compression_evidence_error'])
        if name.endswith('-tests') and not row.get('passed'):
            raise SystemExit('No successful tests in '+name)
    if opts.group in ('core','all'):
        run('structure',[sys.executable,'scripts/validate_workspace.py'])
    for label,path in [('core','Cargo.toml'),('gpu','crates/tria-wgpu/Cargo.toml'),('wasm','crates/tria-wasm/Cargo.toml'),('studio','apps/studio/Cargo.toml'),('game','apps/showcase-game/Cargo.toml')]:
        if opts.group not in ('all',label):continue
        manifest=['--manifest-path',path]
        common=manifest+['--locked','--workspace','--all-features']
        if platform.system()=='Windows':
            run(label+'-format',['cargo','fmt',*manifest,'--all','--','--check'],format_manifest=path)
        else:
            run(label+'-format',['cargo','fmt',*manifest,'--all','--','--check'])
        run(label+'-clippy',['cargo','clippy',*common,'--all-targets','--','-D','warnings'])
        run(label+'-tests',['cargo','test',*common])
        if label=='gpu':
            subprocess.run([sys.executable,'scripts/verify-r113-native-ordinary.py',
                '--group','gpu','--report',str(opts.report),'--out',str(opts.report.parent/'r113-gpu-packing-ordinary-receipt.json')],
                cwd=ROOT,check=True)
        run(label+'-docs',['cargo','doc',*common,'--no-deps'],{'RUSTDOCFLAGS':'-D warnings'})
        run(label+'-wasm',['cargo','clippy',*common,'--lib','--target',WASM,'--','-D','warnings'])
        if label=='core':
            run('core-release-tests',['cargo','test',*common,'--release'])
            # Join named R110 tests from the existing report before another
            # group overwrites it. This is pure evidence checking, not a test rerun.
            subprocess.run([sys.executable,'scripts/verify-r110-native-ordinary.py',
                '--report',str(opts.report),'--out',str(opts.report.parent/'r110-native-ordinary-receipt.json')],
                cwd=ROOT,check=True)
            subprocess.run([sys.executable,'scripts/verify-r111-native-ordinary.py',
                '--report',str(opts.report),'--out',str(opts.report.parent/'r111-native-ordinary-receipt.json')],
                cwd=ROOT,check=True)
            subprocess.run([sys.executable,'scripts/verify-r112-native-ordinary.py',
                '--report',str(opts.report),'--out',str(opts.report.parent/'r112-native-ordinary-receipt.json')],
                cwd=ROOT,check=True)
            subprocess.run([sys.executable,'scripts/verify-r113-native-ordinary.py',
                '--group','core','--report',str(opts.report),'--out',str(opts.report.parent/'r113-native-ordinary-receipt.json')],
                cwd=ROOT,check=True)
            subprocess.run([sys.executable,'scripts/verify-r114-native-ordinary.py',
                '--group','core','--report',str(opts.report),'--out',str(opts.report.parent/'r114-native-ordinary-receipt.json')],
                cwd=ROOT,check=True)
            run('core-no-default-tests',['cargo','test','--locked','-p','tria','--no-default-features'])
        if label=='gpu':
            run('gpu-webgl-wasm',['cargo','clippy',*manifest,'--locked','--features','webgl','--lib','--target',WASM,'--','-D','warnings'])
        if label=='gpu' and opts.adapter:
            harness=['--ignored','--test-threads=1','--nocapture','--skip','r101_actual_skin_upload_matrix_rows','--skip','r102_actual_particle_instance_rows','--skip','r103_actual_splat_instance_rows','--skip','r104_actual_custom_uniform_slots','--skip','r105_actual_morph_weight_uploads','--skip','r106_actual_custom_instance_uploads','--skip','r107_actual_cluster_cell_uploads']
            if opts.require_vulkan_parity:
                # Capture the strict parity comparison separately, not twice.
                run('tier0-vulkan-parity',[sys.executable,'scripts/parity_evidence.py','--out',str(opts.report.parent/'parity-vulkan')])
                harness+=['--skip','cpu_and_gpu_draw_the_same_picture',
                          '--skip','r87_actual_cluster_index_upload_reuse']
                # Move the R74 selected tests into a strict capture lane that
                # retains complete pixels, typed denials and both profiles.
                harness+=['--skip','r74_display_capture_legacy_host_copy',
                          '--skip','r74_display_capture_direct_monitor_and_atomic_rejections']
                # R110's exact ignored topology fixture has its own retained
                # software Vulkan proof below; do not execute it twice.
                harness+=['--skip','r110_visible_raw_custom_shader_topology_requires_typed_denial']
                # R111 keeps exactly one retained software Vulkan fixture.
                harness+=['--skip','r111_cold_decoded_empty_particle_texture_has_no_residency_or_upload']
                # R112 retains one exact nonpositive billboard render witness.
                harness+=['--skip','r112_nonpositive_particle_size_must_not_render']
                # R113 retains one exact additive destination-alpha witness.
                harness+=['--skip','r113_additive_particle_alpha_preserves_destination']
                # R114 retains one exact unused custom-caster residency witness.
                harness+=['--skip','r114_offcamera_custom_casters_do_not_upload_unused_resources']
            run('adapter-tests',['cargo','test',*common,'--tests','--',*harness])
            if opts.require_vulkan_parity:
                run('r74-display-capture-proof',['bash','scripts/r74-display-capture/run-quality.sh',
                    str(opts.report.parent/'r74-display-capture')])
                run('r110-raw-custom-topology-proof',['bash','scripts/run-r110-gpu-custom-topology-ordinary.sh',
                    str(opts.report.parent/'r110-native-custom-topology')])
                run('r111-empty-particle-texture-proof',['bash','scripts/r111-empty-particle-texture/run.sh',
                    str(opts.report.parent/'r111-native-empty-particle-texture')])
                run('r112-nonpositive-particle-size-proof',['bash','scripts/r112-nonpositive-particle-size/run.sh',
                    str(opts.report.parent/'r112-native-nonpositive-particle-size')])
                run('r113-additive-particle-alpha-proof',['bash','scripts/r113-particle-additive-alpha/run.sh',
                    str(opts.report.parent/'r113-native-particle-additive-alpha')])
                run('r114-custom-caster-residency-proof',['bash','scripts/r114-custom-caster-residency/run.sh',
                    str(opts.report.parent/'r114-native-custom-caster-residency')])
        if label=='gpu' and opts.window:
            run('native-window',['cargo','run',*manifest,'--locked','--features','window','--example','viewer'],{'TRIA_VIEWER_FRAMES':'3'})
    print('Passed',len(results['checks']),'gates')

if __name__=='__main__':
    main()
