//! glTF and static OBJ models inside the engine scene: nodes, skins, morph targets and clips.
//!
//! [`Imported`] converts materials and textures, but its stage stands alone. Its parts move
//! into the one scene of the engine here, so that several models, their bones and own meshes
//! share a tree, a camera and the lights.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

use tria::Imported;
use tria::animation::{Clip, Interpolation, Layer, Mixer, Playback, Sample, Skin};
use tria::assets::{
    Animation, Asset, AssetError, GltfCameraProjection, Limits, ParsedGltf,
    inspect_gltf_dependencies, inspect_gltf_dependencies_with_material_variant,
    inspect_gltf_material_variants, load_gltf_with_material_variant,
    load_gltf_with_sampler_filters, load_obj_with,
};
use tria::math::Mat4;
use tria::render::{Handle, Material, NodeBinding, SkinPalette, Texture};
use tria::scene::{Node, NodeId, NodeMap, Scene, Transform};
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, geometry::Geometry, graph::transform_from, nonnegative};

mod open_gltf;

#[wasm_bindgen]
extern "C" {
    /// A JavaScript `Map` from URI to `Uint8Array`.
    #[wasm_bindgen(typescript_type = "Map<string, Uint8Array>")]
    pub type Files;
    #[wasm_bindgen(method)]
    fn get(this: &Files, uri: &str) -> Option<Vec<u8>>;
}

// Caller-owned Wavefront transport limits. These apply before parsing even
// when a supplied sidecar is not referenced by the document.
const OBJ_SOURCE_BYTES: usize = 16 << 20;
const OBJ_SIDECAR_BYTES: usize = 32 << 20;
const OBJ_KEY_BYTES: usize = 64 << 10;
const OBJ_MAX_KEYS: usize = 256;
const OBJ_MAX_KEY_BYTES: usize = 4096;
const OBJ_TEXTURE_VIEW_BYTES: usize = 64 << 20;

/// Validate packed literal keys and borrowed payloads without a JS resolver
/// callback during a mutable engine borrow. Empty payloads remain present.
fn obj_sidecars<'a>(
    names: &'a [u8],
    name_offsets: &[u32],
    data: &'a [u8],
    data_offsets: &[u32],
) -> Result<HashMap<&'a str, &'a [u8]>> {
    if names.len() > OBJ_KEY_BYTES
        || data.len() > OBJ_SIDECAR_BYTES
        || name_offsets.len() > OBJ_MAX_KEYS + 1
    {
        return Err(AssetError::Limit("OBJ sidecar transport").into());
    }
    if name_offsets.is_empty()
        || name_offsets.len() != data_offsets.len()
        || name_offsets.first() != Some(&0)
        || data_offsets.first() != Some(&0)
        || name_offsets.last().map(|&n| n as usize) != Some(names.len())
        || data_offsets.last().map(|&n| n as usize) != Some(data.len())
    {
        return Err(AssetError::Invalid("OBJ sidecar offsets").into());
    }
    let mut files = HashMap::with_capacity(name_offsets.len() - 1);
    for (name, bytes) in name_offsets.windows(2).zip(data_offsets.windows(2)) {
        let key = names
            .get(name[0] as usize..name[1] as usize)
            .ok_or(AssetError::Invalid("OBJ sidecar name offsets"))?;
        let payload = data
            .get(bytes[0] as usize..bytes[1] as usize)
            .ok_or(AssetError::Invalid("OBJ sidecar data offsets"))?;
        if key.len() > OBJ_MAX_KEY_BYTES {
            return Err(AssetError::Limit("OBJ sidecar name bytes").into());
        }
        if key.is_empty() || key.contains(&0) {
            return Err(AssetError::Invalid("OBJ sidecar name").into());
        }
        let key =
            std::str::from_utf8(key).map_err(|_| AssetError::Invalid("OBJ sidecar name UTF-8"))?;
        if files.insert(key, payload).is_some() {
            return Err(AssetError::Invalid("duplicate OBJ sidecar name").into());
        }
    }
    Ok(files)
}

// Retain only a bounded compact copy of authored camera records. Above
// these independent snapshot limits the ordinary model still loads, but
// opting in to metadata readback explicitly reports unavailability.
const AUTHORED_CAMERA_RECORDS: usize = 16_384;
const AUTHORED_CAMERA_NAME_BYTES: usize = 1 << 20;
const AUTHORED_CAMERA_QUERY_BYTES: u32 = 2 << 20;

struct AuthoredCameras {
    /// Shared with the copies of the model.
    packet: Arc<Vec<u8>>,
    binding_offset: usize,
    live_nodes: Vec<Option<NodeId>>,
}

impl AuthoredCameras {
    fn retain(parsed: Option<&ParsedGltf>, nodes: &[Option<NodeId>]) -> Option<Self> {
        let definitions = parsed.map_or(&[][..], ParsedGltf::cameras);
        let bindings = parsed.map_or(&[][..], ParsedGltf::camera_bindings);
        if definitions.len().checked_add(bindings.len())? > AUTHORED_CAMERA_RECORDS {
            return None;
        }
        let name_bytes = definitions.iter().try_fold(0_usize, |n, camera| {
            n.checked_add(camera.name.as_ref().map_or(0, String::len))
        })?;
        if name_bytes > AUTHORED_CAMERA_NAME_BYTES {
            return None;
        }
        let binding_offset = 16_usize.checked_add(definitions.len().checked_mul(32)?)?;
        let packet_len = binding_offset
            .checked_add(bindings.len().checked_mul(16)?)?
            .checked_add(name_bytes)?;
        if packet_len > AUTHORED_CAMERA_QUERY_BYTES as usize {
            return None;
        }
        // Fallible reserves precede copying names or records; a failed optional
        // retention is not a failure of the already valid model import.
        let mut packet = Vec::new();
        let mut live_nodes = Vec::new();
        packet.try_reserve_exact(packet_len).ok()?;
        live_nodes.try_reserve_exact(bindings.len()).ok()?;
        let mut words = |words: &[u32]| {
            for word in words {
                packet.extend_from_slice(&word.to_le_bytes());
            }
        };
        words(&[
            1,
            definitions.len() as u32,
            bindings.len() as u32,
            name_bytes as u32,
        ]);
        let mut name_offset = 0_u32;
        for camera in definitions {
            let name_len = camera.name.as_ref().map_or(0, String::len) as u32;
            let present = u32::from(camera.name.is_some());
            let (kind, flags, projection) = match camera.projection {
                GltfCameraProjection::Perspective {
                    aspect_ratio,
                    yfov,
                    znear,
                    zfar,
                } => (
                    0,
                    present
                        | (u32::from(aspect_ratio.is_some()) << 1)
                        | (u32::from(zfar.is_some()) << 2),
                    [
                        yfov,
                        znear,
                        aspect_ratio.unwrap_or(0.0),
                        zfar.unwrap_or(0.0),
                    ],
                ),
                GltfCameraProjection::Orthographic {
                    xmag,
                    ymag,
                    znear,
                    zfar,
                } => (1, present, [xmag, ymag, znear, zfar]),
                _ => return None,
            };
            words(&[kind, flags, name_offset, name_len]);
            words(&projection.map(f32::to_bits));
            name_offset += name_len;
        }
        for binding in bindings {
            // The import's original source ordinal map includes nodes outside
            // the selected scene (None), never generated copies or name lookup.
            let live = *nodes.get(binding.source_node)?;
            live_nodes.push(live);
            words(&[
                u32::try_from(binding.source_node).ok()?,
                u32::try_from(binding.camera_index).ok()?,
                0,
                0,
            ]);
        }
        for camera in definitions {
            if let Some(name) = &camera.name {
                packet.extend_from_slice(name.as_bytes());
            }
        }
        debug_assert_eq!(packet.len(), packet_len);
        Some(Self {
            packet: Arc::new(packet),
            binding_offset,
            live_nodes,
        })
    }
}

/// What a file brought. The model and its copies share it, and it goes with the last of them.
struct Source {
    geometries: Vec<u32>,
    /// With the names in `material_names`. Some may be removed already.
    materials: Vec<u32>,
    textures: Vec<u32>,
    material_names: Vec<String>,
    warnings: Vec<String>,
    /// The tracks name the nodes of the model that was loaded, see [`Model::targets`].
    clips: Vec<(Animation, Option<Clip>)>,
    instanced_morph_animation: bool,
    mixer: Mixer,
}

