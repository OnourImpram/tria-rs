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
use std::{
    borrow::Cow,
    collections::{HashMap, HashSet},
    fmt,
    fmt::Write as _,
    sync::Arc,
};

use tria_animation::{
    AnimationError, Clip, Influences, Interpolation, JointPalette, Property, Skin,
};
use tria_camera::{OrthographicCamera, PerspectiveCamera};
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Color, Mat4, Quat, Vec3};
use tria_render::{
    AddressMode, ColorSpace, FrameError, LightingRig, Material, ShadingModel, Stage, Texture,
    TextureFilter, TextureTransform, encode_png,
};
use tria_scene::{Node, NodeId, SceneError, Transform, WorldNode};

use crate::json::write_json_str;

/// Why a stage could not be exported.
#[derive(Clone, Debug, PartialEq)]
pub enum ExportError {
    /// The scene graph is invalid.
    Scene(SceneError),
    /// The material uses GPU-only compressed mip bytes. This writer exports PNG,
    /// not KTX2 containers. Keep the RGBA source for export.
    CompressedTexture(String),
    /// A clip or skin refers to a node that is not in the scene.
    MissingNode(NodeId),
    /// A value has no valid form in glTF, so importers would reject the file.
    Invalid {
        /// Name of the node, or a place in the stage such as `lights.spots[0]` or `camera`.
        node: String,
        /// The field as written in code, such as `outer_angle`.
        field: &'static str,
        /// What is wrong with the value and what glTF allows.
        reason: String,
    },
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
            Self::Invalid {
                node,
                field,
                reason,
            } => write!(f, "cannot export `{node}`: `{field}` {reason}"),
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

fn invalid(node: &str, field: &'static str, reason: impl Into<String>) -> ExportError {
    ExportError::Invalid {
        node: node.to_owned(),
        field,
        reason: reason.into(),
    }
}

fn require(
    ok: bool,
    node: &str,
    field: &'static str,
    value: f32,
    expected: &str,
) -> Result<(), ExportError> {
    let error = || invalid(node, field, format!("is {value}, expected {expected}"));
    ok.then_some(()).ok_or_else(error)
}

/// One morph-weight animation track to export. This does not change the
/// transform-only semantics of [`Clip`]; it is a borrowed key stream that can
/// be authored or taken from an asset's decoded animation channels.
#[derive(Clone, Copy, Debug)]
pub struct MorphWeightTrack<'a> {
    /// Node with the exported morph targets.
    pub target: NodeId,
    /// Finite, nonnegative, strictly increasing times in seconds.
    pub times: &'a [f32],
    /// Number of weights in each key. Must equal the node's exported target count.
    pub target_count: usize,
    /// Interpolation between keys.
    pub interpolation: Interpolation,
    /// Finite flattened values, with `target_count` weights per STEP/LINEAR key.
    /// Each CUBICSPLINE key stores three blocks: incoming tangent, value, outgoing
    /// tangent. Tangents are derivatives per second, as in glTF.
    pub values: &'a [f32],
}

#[derive(Clone)]
struct ExportAnimation<'a> {
    name: Cow<'a, str>,
    transforms: Option<Cow<'a, Clip>>,
    weights: Vec<MorphWeightTrack<'a>>,
    // An imported animation can include longer channels outside the selected
    // scene. In that case its original duration still defines playback.
    duration: Option<f32>,
}

#[derive(Clone, Copy)]
enum ExportCamera {
    Perspective(PerspectiveCamera),
    Orthographic(OrthographicCamera),
}

#[cfg(feature = "assets")]
#[derive(Clone)]
struct ExportAssetCameras<'a> {
    definitions: &'a [crate::assets::GltfCamera],
    // Source binding order is retained for deterministic error reporting.
    bindings: Vec<(NodeId, usize)>,
}

/// Collects what goes into the file.
///
/// Exported are the visible node tree, supported vertex streams, named morph targets, explicitly
/// supplied skins, transform and morph-weight clips, punctual stage lights, an optional native
/// perspective or symmetric orthographic camera, explicitly supplied original glTF camera
/// resources and bindings (with the `assets` feature), RGBA textures as PNG, and materials with
/// clearcoat, sheen, iridescence, transmission,
/// IOR, specular, anisotropy, emissive strength and the unlit flag. This writer omits hidden
/// nodes, particles, splats, debug lines, rectangular lights, shadows, the environment and
/// image effects, as well as widths and dashes of lines and sizes of points and sprites.
/// Toon, matcap, normal, depth and custom
/// shading become the standard model. This is stage authoring, not a lossless source-format
/// converter: arbitrary source metadata, original compression and unavailable image/vertex
/// streams are not reconstructed.
///
/// Values are written in the form glTF asks for: rotations, normals and tangents get unit
/// length, skin weights sum to 1, and a spot light with a hard edge gets an inner angle just
/// below the outer one. What has no such form is an [`ExportError::Invalid`] that names the
/// node and the field. A mesh whose normals are all zero is written without normals.
#[derive(Clone)]
pub struct GlbExport<'a> {
    stage: &'a Stage,
    lighting_rig: Option<&'a LightingRig>,
    camera: Option<ExportCamera>,
    #[cfg(feature = "assets")]
    asset_cameras: Option<ExportAssetCameras<'a>>,
    animations: Vec<ExportAnimation<'a>>,
    skins: Vec<(NodeId, &'a Skin)>,
}

impl<'a> GlbExport<'a> {
    /// Starts with the visible scene and its lights.
    #[must_use]
    pub const fn new(stage: &'a Stage) -> Self {
        Self {
            stage,
            lighting_rig: None,
            camera: None,
            #[cfg(feature = "assets")]
            asset_cameras: None,
            animations: Vec::new(),
            skins: Vec::new(),
        }
    }

    /// Adds or replaces the explicit perspective camera.
    #[must_use]
    pub const fn camera(mut self, camera: PerspectiveCamera) -> Self {
        self.camera = Some(ExportCamera::Perspective(camera));
        self
    }

    /// Adds or replaces the explicit orthographic camera.
    ///
    /// glTF supports symmetric signed half-extents. Off-center native bounds
    /// have no equivalent projection at the same eye; writing such a camera
    /// returns a named `ExportError::Invalid` instead of shifting the eye.
    /// Only one explicit native snapshot camera is written; original source
    /// camera resources and bindings are not discovered automatically.
    #[must_use]
    pub const fn orthographic_camera(mut self, camera: OrthographicCamera) -> Self {
        self.camera = Some(ExportCamera::Orthographic(camera));
        self
    }

    /// Adds or replaces the original glTF camera resource set of a parsed asset.
    ///
    /// Retains every definition in source order, including unused resources,
    /// optional names and absent perspective aspect/far fields. The selected
    /// instance's `nodes` slice maps source node ordinals to live stage IDs.
    /// A missing entry or `None` omits that binding, not its definition.
    /// Explicit mapped camera nodes must be distinct and part of the visible
    /// exported tree; ambiguous, foreign, stale or hidden IDs produce a named
    /// [`ExportError::Invalid`]. Current node transforms and hierarchy are used.
    ///
    /// This does not activate cameras or discover original resources automatically.
    /// Existing explicit native snapshot selection remains independent; if
    /// supplied, the snapshot is appended after the authored definitions as a
    /// separate root. An empty parsed camera set clears this optional authoring.
    #[cfg(feature = "assets")]
    pub fn asset_cameras(
        mut self,
        parsed: &'a crate::assets::ParsedGltf,
        nodes: &[Option<NodeId>],
    ) -> Result<Self, ExportError> {
        let definitions = parsed.cameras();
        let mut bindings = Vec::new();
        let mut seen = HashSet::new();
        for binding in parsed.camera_bindings() {
            let Some(node) = nodes.get(binding.source_node).copied().flatten() else {
                continue;
            };
            if binding.camera_index >= definitions.len() {
                return Err(invalid(
                    "asset_cameras",
                    "camera_index",
                    "must index an authored camera definition",
                ));
            }
            if !seen.insert(node) {
                return Err(invalid(
                    "asset_cameras",
                    "nodes",
                    format!("maps multiple camera bindings to {node:?}"),
                ));
            }
            bindings.push((node, binding.camera_index));
        }
        self.asset_cameras = Some(ExportAssetCameras {
            definitions,
            bindings,
        });
        Ok(self)
    }

    /// Uses an already world-resolved lighting rig instead of the stage's stored lights.
    /// This is useful for an editor's node-following lights without mutating or drawing the stage.
    #[must_use]
    pub const fn lighting_rig(mut self, rig: &'a LightingRig) -> Self {
        self.lighting_rig = Some(rig);
        self
    }

    /// Adds an animation clip.
    #[must_use]
    pub fn clip(mut self, clip: &'a Clip) -> Self {
        self.animations.push(ExportAnimation {
            name: Cow::Borrowed(clip.name()),
            transforms: Some(Cow::Borrowed(clip)),
            weights: Vec::new(),
            duration: None,
        });
        self
    }

    /// Adds an animation containing transform channels, morph-weight channels,
    /// or both. All channels are exported into one glTF animation. The duration
    /// is the maximum key/clip duration; earlier tracks hold their last value.
    /// An empty selection adds no animation. Key data is validated by [`Self::to_bytes`].
    #[must_use]
    pub fn animation(
        mut self,
        name: impl Into<Cow<'a, str>>,
        transforms: Option<&'a Clip>,
        weights: impl IntoIterator<Item = MorphWeightTrack<'a>>,
    ) -> Self {
        self.animations.push(ExportAnimation {
            name: name.into(),
            transforms: transforms.map(Cow::Borrowed),
            weights: weights.into_iter().collect(),
            duration: None,
        });
        self
    }

