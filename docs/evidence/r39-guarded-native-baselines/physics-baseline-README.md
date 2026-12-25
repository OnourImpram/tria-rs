# R39 guarded original native physics baselines

Both actual native debug and release jobs from [run 51700361048](https://github.com/OnourImpram/tria-rs/actions/runs/51700361048) executed the same test-only source `3bfd1795e5d2c843474b5c2f6d169a2cefe3a0e5`, tree `7c1d520f60fd7ade6941143da52e050afc9df4a6`, helper `c8bbf6932429ab70e357ea65708450fe66e427bb`. Their wrappers succeeded because the originals were fully guarded red. The underlying named Rust tests actually returned **101** (one intended terminal assertion after every guard).

Each profile reported 216 exact rows, 184 unchanged controls, and 32 candidate faults: 8 false solid contacts, 8 false triggers, 8 omitted solid contacts, and 8 omitted triggers. All faults were confined to two named spherical-plane near-boundary fixtures at exact tangential translations of ±32768, for sphere/exact-zero-height capsule, both insertion orders, and solid/trigger modes. Near-origin and clear separated/overlap controls, exact axis tangent/back-half-space behavior, static/double-sensor filtering, finite state, role order and unchanged pose/velocity invariants passed. This is discrete overlap evidence, not a claim of missed swept collisions.

The plane normal has equal represented components, so the exact signed distance remains invariant under (T, -T, 0). The false-contact sphere example at positive T has true distance 0.12548742751217978, radius 0.125, but legacy projected distance 0.12451171875 and one false manifold of depth 0.00048828125. The omitted contact example has true distance 0.12452888888156162, legacy 0.12548828125, and zero contacts. The cases have margins much greater than the tiny normal-length rounding error.

The original ZIPs are preserved exactly once here and the owner classifier is contained within each. An independent in-memory replay checked outer provider hashes, unique ordinary ZIP entries/CRCs, every 12-member inner SHA256 manifest, all ten test-only changed-path source pins, exact tool lineage and original exit. The two generated classification JSONs were byte-identical to one another and to each archive receipt (SHA-256 `1bd40eccdcc733fe9f984007dbcbb371f5abcc071a98b672783c0006737b24ec`). The exact shared control and stable-input digests are in the independent receipt; they are required for the eventual corrected replay.

Read-only verification using stdlib Python:
```sh
python3 -B physics-independent-audit.py tria-r39-physics-debug-baseline.zip tria-r39-physics-release-baseline.zip
```
The original baselines prove a scoped defect, not that any follow-on correction, final release, browser or generalized geometric behavior has passed.