/// One loaded file, or a copy of one.
pub(crate) struct Model {
    root: NodeId,
    source: Arc<Source>,
    /// Node that moves here for a node in the tracks of the clips.
    targets: NodeMap<NodeId>,
    // Original source ordinals (including absent nodes). Preserve generation-
    // checked IDs for opt-in authored clip export, not for name-based rebinding.
    animation_nodes: Vec<Option<NodeId>>,
    authored_cameras: Option<AuthoredCameras>,
    skins: Vec<Bound>,
    morphs: Vec<Morph>,
    actions: Vec<Action>,
}

/// Aggregate opt-in animation export budget, independent of the original
/// per-file import budgets. Counts accessor elements and potential padding,
/// target-map/traversal entries, and retained clip-name bytes.
struct AnimationExportBudget {
    samples: usize,
    entries: usize,
    name_bytes: usize,
}

impl AnimationExportBudget {
    fn new(limits: Limits) -> Self {
        Self {
            samples: limits.max_samples,
            entries: limits.max_entries,
            name_bytes: limits.max_file_bytes,
        }
    }

    fn charge(remaining: &mut usize, amount: usize, kind: &'static str) -> Result<()> {
        *remaining = remaining
            .checked_sub(amount)
            .ok_or(AssetError::Limit(kind))?;
        Ok(())
    }

    fn entries(&mut self, amount: usize) -> Result<()> {
        Self::charge(&mut self.entries, amount, "GLB animation export entries")
    }

    fn name(&mut self, amount: usize) -> Result<()> {
        Self::charge(
            &mut self.name_bytes,
            amount,
            "GLB animation export clip names",
        )
    }

    fn track(
        &mut self,
        times: &[f32],
        values: usize,
        hold_values: usize,
        duration: f32,
    ) -> Result<()> {
        self.entries(1)?;
        Self::charge(
            &mut self.samples,
            times.len(),
            "GLB animation export samples",
        )?;
        Self::charge(&mut self.samples, values, "GLB animation export samples")?;
        if times.last().is_some_and(|&time| time < duration) {
            Self::charge(&mut self.samples, 1, "GLB animation export samples")?;
            Self::charge(
                &mut self.samples,
                hold_values,
                "GLB animation export samples",
            )?;
        }
        Ok(())
    }
}

#[cfg(test)]
mod clone_tests;

#[cfg(test)]
mod r57_variant_tests;

#[cfg(test)]
mod r73_manual_morph_controls;
#[cfg(test)]
mod r73_manual_morph_tests;

#[cfg(test)]
mod r74_obj_sidecars_controls;
#[cfg(test)]
mod r74_obj_sidecars_tests;

#[cfg(test)]
mod r83_authored_cameras_controls;
#[cfg(test)]
mod r83_authored_cameras_tests;

#[cfg(test)]
mod r54_animation_budget_tests {
    use super::*;

    #[test]
    fn exact_aggregate_budget_charges_terminal_cubic_holds_before_copying() {
        // Two-input/two-target cubic stream: 2 times + 12 scalar values +
        // one terminal time and six scalar hold values = 21 elements.
        // A complete linear stream adds 2+2, no terminal padding.
        let limits = Limits {
            max_samples: 25,
            max_entries: 2,
            max_file_bytes: 5,
            ..Limits::default()
        };
        let mut exact = AnimationExportBudget::new(limits);
        exact.name(4).unwrap();
        exact.name(1).unwrap();
        exact.track(&[0., 1.], 12, 6, 3.).unwrap();
        exact.track(&[0., 3.], 2, 1, 3.).unwrap();
        assert!(exact.entries(1).unwrap_err().0.contains("entries"));
        assert!(exact.name(1).unwrap_err().0.contains("clip names"));

        let mut one_short = AnimationExportBudget::new(Limits {
            max_samples: 24,
            ..limits
        });
        one_short.track(&[0., 1.], 12, 6, 3.).unwrap();
        let error = one_short.track(&[0., 3.], 2, 1, 3.).unwrap_err().0;
        assert!(error.contains("GLB animation export samples"), "{error}");
        let mut hold_short = AnimationExportBudget::new(Limits {
            max_samples: 20,
            ..limits
        });
        let error = hold_short.track(&[0., 1.], 12, 6, 3.).unwrap_err().0;
        assert!(error.contains("GLB animation export samples"), "{error}");
        let mut impossible = AnimationExportBudget::new(limits);
        assert!(impossible.entries(usize::MAX).is_err());
    }
}

/// A skinned node and its place in the palettes of the stage.
struct Bound {
    node: NodeId,
    skin: Arc<Skin>,
    palette: u32,
}

/// A node with morph targets.
struct Morph {
    node: NodeId,
    /// Index in the file, which weight tracks refer to.
    source: usize,
    rest: Vec<f32>,
}

/// A clip that plays or fades.
#[derive(Clone, Copy)]
struct Action {
    clip: usize,
    /// In f64, so a page that is open for a week still moves smoothly.
    time: f64,
    speed: f32,
    playback: Playback,
    weight: f32,
    goal: f32,
    /// Change of the weight per second. Even a positive subnormal f32
    /// fade duration has a finite reciprocal in f64.
    rate: f64,
}

impl Action {
    /// Maps a finite clock into the playback phase *before* converting to
    /// f32 sample time. Repeating clocks never accumulate loss of precision;
    /// a zero-duration clip has a single pose and no advancing clock.
    fn clock(time: f64, duration: f32, playback: Playback) -> f64 {
        let duration = f64::from(duration);
        if duration == 0.0 {
            return 0.0;
        }
        let time = match playback {
            Playback::Once => time.clamp(0.0, duration),
            Playback::Repeat => time.rem_euclid(duration),
            Playback::PingPong => time.rem_euclid(2.0 * duration),
        };
        // Canonicalize negative zero as well.
        if time == 0.0 { 0.0 } else { time }
    }

    /// Fold the pingpong phase only for sampling. The action clock itself
    /// retains the full two-duration phase so reversing playback works.
    fn sample_time(&self, duration: f32) -> f32 {
        let duration = f64::from(duration);
        let time = if self.playback == Playback::PingPong {
            duration - (self.time - duration).abs()
        } else {
            self.time
        };
        time.clamp(0.0, duration) as f32
    }

    fn advance(&mut self, dt: f32, duration: f32) {
        self.time = Self::clock(
            self.time + f64::from(dt) * f64::from(self.speed),
            duration,
            self.playback,
        );
        let step = self.rate * f64::from(dt);
        let (weight, goal) = (f64::from(self.weight), f64::from(self.goal));
        self.weight = if weight < goal {
            (weight + step).min(goal)
        } else {
            (weight - step).max(goal)
        } as f32;
    }

    fn moves(&self, duration: f32) -> bool {
        let ended = self.playback == Playback::Once
            && if self.speed < 0.0 {
                self.time <= 0.0
            } else {
                self.time >= f64::from(duration)
            };
        self.weight != self.goal || (self.speed != 0.0 && duration > 0.0 && !ended)
    }
}

fn playback(name: &str) -> Result<Playback> {
    match name {
        "repeat" => Ok(Playback::Repeat),
        "once" => Ok(Playback::Once),
        "pingpong" => Ok(Playback::PingPong),
        _ => Err(Failure(format!(
            "`loop` is \"{name}\", use repeat, once or pingpong"
        ))),
    }
}

/// Validated detached pose for a model. The scene is unchanged until both the
/// transform channels and every morph channel have been sampled successfully.
#[derive(Default)]
struct ModelPose {
    transforms: Vec<(NodeId, Transform)>,
    morphs: Vec<(NodeId, Vec<f32>)>,
}

