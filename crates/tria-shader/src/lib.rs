//! Zero-dependency, type-safe WGSL shader graph compiler for Tria.rs.
//!
//! `tria-shader` provides a Rust-native alternative to Three.js TSL: users build
//! strongly-typed material graphs whose nodes are topologically sorted, dead-code
//! eliminated, and compiled into standalone WGSL shader modules conforming to the
//! live `tria-wgpu` custom shader ABI (`@group(0)` `FrameUniforms`, `@group(1)`
//! `CustomParams` + optional texture/sampler) that validate cleanly with `naga 24`.

mod json;

use std::collections::{BTreeMap, BTreeSet, VecDeque};
use std::fmt::{self, Write as _};

/// Schema version emitted and accepted by [`ShaderGraph::to_json`] and [`ShaderGraph::from_json`].
pub const SHADER_GRAPH_SCHEMA_VERSION: u32 = 1;

/// Maximum number of nodes permitted in a single [`ShaderGraph`] (guards against DoS / runaway graphs).
pub const MAX_SHADER_GRAPH_NODES: usize = 4096;

/// WGSL value types supported inside a [`ShaderGraph`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum ValueType {
    /// 32-bit scalar float (`f32`).
    Float,
    /// 2-component float vector (`vec2<f32>`).
    Vec2,
    /// 3-component float vector (`vec3<f32>`).
    Vec3,
    /// 4-component float vector (`vec4<f32>`).
    Vec4,
}

impl ValueType {
    /// Returns the WGSL type spelling.
    #[must_use]
    pub const fn wgsl_name(self) -> &'static str {
        match self {
            Self::Float => "f32",
            Self::Vec2 => "vec2<f32>",
            Self::Vec3 => "vec3<f32>",
            Self::Vec4 => "vec4<f32>",
        }
    }
}

/// Unique identifier for a node inside a [`ShaderGraph`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct ShaderNodeId(pub usize);

/// Errors emitted while validating or compiling a [`ShaderGraph`].
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ShaderError {
    /// Referenced node does not exist in the graph.
    UnknownNode(ShaderNodeId),
    /// Node output type does not match the expected input type.
    TypeMismatch {
        /// Consumer node or output slot.
        context: &'static str,
        /// Expected WGSL type.
        expected: ValueType,
        /// Actual WGSL type provided.
        actual: ValueType,
    },
    /// Graph contains a cyclic dependency.
    CycleDetected,
    /// Graph contains non-finite literal constants.
    NonFiniteLiteral,
    /// Swizzle channel index out of bounds for input vector type.
    InvalidSwizzle,
    /// Custom uniform slot index exceeds the 16-float (`4 x vec4<f32>`) parameter block.
    InvalidUniformSlot(u8),
    /// A fragment-only node (such as `SampleTexture2D`) was reached from a vertex displacement output.
    VertexStageUnsupported(&'static str),
    /// Graph exceeds [`MAX_SHADER_GRAPH_NODES`].
    NodeLimitExceeded {
        /// Actual node count.
        count: usize,
        /// Maximum allowed node count.
        max: usize,
    },
    /// Malformed or schema-invalid JSON shader graph document.
    InvalidJson(String),
}

impl fmt::Display for ShaderError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::UnknownNode(id) => write!(f, "unknown shader node {}", id.0),
            Self::TypeMismatch {
                context,
                expected,
                actual,
            } => write!(
                f,
                "type mismatch in {context}: expected {}, got {}",
                expected.wgsl_name(),
                actual.wgsl_name()
            ),
            Self::CycleDetected => f.write_str("cycle detected in shader graph"),
            Self::NonFiniteLiteral => f.write_str("non-finite literal constant in shader graph"),
            Self::InvalidSwizzle => f.write_str("invalid vector component swizzle"),
            Self::InvalidUniformSlot(slot) => {
                write!(f, "custom uniform slot {slot} is out of bounds")
            }
            Self::VertexStageUnsupported(node) => {
                write!(f, "node `{node}` is not supported in the vertex stage")
            }
            Self::NodeLimitExceeded { count, max } => {
                write!(f, "shader graph has {count} nodes (limit {max})")
            }
            Self::InvalidJson(msg) => write!(f, "invalid shader graph JSON: {msg}"),
        }
    }
}

impl std::error::Error for ShaderError {}

/// Individual expression node inside a [`ShaderGraph`].
#[derive(Clone, Debug, PartialEq)]
pub enum ShaderNode {
    /// Constant `f32`.
    ConstFloat(f32),
    /// Constant `vec2<f32>`.
    ConstVec2([f32; 2]),
    /// Constant `vec3<f32>`.
    ConstVec3([f32; 3]),
    /// Constant `vec4<f32>`.
    ConstVec4([f32; 4]),
    /// Fragment/vertex UV coordinates (`vec2<f32>`).
    Uv,
    /// World-space position (`vec3<f32>`).
    WorldPosition,
    /// Normalized world-space surface normal (`vec3<f32>`).
    WorldNormal,
    /// Normalized world-space view vector from surface to camera (`vec3<f32>`).
    ViewDir,
    /// Elapsed scene time in seconds (`f32`).
    Time,
    /// Custom scalar uniform from `u_params.params[slot / 4][slot % 4]` (`slot` in `0..16`).
    UniformFloat(u8),
    /// Custom `vec3<f32>` uniform from `u_params.params[slot].xyz` (`slot` in `0..4`).
    UniformVec3(u8),
    /// Custom `vec4<f32>` uniform from `u_params.params[slot]` (`slot` in `0..4`).
    UniformVec4(u8),
    /// Element-wise addition (`a + b`, same types).
    Add(ShaderNodeId, ShaderNodeId),
    /// Element-wise subtraction (`a - b`, same types).
    Sub(ShaderNodeId, ShaderNodeId),
    /// Element-wise multiplication (`a * b`, same types or vector * scalar).
    Mul(ShaderNodeId, ShaderNodeId),
    /// Element-wise division (`a / b`, same types or vector / scalar or scalar / vector).
    Div(ShaderNodeId, ShaderNodeId),
    /// Power (`pow(base, exp)`, same types or vector raised to scalar).
    Pow(ShaderNodeId, ShaderNodeId),
    /// Component-wise minimum (`min(a, b)`, same types or vector with scalar).
    Min(ShaderNodeId, ShaderNodeId),
    /// Component-wise maximum (`max(a, b)`, same types or vector with scalar).
    Max(ShaderNodeId, ShaderNodeId),
    /// Component-wise clamp (`clamp(x, lo, hi)`).
    Clamp {
        /// Input value.
        x: ShaderNodeId,
        /// Lower bound (same type as `x`, or scalar `f32`).
        lo: ShaderNodeId,
        /// Upper bound (same type as `x`, or scalar `f32`).
        hi: ShaderNodeId,
    },
    /// Absolute value (`abs(x)`).
    Abs(ShaderNodeId),
    /// Euclidean vector length (`length(x)` -> `f32`, or `abs(x)` for scalar).
    Length(ShaderNodeId),
    /// Unit vector normalization (`normalize(x)` for `vec2`/`vec3`/`vec4`).
    Normalize(ShaderNodeId),
    /// 3D vector cross product (`cross(a, b)` -> `vec3<f32>`).
    Cross(ShaderNodeId, ShaderNodeId),
    /// Reflection vector (`reflect(incident, normal)`).
    Reflect(ShaderNodeId, ShaderNodeId),
    /// Refraction vector (`refract(incident, normal, eta)`).
    Refract {
        /// Incident unit vector.
        incident: ShaderNodeId,
        /// Surface normal vector (same type as `incident`).
        normal: ShaderNodeId,
        /// Ratio of indices of refraction (`f32`).
        eta: ShaderNodeId,
    },
    /// Step function (`step(edge, x)` returning `0.0` if `x < edge`, else `1.0`).
    Step {
        /// Threshold edge (same type as `x` or scalar `f32`).
        edge: ShaderNodeId,
        /// Input value.
        x: ShaderNodeId,
    },
    /// Sine (`sin(x)`).
    Sin(ShaderNodeId),
    /// Cosine (`cos(x)`).
    Cos(ShaderNodeId),
    /// Fractional part (`fract(x)`).
    Fract(ShaderNodeId),
    /// Dot product (`dot(a, b)` -> `f32`).
    Dot(ShaderNodeId, ShaderNodeId),
    /// Linear interpolation (`mix(a, b, t)`).
    Mix {
        /// Start value.
        a: ShaderNodeId,
        /// End value.
        b: ShaderNodeId,
        /// Blend factor (`f32` or same vector type as `a`/`b`).
        t: ShaderNodeId,
    },
    /// Smooth Hermite interpolation (`smoothstep(edge0, edge1, x)`).
    Smoothstep {
        /// Lower edge (`f32`).
        edge0: ShaderNodeId,
        /// Upper edge (`f32`).
        edge1: ShaderNodeId,
        /// Input value (`f32`).
        x: ShaderNodeId,
    },
    /// Clamps scalar or vector to `[0.0, 1.0]`.
    Saturate(ShaderNodeId),
    /// Schlick Fresnel rim factor `pow(1.0 - max(dot(N, V), 0.0), power)` -> `f32`.
    Fresnel {
        /// Power exponent (`f32`).
        power: ShaderNodeId,
    },
    /// Deterministic procedural 3D value noise (`f32` in `[0, 1]`).
    Noise3D(ShaderNodeId),
    /// Deterministic procedural 3D Simplex noise (`f32` in `[-1, 1]`).
    SimplexNoise3D(ShaderNodeId),
    /// Deterministic 2D cellular Voronoi distance (`f32` >= 0.0 from `vec2<f32>`).
    Voronoi2D(ShaderNodeId),
    /// Fragment-stage 2D texture sample (`textureSample(t_custom, s_custom, uv)` -> `vec4<f32>`).
    SampleTexture2D(ShaderNodeId),
    /// Constructs a `vec2<f32>` from two scalar `f32` nodes.
    ComposeVec2(ShaderNodeId, ShaderNodeId),
    /// Constructs a `vec3<f32>` from three scalar `f32` nodes.
    ComposeVec3(ShaderNodeId, ShaderNodeId, ShaderNodeId),
    /// Constructs a `vec4<f32>` from four scalar `f32` nodes.
    ComposeVec4(ShaderNodeId, ShaderNodeId, ShaderNodeId, ShaderNodeId),
    /// Extracts a single scalar channel (`0=x, 1=y, 2=z, 3=w`) from a vector.
    SwizzleComponent(ShaderNodeId, u8),
}

