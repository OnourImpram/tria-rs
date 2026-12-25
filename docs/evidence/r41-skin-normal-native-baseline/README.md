# R41 native baseline: live skinned normals versus independent baked geometry

These are the two original, independently verified diagnostic archives from the sole guarded hosted native run [51723208835](https://github.com/OnourImpram/tria-rs/actions/runs/51723208835), attempt 1. The helper `f58f5894d19d720f54938e128b2b2d7e3b7af3a2` / tree `f1d93bc3a566c6063580a18f02273596a6cbb10a` detached from its workflow-only child to the common immutable test-only source `cc4b0416584433fa969c2c157b7c2186e0380450` / tree `6fc0072e637a23d0b6cca0f9b419d14191c4d7ba`, direct accepted R40 `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`. The original baseline wrappers succeeded by strictly classifying the actual named Cargo test's intended terminal assertion; the native tests themselves returned **101**, not a passing render.

| Lane | Hosted job | Original artifact | ZIP bytes / SHA-256 | Complete actual guard |
|---|---:|---:|---|---|
| CPU | 159894582815 | 17823218771 | 8432 / `20788b17342181c6836c245914b66926e92d24f7d2474439493b67e1651308a4` | 4 witnessed failures, 18 passing positive controls |
| software Vulkan | 159894582797 | 17823493010 | 10063 / `49efa5f47f112911bfe2ebd4d39cb2de3865dd1250898e21dcb21c2cbd7866f0` | 12 witnessed failures, 54 passing positive controls, 3 actual adapter modes |

Both archives retain the exact original stdout/stderr log, exit, strict owner classifier receipt, helper and source pins, host toolchain, SHA manifest, and (GPU lane) actual pinned lavapipe ICD/package metadata. No raw archive member has been rewritten. The independent offline audit checked provider lengths and SHA-256, ZIP CRC, exact regular portable members, their complete internal SHA manifests (CPU 10/9, GPU 13/12), 21 immutable source fixture pins and exact lineage, actual exit, and re-executed the exact original owner guard against each archived raw log. The generated JSON receipts were byte-identical to the originals. The independent receipt in this directory records all actual compared witness/control rows (`independent-audit.json`) and their original member hashes. The audit script adds no renderer execution.

## Observed discrepancy

The rest quad's constant normal is proportional to (1,0,1); the independent baked geometry is transformed by the nonuniform scale diag(2,1,1/2), or the identical blend of two finite positive joint matrices. Its actual geometric normal is proportional to (1,0,4), but the original live skinning forward transform gives (4,0,1). Every one of 256 covered pixels matched the explicitly baked **legacy** normal image and differed from the independently baked **desired** normal image on each witness. On CPU, the actual versus desired Normal-view probe was [251,128,158,255] versus [158,128,251,255]. On all three real software Vulkan modes it was [251,127,158,255] versus [158,127,251,255]. PBR neutral grayscale was 91 versus 166 on both backends. All nine positive cases in both Normal and PBR modes passed exact same-backend whole-image controls, including rigid/uniform/zero/tiny/unpaired/unbound behavior; CPU also held exact full depth, geometry pixel-pick and requested worker controls. GPU color-only was actual Vulkan llvmpipe (LLVM 20.1.2, 256 bits), Mesa 25.2.8, Rgba16Float, WebGpuFull 1× and 4×, WebGl2Downlevel 1×. No physical GPU, cross-backend byte parity or arbitrary skin deformation guarantee.

The proposed correction is separate; this folder preserves the original baseline evidence only. There is no claim here that a corrected native build or renderer has run. The unchanged original test names, fixture and strict guard remain in the exact common source.

## Reproduce the independent archive audit

With the original two ZIPs beside this script, and a checkout (or exact file inventory) of the common test-only commit above:

```sh
python3 -B audit.py /path/to/exact-common-test-only-tree /path/to/this/directory
```

This should reproduce `independent-audit.json` byte for byte. It reads only the original archives and exact pinned fixture bytes; it does not rerun native rendering or verify a different source.