impl Model {
    fn sample_pose(&self, scene: &Scene, actions: &[Action]) -> Result<ModelPose> {
        if actions
            .iter()
            .any(|action| !action.weight.is_finite() || action.weight < 0.0)
        {
            return Err("invalid animation weight".into());
        }
        // Zero-weight layers don't contribute. In particular, don't make a
        // not-yet-visible fading-in clip fail because its pose can't be sampled.
        let active: Vec<_> = actions
            .iter()
            .filter(|a| a.weight > 0.0)
            .map(|action| {
                (
                    action,
                    action.sample_time(self.source.clips[action.clip].0.duration),
                )
            })
            .collect();
        let layers: Vec<Layer<'_>> = active
            .iter()
            .filter_map(|(action, time)| {
                Some(Layer {
                    clip: self.source.clips[action.clip].1.as_ref()?,
                    time: *time,
                    // The phase has already been mapped in f64. Clamping here
                    // avoids wrapping a near-end sample rounded to the last key.
                    playback: Playback::Once,
                    weight: action.weight,
                })
            })
            .collect();
        let sampled = self.source.mixer.sample(&layers)?;
        // Group the ordered channels into complete local transforms, retaining
        // properties the clips do not animate. Validate before committing and
        // write each live scene node only once.
        let mut transforms: Vec<(NodeId, Transform)> = Vec::new();
        for (track, _, sample) in sampled.channels() {
            let Some(&id) = self.targets.get(&track) else {
                continue;
            };
            let Some(node) = scene.node(id) else {
                continue;
            };
            if transforms.last().is_none_or(|(last, _)| *last != id) {
                transforms.push((id, *node.transform()));
            }
            let local = &mut transforms.last_mut().expect("just staged").1;
            match sample {
                Sample::Translation(v) => local.set_translation(v),
                Sample::Rotation(q) => local.set_rotation(q),
                Sample::Scale(v) => local.set_scale(v),
            }
        }
        if transforms.iter().any(|(_, local)| local.matrix().is_none()) {
            return Err("invalid animation pose".into());
        }

        let total: f64 = active.iter().map(|(a, _)| f64::from(a.weight)).sum();
        let left = (1.0 - total).max(0.0);
        let mut morphs = Vec::with_capacity(self.morphs.len());
        for morph in &self.morphs {
            let mut blend: Vec<f64> = morph.rest.iter().map(|&w| f64::from(w) * left).collect();
            for (action, time) in &active {
                let animation = &self.source.clips[action.clip].0;
                let sampled = animation.weights(morph.source, *time)?;
                let weights = sampled.as_ref().unwrap_or(&morph.rest);
                if weights.len() != blend.len() {
                    return Err("morph animation weight count does not match the mesh".into());
                }
                for (sum, &weight) in blend.iter_mut().zip(weights) {
                    *sum += f64::from(weight) * f64::from(action.weight);
                }
            }
            let weights: Vec<f32> = blend
                .into_iter()
                .map(|w| (w / total.max(1.0)) as f32)
                .collect();
            crate::finite("morph blend", &weights)?;
            morphs.push((morph.node, weights));
        }
        Ok(ModelPose { transforms, morphs })
    }
}

impl TriaEngine {
    /// Resolve an imported morph driver by both owning model and live node.
    /// Replaced/removed attachments retire their driver independently of TRS.
    fn model_morph_node(&self, id: u32, node: u32) -> Result<(&Model, NodeId, &[f32])> {
        let model = self.models.get(id)?;
        let node = *self.nodes.get(node)?;
        let morph = model
            .morphs
            .iter()
            .find(|morph| morph.node == node)
            .ok_or("node is not an owned model morph node")?;
        if self.stage.scene.node(node).is_none() || self.stage.node_bindings(node).is_empty() {
            return Err("model morph node is not live".into());
        }
        let weights = self
            .stage
            .node_morph_weights(node)
            .filter(|weights| !weights.is_empty() && weights.len() == morph.rest.len())
            .ok_or("missing or inconsistent model morph weights")?;
        Ok((model, node, weights))
    }

    /// Moves an asset into the scene below a new node and returns the id of the model.
    fn add_asset(&mut self, parsed: &ParsedGltf, name: &str, lights: bool) -> Result<u32> {
        let imported = Imported::from_parsed_gltf(parsed)?;
        self.add_imported_asset(parsed.asset(), &imported, Some(parsed), name, lights)
    }

    fn add_imported_asset(
        &mut self,
        asset: &Asset,
        imported: &Imported,
        parsed: Option<&ParsedGltf>,
        name: &str,
        lights: bool,
    ) -> Result<u32> {
        let root = self.insert_node(Node::new(name), None, None)?;
        let mut added = Added::default();
        match self.adopt(asset, imported, parsed, root, lights, &mut added) {
            Ok(model) => Ok(self.models.insert(model)),
            Err(error) => {
                self.remove_node(root)?;
                self.free(&added);
                Err(error)
            }
        }
    }

    fn adopt(
        &mut self,
        asset: &Asset,
        imported: &Imported,
        parsed: Option<&ParsedGltf>,
        root: u32,
        lights: bool,
        added: &mut Added,
    ) -> Result<Model> {
        let root = *self.nodes.get(root)?;
        let source = &imported.stage;
        // Source node to its index in the file.
        let file_index: NodeMap<usize> = imported
            .nodes
            .iter()
            .enumerate()
            .filter_map(|(i, node)| node.map(|node| (node, i)))
            .collect();

        let mut order = Vec::with_capacity(source.scene.len());
        source
            .scene
            .visit_world(|world, node| order.push((world.id, world.parent, node.clone())))?;
        let mut here: NodeMap<NodeId> = NodeMap::default();
        let mut moved = Vec::with_capacity(order.len());
        let mut nodes = vec![None; imported.nodes.len()];
        for (old, parent, node) in order {
            let parent = parent.map_or(root, |parent| here[&parent]);
            let id = self.insert_node(node, Some(parent), None)?;
            let new = *self.nodes.get(id)?;
            here.insert(old, new);
            moved.push((old, new));
            if let Some(&index) = file_index.get(&old) {
                nodes[index] = Some(new);
            }
        }

        let mut geometries: HashMap<Shape, Handle<_>> = HashMap::new();
        let mut materials: HashMap<Handle<Material>, Handle<Material>> = HashMap::new();
        let mut known: HashSet<*const Texture> = HashSet::new();
        let mut material_names = Vec::new();
        let mut skins: Vec<Bound> = Vec::new();
        let mut bound: HashMap<usize, Arc<Skin>> = HashMap::new();
        let mut morphs = Vec::new();
        for (old, new) in moved {
            let parts = source.node_bindings(old);
            if parts.is_empty() {
                continue;
            }
            let index = *file_index.get(&old).ok_or("node outside the file")?;
            let from = &asset.nodes[index];
            let mesh_index = from.mesh.ok_or("mesh node without a mesh")?;
            let mesh = &asset.meshes[mesh_index];
            let palette = match from.skin {
                Some(skin) => {
                    let skin = match bound.get(&skin) {
                        Some(skin) => skin.clone(),
                        None => {
                            let joints = Arc::new(asset.skins[skin].bind_nodes(&nodes)?);
                            bound.insert(skin, joints.clone());
                            joints
                        }
                    };
                    let palette = self.reserve_palette();
                    added.palettes.push(palette);
                    skins.push(Bound {
                        node: new,
                        skin,
                        palette,
                    });
                    Some(palette)
                }
                None => None,
            };
            let weights = from.weights.as_ref().unwrap_or(&mesh.weights);
            let morphed = mesh.primitives.iter().any(|p| !p.morph_targets.is_empty());
            if morphed {
                morphs.push(Morph {
                    node: new,
                    source: index,
                    rest: weights.clone(),
                });
                self.stage.set_node_morph_weights(new, weights.clone());
            }
            let mut attached = Vec::with_capacity(parts.len());
            for (part, primitive) in parts.iter().zip(&mesh.primitives) {
                // The stage of the import holds posed copies of what deforms, so those come
                // from the file in their rest pose.
                let deforms = palette.is_some() || !primitive.morph_targets.is_empty();
                let shape = if deforms {
                    Shape::Rest(mesh_index, attached.len())
                } else {
                    Shape::Shared(part.mesh)
                };
                let geometry = match geometries.get(&shape) {
                    Some(handle) => *handle,
                    None => {
                        let handle = if deforms {
                            self.stage.meshes.insert(primitive.mesh.clone())
                        } else {
                            let mesh = source.meshes.get(part.mesh).ok_or("missing mesh")?;
                            self.stage.meshes.share(mesh.clone())
                        };
                        let id = self.geometries.insert(Geometry::imported(handle));
                        added.geometries.push(id);
                        geometries.insert(shape, handle);
                        handle
                    }
                };
                let material = match materials.get(&part.material) {
                    Some(handle) => *handle,
                    None => {
                        let shared = source.materials.get(part.material);
                        let shared = shared.ok_or("missing material")?;
                        let mut copy = Material::clone(shared);
                        for image in crate::materials::images(&mut copy).into_iter().flatten() {
                            if known.insert(Arc::as_ptr(image)) {
                                added.textures.push(self.textures.insert(image.clone()));
                            }
                        }
                        let handle = self.stage.materials.share(shared.clone());
                        added.materials.push(self.materials.insert(handle));
                        let name = primitive
                            .material
                            .and_then(|i| asset.materials.get(i))
                            .map_or(String::new(), |m| m.name.clone());
                        material_names.push(name);
                        materials.insert(part.material, handle);
                        handle
                    }
                };
                attached.push(NodeBinding {
                    mesh: geometry,
                    material,
                    skin_index: palette,
                    layer_mask: part.layer_mask,
                });
            }
            self.stage.restore_node_bindings(new, attached)?;
            if let Some(copies) = source.node_instances(old) {
                self.stage.set_node_instances(new, Some(copies.clone()))?;
            }
        }

        let mut clips = Vec::with_capacity(asset.animations.len());
        for animation in &asset.animations {
            clips.push((animation.clone(), animation.clip_for_nodes(&nodes)?));
        }
        // Validation of authored morph targets precedes EXT instancing
        // expansion. Its meshless parent retains the shared source channel,
        // which cannot yet be flattened/exported as an ordinary live track.
        let instanced_morph_animation = asset.animations.iter().any(|animation| {
            animation.morph_channels().any(|channel| {
                asset
                    .nodes
                    .get(channel.node)
                    .is_some_and(|node| node.mesh.is_none())
            })
        });
        let bound: Vec<&Clip> = clips.iter().filter_map(|(_, clip)| clip.as_ref()).collect();
        let mixer = Mixer::new(&self.stage.scene, &bound)?;
        if lights {
            self.adopt_lights(asset, imported, &nodes)?;
        }
        let animated = mixer.rest_pose().channels();
        let authored_cameras = AuthoredCameras::retain(parsed, &nodes);
        Ok(Model {
            root,
            targets: animated.map(|(node, ..)| (node, node)).collect(),
            animation_nodes: if clips.is_empty() { Vec::new() } else { nodes },
            source: Arc::new(Source {
                geometries: std::mem::take(&mut added.geometries),
                materials: std::mem::take(&mut added.materials),
                textures: std::mem::take(&mut added.textures),
                material_names,
                warnings: imported.warnings.clone(),
                clips,
                instanced_morph_animation,
                mixer,
            }),
            authored_cameras,
            skins,
            morphs,
            actions: Vec::new(),
        })
    }

