# R45 initial integrated candidate: scoped browser comparisons

These are historical, actual measurements of the initial
integrated [PR #9 candidate](https://github.com/OnourImpram/tria-rs/pull/9)
at `443e2c7dd556a0a3ebef2d1cc88e4a69adba0d3e`, tree
`4ac188c0f72347a7db0d08334bfdda00fc314449`. Later test-harness and
documentation corrections are not a claim of rerunning these exact numbers.
All rows below are same-host comparisons within their respective runs;
do not compare absolute medians across the two hosts.

## Official Three.js r188

[Actual hosted run 51773981096](https://github.com/OnourImpram/tria-rs/actions/runs/51773981096)
passed. Original artifact 17844038235 SHA-256
`103f58498a03ff20018cb260ec6645cac6956dc28e1c7115125be7b9825c8bcc`.
Official archive 0.188.0 was pinned by release tag, version, SHA-256 and npm
integrity, not a hand-adapted implementation.

| Cubes | Triangles | Tria p50 / p95 | Three.js p50 / p95 | Tria / Three p50 |
|---:|---:|---:|---:|---:|
| 256 | 3,072 | 18.30 / 21.90 ms | 17.00 / 18.20 ms | 1.076× |
| 1,024 | 12,288 | 29.20 / 32.50 ms | 25.00 / 26.10 ms | 1.168× |

Shared Intel Xeon 6975P-C Linux host; Chromium software Vulkan WebGPU,
both actual native configured devices Google SwiftShader fallback=true.
Fixed 800 × 600, one sample, DPR1; six steady observations per path
and workload. Both browser pairs have exact raw RGBA, foreground IoU 1
and RGB MAE 0 before/after measurement. Median synchronous submit/fence wait
for 256: Tria 0.95/17.35 ms, Three 0.60/16.20 ms; for 1,024:
Tria 2.25/26.75 ms, Three 0.50/24.40 ms. Queue completion includes real
native fence; browser focus/RAF/compositor and observers excluded.
Three.js remains faster on this workload; neither broad feature parity
nor either engine's physical-GPU/interactive FPS is established.
The prior R44 measurement remains separately documented in
[R44 scoped comparison](R44_SCOPED_COMPARISON.md).

## Separate integrated R44-to-R45 paired run

[Actual hosted run 51773981074](https://github.com/OnourImpram/tria-rs/actions/runs/51773981074)
passed; original artifact 17844370910 SHA-256
`6cffb49f8df95b04917a5a2a0098942b9a1e8b8f695dc516a6c159fba8ac03c0`.
Independent exact verifier receipt SHA-256
`5e102a9ce1193f2f2d8b29216223b7f7cb74fcdf2cc145c7b989a92d41cb4840`.
Shared AMD EPYC 9V74, Google SwiftShader fallback, balanced 12 samples
per variant/workload; paired raw images exact. 256 cubes: 91.55 → 31.10 ms
(2.944×); 1,024 cubes: 80.15 → 35.05 ms (2.287×). Multiple integrated source
changes mean these gains are **not** attributed solely to the post shader.
See the [separate isolated R45 post-only A/B](TRIA_PLAIN_POST_AB_PLAN.md).
No multiplying gains across distinct runs or general hardware claims.
