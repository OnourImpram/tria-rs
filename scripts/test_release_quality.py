"""Offline tests for attestation, not a substitute for pixel comparisons on a Vulkan adapter."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import zipfile

from parity_evidence import SCENE_LIMITS, parity_evidence
from package import ROOT, expected_shared_relocations, project, tracked
from crate_bundle import (prepare_shared_includes, verify_include_inventory,
                          preflight_shared_includes, stage_project_sources)
from verify_bundle import verify_archive, data_stats, count, manifests, parse_manifest, safe


class OptionalCompressionEvidenceTests(unittest.TestCase):
    def setUp(self):
        from check import compression_capabilities
        self.parse=compression_capabilities
        self.lines=[f'COMPRESSION_CAPABILITY tier={tier} family={family} advertised={"true" if family=="bc7" else "false"} result={"sampled-exact" if family=="bc7" else "fallback-exact"}'
                    for tier in ('full','downlevel') for family in ('bc7','etc2','astc')]

    def test_advertised_samples_and_unadvertised_fallback_are_separate(self):
        result=self.parse('test compression ... '+ '\n'.join(self.lines)+'\nok')
        self.assertEqual((result['sampled_exact'],result['fallback_exact']),(2,4))
        self.assertEqual(len(result['cases']),6)
        self.assertTrue(all(r['result']=='sampled-exact' for r in result['cases'] if r['advertised']))

    def test_missing_duplicate_malformed_and_wrong_outcome_fail(self):
        for lines in (self.lines[:-1],self.lines+[self.lines[0]],
                      [self.lines[0].replace('sampled-exact','fallback-exact')]+self.lines[1:],
                      [self.lines[0].replace('bc7','unknown')]+self.lines[1:],
                      [self.lines[0].replace('advertised=true','advertised=false')]+self.lines[1:]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):self.parse('\n'.join(lines))

    def test_concatenated_or_malformed_extra_marker_cannot_false_pass(self):
        good='\n'.join(self.lines)
        bad=(
            good.replace(self.lines[0],self.lines[0]+' '+self.lines[0],1),
            good+'\nCOMPRESSION_CAPABILITY\ttier=bogus',
            good+'\nCOMPRESSION_CAPABILITY',
            good+'\nBAD_COMPRESSION_CAPABILITY '+self.lines[0].split(' ',1)[1],
            good.replace(self.lines[0],'garbage '+self.lines[0],1),
        )
        for body in bad:
            with self.subTest(body=body), self.assertRaisesRegex(ValueError,'Malformed compression capability evidence'):
                self.parse(body)
        # A genuine libtest nocapture prefix is still accepted.
        self.assertEqual(self.parse('test compressed_texture_gpu ... '+good)['sampled_exact'],2)

    def test_all_optional_unavailable_records_only_fallback(self):
        result=self.parse('\n'.join(line.replace('advertised=true result=sampled-exact','advertised=false result=fallback-exact') for line in self.lines))
        self.assertEqual((result['sampled_exact'],result['fallback_exact']),(0,6))


class R74CaptureQualityRegistrationTests(unittest.TestCase):
    def test_frozen_capture_inputs_and_parser_negatives(self):
        import subprocess
        import sys
        helper = ROOT / "scripts/r74-display-capture"
        for name, digest in {
            "fixture-pins.sha256": "0602e31d6584e5cfddcf1af15287e7ba485fd71bade0d9a5b8e3752f0b6f5fbe",
            "old-actual-joined.json": "cbabe4d9abf2d5a929966db7e4b49b25f506775674940079aea5b9bf47c9253f",
            "verify-r74-display-capture.py": "5c6c3d9e142819a41bdd8686648c61585e05cd974fd4ac6645446c77faa2d5de",
        }.items():
            self.assertEqual(hashlib.sha256((helper / name).read_bytes()).hexdigest(), digest)
        for script, expected in (
            ("verify-quality-inputs.py", "three source/manifest positives, eleven malformed observations rejected"),
            ("verify-r74-display-capture.py", "four positive controls and thirteen malformed observations rejected"),
        ):
            output = subprocess.check_output([sys.executable, "-B", str(helper / script), "--self-test"], text=True)
            self.assertIn(expected, output)
            self.assertIn("No native runtime claim.", output)

    def test_capture_tests_are_moved_only_to_required_vulkan_proof(self):
        import check
        import subprocess
        import sys
        capture_tests = ("r74_display_capture_legacy_host_copy",
                         "r74_display_capture_direct_monitor_and_atomic_rejections")
        for strict in (False, True):
            with self.subTest(strict=strict), tempfile.TemporaryDirectory() as directory:
                report = Path(directory) / "quality.json"
                args = ["check.py", "--group", "gpu", "--adapter", "--window", "--report", str(report)]
                if strict:
                    args.append("--require-vulkan-parity")
                summary = "test result: ok. 1 passed; 0 failed; 0 ignored;\n"
                compression = "\n".join(
                    f"COMPRESSION_CAPABILITY tier={tier} family={family} advertised=false result=fallback-exact"
                    for tier in ("full", "downlevel") for family in ("bc7", "etc2", "astc")
                )
                def fake_run(cmd, **kwargs):
                    return subprocess.CompletedProcess(cmd, 0, stdout=summary + compression + "\n")
                # Registration-only synthetic process receipts; not native/GPU evidence.
                with mock.patch.object(check, "ROOT", Path(directory)), \
                     mock.patch.object(sys, "argv", args), \
                     mock.patch.object(check.subprocess, "check_output", return_value="rustc synthetic"), \
                     mock.patch.object(check.subprocess, "run", side_effect=fake_run), \
                     mock.patch("builtins.print"):
                    check.main()
                checks = json.loads(report.read_text())["checks"]
                names = [row["name"] for row in checks]
                broad = next(row["command"] for row in checks if row["name"] == "adapter-tests")
                skipped = {broad.split()[i + 1] for i, part in enumerate(broad.split()) if part == "--skip"}
                if strict:
                    self.assertTrue({"cpu_and_gpu_draw_the_same_picture", *capture_tests} <= skipped)
                    self.assertEqual(names.count("r74-display-capture-proof"), 1)
                    self.assertLess(names.index("adapter-tests"), names.index("r74-display-capture-proof"))
                    self.assertLess(names.index("r74-display-capture-proof"), names.index("native-window"))
                    selected = next(row["command"] for row in checks if row["name"] == "r74-display-capture-proof")
                    self.assertEqual(selected, "bash scripts/r74-display-capture/run-quality.sh " + str(report.parent / "r74-display-capture"))
                else:
                    self.assertTrue(set(capture_tests).isdisjoint(skipped))
                    self.assertNotIn("r74-display-capture-proof", names)


class TierEvidenceTests(unittest.TestCase):
    sample = ("running 1 test\ntest cpu_and_gpu_draw_the_same_picture ... Vulkan · 1× on llvmpipe\n"
              + "\n".join(f"{name:18} 0.100 {limit:.2f} 0.01 %" for name, limit in SCENE_LIMITS.items())
              + "\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")

    def test_exact_scene_contract(self):
        self.assertEqual(len(SCENE_LIMITS), 31)
        rows = self.sample.splitlines()
        stripped = "\n".join(s for s in rows if " %" not in s or s.split()[0] in {"clay", "aces", "agx"})
        for bad in [stripped, self.sample + "\nclay 0.100 0.30 0.01 %", self.sample.replace("0.30", "9.99", 1),
                    self.sample + "\nunknown 0.100 0.30 0.01 %", self.sample.replace("0.01 %", "200.00 %", 1)]:
            self.assertEqual(parity_evidence(bad, 0)["status"], "failed")

    def test_real_metrics_required(self):
        data = parity_evidence(self.sample, 0)
        self.assertEqual(data["adapter"], "llvmpipe")
        self.assertEqual(data["status"], "passed")
        self.assertEqual(data["scenes"]["agx"]["mean"], 0.1)

    def test_no_false_green(self):
        for needle, replacement in [
            ("Vulkan · 1×", "WebGL2 · GLES"),
            ("Vulkan · 1×", "Vulkan · Tier1"),
            ("1 passed;", "0 passed;"),
            ("agx  ", "wrong  "),
            ("0.100", "0.900"),
            ("0.100", "nan"),
        ]:
            with self.subTest(needle=needle):
                self.assertNotEqual(parity_evidence(self.sample.replace(needle, replacement), 0)["status"], "passed")
        self.assertEqual(parity_evidence("Error: AdapterUnavailable", 101)["status"], "adapter_unavailable")
        self.assertNotEqual(parity_evidence(self.sample, 101)["status"], "passed")
        self.assertNotEqual(parity_evidence(self.sample + "\nNOT RUN: full tier required", 0)["status"], "passed")


class ProjectInventoryTests(unittest.TestCase):
    def test_source_package_retains_checkout_line_endings(self):
        self.assertIn(".gitattributes", {name for name, _ in project()})


class CrateIncludeTests(unittest.TestCase):
    def test_tracked_workspace_shared_include_preflight(self):
        names = {name for name, _ in project()}
        plan = preflight_shared_includes(ROOT, names)
        self.assertEqual(
            plan["shared_destinations"]["crates/tria/fixtures/r61-obj-points/colored.obj"],
            "crates/tria-assets/fixtures/r61-obj-points/colored.obj",
        )
        for name in ("MeshPrimitiveModes.gltf", "buffer.bin"):
            self.assertEqual(
                plan["shared_destinations"]["crates/tria/fixtures/r61-obj-points/" + name],
                "crates/tria-assets/fixtures/r61-obj-points/" + name,
            )

    def test_r61_point_fixture_relocation_is_explicit_and_byte_exact(self):
        canonical = "crates/tria-assets/fixtures/r61-obj-points/colored.obj"
        consumer = "crates/tria/tests/r61_obj_points.rs"
        local = "fixtures/r61-obj-points/colored.obj"
        dest = "crates/tria/" + local
        sibling = "crates/tria-assets/fixtures/r61-obj-points/hexagon.obj"
        # Use the actual checked-in fixture and consumer, not another copy
        # with hand-written include syntax that could drift from the test.
        fixture = {name: (ROOT / name).read_bytes() for name in (canonical, consumer)}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "source"
            stage = Path(directory).resolve() / "stage"
            for name, data in fixture.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            plan = preflight_shared_includes(root, set(fixture))
            self.assertEqual(plan["external_literal_includes"], 1)
            self.assertEqual(plan["shared_destinations"], {dest: canonical})
            self.assertFalse((root / dest).exists())
            occurrences, copies, rewritten = expected_shared_relocations(root, set(fixture))
            self.assertEqual(dict(occurrences), {
                ("tria", "tests/r61_obj_points.rs", canonical, local): 1,
            })
            self.assertEqual(copies["tria"], {local: root / canonical})
            expected = fixture[consumer].replace(
                b'../../tria-assets/fixtures/r61-obj-points/colored.obj',
                b'../fixtures/r61-obj-points/colored.obj',
            )
            self.assertNotEqual(expected, fixture[consumer])
            self.assertEqual(rewritten["tria"]["tests/r61_obj_points.rs"], expected)
            stage_project_sources([(name, root / name) for name in fixture], stage)
            crate = stage / "crates/tria"
            self.assertEqual(prepare_shared_includes(stage, crate), [{
                "file": "tests/r61_obj_points.rs", "source": canonical, "local": local,
            }])
            self.assertEqual((stage / consumer).read_bytes(), expected)
            self.assertEqual((stage / dest).read_bytes(), fixture[canonical])
            self.assertEqual((root / consumer).read_bytes(), fixture[consumer])
            self.assertFalse((root / dest).exists())
            verify_include_inventory(crate)
            (stage / dest).unlink()
            with self.assertRaisesRegex(ValueError, "missing or nonlocal"):
                verify_include_inventory(crate)

            # The neighboring hexagon is used by the asset crate itself,
            # not an approved cross-crate source. No directory-wide waiver.
            (root / sibling).write_bytes((ROOT / sibling).read_bytes())
            (root / consumer).write_bytes(fixture[consumer].replace(
                b'r61-obj-points/colored.obj', b'r61-obj-points/hexagon.obj',
            ))
            names = set(fixture) | {sibling}
            with self.assertRaisesRegex(ValueError, "undeclared shared include: " + sibling):
                preflight_shared_includes(root, names)
            with self.assertRaisesRegex(ValueError, "Undeclared shared include: " + sibling):
                expected_shared_relocations(root, names)
            self.assertFalse((root / dest).exists())

    def test_r62_obj_writer_standard_fixture_relocation_is_explicit_and_byte_exact(self):
        consumer = "crates/tria/tests/r62_obj_raw_export.rs"
        local_consumer = "tests/r62_obj_raw_export.rs"
        shared = "crates/tria-assets/fixtures/r61-obj-points/"
        mappings = {shared + name: "fixtures/r61-obj-points/" + name
                    for name in ("MeshPrimitiveModes.gltf", "buffer.bin")}
        sibling = shared + "hexagon.obj"
        fixture = {name: (ROOT / name).read_bytes() for name in [consumer, *mappings]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "source"
            stage = Path(directory).resolve() / "stage"
            for name, data in fixture.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            expected_destinations = {"crates/tria/" + local: canonical
                                     for canonical, local in mappings.items()}
            plan = preflight_shared_includes(root, set(fixture))
            self.assertEqual(plan["external_literal_includes"], 2)
            self.assertEqual(plan["shared_destinations"], expected_destinations)
            occurrences, copies, rewritten = expected_shared_relocations(root, set(fixture))
            self.assertEqual(dict(occurrences), {
                ("tria", local_consumer, canonical, local): 1
                for canonical, local in mappings.items()
            })
            self.assertEqual(dict(copies), {
                "tria": {local: root / canonical for canonical, local in mappings.items()},
            })
            expected = fixture[consumer]
            for canonical, local in mappings.items():
                original = ("../../" + canonical.removeprefix("crates/")).encode()
                replacement = ("../" + local).encode()
                self.assertEqual(expected.count(original), 1)
                expected = expected.replace(original, replacement)
            self.assertEqual(dict(rewritten), {"tria": {local_consumer: expected}})
            stage_project_sources([(name, root / name) for name in fixture], stage)
            crate = stage / "crates/tria"
            self.assertEqual(prepare_shared_includes(stage, crate), [
                {"file": local_consumer, "source": canonical, "local": local}
                for canonical, local in mappings.items()
            ])
            self.assertEqual((stage / consumer).read_bytes(), expected)
            self.assertEqual((root / consumer).read_bytes(), fixture[consumer])
            verify_include_inventory(crate)
            for dest, canonical in expected_destinations.items():
                with self.subTest(dest=dest):
                    self.assertFalse((root / dest).exists())
                    staged = stage / dest
                    self.assertEqual(staged.read_bytes(), fixture[canonical])
                    self.assertEqual((root / canonical).read_bytes(), fixture[canonical])
                    staged.unlink()
                    with self.assertRaisesRegex(ValueError, "missing or nonlocal"):
                        verify_include_inventory(crate)
                    staged.write_bytes(fixture[canonical])
                    verify_include_inventory(crate)

            # A different fixture in the same directory is still not an
            # approved cross-crate include.
            (root / sibling).write_bytes((ROOT / sibling).read_bytes())
            (root / consumer).write_bytes(fixture[consumer].replace(
                b"r61-obj-points/MeshPrimitiveModes.gltf", b"r61-obj-points/hexagon.obj",
            ))
            names = set(fixture) | {sibling}
            with self.assertRaisesRegex(ValueError, "undeclared shared include: " + sibling):
                preflight_shared_includes(root, names)
            with self.assertRaisesRegex(ValueError, "Undeclared shared include: " + sibling):
                expected_shared_relocations(root, names)
            for dest in expected_destinations:
                self.assertFalse((root / dest).exists())

    def test_doctest_and_shared_fixture_rewrites(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            crate = stage / "crates/tria"
            (crate / "src").mkdir(parents=True)
            (stage / "AGENTS.md").write_bytes(b"# guide")
            shared = stage / "crates/tria-assets/fixtures/ribbon.glb"
            shared.parent.mkdir(parents=True)
            shared.write_bytes(b"original fixture")
            shape_keys = shared.parent / "blender_shape_keys.glb"
            shape_keys.write_bytes(b"synthetic named shape keys")
            source = crate / "src/lib.rs"
            source.write_text('include_str!("../../../AGENTS.md");\n'
                              'include_bytes!("../../tria-assets/fixtures/ribbon.glb");\n'
                              'include_bytes!("../../tria-assets/fixtures/blender_shape_keys.glb");\n')
            self.assertEqual(len(prepare_shared_includes(stage, crate)), 3)
            self.assertIn('include_str!("../AGENTS.md")', source.read_text())
            self.assertIn('include_bytes!("../fixtures/ribbon.glb")', source.read_text())
            self.assertEqual((crate/"fixtures/ribbon.glb").read_bytes(), shared.read_bytes())
            self.assertEqual((crate/"fixtures/blender_shape_keys.glb").read_bytes(), shape_keys.read_bytes())
            verify_include_inventory(crate)
            (crate/"fixtures/ribbon.glb").unlink()
            with self.assertRaisesRegex(ValueError, "missing or nonlocal"):
                verify_include_inventory(crate)


    def test_explicit_shared_path_module_is_copied_only_into_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()/"source"
            stage=Path(directory).resolve()/"stage"
            canonical="crates/tria-render/tests/support/r28_point_shadow_seam.rs"
            consumer="crates/tria-wgpu/tests/r28_point_shadow_seam_gpu.rs"
            dest="crates/tria-wgpu/tests/support/r28_point_shadow_seam.rs"
            fixture={canonical:b"//! shared module\npub fn helper() {}\n",
                     consumer:b'#[path = "../../tria-render/tests/support/r28_point_shadow_seam.rs"]\nmod seam;\n'
                              b'#[path = "local.rs"]\nmod local;\n',
                     "crates/tria-wgpu/tests/local.rs":b"pub fn local() {}\n"}
            for name,data in fixture.items():
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
            plan=preflight_shared_includes(root,set(fixture))
            self.assertEqual(plan['shared_destinations'],{dest:canonical})
            self.assertFalse((root/dest).exists())
            stage_project_sources([(name,root/name) for name in fixture],stage)
            crate=stage/'crates/tria-wgpu'
            self.assertEqual(prepare_shared_includes(stage,crate),[
                {'file':'tests/r28_point_shadow_seam_gpu.rs','source':canonical,
                 'local':'tests/support/r28_point_shadow_seam.rs'}])
            self.assertIn('#[path = "support/r28_point_shadow_seam.rs"]',(stage/consumer).read_text())
            self.assertIn('#[path = "local.rs"]',(stage/consumer).read_text())
            self.assertEqual((stage/dest).read_bytes(),fixture[canonical])
            self.assertEqual((root/consumer).read_bytes(),fixture[consumer])
            self.assertFalse((root/dest).exists())
            verify_include_inventory(crate)
            (stage/dest).unlink()
            with self.assertRaisesRegex(ValueError,'missing or nonlocal'):
                verify_include_inventory(crate)
            (stage/consumer).write_bytes(fixture[consumer])
            with self.assertRaisesRegex(ValueError,'missing or nonlocal'):
                verify_include_inventory(crate)

    def test_raw_mask_shared_module_is_relocated_only_in_gpu_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()/"source"
            stage=Path(directory).resolve()/"stage"
            canonical="crates/tria-render/tests/support/r29_raw_mask.rs"
            cpu="crates/tria-render/tests/r29_raw_mask.rs"
            gpu="crates/tria-wgpu/tests/r29_raw_mask_gpu.rs"
            segment="crates/tria-wgpu/tests/r29_raw_mask_segments_gpu.rs"
            dest="crates/tria-wgpu/tests/support/r29_raw_mask.rs"
            fixture={canonical:b"//! raw mask fixture\n pub fn helper() {}\n",
                     cpu:b'#[path = "support/r29_raw_mask.rs"]\nmod raw_mask;\n',
                     gpu:b'#[path = "../../tria-render/tests/support/r29_raw_mask.rs"]\nmod raw_mask;\n',
                     segment:b"pub fn independent_segments() {}\n"}
            for name,data in fixture.items():
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
            plan=preflight_shared_includes(root,set(fixture))
            self.assertEqual(plan['local_literal_includes'],1)
            self.assertEqual(plan['external_literal_includes'],1)
            self.assertEqual(plan['shared_destinations'],{dest:canonical})
            self.assertFalse((root/dest).exists())
            stage_project_sources([(name,root/name) for name in fixture],stage)
            crate=stage/'crates/tria-wgpu'
            self.assertEqual(prepare_shared_includes(stage,crate),[
                {'file':'tests/r29_raw_mask_gpu.rs','source':canonical,
                 'local':'tests/support/r29_raw_mask.rs'}])
            self.assertIn('#[path = "support/r29_raw_mask.rs"]',(stage/gpu).read_text())
            self.assertEqual((stage/dest).read_bytes(),fixture[canonical])
            self.assertEqual((stage/cpu).read_bytes(),fixture[cpu])
            self.assertEqual((stage/segment).read_bytes(),fixture[segment])
            for name,data in fixture.items():
                self.assertEqual((root/name).read_bytes(),data)
            self.assertFalse((root/dest).exists())
            verify_include_inventory(crate)
            (stage/dest).unlink()
            with self.assertRaisesRegex(ValueError,'missing or nonlocal'):
                verify_include_inventory(crate)

    def test_raw_mask_shared_module_rejects_untracked_unknown_and_conflicting_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            canonical="crates/tria-render/tests/support/r29_raw_mask.rs"
            consumer="crates/tria-wgpu/tests/r29_raw_mask_gpu.rs"
            dest="crates/tria-wgpu/tests/support/r29_raw_mask.rs"
            unknown="crates/tria-render/tests/support/r29_raw_mask_unknown.rs"
            fixture={canonical:b"pub fn helper() {}\n",
                     consumer:b'#[path = "../../tria-render/tests/support/r29_raw_mask.rs"] mod raw_mask;\n'}
            for name,data in fixture.items():
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
            with self.assertRaisesRegex(ValueError,'Untracked or missing build input: '+canonical):
                preflight_shared_includes(root,{consumer})
            self.assertFalse((root/dest).exists())
            (root/unknown).write_text("pub fn unknown() {}\n")
            unknown_consumer=fixture[consumer].replace(b'r29_raw_mask.rs',b'r29_raw_mask_unknown.rs')
            (root/consumer).write_bytes(unknown_consumer)
            with self.assertRaisesRegex(ValueError,'undeclared shared include: '+unknown):
                preflight_shared_includes(root,{canonical,consumer,unknown})
            self.assertEqual((root/consumer).read_bytes(),unknown_consumer)
            self.assertFalse((root/dest).exists())
            (root/consumer).write_bytes(fixture[consumer])
            (root/dest).parent.mkdir(parents=True,exist_ok=True)
            (root/dest).write_bytes(b"conflicting independent source\n")
            with self.assertRaisesRegex(ValueError,'conflicting shared include destination: '+dest):
                preflight_shared_includes(root,{canonical,consumer,dest})
            self.assertEqual((root/dest).read_bytes(),b"conflicting independent source\n")
            self.assertEqual((root/consumer).read_bytes(),fixture[consumer])
            self.assertEqual((root/canonical).read_bytes(),fixture[canonical])

    def test_external_path_modules_reject_unmapped_conflict_and_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            canonical="crates/tria-render/tests/support/r28_point_shadow_seam.rs"
            dest="crates/tria-wgpu/tests/support/r28_point_shadow_seam.rs"
            consumer="crates/tria-wgpu/tests/example.rs"
            unknown="crates/tria-render/tests/support/unapproved.rs"
            fixture={canonical:b"pub fn helper() {}\n",dest:b"conflicting copy\n",unknown:b"pub fn other() {}\n",
                     "AGENTS.md":b"not a Rust module\n",
                     consumer:b'#[path = "../../tria-render/tests/support/r28_point_shadow_seam.rs"] mod seam;\n'
                              b'#[path = "../../tria-render/tests/support/unapproved.rs"] mod unknown;\n'
                              b'#[path = "../../../AGENTS.md"] mod not_rust;\n'
                              b'#[path = "absent.rs"] mod absent;\n'}
            for name,data in fixture.items():
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
            with self.assertRaises(ValueError) as caught:
                preflight_shared_includes(root,set(fixture))
            message=str(caught.exception)
            self.assertIn('undeclared shared include: '+unknown,message)
            self.assertIn('conflicting shared include destination: '+dest,message)
            self.assertIn('external #[path] must map a Rust module: AGENTS.md',message)
            self.assertIn('Untracked or missing build input: crates/tria-wgpu/tests/absent.rs',message)
            self.assertEqual((root/dest).read_bytes(),fixture[dest])
            self.assertEqual((root/consumer).read_bytes(),fixture[consumer])

    def test_canonical_cli_schema_and_guide_are_staged_and_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()/'source'
            stage=Path(directory).resolve()/'stage'
            fixture={'AGENTS.md':b'# canonical guide\n','docs/scene.schema.json':b'{"canonical":true}\n',
                     'crates/tria/tests/cli.rs':b'include_str!("../../../docs/scene.schema.json");\n'
                                                 b'include_str!("../../../AGENTS.md");\n'}
            for name,data in fixture.items():
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
            plan=preflight_shared_includes(root,set(fixture))
            self.assertEqual(plan['external_literal_includes'],2)
            self.assertEqual(plan['shared_destinations'],{
                'crates/tria/AGENTS.md':'AGENTS.md',
                'crates/tria/fixtures/scene.schema.json':'docs/scene.schema.json'})
            # Preflight did not create staged copies inside real source.
            self.assertFalse((root/'crates/tria/AGENTS.md').exists())
            stage_project_sources([(name,root/name) for name in fixture],stage)
            crate=stage/'crates/tria'
            self.assertEqual(len(prepare_shared_includes(stage,crate)),2)
            rewritten=(crate/'tests/cli.rs').read_text()
            self.assertIn('include_str!("../fixtures/scene.schema.json")',rewritten)
            self.assertIn('include_str!("../AGENTS.md")',rewritten)
            self.assertEqual((crate/'fixtures/scene.schema.json').read_bytes(),fixture['docs/scene.schema.json'])
            self.assertEqual((crate/'AGENTS.md').read_bytes(),fixture['AGENTS.md'])
            self.assertEqual((root/'crates/tria/tests/cli.rs').read_bytes(),fixture['crates/tria/tests/cli.rs'])
            verify_include_inventory(crate)
            for local in ('fixtures/scene.schema.json','AGENTS.md'):
                target=crate/local
                data=target.read_bytes()
                target.unlink()
                with self.assertRaisesRegex(ValueError,'missing or nonlocal'):
                    verify_include_inventory(crate)
                target.write_bytes(data)

    def test_preflight_reports_all_missing_untracked_and_conflicting_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            tracked={
                'AGENTS.md':b'canonical',
                'crates/tria/AGENTS.md':b'conflicting old copy',
                'unknown-a.bin':b'unknown',
                'unknown-b.bin':b'unknown',
                'crates/tria/src/lib.rs':(
                    b'include_bytes!("../../../unknown-a.bin");\n'
                    b'include_bytes!("../../../unknown-b.bin");\n'
                    b'include_bytes!("../../../missing.bin");\n'
                    b'include_bytes!("untracked.bin");\n'
                    b'include_str!("../../../AGENTS.md");\n'
                    b'include_str!(concat!("unresolved"));\n')}
            for name,data in tracked.items():
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
            (root/'crates/tria/src/untracked.bin').write_bytes(b'there but not tracked')
            with self.assertRaises(ValueError) as caught:
                preflight_shared_includes(root,set(tracked))
            message=str(caught.exception)
            for failure in ('undeclared shared include: unknown-a.bin','undeclared shared include: unknown-b.bin',
                            'Untracked or missing build input: missing.bin',
                            'Untracked or missing build input: crates/tria/src/untracked.bin',
                            'conflicting shared include destination: crates/tria/AGENTS.md',
                            'unsupported nonliteral include'):
                self.assertIn(failure,message)
            self.assertEqual((root/'crates/tria/src/lib.rs').read_bytes(),tracked['crates/tria/src/lib.rs'])
            self.assertEqual((root/'crates/tria/AGENTS.md').read_bytes(),tracked['crates/tria/AGENTS.md'])

    def test_noncanonical_staging_paths(self):
        # A portable lexical alias reproduces macOS /var -> /private/var and
        # Windows short-name temp roots without needing symlink privileges.
        with tempfile.TemporaryDirectory() as directory:
            real = Path(directory).resolve()
            stage = real / ".." / real.name
            crate = stage / "crates/tria"
            (crate / "src").mkdir(parents=True)
            (stage / "AGENTS.md").write_text("canonical guide")
            source = crate / "src/lib.rs"
            source.write_text('include_str!("../../../AGENTS.md");')
            self.assertEqual(len(prepare_shared_includes(stage, crate)), 1)
            self.assertIn('include_str!("../AGENTS.md")', source.read_text())
            verify_include_inventory(crate)

    def test_unknown_external_include_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            crate = stage / "crates/tria"
            (crate / "src").mkdir(parents=True)
            (crate / "src/lib.rs").write_text('include_bytes!("../../../unapproved");')
            with self.assertRaisesRegex(ValueError, "undeclared shared include"):
                prepare_shared_includes(stage, crate)


class ArchiveTests(unittest.TestCase):
    def archive(self, bad=False, extra=None, duplicate=False, metadata=None, missing=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "out.zip"
        data = {"src/x.rs": b"fn main(){}\n"}
        meta = dict(project_files=1, project_bytes=12, rust_files=1, rust_bytes=12, rust_lines=1,
                    vendor_files=0, vendor_bytes=0)
        if metadata:
            meta.update(metadata)
        data["BUNDLE.json"] = json.dumps(meta).encode()
        hashes = b"".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n".encode() for k, v in sorted(data.items()))
        data["SHA256SUMS"] = hashes + (hashes if duplicate else b"")
        if bad:
            data["src/x.rs"] += b"!"
        if extra:
            data[extra] = b"unexpected"
        if missing:
            del data[missing]
        with zipfile.ZipFile(path, "w") as out:
            for k, v in data.items():
                out.writestr("tria-rs/" + k, v)
        return path

    def raw_archive(self, entries):
        # Intentionally bypass the production name generator so invalid
        # inventories are nevertheless correctly checksummed negative controls.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'out.zip'
        data = dict(entries)
        meta = data_stats()
        for name, blob in data.items():
            count(meta, name, blob)
        data['BUNDLE.json'] = json.dumps(meta).encode()
        data['SHA256SUMS'] = ''.join(f'{hashlib.sha256(v).hexdigest()}  {k}\n'
                                     for k,v in sorted(data.items())).encode()
        with zipfile.ZipFile(path, 'w') as out:
            for name, blob in data.items():
                out.writestr('tria-rs/'+name, blob)
        return path

    def test_valid(self):
        self.assertEqual(verify_archive(self.archive()), 2)

    def test_file_and_parent_conflict_rejected_even_with_valid_hashes(self):
        path=self.raw_archive({'docs/example':b'file','docs/example/child.txt':b'child'})
        with self.assertRaisesRegex(ValueError,'File/directory path conflict'):
            verify_archive(path)
        # The manifest parser is also used by extracted-source repacking.
        with zipfile.ZipFile(path) as archive:
            with self.assertRaisesRegex(ValueError,'File/directory path conflict'):
                parse_manifest(archive.read('tria-rs/SHA256SUMS'))
        with self.assertRaisesRegex(ValueError,'File/directory path conflict'):
            manifests({'docs/example','docs/example/child.txt'},lambda _:b'data')

    def test_case_and_unicode_collisions_at_every_path_component(self):
        for names in (('docs/Guide.txt','docs/guide.txt'),
                      ('Docs/a.txt','docs/b.txt'),
                      ('docs/café.txt','docs/cafe\u0301.txt'),
                      ('docs/CAFÉ/a.txt','docs/cafe\u0301/b.txt'),
                      ('sha256sums','docs/a.txt')):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError,'path collision'):
                verify_archive(self.raw_archive(dict.fromkeys(names,b'x')))

    def test_nonportable_windows_paths_are_not_silently_renamed(self):
        for name in ('docs/a?.txt','docs/a*.txt','docs/a<.txt','docs/a>.txt',
                     'docs/a|.txt','docs/a".txt','docs/a.txt. ','docs/dir./x.txt',
                     'docs/dir /x.txt','docs/CON.txt','docs/aux/x.txt','NUL',
                     'docs/COM¹.txt','docs/lpt9.txt','docs/CONOUT$'):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    safe(name)
                with self.assertRaises(ValueError):
                    verify_archive(self.raw_archive({name:b'x'}))

    def test_ordinary_unicode_is_not_rejected_or_renamed(self):
        entries={'docs/Çalışma.md':b'Turkish','docs/Ελληνικά.txt':b'Greek',
                 'docs/子目录/é.txt':b'Unicode','docs/two words.txt':b'spaces'}
        archive=self.raw_archive(entries)
        self.assertEqual(verify_archive(archive),len(entries)+1)
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(archive) as zip:
            zip.extractall(directory)
            for name,blob in entries.items():
                self.assertEqual((Path(directory)/'tria-rs'/name).read_bytes(),blob)
        # A Unicode line separator is a legal filename character; manifest
        # records split on actual LF/CRLF, not Python's broader splitlines().
        name='docs/paragraph\u2028break.txt'
        self.assertEqual(parse_manifest(f'{"0"*64}  {name}\n'.encode()),{name:'0'*64})

    def test_tracked_inventory_rejects_aliases_before_packaging(self):
        # Use real Git --stage record syntax without depending on whether
        # the test filesystem can store case-distinct directory names.
        rows=b'100644 '+b'0'*40+b' 0\tDocs/a.txt\0'+b'100644 '+b'1'*40+b' 0\tdocs/b.txt\0'
        with mock.patch('package.subprocess.check_output',return_value=rows):
            with self.assertRaisesRegex(ValueError,'path collision'):
                tracked(Path.cwd())

    def test_no_partial_or_ambiguous_verification(self):
        for opts in [{"bad": True}, {"extra": "new.txt"}, {"extra": "../outside"},
                     {"duplicate": True}, {"metadata": {"project_files": 10}}, {"missing": "src/x.rs"}]:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                verify_archive(self.archive(**opts))


if __name__ == "__main__":
    unittest.main()