impl ShaderNode {
    fn dependencies(&self) -> Vec<ShaderNodeId> {
        match *self {
            Self::ConstFloat(_)
            | Self::ConstVec2(_)
            | Self::ConstVec3(_)
            | Self::ConstVec4(_)
            | Self::Uv
            | Self::WorldPosition
            | Self::WorldNormal
            | Self::ViewDir
            | Self::Time
            | Self::UniformFloat(_)
            | Self::UniformVec3(_)
            | Self::UniformVec4(_) => Vec::new(),
            Self::Add(a, b)
            | Self::Sub(a, b)
            | Self::Mul(a, b)
            | Self::Div(a, b)
            | Self::Pow(a, b)
            | Self::Min(a, b)
            | Self::Max(a, b)
            | Self::Dot(a, b)
            | Self::Cross(a, b)
            | Self::Reflect(a, b)
            | Self::ComposeVec2(a, b) => vec![a, b],
            Self::Step { edge, x } => vec![edge, x],
            Self::Abs(x)
            | Self::Length(x)
            | Self::Normalize(x)
            | Self::Sin(x)
            | Self::Cos(x)
            | Self::Fract(x)
            | Self::Saturate(x)
            | Self::Noise3D(x)
            | Self::SimplexNoise3D(x)
            | Self::Voronoi2D(x)
            | Self::SampleTexture2D(x)
            | Self::SwizzleComponent(x, _) => vec![x],
            Self::Fresnel { power } => vec![power],
            Self::Mix { a, b, t } => vec![a, b, t],
            Self::Clamp { x, lo, hi } => vec![x, lo, hi],
            Self::Refract {
                incident,
                normal,
                eta,
            } => vec![incident, normal, eta],
            Self::Smoothstep { edge0, edge1, x } => vec![edge0, edge1, x],
            Self::ComposeVec3(x, y, z) => vec![x, y, z],
            Self::ComposeVec4(x, y, z, w) => vec![x, y, z, w],
        }
    }
}

/// PBR material surface outputs driven by nodes in a [`ShaderGraph`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct PbrSurfaceOutput {
    /// Base color (`vec3<f32>`).
    pub base_color: ShaderNodeId,
    /// Metallic factor in `[0, 1]` (`f32`).
    pub metallic: ShaderNodeId,
    /// Roughness factor in `[0.04, 1]` (`f32`).
    pub roughness: ShaderNodeId,
    /// Emissive radiance (`vec3<f32>`).
    pub emissive: ShaderNodeId,
    /// Alpha opacity in `[0, 1]` (`f32`).
    pub alpha: ShaderNodeId,
}

/// Compiled WGSL output together with deterministic graph metadata.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CompiledShader {
    /// Complete standalone WGSL shader module source.
    pub wgsl: String,
    /// Number of reachable live nodes emitted after dead-code elimination.
    pub live_node_count: usize,
    /// Number of unreachable nodes stripped by dead-code elimination.
    pub eliminated_node_count: usize,
    /// `true` when the WGSL module includes a `@vertex fn vs_main` displacement stage.
    pub has_vertex_stage: bool,
    /// `true` when the WGSL module samples `@group(1) @binding(1..2)` texture and sampler.
    pub uses_texture: bool,
}

impl CompiledShader {
    /// Deterministic 64-bit FNV-1a hash over the generated WGSL source bytes.
    #[must_use]
    pub fn hash(&self) -> u64 {
        let mut hash: u64 = 0xcbf2_9ce4_8422_2325;
        for &b in self.wgsl.as_bytes() {
            hash ^= u64::from(b);
            hash = hash.wrapping_mul(0x0100_0000_01b3);
        }
        hash
    }
}

/// Serializable, schema-versioned shader graph document.
#[derive(Clone, Debug, PartialEq)]
pub struct ShaderGraphDocument {
    /// Format schema version ([`SHADER_GRAPH_SCHEMA_VERSION`]).
    pub schema_version: u32,
    /// Expression DAG.
    pub graph: ShaderGraph,
    /// Fragment PBR surface output bindings.
    pub output: PbrSurfaceOutput,
    /// Optional vertex displacement output (`vec3<f32>` or scalar `f32`).
    pub displacement: Option<ShaderNodeId>,
}

/// Strongly-typed DAG of [`ShaderNode`] expressions compiling to standalone WGSL.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct ShaderGraph {
    nodes: Vec<ShaderNode>,
}

impl ShaderGraph {
    /// Creates an empty shader graph.
    #[must_use]
    pub fn new() -> Self {
        Self { nodes: Vec::new() }
    }

    /// Appends a node and returns its [`ShaderNodeId`].
    pub fn add_node(&mut self, node: ShaderNode) -> ShaderNodeId {
        let id = ShaderNodeId(self.nodes.len());
        self.nodes.push(node);
        id
    }

    /// Replaces an existing node in place (useful for graph transformations or cycle testing).
    pub fn set_node(&mut self, id: ShaderNodeId, node: ShaderNode) -> Result<(), ShaderError> {
        let slot = self
            .nodes
            .get_mut(id.0)
            .ok_or(ShaderError::UnknownNode(id))?;
        *slot = node;
        Ok(())
    }

    /// Total number of nodes currently registered in the graph.
    #[must_use]
    pub fn node_count(&self) -> usize {
        self.nodes.len()
    }

    /// Read-only slice of all registered nodes indexed by [`ShaderNodeId`].
    #[must_use]
    pub fn nodes(&self) -> &[ShaderNode] {
        &self.nodes
    }

    /// Validates node limits, reachability, acyclicity, finite literals, uniform slots,
    /// port types, and stage constraints without emitting WGSL.
    pub fn validate(
        &self,
        output: PbrSurfaceOutput,
        displacement: Option<ShaderNodeId>,
    ) -> Result<(), ShaderError> {
        if self.nodes.len() > MAX_SHADER_GRAPH_NODES {
            return Err(ShaderError::NodeLimitExceeded {
                count: self.nodes.len(),
                max: MAX_SHADER_GRAPH_NODES,
            });
        }
        let frag_roots = [
            output.base_color,
            output.metallic,
            output.roughness,
            output.emissive,
            output.alpha,
        ];
        let frag_order = self.collect_sorted_subgraph(&frag_roots)?;
        let frag_types = self.infer_types(&frag_order, false)?;
        let check_out = |ctx: &'static str, id: ShaderNodeId, expected: ValueType| {
            let actual = frag_types[&id];
            if actual != expected {
                Err(ShaderError::TypeMismatch {
                    context: ctx,
                    expected,
                    actual,
                })
            } else {
                Ok(())
            }
        };
        check_out("output.base_color", output.base_color, ValueType::Vec3)?;
        check_out("output.metallic", output.metallic, ValueType::Float)?;
        check_out("output.roughness", output.roughness, ValueType::Float)?;
        check_out("output.emissive", output.emissive, ValueType::Vec3)?;
        check_out("output.alpha", output.alpha, ValueType::Float)?;

