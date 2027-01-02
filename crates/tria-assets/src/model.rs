use crate::{AssetError, Limits, Result};
use std::io::Cursor;
use tria_geometry::MeshData;
use tria_scene::{Node, NodeId, Scene, Transform};

/// Shared CPU-side resources and the hierarchy used to instantiate them.
#[derive(Debug, Clone, Default)]
pub struct Asset {
    /// Distinct mesh resources, possibly instantiated multiple times.
    pub meshes: Vec<Mesh>,
    /// Materials indexed by primitive.
    pub materials: Vec<Material>,
    /// Image resources in their encoded form.
    pub images: Vec<Image>,
    /// Texture bindings to images.
    pub textures: Vec<Texture>,
    /// Source node indices are stable across scene instances.
    pub nodes: Vec<AssetNode>,
    /// Scene entry points in source order.
    pub scenes: Vec<AssetScene>,
    /// Preferred scene, if specified in the source.
    pub default_scene: Option<usize>,
    /// Unbound animation channels. Bind after choosing a scene.
    pub animations: Vec<crate::Animation>,
    /// Joint references and inverse bind matrices.
    pub skins: Vec<crate::AssetSkin>,
    /// Punctual lights imported from `KHR_lights_punctual`.
    pub lights: Vec<crate::GltfPunctualLight>,
    /// Features encountered but omitted from this import.
    pub warnings: Vec<String>,
}

/// A named collection of independently materialized mesh primitives.
#[derive(Debug, Clone)]
pub struct Mesh {
    /// Source mesh, object or group name.
    pub name: String,
    /// Default weights for morph targets ordered by target index.
    pub weights: Vec<f32>,
    /// Primitives sharing this mesh's transform.
    pub primitives: Vec<Primitive>,
}

/// One draw's geometry and optional material.
#[derive(Debug, Clone)]
pub struct Primitive {
    /// Indexed triangles, lines or points with positions, normals and primary UVs.
    pub mesh: MeshData,
    /// Source material index, or the default material.
    pub material: Option<usize>,
    /// Decoded glTF UV sets aligned to the imported vertices (including any
    /// flat-normal expansion). The mesh holds the set named by [`Material::uv_set`]
    /// without applying [`Material::uv`] transforms.
    pub uv_sets: std::collections::BTreeMap<usize, Vec<[f32; 2]>>,
    /// Optional linear RGBA vertex colors aligned with [`MeshData::vertices`].
    pub colors: Option<Vec<[f32; 4]>>,
    /// First four bone influences for each vertex, if present.
    pub influences: Option<Vec<SkinWeights>>,
    /// Position/normal displacements in the same order as the mesh's default weights.
    /// Empty for a targetless (static) primitive, even when a sibling primitive
    /// has morph targets. Target names and tangent deltas are retained in
    /// [`MeshData::morph_targets`].
    pub morph_targets: Vec<MorphTarget>,
    /// Whether to regenerate triangle normals after applying morph offsets.
    pub flat_normals: bool,
}

/// Four weights and skin-local joint indices for CPU deformation.
pub use tria_animation::Influences as SkinWeights;

/// Position and normal offsets in local space.
#[derive(Debug, Clone)]
pub struct MorphTarget {
    /// Delta per vertex if the target changes positions.
    pub positions: Option<Vec<tria_math::Vec3>>,
    /// Delta per vertex if the target changes normals.
    pub normals: Option<Vec<tria_math::Vec3>>,
}

/// An authored local transform with optional geometry.
#[derive(Debug, Clone)]
pub struct AssetNode {
    /// Source node name.
    pub name: String,
    /// Local translation, rotation and scale.
    pub transform: Transform,
    /// Optional index into [`Asset::meshes`].
    pub mesh: Option<usize>,
    /// Optional index into [`Asset::lights`] (`KHR_lights_punctual`).
    pub light: Option<usize>,
    /// Optional skin index.
    pub skin: Option<usize>,
    /// Per-instance morph weights override.
    pub weights: Option<Vec<f32>>,
    /// Child node indices in traversal order.
    pub children: Vec<usize>,
}

/// A named selection of root nodes.
#[derive(Debug, Clone, Default)]
pub struct AssetScene {
    /// Source scene name.
    pub name: String,
    /// Root indices into [`Asset::nodes`].
    pub roots: Vec<usize>,
}

