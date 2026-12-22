//! Writes a stage as a binary glTF 2.0 file (GLB) that Blender, three.js, game engines and
//! `tria::assets` can open.
//!
//! ```
//! use tria::{export::GlbExport, serialize::SceneDocument};
//! let scene = r#"{"nodes": [{"name": "crate", "primitive": "box"}]}"#;
//! let (stage, camera) = SceneDocument::from_json(scene).unwrap().into_stage().unwrap();
//! let glb = GlbExport::new(&stage).camera(camera).to_bytes().unwrap();
//! assert_eq!(&glb[..4], b"glTF");
//! ```
use std::{collections::HashMap, fmt, fmt::Write as _, sync::Arc};

use tria_animation::{Clip, Interpolation, Property, Skin};
use tria_camera::PerspectiveCamera;
use tria_geometry::{MeshData, Topology};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{AddressMode, Material, Stage, Texture, TextureTransform, encode_png};
use tria_scene::{NodeId, SceneError, Transform};

use crate::json::write_json_str;

/// Why a stage could not be exported.
#[derive(Clone, Debug, PartialEq)]
pub enum ExportError {
    /// The scene graph is invalid.
    Scene(SceneError),
    /// The material on this node uses a block-compressed texture, which glTF cannot hold
    /// without a KTX2 encoder. Keep the RGBA source for export.
    CompressedTexture(String),
    /// A clip or skin refers to a node that is not in the scene.
    MissingNode(NodeId),
    /// The file would exceed the 4 GiB limit of the format.
    TooLarge,
}

impl fmt::Display for ExportError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Scene(e) => write!(f, "cannot export the scene: {e}"),
            Self::CompressedTexture(node) => write!(
                f,
                "the material of `{node}` has a compressed texture, use its RGBA source for export"
            ),
            Self::MissingNode(id) => {
                write!(f, "a clip or skin uses {id:?}, which is not in the scene")
            }
            Self::TooLarge => f.write_str("the GLB file would exceed 4 GiB"),
        }
    }
}

impl std::error::Error for ExportError {}

impl From<SceneError> for ExportError {
    fn from(error: SceneError) -> Self {
        Self::Scene(error)
    }
}

/// Collects what goes into the file.
///
/// Exported are the node tree, all vertex streams, morph targets, skins, clips, lights, one
/// camera, textures as PNG, and materials with clearcoat, sheen, iridescence, transmission,
/// IOR, emissive strength and the unlit flag. Hidden nodes, particles, splats, debug lines,
/// custom shaders, the environment and image effects have no place in glTF and are left out.
#[derive(Clone)]
pub struct GlbExport<'a> {
    stage: &'a Stage,
    camera: Option<PerspectiveCamera>,
    clips: Vec<&'a Clip>,
    skins: Vec<(NodeId, &'a Skin)>,
}

impl<'a> GlbExport<'a> {
    /// Starts with the visible scene and its lights.
    #[must_use]
    pub const fn new(stage: &'a Stage) -> Self {
        Self {
            stage,
            camera: None,
            clips: Vec::new(),
            skins: Vec::new(),
        }
    }

    /// Adds a camera.
    #[must_use]
    pub const fn camera(mut self, camera: PerspectiveCamera) -> Self {
        self.camera = Some(camera);
        self
    }

    /// Adds an animation clip.
    #[must_use]
    pub fn clip(mut self, clip: &'a Clip) -> Self {
        self.clips.push(clip);
        self
    }

    /// Binds the meshes of `node` to a skeleton.
    #[must_use]
    pub fn skin(mut self, node: NodeId, skin: &'a Skin) -> Self {
        self.skins.push((node, skin));
        self
    }