        if let Some(disp_id) = displacement {
            let vert_order = self.collect_sorted_subgraph(&[disp_id])?;
            let vert_types = self.infer_types(&vert_order, true)?;
            let disp_ty = vert_types[&disp_id];
            if disp_ty != ValueType::Vec3 && disp_ty != ValueType::Float {
                return Err(ShaderError::TypeMismatch {
                    context: "output.displacement",
                    expected: ValueType::Vec3,
                    actual: disp_ty,
                });
            }
        }
        Ok(())
    }

    /// Serializes a validated shader graph document to canonical deterministic RFC 8259 JSON.
    pub fn to_json(
        &self,
        output: PbrSurfaceOutput,
        displacement: Option<ShaderNodeId>,
    ) -> Result<String, ShaderError> {
        json::serialize_graph(self, output, displacement)
    }

    /// Parses and validates a deterministic JSON shader graph document.
    pub fn from_json(input: &str) -> Result<ShaderGraphDocument, ShaderError> {
        json::deserialize_graph(input)
    }

    fn collect_sorted_subgraph(
        &self,
        roots: &[ShaderNodeId],
    ) -> Result<Vec<ShaderNodeId>, ShaderError> {
        for &r in roots {
            if r.0 >= self.nodes.len() {
                return Err(ShaderError::UnknownNode(r));
            }
        }

        // 1. Reachability pass (dead-code elimination)
        let mut reachable = BTreeSet::new();
        let mut stack: Vec<ShaderNodeId> = roots.to_vec();
        while let Some(id) = stack.pop() {
            if !reachable.insert(id) {
                continue;
            }
            let node = self.nodes.get(id.0).ok_or(ShaderError::UnknownNode(id))?;
            for dep in node.dependencies() {
                if dep.0 >= self.nodes.len() {
                    return Err(ShaderError::UnknownNode(dep));
                }
                stack.push(dep);
            }
        }

        // 2. Kahn topological sort over reachable subgraph
        let mut indegree: BTreeMap<ShaderNodeId, usize> = BTreeMap::new();
        let mut dependents: BTreeMap<ShaderNodeId, Vec<ShaderNodeId>> = BTreeMap::new();
        for &id in &reachable {
            let deps = self.nodes[id.0].dependencies();
            let unique_deps: BTreeSet<ShaderNodeId> = deps.into_iter().collect();
            indegree.insert(id, unique_deps.len());
            for dep in unique_deps {
                dependents.entry(dep).or_default().push(id);
            }
        }

        let mut queue: VecDeque<ShaderNodeId> = indegree
            .iter()
            .filter_map(|(&id, &deg)| (deg == 0).then_some(id))
            .collect();
        let mut order = Vec::with_capacity(reachable.len());
        while let Some(id) = queue.pop_front() {
            order.push(id);
            if let Some(children) = dependents.get(&id) {
                for &child in children {
                    if let Some(deg) = indegree.get_mut(&child) {
                        *deg -= 1;
                        if *deg == 0 {
                            queue.push_back(child);
                        }
                    }
                }
            }
        }

        if order.len() != reachable.len() {
            return Err(ShaderError::CycleDetected);
        }

        Ok(order)
    }

    /// Infers and validates the [`ValueType`] of every node in topological order.
    fn infer_types(
        &self,
        order: &[ShaderNodeId],
        vertex_stage: bool,
    ) -> Result<BTreeMap<ShaderNodeId, ValueType>, ShaderError> {
        let mut types = BTreeMap::new();
        for &id in order {
            let node = self.nodes.get(id.0).ok_or(ShaderError::UnknownNode(id))?;
            let ty = match *node {
                ShaderNode::ConstFloat(v) => {
                    if !v.is_finite() {
                        return Err(ShaderError::NonFiniteLiteral);
                    }
                    ValueType::Float
                }
                ShaderNode::ConstVec2(v) => {
                    if !v.iter().all(|c| c.is_finite()) {
                        return Err(ShaderError::NonFiniteLiteral);
                    }
                    ValueType::Vec2
                }
                ShaderNode::ConstVec3(v) => {
                    if !v.iter().all(|c| c.is_finite()) {
                        return Err(ShaderError::NonFiniteLiteral);
                    }
                    ValueType::Vec3
                }
                ShaderNode::ConstVec4(v) => {
                    if !v.iter().all(|c| c.is_finite()) {
                        return Err(ShaderError::NonFiniteLiteral);
                    }
                    ValueType::Vec4
                }
                ShaderNode::Uv => ValueType::Vec2,
                ShaderNode::WorldPosition | ShaderNode::WorldNormal | ShaderNode::ViewDir => {
                    ValueType::Vec3
                }
                ShaderNode::Time => ValueType::Float,
                ShaderNode::UniformFloat(slot) => {
                    if slot >= 16 {
                        return Err(ShaderError::InvalidUniformSlot(slot));
                    }
                    ValueType::Float
                }
                ShaderNode::UniformVec3(slot) => {
                    if slot >= 4 {
                        return Err(ShaderError::InvalidUniformSlot(slot));
                    }
                    ValueType::Vec3
                }
                ShaderNode::UniformVec4(slot) => {
                    if slot >= 4 {
                        return Err(ShaderError::InvalidUniformSlot(slot));
                    }
                    ValueType::Vec4
                }
                ShaderNode::Add(a, b) | ShaderNode::Sub(a, b) => {
                    let ta = types[&a];
                    let tb = types[&b];
                    if ta != tb {
                        return Err(ShaderError::TypeMismatch {
                            context: "Add/Sub",
                            expected: ta,
                            actual: tb,
                        });
                    }
                    ta
                }
                ShaderNode::Mul(a, b) | ShaderNode::Div(a, b) => {
                    let ta = types[&a];
                    let tb = types[&b];
                    if ta == tb || tb == ValueType::Float {
                        ta
                    } else if ta == ValueType::Float {
                        tb
                    } else {
                        return Err(ShaderError::TypeMismatch {
                            context: "Mul/Div",
                            expected: ta,
                            actual: tb,
                        });
                    }
                }
                ShaderNode::Pow(a, b) => {
                    let ta = types[&a];
                    let tb = types[&b];
                    if ta == tb || tb == ValueType::Float {
                        ta
                    } else {
                        return Err(ShaderError::TypeMismatch {
                            context: "Pow",
                            expected: ta,
                            actual: tb,
                        });
                    }
                }
                ShaderNode::Min(a, b) | ShaderNode::Max(a, b) => {
                    let ta = types[&a];
                    let tb = types[&b];
                    if ta == tb || tb == ValueType::Float {
                        ta
                    } else if ta == ValueType::Float {
                        tb
                    } else {
                        return Err(ShaderError::TypeMismatch {
                            context: "Min/Max",
                            expected: ta,
                            actual: tb,
                        });
                    }
                }
                ShaderNode::Clamp { x, lo, hi } => {
                    let tx = types[&x];
                    let tlo = types[&lo];
                    let thi = types[&hi];
                    let lo_ok = tlo == tx || tlo == ValueType::Float;
                    if !lo_ok {
                        return Err(ShaderError::TypeMismatch {
                            context: "Clamp.lo",
                            expected: tx,
                            actual: tlo,
                        });
                    }
                    let hi_ok = thi == tx || thi == ValueType::Float;
                    if !hi_ok {
                        return Err(ShaderError::TypeMismatch {
                            context: "Clamp.hi",
                            expected: tx,
                            actual: thi,
                        });
                    }
                    tx
                }
                ShaderNode::Abs(x)
                | ShaderNode::Sin(x)
                | ShaderNode::Cos(x)
                | ShaderNode::Fract(x)
                | ShaderNode::Saturate(x) => types[&x],
                ShaderNode::Length(x) => {
                    let _ = types[&x];
                    ValueType::Float
                }
                ShaderNode::Normalize(x) => {
                    let tx = types[&x];
                    if tx == ValueType::Float {
                        return Err(ShaderError::TypeMismatch {
                            context: "Normalize",
                            expected: ValueType::Vec3,
                            actual: tx,
                        });
                    }
                    tx
                }
                ShaderNode::Cross(a, b) => {
                    let ta = types[&a];
                    let tb = types[&b];
                    if ta != ValueType::Vec3 {
                        return Err(ShaderError::TypeMismatch {
                            context: "Cross.a",
                            expected: ValueType::Vec3,
                            actual: ta,
                        });
                    }
                    if tb != ValueType::Vec3 {
                        return Err(ShaderError::TypeMismatch {
                            context: "Cross.b",
                            expected: ValueType::Vec3,
                            actual: tb,
                        });
                    }
                    ValueType::Vec3
                }
                ShaderNode::Reflect(a, b) => {
                    let ta = types[&a];
                    let tb = types[&b];
                    if ta == ValueType::Float {
                        return Err(ShaderError::TypeMismatch {
                            context: "Reflect.incident",
                            expected: ValueType::Vec3,
                            actual: ta,
                        });
                    }
                    if ta != tb {
                        return Err(ShaderError::TypeMismatch {
                            context: "Reflect.normal",
                            expected: ta,
                            actual: tb,
                        });
                    }
                    ta
                }
                ShaderNode::Refract {
                    incident,
                    normal,
                    eta,
                } => {
                    let ti = types[&incident];
                    let tn = types[&normal];
                    let te = types[&eta];
                    if ti == ValueType::Float {
                        return Err(ShaderError::TypeMismatch {
                            context: "Refract.incident",
                            expected: ValueType::Vec3,
                            actual: ti,
                        });
                    }
                    if tn != ti {
                        return Err(ShaderError::TypeMismatch {
                            context: "Refract.normal",
                            expected: ti,
                            actual: tn,
                        });
                    }
                    if te != ValueType::Float {
                        return Err(ShaderError::TypeMismatch {
                            context: "Refract.eta",
                            expected: ValueType::Float,
                            actual: te,
                        });
                    }
                    ti
                }
                ShaderNode::Step { edge, x } => {
                    let te = types[&edge];
                    let tx = types[&x];
                    if te == tx || te == ValueType::Float {
                        tx
                    } else {
                        return Err(ShaderError::TypeMismatch {
                            context: "Step",
                            expected: tx,
                            actual: te,
                        });
                    }
                }
                ShaderNode::Dot(a, b) => {
                    let ta = types[&a];
                    let tb = types[&b];
                    if ta != tb || ta == ValueType::Float {
                        return Err(ShaderError::TypeMismatch {
                            context: "Dot",
                            expected: ValueType::Vec3,
                            actual: tb,
                        });
                    }
                    ValueType::Float
                }
                ShaderNode::Mix { a, b, t } => {
                    let ta = types[&a];
                    let tb = types[&b];
                    let tt = types[&t];
                    if ta != tb {
                        return Err(ShaderError::TypeMismatch {
                            context: "Mix",
                            expected: ta,
                            actual: tb,
                        });
                    }
                    if tt != ValueType::Float && tt != ta {
                        return Err(ShaderError::TypeMismatch {
                            context: "Mix.t",
                            expected: ValueType::Float,
                            actual: tt,
                        });
                    }
                    ta
                }
                ShaderNode::Smoothstep { edge0, edge1, x } => {
                    for (slot, nid) in [("edge0", edge0), ("edge1", edge1), ("x", x)] {
                        let t = types[&nid];
                        if t != ValueType::Float {
                            return Err(ShaderError::TypeMismatch {
                                context: slot,
                                expected: ValueType::Float,
                                actual: t,
                            });
                        }
                    }
                    ValueType::Float
                }
                ShaderNode::Fresnel { power } => {
                    let tp = types[&power];
                    if tp != ValueType::Float {
                        return Err(ShaderError::TypeMismatch {
                            context: "Fresnel.power",
                            expected: ValueType::Float,
                            actual: tp,
                        });
                    }
                    ValueType::Float
                }
                ShaderNode::Noise3D(p) | ShaderNode::SimplexNoise3D(p) => {
                    let tp = types[&p];
                    if tp != ValueType::Vec3 {
                        return Err(ShaderError::TypeMismatch {
                            context: "Noise3D/SimplexNoise3D",
                            expected: ValueType::Vec3,
                            actual: tp,
                        });
                    }
                    ValueType::Float
                }
                ShaderNode::Voronoi2D(p) => {
                    let tp = types[&p];
                    if tp != ValueType::Vec2 {
                        return Err(ShaderError::TypeMismatch {
                            context: "Voronoi2D",
                            expected: ValueType::Vec2,
                            actual: tp,
                        });
                    }
                    ValueType::Float
                }
                ShaderNode::SampleTexture2D(uv) => {
                    if vertex_stage {
                        return Err(ShaderError::VertexStageUnsupported("SampleTexture2D"));
                    }
                    let tuv = types[&uv];
                    if tuv != ValueType::Vec2 {
                        return Err(ShaderError::TypeMismatch {
                            context: "SampleTexture2D.uv",
                            expected: ValueType::Vec2,
                            actual: tuv,
                        });
                    }
                    ValueType::Vec4
                }
                ShaderNode::ComposeVec2(x, y) => {
                    for nid in [x, y] {
                        let t = types[&nid];
                        if t != ValueType::Float {
                            return Err(ShaderError::TypeMismatch {
                                context: "ComposeVec2",
                                expected: ValueType::Float,
                                actual: t,
                            });
                        }
                    }
                    ValueType::Vec2
                }
                ShaderNode::ComposeVec3(x, y, z) => {
                    for nid in [x, y, z] {
                        let t = types[&nid];
                        if t != ValueType::Float {
                            return Err(ShaderError::TypeMismatch {
                                context: "ComposeVec3",
                                expected: ValueType::Float,
                                actual: t,
                            });
                        }
                    }
                    ValueType::Vec3
                }
                ShaderNode::ComposeVec4(x, y, z, w) => {
                    for nid in [x, y, z, w] {
                        let t = types[&nid];
                        if t != ValueType::Float {
                            return Err(ShaderError::TypeMismatch {
                                context: "ComposeVec4",
                                expected: ValueType::Float,
                                actual: t,
                            });
                        }
                    }
                    ValueType::Vec4
                }
                ShaderNode::SwizzleComponent(v, ch) => {
                    let tv = types[&v];
                    let max_ch = match tv {
                        ValueType::Float => 0,
                        ValueType::Vec2 => 2,
                        ValueType::Vec3 => 3,
                        ValueType::Vec4 => 4,
                    };
                    if ch >= max_ch {
                        return Err(ShaderError::InvalidSwizzle);
                    }
                    ValueType::Float
                }
            };
            types.insert(id, ty);
        }
        Ok(types)
    }

    fn emit_nodes(
        &self,
        wgsl: &mut String,
        order: &[ShaderNodeId],
        types: &BTreeMap<ShaderNodeId, ValueType>,
        prefix: &str,
        uv_expr: &str,
        world_pos_expr: &str,
    ) {
        let splat = |id: ShaderNodeId, target_ty: ValueType| -> String {
            let src_ty = types[&id];
            if src_ty == target_ty {
                format!("{prefix}_{}", id.0)
            } else {
                format!("{}({prefix}_{})", target_ty.wgsl_name(), id.0)
            }
        };

        for &id in order {
            let var = format!("{prefix}_{}", id.0);
            let ty = types[&id];
            let ty_name = ty.wgsl_name();
            let expr = match self.nodes[id.0] {
                ShaderNode::ConstFloat(v) => format!("{v:.6}"),
                ShaderNode::ConstVec2(v) => format!("vec2<f32>({:.6}, {:.6})", v[0], v[1]),
                ShaderNode::ConstVec3(v) => {
                    format!("vec3<f32>({:.6}, {:.6}, {:.6})", v[0], v[1], v[2])
                }
                ShaderNode::ConstVec4(v) => format!(
                    "vec4<f32>({:.6}, {:.6}, {:.6}, {:.6})",
                    v[0], v[1], v[2], v[3]
                ),
                ShaderNode::Uv => uv_expr.to_string(),
                ShaderNode::WorldPosition => world_pos_expr.to_string(),
                ShaderNode::WorldNormal => "n_world".to_string(),
                ShaderNode::ViewDir => "v_dir".to_string(),
                ShaderNode::Time => "u_frame.time".to_string(),
                ShaderNode::UniformFloat(slot) => {
                    let vec_idx = slot / 4;
                    let comp = match slot % 4 {
                        0 => 'x',
                        1 => 'y',
                        2 => 'z',
                        _ => 'w',
                    };
                    format!("u_params.params[{vec_idx}].{comp}")
                }
                ShaderNode::UniformVec3(slot) => format!("u_params.params[{slot}].xyz"),
                ShaderNode::UniformVec4(slot) => format!("u_params.params[{slot}]"),
                ShaderNode::Add(a, b) => format!("({prefix}_{} + {prefix}_{})", a.0, b.0),
                ShaderNode::Sub(a, b) => format!("({prefix}_{} - {prefix}_{})", a.0, b.0),
                ShaderNode::Mul(a, b) => format!("({prefix}_{} * {prefix}_{})", a.0, b.0),
                ShaderNode::Div(a, b) => format!("({prefix}_{} / {prefix}_{})", a.0, b.0),
                ShaderNode::Pow(a, b) => format!("pow({}, {})", splat(a, ty), splat(b, ty)),
                ShaderNode::Min(a, b) => format!("min({}, {})", splat(a, ty), splat(b, ty)),
                ShaderNode::Max(a, b) => format!("max({}, {})", splat(a, ty), splat(b, ty)),
                ShaderNode::Clamp { x, lo, hi } => {
                    format!(
                        "clamp({prefix}_{}, {}, {})",
                        x.0,
                        splat(lo, ty),
                        splat(hi, ty)
                    )
                }
                ShaderNode::Abs(x) => format!("abs({prefix}_{})", x.0),
                ShaderNode::Length(x) => {
                    if types[&x] == ValueType::Float {
                        format!("abs({prefix}_{})", x.0)
                    } else {
                        format!("length({prefix}_{})", x.0)
                    }
                }
                ShaderNode::Normalize(x) => format!("normalize({prefix}_{})", x.0),
                ShaderNode::Cross(a, b) => format!("cross({prefix}_{}, {prefix}_{})", a.0, b.0),
                ShaderNode::Reflect(a, b) => {
                    format!("reflect({prefix}_{}, {prefix}_{})", a.0, b.0)
                }
                ShaderNode::Refract {
                    incident,
                    normal,
                    eta,
                } => format!(
                    "refract({prefix}_{}, {prefix}_{}, {prefix}_{})",
                    incident.0, normal.0, eta.0
                ),
                ShaderNode::Step { edge, x } => {
                    format!("step({}, {prefix}_{})", splat(edge, ty), x.0)
                }
                ShaderNode::Sin(x) => format!("sin({prefix}_{})", x.0),
                ShaderNode::Cos(x) => format!("cos({prefix}_{})", x.0),
                ShaderNode::Fract(x) => format!("fract({prefix}_{})", x.0),
                ShaderNode::Dot(a, b) => format!("dot({prefix}_{}, {prefix}_{})", a.0, b.0),
                ShaderNode::Mix { a, b, t } => {
                    format!("mix({prefix}_{}, {prefix}_{}, {prefix}_{})", a.0, b.0, t.0)
                }
                ShaderNode::Smoothstep { edge0, edge1, x } => {
                    format!(
                        "smoothstep({prefix}_{}, {prefix}_{}, {prefix}_{})",
                        edge0.0, edge1.0, x.0
                    )
                }
                ShaderNode::Saturate(x) => {
                    format!("clamp({prefix}_{}, {ty_name}(0.0), {ty_name}(1.0))", x.0)
                }
                ShaderNode::Fresnel { power } => {
                    format!(
                        "pow(1.0 - max(dot(n_world, v_dir), 0.0), {prefix}_{})",
                        power.0
                    )
                }
                ShaderNode::Noise3D(p) => format!("tria_noise3({prefix}_{})", p.0),
                ShaderNode::SimplexNoise3D(p) => format!("tria_simplex3({prefix}_{})", p.0),
                ShaderNode::Voronoi2D(p) => format!("tria_voronoi2({prefix}_{})", p.0),
                ShaderNode::SampleTexture2D(uv) => {
                    format!("textureSample(t_custom, s_custom, {prefix}_{})", uv.0)
                }
                ShaderNode::ComposeVec2(x, y) => {
                    format!("vec2<f32>({prefix}_{}, {prefix}_{})", x.0, y.0)
                }
                ShaderNode::ComposeVec3(x, y, z) => {
                    format!(
                        "vec3<f32>({prefix}_{}, {prefix}_{}, {prefix}_{})",
                        x.0, y.0, z.0
                    )
                }
                ShaderNode::ComposeVec4(x, y, z, w) => {
                    format!(
                        "vec4<f32>({prefix}_{}, {prefix}_{}, {prefix}_{}, {prefix}_{})",
                        x.0, y.0, z.0, w.0
                    )
                }
                ShaderNode::SwizzleComponent(v, ch) => {
                    let comp = match ch {
                        0 => 'x',
                        1 => 'y',
                        2 => 'z',
                        _ => 'w',
                    };
                    format!("{prefix}_{}.{comp}", v.0)
                }
            };
            let _ = writeln!(wgsl, "    let {var}: {ty_name} = {expr};");
        }
    }

    fn compile_internal(
        &self,
        output: PbrSurfaceOutput,
        displacement: Option<ShaderNodeId>,
    ) -> Result<CompiledShader, ShaderError> {
        if self.nodes.len() > MAX_SHADER_GRAPH_NODES {
            return Err(ShaderError::NodeLimitExceeded {
                count: self.nodes.len(),
                max: MAX_SHADER_GRAPH_NODES,
            });
        }
        let frag_roots = [
            output.base_color,
            output.metallic,
            output.roughness,
            output.emissive,
            output.alpha,
        ];
        let frag_order = self.collect_sorted_subgraph(&frag_roots)?;
        let frag_types = self.infer_types(&frag_order, false)?;

        let check_out = |ctx: &'static str, id: ShaderNodeId, expected: ValueType| {
            let actual = frag_types[&id];
            if actual != expected {
                Err(ShaderError::TypeMismatch {
                    context: ctx,
                    expected,
                    actual,
                })
            } else {
                Ok(())
            }
        };
        check_out("output.base_color", output.base_color, ValueType::Vec3)?;
        check_out("output.metallic", output.metallic, ValueType::Float)?;
        check_out("output.roughness", output.roughness, ValueType::Float)?;
        check_out("output.emissive", output.emissive, ValueType::Vec3)?;
        check_out("output.alpha", output.alpha, ValueType::Float)?;

        let vert_plan = if let Some(disp_id) = displacement {
            let vert_order = self.collect_sorted_subgraph(&[disp_id])?;
            let vert_types = self.infer_types(&vert_order, true)?;
            let disp_ty = vert_types[&disp_id];
            if disp_ty != ValueType::Vec3 && disp_ty != ValueType::Float {
                return Err(ShaderError::TypeMismatch {
                    context: "output.displacement",
                    expected: ValueType::Vec3,
                    actual: disp_ty,
                });
            }
            Some((disp_id, disp_ty, vert_order, vert_types))
        } else {
            None
        };

        let uses_texture = frag_order
            .iter()
            .any(|&id| matches!(self.nodes[id.0], ShaderNode::SampleTexture2D(_)));

        let mut all_live = BTreeSet::new();
        all_live.extend(frag_order.iter().copied());
        if let Some((_, _, ref vert_order, _)) = vert_plan {
            all_live.extend(vert_order.iter().copied());
        }

        let uses_noise3 = all_live
            .iter()
            .any(|&id| matches!(self.nodes[id.0], ShaderNode::Noise3D(_)));
        let uses_simplex3 = all_live
            .iter()
            .any(|&id| matches!(self.nodes[id.0], ShaderNode::SimplexNoise3D(_)));
        let uses_voronoi2 = all_live
            .iter()
            .any(|&id| matches!(self.nodes[id.0], ShaderNode::Voronoi2D(_)));

        // Emit WGSL module matching the locked tria-wgpu custom shader ABI
        let mut wgsl = String::with_capacity(4096);
        wgsl.push_str(WGSL_ABI_HEADER);
        if uses_texture {
            wgsl.push_str(WGSL_TEXTURE_BINDINGS);
        }
        if uses_noise3 {
            wgsl.push_str(WGSL_HELPER_NOISE3);
        }
        if uses_simplex3 {
            wgsl.push_str(WGSL_HELPER_SIMPLEX3);
        }
        if uses_voronoi2 {
            wgsl.push_str(WGSL_HELPER_VORONOI2);
        }

        if let Some((disp_id, disp_ty, ref vert_order, ref vert_types)) = vert_plan {
            wgsl.push_str(WGSL_VERTEX_HEADER);
            self.emit_nodes(
                &mut wgsl,
                vert_order,
                vert_types,
                "v",
                "vin.uv",
                "base_world_pos",
            );
            let disp_expr = match disp_ty {
                ValueType::Vec3 => format!("v_{}", disp_id.0),
                ValueType::Float => format!("(n_world * v_{})", disp_id.0),
                _ => unreachable!("displacement type validated above"),
            };
            let _ = writeln!(wgsl, "    let disp_offset: vec3<f32> = {disp_expr};");
            wgsl.push_str(WGSL_VERTEX_FOOTER);
        }

        wgsl.push_str(WGSL_FRAGMENT_HEADER);
        self.emit_nodes(
            &mut wgsl,
            &frag_order,
            &frag_types,
            "n",
            "in.uv",
            "in.world_pos",
        );

        let _ = writeln!(
            wgsl,
            "    let base_color: vec3<f32> = n_{};",
            output.base_color.0
        );
        let _ = writeln!(
            wgsl,
            "    let metallic: f32 = clamp(n_{}, 0.0, 1.0);",
            output.metallic.0
        );
        let _ = writeln!(
            wgsl,
            "    let roughness: f32 = clamp(n_{}, 0.04, 1.0);",
            output.roughness.0
        );
        let _ = writeln!(
            wgsl,
            "    let emissive: vec3<f32> = n_{};",
            output.emissive.0
        );
        let _ = writeln!(
            wgsl,
            "    let alpha: f32 = clamp(n_{}, 0.0, 1.0);",
            output.alpha.0
        );
        wgsl.push_str(WGSL_FRAGMENT_FOOTER);

        let live_node_count = all_live.len();
        let eliminated_node_count = self.nodes.len().saturating_sub(live_node_count);

        Ok(CompiledShader {
            wgsl,
            live_node_count,
            eliminated_node_count,
            has_vertex_stage: vert_plan.is_some(),
            uses_texture,
        })
    }

    /// Compiles the graph into a standalone, `naga`-valid WGSL PBR fragment shader.
    pub fn compile_wgsl(&self, output: PbrSurfaceOutput) -> Result<CompiledShader, ShaderError> {
        self.compile_internal(output, None)
    }

    /// Compiles the graph into a complete `naga`-valid WGSL vertex+fragment module where
    /// `displacement` (`vec3<f32>` world offset or `f32` offset along world normal) drives
    /// `@vertex fn vs_main` using the locked `tria-wgpu` custom shader ABI.
    pub fn compile_wgsl_with_displacement(
        &self,
        output: PbrSurfaceOutput,
        displacement: ShaderNodeId,
    ) -> Result<CompiledShader, ShaderError> {
        self.compile_internal(output, Some(displacement))
    }
}