/// An editable scene with deterministic mappings back to shared source data.
#[derive(Debug)]
pub struct Instance {
    /// Freshly instantiated scene.
    pub scene: Scene,
    /// Source node index to scene node, absent for nodes outside this scene.
    pub nodes: Vec<Option<NodeId>>,
    /// Node and mesh index pairs in depth-first preorder.
    pub bindings: Vec<(NodeId, usize)>,
}

/// Alpha interpretation of a material.
#[derive(Debug, Copy, Clone, Default, PartialEq, Eq)]
pub enum AlphaMode {
    /// Treat every fragment as opaque.
    #[default]
    Opaque,
    /// Discard fragments below the alpha cutoff.
    Mask,
    /// Use straight alpha blending.
    Blend,
}

/// Metallic-roughness material factors and texture indices.
#[derive(Debug, Clone)]
pub struct Material {
    /// Authored name, possibly empty.
    pub name: String,
    /// Linear RGBA base-color multiplier.
    pub base_color: [f32; 4],
    /// Metallic multiplier.
    pub metallic: f32,
    /// Perceptual roughness multiplier.
    pub roughness: f32,
    /// Linear emissive multiplier.
    pub emissive: [f32; 3],
    /// How to interpret alpha.
    pub alpha_mode: AlphaMode,
    /// Coverage threshold used by masked materials.
    pub alpha_cutoff: f32,
    /// Render both sides.
    pub double_sided: bool,
    /// The source requests unlit rendering.
    pub unlit: bool,
    /// Texture coordinate selection and transform for each slot.
    pub uv: MaterialUv,
    /// sRGB base-color texture index.
    pub base_color_texture: Option<usize>,
    /// Standalone Wavefront dissolve-map texture index. Its green channel
    /// supplies linear opacity, with the UV transform of the base-color slot.
    /// A base-color texture takes precedence if both slots are authored.
    pub opacity_texture: Option<usize>,
    /// Linear green-channel roughness and blue-channel metallic texture.
    pub metallic_roughness_texture: Option<usize>,
    /// Linear normal texture index.
    pub normal_texture: Option<usize>,
    /// Linear ambient occlusion texture index.
    pub occlusion_texture: Option<usize>,
    /// sRGB emissive texture index.
    pub emissive_texture: Option<usize>,
    /// Finite signed normal map XY scale (default `1.0`). Negative reverses XY.
    pub normal_scale: f32,
    /// Ambient occlusion blend strength in `[0.0, 1.0]` (default `1.0`).
    pub occlusion_strength: f32,
    /// Typed `KHR_materials_*` physical PBR extension parameters.
    pub pbr_extensions: crate::MaterialPbrExtensions,
}

impl Default for Material {
    fn default() -> Self {
        Self {
            name: String::new(),
            base_color: [1.0; 4],
            metallic: 1.0,
            roughness: 1.0,
            emissive: [0.0; 3],
            alpha_mode: AlphaMode::Opaque,
            alpha_cutoff: 0.5,
            double_sided: false,
            unlit: false,
            uv: MaterialUv::default(),
            base_color_texture: None,
            opacity_texture: None,
            metallic_roughness_texture: None,
            normal_texture: None,
            occlusion_texture: None,
            emissive_texture: None,
            normal_scale: 1.0,
            occlusion_strength: 1.0,
            pbr_extensions: crate::MaterialPbrExtensions::default(),
        }
    }
}

impl Material {
    /// UV set that [`MeshData::vertices`] carry: the one of the base-color texture or standalone
    /// opacity map, or the first of the normal, metallic-roughness, occlusion and emissive textures.
    #[must_use]
    pub fn uv_set(&self) -> usize {
        self.primary_uv().set
    }
    /// Coordinates and transform of the slot selected by [`Self::uv_set`].
    pub(crate) fn primary_uv(&self) -> UvTransform {
        let used = [
            (
                self.base_color_texture.or(self.opacity_texture),
                self.uv.base_color,
            ),
            (self.normal_texture, self.uv.normal),
            (self.metallic_roughness_texture, self.uv.metallic_roughness),
            (self.occlusion_texture, self.uv.occlusion),
            (self.emissive_texture, self.uv.emissive),
        ];
        let first = used.into_iter().find(|(texture, _)| texture.is_some());
        first.map_or_else(UvTransform::default, |(_, uv)| uv)
    }
    /// Returns `emissive * pbr_extensions.emissive_strength` without clamping values above `1.0`.
    #[must_use]
    pub fn effective_emissive(&self) -> [f32; 3] {
        let s = self.pbr_extensions.emissive_strength;
        [
            self.emissive[0] * s,
            self.emissive[1] * s,
            self.emissive[2] * s,
        ]
    }
}

