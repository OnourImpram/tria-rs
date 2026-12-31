use tria_math::Vec3;

use crate::Aabb;

/// Primitive assembly topology of a [`MeshData`] index buffer.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, Hash)]
pub enum Topology {
    /// Indexed triangles (3 indices per primitive).
    #[default]
    TriangleList,
    /// Indexed line segments (2 indices per primitive).
    LineList,
    /// Indexed points (1 index per primitive).
    PointList,
}

/// Per-vertex morph target attribute deltas for a [`MeshData`].
///
/// Each non-empty delta stream must match the owning mesh's vertex count and
/// contain only finite floating-point values.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct MorphTarget {
    /// Optional target name (for example from glTF `extras.targetNames`).
    pub name: Option<String>,
    /// Object-space position deltas (`[dx, dy, dz]`).
    pub position_deltas: Vec<[f32; 3]>,
    /// Object-space normal deltas (`[dx, dy, dz]`).
    pub normal_deltas: Vec<[f32; 3]>,
    /// Object-space tangent deltas (`[dx, dy, dz]`).
    pub tangent_deltas: Vec<[f32; 3]>,
}

impl MorphTarget {
    /// Validates that every non-empty delta stream matches `vertex_count` and is finite.
    pub fn validate(&self, vertex_count: usize) -> Result<(), MeshError> {
        for stream in [
            &self.position_deltas,
            &self.normal_deltas,
            &self.tangent_deltas,
        ] {
            if !stream.is_empty() && stream.len() != vertex_count {
                return Err(MeshError::AttributeLengthMismatch);
            }
            if stream
                .iter()
                .any(|delta| !delta.iter().all(|v| v.is_finite()))
            {
                return Err(MeshError::InvalidMorphTarget);
            }
        }
        Ok(())
    }
}

/// Interleaved CPU vertex attributes.
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct Vertex {
    /// Object-space position.
    pub position: Vec3,
    /// Object-space normal; zero is allowed for degenerate or unlit geometry.
    pub normal: Vec3,
    /// Texture coordinates.
    pub uv: [f32; 2],
}

/// Validated indexed mesh supporting triangles, lines, points, optional
/// secondary vertex streams, skinning weights, and morph targets.
#[derive(Clone, Debug, PartialEq)]
pub struct MeshData {
    vertices: Vec<Vertex>,
    indices: Vec<u32>,
    bounds: Option<Aabb>,
    topology: Topology,
    tangents: Option<Vec<[f32; 4]>>,
    uv1: Option<Vec<[f32; 2]>>,
    // Authored UV0 retained when the primary sampling coordinates are UV1.
    source_uv0: Option<Vec<[f32; 2]>>,
    colors: Option<Vec<[f32; 4]>>,
    // Absent COLOR_0 defaults to white; otherwise all alpha bits must agree.
    // Cache this at ingestion so GPU mask preparation need not scan vertices.
    constant_vertex_alpha: bool,
    joints: Option<Vec<[u16; 4]>>,
    weights: Option<Vec<[f32; 4]>>,
    // Sorted unique raw indices of actual nonzero normalized influences;
    // no per-frame scan of vertices is needed for transparent pose sorting.
    active_skin_joints: Vec<u16>,
    morph_targets: Vec<MorphTarget>,
    // Smallest and largest position delta per target, so posed bounds cost no vertex scan.
    morph_extents: Vec<[Vec3; 2]>,
    // True when every vertex carries skin weight, so no vertex stays in the rest pose.
    fully_weighted: bool,
}

/// Mesh construction error.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MeshError {
    /// Index count is not divisible by three for a triangle list.
    NonTriangularIndexCount,
    /// Index count is incompatible with the requested primitive topology.
    InvalidIndexCount,
    /// An index references a missing vertex.
    IndexOutOfBounds,
    /// A position, normal, texture coordinate, or optional vertex attribute is non-finite.
    NonFiniteVertex,
    /// An optional vertex stream or morph delta length does not match the vertex count.
    AttributeLengthMismatch,
    /// A skin weight is negative or the per-vertex total overflows f32.
    InvalidSkinWeights,
    /// A morph target contains non-finite deltas.
    InvalidMorphTarget,
    /// Primitive dimensions or tessellation parameters are invalid.
    InvalidPrimitive,
    /// The requested procedural mesh exceeds the vertex budget.
    TooManyVertices,
}

