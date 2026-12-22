//! Deterministic, zero-dependency JSON scene serialization and loading for Tria.rs.
//!
//! Captures and restores scene hierarchy (nodes, parent links, visibility, TRS transforms),
//! perspective camera, lighting rig (sun, point, spot, fog), material PBR factors,
//! Cascaded Shadow Maps settings, and post-processing configuration.

use std::collections::HashMap;
use std::fmt::{self, Write as _};

mod schema;

use tria_camera::{CameraError, PerspectiveCamera};
use tria_geometry::{MeshData, Solid, polyhedron};
use tria_math::{Quat, Vec3};
use tria_render::{
    CsmSettings, Fog, FrameError, Material, PointLight, PostProcessConfig, SpotLight, Stage, Sun,
    ToneMapMode,
};
use tria_scene::{Node, NodeId, SceneError, Transform};

use crate::json::{JsonValue, parse, write_json_str};

/// Maximum JSON document size accepted by [`SceneDocument::from_json`] (16 MiB).
pub const MAX_JSON_BYTES: usize = 16 * 1024 * 1024;

/// Names accepted by [`primitive_mesh`] and [`SerializedNode::primitive`].
pub const PRIMITIVES: [&str; 15] = [
    "box",
    "sphere",
    "plane",
    "cylinder",
    "torus",
    "cone",
    "capsule",
    "icosahedron",
    "tetrahedron",
    "octahedron",
    "dodecahedron",
    "disc",
    "ring",
    "rounded_box",
    "torus_knot",
];

/// Builds a unit-sized mesh by name. Size it with the node scale.
///
/// `box` has side 1, `sphere` radius 0.5, `plane` is 2 by 2 and faces +Z, `cylinder` has
/// radius 0.5 and height 1, `disc` and `ring` have radius 0.5 and face +Z. Returns
/// `None` for a name outside [`PRIMITIVES`].
#[must_use]
pub fn primitive_mesh(name: &str) -> Option<MeshData> {
    match name {
        "box" => MeshData::cuboid(1.0, 1.0, 1.0),
        "sphere" => MeshData::uv_sphere(0.5, 24, 12),
        "plane" => MeshData::plane(2.0, 2.0),
        "cylinder" => MeshData::cylinder(0.5, 1.0, 24),
        "torus" => tria_geometry::torus(0.7, 0.25, 16, 24),
        "cone" => tria_geometry::cone(0.5, 1.2, 20),
        "capsule" => tria_geometry::capsule(0.35, 0.8, 6, 12),
        "icosahedron" => tria_geometry::icosahedron(0.6, 1),
        "tetrahedron" => polyhedron(Solid::Tetrahedron, 0.6, 0),
        "octahedron" => polyhedron(Solid::Octahedron, 0.6, 0),
        "dodecahedron" => polyhedron(Solid::Dodecahedron, 0.6, 0),
        "disc" => tria_geometry::disc(0.5, 48),
        "ring" => tria_geometry::ring(0.3, 0.5, 48, 1, 0.0, std::f32::consts::TAU),
        "rounded_box" => tria_geometry::rounded_box(1.0, 1.0, 1.0, 0.12, 4),
        "torus_knot" => tria_geometry::torus_knot(0.45, 0.13, 128, 16, 2, 3),
        _ => return None,
    }
    .ok()
}

/// Errors returned while serializing or deserializing a [`SceneDocument`].
#[derive(Clone, Debug, PartialEq)]
pub enum SerializeError {
    /// Input JSON exceeded [`MAX_JSON_BYTES`] or the maximum JSON nesting depth (`64`).
    LimitExceeded(&'static str),
    /// Malformed JSON syntax at byte offset.
    Parse {
        /// Byte offset where parsing failed.
        offset: usize,
        /// Human-readable error detail.
        message: String,
    },
    /// Missing or mismatched field in the scene JSON schema.
    Schema(String),
    /// Non-finite floating-point value cannot be represented in strict JSON.
    NonFiniteValue(&'static str),
    /// Reconstructing camera failed.
    Camera(CameraError),
    /// Reconstructing scene graph failed.
    Scene(SceneError),
    /// Reconstructing materials or render settings failed.
    Frame(FrameError),
    /// One entry of a list failed.
    Item {
        /// `materials` or `nodes`.
        list: &'static str,
        /// Position in the list.
        index: usize,
        /// What is wrong with it.
        error: Box<SerializeError>,
    },
}

impl fmt::Display for SerializeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::LimitExceeded(msg) => write!(f, "JSON limit exceeded: {msg}"),
            Self::Parse { offset, message } => {
                write!(f, "JSON parse error at byte {offset}: {message}")
            }
            Self::Schema(msg) => write!(f, "scene schema error: {msg}"),
            Self::NonFiniteValue(field) => write!(f, "non-finite float in field `{field}`"),
            Self::Camera(e) => write!(f, "camera error: {e}"),
            Self::Scene(e) => write!(f, "scene error: {e}"),
            Self::Frame(e) => write!(f, "frame error: {e}"),
            Self::Item { list, index, error } => write!(f, "{list}[{index}]: {error}"),
        }
    }
}

impl std::error::Error for SerializeError {}

fn at(list: &'static str, index: usize, error: impl Into<SerializeError>) -> SerializeError {
    SerializeError::Item {
        list,
        index,
        error: Box::new(error.into()),
    }
}

impl From<CameraError> for SerializeError {
    fn from(err: CameraError) -> Self {
        Self::Camera(err)
    }
}

impl From<SceneError> for SerializeError {
    fn from(err: SceneError) -> Self {
        Self::Scene(err)
    }
}

impl From<FrameError> for SerializeError {
    fn from(err: FrameError) -> Self {
        Self::Frame(err)
    }
}

/// Serializable perspective camera parameters.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SerializedCamera {
    /// World-space camera eye position.
    pub eye: [f32; 3],
    /// World-space camera look-at target.
    pub target: [f32; 3],
    /// World-space camera up vector.
    pub up: [f32; 3],
    /// Vertical field of view in radians.
    pub fov_y: f32,
    /// Viewport width/height aspect ratio.
    pub aspect: f32,
    /// Near clipping plane distance.
    pub near: f32,
    /// Far clipping plane distance.
    pub far: f32,
}