    /// Writes the file. Equal input gives equal bytes.
    pub fn to_bytes(&self) -> Result<Vec<u8>, ExportError> {
        let mut out = Writer::default();
        let scene = &self.stage.scene;
        let mut order = Vec::new();
        let mut pending: Vec<NodeId> = scene.roots().iter().rev().copied().collect();
        while let Some(id) = pending.pop() {
            if let Some(node) = scene.node(id).filter(|n| n.is_visible()) {
                order.push(id);
                pending.extend(node.children().iter().rev());
            }
        }
        let index: HashMap<NodeId, usize> = order.iter().copied().zip(0..).collect();
        let find = |id: NodeId| index.get(&id).copied().ok_or(ExportError::MissingNode(id));

        for id in &order {
            let Some(node) = scene.node(*id) else {
                continue;
            };
            let mut json = String::from("{\"name\":");
            write_json_str(&mut json, node.name());
            let children: Vec<usize> = node
                .children()
                .iter()
                .filter_map(|c| index.get(c).copied())
                .collect();
            if !children.is_empty() {
                let _ = write!(json, ",\"children\":{children:?}");
            }
            json.push_str(&placement(*node.transform()));
            if let Some(mesh) = out.mesh(self.stage, *id, node.name())? {
                let _ = write!(json, ",\"mesh\":{mesh}");
                if let Some(weights) = self.stage.node_morph_weights(*id) {
                    let _ = write!(json, ",\"weights\":{weights:?}");
                }
                if let Some((_, skin)) = self.skins.iter().find(|(n, _)| n == id) {
                    let joints = skin.joints().iter().map(|j| find(*j));
                    let joints: Vec<usize> = joints.collect::<Result<_, _>>()?;
                    let inverse = skin.inverse_bind_matrices().iter().map(|m| m.elements);
                    let inverse = out.floats(inverse, "MAT4", None, false);
                    let _ = write!(json, ",\"skin\":{}", out.skins.len());
                    out.skins.push(format!(
                        "{{\"joints\":{joints:?},\"inverseBindMatrices\":{inverse}}}"
                    ));
                }
            }
            json.push('}');
            out.nodes.push(json);
        }

        let mut roots: Vec<usize> = scene
            .roots()
            .iter()
            .filter_map(|r| index.get(r).copied())
            .collect();
        for clip in &self.clips {
            out.clip(clip, find)?;
        }
        out.lights(self.stage);
        if let Some(camera) = self.camera {
            out.camera(camera);
        }
        roots.extend(order.len()..out.nodes.len());
        out.finish(&roots)
    }
}

fn placement(t: Transform) -> String {
    let (p, q, s) = (t.translation(), t.rotation(), t.scale());
    let mut json = String::new();
    if p != Vec3::ZERO {
        let _ = write!(json, ",\"translation\":{:?}", p.to_array());
    }
    if q != Quat::default() {
        let _ = write!(json, ",\"rotation\":{:?}", [q.x, q.y, q.z, q.w]);
    }
    if s != Vec3::ONE {
        let _ = write!(json, ",\"scale\":{:?}", s.to_array());
    }
    json
}

/// Rotation that points local -Z along `direction`, the way glTF lights shine.
fn aim(direction: Vec3) -> Quat {
    let back = -direction.try_normalize().unwrap_or(-Vec3::Z);
    let w = 1.0 + back.z;
    let axis = Vec3::Z.cross(back);
    let turn = Quat::new(w, axis.x, axis.y, axis.z);
    if w < 1e-6 {
        return Quat::new(0.0, 1.0, 0.0, 0.0);
    }
    turn.try_normalize().unwrap_or_default()
}

#[derive(Default)]
struct Writer {
    bin: Vec<u8>,
    views: Vec<String>,
    accessors: Vec<String>,
    nodes: Vec<String>,
    meshes: Vec<String>,
    skins: Vec<String>,
    materials: Vec<String>,
    images: Vec<String>,
    samplers: Vec<String>,
    textures: Vec<String>,
    animations: Vec<String>,
    light_defs: Vec<String>,
    camera_def: Option<String>,
    extensions: Vec<&'static str>,
    seen_meshes: HashMap<(usize, usize), String>,
    seen_groups: HashMap<String, usize>,
    seen_materials: HashMap<usize, usize>,
    seen_textures: HashMap<usize, usize>,
    seen_samplers: HashMap<[u32; 2], usize>,
}

impl Writer {
    fn uses(&mut self, name: &'static str) {
        if !self.extensions.contains(&name) {
            self.extensions.push(name);
        }
    }