impl std::fmt::Display for MeshError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::NonTriangularIndexCount => "triangle index count must be divisible by three",
            Self::InvalidIndexCount => "index count is incompatible with mesh topology",
            Self::IndexOutOfBounds => "mesh index out of bounds",
            Self::NonFiniteVertex => "non-finite vertex attribute",
            Self::AttributeLengthMismatch => {
                "optional vertex stream length does not match vertex count"
            }
            Self::InvalidSkinWeights => "skin weights must be nonnegative with a finite total",
            Self::InvalidMorphTarget => "non-finite morph target delta",
            Self::InvalidPrimitive => "invalid primitive dimensions or tessellation",
            Self::TooManyVertices => "procedural mesh exceeds vertex budget",
        })
    }
}

impl std::error::Error for MeshError {}

// Error-free TwoSum for finite represented f64 area terms. Their magnitudes
// and any feasible indexed incident sum fit well within the f64 exponent range.
fn area_two_sum(a: f64, b: f64) -> (f64, f64) {
    let sum = a + b;
    let b_virtual = sum - a;
    let error = (a - (sum - b_virtual)) + (b - b_virtual);
    (sum, error)
}

#[derive(Default)]
struct AreaNormalResidual {
    high: [f64; 3],
    low: [f64; 3],
    uncertain: bool,
}

impl AreaNormalResidual {
    fn add(&mut self, cross: [f64; 3]) {
        if self.uncertain {
            return;
        }
        for ((high, low), addition) in self.high.iter_mut().zip(&mut self.low).zip(cross) {
            let (sum, error) = area_two_sum(*high, addition);
            let (residual, secondary) = area_two_sum(*low, error);
            // Recover only if every addition to the low word was exact.
            // Otherwise an omitted secondary residual can invent a normal
            // even when the incident area is truly zero.
            if !sum.is_finite() || !residual.is_finite() || secondary != 0.0 {
                self.uncertain = true;
                return;
            }
            *high = sum;
            *low = residual;
        }
    }
}

// Shared with the positions-only constructor: one double-precision cross
// accumulation per represented index occurrence, in original triangle order.
fn accumulated_area_normals(
    vertex_count: usize,
    indices: &[u32],
    position: impl Fn(usize) -> Vec3,
) -> Vec<[f64; 3]> {
    let face_cross = |tri: &[u32; 3]| {
        let p = |i: usize| position(tri[i] as usize).to_array().map(f64::from);
        let [a, b, c] = [p(0), p(1), p(2)];
        let ab: [f64; 3] = core::array::from_fn(|i| b[i] - a[i]);
        let ac: [f64; 3] = core::array::from_fn(|i| c[i] - a[i]);
        [
            ab[1] * ac[2] - ab[2] * ac[1],
            ab[2] * ac[0] - ab[0] * ac[2],
            ab[0] * ac[1] - ab[1] * ac[0],
        ]
    };
    let mut normals = vec![[0.0_f64; 3]; vertex_count];
    for tri in indices.as_chunks::<3>().0 {
        let cross = face_cross(tri);
        for &index in tri {
            for (component, addition) in normals[index as usize].iter_mut().zip(cross) {
                *component += addition;
            }
        }
    }

    // Keep every nonzero ordinary result and its operation order. Only
    // zero-sum vertices with a nonzero incident face need sparse recovery
    // storage; unused vertices and zero-area-only fans never allocate it.
    if !normals.contains(&[0.0; 3]) {
        return normals;
    }
    let mut recovery = std::collections::BTreeMap::<usize, AreaNormalResidual>::new();
    for tri in indices.as_chunks::<3>().0 {
        if tri.iter().all(|&index| normals[index as usize] != [0.0; 3]) {
            continue;
        }
        let cross = face_cross(tri);
        if cross == [0.0; 3] {
            continue;
        }
        for &index in tri {
            let index = index as usize;
            if normals[index] == [0.0; 3] {
                recovery.entry(index).or_default().add(cross);
            }
        }
    }
    for (index, residual) in recovery {
        // A zero high word and an exact low-word sum certify a nonzero
        // represented incident area, not arbitrary exact-real face crosses.
        if !residual.uncertain
            && residual.high == [0.0; 3]
            && normalized_area_normal(residual.low).is_some_and(Vec3::is_finite)
        {
            normals[index] = residual.low;
        }
    }
    normals
}