const WGSL_ABI_HEADER: &str = r#"// Generated by tria-shader (Tria.rs v1.0.0)
struct FrameUniforms {
    view_proj: mat4x4<f32>,
    camera_pos: vec3<f32>,
    time: f32,
    sun_dir: vec3<f32>,
    _pad0: f32,
    sun_color: vec3<f32>,
    _pad1: f32,
};

@group(0) @binding(0)
var<uniform> u_frame: FrameUniforms;

struct CustomParams {
    params: array<vec4<f32>, 4>,
};

@group(1) @binding(0)
var<uniform> u_params: CustomParams;
"#;

const WGSL_TEXTURE_BINDINGS: &str = r#"
@group(1) @binding(1)
var t_custom: texture_2d<f32>;

@group(1) @binding(2)
var s_custom: sampler;
"#;

const WGSL_HELPER_NOISE3: &str = r#"
fn tria_hash3(p: vec3<f32>) -> f32 {
    let q = fract(p * 0.1031);
    let d = dot(q, q.yzx + vec3<f32>(33.33));
    return fract((q.x + q.y) * q.z + d);
}

fn tria_noise3(p: vec3<f32>) -> f32 {
    let i = floor(p);
    let f = fract(p);
    let u = f * f * (vec3<f32>(3.0) - 2.0 * f);
    let n000 = tria_hash3(i + vec3<f32>(0.0, 0.0, 0.0));
    let n100 = tria_hash3(i + vec3<f32>(1.0, 0.0, 0.0));
    let n010 = tria_hash3(i + vec3<f32>(0.0, 1.0, 0.0));
    let n110 = tria_hash3(i + vec3<f32>(1.0, 1.0, 0.0));
    let n001 = tria_hash3(i + vec3<f32>(0.0, 0.0, 1.0));
    let n101 = tria_hash3(i + vec3<f32>(1.0, 0.0, 1.0));
    let n011 = tria_hash3(i + vec3<f32>(0.0, 1.0, 1.0));
    let n111 = tria_hash3(i + vec3<f32>(1.0, 1.0, 1.0));
    let nx00 = mix(n000, n100, u.x);
    let nx10 = mix(n010, n110, u.x);
    let nx01 = mix(n001, n101, u.x);
    let nx11 = mix(n011, n111, u.x);
    let nxy0 = mix(nx00, nx10, u.y);
    let nxy1 = mix(nx01, nx11, u.y);
    return mix(nxy0, nxy1, u.z);
}
"#;

