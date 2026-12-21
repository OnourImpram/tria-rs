//! Zero-dependency, type-safe WGSL shader graph compiler for Tria.rs.
//!
//! `tria-shader` provides a Rust-native alternative to Three.js TSL: users build
//! strongly-typed material graphs whose nodes are topologically sorted, dead-code
//! eliminated, and compiled into standalone WGSL fragment shader modules that
//! validate cleanly with `naga`.

use std::collections::{BTreeMap, BTreeSet, VecDeque};
use std::fmt::{self, Write as _};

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
    /// Fragment UV coordinates (`vec2<f32>`).
    Uv,
    /// World-space fragment position (`vec3<f32>`).
    WorldPosition,
    /// Normalized world-space surface normal (`vec3<f32>`).
    WorldNormal,
    /// Normalized world-space view vector from fragment to camera (`vec3<f32>`).
    ViewDir,
    /// Elapsed scene time in seconds (`f32`).
    Time,
    /// Element-wise addition (`a + b`, same types).
    Add(ShaderNodeId, ShaderNodeId),
    /// Element-wise subtraction (`a - b`, same types).
    Sub(ShaderNodeId, ShaderNodeId),
    /// Element-wise multiplication (`a * b`, same types or vector * scalar).
    Mul(ShaderNodeId, ShaderNodeId),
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
        /// Blend factor (`f32`).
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
    /// Constructs a `vec3<f32>` from three scalar `f32` nodes.
    ComposeVec3(ShaderNodeId, ShaderNodeId, ShaderNodeId),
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
            | Self::Time => Vec::new(),
            Self::Add(a, b) | Self::Sub(a, b) | Self::Mul(a, b) | Self::Dot(a, b) => vec![a, b],
            Self::Sin(x)
            | Self::Cos(x)
            | Self::Fract(x)
            | Self::Saturate(x)
            | Self::Noise3D(x)
            | Self::SwizzleComponent(x, _) => vec![x],
            Self::Fresnel { power } => vec![power],
            Self::Mix { a, b, t } => vec![a, b, t],
            Self::Smoothstep { edge0, edge1, x } => vec![edge0, edge1, x],
            Self::ComposeVec3(x, y, z) => vec![x, y, z],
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

/// Compiled WGSL output together with deterministic graph statistics.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CompiledShader {
    /// Complete standalone WGSL shader module source.
    pub wgsl: String,
    /// Number of reachable live nodes emitted after dead-code elimination.
    pub live_node_count: usize,
    /// Number of unreachable nodes stripped by dead-code elimination.
    pub eliminated_node_count: usize,
}