fn normalized_area_normal([x, y, z]: [f64; 3]) -> Option<Vec3> {
    let length = (x * x + y * y + z * z).sqrt();
    if length > 0.0 {
        Some(Vec3::new(
            (x / length) as f32,
            (y / length) as f32,
            (z / length) as f32,
        ))
    } else {
        None
    }
}

fn validate_indices(
    vertex_count: usize,
    indices: &[u32],
    topology: Topology,
) -> Result<(), MeshError> {
    match topology {
        Topology::TriangleList => {
            if !indices.as_chunks::<3>().1.is_empty() {
                return Err(MeshError::NonTriangularIndexCount);
            }
        }
        Topology::LineList => {
            if !indices.as_chunks::<2>().1.is_empty() {
                return Err(MeshError::InvalidIndexCount);
            }
        }
        Topology::PointList => {}
    }
    if indices.iter().any(|index| *index as usize >= vertex_count) {
        return Err(MeshError::IndexOutOfBounds);
    }
    Ok(())
}

fn validate_f32_stream<const N: usize>(
    vertex_count: usize,
    stream: &[[f32; N]],
) -> Result<(), MeshError> {
    if stream.len() != vertex_count {
        return Err(MeshError::AttributeLengthMismatch);
    }
    if stream
        .iter()
        .any(|item| !item.iter().all(|v| v.is_finite()))
    {
        return Err(MeshError::NonFiniteVertex);
    }
    Ok(())
}

// The renderers normalize each positive weight total in f32, and posed
// bounds rely on convex blending. Keep the existing malformed-stream and
// nonfinite-component errors, then check the full weight-domain contract.
// Return whether no vertex uses the existing zero/tiny-weight rest fallback.
fn validate_skin_weights(vertex_count: usize, weights: &[[f32; 4]]) -> Result<bool, MeshError> {
    validate_f32_stream(vertex_count, weights)?;
    let mut fully_weighted = true;
    for w in weights {
        let total: f32 = w.iter().sum();
        if w.iter().any(|&v| v < 0.0) || !total.is_finite() {
            return Err(MeshError::InvalidSkinWeights);
        }
        fully_weighted &= total > 1e-5;
    }
    Ok(fully_weighted)
}

// Bounded by the u16 index domain, not the vertex count. A temporary
// 8 KiB bitset deduplicates indices without a per-influence allocation or
// sort; only the sorted unique indices remain on the mesh.
fn collect_active_skin_joints(
    joints: Option<&[[u16; 4]]>,
    weights: Option<&[[f32; 4]]>,
) -> Vec<u16> {
    let (Some(joints), Some(weights)) = (joints, weights) else {
        return Vec::new();
    };
    let mut bits = [0_u64; 1024];
    for (ids, w) in joints.iter().zip(weights) {
        let total: f32 = w.iter().sum();
        if total <= 1e-5 {
            continue;
        }
        for (&joint, &weight) in ids.iter().zip(w) {
            // Match the direct renderers: an underflowed normalized slot,
            // as well as a zero slot, cannot transform a vertex.
            if weight > 0.0 && weight / total > 0.0 {
                let index = usize::from(joint);
                bits[index / 64] |= 1_u64 << (index % 64);
            }
        }
    }
    let mut result = Vec::new();
    for (i, mut word) in bits.into_iter().enumerate() {
        while word != 0 {
            result.push((i * 64 + word.trailing_zeros() as usize) as u16);
            word &= word - 1;
        }
    }
    result
}

impl MeshData {
    /// Builds a triangle mesh preserving all supplied normals and texture coordinates.
    /// Empty meshes are valid. Every attribute must be finite, even on unreferenced vertices.
    pub fn from_vertices(vertices: Vec<Vertex>, indices: Vec<u32>) -> Result<Self, MeshError> {
        Self::from_vertices_with_topology(vertices, indices, Topology::TriangleList)
    }

