# three.js r188 and Tria.rs, feature by feature

The three.js column was checked against the npm package `three` 0.188.0. "addon" means a file under `three/addons`, "WebGPU" means that it needs `WebGPURenderer`. The Tria.rs column is a feature/scope inventory, not a runtime score. The R42 baseline and R43 comparison protocol are recorded in [R43 comparative scorecard](R43_COMPETITIVE_SCORECARD.md). "partly" always says what is missing. Speed is not compared here.

Names without a crate are in `tria::prelude` or in the module that the name shows.

## Scene and cameras

| Feature | three.js | Tria.rs | Tria API and limits |
|---|---|---|---|
| Node tree, visibility, layers | yes | yes | Native `Scene`, `Node`, `Stage::layer_mask`. Both Web entries expose explicit draw-binding masks via `scene.setDrawLayerMask/getDrawLayerMasks` and the active stage mask via `scene.setActiveDrawLayerMask/getActiveDrawLayerMask`. Default all bits active, current mesh attachments only, no inheritance or camera-specific/light/particle/splat layers. Authored visibility stays independent; GLB filters attached meshes, scene JSON omits layer masks. |
| Local/world point conversion | yes | yes | Native `Mat4::transform_point/inverse` and `Scene::world_matrix`; both Web entries expose checked `scene.localToWorld/worldToLocal` for current authored node hierarchy positions. Owned finite Float32 result, forward singular collapse allowed, numerically singular/unrepresentable inverse rejected. No direction/normal, screen-space or posed-vertex conversion. |
| Perspective and orthographic camera | yes | yes | Native `PerspectiveCamera`, `OrthographicCamera`; Web defaults to perspective and explicitly adopts fixed symmetric orthographic bounds via `camera.setOrthographic/getOrthographic` in both entries, with active projection/rays/picking and GLB snapshot. Web orbit, fit and scene JSON export remain perspective-only. |
| Authored glTF camera import | yes | partly | Native `ParsedGltf::{cameras, camera_bindings}` retains perspective/orthographic camera resources and source-node references. `ImportedCamera::from_gltf` explicitly activates supported finite projections at a live native scene node. Native `GlbExport::asset_cameras` optionally re-exports definitions, names and mapped visible node bindings, including shared/unbound definitions and absent perspective aspect/far metadata. No automatic selection, infinite native perspective activation or Web import of authored camera resources. |
| Camera subviews / view offsets | yes | partly | Native immutable `PerspectiveCamera::snapshot`, `OrthographicCamera::snapshot` and `CameraView::sub_view` preserve depth and camera pose. No tiled post-effect/history or Web view-offset parity. |
| Render independent camera panels into a target rectangle | yes | scoped native CPU | [`SoftwareFramebuffer::render_viewport`](CPU_RENDER_VIEWPORT.md) renders an ordinary frame at explicit local dimensions and atomically replaces the contained top-left RGBA8/depth rectangle on success. Outside pixels remain exact. Not persistent viewport/scissor state, shared-depth composition, tiled effects, or GPU/Web API parity. |
| Stereo and cube cameras | yes | yes | Native CubeCamera and StereoCamera; no automatic reflection capture or WebXR |
| WebXR | yes | no | |
| Orbit, trackball, arcball, fly controls | addon | yes | `PointerControls`, `TrackballControls`, `ArcballControls`, `FlyControls`. The web package has orbit only |
| Drag controls and transform gizmo | addon | yes | `tria::extras::{DragControls, TransformGizmo}`, not in the web package |
| Picking of meshes | yes | yes | `Frame::picker` builds a tree over retained draws and triangles; native `Frame::pick_filtered` / `FramePicker::pick_filtered` find the nearest eligible triangle using a retained-draw predicate (node, layer, draw index). Native `FramePicker::pick_draw_hits` and both Web entries via `engine.pickDrawHits(ray, maxDraws)` return the nearest geometric triangle per retained draw in distance/draw order, including distinct attachments of one node, occluded/off-camera active visible draws, and current pose. Web requires an explicit 1..4096 retained-draw admission limit. No general Raycaster per-triangle, near/far/type, alpha or custom-displacement coverage. |
| Picking of lines, points, sprites, splats | yes | partly | Native Frame::pick_pixel, prepared FramePixelPicker and web engine.pickPixel select styled lines and sprites; separate native [Frame::pick_raw_point_pixel](RAW_POINT_PICKING.md) selects unstyled indexed points at the CPU raster pixel and returns original index identity. Separate native [Frame::pick_raw_ray](RAW_WORLD_RADIUS_PICKING.md) selects unstyled indexed lines and points at a world-unit radius from a finite closed forward ray interval. Both Web entries expose the same bounded world-radius query as `engine.pickRawRay`, including original source index identity and off-camera retained draws. No prepared/Web raw-point pixel query, styled world-radius, splat or particle picking; geometric coverage only, not alpha or custom displacement. |
| Picking of skins and morph targets in their pose | yes | yes | Triangle picks apply the current morph and skin pose to snapshot-owned geometry. Custom shader displacement is not represented. |
| Scene files | `ObjectLoader` JSON | yes | `SceneDocument`, with a JSON Schema. No textures as bytes, skins, morph targets, particles or splats |
| Check a scene as text, command, MCP server | no | yes | `tria::inspect`, `tria check`, `tria mcp` |