impl From<PerspectiveCamera> for SerializedCamera {
    fn from(cam: PerspectiveCamera) -> Self {
        let [near, far] = cam.clip_distances();
        Self {
            eye: cam.eye().to_array(),
            target: cam.target().to_array(),
            up: cam.up().to_array(),
            fov_y: cam.fov_y(),
            aspect: cam.aspect(),
            near,
            far,
        }
    }
}

fn vec3(a: [f32; 3]) -> Vec3 {
    Vec3::new(a[0], a[1], a[2])
}

/// Serializable directional sun light.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SerializedSun {
    /// World direction from surface to light.
    pub direction: [f32; 3],
    /// Linear RGB radiance.
    pub color: [f32; 3],
}

impl From<Sun> for SerializedSun {
    fn from(s: Sun) -> Self {
        Self {
            direction: s.direction.to_array(),
            color: s.color,
        }
    }
}

impl From<SerializedSun> for Sun {
    fn from(s: SerializedSun) -> Self {
        Self {
            direction: vec3(s.direction),
            color: s.color,
        }
    }
}

impl SerializedCamera {
    /// Reconstructs a validated [`PerspectiveCamera`].
    pub fn to_camera(self) -> Result<PerspectiveCamera, CameraError> {
        PerspectiveCamera::new(
            vec3(self.eye),
            vec3(self.target),
            vec3(self.up),
            self.fov_y,
            self.aspect,
            self.near,
            self.far,
        )
    }
}

/// Serializable scalar/vector PBR material factors.
#[derive(Clone, Debug, PartialEq)]
pub struct SerializedMaterial {
    /// Linear RGBA base color.
    pub base_color: [f32; 4],
    /// Metallic factor in `[0, 1]`.
    pub metallic: f32,
    /// Perceptual roughness in `[0, 1]`.
    pub roughness: f32,
    /// Linear RGB emissive radiance.
    pub emissive: [f32; 3],
    /// Unlit bypass flag.
    pub unlit: bool,
    /// Optional alpha mask cutoff.
    pub alpha_cutoff: Option<f32>,
    /// Explicit alpha blend flag.
    pub blend: bool,
    /// Normal scale factor.
    pub normal_scale: f32,
    /// Ambient occlusion strength.
    pub occlusion_strength: f32,
    /// Emissive intensity multiplier.
    pub emissive_strength: f32,
    /// Clearcoat factor.
    pub clearcoat: f32,
    /// Clearcoat roughness.
    pub clearcoat_roughness: f32,
    /// Fabric sheen RGB tint.
    pub sheen_color: [f32; 3],
    /// Fabric sheen roughness.
    pub sheen_roughness: f32,
    /// Iridescence strength.
    pub iridescence: f32,
    /// Iridescence IOR.
    pub iridescence_ior: f32,
    /// Iridescence thickness in nm.
    pub iridescence_thickness: f32,
    /// Dielectric IOR.
    pub ior: f32,
    /// Optical transmission factor.
    pub transmission: f32,
    /// Double-sided rendering flag.
    pub double_sided: bool,
}

impl From<&Material> for SerializedMaterial {
    fn from(m: &Material) -> Self {
        Self {
            base_color: m.base_color,
            metallic: m.metallic,
            roughness: m.roughness,
            emissive: m.emissive,
            unlit: m.unlit,
            alpha_cutoff: m.alpha_cutoff,
            blend: m.blend,
            normal_scale: m.normal_scale,
            occlusion_strength: m.occlusion_strength,
            emissive_strength: m.emissive_strength,
            clearcoat: m.clearcoat,
            clearcoat_roughness: m.clearcoat_roughness,
            sheen_color: m.sheen_color,
            sheen_roughness: m.sheen_roughness,
            iridescence: m.iridescence,
            iridescence_ior: m.iridescence_ior,
            iridescence_thickness: m.iridescence_thickness,
            ior: m.ior,
            transmission: m.transmission,
            double_sided: m.double_sided,
        }
    }
}

impl SerializedMaterial {
    /// Converts into a validated [`Material`].
    pub fn to_material(&self) -> Result<Material, FrameError> {
        let mat = Material {
            base_color: self.base_color,
            metallic: self.metallic,
            roughness: self.roughness,
            emissive: self.emissive,
            unlit: self.unlit,
            alpha_cutoff: self.alpha_cutoff,
            blend: self.blend,
            normal_scale: self.normal_scale,
            occlusion_strength: self.occlusion_strength,
            emissive_strength: self.emissive_strength,
            clearcoat: self.clearcoat,
            clearcoat_roughness: self.clearcoat_roughness,
            sheen_color: self.sheen_color,
            sheen_roughness: self.sheen_roughness,
            iridescence: self.iridescence,
            iridescence_ior: self.iridescence_ior,
            iridescence_thickness: self.iridescence_thickness,
            ior: self.ior,
            transmission: self.transmission,
            double_sided: self.double_sided,
            ..Default::default()
        };
        mat.validate()?;
        Ok(mat)
    }
}

/// Serializable scene graph node entry.
#[derive(Clone, Debug, PartialEq)]
pub struct SerializedNode {
    /// Human-readable node name.
    pub name: String,
    /// Optional index of parent node inside [`SceneDocument::nodes`].
    pub parent: Option<usize>,
    /// Visibility flag.
    pub visible: bool,
    /// Local translation `[x, y, z]`.
    pub translation: [f32; 3],
    /// Local rotation quaternion `[x, y, z, w]`.
    pub rotation: [f32; 4],
    /// Local non-uniform scale `[x, y, z]`.
    pub scale: [f32; 3],
    /// Optional index into [`SceneDocument::materials`].
    pub material: Option<usize>,
    /// Optional built-in shape, one of [`PRIMITIVES`]. Imported geometry is not stored.
    pub primitive: Option<String>,
}