    /// Re-export a parsed animation against the node mapping of an authoring
    /// stage, preserving all selected transform and morph-weight channels and
    /// their original keys/interpolation. Channels not in the selected scene
    /// are omitted, just as with `Animation::clip_for_nodes`. The stage must
    /// contain unbaked morph targets, not an already CPU-deformed pose.
    #[cfg(feature = "assets")]
    pub fn asset_animation(
        self,
        animation: &'a crate::assets::Animation,
        nodes: &[Option<NodeId>],
    ) -> Result<Self, ExportError> {
        self.asset_animation_with_morph_nodes(animation, nodes, nodes)
    }

    /// Re-export a parsed animation with independent transform and live morph
    /// target mappings. Useful when an editor replaces a mesh but leaves its
    /// transform animation in place. Both slices use original asset node
    /// ordinals; a missing mapping omits only that kind of channel. Original
    /// duration and the existing terminal-hold policy are retained.
    #[cfg(feature = "assets")]
    pub fn asset_animation_with_morph_nodes(
        mut self,
        animation: &'a crate::assets::Animation,
        nodes: &[Option<NodeId>],
        morph_nodes: &[Option<NodeId>],
    ) -> Result<Self, ExportError> {
        let transforms = animation
            .clip_for_nodes(nodes)
            .map_err(|e| invalid(&animation.name, "animation", e.to_string()))?;
        let weights = animation
            .morph_channels()
            .filter_map(|channel| {
                let target = morph_nodes.get(channel.node).copied().flatten()?;
                Some(MorphWeightTrack {
                    target,
                    times: channel.times,
                    target_count: channel.target_count,
                    interpolation: channel.interpolation,
                    values: channel.values,
                })
            })
            .collect();
        self.animations.push(ExportAnimation {
            name: Cow::Borrowed(&animation.name),
            transforms: transforms.map(Cow::Owned),
            weights,
            duration: Some(animation.duration),
        });
        Ok(self)
    }

    /// Binds the meshes of `node` to a skeleton.
    #[must_use]
    pub fn skin(mut self, node: NodeId, skin: &'a Skin) -> Self {
        self.skins.push((node, skin));
        self
    }

    /// Writes the file. Equal input gives equal bytes.
    ///
    /// Intended for glTF readers, including `Imported::glb` within its supported surface.
    /// Stages beyond the default import budget need `Imported::glb_with_limits`.
    pub fn to_bytes(&self) -> Result<Vec<u8>, ExportError> {
        self.write_bytes(None)
    }

    /// Writes a visible branch with its local transforms and transform-only
    /// ancestor shells, preserving its placement in the original scene.
    /// The selected node and its visible descendants use the ordinary mesh
    /// writer, including layer filtering. Ancestor meshes, siblings, other
    /// roots, stage lights, cameras, animations and supplied skins are omitted.
    /// The original stage and its process-local node IDs are not modified.
    /// Like the ordinary writer, this is not lossless source-format recovery.
    pub fn visible_branch(stage: &'a Stage, root: NodeId) -> Result<Vec<u8>, ExportError> {
        let scene = &stage.scene;
        let unavailable = || invalid("selected branch", "node", "must be visible in the scene");
        let node = scene
            .node(root)
            .filter(|n| n.is_visible())
            .ok_or_else(unavailable)?;
        let mut parent = node.parent();
        let mut shells = HashSet::new();
        while let Some(id) = parent {
            if id == root || !shells.insert(id) {
                return Err(unavailable());
            }
            parent = scene
                .node(id)
                .filter(|n| n.is_visible())
                .ok_or_else(unavailable)?
                .parent();
        }
        Self::new(stage).write_bytes(Some((root, &shells)))
    }

    /// Writes a bounded, visible static branch with its original local placement.
    ///
    /// Ancestors are transform-only shells. Hidden subtrees, masked, empty and
    /// unrelated draws contribute no geometry or material resources. Active
    /// nonempty draws must be ordinary triangles with supported static shading
    /// and decoded textures, without skin or morph data. The scene is unchanged.
    ///
    /// Work limits include 4,096 included nodes, 65,536 root/child candidates,
    /// 65,536 binding entries, 250,000 vertex items, 750,000 index items, 64 MiB
    /// of decoded RGBA input and 1 MiB of included UTF-8 node names. Geometry and
    /// texture input is charged per admitted binding, even when resources are
    /// shared. The candidate limit also counts unrelated roots and direct
    /// children of included nodes because the writer visits those entries.
    /// The complete GLB must fit `max_bytes` (at most 64 MiB); this is not a
    /// limit on all intermediate writer allocations.
    pub fn visible_static_branch_bounded(
        stage: &'a Stage,
        root: NodeId,
        max_bytes: usize,
    ) -> Result<Vec<u8>, ExportError> {
        if max_bytes > STATIC_BRANCH_MAX_BYTES {
            return Err(invalid("selected branch", "max_bytes", "exceeds 64 MiB"));
        }
        let shells = static_branch_shells(stage, root)?;
        validate_static_branch(stage, root, &shells)?;
        let bytes = Self::new(stage).write_bytes(Some((root, &shells)))?;
        if bytes.len() > max_bytes {
            return Err(invalid(
                "selected branch",
                "max_bytes",
                "is smaller than the complete GLB",
            ));
        }
        Ok(bytes)
    }

