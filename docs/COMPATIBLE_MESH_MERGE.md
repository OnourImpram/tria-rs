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

The R62 native fixture checks all shared indexed streams against the independent, pinned official Three.js r188 `BufferGeometryUtils.mergeGeometries` reference. Native-specific target names, empty targets, raw topologies, metadata/budgets and skin exclusions are verified separately. The CPU witness compares independently assembled geometry and two original draws over four poses, full color/depth buffers, tight bounds and picking. This is a scoped common-data comparison, not a general Three.js utility or cross-backend equivalence claim.
