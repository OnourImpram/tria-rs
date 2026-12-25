# Local optional NVIDIA RTX 5080 WebGPU comparison

The official Three.js r188 comparison already uses fixed authored geometry,
800 × 600 physical and CSS dimensions, device pixel ratio 1, one sample,
native queue fences, native reference draw counters, and strict paired
pre/post RGBA controls. The existing Linux software and Windows default
launch profiles remain unchanged. This is a separate, opt-in future
**physical-device** diagnostic, not a release requirement or a claimed result.

Run only in a normal interactive Windows desktop with an available official
NVIDIA driver, the driver's standard `nvidia-smi.exe` on PATH, the exact
fresh Tria source-bound Web SDK and emitted TypeScript files, Playwright's
full bundled Chromium, Python 3 available as `python3`, and the independently
provided, pinned official `three-0.188.0.tgz` archive. The comparison already
validates that archive's exact digest and official renderer module bytes;
it never downloads another renderer or uses the historical snapshot as a
substitute.

From the repository root in PowerShell (replace the archive path):

```powershell
$env:TRIA_CHROMIUM_PROFILE='hardware-nvidia-rtx5080-headful'; $env:TRIA_EXPECT_BACKEND='WebGPU'; node scripts/benchmark-render-paths.mjs --quick --sides 16,32 --three-release-archive 'C:\path\three-0.188.0.tgz' --out 'dist\official-r188-rtx5080'
```

Use a fresh shell without CHROME_BIN, Vulkan ICD/driver overrides or software
rendering flags. Do not add unsafe WebGPU, ignore-blocklist, SwiftShader,
ANGLE forcing or a custom browser executable. The lane opens stock headed
Chromium; the old default on Windows remains a separate software profile.
It must have genuine WebGPU on both Tria and official-r188 routes.
The receipt retains the exact three-field inventory text and parsed identity
from initial, precheck and postcheck queries.

Before launch, the local read-only NVIDIA-SMI query must identify exactly one
NVIDIA adapter, named RTX 5080 or RTX 5080 Laptop GPU, with a combined PCI
device/vendor ID and a driver version. No serial number or UUID is collected.
The actual configured adapter information recorded for each route must
explicitly report non-fallback NVIDIA Blackwell, the same unambiguous PCI
device ID and the matching GPU description. The same surfaced identity,
driver inventory, canvas format, enabled device feature set, exact physical
viewport and actual sample count must survive the entire comparison.
An empty/privacy-redacted identifier, ambiguous multiple NVIDIA adapters,
missing NVIDIA-SMI, incompatible device features, software fallback or any
other mismatch prevents accepted GPU timing. Tria and Three.js may
request different optional device features even on the same board; this
strict lane intentionally reports NOT COMPARABLE if they do. Do not force
artificial feature parity or turn on diagnostic browser flags to bypass
these checks. The inventory is rechecked untimed at both visual checks.

The unchanged strict workload checks include the official r188 native
scene draw and output-color-transform draw, Tria telemetry, real configured
queue fence, raw composited PNG/RGBA, strict CPU and paired WebGPU visual
conditions, and exact within-route pre/post RGBA hashes. Inspect
`same-scene.json` and the retained evidence. A rejection or failed workload
is not a speedup result. Even a successful quick result describes only this
local device, browser, driver, fixed scene and measured workloads; it is not
interactive FPS, GPU kernel execution time, general engine superiority or a
causal comparison with hosted SwiftShader. This profile does not assert a
unique physical PCI serial from browser metadata.

References: [NVIDIA-SMI reference](https://docs.nvidia.com/deploy/nvidia-smi/),
[NVML PCI identity structure](https://docs.nvidia.com/deploy/nvml-api/latest/api/structnvmlPciInfo__t.html),
[Chrome WebGPU adapter developer information](https://developer.chrome.com/docs/web-platform/webgpu/developer-features).
The synthetic Node tests for the profile and gates require neither Chromium
nor NVIDIA hardware; passing them does not establish a physical run.
