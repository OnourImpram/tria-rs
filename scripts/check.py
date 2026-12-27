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
    def run(name,cmd,extra=None):
        print('Checking',name,flush=True)
        r=subprocess.run(cmd,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env={**os.environ,**(extra or {})})
        row={'name':name,'command':' '.join(['python3',*cmd[1:]] if cmd[0]==sys.executable else cmd),'exit':r.returncode}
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
        # `--all` also names every file of the crates this one depends on, which have a group of
        # their own, and that line is too long for Windows.
        run(label+'-format',['cargo','fmt',*manifest,*(['--all'] if label=='core' else []),'--','--check'])
        run(label+'-clippy',['cargo','clippy',*common,'--all-targets','--','-D','warnings'])
        run(label+'-tests',['cargo','test',*common])
        run(label+'-docs',['cargo','doc',*common,'--no-deps'],{'RUSTDOCFLAGS':'-D warnings'})
        run(label+'-wasm',['cargo','clippy',*common,'--lib','--target',WASM,'--','-D','warnings'])
        if label=='core':
            run('core-release-tests',['cargo','test',*common,'--release'])
            run('core-no-default-tests',['cargo','test','--locked','-p','tria','--no-default-features'])
        if label=='gpu':
            run('gpu-webgl-wasm',['cargo','clippy',*manifest,'--locked','--features','webgl','--lib','--target',WASM,'--','-D','warnings'])
        if label=='gpu' and opts.adapter:
            harness=['--ignored','--test-threads=1','--nocapture']
            if opts.require_vulkan_parity:
                # Capture the strict parity comparison separately, not twice.
                run('tier0-vulkan-parity',[sys.executable,'scripts/parity_evidence.py','--out',str(opts.report.parent/'parity-vulkan')])
                harness+=['--skip','cpu_and_gpu_draw_the_same_picture']
                # Move the R74 selected tests into a strict capture lane that
                # retains complete pixels, typed denials and both profiles.
                harness+=['--skip','r74_display_capture_legacy_host_copy',
                          '--skip','r74_display_capture_direct_monitor_and_atomic_rejections']
            run('adapter-tests',['cargo','test',*common,'--tests','--',*harness])
            if opts.require_vulkan_parity:
                run('r74-display-capture-proof',['bash','scripts/r74-display-capture/run-quality.sh',
                    str(opts.report.parent/'r74-display-capture')])
        if label=='gpu' and opts.window:
            run('native-window',['cargo','run',*manifest,'--locked','--features','window','--example','viewer'],{'TRIA_VIEWER_FRAMES':'3'})
    print('Passed',len(results['checks']),'gates')

if __name__=='__main__':
    main()
