use crate::{
    assets::{AlphaMode, Asset, AssetError},
    prelude::*,
};
use std::{collections::HashMap, sync::Arc};

/// Asset errors are kept distinct from invalid render inputs.
#[derive(Debug)]
pub enum ImportError {
    /// A pose or vertex deformation was invalid.
    Animation(crate::animation::AnimationError),
    /// Parser or decoder rejected the asset.
    Asset(AssetError),
    /// The scene cannot be rendered.
    Render(FrameError),
}
impl From<crate::animation::AnimationError> for ImportError {
    fn from(e: crate::animation::AnimationError) -> Self {
        Self::Animation(e)
    }
}
impl From<AssetError> for ImportError {
    fn from(e: AssetError) -> Self {
        Self::Asset(e)
    }
}
impl From<FrameError> for ImportError {
    fn from(e: FrameError) -> Self {
        Self::Render(e)
    }
}
impl std::fmt::Display for ImportError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Animation(e) => write!(f, "animation: {e}"),
            Self::Asset(e) => write!(f, "asset: {e}"),
            Self::Render(e) => write!(f, "render: {e}"),
        }
    }
}
impl std::error::Error for ImportError {}
/// Scene and rendering resources for a selected asset scene.
pub struct Imported {
    /// Ready to extract, animate and render.
    pub stage: Stage,
    /// Source node index to live ID. Excluded nodes have no ID.
    pub nodes: Vec<Option<NodeId>>,
    /// Local TRS tracks, morph and skin bindings.
    pub motion: Motion,
    /// Unsupported render features encountered during import.
    pub warnings: Vec<String>,
}
impl Imported {
    /// Load a standalone binary glTF document with embedded resources.
    pub fn glb(bytes: &[u8]) -> Result<Self, ImportError> {
        Self::from_asset(&crate::assets::load_glb(bytes)?)
    }
    /// Load Wavefront geometry from memory.
    pub fn obj(source: &str) -> Result<Self, ImportError> {
        Self::from_asset(&crate::assets::load_obj(source)?)
    }
    /// Instantiate a parsed asset. Static primitives share geometry. Animated shapes have per-instance destinations.
    /// Limits total decoded image memory to 256 MiB, including repeated texture indices.
    pub fn from_asset(asset: &Asset) -> Result<Self, ImportError> {
        let instance = asset.instantiate()?;
        let mut stage = Stage::new(instance.scene);
        let mut warnings = asset.warnings.clone();
        let mut materials = HashMap::new();
        let mut textures = HashMap::new();
        let mut geometry = HashMap::new();
        let lookup: HashMap<_, _> = instance
            .nodes
            .iter()
            .enumerate()
            .filter_map(|(i, id)| id.map(|id| (id, i)))
            .collect();
        let mut motion = Motion::default();
        let mut targets = std::collections::HashSet::new();
        for animation in &asset.animations {
            let clip = animation.clip_for_nodes(&instance.nodes)?;
            if let Some(clip) = &clip {
                for track in clip.tracks() {
                    if targets.insert(track.target()) {
                        motion.rest.push((
                            track.target(),
                            asset.nodes[lookup[&track.target()]].transform,
                        ))
                    }
                }
            }
            motion.animations.push((animation.clone(), clip));
        }
        let mut originals = HashMap::new();
        let mut skins = HashMap::new();
        let mut vertices = 0usize;
        let mut bindings = 0usize;
        let mut bytes = 0usize;
        for (node, idx) in instance.bindings {
            let mesh = asset
                .meshes
                .get(idx)
                .ok_or(AssetError::Invalid("missing mesh"))?;
            let source = lookup[&node];
            let src = &asset.nodes[source];
            let skin = if let Some(index) = src.skin {
                if let std::collections::hash_map::Entry::Vacant(e) = skins.entry(index) {
                    let s = asset
                        .skins
                        .get(index)
                        .ok_or(AssetError::Invalid("skin index"))?;
                    e.insert(Arc::new(s.bind_nodes(&instance.nodes)?));
                }
                Some(skins[&index].clone())
            } else {
                None
            };
            let weights: Arc<[f32]> = src
                .weights
                .as_ref()
                .unwrap_or(&mesh.weights)
                .as_slice()
                .into();
            for (primitive, p) in mesh.primitives.iter().enumerate() {
                bindings += 1;
                if bindings > 500_000 {
                    return Err(AssetError::Limit("primitive instances").into());
                }
                let handle = if skin.is_some() || !p.morph_targets.is_empty() {
                    vertices = vertices.saturating_add(p.mesh.vertices().len());
                    if vertices > 2_000_000 {
                        return Err(AssetError::Limit("deformed vertices").into());
                    }
                    let original = originals
                        .entry((idx, primitive))
                        .or_insert_with(|| Arc::new(p.clone()));
                    let handle = stage.meshes.insert(p.mesh.clone());
                    motion.shapes.push(crate::motion::Deform {
                        source,
                        node,
                        primitive: original.clone(),
                        weights: weights.clone(),
                        skin: skin.clone(),
                        handle,
                    });
                    handle
                } else {
                    *geometry
                        .entry((idx, primitive))
                        .or_insert_with(|| stage.meshes.insert(p.mesh.clone()))
                };
                let material = if let Some(key) = materials.get(&p.material) {
                    *key
                } else {
                    let mut material = Material::default();
                    if let Some(i) = p.material {
                        let m = asset
                            .materials
                            .get(i)
                            .ok_or(AssetError::Invalid("missing material"))?;
                        material.base_color = m.base_color;
                        material.metallic = m.metallic;
                        material.roughness = m.roughness;
                        material.emissive = m.emissive;
                        material.unlit = m.unlit;
                        match m.alpha_mode {
                            AlphaMode::Opaque => material.base_color[3] = 1.,
                            AlphaMode::Blend => material.blend = true,
                            AlphaMode::Mask => material.alpha_cutoff = Some(m.alpha_cutoff),
                        }
                        if let Some(t) = m.base_color_texture {
                            let key = (t, m.alpha_mode == AlphaMode::Opaque);
                            if let std::collections::hash_map::Entry::Vacant(e) =
                                textures.entry(key)
                            {
                                let mut image = asset.decode_texture(t)?;
                                bytes = bytes
                                    .checked_add(image.pixels.len())
                                    .filter(|n| *n <= 256 << 20)
                                    .ok_or(AssetError::Limit("decoded stage textures"))?;
                                if key.1 {
                                    for a in image.pixels[3..].iter_mut().step_by(4) {
                                        *a = 255
                                    }
                                }
                                let sampler = asset.textures[t];
                                let wrap = |w| match w {
                                    crate::assets::WrapMode::Repeat => AddressMode::Repeat,
                                    crate::assets::WrapMode::MirroredRepeat => {
                                        AddressMode::MirrorRepeat
                                    }
                                    crate::assets::WrapMode::ClampToEdge => {
                                        AddressMode::ClampToEdge
                                    }
                                };
                                let tex = Arc::new(
                                    Texture::new(image.width, image.height, image.pixels)?
                                        .with_address_modes(
                                            wrap(sampler.wrap_s),
                                            wrap(sampler.wrap_t),
                                        ),
                                );
                                stage.textures.share(tex.clone());
                                e.insert(tex);
                            }
                            material.texture = textures.get(&key).cloned();
                        }
                        if m.metallic_roughness_texture.is_some()
                            || m.normal_texture.is_some()
                            || m.occlusion_texture.is_some()
                            || m.emissive_texture.is_some()
                        {
                            warnings.push(format!("Material {i}: only the base color map and scalar factors are rendered"));
                        }
                    }
                    material.validate()?;
                    let key = stage.materials.insert(material);
                    materials.insert(p.material, key);
                    key
                };
                stage.attach(node, handle, material)?;
            }
        }
        if asset
            .meshes
            .iter()
            .flat_map(|m| &m.primitives)
            .any(|p| p.colors.is_some())
        {
            warnings.push("Vertex colors retained in the source asset only".into())
        }
        motion.refresh(&mut stage)?;
        Ok(Self {
            motion,
            stage,
            nodes: instance.nodes,
            warnings,
        })
    }
}
