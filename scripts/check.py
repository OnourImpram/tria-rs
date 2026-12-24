#!/usr/bin/env python3
"""Run project gates. Saves machine-readable results and includes ignored GPU tests on request."""
import argparse,json,os,platform,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WASM='wasm32-unknown-unknown'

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
        results['checks'].append(row)
        opts.report.parent.mkdir(parents=True,exist_ok=True)
        opts.report.write_text(json.dumps(results,indent=2)+'\n',encoding='utf8')
        if r.returncode:
            print(r.stdout)
            raise SystemExit(r.returncode)
        if row.get('skipped_capabilities'):
            raise SystemExit('Required adapter tests skipped: '+str(row['skipped_capabilities']))
        if name.endswith('-tests') and not row.get('passed'):
            raise SystemExit('No successful tests in '+name)
    if opts.group in ('core','all'):
        run('structure',[sys.executable,'scripts/validate_workspace.py'])
    for label,path in [('core','Cargo.toml'),('gpu','crates/tria-wgpu/Cargo.toml'),('wasm','crates/tria-wasm/Cargo.toml'),('studio','apps/studio/Cargo.toml'),('game','apps/showcase-game/Cargo.toml')]:
        if opts.group not in ('all',label):continue
        manifest=['--manifest-path',path]
        common=manifest+['--locked','--workspace','--all-features']
        run(label+'-format',['cargo','fmt',*manifest,'--all','--','--check'])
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
            harness=['--ignored','--test-threads=1']
            if opts.require_vulkan_parity:
                # Capture the strict parity comparison separately, not twice.
                run('tier0-vulkan-parity',[sys.executable,'scripts/parity_evidence.py','--out',str(opts.report.parent/'parity-vulkan')])
                harness+=['--skip','cpu_and_gpu_draw_the_same_picture']
            run('adapter-tests',['cargo','test',*common,'--tests','--',*harness])
        if label=='gpu' and opts.window:
            run('native-window',['cargo','run',*manifest,'--locked','--features','window','--example','viewer'],{'TRIA_VIEWER_FRAMES':'3'})
    print('Passed',len(results['checks']),'gates')

if __name__=='__main__':
    main()