/// Complete deterministic JSON-serializable Tria.rs scene snapshot.
#[derive(Clone, Debug, PartialEq)]
pub struct SceneDocument {
    /// Schema format version (`"1.0.0"`).
    pub version: String,
    /// Perspective camera configuration.
    pub camera: SerializedCamera,
    /// Linear RGBA clear color.
    pub clear: [f32; 4],
    /// Elapsed scene time in seconds.
    pub time: f32,
    /// Optional directional sun light.
    pub sun: Option<SerializedSun>,
    /// Punctual point lights.
    pub points: Vec<PointLight>,
    /// Focused spotlights.
    pub spots: Vec<SpotLight>,
    /// Atmospheric fog model.
    pub fog: Fog,
    /// Post-processing parameters.
    pub post_process: PostProcessConfig,
    /// Optional Cascaded Shadow Maps settings.
    pub csm: Option<CsmSettings>,
    /// Material library referenced by node indices.
    pub materials: Vec<SerializedMaterial>,
    /// Pre-order hierarchy of scene nodes.
    pub nodes: Vec<SerializedNode>,
}

impl SceneDocument {
    /// Captures a [`SceneDocument`] deterministically from an authoring [`Stage`] and camera.
    ///
    /// Material factors are extracted from the stage's draws (with `cull = false` so off-screen
    /// objects are preserved).
    pub fn from_stage(stage: &Stage, camera: PerspectiveCamera) -> Result<Self, SerializeError> {
        let vp = camera.view_projection_matrix()?;
        let frame = stage.extract(vp, camera.eye(), false)?;

        let mut materials: Vec<SerializedMaterial> = Vec::new();
        let mut node_material_idx: HashMap<NodeId, usize> = HashMap::new();
        for draw in &frame.draws {
            node_material_idx.entry(draw.node).or_insert_with(|| {
                let idx = materials.len();
                materials.push(SerializedMaterial::from(draw.material.as_ref()));
                idx
            });
        }

        let world_nodes = stage.scene.world_nodes()?;
        let mut id_to_idx: HashMap<NodeId, usize> = HashMap::with_capacity(world_nodes.len());
        let mut nodes = Vec::with_capacity(world_nodes.len());
        for wn in &world_nodes {
            let Some(node) = stage.scene.node(wn.id) else {
                continue;
            };
            let idx = nodes.len();
            id_to_idx.insert(wn.id, idx);
            let parent = node.parent().and_then(|p| id_to_idx.get(&p).copied());
            let t = node.transform();
            let q = t.rotation();
            nodes.push(SerializedNode {
                name: node.name().to_string(),
                parent,
                visible: node.is_visible(),
                translation: t.translation().to_array(),
                rotation: [q.x, q.y, q.z, q.w],
                scale: t.scale().to_array(),
                material: node_material_idx.get(&wn.id).copied(),
                primitive: None,
            });
        }

        Ok(Self {
            version: "1.0.0".to_string(),
            camera: SerializedCamera::from(camera),
            clear: frame.clear,
            time: stage.time,
            sun: stage.lights.sun.map(SerializedSun::from),
            points: stage.lights.points.clone(),
            spots: stage.lights.spots.clone(),
            fog: stage.lights.fog,
            post_process: stage.post_process,
            csm: stage.csm,
            materials,
            nodes,
        })
    }

    /// Reconstructs a [`Stage`] and [`PerspectiveCamera`] from this document.
    pub fn into_stage(&self) -> Result<(Stage, PerspectiveCamera), SerializeError> {
        let camera = self.camera.to_camera()?;
        self.post_process.validate()?;
        if let Some(csm) = &self.csm {
            csm.validate()?;
        }

        let mut stage = Stage::default();
        stage.time = self.time;
        stage.lights.sun = self.sun.map(Sun::from);
        stage.lights.points = self.points.clone();
        stage.lights.spots = self.spots.clone();
        stage.lights.fog = self.fog;
        stage.post_process = self.post_process;
        stage.csm = self.csm;

        let mut mat_handles = Vec::with_capacity(self.materials.len());
        for (i, sm) in self.materials.iter().enumerate() {
            let mat = sm.to_material().map_err(|e| at("materials", i, e))?;
            mat_handles.push(stage.materials.insert(mat));
        }

        let mut created_ids: Vec<NodeId> = Vec::with_capacity(self.nodes.len());
        for (i, sn) in self.nodes.iter().enumerate() {
            let mut node = Node::new(sn.name.clone());
            node.set_visible(sn.visible);
            let q = Quat::new(
                sn.rotation[3],
                sn.rotation[0],
                sn.rotation[1],
                sn.rotation[2],
            );
            *node.transform_mut() = Transform::new(vec3(sn.translation), q, vec3(sn.scale));
            let id = match sn.parent {
                None => stage.scene.add_root(node),
                Some(parent) => {
                    let parent_id = *created_ids.get(parent).ok_or_else(|| {
                        SerializeError::Schema(format!(
                            "nodes[{i}].parent is {parent}, expected the index of an earlier node"
                        ))
                    })?;
                    stage.scene.add_child(parent_id, node)
                }
            }
            .map_err(|e| at("nodes", i, e))?;
            created_ids.push(id);

            if let Some(prim) = &sn.primitive {
                let mesh = primitive_mesh(prim).ok_or_else(|| {
                    SerializeError::Schema(format!(
                        "nodes[{i}].primitive is `{prim}`, use one of {}",
                        PRIMITIVES.join(", ")
                    ))
                })?;
                let mesh_h = stage.meshes.insert(mesh);
                let mat_h = match sn.material {
                    Some(mi) => *mat_handles.get(mi).ok_or_else(|| {
                        SerializeError::Schema(format!(
                            "nodes[{i}].material is {mi}, but the scene has {} materials",
                            mat_handles.len()
                        ))
                    })?,
                    None => stage.materials.insert(Material::default()),
                };
                stage.attach(id, mesh_h, mat_h)?;
            }
        }

        Ok((stage, camera))
    }

