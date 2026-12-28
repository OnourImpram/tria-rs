//! Deterministic, zero-dependency JSON scene serialization and loading for Tria.rs.
//!
//! Captures and restores scene hierarchy (nodes, parent links, visibility, TRS transforms),
//! meshes, perspective camera, lighting rig (sun, point, spot, rectangle, hemisphere,
//! environment, fog) with its shadows, procedural sky, materials, Cascaded Shadow Maps settings,
//! and post-processing configuration. Image textures stay in files of their own, see
//! [`SerializedTexture`]. [`SceneDocument::from_stage_with_left_out`] names what a scene file
//! cannot hold.

use std::collections::HashMap;
use std::fmt;
use std::sync::{Arc, OnceLock};

mod fields;
mod mesh;
mod schema;

use tria_camera::{CameraError, PerspectiveCamera};
use tria_geometry::{MeshData, Solid, Vertex, polyhedron};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    Blending, ColorSpace, CsmSettings, DirectionalLight, EnvironmentLighting, EnvironmentMap,
    FieldIssue, Fog, Frame, FrameError, HemisphereLight, IblData, InstanceSet, LightShadow,
    LightingRig, LineStyle, Material, NodeShadows, PointLight, PointStyle, PostProcessConfig,
    RectAreaLight, ShadingModel, SpotLight, Stage, Sun, Texture, TextureTransform,
};
use tria_scene::{Node, NodeId, SceneError, Transform};

use crate::json::parse;
use fields::{member, read_lamps, write_lamps, write_member};

/// Largest JSON document that [`SceneDocument::from_json`] reads and
/// [`SceneDocument::to_json`] writes (64 MiB). A vertex with normal and UV takes about 100 bytes.
pub const MAX_JSON_BYTES: usize = 64 * 1024 * 1024;

/// Most spot and point lights with a shadow, as in [`LightingRig`].
const MAX_SHADOWS: [usize; 2] = [4, 2];

const DEFAULT_TOON_STEPS: u32 = 3;

/// Names accepted by [`primitive_mesh`] and [`SerializedNode::primitive`].
pub const PRIMITIVES: [&str; 16] = [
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
    "point",
];

/// Builds a unit-sized mesh by name. Size it with the node scale.
///
/// `box` has side 1, `sphere` radius 0.5, `plane` is 2 by 2 and faces +Z, `cylinder` has
/// radius 0.5 and height 1, `disc` and `ring` have radius 0.5 and face +Z. `point` is a
/// single point at the origin, which [`Material::point`] turns into a sprite. Returns `None` for
/// a name outside [`PRIMITIVES`].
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
        "point" => {
            let vertex = Vertex {
                position: Vec3::ZERO,
                normal: Vec3::Z,
                uv: [0.0; 2],
            };
            MeshData::from_points(vec![vertex], vec![0])
        }
        _ => return None,
    }
    .ok()
}

/// Name of the built-in shape that equals `mesh` in every vertex and index.
fn primitive_name(mesh: &MeshData) -> Option<&'static str> {
    static SHAPES: OnceLock<Vec<(&str, MeshData)>> = OnceLock::new();
    SHAPES
        .get_or_init(|| {
            let shapes = PRIMITIVES.iter();
            shapes
                .filter_map(|name| Some((*name, primitive_mesh(name)?)))
                .collect()
        })
        .iter()
        .find(|(_, shape)| shape == mesh)
        .map(|(name, _)| *name)
}

/// Errors returned while serializing or deserializing a [`SceneDocument`].
#[derive(Clone, Debug, PartialEq)]
pub enum SerializeError {
    /// JSON exceeded [`MAX_JSON_BYTES`], the nesting depth (`64`) or the number of values.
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
    /// The image file of a texture could not be used.
    Image {
        /// Place in the document, such as `materials[2].normal_texture.file`.
        path: String,
        /// The file as the document names it.
        file: String,
        /// What is wrong with it.
        reason: String,
    },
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
            Self::Image { path, file, reason } => {
                write!(f, "image error: `{path}` names `{file}`, which {reason}")
            }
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

/// Serializable analytical sky with the irradiance it casts, as in [`Stage::environment`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SerializedSky {
    /// Linear RGB radiance straight up.
    pub zenith: [f32; 3],
    /// Linear RGB radiance at the horizon.
    pub horizon: [f32; 3],
    /// Linear RGB radiance straight down.
    pub ground: [f32; 3],
    /// Reflection intensity multiplier.
    pub intensity: f32,
    /// Diffuse irradiance.
    pub sh9: EnvironmentLighting,
}

impl SerializedSky {
    /// The sky of `ibl`, or `None` when it is an image.
    fn new(ibl: &IblData) -> Option<Self> {
        match ibl.map {
            EnvironmentMap::ProceduralSky {
                zenith,
                horizon,
                ground,
            } => Some(Self {
                zenith,
                horizon,
                ground,
                intensity: ibl.intensity,
                sh9: ibl.sh9,
            }),
            EnvironmentMap::EquirectangularHdr { .. } => None,
        }
    }
}