## Geometry

| Feature | three.js | Tria.rs | Tria API and limits |
|---|---|---|---|
| Built-in shapes | yes | yes | `MeshData`, `tria::geometry` |
| Vertex attributes of your own | yes | no | Position, normal, two UV sets, color, tangent, joints, weights and morph targets |
| Shapes with holes, extrusion, bevel | yes | yes | `shape`, `extrude_with`, `extrude_along_curve` |
| Convex hull, rounded box, edges, wireframe | yes, some as addon | yes | `convex_hull`, `rounded_box`, `MeshData::{edges, wireframe}`, web `geometries.edges(id, angleRadians = 0.02)` |
| Text as solid geometry | addon | yes | `extrude_text` reads TrueType and OpenType. No kerning tables or right-to-left layout |
| Decals, teapot, parametric surfaces | addon | no | `surface_nets_sdf` and `terrain_from_heightmap` make surfaces from fields |
| Compatible static mesh merge | addon | scoped | Native [`merge_meshes_compatible`](COMPATIBLE_MESH_MERGE.md) and Web `geometries.mergeCompatible` preserve input order and represented streams with explicit budgets. Both reject joint/weight streams; Web additionally rejects all morph targets and mixed normal-update policy, returning an independent local geometry ID; no transforms, welding or automatic rebinding. |
| Bake a local affine matrix | core | scoped | Native `MeshData::transformed` and Web `geometries.transformed` support stored local affine geometry; Web returns an independent static resource ID with explicit byte budget and rejects skin/morph streams and numerically unusable transforms. No in-place node or pose mutation. Reflected triangle winding and tangent handedness, inverse-transpose normals and retained streams are checked. |
| Replace one static mesh attachment | core `Mesh.geometry` (whole mesh) | scoped | Both Web entries expose `scene.setGeometryAt(node, partIndex, geometry)` for existing static triangular attachments, retaining other ordered parts, materials, masks and node state; no render or resource ownership transfer. Rejects skin/morph bindings on the node and incompatible selected material UVs. Not a Three.js geometry-group API or a deformation-retargeting operation. |
| Simplification and level of detail | yes, simplifier as addon | yes | `simplify_mesh_qem`, `LodGroup`, `StageLodManager` |
| Instancing | `InstancedMesh`, `BatchedMesh` | yes | Automatic for nodes that share mesh and textures. No instance attributes of your own |
| Wide and dashed lines | addon | yes | `Material::line`. Without it a line is one pixel wide. [Bounded native world-width perspective subview extent](WORLD_SPRITE_SUBVIEWS.md) shares the focal-scale correction; native CPU color/depth and geometric pixel picking evidence, not arbitrary clip, GPU/Web image parity or performance. |
| Sprites and points with a size | yes | yes | `Material::point`, primitive `point` in scene files. [Bounded native world-sized perspective subview extent](WORLD_SPRITE_SUBVIEWS.md) uses the represented focal scale for ordinary coherent cameras; native CPU color/depth and geometric pixel picking evidence, not universal tile or GPU/Web pixel parity. |

## Materials and textures

