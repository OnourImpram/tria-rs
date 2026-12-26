# Explicit Wavefront points: native interchange fixtures

The tiny reference glTF and binary are unmodified **MeshPrimitiveModes** files
from [KhronosGroup/glTF-Sample-Assets at 6927e3f](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/MeshPrimitiveModes).
Marco Hutter, 2023, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
The original model README is included verbatim. Screenshot and alternate model
formats are not included. Exact upstream files:

| File | Bytes | SHA256 |
| --- | ---: | --- |
| MeshPrimitiveModes.gltf | 4059 | 2a8b3209c25e2fca5105539136a05f42d170767f0eb16148cd3825758e5ee977 |
| buffer.bin | 216 | 4369522e5929bed650242fea069c687aa2ea1230caa61c378610b2154c1048d7 |
| UPSTREAM_README.md | 1935 | 7d7fb2a1e729420f7ed20b50bfe9e4f298e75f286b1103866ee43638d568254a |

The four OBJ/MTL sources are independently authored for this project. The
hexagon references the first glTF primitive's seven **local** positions and
ordered point indices, not the glTF scene layout or any rendering appearance.
Its decimal position components round to exactly the float32 bytes in the
official buffer. The other fixtures exercise ordered repeated/relative indices,
color and alpha retention, material/topology boundaries and shared smoothing.
These are native importer and ordinary GLB interchange tests, not evidence of
OBJ writer, implicit point clouds, styled point parity or physical GPU behavior.
