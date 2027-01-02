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


class WindowsFormatCoverageTests(unittest.TestCase):
    """Pure coverage and fail-closed tests; no Rust runtime claim."""
    def fixture(self, root):
        # Initial workspace has two actual members; a path dependency belongs
        # to a separate workspace containing another member. Cargo fmt --all
        # recursively includes every member of each reached local workspace.
        def file(name):
            path=root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text("",encoding="utf8")
            return str(path)
        file("Cargo.toml")
        file("dep-root/Cargo.toml")
        def package(name, folder, targets, dependencies=()):
            return {"id":name,"name":name,"source":None,"manifest_path":file(folder+"/Cargo.toml"),
                    "targets":[{"name":str(i),"kind":["test" if i else "lib"],"edition":"2024","src_path":file(folder+"/"+target)}
                               for i,target in enumerate(targets)],
                    "dependencies":[{"name":target,"path":str(root/folder2),"source":None,"kind":kind,"optional":optional,"target":cfg}
                                    for target,folder2,kind,optional,cfg in dependencies]+[{"name":"registry","source":"registry+https://example.invalid","path":None}]}
        app=package("app","app",["src/lib.rs","tests/one.rs","examples/show.rs","benches/bench.rs","build.rs"],
                    [("dep","dep-root/dep",None,True,"cfg(windows)"),("devdep","dep-root/dep","dev",False,None)])
        helper=package("helper","helper",["src/main.rs"],[("dep","dep-root/dep","build",False,None)])
        dep=package("dep","dep-root/dep",["src/lib.rs","src/bin/tool.rs","tests/nested/main.rs"],[("helper","helper","dev",False,None)])
        sibling=package("unrelated","dep-root/unrelated",["src/lib.rs"])
        def metadata(*packages, workspace):
            return {"packages":list(packages),"workspace_members":[p["id"] for p in packages],"workspace_root":str(root/workspace),"resolve":None,"version":1}
        return metadata(app,helper,workspace="."),metadata(dep,sibling,workspace="dep-root")

    def test_exact_workspace_path_dependency_coverage_and_argument_bound(self):
        import check
        import subprocess
        with tempfile.TemporaryDirectory(prefix="fmt with spaces ") as folder:
            root=Path(folder).resolve()
            first,second=self.fixture(root)
            calls=[]
            def metadata(cmd, **kwargs):
                self.assertEqual(cmd[:5],["cargo","metadata","--format-version","1","--no-deps"])
                self.assertIn("--locked",cmd)
                self.assertEqual(kwargs["cwd"],root)
                manifest=Path(cmd[cmd.index("--manifest-path")+1]).resolve()
                calls.append(manifest)
                return json.dumps(first if manifest==root/"Cargo.toml" else second).encode()
            with mock.patch.object(check.subprocess,"check_output",side_effect=metadata):
                plan=check.windows_format_plan(root,root/"Cargo.toml")
            self.assertEqual(calls,[root/"Cargo.toml",root/"dep-root/dep/Cargo.toml"])
            self.assertEqual([p["package"] for p in plan],["app","dep","helper","unrelated"])
            self.assertEqual(sum(len(p["targets"]) for p in plan),10)
            for pkg in plan:
                self.assertEqual(pkg["command"], ["cargo","fmt","--manifest-path",str(root/pkg["manifest"]),"--package",pkg["package"],"--","--check"])
                self.assertNotIn("--all",pkg["command"])
                self.assertLessEqual(pkg["estimated_utf16_upper_bound"],32767)
            arguments=["rustfmt",r"C:\with space\😀.rs","C:\\end\\"]
            self.assertEqual(check.windows_command_units(arguments),len(subprocess.list2cmdline(arguments).encode("utf-16-le"))//2+1)

    def test_missing_metadata_outside_dependency_and_overlong_package_fail_closed(self):
        import check
        import copy
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve();first,second=self.fixture(root)
            cases=[]
            x=copy.deepcopy(first);x["workspace_members"].append("not-present");cases.append(x)
            x=copy.deepcopy(first);x["packages"][0]["targets"]=[];cases.append(x)
            x=copy.deepcopy(first);x["packages"][0]["dependencies"][0]["path"]=str(root.parent/"outside");cases.append(x)
            x=copy.deepcopy(first);x["packages"][0]["targets"][0]["src_path"]=str(root/"missing.rs");cases.append(x)
            for bad in cases:
                with self.subTest(bad=bad),mock.patch.object(check.subprocess,"check_output",return_value=json.dumps(bad).encode()):
                    with self.assertRaises(ValueError):check.windows_format_plan(root,root/"Cargo.toml")
            with mock.patch.object(check.subprocess,"check_output",side_effect=[json.dumps(first).encode(),json.dumps(second).encode()]),mock.patch.object(check,"windows_command_units",return_value=32768):
                with self.assertRaises(ValueError):check.windows_format_plan(root,root/"Cargo.toml")

    def test_checked_in_target_roots_model_and_individual_bounds(self):
        import check
        import tomllib
        from pathlib import PureWindowsPath
        # Independent source model for the present workspace's conventional
        # Cargo target roots, including examples, integration tests and benches.
        # Actual hosted metadata is still the source of the executed plan.
        groups={}
        host=PureWindowsPath(r"D:\a\tria-rs\tria-rs")
        for manifest in sorted((ROOT/"crates").glob("*/Cargo.toml")):
            folder=manifest.parent
            data=tomllib.loads(manifest.read_text(encoding="utf8"))
            roots={x for x in (folder/"src/lib.rs",folder/"src/main.rs",folder/"build.rs") if x.is_file()}
            for section in ("src/bin","examples","tests","benches"):
                roots.update((folder/section).glob("*.rs"))
                roots.update((folder/section).glob("*/main.rs"))
            for key in ("lib","bin","example","test","bench"):
                entries=data.get(key,[])
                if isinstance(entries,dict):entries=[entries]
                for entry in entries:
                    if "path" in entry:roots.add(folder/entry["path"])
            self.assertTrue(roots)
            labels=[str(host/PureWindowsPath(x.relative_to(ROOT).as_posix())) for x in sorted(roots)]
            groups[data["package"]["name"]]=labels
        # The currently checked-in WASM --all closure reaches all CPU crates
        # and the optional target-specific GPU workspace. Check the actual
        # source-derived roots, not a synthetic list of truncated file names.
        self.assertIn("tria-wasm",groups);self.assertIn("tria-wgpu",groups)
        paths=[path for group in groups.values() for path in group]
        self.assertGreater(len(paths),len(groups))
        # The historical actual Windows overflow is recorded separately. Do
        # not require the repository to remain oversized forever: keep the
        # current per-package model dynamic and the aggregate stress synthetic.
        self.assertTrue(all(check.windows_command_units(["rustfmt","--edition","2024","--check",*group])+8*len(group)+2048<=32767 for group in groups.values()))
        synthetic=[str(host/"crates"/("package-"+str(i%8))/"tests"/("synthetic-format-target-"+str(i)+".rs")) for i in range(800)]
        prefix=["rustfmt","--edition","2024","--check"]
        self.assertGreater(check.windows_command_units([*prefix,*synthetic]),32767)
        self.assertTrue(all(check.windows_command_units([*prefix,*synthetic[i:i+100]])+8*len(synthetic[i:i+100])+2048<=32767 for i in range(0,len(synthetic),100)))

    def test_real_main_dispatch_and_single_aggregate_report(self):
        import check
        import subprocess
        import sys
        plan=[{"package":p,"command":["cargo","fmt","--manifest-path",p+"/Cargo.toml","--package",p,"--","--check"],
               "manifest":p+"/Cargo.toml","targets":[p+"/src/lib.rs"],"estimated_utf16_upper_bound":100} for p in ("one","two","three")]
        original=["cargo","fmt","--manifest-path","crates/tria-wasm/Cargo.toml","--all","--","--check"]
        for platform,failed in (("Linux",False),("Windows",False),("Windows",True)):
            with self.subTest(platform=platform,failed=failed),tempfile.TemporaryDirectory() as folder:
                root=Path(folder);report=root/"quality.json";calls=[]
                def fake_run(cmd, **kwargs):
                    calls.append(cmd)
                    if failed and cmd==plan[1]["command"]:
                        return subprocess.CompletedProcess(cmd,101,stdout="genuine format difference\n")
                    return subprocess.CompletedProcess(cmd,0,stdout="test result: ok. 1 passed; 0 failed; 0 ignored;\n")
                with mock.patch.object(check,"ROOT",root),mock.patch.object(check.platform,"system",return_value=platform), \
                     mock.patch.object(check,"windows_format_plan",return_value=plan,create=True) as planner, \
                     mock.patch.object(check.subprocess,"check_output",return_value="rustc synthetic"), \
                     mock.patch.object(check.subprocess,"run",side_effect=fake_run), \
                     mock.patch.object(sys,"argv",["check.py","--group","wasm","--report",str(report)]),mock.patch("builtins.print"):
                    if failed:
                        with self.assertRaises(SystemExit) as error:check.main()
                        self.assertEqual(error.exception.code,101)
                    else:check.main()
                rows=json.loads(report.read_text())["checks"]
                self.assertEqual([x["name"] for x in rows].count("wasm-format"),1)
                row=rows[0]
                if platform=="Windows":
                    planner.assert_called_once_with(root,root/"crates/tria-wasm/Cargo.toml")
                    self.assertEqual(row["format_plan"],plan)
                    expected=plan[:2] if failed else plan
                    self.assertEqual(calls[:len(expected)],[p["command"] for p in expected])
                    self.assertEqual([p["command"] for p in row["format_steps"]],[p["command"] for p in expected])
                    self.assertEqual([p["exit"] for p in row["format_steps"]],[0,101] if failed else [0,0,0])
                    self.assertNotIn(original,calls)
                else:
                    planner.assert_not_called()
                    self.assertEqual(calls[0],original)
                    self.assertEqual(row["command"]," ".join(original))
                    self.assertNotIn("format_steps",row)
                self.assertEqual(row["exit"],101 if failed else 0)
                self.assertEqual(len(rows),1 if failed else 5)
                if failed:self.assertEqual(len(calls),2)

    def test_batch_execution_stops_and_preserves_genuine_rustfmt_failure(self):
        import check
        import subprocess
        commands=[{"package":p,"command":["cargo","fmt","--package",p],"manifest":p+"/Cargo.toml","targets":[],"estimated_utf16_upper_bound":100} for p in ("one","two","three")]
        outputs=[subprocess.CompletedProcess(commands[0]["command"],0,stdout="one\n"),subprocess.CompletedProcess(commands[1]["command"],101,stdout="format difference\n")]
        with mock.patch.object(check.subprocess,"run",side_effect=outputs) as runner:
            result,steps=check.run_windows_format_plan(commands,cwd=ROOT,env={})
        self.assertEqual(result.returncode,101)
        self.assertIn("format difference",result.stdout)
        self.assertEqual(runner.call_count,2)
        self.assertEqual([x["exit"] for x in steps],[0,101])
        self.assertEqual([x["package"] for x in steps],["one","two"])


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
                     mock.patch.object(check.platform, "system", return_value="Linux"), \
                     mock.patch.object(sys, "argv", args), \
                     mock.patch.object(check.subprocess, "check_output", return_value="rustc synthetic"), \
                     mock.patch.object(check.subprocess, "run", side_effect=fake_run), \
                     mock.patch("builtins.print"):
                    check.main()
                checks = json.loads(report.read_text())["checks"]
                names = [row["name"] for row in checks]
                broad = next(row["command"] for row in checks if row["name"] == "adapter-tests")
                skipped = {broad.split()[i + 1] for i, part in enumerate(broad.split()) if part == "--skip"}
                # R101 has its own software Vulkan/raw-evidence gate in CI.
                skin_test = "r101_actual_skin_upload_matrix_rows"
                self.assertIn(skin_test, skipped)
                self.assertEqual(broad.split().count(skin_test), 1)
                particle_test = "r102_actual_particle_instance_rows"
                self.assertIn(particle_test, skipped)
                self.assertEqual(broad.split().count(particle_test), 1)
                splat_test = "r103_actual_splat_instance_rows"
                self.assertIn(splat_test, skipped)
                self.assertEqual(broad.split().count(splat_test), 1)
                custom_test = "r104_actual_custom_uniform_slots"
                self.assertIn(custom_test, skipped)
                self.assertEqual(broad.split().count(custom_test), 1)
                morph_test = "r105_actual_morph_weight_uploads"
                self.assertIn(morph_test, skipped)
                self.assertEqual(broad.split().count(morph_test), 1)
                instance_test = "r106_actual_custom_instance_uploads"
                self.assertIn(instance_test, skipped)
                self.assertEqual(broad.split().count(instance_test), 1)
                cell_test = "r107_actual_cluster_cell_uploads"
                r87_test = "r87_actual_cluster_index_upload_reuse"
                self.assertIn(cell_test, skipped)
                self.assertEqual(broad.split().count(cell_test), 1)
                topology_test = "r110_visible_raw_custom_shader_topology_requires_typed_denial"
                sprite_test = "r111_cold_decoded_empty_particle_texture_has_no_residency_or_upload"
                size_test = "r112_nonpositive_particle_size_must_not_render"
                alpha_test = "r113_additive_particle_alpha_preserves_destination"
                caster_test = "r114_offcamera_custom_casters_do_not_upload_unused_resources"
                if strict:
                    self.assertIn(caster_test, skipped)
                    self.assertEqual(broad.split().count(caster_test), 1)
                    self.assertEqual(names.count("r114-custom-caster-residency-proof"), 1)
                    self.assertLess(names.index("r113-additive-particle-alpha-proof"), names.index("r114-custom-caster-residency-proof"))
                    self.assertLess(names.index("r114-custom-caster-residency-proof"), names.index("native-window"))
                    caster = next(row["command"] for row in checks if row["name"] == "r114-custom-caster-residency-proof")
                    self.assertEqual(caster, "bash scripts/r114-custom-caster-residency/run.sh " + str(report.parent / "r114-native-custom-caster-residency"))
                    self.assertIn(alpha_test, skipped)
                    self.assertEqual(broad.split().count(alpha_test), 1)
                    self.assertEqual(names.count("r113-additive-particle-alpha-proof"), 1)
                    self.assertLess(names.index("r112-nonpositive-particle-size-proof"), names.index("r113-additive-particle-alpha-proof"))
                    self.assertLess(names.index("r113-additive-particle-alpha-proof"), names.index("native-window"))
                    alpha = next(row["command"] for row in checks if row["name"] == "r113-additive-particle-alpha-proof")
                    self.assertEqual(alpha, "bash scripts/r113-particle-additive-alpha/run.sh " + str(report.parent / "r113-native-particle-additive-alpha"))
                    self.assertIn(size_test, skipped)
                    self.assertEqual(broad.split().count(size_test), 1)
                    self.assertEqual(names.count("r112-nonpositive-particle-size-proof"), 1)
                    self.assertLess(names.index("r111-empty-particle-texture-proof"), names.index("r112-nonpositive-particle-size-proof"))
                    self.assertLess(names.index("r112-nonpositive-particle-size-proof"), names.index("native-window"))
                    size = next(row["command"] for row in checks if row["name"] == "r112-nonpositive-particle-size-proof")
                    self.assertEqual(size, "bash scripts/r112-nonpositive-particle-size/run.sh " + str(report.parent / "r112-native-nonpositive-particle-size"))
                    self.assertIn(sprite_test, skipped)
                    self.assertEqual(broad.split().count(sprite_test), 1)
                    self.assertEqual(names.count("r111-empty-particle-texture-proof"), 1)
                    self.assertLess(names.index("r110-raw-custom-topology-proof"), names.index("r111-empty-particle-texture-proof"))
                    self.assertLess(names.index("r111-empty-particle-texture-proof"), names.index("native-window"))
                    sprite = next(row["command"] for row in checks if row["name"] == "r111-empty-particle-texture-proof")
                    self.assertEqual(sprite, "bash scripts/r111-empty-particle-texture/run.sh " + str(report.parent / "r111-native-empty-particle-texture"))
                    self.assertIn(topology_test, skipped)
                    self.assertEqual(broad.split().count(topology_test), 1)
                    self.assertEqual(names.count("r110-raw-custom-topology-proof"), 1)
                    self.assertLess(names.index("r74-display-capture-proof"), names.index("r110-raw-custom-topology-proof"))
                    self.assertLess(names.index("r110-raw-custom-topology-proof"), names.index("native-window"))
                    topology = next(row["command"] for row in checks if row["name"] == "r110-raw-custom-topology-proof")
                    self.assertEqual(topology, "bash scripts/run-r110-gpu-custom-topology-ordinary.sh " + str(report.parent / "r110-native-custom-topology"))
                    self.assertIn(r87_test, skipped)
                    self.assertEqual(broad.split().count(r87_test), 1)
                    self.assertTrue({"cpu_and_gpu_draw_the_same_picture", *capture_tests} <= skipped)
                    self.assertEqual(names.count("r74-display-capture-proof"), 1)
                    self.assertLess(names.index("adapter-tests"), names.index("r74-display-capture-proof"))
                    self.assertLess(names.index("r74-display-capture-proof"), names.index("native-window"))
                    selected = next(row["command"] for row in checks if row["name"] == "r74-display-capture-proof")
                    self.assertEqual(selected, "bash scripts/r74-display-capture/run-quality.sh " + str(report.parent / "r74-display-capture"))
                else:
                    self.assertNotIn(caster_test, skipped)
                    self.assertEqual(broad.split().count(caster_test), 0)
                    self.assertNotIn("r114-custom-caster-residency-proof", names)
                    self.assertNotIn(alpha_test, skipped)
                    self.assertEqual(broad.split().count(alpha_test), 0)
                    self.assertNotIn("r113-additive-particle-alpha-proof", names)
                    self.assertNotIn(size_test, skipped)
                    self.assertEqual(broad.split().count(size_test), 0)
                    self.assertNotIn("r112-nonpositive-particle-size-proof", names)
                    self.assertNotIn(topology_test, skipped)
                    self.assertNotIn("r110-raw-custom-topology-proof", names)
                    self.assertNotIn(sprite_test, skipped)
                    self.assertEqual(broad.split().count(sprite_test), 0)
                    self.assertNotIn("r111-empty-particle-texture-proof", names)
                    self.assertNotIn(r87_test, skipped)
                    self.assertTrue(set(capture_tests).isdisjoint(skipped))
                    self.assertNotIn("r74-display-capture-proof", names)

        # A generic exclusion must not remove or weaken the exact dedicated gate.
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        selector = "gpu::r101_skin_upload_tests::r101_actual_skin_upload_matrix_rows"
        self.assertEqual(workflow.count(selector), 1)
        self.assertIn("--lib " + selector + " -- --ignored --exact --nocapture --test-threads=1", workflow)
        self.assertIn('test "$(find "$TRIA_R101_SKIN_EVIDENCE" -type f | wc -l)" = 262', workflow)
        self.assertIn("grep -Fx 'R101_SKIN_DONE phase=desired modes=2 targets=42 unresolved=0 raw=262'", workflow)
        particle_selector = "gpu::r102_particle_upload_tests::r102_actual_particle_instance_rows"
        self.assertEqual(workflow.count(particle_selector), 1)
        self.assertIn("--lib " + particle_selector + " -- --ignored --exact --nocapture --test-threads=1", workflow)
        self.assertIn('test "$(find "$TRIA_R102_PARTICLE_EVIDENCE" -type f | wc -l)" = 206', workflow)
        self.assertIn("grep -Fx 'R102_PARTICLE_DONE phase=desired modes=2 targets=34 unresolved=0 raw=206'", workflow)
        splat_selector = "gpu::r103_splat_upload_tests::r103_actual_splat_instance_rows"
        self.assertEqual(workflow.count(splat_selector), 1)
        self.assertIn("--lib " + splat_selector + " -- --ignored --exact --nocapture --test-threads=1", workflow)
        self.assertIn('test "$(find "$TRIA_R103_SPLAT_EVIDENCE" -type f | wc -l)" = 210', workflow)
        self.assertIn("test \"$(grep -c 'R103_SPLAT_' dist/r103-native-splats/actual.log)\" = 218", workflow)
        for mode in ("full1", "full4"):
            self.assertIn(
                "grep -Fx 'R103_SPLAT_MODE mode=" + mode +
                " projected_phases=23 raw_phases=3 projected_calls=13 projected_bytes=17825856 "
                "projected_reference_bytes=45088176 unresolved=0'",
                workflow,
            )
        self.assertIn(
            "grep -Fxc 'R103_SPLAT_DONE phase=desired modes=2 downlevel=2 targets=30 unresolved=0'",
            workflow,
        )
        custom_selector = "gpu::r104_custom_uniform_tests::r104_actual_custom_uniform_slots"
        self.assertEqual(workflow.count(custom_selector), 1)
        self.assertIn("--lib " + custom_selector + " -- --ignored --exact --nocapture --test-threads=1", workflow)
        self.assertIn('test "$(find "$TRIA_R104_CUSTOM_RAW" -type f | wc -l)" = 156', workflow)
        self.assertIn('python3 -B scripts/verify-r104-gpu-custom-uniform.py "$TRIA_R104_CUSTOM_RAW" "$d/stdout.log" "$d/exit.txt"', workflow)
        self.assertIn('test "$verified" = 0', workflow)
        self.assertIn('R104_MODE mode=$mode target_cases=6 old=false healthy=4', workflow)
        self.assertEqual(hashlib.sha256((ROOT / "scripts/verify-r104-gpu-custom-uniform.py").read_bytes()).hexdigest(),
                         "f4920626d4281da8b6e5a7d7f1b2bd21d668913c2e636a2aef67c5ef54509de4")
        morph_selector = "gpu::r105_morph_upload_tests::r105_actual_morph_weight_uploads"
        self.assertEqual(workflow.count(morph_selector), 1)
        self.assertIn("--lib " + morph_selector + " -- --ignored --exact --nocapture --test-threads=1", workflow)
        self.assertIn('test "$(find "$TRIA_R105_MORPH_EVIDENCE" -type f | wc -l)" = 201', workflow)
        self.assertIn('python3 -B scripts/verify-r105-gpu-morph.py --raw "$TRIA_R105_MORPH_EVIDENCE" --log "$d/test.log" --exit "$d/exit.txt"', workflow)
        self.assertIn("R105_MORPH_MODE mode=$mode phases=25 red=0 calls=16 bytes=320020 reference_bytes=565768 raw=99", workflow)
        self.assertIn("R105_MORPH_DONE phase=desired modes=2 targets=28 red=0 raw=201", workflow)
        self.assertEqual(hashlib.sha256((ROOT / "scripts/verify-r105-gpu-morph.py").read_bytes()).hexdigest(),
                         "f69010a39e09ec62fb90b89c028f75b11838d3c394b570c26ee12688adc7b2ad")
        instance_selector = "gpu::r106_custom_instance_tests::r106_actual_custom_instance_uploads"
        self.assertEqual(workflow.count(instance_selector), 1)
        self.assertIn("--lib " + instance_selector + " -- --ignored --exact --nocapture --test-threads=1", workflow)
        self.assertEqual(workflow.count("unset TRIA_R106_EXPECT_OLD_RED"), 1)
        self.assertIn('test "$(find "$TRIA_R106_CUSTOM_INSTANCE_RAW" -type f | wc -l)" = 336', workflow)
        self.assertIn('python3 -B scripts/verify-r106-gpu-custom-instance.py --raw "$TRIA_R106_CUSTOM_INSTANCE_RAW" --log "$d/test.log" --exit "$d/exit.txt"', workflow)
        self.assertIn("R106_CUSTOM_MODE mode=$mode phases=26 red=0 calls=16 bytes=251104 reference_bytes=402080 raw=156", workflow)
        self.assertIn("R106_CUSTOM_DONE phase=desired targets=28 red=0 raw=336", workflow)
        self.assertEqual(hashlib.sha256((ROOT / "scripts/verify-r106-gpu-custom-instance.py").read_bytes()).hexdigest(),
                         "9ffff359d7cfa7fa8c5990429c02b066aa1a3e15312483b46c612037434177ed")
        cell_selector = "gpu::r107_cluster_cell_upload_tests::r107_actual_cluster_cell_uploads"
        r87_selector = "gpu::r87_cluster_index_upload_tests::r87_actual_cluster_index_upload_reuse"
        for selector in (cell_selector, r87_selector):
            self.assertEqual(workflow.count(selector), 1)
            self.assertIn("--lib " + selector + " -- --ignored --exact --nocapture --test-threads=1", workflow)
        self.assertIn('test "$(find "$TRIA_R107_CLUSTER_CELL_RAW" -type f | wc -l)" = 450', workflow)
        self.assertIn('test "$(find "$TRIA_R87_CLUSTER_RAW" -type f | wc -l)" = 156', workflow)
        self.assertIn("R107_CELL_MODE mode=$mode phases=25 calls=14 bytes=221344 reference_bytes=387344 red=0 raw=201", workflow)
        self.assertIn("R107_CELL_DONE phase=desired targets=22 red=0 raw=450", workflow)
        self.assertIn("R107_R87_CELL_MODE mode=$mode cell_calls=8 cell_bytes=129080 active_cell_packets_exact=true", workflow)
        self.assertIn("R107_R87_CELL_MODE mode=tier1 cell_calls=13 cell_bytes=221248 active_cell_packets_exact=true", workflow)
        self.assertIn("unset TRIA_R107_EXPECT_OLD_RED TRIA_R87_CLUSTER_EXPECT_OLD_RED", workflow)
        self.assertIn("python3 -B scripts/verify-r107-gpu-cluster-cell.py", workflow)
        self.assertIn("python3 -B scripts/verify-r107-r87-compat.py --historical scripts/r87-gpu-cluster-index/verify.py", workflow)
        for path, sha in (
            ("scripts/verify-r107-gpu-cluster-cell.py", "47f9e7e24798dec044e5a48129d7edc21ede4be4065ce6907115483173199bf9"),
            ("scripts/verify-r107-r87-compat.py", "312c54194074e5f2bf57ef329571fc5021d5196cee0f1ad524bbab741c10a3c8"),
            ("scripts/r87-gpu-cluster-index/verify.py", "7c84f6be4d81142c080d5ce2915a9333d6471eb722ce9fb6d2d9dd10955f8003"),
        ):
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), sha)


        # R108 keeps R84's immutable legacy/desired evidence roots in one
        # scoped actual software Vulkan gate; no historical fixture rewrite.
        step = "R108 R84 native evidence phase isolation and exclusive create"
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index("R107 native Full clustered-light cell packet and retained R87 index proof"), workflow.index(step))
        block = workflow.split(step, 1)[1].split("- run: python3 scripts/check.py --group studio", 1)[0]
        self.assertIn("unset TRIA_R84_GPU_ADDITIVE_EVIDENCE TRIA_R84_GPU_ADDITIVE_EXPECT_OLD_RED", block)
        self.assertIn("--test r84_gpu_additive_blend_desired r84_evidence_phase_isolation_and_exclusive_create -- --exact --nocapture --test-threads=1", block)
        self.assertIn("--test r84_gpu_additive_blend_legacy r84_gpu_additive_blend_legacy -- --ignored --exact --nocapture --test-threads=1", block)
        self.assertIn("--test r84_gpu_additive_blend_desired r84_gpu_additive_blend_desired -- --ignored --exact --nocapture --test-threads=1", block)
        self.assertLess(block.index("verify-r108-r84-evidence-isolation.py snapshot"), block.index("capture desired"))
        self.assertIn("verify-r108-r84-evidence-isolation.py verify", block)
        self.assertIn("trap finish EXIT", block)
        self.assertIn('test "$(find "$TRIA_R84_GPU_ADDITIVE_EVIDENCE" -type f | wc -l)" = 474', block)
        self.assertEqual(hashlib.sha256((ROOT / "scripts/verify-r108-r84-evidence-isolation.py").read_bytes()).hexdigest(),
                         "3e54beb009d5a6f198482dc687c26533be5e0d1e56d89c93458405322d686b36")
        # Standalone commands are mandatory under set -e: the left-hand
        # operands of && are exempt, allowing later successful tests to hide
        # a failed native test or independent oracle.
        self.assertIn('test "$verified" = 0\n          test ! -s "$d/oracle.stderr"', block)
        self.assertNotRegex(block, r'(?m)^\s*test[^\n]*&&')
        previous = workflow.split("R107 native Full clustered-light cell packet and retained R87 index proof", 1)[1].split(step, 1)[0]
        for stderr_path in ("$d/oracle.stderr", "$d/r87/oracle.stderr"):
            gate = ('test "$rc" = 0\n          test "$verified" = 0\n'
                    '          test ! -s "' + stderr_path + '"')
            self.assertIn(gate, previous)
        self.assertNotRegex(previous, r'(?m)^\s*test[^\n]*&&')
        self.assertIn('> SHA256SUMS || exit 1; sha256sum', block)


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

    def test_r99_static_branch_glb_relocation_is_explicit_and_byte_exact(self):
        canonical = "crates/tria/tests/support/r99_static_branch_glb.rs"
        raw = "crates/tria-wasm/src/r99_static_branch_glb_controls.rs"
        core = "crates/tria/tests/r99_static_branch_glb_controls.rs"
        local_consumer = "src/r99_static_branch_glb_controls.rs"
        local = "tests/support/r99_static_branch_glb.rs"
        dest = "crates/tria-wasm/" + local
        fixture = {name: (ROOT / name).read_bytes() for name in (canonical, raw, core)}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "source"
            stage = Path(directory).resolve() / "stage"
            for name, data in fixture.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            plan = preflight_shared_includes(root, set(fixture))
            self.assertEqual(plan["local_literal_includes"], 1)
            self.assertEqual(plan["external_literal_includes"], 1)
            self.assertEqual(plan["shared_destinations"], {dest: canonical})
            original = b'../../tria/tests/support/r99_static_branch_glb.rs'
            self.assertEqual(fixture[raw].count(original), 1)
            expected = fixture[raw].replace(original, b'../tests/support/r99_static_branch_glb.rs')
            occurrences, copies, rewritten = expected_shared_relocations(root, set(fixture))
            self.assertEqual(dict(occurrences), {
                ("tria-wasm", local_consumer, canonical, local): 1,
            })
            self.assertEqual(dict(copies), {"tria-wasm": {local: root / canonical}})
            self.assertEqual(dict(rewritten), {"tria-wasm": {local_consumer: expected}})
            stage_project_sources([(name, root / name) for name in fixture], stage)
            crate = stage / "crates/tria-wasm"
            self.assertEqual(prepare_shared_includes(stage, crate), [{
                "file": local_consumer, "source": canonical, "local": local,
            }])
            self.assertEqual((stage / raw).read_bytes(), expected)
            self.assertEqual((stage / dest).read_bytes(), fixture[canonical])
            self.assertEqual(prepare_shared_includes(stage, stage / "crates/tria"), [])
            for name, data in fixture.items():
                self.assertEqual((root / name).read_bytes(), data)
            self.assertEqual((stage / core).read_bytes(), fixture[core])
            self.assertFalse((root / dest).exists())
            verify_include_inventory(crate)
            verify_include_inventory(stage / "crates/tria")
            (stage / dest).unlink()
            with self.assertRaisesRegex(ValueError, "missing or nonlocal"):
                verify_include_inventory(crate)

            # Reject an undeclared sibling and a collision at the approved
            # destination instead of silently copying or overriding bytes.
            sibling = canonical.replace('r99_static_branch_glb.rs', 'unknown.rs')
            (root / sibling).write_bytes(fixture[canonical])
            (root / raw).write_bytes(fixture[raw].replace(original, b'../../tria/tests/support/unknown.rs'))
            names = set(fixture) | {sibling}
            with self.assertRaisesRegex(ValueError, "undeclared shared include: " + sibling):
                preflight_shared_includes(root, names)
            with self.assertRaisesRegex(ValueError, "Undeclared shared include: " + sibling):
                expected_shared_relocations(root, names)
            (root / raw).write_bytes(fixture[raw])
            (root / dest).parent.mkdir(parents=True)
            (root / dest).write_bytes(b'pub fn conflicting_helper() {}\n')
            names = set(fixture) | {dest}
            with self.assertRaisesRegex(ValueError, "conflicting shared include destination: " + dest):
                preflight_shared_includes(root, names)
            with self.assertRaisesRegex(ValueError, "Conflicting shared include destination: " + dest):
                expected_shared_relocations(root, names)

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