| Feature | three.js | Tria.rs | Tria API and limits |
|---|---|---|---|
| Metallic-roughness with five maps | yes | yes | `Material` |
| Clearcoat, sheen, iridescence, specular, anisotropy | yes | partly | Factors only, without maps for them |
| Transmission | yes | partly | Default alpha and environment approximation; explicit native [CPU](CPU_SCREEN_REFRACTION.md) and [full single-sample HDR GPU](WEBGPU_SCREEN_REFRACTION.md) sharp screen-space transmission for a bounded smooth dielectric profile. No browser SDK scene-refraction path, authored volume thickness, rough transmission, or dispersion |
| Toon, matcap, normal, depth, unlit | yes | yes | `ShadingModel` |
| Phong and Lambert | yes | no | |
| Independent alpha (opacity) maps | yes | scoped native CPU | Explicit borrowed decoded linear green MASK coverage with independent primary/complementary UV and transform for bounded ordinary static noncaster, nonselected triangles; [CPU opacity masks](CPU_OPACITY_MASKS.md). No GPU/Web/GLB, alpha blending or clip-shadow extension. |
| Bump and displacement maps | yes | no | Displacement only in a shader graph |
| Double-sided authored tangent normal-map orientation | yes | scoped native CPU | [Bounded ordinary static rear-face correction](CPU_AUTHORED_TANGENT_BACKFACE.md) for authored tangent Standard/Normal surfaces with positive model parity and conventional rigid camera. Derivative, posed, reflected and other excluded paths retain legacy. No GPU/Web/GLB parity claim. |
| Back faces only, blend modes, stencil, clipping planes, depth settings | yes | partly | `double_sided`, alpha blending and `alpha_cutoff` exist. Particles can add. Explicit [native CPU triangle world cutaways](CPU_WORLD_CLIPPING.md) bind one plane per original draw; no GPU/Web clipping, cap, clip-shadow or geometric-query change. |
| Transparent draw-center depth ordering | yes | scoped native opt-in | [Explicit perspective view-depth ordering](PERSPECTIVE_TRANSPARENCY_DEPTH_ORDER.md) for bounded ordinary static alpha-blended triangles, shared native CPU Frame/Stage and GPU render/readback, typed ordinary fallback. Default perspective eye-distance and canonical orthographic order retained. No per-triangle sorting, OIT or Web setting. |
| Reflected static single-sided face orientation | yes | scoped | Native CPU triangle color and geometric pixel picking, and native GPU ordinary built-in opaque/MASK color draws, [preserve authored winding](REFLECTED_STATIC_FACE_CULLING.md) under a proven model reflection. Legacy posed, selected, transparent/optical and custom reflection behavior stays unchanged; no new shadow or world-ray culling policy. |
| Shader graph | TSL to WGSL and GLSL | partly | `ShaderGraph` to WGSL, for surface materials. Seen as a standard material on the CPU |
| Compute shaders of your own | yes, WebGPU | no | |
| KTX2, compressed textures | addon | partly | Native opt-in `tria-assets/ktx2`: known single-plane RGBA8 and LDR Basis payloads. Ordinary glTF stage decode is RGBA8. Non-supercompressed, non-array 2D RGBA8 level-zero decode honors explicit rd/ru/ld/lu KTX orientation; other admitted layouts are unchanged. Explicit `decode_ktx2_compressed` + `Texture::from_compressed` provides BC7/ETC2/ASTC mips on compatible GPU adapters; no CPU compressed-image rendering or GLB compressed export. |
| Video and canvas textures | yes | partly | Web package: call `engine.textures.update` for every new picture, including caller-owned WebCodecs VideoFrame at displayed extent; no automatic video texture clock or frame ownership |
| Stored decoded texture inspection | yes | yes, scoped | Web `engine.textures.readPixels` copies original level-zero RGBA8, dimensions and current sampler/color metadata within a 64 MiB budget. Not GPU or filtered/mip readback, color conversion, compressed decoding or a complete texture recreation contract. |
| Independently editable texture views | yes | scoped | Web `engine.textures.clone` gives a decoded level-zero texture a new ID, sharing immutable base texels and preserving imported sampling-view metadata. Explicit material rebinding; independent pixel/sampler edits and release. No compressed or stored-pyramid clone, mutable browser-source alias, or GPU allocation guarantee. |
| Stored decoded color-space reinterpretation | yes | scoped | Web `engine.textures.setColorSpace(id, "srgb" or "linear")` retags a decoded level-zero texture without converting texels or changing its ID, sampling-view metadata or material bindings. Independently cloned views stay independent. Live normal, metallic-roughness and occlusion maps require linear; compressed and stored-pyramid textures are rejected. Not a color conversion or an export-wide color-management override. |
| Cube, 3D and array textures, nearest filter | yes | partly | TextureFilter::Nearest defaults to mip 0; Web TextureOptions.filter stays at mip 0. GLB export and filter-aware glTF import preserve explicit NEAREST/NEAREST. Unsupported mixed/mip filter pairs warn and fall back to linear. No general cube/3D/array textures |
| CPU surface texture minification | not CPU renderer | yes, opt-in | `Texture::with_cpu_mip_sampling(true)` (trilinear) or `Texture::with_cpu_nearest_mip_sampling(true)` (nearest level and closest texel) on eligible decoded native CPU triangle maps. Direct nearest samples, default and alpha-mask base stay level zero; no new GPU or asset sampler mode. [Scope and controls](CPU_TEXTURE_MIP_SAMPLING.md). |
| Textures drawn by the engine | yes | scoped native Full1 | `Renderer::render` draws into caller-owned `wgpu` targets. Explicit [immutable native display captures](GPU_DISPLAY_CAPTURE.md) sample completed sRGBA8 display color on borrowed static unlit draw bindings, nearest/clamp at level zero. No portable material texture, general render-target graph, HDR lighting map, mirror, Web or GLB claim. |

