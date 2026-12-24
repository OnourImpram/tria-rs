"""Compact log controls, independent of a GPU or Windows host."""
import tempfile
from pathlib import Path
import unittest
from native_readback_evidence import readback_evidence,read_log

# Exact harness syntax and backend diagnostic from R9 Windows hosted run.
DX12='\x1b[31;1mGPU test adapter AdapterInfo { name: "Microsoft Basic Render Driver", vendor: 5140, device: 140, device_type: Cpu, driver: "10.0.26100.33648", driver_info: "", backend: Dx12 }\x1b[0m'
GOOD='\r\n'.join(('running 11 tests',DX12,
    'test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 123.19s'))

class NativeReadbackEvidenceTests(unittest.TestCase):
    def test_positive_actual_harness_shape(self):
        result=readback_evidence(GOOD,'Dx12')
        self.assertEqual(result['status'],'passed')
        self.assertEqual(result['passed'],11)
        self.assertEqual(result['observed_backends'],['Dx12'])

    def test_successful_cargo_summary_with_skips_or_no_selection_fails(self):
        for report in (
            GOOD+'\nNOT RUN: TAA, SSR and volumetric fog of Tier 0',
            GOOD.replace('running 11 tests','running 0 tests').replace('11 passed','0 passed'),
            GOOD.replace('11 passed; 0 failed; 0 ignored','10 passed; 0 failed; 1 ignored'),
            GOOD.replace('11 passed; 0 failed','10 passed; 1 failed'),
            GOOD.replace('0 filtered out','2 filtered out'),
            GOOD.split('test result:')[0],
            GOOD+'\n'+GOOD,
        ):
            with self.subTest(report=report):
                self.assertEqual(readback_evidence(report,'Dx12')['status'],'failed')

    def test_wrong_or_missing_actual_backend_fails(self):
        for report in (GOOD.replace('backend: Dx12','backend: Vulkan'),
                       GOOD.replace(DX12,''),
                       GOOD+'\n'+DX12.replace('backend: Dx12','backend: Gl')):
            with self.subTest(report=report):
                self.assertEqual(readback_evidence(report,'Dx12')['status'],'failed')

    def test_windows_bom_ansi_and_crlf(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'readback.log'
            for encoding in ('utf-16','utf-8-sig','utf-8'):
                path.write_bytes(GOOD.encode(encoding))
                self.assertEqual(readback_evidence(read_log(path),'Dx12')['status'],'passed')

if __name__=='__main__':
    unittest.main()