impl From<SerializedSky> for IblData {
    fn from(sky: SerializedSky) -> Self {
        Self {
            map: EnvironmentMap::ProceduralSky {
                zenith: sky.zenith,
                horizon: sky.horizon,
                ground: sky.ground,
            },
            intensity: sky.intensity,
            sh9: sky.sh9,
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

/// Lighting model of a [`SerializedMaterial`], the `shading` field of a scene file.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum SerializedShading {
    /// [`ShadingModel::Standard`], unless `unlit` or `physical` asks for another one.
    #[default]
    Standard,
    /// [`ShadingModel::Physical`], the same as the `physical` field.
    Physical,
    /// [`ShadingModel::Unlit`], the same as the `unlit` field.
    Unlit,
    /// [`ShadingModel::Toon`] with [`SerializedMaterial::toon_steps`].
    Toon,
    /// [`ShadingModel::Matcap`].
    Matcap,
    /// [`ShadingModel::Normal`].
    Normal,
    /// [`ShadingModel::Depth`].
    Depth,
}

impl SerializedShading {
    /// Every model with its name in a scene file.
    const ALL: [(&str, Self); 7] = [
        ("standard", Self::Standard),
        ("physical", Self::Physical),
        ("unlit", Self::Unlit),
        ("toon", Self::Toon),
        ("matcap", Self::Matcap),
        ("normal", Self::Normal),
        ("depth", Self::Depth),
    ];
}

/// Image file of a material, with the transform of its texture coordinates.
///
/// The image repeats in both directions. This library never opens the file by itself. The caller
/// of [`SceneDocument::into_stage_with`] does, and decides where files may come from.
#[derive(Clone, Debug, PartialEq)]
pub struct SerializedTexture {
    /// Path relative to the folder of the scene file, with `/` between folders. An absolute
    /// path, `..`, a backslash and a colon are errors.
    pub file: String,
    /// [`TextureTransform::offset`].
    pub offset: [f32; 2],
    /// [`TextureTransform::scale`].
    pub scale: [f32; 2],
    /// [`TextureTransform::rotation`] in radians.
    pub rotation: f32,
}

impl SerializedTexture {
    /// The whole image without a transform.
    #[must_use]
    pub fn new(file: impl Into<String>) -> Self {
        Self {
            file: file.into(),
            offset: [0.0; 2],
            scale: [1.0; 2],
            rotation: 0.0,
        }
    }

    fn transform(&self) -> TextureTransform {
        TextureTransform {
            offset: self.offset,
            scale: self.scale,
            rotation: self.rotation,
        }
    }
}

/// Image file of a lit sphere. The normal looks it up, so it has no transform.
#[derive(Clone, Debug, PartialEq)]
pub struct SerializedMatcap {
    /// Path as in [`SerializedTexture::file`].
    pub file: String,
}

/// Whether `file` stays below the folder it is relative to, on every platform.
fn is_inside(file: &str) -> bool {
    !file.contains(|c: char| matches!(c, '\\' | ':') || c.is_control())
        && file.split('/').all(|part| !part.is_empty() && part != "..")
}

/// Serializable material with its factors, shading model and image files.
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
    /// How the surface mixes with what is behind it: `normal`, `add` or `multiply`.
    pub blending: Blending,
    /// Finite signed normal map XY scale.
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
    /// Depth of the glass below the surface.
    pub thickness: f32,
    /// Color of white light after `attenuation_distance` in the glass.
    pub attenuation_color: [f32; 3],
    /// Way to that color, `0.0` for clear glass.
    pub attenuation_distance: f32,
    /// Double-sided rendering flag.
    pub double_sided: bool,
    /// Energy-preserving rough diffuse, [`ShadingModel::Physical`]. `unlit` overrides it.
    pub physical: bool,
    /// Lighting model. Anything but the default excludes `unlit` and `physical`.
    pub shading: SerializedShading,
    /// Bright levels of [`SerializedShading::Toon`], from 1 to 255.
    pub toon_steps: u32,
    /// Reflection strength of a dielectric.
    pub specular: f32,
    /// Linear RGB tint of that reflection.
    pub specular_color: [f32; 3],
    /// Stretch of the highlight along the tangent.
    pub anisotropy: f32,
    /// Turn of that direction in radians.
    pub anisotropy_rotation: f32,
    /// Width and dashes of a line mesh.
    pub line: Option<LineStyle>,
    /// Size and placement of a sprite or of the points of a mesh.
    pub point: Option<PointStyle>,
    /// Image for [`Material::texture`].
    pub base_color_texture: Option<SerializedTexture>,
    /// Image for [`Material::normal_texture`].
    pub normal_texture: Option<SerializedTexture>,
    /// Image for [`Material::metallic_roughness_texture`].
    pub metallic_roughness_texture: Option<SerializedTexture>,
    /// Image for [`Material::occlusion_texture`].
    pub occlusion_texture: Option<SerializedTexture>,
    /// Image for [`Material::emissive_texture`].
    pub emissive_texture: Option<SerializedTexture>,
    /// Image for [`Material::matcap_texture`].
    pub matcap_texture: Option<SerializedMatcap>,
}

impl From<&Material> for SerializedMaterial {
    fn from(m: &Material) -> Self {
        // Names every field, so that a new one is either stored or listed in `material_left_out`.
        let &Material {
            base_color,
            metallic,
            roughness,
            emissive,
            unlit: _,
            alpha_cutoff,
            blend,
            blending,
            normal_scale,
            occlusion_strength,
            emissive_strength,
            clearcoat,
            clearcoat_roughness,
            sheen_color,
            sheen_roughness,
            iridescence,
            iridescence_ior,
            iridescence_thickness,
            ior,
            transmission,
            thickness,
            attenuation_color,
            attenuation_distance,
            double_sided,
            shading_model,
            texture: _,
            normal_texture: _,
            metallic_roughness_texture: _,
            occlusion_texture: _,
            emissive_texture: _,
            base_color_uv: _,
            normal_uv: _,
            metallic_roughness_uv: _,
            occlusion_uv: _,
            emissive_uv: _,
            specular,
            specular_color,
            anisotropy,
            anisotropy_rotation,
            matcap_texture: _,
            line,
            point,
        } = m;
        let mut toon_steps = DEFAULT_TOON_STEPS;
        let shading = match m.effective_shading_model() {
            ShadingModel::Toon { steps } => {
                toon_steps = steps.into();
                SerializedShading::Toon
            }
            ShadingModel::Matcap => SerializedShading::Matcap,
            ShadingModel::Normal => SerializedShading::Normal,
            ShadingModel::Depth => SerializedShading::Depth,
            // `unlit` and `physical` tell the first two apart, as in older files.
            ShadingModel::Unlit
            | ShadingModel::Physical
            | ShadingModel::Standard
            | ShadingModel::CustomShader(_) => SerializedShading::Standard,
        };
        Self {
            base_color,
            metallic,
            roughness,
            emissive,
            unlit: m.is_unlit(),
            alpha_cutoff,
            blend,
            blending,
            normal_scale,
            occlusion_strength,
            emissive_strength,
            clearcoat,
            clearcoat_roughness,
            sheen_color,
            sheen_roughness,
            iridescence,
            iridescence_ior,
            iridescence_thickness,
            ior,
            transmission,
            thickness,
            attenuation_color,
            attenuation_distance,
            double_sided,
            physical: shading_model == ShadingModel::Physical,
            shading,
            toon_steps,
            specular,
            specular_color,
            anisotropy,
            anisotropy_rotation,
            line,
            point,
            base_color_texture: None,
            normal_texture: None,
            metallic_roughness_texture: None,
            occlusion_texture: None,
            emissive_texture: None,
            matcap_texture: None,
        }
    }
}

impl SerializedMaterial {
    /// Converts into a validated [`Material`] without its images.
    pub fn to_material(&self) -> Result<Material, FrameError> {
        let shading_model = match self.shading {
            SerializedShading::Standard if self.physical => ShadingModel::Physical,
            SerializedShading::Standard => ShadingModel::Standard,
            SerializedShading::Physical => ShadingModel::Physical,
            SerializedShading::Unlit => ShadingModel::Unlit,
            SerializedShading::Toon => ShadingModel::Toon {
                steps: u8::try_from(self.toon_steps).map_err(|_| {
                    FrameError::InvalidMaterial(FieldIssue {
                        field: "toon_steps",
                        value: self.toon_steps as f32,
                        expected: "a whole number from 1 to 255",
                    })
                })?,
            },
            SerializedShading::Matcap => ShadingModel::Matcap,
            SerializedShading::Normal => ShadingModel::Normal,
            SerializedShading::Depth => ShadingModel::Depth,
        };
        let uv = |texture: &Option<SerializedTexture>| {
            texture
                .as_ref()
                .map_or_else(TextureTransform::default, SerializedTexture::transform)
        };
        let mat = Material {
            base_color: self.base_color,
            metallic: self.metallic,
            roughness: self.roughness,
            emissive: self.emissive,
            unlit: self.unlit,
            alpha_cutoff: self.alpha_cutoff,
            blend: self.blend,
            blending: self.blending,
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
            thickness: self.thickness,
            attenuation_color: self.attenuation_color,
            attenuation_distance: self.attenuation_distance,
            double_sided: self.double_sided,
            shading_model,
            specular: self.specular,
            specular_color: self.specular_color,
            anisotropy: self.anisotropy,
            anisotropy_rotation: self.anisotropy_rotation,
            line: self.line,
            point: self.point,
            base_color_uv: uv(&self.base_color_texture),
            normal_uv: uv(&self.normal_texture),
            metallic_roughness_uv: uv(&self.metallic_roughness_texture),
            occlusion_uv: uv(&self.occlusion_texture),
            emissive_uv: uv(&self.emissive_texture),
            ..Default::default()
        };
        mat.validate()?;
        Ok(mat)
    }