## Light and shadows

| Feature | three.js | Tria.rs | Tria API and limits |
|---|---|---|---|
| Directional, point, spot, hemisphere, ambient | yes | yes | `LightingRig`; native GPU [finite authored point/spot ranges](GPU_PUNCTUAL_AUTHORED_RANGE.md), including below 0.001 |
| Inspect regular light values | yes | yes | Web `engine.lights.get(id)` returns copied, typed, current world-resolved directional, point, spot and rectangle values. Not scene-object identity or all lighting-rig settings. |
| Many lights in clusters | addon, WebGPU | yes | Built in, also on WebGL2 |
| Rectangular area lights | yes | yes | `RectAreaLight`. Highlights are an approximation |
| Shadows of the sun | yes, cascades as addon | yes | `CsmSettings`, up to 4 cascades. The sun only, other directional lights cast none |
| Shadows of spot and point lights | yes | partly | At most 4 spots and 2 points |
| Shadows switched for one object | yes | yes | `Stage::set_node_shadows` |
| Soft shadow types | yes | partly | One filter of 3 x 3 samples |
| Light from an HDR environment | yes | yes | Native `IblData::from_equirectangular_hdr`; both Web SDK entries `engine.lights.setHdrEnvironment` accept bounded Radiance RGBE or packed linear RGB float equirectangular pixels and intensity. Native diffuse/specular preparation; existing 8-bit specular fallback clips HDR above 1. Lighting only, not a displayed HDR background or rotation control. |
| Environment drawn as background | yes | bounded native opt-in | Independent raw equirectangular HDR display map/intensity, canonical perspective (including bounded off-axis subviews) and bounded existing tone operators/exposure without image effects in CPU and native Full single-sample or four-sample GPU; [profile, fallbacks and evidence](ENVIRONMENT_BACKGROUND.md). Default solid clear and browser SDK unchanged. |
| Baked diffuse light maps | yes | native CPU + full-tier native GPU | Explicit borrowed linear RGB irradiance, independent primary/complementary UV and intensity on bounded standard opaque/MASK triangles. CPU exact color/depth and native software-Vulkan Full1/Full4 and Tier1 fallback exact same-backend color/occlusion controls; no Web baked-lightmap API, GLB mapping or baking claim. See [CPU](CPU_BAKED_LIGHTMAPS.md) and [native GPU](GPU_BAKED_LIGHTMAPS.md). |
| Light probe grids, IES profiles | yes, mostly as addon | no | |
| Distance fog | yes | yes | `Fog` |

## Image effects

