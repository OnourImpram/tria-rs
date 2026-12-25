# R42 dedicated cold-vendor verification

This is the independently replayed original hosted diagnostic for the normalized R42 product source, not a vendored release archive. It exercises the existing documented whole-lock-union vendor workflow separately from the normal seven mandatory CI jobs.

## Immutable provenance

- Tested source: `b22349b6b7ebc1eccd8b2c56a3c695fff0964f9e`; tree `3eb4b16c448f11515ce714fec7aed9f95cfeda85`; source parent `4ebf794943e9264361b0d315de9578185a9e42a3`.
- Sole temporary helper: `642f221dd4a89f674d46058b67a16621007d3215`; tree `8de27c72079547cd2036561d851d7273e8f2806a`; branch `hezarfen/r42-cold-vendor`.
- Hosted run `51736185282`, job `159936253830`, artifact `17828374537`; provider conclusion **success**. Direct remote helper readback matched exact lossless included `helper.yml.base64` (base64-decode to recover the original YAML, including its whitespace), 19,028 decoded bytes, SHA-256 `1afa12bc7fd296a9f48de3a4c13ddfc4eecaaa33099a241daa0d4b8108e76cc3`. Only the dedicated helper and a temporary branch exclusion in ordinary CI were changed for this one run.
- [Hosted workflow run](https://github.com/OnourImpram/tria-rs/actions/runs/51736185282) and exact machine-readable API receipts in `provider.json`.
- Single original provider ZIP `original.zip`, 108,703 bytes, SHA-256 `2415055a4579f47acf4071518f3deb986b7c1b38a3d2f059e2fa2f6da44fc016`. CRC, unique membership 31/31 and every one of 30 listed digests verified. Internal manifest SHA-256 `b17dba0613617c3af3cfa925d9d6a18b682026d4e432ee599249fbae005a85b6`.

## Actual result

**9/9** existing official Cargo checks passed in the separately provisioned cold-vendor job. The initial online acquisition used only the five tracked lockfiles and the documented `cargo vendor --locked --versioned-dirs` command with the four explicit standalone `--sync` manifests and implicit root workspace. The online fetch Cargo home was new and temporary; it was not reused for compilation. The exact official `scripts/verify_offline.py` constructed an empty Cargo home and target, set Cargo offline, and ran the following unchanged nine commands in order:

| Gate | Actual exit |
| --- | ---: |
| core-host (all feature workspace tests) | 0 |
| core-minimal (facade no-default-features tests) | 0 |
| gpu-host (all-feature host/all targets check) | 0 |
| gpu-webgl-wasm (WebGL wasm32 lib check) | 0 |
| wasm-host (all-feature host lib tests) | 0 |
| wasm-target (all-feature wasm32 lib check) | 0 |
| studio-target (all-feature wasm32 lib check) | 0 |
| game-host (all-feature host tests) | 0 |
| game-target (all-feature wasm32 lib check) | 0 |

The official report records both directories initially empty and `offline=true`. All original vendor, cold-gate and post-verification wrapper exits are 0. Toolchain was the recorded installed Rust/Cargo 1.101.0; this was not the separate MSRV gate.

The independent lockfile identity union exactly matched all 277 registry packages (workspace memberships 65, 268, 164, 170 and 60 respectively; packages may belong to multiple workspaces). In both the initial official gate and full post-check the vendor inventory validated 277 exact locked packages, 15,679 declared payload files, and 442,869,738 verified payload bytes. The independent snapshot of all 277 checksum metadata files and exact Cargo source config remained byte-identical before and after the cold commands. The separately recomputed canonical lock union SHA-256 is `15229e7073b9e8a1bcf9b5bec105e695ab000265d7df409dc48b8ae3e6f57d2f`. These counts exclude the checksum metadata files themselves.

The hosted report retained each official gate's exact command, real process exit and final log lines; it does not claim complete per-test logs for all workspace test processes. The original ZIP also retains the online vendor log, cold log, exact Cargo source config, both metadata inventories, full official post inventory, both source pin checks and disk diagnostics. The disk diagnostics observed 88 GiB available at the sampled before/after points, 476 MiB vendor directory and 553 MiB online fetch home before disposal; these are sampled values, not a peak disk-use claim.

## Independent replay

The archive-only audit rechecks the provider length/SHA, ZIP CRC and complete internal manifest, exact Git source/tree/15 source pins, independently reconstructs the five locked inventories from the immutable Git source, parses exact config and 277 unchanged metadata rows, checks each of nine original commands and exit values, and replays the exact archived strict receipt guard. The original hosted independent receipt was reproduced byte-for-byte (SHA-256 `a8df1cce98a1a6c1c4a171969cf13df37b4b80dddb857274b5835fad11a47f9d`). The full audit result is in `independent-audit-actual.json`.

With the immutable source Git object available, replay (no vendor network acquisition or Cargo execution):

```sh
python3 -B independent-audit.py original.zip \
  2415055a4579f47acf4071518f3deb986b7c1b38a3d2f059e2fa2f6da44fc016 \
  108703 17828374537 /path/to/tria-rs success
```

## Scope and limits

This is actual Cargo locked/offline host and wasm32 verification after an explicitly online vendor acquisition on a standard Ubuntu runner. It is not a physical-platform test, an operating-system network isolation demonstration, dependency authenticity or security review, or verification of an assembled vendored source ZIP. The normal release distribution remains a separate gate; no vendored release ZIP was built or published here. No vendor corpus, Cargo cache or build output is duplicated in this evidence directory.