    /// Field, file and color encoding of every image slot.
    fn images(&self) -> [(&'static str, Option<&str>, ColorSpace); 6] {
        use ColorSpace::{Linear, Srgb};
        fn file(texture: &Option<SerializedTexture>) -> Option<&str> {
            texture.as_ref().map(|t| t.file.as_str())
        }
        [
            ("base_color_texture", file(&self.base_color_texture), Srgb),
            ("normal_texture", file(&self.normal_texture), Linear),
            (
                "metallic_roughness_texture",
                file(&self.metallic_roughness_texture),
                Linear,
            ),
            ("occlusion_texture", file(&self.occlusion_texture), Linear),
            ("emissive_texture", file(&self.emissive_texture), Srgb),
            (
                "matcap_texture",
                self.matcap_texture.as_ref().map(|t| t.file.as_str()),
                Srgb,
            ),
        ]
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
    /// Optional built-in shape, one of [`PRIMITIVES`].
    pub primitive: Option<String>,
    /// Optional index into [`SceneDocument::meshes`], instead of `primitive`.
    pub mesh: Option<usize>,
    /// [`NodeShadows::cast`].
    pub cast_shadow: bool,
    /// [`NodeShadows::receive`].
    pub receive_shadow: bool,
}

/// A part of a [`Stage`] that a [`SceneDocument`] cannot hold.
#[derive(Clone, Debug, PartialEq)]
pub struct LeftOut {
    /// Stable identifier: `textures`, `shading_model` (a custom shader), `skinning`,
    /// `morph_targets`, `layers`, `instances`, `environment_image`, `particles`, `splats` or `debug_lines`.
    pub code: &'static str,
    /// Where it was: `stage`, or a place in the document such as `materials[2]`.
    pub path: String,
    /// What is missing in the document.
    pub message: &'static str,
}

impl LeftOut {
    fn new(code: &'static str, path: impl Into<String>, message: &'static str) -> Self {
        Self {
            code,
            path: path.into(),
            message,
        }
    }
}

impl fmt::Display for LeftOut {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}: {}", self.path, self.message)
    }
}

fn material_left_out(m: &Material, index: usize, left_out: &mut Vec<LeftOut>) {
    let path = || format!("materials[{index}]");
    let textures = [
        &m.texture,
        &m.normal_texture,
        &m.metallic_roughness_texture,
        &m.occlusion_texture,
        &m.emissive_texture,
        &m.matcap_texture,
    ];
    // Without a normal map this transform still turns a stretched highlight.
    let turned = m.anisotropy > 0.0 && m.normal_uv != TextureTransform::default();
    if turned || textures.iter().any(|t| t.is_some()) {
        left_out.push(LeftOut::new(
            "textures",
            path(),
            "image textures and their UV transforms are not stored, a stage does not know their \
             files",
        ));
    }
    if matches!(m.effective_shading_model(), ShadingModel::CustomShader(_)) {
        left_out.push(LeftOut::new(
            "shading_model",
            path(),
            "the custom shader is not stored, the standard one takes its place",
        ));
    }
}

fn stage_left_out(stage: &Stage, left_out: &mut Vec<LeftOut>) {
    let image = stage
        .environment
        .as_ref()
        .is_some_and(|ibl| SerializedSky::new(ibl).is_none());
    for (present, code, message) in [
        (
            image,
            "environment_image",
            "the HDR environment image is not stored",
        ),
        (
            !stage.particle_batches.is_empty(),
            "particles",
            "particle batches are not stored",
        ),
        (
            !stage.splat_batches.is_empty() || !stage.splat_clouds.is_empty(),
            "splats",
            "splat batches are not stored",
        ),
        (
            !stage.debug_lines.is_empty(),
            "debug_lines",
            "debug lines are not stored",
        ),
        (
            stage.layer_mask != u32::MAX,
            "layers",
            "the layer mask is not stored, every layer is shown",
        ),
    ] {
        if present {
            left_out.push(LeftOut::new(code, "stage", message));
        }
    }
}

/// The even light of a frame that nobody changed.
fn default_ambient() -> [f32; 3] {
    Frame::new(Mat4::IDENTITY, Vec3::ZERO).ambient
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
    /// Linear RGB of even light from all directions. A sky replaces it.
    pub ambient: [f32; 3],
    /// Elapsed scene time in seconds.
    pub time: f32,
    /// Optional directional sun light.
    pub sun: Option<SerializedSun>,
    /// More directional lights, without shadows.
    pub directionals: Vec<DirectionalLight>,
    /// Punctual point lights.
    pub points: Vec<PointLight>,
    /// Focused spotlights.
    pub spots: Vec<SpotLight>,
    /// Rectangular area lights.
    pub rects: Vec<RectAreaLight>,
    /// Shadows of `spots`, ordered by light, at most 4. A file has them in `cast_shadow`.
    pub spot_shadows: Vec<LightShadow>,
    /// Shadows of `points`, ordered by light, at most 2. A file has them in `cast_shadow`.
    pub point_shadows: Vec<LightShadow>,
    /// Optional sky and ground fill light.
    pub hemisphere: Option<HemisphereLight>,
    /// Optional ambient light from all directions as spherical harmonics.
    pub environment: Option<EnvironmentLighting>,
    /// Optional procedural sky for reflections and ambient light.
    pub sky: Option<SerializedSky>,
    /// Atmospheric fog model.
    pub fog: Fog,
    /// Post-processing parameters.
    pub post_process: PostProcessConfig,
    /// Optional Cascaded Shadow Maps settings.
    pub csm: Option<CsmSettings>,
    /// Width of the sun in these maps, as [`Stage::sun_softness`].
    pub sun_softness: f32,
    /// Material library referenced by node indices.
    pub materials: Vec<SerializedMaterial>,
    /// Geometry referenced by node indices. Skin weights and morph targets are not written.
    pub meshes: Vec<Arc<MeshData>>,
    /// Pre-order hierarchy of scene nodes.
    pub nodes: Vec<SerializedNode>,
}

impl SceneDocument {
    /// Captures a [`SceneDocument`] deterministically from an authoring [`Stage`] and camera.
    ///
    /// Hidden and off-screen nodes are included. A mesh that equals a built-in shape is stored
    /// by name, any other once in [`Self::meshes`]. The second and later meshes of one node go to
    /// child nodes named after it. A stage has no clear color and no even ambient light, so set
    /// [`Self::clear`] and [`Self::ambient`] to those of your frames.
    /// Use [`Self::from_stage_with_left_out`] to learn what a document cannot hold.
    pub fn from_stage(stage: &Stage, camera: PerspectiveCamera) -> Result<Self, SerializeError> {
        Ok(Self::from_stage_with_left_out(stage, camera)?.0)
    }