    /// Builds an indexed mesh with an explicit primitive [`Topology`].
    pub fn from_vertices_with_topology(
        vertices: Vec<Vertex>,
        indices: Vec<u32>,
        topology: Topology,
    ) -> Result<Self, MeshError> {
        validate_indices(vertices.len(), &indices, topology)?;
        let mut min = Vec3::ONE * f32::INFINITY;
        let mut max = Vec3::ONE * f32::NEG_INFINITY;
        for vertex in &vertices {
            if !vertex.position.is_finite()
                || !vertex.normal.is_finite()
                || !vertex.uv.iter().all(|uv| uv.is_finite())
            {
                return Err(MeshError::NonFiniteVertex);
            }
            min = min.min(vertex.position);
            max = max.max(vertex.position);
        }
        Ok(Self {
            vertices,
            indices,
            bounds: Aabb::new(min, max),
            topology,
            tangents: None,
            uv1: None,
            source_uv0: None,
            colors: None,
            constant_vertex_alpha: true,
            joints: None,
            weights: None,
            active_skin_joints: Vec::new(),
            morph_targets: Vec::new(),
            morph_extents: Vec::new(),
            fully_weighted: false,
        })
    }

    /// Builds an indexed line-segment mesh (`Topology::LineList`).
    pub fn from_lines(vertices: Vec<Vertex>, indices: Vec<u32>) -> Result<Self, MeshError> {
        Self::from_vertices_with_topology(vertices, indices, Topology::LineList)
    }

    /// Builds an indexed point-cloud mesh (`Topology::PointList`).
    pub fn from_points(vertices: Vec<Vertex>, indices: Vec<u32>) -> Result<Self, MeshError> {
        Self::from_vertices_with_topology(vertices, indices, Topology::PointList)
    }

    /// Generates area-weighted normals in double precision, preserving small triangles.
    /// Recovers certified nonzero represented incident residuals from otherwise zero sums.
    /// Vertices without a usable normal receive zero, as do the initial UVs.
    pub fn from_positions(positions: Vec<Vec3>, indices: Vec<u32>) -> Result<Self, MeshError> {
        validate_indices(positions.len(), &indices, Topology::TriangleList)?;
        let normals = accumulated_area_normals(positions.len(), &indices, |i| positions[i]);
        let vertices = positions
            .into_iter()
            .zip(normals)
            .map(|(position, n)| {
                let normal = normalized_area_normal(n).unwrap_or(Vec3::ZERO);
                Vertex {
                    position,
                    normal,
                    uv: [0.0, 0.0],
                }
            })
            .collect();
        Self::from_vertices(vertices, indices)
    }

    /// Returns an owned mesh with area-weighted base normals recomputed from
    /// its represented indexed triangle geometry in double precision.
    /// An otherwise zero sum may recover a certified nonzero residual of the
    /// represented face crosses; ordinary nonzero results are unchanged.
    ///
    /// Existing vertex/index order, positions, sampling and authored UVs,
    /// colors, skin data, bounds, and position-only or empty morph targets
    /// are retained. Vertices without a usable accumulated normal keep their
    /// authored normal, including its floating-point bits. This does not weld
    /// vertices or change seams; expand corners first for independent faces.
    ///
    /// Returns [`MeshError::InvalidIndexCount`] for non-triangle topology and
    /// [`MeshError::InvalidPrimitive`] if tangents or nonempty normal/tangent
    /// morph streams are present. Those dependent attributes must be rebuilt
    /// separately. This operates on base geometry, not a deformed pose.
    /// The source mesh is never modified.
    pub fn recomputed_smooth_normals(&self) -> Result<Self, MeshError> {
        if self.topology != Topology::TriangleList {
            return Err(MeshError::InvalidIndexCount);
        }
        if self.tangents.is_some()
            || self
                .morph_targets
                .iter()
                .any(|target| !target.normal_deltas.is_empty() || !target.tangent_deltas.is_empty())
        {
            return Err(MeshError::InvalidPrimitive);
        }
        self.validate()?;
        let normals = accumulated_area_normals(self.vertices.len(), &self.indices, |i| {
            self.vertices[i].position
        });
        let mut rebuilt = self.clone();
        for (vertex, n) in rebuilt.vertices.iter_mut().zip(normals) {
            if let Some(normal) = normalized_area_normal(n) {
                vertex.normal = normal;
            }
        }
        Ok(rebuilt)
    }

    /// Attaches per-vertex tangents (`[tx, ty, tz, handedness]`) after validating length and finiteness.
    pub fn with_tangents(mut self, tangents: Vec<[f32; 4]>) -> Result<Self, MeshError> {
        self.set_tangents(Some(tangents))?;
        Ok(self)
    }