    /// Serializes this scene document into deterministic canonical JSON.
    pub fn to_json(&self) -> Result<String, SerializeError> {
        let mut out = String::with_capacity(2048);
        out.push('{');
        write_kv_str(&mut out, "version", &self.version, false);

        out.push_str(",\"camera\":{");
        write_kv_f32_arr(&mut out, "eye", &self.camera.eye, false)?;
        write_kv_f32_arr(&mut out, "target", &self.camera.target, true)?;
        write_kv_f32_arr(&mut out, "up", &self.camera.up, true)?;
        write_kv_f32(&mut out, "fov_y", self.camera.fov_y, true)?;
        write_kv_f32(&mut out, "aspect", self.camera.aspect, true)?;
        write_kv_f32(&mut out, "near", self.camera.near, true)?;
        write_kv_f32(&mut out, "far", self.camera.far, true)?;
        out.push('}');

        write_kv_f32_arr(&mut out, "clear", &self.clear, true)?;
        write_kv_f32(&mut out, "time", self.time, true)?;

        out.push_str(",\"sun\":");
        match self.sun {
            None => out.push_str("null"),
            Some(sun) => {
                out.push('{');
                write_kv_f32_arr(&mut out, "direction", &sun.direction, false)?;
                write_kv_f32_arr(&mut out, "color", &sun.color, true)?;
                out.push('}');
            }
        }

        out.push_str(",\"points\":[");
        for (i, pt) in self.points.iter().enumerate() {
            if i > 0 {
                out.push(',');
            }
            out.push('{');
            write_kv_f32_arr(&mut out, "position", &pt.position.to_array(), false)?;
            write_kv_f32_arr(&mut out, "color", &pt.color, true)?;
            write_kv_f32(&mut out, "intensity", pt.intensity, true)?;
            write_kv_f32(&mut out, "range", pt.range, true)?;
            out.push('}');
        }
        out.push(']');

        out.push_str(",\"spots\":[");
        for (i, sp) in self.spots.iter().enumerate() {
            if i > 0 {
                out.push(',');
            }
            out.push('{');
            write_kv_f32_arr(&mut out, "position", &sp.position.to_array(), false)?;
            write_kv_f32_arr(&mut out, "direction", &sp.direction.to_array(), true)?;
            write_kv_f32_arr(&mut out, "color", &sp.color, true)?;
            write_kv_f32(&mut out, "intensity", sp.intensity, true)?;
            write_kv_f32(&mut out, "range", sp.range, true)?;
            write_kv_f32(&mut out, "inner_angle", sp.inner_angle, true)?;
            write_kv_f32(&mut out, "outer_angle", sp.outer_angle, true)?;
            out.push('}');
        }
        out.push(']');

        out.push_str(",\"fog\":");
        match self.fog {
            Fog::None => out.push_str("{\"mode\":\"none\"}"),
            Fog::Linear { color, near, far } => {
                out.push_str("{\"mode\":\"linear\"");
                write_kv_f32_arr(&mut out, "color", &color, true)?;
                write_kv_f32(&mut out, "near", near, true)?;
                write_kv_f32(&mut out, "far", far, true)?;
                out.push('}');
            }
            Fog::Exp { color, density } => {
                out.push_str("{\"mode\":\"exp\"");
                write_kv_f32_arr(&mut out, "color", &color, true)?;
                write_kv_f32(&mut out, "density", density, true)?;
                out.push('}');
            }
            Fog::Exp2 { color, density } => {
                out.push_str("{\"mode\":\"exp2\"");
                write_kv_f32_arr(&mut out, "color", &color, true)?;
                write_kv_f32(&mut out, "density", density, true)?;
                out.push('}');
            }
        }

        out.push_str(",\"post_process\":{");
        write_kv_bool(
            &mut out,
            "bloom_enabled",
            self.post_process.bloom_enabled,
            false,
        );
        write_kv_f32(
            &mut out,
            "bloom_threshold",
            self.post_process.bloom_threshold,
            true,
        )?;
        write_kv_f32(
            &mut out,
            "bloom_intensity",
            self.post_process.bloom_intensity,
            true,
        )?;
        write_kv_bool(
            &mut out,
            "ssao_enabled",
            self.post_process.ssao_enabled,
            true,
        );
        write_kv_f32(&mut out, "ssao_radius", self.post_process.ssao_radius, true)?;
        write_kv_f32(&mut out, "ssao_bias", self.post_process.ssao_bias, true)?;
        write_kv_f32(
            &mut out,
            "ssao_intensity",
            self.post_process.ssao_intensity,
            true,
        )?;
        write_kv_f32(&mut out, "exposure", self.post_process.exposure, true)?;
        write_kv_f32(&mut out, "vignette", self.post_process.vignette, true)?;
        write_kv_f32(
            &mut out,
            "chromatic_aberration",
            self.post_process.chromatic_aberration,
            true,
        )?;
        write_kv_str(
            &mut out,
            "tone_map",
            tone_map_to_str(self.post_process.tone_map),
            true,
        );
        write_kv_bool(
            &mut out,
            "fxaa_enabled",
            self.post_process.fxaa_enabled,
            true,
        );
        write_kv_bool(&mut out, "taa_enabled", self.post_process.taa_enabled, true);
        write_kv_f32(&mut out, "taa_blend", self.post_process.taa_blend, true)?;
        write_kv_bool(&mut out, "ssr_enabled", self.post_process.ssr_enabled, true);
        write_kv_f32(
            &mut out,
            "ssr_intensity",
            self.post_process.ssr_intensity,
            true,
        )?;
        write_kv_f32(
            &mut out,
            "ssr_max_distance",
            self.post_process.ssr_max_distance,
            true,
        )?;
        write_kv_bool(
            &mut out,
            "volumetric_fog_enabled",
            self.post_process.volumetric_fog_enabled,
            true,
        );
        write_kv_f32(
            &mut out,
            "volumetric_fog_density",
            self.post_process.volumetric_fog_density,
            true,
        )?;
        write_kv_f32(
            &mut out,
            "volumetric_fog_anisotropy",
            self.post_process.volumetric_fog_anisotropy,
            true,
        )?;
        out.push('}');

        out.push_str(",\"csm\":");
        match self.csm {
            None => out.push_str("null"),
            Some(csm) => {
                out.push('{');
                let _ = write!(out, "\"cascade_count\":{}", csm.cascade_count);
                write_kv_f32(&mut out, "lambda", csm.lambda, true)?;
                let _ = write!(out, ",\"resolution\":{}", csm.resolution);
                write_kv_f32(&mut out, "max_distance", csm.max_distance, true)?;
                write_kv_f32(&mut out, "depth_bias", csm.depth_bias, true)?;
                write_kv_f32(&mut out, "normal_bias", csm.normal_bias, true)?;
                out.push('}');
            }
        }

        out.push_str(",\"materials\":[");
        for (i, m) in self.materials.iter().enumerate() {
            if i > 0 {
                out.push(',');
            }
            out.push('{');
            write_kv_f32_arr(&mut out, "base_color", &m.base_color, false)?;
            write_kv_f32(&mut out, "metallic", m.metallic, true)?;
            write_kv_f32(&mut out, "roughness", m.roughness, true)?;
            write_kv_f32_arr(&mut out, "emissive", &m.emissive, true)?;
            write_kv_bool(&mut out, "unlit", m.unlit, true);
            out.push_str(",\"alpha_cutoff\":");
            match m.alpha_cutoff {
                None => out.push_str("null"),
                Some(v) => write_f32(&mut out, "alpha_cutoff", v)?,
            }
            write_kv_bool(&mut out, "blend", m.blend, true);
            write_kv_f32(&mut out, "normal_scale", m.normal_scale, true)?;
            write_kv_f32(&mut out, "occlusion_strength", m.occlusion_strength, true)?;
            write_kv_f32(&mut out, "emissive_strength", m.emissive_strength, true)?;
            write_kv_f32(&mut out, "clearcoat", m.clearcoat, true)?;
            write_kv_f32(&mut out, "clearcoat_roughness", m.clearcoat_roughness, true)?;
            write_kv_f32_arr(&mut out, "sheen_color", &m.sheen_color, true)?;
            write_kv_f32(&mut out, "sheen_roughness", m.sheen_roughness, true)?;
            write_kv_f32(&mut out, "iridescence", m.iridescence, true)?;
            write_kv_f32(&mut out, "iridescence_ior", m.iridescence_ior, true)?;
            write_kv_f32(
                &mut out,
                "iridescence_thickness",
                m.iridescence_thickness,
                true,
            )?;
            write_kv_f32(&mut out, "ior", m.ior, true)?;
            write_kv_f32(&mut out, "transmission", m.transmission, true)?;
            write_kv_bool(&mut out, "double_sided", m.double_sided, true);
            out.push('}');
        }
        out.push(']');

        out.push_str(",\"nodes\":[");
        for (i, n) in self.nodes.iter().enumerate() {
            if i > 0 {
                out.push(',');
            }
            out.push('{');
            write_kv_str(&mut out, "name", &n.name, false);
            out.push_str(",\"parent\":");
            match n.parent {
                None => out.push_str("null"),
                Some(p) => {
                    let _ = write!(out, "{p}");
                }
            }
            write_kv_bool(&mut out, "visible", n.visible, true);
            write_kv_f32_arr(&mut out, "translation", &n.translation, true)?;
            write_kv_f32_arr(&mut out, "rotation", &n.rotation, true)?;
            write_kv_f32_arr(&mut out, "scale", &n.scale, true)?;
            out.push_str(",\"material\":");
            match n.material {
                None => out.push_str("null"),
                Some(m) => {
                    let _ = write!(out, "{m}");
                }
            }
            out.push_str(",\"primitive\":");
            match &n.primitive {
                None => out.push_str("null"),
                Some(p) => write_json_str(&mut out, p),
            }
            out.push('}');
        }
        out.push(']');

        out.push('}');
        Ok(out)
    }