    fn view(&mut self, bytes: impl IntoIterator<Item = u8>, target: Option<u32>) -> usize {
        while !self.bin.len().is_multiple_of(4) {
            self.bin.push(0);
        }
        let start = self.bin.len();
        self.bin.extend(bytes);
        let length = self.bin.len() - start;
        let target = target.map_or(String::new(), |t| format!(",\"target\":{t}"));
        self.views.push(format!(
            "{{\"buffer\":0,\"byteOffset\":{start},\"byteLength\":{length}{target}}}"
        ));
        self.views.len() - 1
    }

    fn accessor(
        &mut self,
        view: usize,
        component: u32,
        count: usize,
        kind: &str,
        more: &str,
    ) -> usize {
        self.accessors.push(format!(
            "{{\"bufferView\":{view},\"componentType\":{component},\"count\":{count},\
             \"type\":\"{kind}\"{more}}}"
        ));
        self.accessors.len() - 1
    }

    fn floats<const N: usize>(
        &mut self,
        items: impl Iterator<Item = [f32; N]>,
        kind: &str,
        target: Option<u32>,
        range: bool,
    ) -> usize {
        let items: Vec<[f32; N]> = items.collect();
        let mut more = String::new();
        if range {
            let (mut low, mut high) = ([f32::INFINITY; N], [f32::NEG_INFINITY; N]);
            for item in &items {
                for k in 0..N {
                    low[k] = low[k].min(item[k]);
                    high[k] = high[k].max(item[k]);
                }
            }
            let _ = write!(more, ",\"min\":{low:?},\"max\":{high:?}");
        }
        let bytes = items.iter().flatten().flat_map(|v| v.to_le_bytes());
        let view = self.view(bytes, target);
        self.accessor(view, 5126, items.len(), kind, &more)
    }

    fn mesh(
        &mut self,
        stage: &Stage,
        id: NodeId,
        name: &str,
    ) -> Result<Option<usize>, ExportError> {
        let mut parts = Vec::new();
        for binding in stage.node_bindings(id) {
            if binding.layer_mask & stage.layer_mask == 0 {
                continue;
            }
            let (Some(mesh), Some(material)) = (
                stage.meshes.get(binding.mesh),
                stage.materials.get(binding.material),
            ) else {
                continue;
            };
            // glTF does not allow empty accessors.
            if mesh.indices().is_empty() {
                continue;
            }
            let key = (Arc::as_ptr(mesh) as usize, Arc::as_ptr(material) as usize);
            if let Some(part) = self.seen_meshes.get(&key) {
                parts.push(part.clone());
                continue;
            }
            let material = self.material(material, name)?;
            let part = self.primitive(mesh, material);
            self.seen_meshes.insert(key, part.clone());
            parts.push(part);
        }
        if parts.is_empty() {
            return Ok(None);
        }
        let group = parts.join(",");
        if let Some(at) = self.seen_groups.get(&group) {
            return Ok(Some(*at));
        }
        let at = self.meshes.len();
        self.meshes.push(format!("{{\"primitives\":[{group}]}}"));
        self.seen_groups.insert(group, at);
        Ok(Some(at))
    }

