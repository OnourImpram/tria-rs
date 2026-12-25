# R40 native transparency and dual-UV baseline evidence

The exact test-only source was `d0555936863adf454fa232f2e0ae8fb04f06af80`, tree `acb109a1fde682b0c29e6d585cf1ccf61b9ec34d`, on accepted R39 final `1f5a977e8ba2483683a30eb0477fcaf36140da16`. The sole diagnostic native helper was `bb50786e0bc87689776e7613967d6ef58d1ca68c`, tree `29c591845ffcad037201117e3bdf80be38667667`, GitHub Actions run `51711464604`. Its actual temporary workflow `.github/workflows/r40-guarded-native-baselines.yml` has Git blob `22cea49f92e68ffc384e22e06f22e9f3eb4d54ac`, SHA-256 `08909b4d7ad938305a480706ec30f8cc2ea343a65efad7155d6de46f4dbd0157`. The helper removed the normal CI workflow for that isolated diagnostic and added only the diagnostic workflow; neither is promoted.

All three hosted diagnostic wrappers passed because their strict classifiers confirmed a specific red. The original Cargo invocations exited 101. These are actual baseline gaps/compatibility results, not passing product tests. The three original provider ZIPs are identified below; the full ZIPs are not duplicated in source. All CRCs and each original manifest's listed raw member SHA-256 were independently checked. The original logs, exit files, receipts, and original manifests are kept verbatim. Six byte-identical shared files, including all 21 immutable source pins, are stored only once under `shared/`. The audit independently read every source path/blob/size/hash at the exact common Git object, rederived the inline asset guard from its exact helper and replayed all three archived logs through the original strict guards. The resulting complete receipts matched the hosted originals byte for byte. No additional native execution was performed for the audit.

| Scope | Actual job | Artifact | Bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| CPU | 159856390249 | 17819193987 | 8,667 | `dd7ef6067edf8e075d0377d202f5325c8f6e3ee9167814c6188e47b0b99230ab` |
| Software Vulkan GPU | 159856390190 | 17818758517 | 10,119 | `903756f32a528ad9e0f93df19fb1aa43f3d47b80588f48146206a3626b4bd6fd` |
| Dual-UV assets | 159856390220 | 17819825708 | 12,477 | `bf51f730fd5a642b1faeab0953144e86aa976baa92c8ca5ae8b393e363d8763e` |

## Actual guarded findings

- CPU orthographic transparency: six of six finite transparent center-depth witnesses were exactly the old result and differed from the desired independent view-depth result; all 16 retained/direct/Stage/opaque/tie controls passed. Original strict receipt SHA-256 `24bfd9dd0dd31d703adaf22c586382cef64699ced65066d987b8ebeefdb4adde`. This is a scoped ordering gap, not a custom material, arbitrary triangle sort, OIT, performance, or broad renderer parity claim.
- Actual software Vulkan orthographic transparency: twelve of twelve intended witnesses had the exact guarded old result, all 42 controls and three required adapter rows passed. Original strict receipt SHA-256 `262e45c75ffa66785ee0f4c045aa85256e4682cef2940fde73b4a6834ca6eea2`. The GPU lanes are software adapter evidence only, not physical GPU compatibility.
- Native glTF dual-UV PBR slots: six positive controls passed and eight desired compatibility witnesses reproduced the documented single-coordinate limitation, including slot retention, independent baked CPU visual witnesses, perspective clipped case, GLB semantic export and shared byte/view-budget controls. The strict classifier reports `confirmed_documented_compatibility_gap`, not a previously supported feature regressing. Receipt SHA-256 `9ee319930bf32eb5dfdb21531bc984477fa7e7468401a7699085925c8d10b71a`. All 17 pure synthetic classifier controls passed; CPU/raw native asset evidence does not imply Web or GPU presentation parity.

## Exact replay

To replay the original provider audit, retrieve the exact three artifact ZIPs (no product output is rebuilt), obtain the helper workflow source from the exact helper commit, and run:

```sh
git show bb50786e0bc87689776e7613967d6ef58d1ca68c:.github/workflows/r40-guarded-native-baselines.yml > /tmp/r40-helper.yml
python3 -B audit.py REPO /tmp/r40-helper.yml CPU.zip GPU.zip ASSETS.zip
```

`audit-actual.json` is the actual independent stdout. The renderer classifier is the already tracked `scripts/verify-r40-orthographic-transparency.py`, SHA-256 `bb8fa658675b318d6724e72a5f2e9a79d7666d67369ed8c416d706bc21247b1e`. For each renderer mode, use its exact `renderer.log` and numeric `renderer.exit`, write a new temporary receipt with the classifier's `cpu|gpu <log> <exit-number> <receipt>` arguments, and compare exact bytes to its original `classification.json`. The original asset helper's byte-exact standalone inline guard (13,315 bytes, SHA-256 `ec3a789e7d8bee38b1184128ee95d0cbb142a81e8bb687e46211ac6dbd71b972`) is preserved under `assets/asset-guard.py`. Run it with the saved `assets.log` and `assets.exit` paths and compare stdout to the original `classification.json` (exit 0 is the strict classifier accepting the specific observed baseline red). Its `--self-test` output reproduces the saved `guard-self-test.json`.

Each scoped original ZIP manifest uses its original names; when verifying the split evidence, map the six common name entries to `shared/` rather than storing three copies. All other raw files are untouched. The physics and browser/SDK baseline artifacts have separate evidence owners and are not included here.