    /// All nodes at and below the root of a model, except other models there.
    fn own_nodes(&self, model: &Model) -> Result<NodeMap<()>> {
        let below = |root: &NodeId| -> Result<Vec<NodeId>> {
            self.subtree(Some(*self.node_numbers.get(root).ok_or("missing node")?))
        };
        let nodes = below(&model.root)?.into_iter();
        let mut own: NodeMap<()> = nodes.map(|node| (node, ())).collect();
        let roots = self.models.iter().map(|(_, other)| other.root);
        let others: Vec<NodeId> = roots
            .filter(|root| *root != model.root && own.contains_key(root))
            .collect();
        for root in &others {
            for node in below(root)? {
                own.remove(&node);
            }
        }
        Ok(own)
    }

    /// Fills in what moves the copied nodes: `copies` holds the new one for each old one, and
    /// `palettes` the new palette for a skinned node.
    fn copy_rig(
        &mut self,
        id: u32,
        copies: &NodeMap<NodeId>,
        palettes: &NodeMap<u32>,
        rest: ModelPose,
    ) -> Result<Model> {
        let from = self.models.get(id)?;
        let copy = |node: &NodeId| copies.get(node).copied();
        // Parts of one skeleton go on sharing a skin.
        let mut known: HashMap<*const Skin, Arc<Skin>> = HashMap::new();
        let mut skins = Vec::with_capacity(palettes.len());
        for bound in &from.skins {
            let (Some(node), Some(&palette)) = (copy(&bound.node), palettes.get(&bound.node))
            else {
                continue;
            };
            let skin = match known.get(&Arc::as_ptr(&bound.skin)) {
                Some(skin) => skin.clone(),
                None => {
                    let joints: Option<_> = bound.skin.joints().iter().map(copy).collect();
                    let joints = joints.ok_or("missing joint")?;
                    let skin = Arc::new(bound.skin.with_joints(joints)?);
                    known.insert(Arc::as_ptr(&bound.skin), skin.clone());
                    skin
                }
            };
            skins.push(Bound {
                node,
                skin,
                palette,
            });
        }
        let targets = from.targets.iter();
        let nodes = from.animation_nodes.iter();
        let cameras = from.authored_cameras.as_ref();
        let morphs = from.morphs.iter();
        let model = Model {
            root: copy(&from.root).ok_or("missing node")?,
            source: from.source.clone(),
            targets: targets
                .filter_map(|(track, node)| Some((*track, copy(node)?)))
                .collect(),
            animation_nodes: nodes.map(|node| copy(node.as_ref()?)).collect(),
            authored_cameras: cameras.map(|from| AuthoredCameras {
                packet: Arc::clone(&from.packet),
                binding_offset: from.binding_offset,
                live_nodes: (from.live_nodes.iter())
                    .map(|node| copy(node.as_ref()?))
                    .collect(),
            }),
            skins,
            morphs: morphs
                .filter_map(|morph| {
                    Some(Morph {
                        node: copy(&morph.node)?,
                        source: morph.source,
                        rest: morph.rest.clone(),
                    })
                })
                .collect(),
            actions: Vec::new(),
        };
        let transforms = rest.transforms.into_iter();
        let morphs = rest.morphs.into_iter();
        let rest = ModelPose {
            transforms: transforms
                .filter_map(|(node, at)| Some((copy(&node)?, at)))
                .collect(),
            morphs: morphs
                .filter_map(|(node, weights)| Some((copy(&node)?, weights)))
                .collect(),
        };
        self.show_pose(rest);
        Ok(model)
    }

    /// Adds the lights of a file so that they follow their nodes, and takes its first
    /// directional light as the sun.
    fn adopt_lights(
        &mut self,
        asset: &Asset,
        imported: &Imported,
        nodes: &[Option<NodeId>],
    ) -> Result<()> {
        use tria::assets::PunctualLightKind as Kind;
        let rig = &imported.stage.lights;
        let (mut points, mut spots) = (rig.points.iter(), rig.spots.iter());
        let mut directionals = rig.directionals.iter();
        let mut has_sun = false;
        for (index, node) in asset.nodes.iter().enumerate() {
            let (Some(light), Some(Some(node))) = (
                node.light.and_then(|light| asset.lights.get(light)),
                nodes.get(index),
            ) else {
                continue;
            };
            let id = match light.kind {
                Kind::Directional if has_sun => {
                    let light = directionals.next().ok_or("missing directional light")?;
                    self.push_directional(*light)
                }
                Kind::Directional => {
                    has_sun = true;
                    if let Some(sun) = rig.sun {
                        self.add_model_sun(*node, sun);
                    }
                    continue;
                }
                Kind::Point => {
                    let light = points.next().ok_or("missing point light")?;
                    self.push_point(*light)
                }
                Kind::Spot => {
                    let light = spots.next().ok_or("missing spot light")?;
                    self.push_spot(*light)
                }
            };
            self.attach_light(id, self.node_numbers.get(node).copied())?;
        }
        Ok(())
    }

    fn reserve_palette(&mut self) -> u32 {
        self.free_palettes.pop().unwrap_or_else(|| {
            self.stage.skin_palettes.push(SkinPalette::default());
            self.stage.skin_palettes.len() as u32 - 1
        })
    }

    fn release_palette(&mut self, palette: u32) {
        self.stage.skin_palettes[palette as usize] = SkinPalette::default();
        self.free_palettes.push(palette);
        // Palettes at the end go away, the others wait for the next skin.
        while let Some(last) = self.stage.skin_palettes.len().checked_sub(1)
            && let Some(at) = self.free_palettes.iter().position(|p| *p as usize == last)
        {
            self.free_palettes.swap_remove(at);
            self.stage.skin_palettes.pop();
        }
    }

    /// Frees what nothing shows any more.
    fn free(&mut self, added: &Added) {
        for &palette in &added.palettes {
            self.release_palette(palette);
        }
        for &id in &added.geometries {
            // Something else shows it, or it was removed already.
            let _ = self.remove_geometry(id);
        }
        for &id in &added.materials {
            let _ = self.remove_material(id);
        }
        for &id in &added.textures {
            let _ = self.remove_texture(id);
        }
    }