    /// Parses and validates a [`SceneDocument`] from a JSON string.
    ///
    /// Any field may be left out and then takes the engine default, so a scene can be
    /// a few lines long. A misspelled field or a wrong type is an error that gives the
    /// full path and, for a near miss, the intended name. [`SceneDocument::json_schema`]
    /// describes every field.
    ///
    /// ```
    /// use tria::serialize::SceneDocument;
    /// let scene = r#"{"nodes": [{"name": "ball", "primitive": "sphere"}]}"#;
    /// let (stage, _camera) = SceneDocument::from_json(scene).unwrap().into_stage().unwrap();
    /// assert_eq!(stage.scene.len(), 1);
    ///
    /// let typo = r#"{"nodes": [], "materials": [{"roughnes": 0.2}]}"#;
    /// assert_eq!(
    ///     SceneDocument::from_json(typo).unwrap_err().to_string(),
    ///     "scene schema error: unknown field `materials[0].roughnes`, did you mean `roughness`?"
    /// );
    /// ```
    pub fn from_json(input: &str) -> Result<Self, SerializeError> {
        if input.len() > MAX_JSON_BYTES {
            return Err(SerializeError::LimitExceeded("input exceeds 16 MiB"));
        }
        let root = schema::complete(parse(input)?)?;
        let obj = root.as_object("scene")?;
        let version = req_str(obj, "version")?.to_string();

        let cam_obj = req_obj(obj, "camera")?;
        let camera = SerializedCamera {
            eye: req_f32_arr::<3>(cam_obj, "eye")?,
            target: req_f32_arr::<3>(cam_obj, "target")?,
            up: req_f32_arr::<3>(cam_obj, "up")?,
            fov_y: req_f32(cam_obj, "fov_y")?,
            aspect: req_f32(cam_obj, "aspect")?,
            near: req_f32(cam_obj, "near")?,
            far: req_f32(cam_obj, "far")?,
        };

        let clear = req_f32_arr::<4>(obj, "clear")?;
        let time = req_f32(obj, "time")?;

        let sun = match obj.get("sun") {
            None | Some(JsonValue::Null) => None,
            Some(v) => {
                let o = v.as_object("sun")?;
                Some(SerializedSun {
                    direction: req_f32_arr::<3>(o, "direction")?,
                    color: req_f32_arr::<3>(o, "color")?,
                })
            }
        };

        let mut points = Vec::new();
        if let Some(arr) = opt_arr(obj, "points")? {
            for item in arr {
                let o = item.as_object("points[]")?;
                points.push(PointLight {
                    position: vec3(req_f32_arr::<3>(o, "position")?),
                    color: req_f32_arr::<3>(o, "color")?,
                    intensity: req_f32(o, "intensity")?,
                    range: req_f32(o, "range")?,
                });
            }
        }

        let mut spots = Vec::new();
        if let Some(arr) = opt_arr(obj, "spots")? {
            for item in arr {
                let o = item.as_object("spots[]")?;
                spots.push(SpotLight {
                    position: vec3(req_f32_arr::<3>(o, "position")?),
                    direction: vec3(req_f32_arr::<3>(o, "direction")?),
                    color: req_f32_arr::<3>(o, "color")?,
                    intensity: req_f32(o, "intensity")?,
                    range: req_f32(o, "range")?,
                    inner_angle: req_f32(o, "inner_angle")?,
                    outer_angle: req_f32(o, "outer_angle")?,
                });
            }
        }

        let fog_obj = req_obj(obj, "fog")?;
        let fog = match req_str(fog_obj, "mode")? {
            "none" => Fog::None,
            "linear" => Fog::Linear {
                color: req_f32_arr::<3>(fog_obj, "color")?,
                near: req_f32(fog_obj, "near")?,
                far: req_f32(fog_obj, "far")?,
            },
            "exp" => Fog::Exp {
                color: req_f32_arr::<3>(fog_obj, "color")?,
                density: req_f32(fog_obj, "density")?,
            },
            "exp2" => Fog::Exp2 {
                color: req_f32_arr::<3>(fog_obj, "color")?,
                density: req_f32(fog_obj, "density")?,
            },
            other => {
                return Err(SerializeError::Schema(format!(
                    "unknown fog mode `{other}`"
                )));
            }
        };

        let pp_obj = req_obj(obj, "post_process")?;
        let pp_def = PostProcessConfig::default();
        let post_process = PostProcessConfig {
            bloom_enabled: req_bool(pp_obj, "bloom_enabled")?,
            bloom_threshold: req_f32(pp_obj, "bloom_threshold")?,
            bloom_intensity: req_f32(pp_obj, "bloom_intensity")?,
            ssao_enabled: req_bool(pp_obj, "ssao_enabled")?,
            ssao_radius: req_f32(pp_obj, "ssao_radius")?,
            ssao_bias: req_f32(pp_obj, "ssao_bias")?,
            ssao_intensity: req_f32(pp_obj, "ssao_intensity")?,
            exposure: req_f32(pp_obj, "exposure")?,
            vignette: req_f32(pp_obj, "vignette")?,
            chromatic_aberration: req_f32(pp_obj, "chromatic_aberration")?,
            tone_map: str_to_tone_map(req_str(pp_obj, "tone_map")?)?,
            fxaa_enabled: req_bool(pp_obj, "fxaa_enabled")?,
            taa_enabled: if pp_obj.contains_key("taa_enabled") {
                req_bool(pp_obj, "taa_enabled")?
            } else {
                pp_def.taa_enabled
            },
            taa_blend: if pp_obj.contains_key("taa_blend") {
                req_f32(pp_obj, "taa_blend")?
            } else {
                pp_def.taa_blend
            },
            ssr_enabled: if pp_obj.contains_key("ssr_enabled") {
                req_bool(pp_obj, "ssr_enabled")?
            } else {
                pp_def.ssr_enabled
            },
            ssr_intensity: if pp_obj.contains_key("ssr_intensity") {
                req_f32(pp_obj, "ssr_intensity")?
            } else {
                pp_def.ssr_intensity
            },
            ssr_max_distance: if pp_obj.contains_key("ssr_max_distance") {
                req_f32(pp_obj, "ssr_max_distance")?
            } else {
                pp_def.ssr_max_distance
            },
            volumetric_fog_enabled: if pp_obj.contains_key("volumetric_fog_enabled") {
                req_bool(pp_obj, "volumetric_fog_enabled")?
            } else {
                pp_def.volumetric_fog_enabled
            },
            volumetric_fog_density: if pp_obj.contains_key("volumetric_fog_density") {
                req_f32(pp_obj, "volumetric_fog_density")?
            } else {
                pp_def.volumetric_fog_density
            },
            volumetric_fog_anisotropy: if pp_obj.contains_key("volumetric_fog_anisotropy") {
                req_f32(pp_obj, "volumetric_fog_anisotropy")?
            } else {
                pp_def.volumetric_fog_anisotropy
            },
        };

        let csm = match obj.get("csm") {
            None | Some(JsonValue::Null) => None,
            Some(v) => {
                let o = v.as_object("csm")?;
                Some(CsmSettings {
                    cascade_count: req_usize(o, "cascade_count")?,
                    lambda: req_f32(o, "lambda")?,
                    resolution: req_u32(o, "resolution")?,
                    max_distance: req_f32(o, "max_distance")?,
                    depth_bias: req_f32(o, "depth_bias")?,
                    normal_bias: req_f32(o, "normal_bias")?,
                })
            }
        };

        let mut materials = Vec::new();
        if let Some(arr) = opt_arr(obj, "materials")? {
            for item in arr {
                let o = item.as_object("materials[]")?;
                let alpha_cutoff = match o.get("alpha_cutoff") {
                    None | Some(JsonValue::Null) => None,
                    Some(_) => Some(req_f32(o, "alpha_cutoff")?),
                };
                materials.push(SerializedMaterial {
                    base_color: req_f32_arr::<4>(o, "base_color")?,
                    metallic: req_f32(o, "metallic")?,
                    roughness: req_f32(o, "roughness")?,
                    emissive: req_f32_arr::<3>(o, "emissive")?,
                    unlit: req_bool(o, "unlit")?,
                    alpha_cutoff,
                    blend: req_bool(o, "blend")?,
                    normal_scale: req_f32(o, "normal_scale")?,
                    occlusion_strength: req_f32(o, "occlusion_strength")?,
                    emissive_strength: req_f32(o, "emissive_strength")?,
                    clearcoat: req_f32(o, "clearcoat")?,
                    clearcoat_roughness: req_f32(o, "clearcoat_roughness")?,
                    sheen_color: req_f32_arr::<3>(o, "sheen_color")?,
                    sheen_roughness: req_f32(o, "sheen_roughness")?,
                    iridescence: req_f32(o, "iridescence")?,
                    iridescence_ior: req_f32(o, "iridescence_ior")?,
                    iridescence_thickness: req_f32(o, "iridescence_thickness")?,
                    ior: req_f32(o, "ior")?,
                    transmission: req_f32(o, "transmission")?,
                    double_sided: req_bool(o, "double_sided")?,
                });
            }
        }

        let mut nodes = Vec::new();
        if let Some(arr) = opt_arr(obj, "nodes")? {
            for item in arr {
                let o = item.as_object("nodes[]")?;
                let parent = match o.get("parent") {
                    None | Some(JsonValue::Null) => None,
                    Some(_) => Some(req_usize(o, "parent")?),
                };
                let material = match o.get("material") {
                    None | Some(JsonValue::Null) => None,
                    Some(_) => Some(req_usize(o, "material")?),
                };
                let primitive = match o.get("primitive") {
                    None | Some(JsonValue::Null) => None,
                    Some(_) => Some(req_str(o, "primitive")?.to_string()),
                };
                nodes.push(SerializedNode {
                    name: req_str(o, "name")?.to_string(),
                    parent,
                    visible: req_bool(o, "visible")?,
                    translation: req_f32_arr::<3>(o, "translation")?,
                    rotation: req_f32_arr::<4>(o, "rotation")?,
                    scale: req_f32_arr::<3>(o, "scale")?,
                    material,
                    primitive,
                });
            }
        }

        Ok(Self {
            version,
            camera,
            clear,
            time,
            sun,
            points,
            spots,
            fog,
            post_process,
            csm,
            materials,
            nodes,
        })
    }
}