    /// Sets or clears per-vertex tangents (`[tx, ty, tz, handedness]`).
    pub fn set_tangents(&mut self, tangents: Option<Vec<[f32; 4]>>) -> Result<(), MeshError> {
        if let Some(ref stream) = tangents {
            validate_f32_stream(self.vertices.len(), stream)?;
        }
        self.tangents = tangents;
        Ok(())
    }

    /// Sets a nonempty contiguous range of stored primary sampling coordinates.
    ///
    /// Validates the full range and all values before editing. Other represented
    /// attributes and bounds are unchanged, including authored UV1 and the
    /// complementary source UV0. Finite UV pairs are not clamped. Tangents
    /// are not recomputed.
    pub fn set_primary_uvs_range(
        &mut self,
        first_vertex: usize,
        uvs: &[[f32; 2]],
    ) -> Result<(), MeshError> {
        let end = first_vertex
            .checked_add(uvs.len())
            .filter(|&end| end <= self.vertices.len())
            .ok_or(MeshError::AttributeLengthMismatch)?;
        if uvs.is_empty() {
            return Err(MeshError::AttributeLengthMismatch);
        }
        if uvs.iter().flatten().any(|v| !v.is_finite()) {
            return Err(MeshError::NonFiniteVertex);
        }
        for (vertex, &uv) in self.vertices[first_vertex..end].iter_mut().zip(uvs) {
            vertex.uv = uv;
        }
        Ok(())
    }

    /// Attaches secondary texture coordinates (`TEXCOORD_1`) after validating length and finiteness.
    pub fn with_uv1(mut self, uv1: Vec<[f32; 2]>) -> Result<Self, MeshError> {
        self.set_uv1(Some(uv1))?;
        Ok(self)
    }

    /// Sets or clears secondary texture coordinates (`TEXCOORD_1`).
    pub fn set_uv1(&mut self, uv1: Option<Vec<[f32; 2]>>) -> Result<(), MeshError> {
        if let Some(ref stream) = uv1 {
            validate_f32_stream(self.vertices.len(), stream)?;
        }
        self.uv1 = uv1;
        Ok(())
    }

    /// Retains the source's UV0 when [`Vertex::uv`] contains UV1 for sampling.
    /// Does not change primary rendering coordinates or the stored UV1 stream.
    /// Exporters recover both authored sets; supported secondary PBR slots can
    /// use this complementary stream.
    pub fn set_source_uv0(&mut self, uv0: Option<Vec<[f32; 2]>>) -> Result<(), MeshError> {
        if let Some(ref stream) = uv0 {
            validate_f32_stream(self.vertices.len(), stream)?;
        }
        self.source_uv0 = uv0;
        Ok(())
    }

    /// Attaches per-vertex linear RGBA colors (`COLOR_0`) after validating length and finiteness.
    pub fn with_colors(mut self, colors: Vec<[f32; 4]>) -> Result<Self, MeshError> {
        self.set_colors(Some(colors))?;
        Ok(self)
    }

    /// Sets or clears per-vertex linear RGBA colors (`COLOR_0`).
    pub fn set_colors(&mut self, colors: Option<Vec<[f32; 4]>>) -> Result<(), MeshError> {
        if let Some(ref stream) = colors {
            validate_f32_stream(self.vertices.len(), stream)?;
        }
        let constant_vertex_alpha = colors.as_deref().is_none_or(|stream| {
            stream.first().is_none_or(|first| {
                let alpha = first[3].to_bits();
                stream.iter().all(|c| c[3].to_bits() == alpha)
            })
        });
        self.colors = colors;
        self.constant_vertex_alpha = constant_vertex_alpha;
        Ok(())
    }

    /// Attaches paired GPU skinning streams (`JOINTS_0` and `WEIGHTS_0`) atomically.
    pub fn with_skinning(
        mut self,
        joints: Vec<[u16; 4]>,
        weights: Vec<[f32; 4]>,
    ) -> Result<Self, MeshError> {
        if joints.len() != self.vertices.len() {
            return Err(MeshError::AttributeLengthMismatch);
        }
        self.joints = Some(joints);
        self.set_weights(Some(weights))?;
        Ok(self)
    }

    /// Sets or clears per-vertex joint indices (`JOINTS_0`), refreshing the
    /// active joint cache for the existing weight stream.
    pub fn set_joints(&mut self, joints: Option<Vec<[u16; 4]>>) -> Result<(), MeshError> {
        if let Some(ref stream) = joints
            && stream.len() != self.vertices.len()
        {
            return Err(MeshError::AttributeLengthMismatch);
        }
        let active = collect_active_skin_joints(joints.as_deref(), self.weights.as_deref());
        self.joints = joints;
        self.active_skin_joints = active;
        Ok(())
    }

