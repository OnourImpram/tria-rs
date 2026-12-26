# Checked compatible mesh merge

Use `tria_geometry::merge_meshes_compatible(&[&a, &b], max_vertices, max_indices)` to create one owned mesh from already-compatible unskinned geometry. This is useful for combining pieces that share an object-space coordinate system and morph target layout. It does not replace `merge_meshes`: the existing merge retains its documented missing-color/UV defaults and mixed-stream policies, and still rejects morph targets.

The checked merge:

- Retains every original vertex, including unused vertices, in input order. It preserves every primitive index occurrence and adds the correct cumulative vertex offset. Triangle, line and point lists are supported when all inputs use the same topology.
- Copies represented positions, normals, primary sampling UVs, optional tangents, secondary UVs, inactive authored UV0 and colors without normalization, rounding, welding or defaults. Optional stream presence must agree, even for empty meshes.
- Requires the same morph target count, order, names and nonempty position/normal/tangent delta stream presence across all inputs. It concatenates the deltas without transforming them, and retains empty named targets. A present nonempty all-zero stream is not an absent stream.
- Rejects every mesh with any joint or weight stream, including empty or unpaired streams: the merge API has no information about palette ownership.
- Validates geometry, schema and checked aggregate counts before output copying. Empty input slices or incompatible schemas return `MeshError::InvalidPrimitive`, excessive vertex counts return `TooManyVertices`, and excessive index counts return `InvalidIndexCount`. A vertex count beyond the u32 range is rejected independently of the caller's limit. These are count limits, not a byte or total-process allocation guarantee.
- Rebuilds bounds, cached morph extents and constant-alpha metadata through the normal validated mesh construction paths. The original meshes remain unchanged, including on rejection.

The operation has no scene, material, skeleton, animation binding, coordinate conversion or renderer side effect. The caller supplies compatible coordinates and morph animation meaning and can bind the returned mesh to a suitable draw. Attribute compatibility alone does not establish that two independently authored morph target names describe the same animation.


## Web static resource bridge

Both `@tria-rs/web` entries expose
`engine.geometries.mergeCompatible(ids, maxVertices, maxIndices)` for geometry
IDs from the current engine. The input is a genuine Uint32Array or an array of
IDs; it is snapshotted in order. The returned geometry is independently owned
and initially unattached. Both the native mesh-only utility and the Web bridge reject joint/weight
streams. The Web bridge also rejects all morph targets because it does not
copy model animation bindings. It requires a single existing normal-update
policy across inputs, in addition to compatible topology and optional stream
presence. Every represented stored stream, including hidden authored UV0, is
retained; repeated IDs and unused vertices are preserved. Neither original
nodes nor shared resources are rebound or mutated.

The required vertex and index limits are unsigned 32-bit counts. Before output
copying, the bridge checks aggregate counts and the actual stored static
vertex/index/optional-stream payload against a 64 MiB cap. The ID list has a
separate 64 MiB cap; temporary transport and other process memory are
additional. This is a local geometry resource operation, not a world-space,
posed, material-grouping or rendering-performance claim.

The R62 native fixture checks all shared indexed streams against the independent, pinned official Three.js r188 `BufferGeometryUtils.mergeGeometries` reference. Native-specific target names, empty targets, raw topologies, metadata/budgets and skin exclusions are verified separately. The CPU witness compares independently assembled geometry and two original draws over four poses, full color/depth buffers, tight bounds and picking. This is a scoped common-data comparison, not a general Three.js utility or cross-backend equivalence claim.
