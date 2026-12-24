"""Real Cargo negative control: previously omitted standalone workspaces cannot pass."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from dependency_inventory import WORKSPACES, REGISTRY


class ColdCargoControl(unittest.TestCase):
    def test_five_real_workspaces_and_missing_standalone_vendor_dependency(self):
        here=Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='tria-offline-control-') as folder:
            root=Path(folder)
            scripts=root/'scripts'
            scripts.mkdir()
            for name in ('verify_offline.py','dependency_inventory.py','verify_bundle.py'):
                shutil.copyfile(here/name,scripts/name)
            (root/'vendor').mkdir()
            (root/'.cargo').mkdir()
            (root/'.cargo/config.toml').write_text('[source.crates-io]\nreplace-with="vendored-sources"\n'
                                                  '[source.vendored-sources]\ndirectory="vendor"\n')
            for i,manifest in enumerate(WORKSPACES.values()):
                workspace=root/Path(manifest).parent
                (workspace/'src').mkdir(parents=True)
                name='tria' if i==0 else 'tria-control-'+str(i)
                (workspace/'Cargo.toml').write_text(f'[package]\nname="{name}"\nversion="0.0.0"\n'
                                                   'edition="2024"\n[workspace]\n[features]\nwebgl=[]\n')
                (workspace/'src/lib.rs').write_text('pub fn sample() -> u32 { 42 }\n#[test]fn sample_test(){assert_eq!(sample(),42);}')
                subprocess.run(['cargo','generate-lockfile','--offline','--manifest-path',str(workspace/'Cargo.toml')],
                               cwd=root,check=True,stdout=subprocess.DEVNULL)
            inherited=root/'preexisting-target'
            env={**os.environ,'CARGO_TARGET_DIR':str(inherited),'CARGO_NET_OFFLINE':'true'}
            report=root/'report.json'
            cmd=[sys.executable,str(scripts/'verify_offline.py'),'--report',str(report)]
            run=subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            self.assertEqual(run.returncode,0,run.stdout)
            passed=json.loads(report.read_text())
            self.assertEqual(passed['status'],'passed')
            self.assertEqual(len(passed['gates']),9)
            self.assertTrue(passed['empty_cargo_home'] and passed['empty_target_dir'])
            self.assertFalse(inherited.exists())
            for label in ('wasm','game'):
                lock=root/Path(WORKSPACES[label]).with_name('Cargo.lock')
                original=lock.read_text()
                lock.write_text(original+'\n[[package]]\nname="tria-synthetic-missing-fixture"\nversion="0.0.1"\n'
                                f'source="{REGISTRY}"\nchecksum="{"0"*64}"\n')
                negative=subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                lock.write_text(original)
                self.assertEqual(negative.returncode,1,negative.stdout)
                denied=json.loads(report.read_text())
                self.assertEqual(denied['status'],'vendor_preflight_failed')
                self.assertEqual(denied['gates'],[])
                self.assertIn('missing 1 (tria-synthetic-missing-fixture-0.0.1)',denied['reason'])


if __name__=='__main__':
    unittest.main()