    /// Sets or clears per-vertex skin weights (`WEIGHTS_0`).
    ///
    /// Components must be finite and nonnegative, with a finite f32 total.
    /// Positive totals are normalized at deformation time; zero and totals
    /// at or below 1e-5 retain the renderer's rest-vertex fallback. Invalid
    /// input leaves the previous weight stream, cached active joints, and
    /// bounds flag intact.
    pub fn set_weights(&mut self, weights: Option<Vec<[f32; 4]>>) -> Result<(), MeshError> {
        let fully_weighted = match &weights {
            Some(stream) => validate_skin_weights(self.vertices.len(), stream)?,
            None => false,
        };
        let active = collect_active_skin_joints(self.joints.as_deref(), weights.as_deref());
        self.fully_weighted = fully_weighted;
        self.weights = weights;
        self.active_skin_joints = active;
        Ok(())
    }

    /// Attaches validated per-vertex morph targets.
    pub fn with_morph_targets(
        mut self,
        morph_targets: Vec<MorphTarget>,
    ) -> Result<Self, MeshError> {
        self.set_morph_targets(morph_targets)?;
        Ok(self)
    }

    /// Replaces per-vertex morph targets after validating every target stream.
    pub fn set_morph_targets(&mut self, morph_targets: Vec<MorphTarget>) -> Result<(), MeshError> {
        for target in &morph_targets {
            target.validate(self.vertices.len())?;
        }
        self.morph_extents = morph_targets
            .iter()
            .map(|target| {
                target
                    .position_deltas
                    .iter()
                    .map(|&[x, y, z]| Vec3::new(x, y, z))
                    .fold(None, |range: Option<[Vec3; 2]>, d| {
                        Some(range.map_or([d, d], |[lo, hi]| [lo.min(d), hi.max(d)]))
                    })
                    .unwrap_or([Vec3::ZERO; 2])
            })
            .collect();
        self.morph_targets = morph_targets;
        Ok(())
    }

    /// Re-validates all indices, base attributes, optional streams, and morph targets.
    pub fn validate(&self) -> Result<(), MeshError> {
        validate_indices(self.vertices.len(), &self.indices, self.topology)?;
        for vertex in &self.vertices {
            if !vertex.position.is_finite()
                || !vertex.normal.is_finite()
                || !vertex.uv.iter().all(|uv| uv.is_finite())
            {
                return Err(MeshError::NonFiniteVertex);
            }
        }
        if let Some(ref tangents) = self.tangents {
            validate_f32_stream(self.vertices.len(), tangents)?;
        }
        if let Some(ref uv1) = self.uv1 {
            validate_f32_stream(self.vertices.len(), uv1)?;
        }
        if let Some(ref uv0) = self.source_uv0 {
            validate_f32_stream(self.vertices.len(), uv0)?;
        }
        if let Some(ref colors) = self.colors {
            validate_f32_stream(self.vertices.len(), colors)?;
        }
        if let Some(ref joints) = self.joints
            && joints.len() != self.vertices.len()
        {
            return Err(MeshError::AttributeLengthMismatch);
        }
        if let Some(ref weights) = self.weights {
            validate_skin_weights(self.vertices.len(), weights)?;
        }
        for target in &self.morph_targets {
            target.validate(self.vertices.len())?;
        }
        Ok(())
    }

    /// Primitive assembly topology.
    #[must_use]
    pub const fn topology(&self) -> Topology {
        self.topology
    }

    /// Vertex attributes.
    #[must_use]
    pub fn vertices(&self) -> &[Vertex] {
        &self.vertices
    }

    /// Primitive indices.
    #[must_use]
    pub fn indices(&self) -> &[u32] {
        &self.indices
    }

    /// Optional per-vertex tangents (`[tx, ty, tz, handedness]`).
    #[must_use]
    pub fn tangents(&self) -> Option<&[[f32; 4]]> {
        self.tangents.as_deref()
    }

    /// Optional secondary UV coordinates (`TEXCOORD_1`).
    #[must_use]
    pub fn uv1(&self) -> Option<&[[f32; 2]]> {
        self.uv1.as_deref()
    }