    /// Cleans up after nodes were removed: drops models without a root and skins without all
    /// of their joints.
    pub(crate) fn forget_models(&mut self, retired: &[NodeId]) {
        let ids: Vec<u32> = self.models.iter().map(|(id, _)| id).collect();
        let gone: HashSet<&NodeId> = retired.iter().collect();
        let mut retiring = Added::default();
        for id in ids {
            let Ok(model) = self.models.get_mut(id) else {
                continue;
            };
            if gone.contains(&model.root) {
                let Some(model) = self.models.remove(id) else {
                    continue;
                };
                // A model node can have been reparented outside its original root.
                // Do not leave its binding referring to a freed palette, where it
                // would follow the animation of the next unrelated model.
                for bound in model.skins {
                    self.forget_skin(bound);
                }
                // Copies that are left still need the resources.
                let Some(source) = Arc::into_inner(model.source) else {
                    continue;
                };
                // A co-retired model's material may still reference another
                // removed model's imported texture until we free all of them.
                retiring.geometries.extend(source.geometries);
                retiring.materials.extend(source.materials);
                retiring.textures.extend(source.textures);
                continue;
            }
            model.morphs.retain(|morph| !gone.contains(&morph.node));
            for node in &mut model.animation_nodes {
                if node.is_some_and(|id| gone.contains(&id)) {
                    *node = None;
                }
            }
            if let Some(cameras) = &mut model.authored_cameras {
                for node in &mut cameras.live_nodes {
                    if node.is_some_and(|id| gone.contains(&id)) {
                        *node = None;
                    }
                }
            }
            let broken: Vec<Bound> = model
                .skins
                .extract_if(.., |bound| {
                    gone.contains(&bound.node)
                        || bound.skin.joints().iter().any(|j| gone.contains(j))
                })
                .collect();
            for bound in broken {
                self.forget_skin(bound);
            }
        }
        // Retire the whole subtree's model-owned materials before attempting
        // any of its textures. Surviving references still prevent removal.
        self.free(&retiring);
    }

    /// Explicit mesh replacement drops the mesh-specific drivers, but the
    /// model retains its clip, transform channels and resource ownership.
    pub(crate) fn forget_mesh_deformation(&mut self, node: NodeId) {
        let ids: Vec<_> = self
            .models
            .iter()
            .filter(|(_, model)| {
                model.skins.iter().any(|bound| bound.node == node)
                    || model.morphs.iter().any(|morph| morph.node == node)
            })
            .map(|(id, _)| id)
            .collect();
        for id in ids {
            if let Ok(model) = self.models.get_mut(id) {
                model.morphs.retain(|morph| morph.node != node);
                let detached: Vec<_> = model
                    .skins
                    .extract_if(.., |bound| bound.node == node)
                    .collect();
                // The new binding has no palette. Release the old palettes so
                // neither this model nor later models can pose the replacement.
                for bound in detached {
                    self.forget_skin(bound);
                }
            }
        }
    }

    /// Ids and names of the materials of the file that nobody removed.
    fn live_materials(&self, id: u32) -> Result<impl Iterator<Item = (u32, &str)>> {
        let source = &self.models.get(id)?.source;
        let all = source.materials.iter().zip(&source.material_names);
        Ok(all
            .filter(|(id, _)| self.materials.get(**id).is_ok())
            .map(|(id, name)| (*id, name.as_str())))
    }

    /// Break the binding before its palette may be recycled. A surviving mesh
    /// keeps its geometry, materials and morph weights but no longer deforms
    /// with these joints. Only this skin's bindings are affected.
    fn forget_skin(&mut self, bound: Bound) {
        if self.stage.scene.node(bound.node).is_some() {
            let mut parts = self.stage.node_bindings(bound.node).to_vec();
            let mut changed = false;
            for part in &mut parts {
                if part.skin_index == Some(bound.palette) {
                    part.skin_index = None;
                    changed = true;
                }
            }
            if changed {
                // These are the node's existing, live bindings.
                let _ = self.stage.restore_node_bindings(bound.node, parts);
            }
        }
        self.release_palette(bound.palette);
    }

    /// Advances all clips and poses their nodes. Returns whether any still moves.
    /// Sample every active model before committing any: a bad animation
    /// interpolation must not partially advance a tick or poison its clock.
    pub(crate) fn play_models(&mut self, dt: f32) -> Result<bool> {
        let mut moving = false;
        let mut pending = Vec::new();
        for (id, model) in self.models.iter() {
            if model.actions.is_empty() {
                continue;
            }
            let mut actions = model.actions.clone();
            for action in &mut actions {
                let duration = model.source.clips[action.clip].0.duration;
                action.advance(dt, duration);
            }
            actions.retain(|a| a.weight > 0.0 || a.goal > 0.0);
            moving |= actions
                .iter()
                .any(|a| a.moves(model.source.clips[a.clip].0.duration));
            let pose = model.sample_pose(&self.stage.scene, &actions)?;
            pending.push((id, actions, pose));
        }
        for (id, actions, pose) in pending {
            self.commit_pose(id, actions, pose)?;
        }
        Ok(moving)
    }

    /// Publish a fully evaluated action state and its pose. Sampling and
    /// validation happened before mutable scene access. Retired channels
    /// are ignored, as before, so removing part of a model stays supported.
    fn commit_pose(&mut self, id: u32, actions: Vec<Action>, pose: ModelPose) -> Result<()> {
        self.models.get_mut(id)?.actions = actions;
        self.show_pose(pose);
        Ok(())
    }

    fn show_pose(&mut self, pose: ModelPose) {
        for (node, transform) in pose.transforms {
            if let Some(mut node) = self.stage.scene.node_mut(node) {
                *node.transform_mut() = transform;
            }
        }
        for (node, weights) in pose.morphs {
            if self.stage.scene.node(node).is_some() {
                self.stage.set_node_morph_weights(node, weights);
            }
        }
    }