    fn primitive(&mut self, mesh: &MeshData, material: usize) -> String {
        const VERTEX: Option<u32> = Some(34962);
        let v = mesh.vertices();
        let mut attributes = Vec::new();
        let position = v.iter().map(|v| v.position.to_array());
        attributes.push(("POSITION", self.floats(position, "VEC3", VERTEX, true)));
        // glTF normals have unit length, so a mesh without them leaves the stream out.
        if v.iter().all(|v| (v.normal.length() - 1.0).abs() < 0.01) {
            let normal = v.iter().map(|v| v.normal.to_array());
            attributes.push(("NORMAL", self.floats(normal, "VEC3", VERTEX, false)));
            if let Some(tangents) = mesh.tangents() {
                let tangents = tangents.iter().copied();
                attributes.push(("TANGENT", self.floats(tangents, "VEC4", VERTEX, false)));
            }
        }
        let uv = v.iter().map(|v| v.uv);
        attributes.push(("TEXCOORD_0", self.floats(uv, "VEC2", VERTEX, false)));
        if let Some(uv1) = mesh.uv1() {
            let uv1 = self.floats(uv1.iter().copied(), "VEC2", VERTEX, false);
            attributes.push(("TEXCOORD_1", uv1));
        }
        if let Some(colors) = mesh.colors() {
            let colors = self.floats(colors.iter().copied(), "VEC4", VERTEX, false);
            attributes.push(("COLOR_0", colors));
        }
        if let (Some(joints), Some(weights)) = (mesh.joints(), mesh.weights()) {
            let bytes = joints.iter().flatten().flat_map(|j| j.to_le_bytes());
            let view = self.view(bytes, VERTEX);
            attributes.push((
                "JOINTS_0",
                self.accessor(view, 5123, joints.len(), "VEC4", ""),
            ));
            let weights = self.floats(weights.iter().copied(), "VEC4", VERTEX, false);
            attributes.push(("WEIGHTS_0", weights));
        }
        let small = v.len() < 65_535;
        let count = mesh.indices().len();
        let view = if small {
            let bytes = mesh
                .indices()
                .iter()
                .flat_map(|i| (*i as u16).to_le_bytes());
            self.view(bytes, Some(34963))
        } else {
            let bytes = mesh.indices().iter().flat_map(|i| i.to_le_bytes());
            self.view(bytes, Some(34963))
        };
        let indices = self.accessor(view, if small { 5123 } else { 5125 }, count, "SCALAR", "");
        let mode = match mesh.topology() {
            Topology::PointList => 0,
            Topology::LineList => 1,
            Topology::TriangleList => 4,
        };
        let mut json = String::from("{\"attributes\":{");
        for (i, (name, at)) in attributes.iter().enumerate() {
            let _ = write!(json, "{}\"{name}\":{at}", if i > 0 { "," } else { "" });
        }
        let _ = write!(
            json,
            "}},\"indices\":{indices},\"material\":{material},\"mode\":{mode}"
        );
        if !mesh.morph_targets().is_empty() {
            let mut targets = Vec::new();
            for target in mesh.morph_targets() {
                let mut parts = Vec::new();
                for (name, deltas) in [
                    ("POSITION", &target.position_deltas),
                    ("NORMAL", &target.normal_deltas),
                    ("TANGENT", &target.tangent_deltas),
                ] {
                    if !deltas.is_empty() {
                        let range = name == "POSITION";
                        let at = self.floats(deltas.iter().copied(), "VEC3", VERTEX, range);
                        parts.push(format!("\"{name}\":{at}"));
                    }
                }
                targets.push(format!("{{{}}}", parts.join(",")));
            }
            let _ = write!(json, ",\"targets\":[{}]", targets.join(","));
        }
        json.push('}');
        json
    }

    fn texture(&mut self, texture: &Arc<Texture>, node: &str) -> Result<usize, ExportError> {
        let key = Arc::as_ptr(texture) as usize;
        if let Some(at) = self.seen_textures.get(&key) {
            return Ok(*at);
        }
        let png = encode_png(texture.width(), texture.height(), texture.rgba())
            .filter(|_| texture.compressed_data().is_none())
            .ok_or_else(|| ExportError::CompressedTexture(node.to_owned()))?;
        let view = self.view(png, None);
        self.images.push(format!(
            "{{\"bufferView\":{view},\"mimeType\":\"image/png\"}}"
        ));
        let wrap = texture.address_modes().map(|mode| match mode {
            AddressMode::Repeat => 10497,
            AddressMode::MirrorRepeat => 33648,
            AddressMode::ClampToEdge => 33071,
        });
        let sampler = *self.seen_samplers.entry(wrap).or_insert_with(|| {
            let [s, t] = wrap;
            self.samplers.push(format!(
                "{{\"magFilter\":9729,\"minFilter\":9987,\"wrapS\":{s},\"wrapT\":{t}}}"
            ));
            self.samplers.len() - 1
        });
        self.textures.push(format!(
            "{{\"source\":{},\"sampler\":{sampler}}}",
            self.images.len() - 1
        ));
        self.seen_textures.insert(key, self.textures.len() - 1);
        Ok(self.textures.len() - 1)
    }

