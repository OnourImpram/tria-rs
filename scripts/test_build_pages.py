"""Pure local Pages assembly and destination controls (no compiler or network)."""
from pathlib import Path
import base64
import tempfile
import unittest

from build_pages import (
    LANDING, SITE_PREFIX, STUDIO_PAGE, check_destinations, collect_site,
    copy_static, validate_landing, verify_output,
)

# One independently decodable public-format 1×1 test image, not a product render.
PIXEL = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jL8sAAAAASUVORK5CYII=")
HTML = b"""<!doctype html><html lang="en"><head><link rel="stylesheet" href="./landing.css">
<script src="landing.js" defer></script></head><body id="top"><a href="#top">Top</a>
<a href="./studio/">Studio</a><a href="studio/#cpu">CPU</a>
<a href="https://github.com/OnourImpram/tria-rs">GitHub</a>
<img src="assets/one.png" alt="synthetic test pixel"></body></html>"""


class PagesWorkflowCoverageTests(unittest.TestCase):
    def test_pull_request_covers_fresh_studio_input_closure(self):
        from fnmatch import fnmatchcase
        from artifact_inputs import input_snapshot
        from package import ROOT, project
        import re

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)", workflow)
        self.assertIsNotNone(paths, "Pages PR paths block must be explicit")
        patterns = re.findall(r"(?m)^      - '([^']+)'$", paths.group(1))
        names = {name for name, _ in project()}
        required = set(input_snapshot(ROOT, names, "studio")["files"])
        required.update({"apps/site/index.html", "scripts/pages-tasks/catalog.json",
                         "packages/tria-web/src/engine.ts", "packages/tria-web/package.json",
                         "scripts/build_pages.py", "scripts/test_pages_browser.cjs",
                         "scripts/r64-studio-hierarchy/hierarchy-keyboard-browser.cjs",
                         "scripts/r64-studio-hierarchy/verify-hierarchy-keyboard.py",
                         "scripts/r64-studio-hierarchy/verify-pages-hierarchy.py",
                         "scripts/r65-studio-notice/notice-browser.cjs",
                         "scripts/r65-studio-notice/verify-notice.py",
                         "scripts/r65-studio-notice/pages/run-r65-studio-notice-corrected.sh",
                         "scripts/r65-studio-notice/pages/verify-r65-notice-transition.py",
                         "scripts/r65-studio-notice/pages/old-notice-map.json",
                         "scripts/r65-studio-skip/skip-browser.cjs",
                         "scripts/r65-studio-skip/verify-skip.py",
                         "scripts/r65-studio-skip/old-tab-trace.json",
                         "scripts/r65-studio-skip/skip-desired-browser.cjs",
                         "scripts/r65-studio-skip/verify-skip-desired.py",
                         "scripts/r66-studio-shortcuts/shortcut-browser.cjs",
                         "scripts/r66-studio-shortcuts/verify-shortcuts.py",
                         "scripts/r67-studio-keyboard-guide/guide-browser.cjs",
                         "scripts/r67-studio-keyboard-guide/verify-guide.py",
                         "scripts/r68-studio-wgsl/wgsl-browser.cjs",
                         "scripts/r68-studio-wgsl/verify-wgsl.py",
                         "scripts/r69-studio-zero-node/zero-node-browser.cjs",
                         "scripts/r69-studio-zero-node/verify-zero-node.py",
                         "scripts/r70-studio-material-scope/material-scope-browser.cjs",
                         "scripts/r70-studio-material-scope/verify-material-scope.py",
                         "scripts/r71-studio-edit-actions/edit-actions-browser.cjs",
                         "scripts/r71-studio-edit-actions/verify-edit-actions.py",
                         "scripts/r73-studio-json-export/json-export-browser.cjs",
                         "scripts/r73-studio-json-export/verify-json-export.py",
                         "scripts/r74-studio-static-glb/static-glb-browser.cjs",
                         "scripts/r74-studio-static-glb/verify-static-glb.py",
                         "scripts/r75-studio-local-pair/pair-browser.cjs",
                         "scripts/r75-studio-local-pair/verify-pair.py",
                         "scripts/r76-studio-clip-timeline/clip-timeline-browser.cjs",
                         "scripts/r76-studio-clip-timeline/verify-clip-timeline.py",
                         "apps/studio/src/r76_clip_timeline_tests.rs",
                         "scripts/r77-studio-shader-editor/shader-editor-browser.cjs",
                         "scripts/r77-studio-shader-editor/verify-shader-editor.py",
                         "apps/studio/src/r77_shader_editor_tests.rs",
                         "scripts/r78-studio-gizmo/gizmo-browser.cjs",
                         "scripts/r78-studio-gizmo/verify-gizmo.py",
                         "apps/studio/src/r78_gizmo_controls_tests.rs",
                         "scripts/r79-studio-post-capability/post-browser.cjs",
                         "scripts/r79-studio-post-capability/verify-post.py",
                         "apps/studio/src/r79_post_capability_tests.rs",
                         "scripts/r80-studio-local-translation/translation-browser.cjs",
                         "scripts/r80-studio-local-translation/verify-translation.py",
                         "apps/studio/src/r80_local_translation_tests.rs",
                         "scripts/r81-studio-frame-selected/frame-browser.cjs",
                         "scripts/r81-studio-frame-selected/verify-frame.py",
                         "apps/studio/src/r81_frame_selected_tests.rs",
                         "scripts/r82-studio-node-rename/rename-browser.cjs",
                         "scripts/r82-studio-node-rename/verify-rename.py",
                         "apps/studio/src/r82_node_rename_tests.rs",
                         "scripts/r83-studio-authored-roughness/roughness-browser.cjs",
                         "scripts/r83-studio-authored-roughness/verify-roughness.py",
                         "apps/studio/src/r83_authored_roughness_tests.rs",
                         "scripts/r84-studio-hierarchy-find/find-browser.cjs",
                         "scripts/r84-studio-hierarchy-find/verify-find.py",
                         "apps/studio/src/r84_hierarchy_find_tests.rs",
                         "scripts/r85-studio-gizmo-cancel/cancel-browser.cjs",
                         "scripts/r85-studio-gizmo-cancel/verify-cancel.py",
                         "apps/studio/src/r85_gizmo_cancel_tests.rs",
                         "scripts/r86-studio-local-ibl/ibl-browser.cjs",
                         "scripts/r86-studio-local-ibl/verify-ibl.py",
                         "apps/studio/src/r86_local_ibl_tests.rs",
                         "scripts/r87-studio-local-visibility/visibility-browser.cjs",
                         "scripts/r87-studio-local-visibility/verify-visibility.py",
                         "scripts/r87-studio-local-visibility/verify-visibility-r101.py",
                         "apps/studio/src/r87_local_visibility_tests.rs",
                         "scripts/r88-studio-clip-preview/clip-preview-browser.cjs",
                         "scripts/r88-studio-clip-preview/verify-clip-preview.py",
                         "apps/studio/src/r88_clip_preview_tests.rs",
                         "scripts/r89-studio-local-scale/scale-browser.cjs",
                         "scripts/r89-studio-local-scale/verify-scale.py",
                         "apps/studio/src/r89_local_scale_tests.rs",
                         "scripts/r90-studio-local-rotation/rotation-browser.cjs",
                         "scripts/r90-studio-local-rotation/verify-rotation.py",
                         "apps/studio/src/r90_local_rotation_tests.rs",
                         "scripts/r91-studio-authored-base-color/browser.cjs",
                         "scripts/r91-studio-authored-base-color/verify.py",
                         "apps/studio/src/r91_authored_base_color_tests.rs",
                         "scripts/r92-studio-hierarchy-disclosure/browser.cjs",
                         "scripts/r92-studio-hierarchy-disclosure/verify.py",
                         "apps/studio/src/r92_hierarchy_disclosure_tests.rs",
                         "scripts/r93-studio-frame-group/browser.cjs",
                         "scripts/r93-studio-frame-group/verify-frame-group.py",
                         "apps/studio/src/r93_frame_group_tests.rs",
                         "scripts/r94-studio-selected-branch-glb/browser.cjs",
                         "scripts/r94-studio-selected-branch-glb/verify-selected-branch.py",
                         "apps/studio/src/r94_selected_branch_glb_tests.rs",
                         "scripts/r95-studio-imported-transform/browser.cjs",
                         "scripts/r95-studio-imported-transform/verify-imported-transform.py",
                         "apps/studio/src/r95_restore_imported_transform_tests.rs",
                         "scripts/r96-studio-import-recovery/browser.cjs",
                         "scripts/r96-studio-import-recovery/verify-recovery.py",
                         "scripts/r96-studio-import-recovery/fixtures.json",
                         "scripts/r97-studio-history-preview/browser.cjs",
                         "scripts/r97-studio-history-preview/verify-history-preview.py",
                         "scripts/r97-studio-history-preview/fixtures.json",
                         "apps/studio/src/r97_history_preview_tests.rs",
                         "scripts/r97-studio-history-preview/browser-r100.cjs",
                         "scripts/r97-studio-history-preview/verify-history-preview-r100.py",
                         "scripts/r100-studio-redo-selection/browser.cjs",
                         "scripts/r100-studio-redo-selection/verify.py",
                         "scripts/r100-studio-redo-selection/fixture.glb",
                         "scripts/r100-studio-redo-selection/fixture.sha256",
                         "scripts/r100-studio-redo-selection/write_fixture.py",
                         "scripts/r100-studio-redo-selection/prepare-current.py",
                         "scripts/r100-studio-redo-selection/run-current.sh",
                         "apps/studio/src/r100_redo_selection_tests.rs",
                         "scripts/r101-gpu-acquire/ownership.test.cjs",
                         "scripts/r101-gpu-acquire/pins.json",
                         "scripts/r101-gpu-acquire/verify.py",
                         "scripts/r101-studio-export-gesture/README.md",
                         "scripts/r101-studio-export-gesture/browser.cjs",
                         "scripts/r101-studio-export-gesture/old-baseline.json",
                         "scripts/r101-studio-export-gesture/verify.py",
                         "scripts/r101-studio-export-gesture/verify-r109.py",
                         "scripts/r101-studio-export-gesture/prepare-current.py",
                         "scripts/r101-studio-export-gesture/run-current.sh",
                         "scripts/r101-studio-export-gesture/run-r109-current.sh",
                         "scripts/r102-studio-legacy-import-transaction/README.md",
                         "scripts/r102-studio-legacy-import-transaction/browser.cjs",
                         "scripts/r102-studio-legacy-import-transaction/normalized-v2/README.md",
                         "scripts/r102-studio-legacy-import-transaction/normalized-v2/browser.cjs",
                         "scripts/r102-studio-legacy-import-transaction/normalized-v2/prepare-current.py",
                         "scripts/r102-studio-legacy-import-transaction/normalized-v2/run-current.sh",
                         "scripts/r102-studio-legacy-import-transaction/normalized-v2/run-r109-current.sh",
                         "scripts/r102-studio-legacy-import-transaction/normalized-v2/source-check.cjs",
                         "scripts/r102-studio-legacy-import-transaction/normalized-v2/source-check-r109.cjs",
                         "scripts/r102-studio-legacy-import-transaction/normalized-v2/verify.py",
                         "scripts/r102-studio-legacy-import-transaction/old-baseline.json",
                         "scripts/r102-studio-legacy-import-transaction/verify.py",
                         "scripts/r103-studio-audio-activation/README.md",
                         "scripts/r103-studio-audio-activation/browser.cjs",
                         "scripts/r103-studio-audio-activation/current/README-pages.md",
                         "scripts/r103-studio-audio-activation/current/prepare-pages.py",
                         "scripts/r103-studio-audio-activation/current/run-current.sh",
                         "scripts/r103-studio-audio-activation/current/source-controls.cjs",
                         "scripts/r103-studio-audio-activation/old-baseline.json",
                         "scripts/r103-studio-audio-activation/run-old.sh",
                         "scripts/r103-studio-audio-activation/verify.py",
                         "scripts/r104-studio-context-events/README.md",
                         "scripts/r104-studio-context-events/browser/accepted-origin.json",
                         "scripts/r104-studio-context-events/browser/browser.cjs",
                         "scripts/r104-studio-context-events/context-events-supplemental.test.cjs",
                         "scripts/r104-studio-context-events/context-events.test.cjs",
                         "scripts/r104-studio-context-events/current/browser.cjs",
                         "scripts/r104-studio-context-events/current/prepare-current.py",
                         "scripts/r104-studio-context-events/current/run-current.sh",
                         "scripts/r104-studio-context-events/current/verify-current.py",
                         "scripts/r104-studio-context-events/old-observations.json",
                         "scripts/r104-studio-context-events/run-pure.sh",
                         "scripts/r104-studio-context-events/supplement-old-observations.json",
                         "scripts/r104-studio-context-events/verify-supplemental.py",
                         "scripts/r104-studio-context-events/verify.py",
                         "scripts/r105-studio-modifier-keys/README.md",
                         "scripts/r105-studio-modifier-keys/accepted-old.json",
                         "scripts/r105-studio-modifier-keys/accepted-origin.json",
                         "scripts/r105-studio-modifier-keys/browser.cjs",
                         "scripts/r105-studio-modifier-keys/matrix.json",
                         "scripts/r105-studio-modifier-keys/modifier-routing.test.cjs",
                         "scripts/r105-studio-modifier-keys/ordinary-browser.cjs",
                         "scripts/r105-studio-modifier-keys/prepare-ordinary.py",
                         "scripts/r105-studio-modifier-keys/run-ordinary.sh",
                         "scripts/r105-studio-modifier-keys/verify-browser.py",
                         "scripts/r105-studio-modifier-keys/verify-ordinary.py",
                         "scripts/r105-studio-modifier-keys/verify-pure.py",
                         "scripts/r106-studio-gizmo-config/ORDINARY.md",
                         "scripts/r106-studio-gizmo-config/README.md",
                         "scripts/r106-studio-gizmo-config/accepted-binding.json",
                         "scripts/r106-studio-gizmo-config/accepted-origin.json",
                         "scripts/r106-studio-gizmo-config/browser.cjs",
                         "scripts/r106-studio-gizmo-config/current/accepted-old.json",
                         "scripts/r106-studio-gizmo-config/current/browser.cjs",
                         "scripts/r106-studio-gizmo-config/current/prepare-new.py",
                         "scripts/r106-studio-gizmo-config/current/run-new.sh",
                         "scripts/r106-studio-gizmo-config/current/verify-new.py",
                         "scripts/r106-studio-gizmo-config/fixture.glb",
                         "scripts/r106-studio-gizmo-config/ordinary-browser.cjs",
                         "scripts/r106-studio-gizmo-config/prepare-old.py",
                         "scripts/r106-studio-gizmo-config/prepare-ordinary.py",
                         "scripts/r106-studio-gizmo-config/run-old.sh",
                         "scripts/r106-studio-gizmo-config/run-ordinary.sh",
                         "scripts/r106-studio-gizmo-config/verify-browser.py",
                         "scripts/r106-studio-gizmo-config/verify-ordinary.py",
                         "README.md", "Cargo.lock", ".cargo/config.toml"})
        missing = sorted(name for name in required
                         if not any(fnmatchcase(name, pattern) for pattern in patterns))
        self.assertEqual(missing, [], "Fresh Pages preview would not run for changed inputs")


    def test_permanent_studio_hierarchy_gate(self):
        import subprocess
        import sys
        from package import ROOT

        # Keep both the actual browser invocation and independent raw parser
        # before preview upload. Pure mutation tests do not replace the browser.
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        runner = (ROOT / "scripts/test_pages_browser.cjs").read_text(encoding="utf8")
        command = ('python3 -B scripts/r64-studio-hierarchy/verify-pages-hierarchy.py pages '
                   '"$RUNNER_TEMP/pages-browser-evidence" "$RUNNER_TEMP/studio-pages.build.json"')
        browser = 'node scripts/test_pages_browser.cjs pages "$RUNNER_TEMP/pages-browser-evidence"'
        self.assertEqual(workflow.count(command), 1)
        self.assertLess(workflow.index(browser), workflow.index(command))
        self.assertLess(workflow.index(command), workflow.index("actions/upload-artifact@v4"))
        self.assertEqual(runner.count("await verifyHierarchyKeyboard(browser,base,origin);"), 1)
        proof = subprocess.check_output([sys.executable, "-B",
            str(ROOT / "scripts/r64-studio-hierarchy/verify-pages-hierarchy.py"), "--self-test"], text=True)
        self.assertIn("3 valid classifications (including hosted mode); 23 malformed/mixed receipts rejected", proof)
        self.assertIn("1 valid desired, 15 malformed/old/mixed rejected", proof)


    def test_permanent_studio_notice_gate(self):
        import hashlib
        import subprocess
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        hierarchy = 'python3 -B scripts/r64-studio-hierarchy/verify-pages-hierarchy.py pages'
        command = ('bash scripts/r65-studio-notice/pages/run-r65-studio-notice-corrected.sh '
                   '"$PWD" "$PWD" "$PWD/pages/studio/index.html" "$BINDING" "$E" '
                   '"$SOURCE" "$TREE" "$INPUT_SHA" "$INPUT_COUNT"')
        self.assertEqual(workflow.count(build), 1, "Notice gate must reuse the one fresh Studio")
        self.assertEqual(workflow.count(command), 1)
        self.assertLess(workflow.index(build), workflow.index(hierarchy))
        self.assertLess(workflow.index(hierarchy), workflow.index(command))
        self.assertLess(workflow.index(command), workflow.index("actions/upload-artifact@v4"))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-notice"', workflow)
        self.assertIn('BINDING="$RUNNER_TEMP/studio-pages.build.json"', workflow)
        self.assertIn("- 'scripts/r65-studio-notice/**'", workflow)
        folder = ROOT / "scripts/r65-studio-notice"
        pins = {
            "notice-browser.cjs": "b3c8dbc6d8c21be6a96a27da66f77fafcb5a0fe0fdcd2e052392a7aa5aa3d184",
            "verify-notice.py": "3d7b36e1cacddad376c0b927ea95209cb3ef5e5b35ce13f30ba496748f2b85b2",
            "pages/run-r65-studio-notice-corrected.sh": "ca5185af9a218259bb9d805475fcd6fca3c70dbe7cb8c908a16eec2688aba3f7",
            "pages/verify-r65-notice-transition.py": "7c5f676f07887ae2cfe86b139ba2da54030fc2548abd6b0551cb7046f36a0554",
            "pages/old-notice-map.json": "e8c2c366a9d357a629a7dd1ca2b146fed47b5578f5bccb1bb855616afc217f7c",
        }
        # Freeze both already observed browser and independent strict guard
        # paths, including the extra layout/pointer and same-run raw checks.
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["bash", "-n", str(folder / "pages/run-r65-studio-notice-corrected.sh")], check=True)


    def test_permanent_studio_skip_gate(self):
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        # The native formal and same-node supplemental observations must both
        # run against the one ordinary Pages build and independently pass.
        prior = 'python3 -B scripts/r64-studio-hierarchy/verify-pages-hierarchy.py pages '
        start = '      - name: Actual Studio first-tab bypass and singleton focus checks\n'
        end = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(end))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        formal = 'node scripts/r65-studio-skip/skip-browser.cjs "$ROOT" "$ROOT" "$P" "$B"'
        guard = 'python3 -B scripts/r65-studio-skip/verify-skip.py --raw "$F/actual.json"'
        desired = 'node scripts/r65-studio-skip/skip-desired-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$F/actual.json"'
        desired_guard = 'python3 -B scripts/r65-studio-skip/verify-skip-desired.py --raw "$D/actual.json"'
        for command in (formal, guard, desired, desired_guard):
            self.assertEqual(step.count(command), 1)
        self.assertEqual([step.index(s) for s in (formal, guard, desired, desired_guard)],
                         sorted(step.index(s) for s in (formal, guard, desired, desired_guard)))
        self.assertIn('--expect desired', step)
        self.assertIn('--base-raw "$F/actual.json" --base-runner-exit "$F/actual.exit"', step)
        self.assertEqual(step.count('--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --expected-host "$E/expected-host.json"'), 2)
        self.assertIn('assert c==os.environ[\'GITHUB_SHA\']', step)
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-skip"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 15', step)
        self.assertNotIn('continue-on-error:', step)
        for directory in ("$F", "$D"):
            self.assertIn(f'[[ "$(cat "{directory}/actual.exit")" = 0 && "$(cat "{directory}/guard.exit")" = 0 && ! -s "{directory}/actual.stderr" && ! -s "{directory}/guard.stderr" ]]', step)
        for name, expected in (
            ("verify-skip.py", "2 exact old/desired classifications; 33 malformed/mixed rejected"),
            ("verify-skip-desired.py", "six exact routes; sixteen malformed observations rejected"),
        ):
            proof = subprocess.check_output([sys.executable, "-B",
                str(ROOT / "scripts/r65-studio-skip" / name), "--self-test"], text=True)
            self.assertIn(expected, proof)


    def test_permanent_studio_shortcut_focus_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio first-tab bypass and singleton focus checks\n'
        start = '      - name: Actual Studio keyboard focus containment and native controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Keyboard gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        runner = ('node scripts/r66-studio-shortcuts/shortcut-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/rgba"')
        guard = ('python3 -B scripts/r66-studio-shortcuts/verify-shortcuts.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-host "$E/expected-host.json" --evidence "$E/rgba"')
        for command in (runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-shortcuts"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'mode':'fresh_for_observation'", step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('test "$(find "$E/rgba" -type f | wc -l)" -eq 24', step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 33', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertIn("- 'scripts/r66-studio-shortcuts/**'", workflow)
        folder = ROOT / "scripts/r66-studio-shortcuts"
        pins = {
            "shortcut-browser.cjs": "2a1ca552d5858bbdd0f5119dff0418f2c8ed05de6d39bb7ceb85dbd07d4aa286",
            "verify-shortcuts.py": "1e05fe6e35f14a7c6e7385e60320382c71aa192b83915ce52a8a155152757476",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "shortcut-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-shortcuts.py"), "--self-test"], text=True)
        self.assertIn("exact old/desired branches; 19 malformed/mixed rejected", proof)


    def test_permanent_studio_keyboard_guide_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio keyboard focus containment and native controls\n'
        start = '      - name: Actual Studio keyboard guide discovery and native controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Keyboard gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        runner = ('node scripts/r67-studio-keyboard-guide/guide-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/rgba"')
        guard = ('python3 -B scripts/r67-studio-keyboard-guide/verify-guide.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --evidence "$E/rgba"')
        for command in (runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-keyboard-guide"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'mode':'fresh_for_observation'", step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('test "$(find "$E/rgba" -type f | wc -l)" -eq 28', step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 37', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertIn("- 'scripts/r67-studio-keyboard-guide/**'", workflow)
        folder = ROOT / "scripts/r67-studio-keyboard-guide"
        pins = {
            "guide-browser.cjs": "b23c17af77aec4b8f762ca9229a4a003f5186981526295c0e8eae49b90f1ec19",
            "verify-guide.py": "8fb5c95187383dc1ef007576ff8b5ab4d2882a3bfc59930be1ad8bd1c8345235",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "guide-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-guide.py"), "--self-test"], text=True)
        self.assertIn("exact old/desired branches; 29 malformed/mixed rejected", proof)

    def test_permanent_studio_wgsl_retrieval_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio keyboard guide discovery and native controls\n'
        start = '      - name: Actual Studio WGSL native retrieval and focus controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "WGSL gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        runner = ('node scripts/r68-studio-wgsl/wgsl-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/rgba"')
        guard = ('python3 -B scripts/r68-studio-wgsl/verify-wgsl.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --evidence "$E/rgba"')
        for command in (runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-wgsl-retrieval"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'mode':'fresh_for_observation'", step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('test "$(find "$E/rgba" -type f | wc -l)" -eq 40', step)
        self.assertIn("test \"$(find \"$E/rgba\" -type f -name '*.rgba' | wc -l)\" -eq 24", step)
        self.assertIn("test \"$(find \"$E/rgba\" -type f -name '*.wgsl' | wc -l)\" -eq 16", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 49', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertIn("- 'scripts/r68-studio-wgsl/**'", workflow)
        folder = ROOT / "scripts/r68-studio-wgsl"
        pins = {
            "wgsl-browser.cjs": "e7eaa4fbd9a9e922ef61b26e6c2cfcd1ed03810a703f658545c4c3c06649c992",
            "verify-wgsl.py": "1d7795a2eadc16f1a38b39d49d134ea0dd4a1508c9ac3360621bd4b40e06869e",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "wgsl-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-wgsl.py"), "--self-test"], text=True)
        self.assertIn("exact old/desired branches; 18 malformed/mixed rejected", proof)
    def test_permanent_studio_zero_node_selection_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio WGSL native retrieval and focus controls\n'
        start = '      - name: Actual Studio hierarchy zero NodeId native selection and clear controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Zero NodeId gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        runner = ('node scripts/r69-studio-zero-node/zero-node-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/rgba"')
        guard = ('python3 -B scripts/r69-studio-zero-node/verify-zero-node.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --evidence "$E/rgba"')
        for command in (runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-zero-node"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'mode':'fresh_for_observation'", step)
        self.assertIn("'schema':'tria-r69-studio-build-origin-v1'", step)
        self.assertIn("'job':job", step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('test "$(find "$E/rgba" -type f | wc -l)" -eq 26', step)
        self.assertIn("test \"$(find \"$E/rgba\" -type f -name '*.rgba' | wc -l)\" -eq 26", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 35', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertIn("- 'scripts/r69-studio-zero-node/**'", workflow)
        folder = ROOT / "scripts/r69-studio-zero-node"
        pins = {
            "zero-node-browser.cjs": "d39de1a202e9d186dcf38a2b7136bc699846efaf2edd8685e06bd85310b00026",
            "verify-zero-node.py": "500d69b28cae4ee74f8bfd069ae918ed69e5cc0e69f01bde841029c3750eec7c",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "zero-node-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-zero-node.py"), "--self-test"], text=True)
        self.assertIn("exact old/desired branches; 18 malformed/mixed rejected", proof)


    def test_permanent_studio_material_scope_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio hierarchy zero NodeId native selection and clear controls\n'
        start = '      - name: Actual Studio native material override scope discovery and controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Material scope gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        runner = ('node scripts/r70-studio-material-scope/material-scope-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/rgba"')
        guard = ('python3 -B scripts/r70-studio-material-scope/verify-material-scope.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --evidence "$E/rgba"')
        for command in (runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-material-scope"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'mode':'fresh_for_observation'", step)
        self.assertIn("'schema':'tria-r70-studio-build-origin-v1'", step)
        self.assertIn("'job':job", step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn("r['classification']=='observed_material_override_scope' and r['allExact']", step)
        self.assertIn("r['scopeStates'],r['actualExplicitScopes'],r['rawRgba'],r['healthyGlobalRootChildCustomControls'],r['noJsControls'])==(14,14,40,8,2)", step)
        self.assertIn('test "$(find "$E/rgba" -type f | wc -l)" -eq 40', step)
        self.assertIn("test \"$(find \"$E/rgba\" -type f -name '*.rgba' | wc -l)\" -eq 40", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 49', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertIn("- 'scripts/r70-studio-material-scope/**'", workflow)
        folder = ROOT / "scripts/r70-studio-material-scope"
        pins = {
            "material-scope-browser.cjs": "ee004b73e26821cd2a966b30780bb0ea211ba13ffddc24da67f4baa40ff31366",
            "verify-material-scope.py": "43af3c205e48f4e89b8a3f6da3cbddb87d3e236def05e14bfb07a268cb23cda0",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "material-scope-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-material-scope.py"), "--self-test"], text=True)
        self.assertIn("exact old/desired branches; 23 malformed/mixed or missing-effect rejected", proof)

    def test_permanent_studio_edit_actions_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio native material override scope discovery and controls\n'
        start = '      - name: Actual Studio reversible edit actions and native history controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Edit actions gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        runner = ('node scripts/r71-studio-edit-actions/edit-actions-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/rgba"')
        guard = ('python3 -B scripts/r71-studio-edit-actions/verify-edit-actions.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --evidence "$E/rgba"')
        for command in (runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-edit-actions"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'mode':'fresh_for_observation'", step)
        self.assertIn("'schema':'tria-r71-studio-build-origin-v1'", step)
        self.assertIn("'job':job", step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn("r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}", step)
        self.assertIn("a['targetPassed'] and a['signals']=={'errors':[],'external':[],'http':[]}", step)
        self.assertIn("after['documentHasFocus'] and after['focusVisible'] and after['outlineStyle']=='solid' and after['outlineWidth']>=2", step)
        self.assertIn("q['w']>=44 and q['h']>=44 and q['x']>=0 and q['y']>=0 and q['x']+q['w']<=vw and q['y']+q['h']<=vh", step)
        self.assertIn('assert count==14', step)
        self.assertIn("r['classification']=='observed_native_reversible_edit_actions' and r['allExact'] and r['desiredTouchAndKeyboardParity']", step)
        self.assertIn("r['nativeLanes'],r['targetStates'],r['actualTargetButtons'],r['rawRgba'],r['noJsControls'])==(2,6,6,48,2)", step)
        self.assertIn('test "$(find "$E/rgba" -type f | wc -l)" -eq 48', step)
        self.assertIn("test \"$(find \"$E/rgba\" -type f -name '*.rgba' | wc -l)\" -eq 48", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 57', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertIn("- 'scripts/r71-studio-edit-actions/**'", workflow)
        folder = ROOT / "scripts/r71-studio-edit-actions"
        pins = {
            "edit-actions-browser.cjs": "2b5e2c4229fe719ed3f87e3db25e0a6f8c608997537ea08202a6cd9f6c09afd1",
            "verify-edit-actions.py": "c3493076718187499739cac397ce6ab8e11a7feecc1e5e4593d56cddc49b506f",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "edit-actions-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-edit-actions.py"), "--self-test"], text=True)
        self.assertIn("exact native history progression; 20 malformed/unsafe controls rejected", proof)

    def test_permanent_studio_scene_json_export_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio reversible edit actions and native history controls\n'
        start = '      - name: Actual Studio static SceneDocument JSON scope and native omissions\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "JSON export gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R73_JSON_EXPORT_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r73_scene_json_export_tests::r73_native_export_document_and_omission_oracle '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r73-studio-json-export/json-export-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r73-studio-json-export/verify-json-export.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-json-export"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'schema':'tria-r73-studio-build-origin-v1'", step)
        self.assertIn("'schema':'tria-r73-native-json-export-origin-v1'", step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertIn("assert markers==oracle['rows'] and len(markers)==4", step)
        self.assertIn("files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}", step)
        self.assertIn("'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}", step)
        self.assertIn('test "$(cat "$E/native.exit")" = 0', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertIn("r['classification']=='observed_truthful_scene_json_omissions' and r['allExact']", step)
        self.assertIn("r['downloads'],r['fullCpuBeforeAfterRaw'],r['healthyPng'],r['noJsControls'])==(16,32,2,2)", step)
        self.assertIn("r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}", step)
        self.assertIn("row['visibleOmissions']==row['actualNativeOmissionCount']==len(r['nativeRows'][row['name']]['omissions'])", step)
        self.assertIn('test "$(find "$E/native" -type f | wc -l)" -eq 10', step)
        self.assertIn('test "$(find "$E/raw" -type f | wc -l)" -eq 66', step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 93', step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('sha256sum > SHA256SUMS', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate must use actual same-host native values")
        self.assertIn("- 'scripts/r73-studio-json-export/**'", workflow)
        folder = ROOT / "scripts/r73-studio-json-export"
        pins = {
            "json-export-browser.cjs": "1c780b331b6f3ffa2c9bfbfc644f7e951cabfcc81db7f55694d0d64b45365aa7",
            "verify-json-export.py": "cb5c3586b2767da10890c82d9eb1b4e5659dc15837d9ea3b6258fa5e06078b17",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "json-export-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-json-export.py"), "--self-test"], text=True)
        self.assertIn("8 incorrect/mixed controls and 2 unhealthy frame controls rejected", proof)


    def test_permanent_studio_static_glb_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio static SceneDocument JSON scope and native omissions\n'
        start = '      - name: Actual Studio visible static GLB export and native controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "GLB export gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R74_STATIC_GLB_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r74_static_glb_export_tests::r74_native_visible_static_glb_writer_round_trip '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r74-studio-static-glb/static-glb-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r74-studio-static-glb/verify-static-glb.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-static-glb"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'schema':'tria-r74-studio-build-origin-v1'", step)
        self.assertIn("'schema':'tria-r74-native-static-glb-origin-v1'", step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertIn("assert markers==oracle['rows'] and len(markers)==3", step)
        self.assertIn("files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}", step)
        self.assertIn("'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}", step)
        self.assertIn('test "$(cat "$E/native.exit")" = 0', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertIn("r['classification']=='observed_visible_static_local_glb_export' and r['allExact']", step)
        self.assertIn("r['nativeGlbDownloads'],r['deniedOrAbsent'],r['healthyJson'],r['healthyPng'],r['fullBeforeAfterRgba'],r['reopenedRgba'],r['noJsControls'])==(12,6,2,2,36,2,2)", step)
        self.assertIn("r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}", step)
        self.assertIn("row['delta']==(1 if row['supported'] else 0) and (row['actualGlb'] is not None)==row['supported']", step)
        self.assertIn('test "$(find "$E/native" -type f | wc -l)" -eq 11', step)
        self.assertIn('test "$(find "$E/raw" -type f | wc -l)" -eq 54', step)
        for ext, count in (("rgba", 38), ("glb", 12), ("json", 2), ("png", 2)):
            self.assertIn(f"test \"$(find \"$E/raw\" -type f -name '*.{ext}' | wc -l)\" -eq {count}", step)
        self.assertIn("len(r['actualRows'])==18", step)
        self.assertIn("row['fullSameFrame'] and row['exactSameState']", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 82', step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('sha256sum > SHA256SUMS', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate must use actual same-host native values")
        self.assertIn("- 'scripts/r74-studio-static-glb/**'", workflow)
        folder = ROOT / "scripts/r74-studio-static-glb"
        pins = {
            "static-glb-browser.cjs": "09c0fb88ec4cba6612f333c8a22d60115b0f440ea21c31e23e4b9716b0a6f8c0",
            "verify-static-glb.py": "b0c9fe9c1158b79cdb567f72c30abacf4f359b34852e8d3c359f24df05992628",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "static-glb-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-static-glb.py"), "--self-test"], text=True)
        self.assertIn("7 incorrect UI, 2 unhealthy frames, 5 malformed/unsupported binary and 3 incorrect render serial controls rejected", proof)


    def test_permanent_studio_local_gltf_pair_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio visible static GLB export and native controls\n'
        start = '      - name: Actual Studio local glTF companion import and native controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Local glTF companion gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R75_LOCAL_PAIR_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r75_local_gltf_pair_tests::r75_native_literal_gltf_dependency_and_standalone_twins '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r75-studio-local-pair/pair-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r75-studio-local-pair/verify-pair.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-local-pair"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'schema':'tria-r75-studio-build-origin-v1'", step)
        self.assertIn("'schema':'tria-r75-native-local-pair-origin-v1'", step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertIn("assert markers==oracle['rows'] and len(markers)==5 and log.count('R75_PAIR_CONTROL dependency=R75Geometry.bin missing=true short=true embedded=true')==1", step)
        self.assertIn("files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}", step)
        self.assertIn("'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}", step)
        self.assertIn('test "$(cat "$E/native.exit")" = 0', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertIn("r['classification']=='observed_literal_local_gltf_pair' and r['allExact']", step)
        self.assertIn("r['actualPairedLoads'],r['actualAtomicDenials'],r['standaloneLoads'],r['retainedSpecializedSingleFile'],r['completeRgba'],r['sceneDocuments'],r['noJsControls'])==(4,14,6,4,46,10,2)", step)
        self.assertIn("r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}", step)
        self.assertIn("sum(row.get('actualLoaded') is True for row in r['actualRows'])==10", step)
        self.assertIn("sum(row.get('actualDenied') is True for row in r['actualRows'])==14", step)
        self.assertIn("sum(row.get('specialtySingleFileRetained') is True for row in r['actualRows'])==4", step)
        self.assertIn('test "$(find "$E/native" -type f | wc -l)" -eq 10', step)
        self.assertIn('test "$(find "$E/raw" -type f | wc -l)" -eq 56', step)
        for ext, count in (("rgba", 46), ("json", 10)):
            self.assertIn(f"test \"$(find \"$E/raw\" -type f -name '*.{ext}' | wc -l)\" -eq {count}", step)
        self.assertIn("len(r['actualRows'])==28", step)
        self.assertIn("row['exactPriorStateAndCompleteRgba'] and (row.get('actualDenied') or row.get('specialtySingleFileRetained'))", step)
        self.assertIn("row['literalCompleteRgbaAndDocumentTwin']", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 83', step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('sha256sum > SHA256SUMS', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate must use actual same-host native values")
        self.assertIn("- 'scripts/r75-studio-local-pair/**'", workflow)
        folder = ROOT / "scripts/r75-studio-local-pair"
        pins = {
            "pair-browser.cjs": "c280bec04a33ea40d03149bb18dd08c2748012ad7b5d392c09414dcda9fd2399",
            "verify-pair.py": "b58365c2cf9234ac7a32f10ba6d1a789f517d284f9c400e823ecfcfcfe885e3b",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "pair-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-pair.py"), "--self-test"], text=True)
        self.assertIn("4 incorrect discovery, 4 chooser, 3 invalid denial and 2 unhealthy frame witnesses rejected", proof)


    def test_permanent_studio_selected_clip_timeline_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio local glTF companion import and native controls\n'
        start = '      - name: Actual Studio selected clip timeline and native controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Selected clip timeline gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R76_CLIP_TIMELINE_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r76_clip_timeline_tests::r76_native_distinct_clip_durations_and_pingpong_poses '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r76-studio-clip-timeline/clip-timeline-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r76-studio-clip-timeline/verify-clip-timeline.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-clip-timeline"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'schema':'tria-r76-studio-build-origin-v1'", step)
        self.assertIn("'schema':'tria-r76-native-clip-timeline-origin-v1'", step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertIn("assert markers==oracle['rows'] and len(markers)==9 and log.count('R76_CLIP_CONTROL none=true single=true multi=true pingpong=true')==1", step)
        self.assertIn("files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}", step)
        self.assertIn("'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}", step)
        self.assertIn('test "$(cat "$E/native.exit")" = 0', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertIn("r['classification']=='observed_selected_clip_cycle' and r['allExact']", step)
        self.assertIn("r['targetViews'],r['oldStaleViews'],r['retainedSingleNoClip'],r['completeRgba'],r['sceneDocuments'],r['noJsControls'])==(2,0,4,16,16,2)", step)
        self.assertIn("r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}", step)
        self.assertIn("a['targetPassed'] and a['signals']=={'errors':[],'external':[],'http':[]}", step)
        self.assertIn("view['selectedLongMax']==view['nativeEndClock']==6", step)
        self.assertIn("view['fullEndpointRepeat'] and view['completeRgba']==view['sceneDocuments']==8", step)
        self.assertIn("(end['rail']['max'],end['t'],end['rail']['value'],end['node'][0])==(6,6,6,-.375)", step)
        self.assertIn("(short['rail']['max'],short['t'],short['rail']['value'],short['node'][0])==(2,6,0,-.375)", step)
        self.assertIn('test "$(find "$E/native" -type f | wc -l)" -eq 15', step)
        self.assertIn('test "$(find "$E/raw" -type f | wc -l)" -eq 32', step)
        for ext in ("rgba", "json"):
            self.assertIn(f"test \"$(find \"$E/raw\" -type f -name '*.{ext}' | wc -l)\" -eq 16", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 64', step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('sha256sum > SHA256SUMS', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate must use actual same-host native values")
        self.assertIn("- 'scripts/r76-studio-clip-timeline/**'", workflow)
        folder = ROOT / "scripts/r76-studio-clip-timeline"
        pins = {
            "clip-timeline-browser.cjs": "acd73d6554711ea5fe8fab1bc8a1dca87911828682b660626eb67693648b155c",
            "verify-clip-timeline.py": "136f30b81c399029fdbf793cd82584281e77de610cd473ca8dbaf47e9d1193a3",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "clip-timeline-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-clip-timeline.py"), "--self-test"], text=True)
        self.assertIn("7 incorrect clip/range/pose/clock and 2 unhealthy frame witnesses rejected", proof)


    def test_permanent_studio_canonical_shader_editor_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio selected clip timeline and native controls\n'
        start = '      - name: Actual Studio canonical shader graph editor and native controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Canonical shader graph editor gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R77_SHADER_EDITOR_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r77_shader_editor_tests::r77_native_shader_graph_ordinals_constants_and_transaction '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r77-studio-shader-editor/shader-editor-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r77-studio-shader-editor/verify-shader-editor.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-shader-editor"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'schema':'tria-r77-studio-build-origin-v1'", step)
        self.assertIn("'schema':'tria-r77-native-shader-editor-origin-v1'", step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertIn("if 'R77_SHADER_NATIVE ' in x]==list(names)", step)
        self.assertIn("if 'R77_SHADER_DENIAL ' in x]==list(denied)", step)
        self.assertIn("if 'R77_SHADER_CONTROL ' in x]==[oracle]", step)
        self.assertIn("files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}", step)
        self.assertIn("'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}", step)
        self.assertIn('test "$(cat "$E/native.exit")" = 0', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertIn("r['classification']=='observed_canonical_ordinal_editor' and r['allExact']", step)
        self.assertIn("r['targets'],r['nativeFiles'],r['browserRawFiles'],r['nativeDownloads'],r['nativeClipboardReads'],r['noJsControls'])==(2,24,84,6,6,2)", step)
        self.assertIn("r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}", step)
        self.assertIn("a['targetPassed'] and a['signals']=={'errors':[],'external':[],'http':[]}", step)
        self.assertIn("[(21,18,18,5),(29,32,32,5),(21,18,18,6)]", step)
        self.assertIn("['scalar','scalar-restore','vector','denied','vector-restore']", step)
        self.assertIn("lane['edits'][0]['pick']['tag']=='SELECT' and lane['edits'][0]['pick']['focusVisible']", step)
        self.assertIn("lane['pointer']['pickerValue']=='15'", step)
        self.assertIn("assert (e/f'raw/{v}-denied.{ext}').read_bytes()==(e/f'raw/{v}-vector.{ext}').read_bytes()", step)
        self.assertIn("assert (e/f'raw/{v}-end.{ext}').read_bytes()==(e/f'raw/{v}-vector-restore.{ext}').read_bytes()", step)
        self.assertIn('test "$(find "$E/native" -type f | wc -l)" -eq 24', step)
        self.assertIn('test "$(find "$E/raw" -type f | wc -l)" -eq 84', step)
        for ext, count in (("rgba", 26), ("json", 26), ("wgsl", 32)):
            self.assertIn(f"test \"$(find \"$E/raw\" -type f -name '*.{ext}' | wc -l)\" -eq {count}", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 125', step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('sha256sum > SHA256SUMS', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate must use actual same-host native values")
        self.assertIn("- 'scripts/r77-studio-shader-editor/**'", workflow)
        folder = ROOT / "scripts/r77-studio-shader-editor"
        pins = {
            "shader-editor-browser.cjs": "6afc66a5f0ee118e2dd561dbb4056c2fbf1fdfc7ea62f052ef8b9ca6aaebbbc7",
            "verify-shader-editor.py": "daf875d87688ff09cb5a7169bbc790050515e38786cb01f7f608ecbb962906a1",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "shader-editor-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-shader-editor.py"), "--self-test"], text=True)
        self.assertIn("seven malformed graphs rejected", proof)

    def test_permanent_studio_native_gizmo_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio canonical shader graph editor and native controls\n'
        start = '      - name: Actual Studio native transform gizmo and retained effective axes\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Native transform gizmo gate must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R78_GIZMO_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r78_gizmo_controls_tests::r78_native_transform_gizmo_requested_and_effective_axes '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r78-studio-gizmo/gizmo-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r78-studio-gizmo/verify-gizmo.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        self.assertIn('E="$RUNNER_TEMP/pages-browser-evidence/studio-gizmo"', step)
        self.assertIn('P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', step)
        self.assertIn("assert commit==os.environ['GITHUB_SHA']", step)
        self.assertIn("verify_binding(root,names,'studio',record,{STUDIO:studio})", step)
        self.assertIn("for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name", step)
        self.assertIn("'schema':'tria-r78-studio-build-origin-v1'", step)
        self.assertIn("'schema':'tria-r78-native-gizmo-origin-v1'", step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertIn("if 'R78_GIZMO_NATIVE ' in x]==[f'{k} {count}' for k,count in rows]", step)
        self.assertIn("if 'R78_GIZMO_DENIAL ' in x]==list(denied)", step)
        self.assertIn("if 'R78_GIZMO_CONTROL ' in x]==[oracle]", step)
        self.assertIn("0<oracle['node']<oracle['freshNode']<2**64-1", step)
        self.assertIn("files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}", step)
        self.assertIn("'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}", step)
        self.assertIn('test "$(cat "$E/native.exit")" = 0', step)
        self.assertIn('[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]', step)
        self.assertIn("r['classification']=='observed_native_gizmo_controls' and r['allExact']", step)
        self.assertIn("r['targets'],r['nativeFiles'],r['browserRawFiles'],r['noJsControls'])==(2,23,72,2)", step)
        self.assertIn("r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}", step)
        self.assertIn("a['targetPassed'] and a['signals']=={'errors':[],'external':[],'http':[]}", step)
        self.assertIn("r['nativeDenials']==['hidden','no-target','invalid-target']", step)
        self.assertIn("view['guiChanges']==6 and view['retainedNativeKeyboardModes']==7", step)
        self.assertIn("lane['sw']['state']['native']['requestedSpace']=='World' and lane['sw']['state']['native']['effectiveSpace']=='Local'", step)
        self.assertIn("lane['ft']['state']['native']['requestedSpace']==lane['ft']['state']['native']['effectiveSpace']=='World'", step)
        self.assertIn("assert (e/f'raw/{v}-scale-world.{ext}').read_bytes()==(e/f'raw/{v}-scale-local.{ext}').read_bytes()", step)
        self.assertIn("assert (e/f'raw/{v}-translate-world.rgba').read_bytes()!=(e/f'raw/{v}-translate-local.rgba').read_bytes()", step)
        self.assertIn('test "$(find "$E/native" -type f | wc -l)" -eq 23', step)
        self.assertIn('test "$(find "$E/raw" -type f | wc -l)" -eq 72', step)
        for ext, count in (("rgba", 36), ("json", 36)):
            self.assertIn(f"test \"$(find \"$E/raw\" -type f -name '*.{ext}' | wc -l)\" -eq {count}", step)
        self.assertIn('test "$(find "$E" -type f | wc -l)" -eq 112', step)
        self.assertIn('trap finish EXIT', step)
        self.assertIn('sha256sum > SHA256SUMS', step)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate must use actual same-host native values")
        self.assertIn("- 'scripts/r78-studio-gizmo/**'", workflow)
        folder = ROOT / "scripts/r78-studio-gizmo"
        pins = {
            "gizmo-browser.cjs": "f6c626e90cf4df0e46e5cbf8b2c04943b9737a44a0c44e519169246d36f4aea4",
            "verify-gizmo.py": "3899a9f29504114cb83da7c536ae74377cbfb97e944b3bdda28720af0b7ad324",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "gizmo-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-gizmo.py"), "--self-test"], text=True)
        self.assertIn("seven malformed typed gizmo states, three malformed line streams, uniform framebuffer and four malformed process-local IDs rejected", proof)


    def test_permanent_studio_post_capability_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio native transform gizmo and retained effective axes\n'
        start = '      - name: Actual Studio requested and effective post-processing capability disclosure\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Post capability evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R79_POST_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r79_post_capability_tests::r79_native_cpu_advanced_requests_and_effective_exposure '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r79-studio-post-capability/post-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r79-studio-post-capability/verify-post.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-post-capability"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r79-studio-build-origin-v1'",
            "'schema':'tria-r79-native-post-origin-v1'",
            "if 'R79_POST_NATIVE ' in x]==['before false false false 1.05'",
            "if 'R79_POST_CONTROL ' in x]==[oracle]",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_truthful_post_capabilities' and r['allExact']",
            "r['actualTargetLanes']==3",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "r['native']=={'files':13,'completeCpuRgba':6",
            "g['backend']=='genuine native-fenced software WebGL2'",
            "g['noWebGpuOrPhysicalGpuClaim']",
            "assert 0<=rejected<=4 and len(rawfiles)==50+rejected",
            "sum(p.suffix=='.rgba' for p in rawfiles)==23",
            "sum(p.suffix=='.json' for p in rawfiles)==25",
            "sum(p.suffix=='.png' for p in rawfiles)==2+rejected",
            "sum(p.is_file() for p in e.rglob('*'))==80+rejected",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r79-studio-post-capability/**'", workflow)
        folder = ROOT / "scripts/r79-studio-post-capability"
        pins = {
            "post-browser.cjs": "69732fc47024698ba85359e58b0acad638d79b620c9b3e6d0b2985e149ec1bb5",
            "verify-post.py": "9154c3dc71e1d12a2d8f9c4b74b984f73af6ca5be64659c240ba17bd19238c6e",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "post-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-post.py"), "--self-test"], text=True)
        self.assertIn("three invalid CPU buffers, three corrupt PNGs, three wrong typed native flags, seven false capability states and three malformed rejected capture records rejected", proof)


    def test_permanent_studio_local_translation_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio requested and effective post-processing capability disclosure\n'
        start = '      - name: Actual Studio selected static local numeric translation and native history\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Local translation evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R80_TRANSLATION_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r80_local_translation_tests::r80_native_local_translation_existing_edit_history '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r80-studio-local-translation/translation-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r80-studio-local-translation/verify-translation.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-local-translation"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r80-studio-build-origin-v1'",
            "'schema':'tria-r80-native-local-translation-origin-v1'",
            "if 'R80_TRANSLATION_NATIVE ' in x]==list(rows)",
            "if 'R80_TRANSLATION_CONTROL ' in x]==[oracle]",
            "files['r80-local-translation.glb']=={'bytes':1400",
            "len(expected)==23",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_native_numeric_local_translation' and r['allExact']",
            "r['actualTargetLanes']==2",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "n['files']==23 and n['completeCpuRgba']==7 and n['fullUndoRedoExact'] and n['historyOneCommand'] and n['localPositionOnly']",
            "v['actualTarget'] and v['retainedHealthy'] and v['builtinSelectedUnsupported'] and v['rawFiles']==72 and v['actualTypedDenials']==8 and v['oneExplicitApply']",
            "assert r['browserEvidenceFiles']==144",
            "assert len(native)==23 and len(rawfiles)==144",
            "sum(p.suffix=='.rgba' for p in native)==7",
            "sum(p.suffix=='.json' for p in native)==8",
            "sum(p.suffix=='.glb' for p in native)==8",
            "sum(p.suffix=='.rgba' for p in rawfiles)==50",
            "sum(p.suffix=='.json' for p in rawfiles)==50",
            "sum(p.suffix=='.glb' for p in rawfiles)==44",
            "sum(p.is_file() for p in e.rglob('*'))==184",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r80-studio-local-translation/**'", workflow)
        folder = ROOT / "scripts/r80-studio-local-translation"
        pins = {
            "translation-browser.cjs": "72b1f19df093a350c98ca6f00c3c06933d2b6919226e73ca3ffd1737be6729f9",
            "verify-translation.py": "a1b01a78517c1cfce6972cf4c6102946bfd725396b7b62a29695a723a7b2ec31",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "translation-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-translation.py"), "--self-test"], text=True)
        self.assertIn("three malformed CPU buffers, four invalid typed local positions, four invalid process-local IDs and three malformed GLBs rejected", proof)

        # These are parser-only mutations of the capture registry, not browser
        # or native evidence. The real desired gate replays all complete files.
        import copy
        import runpy
        scope = runpy.run_path(str(folder / "verify-translation.py"))
        lane_caps, names = scope["lane_caps"], set(scope["COMMON_ROWS"] + scope["DESIRED_ROWS"])
        denials = scope["DENIAL_ROWS"]
        lane = {"caps": {name: {} for name in names - set(denials)},
                "denials": [{"name": name, "capture": {}} for name in denials]}
        original = copy.deepcopy(lane)
        self.assertEqual(set(lane_caps(lane, True, names)), names)
        self.assertEqual(lane, original)
        mutations = (
            lambda r: r["denials"].reverse(),
            lambda r: r["denials"].pop(),
            lambda r: r["denials"].append(r["denials"][0]),
            lambda r: r["caps"].update({denials[0]: {}}),
            lambda r: r["caps"].pop("builtin-denied"),
            lambda r: r["caps"].update({"invented": {}}),
            lambda r: r["denials"][0].update({"capture": None}),
            lambda r: r.update({"caps": []}),
            lambda r: r.update({"denials": {}}),
        )
        for mutate in mutations:
            altered = copy.deepcopy(lane)
            mutate(altered)
            with self.assertRaises(AssertionError):
                lane_caps(altered, True, names)


    def test_permanent_studio_frame_selection_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio selected static local numeric translation and native history\n'
        start = '      - name: Actual Studio selected mesh camera framing and native reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Selected camera framing evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R81_FRAME_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r81_frame_selected_tests::r81_native_selected_bounds_and_camera_reference '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r81-studio-frame-selected/frame-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r81-studio-frame-selected/verify-frame.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-frame-selected"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r81-studio-build-origin-v1'",
            "'schema':'tria-r81-native-frame-origin-v1'",
            "if 'R81_FRAME_NATIVE ' in x]==list(rows)",
            "if 'R81_FRAME_CONTROL ' in x]==[oracle]",
            "files['r81-frame-selected.glb']=={'bytes':1380",
            "len(expected)==23",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_native_selected_camera_frame' and r['allExact']",
            "r['actualTargetLanes']==2",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "n['files']==23 and n['completeCpuRgba']==7 and n['nativeReferenceOnly'] and n['centerRayOwnsChild'] and n['selectedVerticesInside'] and n['fullReferenceRestoreExact'] and n['emptyHasNoDraw']",
            "v['actualTarget'] and v['retainedHealthy'] and v['rawFiles']==84 and v['actualTypedDenials']==10 and v['centerPickSelectedMesh'] and v['pausedReturnFullExact'] and v['cameraOnly']",
            "assert r['browserEvidenceFiles']==168",
            "assert len(native)==23 and len(rawfiles)==168",
            "sum(p.suffix=='.rgba' for p in native)==7",
            "sum(p.suffix=='.json' for p in native)==8",
            "sum(p.suffix=='.glb' for p in native)==8",
            "sum(p.suffix=='.rgba' for p in rawfiles)==58",
            "sum(p.suffix=='.json' for p in rawfiles)==58",
            "sum(p.suffix=='.glb' for p in rawfiles)==52",
            "sum(p.is_file() for p in e.rglob('*'))==208",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r81-studio-frame-selected/**'", workflow)
        folder = ROOT / "scripts/r81-studio-frame-selected"
        pins = {
            "frame-browser.cjs": "b0f2826cb3646384d88f6e233d1e48fa2a6ebd160f659a6cebd1a079026e213e",
            "verify-frame.py": "3759cf5d2aeafae8a767c3936d94b7bc47af85ad21affea97bb7d62646bcdfce",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "frame-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-frame.py"), "--self-test"], text=True)
        self.assertIn("three bad CPU buffers, four bad IDs, three malformed GLBs and three wrong camera poses rejected", proof)

    def test_permanent_studio_node_rename_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio selected mesh camera framing and native reference\n'
        start = '      - name: Actual Studio undoable selected local node name and native reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Selected name edit evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R82_RENAME_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r82_node_rename_tests::r82_native_duplicate_names_existing_history_reference '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r82-studio-node-rename/rename-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r82-studio-node-rename/verify-rename.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-node-rename"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r82-studio-build-origin-v1'",
            "'schema':'tria-r82-native-rename-origin-v1'",
            "if 'R82_RENAME_NATIVE ' in x]==list(rows)",
            "if 'R82_RENAME_CONTROL ' in x]==[(n/'oracle.json').read_bytes()]",
            "files['r82-node-rename.glb']=={'bytes':1340",
            "files['r82-animated.glb']=={'bytes':1772",
            "len(expected)==24",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_selected_local_name_edit' and r['allExact']",
            "r['actualTargetLanes']==2",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "n['files']==24 and n['completeCpuRgba']==7 and n['nativeReferenceOnly'] and n['nameOnly'] and n['duplicateNamesDistinctIds'] and n['oneExistingHistoryCommand'] and n['completeUndoRedoExact']",
            "v['actualTarget'] and v['retainedHealthy'] and v['rawFiles']==121 and v['actualTypedDenials']==17 and v['completeNameOnlyEdit'] and v['nativeUndoRedoExact']",
            "assert r['browserEvidenceFiles']==242",
            "assert len(native)==24 and len(rawfiles)==242",
            "sum(p.suffix=='.rgba' for p in native)==7",
            "sum(p.suffix=='.json' for p in native)==8",
            "sum(p.suffix=='.glb' for p in native)==9",
            "sum(p.suffix=='.rgba' for p in rawfiles)==82",
            "sum(p.suffix=='.json' for p in rawfiles)==86",
            "sum(p.suffix=='.glb' for p in rawfiles)==74",
            "sum(p.is_file() for p in e.rglob('*'))==283",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r82-studio-node-rename/**'", workflow)
        folder = ROOT / "scripts/r82-studio-node-rename"
        pins = {
            "rename-browser.cjs": "694fb7e7fbf222e70017fbdb44e8e4be6edf4eb12de769c43a338d41c2127479",
            "verify-rename.py": "5645dc706c8679f1ef660350321f2fedc81da87ea666ad3417199213c1db3fa9",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "rename-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-rename.py"), "--self-test"], text=True)
        self.assertIn("malformed raw buffers, IDs and GLBs rejected; UTF-8 cap reference", proof)
    def test_permanent_studio_authored_roughness_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio undoable selected local node name and native reference\n'
        start = '      - name: Actual Studio undoable selected authored roughness and native reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Authored roughness evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R83_ROUGHNESS_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r83_authored_roughness_tests::r83_native_roughness_existing_history_reference '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r83-studio-authored-roughness/roughness-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r83-studio-authored-roughness/verify-roughness.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-authored-roughness"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r83-studio-build-origin-v1'",
            "'schema':'tria-r83-native-roughness-origin-v1'",
            "if 'R83_ROUGHNESS_NATIVE ' in x]==list(rows)",
            "if 'R83_ROUGHNESS_CONTROL ' in x]==[(n/'oracle.json').read_bytes()]",
            "files['r83-roughness.glb']=={'bytes':1436",
            "files['r83-animated.glb']=={'bytes':1868",
            "files['r83-unsupported.glb']=={'bytes':2288",
            "len(expected)==25",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_selected_authored_roughness' and r['allExact']",
            "r['actualTargetLanes']==2",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "n['files']==25 and n['completeCpuRgba']==7 and n['nativeReferenceOnly'] and n['completeMaterialOnlyEdit'] and n['uniqueAndSharedHandlesExact'] and n['temporaryOverrideNotAuthored'] and n['oneExistingHistoryCommand'] and n['completeUndoRedoExact']",
            "v['actualTarget'] and v['retainedHealthy'] and v['rawFiles']==169 and v['actualTypedDenials']==29 and v['completeMaterialOnlyEdit'] and v['nativeUndoRedoExact']",
            "assert r['browserEvidenceFiles']==338",
            "assert len(native)==25 and len(rawfiles)==338",
            "sum(p.suffix=='.rgba' for p in native)==7",
            "sum(p.suffix=='.json' for p in native)==8",
            "sum(p.suffix=='.glb' for p in native)==10",
            "sum(p.suffix=='.rgba' for p in rawfiles)==114",
            "sum(p.suffix=='.json' for p in rawfiles)==118",
            "sum(p.suffix=='.glb' for p in rawfiles)==106",
            "sum(p.is_file() for p in e.rglob('*'))==380",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r83-studio-authored-roughness/**'", workflow)
        folder = ROOT / "scripts/r83-studio-authored-roughness"
        pins = {
            "roughness-browser.cjs": "783b4626b2d8ffc5d1acbf9a6d2ddffb42be145f098d4e39a7a02b0e9c0c816c",
            "verify-roughness.py": "df73b53d6c101674515fc930ad4be457a5502f9ef05fd8733ecc7360ff43fa37",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r83_authored_roughness_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "946071447d4a1e00aceb0d44dde23b7d2081677207565624755d8742aa3f8fe3")
        subprocess.run(["node", "--check", str(folder / "roughness-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-roughness.py"), "--self-test"], text=True)
        self.assertIn("malformed raw buffers, IDs and GLBs rejected; exact represented noop and inventory", proof)


    def test_permanent_studio_hierarchy_find_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio undoable selected authored roughness and native reference\n'
        start = '      - name: Actual Studio accessible hierarchy find and native reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Hierarchy find evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R84_HIERARCHY_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r84_hierarchy_find_tests::r84_native_original_hierarchy_selection_history_reference '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r84-studio-hierarchy-find/find-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r84-studio-hierarchy-find/verify-find.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-hierarchy-find"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r84-studio-build-origin-v1'",
            "'schema':'tria-r84-native-hierarchy-origin-v1'",
            "if 'R84_HIERARCHY_NATIVE ' in x]==list(rows)",
            "if 'R84_HIERARCHY_CONTROL ' in x]==[(n/'oracle.json').read_bytes()]",
            "files['r84-hierarchy.glb']=={'bytes':1532",
            "len(expected)==30",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_accessible_hierarchy_find' and r['allExact']",
            "r['actualTargetLanes']==2",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "n['files']==30 and n['completeCpuRgba']==7 and n['completeNativeTreeJson']==7 and n['nativeReferenceOnly'] and n['duplicateNamesDistinctIds'] and n['completeSelectionExportExact'] and n['completeHideUndoExact']",
            "v['actualTarget'] and v['retainedHealthy'] and v['rawFiles']==75 and v['focusOnlyJumpCount']==6 and v['nativeSelectionOnlyOnActivation'] and v['zeroMatchSequentialSkip'] and v['retainedTombstoneUndoCount']",
            "assert r['browserEvidenceFiles']==150",
            "assert len(native)==30 and len(rawfiles)==150",
            "sum(p.suffix=='.rgba' for p in native)==7",
            "sum(p.suffix=='.json' for p in native)==15",
            "sum(p.suffix=='.glb' for p in native)==8",
            "sum(p.suffix=='.rgba' for p in rawfiles)==48",
            "sum(p.suffix=='.json' for p in rawfiles)==52",
            "sum(p.suffix=='.glb' for p in rawfiles)==50",
            "sum(p.is_file() for p in e.rglob('*'))==197",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r84-studio-hierarchy-find/**'", workflow)
        folder = ROOT / "scripts/r84-studio-hierarchy-find"
        pins = {
            "find-browser.cjs": "114a43b99af863c2979f081a67a3b5cc07b6febcbee8ed09ac9b96f937689913",
            "verify-find.py": "53f13ddfa45c14765a62401edde6d5787405aa37b714ddbb850f185ab17f03eb",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r84_hierarchy_find_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "6e4e4d1dd4582403ca7f7ded2f10563a9f6e37cb9c91aff31e59df08a2aaa37e")
        subprocess.run(["node", "--check", str(folder / "find-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-find.py"), "--self-test"], text=True)
        self.assertIn("malformed buffers, IDs, GLBs, order/selection and incorrect inventories rejected", proof)


    def test_permanent_studio_gizmo_cancel_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio accessible hierarchy find and native reference\n'
        start = '      - name: Actual Studio owner-isolated gizmo cancellation and native reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Gizmo cancellation evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R85_GIZMO_CANCEL_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r85_gizmo_cancel_tests::r85_native_existing_gizmo_cancel_and_history_reference '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r85-studio-gizmo-cancel/cancel-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r85-studio-gizmo-cancel/verify-cancel.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-gizmo-cancel"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r85-studio-build-origin-v1'",
            "'schema':'tria-r85-native-gizmo-cancel-origin-v1'",
            "if 'R85_CANCEL_NATIVE ' in x]==list(rows)",
            "if 'R85_CANCEL_CONTROL ' in x]==[(n/'oracle.json').read_bytes()]",
            "files['r85-gizmo-cancel.glb']=={'bytes':1392",
            "len(expected)==38",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_static_local_transactional_gizmo_cancel' and r['allExact']",
            "r['actualTargetLanes']==2",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "n['files']==38 and n['completeCpuRgba']==9 and n['completeNativeTreeJson']==9 and n['nativeReferenceOnly'] and n['exactCancelPreservesRedo'] and n['normalCommitOneHistory'] and n['underlyingCpuFramesExcludeOverlay']",
            "v['actualTarget'] and v['retainedNormalSingleHistory'] and v['actualTrustedInterrupts']==2 and v['redoBranchPreservedOnCancel'] and v['actualOwnerIsolation']==(v['view']=='mobile')",
            "assert [v['rawFiles'] for v in r['views']]==[103,106] and r['browserEvidenceFiles']==209",
            "assert len(native)==38 and len(rawfiles)==209",
            "sum(p.suffix=='.rgba' for p in native)==9",
            "sum(p.suffix=='.json' for p in native)==19",
            "sum(p.suffix=='.glb' for p in native)==10",
            "sum(p.suffix=='.rgba' for p in rawfiles)==67",
            "sum(p.suffix=='.json' for p in rawfiles)==71",
            "sum(p.suffix=='.glb' for p in rawfiles)==71",
            "sum(p.is_file() for p in e.rglob('*'))==264",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r85-studio-gizmo-cancel/**'", workflow)
        folder = ROOT / "scripts/r85-studio-gizmo-cancel"
        pins = {
            "cancel-browser.cjs": "62d4d45789adf67e21fa7dd08138b1ab59ea48942414d7b71ce2a495e3d2c9b9",
            "verify-cancel.py": "415e2e3f067ceef4796850f062bd1efb4bfbfac1fb3306f570a1bba6b88cd4c2",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r85_gizmo_cancel_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "48b66293f2083eea0984d621efa748e71b4030161c5cc4559a6e5369f4940f0a")
        subprocess.run(["node", "--check", str(folder / "cancel-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-cancel.py"), "--self-test"], text=True)
        self.assertIn("malformed raw, GLB and identity denied; exact route inventory", proof)


    def test_permanent_studio_local_ibl_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio owner-isolated gizmo cancellation and native reference\n'
        start = '      - name: Actual Studio reversible local environment lighting and native reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Local environment lighting evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R86_IBL_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r86_local_ibl_tests::r86_native_adoption_and_manual_restoration_reference '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r86-studio-local-ibl/ibl-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r86-studio-local-ibl/verify-ibl.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-local-ibl"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r86-studio-build-origin-v1'",
            "'schema':'tria-r86-native-local-ibl-origin-v1'",
            "if 'R86_IBL_NATIVE ' in x]==list(rows)",
            "if 'R86_IBL_CONTROL ' in x]==[(n/'oracle.json').read_bytes()]",
            "files['r86-local-ibl.glb']=={'bytes':1416",
            "files['r86-local-a.hdr']=={'bytes':77",
            "files['r86-local-b.hdr']=={'bytes':77",
            "files['r86-local-bad.hdr']=={'bytes':46",
            "len(expected)==60",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_reversible_local_ibl_and_persistent_source_status' and r['allExact']",
            "r['actualTargetLanes']==2",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "n['files']==60 and n['completeCpuRgba']==11 and n['completeNativeEnvironmentJson']==11 and n['nativeReferenceOnly'] and n['manualTwoOptionRestoreExact'] and n['validTwoHdrs'] and n['invalidAtomic'] and n['preservedRedo']",
            "v['actualTarget'] is True and v['nativeOwnedSourceStatus'] is True and v['originalStateAndRedoPreserved'] is True and v['actualHdrLoads']==2 and v['actualMalformedDenials']==1 and v['noticeExpiryObserved'] is True and v['retainedDownloads']==6",
            "assert [v['rawFiles'] for v in r['views']]==[51,51] and r['browserEvidenceFiles']==102",
            "assert {k:r['source'][k] for k in host}==host and r['studio']==origin['studio']",
            "assert len(native)==60 and len(rawfiles)==102",
            "sum(p.suffix=='.rgba' for p in native)==11",
            "sum(p.suffix=='.json' for p in native)==34",
            "sum(p.suffix=='.glb' for p in native)==12",
            "sum(p.suffix=='.hdr' for p in native)==3",
            "sum(p.suffix=='.rgba' for p in rawfiles)==30",
            "sum(p.suffix=='.json' for p in rawfiles)==36",
            "sum(p.suffix=='.glb' for p in rawfiles)==36",
            "sum(p.is_file() for p in e.rglob('*'))==179",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r86-studio-local-ibl/**'", workflow)
        folder = ROOT / "scripts/r86-studio-local-ibl"
        pins = {
            "ibl-browser.cjs": "26d2c30cc0f5e442745beede9b93817b699b22064ea023414d9a9c2db4753687",
            "verify-ibl.py": "df0b358d97ee47b9e5d9013dcda3166516ccad596907655fe54391027639b21a",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r86_local_ibl_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "083ef9abe4267d6c55bd3a5b61811578ac7b630b50b56ee2503a976b57156e81")
        subprocess.run(["node", "--check", str(folder / "ibl-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-ibl.py"), "--self-test"], text=True)
        self.assertIn("malformed buffers, GLBs, identity and omission transitions denied; exact inventory", proof)



    def test_permanent_studio_local_visibility_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio reversible local environment lighting and native reference\n'
        start = '      - name: Actual Studio non-destructive reversible local visibility and native reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Local visibility evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R87_VISIBILITY_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r87_local_visibility_tests::r87_native_existing_visibility_and_history_reference '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r87-studio-local-visibility/visibility-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r87-studio-local-visibility/verify-visibility-r101.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-local-visibility"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r87-studio-build-origin-v1'",
            "'schema':'tria-r87-native-visibility-origin-v1'",
            "if 'R87_VISIBILITY_NATIVE ' in x]==list(rows)",
            "if 'R87_VISIBILITY_CONTROL ' in x]==[(n/'oracle.json').read_bytes()]",
            "files['r87-local-visibility.glb']=={'bytes':1592",
            "files['r87-local-visibility-animated.glb']=={'bytes':2036",
            "len(expected)==92",
            "if k!='all-hidden' or x!='glb'",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            'test "$(cat "$E/native.exit")" = 0',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "r['classification']=='observed_non_destructive_reversible_local_visibility' and r['allExact']",
            "r['actualTargetLanes']==2",
            "r['headerExportContract']=='r101-captured-header-guard-v1'",
            "r['currentGuard']=={'bytes':32414,'sha256':'02e48a183b721df9969be467c80b0ca91b6060e928f8e7fb4423f96b340396f0'}",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2",
            "n=={'files':92,'completeCpuRgba':18,'completeGlb':17,'nativeReferenceOnly':True,'exactBindingsAndResourceCounts':True,'oneCommandPerToggle':True,'laterRenameRetained':True,'allHiddenRestored':True,'inheritedOwnVisibilityIndependent':True,'legacyDeleteControls':True}",
            "v['actualTarget'] is True and v['retainedLegacyTombstoneRenameUndo'] and v['nativeIdsStable'] and v['allHiddenRestore'] and v['inheritedOwnVisibility'] and v['actualTypedDenials']==13 and v['trustedPointerGuard'] and v['laterNamePreserved'] and v['downloads']==4",
            "assert [v['rawFiles'] for v in r['views']]==[155,155] and r['browserEvidenceFiles']==310",
            "assert {k:r['source'][k] for k in host}==host and r['studio']==origin['studio']",
            "assert len(native)==92 and len(rawfiles)==310",
            "assert all(p.is_file() and not p.is_symlink() for p in native+rawfiles)",
            "sum(p.suffix=='.rgba' for p in native)==18",
            "sum(p.suffix=='.json' for p in native)==55",
            "sum(p.suffix=='.glb' for p in native)==19",
            "sum(p.suffix=='.rgba' for p in rawfiles)==106",
            "sum(p.suffix=='.json' for p in rawfiles)==110",
            "sum(p.suffix=='.glb' for p in rawfiles)==94",
            "sum(p.is_file() for p in e.rglob('*'))==419",
            'trap finish EXIT',
            'sha256sum > SHA256SUMS',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertIn("- 'scripts/r87-studio-local-visibility/**'", workflow)
        folder = ROOT / "scripts/r87-studio-local-visibility"
        pins = {
            "visibility-browser.cjs": "56ca6c7018c9c85af3164a21fcceaceb431569658b90ab50edf3c3980c9cd4c2",
            "verify-visibility.py": "4d7b5e313720e43a709da888b6539f81ae03e5e8cced7df2064970281b0aff74",
            "verify-visibility-r101.py": "02e48a183b721df9969be467c80b0ca91b6060e928f8e7fb4423f96b340396f0",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r87_local_visibility_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "a2aefaaaf406968a36d08318a875cfb432b58b5d0edce482a503d5aaec909821")
        subprocess.run(["node", "--check", str(folder / "visibility-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-visibility.py"), "--self-test"], text=True)
        self.assertIn("malformed buffers, GLBs, duplicate IDs and inheritance denied; exact inventory", proof)
        current = subprocess.check_output([sys.executable, "-B", str(folder / "verify-visibility-r101.py"), "--self-test"], text=True)
        self.assertEqual(current, proof)


    def test_permanent_studio_clip_preview_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio non-destructive reversible local visibility and native reference\n'
        start = '      - name: Actual Studio scene-local imported clip preview policies and native reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Clip preview evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        native = ('env TRIA_R88_CLIP_PREVIEW_NATIVE_OUT="$E/native" cargo test --locked '
                  '--manifest-path apps/studio/Cargo.toml --lib '
                  'r88_clip_preview_tests::r88_native_default_ping_pong_and_independent_existing_preview_references '
                  '-- --exact --nocapture --test-threads=1')
        runner = ('node scripts/r88-studio-clip-preview/clip-preview-browser.cjs '
                  '"$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"')
        guard = ('python3 -B scripts/r88-studio-clip-preview/verify-clip-preview.py --expect desired '
                 '--raw "$E/actual.json" --runner-exit "$E/actual.exit" '
                 '--test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" '
                 '--origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" '
                 '--expected-host "$E/expected-host.json" --oracle "$E/native" '
                 '--native-origin "$E/native-origin.json" '
                 '--expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" '
                 '--expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" '
                 '--evidence "$E/raw"')
        for command in (native, runner, guard):
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(native), step.index(runner))
        self.assertLess(step.index(runner), step.index(guard))
        for exact in (
            "E=\"$RUNNER_TEMP/pages-browser-evidence/studio-clip-preview\"",
            "P=\"$ROOT/pages\"; B=\"$RUNNER_TEMP/studio-pages.build.json\"",
            "assert commit==os.environ['GITHUB_SHA']",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "'schema':'tria-r88-studio-build-origin-v1'",
            "'schema':'tria-r88-native-clip-preview-origin-v1'",
            "native_rows=[json.loads(x.split('R88_CLIP_PREVIEW_NATIVE ',1)[1]) for x in ls if 'R88_CLIP_PREVIEW_NATIVE ' in x]",
            "assert [x['name'] for x in native_rows]==list(rows)",
            "if 'R88_CLIP_PREVIEW_CONTROL ' in x]==[oracle]",
            "assert o['rows']==native_rows",
            "o['nativeReferenceOnly'] is True and o['defaultPingPongUnchanged'] is True and o['manualMotionSameClockAndCamera'] is True and o['samePosePixelReference'] is True and o['exactUnrelatedDocumentAndBindings'] is True and o['animatedStaticExportDenied'] is True and o['zeroClipStaticExport'] is True and o['singleClipRetained'] is True",
            "files['r88-no-clips.glb']=={'bytes':1788",
            "files['r88-one-clip.glb']=={'bytes':1952",
            "files['r88-two-clips.glb']=={'bytes':2100",
            "len(expected)==37",
            "files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}",
            "'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}",
            "test \"$(cat \"$E/native.exit\")\" = 0",
            "[[ \"$(cat \"$E/actual.exit\")\" = 0 && \"$(cat \"$E/guard.exit\")\" = 0 && ! -s \"$E/actual.stderr\" && ! -s \"$E/guard.stderr\" ]]",
            "r['classification']=='observed_local_clip_preview_policies' and r['allExact'] is True",
            "r['actualTargetLanes']==2",
            "r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==2",
            "n=={'files':37,'completeCpuRgba':16,'completeNativeSceneJson':16,'nativeReferenceOnly':True,'manualMotionSameClockAndCamera':True,'samePosePixelReferences':True,'defaultPingPongUnchanged':True,'exactUnrelatedDocumentAndBindings':True,'animatedStaticExportDenied':True,'zeroClipStaticExport':True}",
            "v=={'view':view,'actualTarget':True,'completeRows':34,'rawFiles':70,'actualTypedDenials':15,'actualTrustedPolicyChanges':7,'defaultPingPongRetained':True,'sameClockAllThreeModes':True,'clipSwitchAndFreshReset':True,'staticAndSingleRetained':True,'animatedStaticExportDenied':True,'inactivePreviewHidden':True,'noClipInspectorTabToSpeedActual':True,'noClipNavigationNoRender':True}",
            "assert r['browserEvidenceFiles']==140",
            "assert {k:r['source'][k] for k in host}==host and r['studio']==origin['studio']",
            "assert len(native)==37 and len(rawfiles)==140",
            "assert all(p.is_file() and not p.is_symlink() for p in native+rawfiles)",
            "sum(p.suffix=='.rgba' for p in native)==16",
            "sum(p.suffix=='.json' for p in native)==17",
            "sum(p.suffix=='.glb' for p in native)==4",
            "sum(p.suffix=='.rgba' for p in rawfiles)==68",
            "sum(p.suffix=='.json' for p in rawfiles)==68",
            "sum(p.suffix=='.glb' for p in rawfiles)==4",
            "assert len(meta)==17 and {p.name for p in e.iterdir() if p.is_file()}==meta",
            "sum(p.is_file() for p in e.rglob('*'))==194",
            "trap finish EXIT",
            "sha256sum > SHA256SUMS",
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host actual evidence")
        self.assertNotIn('fresh-v1-failure.json', step, "Ordinary Pages must observe current source, not reuse a failed rehearsal")
        self.assertIn("- 'scripts/r88-studio-clip-preview/**'", workflow)
        folder = ROOT / "scripts/r88-studio-clip-preview"
        pins = {
            "clip-preview-browser.cjs": "0019b10c89eb0d4fba58a30acdc99ed187dcdcdeb186cc5f1d29a07c627d47ae",
            "verify-clip-preview.py": "5f1424a4633c2a8aabd527cab4139796a7b45760842f0a300cab035003bdbcb3",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r88_clip_preview_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "7257611432c1896b511f3c34cfd241cbfe04ab8aa43c915666b71cddc9c8529f")
        subprocess.run(["node", "--check", str(folder / "clip-preview-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-clip-preview.py"), "--self-test"], text=True)
        self.assertIn("malformed GLBs and uniform CPU buffer rejected; exact native/browser/policy/typed denial inventories", proof)


    def test_permanent_studio_local_scale_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio scene-local imported clip preview policies and native reference\n'
        start = '      - name: Actual Studio positive parent-local scale and native subtree reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Local scale evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        commands = (
            "capture \"$E/native.stdout\" \"$E/native.stderr\" \"$E/native.exit\" env TRIA_R89_LOCAL_SCALE_NATIVE_OUT=\"$E/native\" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r89_local_scale_tests::r89_native_positive_local_scale_existing_history_and_subtree_reference -- --exact --nocapture --test-threads=1",
            "capture \"$E/actual.json\" \"$E/actual.stderr\" \"$E/actual.exit\" node scripts/r89-studio-local-scale/scale-browser.cjs \"$ROOT\" \"$ROOT\" \"$P\" \"$B\" \"$E/origin.json\" \"$E/native\" \"$E/raw\"",
            "capture \"$E/receipt.json\" \"$E/guard.stderr\" \"$E/guard.exit\" python3 -B scripts/r89-studio-local-scale/verify-scale.py --expect desired --raw \"$E/actual.json\" --runner-exit \"$E/actual.exit\" --test-source \"$ROOT\" --build-source \"$ROOT\" --pages \"$P\" --binding \"$B\" --origin \"$E/origin.json\" --expected-origin-sha \"$(sha256sum \"$E/origin.json\" | cut -d ' ' -f 1)\" --expected-host \"$E/expected-host.json\" --oracle \"$E/native\" --native-origin \"$E/native-origin.json\" --expected-oracle-sha \"$(sha256sum \"$E/native/oracle.json\" | cut -d ' ' -f 1)\" --expected-native-origin-sha \"$(sha256sum \"$E/native-origin.json\" | cut -d ' ' -f 1)\" --evidence \"$E/raw\"",
        )
        self.assertEqual(len(commands), 3)
        for command in commands:
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(commands[0]), step.index(commands[1]))
        self.assertLess(step.index(commands[1]), step.index(commands[2]))
        for exact in (
            "E=\"$RUNNER_TEMP/pages-browser-evidence/studio-local-scale\"",
            "P=\"$ROOT/pages\"; B=\"$RUNNER_TEMP/studio-pages.build.json\"",
            "if ! (cd \"$E\" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi",
            "trap finish EXIT",
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "origin={'schema':'tria-r89-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            "test \"$(cat \"$E/native.exit\")\" = 0",
            "assert len(wanted)==38 and {p.name for p in n.iterdir()}==wanted and all(p.is_file() and not p.is_symlink() for p in n.iterdir())",
            "assert [x.split('R89_SCALE_NATIVE ',1)[1] for x in ls if 'R89_SCALE_NATIVE ' in x]==list(rows)",
            "assert [x.split('R89_SCALE_CONTROL ',1)[1].encode() for x in ls if 'R89_SCALE_CONTROL ' in x]==[oracle]",
            "assert o['rows']==list(rows) and all(o[k] is True for k in ('oneExistingHistoryCommand','nativeReferenceOnly','completeSubtreeEdgeWitnesses','allFourSourceVariantsAdmitted','exactUnrelatedDocumentAndBindings','fullRestoreExact'))",
            "assert {k:files[f'r89-local-scale-{k}.glb'] for k in wire}==wire",
            "ori={'schema':'tria-r89-native-local-scale-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}",
            "[[ \"$(cat \"$E/actual.exit\")\" = 0 && \"$(cat \"$E/guard.exit\")\" = 0 && ! -s \"$E/actual.stderr\" && ! -s \"$E/guard.stderr\" ]]",
            "assert r['schema']=='tria-r89-studio-local-scale-receipt-v1' and r['classification']=='observed_positive_parent_local_scale' and r['allExact'] is True and r['actualTargetLanes']==2",
            "assert r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "assert a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==2",
            "n=r['native'];ids=n['freshNodeIds'];assert len(ids)==8 and ids==sorted(set(ids)) and all(type(x) is int and 0<x<2**53 for x in ids)",
            "assert {k:v for k,v in n.items() if k!='freshNodeIds'}=={'files':38,'completeCpuRgba':11,'completeSceneJson':11,'completeGlb':11,'exactAuthoredWires':4,'nativeReferenceOnly':True,'oneExistingHistoryCommand':True,'completeSubtreeEdgeWitnesses':True,'translationRetained':True,'completeUndoRedoExact':True,'exactUnrelatedDocumentAndBindings':True}",
            "assert v['nativeIds']==l['ids'] and v['freshIds']==l['freshIds'] and len(v['nativeIds'])==len(v['freshIds'])==4 and v['nativeIds']+v['freshIds']==sorted(set(v['nativeIds']+v['freshIds']))",
            "assert {k:x for k,x in v.items() if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':True,'completeRows':74,'rawFiles':216,'actualTypedDenials':32,'nativeHistoryExact':True,'legacyTranslationGizmoHistoryRetained':True,'actualPointerOwnerCancellationRetained':True,'scaleOnlyFullJsonBinExact':True,'subtreeAndHiddenDescendantDenials':True,'staleDraftReset':True,'inactiveTabOrderRetained':True}",
            "assert l['want'] is True and len(l['denials'])==32 and l['downloads']==0",
            "assert r['browserEvidenceFiles']==432",
            "assert {k:r['source'][k] for k in host}==host and {k:a['source'][k] for k in host}==host and r['studio']==a['source']['built']==origin['studio']",
            "assert len(native)==38 and len(rawfiles)==432",
            "assert sum(p.suffix=='.rgba' for p in native)==11",
            "assert sum(p.suffix=='.json' for p in native)==12",
            "assert sum(p.suffix=='.glb' for p in native)==15",
            "assert sum(p.suffix=='.rgba' for p in rawfiles)==148",
            "assert sum(p.suffix=='.json' for p in rawfiles)==148",
            "assert sum(p.suffix=='.glb' for p in rawfiles)==136",
            "assert len(meta)==17 and {p.name for p in e.iterdir() if p.is_file()}==meta",
            "assert sum(p.is_file() for p in e.rglob('*'))==487",
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host current observations")
        self.assertNotIn('old-independent-replay', step, "Historical failed guard replay is not current runtime")
        self.assertIn("- 'scripts/r89-studio-local-scale/**'", workflow)
        folder = ROOT / "scripts/r89-studio-local-scale"
        pins = {
            "scale-browser.cjs": "39f3d6af9f51795ce606b38ab40031268c88fac3dc288068703ba2ac560f8223",
            "verify-scale.py": "c356e0dbd13aefdccf7401f9254753bfce68fc4a742cb01de934f3e07b23c28d",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r89_local_scale_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "2c50cdb5bcc2fd367039975063219ac27c921937b8807cdbd808f32a42313b82")
        subprocess.run(["node", "--check", str(folder / "scale-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-scale.py"), "--self-test"], text=True)
        self.assertIn("R89 local scale pure fixture edges and fixed evidence inventory: PASS", proof)


    def test_permanent_studio_local_rotation_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio positive parent-local scale and native subtree reference\n'
        start = '      - name: Actual Studio precise authored parent-local rotation and native subtree reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Local rotation evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        commands = (
            "capture \"$E/native.stdout\" \"$E/native.stderr\" \"$E/native.exit\" env TRIA_R90_LOCAL_ROTATION_NATIVE_OUT=\"$E/native\" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r90_local_rotation_tests::r90_native_local_rotation_existing_history_and_subtree_reference -- --exact --nocapture --test-threads=1",
            "capture \"$E/actual.json\" \"$E/actual.stderr\" \"$E/actual.exit\" node scripts/r90-studio-local-rotation/rotation-browser.cjs \"$ROOT\" \"$ROOT\" \"$P\" \"$B\" \"$E/origin.json\" \"$E/native\" \"$E/raw\"",
            "capture \"$E/receipt.json\" \"$E/guard.stderr\" \"$E/guard.exit\" python3 -B scripts/r90-studio-local-rotation/verify-rotation.py --expect desired --raw \"$E/actual.json\" --runner-exit \"$E/actual.exit\" --test-source \"$ROOT\" --build-source \"$ROOT\" --pages \"$P\" --binding \"$B\" --origin \"$E/origin.json\" --expected-origin-sha \"$(sha256sum \"$E/origin.json\" | cut -d ' ' -f 1)\" --expected-host \"$E/expected-host.json\" --oracle \"$E/native\" --native-origin \"$E/native-origin.json\" --expected-oracle-sha \"$(sha256sum \"$E/native/oracle.json\" | cut -d ' ' -f 1)\" --expected-native-origin-sha \"$(sha256sum \"$E/native-origin.json\" | cut -d ' ' -f 1)\" --evidence \"$E/raw\"",
        )
        self.assertEqual(len(commands), 3)
        for command in commands:
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(commands[0]), step.index(commands[1]))
        self.assertLess(step.index(commands[1]), step.index(commands[2]))
        for exact in (
            "E=\"$RUNNER_TEMP/pages-browser-evidence/studio-local-rotation\"",
            "P=\"$ROOT/pages\"; B=\"$RUNNER_TEMP/studio-pages.build.json\"",
            "if ! (cd \"$E\" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi",
            "trap finish EXIT",
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "origin={'schema':'tria-r90-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            "test \"$(cat \"$E/native.exit\")\" = 0",
            "assert len(wanted)==35 and {p.name for p in n.iterdir()}==wanted and all(p.is_file() and not p.is_symlink() for p in n.iterdir())",
            "assert [x.split('R90_ROTATION_NATIVE ',1)[1] for x in ls if 'R90_ROTATION_NATIVE ' in x]==list(rows)",
            "assert [x.split('R90_ROTATION_CONTROL ',1)[1].encode() for x in ls if 'R90_ROTATION_CONTROL ' in x]==[oracle]",
            "assert o['rows']==list(rows) and all(o[k] is True for k in ('oneExistingHistoryCommand','nativeReferenceOnly','allFourSourceVariantsAdmitted','exactUnrelatedDocumentAndBindings','fullRestoreExact','antipodalMatrixExact','finiteWorldOverflowAndSingularDescendantWitnesses'))",
            "assert {k:files[f'r90-local-rotation-{k}.glb'] for k in wire}==wire",
            "ori={'schema':'tria-r90-native-local-rotation-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}",
            "[[ \"$(cat \"$E/actual.exit\")\" = 0 && \"$(cat \"$E/guard.exit\")\" = 0 && ! -s \"$E/actual.stderr\" && ! -s \"$E/guard.stderr\" ]]",
            "assert r['schema']=='tria-r90-studio-local-rotation-receipt-v1' and r['classification']=='observed_precise_parent_local_rotation' and r['allExact'] is True and r['actualTargetLanes']==2",
            "assert r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "assert a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==2",
            "n=r['native'];ids=n['freshNodeIds'];assert len(ids)==8 and ids==sorted(set(ids)) and all(type(x) is int and 0<x<2**53 for x in ids)",
            "assert {k:v for k,v in n.items() if k!='freshNodeIds'}=={'antipodalMatrixExact': True, 'completeCpuRgba': 10, 'completeGlb': 10, 'completeSceneJson': 10, 'completeUndoRedoExact': True, 'exactAuthoredWires': 4, 'files': 35, 'finiteWorldOverflowAndSingularDescendantWitnesses': True, 'nativeReferenceOnly': True, 'oneExistingHistoryCommand': True, 'translationScaleRetained': True}",
            "assert v['nativeIds']==l['ids'] and v['freshIds']==l['freshIds'] and len(v['nativeIds'])==len(v['freshIds'])==4 and v['nativeIds']+v['freshIds']==sorted(set(v['nativeIds']+v['freshIds']))",
            "assert {k:x for k,x in v.items() if k not in ('nativeIds','freshIds')}=={'actualPointerOwnerCancellationRetained': True, 'actualTarget': True, 'antipodalNoOp': True, 'completeRows': 73, 'hiddenSingularDescendantDenial': True, 'inactiveTabOrderRetained': True, 'legacyTranslationScaleGizmoRetained': True, 'rawFiles': 213, 'rotationOnlyFullJsonBinExact': True, 'typedDenials': 30, 'view':view}",
            "assert l['want'] is True and len(l['denials'])==30 and l['downloads']==0",
            "assert r['browserEvidenceFiles']==426",
            "assert {k:r['source'][k] for k in host}==host and {k:a['source'][k] for k in host}==host and r['studio']==a['source']['built']==origin['studio']",
            "assert len(native)==35 and len(rawfiles)==426",
            "assert sum(p.suffix=='.rgba' for p in native)==10",
            "assert sum(p.suffix=='.json' for p in native)==11",
            "assert sum(p.suffix=='.glb' for p in native)==14",
            "assert sum(p.suffix=='.rgba' for p in rawfiles)==146",
            "assert sum(p.suffix=='.json' for p in rawfiles)==146",
            "assert sum(p.suffix=='.glb' for p in rawfiles)==134",
            "assert len(meta)==17 and {p.name for p in e.iterdir() if p.is_file()}==meta",
            "assert sum(p.is_file() for p in e.rglob('*'))==478",
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host current observations")
        self.assertNotIn('old-independent-replay', step, "Historical failed guard replay is not current runtime")
        self.assertIn("- 'scripts/r90-studio-local-rotation/**'", workflow)
        folder = ROOT / "scripts/r90-studio-local-rotation"
        pins = {
            "rotation-browser.cjs": "d806a51c6a5b357948d8332ee6bcde74fc6d5721b92ace096b84f1bdfd888f16",
            "verify-rotation.py": "1bdf12d971156aafbfb85c62a19fe024eb138bab3bc864d28c0f1837d70a0802",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r90_local_rotation_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "7152930b2acfa2028d8b76722a4659943a42e4d9f69d12ba2ec334185b6bc857")
        subprocess.run(["node", "--check", str(folder / "rotation-browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-rotation.py"), "--self-test"], text=True)
        self.assertIn("R90 local rotation pure fixture edge and fixed evidence inventory: PASS", proof)


    def test_permanent_studio_authored_base_color_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio precise authored parent-local rotation and native subtree reference\n'
        start = '      - name: Actual Studio undoable selected authored base color and native linear reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Authored base color evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        commands = (
            "capture \"$E/native.stdout\" \"$E/native.stderr\" \"$E/native.exit\" env TRIA_R91_BASE_COLOR_NATIVE_OUT=\"$E/native\" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r91_authored_base_color_tests::r91_native_base_color_existing_history_linear_reference -- --exact --nocapture --test-threads=1",
            "capture \"$E/actual.json\" \"$E/actual.stderr\" \"$E/actual.exit\" node scripts/r91-studio-authored-base-color/browser.cjs \"$ROOT\" \"$ROOT\" \"$P\" \"$B\" \"$E/origin.json\" \"$E/native\" \"$E/raw\"",
            "capture \"$E/receipt.json\" \"$E/guard.stderr\" \"$E/guard.exit\" python3 -B scripts/r91-studio-authored-base-color/verify.py --expect desired --raw \"$E/actual.json\" --runner-exit \"$E/actual.exit\" --test-source \"$ROOT\" --build-source \"$ROOT\" --pages \"$P\" --binding \"$B\" --origin \"$E/origin.json\" --expected-origin-sha \"$(sha256sum \"$E/origin.json\" | cut -d ' ' -f 1)\" --expected-host \"$E/expected-host.json\" --oracle \"$E/native\" --native-origin \"$E/native-origin.json\" --expected-oracle-sha \"$(sha256sum \"$E/native/oracle.json\" | cut -d ' ' -f 1)\" --expected-native-origin-sha \"$(sha256sum \"$E/native-origin.json\" | cut -d ' ' -f 1)\" --evidence \"$E/raw\"",
        )
        self.assertEqual(len(commands), 3)
        for command in commands:
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(commands[0]), step.index(commands[1]))
        self.assertLess(step.index(commands[1]), step.index(commands[2]))
        for exact in (
            "E=\"$RUNNER_TEMP/pages-browser-evidence/studio-authored-base-color\"",
            "P=\"$ROOT/pages\"; B=\"$RUNNER_TEMP/studio-pages.build.json\"",
            "test ! -e \"$E\"",
            "if ! (cd \"$E\" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi",
            "trap finish EXIT",
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "verify_binding(root,names,'studio',record,{STUDIO:studio})",
            "static=collect_pages_static(root,names);verify_output(static,pages,validate_landing(static))",
            "assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "assert run>0 and attempt>0 and job=='build'",
            "origin={'schema':'tria-r91-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            "test \"$(cat \"$E/native.exit\")\" = 0",
            "assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')",
            "assert p.is_file() and not p.is_symlink() and p.resolve()==p,p",
            "n=e/'native';rows=['before', 'roughness-edited', 'roughness-undo', 'roughness-redo', 'roughness-restored', 'temporary', 'temporary-reset', 'reference-edited', 'reference-undo', 'reference-redo', 'fresh']",
            "wire={'r91-base-color.glb': {'bytes': 1444, 'sha256': '8e16013fd705ca52dcfa08c3e0e9d347ffec5056db9c15ba60d260032253f741'}, 'r91-animated.glb': {'bytes': 1876, 'sha256': '952c9716f5b3746442087271d8fa92f0f07e5f725dbb06fb5382afa0a771eb7e'}, 'r91-unsupported.glb': {'bytes': 2300, 'sha256': '91a2256440f2f9df8b833581a5d15e40cddf0b09befd90518497279f86a8b3f0'}}",
            "assert len(wanted)==37 and {p.name for p in n.iterdir()}==wanted and all(p.is_file() and not p.is_symlink() for p in n.iterdir())",
            "assert read_regular(e/'native.exit')==b'0\\n'",
            "assert [x.split('R91_BASE_COLOR_NATIVE ',1)[1] for x in ls if 'R91_BASE_COLOR_NATIVE ' in x]==rows",
            "assert [x.split('R91_BASE_COLOR_CONTROL ',1)[1].encode() for x in ls if 'R91_BASE_COLOR_CONTROL ' in x]==[oracle]",
            "assert o['schema']=='tria-r91-native-base-color-reference-v1' and o['viewport']==[128,96] and o['rows']==rows",
            "assert all(o[k] is True for k in ('oneExistingHistoryCommand','nativeReferenceOnly','uniqueAndSharedHandlesExact','temporaryOverrideNotAuthored','oldRoughnessHistoryExact','earlierFrameImmutable','completeUndoRedoExact','animatedStaticExportDenied','unsupportedBindingsAdmitted'))",
            "assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)==1",
            "assert {k:files[k] for k in wire}==wire",
            "ori={'schema':'tria-r91-native-base-color-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}",
            "[[ \"$(cat \"$E/actual.exit\")\" = 0 && \"$(cat \"$E/guard.exit\")\" = 0 && ! -s \"$E/actual.stderr\" && ! -s \"$E/guard.stderr\" ]]",
            "assert set(r)=={'actualTargetLanes','allExact','browserEvidenceFiles','classification','native','noJs','raw','scope','source','studio','views'}",
            "assert r['classification']=='observed_selected_authored_base_color' and r['allExact'] is True and r['actualTargetLanes']==2",
            "assert r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "assert a['schema']=='tria-r91-studio-authored-base-color-v1' and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==len(a['noJs'])==2",
            "assert {k:v for k,v in n.items() if k!='freshNodeIds'}=={'files':37,'completeCpuRgba':11,'nativeReferenceOnly':True,'oldRoughnessHistoryExact':True,'completeMaterialOnlyEdit':True,'completeUndoRedoExact':True}",
            "denials=['builtin-denied', 'animated-denied', 'multi-denied', 'unlit-denied', 'texture-denied', 'no-target', 'shared-a-denied', 'shared-b-denied', 'temporary-denied', 'active-drag', 'stale-selection', 'stale-after-apply', 'wrong-id', 'unknown-id', 'wrong-expected', 'rounded-stale-expected', 'no-op', 'rounded-noop', 'negative-id', 'fractional-id', 'oversize-id', 'nan-id', 'infinite-id', 'negative-next', 'over-one-next', 'negative-rounded-zero', 'over-one-rounded', 'nan-next', 'infinite-next', 'negative-expected', 'over-one-expected', 'nan-expected', 'prior-id', 'hidden-ancestor', 'deleted-shared', 'detached-share-denied']",
            "assert len(r['views'])==len(a['lanes'])==2",
            "assert v=={'view':view,'actualTarget':True,'completeRows':78,'rawFiles':232,'typedDenials':36,'retainedHealthy':True,'completeMaterialOnlyEdit':True,'nativeUndoRedoExact':True}",
            "assert l['view']==view and l['want'] is True and len(l['denials'])==36 and [d['name'] for d in l['denials']]==denials and l['downloadCount']==len(l['downloads'])==4",
            "all_ids=l['ids']+l['freshIds'];assert len(l['ids'])==len(l['freshIds'])==4 and all_ids==sorted(set(all_ids)) and all(type(x) is int and 0<x<2**53 for x in all_ids)",
            "assert r['browserEvidenceFiles']==464",
            "assert {k:r['source'][k] for k in host}==host and {k:a['source'][k] for k in host}==host and r['studio']==a['source']['built']==origin['studio']",
            "assert origin['source']=={'commit':host['commit'],'tree':host['tree']} and origin['compileOrigin']=={k:host[k] for k in ('runId','attempt','job')}",
            "assert c==os.environ['GITHUB_SHA']==host['commit']==host['buildCommit'] and t==host['tree']==host['buildTree'] and not g('status','--porcelain','--untracked-files=no')",
            "assert (len(sb),hashlib.sha256(sb).hexdigest())==(built['bytes'],built['sha256']) and (len(bb),hashlib.sha256(bb).hexdigest())==(built['bindingBytes'],built['bindingSha256'])",
            "assert len(native)==37 and len(rawfiles)==464 and len(native)+len(rawfiles)==501",
            "assert all(p.is_file() and not p.is_symlink() for p in native+rawfiles)",
            "assert sum(p.suffix=='.rgba' for p in native)==11",
            "assert sum(p.suffix=='.json' for p in native)==12",
            "assert sum(p.suffix=='.glb' for p in native)==14",
            "assert sum(p.suffix=='.rgba' for p in rawfiles)==156",
            "assert sum(p.suffix=='.json' for p in rawfiles)==160",
            "assert sum(p.suffix=='.glb' for p in rawfiles)==148",
            "assert len(meta)==17 and {p.name for p in e.iterdir() if p.is_file()}==meta",
            "assert sum(p.is_file() for p in e.rglob('*'))==518",
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host current observations")
        self.assertNotIn('corrected-host/', step, "Isolated proof helpers are not permanent runtime")
        self.assertIn("- 'scripts/r91-studio-authored-base-color/**'", workflow)
        folder = ROOT / "scripts/r91-studio-authored-base-color"
        pins = {
            "browser.cjs": "63d96083c6bb246310bdc4c457bbec6215c094ab7226aff9fe66f025e8b3aa51",
            "verify.py": "02ad62faede3254d970df70a50e5ffdd3a2309608ac45f63f01843546b473283",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r91_authored_base_color_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "efb185c3f0e13eb4b42ce1f6abb36f325d30591c892f2cf6cf0ee29837e0a3aa")
        subprocess.run(["node", "--check", str(folder / "browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify.py"), "--self-test"], text=True)
        self.assertIn("R91 parser-only: strict scalar/vector, raw and IDs; represented boundaries and evidence inventory. No runtime claim.", proof)


    def test_permanent_studio_hierarchy_disclosure_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio undoable selected authored base color and native linear reference\n'
        start = '      - name: Actual Studio view-only hierarchy disclosure and native parent history reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Hierarchy disclosure evidence must reuse the existing fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        for exact in (
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "assert run>0 and attempt>0 and job=='build'",
            "origin={'schema':'tria-r92-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            'capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R92_HIERARCHY_DISCLOSURE_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r92_hierarchy_disclosure_tests::r92_native_hierarchy_disclosure_existing_parent_and_history_reference -- --exact --nocapture --test-threads=1',
            "assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')",
            'assert p.is_file() and not p.is_symlink() and p.resolve()==p,p',
            'assert len(wanted)==38 and {p.name for p in n.iterdir()}==wanted and all(p.is_file() and not p.is_symlink() for p in n.iterdir())',
            "assert read_regular(e/'native.exit')==b'0\\n'",
            "assert [x.split('R92_HIERARCHY_DISCLOSURE_NATIVE ',1)[1] for x in ls if 'R92_HIERARCHY_DISCLOSURE_NATIVE ' in x]==rows",
            "assert [x.split('R92_HIERARCHY_DISCLOSURE_CONTROL ',1)[1].encode() for x in ls if 'R92_HIERARCHY_DISCLOSURE_CONTROL ' in x]==[oracle]",
            "assert o['schema']=='tria-r92-native-hierarchy-disclosure-reference-v1' and o['viewport']==[128,96] and o['rows']==rows",
            "assert all(o[k] is True for k in ('nativeReferenceOnly','actualParentDepth20','legacyCappedDepth17','selectionExportExact','visibilityAndTombstoneUndoExact','freshSceneExact'))",
            "assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)==1",
            'assert {k:files[k] for k in wire}==wire',
            "ori={'schema':'tria-r92-native-hierarchy-disclosure-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}",
            'capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r92-studio-hierarchy-disclosure/browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"',
            'capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r92-studio-hierarchy-disclosure/verify.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" --evidence "$E/raw"',
            "assert set(r)=={'actualTargetLanes','allExact','browserEvidenceFiles','classification','native','noJs','raw','scope','source','studio','views'}",
            "assert r['classification']=='observed_view_only_hierarchy_disclosure' and r['allExact'] is True and r['actualTargetLanes']==2",
            "assert r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "assert a['schema']=='tria-r92-studio-hierarchy-disclosure-v1' and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==len(a['noJs'])==2",
            "assert {k:v for k,v in n.items() if k!='freshNodeIds'}=={'files':38,'completeCpuRgba':9,'nativeReferenceOnly':True,'trueDepth20':True,'legacyDepth17':True,'selectionExportsExact':True,'visibilityAndTombstoneUndoExact':True}",
            "assert len(r['views'])==len(a['lanes'])==2",
            "assert {k:x for k,x in v.items() if k not in ('nativeRowIds','freshIds')}=={'view':view,'actualTarget':True,'retainedHealthy':True,'actualDepth20':True,'unfoldedAncestorFind':True,'viewOnlyRgbaDocumentGlbSerialExact':True,'nativeSelectionOnActivationOnly':True,'visibilityAndTombstoneUndoExact':True,'twoIndependentFolds':True,'freshAllExpanded':True,'rawFiles':88}",
            "assert l['view']==view and l['want'] is True and set(l['caps'])==set(common+desired) and l['downloadCount']==len(l['downloads'])==2",
            "assert l['actions']['clear']['rect']['height']>=44 and all(l['actions'][k]['rect']['height']>=44 for k in ('fold','unfold','foldAgain'))",
            "assert r['browserEvidenceFiles']==176",
            "assert {k:r['source'][k] for k in host}==host and {k:a['source'][k] for k in host}==host and r['studio']==a['source']['built']==built",
            "assert origin['source']=={'commit':host['commit'],'tree':host['tree']} and origin['compileOrigin']=={k:host[k] for k in ('runId','attempt','job')}",
            "assert c==os.environ['GITHUB_SHA']==host['commit']==host['buildCommit'] and t==host['tree']==host['buildTree'] and not g('status','--porcelain','--untracked-files=no')",
            "assert (len(sb),hashlib.sha256(sb).hexdigest())==(built['bytes'],built['sha256']) and (len(bb),hashlib.sha256(bb).hexdigest())==(built['bindingBytes'],built['bindingSha256'])",
            'assert len(native)==38 and len(rawfiles)==176 and len(native)+len(rawfiles)==214',
            'assert all(p.is_file() and not p.is_symlink() for p in native+rawfiles)',
            "assert sum(p.suffix=='.rgba' for p in native)==9",
            "assert sum(p.suffix=='.json' for p in native)==19",
            "assert sum(p.suffix=='.glb' for p in native)==10",
            "assert sum(p.suffix=='.rgba' for p in rawfiles)==58",
            "assert sum(p.suffix=='.json' for p in rawfiles)==60",
            "assert sum(p.suffix=='.glb' for p in rawfiles)==58",
            "expected={f'{v}-{k}.{x}'for v in ('desktop','mobile')for k in common+desired for x in ('rgba','json')}|{f'{v}-{k}.glb'for v in ('desktop','mobile')for k in common+desired if k!='builtin'}|{f'{v}-before-download.{x}'for v in ('desktop','mobile')for x in ('json','glb')}",
            'assert len(expected)==176 and {p.name for p in rawfiles}==expected',
            "meta={'expected-host.json','origin.json','rustc.txt','cargo.txt','node.txt','npm.txt','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit'}",
            'assert len(meta)==17 and {p.name for p in e.iterdir() if p.is_file()}==meta',
            "assert sum(p.is_file() for p in e.rglob('*'))==231",
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host current observations")
        self.assertNotIn('corrected-host/', step, "Isolated proof helpers are not permanent runtime")
        self.assertIn("- 'scripts/r92-studio-hierarchy-disclosure/**'", workflow)
        folder = ROOT / "scripts/r92-studio-hierarchy-disclosure"
        pins = {
            "browser.cjs": "04c9515568f59cec0e3d8f091fc694ada86a929df2cdd38eb1a444781932af13",
            "verify.py": "806103e9f98031f2dbaacaadade47ea37a094c45aeac60a4f4f03bea53d9c75b",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r92_hierarchy_disclosure_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "111b2c1f96890c5d3aa24d409d44ff03a7bcae058f0a77ba2383089d4c8f7f33")
        subprocess.run(["node", "--check", str(folder / "browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify.py"), "--self-test"], text=True)
        self.assertIn("R92 pure parser contracts reject malformed buffers/IDs/GLBs/tree/selection and incomplete inventories. No runtime claim.", proof)


    def test_permanent_studio_frame_group_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio view-only hierarchy disclosure and native parent history reference\n'
        start = '      - name: Actual Studio selected meshless group camera framing and native visible-bound reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Group camera framing must reuse the existing bound fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        for exact in (
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "assert run>0 and attempt>0 and job=='build'",
            "origin={'schema':'tria-r93-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            'capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R93_FRAME_GROUP_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r93_frame_group_tests::r93_native_visible_group_bounds_existing_camera_reference -- --exact --nocapture --test-threads=1',
            "assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')",
            'assert p.is_file() and not p.is_symlink() and p.resolve()==p,p',
            "n=e/'native';rows=['whole', 'hidden', 'child-prepared', 'child-framed', 'child-returned', 'group-prepared', 'reference-framed', 'reference-restored', 'empty', 'group-hidden', 'group-visible-restored', 'fresh']",
            "wire={'r93-frame-group.glb':{'bytes':2100,'sha256':'d0f0b5bc6e9d81c7e9089e9ea4d06ec5ed6901848f11a0e0874f5c2ada859e1b'}}",
            "wanted={f'{k}.{x}' for k in rows for x in ('rgba','json','glb','tree.json')}|{'oracle.json'}|set(wire)",
            'assert len(wanted)==50 and {p.name for p in n.iterdir()}==wanted and all(p.is_file() and not p.is_symlink() for p in n.iterdir())',
            "assert read_regular(e/'native.exit')==b'0\\n'",
            "assert [x.split('R93_FRAME_GROUP_NATIVE ',1)[1] for x in ls if 'R93_FRAME_GROUP_NATIVE ' in x]==rows",
            "assert [x.split('R93_FRAME_GROUP_CONTROL ',1)[1].encode() for x in ls if 'R93_FRAME_GROUP_CONTROL ' in x]==[oracle]",
            "assert o['schema']=='tria-r93-native-frame-group-reference-v1' and o['viewport']==[128,96] and o['rows']==rows",
            "assert all(o[k] is True for k in ('nativeReferenceOnly','actualDirectMeshFrameReturn','meshlessGroupDirectDenied','hiddenAndOutsideExcluded','allGroupVerticesInside','cameraOnlyDocumentGlbTreeExact','fullReferenceRestoreExact','visibilityUndoAndFreshExact'))",
            "assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)==1",
            'assert {k:files[k] for k in wire}==wire',
            "ori={'schema':'tria-r93-native-frame-group-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}",
            'capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r93-studio-frame-group/browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"',
            'capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r93-studio-frame-group/verify-frame-group.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" --evidence "$E/raw"',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "assert set(r)=={'actualTargetLanes','allExact','browserEvidenceFiles','classification','native','noJs','raw','scope','source','studio','views'}",
            "assert r['classification']=='observed_meshless_group_camera_frame' and r['allExact'] is True and r['actualTargetLanes']==2",
            "assert r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "assert a['schema']=='tria-r93-studio-frame-group-v1' and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==len(a['noJs'])==2",
            "assert {k:v for k,v in n.items() if k!='freshNodeIds'}=={'files':50,'completeCpuRgba':12,'nativeReferenceOnly':True,'actualDirectMeshFrameReturn':True,'meshlessGroupDirectDenied':True,'hiddenAndOutsideExcluded':True,'allGroupVerticesInside':True,'cameraOnlyDocumentGlbTreeExact':True,'fullReferenceRestoreExact':True,'visibilityUndoAndFreshExact':True}",
            "common=['builtin', 'builtin-selected', 'local', 'outlier-selected', 'outlier-hidden', 'group-default', 'child', 'child-prepared', 'child-framed', 'child-returned', 'group-prepared', 'group-folded', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'group-unfolded', 'left-hidden', 'nested-hidden', 'empty-visible-group', 'group-visible-restored', 'empty-selected', 'group-hide', 'group-hidden', 'group-hide-undo', 'fresh']",
            "desired=['builtin-denied', 'no-selection-denied', 'hidden-outlier-denied', 'leaf-denied', 'stale-denied', 'unknown-denied', 'negative-denied', 'fraction-denied', 'unsafe-denied', 'nan-denied', 'infinite-denied', 'active-drag-denied', 'group-framed', 'repeat-denied', 'legacy-active-denied', 'group-returned', 'group-framed-reset', 'reset-after-group', 'group-reprepared', 'all-hidden-denied', 'empty-denied', 'hidden-group-denied', 'group-framed-fresh']",
            "denials=['builtin-denied', 'no-selection-denied', 'hidden-outlier-denied', 'leaf-denied', 'stale-denied', 'unknown-denied', 'negative-denied', 'fraction-denied', 'unsafe-denied', 'nan-denied', 'infinite-denied', 'active-drag-denied', 'repeat-denied', 'legacy-active-denied', 'all-hidden-denied', 'empty-denied', 'hidden-group-denied']",
            "assert len(r['views'])==len(a['lanes'])==2",
            "assert {k:x for k,x in v.items() if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':True,'retainedDirectMeshFrameReturn':True,'retainedHierarchyVisibilityGesture':True,'visibleGroupBoundsFit':True,'cameraOnlyFullDocumentGlbTreeExact':True,'pausedReturnFullRawExact':True,'actualTypedDenials':17,'rawFiles':193}",
            "assert l['view']==view and l['want'] is True and set(l['caps'])==set(common+desired) and l['downloads']==0 and l['oldDirectGroupDenied'] is True",
            "assert [d['name'] for d in l['denials']]==denials and len(l['denials'])==17",
            "assert r['browserEvidenceFiles']==386",
            "assert {k:r['source'][k] for k in host}==host and {k:a['source'][k] for k in host}==host and r['studio']==a['source']['built']==built",
            "assert origin['source']=={'commit':host['commit'],'tree':host['tree']} and origin['compileOrigin']=={k:host[k] for k in ('runId','attempt','job')}",
            "assert c==os.environ['GITHUB_SHA']==host['commit']==host['buildCommit'] and t==host['tree']==host['buildTree'] and not g('status','--porcelain','--untracked-files=no')",
            "assert (len(sb),hashlib.sha256(sb).hexdigest())==(built['bytes'],built['sha256']) and (len(bb),hashlib.sha256(bb).hexdigest())==(built['bindingBytes'],built['bindingSha256'])",
            'assert len(native)==50 and len(rawfiles)==386 and len(native)+len(rawfiles)==436',
            'assert all(p.is_file() and not p.is_symlink() for p in native+rawfiles)',
            "assert sum(p.suffix=='.rgba' for p in native)==12",
            "assert sum(p.suffix=='.json' for p in native)==25",
            "assert sum(p.suffix=='.glb' for p in native)==13",
            "assert sum(p.suffix=='.rgba' for p in rawfiles)==98",
            "assert sum(p.suffix=='.json' for p in rawfiles)==196",
            "assert sum(p.suffix=='.glb' for p in rawfiles)==92",
            "expected={f'{v}-{k}.{x}'for v in ('desktop','mobile')for k in common+desired for x in ('rgba','json','tree.json')}|{f'{v}-{k}.glb'for v in ('desktop','mobile')for k in common+desired if not k.startswith('builtin')}",
            'assert len(expected)==386 and {p.name for p in rawfiles}==expected',
            "meta={'expected-host.json','origin.json','rustc.txt','cargo.txt','node.txt','npm.txt','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit'}",
            'assert len(meta)==17 and {p.name for p in e.iterdir() if p.is_file()}==meta',
            "assert sum(p.is_file() for p in e.rglob('*'))==453",
            'test -z "$(git status --porcelain --untracked-files=no)"',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host current observations")
        self.assertNotIn('corrected-host/', step)
        self.assertIn("- 'scripts/r93-studio-frame-group/**'", workflow)
        folder = ROOT / "scripts/r93-studio-frame-group"
        pins = {
            "browser.cjs": "d0ad4768ec672f2334f23b486a663d9316bf7aa5be2803d53fa74b86fb8e5094",
            "verify-frame-group.py": "30ad9903924536b40c7d5ebed2db671f063b4def16b47687aedf2a570bb798e4",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r93_frame_group_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "39c2fa92f7de6fac5c4f7b9b124e327303e1b33adf30adaac03b92a291e8aa81")
        subprocess.run(["node", "--check", str(folder / "browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-frame-group.py"), "--self-test"], text=True)
        self.assertIn("R93 parser-only: CPU buffers, imported IDs, GLB, hierarchy visibility and wrong group camera rejected. No runtime claim.", proof)


    def test_permanent_studio_selected_branch_glb_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio selected meshless group camera framing and native visible-bound reference\n'
        start = '      - name: Actual Studio selected visible branch GLB downloads and native reduced-hierarchy reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Selected branch GLB must reuse the existing bound fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        for exact in (
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "assert run>0 and attempt>0 and job=='build'",
            "origin={'schema':'tria-r94-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            'capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R94_BRANCH_GLB_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r94_selected_branch_glb_tests::r94_native_whole_and_independent_selected_branch_glb_reference -- --exact --nocapture --test-threads=1',
            "assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')",
            'assert p.is_file() and not p.is_symlink() and p.resolve()==p,p',
            "n=e/'native';rows=['whole', 'hidden', 'module', 'module-framed', 'module-returned', 'deep', 'empty', 'module-restored', 'fresh']",
            "wire={'r94-selected-branch.glb': {'bytes': 2640, 'sha256': 'cc5dab5920fbe841de169e7a3ec0b180432e6143e2701fa143086ef5a6700256'}}",
            "wanted={f'{k}.{x}' for k in rows for x in ('rgba','json','glb','tree.json')}|{'oracle.json','module-reference.glb','deep-reference.glb','module-all-reference.glb'}|set(wire)",
            'assert len(wanted)==41 and {p.name for p in n.iterdir()}==wanted and all(p.is_file() and not p.is_symlink() for p in n.iterdir())',
            "assert read_regular(e/'native.exit')==b'0\\n'",
            "assert [x.split('R94_BRANCH_GLB_NATIVE ',1)[1] for x in ls if 'R94_BRANCH_GLB_NATIVE ' in x]==rows",
            "assert [x.split('R94_BRANCH_GLB_CONTROL ',1)[1].encode() for x in ls if 'R94_BRANCH_GLB_CONTROL ' in x]==[oracle]",
            "assert o['schema']=='tria-r94-native-branch-glb-reference-v1' and o['viewport']==[128,96] and o['rows']==rows",
            "assert all(o[k] is True for k in ('nativeReferenceOnly','actualWholeIncludesOutside','independentReducedModuleAndLeaf','ancestorShellsWorldPlacement','existingGroupFrameReturn','actualUndoFreshWholeExact','animatedWholeDenied'))",
            "ids=o['ids']+o['freshIds'];assert len(ids)==20 and ids==sorted(set(ids)) and all(type(x) is int and 0<x<2**53 for x in ids)",
            "assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)==1",
            'assert {k:files[k] for k in wire}==wire',
            "ori={'schema':'tria-r94-native-branch-glb-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}",
            'capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r94-studio-selected-branch-glb/browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"',
            'capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r94-studio-selected-branch-glb/verify-selected-branch.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" --evidence "$E/raw"',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "assert set(r)=={'actualTargetLanes','allExact','browserEvidenceFiles','classification','native','noJs','raw','scope','source','studio','views'}",
            "assert r['classification']=='observed_selected_visible_static_branch_glb' and r['allExact'] is True and r['actualTargetLanes']==2",
            "assert r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "assert a['schema']=='tria-r94-studio-selected-branch-glb-v1' and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==len(a['noJs'])==2",
            "assert {k:v for k,v in n.items() if k!='freshNodeIds'}=={'files':41,'completeCpuRgba':9,'wholeAndReducedReferences':True,'ancestorShellWorldPlacement':True}",
            "common=['builtin', 'builtin-selected', 'local', 'hidden-selected', 'hidden', 'module', 'whole-download', 'module-folded', 'module-unfolded', 'module-framed', 'module-returned', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'deep', 'empty', 'peer-selected', 'peer-tombstoned', 'peer-undone', 'module-restored', 'module-redo-hidden', 'fresh', 'fresh-selected', 'animated', 'animated-selected']",
            "desired=['builtin-denied', 'no-selection-denied', 'hidden-denied', 'stale-denied', 'unknown-denied', 'negative-denied', 'fraction-denied', 'unsafe-denied', 'nan-denied', 'infinite-denied', 'module-download', 'active-drag-denied', 'deep-download', 'empty-denied', 'tombstone-denied', 'restored-download', 'prior-id-denied', 'animated-denied', 'reopened', 'reopened-selected']",
            "denials=['builtin-denied', 'no-selection-denied', 'hidden-denied', 'stale-denied', 'unknown-denied', 'negative-denied', 'fraction-denied', 'unsafe-denied', 'nan-denied', 'infinite-denied', 'active-drag-denied', 'empty-denied', 'tombstone-denied', 'prior-id-denied', 'animated-denied']",
            "no_glb=['animated', 'animated-denied', 'animated-selected', 'builtin', 'builtin-denied', 'builtin-selected']",
            "assert len(r['views'])==len(a['lanes'])==2",
            "assert {k:x for k,x in v.items() if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':True,'wholeDownloadRetained':True,'selectedBranchDownloadExact':True,'selectedReimportExact':True,'noSceneCameraHistoryMutation':True,'actualTypedDenials':15,'rawFiles':182}",
            "assert l['view']==view and l['want'] is True and set(l['caps'])==set(common+desired) and l['downloadCount']==len(l['downloads'])==4 and l['reopened']['reexportExact'] is True",
            "assert [d['name'] for d in l['denials']]==denials and len(l['denials'])==15",
            "all_ids=l['ids']+l['freshIds'];assert len(l['ids'])==len(l['freshIds'])==10 and all_ids==sorted(set(all_ids)) and all(type(x) is int and 0<x<2**53 for x in all_ids) and v['nativeIds']==l['ids'] and v['freshIds']==l['freshIds']",
            "q=d['action'];assert q['id']=='export-selected-branch-glb' and q['rect']['w']>=44 and q['rect']['h']>=44 and q['event']['trusted'] is True and q['activation']==('keyboard'if view=='desktop'else'touch') and d['exactRepeatedNative'] is True and q['serialBefore']==q['serialAfter']",
            "assert r['browserEvidenceFiles']==364",
            "assert {k:r['source'][k] for k in host}==host and {k:a['source'][k] for k in host}==host and r['studio']==a['source']['built']==built",
            "assert origin['source']=={'commit':host['commit'],'tree':host['tree']} and origin['compileOrigin']=={k:host[k] for k in ('runId','attempt','job')}",
            "assert c==os.environ['GITHUB_SHA']==host['commit']==host['buildCommit'] and t==host['tree']==host['buildTree'] and not g('status','--porcelain','--untracked-files=no')",
            "assert (len(sb),hashlib.sha256(sb).hexdigest())==(built['bytes'],built['sha256']) and (len(bb),hashlib.sha256(bb).hexdigest())==(built['bindingBytes'],built['bindingSha256'])",
            'assert len(native)==41 and len(rawfiles)==364 and len(native)+len(rawfiles)==405',
            'assert all(p.is_file() and not p.is_symlink() for p in native+rawfiles)',
            "assert sum(p.suffix=='.rgba' for p in native)==9",
            "assert sum(p.suffix=='.json' for p in native)==19",
            "assert sum(p.suffix=='.glb' for p in native)==13",
            "assert sum(p.suffix=='.rgba' for p in rawfiles)==92",
            "assert sum(p.suffix=='.json' for p in rawfiles)==184",
            "assert sum(p.suffix=='.glb' for p in rawfiles)==88",
            "expected={f'{v}-{k}.{x}'for v in ('desktop','mobile')for k in common+desired for x in ('rgba','json','tree.json')}|{f'{v}-{k}.glb'for v in ('desktop','mobile')for k in common+desired if k not in no_glb}|{f'{v}-{k}.download.glb'for v in ('desktop','mobile')for k in ('whole','module-download','deep-download','restored-download')}",
            'assert len(expected)==364 and {p.name for p in rawfiles}==expected',
            "meta={'expected-host.json','origin.json','rustc.txt','cargo.txt','node.txt','npm.txt','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit'}",
            'assert len(meta)==17 and {p.name for p in e.iterdir() if p.is_file()}==meta',
            "assert sum(p.is_file() for p in e.rglob('*'))==422",
            'test -z "$(git status --porcelain --untracked-files=no)"',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host current observations")
        self.assertNotIn('corrected-host/', step)
        self.assertIn("- 'scripts/r94-studio-selected-branch-glb/**'", workflow)
        folder = ROOT / "scripts/r94-studio-selected-branch-glb"
        pins = {
            "browser.cjs": "c2d8cb9877d860da8affb4e004e277fb663806af421a7cf15ab98b7282034845",
            "verify-selected-branch.py": "cf6d2333cbc29f6b3ddaa3d50e6f5d159e74207b23df9b8b624365bdb1d6ae7c",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r94_selected_branch_glb_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "02bf5fd33b2606377492483a5caa8cf266e00a4baa623471976c15f802ccb1dd")
        subprocess.run(["node", "--check", str(folder / "browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-selected-branch.py"), "--self-test"], text=True)
        self.assertIn("R94 parser-only: malformed GLB, invalid IDs and CPU buffers rejected; scoped ancestor and visibility inventories exact. No runtime claim.", proof)


    def test_permanent_studio_restore_imported_transform_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio selected visible branch GLB downloads and native reduced-hierarchy reference\n'
        start = '      - name: Actual Studio restore imported local transform and native single-history reference\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Restore imported transform must reuse the existing bound fresh Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        for exact in (
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==digest,name",
            "assert run>0 and attempt>0 and job=='build'",
            "origin={'schema':'tria-r95-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            'capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R95_IMPORTED_TRANSFORM_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r95_restore_imported_transform_tests::r95_native_imported_transform_existing_history_reference -- --exact --nocapture --test-threads=1',
            "assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')",
            'assert p.is_file() and not p.is_symlink() and p.resolve()==p,p',
            "n=e/'native';rows=['selected', 'translated', 'translation-undone', 'translation-redone', 'scaled', 'rotated', 'ready', 'reference-restored', 'reference-undo', 'reference-redo', 'returned', 'fresh', 'singular-edited']",
            "wire={'r95-restore-negative.glb': {'bytes': 2196, 'sha256': '1ca98ff6863718ef5e43ad073d6890c706e9b237f04cb2029dee576f07f0b72d'}, 'r95-restore-singular.glb': {'bytes': 2208, 'sha256': '4bd466e546f00dc843e687372ef04c77bc0a9e54b240d376633929206bd6b9ad'}, 'r95-restore-static.glb': {'bytes': 2196, 'sha256': 'baa65ec92297dbad15665eeed292ed6266dbedbca008d0a5782aeaf3465aa566'}, 'r95-restore-zero.glb': {'bytes': 2192, 'sha256': '1f63177ad5dd8fcb849d36232387c35913f573e68f686b7a498afb1a57d3c48a'}}",
            "wanted={f'{k}.{x}' for k in rows for x in ('rgba','json','glb','tree.json')}|{'oracle.json','ready-branch.glb','restored-branch.glb'}|set(wire)",
            'assert len(wanted)==59 and {p.name for p in n.iterdir()}==wanted and all(p.is_file() and not p.is_symlink() for p in n.iterdir())',
            "assert read_regular(e/'native.exit')==b'0\\n'",
            "assert [x.split('R95_IMPORTED_TRANSFORM_NATIVE ',1)[1] for x in ls if 'R95_IMPORTED_TRANSFORM_NATIVE ' in x]==rows",
            "assert [x.split('R95_IMPORTED_TRANSFORM_CONTROL ',1)[1].encode() for x in ls if 'R95_IMPORTED_TRANSFORM_CONTROL ' in x]==[oracle]",
            "assert o['schema']=='tria-r95-native-imported-transform-reference-v1' and o['viewport']==[128,96] and o['rows']==rows",
            "assert all(o[k] is True for k in ('nativeReferenceOnly','oneExistingHistoryCommand','unrelatedEditsRetained','cameraSlotRetained','hiddenSingularWitness','freshIdsExact'))",
            "ids=o['ids']+o['freshIds']+o['singularIds'];assert len(o['ids'])==len(o['freshIds'])==len(o['singularIds'])==5 and ids==sorted(set(ids)) and all(type(x) is int and 0<x<2**53 for x in ids)",
            "assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)==1",
            'assert {k:files[k] for k in wire}==wire',
            "ori={'schema':'tria-r95-native-imported-transform-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}",
            'capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r95-studio-imported-transform/browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw"',
            'capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r95-studio-imported-transform/verify-imported-transform.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d \' \' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d \' \' -f 1)" --evidence "$E/raw"',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "assert set(r)=={'actualTargetLanes','allExact','browserEvidenceFiles','classification','native','noJs','raw','scope','source','studio','views'}",
            "assert r['classification']=='observed_restore_imported_transform' and r['allExact'] is True and r['actualTargetLanes']==2",
            "assert r['raw']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}",
            "assert a['schema']=='tria-r95-studio-imported-transform-v1' and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==len(a['noJs'])==2",
            "assert {k:v for k,v in n.items() if k!='freshIds'}=={'files':59,'completeCpuRgba':13,'nonDyadicExactPromoted':True,'oneExistingHistoryCommand':True,'hiddenSingularReference':True}",
            "common=['builtin', 'builtin-selected', 'local', 'selected', 'translation-draft', 'translated', 'translation-undone', 'translation-redone', 'scaled', 'rotated', 'hidden-selected', 'hidden', 'renamed', 'material', 'peer-selected', 'peer-edited', 'parent-selected', 'parent-framed', 'ready', 'ready-whole', 'ready-branch', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'manual-restored', 'manual-whole', 'manual-branch', 'manual-undone', 'returned', 'peer-tombstoned', 'peer-undone', 'fresh', 'fresh-selected', 'negative-selected', 'zero-selected', 'singular-selected', 'singular-hidden', 'singular-target', 'singular-gizmo-ready', 'singular-gizmo-held', 'singular-gizmo-committed', 'singular-edited', 'animated', 'animated-selected']",
            "desired=['builtin-denied', 'no-selection-denied', 'unchanged-redo', 'hidden-denied', 'stale-id', 'drag-denied', 'unknown-id', 'negative-id', 'fraction-id', 'unsafe-id', 'nan-id', 'inf-id', 'rounded-translation', 'rounded-scale', 'rounded-quaternion', 'stale-tuple', 'nan-value', 'infinite-value', 'huge-value', 'zero-scale', 'zero-quaternion', 'unchanged-restored', 'antipodal-noop', 'tombstone-denied', 'prior-id-denied', 'negative-source', 'zero-source', 'hidden-singular-denied', 'animated-denied', 'restored', 'restored-whole', 'restored-branch', 'restore-undo', 'restore-redo', 'antipode-other', 'antipode-current', 'antipode-undone', 'restore-undone']",
            "denials=['builtin-denied', 'no-selection-denied', 'unchanged-redo', 'hidden-denied', 'stale-id', 'drag-denied', 'unknown-id', 'negative-id', 'fraction-id', 'unsafe-id', 'nan-id', 'inf-id', 'rounded-translation', 'rounded-scale', 'rounded-quaternion', 'stale-tuple', 'nan-value', 'infinite-value', 'huge-value', 'zero-scale', 'zero-quaternion', 'unchanged-restored', 'antipodal-noop', 'tombstone-denied', 'prior-id-denied', 'negative-source', 'zero-source', 'hidden-singular-denied', 'animated-denied']",
            "no_glb=['animated', 'animated-denied', 'animated-selected', 'builtin', 'builtin-denied', 'builtin-selected']",
            "assert len(r['views'])==len(a['lanes'])==2",
            "assert {k:x for k,x in v.items() if k not in ('nativeIds','freshIds','crossNativeBrowserWholeAuthoredExactSyntheticSunOnly')}=={'view':view,'actualTarget':True,'nonDyadicF64Readback':True,'oneRestoreUndoRedoExact':True,'oldManualReferenceExact':True,'cameraAndExportsRetained':True,'actualTypedDenials':29,'rawFiles':332,'actualDownloads':6}",
            "assert l['view']==view and l['want'] is True and set(l['caps'])==set(common+desired) and l['downloadCount']==len(l['downloads'])==6",
            "assert [d['name'] for d in l['denials']]==denials and len(l['denials'])==29",
            "all_ids=l['ids']+l['freshIds']+l['singularIds'];assert len(l['ids'])==len(l['freshIds'])==len(l['singularIds'])==5 and all_ids==sorted(set(all_ids)) and all(type(x) is int and 0<x<2**53 for x in all_ids) and v['nativeIds']==l['ids'] and v['freshIds']==l['freshIds']",
            "assert set(v['crossNativeBrowserWholeAuthoredExactSyntheticSunOnly'])==set(l['crossWhole'])=={'ready','manual','restored'} and all(x['authoredJsonAndCompleteBinExact'] is True and x['excludedField']=='last synthetic sun rotation only' for x in v['crossNativeBrowserWholeAuthoredExactSyntheticSunOnly'].values())",
            "assert r['browserEvidenceFiles']==664",
            "assert {k:r['source'][k] for k in host}==host and {k:a['source'][k] for k in host}==host and r['studio']==a['source']['built']==built",
            "assert origin['source']=={'commit':host['commit'],'tree':host['tree']} and origin['compileOrigin']=={k:host[k] for k in ('runId','attempt','job')}",
            "assert c==os.environ['GITHUB_SHA']==host['commit']==host['buildCommit'] and t==host['tree']==host['buildTree'] and not g('status','--porcelain','--untracked-files=no')",
            "assert (len(sb),hashlib.sha256(sb).hexdigest())==(built['bytes'],built['sha256']) and (len(bb),hashlib.sha256(bb).hexdigest())==(built['bindingBytes'],built['bindingSha256'])",
            'assert len(native)==59 and len(rawfiles)==664 and len(native)+len(rawfiles)==723',
            'assert all(p.is_file() and not p.is_symlink() for p in native+rawfiles)',
            "assert sum(p.suffix=='.rgba' for p in native)==13",
            "assert sum(p.suffix=='.json' for p in native)==27",
            "assert sum(p.suffix=='.glb' for p in native)==19",
            "assert sum(p.suffix=='.rgba' for p in rawfiles)==166",
            "assert sum(p.suffix=='.json' for p in rawfiles)==332",
            "assert sum(p.suffix=='.glb' for p in rawfiles)==166",
            "expected={f'{v}-{k}.{x}'for v in ('desktop','mobile')for k in common+desired for x in ('rgba','json','tree.json')}|{f'{v}-{k}.glb'for v in ('desktop','mobile')for k in common+desired if k not in no_glb}|{f'{v}-{k}.download.glb'for v in ('desktop','mobile')for k in ('ready-whole','ready-branch','manual-whole','manual-branch','restored-whole','restored-branch')}",
            'assert len(expected)==664 and {p.name for p in rawfiles}==expected',
            "meta={'expected-host.json','origin.json','rustc.txt','cargo.txt','node.txt','npm.txt','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit'}",
            'assert len(meta)==17 and {p.name for p in e.iterdir() if p.is_file()}==meta',
            "assert sum(p.is_file() for p in e.rglob('*'))==740",
            'test -z "$(git status --porcelain --untracked-files=no)"',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 2)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('old-controls.json', step, "Permanent gate uses same-host current observations")
        self.assertNotIn('corrected-host/', step)
        self.assertIn("- 'scripts/r95-studio-imported-transform/**'", workflow)
        folder = ROOT / "scripts/r95-studio-imported-transform"
        pins = {
            "browser.cjs": "e2fc437d6183c79638fa9209d53cb2230d718734deb6e31db1aec65790720a61",
            "verify-imported-transform.py": "eac38fbb8894e97001a5a535e4ed6556cc4120fe9b427bf118677a9df79fd3d0",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r95_restore_imported_transform_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "f2ca813692532d74e6c5e98daf170968a17455185dc745cd87aff59d3ce40a64")
        subprocess.run(["node", "--check", str(folder / "browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-imported-transform.py"), "--self-test"], text=True)
        self.assertIn("R95 parser-only: represented f32 exact promotion and rounded-stale witnesses; malformed GLB and imported IDs denied; no runtime claim.", proof)


    def test_permanent_studio_local_import_recovery_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio restore imported local transform and native single-history reference\n'
        start = '      - name: Actual Studio persistent local import error recovery and unchanged scene evidence\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "Import recovery must use the already built exact Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-import-recovery"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "assert len(static)==35 and len(validate_landing(static))==37",
            "assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded and input_snapshot(root,names,'studio')==record['inputs']",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==h((root/name).read_bytes())==digest,name",
            "assert run>0 and attempt>0 and job=='build'",
            "origin={'schema':'tria-r96-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            'node --check scripts/r96-studio-import-recovery/browser.cjs',
            'python3 -B scripts/r96-studio-import-recovery/verify-recovery.py --self-test | tee "$E/pure.log"',
            'capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r96-studio-import-recovery/browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/raw"',
            'capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r96-studio-import-recovery/verify-recovery.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" --expected-host "$E/expected-host.json" --evidence "$E/raw"',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "assert set(r)=={'actualTargetLanes','allExact','browserEvidenceFiles','classification','fixtureSource','noJs','raw','scope','source','studio','views','wires'}",
            "assert r['classification']=='observed_persistent_local_import_recovery' and r['allExact'] is True and r['actualTargetLanes']==2 and r['raw']==pair(raw)",
            "assert a['schema']=='tria-r96-studio-import-recovery-v1' and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1' and r['noJs']==len(a['noJs'])==2",
            "rows=['local','selected','edited','anchor','missing','timeout','other-tab','export','cancel','wrong','paired','short','short-timeout','dismissed','final']",
            "assert {k:x for k,x in v.items() if k not in ('nativeIds','freshPairIds','freshFinalIds')}=={'view':view,'actualTarget':True,'rawFiles':66,'actualChoosers':7,'actualDownloads':1,'atomicFailedLoads':3,'actualNoticeTimeouts':2,'oldHealthyWholeExportAndHistory':True,'rawAtomicSceneAndBranch':True,'desiredRetryDismiss':True}",
            "assert all(x['state']['target']['counts']==[1,1,1,1] for x in l['caps'].values()) and l['actions']['cancel']['selected']==[]",
            "assert q['id']==expected and q['rect']['w']>=44 and q['rect']['h']>=44 and q['event']['trusted'] is True and q['activation']==('keyboard' if view=='desktop' else 'touch') and q['centerHit'] is True",
            "assert all(l['caps'][n]['state']['target']['group']['hidden'] is False for n in ('missing','timeout','other-tab','export','cancel','wrong','short','short-timeout'))",
            "assert all(l['caps'][n]['state']['target']['group']['hidden'] is True for n in ('local','paired','dismissed','final'))",
            "assert records['anchor']==records['selected'] and all(records[n]==records['anchor'] for n in ('missing','timeout','other-tab','export','cancel','wrong'))",
            "assert all(records[n]==records['paired'] for n in ('short','short-timeout','dismissed'))",
            "assert raw_ref(l['download'])==records['anchor']['asset'] and l['download']['filename']=='Tria-Studio-local-asset.glb'",
            "assert n['view']==view and n['counts']==[1,1,1,1] and n['hidden']==[True]*4",
            "assert c==os.environ['GITHUB_SHA']==host['commit']==host['buildCommit'] and t==host['tree']==host['buildTree'] and not g('status','--porcelain','--untracked-files=no')",
            "assert pair(sb)=={'bytes':built['bytes'],'sha256':built['sha256']} and pair(bb)=={'bytes':built['bindingBytes'],'sha256':built['bindingSha256']}",
            "assert len(expected)==132 and {p.name for p in rawfiles}==refs==expected",
            "assert sum(p.suffix=='.rgba' for p in rawfiles)==30 and sum(p.suffix=='.json' for p in rawfiles)==60 and sum(p.suffix=='.glb' for p in rawfiles)==42",
            "assert len(meta)==13 and {p.name for p in e.iterdir() if p.is_file()}==meta",
            "assert sum(p.is_file() for p in e.rglob('*'))==145",
            'test -z "$(git status --porcelain --untracked-files=no)"',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 1)
        self.assertEqual(step.count('capture "$E/actual.json"'), 1)
        self.assertEqual(step.count('capture "$E/receipt.json"'), 1)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('cargo test', step, "This frontend-only gate uses real browser native readback, not another native test")
        self.assertNotIn('old-controls.json', step, "Permanent gate uses its own current same-host observation")
        self.assertNotIn('corrected-host/', step)
        self.assertIn("- 'scripts/r96-studio-import-recovery/**'", workflow)
        folder = ROOT / "scripts/r96-studio-import-recovery"
        pins = {
            "browser.cjs": "60538680d57506ae8b035198285ef61e4b0d86509c6227b8577f4778407165b5",
            "verify-recovery.py": "5b4407ce7f907f0ea3b0f4974f43d60b56c44f0bcf6a985e175b513862a6f3be",
            "fixtures.json": "519dc019cf78967dde6b6c77798138fae91778a81b4595e8306093e3edabcf48",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        subprocess.run(["node", "--check", str(folder / "browser.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-recovery.py"), "--self-test"], text=True)
        self.assertIn("R96 parser-only: exact authored paired-wire binary and unsafe IDs; no browser or product claim.", proof)


    def test_permanent_studio_history_preview_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio persistent local import error recovery and unchanged scene evidence\n'
        start = '      - name: Actual Studio read-only next Undo Redo history preview and native references\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "History preview must reuse the already built exact Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-history-preview"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            "assert len(static)==35 and len(validate_landing(static))==37",
            "assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded and input_snapshot(root,names,'studio')==record['inputs']",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==h((root/name).read_bytes())==digest,name",
            "assert run>0 and attempt>0 and job=='build'",
            "origin={'schema':'tria-r97-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            'env TRIA_R97_STUDIO_NATIVE_EVIDENCE="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r97_history_preview_tests:: -- --nocapture --test-threads=1',
            'cargo test --locked --manifest-path apps/studio/Cargo.toml --lib tests::r97_history_preview_readback_is_authoritative_and_nonmutating -- --exact --nocapture --test-threads=1',
            'node --check scripts/r97-studio-history-preview/browser-r100.cjs',
            'python3 -B scripts/r97-studio-history-preview/verify-history-preview-r100.py --self-test | tee "$E/pure.log"',
            'capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r97-studio-history-preview/browser-r100.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/raw"',
            'capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r97-studio-history-preview/verify-history-preview-r100.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d \' \' -f 1)" --expected-host "$E/expected-host.json" --evidence "$E/raw" --native-evidence "$E/native" --native-log "$E/native.log"',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "assert a['schema']=='tria-r97-studio-history-preview-v1' and a['targetPassed'] is r['actualTargetPassed'] is True",
            "assert a['redoSelectionContract']==r['redoSelectionContract']=='r100-retired-selection-cleared-v1'",
            "assert lane['caps']['redo-tombstone']['state']['nativeName']=='' and lane['caps']['redo-tombstone']['state']['picked']=='—'",
            "assert r['schema']=='tria-r97-history-preview-independent-v1' and r['result']=='desired' and r['rawFiles']==581 and r['rawBrowserFiles']==488",
            "and verified['rows']==51 and verified['rawFiles']==244 and verified['allCommittedCounts'] is verified['legacyAndNonmutation'] is True",
            "assert nojs['count']==1 and nojs['hidden'] is nojs['treeHidden'] is nojs['skipHidden'] is True",
            "for key,id in (('emptyRedo','redo-edit'),('emptyUndo','undo-edit')):",
            "and (view=='desktop' or x['pointerType']=='touch') and q['serialBefore']==q['serialAfter']",
            "assert len(browser_wanted)==488 and set(bmap)==browser_wanted and bmap==r['rawBrowser']",
            "assert len(native_wanted)==93 and set(nmap)==native_wanted and nmap==r['native']['raw']",
            "assert read_regular(e/'native.exit')==read_regular(e/'native-preview.exit')==b'0\\n'",
            "R97_HISTORY_PREVIEW_NATIVE six_categories=1 coalesced=1 batch=1 cap=2 rejected=1 failed_undo_redo=1 readonly=1",
            "assert len(meta)==19 and {p.name for p in e.iterdir() if p.is_file()}==meta",
            "assert sum(p.is_file() for p in e.rglob('*'))==600",
            'sha256sum --strict -c SHA256SUMS > /dev/null',
            'test "$(wc -l < "$E/SHA256SUMS")" = 600',
            'R97_PAGES_HISTORY_PREVIEW_HARD_PASS native=93 browser=488 rows_per_lane=51 native_reference_tests=2 native_preview_tests=1 nojs=2 current_raw=581 manifest=600 archive=601',
            'test -z "$(git status --porcelain --untracked-files=no)"',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 1)
        self.assertEqual(step.count('cargo test --locked --manifest-path apps/studio/Cargo.toml --lib'), 2)
        self.assertEqual(step.count('capture "$E/actual.json"'), 1)
        self.assertEqual(step.count('capture "$E/receipt.json"'), 1)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('npm install', step)
        self.assertNotIn('old-controls.json', step)
        self.assertNotIn('corrected-host/', step)
        self.assertIn("- 'scripts/r97-studio-history-preview/**'", workflow)
        folder = ROOT / "scripts/r97-studio-history-preview"
        pins = {
            "browser.cjs": "833b1e9cd6e8fbbc174bb5d4ce47608b6361be08044bc61c14cd0334dd3c9398",
            "verify-history-preview.py": "1e12851cee9242b3e447be006cdeb8235c9ccfdd4249bb3af55d0ba55912b934",
            "fixtures.json": "351717b09b0a4a387398d715a833d93d6d5eb269cbfd62ce2c2437744b20f3b8",
            # The archived R97 originals above remain exact for R98/R99 pins.
            # Current ordinary proof explicitly versions the retired-selection contract.
            "browser-r100.cjs": "8bbdc14a7ecc2f62d910900165b88007976e5f2d5b8d6564ee68349b98710834",
            "verify-history-preview-r100.py": "0a267e7c06c1153e2333b02a8eb5b5a1e789f4e2cdaa6ed8f84747333be118d0",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native_fixture = ROOT / "apps/studio/src/r97_history_preview_tests.rs"
        self.assertEqual(hashlib.sha256(native_fixture.read_bytes()).hexdigest(),
                         "a6f842b48950fe7a63fd5f888f76f2799b38b8fd79b39925c3db11c8a580522c")
        for runner, guard in (("browser.cjs", "verify-history-preview.py"),
                              ("browser-r100.cjs", "verify-history-preview-r100.py")):
            subprocess.run(["node", "--check", str(folder / runner)], check=True)
            proof = subprocess.check_output([sys.executable, "-B", str(folder / guard), "--self-test"], text=True)
            self.assertIn("R97 parser-only: exact fixture binary, bounded typed preview, five invalid previews rejected; no browser/native/product claim.", proof)
        self.assertNotIn("node scripts/r97-studio-history-preview/browser.cjs", step)
        self.assertNotIn("python3 -B scripts/r97-studio-history-preview/verify-history-preview.py ", step)


    def test_permanent_studio_redo_selection_gate(self):
        import ast
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio local textured glTF trio and retained reference controls\n'
        start = '      - name: Actual Studio redo selection reconciliation and retained reference controls\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        for exact in (
            'ROOT="$GITHUB_WORKSPACE"',
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-redo-selection"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            'bash scripts/r100-studio-redo-selection/run-current.sh "$ROOT" "$P" "$B" "$E"',
        ):
            self.assertIn(exact, step)
        self.assertNotIn("continue-on-error:", step)
        self.assertNotIn("scripts/build_pages.py --output", step)
        self.assertNotIn("npm install", step)
        self.assertIn("- 'scripts/r100-studio-redo-selection/**'", workflow)
        folder = ROOT / "scripts/r100-studio-redo-selection"
        pins = {
            "browser.cjs": "9d2ab6c71801bc56694bb0c1b8eaa1a5899a3095cd53c6e45bf5e1d7d412e50c",
            "verify.py": "f44c6aa8a064a0a7a83904a3f799693412817e9c261df593871786d9456bc589",
            "fixture.glb": "396154f1a756e4696fa01c5cfd62785a9bc0502dca780458c9d9e4cd14561b17",
            "fixture.sha256": "09f0551232b087d255b7c19cfa6c40bb9a2128ddfed6e6d24ae332be8d78632d",
            "write_fixture.py": "8098ad2595e731c3276a839876f077417d3985efc950938a1e14d9f1340699cc",
            "prepare-current.py": "f93b105d6267b2d3a9c7a3f20c1387594fde5f63d7bc23263b137be8f91ae91c",
            "run-current.sh": "c484675bb8e030386fe964c01fb617ca195ed580471e3f059fc5542be184792d",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        native = ROOT / "apps/studio/src/r100_redo_selection_tests.rs"
        # Archived R100 old proof uses exact unformatted fixture 37acb2e401a705a24fd13c392d7e1ba1769a3385da2ee35f81402a75b80bbe11.
        # Current source is the separately audited token-exact formatter output.
        self.assertEqual(hashlib.sha256(native.read_bytes()).hexdigest(),
                         "592955a4bc6489251ef6d974eca4c5056a5243a5decacffea9f7c6358c44255a")
        wrapper = (folder / "run-current.sh").read_text(encoding="utf8")
        for exact in (
            '--expect desired',
            'r100_native_existing_redo_selection_reference_and_raw_observation',
            'r100_native_retained_sibling_and_authored_visibility_controls',
            'r100_native_desired_redo_reconciles_selected_root_and_descendant',
            'R100_PAGES_REDO_SELECTION_HARD_PASS native=33 browser=260 rows_per_lane=26 native_reference_tests=1 native_retained_tests=1 native_desired_tests=1 current_raw=293 manifest=309 archive=310',
        ):
            self.assertIn(exact, wrapper)
        for forbidden in ("cargo build", "scripts/build_pages.py --output", "scripts/studio.py", "npm install --"):
            self.assertNotIn(forbidden, wrapper)
        subprocess.run(["node", "--check", str(folder / "browser.cjs")], check=True)
        subprocess.run(["bash", "-n", str(folder / "run-current.sh")], check=True)
        ast.parse((folder / "prepare-current.py").read_text(encoding="utf8"))
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify.py"), "--self-test"], text=True)
        self.assertIn("R100 parser/fixture only: 26 browser rows per lane; no runtime claim.", proof)


    def test_r98_writer_source_version_pin_is_exact(self):
        import hashlib
        import importlib.util
        from package import ROOT

        path = ROOT / "scripts/r98-studio-glb-readiness/verify.py"
        spec = importlib.util.spec_from_file_location("r98_writer_guard", path)
        self.assertIsNotNone(spec.loader)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        old = "e4e6351471d36e9490393bf1e20bb637fa0a0a4932a3bc0283fb57ffe802b479"
        r99 = "f38b6e75b51f7a67bd642261bfdd84901d18cf34514f7080615541efe8728083"
        current = "0621920ea38078eeffd0260f45b39d1298ce194f0613f54a0856bb18f9c88446"
        exporter = (ROOT / "crates/tria/src/export.rs").read_bytes()
        self.assertEqual(hashlib.sha256(exporter).hexdigest(), current)
        guard.require_exporter_pin("r98", "old", old, old)
        guard.require_exporter_pin("r98", "desired", old, old)
        guard.require_exporter_pin("r99-static-branch", "desired", r99, r99)
        guard.require_exporter_pin("r100-unlit-glb", "desired", current, current)
        changed = hashlib.sha256(exporter + b"\n").hexdigest()
        cases = (
            ("r98", "desired", current, current),
            ("r98", "desired", r99, r99),
            ("r99-static-branch", "desired", old, old),
            ("r99-static-branch", "desired", current, current),
            ("r99-static-branch", "old", r99, r99),
            ("r99-static-branch", "desired", r99, changed),
            ("r99-static-branch", "desired", changed, r99),
            ("r99-static-branch", "desired", changed, changed),
            ("r99-static-branch", "desired", r99, old),
            ("r100-unlit-glb", "old", current, current),
            ("r100-unlit-glb", "desired", old, old),
            ("r100-unlit-glb", "desired", r99, r99),
            ("r100-unlit-glb", "desired", current, changed),
            ("r100-unlit-glb", "desired", changed, current),
            ("r100-unlit-glb", "desired", changed, changed),
            ("unknown", "desired", current, current),
        )
        for args in cases:
            with self.subTest(args=args), self.assertRaises(AssertionError):
                guard.require_exporter_pin(*args)

    def test_permanent_studio_glb_readiness_gate(self):
        import hashlib
        import subprocess
        import sys
        from package import ROOT

        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: Actual Studio read-only next Undo Redo history preview and native references\n'
        start = '      - name: Actual Studio authoritative static GLB export readiness and native references\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1, "GLB readiness must reuse the already built Studio")
        self.assertEqual(workflow.count(start), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(start))
        self.assertLess(workflow.index(start), workflow.index(upload))
        step = workflow.split(start, 1)[1].split('\n      - ', 1)[0]
        for exact in (
            'E="$RUNNER_TEMP/pages-browser-evidence/studio-glb-readiness"',
            'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
            "assert commit==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=no')",
            'assert len(static)==35 and len(validate_landing(static))==37',
            "assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded and input_snapshot(root,names,'studio')==record['inputs']",
            "for name,digest in record['inputs']['files'].items():assert h(git('show','HEAD:'+name))==h((root/name).read_bytes())==digest,name",
            "assert run>0 and attempt>0 and job=='build'",
            "origin={'schema':'tria-r98-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':commit,'tree':tree},",
            'env TRIA_R98_STUDIO_NATIVE_EVIDENCE="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r98_glb_readiness_tests:: -- --nocapture --test-threads=1',
            'cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r98_glb_readiness_desired_tests::r98_native_desired_exact_glb_export_readiness_reasons -- --exact --nocapture --test-threads=1',
            'node --check scripts/r98-studio-glb-readiness/browser-r109.cjs',
            'python3 -B scripts/r98-studio-glb-readiness/verify-r109.py --self-test | tee "$E/pure.log"',
            'capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r98-studio-glb-readiness/browser-r109.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/raw"',
            'capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r98-studio-glb-readiness/verify-r109.py --expect desired --exporter-origin r100-unlit-glb',
            '--desired-native-log "$E/native-desired.log"',
            '[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]',
            "assert r['schema']=='tria-r98-studio-glb-readiness-independent-r109-v1' and r['result']=='desired' and r['rawFiles']==261 and r['rawBrowserFiles']==216",
            "verified['actualDeniedActivations']==5 and verified['actualWholeDownloads']==lane['downloadCount']==2",
            "assert nojs['treeHidden'] is nojs['skipHidden'] is True",
            "assert len(browser_wanted)==216 and set(bmap)==browser_wanted and bmap==r['rawBrowser']",
            "assert len(native_wanted)==45 and set(nmap)==native_wanted and nmap==r['native']['raw']",
            '951b043081efebef780201d3fd71e1b33ba875b78a11601eab8dc30dcbae3129',
            "assert nl.count(b'R98_GLB_NATIVE_CASE ')==23 and nl.count(b'R98_GLB_NATIVE_SHOT ')==9",
            "assert np.count(b'R98_GLB_NATIVE_DESIRED ')==23",
            'assert len(meta)==19 and {p.name for p in e.iterdir() if p.is_file()}==meta',
            "assert sum(p.is_file() for p in e.rglob('*'))==280",
            'sha256sum --strict -c SHA256SUMS > /dev/null',
            'test "$(wc -l < "$E/SHA256SUMS")" = 280',
            'R98_PAGES_GLB_READINESS_HARD_PASS native=45 browser=216 rows_per_lane=28 native_reference_tests=2 native_desired_tests=1 desired_reasons=23 nojs=2 literal=261 manifest=280 archive=281',
            'test -z "$(git status --porcelain --untracked-files=no)"',
        ):
            self.assertIn(exact, step)
        self.assertEqual(step.count("'mode':'fresh_for_observation'"), 1)
        self.assertEqual(step.count('cargo test --locked --manifest-path apps/studio/Cargo.toml --lib'), 2)
        self.assertEqual(step.count('capture "$E/actual.json"'), 1)
        self.assertEqual(step.count('capture "$E/receipt.json"'), 1)
        self.assertNotIn('continue-on-error:', step)
        self.assertNotIn('scripts/build_pages.py --output', step)
        self.assertNotIn('npm install', step)
        self.assertNotIn('old-controls.json', step)
        self.assertNotIn('corrected-host/', step)
        self.assertIn("      - 'scripts/r98-studio-glb-readiness/**'", workflow)
        for name, expected in {
            'apps/studio/src/r98_glb_readiness_tests.rs': 'dee5554f2c6fe8297a8e67a6cea39662f5cfdd1ebb1d76ac40facd762a0923b0',
            'apps/studio/src/r98_glb_readiness_desired_tests.rs': '6ceeb134d5668c2dcfdaada26dd4600002f6172d027f6638e988b2a126ea52f8',
            'scripts/r98-studio-glb-readiness/browser.cjs': 'be952222f36f681beec1d2c502b4fce7d6bad11e1b35442812a332c20310223a',
            'scripts/r98-studio-glb-readiness/verify.py': 'acab0ac25141e1095122b25904e7330b94cfa304bee067d8822bb19f9ed8d300',
            'scripts/r98-studio-glb-readiness/browser-r109.cjs': 'a2c4e82d22ccec02b861de89224cdb1b334163fc10ef1ffebc0906a7a62ba649',
            'scripts/r98-studio-glb-readiness/verify-r109.py': 'e4e867f18964095897d174ba7eafe97baecb71afa56c7ec0123558538bb55ff4',
            'scripts/r98-studio-glb-readiness/fixtures.json': '4b0b0634e60e08390f8338ed95572149138b92fe453917013e7bfdff066c17eb',
            'scripts/r98-studio-glb-readiness/desired-native.rs.txt': '7ff89e34727cca3cff633dccfefacd6c6302e50ac3f2279bc55ff7841f2919af',
        }.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        folder = ROOT / "scripts/r98-studio-glb-readiness"
        subprocess.run(["node", "--check", str(folder / "browser-r109.cjs")], check=True)
        proof = subprocess.check_output([sys.executable, "-B", str(folder / "verify-r109.py"), "--self-test"], text=True)
        self.assertIn("R98 exact authored GLB/animation/paired wires and frozen ordered six-reason browser/native inventory: pure PASS; no product/native/browser execution.", proof)

        self.assertIn("R109 exact ordered live-region inventory: 1 positive, 4 negative controls PASS.", proof)
        import ast
        lists = []
        for filename in ("browser.cjs", "browser-r109.cjs", "verify.py", "verify-r109.py"):
            source = (folder / filename).read_text(encoding="utf8")
            line = next(line for line in source.splitlines() if line.startswith(("const LIVE_IDS=", "LIVE_IDS=")))
            lists.append(ast.literal_eval(line.split("=", 1)[1].rstrip(";")))
        historic, current, historic_py, current_py = lists
        self.assertEqual(historic, historic_py)
        self.assertEqual(len(historic), 22)
        self.assertNotIn("authored-metallic-status", historic)
        self.assertEqual(historic[8:10], ["authored-base-color-status", "gizmo-effective"])
        self.assertEqual(current, historic[:9] + ["authored-metallic-status"] + historic[9:])
        self.assertEqual(current_py, current)


class PagesTaskCatalogTests(unittest.TestCase):
    def test_exact_task_cards_and_mutation_denials(self):
        from pages_tasks import ROOT, START, check_section
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        self.assertTrue(check_section(page))
        code = "engine.scene.addPrimitive(&quot;Ball&quot;, &quot;sphere&quot;, red)"
        self.assertEqual(page.count(code), 1)
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace(code, code.replace("sphere", "box"), 1))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            check_section(page + START)


class PagesRecipeDownloadTests(unittest.TestCase):
    def test_exact_native_recipe_links(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        import json

        ids = [c["id"] for c in json.loads(
            (ROOT / "scripts/pages-tasks/catalog.json").read_bytes())]
        self.assertEqual(len(ids), 6)
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")

        class Downloads(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.rows = []

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "a" and "sdk-task-download" in a.get("class", "").split():
                    self.rows.append((self.card, a.get("href"), a.get("download")))

            def handle_endtag(self, tag):
                if tag == "article":
                    self.card = None

        def verify(html):
            h = Downloads()
            h.feed(html)
            h.close()
            self.assertEqual(h.rows, [
                (slug, f"recipes/{slug}.mjs", f"{slug}.mjs") for slug in ids
            ], "Every canonical recipe must have its own native file download")

        verify(page)
        good = 'href="recipes/render-and-pick.mjs" download="render-and-pick.mjs"'
        self.assertEqual(page.count(good), 1)
        for bad in (
            'href="recipes/derive-mesh-edges.mjs" download="render-and-pick.mjs"',
            'href="recipes/render-and-pick.mjs" download="renamed.mjs"',
            'href="recipes/render-and-pick.mjs"',
        ):
            with self.subTest(bad=bad), self.assertRaises(AssertionError):
                verify(page.replace(good, bad, 1))


    def test_exact_generated_recipe_inventory_and_denials(self):
        from build_pages import collect_recipe_downloads
        from pages_tasks import ROOT, RECIPE_SOURCE_PREFIX, RECIPE_DOWNLOAD_PREFIX, RECIPE_IDS

        page = (ROOT / "apps/site/index.html").read_bytes()
        catalog = "scripts/pages-tasks/catalog.json"
        source_names = {RECIPE_SOURCE_PREFIX + slug + ".mjs" for slug in RECIPE_IDS}
        names = source_names | {catalog}
        with tempfile.TemporaryDirectory(prefix="tria-recipe-source-") as tmp:
            root = Path(tmp)
            for name in names:
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes((ROOT / name).read_bytes())
            expected = {
                RECIPE_DOWNLOAD_PREFIX + slug + ".mjs":
                    (ROOT / (RECIPE_SOURCE_PREFIX + slug + ".mjs")).read_bytes()
                for slug in RECIPE_IDS
            }
            self.assertEqual(collect_recipe_downloads(root, names, page), expected)
            first = RECIPE_SOURCE_PREFIX + RECIPE_IDS[0] + ".mjs"
            with self.assertRaisesRegex(ValueError, "Tracked recipe source inventory"):
                collect_recipe_downloads(root, names - {first}, page)
            with self.assertRaisesRegex(ValueError, "Missing tracked recipe catalog"):
                collect_recipe_downloads(root, names - {catalog}, page)
            extra = root / (RECIPE_SOURCE_PREFIX + "unknown.mjs")
            extra.write_bytes(b"not an admitted recipe")
            with self.assertRaisesRegex(ValueError, "Tracked recipe source inventory"):
                collect_recipe_downloads(root, names | {extra.relative_to(root).as_posix()}, page)
            with self.assertRaisesRegex(ValueError, "Recipe source directory differs"):
                collect_recipe_downloads(root, names, page)
            extra.unlink()
            selected = root / first
            raw = selected.read_bytes()
            selected.write_bytes(raw.replace(b"\n", b"\r\n"))
            with self.assertRaisesRegex(ValueError, "UTF-8 LF text and a final newline"):
                collect_recipe_downloads(root, names, page)
            selected.write_bytes(raw.rstrip(b"\n"))
            with self.assertRaisesRegex(ValueError, "UTF-8 LF text and a final newline"):
                collect_recipe_downloads(root, names, page)
            selected.write_bytes(raw.replace(b"Ball", b"Tall", 1))
            self.assertNotEqual(selected.read_bytes(), raw)
            with self.assertRaisesRegex(ValueError, "differs from exact canonical snippets"):
                collect_recipe_downloads(root, names, page)
            selected.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(raw)
            selected.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_recipe_downloads(root, names, page)
            self.assertEqual(sentinel.read_bytes(), raw)

    def test_generated_recipe_output_binds_landing_and_bytes(self):
        from build_pages import collect_pages_static
        from package import project
        from pages_tasks import ROOT, RECIPE_IDS, RECIPE_DOWNLOAD_PREFIX, RECIPE_SOURCE_PREFIX

        files = collect_pages_static(ROOT, set(dict(project())))
        recipe_paths = {RECIPE_DOWNLOAD_PREFIX + slug + ".mjs" for slug in RECIPE_IDS}
        self.assertEqual({name for name in files if name.startswith(RECIPE_DOWNLOAD_PREFIX)},
                         recipe_paths | {"recipes/ribbon.glb", "recipes/export-model-clip.mjs", "recipes/inspect-and-edit-mesh.mjs","recipes/select-material-variant.mjs","recipes/group-selection-atomically.mjs","recipes/make-geometry-unique.mjs","recipes/inspect-and-edit-texture.mjs","recipes/save-reopen-static-scene.mjs","recipes/repair-mesh-normals.mjs"})
        for slug in RECIPE_IDS:
            self.assertEqual(files[RECIPE_DOWNLOAD_PREFIX + slug + ".mjs"],
                             (ROOT / (RECIPE_SOURCE_PREFIX + slug + ".mjs")).read_bytes())
        expected = validate_landing(files)
        self.assertEqual(expected, set(files) | {STUDIO_PAGE, ".nojekyll"})
        with tempfile.TemporaryDirectory(prefix="tria-recipe-output-") as tmp:
            output = Path(tmp)
            copy_static(files, output)
            studio = output / STUDIO_PAGE
            studio.parent.mkdir()
            studio.write_bytes(b"synthetic layout test only")
            verify_output(files, output, expected)
            recipe = RECIPE_DOWNLOAD_PREFIX + RECIPE_IDS[0] + ".mjs"
            (output / recipe).write_bytes(files[recipe] + b" ")
            with self.assertRaisesRegex(ValueError, "static bytes changed: " + recipe):
                verify_output(files, output, expected)


class PagesRibbonFixtureTests(unittest.TestCase):
    """The one asset-backed task must be runnable from two local downloads."""

    def test_native_ribbon_fixture_link_and_relative_command(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT

        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")

        class RibbonLinks(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.rows = []

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "a" and "sdk-task-fixture-download" in a.get("class", "").split():
                    self.rows.append((self.card, a.get("href"), a.get("download")))

            def handle_endtag(self, tag):
                if tag == "article":
                    self.card = None

        def verify(html):
            parser = RibbonLinks()
            parser.feed(html)
            parser.close()
            self.assertEqual(parser.rows, [
                ("sample-a-model-clip", "recipes/ribbon.glb", "ribbon.glb")
            ], "R53_NATIVE_RIBBON_FIXTURE_REQUIRED: exactly one same-site fixture download")
            self.assertEqual(html.count("<code>node sample-a-model-clip.mjs ./ribbon.glb</code>"), 1)

        verify(page)
        good = 'href="recipes/ribbon.glb" download="ribbon.glb"'
        self.assertEqual(page.count(good), 1)
        for bad in (
            'href="recipes/other.glb" download="ribbon.glb"',
            'href="recipes/ribbon.glb" download="renamed.glb"',
            'href="recipes/ribbon.glb"',
        ):
            with self.subTest(bad=bad), self.assertRaises(AssertionError):
                verify(page.replace(good, bad, 1))
        with self.assertRaises(AssertionError):
            verify(page.replace("node sample-a-model-clip.mjs ./ribbon.glb",
                                "node sample-a-model-clip.mjs /path/to/ribbon.glb", 1))

    def test_ribbon_fixture_emission_and_exact_admission(self):
        import hashlib
        import json
        import struct
        from build_pages import collect_pages_static, MIGRATION_DOWNLOADS
        from package import project
        from pages_tasks import ROOT, RECIPE_SOURCE_PREFIX, RECIPE_IDS

        fixture = "crates/tria-assets/fixtures/ribbon.glb"
        public = "recipes/ribbon.glb"
        original = (ROOT / fixture).read_bytes()
        self.assertEqual(len(original), 2664)
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         "c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0")
        self.assertEqual(struct.unpack_from("<4sII", original), (b"glTF", 2, len(original)))
        json_length, kind = struct.unpack_from("<I4s", original, 12)
        self.assertEqual(kind, b"JSON")
        model = json.loads(original[20:20 + json_length])
        self.assertEqual([a["name"] for a in model["animations"]], ["Lift and billow"])
        self.assertTrue(model["buffers"] and all("uri" not in b for b in model["buffers"]))
        self.assertTrue(all("uri" not in i for i in model.get("images", [])))
        names = {n for n, _ in project() if n.startswith("apps/site/")}
        names.update(RECIPE_SOURCE_PREFIX + slug + ".mjs" for slug in RECIPE_IDS)
        names.update({"scripts/pages-tasks/catalog.json", fixture})
        names.update(row[0] for row in MIGRATION_DOWNLOADS.values())
        names.add("scripts/pages-tasks/advanced/export-model-clip.mjs")
        names.add("scripts/pages-tasks/geometry/inspect-and-edit-mesh.mjs")
        names.add("scripts/pages-tasks/materials/select-material-variant.mjs")
        names.add("scripts/pages-tasks/hierarchy/group-selection-atomically.mjs")
        names.add("scripts/pages-tasks/ownership/make-geometry-unique.mjs")
        names.add("scripts/pages-tasks/texture/inspect-and-edit-texture.mjs")
        names.add("scripts/pages-tasks/scene-json/save-reopen-static-scene.mjs")
        names.add("scripts/pages-tasks/normals/repair-mesh-normals.mjs")
        with tempfile.TemporaryDirectory(prefix="tria-ribbon-fixture-") as tmp:
            root = Path(tmp)
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / name).read_bytes())
            files = collect_pages_static(root, names)
            self.assertEqual(files.get(public), original,
                             "R53_NATIVE_RIBBON_FIXTURE_REQUIRED: exact output-only fixture")
            self.assertEqual(len(files), 35)
            expected = validate_landing(files)
            self.assertEqual(len(expected), 37)
            self.assertEqual({p for p in files if p.startswith("recipes/")},
                             {"recipes/" + slug + ".mjs" for slug in RECIPE_IDS} | {public,"recipes/export-model-clip.mjs","recipes/inspect-and-edit-mesh.mjs","recipes/select-material-variant.mjs","recipes/group-selection-atomically.mjs","recipes/make-geometry-unique.mjs","recipes/inspect-and-edit-texture.mjs","recipes/save-reopen-static-scene.mjs","recipes/repair-mesh-normals.mjs"})
            path = root / fixture
            with self.assertRaisesRegex(ValueError, "Missing tracked ribbon fixture"):
                collect_pages_static(root, names - {fixture})
            path.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_pages_static(root, names)
            changed = bytearray(original)
            changed[-1] ^= 1
            path.write_bytes(changed)
            with self.assertRaisesRegex(ValueError, "exact ribbon fixture"):
                collect_pages_static(root, names)
            path.unlink()
            sentinel = root / "sentinel.glb"
            sentinel.write_bytes(original)
            path.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_pages_static(root, names)
            self.assertEqual(sentinel.read_bytes(), original)
            path.unlink()
            path.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_pages_static(root, names)
            path.rmdir()
            path.write_bytes(original)
            # No unrelated fixture is automatically exposed by the collector.
            other = path.with_name("unrelated.glb")
            other.write_bytes(original)
            other_name = other.relative_to(root).as_posix()
            (root / "scripts/pages-tasks/catalog.json").write_bytes(
                (ROOT / "scripts/pages-tasks/catalog.json").read_bytes().replace(
                    fixture.encode(), other_name.encode()))
            with self.assertRaisesRegex(ValueError, "Only the canonical ribbon fixture"):
                collect_pages_static(root, names | {other_name})
            (root / "scripts/pages-tasks/catalog.json").write_bytes(
                (ROOT / "scripts/pages-tasks/catalog.json").read_bytes())
            self.assertEqual(collect_pages_static(root, names | {other_name}), files)
            output = root / "output"
            output.mkdir()
            copy_static(files, output)
            studio = output / STUDIO_PAGE
            studio.parent.mkdir()
            studio.write_bytes(b"synthetic layout test only")
            verify_output(files, output, expected)
            (output / public).write_bytes(changed)
            with self.assertRaisesRegex(ValueError, "static bytes changed: " + public):
                verify_output(files, output, expected)


class PagesThreeMigrationTests(unittest.TestCase):
    """A bounded, self-contained Three.js GLB interchange lesson."""

    def test_exact_native_migration_lesson_and_local_index_link(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")

        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.rows = []
                self.lesson = 0
                self.index = 0
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "section" and a.get("id") == "threejs-bridge":
                    self.lesson += 1
                if tag == "a" and a.get("id", "").startswith("migration-download-"):
                    self.rows.append((a["id"], a.get("href"), a.get("download")))
                if tag == "a" and a.get("href") == "#threejs-bridge":
                    self.index += 1

        def verify(html):
            h = Links()
            h.feed(html)
            h.close()
            self.assertEqual(h.lesson, 1, "R54_MIGRATION_LESSON_REQUIRED")
            self.assertEqual(h.index, 1, "R54_EXACT_MIGRATION_INDEX_LINK_REQUIRED")
            self.assertEqual(h.rows, [
                ("migration-download-glb", "migration/bridge.glb", "bridge.glb"),
                ("migration-download-script", "migration/bridge-import.mjs", "bridge-import.mjs"),
                ("migration-download-license", "migration/LICENSE-MIT.txt", "LICENSE-MIT.txt"),
            ], "R54_EXACT_MIGRATION_DOWNLOADS_REQUIRED")
            self.assertEqual(html.count("<code>node bridge-import.mjs ./bridge.glb bridge-output</code>"), 1)
            self.assertIn("Historical R28", html)
            self.assertIn("2026 Tria.rs Contributors", html)
        verify(page)
        for good, bad in (
            ('href="migration/bridge.glb" download="bridge.glb"', 'href="migration/other.glb" download="bridge.glb"'),
            ('href="migration/bridge-import.mjs" download="bridge-import.mjs"', 'href="migration/bridge-import.mjs" download="changed.mjs"'),
            ('href="migration/LICENSE-MIT.txt" download="LICENSE-MIT.txt"', 'href="migration/LICENSE-MIT.txt"'),
            ('href="#threejs-bridge"', 'href="#resources"'),
        ):
            self.assertEqual(page.count(good), 1)
            with self.assertRaises(AssertionError):
                verify(page.replace(good, bad, 1))

    def test_exact_migration_outputs_and_admission_denials(self):
        import hashlib
        import json
        import struct
        from build_pages import collect_pages_static
        from package import project
        from pages_tasks import ROOT, RECIPE_SOURCE_PREFIX, RECIPE_IDS
        exact = {
            "migration/bridge.glb": ("docs/evidence/three-glb-bridge/bridge.glb", 1228,
                "61fe03bc0e2e1c2eb8ffba19ca88da71079175c234980015c7c779d80c0f1579"),
            "migration/bridge-import.mjs": ("scripts/three-glb-bridge/bridge-import.mjs", 4989,
                "a9ca96415db4c9ab39c70efd697d716a4d39229374f506e07909a4d59e67d622"),
            "migration/LICENSE-MIT.txt": ("LICENSE-MIT", 1077,
                "ce0b3dcc5df905217e8b20e903ee0f817e824da5b3d532b145a68571ef4f9227"),
        }
        expected = {}
        for name, (source, size, sha) in exact.items():
            raw = (ROOT / source).read_bytes()
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, sha))
            expected[name] = raw
        glb = expected["migration/bridge.glb"]
        self.assertEqual(struct.unpack_from("<4sII", glb), (b"glTF", 2, 1228))
        length, kind = struct.unpack_from("<I4s", glb, 12)
        self.assertEqual(kind, b"JSON")
        model = json.loads(glb[20:20 + length])
        self.assertEqual(model["asset"]["generator"], "THREE.GLTFExporter r188")
        self.assertEqual([n["name"] for n in model["nodes"]], ["BridgeGroup", "BridgeTriangle"])
        self.assertTrue(all("uri" not in b for b in model["buffers"]))
        self.assertNotIn("images", model)
        self.assertIn(b"Copyright (c) 2026 Tria.rs Contributors", expected["migration/LICENSE-MIT.txt"])
        names = {n for n, _ in project() if n.startswith("apps/site/")}
        names.update(RECIPE_SOURCE_PREFIX + slug + ".mjs" for slug in RECIPE_IDS)
        names.update({"scripts/pages-tasks/catalog.json", "crates/tria-assets/fixtures/ribbon.glb"})
        names.update(row[0] for row in exact.values())
        names.add("scripts/pages-tasks/advanced/export-model-clip.mjs")
        names.add("scripts/pages-tasks/geometry/inspect-and-edit-mesh.mjs")
        names.add("scripts/pages-tasks/materials/select-material-variant.mjs")
        names.add("scripts/pages-tasks/hierarchy/group-selection-atomically.mjs")
        names.add("scripts/pages-tasks/ownership/make-geometry-unique.mjs")
        names.add("scripts/pages-tasks/texture/inspect-and-edit-texture.mjs")
        names.add("scripts/pages-tasks/scene-json/save-reopen-static-scene.mjs")
        names.add("scripts/pages-tasks/normals/repair-mesh-normals.mjs")
        with tempfile.TemporaryDirectory(prefix="tria-migration-") as tmp:
            root = Path(tmp)
            for name in names:
                f = root / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes((ROOT / name).read_bytes())
            files = collect_pages_static(root, names)
            self.assertEqual({n: b for n, b in files.items() if n.startswith("migration/")},
                             expected, "R54_EXACT_MIGRATION_OUTPUTS_REQUIRED")
            self.assertEqual(len(files), 35)
            output_names = validate_landing(files)
            self.assertEqual(len(output_names), 37)
            for name, (source, _, _) in exact.items():
                path = root / source
                original = path.read_bytes()
                with self.subTest(source=source, denial="untracked"), self.assertRaisesRegex(ValueError, "Missing tracked migration"):
                    collect_pages_static(root, names - {source})
                path.unlink()
                with self.subTest(source=source, denial="missing"), self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                    collect_pages_static(root, names)
                path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                with self.subTest(source=source, denial="same-length mutation"), self.assertRaisesRegex(ValueError, "exact migration"):
                    collect_pages_static(root, names)
                path.unlink()
                sentinel = root / "sentinel"
                sentinel.write_bytes(original)
                path.symlink_to(sentinel)
                with self.subTest(source=source, denial="symlink"), self.assertRaisesRegex(ValueError, "Symlinked"):
                    collect_pages_static(root, names)
                self.assertEqual(sentinel.read_bytes(), original)
                path.unlink()
                path.mkdir()
                with self.subTest(source=source, denial="directory"), self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                    collect_pages_static(root, names)
                path.rmdir()
                path.write_bytes(original)
            page = root / "apps/site/index.html"
            original_page = page.read_bytes()
            page.write_bytes(original_page.replace(b'download="bridge.glb"', b'download="modified.glb"', 1))
            with self.assertRaisesRegex(ValueError, "exact migration lesson"):
                collect_pages_static(root, names)
            page.write_bytes(original_page)
            unrelated = root / "docs/evidence/three-glb-bridge/unrelated.glb"
            unrelated.write_bytes(glb)
            self.assertEqual(collect_pages_static(root, names | {unrelated.relative_to(root).as_posix()}), files)
            output = root / "output"
            output.mkdir()
            copy_static(files, output)
            studio = output / STUDIO_PAGE
            studio.parent.mkdir()
            studio.write_bytes(b"synthetic layout test only")
            verify_output(files, output, output_names)
            (output / "migration/bridge.glb").write_bytes(glb[:-1] + bytes([glb[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "static bytes changed: migration/bridge.glb"):
                verify_output(files, output, output_names)

    def test_migration_input_paths_trigger_pages_preview(self):
        from fnmatch import fnmatchcase
        import re
        from pages_tasks import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text()
        match = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)", workflow)
        self.assertIsNotNone(match)
        patterns = re.findall(r"(?m)^      - '([^']+)'$", match.group(1))
        required = ["LICENSE-MIT", "docs/evidence/three-glb-bridge/bridge.glb",
                    "scripts/three-glb-bridge/bridge-import.mjs", "scripts/pages-migration-browser.cjs"]
        missing = [n for n in required if not any(fnmatchcase(n, pattern) for pattern in patterns)]
        self.assertEqual(missing, [], "R54_MIGRATION_PAGES_TRIGGER_REQUIRED")


class PagesBackendGuideTests(unittest.TestCase):
    def test_four_static_routes_and_native_radio_inventory(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        expected = ["cpu", "asset-cpu", "webgpu", "webgl2"]
        def verify(html):
            class Inventory(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.routes = []
                    self.radios = []
                def handle_starttag(self, tag, attrs):
                    a = dict(attrs)
                    if "data-backend-profile" in a:
                        self.routes.append(a["data-backend-profile"])
                        self.assertion(tag == "article" and "hidden" not in a)
                    if tag == "input" and a.get("name") == "backend-profile":
                        self.assertion(a.get("type") == "radio")
                        self.radios.append(a["value"])
                assertion = staticmethod(self.assertTrue)
            parser = Inventory()
            parser.feed(html)
            self.assertEqual(parser.routes, expected)
            self.assertEqual(parser.radios, expected)
        verify(page)
        with self.assertRaises(AssertionError):
            verify(page.replace('data-backend-profile="cpu"', 'data-backend-profile="cpu" hidden', 1))
        with self.assertRaises(AssertionError):
            verify(page.replace('data-backend-profile="cpu"', 'data-backend-profile="unknown"', 1))


class PagesDeveloperIndexTests(unittest.TestCase):
    def test_compact_index_and_historical_evidence_contract(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")

        class Sections(HTMLParser):
            def __init__(self):
                super().__init__()
                self.ids = {}
                self.options = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if "id" in a:
                    self.ids[a["id"]] = (tag, a)
                if tag == "option" and a.get("value") in {"all", "scene", "recipe", "route", "doc"}:
                    self.options.append(a["value"])

        h = Sections()
        h.feed(page)
        for key, tag in (
            ("developer-index", "section"), ("developer-index-tools", "div"),
            ("developer-index-search", "input"), ("developer-index-kind", "select"),
            ("developer-index-status", "p"), ("developer-index-results", "ul"),
            ("r46-static-comparison", "article"), ("r46-moving-comparison", "article"),
        ):
            self.assertIn(key, h.ids)
            self.assertEqual(h.ids[key][0], tag)
        self.assertIn("hidden", h.ids["developer-index-tools"][1])
        self.assertEqual(h.ids["developer-index-search"][1]["maxlength"], "120")
        self.assertEqual(h.options, ["all", "scene", "recipe", "route", "doc"])
        self.assertEqual(h.ids["developer-index-status"][1]["role"], "status")
        for href in (
            "packages/tria-web/README.md#editing-imported-model-resources",
            "docs/ASSETS.md#exact-gltf-level-zero-sampling",
            "docs/OPAQUE_MATERIAL_PREPARATION.md",
            "docs/LOCAL_NVIDIA_WEBGPU_COMPARISON.md",
        ):
            self.assertIn('href="https://github.com/OnourImpram/tria-rs/blob/main/' + href + '"', page)
        self.assertIn("Historical R46", page)
        for value in ("29.35 / 35.70", "29.30 / 30.30", "34.90 / 42.50",
                      "31.45 / 34.50", "17.25 / 22.10", "18.00 / 22.10",
                      "20.60 / 22.90", "19.85 / 20.60"):
            self.assertIn(value, page)


class PagesMaterialLabTests(unittest.TestCase):
    def test_authored_sample_and_static_download_link(self):
        from hashlib import sha256
        from html.parser import HTMLParser
        from pages_material_lab import PUBLIC_PATH, build_material_lab
        from pages_tasks import ROOT
        source = (ROOT / "apps/site" / PUBLIC_PATH).read_bytes()
        self.assertEqual(source, build_material_lab())
        self.assertEqual(sha256(source).hexdigest(),
                         "4110ce226208c90738ab17a949c8bc3d497defed20c42959efbd2a055cabd3f9")

        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.links = {}
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "a" and a.get("id", "").startswith("material-lab-"):
                    self.links[a["id"]] = a
        h = Links()
        h.feed((ROOT / "apps/site/index.html").read_text(encoding="utf8"))
        self.assertEqual(h.links["material-lab-download"]["href"], PUBLIC_PATH)
        self.assertEqual(h.links["material-lab-download"]["download"], "material-study.glb")
        self.assertEqual(h.links["material-lab-open"]["href"], "studio/#cpu")


class PagesSocialMetadataTests(unittest.TestCase):
    def test_canonical_share_url_and_hero_description(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT

        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        base = "https://onourimpram.github.io/tria-rs/"

        class ShareMetadata(HTMLParser):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.in_head = False
                self.tags = {}
                self.hero_alts = []

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "head":
                    self.in_head = True
                if tag == "meta" and a.get("property", "").startswith("og:"):
                    self.tags.setdefault(a["property"], []).append(
                        (self.in_head, a.get("content", ""))
                    )
                if tag == "img" and a.get("src") == "assets/hero.webp":
                    self.hero_alts.append(a.get("alt", ""))

            def handle_endtag(self, tag):
                if tag == "head":
                    self.in_head = False

        def verify(html):
            h = ShareMetadata()
            h.feed(html)
            h.close()
            for key in ("og:title", "og:description", "og:type", "og:url",
                        "og:image", "og:image:alt"):
                entries = h.tags.get(key, [])
                self.assertEqual(len(entries), 1, key + " must appear exactly once")
                self.assertTrue(entries[0][0], key + " must be in the head")
                self.assertTrue(entries[0][1].strip(), key + " must not be empty")
            self.assertEqual(h.tags["og:type"][0][1], "website")
            self.assertEqual(h.tags["og:url"][0][1], base)
            self.assertEqual(h.tags["og:image"][0][1], base + "assets/hero.webp")
            self.assertEqual(len(h.hero_alts), 1)
            self.assertTrue(h.hero_alts[0].strip())
            self.assertEqual(h.tags["og:image:alt"][0][1], h.hero_alts[0])

        verify(page)
        self.assertTrue((ROOT / "apps/site/assets/hero.webp").is_file())
        url = '<meta property="og:url" content="' + base + '">'
        alt = '<meta property="og:image:alt" content="'
        mutations = (
            page.replace(url, "", 1),
            page.replace(url, url + url, 1),
            page.replace(url, url.replace(base, base + "?developer-search=glTF"), 1),
            page.replace(url, url.replace(base, "https://onourimpram.github.io/"), 1),
            page.replace(url, "", 1).replace("<body>", "<body>" + url, 1),
            page.replace(alt, alt + "Unrelated image: ", 1),
            page.replace('content="' + base + 'assets/hero.webp"',
                         'content="https://example.invalid/hero.webp"', 1),
        )
        for index, mutated in enumerate(mutations):
            with self.subTest(mutation=index):
                self.assertNotEqual(mutated, page)
                with self.assertRaises(AssertionError):
                    verify(mutated)



class PagesStudioPresetSourceTests(unittest.TestCase):
    def test_current_authored_studio_source_map_and_hidden_defaults(self):
        from package import ROOT
        from html.parser import HTMLParser
        import hashlib
        import json
        import re

        ranges = {
            "gltf-pbr-gallery": "L367-L398",
            "physical-pbr-matrix": "L400-L529",
            "csm-shadows": "L531-L703",
            "clustered-64-lights": "L705-L864",
            "gpu-skin-morph-ik": "L866-L1017",
            "physics-sandbox": "L1019-L1189",
            "gaussian-splatting": "L1191-L1247",
            "live-shader-graph": "L1390-L1476",
            "deterministic-particles": "L1506-L1585",
            "terrain-lod-octree": "L1587-L1790",
        }
        source = "https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs"
        # The pinned source file was independently compared byte-for-byte
        # with this release's actual ten authored scene builders.
        raw = (ROOT / "apps/studio/src/scenes.rs").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), "d42c1469fc46b4ce79f98df45a5950ba5cb939ad8539830e1b0e4172abb22766")
        landing = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        self.assertEqual(re.findall(r'class="scene-source" href="([^"]+)"', landing),
                         [source + "#" + r for r in ranges.values()])

        class LinkHTML(HTMLParser):
            def __init__(self):
                super().__init__()
                self.sections = []
                self.links = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if a.get("id") == "preset-source":
                    self.sections.append((tag, a))
                if a.get("id") == "preset-source-link":
                    self.links.append((tag, a))

        def check(template):
            mapping = re.search(r"const PRESET_SOURCE_LINES = Object\.freeze\((\{[^\n]*\n(?:.*\n)*?\})\);", template)
            self.assertIsNotNone(mapping, "R55_PRESET_SOURCE_REQUIRED: exact authored preset map")
            pairs = json.loads(mapping.group(1), object_pairs_hook=lambda x: x)
            self.assertEqual(pairs, list(ranges.items()))
            self.assertEqual(template.count("const PRESET_SOURCE_ROOT = '" + source + "';"), 1)
            scenes = re.search(r"const SCENES = \[\n(.*?)\n\];", template, re.S)
            self.assertIsNotNone(scenes)
            self.assertEqual(re.findall(r"'([^']+)'\]\s*,?", scenes.group(1)), list(ranges) + ["local-asset"])
            parser = LinkHTML()
            parser.feed(template)
            parser.close()
            self.assertEqual(len(parser.sections), 1)
            tag, sec = parser.sections[0]
            self.assertEqual(tag, "section")
            self.assertIn("hidden", sec)
            self.assertEqual(len(parser.links), 1)
            tag, a = parser.links[0]
            self.assertEqual(tag, "a")
            self.assertNotIn("href", a)
            self.assertEqual(a.get("target"), "_blank")
            self.assertEqual(set(a.get("rel", "").split()), {"noopener", "noreferrer"})
            self.assertEqual(a.get("aria-describedby"), "preset-source-help")

        studio = (ROOT / "apps/studio/index.html").read_text(encoding="utf8")
        check(studio)
        for changed in (
            studio.replace('"L367-L398"', '"L400-L529"', 1),
            studio.replace('"physics-sandbox": "L1019-L1189"', '"local-asset": "L1019-L1189"', 1),
            studio.replace('"terrain-lod-octree": "L1587-L1790"', '"gltf-pbr-gallery": "L1587-L1790"', 1),
            studio.replace("const PRESET_SOURCE_ROOT = '" + source, "const PRESET_SOURCE_ROOT = 'https://example.invalid/scene", 1),
            studio.replace('id="preset-source" hidden', 'id="preset-source"', 1),
            studio.replace('id="preset-source-link"', 'id="preset-source-link" href="https://example.invalid/scene"', 1),
            studio.replace('rel="noopener noreferrer" aria-describedby="preset-source-help"', 'rel="noopener" aria-describedby="preset-source-help"', 1),
        ):
            self.assertNotEqual(changed, studio)
            with self.assertRaises(AssertionError):
                check(changed)


class PagesAssemblyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="tria-pages-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.site = self.root / "apps/site"
        (self.site / "assets").mkdir(parents=True)
        self.inputs = {
            "index.html": HTML,
            "landing.css": b"body{background-image:url('./assets/one.png')}",
            "landing.js": b"console.log('fixture');",
            "assets/one.png": PIXEL,
        }
        for name, data in self.inputs.items():
            (self.site / name).write_bytes(data)
        self.names = {SITE_PREFIX + name for name in self.inputs}

    def test_exact_static_and_studio_layout(self):
        got = collect_site(self.root, self.names)
        self.assertEqual(got, self.inputs)
        expected = validate_landing(got)
        self.assertEqual(expected, set(self.inputs) | {STUDIO_PAGE, ".nojekyll"})
        output = self.root / "pages"
        output.mkdir()
        copy_static(got, output)
        # Assembly-only fixture, explicitly not a real Studio or build binding.
        studio = output / STUDIO_PAGE
        studio.parent.mkdir()
        studio.write_bytes(b"synthetic layout test only")
        verify_output(got, output, expected)
        self.assertEqual((output / ".nojekyll").read_bytes(), b"")
        self.assertEqual((output / "assets/one.png").read_bytes(), PIXEL)

    def test_exact_material_lab_admission_and_rejections(self):
        from pages_material_lab import PUBLIC_PATH, build_material_lab
        fixture = self.site / PUBLIC_PATH
        fixture.parent.mkdir()
        raw = build_material_lab()
        fixture.write_bytes(raw)
        names = self.names | {SITE_PREFIX + PUBLIC_PATH}
        # Specific authored sample, not a general executable or model allowlist.
        self.assertEqual(collect_site(self.root, names)[PUBLIC_PATH], raw)
        changed = raw[:-1] + bytes([raw[-1] ^ 1])
        fixture.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, "material lab differs"):
            collect_site(self.root, names)
        fixture.unlink()
        outside = self.root / "sentinel.glb"
        outside.write_bytes(raw)
        fixture.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "Symlinked"):
            collect_site(self.root, names)
        self.assertEqual(outside.read_bytes(), raw)
        fixture.unlink()
        fixture.write_bytes(raw)
        other = self.site / "examples/other.glb"
        other.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "only.*exact authored example"):
            collect_site(self.root, names | {SITE_PREFIX + "examples/other.glb"})
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            collect_site(self.root, names)

    def test_missing_tracked_landing(self):
        with self.assertRaisesRegex(ValueError, "Missing tracked landing"):
            collect_site(self.root, self.names - {SITE_PREFIX + "landing.js"})

    def test_untracked_image_is_not_silently_copied(self):
        (self.site / "assets/extra.png").write_bytes(PIXEL)
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            collect_site(self.root, self.names)

    def test_symlink_file_is_denied(self):
        path = self.site / "assets/one.png"
        path.unlink()
        outside = self.root / "outside.png"
        outside.write_bytes(PIXEL)
        path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "Symlinked"):
            collect_site(self.root, self.names)
        self.assertEqual(outside.read_bytes(), PIXEL)

    def test_nonimage_and_unknown_extension(self):
        (self.site / "assets/one.png").write_bytes(b"not an image")
        with self.assertRaisesRegex(ValueError, "invalid Pages image"):
            collect_site(self.root, self.names)
        (self.site / "assets/one.png").unlink()
        (self.site / "assets/one.txt").write_bytes(b"foreign")
        with self.assertRaisesRegex(ValueError, "only the three landing files"):
            collect_site(self.root, (self.names - {SITE_PREFIX + "assets/one.png"})
                         | {SITE_PREFIX + "assets/one.txt"})

    def test_broken_links_and_nonlocal_resources(self):
        for old, new, message in (
            (b"assets/one.png", b"assets/missing.png", "Missing local Pages target"),
            (b"./studio/", b"/studio/", "Root-relative Pages URL"),
            (b"./studio/", b"../studio/", "Unsafe path"),
            (b"#top", b"#missing", "Missing landing anchor"),
            (b"landing.js", b"https://example.test/remote.js", "Nonlocal Pages resource"),
        ):
            with self.subTest(new=new):
                changed = {**self.inputs, "index.html": HTML.replace(old, new, 1)}
                with self.assertRaisesRegex(ValueError, message):
                    validate_landing(changed)
        changed = {**self.inputs, "landing.css": b"body{background:url(assets/missing.png)}"}
        with self.assertRaisesRegex(ValueError, "Missing local Pages CSS resource"):
            validate_landing(changed)

    def test_output_inventory_and_bytes_checked(self):
        output = self.root / "pages"
        output.mkdir()
        copy_static(self.inputs, output)
        expected = validate_landing(self.inputs)
        studio = output / STUDIO_PAGE
        studio.parent.mkdir()
        studio.write_bytes(b"synthetic layout only")
        (output / "extra.txt").write_text("unexpected")
        with self.assertRaisesRegex(ValueError, "inventory mismatch"):
            verify_output(self.inputs, output, expected)
        (output / "extra.txt").unlink()
        (output / "landing.css").write_text("changed")
        with self.assertRaisesRegex(ValueError, "static bytes changed"):
            verify_output(self.inputs, output, expected)

    def test_destinations_nonexistent_and_separate(self):
        output = self.root / "pages"
        report = self.root / "studio-report.json"
        self.assertEqual(check_destinations(output, report, set()), (output, report))
        with self.assertRaisesRegex(ValueError, "overlap"):
            check_destinations(output, output / "report.json", set())
        report.write_bytes(b"sentinel")
        with self.assertRaisesRegex(ValueError, "new file"):
            check_destinations(output, report, set())
        self.assertEqual(report.read_bytes(), b"sentinel")
        report.unlink()
        output.mkdir()
        with self.assertRaisesRegex(ValueError, "new directory"):
            check_destinations(output, report, set())

    def test_destination_symlink_keeps_sentinel(self):
        other = self.root / "sentinel"
        other.write_bytes(b"unchanged")
        report = self.root / "linked-report"
        report.symlink_to(other)
        with self.assertRaisesRegex(ValueError, "Symlinked"):
            check_destinations(self.root / "pages", report, set())
        self.assertEqual(other.read_bytes(), b"unchanged")


class PagesAnimationExportLessonTests(unittest.TestCase):
    def test_explicit_export_lesson_is_native_and_exact(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.rows = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "a" and a.get("id") == "animation-export-download":
                    self.rows.append((self.card, a.get("href"), a.get("download")))
            def handle_endtag(self, tag):
                if tag == "article":
                    self.card = None
        h = Links()
        h.feed(page)
        h.close()
        self.assertEqual(h.rows, [("sample-a-model-clip", "recipes/export-model-clip.mjs",
                                  "export-model-clip.mjs")],
                         "R56_EXPORT_LESSON_REQUIRED: one native follow-on inside the existing clip card")
        self.assertEqual(page.count("<code>node export-model-clip.mjs ./ribbon.glb ./ribbon-animated.glb</code>"), 1)

        # The canonical generator rejects route, filename or command drift.
        from pages_tasks import check_section
        self.assertTrue(check_section(page))
        good = 'href="recipes/export-model-clip.mjs" download="export-model-clip.mjs"'
        self.assertEqual(page.count(good), 1)
        for wrong in (
            'href="recipes/other.mjs" download="export-model-clip.mjs"',
            'href="recipes/export-model-clip.mjs" download="renamed.mjs"',
            'href="recipes/export-model-clip.mjs"',
        ):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "differs from exact"):
                check_section(page.replace(good, wrong, 1))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace("./ribbon-animated.glb</code>", "./ribbon.glb</code>", 1))

    def test_animation_export_output_exact_and_admission_denials(self):
        import hashlib
        from build_pages import collect_animation_export_download, collect_pages_static
        from package import project
        from pages_tasks import (ROOT, ANIMATION_EXPORT_SOURCE, ANIMATION_EXPORT_DOWNLOAD,
                                 ANIMATION_EXPORT_BYTES, ANIMATION_EXPORT_SHA256)
        from fnmatch import fnmatchcase
        import re
        source = (ROOT / ANIMATION_EXPORT_SOURCE).read_bytes()
        self.assertEqual((len(source), hashlib.sha256(source).hexdigest()),
                         (6463, "e297c0aadf0f432dfda6f992e1959ef3c44bc3e3f5b2610acf5a1699acc0ad6b"))
        self.assertEqual(len(source), ANIMATION_EXPORT_BYTES)
        self.assertEqual(hashlib.sha256(source).hexdigest(), ANIMATION_EXPORT_SHA256)
        files = collect_pages_static(ROOT, set(dict(project())))
        self.assertEqual(files[ANIMATION_EXPORT_DOWNLOAD], source)
        self.assertEqual(len(files), 35)
        self.assertEqual(len(validate_landing(files)), 37)
        names = {ANIMATION_EXPORT_SOURCE}
        with tempfile.TemporaryDirectory(prefix="tria-animation-lesson-") as tmp:
            root = Path(tmp)
            entry = root / ANIMATION_EXPORT_SOURCE
            entry.parent.mkdir(parents=True)
            entry.write_bytes(source)
            expected = {ANIMATION_EXPORT_DOWNLOAD: source}
            self.assertEqual(collect_animation_export_download(root, names), expected)
            with self.assertRaisesRegex(ValueError, "Tracked animation export"):
                collect_animation_export_download(root, set())
            extra = entry.with_name("unknown.mjs")
            extra.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "Tracked animation export"):
                collect_animation_export_download(root, names | {extra.relative_to(root).as_posix()})
            with self.assertRaisesRegex(ValueError, "directory differs"):
                collect_animation_export_download(root, names)
            extra.unlink()
            entry.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_animation_export_download(root, names)
            entry.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "differs from exact source"):
                collect_animation_export_download(root, names)
            entry.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(source)
            entry.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_animation_export_download(root, names)
            self.assertEqual(sentinel.read_bytes(), source)
            entry.unlink()
            entry.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_animation_export_download(root, names)
            entry.rmdir()
            entry.write_bytes(source)
            self.assertEqual(collect_animation_export_download(root, names), expected)
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)",workflow)
        self.assertIsNotNone(paths)
        patterns = re.findall(r"(?m)^      - '([^']+)'$",paths.group(1))
        for name in (ANIMATION_EXPORT_SOURCE, "scripts/pages-tasks/animation-export-browser.cjs",
                     "scripts/pages-tasks/verify-animation-export.py"):
            self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns), name)

class PagesMeshSnapshotLessonTests(unittest.TestCase):
    def test_mesh_snapshot_lesson_is_native_and_exact(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.rows = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "a" and a.get("id") == "mesh-snapshot-download":
                    self.rows.append((self.card, a.get("href"), a.get("download")))
            def handle_endtag(self, tag):
                if tag == "article":
                    self.card = None
        h = Links()
        h.feed(page)
        h.close()
        self.assertEqual(h.rows, [("derive-mesh-edges", "recipes/inspect-and-edit-mesh.mjs",
                                  "inspect-and-edit-mesh.mjs")],
                         "R57_MESH_SNAPSHOT_LESSON_REQUIRED: one native follow-on inside the existing edge card")
        self.assertEqual(page.count("<code>node inspect-and-edit-mesh.mjs</code>"), 1)

        # The canonical generator rejects route, filename or command drift.
        from pages_tasks import check_section
        self.assertTrue(check_section(page))
        good = 'href="recipes/inspect-and-edit-mesh.mjs" download="inspect-and-edit-mesh.mjs"'
        self.assertEqual(page.count(good), 1)
        for wrong in (
            'href="recipes/other.mjs" download="inspect-and-edit-mesh.mjs"',
            'href="recipes/inspect-and-edit-mesh.mjs" download="renamed.mjs"',
            'href="recipes/inspect-and-edit-mesh.mjs"',
        ):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "differs from exact"):
                check_section(page.replace(good, wrong, 1))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace("node inspect-and-edit-mesh.mjs</code>", "node other.mjs</code>", 1))

    def test_mesh_snapshot_output_exact_and_admission_denials(self):
        import hashlib
        from build_pages import collect_mesh_snapshot_download, collect_pages_static
        from package import project
        from pages_tasks import (ROOT, MESH_SNAPSHOT_SOURCE, MESH_SNAPSHOT_DOWNLOAD,
                                 MESH_SNAPSHOT_BYTES, MESH_SNAPSHOT_SHA256)
        from fnmatch import fnmatchcase
        import re
        source = (ROOT / MESH_SNAPSHOT_SOURCE).read_bytes()
        self.assertEqual((len(source), hashlib.sha256(source).hexdigest()),
                         (7098, "a9538c152e43d39fd9388bd4d4b1924325911848bc5b909e7b06d7e4eb5408b1"))
        self.assertEqual(len(source), MESH_SNAPSHOT_BYTES)
        self.assertEqual(hashlib.sha256(source).hexdigest(), MESH_SNAPSHOT_SHA256)
        files = collect_pages_static(ROOT, set(dict(project())))
        self.assertEqual(files[MESH_SNAPSHOT_DOWNLOAD], source)
        self.assertEqual(len(files), 35)
        self.assertEqual(len(validate_landing(files)), 37)
        names = {MESH_SNAPSHOT_SOURCE}
        with tempfile.TemporaryDirectory(prefix="tria-mesh-snapshot-lesson-") as tmp:
            root = Path(tmp)
            entry = root / MESH_SNAPSHOT_SOURCE
            entry.parent.mkdir(parents=True)
            entry.write_bytes(source)
            expected = {MESH_SNAPSHOT_DOWNLOAD: source}
            self.assertEqual(collect_mesh_snapshot_download(root, names), expected)
            with self.assertRaisesRegex(ValueError, "Tracked mesh snapshot"):
                collect_mesh_snapshot_download(root, set())
            extra = entry.with_name("unknown.mjs")
            extra.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "Tracked mesh snapshot"):
                collect_mesh_snapshot_download(root, names | {extra.relative_to(root).as_posix()})
            with self.assertRaisesRegex(ValueError, "directory differs"):
                collect_mesh_snapshot_download(root, names)
            extra.unlink()
            entry.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_mesh_snapshot_download(root, names)
            entry.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "differs from exact source"):
                collect_mesh_snapshot_download(root, names)
            entry.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(source)
            entry.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_mesh_snapshot_download(root, names)
            self.assertEqual(sentinel.read_bytes(), source)
            entry.unlink()
            entry.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_mesh_snapshot_download(root, names)
            entry.rmdir()
            entry.write_bytes(source)
            self.assertEqual(collect_mesh_snapshot_download(root, names), expected)
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)",workflow)
        self.assertIsNotNone(paths)
        patterns = re.findall(r"(?m)^      - '([^']+)'$",paths.group(1))
        for name in (MESH_SNAPSHOT_SOURCE, "scripts/pages-tasks/mesh-snapshot-browser.cjs",
                     "scripts/pages-tasks/verify-mesh-snapshot.py"):
            self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns), name)

class PagesMaterialVariantLessonTests(unittest.TestCase):
    def test_material_variant_lesson_is_native_and_exact(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        text = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        self.assertIn('id="material-lab-download"', text)
        self.assertIn('id="material-lab-open"', text)
        self.assertEqual(text.count('id="material-variant-lesson"'), 1,
                         "R58_MATERIAL_VARIANT_LESSON_REQUIRED: native Local material lab retained but ordinal lesson missing")
        self.assertEqual(text.count('href="recipes/select-material-variant.mjs" download="select-material-variant.mjs"'),1)
        self.assertEqual(text.count('<code>node select-material-variant.mjs</code>'),1)
        from build_pages import validate_material_variant_lesson
        self.assertTrue(validate_material_variant_lesson(text.encode("utf8")))
        for old,new in [
            ('href="recipes/select-material-variant.mjs"','href="recipes/other.mjs"'),
            ('download="select-material-variant.mjs"','download="renamed.mjs"'),
            (' download="select-material-variant.mjs"',''),
            ('node select-material-variant.mjs</code>','node other.mjs</code>'),
            ('id="material-variant-lesson"','id="unrelated-lesson"'),
            ('<p class="sdk-task-command" id="material-variant-command">','<p class="sdk-task-command" id="unrelated-command">'),
        ]:
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, "exact material variant lesson"):
                validate_material_variant_lesson(text.replace(old,new,1).encode("utf8"))

    def test_material_variant_output_exact_and_admission_denials(self):
        import hashlib
        from build_pages import collect_material_variant_download, collect_pages_static
        from package import project
        from build_pages import (MATERIAL_VARIANT_SOURCE, MATERIAL_VARIANT_DOWNLOAD,
                                 MATERIAL_VARIANT_BYTES, MATERIAL_VARIANT_SHA256)
        from pages_tasks import ROOT
        from fnmatch import fnmatchcase
        import re
        source = (ROOT / MATERIAL_VARIANT_SOURCE).read_bytes()
        self.assertEqual((len(source), hashlib.sha256(source).hexdigest()),
                         (7235, "e442b813dfb7baccce8ba626e85142298f72410decdf74510781c6ff3187f369"))
        self.assertEqual(len(source), MATERIAL_VARIANT_BYTES)
        self.assertEqual(hashlib.sha256(source).hexdigest(), MATERIAL_VARIANT_SHA256)
        files = collect_pages_static(ROOT, set(dict(project())))
        self.assertEqual(files[MATERIAL_VARIANT_DOWNLOAD], source)
        self.assertEqual(len(files), 35)
        self.assertEqual(len(validate_landing(files)), 37)
        names = {MATERIAL_VARIANT_SOURCE}
        with tempfile.TemporaryDirectory(prefix="tria-material-choice-lesson-") as tmp:
            root = Path(tmp)
            entry = root / MATERIAL_VARIANT_SOURCE
            entry.parent.mkdir(parents=True)
            entry.write_bytes(source)
            expected = {MATERIAL_VARIANT_DOWNLOAD: source}
            self.assertEqual(collect_material_variant_download(root, names), expected)
            with self.assertRaisesRegex(ValueError, "Tracked material variant"):
                collect_material_variant_download(root, set())
            extra = entry.with_name("unknown.mjs")
            extra.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "Tracked material variant"):
                collect_material_variant_download(root, names | {extra.relative_to(root).as_posix()})
            with self.assertRaisesRegex(ValueError, "directory differs"):
                collect_material_variant_download(root, names)
            extra.unlink()
            entry.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_material_variant_download(root, names)
            entry.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "differs from exact source"):
                collect_material_variant_download(root, names)
            entry.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(source)
            entry.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_material_variant_download(root, names)
            self.assertEqual(sentinel.read_bytes(), source)
            entry.unlink()
            entry.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_material_variant_download(root, names)
            entry.rmdir()
            entry.write_bytes(source)
            self.assertEqual(collect_material_variant_download(root, names), expected)
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)",workflow)
        self.assertIsNotNone(paths)
        patterns = re.findall(r"(?m)^      - '([^']+)'$",paths.group(1))
        for name in (MATERIAL_VARIANT_SOURCE, "scripts/pages-tasks/material-variant-browser.cjs",
                     "scripts/pages-tasks/verify-material-variant-lesson.py"):
            self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns), name)

class PagesAtomicGroupingLessonTests(unittest.TestCase):
    def test_atomic_grouping_lesson_is_native_and_exact(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.rows = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "a" and a.get("id") == "atomic-grouping-download":
                    self.rows.append((self.card, a.get("href"), a.get("download")))
            def handle_endtag(self, tag):
                if tag == "article":
                    self.card = None
        h = Links()
        h.feed(page)
        h.close()
        self.assertEqual(h.rows, [("parent-and-place", "recipes/group-selection-atomically.mjs",
                                  "group-selection-atomically.mjs")],
                         "R59_ATOMIC_GROUPING_LESSON_REQUIRED: one native follow-on inside the existing parent card")
        self.assertEqual(page.count("<code>node group-selection-atomically.mjs</code>"), 1)

        # The canonical generator rejects route, filename or command drift.
        from pages_tasks import check_section
        self.assertTrue(check_section(page))
        good = 'href="recipes/group-selection-atomically.mjs" download="group-selection-atomically.mjs"'
        self.assertEqual(page.count(good), 1)
        for wrong in (
            'href="recipes/other.mjs" download="group-selection-atomically.mjs"',
            'href="recipes/group-selection-atomically.mjs" download="renamed.mjs"',
            'href="recipes/group-selection-atomically.mjs"',
        ):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "differs from exact"):
                check_section(page.replace(good, wrong, 1))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace("node group-selection-atomically.mjs</code>", "node other.mjs</code>", 1))

    def test_atomic_grouping_output_exact_and_admission_denials(self):
        import hashlib
        from build_pages import collect_atomic_grouping_download, collect_pages_static
        from package import project
        from pages_tasks import (ROOT, ATOMIC_GROUPING_SOURCE, ATOMIC_GROUPING_DOWNLOAD,
                                 ATOMIC_GROUPING_BYTES, ATOMIC_GROUPING_SHA256)
        from fnmatch import fnmatchcase
        import re
        source = (ROOT / ATOMIC_GROUPING_SOURCE).read_bytes()
        self.assertEqual((len(source), hashlib.sha256(source).hexdigest()),
                         (9316, "9bda419c2db9b7a0414a3a340d1678f2c4184c2cc5c92a2f27ff3a4db5de5123"))
        self.assertEqual(len(source), ATOMIC_GROUPING_BYTES)
        self.assertEqual(hashlib.sha256(source).hexdigest(), ATOMIC_GROUPING_SHA256)
        files = collect_pages_static(ROOT, set(dict(project())))
        self.assertEqual(files[ATOMIC_GROUPING_DOWNLOAD], source)
        self.assertEqual(len(files), 35)
        self.assertEqual(len(validate_landing(files)), 37)
        names = {ATOMIC_GROUPING_SOURCE}
        with tempfile.TemporaryDirectory(prefix="tria-atomic-grouping-lesson-") as tmp:
            root = Path(tmp)
            entry = root / ATOMIC_GROUPING_SOURCE
            entry.parent.mkdir(parents=True)
            entry.write_bytes(source)
            expected = {ATOMIC_GROUPING_DOWNLOAD: source}
            self.assertEqual(collect_atomic_grouping_download(root, names), expected)
            with self.assertRaisesRegex(ValueError, "Tracked atomic grouping"):
                collect_atomic_grouping_download(root, set())
            extra = entry.with_name("unknown.mjs")
            extra.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "Tracked atomic grouping"):
                collect_atomic_grouping_download(root, names | {extra.relative_to(root).as_posix()})
            with self.assertRaisesRegex(ValueError, "directory differs"):
                collect_atomic_grouping_download(root, names)
            extra.unlink()
            entry.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_atomic_grouping_download(root, names)
            entry.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "differs from exact source"):
                collect_atomic_grouping_download(root, names)
            entry.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(source)
            entry.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_atomic_grouping_download(root, names)
            self.assertEqual(sentinel.read_bytes(), source)
            entry.unlink()
            entry.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_atomic_grouping_download(root, names)
            entry.rmdir()
            entry.write_bytes(source)
            self.assertEqual(collect_atomic_grouping_download(root, names), expected)
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)",workflow)
        self.assertIsNotNone(paths)
        patterns = re.findall(r"(?m)^      - '([^']+)'$",paths.group(1))
        for name in (ATOMIC_GROUPING_SOURCE, "scripts/pages-tasks/atomic-grouping-browser.cjs",
                     "scripts/pages-tasks/verify-atomic-grouping.py"):
            self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns), name)

class PagesUniqueGeometryLessonTests(unittest.TestCase):
    def test_unique_geometry_lesson_is_native_and_exact(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.rows = []
                self.details = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "details" and a.get("id") == "unique-geometry-lesson":
                    self.details.append((self.card, "open" in a, a.get("class")))
                if tag == "a" and a.get("id") == "unique-geometry-download":
                    self.rows.append((self.card, a.get("href"), a.get("download")))
            def handle_endtag(self, tag):
                if tag == "article":
                    self.card = None
        h = Links()
        h.feed(page)
        h.close()
        self.assertEqual(h.rows, [("share-and-release", "recipes/make-geometry-unique.mjs",
                                  "make-geometry-unique.mjs")],
                         "R60_GEOMETRY_UNIQUE_LESSON_REQUIRED: one native follow-on inside the existing shared ownership card")
        self.assertEqual(h.details,[("share-and-release",False,"unique-geometry-disclosure")])
        self.assertEqual(page.count("<code>node make-geometry-unique.mjs</code>"), 1)

        # The canonical generator rejects route, filename or command drift.
        from pages_tasks import check_section
        self.assertTrue(check_section(page))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace('id="unique-geometry-lesson"', 'id="unique-geometry-lesson" open', 1))
        good = 'href="recipes/make-geometry-unique.mjs" download="make-geometry-unique.mjs"'
        self.assertEqual(page.count(good), 1)
        for wrong in (
            'href="recipes/other.mjs" download="make-geometry-unique.mjs"',
            'href="recipes/make-geometry-unique.mjs" download="renamed.mjs"',
            'href="recipes/make-geometry-unique.mjs"',
        ):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "differs from exact"):
                check_section(page.replace(good, wrong, 1))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace("node make-geometry-unique.mjs</code>", "node other.mjs</code>", 1))

    def test_unique_geometry_output_exact_and_admission_denials(self):
        import hashlib
        from build_pages import collect_unique_geometry_download, collect_pages_static
        from package import project
        from pages_tasks import (ROOT, UNIQUE_GEOMETRY_SOURCE, UNIQUE_GEOMETRY_DOWNLOAD,
                                 UNIQUE_GEOMETRY_BYTES, UNIQUE_GEOMETRY_SHA256)
        from fnmatch import fnmatchcase
        import re
        source = (ROOT / UNIQUE_GEOMETRY_SOURCE).read_bytes()
        self.assertEqual((len(source), hashlib.sha256(source).hexdigest()),
                         (9521, "4e7c9569e83452ace1f8aa23ce14266dcc6ec252612fa32687442f413f6632a6"))
        self.assertEqual(len(source), UNIQUE_GEOMETRY_BYTES)
        self.assertEqual(hashlib.sha256(source).hexdigest(), UNIQUE_GEOMETRY_SHA256)
        files = collect_pages_static(ROOT, set(dict(project())))
        self.assertEqual(files[UNIQUE_GEOMETRY_DOWNLOAD], source)
        self.assertEqual(len(files), 35)
        self.assertEqual(len(validate_landing(files)), 37)
        names = {UNIQUE_GEOMETRY_SOURCE}
        with tempfile.TemporaryDirectory(prefix="tria-unique-geometry-lesson-") as tmp:
            root = Path(tmp)
            entry = root / UNIQUE_GEOMETRY_SOURCE
            entry.parent.mkdir(parents=True)
            entry.write_bytes(source)
            expected = {UNIQUE_GEOMETRY_DOWNLOAD: source}
            self.assertEqual(collect_unique_geometry_download(root, names), expected)
            with self.assertRaisesRegex(ValueError, "Tracked unique geometry"):
                collect_unique_geometry_download(root, set())
            extra = entry.with_name("unknown.mjs")
            extra.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "Tracked unique geometry"):
                collect_unique_geometry_download(root, names | {extra.relative_to(root).as_posix()})
            with self.assertRaisesRegex(ValueError, "directory differs"):
                collect_unique_geometry_download(root, names)
            extra.unlink()
            entry.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_unique_geometry_download(root, names)
            entry.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "differs from exact source"):
                collect_unique_geometry_download(root, names)
            entry.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(source)
            entry.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_unique_geometry_download(root, names)
            self.assertEqual(sentinel.read_bytes(), source)
            entry.unlink()
            entry.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_unique_geometry_download(root, names)
            entry.rmdir()
            entry.write_bytes(source)
            self.assertEqual(collect_unique_geometry_download(root, names), expected)
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)",workflow)
        self.assertIsNotNone(paths)
        patterns = re.findall(r"(?m)^      - '([^']+)'$",paths.group(1))
        for name in (UNIQUE_GEOMETRY_SOURCE, "scripts/pages-tasks/unique-geometry-browser.cjs",
                     "scripts/pages-tasks/verify-unique-geometry.py"):
            self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns), name)

class PagesTextureInspectionLessonTests(unittest.TestCase):
    def test_texture_inspection_lesson_is_native_and_exact(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.rows = []
                self.details = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "details" and a.get("id") == "texture-inspection-lesson":
                    self.details.append((self.card, "open" in a, a.get("class")))
                if tag == "a" and a.get("id") == "texture-inspection-download":
                    self.rows.append((self.card, a.get("href"), a.get("download")))
            def handle_endtag(self, tag):
                if tag == "article":
                    self.card = None
        h = Links()
        h.feed(page)
        h.close()
        self.assertEqual(h.rows, [("render-and-pick", "recipes/inspect-and-edit-texture.mjs",
                                  "inspect-and-edit-texture.mjs")],
                         "R61_TEXTURE_READPIXELS_LESSON_REQUIRED: one native follow-on inside the existing render card")
        self.assertEqual(h.details,[("render-and-pick",False,"texture-inspection-disclosure")])
        self.assertEqual(page.count("<code>node inspect-and-edit-texture.mjs</code>"), 1)

        # The canonical generator rejects route, filename or command drift.
        from pages_tasks import check_section
        self.assertTrue(check_section(page))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace('id="texture-inspection-lesson"', 'id="texture-inspection-lesson" open', 1))
        good = 'href="recipes/inspect-and-edit-texture.mjs" download="inspect-and-edit-texture.mjs"'
        self.assertEqual(page.count(good), 1)
        for wrong in (
            'href="recipes/other.mjs" download="inspect-and-edit-texture.mjs"',
            'href="recipes/inspect-and-edit-texture.mjs" download="renamed.mjs"',
            'href="recipes/inspect-and-edit-texture.mjs"',
        ):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "differs from exact"):
                check_section(page.replace(good, wrong, 1))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace("node inspect-and-edit-texture.mjs</code>", "node other.mjs</code>", 1))

    def test_texture_inspection_output_exact_and_admission_denials(self):
        import hashlib
        from build_pages import collect_texture_inspection_download, collect_pages_static
        from package import project
        from pages_tasks import (ROOT, TEXTURE_INSPECTION_SOURCE, TEXTURE_INSPECTION_DOWNLOAD,
                                 TEXTURE_INSPECTION_BYTES, TEXTURE_INSPECTION_SHA256)
        from fnmatch import fnmatchcase
        import re
        source = (ROOT / TEXTURE_INSPECTION_SOURCE).read_bytes()
        self.assertEqual((len(source), hashlib.sha256(source).hexdigest()),
                         (8571, "472c9789593c899cf48da66e20dc6495b36e0fd3e2df9509dd7f7fd65125ac7e"))
        self.assertEqual(len(source), TEXTURE_INSPECTION_BYTES)
        self.assertEqual(hashlib.sha256(source).hexdigest(), TEXTURE_INSPECTION_SHA256)
        files = collect_pages_static(ROOT, set(dict(project())))
        self.assertEqual(files[TEXTURE_INSPECTION_DOWNLOAD], source)
        self.assertEqual(len(files), 35)
        self.assertEqual(len(validate_landing(files)), 37)
        names = {TEXTURE_INSPECTION_SOURCE}
        with tempfile.TemporaryDirectory(prefix="tria-texture-inspection-lesson-") as tmp:
            root = Path(tmp)
            entry = root / TEXTURE_INSPECTION_SOURCE
            entry.parent.mkdir(parents=True)
            entry.write_bytes(source)
            expected = {TEXTURE_INSPECTION_DOWNLOAD: source}
            self.assertEqual(collect_texture_inspection_download(root, names), expected)
            with self.assertRaisesRegex(ValueError, "Tracked texture inspection"):
                collect_texture_inspection_download(root, set())
            extra = entry.with_name("unknown.mjs")
            extra.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "Tracked texture inspection"):
                collect_texture_inspection_download(root, names | {extra.relative_to(root).as_posix()})
            with self.assertRaisesRegex(ValueError, "directory differs"):
                collect_texture_inspection_download(root, names)
            extra.unlink()
            entry.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_texture_inspection_download(root, names)
            entry.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "differs from exact source"):
                collect_texture_inspection_download(root, names)
            entry.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(source)
            entry.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_texture_inspection_download(root, names)
            self.assertEqual(sentinel.read_bytes(), source)
            entry.unlink()
            entry.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_texture_inspection_download(root, names)
            entry.rmdir()
            entry.write_bytes(source)
            self.assertEqual(collect_texture_inspection_download(root, names), expected)
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)",workflow)
        self.assertIsNotNone(paths)
        patterns = re.findall(r"(?m)^      - '([^']+)'$",paths.group(1))
        for name in (TEXTURE_INSPECTION_SOURCE, "scripts/pages-tasks/texture-inspection-browser.cjs",
                     "scripts/pages-tasks/verify-texture-inspection.py"):
            self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns), name)

class PagesSceneJsonLessonTests(unittest.TestCase):
    def test_scene_json_lesson_is_native_and_exact(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.rows = []
                self.details = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "details" and a.get("id") == "scene-json-lesson":
                    self.details.append((self.card, "open" in a, a.get("class")))
                if tag == "a" and a.get("id") == "scene-json-download":
                    self.rows.append((self.card, a.get("href"), a.get("download")))
            def handle_endtag(self, tag):
                if tag == "article":
                    self.card = None
        h = Links()
        h.feed(page)
        h.close()
        self.assertEqual(h.rows, [("batch-node-transforms", "recipes/save-reopen-static-scene.mjs",
                                  "save-reopen-static-scene.mjs")],
                         "R62_STATIC_SCENE_JSON_LESSON_REQUIRED: one native follow-on inside the existing batch transform card")
        self.assertEqual(h.details,[("batch-node-transforms",False,"scene-json-disclosure")])
        self.assertEqual(page.count("<code>node save-reopen-static-scene.mjs</code>"), 1)

        # The canonical generator rejects route, filename or command drift.
        from pages_tasks import check_section
        self.assertTrue(check_section(page))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace('id="scene-json-lesson"', 'id="scene-json-lesson" open', 1))
        good = 'href="recipes/save-reopen-static-scene.mjs" download="save-reopen-static-scene.mjs"'
        self.assertEqual(page.count(good), 1)
        for wrong in (
            'href="recipes/other.mjs" download="save-reopen-static-scene.mjs"',
            'href="recipes/save-reopen-static-scene.mjs" download="renamed.mjs"',
            'href="recipes/save-reopen-static-scene.mjs"',
        ):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "differs from exact"):
                check_section(page.replace(good, wrong, 1))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace("node save-reopen-static-scene.mjs</code>", "node other.mjs</code>", 1))

    def test_scene_json_output_exact_and_admission_denials(self):
        import hashlib
        from build_pages import collect_scene_json_download, collect_pages_static
        from package import project
        from pages_tasks import (ROOT, SCENE_JSON_SOURCE, SCENE_JSON_DOWNLOAD,
                                 SCENE_JSON_BYTES, SCENE_JSON_SHA256)
        from fnmatch import fnmatchcase
        import re
        source = (ROOT / SCENE_JSON_SOURCE).read_bytes()
        self.assertEqual((len(source), hashlib.sha256(source).hexdigest()),
                         (9757, "e6e0780b730c03ac9e5e3e395691d373e802e05b365fcbbda8c53f4160fafa99"))
        self.assertEqual(len(source), SCENE_JSON_BYTES)
        self.assertEqual(hashlib.sha256(source).hexdigest(), SCENE_JSON_SHA256)
        files = collect_pages_static(ROOT, set(dict(project())))
        self.assertEqual(files[SCENE_JSON_DOWNLOAD], source)
        self.assertEqual(len(files), 35)
        self.assertEqual(len(validate_landing(files)), 37)
        names = {SCENE_JSON_SOURCE}
        with tempfile.TemporaryDirectory(prefix="tria-scene-json-lesson-") as tmp:
            root = Path(tmp)
            entry = root / SCENE_JSON_SOURCE
            entry.parent.mkdir(parents=True)
            entry.write_bytes(source)
            expected = {SCENE_JSON_DOWNLOAD: source}
            self.assertEqual(collect_scene_json_download(root, names), expected)
            with self.assertRaisesRegex(ValueError, "Tracked scene JSON"):
                collect_scene_json_download(root, set())
            extra = entry.with_name("unknown.mjs")
            extra.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "Tracked scene JSON"):
                collect_scene_json_download(root, names | {extra.relative_to(root).as_posix()})
            with self.assertRaisesRegex(ValueError, "directory differs"):
                collect_scene_json_download(root, names)
            extra.unlink()
            entry.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_scene_json_download(root, names)
            entry.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "differs from exact source"):
                collect_scene_json_download(root, names)
            entry.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(source)
            entry.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_scene_json_download(root, names)
            self.assertEqual(sentinel.read_bytes(), source)
            entry.unlink()
            entry.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_scene_json_download(root, names)
            entry.rmdir()
            entry.write_bytes(source)
            self.assertEqual(collect_scene_json_download(root, names), expected)
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)",workflow)
        self.assertIsNotNone(paths)
        patterns = re.findall(r"(?m)^      - '([^']+)'$",paths.group(1))
        for name in (SCENE_JSON_SOURCE, "scripts/pages-tasks/scene-json-browser.cjs",
                     "scripts/pages-tasks/verify-scene-json-lesson.py"):
            self.assertTrue((ROOT / name).is_file(), name)
            self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns), name)

class PagesNormalRepairLessonTests(unittest.TestCase):
    def test_normal_repair_lesson_is_native_and_exact(self):
        from html.parser import HTMLParser
        from pages_tasks import ROOT
        page = (ROOT / "apps/site/index.html").read_text(encoding="utf8")
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.card = None
                self.in_mesh = False
                self.rows = []
                self.details = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "article":
                    self.card = a.get("data-sdk-task")
                if tag == "section" and a.get("id") == "mesh-snapshot-lesson":
                    self.in_mesh = True
                if tag == "details" and a.get("id") == "normal-repair-lesson":
                    self.details.append((self.card, self.in_mesh, "open" in a, a.get("class")))
                if tag == "a" and a.get("id") == "normal-repair-download":
                    self.rows.append((self.card, a.get("href"), a.get("download")))
            def handle_endtag(self, tag):
                if tag == "section":
                    self.in_mesh = False
                if tag == "article":
                    self.card = None
        h = Links()
        h.feed(page)
        h.close()
        self.assertEqual(h.rows, [("derive-mesh-edges", "recipes/repair-mesh-normals.mjs",
                                  "repair-mesh-normals.mjs")],
                         "R63_STATIC_MESH_NORMAL_REPAIR_LESSON_REQUIRED: one native follow-on inside the existing edge/mesh learning card")
        self.assertEqual(h.details,[("derive-mesh-edges",True,False,"normal-repair-disclosure")])
        self.assertEqual(page.count("<code>node repair-mesh-normals.mjs</code>"), 1)

        # The canonical generator rejects route, filename or command drift.
        from pages_tasks import check_section
        self.assertTrue(check_section(page))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace('id="normal-repair-lesson"', 'id="normal-repair-lesson" open', 1))
        good = 'href="recipes/repair-mesh-normals.mjs" download="repair-mesh-normals.mjs"'
        self.assertEqual(page.count(good), 1)
        for wrong in (
            'href="recipes/other.mjs" download="repair-mesh-normals.mjs"',
            'href="recipes/repair-mesh-normals.mjs" download="renamed.mjs"',
            'href="recipes/repair-mesh-normals.mjs"',
        ):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "differs from exact"):
                check_section(page.replace(good, wrong, 1))
        with self.assertRaisesRegex(ValueError, "differs from exact"):
            check_section(page.replace("node repair-mesh-normals.mjs</code>", "node other.mjs</code>", 1))

    def test_normal_repair_output_exact_and_admission_denials(self):
        import hashlib
        from build_pages import collect_normal_repair_download, collect_pages_static
        from package import project
        from pages_tasks import (ROOT, NORMAL_REPAIR_SOURCE, NORMAL_REPAIR_DOWNLOAD,
                                 NORMAL_REPAIR_BYTES, NORMAL_REPAIR_SHA256)
        from fnmatch import fnmatchcase
        import re
        source = (ROOT / NORMAL_REPAIR_SOURCE).read_bytes()
        self.assertEqual((len(source), hashlib.sha256(source).hexdigest()),
                         (8961, "772d664b5134acb2b2826a4842a8b91d29c4cbbd17a0082ec254892df125dfcc"))
        self.assertEqual(len(source), NORMAL_REPAIR_BYTES)
        self.assertEqual(hashlib.sha256(source).hexdigest(), NORMAL_REPAIR_SHA256)
        files = collect_pages_static(ROOT, set(dict(project())))
        self.assertEqual(files[NORMAL_REPAIR_DOWNLOAD], source)
        self.assertEqual(len(files), 35)
        self.assertEqual(len(validate_landing(files)), 37)
        names = {NORMAL_REPAIR_SOURCE}
        with tempfile.TemporaryDirectory(prefix="tria-normal-repair-lesson-") as tmp:
            root = Path(tmp)
            entry = root / NORMAL_REPAIR_SOURCE
            entry.parent.mkdir(parents=True)
            entry.write_bytes(source)
            expected = {NORMAL_REPAIR_DOWNLOAD: source}
            self.assertEqual(collect_normal_repair_download(root, names), expected)
            with self.assertRaisesRegex(ValueError, "Tracked normal repair"):
                collect_normal_repair_download(root, set())
            extra = entry.with_name("unknown.mjs")
            extra.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "Tracked normal repair"):
                collect_normal_repair_download(root, names | {extra.relative_to(root).as_posix()})
            with self.assertRaisesRegex(ValueError, "directory differs"):
                collect_normal_repair_download(root, names)
            extra.unlink()
            entry.unlink()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_normal_repair_download(root, names)
            entry.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "differs from exact source"):
                collect_normal_repair_download(root, names)
            entry.unlink()
            sentinel = root / "sentinel.mjs"
            sentinel.write_bytes(source)
            entry.symlink_to(sentinel)
            with self.assertRaisesRegex(ValueError, "Symlinked"):
                collect_normal_repair_download(root, names)
            self.assertEqual(sentinel.read_bytes(), source)
            entry.unlink()
            entry.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or nonregular"):
                collect_normal_repair_download(root, names)
            entry.rmdir()
            entry.write_bytes(source)
            self.assertEqual(collect_normal_repair_download(root, names), expected)
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        paths = re.search(r"(?m)^  pull_request:\n(?:    #[^\n]*\n)*    paths:\n((?:      - '[^'\n]+'\n)+)",workflow)
        self.assertIsNotNone(paths)
        patterns = re.findall(r"(?m)^      - '([^']+)'$",paths.group(1))
        for name in (NORMAL_REPAIR_SOURCE, "scripts/pages-tasks/normal-repair-browser.cjs",
                     "scripts/pages-tasks/verify-normal-repair-lesson.py"):
            self.assertTrue((ROOT / name).is_file(), name)
            self.assertTrue(any(fnmatchcase(name, pattern) for pattern in patterns), name)


    def test_permanent_r101_studio_capture_and_acquire_gate(self):
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        step = '      - name: R101 captured scene export and GPU acquire ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        body = workflow.split(step,1)[1].split('\n      - ',1)[0]
        for exact in ('node --test --test-reporter=tap "$S/ownership.test.cjs"',
                      'python -B "$S/verify.py" --mode green',
                      'bash scripts/r101-studio-export-gesture/run-r109-current.sh "$ROOT" "$ROOT/pages" "$RUNNER_TEMP/studio-pages.build.json" "$RUNNER_TEMP/pages-browser-evidence/studio-export-gesture"'):
            self.assertIn(exact, body)
        for forbidden in ("continue-on-error:", "scripts/build_pages.py --output", "npm install"):
            self.assertNotIn(forbidden, body)
        pins = {
            "scripts/r101-gpu-acquire/ownership.test.cjs": "89fb0b4e21ffdc5204d4fa6f2c43a653fd9012a802dec3a93eac33820b72e063",
            "scripts/r101-gpu-acquire/pins.json": "0fe3eb0753cfc9c3f6a58d7228994b15e2921400a12b9e3028833cf32ae5e4b5",
            "scripts/r101-gpu-acquire/verify.py": "22df81dee75deb29f6178c3ec3f4d44b5801d89911cf3a91efe0fb96912b46b1",
            "scripts/r101-studio-export-gesture/README.md": "1150061bdb74cb92b847a7bec48d60330f966f776069d0e6bf9b7261ea697d97",
            "scripts/r101-studio-export-gesture/browser.cjs": "44e0fbad337b08d3938ceb3165f9b067866850529b6114326380ea7106b667f3",
            "scripts/r101-studio-export-gesture/old-baseline.json": "4e6cadec0db2fc15af04da10fd92df81d7a2883a86245b9b08510a7bbd8589d9",
            "scripts/r101-studio-export-gesture/verify.py": "e6cd761632c4b81da12043892eab81d4729cf1826ade801ca443a8d0d115a07b",
            "scripts/r101-studio-export-gesture/verify-r109.py": "935d162fc2b69ca24af82808048501c2e4f6d87f421d47b9bca021e383c62987",
            "scripts/r101-studio-export-gesture/prepare-current.py": "26e9d24c8fc96256057b53f943f0e4df270e7bc09533947b2e28df8264dc4008",
            "scripts/r101-studio-export-gesture/run-current.sh": "82a352815198fe3389bf4c6661f616f7ef49b670704d12ffe152b7498e781894",
            "scripts/r101-studio-export-gesture/run-r109-current.sh": "09d143ba668b46cfb9f9c4c6dac43e091df2e595b4fe2c8be16a1858b0c0f5ef",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        wrapper = (ROOT / "scripts/r101-studio-export-gesture/run-r109-current.sh").read_text(encoding="utf8")
        self.assertIn("verify-r109.py", wrapper)
        self.assertIn("--expect desired", wrapper)
        self.assertIn("R101_PAGES_HEADER_EXPORT_GESTURE_HARD_PASS browser=200", wrapper)
        for forbidden in ("cargo build", "npm install", "scripts/build_pages.py --output"):
            self.assertNotIn(forbidden, wrapper)

    def test_r101_r109_live_region_schema_is_exactly_versioned(self):
        import runpy
        from package import ROOT
        guard = runpy.run_path(str(ROOT / "scripts/r101-studio-export-gesture/verify-r109.py"))
        expected = guard["expected_live_ids"]
        legacy, current = guard["LIVE_IDS"], guard["LIVE_IDS_R109"]
        self.assertEqual(len(legacy), 22)
        self.assertEqual(current, legacy[:9] + ["authored-metallic-status"] + legacy[9:])
        self.assertEqual(expected((ROOT / "apps/studio/index.html").read_bytes(), "r109"), current)
        def markup(ids):
            return "".join(f'<p id="{i}" role="status"></p>' for i in ids).encode()
        self.assertEqual(expected(markup(legacy), "legacy"), legacy)
        self.assertEqual(expected(markup(current), "r109"), current)
        for invalid in (legacy, current + ["unknown-status"], current[:-1], current[:9] + current[10:] + ["authored-metallic-status"], current[:10] + ["authored-metallic-status"] + current[10:], current[:3] + current[4:]):
            with self.assertRaises(AssertionError):
                expected(markup(invalid), "r109")
        with self.assertRaises(AssertionError):
            expected(markup(current), "legacy")

    def test_permanent_r102_legacy_import_transaction_gate(self):
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R101 captured scene export and GPU acquire ownership\n'
        step = '      - name: R102 legacy local import transaction ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        self.assertIn("- 'scripts/r102-studio-legacy-import-transaction/**'", workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-legacy-import-transaction"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',
                      'bash scripts/r102-studio-legacy-import-transaction/normalized-v2/run-r113-current.sh "$ROOT" "$P" "$B" "$E"'):
            self.assertIn(exact, body)
        for forbidden in ("continue-on-error:", "cargo build", "npm install", "scripts/build_pages.py --output"):
            self.assertNotIn(forbidden, body)
        pins = {
            "scripts/r102-studio-legacy-import-transaction/README.md": "3d9e4fbc600a439c30ebf2fed225222967bf3b10a7463c7638a6829e9150d804",
            "scripts/r102-studio-legacy-import-transaction/browser.cjs": "ee9476b69f441323be46ae7c8a3a42ea1d101d9d601594d295a5b195bf14b065",
            "scripts/r102-studio-legacy-import-transaction/normalized-v2/README.md": "bcd5f8dfe9af8c62928809a8f23fe969f49429705f4c62835b8456eb12726c6e",
            "scripts/r102-studio-legacy-import-transaction/normalized-v2/browser.cjs": "2a28343d0eb500747d4ca9b86d0f22c5d98162a208eae15b0be472eaf5e315e8",
            "scripts/r102-studio-legacy-import-transaction/normalized-v2/prepare-current.py": "109be6d29a7af99c716a6dbbe5a83eaf8811dda691371020beb9c8bf57e52364",
            "scripts/r102-studio-legacy-import-transaction/normalized-v2/run-current.sh": "1c97e0132ae36ed313cbee9751f2c95ddc26bee3b5f4f3663bfb4d9afb0faa60",
            "scripts/r102-studio-legacy-import-transaction/normalized-v2/run-r109-current.sh": "e5165085be5a632d6c160050c681552adb61332d4c980b31dae747ae811f9cf9",
            "scripts/r102-studio-legacy-import-transaction/normalized-v2/source-check.cjs": "8e7a2582154188fe432861b71c641d5a1b0b8ebf96f986318294103978e5a198",
            "scripts/r102-studio-legacy-import-transaction/normalized-v2/source-check-r109.cjs": "7dd15c6a2f8ec467d5d3ec8fc6e5eaebf1faaa2e6c778ee11cf9776b68a092fb",
            "scripts/r102-studio-legacy-import-transaction/normalized-v2/verify.py": "8cf1cf23e5707f247132d69edb0c1dd32f8e04b95c26d6fe419f31efdd12e7e1",
            "scripts/r102-studio-legacy-import-transaction/old-baseline.json": "e2da87f6a990bff88d8d1d9d864ca60674697e03e4a60b21f03b2fbe78b4a832",
            "scripts/r102-studio-legacy-import-transaction/verify.py": "8a05f17f4b637655d5263cb73220ba97b1cbb6afd506fa1d964dd05283332553",
        }
        pins.update({'scripts/r102-studio-legacy-import-transaction/normalized-v2/run-r113-current.sh': '537c0523f70701c7df07b489c343755d8ee0ed6ad8cf7dab03c168c585f2fc5e', 'scripts/r102-studio-legacy-import-transaction/normalized-v2/source-check-r113.cjs': 'd0b3594c14109778b86f4268573a79855d1155949c422fb3c7b0f951a55251f1'})
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        folder = ROOT / "scripts/r102-studio-legacy-import-transaction/normalized-v2"
        wrapper = (folder / "run-current.sh").read_text(encoding="utf8")
        prepare = (folder / "prepare-current.py").read_text(encoding="utf8")
        for exact in ("--expect desired", "--expected-origin-sha", "trap finish EXIT",
                      "source-check.cjs", "browser.cjs", "verify.py",
                      "R102_PAGES_LEGACY_IMPORT_TRANSACTION_HARD_PASS browser=498 rows_per_lane=43 choosers_per_lane=19 fixed=8 healthy=16 nojs=2 pure=23 manifest=512 archive=513"):
            self.assertIn(exact, wrapper)
        current_wrapper = (folder / "run-r113-current.sh").read_text(encoding="utf8")
        for exact in ("--expect desired", "--expected-origin-sha", "trap finish EXIT",
                      "source-check-r113.cjs", "currentObserver", "HEAD:", "==23",
                      "browser.cjs", "verify.py",
                      "R102_PAGES_LEGACY_IMPORT_TRANSACTION_HARD_PASS browser=498 rows_per_lane=43 choosers_per_lane=19 fixed=8 healthy=16 nojs=2 pure=23 manifest=512 archive=513"):
            self.assertIn(exact, current_wrapper)
        for forbidden in ("cargo build", "npm install", "scripts/build_pages.py --output"):
            self.assertNotIn(forbidden, current_wrapper)
        self.assertIn("verify_binding(", prepare)
        self.assertIn("verify_output(", prepare)
        self.assertIn("fresh_for_observation", prepare)
        for forbidden in ("cargo build", "npm install", "scripts/build_pages.py --output"):
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, prepare)

    def test_permanent_r103_spatial_audio_activation_gate(self):
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R102 legacy local import transaction ownership\n'
        step = '      - name: R103 spatial audio activation and pending worklet ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        self.assertIn("- 'scripts/r103-studio-audio-activation/**'", workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        command = 'bash scripts/r103-studio-audio-activation/current/run-current.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command), 1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-audio-activation"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', command):
            self.assertIn(exact, body)
        for forbidden in ("continue-on-error:", "cargo build", "npm install", "scripts/build_pages.py --output"):
            self.assertNotIn(forbidden, body)
        pins = {
            "scripts/r103-studio-audio-activation/README.md": "209ec01175445103b5345d8d2891367f80ce8475ec1804b6bf1d31ddd5a6fa70",
            "scripts/r103-studio-audio-activation/browser.cjs": "7158b2e78b777b801f92223fe9b17644e3771c6b8c7fc481e5318b048ccfa3f7",
            "scripts/r103-studio-audio-activation/current/README-pages.md": "b173d0782cb88ba124d847006d52346d7e7f16cfd9b24ea550e32933eb20e771",
            "scripts/r103-studio-audio-activation/current/prepare-pages.py": "52fdb659f6c23575883fb9eb8251546dfc2898b8325bacde4257286825132a8c",
            "scripts/r103-studio-audio-activation/current/run-current.sh": "3fd82c1ad731d80248ca0ab05b0b7b6cc8357830fe0f05b30e61d550ddf0e438",
            "scripts/r103-studio-audio-activation/current/source-controls.cjs": "61b90b400e8b830c498029e65daf5a95b34101708a7272cbe9984ed6ad096d0d",
            "scripts/r103-studio-audio-activation/old-baseline.json": "e42d95de6add98d3d64775a661c42b63844a79b95af6744e41c102602d16f3d0",
            "scripts/r103-studio-audio-activation/run-old.sh": "6502bfa6bc56684370061fcc250218fca8065a83348f9590e5be82264947f4c5",
            "scripts/r103-studio-audio-activation/verify.py": "726c7194499abd12fe94e7213c309fc28aeb89e871260c7e06eaf4ad6fb4ecf0",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        folder = ROOT / "scripts/r103-studio-audio-activation/current"
        wrapper = (folder / "run-current.sh").read_text(encoding="utf8")
        prepare = (folder / "prepare-pages.py").read_text(encoding="utf8")
        for exact in ("--expect desired", "--expected-origin-sha", "trap finish EXIT",
                      "source-controls.cjs", 'node "$S/browser.cjs" "$R" "$R" "$P" "$B"',
                      "verify.py", "R103_PAGES_SPATIAL_AUDIO_ACTIVATION_HARD_PASS fixed=6 healthy=2 old_red=0 pure_source_controls=24 real_worklet_and_pcm=1 reused_pages_build=1"):
            self.assertIn(exact, wrapper)
        for exact in ("verify_binding(", "verify_output(", "input_snapshot(",
                      'c==os.environ[\'GITHUB_SHA\']', "reusedCurrentPagesBuild=True"):
            self.assertIn(exact, prepare)
        for forbidden in ("cargo build", "npm install", "scripts/studio.py --output", "scripts/build_pages.py --output"):
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, prepare)

    def test_permanent_r104_studio_context_ownership_gate(self):
        import ast
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R103 spatial audio activation and pending worklet ownership\n'
        step = '      - name: R104 current Studio canvas context event ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        self.assertIn("- 'scripts/r104-studio-context-events/**'", workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        command = 'bash scripts/r104-studio-context-events/current/run-current.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command), 1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-context-ownership"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', command):
            self.assertIn(exact, body)
        pins = {
            "scripts/r104-studio-context-events/README.md": "922585d86f3e077b97d9f435da0ea83c4df9da8627387a5eaac43e3e3162ff0b",
            "scripts/r104-studio-context-events/browser/accepted-origin.json": "0ca8aaed979a0a320f6ae63e8862247cff84fb16315da9da1ffcf61f301b1e30",
            "scripts/r104-studio-context-events/browser/browser.cjs": "fa464297425a9639f0a518b50c67f1567fb5d58cb68548226c7ed366ef09e679",
            "scripts/r104-studio-context-events/context-events-supplemental.test.cjs": "85e6de53664fc734bb52f5c59d52d7bbd7cc8e33ddd4e7a004648f44745f5aae",
            "scripts/r104-studio-context-events/context-events.test.cjs": "e2bcdb1ac2e8a4a9fc418bc88b380b68487bf1c05503daa04e2326066a60828a",
            "scripts/r104-studio-context-events/current/browser.cjs": "67186d375a0191a2b9ac2ab2b848818a618b2badf964f75ec4cf19c94f338627",
            "scripts/r104-studio-context-events/current/prepare-current.py": "ced53b516c599c1533b2c163790bcf7ce4cd628b3a526110fbdd7d2c97168928",
            "scripts/r104-studio-context-events/current/run-current.sh": "32e2d679f7635d1fc4b45692f724c95a5f41e0523d991421a4ff63b0f5d29fdb",
            "scripts/r104-studio-context-events/current/verify-current.py": "aed43cd55c0783928af19053a5b7762abd04eefc1ae4ce4f359811250aad9f89",
            "scripts/r104-studio-context-events/old-observations.json": "1d6e11b5b032bfcf5a9cf5bc8f7073449091b0d491b0553ccff45b23341f9719",
            "scripts/r104-studio-context-events/run-pure.sh": "918f19c1c3aee320f19a264df3a6a180886cc570c55cdec849aebe40255ff796",
            "scripts/r104-studio-context-events/supplement-old-observations.json": "02701d53fb8414f3107588fbaaee7805ece659b7a15ec1dac1556a4876bca93a",
            "scripts/r104-studio-context-events/verify-supplemental.py": "2da3d3f4250e2f6f160db0c773d4fa309d644fa8f9a97cc52937e059510bf9f4",
            "scripts/r104-studio-context-events/verify.py": "2e085b50dfeaf4e9b411fb95024b7f65a1f831152acd8e185e1ba759fc38cd25",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        folder = ROOT / "scripts/r104-studio-context-events"
        wrapper = (folder / "current/run-current.sh").read_text(encoding="utf8")
        prepare = (folder / "current/prepare-current.py").read_text(encoding="utf8")
        guard = (folder / "current/verify-current.py").read_text(encoding="utf8")
        for exact in ('trap finish EXIT', 'run-pure.sh" green', 'capture browser node "$C/browser.cjs"',
                      'capture verify python3 -B "$C/verify-current.py"', 'verified-SHA256SUMS',
                      'R104_PAGES_STUDIO_CONTEXT_OWNERSHIP_HARD_PASS fixed=2 healthy=1 old_red=0 pure_corrected=6 pure_healthy=4'):
            self.assertIn(exact, wrapper)
        self.assertEqual(wrapper.count('capture browser node "$C/browser.cjs"'), 1)
        self.assertEqual(wrapper.count('run-pure.sh" green'), 1)
        for exact in ('verify_binding(', 'verify_output(', 'input_snapshot(', "t==r and host==source",
                      'literal current corrected handler in the actual built standalone'):
            self.assertIn(exact, prepare)
        self.assertTrue(any(isinstance(n, ast.Import) and any(a.name == "sys" for a in n.names)
                            for n in ast.parse(guard).body), "Independent verifier imports sys")
        self.assertIn('subprocess.run([sys.executable', guard)
        old = (folder / "browser/browser.cjs").read_bytes()
        current = (folder / "current/browser.cjs").read_bytes()
        self.assertEqual(old[:old.index(b'function provenance(')], current[:current.index(b'function provenance(')])
        self.assertEqual(old[old.index(b'async function waitFrame'):], current[current.index(b'async function waitFrame'):])
        for forbidden in ("continue-on-error:", "cargo build", "npm install", "scripts/studio.py --output", "scripts/build_pages.py --output"):
            self.assertNotIn(forbidden, body)
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, prepare)

    def test_permanent_r105_studio_modifier_ownership_gate(self):
        import ast
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R104 current Studio canvas context event ownership\n'
        step = '      - name: R105 current Studio modifier-key ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        self.assertIn("- 'scripts/r105-studio-modifier-keys/**'", workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        command = 'bash scripts/r105-studio-modifier-keys/run-ordinary.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command), 1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-modifier-ownership"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', command):
            self.assertIn(exact, body)
        pins = {
            "scripts/r105-studio-modifier-keys/README.md": "7d4f2fc50ba49af615b6998c7a68f454207b8d960fe3216d070f70fbbc5f6407",
            "scripts/r105-studio-modifier-keys/accepted-old.json": "b0f3fb42513ada4198027f0f919535e5fafe38c5d7912d71ff9f333bb6e67d5e",
            "scripts/r105-studio-modifier-keys/accepted-origin.json": "eaddf95a583c752f354d3aad14263b1733a5b3632aff65287616e0e7c37c9862",
            "scripts/r105-studio-modifier-keys/browser.cjs": "59977c5a85708ca933745c9c8f89221ce6d1cbd33551980cb8a15ecdd258a438",
            "scripts/r105-studio-modifier-keys/matrix.json": "53069626551f028961d16c0373b0b8512c0178b376a983c3e4ea166406e673f4",
            "scripts/r105-studio-modifier-keys/modifier-routing.test.cjs": "bc4d86aa1e5303f835d071765a5374423497168dc507dbc8a1054fec73858f47",
            "scripts/r105-studio-modifier-keys/ordinary-browser.cjs": "daa86be115036d4ab15fabfbce0161de6ecdfe42a983909817a5123aab30c376",
            "scripts/r105-studio-modifier-keys/prepare-ordinary.py": "e003fdc9835df5830d007f5a50580586ecdee411c51c44e5b83d57025a1bb84b",
            "scripts/r105-studio-modifier-keys/run-ordinary.sh": "9b41503ed76db683cd1fcba650118dba74390cff50cd624963095fe44c7b76cb",
            "scripts/r105-studio-modifier-keys/verify-browser.py": "213de9b851874ddd27e06328f631b119acb319b4e37bda33033d0331a1dba3ff",
            "scripts/r105-studio-modifier-keys/verify-ordinary.py": "357f9d957692c98bc4ed3b1de586fd365631f12395e4bade827821769b8dad21",
            "scripts/r105-studio-modifier-keys/verify-pure.py": "2e9cae50a740691d8bd6ab7d6fa03427fadb877a2cc0680eeff10be4b70a463e",
        }
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        folder = ROOT / "scripts/r105-studio-modifier-keys"
        wrapper = (folder / "run-ordinary.sh").read_text(encoding="utf8")
        prepare = (folder / "prepare-ordinary.py").read_text(encoding="utf8")
        guard = (folder / "verify-ordinary.py").read_text(encoding="utf8")
        for exact in ('trap finish EXIT', '--mode green', 'capture browser browser.json node "$S/ordinary-browser.cjs"',
                      'capture verify verify.json python3 -B "$S/verify-ordinary.py"',
                      'R105_PAGES_STUDIO_MODIFIER_OWNERSHIP_HARD_PASS pure_corrected=14 pure_healthy=21 browser_fixed=5 browser_healthy=4 rgba=21 traces=9 raw=30 old_same_name=16 old_baseline=5 trusted_native_file=2 reused_pages_build=1 manifest=47 archive=48'):
            self.assertIn(exact, wrapper)
        self.assertEqual(wrapper.count('capture browser browser.json node "$S/ordinary-browser.cjs"'), 1)
        self.assertEqual(wrapper.count('node --test --test-reporter=tap'), 1)
        for exact in ('verify_binding(', 'verify_output(', 'input_snapshot(', "t==r and host==source",
                      'literal current corrected handler in actual built standalone'):
            self.assertIn(exact, prepare)
        self.assertTrue(any(isinstance(n, ast.Import) and any(a.name == "sys" for a in n.names)
                            for n in ast.parse(guard).body), "Independent browser verifier imports sys")
        for exact in ('subprocess.run([sys.executable', 'spec.loader.exec_module(v)',
                      'v.judge(raw,trace_data,spec,seen,False)', "old['raw']", "oldJoin",
                      "sameNameFrames", "correctedToOldBaseline"):
            self.assertIn(exact, guard)
        old = (folder / "browser.cjs").read_bytes()
        current = (folder / "ordinary-browser.cjs").read_bytes()
        begin, end = b'function provenance(', b'\nasync function settle('
        self.assertEqual(old[:old.index(begin)], current[:current.index(begin)])
        self.assertEqual(old[old.index(end):], current[current.index(end):])
        for forbidden in ("continue-on-error:", "cargo build", "npm install", "scripts/studio.py --output",
                          "scripts/build_pages.py --output", 'cp -a "$P"'):
            self.assertNotIn(forbidden, body)
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, prepare)


    def test_permanent_r106_studio_gizmo_config_ownership_gate(self):
        import ast
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R105 current Studio modifier-key ownership\n'
        step = '      - name: R106 current Studio captured gizmo configuration ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        self.assertIn("- 'scripts/r106-studio-gizmo-config/**'", workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        command = 'bash scripts/r106-studio-gizmo-config/run-r113-current.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command), 1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-gizmo-config-ownership"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', command):
            self.assertIn(exact, body)
        pins = {
            "scripts/r106-studio-gizmo-config/ORDINARY.md": "c5dabbf84b42b111b04642d8c8eda35f01210a628d0e3b74d110fb3d773bb212",
            "scripts/r106-studio-gizmo-config/README.md": "5d799b2773e48e19d88fedacb0ba8447a70dd49e588e17d6a0bf182837d89765",
            "scripts/r106-studio-gizmo-config/accepted-binding.json": "77c4089825b30c550b9ab11ea04d68c7b03e38dc9953b98a33237fae4802ecdb",
            "scripts/r106-studio-gizmo-config/accepted-origin.json": "3cb4df600a0390db64dad95cf7993edfeb4255ec12cd7733986fe4ff2e300845",
            "scripts/r106-studio-gizmo-config/browser.cjs": "24cb062a7330d2a436f43932c53319b6fe928ae2c7e9484177298c4439dbcf97",
            "scripts/r106-studio-gizmo-config/current/accepted-old.json": "3b878beb2bf1d397c1aebae552f252d5f25699e877d4fd2233007eb3b9573e18",
            "scripts/r106-studio-gizmo-config/current/browser.cjs": "d77c786094b01c97c9c90f99d889c942c08237c7a429ecc00b794589c0e0c8fc",
            "scripts/r106-studio-gizmo-config/current/prepare-new.py": "93af8eff90b01a5b77bfb5f1d11a7037fa1f088799c31436b33f6d2e1bf9be45",
            "scripts/r106-studio-gizmo-config/current/run-new.sh": "5b9a088807e3ec2d6cabbb68780d9e4d7cb67b536613e1ac910a82938c2b194e",
            "scripts/r106-studio-gizmo-config/current/verify-new.py": "03eda4f0a0935ec4bb69b3352e4682b03549da51949bf5f510dcb2bb3430fcd7",
            "scripts/r106-studio-gizmo-config/fixture.glb": "c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f",
            "scripts/r106-studio-gizmo-config/ordinary-browser.cjs": "7d539fa636b7303b6b9b1b52e35b4e0d99694cc956d7b427bae8a2fcef6fc7e9",
            "scripts/r106-studio-gizmo-config/prepare-old.py": "c82adb36994aab4389442557071b3026237f669bf44ef7665d2d4d68c2da0d35",
            "scripts/r106-studio-gizmo-config/prepare-ordinary.py": "1e6b2382dd3e7004f9d8361f0ec743a3bd38c628f0e75265bd8669f0ff7f7c54",
            "scripts/r106-studio-gizmo-config/prepare-r109.py": "3b50278a0642ca25a0b4744abf796885d3a4c6b85685c0d60e5a3d4b8f314857",
            "scripts/r106-studio-gizmo-config/run-old.sh": "0d0f1c1d3d55adafd598e36a1441e276d79b03b10d8fe359c6fc7024234c2835",
            "scripts/r106-studio-gizmo-config/run-ordinary.sh": "73bb741d054343d31176c430641d1d73816c8899370ab9dda95802439646fe5b",
            "scripts/r106-studio-gizmo-config/run-r109-current.sh": "776faf31b23f2e5d5b9d81dc271e1929ba86a09f63233d2cfd8f26d118675bcc",
            "scripts/r106-studio-gizmo-config/verify-browser.py": "8fea08614ad7c65b0e11d095bf96df53d1128b760440c425eb80b08a50aba798",
            "scripts/r106-studio-gizmo-config/verify-ordinary.py": "c87380d212025123f818d7f9eca14e9fe79c9faffcd1f7bc3d3604e707a91d02",
            "scripts/r106-studio-gizmo-config/verify-r109.py": "1ceff8a849fe255d14a6c65d7927af8c19e762e0287f6127fe176ed5a6670af6",
        }
        pins.update({'scripts/r106-studio-gizmo-config/prepare-r113.py': '36ce94c94cddbe84dc13099fd7a9b6c3945c40d418dafa4c3ae960fa779883e3', 'scripts/r106-studio-gizmo-config/run-r113-current.sh': 'fcb49af2a51f997e3f100d8124ac21aad2bcf7b44d99b72d9c7db524a08158bd', 'scripts/r106-studio-gizmo-config/verify-r113.py': '9667e8f88fb7c6a0171873bb8a32cd65ff13cf1ccf4097cd41f85f22c81cbf2f'})
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        folder = ROOT / "scripts/r106-studio-gizmo-config"
        wrapper = (folder / "run-r113-current.sh").read_text(encoding="utf8")
        prepare = (folder / "prepare-r113.py").read_text(encoding="utf8")
        guard = (folder / "verify-r113.py").read_text(encoding="utf8")
        identity = "need(read(s/'verify-r113.py')==git(t,'show','HEAD:'+BASE+'verify-r113.py')==read(Path(__file__).resolve()),'exact current R113 observer')"
        self.assertIn(identity, guard)
        self.assertNotIn("need(read(s/'verify-r109.py')==git(t,'show','HEAD:'+BASE+'verify-r109.py')==read(Path(__file__).resolve()),'exact current R109 observer')", guard)
        # Execute only the literal self-identity expression, not the browser verifier.
        current_guard = folder / "verify-r113.py"
        base = folder.relative_to(ROOT).as_posix() + "/"
        def tracked(root, operation, spec):
            self.assertEqual((root, operation, spec), (ROOT, "show", "HEAD:" + base + "verify-r113.py"))
            return current_guard.read_bytes()
        identity_env = dict(s=folder, t=ROOT, BASE=base, Path=type(folder),
                            read=lambda p: p.read_bytes(), git=tracked,
                            need=lambda value, label: self.assertTrue(value, label),
                            __file__=str(current_guard))
        exec(compile(identity, "<current-observer-identity>", "exec"), identity_env)
        with self.assertRaises(AssertionError):
            exec(compile(identity, "<historical-observer-rejected>", "exec"),
                 dict(identity_env, __file__=str(folder / "verify-r109.py")))
        with self.assertRaises(AssertionError):
            exec(compile(identity, "<changed-tracked-observer-rejected>", "exec"),
                 dict(identity_env, git=lambda *_: b"changed current tracked bytes"))
        for exact in ('trap finish EXIT', 'capture browser browser.json node "$S/ordinary-browser.cjs"',
                      'capture verify verify.json python3 -B "$S/verify-r113.py"',
                      'R106_PAGES_STUDIO_GIZMO_CONFIG_HARD_PASS fixed=3 old_red=0 healthy=4 rgba=57 documents=57 traces=7 raw=121 pixel_same_name=39 pixel_corrected_old_baseline=18 document_same_name=54 document_corrected_old_baseline=3 manifest=132 archive=133 reused_pages_build=1'):
            self.assertIn(exact, wrapper)
        self.assertEqual(wrapper.count('capture browser browser.json node "$S/ordinary-browser.cjs"'), 1)
        for exact in ('verify_binding(', 'verify_output(', 'input_snapshot(', 't==b and host==src',
                      'literal admitted correction emitted byte exact', 'verify_r113_gesture_segment(q)'):
            self.assertIn(exact, prepare)
        self.assertTrue(any(isinstance(n, ast.Import) and any(a.name == "sys" for a in n.names)
                            for n in ast.parse(guard).body), "Independent browser verifier imports sys")
        for exact in ('subprocess.run([sys.executable', 'actual first Tab route reaches visibility',
                      'literal accepted OLD actual cross-run byte parity', "pixelSameName=39",
                      "pixelCorrectedBaseline=18", "documentSameName=54", "documentCorrectedBaseline=3"):
            self.assertIn(exact, guard)
        old = (folder / "browser.cjs").read_bytes()
        new = (folder / "current/browser.cjs").read_bytes()
        ordinary = (folder / "ordinary-browser.cjs").read_bytes()
        begin, end = b'function provenance(', b'const settle='
        self.assertEqual(old[:old.index(begin)], ordinary[:ordinary.index(begin)])
        self.assertEqual(old[old.index(end):], new[new.index(end):])
        self.assertEqual(old[old.index(end):], ordinary[ordinary.index(end):])
        for forbidden in ("continue-on-error:", "cargo build", "npm install", "scripts/studio.py --output",
                          "scripts/build_pages.py --output", 'cp -a "$P"'):
            self.assertNotIn(forbidden, body)
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, prepare)


    def test_permanent_r107_studio_gizmo_camera_ownership_gate(self):
        import ast
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R106 current Studio captured gizmo configuration ownership\n'
        step = '      - name: R107 current Studio captured gizmo camera ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        self.assertIn("- 'scripts/r107-studio-gizmo-camera/**'", workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        command = 'bash scripts/r107-studio-gizmo-camera/run-r113-current.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command), 1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-gizmo-camera-ownership"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', command):
            self.assertIn(exact, body)
        pins = {
            "scripts/r107-studio-gizmo-camera/ORDINARY.md": "4cc9899c1a32adb51b5630ba8a0e6571bb68a15fe89af2a6256e36dae81f9638",
            "scripts/r107-studio-gizmo-camera/README.md": "3df99a3738415040cff7dbdea1417d192a1b17680c80221a89bb54d8457219ab",
            "scripts/r107-studio-gizmo-camera/accepted-binding.json": "26852bfe78461fb92d836b0707bc6298e1f647f5171f1dc8ea6ae3acf36a2682",
            "scripts/r107-studio-gizmo-camera/accepted-origin.json": "a0cfdcf7f91a58e391cc63c2f503ed4739358af799f79c0c35cc376e69c89615",
            "scripts/r107-studio-gizmo-camera/browser.cjs": "1f5325512db16a7179412ab0aaab5f2824fb9a09f548aa656296f2be4c068d13",
            "scripts/r107-studio-gizmo-camera/current/README.md": "326e4b267a135f391feee2d8e389f220ff521e0a834b5a0e1ae48982404c90d4",
            "scripts/r107-studio-gizmo-camera/current/accepted-old.json": "5ddb34a9338ff39d18bf17c5a42e0a384e944de8de0eb8d29f2bb7992754faf9",
            "scripts/r107-studio-gizmo-camera/current/browser.cjs": "1d4968e644dedb6dbdc92b9bc922fbe5be13e2328a9c30c54faeb56a4147d821",
            "scripts/r107-studio-gizmo-camera/current/prepare-new.py": "29074e149f794d6084691c95a5c7b7d1847273a9ba631858952f01460c35a7dc",
            "scripts/r107-studio-gizmo-camera/current/run-new.sh": "48fc0c928b696bc34aadba0307d849ef5ccbe09f7d30760771d3127388680e58",
            "scripts/r107-studio-gizmo-camera/current/verify-new.py": "a7c953fd17db2eaa196e5b2505c51d04203b8e60f713106deee7b3ad0a633a96",
            "scripts/r107-studio-gizmo-camera/fixture.glb": "c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f",
            "scripts/r107-studio-gizmo-camera/ordinary-browser.cjs": "a98e06743a88a14b0c01dd61f80264590b04361a5c4213a2bdcd5943fb1ed2e6",
            "scripts/r107-studio-gizmo-camera/prepare-old.py": "e6e645fa14e3849d0ed9a5383efb134af70d4fa4c2d7e9e7967b26e2e0a5a978",
            "scripts/r107-studio-gizmo-camera/prepare-ordinary.py": "d4bf285bf3e3732743cdb11253f802ae9a776766bf4e6eb8123d36a4e6de98c2",
            "scripts/r107-studio-gizmo-camera/prepare-r109.py": "b214445f373f0724a47f141107b86466b353d715d11490f6ea737ed1dbc49631",
            "scripts/r107-studio-gizmo-camera/run-old.sh": "00a06ca58831dfc77e63eff125b6f1b51dc23835f0aa35ea95d75dbf35c08435",
            "scripts/r107-studio-gizmo-camera/run-ordinary.sh": "92210661820de49519e6f823721abff988da92ee78a4c6d23cc2c965aea74385",
            "scripts/r107-studio-gizmo-camera/run-r109-current.sh": "cbeabb9ac00f51dd718fdf6280e32c72b3fff437a151880c0f5d76f0829df371",
            "scripts/r107-studio-gizmo-camera/verify-browser.py": "274298267fdcd1ea111d4725d3b3ce875372046111523b7b37bd96360c68aeaa",
            "scripts/r107-studio-gizmo-camera/verify-ordinary.py": "33bc967e690f3e382b887689b5b8a55d32ba5231eda1365a947cba1b4befea73",
            "scripts/r107-studio-gizmo-camera/verify-r109.py": "6f4bd041c052cf29e65c409ca22efd87f2152441ed5599cfd0275809bc4ea1e5",
        }
        pins.update({'scripts/r107-studio-gizmo-camera/prepare-r113.py': '0d468eebeb4cae04edf1788fdd9fec911c453e27fe626f375ebdd1d87e457fa6', 'scripts/r107-studio-gizmo-camera/run-r113-current.sh': '4cd73eda3f706de69d6d6ea77406fe74d12ece2782ccd912f7f0002005506e9c', 'scripts/r107-studio-gizmo-camera/verify-r113.py': 'b7f6a466b6afeef0552714e8ee45b2f2ee102d665ff60928c7f9bcb76427f921'})
        folder = ROOT / "scripts/r107-studio-gizmo-camera"
        self.assertEqual(set(pins), {p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file()})
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        wrapper = (folder / "run-r113-current.sh").read_text(encoding="utf8")
        prepare = (folder / "prepare-r113.py").read_text(encoding="utf8")
        guard = (folder / "verify-r113.py").read_text(encoding="utf8")
        identity = "need(read(s/'verify-r113.py')==git(t,'show','HEAD:'+BASE+'verify-r113.py')==read(Path(__file__).resolve()),'exact current R113 observer')"
        self.assertIn(identity, guard)
        self.assertNotIn("need(read(s/'verify-r109.py')==git(t,'show','HEAD:'+BASE+'verify-r109.py')==read(Path(__file__).resolve()),'exact current R109 observer')", guard)
        # Execute only the literal self-identity expression, not the browser verifier.
        current_guard = folder / "verify-r113.py"
        base = folder.relative_to(ROOT).as_posix() + "/"
        def tracked(root, operation, spec):
            self.assertEqual((root, operation, spec), (ROOT, "show", "HEAD:" + base + "verify-r113.py"))
            return current_guard.read_bytes()
        identity_env = dict(s=folder, t=ROOT, BASE=base, Path=type(folder),
                            read=lambda p: p.read_bytes(), git=tracked,
                            need=lambda value, label: self.assertTrue(value, label),
                            __file__=str(current_guard))
        exec(compile(identity, "<current-observer-identity>", "exec"), identity_env)
        with self.assertRaises(AssertionError):
            exec(compile(identity, "<historical-observer-rejected>", "exec"),
                 dict(identity_env, __file__=str(folder / "verify-r109.py")))
        with self.assertRaises(AssertionError):
            exec(compile(identity, "<changed-tracked-observer-rejected>", "exec"),
                 dict(identity_env, git=lambda *_: b"changed current tracked bytes"))
        for exact in ('trap finish EXIT', 'capture browser browser.json node "$S/ordinary-browser.cjs"',
                      'capture verify verify.json python3 -B "$S/verify-r113.py"',
                      'R107_PAGES_STUDIO_GIZMO_CAMERA_HARD_PASS fixed=4 old_red=0 healthy=4 rgba=70 documents=70 traces=8 raw=148 pixel_same=41 pixel_corrected_old_baseline=29 document_same=41 document_corrected_old_baseline=29 manifest=159 archive=160 actual_pages=37 reused_pages_build=1 direct_camera_inert=1'):
            self.assertIn(exact, wrapper)
        self.assertEqual(wrapper.count('capture browser browser.json node "$S/ordinary-browser.cjs"'), 1)
        for exact in ('verify_binding(', 'verify_output(', 'input_snapshot(', 't==b and host==src',
                      'literal admitted correction emitted byte exact', 'verify_r113_gesture_segment(q)'):
            self.assertIn(exact, prepare)
        self.assertTrue(any(isinstance(n, ast.Import) and any(a.name == "sys" for a in n.names)
                            for n in ast.parse(guard).body), "Independent browser verifier imports sys")
        for exact in ('subprocess.run([sys.executable', 'actual same endpoint and viewport',
                      'literal accepted old actual baseline or same-name control join',
                      'current ray stays frozen under direct camera controls',
                      'actualCurrentDirectCameraInert=True', "pixelSame':41",
                      "pixelCorrectedBaseline':29", "documentSame':41", "documentCorrectedBaseline':29"):
            self.assertIn(exact, guard)
        old = (folder / "browser.cjs").read_bytes()
        new = (folder / "current/browser.cjs").read_bytes()
        ordinary = (folder / "ordinary-browser.cjs").read_bytes()
        begin, end = b'function provenance(', b'const settle='
        self.assertEqual(old[:old.index(begin)], ordinary[:ordinary.index(begin)])
        self.assertEqual(old[old.index(end):], new[new.index(end):])
        self.assertEqual(old[old.index(end):], ordinary[ordinary.index(end):])
        for forbidden in ("continue-on-error:", "cargo build", "npm install", "scripts/studio.py --output",
                          "scripts/build_pages.py --output", 'cp -a "$P"'):
            self.assertNotIn(forbidden, body)
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, prepare)


    def test_r109_retained_gizmo_handler_metallic_sync_migration(self):
        import hashlib
        import runpy
        from package import ROOT
        template = (ROOT / "apps/studio/index.html").read_bytes()
        inverse = runpy.run_path(str(ROOT / "scripts/r113-studio-timeline-gizmo/template-current.py"))["previous_template"]
        current = template
        template = inverse(current)
        begin, finish = b"function syncGizmoGestureControls() {", b"vp.onpointermove = e => {"
        changed = current[current.index(begin):current.index(finish)]
        self.assertEqual(hashlib.sha256(changed).hexdigest(), "a137d8fb088c28abee944132a89d069e1218de499a8ae71403a8b2273b7bea1e")
        yaw_line = b"        capturedOrbitYaw = mode === 10 ? lastOrbitYaw : null;\n"
        for name in ("r106-studio-gizmo-config", "r107-studio-gizmo-camera"):
            guard = runpy.run_path(str(ROOT / "scripts" / name / "prepare-r113.py"))["verify_r113_gesture_segment"]
            self.assertTrue(guard(changed))
            for bad in (changed.replace(yaw_line,b"",1), changed+yaw_line, changed.replace(yaw_line,b"        capturedOrbitYaw = yaw;\n",1)):
                with self.assertRaises(AssertionError): guard(bad)
        start, end = b"function syncGizmoGestureControls() {", b"vp.onpointermove = e => {"
        self.assertEqual((template.count(start), template.count(end)), (1, 1))
        segment = template[template.index(start):template.index(end)]
        self.assertEqual(hashlib.sha256(segment).hexdigest(), "a48de1bb50de92a39ce35ab61941335fbed810bbc562d6a55473548ee2468990")
        lines = segment.splitlines(keepends=True)
        additions = (b"  syncAuthoredMetallicControls();\n", b"        syncAuthoredMetallicControls();\n")
        self.assertEqual([lines.count(x) for x in additions], [1, 1])
        prior = b"".join(line for line in lines if line not in additions)
        self.assertEqual(hashlib.sha256(prior).hexdigest(), "f7a2ff7b03016a26570a406e01bfc692c567e25bf33dca9d5a97b3ef853637d3")
        for name in ("r106-studio-gizmo-config", "r107-studio-gizmo-camera"):
            guard = runpy.run_path(str(ROOT / "scripts" / name / "prepare-r109.py"))["verify_r109_gesture_segment"]
            self.assertTrue(guard(segment))
            for bad in (prior, segment.replace(additions[0], b"", 1),
                        segment + additions[1], segment.replace(additions[0], b"  syncAuthoredBaseColorControls();\n", 1),
                        segment.replace(b"  syncClipPreviewControls();\n", b"  syncClipPreviewControls(1);\n", 1)):
                self.assertNotEqual(bad, segment)
                with self.assertRaises(AssertionError):
                    guard(bad)


    def test_permanent_r109_studio_authored_metallic_ownership_gate(self):
        import ast
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R107 current Studio captured gizmo camera ownership\n'
        step = '      - name: R109 current Studio authored metallic ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        self.assertIn("- 'scripts/r109-studio-authored-metallic/**'", workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        command = 'bash scripts/r109-studio-authored-metallic/run-ordinary.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command), 1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-authored-metallic"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', command):
            self.assertIn(exact, body)
        folder = ROOT / "scripts/r109-studio-authored-metallic"
        pins = {
            "ORDINARY.md": "43a0e7f303ea576c6ad58fe5d439e558f81b950dbeca75bbe4efe3a4c3d8fba5",
            "README.md": "045edcd4c7d1d61c696f8b8b6ef40b1091254c86bbe929bca715b74015ddef01",
            "animated.glb": "be31e56f3c604f24e6a22ca73be61b5393c1cb8676c4b7aaf2b9f56560c559d6",
            "browser.cjs": "da598f59e1a722963b185dafc72291d4cd30dc934b4aed802e728410ed77e84e",
            "fixture.py": "8fd1c715a97b59a2035c7a13c839503f5d25282fce5cfb12f1b148811b53c3b2",
            "prepare-ordinary.py": "3ddbde96eac03c235cbd2ee0651fd09584eb8c8174a3b249cb61fec8f8e9fc54",
            "run-ordinary.sh": "40704130d83273331b97913bd4c6d96344c2c0c5f4f35b30978ebf3615c93d8d",
            "static.glb": "a7c1eb9f7b8c057a547c16237f1096f7252a42b7f63844d56e186a0920d53fda",
            "verify.py": "b4b984e910114ade8097bc2dd2cc52f086a5b6ff64084a66b1b713d50be4761d",
        }
        self.assertEqual(set(pins), {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()})
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name)
        wrapper = (folder / "run-ordinary.sh").read_text(encoding="utf8")
        prepare = (folder / "prepare-ordinary.py").read_text(encoding="utf8")
        ast.parse(prepare)
        for exact in ('trap finish EXIT', 'capture native env TRIA_R109_METALLIC_NATIVE_OUT="$E/native" cargo test --locked',
                      'capture browser node "$S/browser.cjs"', 'capture verify python3 -B "$S/verify.py"',
                      'test ! -s "$E/browser.stderr"', 'test ! -s "$E/verify.stderr"',
                      'native=1 native_raw=15 captures=14 browser_raw=43 healthy=10 reused_pages_build=1'):
            self.assertIn(exact, wrapper)
        self.assertEqual(wrapper.count('capture browser node "$S/browser.cjs"'), 1)
        for exact in ('verify_binding(', 'verify_output(', 'input_snapshot(', 'commit == os.environ["GITHUB_SHA"]',
                      'record["mode"] == "fresh_build"', 'read(root / n)', 'git("show", "HEAD:" + n)'):
            self.assertIn(exact, prepare)
        for forbidden in ("continue-on-error:", "cargo build", "npm install", "scripts/studio.py --output",
                          "scripts/build_pages.py --output", 'cp -a "$P"'):
            self.assertNotIn(forbidden, body)
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, prepare)



    def test_permanent_r110_studio_tab_keyboard_ownership_gate(self):
        import ast
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R109 current Studio authored metallic ownership\n'
        step = '      - name: R110 current Studio tab keyboard ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        for exact in ("- 'scripts/r110-studio-tab-modifier-ownership.test.cjs'",
                      "- 'scripts/r110-studio-tab-ownership/**'"):
            self.assertIn(exact, workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        command = 'bash scripts/r110-studio-tab-ownership/run-ordinary.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command), 1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-tab-ownership"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', command):
            self.assertIn(exact, body)
        pins = {
            "scripts/r110-studio-tab-modifier-ownership.test.cjs": "2dab90d78cbab807732654af266f42da470fe120a739749bec2195d26795d0da",
            "scripts/r110-studio-tab-ownership/ORDINARY.md": "3b72325dfcf42982856d27f1fe0ba3822fd0464a0fead5a2d074e32acbbc81d5",
            "scripts/r110-studio-tab-ownership/browser.cjs": "0711068936689c6621df7dfec94cb7c34b1eceacd1cf9b9bc30b7c51ebe7ee69",
            "scripts/r110-studio-tab-ownership/run-ordinary.sh": "85b5ecf021e10f1664968a2a0297ea2f5aa939489852fead27376b6cd37f6550",
            "scripts/r110-studio-tab-ownership/verify.py": "56ee6978b9b78937cc68ceeacfc7b4ae74f83e10fa024252b80e81f8a7577443",
        }
        folder = ROOT / "scripts/r110-studio-tab-ownership"
        self.assertEqual({n for n in pins if n.startswith("scripts/r110-studio-tab-ownership/")},
                         {p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file()})
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        wrapper = (folder / "run-ordinary.sh").read_text(encoding="utf8")
        verifier = (folder / "verify.py").read_text(encoding="utf8")
        browser = (folder / "browser.cjs").read_text(encoding="utf8")
        ast.parse(verifier)
        for exact in ('trap finish EXIT', 'capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py',
                      'capture current python3 -B "$S/verify.py" current',
                      'capture pure env TRIA_R110_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap',
                      'capture browser node "$S/browser.cjs"', 'capture verify python3 -B "$S/verify.py" verify',
                      'pure_corrected=6 pure_healthy=8 browser_corrected=5 browser_healthy=12 browser_raw=17 altgraph_controlled_only=1 reused_pages_build=1'):
            self.assertIn(exact, wrapper)
        self.assertEqual(wrapper.count('capture browser node "$S/browser.cjs"'), 1)
        for exact in ("Page.resetNavigationHistory", "Page.getNavigationHistory", "p.keyboard.press(chord)", "trusted:e.isTrusted"):
            self.assertIn(exact, browser)
        self.assertNotIn("dispatchEvent(", browser)
        self.assertNotIn("new KeyboardEvent", browser)
        for forbidden in ('continue-on-error:', 'cargo build', 'npm install', 'scripts/studio.py --output',
                          'scripts/build_pages.py --output', 'cp -a "$P"'):
            self.assertNotIn(forbidden, body)
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, verifier)
        html = (ROOT / "apps/studio/index.html").read_bytes()
        block = html[html.index(b"function setActiveTab(paneId) {"):html.index(b"function updateContextPanels() {")]
        self.assertEqual(hashlib.sha256(block).hexdigest(),
                         "3a76e26ac43549e46316bcad988b7003580cd34812bf651bdf1a711ef247e4fe")



    def test_permanent_r111_studio_scene_pointer_ownership_gate(self):
        import ast
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R110 current Studio tab keyboard ownership\n'
        step = '      - name: R111 current Studio scene pointer ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        for exact in ("- 'scripts/r111-studio-scene-pointer-ownership.test.cjs'",
                      "- 'scripts/r111-studio-scene-pointer-ownership/**'"):
            self.assertIn(exact, workflow)
        body = workflow.split(step, 1)[1].split('\n      - ', 1)[0]
        command = 'bash scripts/r111-studio-scene-pointer-ownership/run-r113-current.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command), 1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-scene-pointer-ownership"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"', command):
            self.assertIn(exact, body)
        pins = {'scripts/r111-studio-scene-pointer-ownership.test.cjs': 'b7e9ace01fec0c9e690fa2c734dc6053e67169115cbcc2fddfb29bcc849df8bb', 'scripts/r111-studio-scene-pointer-ownership/README.md': '0111443e7818fd28b1714565cf048ea3a06aefb5b619c454b33eb16c0eac64af', 'scripts/r111-studio-scene-pointer-ownership/browser.cjs': 'ed307f17adff7a8bce96e4a2c2fafa790dbb538e1f42ad3f2e74d415560dbab7', 'scripts/r111-studio-scene-pointer-ownership/run-ordinary.sh': '9576dcb6af00e936e2cebba1f7fc19ca82599c66cf8d533a4b15812aee519a12', 'scripts/r111-studio-scene-pointer-ownership/browser-v2.cjs': '3a77038fe122d0b23d1533c09074d2b00fe3cabfcbb9c128f9004225fed7d175', 'scripts/r111-studio-scene-pointer-ownership/verify-browser.py': '146df63da55a6bd6b345f3d19836d966187311e0cd13b8668a5945bac854c04a', 'scripts/r111-studio-scene-pointer-ownership/verify-source.py': '0ab0f181005133115dbbbbaa72b0fa1eaeb4afbe9b153c45539067cd08de60aa', 'scripts/r111-studio-scene-pointer-ownership/prepare-ordinary.py': '4f50ea2a0ee0c3250c432459136a97dee45067376beacf905eb934bc06be69d4', 'scripts/r111-studio-scene-pointer-ownership/verify-browser-v2.py': 'b621e5d2d0715a09ef687a3dda0a8e0f5c3f558e0a5062ecd256a8970cd05e19'}
        pins.update({'scripts/r111-studio-scene-pointer-ownership/prepare-r112.py': 'd3e70b7174ed086d061efdbf161e07980af434dd50814811e3ac7681adf0e0ac', 'scripts/r111-studio-scene-pointer-ownership/run-r112-current.sh': '7f5ece48f56304a80616b5b5a998ac10a2aa8a80d00aeb4999efc45d521fe387'})
        pins.update({'scripts/r111-studio-scene-pointer-ownership/prepare-r113.py': 'f5274d2a2c6bbebd4a7849b9a6ee4f87eadee4a6139c055a836c30d0ce5245c3', 'scripts/r111-studio-scene-pointer-ownership/run-r113-current.sh': 'a66e5f019b751cc517ea4eaf3359f7bafa6c0ed9fb6c4eec44db7145d5773bbe'})
        folder = ROOT / "scripts/r111-studio-scene-pointer-ownership"
        self.assertEqual({n for n in pins if n.startswith("scripts/r111-studio-scene-pointer-ownership/")},
                         {p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file()})
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), expected, name)
        wrapper = (folder / "run-r113-current.sh").read_text(encoding="utf8")
        prepare = (folder / "prepare-r113.py").read_text(encoding="utf8")
        browser = (folder / "browser-v2.cjs").read_text(encoding="utf8")
        ast.parse(prepare)
        ast.parse((folder / "verify-browser-v2.py").read_text(encoding="utf8"))
        for exact in ('trap finish EXIT', 'capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py',
                      'capture source env TRIA_R111_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap',
                      'capture source-guard python3 -B "$S/verify-source.py" new',
                      'capture browser node "$S/browser-v2.cjs" "$R" "$P/studio/index.html" "$E/raw" new',
                      'capture verify python3 -B "$S/verify-browser-v2.py" "$R" "$P/studio/index.html" "$B" "$E/raw" new',
                      'controlled_fixed=2 controlled_healthy=8 browser_fixed=2 browser_healthy=2 raw_browser=13 reused_pages_build=1'):
            self.assertIn(exact, wrapper)
        self.assertEqual(wrapper.count('capture browser node "$S/browser-v2.cjs"'), 1)
        self.assertIn("e.isTrusted", browser)
        self.assertIn("p.mouse.down()", browser)
        self.assertNotIn("dispatchEvent(", browser)
        for forbidden in ('continue-on-error:', 'cargo build', 'npm install', 'scripts/studio.py --output',
                          'scripts/build_pages.py --output', 'cp -a "$P"'):
            self.assertNotIn(forbidden, body)
            self.assertNotIn(forbidden, wrapper)
            self.assertNotIn(forbidden, prepare)
        html = (ROOT / "apps/studio/index.html").read_bytes()
        import runpy
        html = runpy.run_path(str(ROOT / "scripts/r113-studio-timeline-gizmo/template-current.py"))["previous_template"](html)
        self.assertEqual(hashlib.sha256(html).hexdigest(), "c71d3af966a397e856081234b7c3c72243bc34149bfc8135232e6d7143d41cda")
        line = b"  shot = false; // A pending PNG request belongs to the previous Exhibit.\n"
        self.assertEqual(html.count(line), 1)
        self.assertEqual(hashlib.sha256(html.replace(line,b"")).hexdigest(), "079229b3542a9a4ee5e6cd0d53ef9da58b1d11350220673ed355684f5a544c47")
        self.assertIn('capture current python3 -B "$S/prepare-r113.py"', wrapper)


    def test_permanent_r112_studio_png_request_ownership_gate(self):
        import ast
        import hashlib
        from package import ROOT
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        build = 'python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior = '      - name: R111 current Studio scene pointer ownership\n'
        step = '      - name: R112 current Studio PNG request ownership\n'
        upload = '      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build), 1)
        self.assertEqual(workflow.count(step), 1)
        self.assertLess(workflow.index(build), workflow.index(prior))
        self.assertLess(workflow.index(prior), workflow.index(step))
        self.assertLess(workflow.index(step), workflow.index(upload))
        for exact in ("- 'scripts/r112-studio-png-request-ownership.test.cjs'",
                      "- 'scripts/r112-studio-png-request-ownership/**'"):
            self.assertIn(exact, workflow)
        body = workflow.split(step,1)[1].split('\n      - ',1)[0]
        command = 'bash scripts/r112-studio-png-request-ownership/run-r113-current.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command),1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-png-request-ownership"',
                      'P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',command):
            self.assertIn(exact,body)
        pins = {'scripts/r112-studio-png-request-ownership.test.cjs': '03f4300e750c0453449567b62af9f6b786084886da37c7efbcb910b31770333c', 'scripts/r112-studio-png-request-ownership/verify-pair.py': '44682535eeb211654157cace7b4ef420429813eaab9a1e9403b403bf27b5e747', 'scripts/r112-studio-png-request-ownership/browser.cjs': '20d0c29f9169e5d15b71e3a063ba5f421199521ca26d26bdea845978199d6d97', 'scripts/r112-studio-png-request-ownership/run-ordinary.sh': '52b05bae173cd2dcefe762e98ee5774a4a8ee208b42c45da2e608943853a2fb5', 'scripts/r112-studio-png-request-ownership/verify-browser.py': '69b1ae89589efec4295dbef9166a7dc1537f2bfee66f49c9d6b1f58d9e72910e', 'scripts/r112-studio-png-request-ownership/verify-source.py': '6f7b8519adcb9fa64bcef6e1c29521bb1df92a8d9d169fd6c18e699c9ccfd3b9', 'scripts/r112-studio-png-request-ownership/prepare-ordinary.py': 'e41f204152254eeb2532ddcdf23efd5817be0d4f418168d0d50f6eb53a93e41c', 'scripts/r112-studio-png-request-ownership/old-pair-pin.json': '0a1cfdf82f6f7b7c74d0ce26e12c3018df1b557a6dc116d3fb7f39525b762ad1'}
        pins.update({'scripts/r112-studio-png-request-ownership/prepare-r113.py': 'cbb4dbaa6e42f0acddd743bb6863617993581629cf7cd4a53fad815d7ef80dca', 'scripts/r112-studio-png-request-ownership/run-r113-current.sh': '6350626909c15f2fcf44c25b1af25cb7130b5baa9563a6be036a65ebfad4abfb', 'scripts/r112-studio-png-request-ownership/source-check-r113.cjs': '335f83e7e6e643bdb550923f33a7b134c4611a7039584b3449f97bef8f243462'})
        folder = ROOT / "scripts/r112-studio-png-request-ownership"
        self.assertEqual({n for n in pins if n.startswith("scripts/r112-studio-png-request-ownership/")},
                         {p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file()})
        for name, expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(),expected,name)
        wrapper = (folder / "run-r113-current.sh").read_text(encoding="utf8")
        prepare = (folder / "prepare-r113.py").read_text(encoding="utf8")
        browser = (folder / "browser.cjs").read_text(encoding="utf8")
        for name in ("prepare-ordinary.py","verify-source.py","verify-browser.py","verify-pair.py"):
            ast.parse((folder / name).read_text(encoding="utf8"))
        for exact in ('trap finish EXIT','capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py',
                      'capture source env TRIA_R112_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap',
                      'capture source-guard python3 -B "$S/verify-source.py" new',
                      'capture browser node "$S/browser.cjs" "$R" "$P/studio/index.html" "$E/raw" new',
                      'capture verify python3 -B "$S/verify-browser.py" "$R" "$P/studio/index.html" "$B" "$E/raw" new',
                      'capture pair python3 -B "$S/verify-pair.py" "$S/old-pair-pin.json"',
                      'controlled_fixed=1 controlled_healthy=4 browser_fixed=1 browser_healthy=1 raw_browser=5 paired_healthy_exact=1 reused_pages_build=1'):
            self.assertIn(exact,wrapper)
        self.assertEqual(wrapper.count('capture browser node "$S/browser.cjs"'),1)
        self.assertIn("e.isTrusted",browser)
        self.assertIn("p.mouse.click(",browser)
        self.assertNotIn("dispatchEvent(",browser.replace("no dispatchEvent or direct product handler invocation.",""))
        for forbidden in ('continue-on-error:','cargo build','npm install','scripts/studio.py --output',
                          'scripts/build_pages.py --output','cp -a "$P"'):
            self.assertNotIn(forbidden,body)
            self.assertNotIn(forbidden,wrapper)
            self.assertNotIn(forbidden,prepare)
        import runpy
        html = runpy.run_path(str(ROOT / "scripts/r113-studio-timeline-gizmo/template-current.py"))["previous_template"]((ROOT / "apps/studio/index.html").read_bytes())
        self.assertIn('node --check "$S/source-check-r113.cjs"',wrapper)
        self.assertEqual(hashlib.sha256(html).hexdigest(),
                         "c71d3af966a397e856081234b7c3c72243bc34149bfc8135232e6d7143d41cda")


    def test_permanent_r113_studio_timeline_gizmo_ownership(self):
        import ast, hashlib
        from package import ROOT
        workflow=(ROOT/".github/workflows/pages.yml").read_text(encoding="utf8")
        build='python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior='      - name: R112 current Studio PNG request ownership\n'
        step='      - name: R113 current Studio captured timeline camera\n'
        upload='      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build),1)
        self.assertEqual(workflow.count(step),1)
        self.assertLess(workflow.index(build),workflow.index(prior))
        self.assertLess(workflow.index(prior),workflow.index(step))
        self.assertLess(workflow.index(step),workflow.index(upload))
        for exact in ("- 'scripts/r113-studio-timeline-gizmo.test.cjs'","- 'scripts/r113-studio-timeline-gizmo/**'"):
            self.assertIn(exact,workflow)
        body=workflow.split(step,1)[1].split('\n      - ',1)[0]
        command='bash scripts/r113-studio-timeline-gizmo/run-ordinary.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command),1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-timeline-gizmo"','P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',command):
            self.assertIn(exact,body)
        pins={"scripts/r113-studio-timeline-gizmo/verify-current.py":"c1047d4e51fec85c8871b8667acbe2bdd892d9547773a1b61e30a7af9435c973","scripts/r113-studio-timeline-gizmo/old-pair-pin.json":"d5437db9d3702623f1c5b5c42bc53a2cb4a780ca95b2f674462bb71ec64ff2f4","scripts/r113-studio-timeline-gizmo/verify-pair.py":"e398c5e7d69731d00efb49a612c62c1fcb2c9713e38b1744f600bb89f86f6041","scripts/r113-studio-timeline-gizmo/prepare-ordinary.py":"0b8230e2fd4b609be5fade8a72c0e1befa1eaa5cb0a434cc6794ab6b0b49b0bf","scripts/r113-studio-timeline-gizmo/run-ordinary.sh":"12fa531c11232f8ac32b43bd18aa031b81034ab4bae947b2657d315aebbaf2c1","scripts/r113-studio-timeline-gizmo.test.cjs":"49575014ab0cac497c3840103a7c7033d04654769a739bcbe8da5dc59d903ad6","scripts/r113-studio-timeline-gizmo/browser.cjs":"a9b1c4dc74a852ba572e282f6cf61ec123604608f0feeda02cc9852a4e2c4e8d","scripts/r113-studio-timeline-gizmo/verify.py":"586fabae125e9b1a67ebeb5178e4f17b556e8cfe876e06299430c90fc89771a9","scripts/r113-studio-timeline-gizmo/template-current.py":"cc06f90b591da8674be57adfbc0479d6551e087641426f6237e3ba150071ec31"}
        folder=ROOT/"scripts/r113-studio-timeline-gizmo"
        self.assertEqual({n for n in pins if n.startswith("scripts/r113-studio-timeline-gizmo/")},{p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file()})
        for name,expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),expected,name)
        for name in ("prepare-ordinary.py","verify.py","verify-current.py","verify-pair.py","template-current.py"):
            ast.parse((folder/name).read_text(encoding="utf8"))
        wrapper=(folder/"run-ordinary.sh").read_text(encoding="utf8")
        prepare=(folder/"prepare-ordinary.py").read_text(encoding="utf8")
        for exact in ('trap finish EXIT','capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py',
                      'capture source env TRIA_R113_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap',
                      'capture browser node "$S/browser.cjs" new "$R" "$P/studio/index.html" "$B" "$E/raw"',
                      'capture verify python3 -B "$S/verify-current.py" new',
                      'capture pair python3 -B "$S/verify-pair.py" "$S/old-pair-pin.json"',
                      'controlled_fixed=2 controlled_healthy=3 browser_fixed=2 browser_healthy=2 raw_browser=59 paired_native_camera_pose=13 reused_pages_build=1'):
            self.assertIn(exact,wrapper)
        self.assertEqual(wrapper.count('capture browser node "$S/browser.cjs"'),1)
        self.assertEqual(wrapper.count('capture source env TRIA_R113_STUDIO_SOURCE='),1)
        for forbidden in ('continue-on-error:','cargo build','npm install','scripts/studio.py --output','scripts/build_pages.py --output','cp -a "$P"'):
            for content in (body,wrapper,prepare):
                self.assertNotIn(forbidden,content)
        self.assertEqual(hashlib.sha256((ROOT/"apps/studio/index.html").read_bytes()).hexdigest(),"a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246")


    def test_permanent_r114_studio_graph_pointer_ownership(self):
        import ast, hashlib
        from package import ROOT
        workflow=(ROOT/".github/workflows/pages.yml").read_text(encoding="utf8")
        build='python3 -B scripts/build_pages.py --output pages --report "$RUNNER_TEMP/studio-pages.build.json"'
        prior='      - name: R113 current Studio captured timeline camera\n'
        step='      - name: R114 current Studio Shader Graph pointer ownership\n'
        upload='      - uses: actions/upload-artifact@v4'
        self.assertEqual(workflow.count(build),1)
        self.assertEqual(workflow.count(step),1)
        self.assertLess(workflow.index(build),workflow.index(prior))
        self.assertLess(workflow.index(prior),workflow.index(step))
        self.assertLess(workflow.index(step),workflow.index(upload))
        for exact in ("- 'scripts/r114-studio-shader-graph-pointer.test.cjs'","- 'scripts/r114-studio-shader-graph-pointer/**'"):
            self.assertIn(exact,workflow)
        body=workflow.split(step,1)[1].split('\n      - ',1)[0]
        command='bash scripts/r114-studio-shader-graph-pointer/run-ordinary.sh "$ROOT" "$P" "$B" "$E"'
        self.assertEqual(workflow.count(command),1)
        for exact in ('E="$RUNNER_TEMP/pages-browser-evidence/studio-graph-pointer"','P="$ROOT/pages"; B="$RUNNER_TEMP/studio-pages.build.json"',command):
            self.assertIn(exact,body)
        pins={"scripts/r114-studio-shader-graph-pointer.test.cjs":"3acfcdbdb0056f46c45b6decf1617f8acd09e149bc8139727c7a7d52ac110113","scripts/r114-studio-shader-graph-pointer/browser.cjs":"46fff846555b0e12f293e47554543df6348514457f6c24ddeb947324cef9c6e9","scripts/r114-studio-shader-graph-pointer/verify.py":"0560f7d3ccc96b29b51ccc1dcc73122398b23696cadb42414da93236532d56c3","scripts/r114-studio-shader-graph-pointer/verify-pair.py":"f9b2b594ed9e968debba8a77f93eb2f2fa5f7f0eaae5a7d6fe45106f8f03dfc3","scripts/r114-studio-shader-graph-pointer/old-pair-pin.json":"ea39404240bd7441f0fc309352ba157a22f5ea996f60b03aef0d323e88656923","scripts/r114-studio-shader-graph-pointer/prepare-ordinary.py":"9b43e3993993f7948d2db90d76249352c5b41b9e575d92c5da8de5808f164f2f","scripts/r114-studio-shader-graph-pointer/run-ordinary.sh":"d91f480504571a76fcc68e0d957919ee542f641943de26f3b40733fb032d5e83"}
        folder=ROOT/"scripts/r114-studio-shader-graph-pointer"
        self.assertEqual({n for n in pins if n.startswith("scripts/r114-studio-shader-graph-pointer/")},{p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file()})
        for name,expected in pins.items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),expected,name)
        for name in ("prepare-ordinary.py","verify.py","verify-pair.py"):
            ast.parse((folder/name).read_text(encoding="utf8"))
        wrapper=(folder/"run-ordinary.sh").read_text(encoding="utf8")
        prepare=(folder/"prepare-ordinary.py").read_text(encoding="utf8")
        for exact in ('trap finish EXIT','capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py',
                      'capture source env TRIA_R114_STUDIO_NODE_EDITOR="$R/apps/studio/node_editor.js" node --test --test-reporter=tap',
                      'capture browser timeout 8m node "$S/browser.cjs" new "$R" "$P/studio/index.html" "$B" "$E/raw"',
                      'capture verify python3 -B "$S/verify.py" new',
                      'capture pair python3 -B "$S/verify-pair.py" "$S/old-pair-pin.json"',
                      'controlled_fixed=4 controlled_healthy=2 browser_fixed=1 browser_healthy=1 raw_browser=31 paired_native=30 paired_layout=10 reused_pages_build=1'):
            self.assertIn(exact,wrapper)
        self.assertEqual(wrapper.count('capture browser timeout 8m node "$S/browser.cjs"'),1)
        self.assertEqual(wrapper.count('capture source env TRIA_R114_STUDIO_NODE_EDITOR='),1)
        for forbidden in ('continue-on-error:','cargo build','npm install','scripts/studio.py --output','scripts/build_pages.py --output','cp -a "$P"'):
            for content in (body,wrapper,prepare):
                self.assertNotIn(forbidden,content)
        self.assertEqual(hashlib.sha256((ROOT/"apps/studio/index.html").read_bytes()).hexdigest(),"a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246")
        self.assertEqual(hashlib.sha256((ROOT/"apps/studio/node_editor.js").read_bytes()).hexdigest(),"b3ed79fb759c3e3f68b08a3ec5627934453548e0fcff38bdf119e3f76e5f185e")


if __name__ == "__main__":
    unittest.main()