class R99BranchFileTransportTests(unittest.TestCase):
    # These are parser and identity controls, not invented GLB/render proof.
    # The clean-room package run itself executes the frozen real fixture.
    def fixture(self, directory):
        import r99_branch_transport as t
        fixture_hash="a"*64
        def write(name, value):
            (directory/name).write_bytes((json.dumps(value,separators=(",",":"))+"\n").encode())
        write("worker.json",dict(schema="tria-r99-branch-transport-v1",pid=17,
                                 context="child-v8",fixtureSha256=fixture_hash,preloadSha256="b"*64))
        for i,(marker,entry,kind,label) in enumerate(t.EXPECTED):
            item=dict(entry=entry,kind=kind)
            if label is not None:
                item.update(label=label,hex="ab"*(12288 if label=="reload" else 1))
            payload=json.dumps(item,separators=(",",":"))
            body=payload.encode()
            write(f"record-{i:02}.json",dict(sequence=i,pid=17,marker=marker,
                                             bytes=len(body),sha256=t.sha(body),payload=payload))
        return fixture_hash

    def test_exact_records_and_actual_tap_shape(self):
        import r99_branch_transport as t
        with tempfile.TemporaryDirectory() as folder:
            directory=Path(folder)
            h=self.fixture(directory)
            raw,receipt=t.records(directory,h,"b"*64)
            self.assertEqual(len(raw.splitlines()),33)
            self.assertEqual(sum(x.startswith(t.PREFIX+"_BYTES ") for x in raw.splitlines()),25)
            self.assertEqual(len(receipt["records"]),33)
            self.assertEqual(receipt["rawMarkerStreamSha256"],t.sha(raw.encode()))
            self.assertGreater(max(row["payloadBytes"] for row in receipt["records"]),24000)
            for row in receipt["records"]:
                self.assertEqual(row["sha256"],t.sha((directory/row["file"]).read_bytes()))
        lines=["TAP version 13",*[f"ok {i} - {title}" for i,title in enumerate(t.TITLES,1)],
               "1..8","# tests 8","# suites 0","# pass 8","# fail 0","# cancelled 0","# skipped 0","# todo 0"]
        tap="\n".join(lines)+"\n"
        t.verify_tap(tap,0)
        for bad,rc in ((tap,1),(tap.replace("ok 1 - ","not ok 1 - ",1),0),
                       (tap.replace("# pass 8","# pass 7"),0),
                       (tap+"# R99_BRANCH_WEB {}\n",0),
                       (tap.replace("selected branch placement","wrong title"),0)):
            with self.subTest(rc=rc),self.assertRaises(ValueError):t.verify_tap(bad,rc)

    def test_missing_extra_truncated_duplicate_and_foreign_files_fail_closed(self):
        import r99_branch_transport as t
        def modify(path, mutate):
            row=json.loads(path.read_bytes())
            mutate(row)
            path.write_text(json.dumps(row)+"\n")
        attacks={
            "missing":lambda d:(d/"record-32.json").unlink(),
            "extra":lambda d:(d/"extra.json").write_text("{}\n"),
            "duplicate_row":lambda d:(d/"record-01.json").write_bytes((d/"record-00.json").read_bytes()),
            "no_final_lf":lambda d:(d/"record-00.json").write_bytes((d/"record-00.json").read_bytes()[:-1]),
            "truncated":lambda d:(d/"record-00.json").write_bytes((d/"record-00.json").read_bytes()[:-5]+b"\n"),
            "duplicate_field":lambda d:(d/"record-00.json").write_text('{"sequence":0,"sequence":0}\n'),
            "utf8":lambda d:(d/"record-00.json").write_bytes(b"\xff\n"),
            "oversize":lambda d:(d/"record-00.json").write_bytes(b"a"*131073+b"\n"),
            "hash":lambda d:modify(d/"record-00.json",lambda v:v.update(sha256="0"*64)),
            "foreign_pid":lambda d:modify(d/"record-00.json",lambda v:v.update(pid=18)),
            "foreign_route":lambda d:modify(d/"record-00.json",lambda v:v.update(marker="FOREIGN")),
            "worker_missing":lambda d:(d/"worker.json").unlink(),
            "worker_fixture":lambda d:modify(d/"worker.json",lambda v:v.update(fixtureSha256="0"*64)),
            "worker_preload":lambda d:modify(d/"worker.json",lambda v:v.update(preloadSha256="0"*64)),
            "wrong_case":lambda d:modify(d/"record-00.json",lambda v:v.update(
                payload='{"entry":"CPU","kind":"wrong","label":"reference","hex":"ab"}',
                bytes=len(b'{"entry":"CPU","kind":"wrong","label":"reference","hex":"ab"}'),
                sha256=t.sha(b'{"entry":"CPU","kind":"wrong","label":"reference","hex":"ab"}'))),
        }
        for name,attack in attacks.items():
            with self.subTest(name=name),tempfile.TemporaryDirectory() as folder:
                directory=Path(folder);h=self.fixture(directory);attack(directory)
                with self.assertRaises((ValueError,OSError)):t.records(directory,h,"b"*64)
        # Avoid requiring symlink privilege on hosted Windows; simulate
        # the lstat result while reading a real complete fixture.
        with tempfile.TemporaryDirectory() as folder:
            import stat
            directory=Path(folder);h=self.fixture(directory)
            original=Path.lstat
            def symlink(path):
                if path.name=="record-00.json":return mock.Mock(st_mode=stat.S_IFLNK)
                return original(path)
            with mock.patch.object(Path,"lstat",symlink),self.assertRaises(ValueError):
                t.records(directory,h,"b"*64)