    /// One `name: {index, ...}` entry, or nothing when the slot is empty.
    fn slot(
        &mut self,
        name: &str,
        texture: Option<&Arc<Texture>>,
        uv: TextureTransform,
        more: &str,
        node: &str,
    ) -> Result<Option<String>, ExportError> {
        let Some(texture) = texture else {
            return Ok(None);
        };
        let mut json = format!(
            "\"{name}\":{{\"index\":{}{more}",
            self.texture(texture, node)?
        );
        if uv != TextureTransform::default() {
            self.uses("KHR_texture_transform");
            let _ = write!(
                json,
                ",\"extensions\":{{\"KHR_texture_transform\":{{\"offset\":{:?},\
                 \"rotation\":{:?},\"scale\":{:?}}}}}",
                uv.offset, uv.rotation, uv.scale
            );
        }
        json.push('}');
        Ok(Some(json))
    }

    fn material(&mut self, m: &Arc<Material>, node: &str) -> Result<usize, ExportError> {
        let key = Arc::as_ptr(m) as usize;
        if let Some(at) = self.seen_materials.get(&key) {
            return Ok(*at);
        }
        let mut pbr = vec![
            format!("\"baseColorFactor\":{:?}", m.base_color),
            format!("\"metallicFactor\":{:?}", m.metallic),
            format!("\"roughnessFactor\":{:?}", m.roughness),
        ];
        pbr.extend(self.slot(
            "baseColorTexture",
            m.texture.as_ref(),
            m.base_color_uv,
            "",
            node,
        )?);
        pbr.extend(self.slot(
            "metallicRoughnessTexture",
            m.metallic_roughness_texture.as_ref(),
            m.metallic_roughness_uv,
            "",
            node,
        )?);
        let mut all = vec![format!("\"pbrMetallicRoughness\":{{{}}}", pbr.join(","))];
        let scale = format!(",\"scale\":{:?}", m.normal_scale);
        all.extend(self.slot(
            "normalTexture",
            m.normal_texture.as_ref(),
            m.normal_uv,
            &scale,
            node,
        )?);
        let strength = format!(",\"strength\":{:?}", m.occlusion_strength);
        all.extend(self.slot(
            "occlusionTexture",
            m.occlusion_texture.as_ref(),
            m.occlusion_uv,
            &strength,
            node,
        )?);
        all.extend(self.slot(
            "emissiveTexture",
            m.emissive_texture.as_ref(),
            m.emissive_uv,
            "",
            node,
        )?);
        // glTF keeps emissive factors within 1 and stores the rest as a strength.
        let peak = m.emissive.into_iter().fold(1.0_f32, f32::max);
        let glow = peak * m.emissive_strength;
        if m.emissive != [0.0; 3] {
            all.push(format!(
                "\"emissiveFactor\":{:?}",
                m.emissive.map(|c| c / peak)
            ));
        }
        if m.transparent() {
            all.push("\"alphaMode\":\"BLEND\"".into());
        } else if let Some(cutoff) = m.alpha_cutoff {
            all.push(format!("\"alphaMode\":\"MASK\",\"alphaCutoff\":{cutoff:?}"));
        }
        if m.double_sided {
            all.push("\"doubleSided\":true".into());
        }
        let base = Material::default();
        let mut extra: Vec<(&'static str, String)> = Vec::new();
        if m.is_unlit() {
            extra.push(("KHR_materials_unlit", String::new()));
        }
        if glow != 1.0 && m.emissive != [0.0; 3] {
            let text = format!("\"emissiveStrength\":{glow:?}");
            extra.push(("KHR_materials_emissive_strength", text));
        }
        if m.clearcoat > 0.0 {
            let text = format!(
                "\"clearcoatFactor\":{:?},\"clearcoatRoughnessFactor\":{:?}",
                m.clearcoat, m.clearcoat_roughness
            );
            extra.push(("KHR_materials_clearcoat", text));
        }
        if m.sheen_color != [0.0; 3] {
            let text = format!(
                "\"sheenColorFactor\":{:?},\"sheenRoughnessFactor\":{:?}",
                m.sheen_color, m.sheen_roughness
            );
            extra.push(("KHR_materials_sheen", text));
        }
        if m.iridescence > 0.0 {
            let text = format!(
                "\"iridescenceFactor\":{:?},\"iridescenceIor\":{:?},\
                 \"iridescenceThicknessMaximum\":{:?}",
                m.iridescence, m.iridescence_ior, m.iridescence_thickness
            );
            extra.push(("KHR_materials_iridescence", text));
        }
        if m.transmission > 0.0 {
            let text = format!("\"transmissionFactor\":{:?}", m.transmission);
            extra.push(("KHR_materials_transmission", text));
        }
        if m.ior != base.ior {
            extra.push(("KHR_materials_ior", format!("\"ior\":{:?}", m.ior)));
        }
        if !extra.is_empty() {
            let parts: Vec<String> = extra
                .iter()
                .map(|(name, body)| format!("\"{name}\":{{{body}}}"))
                .collect();
            all.push(format!("\"extensions\":{{{}}}", parts.join(",")));
            extra.iter().for_each(|(name, _)| self.uses(name));
        }
        self.materials.push(format!("{{{}}}", all.join(",")));
        self.seen_materials.insert(key, self.materials.len() - 1);
        Ok(self.materials.len() - 1)
    }

    fn clip(
        &mut self,
        clip: &Clip,
        find: impl Fn(NodeId) -> Result<usize, ExportError>,
    ) -> Result<(), ExportError> {
        let (mut channels, mut samplers) = (Vec::new(), Vec::new());
        for track in clip.tracks() {
            let node = find(track.target())?;
            let input = self.floats(track.times().iter().map(|t| [*t]), "SCALAR", None, true);
            let (path, output) = match track.property() {
                Property::Rotation => {
                    let values = track.values().iter().map(|[w, x, y, z]| [*x, *y, *z, *w]);
                    ("rotation", self.floats(values, "VEC4", None, false))
                }
                other => {
                    let values = track.values().iter().map(|[x, y, z, _]| [*x, *y, *z]);
                    let path = if other == Property::Scale {
                        "scale"
                    } else {
                        "translation"
                    };
                    (path, self.floats(values, "VEC3", None, false))
                }
            };
            let interpolation = match track.interpolation() {
                Interpolation::Step => "STEP",
                Interpolation::Linear => "LINEAR",
                Interpolation::CubicSpline => "CUBICSPLINE",
            };
            channels.push(format!(
                "{{\"sampler\":{},\"target\":{{\"node\":{node},\"path\":\"{path}\"}}}}",
                samplers.len()
            ));
            samplers.push(format!(
                "{{\"input\":{input},\"output\":{output},\"interpolation\":\"{interpolation}\"}}"
            ));
        }
        if channels.is_empty() {
            return Ok(());
        }
        let mut json = String::from("{\"name\":");
        write_json_str(&mut json, clip.name());
        let _ = write!(
            json,
            ",\"channels\":[{}],\"samplers\":[{}]}}",
            channels.join(","),
            samplers.join(",")
        );
        self.animations.push(json);
        Ok(())
    }

    fn light(
        &mut self,
        name: &str,
        at: Vec3,
        along: Option<Vec3>,
        color: [f32; 3],
        body: (f32, String),
    ) {
        self.uses("KHR_lights_punctual");
        // Colors stay within 1, and the intensity takes the rest.
        let peak = color.into_iter().fold(0.0_f32, f32::max);
        let tint = color.map(|c| if peak > 0.0 { c / peak } else { 1.0 });
        let turn = along.map_or(Quat::default(), aim);
        self.nodes.push(format!(
            "{{\"name\":\"{name}\"{},\"extensions\":{{\"KHR_lights_punctual\":{{\"light\":{}}}}}}}",
            placement(Transform::new(at, turn, Vec3::ONE)),
            self.light_defs.len()
        ));
        self.light_defs.push(format!(
            "{{\"color\":{tint:?},\"intensity\":{:?},{}}}",
            body.0 * peak,
            body.1
        ));
    }

    fn lights(&mut self, stage: &Stage) {
        let rig = &stage.lights;
        if let Some(sun) = rig.sun {
            let body = "\"type\":\"directional\"".to_owned();
            self.light(
                "sun",
                Vec3::ZERO,
                Some(-sun.direction),
                sun.color,
                (1.0, body),
            );
        }
        for p in &rig.points {
            let body = format!("\"type\":\"point\",\"range\":{:?}", p.range);
            self.light(
                "point light",
                p.position,
                None,
                p.color,
                (p.intensity, body),
            );
        }
        for s in &rig.spots {
            let body = format!(
                "\"type\":\"spot\",\"range\":{:?},\"spot\":{{\"innerConeAngle\":{:?},\
                 \"outerConeAngle\":{:?}}}",
                s.range, s.inner_angle, s.outer_angle
            );
            self.light(
                "spot light",
                s.position,
                Some(s.direction),
                s.color,
                (s.intensity, body),
            );
        }
    }

    fn camera(&mut self, camera: PerspectiveCamera) {
        let pose = Mat4::look_at_rh(camera.eye(), camera.target(), camera.up())
            .and_then(Mat4::inverse)
            .and_then(Transform::from_matrix)
            .unwrap_or_default();
        let [near, far] = camera.clip_distances();
        self.camera_def = Some(format!(
            "{{\"type\":\"perspective\",\"perspective\":{{\"aspectRatio\":{:?},\"yfov\":{:?},\
             \"znear\":{near:?},\"zfar\":{far:?}}}}}",
            camera.aspect(),
            camera.fov_y()
        ));
        self.nodes.push(format!(
            "{{\"name\":\"camera\"{},\"camera\":0}}",
            placement(pose)
        ));
    }

    fn finish(mut self, roots: &[usize]) -> Result<Vec<u8>, ExportError> {
        while !self.bin.len().is_multiple_of(4) {
            self.bin.push(0);
        }
        let mut json = String::from("{\"asset\":{\"version\":\"2.0\",\"generator\":\"Tria.rs\"}");
        if !self.extensions.is_empty() {
            let _ = write!(json, ",\"extensionsUsed\":{:?}", self.extensions);
        }
        if !self.light_defs.is_empty() {
            let _ = write!(
                json,
                ",\"extensions\":{{\"KHR_lights_punctual\":{{\"lights\":[{}]}}}}",
                self.light_defs.join(",")
            );
        }
        let cameras: Vec<String> = self.camera_def.into_iter().collect();
        for (name, items) in [
            ("nodes", &self.nodes),
            ("meshes", &self.meshes),
            ("skins", &self.skins),
            ("cameras", &cameras),
            ("materials", &self.materials),
            ("textures", &self.textures),
            ("samplers", &self.samplers),
            ("images", &self.images),
            ("animations", &self.animations),
            ("accessors", &self.accessors),
            ("bufferViews", &self.views),
        ] {
            if !items.is_empty() {
                let _ = write!(json, ",\"{name}\":[{}]", items.join(","));
            }
        }
        if roots.is_empty() {
            json.push_str(",\"scene\":0,\"scenes\":[{}]");
        } else {
            let _ = write!(json, ",\"scene\":0,\"scenes\":[{{\"nodes\":{roots:?}}}]");
        }
        if !self.bin.is_empty() {
            let _ = write!(json, ",\"buffers\":[{{\"byteLength\":{}}}]", self.bin.len());
        }
        json.push('}');
        let mut text = json.into_bytes();
        while !text.len().is_multiple_of(4) {
            text.push(b' ');
        }
        let body = if self.bin.is_empty() {
            0
        } else {
            8 + self.bin.len()
        };
        let total = u32::try_from(12 + 8 + text.len() + body).map_err(|_| ExportError::TooLarge)?;
        let mut out = Vec::with_capacity(total as usize);
        out.extend(b"glTF");
        out.extend(2_u32.to_le_bytes());
        out.extend(total.to_le_bytes());
        out.extend((text.len() as u32).to_le_bytes());
        out.extend(b"JSON");
        out.extend(text);
        if !self.bin.is_empty() {
            out.extend((self.bin.len() as u32).to_le_bytes());
            out.extend(b"BIN\0");
            out.extend(self.bin);
        }
        Ok(out)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{json::JsonValue, serialize::SceneDocument};
    use tria_scene::Node;

    fn glb(scene: &str) -> Vec<u8> {
        let document = SceneDocument::from_json(scene).unwrap();
        let (stage, camera) = document.into_stage().unwrap();
        GlbExport::new(&stage).camera(camera).to_bytes().unwrap()
    }

    fn list(json: &JsonValue, key: &str) -> Vec<JsonValue> {
        match json.as_object(key).unwrap().get(key) {
            Some(JsonValue::Array(items)) => items.clone(),
            _ => Vec::new(),
        }
    }

    fn number(json: &JsonValue, key: &str) -> usize {
        match json.as_object(key).unwrap().get(key) {
            Some(JsonValue::Number(n)) => *n as usize,
            other => panic!("{key}: {other:?}"),
        }
    }

    #[test]
    fn chunks_views_and_shared_resources_are_consistent() {
        let scene = r#"{"materials":[{"metallic":1}],"nodes":[
            {"name":"group \"a\""},
            {"name":"one","parent":0,"primitive":"box","material":0},
            {"name":"two","primitive":"sphere","translation":[2,0,0]},
            {"name":"gone","primitive":"torus","visible":false}]}"#;
        let bytes = glb(scene);
        assert_eq!(bytes, glb(scene));
        let word = |at: usize| u32::from_le_bytes(bytes[at..at + 4].try_into().unwrap()) as usize;
        assert_eq!((word(4), word(8)), (2, bytes.len()));
        let split = 20 + word(12);
        assert_eq!(split + 8 + word(split), bytes.len());
        let json = std::str::from_utf8(&bytes[20..split]).unwrap();
        let json = crate::json::parse(json).unwrap();
        // Group, two shapes, sun and camera. The hidden node stays out.
        assert_eq!(list(&json, "nodes").len(), 5);
        assert_eq!(list(&json, "meshes").len(), 2);
        let views = list(&json, "bufferViews");
        for view in &views {
            let end = number(view, "byteOffset") + number(view, "byteLength");
            assert!(end <= word(split) && number(view, "byteOffset").is_multiple_of(4));
        }
        for accessor in list(&json, "accessors") {
            let kind = accessor.as_object("type").unwrap().get("type").cloned();
            let width = match kind {
                Some(JsonValue::String(s)) if s == "SCALAR" => 1,
                Some(JsonValue::String(s)) => usize::from(s.as_bytes()[3] - b'0'),
                other => panic!("{other:?}"),
            };
            let size = if number(&accessor, "componentType") == 5123 {
                2
            } else {
                4
            };
            let view = &views[number(&accessor, "bufferView")];
            let bytes = width * size * number(&accessor, "count");
            assert_eq!(number(view, "byteLength"), bytes);
        }
    }