    /// Supplies the current live skin bindings, not the scene's last rendered palettes.
    pub(crate) fn export_model_skins<'a>(
        &'a self,
        mut export: tria::export::GlbExport<'a>,
    ) -> tria::export::GlbExport<'a> {
        for (_, model) in self.models.iter() {
            for bound in &model.skins {
                export = export.skin(bound.node, &bound.skin);
            }
        }
        export
    }

    /// Adds the retained authored clips in deterministic model-ID and file
    /// order. The snapshot still contains the current unbaked authoring scene;
    /// no playback clocks, mixer weights or node transforms are sampled here.
    pub(crate) fn export_model_animations<'a>(
        &'a self,
        mut export: tria::export::GlbExport<'a>,
    ) -> Result<tria::export::GlbExport<'a>> {
        let mut budget = AnimationExportBudget::new(Limits::default());
        // Charge all retained imported tracks conservatively, including hidden
        // and retired targets, before cloning decoded keys or target maps.
        let mut has_clips = false;
        for (_, model) in self
            .models
            .iter()
            .filter(|(_, model)| !model.source.clips.is_empty())
        {
            has_clips = true;
            if model.source.instanced_morph_animation {
                return Err(
                    "GLB animation export does not support shared instanced morph channels".into(),
                );
            }
            budget.entries(1)?;
            // Two independent target maps, one per original source node.
            budget.entries(model.animation_nodes.len())?;
            budget.entries(model.animation_nodes.len())?;
            for (animation, clip) in &model.source.clips {
                budget.entries(1)?;
                budget.name(animation.name.len())?;
                if let Some(clip) = clip {
                    for track in clip.tracks() {
                        let stride = if track.interpolation() == Interpolation::CubicSpline {
                            3
                        } else {
                            1
                        };
                        budget.track(
                            track.times(),
                            track.values().len(),
                            stride,
                            animation.duration,
                        )?;
                    }
                }
                for channel in animation.morph_channels() {
                    let stride = if channel.interpolation == Interpolation::CubicSpline {
                        3
                    } else {
                        1
                    };
                    let hold = channel
                        .target_count
                        .checked_mul(stride)
                        .ok_or(AssetError::Limit("GLB animation export samples"))?;
                    budget.track(
                        channel.times,
                        channel.values.len(),
                        hold,
                        animation.duration,
                    )?;
                }
            }
        }
        if !has_clips {
            return Ok(export);
        }

        // Match the writer's effective visibility without evaluating hidden
        // transforms. Charge traversal entries before storing them.
        let scene = &self.stage.scene;
        budget.entries(scene.roots().len())?;
        let mut pending: Vec<_> = scene.roots().to_vec();
        let mut visible = HashSet::new();
        while let Some(id) = pending.pop() {
            if let Some(node) = scene.node(id).filter(|node| node.is_visible()) {
                visible.insert(id);
                budget.entries(node.children().len())?;
                pending.extend_from_slice(node.children());
            }
        }
        let mut models: Vec<_> = self
            .models
            .iter()
            .filter(|(_, model)| !model.source.clips.is_empty())
            .collect();
        models.sort_unstable_by_key(|(id, _)| *id);
        for (_, model) in models {
            let nodes: Vec<_> = model
                .animation_nodes
                .iter()
                .map(|node| node.filter(|id| visible.contains(id)))
                .collect();
            let mut morph_nodes = vec![None; nodes.len()];
            for morph in &model.morphs {
                // Replacing a mesh retires its driver without retiring TRS.
                // In-place incompatible edits still fail in the native writer.
                if nodes.get(morph.source).copied().flatten() == Some(morph.node) {
                    morph_nodes[morph.source] = Some(morph.node);
                }
            }
            for (animation, _) in &model.source.clips {
                export =
                    export.asset_animation_with_morph_nodes(animation, &nodes, &morph_nodes)?;
            }
        }
        Ok(export)
    }

    /// Computes the joint matrices of all skins from the nodes as they are now, unless no node
    /// changed since. A new skin always comes with new nodes.
    pub(crate) fn pose_models(&mut self) -> Result<()> {
        let revision = Some(self.stage.scene.revision());
        if self.posed == revision || self.models.iter().all(|(_, model)| model.skins.is_empty()) {
            return Ok(());
        }
        let world: NodeMap<Mat4> = self.stage.scene.world_matrices()?.into_iter().collect();
        for (_, model) in self.models.iter() {
            for bound in &model.skins {
                // A mesh scaled to nothing has no inverse and is not visible either.
                let Some(inverse) = world.get(&bound.node).and_then(|m| m.inverse()) else {
                    continue;
                };
                let joints = bound.skin.joints().iter();
                let matrices = joints
                    .zip(bound.skin.inverse_bind_matrices())
                    .map(|(joint, bind)| {
                        let joint = world.get(joint).copied().unwrap_or(Mat4::IDENTITY);
                        inverse.mul_mat4(joint).mul_mat4(*bind)
                    })
                    .collect();
                self.stage.skin_palettes[bound.palette as usize] = SkinPalette::new(matrices);
            }
        }
        self.posed = revision;
        Ok(())
    }

    fn clip_index(&self, id: u32, clip: u32) -> Result<usize> {
        let count = self.models.get(id)?.source.clips.len();
        if (clip as usize) < count {
            return Ok(clip as usize);
        }
        Err(Failure(format!(
            "clip {clip} does not exist, the model has {count}"
        )))
    }
}

/// Geometry of a model before it has a handle in the engine.
#[derive(PartialEq, Eq, Hash)]
enum Shape {
    /// As in the stage of the import.
    Shared(Handle<tria::geometry::MeshData>),
    /// Mesh and primitive of the file.
    Rest(usize, usize),
}

/// Ids that a failed or a finished model has to give back.
#[derive(Default)]
struct Added {
    geometries: Vec<u32>,
    materials: Vec<u32>,
    textures: Vec<u32>,
    palettes: Vec<u32>,
}

#[wasm_bindgen]
impl TriaEngine {
    /// Loads a binary glTF file and returns the id of the model.
    pub fn load_glb(&mut self, bytes: &[u8], name: &str, lights: bool) -> Result<u32> {
        if !bytes.starts_with(b"glTF") {
            return Err(AssetError::Invalid("GLB magic").into());
        }
        let parsed = load_gltf_with_sampler_filters(bytes, Limits::default(), |_| None)?;
        self.add_asset(&parsed, name, lights)
    }

    /// Validates binary glTF metadata and returns unique literal external resource names.
    /// The container and embedded BIN are checked without resolving or importing sidecars.
    pub fn glb_dependency_names(&self, bytes: &[u8]) -> Result<Vec<String>> {
        if !bytes.starts_with(b"glTF") {
            return Err(AssetError::Invalid("GLB magic").into());
        }
        Ok(inspect_gltf_dependencies(bytes, Limits::default())?)
    }

    /// Loads a binary glTF file whose external resources are in `files`.
    pub fn load_glb_with(
        &mut self,
        bytes: &[u8],
        files: &Files,
        name: &str,
        lights: bool,
    ) -> Result<u32> {
        if !bytes.starts_with(b"glTF") {
            return Err(AssetError::Invalid("GLB magic").into());
        }
        self.gltf_bytes_from(bytes, name, lights, |uri| files.get(uri))
    }

    /// Imports caller-owned UTF-8 OBJ and literal MTL/image bytes as a static
    /// model. Each packed offset table starts at zero and ends at its buffer
    /// length. No URL, filesystem, or JavaScript resolver is consulted.
    pub fn load_obj(
        &mut self,
        source: &[u8],
        names: &[u8],
        name_offsets: &[u32],
        data: &[u8],
        data_offsets: &[u32],
        name: &str,
    ) -> Result<u32> {
        if source.len() > OBJ_SOURCE_BYTES {
            return Err(AssetError::Limit("OBJ source bytes").into());
        }
        let text =
            std::str::from_utf8(source).map_err(|_| AssetError::Invalid("OBJ source UTF-8"))?;
        let files = obj_sidecars(names, name_offsets, data, data_offsets)?;
        let limits = Limits {
            max_file_bytes: OBJ_SOURCE_BYTES,
            max_buffer_bytes: OBJ_SIDECAR_BYTES,
            ..Limits::default()
        };
        let asset = load_obj_with(text, limits, |key| files.get(key).copied())?;
        let imported = Imported::from_asset_with_texture_budget(&asset, OBJ_TEXTURE_VIEW_BYTES)?;
        // All transport, parse and decoded-view admission precedes adoption.
        // OBJ has no authored lights, cameras, skins or animations.
        self.add_imported_asset(&asset, &imported, None, name, false)
    }

    /// Validates glTF metadata using the native import limits and returns unique
    /// literal external resource names, before any Web transport or scene change.
    pub fn gltf_dependency_names(&self, json: &str) -> Result<Vec<String>> {
        Ok(inspect_gltf_dependencies(
            json.as_bytes(),
            Limits::default(),
        )?)
    }

    /// Loads a JSON glTF file whose other files are in `files`.
    pub fn load_gltf(
        &mut self,
        json: &str,
        files: &Files,
        name: &str,
        lights: bool,
    ) -> Result<u32> {
        self.gltf_from(json, name, lights, |uri| files.get(uri))
    }

    /// Inspects ordered material variant names in JSON glTF or GLB bytes,
    /// without resolving resources or adopting an asset.
    pub fn gltf_material_variant_names(&self, bytes: &[u8]) -> Result<Vec<String>> {
        Ok(inspect_gltf_material_variants(bytes, Limits::default())?)
    }

    /// Validates a binary glTF variant ordinal and metadata before sidecar reads.
    pub fn glb_variant_dependency_names(&self, bytes: &[u8], ordinal: u32) -> Result<Vec<String>> {
        if !bytes.starts_with(b"glTF") {
            return Err(AssetError::Invalid("GLB magic").into());
        }
        Ok(inspect_gltf_dependencies_with_material_variant(
            bytes,
            Limits::default(),
            ordinal as usize,
        )?)
    }

    /// Validates a JSON glTF variant ordinal and metadata before sidecar reads.
    pub fn gltf_variant_dependency_names(&self, json: &str, ordinal: u32) -> Result<Vec<String>> {
        Ok(inspect_gltf_dependencies_with_material_variant(
            json.as_bytes(),
            Limits::default(),
            ordinal as usize,
        )?)
    }

    /// Imports JSON glTF with one authored material variant selected at load time.
    pub fn load_gltf_variant(
        &mut self,
        json: &str,
        files: &Files,
        name: &str,
        lights: bool,
        ordinal: u32,
    ) -> Result<u32> {
        self.gltf_bytes_from_variant(json.as_bytes(), name, lights, ordinal, |uri| files.get(uri))
    }

