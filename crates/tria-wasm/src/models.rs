//! glTF models inside the scene of the engine: nodes, skins, morph targets and clips.
//!
//! [`Imported`] converts materials and textures, but its stage stands alone. Its parts move
//! into the one scene of the engine here, so that several models, their bones and own meshes
//! share a tree, a camera and the lights.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

use tria::Imported;
use tria::animation::{Clip, Layer, Mixer, Playback, Sample, Skin};
use tria::assets::{Animation, Asset, Limits, load_glb, load_gltf_from};
use tria::math::Mat4;
use tria::render::{Handle, Material, NodeBinding, SkinPalette, Texture};
use tria::scene::{Node, NodeId, NodeMap};
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, geometry::Geometry, nonnegative};

#[wasm_bindgen]
extern "C" {
    /// A JavaScript `Map` from URI to `Uint8Array`.
    #[wasm_bindgen(typescript_type = "Map<string, Uint8Array>")]
    pub type Files;
    #[wasm_bindgen(method)]
    fn get(this: &Files, uri: &str) -> Option<Vec<u8>>;
}

/// One loaded file.
pub(crate) struct Model {
    root: NodeId,
    /// What the file brought. It goes with the model.
    geometries: Vec<u32>,
    materials: Vec<u32>,
    textures: Vec<u32>,
    material_names: Vec<String>,
    warnings: Vec<String>,
    clips: Vec<(Animation, Option<Clip>)>,
    mixer: Mixer,
    skins: Vec<Bound>,
    morphs: Vec<Morph>,
    actions: Vec<Action>,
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
struct Action {
    clip: usize,
    /// In f64, so a page that is open for a week still moves smoothly.
    time: f64,
    speed: f32,
    playback: Playback,
    weight: f32,
    goal: f32,
    /// Change of the weight per second.
    rate: f32,
}

impl Action {
    /// Clip time, which stays small for clips that repeat.
    fn advance(&mut self, dt: f32, duration: f32) {
        self.time += f64::from(dt) * f64::from(self.speed);
        let duration = f64::from(duration);
        if duration > 0.0 {
            self.time = match self.playback {
                Playback::Once => self.time.clamp(0.0, duration),
                Playback::Repeat => self.time.rem_euclid(duration),
                Playback::PingPong => self.time.rem_euclid(2.0 * duration),
            };
        }
        let step = self.rate * dt;
        self.weight = if self.weight < self.goal {
            (self.weight + step).min(self.goal)
        } else {
            (self.weight - step).max(self.goal)
        };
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

impl TriaEngine {
    /// Moves an asset into the scene below a new node and returns the id of the model.
    fn add_asset(&mut self, asset: &Asset, name: &str, lights: bool) -> Result<u32> {
        let imported = Imported::from_asset(asset)?;
        let root = self.insert_node(Node::new(name), None, None)?;
        let mut added = Added::default();
        match self.adopt(asset, &imported, root, lights, &mut added) {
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
        }

        let mut clips = Vec::with_capacity(asset.animations.len());
        for animation in &asset.animations {
            clips.push((animation.clone(), animation.clip_for_nodes(&nodes)?));
        }
        let bound: Vec<&Clip> = clips.iter().filter_map(|(_, clip)| clip.as_ref()).collect();
        let mixer = Mixer::new(&self.stage.scene, &bound)?;
        if lights {
            self.adopt_lights(asset, imported, &nodes)?;
        }
        Ok(Model {
            root,
            geometries: std::mem::take(&mut added.geometries),
            materials: std::mem::take(&mut added.materials),
            textures: std::mem::take(&mut added.textures),
            material_names,
            warnings: imported.warnings.clone(),
            clips,
            mixer,
            skins,
            morphs,
            actions: Vec::new(),
        })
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
                self.free(&Added {
                    geometries: model.geometries,
                    materials: model.materials,
                    textures: model.textures,
                    palettes: Vec::new(),
                });
                continue;
            }
            model.morphs.retain(|morph| !gone.contains(&morph.node));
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
    pub(crate) fn play_models(&mut self, dt: f32) -> Result<bool> {
        let mut moving = false;
        let ids: Vec<u32> = self.models.iter().map(|(id, _)| id).collect();
        for id in ids {
            let model = self.models.get_mut(id)?;
            if model.actions.is_empty() {
                continue;
            }
            for action in &mut model.actions {
                let duration = model.clips[action.clip].0.duration;
                action.advance(dt, duration);
                moving |= action.moves(duration);
            }
            model.actions.retain(|a| a.weight > 0.0 || a.goal > 0.0);
            self.pose_model(id)?;
        }
        Ok(moving)
    }

    /// Writes the blend of all actions to the nodes of a model, or its rest pose.
    fn pose_model(&mut self, id: u32) -> Result<()> {
        let model = self.models.get(id)?;
        let layers: Vec<Layer<'_>> = model
            .actions
            .iter()
            .filter_map(|action| {
                Some(Layer {
                    clip: model.clips[action.clip].1.as_ref()?,
                    time: action.time as f32,
                    playback: action.playback,
                    weight: action.weight,
                })
            })
            .collect();
        for (node, _, sample) in model.mixer.sample(&layers)?.channels() {
            // The page may have removed a part of the model.
            let Some(mut node) = self.stage.scene.node_mut(node) else {
                continue;
            };
            match sample {
                Sample::Translation(v) => node.transform_mut().set_translation(v),
                Sample::Rotation(q) => node.transform_mut().set_rotation(q),
                Sample::Scale(v) => node.transform_mut().set_scale(v),
            }
        }
        let total: f32 = model.actions.iter().map(|a| a.weight).sum();
        for morph in &model.morphs {
            let left = (1.0 - total).max(0.0);
            let mut blend: Vec<f32> = morph.rest.iter().map(|w| w * left).collect();
            for action in &model.actions {
                let animation = &model.clips[action.clip].0;
                let time = action
                    .playback
                    .sample_time(action.time as f32, animation.duration)?;
                let sampled = animation.weights(morph.source, time)?;
                let weights = sampled.as_ref().unwrap_or(&morph.rest);
                for (sum, weight) in blend.iter_mut().zip(weights) {
                    *sum += weight * action.weight;
                }
            }
            for weight in &mut blend {
                *weight /= total.max(1.0);
            }
            self.stage.set_node_morph_weights(morph.node, blend);
        }
        Ok(())
    }

    /// Computes the joint matrices of all skins from the nodes as they are now.
    pub(crate) fn pose_models(&mut self) -> Result<()> {
        if self.models.iter().all(|(_, model)| model.skins.is_empty()) {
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
        Ok(())
    }

    fn clip_index(&self, id: u32, clip: u32) -> Result<usize> {
        let count = self.models.get(id)?.clips.len();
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
        let asset = load_glb(bytes)?;
        self.add_asset(&asset, name, lights)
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

    pub(crate) fn gltf_from(
        &mut self,
        json: &str,
        name: &str,
        lights: bool,
        mut resolve: impl FnMut(&str) -> Option<Vec<u8>>,
    ) -> Result<u32> {
        let find = |uri: &str| resolve(uri).map(Into::into);
        let asset = load_gltf_from(json.as_bytes(), Limits::default(), find)?;
        self.add_asset(&asset, name, lights)
    }

    /// Node that holds everything of a model.
    pub fn model_root(&self, id: u32) -> Result<u32> {
        let root = self.models.get(id)?.root;
        Ok(*self.node_numbers.get(&root).ok_or("missing node")?)
    }

    /// Clip names in the order of the file.
    pub fn model_clips(&self, id: u32) -> Result<Vec<String>> {
        let clips = &self.models.get(id)?.clips;
        Ok(clips.iter().map(|(clip, _)| clip.name.clone()).collect())
    }

    /// Clip lengths in seconds in the order of the file.
    pub fn model_durations(&self, id: u32) -> Result<Vec<f32>> {
        let clips = &self.models.get(id)?.clips;
        Ok(clips.iter().map(|(clip, _)| clip.duration).collect())
    }

    /// Material ids of a model, in the order of `model_material_names`.
    pub fn model_materials(&self, id: u32) -> Result<Vec<u32>> {
        Ok(self.models.get(id)?.materials.clone())
    }

    /// Material names of the file.
    pub fn model_material_names(&self, id: u32) -> Result<Vec<String>> {
        Ok(self.models.get(id)?.material_names.clone())
    }

    /// What the file asked for and the engine left out.
    pub fn model_warnings(&self, id: u32) -> Result<Vec<String>> {
        Ok(self.models.get(id)?.warnings.clone())
    }

    /// Starts a clip and fades all others out over `fade` seconds. A clip that already plays
    /// takes the new settings.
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
        let clip = self.clip_index(id, clip)?;
        let playback = playback(mode)?;
        crate::finite("speed", &[speed])?;
        crate::finite("time", &[start])?;
        nonnegative("fade", &[fade])?;
        let model = self.models.get_mut(id)?;
        let rate = if fade > 0.0 { 1.0 / fade } else { f32::MAX };
        let mut weight = if fade > 0.0 { 0.0 } else { 1.0 };
        model.actions.retain_mut(|action| {
            if action.clip == clip {
                weight = action.weight.max(weight);
                return false;
            }
            (action.goal, action.rate) = (0.0, rate);
            fade > 0.0
        });
        model.actions.push(Action {
            clip,
            time: f64::from(start),
            speed,
            playback,
            weight,
            goal: 1.0,
            rate,
        });
        self.pose_model(id)
    }

    /// Stops all clips. The model returns to the pose of the file over `fade` seconds.
    pub fn stop_clips(&mut self, id: u32, fade: f32) -> Result<()> {
        nonnegative("fade", &[fade])?;
        let model = self.models.get_mut(id)?;
        if model.actions.is_empty() {
            return Ok(());
        }
        if fade > 0.0 {
            for action in &mut model.actions {
                (action.goal, action.rate) = (0.0, 1.0 / fade);
            }
        } else {
            model.actions.clear();
        }
        self.pose_model(id)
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
        let model = self.models.get_mut(id)?;
        let Some(action) = model.actions.last_mut().filter(|a| a.goal > 0.0) else {
            return Err(Failure("no clip plays, call play() first".into()));
        };
        (action.time, action.speed) = (time, speed);
        self.pose_model(id)
    }
}