    /// Original UV0 coordinates, when [`Vertex::uv`] instead samples UV1.
    #[must_use]
    pub fn source_uv0(&self) -> Option<&[[f32; 2]]> {
        self.source_uv0.as_deref()
    }

    /// The complementary stream to the primary coordinates in [`Vertex::uv`].
    /// When the source retained UV0 alongside a primary UV1, return that UV0;
    /// otherwise return the stored UV1. No missing coordinates are synthesized.
    #[doc(hidden)]
    #[must_use]
    pub fn secondary_sampling_uv(&self) -> Option<&[[f32; 2]]> {
        self.source_uv0().or(self.uv1())
    }

    /// Optional per-vertex linear RGBA colors (`COLOR_0`).
    #[must_use]
    pub fn colors(&self) -> Option<&[[f32; 4]]> {
        self.colors.as_deref()
    }

    /// True for the absent color stream (opaque white default), or when all
    /// authored vertex alpha components are bit-identical. RGB may vary.
    /// Cached with the validated color stream; suitable for an exact constant
    /// mask threshold without per-frame vertex scans or interpolation drift.
    #[must_use]
    pub const fn has_constant_vertex_alpha(&self) -> bool {
        self.constant_vertex_alpha
    }

    /// Optional per-vertex skinning joint indices (`JOINTS_0`).
    #[must_use]
    pub fn joints(&self) -> Option<&[[u16; 4]]> {
        self.joints.as_deref()
    }

    /// Optional per-vertex skinning weights (`WEIGHTS_0`).
    #[must_use]
    pub fn weights(&self) -> Option<&[[f32; 4]]> {
        self.weights.as_deref()
    }

    /// Sorted unique raw joint indices referenced by positive normalized
    /// weights on vertices whose totals exceed the direct renderer's 1e-5
    /// rest fallback threshold. Empty if no vertex is actually skinned.
    /// The palette-specific index clamp is applied by the renderer.
    #[must_use]
    pub fn active_skin_joints(&self) -> &[u16] {
        &self.active_skin_joints
    }

    /// True when every vertex has a total above the direct renderer's
    /// 1e-5 rest fallback threshold.
    #[must_use]
    pub const fn is_fully_weighted(&self) -> bool {
        self.fully_weighted
    }

    /// Optional per-vertex morph targets.
    #[must_use]
    pub fn morph_targets(&self) -> &[MorphTarget] {
        &self.morph_targets
    }

    /// Bounds, or `None` for an empty mesh.
    #[must_use]
    pub const fn bounds(&self) -> Option<Aabb> {
        self.bounds
    }

    /// Conservative bounds with morph targets blended by `weights`.
    ///
    /// Every blended vertex lies inside the result. Weights beyond the last
    /// target are ignored. Returns `None` for an empty mesh or when a weight
    /// is so large that the bounds overflow.
    #[must_use]
    pub fn morphed_bounds(&self, weights: &[f32]) -> Option<Aabb> {
        let rest = self.bounds?;
        let (mut min, mut max) = (rest.min(), rest.max());
        for (&weight, &[lo, hi]) in weights.iter().zip(&self.morph_extents) {
            if weight != 0.0 {
                let (a, b) = (lo * weight, hi * weight);
                min += a.min(b);
                max += a.max(b);
            }
        }
        Aabb::new(min, max)
    }

    /// Primitive count according to [`Self::topology`].
    #[must_use]
    pub fn primitive_count(&self) -> usize {
        match self.topology {
            Topology::TriangleList => self.indices.len() / 3,
            Topology::LineList => self.indices.len() / 2,
            Topology::PointList => self.indices.len(),
        }
    }