    /// Imports binary glTF with one authored material variant selected at load time.
    pub fn load_glb_variant(
        &mut self,
        bytes: &[u8],
        files: &Files,
        name: &str,
        lights: bool,
        ordinal: u32,
    ) -> Result<u32> {
        if !bytes.starts_with(b"glTF") {
            return Err(AssetError::Invalid("GLB magic").into());
        }
        self.gltf_bytes_from_variant(bytes, name, lights, ordinal, |uri| files.get(uri))
    }

    pub(crate) fn gltf_from(
        &mut self,
        json: &str,
        name: &str,
        lights: bool,
        resolve: impl FnMut(&str) -> Option<Vec<u8>>,
    ) -> Result<u32> {
        self.gltf_bytes_from(json.as_bytes(), name, lights, resolve)
    }

    fn gltf_bytes_from(
        &mut self,
        bytes: &[u8],
        name: &str,
        lights: bool,
        mut resolve: impl FnMut(&str) -> Option<Vec<u8>>,
    ) -> Result<u32> {
        let find = |uri: &str| resolve(uri).map(Into::into);
        let parsed = load_gltf_with_sampler_filters(bytes, Limits::default(), find)?;
        self.add_asset(&parsed, name, lights)
    }

    fn gltf_bytes_from_variant(
        &mut self,
        bytes: &[u8],
        name: &str,
        lights: bool,
        ordinal: u32,
        mut resolve: impl FnMut(&str) -> Option<Vec<u8>>,
    ) -> Result<u32> {
        let parsed =
            load_gltf_with_material_variant(bytes, Limits::default(), ordinal as usize, |uri| {
                resolve(uri).map(Into::into)
            })?;
        self.add_asset(&parsed, name, lights)
    }

    /// Copies a model below `parent`, or at the top, and returns the id of the copy.
    ///
    /// `trs` places its root: position, rotation as `[x, y, z, w]` and scale. The copy has its
    /// own nodes, skeleton, morph weights and clock, and shares geometries, materials, textures
    /// and clips, which go with the last model that uses them. It looks like the model does now,
    /// but plays nothing: the pose is that after `stop_clips`. Nodes that were added below the
    /// model are copied as well, other models there and physics are not. With `lights` it also
    /// has the lights that follow a node of the model, without shadows. An error changes nothing.
    pub fn clone_model(
        &mut self,
        id: u32,
        name: &str,
        parent: Option<u32>,
        trs: &[f32],
        visible: bool,
        lights: bool,
    ) -> Result<u32> {
        let transform = transform_from(trs)?;
        let parent = parent.map(|id| self.nodes.get(id).copied()).transpose()?;
        let model = self.models.get(id)?;
        let root = model.root;
        let own = self.own_nodes(model)?;
        let mut skinned = Vec::with_capacity(model.skins.len());
        for bound in &model.skins {
            if own.contains_key(&bound.node) {
                skinned.push(bound.node);
                if !bound.skin.joints().iter().all(|j| own.contains_key(j)) {
                    return Err("a joint was moved out of the model, a copy needs it inside".into());
                }
            }
        }
        let rest = if model.actions.is_empty() {
            ModelPose::default()
        } else {
            model.sample_pose(&self.stage.scene, &[])?
        };

        let mut added = Added::default();
        let mut palettes: NodeMap<u32> = NodeMap::default();
        for node in skinned {
            let palette = self.reserve_palette();
            added.palettes.push(palette);
            palettes.insert(node, palette);
        }
        let copies = self.stage.duplicate_subtree_with(
            root,
            parent,
            |node| !own.contains_key(&node),
            |node, _| palettes.get(&node).copied(),
        );
        let copies = match copies {
            Ok(copies) => copies,
            Err(error) => {
                self.free(&added);
                return Err(error.into());
            }
        };
        let numbers: Vec<u32> = copies
            .iter()
            .map(|(_, new)| self.register_node(*new))
            .collect();
        if let Some(mut node) = self.stage.scene.node_mut(copies[0].1) {
            node.set_name(name);
            node.set_visible(visible);
            *node.transform_mut() = transform;
        }
        let copies: NodeMap<NodeId> = copies.into_iter().collect();
        match self.copy_rig(id, &copies, &palettes, rest) {
            Ok(model) => {
                if lights {
                    self.copy_lights(&copies);
                }
                Ok(self.models.insert(model))
            }
            Err(error) => {
                self.remove_node(numbers[0])?;
                self.free(&added);
                Err(error)
            }
        }
    }

    /// Node that holds everything of a model.
    pub fn model_root(&self, id: u32) -> Result<u32> {
        let root = self.models.get(id)?.root;
        Ok(*self.node_numbers.get(&root).ok_or("missing node")?)
    }

    /// Clip names in the order of the file.
    pub fn model_clips(&self, id: u32) -> Result<Vec<String>> {
        let clips = &self.models.get(id)?.source.clips;
        Ok(clips.iter().map(|(clip, _)| clip.name.clone()).collect())
    }

    /// Clip lengths in seconds in the order of the file.
    pub fn model_durations(&self, id: u32) -> Result<Vec<f32>> {
        let clips = &self.models.get(id)?.source.clips;
        Ok(clips.iter().map(|(clip, _)| clip.duration).collect())
    }

    /// Material ids of a model, in the order of `model_material_names`.
    pub fn model_materials(&self, id: u32) -> Result<Vec<u32>> {
        Ok(self.live_materials(id)?.map(|(id, _)| id).collect())
    }

    /// Material names of the file whose imported material is still live.
    pub fn model_material_names(&self, id: u32) -> Result<Vec<String>> {
        let live = self.live_materials(id)?;
        Ok(live.map(|(_, name)| name.to_owned()).collect())
    }

    /// What the file asked for and the engine left out.
    pub fn model_warnings(&self, id: u32) -> Result<Vec<String>> {
        Ok(self.models.get(id)?.source.warnings.clone())
    }

    /// Bounded owned version-1 little-endian authored glTF camera metadata
    /// and current live source bindings. No active camera or scene changes.
    /// Empty ordinary models return a header; unavailable retention is an error.
    pub fn model_authored_camera_snapshot(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        if max_bytes > AUTHORED_CAMERA_QUERY_BYTES {
            return Err(AssetError::Limit("authored camera snapshot byte cap").into());
        }
        let retained = self
            .models
            .get(id)?
            .authored_cameras
            .as_ref()
            .ok_or(AssetError::Limit("authored camera metadata unavailable"))?;
        if retained.packet.len() > max_bytes as usize {
            return Err(AssetError::Limit("authored camera snapshot bytes").into());
        }
        let mut packet = Vec::new();
        packet
            .try_reserve_exact(retained.packet.len())
            .map_err(|_| AssetError::Limit("authored camera snapshot bytes"))?;
        packet.extend_from_slice(&retained.packet);
        for (index, node) in retained.live_nodes.iter().enumerate() {
            // An internal generation-checked ID must still exist and agree
            // with both public number tables. A live public number 0 is valid.
            let Some(node) = node else { continue };
            let Some(&number) = self.node_numbers.get(node) else {
                continue;
            };
            if self.stage.scene.node(*node).is_none() || self.nodes.get(number).ok() != Some(node) {
                continue;
            }
            let at = retained.binding_offset + 16 * index + 8;
            packet[at..at + 4].copy_from_slice(&1_u32.to_le_bytes());
            packet[at + 4..at + 8].copy_from_slice(&number.to_le_bytes());
        }
        Ok(packet)
    }

    /// Owned current weights in authored target order of a live model morph
    /// node, including during playback and for skinned nodes.
    pub fn model_morph_weights(&self, id: u32, node: u32) -> Result<Vec<f32>> {
        let (_, _, weights) = self.model_morph_node(id, node)?;
        Ok(weights.to_vec())
    }