| Feature | three.js | Tria.rs | Tria API and limits |
|---|---|---|---|
| Tone maps | yes | yes | `ToneMapMode`: ACES, AgX, Reinhard, linear, Cineon, Neutral |
| Bloom, ambient occlusion, depth of field, outline, grain, chromatic aberration, FXAA | addon | yes | `PostProcessConfig`, `Stage::set_node_selected` |
| Motion blur | addon | partly | Camera only, moving objects stay sharp |
| Temporal smoothing, screen-space reflections | addon, WebGPU | partly | Only on WebGPU and native GPUs, not on the CPU |
| Light shafts | addon | partly | Volumetric fog, with the same limit |
| Display color LUT grading | addon | native CPU + bounded full-tier native GPU | Explicit borrowed cubic linear display RGB, trilinear sampling, intensity after ordinary rendering. CPU preserves alpha/depth; native GPU grades completed distinct RGBA8 sRGB textures without host image readback, preserving alpha and source. See [CPU](CPU_DISPLAY_COLOR_LUT.md) and [native GPU](GPU_DISPLAY_COLOR_LUT.md). No Web/HDR, LUT file-loader or arbitrary CPU/GPU bit-parity claim. |
| Screen-space global illumination, SMAA, glitch, halftone and others | addon | no | |
| Effects of your own | yes | no | You can work on the pixels of a finished picture |

## Motion, physics, sound

| Feature | three.js | Tria.rs | Tria API and limits |
|---|---|---|---|
| Clips and blending | yes | yes | `Clip`, `Mixer`. Native rest-relative sparse additive TRS layers and [`Clip::retimed`](ANIMATION_CLIP_RETIME.md) for positive uniform timing changes with cubic derivatives; no arbitrary reference-clip conversion |
| Skins and morph targets on the GPU | yes | yes | `Motion::sample_gpu`, four joints for each vertex |
| Manual imported model morph weights | core mesh influences | scoped | Asset-capable Web `Model.getMorphWeights` returns an owned current snapshot. `setMorphWeights` edits a live model-owned unskinned position-only imported node, with one finite [0, 1] weight per authored target and finite bounds, only when no action is active or fading. Rest/clip data and shared geometry are retained; no new targets, skin or normal/tangent edits. |
| Inverse kinematics | addon | yes | `solve_two_bone_ik`, `solve_fabrik`; scene application preserves signed local scales and reflected similarity parents in the supported hierarchical scope, not arbitrary nonuniform or sheared parent IK. |
| Retargeting of skeletons, BVH files | addon | no | |
| Rigid bodies | addons for Rapier, Ammo and Jolt | yes | `PhysicsWorld`: spheres, boxes, capsules, planes, static meshes, three kinds of joints. No vehicles, cloth or motors |
| Particles | `Points`, compute shaders | yes | `ParticleSystem` with emitters and forces, on the CPU |
| 3D sound | yes, plays by itself | partly | `SpatialAudioEngine` mixes samples. You send them to a device |

## Files

