# Release boundaries

## Delivered in 0.3.0-alpha.1

See [the current coverage matrix](THREEJS_REFERENCE.md) for the shipped surface, [the reproducible checks](VALIDATION_REPORT.md) for evidence and [the asset corpus](ASSET_CORPUS.md) for model-specific outcomes.

## Required evidence for broader support

| Gap | Acceptance evidence |
|---|---|
| Hardware and platform coverage | Real Windows DX12, macOS Metal, Linux discrete or integrated GPU and mobile browser runs. Include resize, suspension, sustained rendering and recovery |
| Compressed assets | Bounded decoders with compatible licenses, malformed-input tests and fresh per-path outcomes on the pinned archive |
| Material and lighting fidelity | Reference images for normal, occlusion, emissive and packed metallic/roughness maps, mipmapping, multiple lights and environment lighting |
| Large scenes and animation | GPU skinning, large-pose and repeated-upload profiles, long cache churn and memory ceilings on constrained adapters |
| Extensibility | Stable shader customization interface, material compatibility policy and tested GPU effects composition |
| Security and publication | Continuous fuzzing, independent dependency and licensing review, package name ownership, registry dependency order, hosted CI receipts and versioned API compatibility checks |

No release date or registry availability is implied. Record a new decision when changing handedness, color spaces, depth, pose ownership or public handle semantics.