fn tone_map_to_str(mode: ToneMapMode) -> &'static str {
    match mode {
        ToneMapMode::Aces => "aces",
        ToneMapMode::AgX => "agx",
        ToneMapMode::Reinhard => "reinhard",
        ToneMapMode::Linear => "linear",
    }
}

fn str_to_tone_map(s: &str) -> Result<ToneMapMode, SerializeError> {
    match s {
        "aces" => Ok(ToneMapMode::Aces),
        "agx" => Ok(ToneMapMode::AgX),
        "reinhard" => Ok(ToneMapMode::Reinhard),
        "linear" => Ok(ToneMapMode::Linear),
        other => Err(SerializeError::Schema(format!(
            "unknown tone_map mode `{other}`"
        ))),
    }
}

fn write_f32(out: &mut String, field: &'static str, v: f32) -> Result<(), SerializeError> {
    if !v.is_finite() {
        return Err(SerializeError::NonFiniteValue(field));
    }
    let clean = if v == 0.0 { 0.0 } else { v };
    let _ = write!(out, "{clean}");
    Ok(())
}

fn write_kv_str(out: &mut String, key: &str, val: &str, comma: bool) {
    if comma {
        out.push(',');
    }
    write_json_str(out, key);
    out.push(':');
    write_json_str(out, val);
}

