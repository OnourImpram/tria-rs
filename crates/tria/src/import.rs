use crate::assets::Material as SourceMaterial;
use crate::{
    assets::{
        AlphaMode, Asset, AssetError, GltfCopyList, GltfTextureFilter, ParsedGltf,
        PunctualLightKind, UvTransform, WrapMode,
    },
    prelude::*,
    render::{InstanceSet, TextureTransform},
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

fn wrap_mode(w: WrapMode) -> AddressMode {
    match w {
        WrapMode::Repeat => AddressMode::Repeat,
        WrapMode::MirroredRepeat => AddressMode::MirrorRepeat,
        WrapMode::ClampToEdge => AddressMode::ClampToEdge,
    }
}

fn uv_transform(uv: UvTransform) -> TextureTransform {
    TextureTransform {
        offset: uv.offset,
        scale: uv.scale,
        rotation: uv.rotation,
    }
}

// One material may occur on primitives with different texture coordinates. Dropping
// a map or selecting the complementary stream is a property of the (primitive,
// material) pair, not of the source material.
#[derive(Clone, Copy, Debug, Default, Hash, PartialEq, Eq)]
struct DroppedMaps {
    normal: bool,
    occlusion: bool,
    metallic_roughness: bool,
    emissive: bool,
    secondary_normal: bool,
    secondary_occlusion: bool,
    secondary_metallic_roughness: bool,
    secondary_emissive: bool,
}

impl DroppedMaps {
    fn for_primitive(m: &SourceMaterial, p: &crate::assets::Primitive) -> Self {
        let main = m.uv_set();
        let incompatible = |map: Option<usize>, uv: UvTransform| {
            map.is_some()
                && uv.set != main
                && !matches!((p.uv_sets.get(&main), p.uv_sets.get(&uv.set)),
                    (Some(a), Some(b)) if a == b)
        };
        let normal = incompatible(m.normal_texture, m.uv.normal);
        let occlusion = incompatible(m.occlusion_texture, m.uv.occlusion);
        let metallic_roughness =
            incompatible(m.metallic_roughness_texture, m.uv.metallic_roughness);
        let emissive = incompatible(m.emissive_texture, m.uv.emissive);
        // A public Asset may be edited independently of its decoded metadata.
        // Admit only an aligned, real complementary 0/1 stream; keep the old
        // warning/omission policy for missing, higher, or mismatched streams.
        let aligned = (normal || occlusion || metallic_roughness || emissive)
            && main <= 1
            && p.mesh.topology() == Topology::TriangleList
            && p.mesh.source_uv0().is_some() == (main == 1)
            && p.uv_sets.get(&main).is_some_and(|uv| {
                uv.len() == p.mesh.vertices().len()
                    && uv.iter().zip(p.mesh.vertices()).all(|(u, v)| *u == v.uv)
            })
            && matches!(
                (p.uv_sets.get(&(1 - main)), p.mesh.secondary_sampling_uv()),
                (Some(authored), Some(stream)) if authored.as_slice() == stream
            );
        let secondary_normal = aligned && normal && m.uv.normal.set == 1 - main;
        let secondary_occlusion = aligned && occlusion && m.uv.occlusion.set == 1 - main;
        let secondary_metallic_roughness =
            aligned && metallic_roughness && m.uv.metallic_roughness.set == 1 - main;
        let secondary_emissive = aligned && emissive && m.uv.emissive.set == 1 - main;
        Self {
            normal: normal && !secondary_normal,
            occlusion: occlusion && !secondary_occlusion,
            metallic_roughness: metallic_roughness && !secondary_metallic_roughness,
            emissive: emissive && !secondary_emissive,
            secondary_normal,
            secondary_occlusion,
            secondary_metallic_roughness,
            secondary_emissive,
        }
    }

    fn any_omitted(self) -> bool {
        self.normal || self.occlusion || self.metallic_roughness || self.emissive
    }

    /// Report once per source material/map variant, never once per instance tint.
    fn apply(
        self,
        m: &mut SourceMaterial,
        index: usize,
        mesh: usize,
        primitive: usize,
        report: bool,
        warnings: &mut Vec<String>,
    ) {
        let main = m.uv_set();
        for (drop, map, uv, name) in [
            (self.normal, &mut m.normal_texture, m.uv.normal, "normal"),
            (
                self.occlusion,
                &mut m.occlusion_texture,
                m.uv.occlusion,
                "occlusion",
            ),
            (
                self.metallic_roughness,
                &mut m.metallic_roughness_texture,
                m.uv.metallic_roughness,
                "metallic-roughness",
            ),
            (
                self.emissive,
                &mut m.emissive_texture,
                m.uv.emissive,
                "emissive",
            ),
        ] {
            if drop {
                *map = None;
                if report {
                    warnings.push(format!(
                        "material {index} ({:?}), variant first used on mesh {mesh} primitive {primitive}: \
                         the {name} texture is ignored; its UV set {} cannot be read as set {main}",
                        m.name, uv.set
                    ));
                }
            }
        }
        if self.metallic_roughness {
            m.metallic = 0.0;
        }
        if self.emissive {
            m.emissive = [0.0; 3];
        }
    }
}

/// Default conservative logical RGBA8 texture budget for [`Imported::from_asset`] (`512 MiB`).
/// Distinct sampling views count against this budget even when they share CPU texels.
///
/// Accommodates full 5-map PBR assets such as `dungeon_warkarma.glb` (25x 2048x2048 = 400 MiB)
/// while still rejecting hostile oversized texture sets.
pub const DEFAULT_MAX_STAGE_TEXTURE_BYTES: usize = 512 << 20;

type TextureCacheKey = (
    usize,
    WrapMode,
    WrapMode,
    ColorSpace,
    bool,
    TextureFilter,
    bool, // explicit level-zero linear
    bool, // complementary UV
);

struct TextureDecoder<'a, 'b> {
    asset: &'a Asset,
    texture_sampling: Option<&'a ParsedGltf>,
    textures: HashMap<TextureCacheKey, Arc<Texture>>,
    // Base RGBA storage is separate from each texture view's wrapping,
    // filter, color-space/UV metadata and resource handle. Opacity may change bytes.
    decoded: HashMap<(usize, bool), Texture>,
    stage: &'b mut Stage,
    bytes: usize,
    max_bytes: usize,
    limits: crate::assets::Limits,
}

impl TextureDecoder<'_, '_> {
    fn decode_slot(
        &mut self,
        slot: Option<usize>,
        color_space: ColorSpace,
        force_opaque: bool,
        secondary_uv: bool,
    ) -> Result<Option<Arc<Texture>>, ImportError> {
        let Some(t) = slot else {
            return Ok(None);
        };
        let sampler = self
            .asset
            .textures
            .get(t)
            .copied()
            .ok_or(AssetError::Invalid("texture index"))?;
        let filter = match self
            .texture_sampling
            .and_then(|p| p.texture_filters().get(t))
        {
            Some(GltfTextureFilter::Nearest) => TextureFilter::Nearest,
            _ => TextureFilter::Linear,
        };
        let linear_level_zero = self
            .texture_sampling
            .and_then(|p| p.texture_linear_level_zero().get(t))
            .copied()
            .unwrap_or(false);
        let key = (
            sampler.image,
            sampler.wrap_s,
            sampler.wrap_t,
            color_space,
            force_opaque,
            filter,
            linear_level_zero,
            secondary_uv,
        );
        if let Some(texture) = self.textures.get(&key) {
            return Ok(Some(texture.clone()));
        }
        let base = self.decode_base(t, sampler.image, force_opaque)?;
        // Preserve the logical per-view budget: backends may still allocate
        // separate GPU resources, and per-view sampling metadata is independent.
        self.bytes = self.view_total(base.rgba().len())?;
        let tex = Arc::new(
            base.with_address_modes(wrap_mode(sampler.wrap_s), wrap_mode(sampler.wrap_t))
                .with_color_space(color_space)
                .with_filter(filter)
                .with_linear_level_zero(linear_level_zero)
                .with_secondary_uv(secondary_uv),
        );
        self.stage.textures.share(tex.clone());
        self.textures.insert(key, tex.clone());
        Ok(Some(tex))
    }

    fn view_total(&self, len: usize) -> Result<usize, ImportError> {
        self.bytes
            .checked_add(len)
            .filter(|n| *n <= self.max_bytes)
            .ok_or_else(|| AssetError::Limit("decoded stage textures").into())
    }

    /// Decode once for a source image and byte-changing alpha policy. A raw
    /// cached image can derive an opaque view without another decode. An opaque
    /// version cannot restore discarded alpha; if raw was not cached it must
    /// be decoded on demand. This avoids retaining unused extra source copies.
    fn decode_base(
        &mut self,
        texture: usize,
        image: usize,
        force_opaque: bool,
    ) -> Result<Texture, ImportError> {
        if let Some(base) = self.decoded.get(&(image, force_opaque)) {
            return Ok(base.clone());
        }
        if force_opaque && let Some(raw) = self.decoded.get(&(image, false)) {
            self.view_total(raw.rgba().len())?;
            let base = if raw.rgba()[3..].iter().step_by(4).all(|&a| a == 255) {
                raw.clone()
            } else {
                let mut pixels = raw.rgba().to_vec();
                for alpha in pixels[3..].iter_mut().step_by(4) {
                    *alpha = 255;
                }
                Texture::new(raw.width(), raw.height(), pixels)?
            };
            self.decoded.insert((image, true), base.clone());
            return Ok(base);
        }

        // The explicit import limits also govern each decoded texture. The
        // parser's encoded-byte accounting alone cannot bound decoded pixels.
        let mut data = self
            .asset
            .decode_texture_with_limits(texture, self.limits)?;
        self.view_total(data.pixels.len())?;
        let mut already_opaque = force_opaque;
        if force_opaque {
            for alpha in data.pixels[3..].iter_mut().step_by(4) {
                already_opaque &= *alpha == 255;
                *alpha = 255;
            }
        }
        let base = Texture::new(data.width, data.height, data.pixels)?;
        self.decoded.insert((image, force_opaque), base.clone());
        if already_opaque {
            // A fully opaque source did not need alpha modification, so it can
            // also satisfy later alpha-preserving requests with the same pixels.
            self.decoded.insert((image, false), base.clone());
        }
        Ok(base)
    }
}

impl Imported {
    /// Load a standalone binary glTF document with embedded resources.
    pub fn glb(bytes: &[u8]) -> Result<Self, ImportError> {
        Self::glb_with_limits(
            bytes,
            crate::assets::Limits::default(),
            DEFAULT_MAX_STAGE_TEXTURE_BYTES,
        )
    }
    /// Load a standalone binary glTF document with explicit import limits and decoded texture budget.
    /// Image dimension and pixel limits apply to each decoded stage texture; the separate
    /// conservative byte budget counts distinct RGBA8 sampling views in aggregate.
    pub fn glb_with_limits(
        bytes: &[u8],
        limits: crate::assets::Limits,
        max_stage_texture_bytes: usize,
    ) -> Result<Self, ImportError> {
        if !bytes.starts_with(b"glTF") {
            return Err(AssetError::Invalid("GLB magic").into());
        }
        let parsed = crate::assets::load_gltf_with_sampler_filters(bytes, limits, |_| None)?;
        Self::from_parsed_gltf_with_limits(&parsed, limits, max_stage_texture_bytes)
    }
    /// Load a JSON glTF document (`.gltf`).
    ///
    /// `data:` URIs are decoded here. For every other buffer and image, `resolve` gets the URI
    /// as the file spells it and returns the bytes, or `None` when the file may not have them.
    /// Nothing is read from disk or the network, so a URI is only as safe as what `resolve`
    /// does with it. A file from a stranger can name any path.
    ///
    /// ```
    /// use tria::{ImportError, Imported, assets::AssetError};
    /// let model = r#"{"asset": {"version": "2.0"}, "scenes": [{}],
    ///     "buffers": [{"uri": "shape.bin", "byteLength": 4}]}"#;
    /// assert!(Imported::gltf(model, |uri| (uri == "shape.bin").then(|| vec![0; 4])).is_ok());
    /// let missing = Imported::gltf(model, |_| None).err().unwrap();
    /// assert_eq!(missing.to_string(), "asset: missing resource \"shape.bin\"");
    /// ```
    pub fn gltf(
        json: &str,
        resolve: impl FnMut(&str) -> Option<Vec<u8>>,
    ) -> Result<Self, ImportError> {
        let limits = crate::assets::Limits::default();
        Self::gltf_with_limits(json, limits, DEFAULT_MAX_STAGE_TEXTURE_BYTES, resolve)
    }
    /// Load a JSON glTF document with explicit import limits and decoded texture budget.
    /// Image dimension and pixel limits apply to each decoded stage texture; the separate
    /// conservative byte budget counts distinct RGBA8 sampling views in aggregate.
    pub fn gltf_with_limits(
        json: &str,
        limits: crate::assets::Limits,
        max_stage_texture_bytes: usize,
        mut resolve: impl FnMut(&str) -> Option<Vec<u8>>,
    ) -> Result<Self, ImportError> {
        let find = |uri: &str| resolve(uri).map(Into::into);
        let parsed = crate::assets::load_gltf_with_sampler_filters(json.as_bytes(), limits, find)?;
        Self::from_parsed_gltf_with_limits(&parsed, limits, max_stage_texture_bytes)
    }
    /// Load Wavefront geometry from memory.
    pub fn obj(source: &str) -> Result<Self, ImportError> {
        Self::from_asset(&crate::assets::load_obj(source)?)
    }
    /// Instantiate a parsed asset. Static primitives share geometry. Animated shapes have per-instance destinations.
    /// Counts distinct image/wrap/color/alpha/UV sampling views against `DEFAULT_MAX_STAGE_TEXTURE_BYTES`
    /// (512 MiB); immutable decoded CPU pixels can be shared across these views.
    /// A wrapping-only asset uses the native default filter. Use [`Self::from_parsed_gltf`]
    /// to retain the supported glTF filter interpretation.
    pub fn from_asset(asset: &Asset) -> Result<Self, ImportError> {
        Self::from_asset_with_texture_budget(asset, DEFAULT_MAX_STAGE_TEXTURE_BYTES)
    }
    /// Instantiate a parsed asset with an explicit conservative logical RGBA8 texture-view budget in bytes.
    pub fn from_asset_with_texture_budget(
        asset: &Asset,
        max_stage_texture_bytes: usize,
    ) -> Result<Self, ImportError> {
        Self::from_asset_with_limits(
            asset,
            crate::assets::Limits::default(),
            max_stage_texture_bytes,
            None,
            HashMap::new(),
        )
    }

    /// Instantiate filter-aware glTF data parsed by
    /// [`crate::assets::load_gltf_with_sampler_filters`]. With the default
    /// stage budget, distinct filters count as independent logical views, even
    /// when their immutable decoded image bytes are shared.
    pub fn from_parsed_gltf(parsed: &ParsedGltf) -> Result<Self, ImportError> {
        Self::from_parsed_gltf_with_limits(
            parsed,
            crate::assets::Limits::default(),
            DEFAULT_MAX_STAGE_TEXTURE_BYTES,
        )
    }

    /// Like [`Self::from_parsed_gltf`], with images that somebody has decoded before, by their
    /// index in the file. A browser does that beside the program. All other images are decoded
    /// here. The pixels have to be those that [`crate::assets::decode_image`] gives.
    pub fn from_parsed_gltf_with_images(
        parsed: &ParsedGltf,
        images: impl IntoIterator<Item = (usize, crate::assets::RgbaImage)>,
    ) -> Result<Self, ImportError> {
        let limits = crate::assets::Limits::default();
        let mut decoded = HashMap::new();
        for (index, image) in images {
            if index >= parsed.asset().images.len() {
                return Err(AssetError::Invalid("image index").into());
            }
            let pixels = (image.width as usize).checked_mul(image.height as usize);
            if image.width.max(image.height) > limits.max_image_dimension
                || pixels.is_none_or(|n| n > limits.max_image_pixels)
            {
                return Err(AssetError::Limit("image pixels").into());
            }
            let texture = Texture::new(image.width, image.height, image.pixels)?;
            decoded.insert((index, false), texture);
        }
        Self::from_asset_with_limits(
            parsed.asset(),
            limits,
            DEFAULT_MAX_STAGE_TEXTURE_BYTES,
            Some(parsed),
            decoded,
        )
    }

    fn from_parsed_gltf_with_limits(
        parsed: &ParsedGltf,
        limits: crate::assets::Limits,
        max_stage_texture_bytes: usize,
    ) -> Result<Self, ImportError> {
        Self::from_asset_with_limits(
            parsed.asset(),
            limits,
            max_stage_texture_bytes,
            Some(parsed),
            HashMap::new(),
        )
    }

    fn from_asset_with_limits(
        asset: &Asset,
        limits: crate::assets::Limits,
        max_stage_texture_bytes: usize,
        texture_sampling: Option<&ParsedGltf>,
        decoded: HashMap<(usize, bool), Texture>,
    ) -> Result<Self, ImportError> {
        let instance = asset.instantiate()?;
        let mut stage = Stage::new(instance.scene);
        let mut warnings = asset.warnings.clone();
        let mut materials = HashMap::new();
        // A new instance tint must not multiply the existing omitted-map warnings.
        let mut reported_variants = std::collections::HashSet::new();
        // Compare UV streams only once for a source primitive, including instanced meshes.
        let mut masks_by_primitive = HashMap::new();
        let mut tex_decoder = TextureDecoder {
            asset,
            texture_sampling,
            textures: HashMap::new(),
            decoded,
            stage: &mut stage,
            bytes: 0,
            max_bytes: max_stage_texture_bytes,
            limits,
        };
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

        // Import `KHR_lights_punctual` lights onto `stage.lights` using world transforms.
        if !asset.lights.is_empty() {
            let world_nodes = tex_decoder
                .stage
                .scene
                .world_nodes()
                .map_err(crate::animation::AnimationError::Scene)?;
            let world_map: HashMap<NodeId, Mat4> =
                world_nodes.into_iter().map(|n| (n.id, n.world)).collect();
            let mut has_sun = false;
            for (src_idx, src_node) in asset.nodes.iter().enumerate() {
                let (Some(light_idx), Some(node_id)) = (
                    src_node.light,
                    instance.nodes.get(src_idx).copied().flatten(),
                ) else {
                    continue;
                };
                let Some(light) = asset.lights.get(light_idx) else {
                    continue;
                };
                let Some(world) = world_map.get(&node_id).copied() else {
                    continue;
                };
                let position = world.transform_point(Vec3::ZERO).unwrap_or(Vec3::ZERO);
                // Per KHR_lights_punctual spec, lights emit along local -Z.
                let forward = world
                    .transform_vector(-Vec3::Z)
                    .try_normalize()
                    .unwrap_or(-Vec3::Z);
                match light.kind {
                    // The first one can cast shadows, so it takes the place of the sun.
                    PunctualLightKind::Directional if has_sun => {
                        tex_decoder
                            .stage
                            .lights
                            .directionals
                            .push(DirectionalLight {
                                direction: -forward,
                                color: light.color,
                                intensity: light.intensity,
                            });
                    }
                    PunctualLightKind::Directional => {
                        has_sun = true;
                        tex_decoder.stage.lights.sun = Some(Sun {
                            direction: -forward,
                            color: light.color.map(|c| c * light.intensity),
                        });
                    }
                    PunctualLightKind::Point => {
                        tex_decoder.stage.lights.points.push(PointLight {
                            position,
                            color: light.color,
                            intensity: light.intensity,
                            range: light.range.unwrap_or(100.0),
                        });
                    }
                    PunctualLightKind::Spot => {
                        tex_decoder.stage.lights.spots.push(SpotLight {
                            position,
                            direction: forward,
                            color: light.color,
                            intensity: light.intensity,
                            range: light.range.unwrap_or(100.0),
                            inner_angle: light.inner_cone_angle,
                            outer_angle: light.outer_cone_angle,
                        });
                    }
                }
            }
        }

        let mut originals = HashMap::new();
        let mut skins = HashMap::new();
        let mut vertices = 0usize;
        let mut bindings = 0usize;
        let copy_lists = texture_sampling.map_or(&[][..], ParsedGltf::copy_lists);
        for (node, idx) in instance.bindings {
            let mesh = asset
                .meshes
                .get(idx)
                .ok_or(AssetError::Invalid("missing mesh"))?;
            let source = lookup[&node];
            let src = &asset.nodes[source];
            let tint = texture_sampling
                .and_then(|parsed| parsed.instance_color(source))
                .unwrap_or([1.; 3]);
            let tint_key = tint.map(f32::to_bits);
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
            let list = copy_lists.binary_search_by_key(&source, GltfCopyList::node);
            let list = list.ok().map(|at| &copy_lists[at]);
            // A list of copies is as much to draw as a node for each.
            let copies = list.map_or(1, |list| list.transforms().len() / 10);
            for (primitive, p) in mesh.primitives.iter().enumerate() {
                bindings = bindings.saturating_add(copies);
                if bindings > 500_000 {
                    return Err(AssetError::Limit("primitive instances").into());
                }
                let dropped = if let Some(i) = p.material {
                    let source_material = asset
                        .materials
                        .get(i)
                        .ok_or(AssetError::Invalid("missing material"))?;
                    *masks_by_primitive
                        .entry((idx, primitive))
                        .or_insert_with(|| DroppedMaps::for_primitive(source_material, p))
                } else {
                    DroppedMaps::default()
                };
                let source_variant = (p.material, dropped);
                // Distinct tints can share geometry and all texture sampling
                // views. Variant creation is bounded by the same primitive
                // instance limit checked above; identity-white shares the
                // ordinary material variant.
                let variant = (source_variant, tint_key);
                let material = if let Some(key) = materials.get(&variant) {
                    *key
                } else {
                    let mut material = Material::default();
                    if let Some(i) = p.material {
                        let mut m = asset.materials[i].clone();
                        let report =
                            !dropped.any_omitted() || reported_variants.insert(source_variant);
                        dropped.apply(&mut m, i, idx, primitive, report, &mut warnings);
                        let ext = &m.pbr_extensions;
                        material.base_color = m.base_color;
                        material.metallic = m.metallic;
                        material.roughness = m.roughness;
                        material.emissive = m.emissive;
                        material.emissive_strength = ext.emissive_strength;
                        material.normal_scale = m.normal_scale;
                        material.occlusion_strength = m.occlusion_strength;
                        material.clearcoat = ext.clearcoat_factor;
                        material.clearcoat_roughness = ext.clearcoat_roughness_factor;
                        material.sheen_color = ext.sheen_color_factor;
                        material.sheen_roughness = ext.sheen_roughness_factor;
                        material.ior = ext.ior;
                        material.iridescence = ext.iridescence_factor;
                        material.iridescence_ior = ext.iridescence_ior;
                        material.iridescence_thickness = ext.iridescence_thickness_max;
                        material.transmission = ext.transmission_factor;
                        material.thickness = ext.thickness_factor;
                        material.attenuation_color = ext.attenuation_color;
                        material.attenuation_distance = ext.attenuation_distance.unwrap_or(0.0);
                        material.specular = ext.specular_factor;
                        material.specular_color = ext.specular_color_factor;
                        material.anisotropy = ext.anisotropy_strength;
                        material.anisotropy_rotation = ext.anisotropy_rotation;
                        material.double_sided = m.double_sided;
                        material.unlit = m.unlit;
                        material.shading_model = if m.unlit {
                            ShadingModel::Unlit
                        } else if ext.has_physical_features() {
                            ShadingModel::Physical
                        } else {
                            ShadingModel::Standard
                        };
                        match m.alpha_mode {
                            AlphaMode::Opaque => material.base_color[3] = 1.,
                            AlphaMode::Blend => material.blend = true,
                            AlphaMode::Mask => material.alpha_cutoff = Some(m.alpha_cutoff),
                        }
                        material.base_color_uv = uv_transform(m.uv.base_color);
                        material.normal_uv = uv_transform(m.uv.normal);
                        material.metallic_roughness_uv = uv_transform(m.uv.metallic_roughness);
                        material.occlusion_uv = uv_transform(m.uv.occlusion);
                        material.emissive_uv = uv_transform(m.uv.emissive);

                        let force_opaque = m.alpha_mode == AlphaMode::Opaque;
                        material.texture = tex_decoder.decode_slot(
                            m.base_color_texture,
                            ColorSpace::Srgb,
                            force_opaque,
                            false,
                        )?;
                        material.normal_texture = tex_decoder.decode_slot(
                            m.normal_texture,
                            ColorSpace::Linear,
                            false,
                            dropped.secondary_normal,
                        )?;
                        material.metallic_roughness_texture = tex_decoder.decode_slot(
                            m.metallic_roughness_texture,
                            ColorSpace::Linear,
                            false,
                            dropped.secondary_metallic_roughness,
                        )?;
                        material.occlusion_texture = tex_decoder.decode_slot(
                            m.occlusion_texture,
                            ColorSpace::Linear,
                            false,
                            dropped.secondary_occlusion,
                        )?;
                        material.emissive_texture = tex_decoder.decode_slot(
                            m.emissive_texture,
                            ColorSpace::Srgb,
                            false,
                            dropped.secondary_emissive,
                        )?;
                    }
                    // The instance convention modifies only linear RGB, not
                    // alpha, other PBR factors, geometry or texture metadata.
                    for (channel, tint) in material.base_color[..3].iter_mut().zip(tint) {
                        *channel *= tint;
                    }
                    material.validate()?;
                    let key = tex_decoder.stage.materials.insert(material);
                    materials.insert(variant, key);
                    key
                };
                let handle = if skin.is_some() || !p.morph_targets.is_empty() {
                    vertices = vertices.saturating_add(p.mesh.vertices().len());
                    if vertices > 2_000_000 {
                        return Err(AssetError::Limit("deformed vertices").into());
                    }
                    let original = originals
                        .entry((idx, primitive))
                        .or_insert_with(|| Arc::new(p.clone()));
                    let handle = tex_decoder.stage.meshes.insert(p.mesh.clone());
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
                        .or_insert_with(|| tex_decoder.stage.meshes.insert(p.mesh.clone()))
                };
                tex_decoder.stage.attach(node, handle, material)?;
            }
            if let Some(list) = list {
                let set = InstanceSet::from_transforms(list.transforms())
                    .and_then(|mut set| set.set_colors(list.colors()).map(|()| set))
                    .map_err(|_| AssetError::Invalid("instance transform"))?;
                tex_decoder.stage.set_node_instances(node, Some(set))?;
            }
        }
        drop(tex_decoder);
        motion.refresh(&mut stage)?;
        Ok(Self {
            motion,
            stage,
            nodes: instance.nodes,
            warnings,
        })
    }
}