class R109OrdinaryRegistrationTests(unittest.TestCase):
    """Static fail-closed wiring checks; actual ordinary evidence stays separate."""
    def test_scoped_package_witnesses_share_one_ordinary_consumer(self):
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        block=workflow.split("Web package is current, typechecks and passes its tests",1)[1].split("Clean-room first local GLB preview",1)[0]
        aggregate="node --test --test-reporter=spec packages/tria-web/test/*.test.mjs"
        consumer="python3 scripts/npm_consumer.py --r109-genuine-browser"
        self.assertEqual(block.count(aggregate),1)
        self.assertEqual(block.count(consumer),1)
        self.assertIn("set -euo pipefail",block)
        self.assertIn("python3 -m pip install Pillow==12.1.0",workflow)
        for name in ("verify-r109-bmp32-bgrx-ordinary.py","verify-r109-text-ordinary.py","r109_gl2_ordinary.py"):
            command="python3 -B scripts/"+name+' --source-log "$source_tap"'
            self.assertEqual(block.count(command),1)
            self.assertLess(block.index(consumer),block.index(command))
        self.assertEqual(block.count("mkdir -p dist/r109-sdk"),1)
        script=(ROOT/"scripts/npm_consumer.py").read_text()
        self.assertEqual(script.count('package_report["textGeometryWitness"]=guard["packed"](stage,consumer)'),1)
        self.assertEqual(script.count('package_report["gl2GenerationWitness"]=check_packed_gl2_generation('),1)
        self.assertEqual(script.count('package_report["gl2GenuineBrowserWitness"]=check_genuine_gl2_generation('),1)
        self.assertLess(script.index('if options.r109_genuine_browser:'),script.index("report_text=json.dumps"))
        self.assertIn('"r109-text-geometry.types.ts"',script)
        for path,digest in (
            ("scripts/verify-r109-text-ordinary.py","56ffb8678163d0d31a20171efa0a7e9e616d1a518368cefee0f419cdd4ebe756"),
            ("scripts/r109_gl2_ordinary.py","98a1b9f36ce03d02fb3276907888a60ece3508e5e85b73dee1e76a6fcf4b53a3"),
            ("scripts/r109-gl2-generation-expected.json","515b821c48a98eb42e6fc4af5974f77f4a37e867d2b192d4ee010dde11d93e2d"),
        ):
            self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),digest)

    def test_native_r109_fixtures_remain_in_existing_aggregate(self):
        for path in (
            "crates/tria-render/tests/r109_particle_pixel_api.rs",
            "crates/tria-render/tests/r109_particle_pixel_legacy.rs",
            "crates/tria-render/src/r109_pose_memo_tests.rs",
            "crates/tria/tests/r109_bmp32_bgrx.rs",
            "crates/tria-text/src/web_tests.rs",
            "crates/tria-wasm/src/geometry/r109_text_tests.rs",
        ):
            self.assertTrue((ROOT/path).is_file(),path)
        self.assertIn("mod r109_pose_memo_tests;",(ROOT/"crates/tria-render/src/frame.rs").read_text())
        self.assertIn("mod r109_text_tests;",(ROOT/"crates/tria-wasm/src/geometry.rs").read_text())
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        self.assertIn("python scripts/check.py --group core",workflow)
        self.assertIn("python scripts/check.py --group wasm",workflow)
        self.assertNotIn("--test r109_particle_pixel_api",workflow)


    def test_r110_native_fixtures_join_existing_report_without_rerun(self):
        import copy
        import runpy
        guard=runpy.run_path(str(ROOT/"scripts/verify-r110-native-ordinary.py"))
        names=[name for group in guard["REQUIRED"].values() for name in group]
        self.assertEqual(len(names),14)
        rows=[{"name":name,"command":guard["CORE_COMMAND"]+suffix,
               "exit":0,"failed":0,"passed":len(names),"ignored":0,"tests":names}
              for name,suffix in (("core-tests",""),("core-release-tests"," --release"))]
        report={"checks":rows}
        self.assertEqual(len(guard["verify_report"](report)),2)
        for action in ("missing","duplicate","failed","wrong-command","duplicate-row"):
            with self.subTest(action=action):
                bad=copy.deepcopy(report)
                if action=="missing": bad["checks"][0]["tests"].pop()
                elif action=="duplicate": bad["checks"][1]["tests"].append(names[0])
                elif action=="failed": bad["checks"][0]["failed"]=1
                elif action=="wrong-command": bad["checks"][1]["command"]+=" --ignored"
                else: bad["checks"].append(bad["checks"][0])
                with self.assertRaises(ValueError): guard["verify_report"](bad)
        for path in guard["SOURCES"]:
            self.assertTrue((ROOT/path).is_file(),path)
        script=(ROOT/"scripts/check.py").read_text()
        self.assertEqual(script.count("scripts/verify-r110-native-ordinary.py"),1)
        self.assertLess(script.index("run('core-release-tests'"),script.index("scripts/verify-r110-native-ordinary.py"))
        self.assertLess(script.index("scripts/verify-r110-native-ordinary.py"),script.index("run('core-no-default-tests'"))
        self.assertIn("mod r110_raw_point_rest_stream_tests;",(ROOT/"crates/tria-render/src/raster.rs").read_text())
        for path in ("crates/tria-geometry/tests/r110_aabb_summary.rs",
                     "crates/tria-geometry/tests/r110_ply_header_terminator.rs"):
            self.assertTrue((ROOT/path).is_file())
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        for name in ("r110_aabb_summary","r110_ply_header_terminator","r110_raw_point_rest_stream_tests"):
            self.assertNotIn("--test "+name,workflow)


    def test_r110_package_witnesses_join_one_current_aggregate(self):
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        block=workflow.split("Web package is current, typechecks and passes its tests",1)[1].split("Clean-room first local GLB preview",1)[0]
        aggregate="node --test --test-reporter=spec packages/tria-web/test/*.test.mjs"
        consumer="python3 scripts/npm_consumer.py --r109-genuine-browser"
        self.assertEqual(block.count(aggregate),1)
        self.assertEqual(block.count(consumer),1)
        self.assertEqual(block.count("mkdir -p dist/r110-sdk"),1)
        for name in ("verify-r110-ply-header-ordinary.py","r110_orbit_ordinary.py"):
            command="python3 -B scripts/"+name+' --source-log "$source_tap"'
            self.assertEqual(block.count(command),1)
            self.assertLess(block.index(consumer),block.index(command))
        script=(ROOT/"scripts/npm_consumer.py").read_text()
        self.assertEqual(script.count('package_report["plyHeaderTerminatorWitness"]=check_packed_ply_header_terminator('),1)
        self.assertEqual(script.count('package_report["orbitOptionAdmissionWitness"]=check_packed_orbit('),1)
        for name in ("r110-ply-header-terminator.test.mjs","r110-orbit-option-admission.test.mjs","r110-orbit-option-snapshot.test.mjs"):
            self.assertTrue((ROOT/"packages/tria-web/test"/name).is_file(),name)
        self.assertEqual(hashlib.sha256((ROOT/"scripts/r110_orbit_ordinary.py").read_bytes()).hexdigest(),
                         "8a151cdf50e66911efd701afc3a7b96ae46df24f05589be74f170ed8bcbedc3a")


    def test_r111_native_fixtures_join_existing_report_without_rerun(self):
        import copy
        import runpy
        guard=runpy.run_path(str(ROOT/"scripts/verify-r111-native-ordinary.py"))
        names=[name for group in guard["REQUIRED"].values() for name in group]
        self.assertEqual(len(names),14)
        rows=[{"name":name,"command":guard["CORE_COMMAND"]+suffix,
               "exit":0,"failed":0,"passed":guard["MIN_AGGREGATE"],"ignored":0,"tests":names}
              for name,suffix in (("core-tests",""),("core-release-tests"," --release"))]
        report={"checks":rows}
        self.assertEqual(len(guard["verify_report"](report)),2)
        for action in ("missing","duplicate","failed","wrong-command","duplicate-row","selected-only"):
            with self.subTest(action=action):
                bad=copy.deepcopy(report)
                if action=="missing": bad["checks"][0]["tests"].pop()
                elif action=="duplicate": bad["checks"][1]["tests"].append(names[0])
                elif action=="failed": bad["checks"][0]["failed"]=1
                elif action=="wrong-command": bad["checks"][1]["command"]+=" --ignored"
                elif action=="duplicate-row": bad["checks"].append(bad["checks"][0])
                else: bad["checks"][0]["passed"]=len(names)
                with self.assertRaises(ValueError): guard["verify_report"](bad)
        for path in guard["SOURCES"]:
            self.assertTrue((ROOT/path).is_file(),path)
        script=(ROOT/"scripts/check.py").read_text()
        self.assertEqual(script.count("scripts/verify-r111-native-ordinary.py"),1)
        self.assertLess(script.index("scripts/verify-r110-native-ordinary.py"),script.index("scripts/verify-r111-native-ordinary.py"))
        self.assertLess(script.index("scripts/verify-r111-native-ordinary.py"),script.index("run('core-no-default-tests'"))
        self.assertIn("mod r111_csm_rest_stream_tests;",(ROOT/"crates/tria-render/src/raster.rs").read_text())
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        for name in ("r111_ring_radial","r111_tga32_alpha","r111_csm_rest_stream_tests"):
            self.assertNotIn("--test "+name,workflow)


    def test_r111_package_witnesses_join_one_current_aggregate(self):
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        block=workflow.split("Web package is current, typechecks and passes its tests",1)[1].split("Clean-room first local GLB preview",1)[0]
        aggregate="node --test --test-reporter=spec packages/tria-web/test/*.test.mjs"
        consumer="python3 scripts/npm_consumer.py --r109-genuine-browser"
        self.assertEqual(block.count(aggregate),1)
        self.assertEqual(block.count(consumer),1)
        self.assertEqual(block.count("mkdir -p dist/r111-sdk"),1)
        for name in ("verify-r111-tga32-alpha-ordinary.py","r111_animation_ordinary.py"):
            command="python3 -B scripts/"+name+' --source-log "$source_tap"'
            self.assertEqual(block.count(command),1)
            self.assertLess(block.index(consumer),block.index(command))
            self.assertLess(block.index("mkdir -p dist/r111-sdk"),block.index(command))
        script=(ROOT/"scripts/npm_consumer.py").read_text()
        self.assertEqual(script.count('package_report["tga32AlphaWitness"]=check_packed_tga32_alpha('),1)
        self.assertEqual(script.count('package_report["animationSelfStopWitness"]=check_packed_animation('),1)
        for name in ("r111-tga32-alpha.test.mjs","r111-animation-self-stop.test.mjs"):
            self.assertTrue((ROOT/"packages/tria-web/test"/name).is_file(),name)
        # R112 accepted helper SHA a72a4d8f37662e0ec807cfbe70b67af74d9c9d61fc5e388c71b669898405fad9 is historical.
        self.assertEqual(hashlib.sha256((ROOT/"scripts/r111_animation_ordinary.py").read_bytes()).hexdigest(),
                         "fc55da9866a869d181c821a1d00713c1a630482f4262a40026c3a90e8e25e10d")  # prior current SHA e451ce119633b71030c80f8a99d7ef79c4844866d12b204718faf456551ef31b remains historical


    def test_r114_custom_caster_historical_and_current_pins(self):
        helper = ROOT / "scripts/r114-custom-caster-residency"
        runner = (helper / "run.sh").read_text()
        self.assertIn("HISTORICAL_FIXTURE_SHA256=f12a09248a68c616607ba6809aa55e1f137fde6f40debb186e80cf7bff872b1c", runner)
        self.assertIn("HISTORICAL_CACHE_SHA256=df6ac1cd15d4f1daeebc6385f9ef794a72637182710fb9d7ec5d3b4db80e2561", runner)
        for name, digest in (("actual-old-receipt.json", "7fb409545c4d52c9fb1cc0b54d9dbfb014f1df6cc306c1dd9091afbc603b981b"),
                             ("verify.py", "4b009b958b80a6d9d8abf63c86f666e252a9d24da3090180e9fa617c52c98685"),
                             ("verify-pair.py", "991dd4de15ada007ef768377164358bf10321c202abdc754b5a2db0f4386b9dc")):
            self.assertEqual(hashlib.sha256((helper / name).read_bytes()).hexdigest(), digest)
        for key, path in (("CURRENT_FIXTURE_SHA256", "crates/tria-wgpu/tests/r114_custom_caster_residency.rs"),
                          ("CURRENT_CACHE_SHA256", "crates/tria-wgpu/src/cache.rs")):
            self.assertIn(key + "=" + hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), runner)

    def test_r113_additive_alpha_historical_and_current_pins(self):
        helper = ROOT / "scripts/r113-particle-additive-alpha"
        runner = (helper / "run.sh").read_text()
        self.assertIn("HISTORICAL_FIXTURE_SHA256=ad834efc1c18b86ce03bb623b983f2c8faa4081984a1730b2d59fe7edef9621e", runner)
        self.assertIn("HISTORICAL_PIPELINE_SHA256=9d22547aeabc09367ec48753487d158afe2a5f03c9191037ad656884674c5528", runner)
        for name, digest in (("actual-old-receipt.json", "27305315e2c7b6106628288768fdeebc5ce3c37da0cf53de42cf91e64c9b4982"),
                             ("actual-old-channels.json", "9b0dc96ca8c937744e756eb5776721a7c0d2f954c31dc061231b25bbd757221b")):
            self.assertEqual(hashlib.sha256((helper / name).read_bytes()).hexdigest(), digest)
        for key, path in (("CURRENT_FIXTURE_SHA256", "crates/tria-wgpu/tests/r113_particle_additive_alpha.rs"),
                          ("CURRENT_PIPELINE_SHA256", "crates/tria-wgpu/src/pipeline.rs")):
            self.assertIn(key + "=" + hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), runner)

    def test_r112_native_fixtures_join_existing_report_without_rerun(self):
        import copy
        import runpy
        guard=runpy.run_path(str(ROOT/"scripts/verify-r112-native-ordinary.py"))
        names=[name for group in guard["REQUIRED"].values() for name in group]
        self.assertEqual(len(names),11)
        rows=[{"name":name,"command":guard["CORE_COMMAND"]+suffix,
               "exit":0,"failed":0,"passed":guard["MIN_AGGREGATE"],"ignored":0,"tests":names}
              for name,suffix in (("core-tests",""),("core-release-tests"," --release"))]
        report={"checks":rows}
        self.assertEqual(len(guard["verify_report"](report)),2)
        for action in ("missing","duplicate","failed","wrong-command","duplicate-row","selected-only"):
            with self.subTest(action=action):
                bad=copy.deepcopy(report)
                if action=="missing": bad["checks"][0]["tests"].pop()
                elif action=="duplicate": bad["checks"][1]["tests"].append(names[0])
                elif action=="failed": bad["checks"][0]["failed"]=1
                elif action=="wrong-command": bad["checks"][1]["command"]+=" --ignored"
                elif action=="duplicate-row": bad["checks"].append(bad["checks"][0])
                else: bad["checks"][0]["passed"]=len(names)
                with self.assertRaises(ValueError): guard["verify_report"](bad)
        for path in guard["SOURCES"]:
            self.assertTrue((ROOT/path).is_file(),path)
        script=(ROOT/"scripts/check.py").read_text()
        self.assertEqual(script.count("scripts/verify-r112-native-ordinary.py"),1)
        self.assertLess(script.index("scripts/verify-r111-native-ordinary.py"),script.index("scripts/verify-r112-native-ordinary.py"))
        self.assertLess(script.index("scripts/verify-r112-native-ordinary.py"),script.index("run('core-no-default-tests'"))
        self.assertIn("mod r112_line_clip_tests;",(ROOT/"crates/tria-render/src/raster.rs").read_text())
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        for name in ("r112_terrain_boundary_normals","r112_stl_facet_boundaries","r112_line_clip_tests"):
            self.assertNotIn("--test "+name,workflow)


    def test_r112_package_witnesses_join_one_current_aggregate(self):
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        block=workflow.split("Web package is current, typechecks and passes its tests",1)[1].split("Clean-room first local GLB preview",1)[0]
        aggregate="node --test --test-reporter=spec packages/tria-web/test/*.test.mjs"
        consumer="python3 scripts/npm_consumer.py --r109-genuine-browser"
        self.assertEqual(block.count(aggregate),1)
        self.assertEqual(block.count(consumer),1)
        self.assertEqual(block.count("mkdir -p dist/r112-sdk"),1)
        for name in ("verify-r112-stl-facet-boundaries-ordinary.py","r112_perspective_ordinary.py"):
            command="python3 -B scripts/"+name+' --source-log "$source_tap"'
            self.assertEqual(block.count(command),1)
            self.assertLess(block.index(consumer),block.index(command))
            self.assertLess(block.index("mkdir -p dist/r112-sdk"),block.index(command))
        script=(ROOT/"scripts/npm_consumer.py").read_text()
        self.assertEqual(script.count('package_report["stlFacetBoundaryWitness"]=check_packed_stl_facet_boundaries('),1)
        self.assertEqual(script.count('package_report["perspectiveSnapshotWitness"]=check_packed_perspective('),1)
        for name in ("r112-stl-facet-boundaries.test.mjs","r112-perspective-snapshot.test.mjs"):
            self.assertTrue((ROOT/"packages/tria-web/test"/name).is_file(),name)
        # R112 accepted helper SHA 29d1d64b3f0d212a0d0ac1ffdba20d33bb1a8b30daa0224352d9cf6849009872 is historical.
        self.assertEqual(hashlib.sha256((ROOT/"scripts/r112_perspective_ordinary.py").read_bytes()).hexdigest(),
                         "96780cc216afeb6ef347082d99282b9d690580e8eb0c7f904365d8bd1cfe9981")  # prior current SHA 041a1bc5e652c25ea10d1820c4f5521b2b98824c3994b59a7789bcf329d5fe8a remains historical


    def test_r113_package_witnesses_join_one_current_aggregate(self):
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        block=workflow.split("Web package is current, typechecks and passes its tests",1)[1].split("Clean-room first local GLB preview",1)[0]
        aggregate="node --test --test-reporter=spec packages/tria-web/test/*.test.mjs"
        consumer="python3 scripts/npm_consumer.py --r109-genuine-browser"
        self.assertEqual(block.count(aggregate),1)
        self.assertEqual(block.count(consumer),1)
        self.assertEqual(block.count("mkdir -p dist/r113-sdk"),1)
        for name in ("r113_primitive_admission_ordinary.py","verify-r113-tangent-handedness-ordinary.py"):
            command='python3 -B scripts/'+name+' --source-log "$source_tap"'
            self.assertEqual(block.count(command),1)
            self.assertLess(block.index(consumer),block.index(command))
            self.assertLess(block.index("mkdir -p dist/r113-sdk"),block.index(command))
        script=(ROOT/"scripts/npm_consumer.py").read_text()
        self.assertEqual(script.count('package_report["primitivePlacementAdmissionWitness"]=check_packed_primitive_admission('),1)
        self.assertEqual(script.count('package_report["tangentHandednessWitness"]=check_packed_tangent_handedness('),1)
        self.assertEqual(hashlib.sha256((ROOT/"packages/tria-web/test/r113-primitive-admission.test.mjs").read_bytes()).hexdigest(),
                         "f5a779bb2e5bbe5bb5f1648f6fdab33633a2f5f526f94028002c6bcf9be41db2")
        self.assertEqual(hashlib.sha256((ROOT/"scripts/r113_primitive_admission_ordinary.py").read_bytes()).hexdigest(),
                         "aaeeb89b22af346f85bae9f27fd585fa6f8b0b4cf929854f61d6bb84da0de56f")  # prior current SHA c49b4544d4d78c7287558af4ac94c04f55f948ab62a400b24624ed2ff4ef8608 remains historical
        self.assertEqual(hashlib.sha256((ROOT/"packages/tria-web/test/r113-tangent-handedness.test.mjs").read_bytes()).hexdigest(),
                         "7fb7b8e4b76eba3ca99dbd326f457f072149a5c9f3cdc2f87de0427ec5d98e5e")
        self.assertEqual(hashlib.sha256((ROOT/"scripts/verify-r113-tangent-handedness-ordinary.py").read_bytes()).hexdigest(),
                         "73fdb6e227886ed93b3152f2ad724750afebfcba3ef25c68a8d82af14dcc536b")


    def test_r113_native_and_packing_fixtures_join_existing_reports_without_rerun(self):
        import copy
        import runpy
        guard=runpy.run_path(str(ROOT/"scripts/verify-r113-native-ordinary.py"))
        for group,count in (("core",11),("gpu",2)):
            with self.subTest(group=group):
                prefix=group.upper()
                names=[n for group_names in guard[prefix+"_REQUIRED"].values() for n in group_names]
                self.assertEqual(len(names),count)
                commands=[(group+"-tests",guard[prefix+"_COMMAND"])]
                if group=="core":
                    commands.append(("core-release-tests",guard["CORE_COMMAND"]+" --release"))
                report={"checks":[{"name":name,"command":command,"exit":0,"failed":0,
                    "passed":guard[prefix+"_MIN_AGGREGATE"],"ignored":0,"tests":names.copy()}
                    for name,command in commands]}
                self.assertEqual(len(guard["verify_report"](report,group)),len(commands))
                for action in ("missing","duplicate","failed","wrong-command","duplicate-row","selected-only"):
                    with self.subTest(action=action):
                        bad=copy.deepcopy(report)
                        row=bad["checks"][0]
                        if action=="missing": row["tests"].pop()
                        elif action=="duplicate": row["tests"].append(names[0])
                        elif action=="failed": row["failed"]=1
                        elif action=="wrong-command": row["command"]+=" --ignored"
                        elif action=="duplicate-row": bad["checks"].append(copy.deepcopy(row))
                        else: row["passed"]=count
                        with self.assertRaises(ValueError):
                            guard["verify_report"](bad,group)
                for name in guard[prefix+"_SOURCES"]:
                    self.assertTrue((ROOT/name).is_file(),name)
        script=(ROOT/"scripts/check.py").read_text()
        self.assertEqual(script.count("scripts/verify-r113-native-ordinary.py"),2)
        self.assertLess(script.index("run(label+'-tests'"),script.index("'--group','gpu','--report'"))
        self.assertLess(script.index("'--group','gpu','--report'"),script.index("run(label+'-docs'"))
        self.assertLess(script.index("scripts/verify-r112-native-ordinary.py"),script.index("'--group','core','--report'"))
        self.assertLess(script.index("'--group','core','--report'"),script.index("run('core-no-default-tests'"))
        for path in ("crates/tria-render/src/raster.rs","crates/tria-wgpu/src/scene.rs"):
            self.assertIn("mod r113_splat_footprint_tests;",(ROOT/path).read_text())
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        for selected in ("r113_splat_footprint","r113_blend_tree_distinct_intervals","r113_tangent_handedness"):
            self.assertNotIn("--test "+selected,workflow)


    def test_r114_package_witnesses_join_one_current_aggregate(self):
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        block=workflow.split("Web package is current, typechecks and passes its tests",1)[1].split("Clean-room first local GLB preview",1)[0]
        aggregate="node --test --test-reporter=spec packages/tria-web/test/*.test.mjs"
        consumer="python3 scripts/npm_consumer.py --r109-genuine-browser"
        self.assertEqual(block.count(aggregate),1)
        self.assertEqual(block.count(consumer),1)
        self.assertEqual(block.count("mkdir -p dist/r114-sdk"),1)
        for name in ("r114_orthographic_fit_ordinary.py","verify-r114-mtl-mapd-ordinary.py"):
            command='python3 -B scripts/'+name+' --source-log "$source_tap"'
            self.assertEqual(block.count(command),1)
            self.assertLess(block.index(consumer),block.index(command))
            self.assertLess(block.index("mkdir -p dist/r114-sdk"),block.index(command))
        script=(ROOT/"scripts/npm_consumer.py").read_text()
        self.assertEqual(script.count('package_report["orthographicFitWitness"]=check_packed_orthographic_fit('),1)
        self.assertEqual(script.count('package_report["mtlMapdWitness"]=check_packed_mtl_mapd('),1)
        self.assertEqual(hashlib.sha256((ROOT/"packages/tria-web/test/r114-orthographic-fit.test.mjs").read_bytes()).hexdigest(),
                         "4f5faeb7cb47ccf28238a3df9952616ca59156b32ae169620b2aa45508fa803b")
        self.assertEqual(hashlib.sha256((ROOT/"scripts/r114_orthographic_fit_ordinary.py").read_bytes()).hexdigest(),
                         "f74839393072ffc4f4d5a711747320598acc09949723f7b43c88d23dab511db0")  # prior current SHA c49b4544d4d78c7287558af4ac94c04f55f948ab62a400b24624ed2ff4ef8608 remains historical
        self.assertEqual(hashlib.sha256((ROOT/"packages/tria-web/test/r114-mtl-mapd.test.mjs").read_bytes()).hexdigest(),
                         "182a0d2d7059a7f4d6bb9b6427d2938997aa89605246e0f8a197ecc75bf1e0fa")
        self.assertEqual(hashlib.sha256((ROOT/"scripts/verify-r114-mtl-mapd-ordinary.py").read_bytes()).hexdigest(),
                         "17385b30cbbd5e278e79bd76e9ed10e5315184d52902270f1e3cea4961086415")



    def test_r114_native_fixtures_join_existing_reports_without_rerun(self):
        import copy
        import runpy
        guard=runpy.run_path(str(ROOT/"scripts/verify-r114-native-ordinary.py"))
        for group,count in (("core",9),):
            with self.subTest(group=group):
                prefix=group.upper()
                names=[n for group_names in guard[prefix+"_REQUIRED"].values() for n in group_names]
                self.assertEqual(len(names),count)
                commands=[(group+"-tests",guard[prefix+"_COMMAND"])]
                if group=="core":
                    commands.append(("core-release-tests",guard["CORE_COMMAND"]+" --release"))
                report={"checks":[{"name":name,"command":command,"exit":0,"failed":0,
                    "passed":guard[prefix+"_MIN_AGGREGATE"],"ignored":0,"tests":names.copy()}
                    for name,command in commands]}
                self.assertEqual(len(guard["verify_report"](report,group)),len(commands))
                for action in ("missing","duplicate","failed","wrong-command","duplicate-row","selected-only"):
                    with self.subTest(action=action):
                        bad=copy.deepcopy(report)
                        row=bad["checks"][0]
                        if action=="missing": row["tests"].pop()
                        elif action=="duplicate": row["tests"].append(names[0])
                        elif action=="failed": row["failed"]=1
                        elif action=="wrong-command": row["command"]+=" --ignored"
                        elif action=="duplicate-row": bad["checks"].append(copy.deepcopy(row))
                        else: row["passed"]=count
                        with self.assertRaises(ValueError):
                            guard["verify_report"](bad,group)
                for name in guard[prefix+"_SOURCES"]:
                    self.assertTrue((ROOT/name).is_file(),name)
        script=(ROOT/"scripts/check.py").read_text()
        self.assertEqual(script.count("scripts/verify-r114-native-ordinary.py"),1)
        self.assertLess(script.index("scripts/verify-r113-native-ordinary.py"),script.index("scripts/verify-r114-native-ordinary.py"))
        self.assertLess(script.index("scripts/verify-r114-native-ordinary.py"),script.index("run('core-no-default-tests'"))
        for path in ("crates/tria-render/src/raster.rs",):
            self.assertIn("mod r114_raw_point_picker_tests;",(ROOT/path).read_text())
        workflow=(ROOT/".github/workflows/ci.yml").read_text()
        for selected in ("r114_raw_point_picker","r114_scene_query_visibility","r114_mtl_mapd","r114_mtl_mapd_compat"):
            self.assertNotIn("--test "+selected,workflow)


if __name__ == "__main__":
    unittest.main()