fn write_kv_bool(out: &mut String, key: &str, val: bool, comma: bool) {
    if comma {
        out.push(',');
    }
    write_json_str(out, key);
    out.push(':');
    out.push_str(if val { "true" } else { "false" });
}

fn write_kv_f32(
    out: &mut String,
    key: &'static str,
    val: f32,
    comma: bool,
) -> Result<(), SerializeError> {
    if comma {
        out.push(',');
    }
    write_json_str(out, key);
    out.push(':');
    write_f32(out, key, val)
}

fn write_kv_f32_arr(
    out: &mut String,
    key: &'static str,
    vals: &[f32],
    comma: bool,
) -> Result<(), SerializeError> {
    if comma {
        out.push(',');
    }
    write_json_str(out, key);
    out.push_str(":[");
    for (i, &v) in vals.iter().enumerate() {
        if i > 0 {
            out.push(',');
        }
        write_f32(out, key, v)?;
    }
    out.push(']');
    Ok(())
}

fn req_obj<'a>(
    map: &'a HashMap<String, JsonValue>,
    key: &str,
) -> Result<&'a HashMap<String, JsonValue>, SerializeError> {
    map.get(key)
        .ok_or_else(|| SerializeError::Schema(format!("missing field `{key}`")))?
        .as_object(key)
}

fn opt_arr<'a>(
    map: &'a HashMap<String, JsonValue>,
    key: &str,
) -> Result<Option<&'a [JsonValue]>, SerializeError> {
    match map.get(key) {
        None | Some(JsonValue::Null) => Ok(None),
        Some(JsonValue::Array(a)) => Ok(Some(a.as_slice())),
        _ => Err(SerializeError::Schema(format!("expected array `{key}`"))),
    }
}

fn req_str<'a>(map: &'a HashMap<String, JsonValue>, key: &str) -> Result<&'a str, SerializeError> {
    match map.get(key) {
        Some(JsonValue::String(s)) => Ok(s.as_str()),
        _ => Err(SerializeError::Schema(format!("expected string `{key}`"))),
    }
}

fn req_bool(map: &HashMap<String, JsonValue>, key: &str) -> Result<bool, SerializeError> {
    match map.get(key) {
        Some(JsonValue::Bool(b)) => Ok(*b),
        _ => Err(SerializeError::Schema(format!("expected bool `{key}`"))),
    }
}