    /// Like [`Self::from_stage`], with a list of what did not fit into the document.
    ///
    /// ```
    /// use tria::prelude::*;
    /// let mut stage = Stage::default();
    /// let image = std::sync::Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
    /// let mesh = stage.meshes.insert(MeshData::plane(1.0, 3.0).unwrap());
    /// let photo = stage.materials.insert(Material { texture: Some(image), ..Default::default() });
    /// let node = stage.scene.add_root(Node::new("poster")).unwrap();
    /// stage.attach(node, mesh, photo).unwrap();
    /// let camera =
    ///     PerspectiveCamera::new(Vec3::Z * 5.0, Vec3::ZERO, Vec3::Y, 0.8, 1.0, 0.1, 100.0).unwrap();
    ///
    /// let (scene, left_out) = SceneDocument::from_stage_with_left_out(&stage, camera).unwrap();
    /// assert_eq!(scene.meshes.len(), 1);
    /// assert_eq!((left_out[0].code, &*left_out[0].path), ("textures", "materials[0]"));
    /// ```
    pub fn from_stage_with_left_out(
        stage: &Stage,
        camera: PerspectiveCamera,
    ) -> Result<(Self, Vec<LeftOut>), SerializeError> {
        let vp = camera.view_projection_matrix()?;
        let Frame { clear, ambient, .. } = stage.extract(vp, camera.eye(), false)?;

        let mut left_out = Vec::new();
        let mut materials: Vec<SerializedMaterial> = Vec::new();
        let mut meshes: Vec<Arc<MeshData>> = Vec::new();
        // Keyed by allocation, which nodes share.
        let mut material_index: HashMap<(*const Material, [u32; 3]), usize> = HashMap::new();
        let mut shapes: HashMap<*const MeshData, (Option<&str>, Option<usize>)> = HashMap::new();

        let world_nodes = stage.scene.world_nodes()?;
        let mut id_to_idx: HashMap<NodeId, usize> = HashMap::with_capacity(world_nodes.len());
        let mut nodes: Vec<SerializedNode> = Vec::with_capacity(world_nodes.len());
        for wn in &world_nodes {
            let Some(node) = stage.scene.node(wn.id) else {
                continue;
            };
            let first = nodes.len();
            id_to_idx.insert(wn.id, first);
            let t = node.transform();
            let q = t.rotation();
            let shadows = stage.node_shadows(wn.id);
            nodes.push(SerializedNode {
                name: node.name().to_string(),
                parent: node.parent().and_then(|p| id_to_idx.get(&p).copied()),
                visible: node.is_visible(),
                translation: t.translation().to_array(),
                rotation: [q.x, q.y, q.z, q.w],
                scale: t.scale().to_array(),
                material: None,
                primitive: None,
                mesh: None,
                cast_shadow: shadows.cast,
                receive_shadow: shadows.receive,
            });
            // The document has no list of copies, so each one becomes a node of its own.
            let set = stage.node_instances(wn.id);
            for copy in 0..set.map_or(1, InstanceSet::len) {
                let (mut at, mut color) = (first, [1.0; 3]);
                if let Some(set) = set {
                    if stage.node_bindings(wn.id).is_empty() {
                        break;
                    }
                    let Some(place) = set.pose(copy).and_then(|p| p.transform()) else {
                        left_out.push(LeftOut::new(
                            "instances",
                            format!("nodes[{first}]"),
                            "sheared copies are not stored",
                        ));
                        continue;
                    };
                    color = set.colors().map_or(color, |colors| colors[copy]);
                    at = nodes.len();
                    let q = place.rotation();
                    nodes.push(SerializedNode {
                        name: format!("{} [{copy}]", node.name()),
                        parent: Some(first),
                        visible: true,
                        translation: place.translation().to_array(),
                        rotation: [q.x, q.y, q.z, q.w],
                        scale: place.scale().to_array(),
                        material: None,
                        primitive: None,
                        mesh: None,
                        cast_shadow: shadows.cast,
                        receive_shadow: shadows.receive,
                    });
                }
                for (part, binding) in stage.node_bindings(wn.id).iter().enumerate() {
                    let (Some(mesh), Some(material)) = (
                        stage.meshes.get(binding.mesh),
                        stage.materials.get(binding.material),
                    ) else {
                        return Err(FrameError::StaleResource(wn.id).into());
                    };
                    if part > 0 {
                        nodes.push(SerializedNode {
                            name: format!("{} ({})", node.name(), part + 1),
                            parent: Some(at),
                            visible: true,
                            translation: [0.0; 3],
                            rotation: [0.0, 0.0, 0.0, 1.0],
                            scale: [1.0; 3],
                            material: None,
                            primitive: None,
                            mesh: None,
                            cast_shadow: shadows.cast,
                            receive_shadow: shadows.receive,
                        });
                    }
                    let index = if part > 0 { nodes.len() - 1 } else { at };
                    let material_at = *material_index
                        .entry((Arc::as_ptr(material), color.map(f32::to_bits)))
                        .or_insert_with(|| {
                            let mut tinted = Material::clone(material);
                            for (base, tint) in tinted.base_color.iter_mut().zip(color) {
                                *base *= tint;
                            }
                            materials.push(SerializedMaterial::from(&tinted));
                            material_left_out(material, materials.len() - 1, &mut left_out);
                            materials.len() - 1
                        });
                    let (primitive, mesh_at) =
                        *shapes.entry(Arc::as_ptr(mesh)).or_insert_with(|| {
                            let rest = mesh::rest_pose(mesh);
                            let name = primitive_name(&rest);
                            let at = name.is_none().then(|| {
                                meshes.push(rest);
                                meshes.len() - 1
                            });
                            (name, at)
                        });
                    let entry = &mut nodes[index];
                    entry.material = Some(material_at);
                    entry.primitive = primitive.map(str::to_string);
                    entry.mesh = mesh_at;
                    for (present, code, message) in [
                        (
                            binding.skin_index.is_some(),
                            "skinning",
                            "the skin is not stored, the mesh stands in its rest pose",
                        ),
                        (
                            !mesh.morph_targets().is_empty(),
                            "morph_targets",
                            "morph targets are not stored, the mesh has its base shape",
                        ),
                        (
                            mesh.source_uv0().is_some(),
                            "source_uv0",
                            "the original UV0 is not stored; primary sampling UVs are kept",
                        ),
                        (
                            binding.layer_mask != u32::MAX,
                            "layers",
                            "the layer mask is not stored, the node is on every layer",
                        ),
                    ] {
                        if present {
                            left_out.push(LeftOut::new(code, format!("nodes[{index}]"), message));
                        }
                    }
                }
            }
        }
        for (i, material) in materials.iter().enumerate() {
            material.to_material().map_err(|e| at("materials", i, e))?;
        }
        stage_left_out(stage, &mut left_out);

        // Names every field, so that a new kind of light cannot be forgotten here.
        let LightingRig {
            sun,
            directionals,
            points,
            spots,
            hemisphere,
            environment,
            fog,
            rects,
            spot_shadows,
            point_shadows,
        } = &stage.lights;
        // Renderers use the first entry of a light.
        let by_light = |shadows: &[LightShadow]| {
            let mut shadows = shadows.to_vec();
            shadows.sort_by_key(|s| s.light);
            shadows.dedup_by_key(|s| s.light);
            shadows
        };
        let document = Self {
            version: "1.0.0".to_string(),
            camera: SerializedCamera::from(camera),
            clear,
            ambient,
            time: stage.time,
            sun: sun.map(SerializedSun::from),
            directionals: directionals.clone(),
            points: points.clone(),
            spots: spots.clone(),
            rects: rects.clone(),
            spot_shadows: by_light(spot_shadows),
            point_shadows: by_light(point_shadows),
            hemisphere: *hemisphere,
            environment: *environment,
            sky: stage.environment.as_ref().and_then(SerializedSky::new),
            fog: *fog,
            post_process: stage.post_process,
            csm: stage.csm,
            sun_softness: stage.sun_softness,
            materials,
            meshes,
            nodes,
        };
        Ok((document, left_out))
    }