/// A texture's source image and wrapping policy.
#[derive(Debug, Clone, Copy)]
pub struct Texture {
    /// Index into [`Asset::images`].
    pub image: usize,
    /// Horizontal wrapping.
    pub wrap_s: WrapMode,
    /// Vertical wrapping.
    pub wrap_t: WrapMode,
}

/// Address mode outside normalized UV coordinates.
#[derive(Debug, Copy, Clone, PartialEq, Eq, Default, Hash)]
pub enum WrapMode {
    /// Periodic repetition.
    #[default]
    Repeat,
    /// Alternate reflected and normal tiles.
    MirroredRepeat,
    /// Sample the nearest edge.
    ClampToEdge,
}

/// One image, retained once even when multiple textures use it.
#[derive(Debug, Clone)]
pub enum Image {
    /// Encoded bytes. No color conversion occurs on import.
    Encoded(Vec<u8>),
    /// URI left unresolved by the application.
    External(String),
}

/// Decoded pixels in row-major order starting at the top left.
#[derive(Debug, Clone)]
pub struct RgbaImage {
    /// Width in pixels.
    pub width: u32,
    /// Height in pixels.
    pub height: u32,
    /// Unpremultiplied RGBA8 samples. Color space depends on material slot.
    pub pixels: Vec<u8>,
}

impl Asset {
    /// Instantiate the preferred scene, falling back to the first.
    pub fn instantiate(&self) -> Result<Instance> {
        self.instantiate_scene(self.default_scene.unwrap_or(0))
    }

    /// Build a scene without cloning mesh buffers. A malformed edit to the
    /// source hierarchy returns an error instead of looping or partially
    /// modifying an existing scene.
    pub fn instantiate_scene(&self, index: usize) -> Result<Instance> {
        let source = self
            .scenes
            .get(index)
            .ok_or(AssetError::Invalid("scene index"))?;
        let mut scene = Scene::new();
        let mut nodes = vec![None; self.nodes.len()];
        let mut bindings = Vec::new();
        let mut work: Vec<_> = source.roots.iter().rev().map(|&i| (i, None)).collect();
        while let Some((source_id, parent)) = work.pop() {
            let src = self
                .nodes
                .get(source_id)
                .ok_or(AssetError::Invalid("node index"))?;
            if nodes[source_id].is_some() {
                return Err(AssetError::Invalid("node used more than once"));
            }
            let mut node = Node::new(&src.name);
            *node.transform_mut() = src.transform;
            let id = match parent {
                Some(p) => scene.add_child(p, node),
                None => scene.add_root(node),
            }
            .map_err(|_| AssetError::Invalid("scene insertion"))?;
            nodes[source_id] = Some(id);
            if let Some(mesh) = src.mesh {
                self.meshes
                    .get(mesh)
                    .ok_or(AssetError::Invalid("mesh index"))?;
                bindings.push((id, mesh));
            }
            work.extend(src.children.iter().rev().map(|&i| (i, Some(id))));
        }
        Ok(Instance {
            scene,
            nodes,
            bindings,
        })
    }

    /// Decode a supported image texture with the default image limits (see `decode_image`).
    pub fn decode_texture(&self, texture: usize) -> Result<RgbaImage> {
        self.decode_texture_with_limits(texture, Limits::default())
    }

    /// Decode one image using per-call dimension and pixel budgets.
    /// Cache the result at the application layer when a texture is reused.
    pub fn decode_texture_with_limits(&self, texture: usize, limits: Limits) -> Result<RgbaImage> {
        let tex = self
            .textures
            .get(texture)
            .ok_or(AssetError::Invalid("texture index"))?;
        let image = self
            .images
            .get(tex.image)
            .ok_or(AssetError::Invalid("image index"))?;
        let bytes = match image {
            Image::External(uri) => return Err(AssetError::MissingResource(uri.clone())),
            Image::Encoded(bytes) => bytes,
        };
        decode_image(bytes, limits)
    }

