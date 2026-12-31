# Native CPU static rest-stream preparation

The ordinary main-color triangle preparation path can project an immutable
static vertex stream directly into its final screen corners. A draw qualifies
only when it has triangle-list topology and no authored skin binding, joint or
weight stream, morph weight or morph target. Static authored tangents, normals,
UV sets and vertex colors are still supported. Material and lighting selection,
clipping, projection, batching and the original per-corner arithmetic are
unchanged. The checked final corner reservation remains.

All represented or dormant deformation continues through the existing complete
morph/skin vector. Flat expansion, picking, shadows, selection and refraction
helper preparation retain their previous constructor paths. No new public
API, cache, geometry culling, early rejection or precision change is required.

## Frozen work evidence

The [R101 old proof](https://github.com/OnourImpram/tria-rs/actions/runs/52897759391/job/163764918748)
observed these temporary deformation vectors per render at workers 0, 1, 4 and
17, in both debug and release:

| Fixture | Old vectors | Old tuples | Old requested tuple bytes |
| --- | ---: | ---: | ---: |
| Dense static 66,049-vertex mesh | 1 | 66,049 | 2,641,960 |
| Twelve static draws sharing 16,641-vertex geometry | 12 | 199,692 | 7,987,680 |
| Six static mixed material charts | 6 | 24 | 960 |
| Six active/dormant/unbound pose controls | 6 | 24 | 960 |

The correction's regression gate requires zero intermediate deformation vectors
for the first three static fixtures and exact retention for the pose controls.
It also requires literal equality against all old RGBA, depth and corner bits,
identical worker results, and unchanged typed-error attachment behavior.
These counts measure explicit temporary vector requests and stored tuples, not
allocator RSS, elapsed performance or physical-GPU behavior.