    /// Reconstructs a [`Stage`] and [`PerspectiveCamera`] from this document.
    ///
    /// Nodes with the same shape and material share one mesh and one material, so renderers
    /// draw them as instances. A stage has no clear color and no even ambient light, so pass
    /// [`Self::clear`] and [`Self::ambient`] on to the fields of the frame. A material with an image file is an error here, because this
    /// library opens no files. Use [`Self::into_stage_with`] for those.
    pub fn into_stage(&self) -> Result<(Stage, PerspectiveCamera), SerializeError> {
        self.build(|_, _, _| {
            Err("needs a reader for image files, see SceneDocument::into_stage_with".into())
        })
    }

    /// Like [`Self::into_stage`] for a scene with image files.
    ///
    /// `resolve` gets each file as the document names it and returns its bytes, or `None` when
    /// the scene may not have them. The name is a relative path without `..`, but on a disk it
    /// can still be a link to another place. PNG, JPEG, WebP and TGA are decoded, with at most
    /// [`crate::assets::Limits`] per image and 512 MiB of pixels in the whole scene.
    ///
    /// ```
    /// use tria::{render::encode_png, serialize::SceneDocument};
    /// let scene = r#"{"materials": [{"base_color_texture": {"file": "img/red.png"}}],
    ///                 "nodes": [{"primitive": "plane", "material": 0}]}"#;
    /// let red = encode_png(1, 1, &[255, 0, 0, 255]).unwrap();
    /// let (stage, _camera) = SceneDocument::from_json(scene)
    ///     .unwrap()
    ///     .into_stage_with(|file| (file == "img/red.png").then(|| red.clone()))
    ///     .unwrap();
    /// assert_eq!(stage.textures.len(), 1);
    /// ```
    #[cfg(feature = "assets")]
    pub fn into_stage_with(
        &self,
        mut resolve: impl FnMut(&str) -> Option<Vec<u8>>,
    ) -> Result<(Stage, PerspectiveCamera), SerializeError> {
        let mut budget = crate::import::DEFAULT_MAX_STAGE_TEXTURE_BYTES;
        self.build(|file, color_space, stage| {
            let bytes = resolve(file).ok_or("was not found or is not allowed")?;
            let image = crate::assets::decode_image(&bytes, crate::assets::Limits::default());
            let image = image.map_err(|e| format!("cannot be used: {e}"))?;
            budget = budget
                .checked_sub(image.pixels.len())
                .ok_or("exceeds 512 MiB of pixels together with the images before it")?;
            let texture = Texture::new(image.width, image.height, image.pixels)
                .map_err(|e| format!("cannot be used: {e}"))?;
            let texture = Arc::new(texture.with_color_space(color_space));
            stage.textures.share(Arc::clone(&texture));
            Ok(texture)
        })
    }