    #[test]
    fn lights_aim_at_every_direction() {
        for d in [
            Vec3::X,
            Vec3::Y,
            Vec3::Z,
            -Vec3::Z,
            Vec3::new(-0.3, -0.8, 0.52),
        ] {
            let d = d.try_normalize().unwrap();
            let turned = Mat4::from_quat(aim(d)).unwrap().transform_vector(-Vec3::Z);
            assert!((turned - d).length() < 1e-5, "{d:?} {turned:?}");
        }
    }

    #[test]
    fn an_empty_stage_and_a_foreign_node_are_handled() {
        let mut stage = Stage::default();
        assert!(GlbExport::new(&stage).to_bytes().is_ok());
        let stray = stage.scene.add_root(Node::new("stray")).unwrap();
        let bone = stage.scene.add_root(Node::new("bone")).unwrap();
        let skin = Skin::new(vec![bone], vec![Mat4::default()]).unwrap();
        let mesh = stage.meshes.insert(MeshData::plane(1.0, 1.0).unwrap());
        let material = stage.materials.insert(Material::default());
        stage.attach(stray, mesh, material).unwrap();
        stage.scene.remove_subtree(bone).unwrap();
        let result = GlbExport::new(&stage).skin(stray, &skin).to_bytes();
        assert_eq!(result, Err(ExportError::MissingNode(bone)));
    }
}