fn req_f32(map: &HashMap<String, JsonValue>, key: &str) -> Result<f32, SerializeError> {
    match map.get(key) {
        Some(JsonValue::Number(n)) if (*n as f32).is_finite() => Ok(*n as f32),
        _ => Err(SerializeError::Schema(format!("expected number `{key}`"))),
    }
}

fn req_u32(map: &HashMap<String, JsonValue>, key: &str) -> Result<u32, SerializeError> {
    match map.get(key) {
        Some(JsonValue::Number(n)) if *n >= 0.0 && *n <= f64::from(u32::MAX) => Ok(*n as u32),
        _ => Err(SerializeError::Schema(format!("expected u32 `{key}`"))),
    }
}

fn req_usize(map: &HashMap<String, JsonValue>, key: &str) -> Result<usize, SerializeError> {
    match map.get(key) {
        Some(JsonValue::Number(n)) if *n >= 0.0 => Ok(*n as usize),
        _ => Err(SerializeError::Schema(format!("expected usize `{key}`"))),
    }
}

fn req_f32_arr<const N: usize>(
    map: &HashMap<String, JsonValue>,
    key: &str,
) -> Result<[f32; N], SerializeError> {
    let arr = match map.get(key) {
        Some(JsonValue::Array(a)) if a.len() == N => a,
        _ => {
            return Err(SerializeError::Schema(format!(
                "expected array of {N} floats `{key}`"
            )));
        }
    };
    let mut out = [0.0_f32; N];
    for (dst, item) in out.iter_mut().zip(arr) {
        match item {
            JsonValue::Number(n) if (*n as f32).is_finite() => *dst = *n as f32,
            _ => {
                return Err(SerializeError::Schema(format!(
                    "expected finite float inside `{key}`"
                )));
            }
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn deterministic_json_roundtrip_preserves_hierarchy_lights_fog_and_post() {
        let mut stage = Stage::default();
        stage.time = 3.25;
        stage.csm = Some(CsmSettings::default());
        stage.post_process = PostProcessConfig::cinematic();
        stage.lights.fog = Fog::Exp2 {
            color: [0.05, 0.07, 0.1],
            density: 0.04,
        };
        stage.lights.points.push(PointLight {
            position: Vec3::new(1.0, 2.0, 3.0),
            color: [1.0, 0.8, 0.5],
            intensity: 12.0,
            range: 20.0,
        });
        stage.lights.spots.push(SpotLight {
            position: Vec3::new(-2.0, 5.0, 1.0),
            direction: Vec3::new(0.2, -1.0, 0.0),
            color: [0.6, 0.8, 1.0],
            intensity: 9.0,
            range: 25.0,
            inner_angle: 0.25,
            outer_angle: 0.65,
        });

        let root = stage.scene.add_root(Node::new("root_\"rig\"")).unwrap();
        let mut child_node = Node::new("hero");
        *child_node.transform_mut() = Transform::new(
            Vec3::new(1.5, 0.5, -2.0),
            Quat::from_axis_angle(Vec3::Y, 0.5).unwrap(),
            Vec3::new(1.0, 2.0, 1.0),
        );
        let child = stage.scene.add_child(root, child_node).unwrap();
        let mesh = stage
            .meshes
            .insert(MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
        let mat = stage.materials.insert(Material {
            base_color: [0.75, 0.25, 0.125, 1.0],
            metallic: 0.5,
            roughness: 0.25,
            clearcoat: 0.5,
            iridescence: 0.25,
            double_sided: true,
            ..Default::default()
        });
        stage.attach(child, mesh, mat).unwrap();

        let cam = PerspectiveCamera::new(
            Vec3::new(0.0, 2.0, 6.0),
            Vec3::ZERO,
            Vec3::Y,
            1.0,
            16.0 / 9.0,
            0.1,
            100.0,
        )
        .unwrap();

        let mut doc = SceneDocument::from_stage(&stage, cam).unwrap();
        doc.nodes[1].primitive = Some("box".to_string());

        let json_a = doc.to_json().unwrap();
        let json_b = doc.to_json().unwrap();
        assert_eq!(
            json_a, json_b,
            "serialization must be bitwise deterministic"
        );

        let parsed = SceneDocument::from_json(&json_a).unwrap();
        assert_eq!(parsed, doc);

        let (restored_stage, restored_cam) = parsed.into_stage().unwrap();
        assert_eq!(restored_stage.lights.points.len(), 1);
        assert_eq!(restored_stage.lights.spots.len(), 1);
        assert_eq!(restored_stage.lights.fog, stage.lights.fog);
        assert_eq!(restored_stage.post_process, stage.post_process);
        assert_eq!(restored_stage.csm, stage.csm);
        assert_eq!(restored_cam.eye(), cam.eye());
        let world = restored_stage.scene.world_nodes().unwrap();
        assert_eq!(world.len(), 2);
        assert_eq!(world[1].parent, Some(world[0].id));
        let frame = restored_stage
            .frame(
                restored_cam.view_projection_matrix().unwrap(),
                restored_cam.eye(),
            )
            .unwrap();
        assert_eq!(frame.draws.len(), 1);
    }

    #[test]
    fn rejects_malformed_json_and_non_finite_values() {
        assert!(SceneDocument::from_json("{invalid").is_err());
        assert!(SceneDocument::from_json("{\"version\":\"1.0.0\"}").is_err());
        let cam = PerspectiveCamera::new(
            Vec3::new(0.0, 0.0, 4.0),
            Vec3::ZERO,
            Vec3::Y,
            1.0,
            1.0,
            0.1,
            50.0,
        )
        .unwrap();
        let mut doc = SceneDocument::from_stage(&Stage::default(), cam).unwrap();
        doc.time = f32::NAN;
        assert!(matches!(
            doc.to_json(),
            Err(SerializeError::NonFiniteValue("time"))
        ));
    }
}