    /// `load` is called once for each image file and color encoding.
    fn build(
        &self,
        mut load: impl FnMut(&str, ColorSpace, &mut Stage) -> Result<Arc<Texture>, String>,
    ) -> Result<(Stage, PerspectiveCamera), SerializeError> {
        self.check()?;
        let camera = self.camera.to_camera()?;
        self.post_process.validate()?;
        if let Some(csm) = &self.csm {
            csm.validate()?;
        }

        let mut stage = Stage::default();
        stage.time = self.time;
        stage.lights.sun = self.sun.map(Sun::from);
        stage.lights.directionals = self.directionals.clone();
        stage.lights.points = self.points.clone();
        stage.lights.spots = self.spots.clone();
        stage.lights.rects = self.rects.clone();
        stage.lights.spot_shadows = self.spot_shadows.clone();
        stage.lights.point_shadows = self.point_shadows.clone();
        stage.lights.hemisphere = self.hemisphere;
        stage.lights.environment = self.environment;
        stage.lights.fog = self.fog;
        stage.post_process = self.post_process;
        stage.csm = self.csm;
        stage.sun_softness = self.sun_softness;
        stage.environment = self.sky.map(IblData::from);
        if let Some(sky) = &stage.environment {
            sky.validate()?;
        }

        let mut mat_handles = Vec::with_capacity(self.materials.len());
        let mut images: HashMap<(&str, ColorSpace), Arc<Texture>> = HashMap::new();
        for (i, sm) in self.materials.iter().enumerate() {
            let mut mat = sm.to_material().map_err(|e| at("materials", i, e))?;
            let slots = [
                &mut mat.texture,
                &mut mat.normal_texture,
                &mut mat.metallic_roughness_texture,
                &mut mat.occlusion_texture,
                &mut mat.emissive_texture,
                &mut mat.matcap_texture,
            ];
            for ((field, file, color_space), slot) in sm.images().into_iter().zip(slots) {
                let Some(file) = file else {
                    continue;
                };
                let texture = match images.get(&(file, color_space)) {
                    Some(texture) => Arc::clone(texture),
                    None => load(file, color_space, &mut stage).map_err(|reason| {
                        SerializeError::Image {
                            path: format!("materials[{i}].{field}.file"),
                            file: file.to_owned(),
                            reason,
                        }
                    })?,
                };
                images.insert((file, color_space), Arc::clone(&texture));
                *slot = Some(texture);
            }
            mat_handles.push(stage.materials.insert(mat));
        }

        let mesh_handles: Vec<_> = self
            .meshes
            .iter()
            .map(|mesh| stage.meshes.share(Arc::clone(mesh)))
            .collect();
        let mut primitives = HashMap::new();
        let mut default_material = None;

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
            let shadows = NodeShadows {
                cast: sn.cast_shadow,
                receive: sn.receive_shadow,
            };
            stage.set_node_shadows(id, shadows)?;

            let mesh_h = match (&sn.primitive, sn.mesh) {
                (None, None) => continue,
                (Some(_), Some(_)) => {
                    return Err(SerializeError::Schema(format!(
                        "nodes[{i}] has both `primitive` and `mesh`, keep one"
                    )));
                }
                (Some(name), None) => match primitives.get(name.as_str()) {
                    Some(handle) => *handle,
                    None => {
                        let mesh = primitive_mesh(name).ok_or_else(|| {
                            SerializeError::Schema(format!(
                                "nodes[{i}].primitive is `{name}`, use one of {}",
                                PRIMITIVES.join(", ")
                            ))
                        })?;
                        let handle = stage.meshes.insert(mesh);
                        primitives.insert(name.as_str(), handle);
                        handle
                    }
                },
                (None, Some(mesh)) => *mesh_handles.get(mesh).ok_or_else(|| {
                    SerializeError::Schema(format!(
                        "nodes[{i}].mesh is {mesh}, but the scene has {} meshes",
                        mesh_handles.len()
                    ))
                })?,
            };
            let mat_h = match sn.material {
                Some(mi) => *mat_handles.get(mi).ok_or_else(|| {
                    SerializeError::Schema(format!(
                        "nodes[{i}].material is {mi}, but the scene has {} materials",
                        mat_handles.len()
                    ))
                })?,
                None => *default_material
                    .get_or_insert_with(|| stage.materials.insert(Material::default())),
            };
            stage.attach(id, mesh_h, mat_h)?;
        }