/// Strongly-typed DAG of [`ShaderNode`] expressions compiling to standalone WGSL.
#[derive(Clone, Debug, Default)]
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

    /// Total number of nodes currently registered in the graph.
    #[must_use]
    pub fn node_count(&self) -> usize {
        self.nodes.len()
    }

    /// Infers and validates the [`ValueType`] of every node in topological order.
    fn infer_types(&self, order: &[ShaderNodeId]) -> Result<BTreeMap<ShaderNodeId, ValueType>, ShaderError> {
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
                ShaderNode::Mul(a, b) => {
                    let ta = types[&a];
                    let tb = types[&b];
                    if ta == tb {
                        ta
                    } else if tb == ValueType::Float {
                        ta
                    } else if ta == ValueType::Float {
                        tb
                    } else {
                        return Err(ShaderError::TypeMismatch {
                            context: "Mul",
                            expected: ta,
                            actual: tb,
                        });
                    }
                }
                ShaderNode::Sin(x)
                | ShaderNode::Cos(x)
                | ShaderNode::Fract(x)
                | ShaderNode::Saturate(x) => types[&x],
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
                    if tt != ValueType::Float {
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
                ShaderNode::Noise3D(p) => {
                    let tp = types[&p];
                    if tp != ValueType::Vec3 {
                        return Err(ShaderError::TypeMismatch {
                            context: "Noise3D",
                            expected: ValueType::Vec3,
                            actual: tp,
                        });
                    }
                    ValueType::Float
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

    /// Compiles the graph into a standalone, `naga`-valid WGSL PBR fragment shader.
    pub fn compile_wgsl(&self, output: PbrSurfaceOutput) -> Result<CompiledShader, ShaderError> {
        let roots = [
            output.base_color,
            output.metallic,
            output.roughness,
            output.emissive,
            output.alpha,
        ];
        for r in roots {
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

        // 3. Static type checking
        let types = self.infer_types(&order)?;
        let check_out = |ctx: &'static str, id: ShaderNodeId, expected: ValueType| {
            let actual = types[&id];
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

        // 4. Emit WGSL module
        let mut wgsl = String::with_capacity(2048);
        wgsl.push_str(WGSL_HEADER);

        for &id in &order {
            let var = format!("n_{}", id.0);
            let ty = types[&id].wgsl_name();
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
                ShaderNode::Uv => "in.uv".to_string(),
                ShaderNode::WorldPosition => "in.world_pos".to_string(),
                ShaderNode::WorldNormal => "n_world".to_string(),
                ShaderNode::ViewDir => "v_dir".to_string(),
                ShaderNode::Time => "u_frame.time".to_string(),
                ShaderNode::Add(a, b) => format!("(n_{} + n_{})", a.0, b.0),
                ShaderNode::Sub(a, b) => format!("(n_{} - n_{})", a.0, b.0),
                ShaderNode::Mul(a, b) => format!("(n_{} * n_{})", a.0, b.0),
                ShaderNode::Sin(x) => format!("sin(n_{})", x.0),
                ShaderNode::Cos(x) => format!("cos(n_{})", x.0),
                ShaderNode::Fract(x) => format!("fract(n_{})", x.0),
                ShaderNode::Dot(a, b) => format!("dot(n_{}, n_{})", a.0, b.0),
                ShaderNode::Mix { a, b, t } => format!("mix(n_{}, n_{}, n_{})", a.0, b.0, t.0),
                ShaderNode::Smoothstep { edge0, edge1, x } => {
                    format!("smoothstep(n_{}, n_{}, n_{})", edge0.0, edge1.0, x.0)
                }
                ShaderNode::Saturate(x) => format!("clamp(n_{}, {ty}(0.0), {ty}(1.0))", x.0),
                ShaderNode::Fresnel { power } => {
                    format!("pow(1.0 - max(dot(n_world, v_dir), 0.0), n_{})", power.0)
                }
                ShaderNode::Noise3D(p) => format!("tria_noise3(n_{})", p.0),
                ShaderNode::ComposeVec3(x, y, z) => {
                    format!("vec3<f32>(n_{}, n_{}, n_{})", x.0, y.0, z.0)
                }
                ShaderNode::SwizzleComponent(v, ch) => {
                    let comp = match ch {
                        0 => 'x',
                        1 => 'y',
                        2 => 'z',
                        _ => 'w',
                    };
                    format!("n_{}.{comp}", v.0)
                }
            };
            let _ = writeln!(wgsl, "    let {var}: {ty} = {expr};");
        }

        let _ = writeln!(wgsl, "    let base_color: vec3<f32> = n_{};", output.base_color.0);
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
        let _ = writeln!(wgsl, "    let emissive: vec3<f32> = n_{};", output.emissive.0);
        let _ = writeln!(
            wgsl,
            "    let alpha: f32 = clamp(n_{}, 0.0, 1.0);",
            output.alpha.0
        );
        wgsl.push_str(WGSL_FOOTER);

        let live_node_count = order.len();
        let eliminated_node_count = self.nodes.len().saturating_sub(live_node_count);

        Ok(CompiledShader {
            wgsl,
            live_node_count,
            eliminated_node_count,
        })
    }
}

const WGSL_HEADER: &str = r#"// Generated by tria-shader (Tria.rs v0.4.0)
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

struct FragmentInput {
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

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

@fragment
fn fs_main(in: FragmentInput) -> @location(0) vec4<f32> {
    let n_world: vec3<f32> = normalize(in.world_normal);
    let v_dir: vec3<f32> = normalize(u_frame.camera_pos - in.world_pos);
"#;

const WGSL_FOOTER: &str = r#"    let l_dir: vec3<f32> = normalize(-u_frame.sun_dir);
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
    use super::{PbrSurfaceOutput, ShaderGraph, ShaderNode};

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
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn compiles_all_four_presets_cleanly() {
        for (name, (graph, out)) in [
            ("hologram", presets::hologram()),
            ("marble", presets::marble()),
            ("toon", presets::toon()),
            ("water", presets::water()),
        ] {
            let compiled = graph
                .compile_wgsl(out)
                .unwrap_or_else(|e| panic!("preset {name} failed: {e}"));
            assert!(compiled.wgsl.contains("@fragment"));
            assert!(compiled.wgsl.contains("fn fs_main"));
            assert!(compiled.live_node_count > 0);
        }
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
    fn rejects_type_mismatches() {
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
    }
}