| Feature | three.js | Tria.rs | Tria API and limits |
|---|---|---|---|
| glTF and GLB | addon | partly | `Imported` supports a bounded subset including default Draco triangle-list base compression with aligned ordinary morph targets, optional core fallback, shared instanced-node morph rest overrides and animation, and opt-in native BasisU. Geometry export is ordinary decompressed GLB. See [ASSETS.md](ASSETS.md) for exact import surface and loss cases. |
| glTF meshopt compressed buffers | addon, MeshoptDecoder | partly | The native importer and asset-enabled Web loader share bounded EXT and `KHR_meshopt_compression` Release Candidate admission using the existing Rust decoder. Valid disjoint mixed namespaces and v0/v1/filter data, including COLOR, are supported within documented limits; only proven KHR-tagged fallbacks are skipped. No compressed GLB export or blanket RC conformance claim. |
| glTF authored material variant selection | external GLTFLoader plugin / application | partly | Native `inspect_gltf_material_variants` and `load_gltf_with_material_variant` select one authored ordinal per load, with ordinary default and unmapped fallback. The asset-capable Web entry exposes metadata-only `models.inspectMaterialVariants` and numeric `materialVariant` on load, including duplicate/empty names by ordinal. No runtime switching; GLB re-export flattens the chosen ordinary materials. |
| OBJ, STL, PLY | addon | yes | `Imported::obj`, `parse_stl`, `parse_ply` |
| Web caller-owned OBJ/MTL model bytes | addon, OBJLoader / MTLLoader | scoped | Asset-capable Web `models.loadObj(source, sidecars?, options?)` uses the existing native static OBJ/MTL reader, admitted faces/lines/points and diffuse/emissive/RGB normal slots, with literal caller-owned Map keys, bounded encoded/decoded resource admission and existing model ownership/GLB paths. No fetch, URL or path resolver, glTF animation/lights/variants, base-entry model API, or full MTL/rendering parity. |
| Binary STL explicit facet colors | addon, STLLoader | partly | Native `parse_stl` recognizes a complete Magics-style `COLOR=RGBA` header, default and RGB5 facet colors with linear RGBA, color-aware exact welding and degenerate normal fallback. Unmarked/partial headers and ASCII stay colorless; ordinary GLB can retain vertex colors. No inferred VisCAM, automatic material blend or color STL writer. |
| Web STL geometry from caller bytes | addon, STLLoader | scoped | Both CPU-capable Web entries expose `engine.geometries.fromStl(bytes)` using the existing native binary/ASCII decoder. Exact ArrayBuffer/Uint8Array view, 8 MiB cap before WASM copy and native parse, independently editable local geometry with parsed normals/indices and admitted linear vertex RGBA. Explicit node/material binding; no automatic scene/material/blend, URL loader, Web OBJ geometry-only import or cross-renderer pixel parity. |
| OBJ explicit polylines / loose edges | addon, OBJLoader / OBJExporter | partly | Native OBJ `l` import preserves adjacent LineList segments, positive/relative position and optional UV references, vertex colors and mixed face/line material batches. Native `to_obj` writes each indexed pair separately with position/UV references and RGB; ordinary GLB export preserves supported geometry. No OBJ free-form import, scene/MTL export or line-style/picking expansion. |
| OBJ explicit point elements | addon, OBJLoader / OBJExporter | partly | Native OBJ `p` import preserves positive/relative position references, duplicate occurrence order, optional RGBA and mixed topology/material batches. Native `to_obj` writes one position-only point per indexed occurrence with RGB; ordinary GLB export retains mode 0 geometry. No implicit vertex-only points, slash texture/normal references, scene/MTL export, implicit OBJ URL loader or point-style/picking expansion. |
| Web ordinary PLY geometry from caller bytes | addon, PLYLoader | scoped | Both CPU-capable Web entries expose `engine.geometries.fromPly(bytes)` through the existing native regular mesh reader with explicit bounded profile: exact 8 MiB view, 64 KiB header, 64/512 element/property, 1M record, 250k source vertex, 4M scalar, 750k conservative index, 500k output vertex and 1,024 selected face-list item limits. Retains admitted ASCII/LE/BE triangle/line/point geometry, normals, UVs and vertex/face colors; explicit node/material/ownership, no texture discovery, URLs, blend or Gaussian inference. No process-memory or cross-renderer parity claim. |
| PLY alternate vertex attribute names | addon, PLYLoader | scoped native | Complete unambiguous scalar floating px/py/pz or posx/posy/posz, normalx/normaly/normalz, tx/ty and scalar uint8 diffuse_r/g/b fallback groups; existing names win, required position schema rejects ambiguity, selected byte colors are range checked. Ordered ordinary triangle/point/edge vertex streams; r188 fixture comparison covers valid triangle/point positions, normals, raw UV and RGB endpoints only. No arbitrary property mapping or Gaussian change. |
| PLY face-corner UV texture charts | addon, PLYLoader | partly | Native mesh PLY retains complete per-face floating texcoord lists through triangulation and seam splits, preserving smooth/authored normals and colors. Native per-vertex PLY / ordinary GLB export retains the split representation. No automatic image/multi-texture binding or general PLY property parity. |
| PLY explicit face RGB(A) | addon, PLYLoader | partly | Native ordinary mesh PLY accepts complete scalar uchar/uint8 RGB and optional same-type alpha per face, with sRGB-to-linear RGB, linear alpha, color-aware corner splits and prior UV/normal retention. Native PLY and GLB flatten to vertex colors. Compared with r188 ordered geometry and RGB endpoints only; no alpha/renderer parity, strip-color convention or Gaussian change. |
| PLY explicit edge-only connectivity | not retained by r188 PLYLoader | scoped native | Native ordinary mesh PLY reads exact scalar integer `vertex1` / `vertex2` edge-only records into `LineList`, including ordered repeated/reversed pairs and source vertex attributes. Stanford/Open3D connectivity convention; mixed face/edge files keep the legacy face result and per-edge attributes are ignored. Native ordinary GLB/OBJ can retain line topology; no PLY/STL line writer or general Open3D parity. |
| OBJ logical-line continuation | addon, OBJLoader | partly | Native OBJ readers splice backslash immediately before LF/CRLF outside comments, with exact token bytes, physical diagnostic line numbering and existing source/element limits. No MTL continuation, implicit OBJ URL loader or full Wavefront coverage. |
| OBJ/MTL diffuse map scale and offset | addon, MTLLoader | partly | Native `load_obj_with` supports complete three-component `map_Kd -s` / `-o` prefixes, correct flipped UV transform and literal caller-resolved image names; ordinary GLB export retains the supported transform. No full MTL option/OBJ material export coverage. |
| OBJ/MTL explicit emissive images | addon, MTLLoader | partly | Native `load_obj_with` accepts `map_Ke` with unadorned literal names or complete three-component `-s` / `-o` prefixes in its independent emissive slot. Existing `Ke` factor, image budgets and ordinary GLB emissive texture/UV semantics are preserved. Omitted or zero factor stays zero; no implicit OBJ URL loader, full MTL map or material-factor parity. |
| OBJ/MTL explicit RGB normal images | addon, MTLLoader | partly | Native `load_obj_with` accepts the explicit lower-case tangent-space `norm` convention with literal names or complete three-component `-s` / `-o` prefixes. Independent linear normal-slot data, default scale and UV transforms use existing native rendering and ordinary GLB paths. No scalar height/bump map, other MTL options, implicit OBJ URL loader or cross-renderer pixel parity. |
| Gaussian splats | addon, WebGPU | partly | Native `SplatCloud::parse_3dgs_ply` and Web `splats.loadPly` read bounded standard 3DGS PLY with degree 0–3 SH; explicit perspective camera projection (Web rejects mixed orthographic projection). Legacy native `parse_ply` also accepts simpler clouds. Native standalone data-only SPZ v3 decoder (degree 0–3 SH, bounded profile; not automatic format detection, browser SPZ, SPZ v4 or full visual parity). No `.splat`, `.ksplat` or Gaussian glTF extension importer. Projected PLY splats drawn on every backend |
| FBX, USD, COLLADA, 3MF, SVG, LDraw, VRML and others | addon | no | |
| PNG, JPEG, WebP, TGA, HDR, EXR | yes, some as addon | yes | `decode_image`, `decode_hdr`, `decode_exr`. Bounded TGA truecolor, grayscale and 8-bit/24-bit-palette indexed raw/RLE decode; no other indexed depths or palette alpha. |
| AVIF | yes, by the browser | no | The web package reads it through the browser with `engine.textures.load`, but not inside a glTF file |
| Export of GLB, OBJ, STL, PLY | addon | yes | Native `GlbExport`, `to_obj`, `to_stl`, `to_ply`. Native GLB can explicitly export symmetric orthographic snapshots, including signed magnifications, and rejects off-center bounds instead of silently shifting the eye. With the `assets` feature, explicit `asset_cameras` also exports the original authored camera resource set and mapped visible hierarchy, independent of one optional snapshot. Web `engine.exportGlb({ camera })` exports the visible authoring snapshot with supported geometry, material, skin/morph pose, punctual lights and optional active perspective or symmetric orthographic camera. Imported clips are omitted by default; the asset-capable entry can explicitly preserve retained ordinary TRS/morph-weight clips via `animations:true`, within documented limits. No lossless source-container conversion, live mixer/playback state or arbitrary animation rebasing. |
| Export of USDZ, EXR, KTX2, Draco | addon | no | |

## Backends

| Feature | three.js | Tria.rs | Tria API and limits |
|---|---|---|---|
| WebGPU, WebGL2 | yes | yes | `GpuRenderer` of `@tria-rs/web/gpu`, `Presenter` in `tria-wgpu` |
| Vulkan, Metal, DirectX 12 without a browser | no | yes | `tria_wgpu::Renderer` |
| Drawing without a GPU | no | yes | `SoftwareFramebuffer`, native and in WebAssembly |
| Indirect draws, occlusion queries, render bundles | yes, WebGPU | no | Culling happens on the CPU |
| HTML and SVG renderers | addon | no | `engine.camera.toScreen` gives the place for an HTML label |

[Math](NUMERICAL_VALIDATION.md) and [speed](THREEJS_V1_BENCHMARK_REPORT.md) were compared for older versions.