        Ok((stage, camera))
    }

    /// Serializes this scene document into deterministic canonical JSON.
    ///
    /// Fails when the text would be longer than [`MAX_JSON_BYTES`], because it could not be
    /// read again.
    pub fn to_json(&self) -> Result<String, SerializeError> {
        self.check()?;
        let mut out = String::with_capacity(2048);
        out.push('{');
        write_member(&mut out, "version", &self.version)?;
        write_member(&mut out, "camera", &self.camera)?;
        write_member(&mut out, "clear", &self.clear)?;
        write_member(&mut out, "time", &self.time)?;
        write_member(&mut out, "sun", &self.sun)?;
        write_lamps(&mut out, "points", &self.points, &self.point_shadows)?;
        write_lamps(&mut out, "spots", &self.spots, &self.spot_shadows)?;
        // Newer fields appear only when they say something, so older scenes keep their bytes.
        let default = LightingRig::default();
        if self.ambient != default_ambient() {
            write_member(&mut out, "ambient", &self.ambient)?;
        }
        if !self.directionals.is_empty() {
            write_member(&mut out, "directionals", &self.directionals)?;
        }
        if !self.rects.is_empty() {
            write_member(&mut out, "rects", &self.rects)?;
        }
        if self.hemisphere != default.hemisphere {
            write_member(&mut out, "hemisphere", &self.hemisphere)?;
        }
        if self.environment != default.environment {
            write_member(&mut out, "environment", &self.environment)?;
        }
        if self.sky.is_some() {
            write_member(&mut out, "sky", &self.sky)?;
        }
        write_member(&mut out, "fog", &self.fog)?;
        write_member(&mut out, "post_process", &self.post_process)?;
        write_member(&mut out, "csm", &self.csm)?;
        if self.sun_softness != 0.0 {
            write_member(&mut out, "sun_softness", &self.sun_softness)?;
        }
        write_member(&mut out, "materials", &self.materials)?;
        if !self.meshes.is_empty() {
            mesh::write_meshes(&mut out, &self.meshes)?;
        }
        write_member(&mut out, "nodes", &self.nodes)?;
        out.push('}');
        if out.len() > MAX_JSON_BYTES {
            return Err(SerializeError::LimitExceeded("output exceeds 64 MiB"));
        }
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
            return Err(SerializeError::LimitExceeded("input exceeds 64 MiB"));
        }
        let root = schema::complete(parse(input)?)?;
        let obj = root.as_object("scene")?;
        let (points, point_shadows) = read_lamps(obj, "points")?;
        let (spots, spot_shadows) = read_lamps(obj, "spots")?;
        let document = Self {
            version: member(obj, "version")?,
            camera: member(obj, "camera")?,
            clear: member(obj, "clear")?,
            ambient: member(obj, "ambient")?,
            time: member(obj, "time")?,
            sun: member(obj, "sun")?,
            directionals: member(obj, "directionals")?,
            points,
            spots,
            rects: member(obj, "rects")?,
            spot_shadows,
            point_shadows,
            hemisphere: member(obj, "hemisphere")?,
            environment: member(obj, "environment")?,
            sky: member(obj, "sky")?,
            fog: member(obj, "fog")?,
            post_process: member(obj, "post_process")?,
            csm: member(obj, "csm")?,
            sun_softness: member(obj, "sun_softness")?,
            materials: member(obj, "materials")?,
            meshes: mesh::read_meshes(obj)?,
            nodes: member(obj, "nodes")?,
        };
        document.check()?;
        Ok(document)
    }

    /// Rules that span several fields, or that the table of fields cannot express.
    fn check(&self) -> Result<(), SerializeError> {
        let wrong = |text| Err(SerializeError::Schema(text));
        for (list, lights, shadows, most) in [
            (
                "spots",
                self.spots.len(),
                &self.spot_shadows,
                MAX_SHADOWS[0],
            ),
            (
                "points",
                self.points.len(),
                &self.point_shadows,
                MAX_SHADOWS[1],
            ),
        ] {
            if let Some(extra) = shadows.get(most) {
                return wrong(format!(
                    "`{list}[{}].cast_shadow` is one too many, at most {most} {list} can cast \
                     shadows",
                    extra.light
                ));
            }
            let ordered = shadows.windows(2).all(|s| s[0].light < s[1].light);
            if !ordered || shadows.last().is_some_and(|s| s.light >= lights) {
                return wrong(format!(
                    "the shadows of `{list}` must name existing lights in ascending order, each \
                     once"
                ));
            }
        }
        for (i, material) in self.materials.iter().enumerate() {
            if material.shading != SerializedShading::Standard
                && (material.unlit || material.physical)
            {
                return wrong(format!(
                    "`materials[{i}]` has `shading` and also `unlit` or `physical`, keep `shading`"
                ));
            }
            for (field, file, _) in material.images() {
                if let Some(file) = file.filter(|file| !is_inside(file)) {
                    return wrong(format!(
                        "`materials[{i}].{field}.file` is `{file}`, expected a relative path \
                         inside the folder of the scene file, such as `textures/wood.png`"
                    ));
                }
            }
        }
        Ok(())
    }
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