    fn write_bytes(
        &self,
        branch: Option<(NodeId, &HashSet<NodeId>)>,
    ) -> Result<Vec<u8>, ExportError> {
        let mut out = Writer::default();
        let scene = &self.stage.scene;
        let mut order = Vec::new();
        let mut world = Vec::new();
        let roots = scene.roots().iter().rev();
        let mut pending: Vec<_> = roots
            .map(|id| (*id, Mat4::IDENTITY, branch.is_none()))
            .collect();
        while let Some((id, above, in_branch)) = pending.pop() {
            let in_branch = in_branch || branch.is_some_and(|(root, _)| root == id);
            if !in_branch && !branch.is_some_and(|(_, shells)| shells.contains(&id)) {
                continue;
            }
            if let Some(node) = scene.node(id).filter(|n| n.is_visible()) {
                let placed = place(node, above)?;
                order.push(id);
                world.push(WorldNode {
                    id,
                    parent: node.parent(),
                    world: placed,
                    visible: true,
                });
                pending.extend(
                    node.children()
                        .iter()
                        .rev()
                        .map(|c| (*c, placed, in_branch)),
                );
            }
        }
        let index: HashMap<NodeId, usize> = order.iter().copied().zip(0..).collect();
        let find = |id: NodeId| index.get(&id).copied().ok_or(ExportError::MissingNode(id));

        #[cfg(feature = "assets")]
        let camera_bindings = {
            let mut bindings = HashMap::new();
            if let Some(authored) = &self.asset_cameras {
                // Use the very same visible tree as the writer, not a separate
                // ancestry walk or assumptions about source node ordinals.
                for &(node, camera) in &authored.bindings {
                    if !index.contains_key(&node) {
                        return Err(invalid(
                            "asset_cameras",
                            "nodes",
                            format!("maps {node:?} outside the visible exported scene"),
                        ));
                    }
                    bindings.insert(node, camera);
                }
                out.asset_cameras(authored.definitions)?;
            }
            bindings
        };
        let mut target_counts = HashMap::new();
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
            // Ancestors preserve only their local placement and included
            // children. Their meshes must not allocate resources in the file.
            if branch.is_some_and(|(_, shells)| shells.contains(id)) {
                json.push('}');
                out.nodes.push(json);
                continue;
            }
            #[cfg(feature = "assets")]
            if let Some(camera) = camera_bindings.get(id) {
                let _ = write!(json, r#","camera":{camera}"#);
            }
            let skin = self.skins.iter().find(|(n, _)| n == id).map(|(_, s)| *s);
            if let Some((mesh, targets)) = out.mesh(self.stage, *id, node.name(), skin.is_some())? {
                target_counts.insert(*id, targets);
                let _ = write!(json, ",\"mesh\":{mesh}");
                // Like the renderers, take missing weights as 0 and ignore those past the end.
                let weights = self.stage.node_morph_weights(*id).unwrap_or_default();
                let mut weights: Vec<f32> = weights.iter().copied().take(targets).collect();
                if !weights.is_empty() {
                    weights.resize(targets, 0.0);
                    for w in &weights {
                        let finite = "a finite number";
                        require(w.is_finite(), node.name(), "morph weights", *w, finite)?;
                    }
                    let _ = write!(json, ",\"weights\":{weights:?}");
                }
                let mut palette = None;
                if let Some(skin) = skin {
                    let joints = skin.joints().iter().map(|j| find(*j));
                    let joints: Vec<usize> = joints.collect::<Result<_, _>>()?;
                    let pose = skin.palette_from_world(&world, *id);
                    palette = Some(pose.map_err(|e| unposed(node.name(), e))?);
                    let inverse = skin.inverse_bind_matrices().iter().map(|m| m.elements);
                    let inverse = out.floats(inverse, "MAT4", None, false);
                    let _ = write!(json, ",\"skin\":{}", out.skins.len());
                    out.skins.push(format!(
                        "{{\"joints\":{joints:?},\"inverseBindMatrices\":{inverse}}}"
                    ));
                }
                if palette.is_some() || !weights.is_empty() {
                    for (mesh, _) in shapes(self.stage, *id) {
                        pose(mesh, node.name(), &weights, palette.as_ref())?;
                    }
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
        for animation in &self.animations {
            out.animation(animation, find, &target_counts)?;
        }
        if branch.is_none() {
            out.lights(self.lighting_rig.unwrap_or(&self.stage.lights))?;
        } else if target_counts.is_empty() {
            return Err(invalid(
                "selected branch",
                "meshes",
                "must include visible geometry",
            ));
        }
        if let Some(camera) = self.camera {
            out.camera(camera)?;
        }
        roots.extend(order.len()..out.nodes.len());
        // All joints of a skin need a common node above them.
        let top = |id: &NodeId| {
            let up = |id: &NodeId| scene.node(*id).and_then(Node::parent);
            std::iter::successors(Some(*id), up).last()
        };
        let split = |skin: &Skin| skin.joints().windows(2).any(|j| top(&j[0]) != top(&j[1]));
        if self.skins.iter().any(|(_, skin)| split(skin)) {
            let all = format!("{{\"name\":\"root\",\"children\":{roots:?}}}");
            roots = vec![out.nodes.len()];
            out.nodes.push(all);
        }
        out.finish(&roots)
    }
}

const STATIC_BRANCH_MAX_BYTES: usize = 64 * 1024 * 1024;
const STATIC_BRANCH_MAX_NODES: usize = 4096;

fn unavailable_branch() -> ExportError {
    invalid(
        "selected branch",
        "node",
        "must be visible in the scene with a valid hierarchy",
    )
}

fn static_branch_shells(stage: &Stage, root: NodeId) -> Result<HashSet<NodeId>, ExportError> {
    let scene = &stage.scene;
    let mut parent = scene
        .node(root)
        .filter(|node| node.is_visible())
        .ok_or_else(unavailable_branch)?
        .parent();
    let mut shells = HashSet::new();
    while let Some(id) = parent {
        if id == root || shells.contains(&id) {
            return Err(unavailable_branch());
        }
        if shells.len() >= STATIC_BRANCH_MAX_NODES - 1 {
            return Err(invalid(
                "selected branch",
                "nodes",
                "exceeds the included node limit",
            ));
        }
        shells.insert(id);
        parent = scene
            .node(id)
            .filter(|node| node.is_visible())
            .ok_or_else(unavailable_branch)?
            .parent();
    }
    Ok(shells)
}

#[derive(Default)]
struct StaticBranchBudget {
    nodes: usize,
    candidates: usize,
    bindings: usize,
    vertices: usize,
    indices: usize,
    texture_bytes: usize,
    name_bytes: usize,
}

fn charge_branch(
    total: &mut usize,
    amount: usize,
    limit: usize,
    field: &'static str,
) -> Result<(), ExportError> {
    *total = total
        .checked_add(amount)
        .filter(|&next| next <= limit)
        .ok_or_else(|| {
            invalid(
                "selected branch",
                field,
                "exceeds the static branch work limit",
            )
        })?;
    Ok(())
}

fn validate_static_branch(
    stage: &Stage,
    root: NodeId,
    shells: &HashSet<NodeId>,
) -> Result<(), ExportError> {
    let scene = &stage.scene;
    let mut budget = StaticBranchBudget::default();
    charge_branch(
        &mut budget.candidates,
        scene.roots().len(),
        65_536,
        "candidates",
    )?;
    let mut pending: Vec<_> = scene
        .roots()
        .iter()
        .rev()
        .map(|&id| (id, None, false))
        .collect();
    let mut seen = HashSet::new();
    while let Some((id, parent, in_branch)) = pending.pop() {
        let in_branch = in_branch || id == root;
        if !in_branch && !shells.contains(&id) {
            continue;
        }
        let node = scene
            .node(id)
            .filter(|node| node.parent() == parent)
            .ok_or_else(unavailable_branch)?;
        if !seen.insert(id) {
            return Err(unavailable_branch());
        }
        if !node.is_visible() {
            continue;
        }
        charge_branch(&mut budget.nodes, 1, STATIC_BRANCH_MAX_NODES, "nodes")?;
        charge_branch(
            &mut budget.name_bytes,
            node.name().len(),
            1024 * 1024,
            "name bytes",
        )?;
        charge_branch(
            &mut budget.candidates,
            node.children().len(),
            65_536,
            "candidates",
        )?;
        if !shells.contains(&id) {
            validate_static_draws(stage, id, node, &mut budget)?;
        }
        pending.extend(
            node.children()
                .iter()
                .rev()
                .map(|&child| (child, Some(id), in_branch)),
        );
    }
    if !seen.contains(&root) || !shells.iter().all(|id| seen.contains(id)) {
        return Err(unavailable_branch());
    }
    Ok(())
}

fn validate_static_draws(
    stage: &Stage,
    id: NodeId,
    node: &Node,
    budget: &mut StaticBranchBudget,
) -> Result<(), ExportError> {
    let bindings = stage.node_bindings(id);
    charge_branch(&mut budget.bindings, bindings.len(), 65_536, "bindings")?;
    let deny = |field, reason| invalid(node.name(), field, reason);
    for binding in bindings {
        if stage.layer_mask & binding.layer_mask == 0 {
            continue;
        }
        let (Some(mesh), Some(material)) = (
            stage.meshes.get(binding.mesh),
            stage.materials.get(binding.material),
        ) else {
            return Err(deny(
                "bindings",
                "must reference live mesh and material resources",
            ));
        };
        if mesh.indices().is_empty() {
            continue;
        }
        if mesh.topology() != Topology::TriangleList {
            return Err(deny("topology", "must be triangles"));
        }
        if binding.skin_index.is_some() || mesh.joints().is_some() || mesh.weights().is_some() {
            return Err(deny("skin", "must not contain skin data"));
        }
        if !mesh.morph_targets().is_empty() {
            return Err(deny("morph targets", "must be absent"));
        }
        if stage
            .node_morph_weights(id)
            .is_some_and(|weights| !weights.is_empty())
        {
            return Err(deny("morph weights", "must be absent"));
        }
        if !matches!(
            material.shading_model,
            ShadingModel::Standard | ShadingModel::Physical | ShadingModel::Unlit
        ) {
            return Err(deny("shading model", "must be Standard, Physical or Unlit"));
        }
        charge_branch(
            &mut budget.vertices,
            mesh.vertices().len(),
            250_000,
            "vertices",
        )?;
        charge_branch(
            &mut budget.indices,
            mesh.indices().len(),
            750_000,
            "indices",
        )?;
        for texture in [
            material.texture.as_deref(),
            material.normal_texture.as_deref(),
            material.metallic_roughness_texture.as_deref(),
            material.occlusion_texture.as_deref(),
            material.emissive_texture.as_deref(),
        ]
        .into_iter()
        .flatten()
        {
            if texture.compressed_data().is_some() {
                return Err(ExportError::CompressedTexture(node.name().to_owned()));
            }
            charge_branch(
                &mut budget.texture_bytes,
                texture.rgba().len(),
                STATIC_BRANCH_MAX_BYTES,
                "texture bytes",
            )?;
        }
    }
    Ok(())
}

/// World matrix of a node, or the part of its transform that no file can hold.
fn place(node: &Node, above: Mat4) -> Result<Mat4, ExportError> {
    let t = *node.transform();
    let Some(local) = t.matrix() else {
        let (field, reason) = if !t.translation().is_finite() {
            ("translation", "must be finite")
        } else if t.rotation().try_normalize().is_none() {
            ("rotation", "must be a finite quaternion that is not zero")
        } else {
            ("scale", "must be finite")
        };
        return Err(invalid(node.name(), field, reason));
    };
    let world = if node.parent().is_none() {
        local
    } else {
        above.mul_mat4(local)
    };
    let overflow = || invalid(node.name(), "transform", "overflows below its parents");
    world.is_finite().then_some(world).ok_or_else(overflow)
}

fn unposed(node: &str, error: AnimationError) -> ExportError {
    invalid(node, "skin", format!("cannot be posed: {error}"))
}

/// The meshes and materials a node shows. glTF does not allow empty accessors.
fn shapes(stage: &Stage, id: NodeId) -> impl Iterator<Item = (&Arc<MeshData>, &Arc<Material>)> {
    let seen = |mask: u32| mask & stage.layer_mask != 0;
    let bindings = stage.node_bindings(id).iter();
    bindings
        .filter(move |b| seen(b.layer_mask))
        .filter_map(|b| Some((stage.meshes.get(b.mesh)?, stage.materials.get(b.material)?)))
        .filter(|(mesh, _)| !mesh.indices().is_empty())
}

/// Validate only material data; keep ordinary writer errors identical.
fn validate_export_material(m: &Material, node: &str) -> Result<(), ExportError> {
    m.validate().map_err(|error| match error {
        FrameError::InvalidMaterial(e) => invalid(
            node,
            e.field,
            format!("is {}, expected {}", e.value, e.expected),
        ),
        other => invalid(node, "material", other.to_string()),
    })
}

/// The emitted factor/strength pair keeps glTF's emissive factor at most one.
fn exported_emissive(m: &Material) -> (f32, f32) {
    let peak = m.emissive.into_iter().fold(1.0_f32, f32::max);
    (peak, peak * m.emissive_strength)
}

/// KHR_materials_unlit cannot coexist with the physical material extensions.
/// Optical transmission is authored, even on a MASK material. Lines and points
/// also use native emissive strength (including styled flat primitives), unlike
/// unlit triangles. An incompatible active wire contribution must fail rather
/// than silently disappear. Check per exported draw, before any cache lookup.
fn validate_unlit_draw(mesh: &MeshData, m: &Material, node: &str) -> Result<(), ExportError> {
    if !m.is_unlit() {
        return Ok(());
    }
    let (_, glow) = exported_emissive(m);
    let incompatible = if m.transmission > 0.0 {
        Some((
            "transmission",
            "cannot be represented together with KHR_materials_unlit",
        ))
    } else if mesh.topology() != Topology::TriangleList
        && m.emissive != [0.0; 3]
        && glow.is_finite()
        && glow != 1.0
    {
        Some((
            "emissive_strength",
            "cannot preserve a line or point's emissive contribution with KHR_materials_unlit",
        ))
    } else {
        None
    };
    if let Some((field, reason)) = incompatible {
        // Do not mask a pre-existing invalid material error with this narrower
        // representability check. The normal material path still validates all
        // other inputs, including a non-finite factor/strength product.
        validate_export_material(m, node)?;
        return Err(invalid(node, field, reason));
    }
    Ok(())
}

/// Normals of unit length, or nothing when all are zero. A vertex without a usable normal
/// takes the one its triangles give.
fn unit_normals(mesh: &MeshData) -> Option<Vec<Vec3>> {
    let v = mesh.vertices();
    let unit: Vec<_> = v.iter().map(|v| v.normal.try_normalize()).collect();
    if unit.iter().all(Option::is_none) {
        return None;
    }
    let mut faces = None;
    if unit.contains(&None) && mesh.topology() == Topology::TriangleList {
        let positions = v.iter().map(|v| v.position).collect();
        faces = MeshData::from_positions(positions, mesh.indices().to_vec()).ok();
    }
    let around = |i: usize| faces.as_ref()?.vertices()[i].normal.try_normalize();
    let filled = |(i, n): (usize, Option<Vec3>)| n.or_else(|| around(i)).unwrap_or(Vec3::Z);
    Some(unit.into_iter().enumerate().map(filled).collect())
}

/// Tangents of unit length with a handedness of 1 or -1. The stream is left out when one of
/// them is too short, where the renderers derive it from the texture coordinates.
fn unit_tangents(mesh: &MeshData) -> Option<Vec<[f32; 4]>> {
    let unit = |[x, y, z, w]: &[f32; 4]| {
        let t = Vec3::new(*x, *y, *z);
        let t = t.try_normalize().filter(|_| t.length() > 0.5)?;
        Some([t.x, t.y, t.z, if *w < 0.0 { -1.0 } else { 1.0 }])
    };
    mesh.tangents()?.iter().map(unit).collect()
}

/// Normal offsets that fit normals of unit length.
fn normal_deltas(
    mesh: &MeshData,
    deltas: &[[f32; 3]],
    node: &str,
) -> Result<Vec<Vec3>, ExportError> {
    let scaled = mesh.vertices().iter().zip(deltas).map(|(v, d)| {
        let length = v.normal.length();
        let divisor = if length > 0.0 { length } else { 1.0 };
        let delta = Vec3::new(d[0] / divisor, d[1] / divisor, d[2] / divisor);
        let overflow = || invalid(node, "normal_deltas", "overflow beside such short normals");
        delta.is_finite().then_some(delta).ok_or_else(overflow)
    });
    scaled.collect()
}

/// Tangent offsets must be scaled by the same divisor as their exported rest
/// tangent. Direction would change at nonzero morph weights otherwise.
fn tangent_deltas(mesh: &MeshData, deltas: &[[f32; 3]]) -> Vec<[f32; 3]> {
    mesh.tangents()
        .into_iter()
        .flatten()
        .zip(deltas)
        .map(|(t, d)| {
            let length = Vec3::new(t[0], t[1], t[2]).length();
            // This function is only used when unit_tangents accepts the stream.
            d.map(|v| v / length)
        })
        .collect()
}

/// Weights that sum to 1 and name each joint once, or what is wrong with them.
fn influences(mesh: &MeshData) -> Option<Result<Vec<Influences>, String>> {
    let (joints, weights) = (mesh.joints()?, mesh.weights()?);
    let clean = |(i, (joints, weights)): (usize, (&[u16; 4], &[f32; 4]))| {
        let (mut joints, mut weights) = (*joints, weights.map(f64::from));
        if let Some(w) = weights.iter().find(|w| **w < 0.0) {
            return Err(format!("of vertex {i} hold {w}, expected 0 or more"));
        }
        for k in 0..4 {
            if let Some(first) = (0..k).find(|j| joints[*j] == joints[k]) {
                weights[first] += std::mem::take(&mut weights[k]);
            }
        }
        let sum: f64 = weights.iter().sum();
        if sum <= 1e-5 {
            return Err(format!(
                "of vertex {i} sum to {sum}, but each needs a joint"
            ));
        }
        let weights = weights.map(|w| (w / sum) as f32);
        for (joint, weight) in joints.iter_mut().zip(weights) {
            if weight == 0.0 {
                *joint = 0;
            }
        }
        Ok(Influences { joints, weights })
    };
    Some(joints.iter().zip(weights).enumerate().map(clean).collect())
}

/// Moves the vertices the way an importer does on load, so that it cannot fail there.
fn pose(
    mesh: &MeshData,
    node: &str,
    weights: &[f32],
    palette: Option<&JointPalette>,
) -> Result<(), ExportError> {
    let normals = unit_normals(mesh);
    let rest = mesh.vertices().iter().enumerate().map(|(i, v)| Vertex {
        normal: normals.as_ref().map_or(Vec3::Z, |n| n[i]),
        ..*v
    });
    let mut rest: Vec<Vertex> = rest.collect();
    let mut tangents = unit_tangents(mesh);
    for (&w, target) in weights.iter().zip(mesh.morph_targets()) {
        for (v, d) in rest.iter_mut().zip(&target.position_deltas) {
            v.position += Vec3::new(d[0], d[1], d[2]) * w;
        }
        let deltas = normal_deltas(mesh, &target.normal_deltas, node)?;
        for (v, d) in rest.iter_mut().zip(deltas) {
            v.normal += d * w;
        }
        if let Some(stream) = &mut tangents {
            for (t, d) in stream
                .iter_mut()
                .zip(tangent_deltas(mesh, &target.tangent_deltas))
            {
                for c in 0..3 {
                    t[c] += d[c] * w;
                }
            }
        }
    }
    let mut rest = MeshData::from_vertices(rest, Vec::new())
        .map_err(|_| invalid(node, "morph weights", "move a vertex or normal to infinity"))?;
    rest.set_tangents(tangents)
        .map_err(|_| invalid(node, "morph tangent", "weights move a tangent to infinity"))?;
    let Some(palette) = palette else {
        return Ok(());
    };
    if mesh.topology() != Topology::TriangleList {
        return Err(invalid(
            node,
            "skin",
            "needs triangles, not lines or points",
        ));
    }
    let influences = influences(mesh)
        .ok_or_else(|| invalid(node, "skin", "needs joints and weights on every mesh"))?
        .map_err(|reason| invalid(node, "weights", reason))?;
    let posed = palette.deform(&rest, &influences);
    posed.map(|_| ()).map_err(|e| unposed(node, e))
}

fn placement(t: Transform) -> String {
    let (p, s) = (t.translation(), t.scale());
    let q = t.rotation().try_normalize().unwrap_or_default();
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
    let axis = Vec3::Z.cross(back);
    let turn = if back.z < 0.0 {
        // 1 + back.z loses significant bits near the antipode, even when
        // the transverse direction is nonzero. Compute the larger sine
        // of the half angle directly, then recover its cosine from sin θ.
        // Only the exact antipode needs an arbitrary perpendicular axis.
        let Some(unit_axis) = axis.try_normalize() else {
            return Quat::new(0.0, 1.0, 0.0, 0.0);
        };
        let sine = ((1.0 - back.z) * 0.5).sqrt();
        let cosine = axis.length() / (2.0 * sine);
        Quat::new(
            cosine,
            unit_axis.x * sine,
            unit_axis.y * sine,
            unit_axis.z * sine,
        )
    } else {
        Quat::new(1.0 + back.z, axis.x, axis.y, axis.z)
    };
    turn.try_normalize().unwrap_or_default()
}

// Sampling views can share immutable level-zero texels. Keep the exact
// conversion policy in the key; pointer identity is stable while the writer
// borrows the stage's owning texture resources.
#[derive(Clone, Copy, Debug, Hash, PartialEq, Eq)]
struct ImageKey {
    rgba: usize,
    width: u32,
    height: u32,
    source_space: ColorSpace,
    destination_space: ColorSpace,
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
    camera_defs: Vec<String>,
    extensions: Vec<&'static str>,
    seen_meshes: HashMap<(usize, usize, bool), String>,
    seen_groups: HashMap<String, usize>,
    zero_morph_accessors: HashMap<usize, usize>,
    seen_materials: HashMap<(usize, bool), usize>,
    seen_textures: HashMap<(usize, ColorSpace), usize>,
    seen_images: HashMap<ImageKey, usize>,
    seen_samplers: HashMap<([u32; 2], TextureFilter, bool), usize>,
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

    /// An accessor without a bufferView or sparse data is implicitly zero
    /// initialized. Share the virtual POSITION stream by vertex count.
    fn zero_morph_position(&mut self, count: usize) -> usize {
        if let Some(&at) = self.zero_morph_accessors.get(&count) {
            return at;
        }
        let at = self.accessors.len();
        self.accessors.push(format!(
            r#"{{"componentType":5126,"count":{count},"type":"VEC3","min":[0,0,0],"max":[0,0,0]}}"#
        ));
        self.zero_morph_accessors.insert(count, at);
        at
    }

    /// Index of the mesh and its number of morph targets, or nothing when the node shows none.
    fn mesh(
        &mut self,
        stage: &Stage,
        id: NodeId,
        name: &str,
        skinned: bool,
    ) -> Result<Option<(usize, usize)>, ExportError> {
        let mut parts = Vec::new();
        let mut static_parts = Vec::new();
        let mut targets = None;
        let mut names = Vec::new();
        for (mesh, material) in shapes(stage, id) {
            validate_unlit_draw(mesh, material, name)?;
            let count = mesh.morph_targets().len();
            // Targetless primitives stay static. The glTF target count and
            // names belong to the nonempty groups, independent of draw order.
            if count != 0 {
                if *targets.get_or_insert(count) != count {
                    let reason = "differ in number between the morphed meshes of this node";
                    return Err(invalid(name, "morph_targets", reason));
                }
                names.resize(count, None);
                for (slot, target) in names.iter_mut().zip(mesh.morph_targets()) {
                    if let Some(target_name) = target.name.as_deref().filter(|n| !n.is_empty()) {
                        if slot.is_some_and(|n| n != target_name) {
                            let reason = "have conflicting names at the same target index";
                            return Err(invalid(name, "morph_targets", reason));
                        }
                        *slot = Some(target_name);
                    }
                }
            } else {
                static_parts.push((parts.len(), mesh.vertices().len()));
            }
            let key = (
                Arc::as_ptr(mesh) as usize,
                Arc::as_ptr(material) as usize,
                skinned,
            );
            if let Some(part) = self.seen_meshes.get(&key) {
                parts.push(part.clone());
                continue;
            }
            // Some importers apply this transform to the vertices.
            let uv = material.base_color_uv;
            if material.texture.is_some() && uv != TextureTransform::default() {
                let reach = |v: &Vertex, k: usize| {
                    uv.offset[k].abs()
                        + (uv.scale[0] * v.uv[0]).abs()
                        + (uv.scale[1] * v.uv[1]).abs()
                };
                let fits = |v| reach(v, 0).is_finite() && reach(v, 1).is_finite();
                if !mesh.vertices().iter().all(fits) {
                    let reason = "moves texture coordinates to infinity";
                    return Err(invalid(name, "base_color_uv", reason));
                }
            }
            material
                .validate_secondary_uv(mesh)
                .map_err(|error| invalid(name, "secondary_uv", error.to_string()))?;
            let material = self.material(material, name, mesh.source_uv0().is_some())?;
            let part = self.primitive(mesh, material, name, skinned)?;
            self.seen_meshes.insert(key, part.clone());
            parts.push(part);
        }
        let targets = targets.unwrap_or(0);
        if parts.is_empty() {
            return Ok(None);
        }
        // Published glTF 2.0.1 requires every primitive to define the same
        // number of morph targets. Pad *only the emitted JSON* of a mixed
        // group, not its native mesh data or the reusable primitive cache.
        // A virtual zero POSITION accessor adds no binary payload.
        if targets != 0 {
            for (part, count) in static_parts {
                let zero = self.zero_morph_position(count);
                let json = &mut parts[part];
                json.pop(); // The closing brace of this writer-generated object.
                json.push_str(",\"targets\":[");
                for i in 0..targets {
                    if i != 0 {
                        json.push(',');
                    }
                    let _ = write!(json, "{{\"POSITION\":{zero}}}");
                }
                json.push_str("]}");
            }
        }
        let mut group = format!("{{\"primitives\":[{}]", parts.join(","));
        // Blender/three.js use this mesh-level convention to address shape keys.
        // The empty string marks an unnamed slot without shifting later names.
        if names.iter().any(Option::is_some) {
            group.push_str(",\"extras\":{\"targetNames\":[");
            for (i, name) in names.iter().enumerate() {
                if i != 0 {
                    group.push(',');
                }
                write_json_str(&mut group, name.unwrap_or(""));
            }
            group.push_str("]}");
        }
        group.push('}');
        if let Some(at) = self.seen_groups.get(&group) {
            return Ok(Some((*at, targets)));
        }
        let at = self.meshes.len();
        self.meshes.push(group.clone());
        self.seen_groups.insert(group, at);
        Ok(Some((at, targets)))
    }

    fn primitive(
        &mut self,
        mesh: &MeshData,
        material: usize,
        node: &str,
        skinned: bool,
    ) -> Result<String, ExportError> {
        const VERTEX: Option<u32> = Some(34962);
        let v = mesh.vertices();
        let mut attributes = Vec::new();
        let position = v.iter().map(|v| v.position.to_array());
        attributes.push(("POSITION", self.floats(position, "VEC3", VERTEX, true)));
        let normals = unit_normals(mesh);
        let mut tangents = None;
        if let Some(normals) = &normals {
            let normals = normals.iter().map(|n| n.to_array());
            attributes.push(("NORMAL", self.floats(normals, "VEC3", VERTEX, false)));
            tangents = unit_tangents(mesh);
            if let Some(tangents) = &tangents {
                let tangents = tangents.iter().copied();
                attributes.push(("TANGENT", self.floats(tangents, "VEC4", VERTEX, false)));
            }
        }
        let uv = v.iter().map(|v| v.uv);
        if let Some(source_uv0) = mesh.source_uv0() {
            // The primary sampling coordinates are UV1. Restore authored UV0;
            // each retained texture slot names its own sampling stream.
            attributes.push((
                "TEXCOORD_0",
                self.floats(source_uv0.iter().copied(), "VEC2", VERTEX, false),
            ));
            attributes.push(("TEXCOORD_1", self.floats(uv, "VEC2", VERTEX, false)));
        } else {
            attributes.push(("TEXCOORD_0", self.floats(uv, "VEC2", VERTEX, false)));
            if let Some(uv1) = mesh.uv1() {
                let uv1 = self.floats(uv1.iter().copied(), "VEC2", VERTEX, false);
                attributes.push(("TEXCOORD_1", uv1));
            }
        }
        if let Some(colors) = mesh.colors() {
            // Importers clamp colors. Up to a rounding error that changes nothing.
            for c in colors.iter().flatten() {
                let ok = (-1e-4..=1.0001).contains(c);
                require(ok, node, "vertex colors", *c, "a number from 0 to 1")?;
            }
            let colors = colors.iter().map(|c| c.map(|c| c.clamp(0.0, 1.0)));
            let colors = self.floats(colors, "VEC4", VERTEX, false);
            attributes.push(("COLOR_0", colors));
        }
        let influences = match influences(mesh) {
            Some(Err(reason)) if skinned => return Err(invalid(node, "weights", reason)),
            // Without a skin the weights do nothing, so bad ones are no reason to stop.
            other => other.and_then(Result::ok),
        };
        if let Some(all) = influences {
            let bytes = all.iter().flat_map(|i| i.joints);
            let view = self.view(bytes.flat_map(u16::to_le_bytes), VERTEX);
            attributes.push(("JOINTS_0", self.accessor(view, 5123, all.len(), "VEC4", "")));
            let weights = self.floats(all.iter().map(|i| i.weights), "VEC4", VERTEX, false);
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
                // Only streams the mesh itself has can move, and a target cannot be empty.
                let moves = &target.position_deltas;
                let turns = normals.is_some() && !target.normal_deltas.is_empty();
                let twists = tangents.is_some() && !target.tangent_deltas.is_empty();
                if !moves.is_empty() || !(turns || twists) {
                    let still = [[0.0; 3]].iter().cycle().take(v.len() - moves.len());
                    let moves = moves.iter().chain(still).copied();
                    parts.push(("POSITION", self.floats(moves, "VEC3", VERTEX, true)));
                }
                if turns {
                    let deltas = normal_deltas(mesh, &target.normal_deltas, node)?;
                    let deltas = deltas.iter().map(|d| d.to_array());
                    parts.push(("NORMAL", self.floats(deltas, "VEC3", VERTEX, false)));
                }
                if twists {
                    let deltas = tangent_deltas(mesh, &target.tangent_deltas);
                    // Very short (but accepted) base tangents can make finite source
                    // deltas overflow when divided by their length.
                    if !deltas.iter().flatten().all(|v| v.is_finite()) {
                        return Err(invalid(
                            node,
                            "tangent_deltas",
                            "overflow beside such short tangents",
                        ));
                    }
                    parts.push((
                        "TANGENT",
                        self.floats(deltas.into_iter(), "VEC3", VERTEX, false),
                    ));
                }
                let parts = parts.iter().map(|(name, at)| format!("\"{name}\":{at}"));
                let parts: Vec<String> = parts.collect();
                targets.push(format!("{{{}}}", parts.join(",")));
            }
            let _ = write!(json, ",\"targets\":[{}]", targets.join(","));
        }
        json.push('}');
        Ok(json)
    }

    /// An embedded image in the exact color space that glTF assigns to a slot.
    /// Reuse only the same immutable backing and identical conversion policy.
    fn image(
        &mut self,
        texture: &Texture,
        space: ColorSpace,
        node: &str,
    ) -> Result<usize, ExportError> {
        // GPU-only compressed resources never enter the image cache; their
        // RGBA placeholder is not a decoded image.
        if texture.compressed_data().is_some() {
            return Err(ExportError::CompressedTexture(node.to_owned()));
        }
        let key = ImageKey {
            rgba: texture.rgba().as_ptr() as usize,
            width: texture.width(),
            height: texture.height(),
            source_space: texture.color_space(),
            destination_space: space,
        };
        if let Some(&at) = self.seen_images.get(&key) {
            return Ok(at);
        }
        let mut pixels = Cow::Borrowed(texture.rgba());
        if texture.color_space() != space {
            let table: [u8; 256] = std::array::from_fn(|value| {
                let v = value as f32 / 255.0;
                let v = match space {
                    ColorSpace::Srgb => Color::new(v, v, v, 1.0).to_srgb()[0],
                    ColorSpace::Linear => Color::from_srgb(v, v, v, 1.0).r,
                };
                (v * 255.0).round() as u8
            });
            for texel in pixels.to_mut().as_chunks_mut::<4>().0 {
                for value in &mut texel[..3] {
                    *value = table[usize::from(*value)];
                }
            }
        }
        let png = encode_png(texture.width(), texture.height(), &pixels)
            .ok_or_else(|| ExportError::CompressedTexture(node.to_owned()))?;
        let view = self.view(png, None);
        let at = self.images.len();
        self.images.push(format!(
            "{{\"bufferView\":{view},\"mimeType\":\"image/png\"}}"
        ));
        self.seen_images.insert(key, at);
        Ok(at)
    }

    /// A texture sampling view in the color space that glTF assigns to its slot.
    fn texture(
        &mut self,
        texture: &Arc<Texture>,
        space: ColorSpace,
        node: &str,
    ) -> Result<usize, ExportError> {
        let key = (Arc::as_ptr(texture) as usize, space);
        if let Some(at) = self.seen_textures.get(&key) {
            return Ok(*at);
        }
        let image = self.image(texture, space, node)?;
        let wrap = texture.address_modes().map(|mode| match mode {
            AddressMode::Repeat => 10497,
            AddressMode::MirrorRepeat => 33648,
            AddressMode::ClampToEdge => 33071,
        });
        let sampler = *self
            .seen_samplers
            .entry((wrap, texture.filter(), texture.linear_level_zero()))
            .or_insert_with(|| {
                let [s, t] = wrap;
                // glTF NEAREST for both filters specifies level-zero nearest-point sampling.
                let (mag, min) = match texture.filter() {
                    TextureFilter::Linear if texture.linear_level_zero() => (9729, 9729),
                    TextureFilter::Linear => (9729, 9987),
                    TextureFilter::Nearest => (9728, 9728),
                };
                self.samplers.push(format!(
                    "{{\"magFilter\":{mag},\"minFilter\":{min},\"wrapS\":{s},\"wrapT\":{t}}}"
                ));
                self.samplers.len() - 1
            });
        self.textures
            .push(format!("{{\"source\":{image},\"sampler\":{sampler}}}"));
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
        sample_uv1: bool,
    ) -> Result<Option<String>, ExportError> {
        let Some(texture) = texture else {
            return Ok(None);
        };
        let space = match name {
            "baseColorTexture" | "emissiveTexture" => ColorSpace::Srgb,
            _ => ColorSpace::Linear,
        };
        let mut json = format!(
            "\"{name}\":{{\"index\":{}{more}",
            self.texture(texture, space, node)?
        );
        let alternate = matches!(
            name,
            "normalTexture" | "metallicRoughnessTexture" | "occlusionTexture" | "emissiveTexture"
        ) && texture.uses_secondary_uv();
        if sample_uv1 ^ alternate {
            json.push_str(",\"texCoord\":1");
        }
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

    fn material(
        &mut self,
        m: &Arc<Material>,
        node: &str,
        sample_uv1: bool,
    ) -> Result<usize, ExportError> {
        let key = (Arc::as_ptr(m) as usize, sample_uv1);
        if let Some(at) = self.seen_materials.get(&key) {
            return Ok(*at);
        }
        validate_export_material(m, node)?;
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
            sample_uv1,
        )?);
        pbr.extend(self.slot(
            "metallicRoughnessTexture",
            m.metallic_roughness_texture.as_ref(),
            m.metallic_roughness_uv,
            "",
            node,
            sample_uv1,
        )?);
        let mut all = vec![format!("\"pbrMetallicRoughness\":{{{}}}", pbr.join(","))];
        let scale = format!(",\"scale\":{:?}", m.normal_scale);
        all.extend(self.slot(
            "normalTexture",
            m.normal_texture.as_ref(),
            m.normal_uv,
            &scale,
            node,
            sample_uv1,
        )?);
        let strength = format!(",\"strength\":{:?}", m.occlusion_strength);
        all.extend(self.slot(
            "occlusionTexture",
            m.occlusion_texture.as_ref(),
            m.occlusion_uv,
            &strength,
            node,
            sample_uv1,
        )?);
        all.extend(self.slot(
            "emissiveTexture",
            m.emissive_texture.as_ref(),
            m.emissive_uv,
            "",
            node,
            sample_uv1,
        )?);
        // glTF keeps emissive factors within 1 and stores the rest as a strength.
        let (peak, glow) = exported_emissive(m);
        let expected = "a finite product with `emissive_strength`";
        require(glow.is_finite(), node, "emissive", peak, expected)?;
        if m.emissive != [0.0; 3] {
            all.push(format!(
                "\"emissiveFactor\":{:?}",
                m.emissive.map(|c| c / peak)
            ));
        }
        // glTF alphaMode describes coverage, not optical transmission.
        if m.alpha_blended() {
            all.push("\"alphaMode\":\"BLEND\"".into());
        } else if let Some(cutoff) = m.alpha_cutoff {
            all.push(format!("\"alphaMode\":\"MASK\",\"alphaCutoff\":{cutoff:?}"));
        }
        if m.double_sided {
            all.push("\"doubleSided\":true".into());
        }
        let mut extra: Vec<(&'static str, String)> = Vec::new();
        if m.is_unlit() {
            // These extension parameters are dormant for unlit triangles.
            // Keep the core factors, texture slots and coverage intact. Never
            // declare incompatible physical extensions on an unlit material;
            // active unrepresentable draws were rejected before caching.
            extra.push(("KHR_materials_unlit", String::new()));
        } else {
            let base = Material::default();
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
            if m.specular != base.specular || m.specular_color != base.specular_color {
                let text = format!(
                    "\"specularFactor\":{:?},\"specularColorFactor\":{:?}",
                    m.specular, m.specular_color
                );
                extra.push(("KHR_materials_specular", text));
            }
            if m.anisotropy > 0.0 {
                let text = format!(
                    "\"anisotropyStrength\":{:?},\"anisotropyRotation\":{:?}",
                    m.anisotropy, m.anisotropy_rotation
                );
                extra.push(("KHR_materials_anisotropy", text));
            }
            if m.ior != base.ior {
                extra.push(("KHR_materials_ior", format!("\"ior\":{:?}", m.ior)));
            }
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

    fn animation(
        &mut self,
        request: &ExportAnimation<'_>,
        find: impl Fn(NodeId) -> Result<usize, ExportError>,
        targets: &HashMap<NodeId, usize>,
    ) -> Result<(), ExportError> {
        let transforms = request.transforms.as_deref().map_or(&[][..], Clip::tracks);
        let mut duration = request.transforms.as_deref().map_or(0.0, Clip::duration);
        let mut seen = HashSet::new();
        for track in &request.weights {
            find(track.target)?;
            if !seen.insert(track.target) {
                return Err(invalid(
                    &request.name,
                    "weights",
                    "duplicate morph channel for one node",
                ));
            }
            let count = track.target_count;
            if count == 0 || targets.get(&track.target).copied() != Some(count) {
                return Err(invalid(
                    &request.name,
                    "weights",
                    "target count must match the node's exported morph targets",
                ));
            }
            if track.times.is_empty()
                || track.times.iter().any(|&t| !t.is_finite() || t < 0.)
                || track.times.windows(2).any(|pair| pair[0] >= pair[1])
            {
                return Err(invalid(
                    &request.name,
                    "weights.times",
                    "must be nonnegative finite increasing key times",
                ));
            }
            let stride = if track.interpolation == Interpolation::CubicSpline {
                3
            } else {
                1
            };
            let expected = track
                .times
                .len()
                .checked_mul(count)
                .and_then(|n| n.checked_mul(stride));
            if expected != Some(track.values.len()) || track.values.iter().any(|v| !v.is_finite()) {
                return Err(invalid(
                    &request.name,
                    "weights.values",
                    "wrong number of finite values for the keys, targets and interpolation",
                ));
            }
            duration = duration.max(*track.times.last().expect("validated times"));
        }
        if let Some(original) = request.duration {
            if !original.is_finite() || original < duration {
                return Err(invalid(
                    &request.name,
                    "duration",
                    "must cover every retained key",
                ));
            }
            duration = original;
        }
        let (mut channels, mut samplers) = (Vec::new(), Vec::new());
        for track in transforms {
            let node = find(track.target())?;
            // A spline needs two keys. A single one, stored between its tangents, just holds.
            let mut values = Cow::Borrowed(track.values());
            let mut interpolation = track.interpolation();
            if interpolation == Interpolation::CubicSpline && track.times().len() == 1 {
                values = Cow::Borrowed(&track.values()[1..2]);
                interpolation = Interpolation::Step;
            }
            // glTF derives duration from its final key. A clip may intentionally hold
            // its final pose longer (e.g. synchronizing external weight channels).
            let mut times = Cow::Borrowed(track.times());
            if times.last().copied().unwrap_or(0.0) < duration {
                times.to_mut().push(duration);
                if interpolation == Interpolation::CubicSpline {
                    // Leave the incoming tangent on the original last key intact.
                    // Only the new holding segment must have zero derivatives.
                    let n = values.len();
                    let last = values[n - 2];
                    values.to_mut()[n - 1] = [0.0; 4];
                    values.to_mut().extend([[0.0; 4], last, [0.0; 4]]);
                } else {
                    let last = *values.last().expect("validated track");
                    values.to_mut().push(last);
                }
            }
            let input = self.floats(times.iter().map(|t| [*t]), "SCALAR", None, true);
            let (path, output) = match track.property() {
                Property::Rotation => {
                    let values = values.iter().map(|[w, x, y, z]| [*x, *y, *z, *w]);
                    ("rotation", self.floats(values, "VEC4", None, false))
                }
                other => {
                    let values = values.iter().map(|[x, y, z, _]| [*x, *y, *z]);
                    let path = if other == Property::Scale {
                        "scale"
                    } else {
                        "translation"
                    };
                    (path, self.floats(values, "VEC3", None, false))
                }
            };
            let interpolation = match interpolation {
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
        for track in &request.weights {
            let node = find(track.target)?;
            let count = track.target_count;
            let mut interpolation = track.interpolation;
            let mut values = Cow::Borrowed(track.values);
            let mut times = Cow::Borrowed(track.times);
            if interpolation == Interpolation::CubicSpline && times.len() == 1 {
                // A single cubic key just holds its value.
                values = Cow::Borrowed(&track.values[count..2 * count]);
                interpolation = Interpolation::Step;
            }
            if times.last().copied().unwrap_or(0.0) < duration {
                times.to_mut().push(duration);
                let n = values.len();
                if interpolation == Interpolation::CubicSpline {
                    let last = values[n - 2 * count..n - count].to_vec();
                    values.to_mut()[n - count..].fill(0.);
                    values.to_mut().extend(std::iter::repeat_n(0., count));
                    values.to_mut().extend(last);
                    values.to_mut().extend(std::iter::repeat_n(0., count));
                } else {
                    let last = values[n - count..].to_vec();
                    values.to_mut().extend(last);
                }
            }
            let input = self.floats(times.iter().map(|t| [*t]), "SCALAR", None, true);
            let output = self.floats(values.iter().map(|w| [*w]), "SCALAR", None, false);
            let interpolation = match interpolation {
                Interpolation::Step => "STEP",
                Interpolation::Linear => "LINEAR",
                Interpolation::CubicSpline => "CUBICSPLINE",
            };
            channels.push(format!(
                "{{\"sampler\":{},\"target\":{{\"node\":{node},\"path\":\"weights\"}}}}",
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
        write_json_str(&mut json, &request.name);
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
        place: &str,
        at: Vec3,
        along: Option<Vec3>,
        color: [f32; 3],
        body: (&str, f32, String),
    ) -> Result<(), ExportError> {
        self.uses("KHR_lights_punctual");
        let (name, intensity, body) = body;
        let positive = "a finite number that is 0 or more";
        for c in color {
            require(c.is_finite() && c >= 0.0, place, "color", c, positive)?;
        }
        let ok = intensity.is_finite() && intensity >= 0.0;
        require(ok, place, "intensity", intensity, positive)?;
        if !at.is_finite() {
            return Err(invalid(place, "position", "must be finite"));
        }
        if along.is_some_and(|d| d.try_normalize().is_none()) {
            let reason = "must be a finite vector that is not zero";
            return Err(invalid(place, "direction", reason));
        }
        // Colors stay within 1, and the intensity takes the rest.
        let peak = color.into_iter().fold(0.0_f32, f32::max);
        let strength = intensity * peak;
        let expected = "a finite product with `color`";
        require(
            strength.is_finite(),
            place,
            "intensity",
            intensity,
            expected,
        )?;
        let tint = color.map(|c| if peak > 0.0 { c / peak } else { 1.0 });
        let turn = along.map_or(Quat::default(), aim);
        self.nodes.push(format!(
            "{{\"name\":\"{name}\"{},\"extensions\":{{\"KHR_lights_punctual\":{{\"light\":{}}}}}}}",
            placement(Transform::new(at, turn, Vec3::ONE)),
            self.light_defs.len()
        ));
        self.light_defs.push(format!(
            "{{\"color\":{tint:?},\"intensity\":{strength:?},{body}}}"
        ));
        Ok(())
    }

    fn lights(&mut self, rig: &LightingRig) -> Result<(), ExportError> {
        let reach = |place: &str, range: f32| {
            let ok = range.is_finite() && range > 0.0;
            require(ok, place, "range", range, "a finite number above 0")
        };
        if let Some(sun) = rig.sun {
            let body = ("sun", 1.0, "\"type\":\"directional\"".to_owned());
            let along = Some(-sun.direction);
            self.light("lights.sun", Vec3::ZERO, along, sun.color, body)?;
        }
        for (i, d) in rig.directionals.iter().enumerate() {
            let place = format!("lights.directionals[{i}]");
            let body = "\"type\":\"directional\"".to_owned();
            let body = ("directional light", d.intensity, body);
            self.light(&place, Vec3::ZERO, Some(-d.direction), d.color, body)?;
        }
        for (i, p) in rig.points.iter().enumerate() {
            let place = format!("lights.points[{i}]");
            reach(&place, p.range)?;
            let body = format!("\"type\":\"point\",\"range\":{:?}", p.range);
            let body = ("point light", p.intensity, body);
            self.light(&place, p.position, None, p.color, body)?;
        }
        for (i, s) in rig.spots.iter().enumerate() {
            use std::f32::consts::{FRAC_PI_2, PI};
            let place = format!("lights.spots[{i}]");
            reach(&place, s.range)?;
            let ok = s.outer_angle > 0.0 && s.outer_angle <= FRAC_PI_2;
            let expected = "an angle above 0 and at most half of pi";
            require(ok, &place, "outer_angle", s.outer_angle, expected)?;
            let ok = (0.0..=PI).contains(&s.inner_angle);
            require(
                ok,
                &place,
                "inner_angle",
                s.inner_angle,
                "an angle from 0 to pi",
            )?;
            // Rounded to f32, half of pi is a little too much. And the inner angle has to be
            // the smaller one, while the renderers draw a hard edge when it is not.
            let outer = s.outer_angle.min(FRAC_PI_2.next_down());
            let inner = s.inner_angle.min(outer.next_down());
            let body = format!(
                "\"type\":\"spot\",\"range\":{:?},\"spot\":{{\"innerConeAngle\":{inner:?},\
                 \"outerConeAngle\":{outer:?}}}",
                s.range
            );
            let body = ("spot light", s.intensity, body);
            self.light(&place, s.position, Some(s.direction), s.color, body)?;
        }
        Ok(())
    }

    #[cfg(feature = "assets")]
    fn asset_cameras(&mut self, cameras: &[crate::assets::GltfCamera]) -> Result<(), ExportError> {
        use crate::assets::GltfCameraProjection;

        for camera in cameras {
            let mut json = String::from("{");
            if let Some(name) = &camera.name {
                json.push_str(r#""name":"#);
                write_json_str(&mut json, name);
                json.push(',');
            }
            // These definitions have already passed the asset parser's typed
            // admission. Preserve metadata rather than activating a native view.
            match camera.projection {
                GltfCameraProjection::Perspective {
                    aspect_ratio,
                    yfov,
                    znear,
                    zfar,
                } => {
                    json.push_str(r#""type":"perspective","perspective":{"#);
                    if let Some(aspect) = aspect_ratio {
                        let _ = write!(json, r#""aspectRatio":{aspect:?},"#);
                    }
                    let _ = write!(json, r#""yfov":{yfov:?},"znear":{znear:?}"#);
                    if let Some(far) = zfar {
                        let _ = write!(json, r#","zfar":{far:?}"#);
                    }
                    json.push_str("}}");
                }
                GltfCameraProjection::Orthographic {
                    xmag,
                    ymag,
                    znear,
                    zfar,
                } => {
                    json.push_str(r#""type":"orthographic","orthographic":{"#);
                    let _ = write!(
                        json,
                        r#""xmag":{xmag:?},"ymag":{ymag:?},"znear":{znear:?},"zfar":{zfar:?}"#
                    );
                    json.push_str("}}");
                }
                _ => {
                    return Err(invalid(
                        "asset_cameras",
                        "projection",
                        "has no supported glTF encoding",
                    ));
                }
            }
            self.camera_defs.push(json);
        }
        Ok(())
    }

    fn camera(&mut self, camera: ExportCamera) -> Result<(), ExportError> {
        let (eye, target, up, definition) = match camera {
            ExportCamera::Perspective(camera) => {
                let [near, far] = camera.clip_distances();
                (
                    camera.eye(),
                    camera.target(),
                    camera.up(),
                    format!(
                        "{{\"type\":\"perspective\",\"perspective\":{{\"aspectRatio\":{:?},\"yfov\":{:?},\
                         \"znear\":{near:?},\"zfar\":{far:?}}}}}",
                        camera.aspect(),
                        camera.fov_y()
                    ),
                )
            }
            ExportCamera::Orthographic(camera) => {
                let [left, right, bottom, top] = camera.bounds();
                // glTF encodes signed half-extents, not a projection-center
                // offset. Do not move the authored camera eye to hide that loss.
                if ![left, right, bottom, top].into_iter().all(f32::is_finite)
                    || right == 0.0
                    || top == 0.0
                    || left != -right
                    || bottom != -top
                {
                    return Err(invalid(
                        "camera",
                        "bounds",
                        "glTF orthographic bounds must be finite, nonzero and symmetric",
                    ));
                }
                let [near, far] = camera.clip_distances();
                if !near.is_finite() || !far.is_finite() || near < 0.0 || far <= near {
                    return Err(invalid(
                        "camera",
                        "clip_distances",
                        "glTF orthographic clipping requires finite 0 <= near < far",
                    ));
                }
                (
                    camera.eye(),
                    camera.target(),
                    camera.up(),
                    format!(
                        "{{\"type\":\"orthographic\",\"orthographic\":{{\"xmag\":{right:?},\"ymag\":{top:?},\
                         \"znear\":{near:?},\"zfar\":{far:?}}}}}"
                    ),
                )
            }
        };
        let turn = Mat4::look_at_rh(eye, target, up)
            .and_then(|mut view| {
                view.elements[12..15].fill(0.0);
                Transform::from_matrix(view.transpose())
            })
            .ok_or_else(|| invalid("camera", "target", "gives no direction to look in"))?;
        let pose = Transform::new(eye, turn.rotation(), Vec3::ONE);
        let camera_index = self.camera_defs.len();
        self.camera_defs.push(definition);
        self.nodes.push(format!(
            "{{\"name\":\"camera\"{},\"camera\":{camera_index}}}",
            placement(pose)
        ));
        Ok(())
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
        for (name, items) in [
            ("nodes", &self.nodes),
            ("meshes", &self.meshes),
            ("skins", &self.skins),
            ("cameras", &self.camera_defs),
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
    fn r49_shared_image_cache_never_admits_gpu_only_placeholders() {
        use tria_render::{CompressedFormat, CompressedMip};

        let rgba = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
        let mut writer = Writer::default();
        assert_eq!(writer.texture(&rgba, ColorSpace::Srgb, "rgba").unwrap(), 0);
        let snapshot = writer.bin.clone();
        let mip = |len| CompressedMip {
            width: 4,
            height: 4,
            data: vec![0; len],
        };
        assert!(
            Texture::from_compressed(4, 4, CompressedFormat::Bc7RgbaUnormSrgb, vec![mip(15)])
                .is_err()
        );
        let compressed = Arc::new(
            Texture::from_compressed(4, 4, CompressedFormat::Bc7RgbaUnormSrgb, vec![mip(16)])
                .unwrap(),
        );
        assert_eq!(compressed.rgba(), rgba.rgba());
        for space in [ColorSpace::Srgb, ColorSpace::Linear] {
            assert_eq!(
                writer.texture(&compressed, space, "compressed"),
                Err(ExportError::CompressedTexture("compressed".into()))
            );
        }
        assert_eq!(writer.bin, snapshot);
        assert_eq!(writer.images.len(), 1);
        assert_eq!(writer.textures.len(), 1);
        assert_eq!(writer.samplers.len(), 1);
        let nearest = Arc::new(rgba.as_ref().clone().with_filter(TextureFilter::Nearest));
        assert_eq!(
            writer
                .texture(&nearest, ColorSpace::Srgb, "nearest")
                .unwrap(),
            1
        );
        assert_eq!(writer.bin, snapshot);
        assert_eq!(writer.images.len(), 1);
        assert_eq!(writer.textures.len(), 2);
        assert_eq!(writer.samplers.len(), 2);

        // The same non-identity conversion can share an image too. It is a
        // separate policy from the first image even for a white source.
        assert_eq!(
            writer.texture(&rgba, ColorSpace::Linear, "linear").unwrap(),
            2
        );
        let converted = writer.bin.clone();
        assert!(converted.len() > snapshot.len());
        assert_eq!(
            writer
                .texture(&nearest, ColorSpace::Linear, "linear nearest")
                .unwrap(),
            3
        );
        assert_eq!(writer.bin, converted);
        assert_eq!(writer.images.len(), 2);
        assert_eq!(writer.seen_images.len(), 2);
        assert_eq!(writer.textures.len(), 4);
        assert_eq!(writer.samplers.len(), 2);
    }

    #[test]
    fn published_morph_padding_is_virtual_shared_and_never_leaks_into_static_groups() {
        let mut stage = Stage::default();
        let material = stage.materials.insert(Material::default());
        let plane = MeshData::plane(1., 1.).unwrap();
        let vertex_count = plane.vertices().len();
        let stationary = stage.meshes.insert(plane.clone());
        let other_static = stage.meshes.insert(plane.clone());
        let mut moving = plane.clone();
        moving
            .set_morph_targets(vec![
                tria_geometry::MorphTarget {
                    position_deltas: vec![[0., 1., 0.]; vertex_count],
                    ..Default::default()
                },
                tria_geometry::MorphTarget {
                    position_deltas: vec![[1., 0., 0.]; vertex_count],
                    ..Default::default()
                },
            ])
            .unwrap();
        let moving_handle = stage.meshes.insert(moving);
        let first = stage.scene.add_root(Node::new("static first")).unwrap();
        let mixed = stage.scene.add_root(Node::new("mixed")).unwrap();
        let last = stage.scene.add_root(Node::new("static last")).unwrap();
        stage.attach(first, stationary, material).unwrap();
        for handle in [stationary, moving_handle, other_static] {
            stage.attach(mixed, handle, material).unwrap();
        }
        stage.attach(last, stationary, material).unwrap();
        stage.set_node_morph_weights(mixed, vec![0.25, 0.75]);
        let bytes = GlbExport::new(&stage).to_bytes().unwrap();
        assert_eq!(bytes, GlbExport::new(&stage).to_bytes().unwrap());
        let read =
            |b: &[u8], at: usize| u32::from_le_bytes(b[at..at + 4].try_into().unwrap()) as usize;
        let split = 20 + read(&bytes, 12);
        let value = crate::json::parse(std::str::from_utf8(&bytes[20..split]).unwrap()).unwrap();
        let virtual_accessors: Vec<_> = list(&value, "accessors")
            .into_iter()
            .enumerate()
            .filter(|(_, a)| !a.as_object("accessor").unwrap().contains_key("bufferView"))
            .collect();
        assert_eq!(virtual_accessors.len(), 1);
        let (zero, accession) = &virtual_accessors[0];
        assert_eq!(number(accession, "componentType"), 5126);
        assert_eq!(number(accession, "count"), vertex_count);
        assert_eq!(
            accession.as_object("accessor").unwrap().get("min"),
            accession.as_object("accessor").unwrap().get("max")
        );
        for mesh in list(&value, "meshes") {
            let primitives = list(&mesh, "primitives");
            if primitives.len() == 1 {
                assert!(list(&primitives[0], "targets").is_empty());
            } else {
                assert_eq!(primitives.len(), 3);
                for i in [0, 2] {
                    let targets = list(&primitives[i], "targets");
                    assert_eq!(targets.len(), 2);
                    assert!(targets.iter().all(|t| number(t, "POSITION") == *zero));
                }
                assert_eq!(list(&primitives[1], "targets").len(), 2);
            }
        }
        // Removing the actual two POSITION targets removes exactly their
        // payload, not an additional stream for either static primitive.
        stage.meshes.replace(moving_handle, plane);
        let reference = GlbExport::new(&stage).to_bytes().unwrap();
        let reference_split = 20 + read(&reference, 12);
        assert_eq!(
            read(&bytes, split) - read(&reference, reference_split),
            2 * vertex_count * 12
        );
    }

    #[test]
    fn glb_weights_and_target_names_export_without_the_assets_feature() {
        let mut stage = Stage::default();
        let mut mesh = MeshData::plane(1.0, 1.0).unwrap();
        mesh.set_morph_targets(vec![tria_geometry::MorphTarget {
            name: Some("Blink".into()),
            position_deltas: vec![[0.0, 0.0, 0.2]; mesh.vertices().len()],
            ..Default::default()
        }])
        .unwrap();
        let mesh = stage.meshes.insert(mesh);
        let material = stage.materials.insert(Material::default());
        let node = stage.scene.add_root(Node::new("face")).unwrap();
        stage.attach(node, mesh, material).unwrap();
        let track = MorphWeightTrack {
            target: node,
            times: &[0.0, 1.0],
            target_count: 1,
            interpolation: Interpolation::Linear,
            values: &[0.0, 1.0],
        };
        let bytes = GlbExport::new(&stage)
            .animation("blink", None, [track])
            .to_bytes()
            .unwrap();
        let len = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
        let json = std::str::from_utf8(&bytes[20..20 + len]).unwrap();
        assert!(json.contains(r#""extras":{"targetNames":["Blink"]}"#));
        assert!(json.contains(r#""target":{"node":0,"path":"weights"}"#));
        assert!(json.contains(r#""interpolation":"LINEAR""#));
    }

    #[test]
    fn glb_encodes_nearest_without_changing_the_linear_sampler() {
        let mut stage = Stage::default();
        let base = Texture::new(2, 1, vec![255, 0, 0, 255, 0, 255, 0, 255]).unwrap();
        let mesh = stage.meshes.insert(MeshData::plane(1.0, 1.0).unwrap());
        for filter in [TextureFilter::Nearest, TextureFilter::Linear] {
            let mat = stage.materials.insert(Material {
                texture: Some(Arc::new(base.clone().with_filter(filter))),
                ..Default::default()
            });
            let node = stage.scene.add_root(Node::new("quad")).unwrap();
            stage.attach(node, mesh, mat).unwrap();
        }
        let bytes = GlbExport::new(&stage).to_bytes().unwrap();
        let json_len = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
        let json = std::str::from_utf8(&bytes[20..20 + json_len]).unwrap();
        assert!(json.contains(r#""magFilter":9728,"minFilter":9728"#));
        assert!(json.contains(r#""magFilter":9729,"minFilter":9987"#));
        #[cfg(feature = "assets")]
        {
            let back = crate::assets::load_glb(&bytes).unwrap();
            assert_eq!(back.textures.len(), 2);
            assert_eq!(
                back.warnings
                    .iter()
                    .filter(|w| w.contains("non-default sampler filter"))
                    .count(),
                1
            );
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
    fn lights_aim_near_the_antipode_for_finite_non_unit_directions() {
        for magnitude in [f32::MIN_POSITIVE, 1.0, 1e30] {
            let d = Vec3::new(0.001 * magnitude, -0.0003 * magnitude, magnitude);
            let expected = d.try_normalize().unwrap();
            let turned = Mat4::from_quat(aim(d)).unwrap().transform_vector(-Vec3::Z);
            assert!((turned - expected).length() < 2e-6, "{d:?} {turned:?}");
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