    /// Edits the current weights of an owned, unskinned, position-only morph
    /// node without changing its authored rest pose or animation channels.
    /// Active or fading actions, incompatible attachments and nonfinite bounds
    /// are rejected before any state changes.
    pub fn set_model_morph_weights(&mut self, id: u32, node: u32, weights: &[f32]) -> Result<()> {
        let (model, node, current) = self.model_morph_node(id, node)?;
        if !model.actions.is_empty() {
            return Err(
                "stop model playback and finish any fade before editing morph weights".into(),
            );
        }
        if weights.len() != current.len()
            || weights.iter().any(|weight| !(0.0..=1.0).contains(weight))
        {
            return Err("expected one finite morph weight in [0, 1] per authored target".into());
        }
        if model.skins.iter().any(|bound| bound.node == node) {
            return Err("manual morph editing does not support skinned nodes".into());
        }
        let world = self.stage.scene.world_matrix(node)?;
        for part in self.stage.node_bindings(node) {
            let mesh = self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
            if part.skin_index.is_some() || mesh.joints().is_some() || mesh.weights().is_some() {
                return Err("manual morph editing does not support skin streams".into());
            }
            let targets = mesh.morph_targets();
            if targets.len() != weights.len()
                || targets.iter().any(|target| {
                    target.position_deltas.is_empty()
                        || target.position_deltas.len() != mesh.vertices().len()
                        || !target.normal_deltas.is_empty()
                        || !target.tangent_deltas.is_empty()
                })
            {
                return Err(
                    "manual morph editing requires consistent position-only targets".into(),
                );
            }
            mesh.morphed_bounds(weights)
                .and_then(|bounds| bounds.transformed(world))
                .ok_or("manual morph bounds are not finite")?;
        }
        // All current attachments and the world bounds have passed. Only the
        // selected node's live weights change; the shared meshes, peers, model
        // mixer, original rest vector and retained clip data are untouched.
        self.stage.set_node_morph_weights(node, weights.to_vec());
        Ok(())
    }

    /// Starts a clip and fades all others out over `fade` seconds. A clip that already plays
    /// takes the new settings. Kept with its original f32-start signature.
    #[allow(clippy::too_many_arguments)]
    pub fn play_clip(
        &mut self,
        id: u32,
        clip: u32,
        mode: &str,
        speed: f32,
        start: f32,
        fade: f32,
    ) -> Result<()> {
        self.play_clip_at(id, clip, mode, speed, f64::from(start), fade)
    }

    /// Starts a clip at a precise f64 clock, mapping playback before sampling.
    /// An invalid sample leaves the prior actions and scene pose unchanged.
    #[allow(clippy::too_many_arguments)]
    pub fn play_clip_at(
        &mut self,
        id: u32,
        clip: u32,
        mode: &str,
        speed: f32,
        start: f64,
        fade: f32,
    ) -> Result<()> {
        let clip = self.clip_index(id, clip)?;
        let playback = playback(mode)?;
        crate::finite("speed", &[speed])?;
        if !start.is_finite() {
            return Err(Failure(format!(
                "`time` is {start}, expected a finite number"
            )));
        }
        nonnegative("fade", &[fade])?;
        let model = self.models.get(id)?;
        let mut actions = model.actions.clone();
        let rate = if fade > 0.0 {
            1.0 / f64::from(fade)
        } else {
            0.0
        };
        let mut weight = if fade > 0.0 { 0.0 } else { 1.0 };
        actions.retain_mut(|action| {
            if action.clip == clip {
                weight = action.weight.max(weight);
                return false;
            }
            (action.goal, action.rate) = (0.0, rate);
            fade > 0.0
        });
        actions.push(Action {
            clip,
            time: Action::clock(start, model.source.clips[clip].0.duration, playback),
            speed,
            playback,
            weight,
            goal: 1.0,
            rate,
        });
        let pose = model.sample_pose(&self.stage.scene, &actions)?;
        self.commit_pose(id, actions, pose)
    }

    /// Stops all clips. The model returns to the pose of the file over `fade` seconds.
    pub fn stop_clips(&mut self, id: u32, fade: f32) -> Result<()> {
        nonnegative("fade", &[fade])?;
        let model = self.models.get(id)?;
        if model.actions.is_empty() {
            return Ok(());
        }
        let mut actions = if fade > 0.0 {
            model.actions.clone()
        } else {
            Vec::new()
        };
        if fade > 0.0 {
            for action in &mut actions {
                (action.goal, action.rate) = (0.0, 1.0 / f64::from(fade));
            }
        }
        let pose = model.sample_pose(&self.stage.scene, &actions)?;
        self.commit_pose(id, actions, pose)
    }

    /// Clip, time and speed of what was played last, or an empty list.
    pub fn clip_state(&self, id: u32) -> Result<Vec<f64>> {
        let last = self.models.get(id)?.actions.last();
        Ok(last.filter(|a| a.goal > 0.0).map_or(Vec::new(), |a| {
            vec![a.clip as f64, a.time, f64::from(a.speed)]
        }))
    }

    /// Changes the time or the speed of what was played last.
    pub fn set_clip_state(&mut self, id: u32, time: f64, speed: f32) -> Result<()> {
        if !time.is_finite() {
            return Err(Failure(format!(
                "`time` is {time}, expected a finite number"
            )));
        }
        crate::finite("speed", &[speed])?;
        let model = self.models.get(id)?;
        let mut actions = model.actions.clone();
        let Some(action) = actions.last_mut().filter(|a| a.goal > 0.0) else {
            return Err(Failure("no clip plays, call play() first".into()));
        };
        action.time = Action::clock(
            time,
            model.source.clips[action.clip].0.duration,
            action.playback,
        );
        action.speed = speed;
        let pose = model.sample_pose(&self.stage.scene, &actions)?;
        self.commit_pose(id, actions, pose)
    }
}

#[cfg(test)]
mod r48_instance_color_tests {
    use super::*;

    #[test]
    fn r48_native_raw_model_adopts_shared_instance_color_variants() {
        // Tiny independently authored wire, not generated by an external exporter.
        let json = r#"{"asset":{"version":"2.0"},"extensionsUsed":["EXT_mesh_gpu_instancing"],
 "extensionsRequired":["EXT_mesh_gpu_instancing"],"buffers":[{"uri":"tints.bin","byteLength":84}],
 "bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":48}],
 "accessors":[{"bufferView":0,"type":"VEC3","componentType":5126,"count":3,"min":[0,0,0],"max":[1,1,0]},
 {"bufferView":1,"type":"VEC3","componentType":5126,"count":4}],
 "materials":[{"name":"shared","pbrMetallicRoughness":{"baseColorFactor":[0.5,0.25,0.75,0.5]}}],
 "meshes":[{"primitives":[{"attributes":{"POSITION":0},"material":0}]}],
 "nodes":[{"name":"group","mesh":0,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"_COLOR_0":1}}}},
 {"name":"peer","mesh":0}],"scenes":[{"nodes":[0,1]}]}"#;
        let wire = [
            [0_f32, 0., 0.],
            [1., 0., 0.],
            [0., 1., 0.],
            [1., 0., 0.],
            [0., 1., 0.],
            [1., 0., 0.],
            [1.; 3],
        ]
        .into_iter()
        .flatten()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
        assert_eq!(wire.len(), 84);
        let mut e = TriaEngine::new(32, 32).unwrap();
        let m = e
            .gltf_from(json, "tints", false, |uri| {
                assert_eq!(uri, "tints.bin");
                Some(wire.clone())
            })
            .unwrap();
        let root = e.model_root(m).unwrap();
        let node = |name: &str| {
            let ids = e.find_nodes(Some(name.to_owned()), Some(root)).unwrap();
            assert_eq!(ids.len(), 1);
            ids[0]
        };
        let nodes = [
            "instance 0",
            "instance 1",
            "instance 2",
            "instance 3",
            "peer",
        ]
        .map(node);
        let materials = nodes.map(|id| e.node_materials(id).unwrap()[0]);
        let geometry = nodes.map(|id| e.node_geometries(id).unwrap()[0]);
        assert_eq!(geometry, [geometry[0]; 5]);
        assert_eq!(materials[0], materials[2]);
        assert_eq!(materials[3], materials[4]);
        assert_ne!(materials[0], materials[1]);
        assert_ne!(materials[0], materials[3]);
        assert_ne!(materials[1], materials[3]);
        assert_eq!(e.model_materials(m).unwrap().len(), 3);
        assert_eq!(e.model_material_names(m).unwrap(), vec!["shared"; 3]);
        // The existing OPAQUE material policy forces alpha to one, independently of tint.
        assert_eq!(
            e.material_values(materials[0], "baseColor").unwrap(),
            vec![0.5, 0., 0., 1.]
        );
        assert_eq!(
            e.material_values(materials[1], "baseColor").unwrap(),
            vec![0., 0.25, 0., 1.]
        );
        assert_eq!(
            e.material_values(materials[3], "baseColor").unwrap(),
            vec![0.5, 0.25, 0.75, 1.]
        );
        assert!(
            !e.model_warnings(m)
                .unwrap()
                .iter()
                .any(|w| w.contains("custom instance attributes ignored"))
        );
        println!("R48_COLOR_RAW variants=3 geometry=1 red_and_white_alias=true exact_factors=true");
    }
}