    /// Decode a Radiance RGBE (`.hdr`) texture into linear RGB `f32` pixels under `limits`.
    pub fn decode_hdr_texture(&self, texture: usize, limits: Limits) -> Result<crate::HdrImage> {
        let tex = self
            .textures
            .get(texture)
            .ok_or(AssetError::Invalid("texture index"))?;
        let image = self
            .images
            .get(tex.image)
            .ok_or(AssetError::Invalid("image index"))?;
        let bytes = match image {
            Image::External(uri) => return Err(AssetError::MissingResource(uri.clone())),
            Image::Encoded(bytes) => bytes,
        };
        crate::image_decoders::decode_hdr(bytes, limits)
    }
}

/// Decode one PNG, JPEG, WebP, supported TGA, ordinary Windows BMP24/BMP32 or
/// single-level legacy DDS DXT1/BC1, DXT3/BC2, DXT5/BC3, tightly packed BGR24
/// or BGRA32 image into owned RGBA8 within these limits.
/// A KTX2 image needs the `ktx2` feature.
pub fn decode_image(bytes: &[u8], limits: Limits) -> Result<RgbaImage> {
    if bytes.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("encoded image bytes"));
    }
    #[cfg(feature = "ktx2")]
    if bytes.starts_with(crate::image_decoders::KTX2_MAGIC) {
        return crate::image_decoders::decode_ktx2(bytes, limits);
    }
    if bytes.starts_with(b"DDS ") {
        return crate::image_decoders::decode_dds(bytes, limits);
    }
    if bytes.starts_with(b"BM") {
        return crate::image_decoders::decode_bmp(bytes, limits);
    }
    let mut reader = image::ImageReader::new(Cursor::new(bytes))
        .with_guessed_format()
        .map_err(|e| AssetError::Decode(e.to_string()))?;
    if reader.format().is_none() {
        if crate::image_decoders::looks_like_tga(bytes) {
            return crate::image_decoders::decode_tga(bytes, limits);
        }
        return Err(AssetError::Unsupported(
            "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)".into(),
        ));
    }
    let mut bounds = image::Limits::default();
    bounds.max_image_width = Some(limits.max_image_dimension);
    bounds.max_image_height = Some(limits.max_image_dimension);
    bounds.max_alloc = Some((limits.max_image_pixels as u64).saturating_mul(12));
    reader.limits(bounds.clone());
    use image::ImageDecoder;
    let mut decoder = reader.into_decoder().map_err(decode_error)?;
    let (width, height) = decoder.dimensions();
    if (width as usize)
        .checked_mul(height as usize)
        .is_none_or(|n| n > limits.max_image_pixels)
    {
        return Err(AssetError::Limit("image pixels"));
    }
    decoder.set_limits(bounds).map_err(decode_error)?;
    let pixels = image::DynamicImage::from_decoder(decoder)
        .map_err(decode_error)?
        .into_rgba8()
        .into_raw();
    Ok(RgbaImage {
        width,
        height,
        pixels,
    })
}

fn decode_error(error: image::ImageError) -> AssetError {
    match error {
        image::ImageError::Limits(_) => {
            AssetError::Limit("image dimensions or decoder allocations")
        }
        _ => AssetError::Decode(error.to_string()),
    }
}

/// UV transforms retained for all five glTF metallic-roughness material slots.
#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct MaterialUv {
    /// Color and opacity, including a standalone Wavefront dissolve map.
    pub base_color: UvTransform,
    /// Packed scalar factors.
    pub metallic_roughness: UvTransform,
    /// Tangent-space normals.
    pub normal: UvTransform,
    /// Ambient occlusion.
    pub occlusion: UvTransform,
    /// Emission.
    pub emissive: UvTransform,
}

/// Source UV index and local transform in glTF scale-rotate-translate order.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct UvTransform {
    /// The number in the source TEXCOORD_n attribute.
    pub set: usize,
    /// Translation in normalized texture coordinates.
    pub offset: [f32; 2],
    /// Rotation in radians.
    pub rotation: f32,
    /// Per-axis scale before rotation.
    pub scale: [f32; 2],
}

impl Default for UvTransform {
    fn default() -> Self {
        Self {
            set: 0,
            offset: [0.; 2],
            rotation: 0.,
            scale: [1.; 2],
        }
    }
}

impl UvTransform {
    /// Map a coordinate from the selected source UV set into texture space.
    #[must_use]
    pub fn apply(self, [u, v]: [f32; 2]) -> [f32; 2] {
        let x = u * self.scale[0];
        let y = v * self.scale[1];
        let (s, c) = self.rotation.sin_cos();
        [
            self.offset[0] + c * x - s * y,
            self.offset[1] + s * x + c * y,
        ]
    }
}