const WGSL_HELPER_SIMPLEX3: &str = r#"
fn tria_mod289_v3(x: vec3<f32>) -> vec3<f32> {
    return x - floor(x * (1.0 / 289.0)) * 289.0;
}

fn tria_mod289_v4(x: vec4<f32>) -> vec4<f32> {
    return x - floor(x * (1.0 / 289.0)) * 289.0;
}

fn tria_permute_v4(x: vec4<f32>) -> vec4<f32> {
    return tria_mod289_v4(((x * 34.0) + vec4<f32>(1.0)) * x);
}

fn tria_taylor_inv_sqrt(r: vec4<f32>) -> vec4<f32> {
    return vec4<f32>(1.79284291400159) - 0.85373472095314 * r;
}

fn tria_simplex3(v: vec3<f32>) -> f32 {
    let c = vec2<f32>(1.0 / 6.0, 1.0 / 3.0);
    let d = vec4<f32>(0.0, 0.5, 1.0, 2.0);

    var i = floor(v + vec3<f32>(dot(v, c.yyy)));
    let x0 = v - i + vec3<f32>(dot(i, c.xxx));

    let g = step(x0.yzx, x0.xyz);
    let l = vec3<f32>(1.0) - g;
    let i1 = min(g.xyz, l.zxy);
    let i2 = max(g.xyz, l.zxy);

    let x1 = x0 - i1 + c.xxx;
    let x2 = x0 - i2 + c.yyy;
    let x3 = x0 - d.yyy;

    i = tria_mod289_v3(i);
    let p = tria_permute_v4(
        tria_permute_v4(
            tria_permute_v4(i.z + vec4<f32>(0.0, i1.z, i2.z, 1.0))
            + i.y + vec4<f32>(0.0, i1.y, i2.y, 1.0)
        )
        + i.x + vec4<f32>(0.0, i1.x, i2.x, 1.0)
    );

    let n_ = 0.142857142857;
    let ns = n_ * d.wyz - d.xzx;

    let j = p - 49.0 * floor(p * ns.z * ns.z);
    let x_ = floor(j * ns.z);
    let y_ = floor(j - 7.0 * x_);

    let x = x_ * ns.x + ns.yyyy;
    let y = y_ * ns.x + ns.yyyy;
    let h = vec4<f32>(1.0) - abs(x) - abs(y);

    let b0 = vec4<f32>(x.xy, y.xy);
    let b1 = vec4<f32>(x.zw, y.zw);

    let s0 = floor(b0) * 2.0 + vec4<f32>(1.0);
    let s1 = floor(b1) * 2.0 + vec4<f32>(1.0);
    let sh = -step(h, vec4<f32>(0.0));

    let a0 = b0.xzyw + s0.xzyw * sh.xxyy;
    let a1 = b1.xzyw + s1.xzyw * sh.zzww;

    var p0 = vec3<f32>(a0.xy, h.x);
    var p1 = vec3<f32>(a0.zw, h.y);
    var p2 = vec3<f32>(a1.xy, h.z);
    var p3 = vec3<f32>(a1.zw, h.w);

    let norm = tria_taylor_inv_sqrt(vec4<f32>(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
    p0 = p0 * norm.x;
    p1 = p1 * norm.y;
    p2 = p2 * norm.z;
    p3 = p3 * norm.w;

    let m = max(vec4<f32>(0.6) - vec4<f32>(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), vec4<f32>(0.0));
    let m2 = m * m;
    return 42.0 * dot(m2 * m2, vec4<f32>(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
}
"#;

const WGSL_HELPER_VORONOI2: &str = r#"
fn tria_hash2(p: vec2<f32>) -> vec2<f32> {
    let q = vec2<f32>(dot(p, vec2<f32>(127.1, 311.7)), dot(p, vec2<f32>(269.5, 183.3)));
    return fract(sin(q) * 43758.5453);
}

fn tria_voronoi2(p: vec2<f32>) -> f32 {
    let n = floor(p);
    let f = fract(p);
    var min_dist: f32 = 8.0;
    for (var y: i32 = -1; y <= 1; y = y + 1) {
        for (var x: i32 = -1; x <= 1; x = x + 1) {
            let neighbor = vec2<f32>(f32(x), f32(y));
            let pt = tria_hash2(n + neighbor);
            let diff = neighbor + pt - f;
            min_dist = min(min_dist, dot(diff, diff));
        }
    }
    return sqrt(min_dist);
}
"#;

const WGSL_VERTEX_HEADER: &str = r#"
struct VertexInput {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
    @location(3) model_0: vec4<f32>,
    @location(4) model_1: vec4<f32>,
    @location(5) model_2: vec4<f32>,
    @location(6) model_3: vec4<f32>,
    @location(7) normal_0: vec4<f32>,
    @location(8) normal_1: vec4<f32>,
    @location(9) normal_2: vec4<f32>,
};

struct VertexOutput {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

@vertex
fn vs_main(vin: VertexInput) -> VertexOutput {
    let model = mat4x4<f32>(vin.model_0, vin.model_1, vin.model_2, vin.model_3);
    let normal_mat = mat3x3<f32>(vin.normal_0.xyz, vin.normal_1.xyz, vin.normal_2.xyz);
    let base_world_pos: vec3<f32> = (model * vec4<f32>(vin.position, 1.0)).xyz;
    let n_world: vec3<f32> = normalize(normal_mat * vin.normal);
    let v_dir: vec3<f32> = normalize(u_frame.camera_pos - base_world_pos);
"#;

const WGSL_VERTEX_FOOTER: &str = r#"    let displaced_world: vec3<f32> = base_world_pos + disp_offset;
    var vout: VertexOutput;
    vout.clip_pos = u_frame.view_proj * vec4<f32>(displaced_world, 1.0);
    vout.world_pos = displaced_world;
    vout.world_normal = n_world;
    vout.uv = vin.uv;
    return vout;
}
"#;

const WGSL_FRAGMENT_HEADER: &str = r#"
struct FragmentInput {
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

@fragment
fn fs_main(in: FragmentInput) -> @location(0) vec4<f32> {
    let n_world: vec3<f32> = normalize(in.world_normal);
    let v_dir: vec3<f32> = normalize(u_frame.camera_pos - in.world_pos);
"#;

const WGSL_FRAGMENT_FOOTER: &str = r#"    let l_dir: vec3<f32> = normalize(-u_frame.sun_dir);
    let h_dir: vec3<f32> = normalize(l_dir + v_dir);
    let n_dot_l: f32 = max(dot(n_world, l_dir), 0.0);
    let n_dot_h: f32 = max(dot(n_world, h_dir), 0.0);
    let spec_pow: f32 = mix(64.0, 4.0, roughness);
    let f0: vec3<f32> = mix(vec3<f32>(0.04), base_color, metallic);
    let diffuse: vec3<f32> = base_color * (1.0 - metallic) * n_dot_l;
    let specular: vec3<f32> = f0 * pow(n_dot_h, spec_pow) * n_dot_l;
    let ambient: vec3<f32> = base_color * 0.12;
    let lit: vec3<f32> = (diffuse + specular) * u_frame.sun_color + ambient + emissive;
    return vec4<f32>(lit, alpha);
}
"#;

/// Built-in procedural shader graph presets.
pub mod presets {
    use super::{PbrSurfaceOutput, ShaderGraph, ShaderNode, ShaderNodeId};

    /// Animated Fresnel scanline hologram preset.
    #[must_use]
    pub fn hologram() -> (ShaderGraph, PbrSurfaceOutput) {
        let mut g = ShaderGraph::new();
        let pos = g.add_node(ShaderNode::WorldPosition);
        let y = g.add_node(ShaderNode::SwizzleComponent(pos, 1));
        let freq = g.add_node(ShaderNode::ConstFloat(18.0));
        let time = g.add_node(ShaderNode::Time);
        let speed = g.add_node(ShaderNode::ConstFloat(3.0));
        let t_scaled = g.add_node(ShaderNode::Mul(time, speed));
        let y_scaled = g.add_node(ShaderNode::Mul(y, freq));
        let phase = g.add_node(ShaderNode::Add(y_scaled, t_scaled));
        let wave = g.add_node(ShaderNode::Sin(phase));
        let half = g.add_node(ShaderNode::ConstFloat(0.5));
        let wave_half = g.add_node(ShaderNode::Mul(wave, half));
        let scan = g.add_node(ShaderNode::Add(wave_half, half));
        let f_pow = g.add_node(ShaderNode::ConstFloat(2.5));
        let rim = g.add_node(ShaderNode::Fresnel { power: f_pow });
        let glow_factor = g.add_node(ShaderNode::Add(rim, scan));
        let amber = g.add_node(ShaderNode::ConstVec3([0.96, 0.62, 0.16]));
        let emissive = g.add_node(ShaderNode::Mul(amber, glow_factor));
        let base_color = g.add_node(ShaderNode::ConstVec3([0.12, 0.14, 0.16]));
        let metallic = g.add_node(ShaderNode::ConstFloat(0.1));
        let roughness = g.add_node(ShaderNode::ConstFloat(0.25));
        let alpha = g.add_node(ShaderNode::Saturate(rim));
        (
            g,
            PbrSurfaceOutput {
                base_color,
                metallic,
                roughness,
                emissive,
                alpha,
            },
        )
    }

    /// Procedural veined marble preset using 3D noise.
    #[must_use]
    pub fn marble() -> (ShaderGraph, PbrSurfaceOutput) {
        let mut g = ShaderGraph::new();
        let pos = g.add_node(ShaderNode::WorldPosition);
        let scale = g.add_node(ShaderNode::ConstFloat(3.5));
        let p_scaled = g.add_node(ShaderNode::Mul(pos, scale));
        let n = g.add_node(ShaderNode::Noise3D(p_scaled));
        let x = g.add_node(ShaderNode::SwizzleComponent(pos, 0));
        let turb = g.add_node(ShaderNode::ConstFloat(5.0));
        let warp = g.add_node(ShaderNode::Mul(n, turb));
        let x_warp = g.add_node(ShaderNode::Add(x, warp));
        let vein = g.add_node(ShaderNode::Sin(x_warp));
        let e0 = g.add_node(ShaderNode::ConstFloat(-0.3));
        let e1 = g.add_node(ShaderNode::ConstFloat(0.6));
        let mask = g.add_node(ShaderNode::Smoothstep {
            edge0: e0,
            edge1: e1,
            x: vein,
        });
        let dark = g.add_node(ShaderNode::ConstVec3([0.18, 0.16, 0.15]));
        let cream = g.add_node(ShaderNode::ConstVec3([0.92, 0.89, 0.84]));
        let base_color = g.add_node(ShaderNode::Mix {
            a: dark,
            b: cream,
            t: mask,
        });
        let metallic = g.add_node(ShaderNode::ConstFloat(0.0));
        let roughness = g.add_node(ShaderNode::ConstFloat(0.18));
        let emissive = g.add_node(ShaderNode::ConstVec3([0.0, 0.0, 0.0]));
        let alpha = g.add_node(ShaderNode::ConstFloat(1.0));
        (
            g,
            PbrSurfaceOutput {
                base_color,
                metallic,
                roughness,
                emissive,
                alpha,
            },
        )
    }

    /// Stylized cel/toon rim-lit preset.
    #[must_use]
    pub fn toon() -> (ShaderGraph, PbrSurfaceOutput) {
        let mut g = ShaderGraph::new();
        let f_pow = g.add_node(ShaderNode::ConstFloat(3.0));
        let rim = g.add_node(ShaderNode::Fresnel { power: f_pow });
        let e0 = g.add_node(ShaderNode::ConstFloat(0.45));
        let e1 = g.add_node(ShaderNode::ConstFloat(0.55));
        let stepped = g.add_node(ShaderNode::Smoothstep {
            edge0: e0,
            edge1: e1,
            x: rim,
        });
        let body = g.add_node(ShaderNode::ConstVec3([0.82, 0.42, 0.22]));
        let highlight = g.add_node(ShaderNode::ConstVec3([0.98, 0.82, 0.48]));
        let base_color = g.add_node(ShaderNode::Mix {
            a: body,
            b: highlight,
            t: stepped,
        });
        let metallic = g.add_node(ShaderNode::ConstFloat(0.05));
        let roughness = g.add_node(ShaderNode::ConstFloat(0.65));
        let emissive = g.add_node(ShaderNode::ConstVec3([0.02, 0.01, 0.0]));
        let alpha = g.add_node(ShaderNode::ConstFloat(1.0));
        (
            g,
            PbrSurfaceOutput {
                base_color,
                metallic,
                roughness,
                emissive,
                alpha,
            },
        )
    }

    /// Animated procedural water preset with Fresnel reflection.
    #[must_use]
    pub fn water() -> (ShaderGraph, PbrSurfaceOutput) {
        let mut g = ShaderGraph::new();
        let pos = g.add_node(ShaderNode::WorldPosition);
        let t = g.add_node(ShaderNode::Time);
        let drift = g.add_node(ShaderNode::ComposeVec3(t, t, t));
        let p = g.add_node(ShaderNode::Add(pos, drift));
        let ripple = g.add_node(ShaderNode::Noise3D(p));
        let deep = g.add_node(ShaderNode::ConstVec3([0.04, 0.16, 0.24]));
        let shallow = g.add_node(ShaderNode::ConstVec3([0.10, 0.42, 0.52]));
        let base_color = g.add_node(ShaderNode::Mix {
            a: deep,
            b: shallow,
            t: ripple,
        });
        let f_pow = g.add_node(ShaderNode::ConstFloat(4.0));
        let rim = g.add_node(ShaderNode::Fresnel { power: f_pow });
        let sky = g.add_node(ShaderNode::ConstVec3([0.55, 0.68, 0.78]));
        let emissive = g.add_node(ShaderNode::Mul(sky, rim));
        let metallic = g.add_node(ShaderNode::ConstFloat(0.15));
        let roughness = g.add_node(ShaderNode::ConstFloat(0.08));
        let alpha = g.add_node(ShaderNode::ConstFloat(0.88));
        (
            g,
            PbrSurfaceOutput {
                base_color,
                metallic,
                roughness,
                emissive,
                alpha,
            },
        )
    }

    /// Animated 3D Simplex noise dissolve preset with glowing ember edge.
    ///
    /// Reads optional dissolve offset from `u_params.params[0].x` (`UniformFloat(0)`).
    #[must_use]
    pub fn dissolve() -> (ShaderGraph, PbrSurfaceOutput) {
        let mut g = ShaderGraph::new();
        let pos = g.add_node(ShaderNode::WorldPosition);
        let freq = g.add_node(ShaderNode::ConstFloat(2.4));
        let scaled_pos = g.add_node(ShaderNode::Mul(pos, freq));
        let raw_noise = g.add_node(ShaderNode::SimplexNoise3D(scaled_pos));
        let half = g.add_node(ShaderNode::ConstFloat(0.5));
        let noise_half = g.add_node(ShaderNode::Mul(raw_noise, half));
        let field = g.add_node(ShaderNode::Add(noise_half, half));

        let time = g.add_node(ShaderNode::Time);
        let speed = g.add_node(ShaderNode::ConstFloat(0.75));
        let t_phase = g.add_node(ShaderNode::Mul(time, speed));
        let osc = g.add_node(ShaderNode::Sin(t_phase));
        let osc_half = g.add_node(ShaderNode::Mul(osc, half));
        let osc_norm = g.add_node(ShaderNode::Add(osc_half, half));
        let param_bias = g.add_node(ShaderNode::UniformFloat(0));
        let zero = g.add_node(ShaderNode::ConstFloat(0.0));
        let one = g.add_node(ShaderNode::ConstFloat(1.0));
        let thresh_raw = g.add_node(ShaderNode::Add(osc_norm, param_bias));
        let threshold = g.add_node(ShaderNode::Clamp {
            x: thresh_raw,
            lo: zero,
            hi: one,
        });

        let alpha = g.add_node(ShaderNode::Step {
            edge: threshold,
            x: field,
        });
        let edge_width = g.add_node(ShaderNode::ConstFloat(0.08));
        let upper_edge = g.add_node(ShaderNode::Add(threshold, edge_width));
        let edge_ramp = g.add_node(ShaderNode::Smoothstep {
            edge0: threshold,
            edge1: upper_edge,
            x: field,
        });
        let inv_edge = g.add_node(ShaderNode::Sub(one, edge_ramp));
        let burn_band = g.add_node(ShaderNode::Mul(inv_edge, alpha));
        let ember = g.add_node(ShaderNode::ConstVec3([4.5, 1.4, 0.25]));
        let emissive = g.add_node(ShaderNode::Mul(ember, burn_band));

        let base_color = g.add_node(ShaderNode::ConstVec3([0.22, 0.24, 0.28]));
        let metallic = g.add_node(ShaderNode::ConstFloat(0.65));
        let roughness = g.add_node(ShaderNode::ConstFloat(0.35));
        (
            g,
            PbrSurfaceOutput {
                base_color,
                metallic,
                roughness,
                emissive,
                alpha,
            },
        )
    }

    /// Cellular Voronoi + thin-film iridescent plasma preset with Fresnel spectral shift.
    ///
    /// Reads optional intensity boost from `u_params.params[0].x` (`UniformFloat(0)`).
    #[must_use]
    pub fn iridescent_plasma() -> (ShaderGraph, PbrSurfaceOutput) {
        let mut g = ShaderGraph::new();
        let uv = g.add_node(ShaderNode::Uv);
        let pos = g.add_node(ShaderNode::WorldPosition);
        let time = g.add_node(ShaderNode::Time);
        let uv_scale = g.add_node(ShaderNode::ConstFloat(5.0));
        let uv_scaled = g.add_node(ShaderNode::Mul(uv, uv_scale));
        let drift_speed = g.add_node(ShaderNode::ConstFloat(0.4));
        let t_drift = g.add_node(ShaderNode::Mul(time, drift_speed));
        let drift2 = g.add_node(ShaderNode::ComposeVec2(t_drift, t_drift));
        let vor_coord = g.add_node(ShaderNode::Add(uv_scaled, drift2));
        let cells = g.add_node(ShaderNode::Voronoi2D(vor_coord));

        let p_scale = g.add_node(ShaderNode::ConstFloat(1.8));
        let p_scaled = g.add_node(ShaderNode::Mul(pos, p_scale));
        let s3 = g.add_node(ShaderNode::SimplexNoise3D(p_scaled));
        let swirl = g.add_node(ShaderNode::Add(cells, s3));

        let f_pow = g.add_node(ShaderNode::ConstFloat(3.0));
        let rim = g.add_node(ShaderNode::Fresnel { power: f_pow });
        let phase_scale = g.add_node(ShaderNode::ConstFloat(4.2));
        let rim_phase = g.add_node(ShaderNode::Mul(rim, phase_scale));
        let angle = g.add_node(ShaderNode::Add(swirl, rim_phase));

        let off_g = g.add_node(ShaderNode::ConstFloat(2.094_395));
        let off_b = g.add_node(ShaderNode::ConstFloat(4.188_79));
        let ang_g = g.add_node(ShaderNode::Add(angle, off_g));
        let ang_b = g.add_node(ShaderNode::Add(angle, off_b));

        let half = g.add_node(ShaderNode::ConstFloat(0.5));
        let sr = g.add_node(ShaderNode::Sin(angle));
        let sg = g.add_node(ShaderNode::Sin(ang_g));
        let sb = g.add_node(ShaderNode::Sin(ang_b));
        let spec_raw = g.add_node(ShaderNode::ComposeVec3(sr, sg, sb));
        let spec_half = g.add_node(ShaderNode::Mul(spec_raw, half));
        let half3 = g.add_node(ShaderNode::ConstVec3([0.5, 0.5, 0.5]));
        let base_color = g.add_node(ShaderNode::Add(spec_half, half3));

        let boost = g.add_node(ShaderNode::UniformFloat(0));
        let min_boost = g.add_node(ShaderNode::ConstFloat(0.6));
        let eff_boost = g.add_node(ShaderNode::Max(boost, min_boost));
        let glow_scalar = g.add_node(ShaderNode::Mul(rim, eff_boost));
        let emissive = g.add_node(ShaderNode::Mul(base_color, glow_scalar));

        let metallic = g.add_node(ShaderNode::ConstFloat(0.85));
        let roughness = g.add_node(ShaderNode::ConstFloat(0.16));
        let alpha = g.add_node(ShaderNode::ConstFloat(1.0));
        (
            g,
            PbrSurfaceOutput {
                base_color,
                metallic,
                roughness,
                emissive,
                alpha,
            },
        )
    }

    /// Animated vertex-displaced wave surface preset returning `(graph, output, displacement)`.
    #[must_use]
    pub fn displaced_waves() -> (ShaderGraph, PbrSurfaceOutput, ShaderNodeId) {
        let mut g = ShaderGraph::new();
        let pos = g.add_node(ShaderNode::WorldPosition);
        let x = g.add_node(ShaderNode::SwizzleComponent(pos, 0));
        let z = g.add_node(ShaderNode::SwizzleComponent(pos, 2));
        let xz = g.add_node(ShaderNode::Add(x, z));
        let freq = g.add_node(ShaderNode::ConstFloat(2.5));
        let time = g.add_node(ShaderNode::Time);
        let phase_base = g.add_node(ShaderNode::Mul(xz, freq));
        let phase = g.add_node(ShaderNode::Add(phase_base, time));
        let wave = g.add_node(ShaderNode::Sin(phase));
        let amp = g.add_node(ShaderNode::ConstFloat(0.15));
        let displacement = g.add_node(ShaderNode::Mul(wave, amp));

        let half = g.add_node(ShaderNode::ConstFloat(0.5));
        let w_half = g.add_node(ShaderNode::Mul(wave, half));
        let crest = g.add_node(ShaderNode::Add(w_half, half));
        let trough_col = g.add_node(ShaderNode::ConstVec3([0.05, 0.18, 0.32]));
        let crest_col = g.add_node(ShaderNode::ConstVec3([0.16, 0.62, 0.72]));
        let base_color = g.add_node(ShaderNode::Mix {
            a: trough_col,
            b: crest_col,
            t: crest,
        });
        let metallic = g.add_node(ShaderNode::ConstFloat(0.12));
        let roughness = g.add_node(ShaderNode::ConstFloat(0.14));
        let emissive = g.add_node(ShaderNode::ConstVec3([0.0, 0.02, 0.04]));
        let alpha = g.add_node(ShaderNode::ConstFloat(0.95));
        (
            g,
            PbrSurfaceOutput {
                base_color,
                metallic,
                roughness,
                emissive,
                alpha,
            },
            displacement,
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn compiles_all_six_presets_cleanly() {
        for (name, (graph, out)) in [
            ("hologram", presets::hologram()),
            ("marble", presets::marble()),
            ("toon", presets::toon()),
            ("water", presets::water()),
            ("dissolve", presets::dissolve()),
            ("iridescent_plasma", presets::iridescent_plasma()),
        ] {
            let compiled = graph
                .compile_wgsl(out)
                .unwrap_or_else(|e| panic!("preset {name} failed: {e}"));
            assert!(compiled.wgsl.contains("@group(0) @binding(0)"));
            assert!(compiled.wgsl.contains("@group(1) @binding(0)"));
            assert!(compiled.wgsl.contains("@fragment"));
            assert!(compiled.wgsl.contains("fn fs_main"));
            assert!(!compiled.has_vertex_stage);
            assert!(compiled.live_node_count > 0);
            assert_ne!(compiled.hash(), 0);
        }
    }

    #[test]
    fn compiles_vertex_displacement_preset_with_locked_abi() {
        let (graph, out, disp) = presets::displaced_waves();
        let compiled = graph.compile_wgsl_with_displacement(out, disp).unwrap();
        assert!(compiled.has_vertex_stage);
        assert!(compiled.wgsl.contains("@vertex"));
        assert!(compiled.wgsl.contains("fn vs_main"));
        assert!(compiled.wgsl.contains("@location(3) model_0"));
        assert!(compiled.wgsl.contains("@location(9) normal_2"));
        assert!(compiled.wgsl.contains("fn fs_main"));
    }

    #[test]
    fn exercises_all_new_dag_nodes_and_texture_binding() {
        let mut g = ShaderGraph::new();
        let uv = g.add_node(ShaderNode::Uv);
        let tex = g.add_node(ShaderNode::SampleTexture2D(uv));
        let r = g.add_node(ShaderNode::SwizzleComponent(tex, 0));
        let gn = g.add_node(ShaderNode::SwizzleComponent(tex, 1));
        let b = g.add_node(ShaderNode::SwizzleComponent(tex, 2));
        let tex_rgb = g.add_node(ShaderNode::ComposeVec3(r, gn, b));

        let n = g.add_node(ShaderNode::WorldNormal);
        let v = g.add_node(ShaderNode::ViewDir);
        let n_norm = g.add_node(ShaderNode::Normalize(n));
        let refl = g.add_node(ShaderNode::Reflect(v, n_norm));
        let eta = g.add_node(ShaderNode::ConstFloat(0.75));
        let refr = g.add_node(ShaderNode::Refract {
            incident: v,
            normal: n_norm,
            eta,
        });
        let cr = g.add_node(ShaderNode::Cross(refl, refr));
        let cr_len = g.add_node(ShaderNode::Length(cr));
        let two = g.add_node(ShaderNode::ConstFloat(2.0));
        let scaled = g.add_node(ShaderNode::Div(cr_len, two));
        let abs_v = g.add_node(ShaderNode::Abs(scaled));
        let p_v = g.add_node(ShaderNode::Pow(abs_v, two));
        let u_f = g.add_node(ShaderNode::UniformFloat(15));
        let u_v3 = g.add_node(ShaderNode::UniformVec3(1));
        let u_v4 = g.add_node(ShaderNode::UniformVec4(2));
        let u_w = g.add_node(ShaderNode::SwizzleComponent(u_v4, 3));
        let mn = g.add_node(ShaderNode::Min(p_v, u_f));
        let mx = g.add_node(ShaderNode::Max(mn, u_w));
        let lo = g.add_node(ShaderNode::ConstFloat(0.05));
        let hi = g.add_node(ShaderNode::ConstFloat(0.95));
        let cl = g.add_node(ShaderNode::Clamp { x: mx, lo, hi });
        let edge = g.add_node(ShaderNode::ConstFloat(0.5));
        let st = g.add_node(ShaderNode::Step { edge, x: cl });
        let base_color = g.add_node(ShaderNode::Mix {
            a: tex_rgb,
            b: u_v3,
            t: st,
        });
        let emissive = g.add_node(ShaderNode::ConstVec3([0.0, 0.0, 0.0]));
        let alpha = g.add_node(ShaderNode::ConstFloat(1.0));

        let compiled = g
            .compile_wgsl(PbrSurfaceOutput {
                base_color,
                metallic: st,
                roughness: cl,
                emissive,
                alpha,
            })
            .unwrap();
        assert!(compiled.uses_texture);
        assert!(compiled.wgsl.contains("@group(1) @binding(1)"));
        assert!(compiled.wgsl.contains("textureSample(t_custom, s_custom,"));
        assert!(compiled.wgsl.contains("u_params.params[3].w"));
        assert!(compiled.wgsl.contains("u_params.params[1].xyz"));
        assert!(compiled.wgsl.contains("u_params.params[2]"));
    }

    #[test]
    fn eliminates_unreachable_dead_nodes() {
        let mut g = ShaderGraph::new();
        let _dead1 = g.add_node(ShaderNode::ConstFloat(999.0));
        let _dead2 = g.add_node(ShaderNode::Sin(_dead1));
        let base_color = g.add_node(ShaderNode::ConstVec3([1.0, 0.5, 0.2]));
        let metallic = g.add_node(ShaderNode::ConstFloat(0.2));
        let roughness = g.add_node(ShaderNode::ConstFloat(0.4));
        let emissive = g.add_node(ShaderNode::ConstVec3([0.0, 0.0, 0.0]));
        let alpha = g.add_node(ShaderNode::ConstFloat(1.0));

        let compiled = g
            .compile_wgsl(PbrSurfaceOutput {
                base_color,
                metallic,
                roughness,
                emissive,
                alpha,
            })
            .unwrap();
        assert_eq!(compiled.eliminated_node_count, 2);
        assert!(!compiled.wgsl.contains("999.0"));
    }

    #[test]
    fn rejects_type_mismatches_cycles_invalid_slots_and_vertex_texture() {
        // Type mismatch
        let mut g = ShaderGraph::new();
        let bad_color = g.add_node(ShaderNode::ConstFloat(1.0));
        let f = g.add_node(ShaderNode::ConstFloat(0.5));
        let v3 = g.add_node(ShaderNode::ConstVec3([0.0, 0.0, 0.0]));
        let err = g
            .compile_wgsl(PbrSurfaceOutput {
                base_color: bad_color,
                metallic: f,
                roughness: f,
                emissive: v3,
                alpha: f,
            })
            .unwrap_err();
        assert!(matches!(err, ShaderError::TypeMismatch { .. }));

        // Invalid uniform slot
        let mut g2 = ShaderGraph::new();
        let bad_slot = g2.add_node(ShaderNode::UniformFloat(16));
        let c3 = g2.add_node(ShaderNode::ConstVec3([1.0, 1.0, 1.0]));
        let c1 = g2.add_node(ShaderNode::ConstFloat(1.0));
        assert_eq!(
            g2.compile_wgsl(PbrSurfaceOutput {
                base_color: c3,
                metallic: bad_slot,
                roughness: c1,
                emissive: c3,
                alpha: c1,
            }),
            Err(ShaderError::InvalidUniformSlot(16))
        );

        // Cycle detection
        let mut g3 = ShaderGraph::new();
        let a = g3.add_node(ShaderNode::ConstFloat(1.0));
        let b = g3.add_node(ShaderNode::Sin(a));
        g3.set_node(a, ShaderNode::Cos(b)).unwrap();
        let c3 = g3.add_node(ShaderNode::ConstVec3([1.0, 1.0, 1.0]));
        assert_eq!(
            g3.compile_wgsl(PbrSurfaceOutput {
                base_color: c3,
                metallic: b,
                roughness: b,
                emissive: c3,
                alpha: b,
            }),
            Err(ShaderError::CycleDetected)
        );

        // Vertex stage rejects SampleTexture2D
        let mut g4 = ShaderGraph::new();
        let uv = g4.add_node(ShaderNode::Uv);
        let samp = g4.add_node(ShaderNode::SampleTexture2D(uv));
        let disp = g4.add_node(ShaderNode::SwizzleComponent(samp, 0));
        let c3 = g4.add_node(ShaderNode::ConstVec3([1.0, 1.0, 1.0]));
        let c1 = g4.add_node(ShaderNode::ConstFloat(1.0));
        assert_eq!(
            g4.compile_wgsl_with_displacement(
                PbrSurfaceOutput {
                    base_color: c3,
                    metallic: c1,
                    roughness: c1,
                    emissive: c3,
                    alpha: c1,
                },
                disp,
            ),
            Err(ShaderError::VertexStageUnsupported("SampleTexture2D"))
        );
    }

    #[test]
    fn json_round_trip_preserves_exact_wgsl_hash_for_all_seven_presets() {
        for (name, (graph, out)) in [
            ("hologram", presets::hologram()),
            ("marble", presets::marble()),
            ("toon", presets::toon()),
            ("water", presets::water()),
            ("dissolve", presets::dissolve()),
            ("iridescent_plasma", presets::iridescent_plasma()),
        ] {
            let expected = graph.compile_wgsl(out).unwrap();
            let json1 = graph.to_json(out, None).unwrap();
            let json2 = graph.to_json(out, None).unwrap();
            assert_eq!(json1, json2, "JSON output for {name} must be deterministic");

            let doc = ShaderGraph::from_json(&json1)
                .unwrap_or_else(|e| panic!("failed parsing JSON for {name}: {e}"));
            assert_eq!(doc.schema_version, SHADER_GRAPH_SCHEMA_VERSION);
            assert_eq!(doc.displacement, None);
            assert_eq!(doc.output, out);
            let recompiled = doc.graph.compile_wgsl(doc.output).unwrap();
            assert_eq!(
                expected.hash(),
                recompiled.hash(),
                "WGSL hash diverged after JSON round-trip for {name}"
            );
            assert_eq!(expected.wgsl, recompiled.wgsl);
        }

        // Vertex displacement preset round-trip
        let (graph, out, disp) = presets::displaced_waves();
        let expected = graph.compile_wgsl_with_displacement(out, disp).unwrap();
        let json = graph.to_json(out, Some(disp)).unwrap();
        let doc = ShaderGraph::from_json(&json).unwrap();
        assert_eq!(doc.displacement, Some(disp));
        let recompiled = doc
            .graph
            .compile_wgsl_with_displacement(doc.output, doc.displacement.unwrap())
            .unwrap();
        assert_eq!(expected.hash(), recompiled.hash());
        assert_eq!(expected.wgsl, recompiled.wgsl);
    }

    #[test]
    fn json_rejects_bad_schema_unknown_fields_cycles_type_errors_and_node_caps() {
        // Unsupported schema version
        let err = ShaderGraph::from_json(
            r#"{"schema_version":99,"nodes":[],"output":{"base_color":0,"metallic":0,"roughness":0,"emissive":0,"alpha":0}}"#,
        )
        .unwrap_err();
        assert!(matches!(err, ShaderError::InvalidJson(_)));

        // Unknown top-level field
        let err = ShaderGraph::from_json(
            r#"{"schema_version":1,"evil":true,"nodes":[],"output":{"base_color":0,"metallic":0,"roughness":0,"emissive":0,"alpha":0}}"#,
        )
        .unwrap_err();
        assert!(matches!(err, ShaderError::InvalidJson(_)));

        // Unknown shader op
        let err = ShaderGraph::from_json(
            r#"{"schema_version":1,"nodes":[{"op":"InjectWgsl"}],"output":{"base_color":0,"metallic":0,"roughness":0,"emissive":0,"alpha":0}}"#,
        )
        .unwrap_err();
        assert!(matches!(err, ShaderError::InvalidJson(_)));

        // Cycle in JSON graph
        let err = ShaderGraph::from_json(
            r#"{"schema_version":1,"nodes":[
                {"op":"Sin","input":1},
                {"op":"Cos","input":0},
                {"op":"ConstVec3","value":[1,1,1]}
            ],"output":{"base_color":2,"metallic":0,"roughness":1,"emissive":2,"alpha":0}}"#,
        )
        .unwrap_err();
        assert_eq!(err, ShaderError::CycleDetected);

        // Type mismatch in JSON graph
        let err = ShaderGraph::from_json(
            r#"{"schema_version":1,"nodes":[
                {"op":"ConstFloat","value":0.5}
            ],"output":{"base_color":0,"metallic":0,"roughness":0,"emissive":0,"alpha":0}}"#,
        )
        .unwrap_err();
        assert!(matches!(err, ShaderError::TypeMismatch { .. }));

        // Duplicate JSON keys rejected
        let err = ShaderGraph::from_json(
            r#"{"schema_version":1,"schema_version":1,"nodes":[],"output":{"base_color":0,"metallic":0,"roughness":0,"emissive":0,"alpha":0}}"#,
        )
        .unwrap_err();
        assert!(matches!(err, ShaderError::InvalidJson(_)));

        // Non-finite literal rejected by to_json
        let mut bad = ShaderGraph::new();
        let nan = bad.add_node(ShaderNode::ConstFloat(f32::NAN));
        let v3 = bad.add_node(ShaderNode::ConstVec3([1.0, 1.0, 1.0]));
        let c1 = bad.add_node(ShaderNode::ConstFloat(1.0));
        assert_eq!(
            bad.to_json(
                PbrSurfaceOutput {
                    base_color: v3,
                    metallic: nan,
                    roughness: c1,
                    emissive: v3,
                    alpha: c1,
                },
                None,
            ),
            Err(ShaderError::NonFiniteLiteral)
        );

        // Node cap enforcement
        let mut huge = ShaderGraph::new();
        let v3 = huge.add_node(ShaderNode::ConstVec3([1.0, 1.0, 1.0]));
        let c1 = huge.add_node(ShaderNode::ConstFloat(1.0));
        for _ in 0..MAX_SHADER_GRAPH_NODES {
            huge.add_node(ShaderNode::ConstFloat(0.0));
        }
        assert!(matches!(
            huge.validate(
                PbrSurfaceOutput {
                    base_color: v3,
                    metallic: c1,
                    roughness: c1,
                    emissive: v3,
                    alpha: c1,
                },
                None,
            ),
            Err(ShaderError::NodeLimitExceeded { .. })
        ));
    }
}