    /// Triangle count (`0` for non-triangle topologies).
    #[must_use]
    pub fn triangle_count(&self) -> usize {
        match self.topology {
            Topology::TriangleList => self.indices.len() / 3,
            Topology::LineList | Topology::PointList => 0,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{MeshData, MeshError, MorphTarget, Topology, Vertex};
    use tria_math::Vec3;

    #[test]
    fn revalidation_checks_skinning_weight_domain() {
        let mut mesh = MeshData::plane(1., 1.).unwrap();
        let count = mesh.vertices().len();
        for weights in [[2., -1., 0., 0.], [f32::MAX, f32::MAX, 0., 0.]] {
            // Bypass the setter to exercise revalidation independently.
            mesh.weights = Some(vec![weights; count]);
            assert_eq!(mesh.validate(), Err(MeshError::InvalidSkinWeights));
        }
    }

    #[test]
    fn triangle_generates_normal_and_bounds() {
        let mesh =
            MeshData::from_positions(vec![Vec3::ZERO, Vec3::X, Vec3::Y], vec![0, 1, 2]).unwrap();

        assert_eq!(mesh.topology(), Topology::TriangleList);
        assert_eq!(mesh.triangle_count(), 1);
        assert_eq!(mesh.primitive_count(), 1);
        assert_eq!(mesh.vertices()[0].normal, Vec3::Z);
        assert_eq!(mesh.bounds().unwrap().max(), Vec3::new(1.0, 1.0, 0.0));
    }

    #[test]
    fn rejects_invalid_indices() {
        assert_eq!(
            MeshData::from_positions(vec![Vec3::ZERO], vec![0, 1]),
            Err(MeshError::NonTriangularIndexCount)
        );
        assert_eq!(
            MeshData::from_positions(vec![Vec3::ZERO], vec![0, 2, 0]),
            Err(MeshError::IndexOutOfBounds)
        );
    }

    #[test]
    fn line_and_point_topologies_validate_correctly() {
        let verts = vec![
            Vertex {
                position: Vec3::ZERO,
                normal: Vec3::Y,
                uv: [0.0, 0.0],
            },
            Vertex {
                position: Vec3::X,
                normal: Vec3::Y,
                uv: [1.0, 0.0],
            },
        ];
        let lines = MeshData::from_lines(verts.clone(), vec![0, 1]).unwrap();
        assert_eq!(lines.topology(), Topology::LineList);
        assert_eq!(lines.primitive_count(), 1);
        assert_eq!(lines.triangle_count(), 0);
        assert_eq!(
            MeshData::from_lines(verts.clone(), vec![0]),
            Err(MeshError::InvalidIndexCount)
        );

        let pts = MeshData::from_points(verts, vec![0, 1]).unwrap();
        assert_eq!(pts.topology(), Topology::PointList);
        assert_eq!(pts.primitive_count(), 2);
        assert_eq!(pts.triangle_count(), 0);
    }

    #[test]
    fn optional_vertex_streams_and_morph_targets_validate() {
        let mesh = MeshData::from_positions(vec![Vec3::ZERO, Vec3::X, Vec3::Y], vec![0, 1, 2])
            .unwrap()
            .with_tangents(vec![[1.0, 0.0, 0.0, 1.0]; 3])
            .unwrap()
            .with_uv1(vec![[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
            .unwrap()
            .with_colors(vec![[1.0, 1.0, 1.0, 1.0]; 3])
            .unwrap()
            .with_skinning(vec![[0, 0, 0, 0]; 3], vec![[1.0, 0.0, 0.0, 0.0]; 3])
            .unwrap()
            .with_morph_targets(vec![MorphTarget {
                name: Some("smile".into()),
                position_deltas: vec![[0.0, 0.1, 0.0]; 3],
                normal_deltas: Vec::new(),
                tangent_deltas: Vec::new(),
            }])
            .unwrap();

        mesh.validate().unwrap();
        assert_eq!(mesh.tangents().unwrap().len(), 3);
        assert_eq!(mesh.uv1().unwrap().len(), 3);
        assert_eq!(mesh.colors().unwrap().len(), 3);
        assert_eq!(mesh.joints().unwrap().len(), 3);
        assert_eq!(mesh.weights().unwrap().len(), 3);
        assert_eq!(mesh.morph_targets().len(), 1);

        let bad_len = MeshData::from_positions(vec![Vec3::ZERO, Vec3::X, Vec3::Y], vec![0, 1, 2])
            .unwrap()
            .with_uv1(vec![[0.0, 0.0]]);
        assert_eq!(bad_len, Err(MeshError::AttributeLengthMismatch));

        let bad_morph = MeshData::from_positions(vec![Vec3::ZERO, Vec3::X, Vec3::Y], vec![0, 1, 2])
            .unwrap()
            .with_morph_targets(vec![MorphTarget {
                name: None,
                position_deltas: vec![[f32::NAN, 0.0, 0.0]; 3],
                normal_deltas: Vec::new(),
                tangent_deltas: Vec::new(),
            }]);
        assert_eq!(bad_morph, Err(MeshError::InvalidMorphTarget));
    }
}
