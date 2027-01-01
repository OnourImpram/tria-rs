mod access;
mod camera;
pub use camera::{GltfCamera, GltfCameraBinding, GltfCameraProjection};
#[cfg(feature = "draco")]
mod draco;
mod geometry;
mod material;
mod meshopt;
mod motion;
pub use motion::{Animation, AssetSkin, MorphWeightChannel};
mod raw;
mod variants;

use crate::{Asset, AssetError, AssetNode, AssetScene, Limits, Result, charge};
use access::Reader;
use base64::{Engine, engine::general_purpose::STANDARD};
use std::borrow::Cow;
use std::collections::HashSet;
use tria_math::{Mat4, Quat, Vec3};
use tria_scene::Transform;

const SUPPORTED_EXTENSIONS: &[&str] = &[
    "KHR_materials_unlit",
    "KHR_materials_clearcoat",
    "KHR_materials_sheen",
    "KHR_materials_ior",
    "KHR_materials_iridescence",
    "KHR_materials_transmission",
    "KHR_materials_emissive_strength",
    "KHR_materials_specular",
    "KHR_materials_anisotropy",
    "KHR_lights_punctual",
    "KHR_mesh_quantization",
    "EXT_texture_webp",
    "EXT_texture_avif",
    "EXT_mesh_gpu_instancing",
    "EXT_meshopt_compression",
    // Khronos Release Candidate, not yet ratified; shared bounded decoder.
    "KHR_meshopt_compression",
    "KHR_texture_transform",
    variants::NAME,
    #[cfg(feature = "draco")]
    "KHR_draco_mesh_compression",
    #[cfg(feature = "ktx2")]
    "KHR_texture_basisu",
];

/// Renderer-compatible sampling interpretation of a glTF texture.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GltfTextureFilter {
    /// Linear filtering, including unsupported fallbacks and explicit level-zero
    /// linear sampling (the latter is recorded separately on ParsedGltf).
    Linear,
    /// Explicit glTF NEAREST magnification and NEAREST minification (level zero).
    Nearest,
}

/// A parsed glTF asset with renderer-oriented sampling, instance colors and authored cameras.
///
/// The public wrapping-only `Asset` and `Texture` literal APIs remain unchanged.
/// Use the accompanying filter slice by source texture index when creating sampling
/// views. A wrapping-only consumer should use the legacy loader and its warnings instead.
#[derive(Debug)]
pub struct ParsedGltf {
    asset: Asset,
    // Count only source-authored scenes, prior to the legacy implicit scene.
    authored_scene_count: usize,
    texture_filters: Vec<GltfTextureFilter>,
    texture_linear_level_zero: Vec<bool>,
    // Sparse generated child ordinals, appended in ascending order.
    instance_colors: Vec<(usize, [f32; 3])>,
    cameras: Vec<GltfCamera>,
    camera_bindings: Vec<GltfCameraBinding>,
    material_variant_names: Vec<String>,
    active_material_variant: Option<usize>,
}

impl ParsedGltf {
    /// Parsed asset. Warnings omit supported exact nearest and level-zero linear
    /// pairs and admitted instance RGB attributes because their policies are retained.
    pub fn asset(&self) -> &Asset {
        &self.asset
    }

    /// Number of scenes explicitly authored in the source document.
    /// Zero means that the legacy loader synthesized an implicit scene.
    #[must_use]
    pub fn authored_scene_count(&self) -> usize {
        self.authored_scene_count
    }

    /// One filter interpretation per `asset().textures` entry, in source order.
    pub fn texture_filters(&self) -> &[GltfTextureFilter] {
        &self.texture_filters
    }

    /// Per-source-texture flag for an explicit glTF LINEAR/LINEAR pair.
    /// Distinguishes level-zero bilinear filtering from the default mipmapped
    /// linear policy without changing the existing filter enum.
    pub fn texture_linear_level_zero(&self) -> &[bool] {
        &self.texture_linear_level_zero
    }

    /// Linear RGB tint on a generated instance child in `asset().nodes`.
    /// The bounded Three.js exporter convention uses FLOAT VEC3 `_COLOR_0`.
    /// Missing and identity-white tints are represented by `None`.
    pub fn instance_color(&self, node: usize) -> Option<[f32; 3]> {
        self.instance_colors
            .binary_search_by_key(&node, |(id, _)| *id)
            .ok()
            .map(|i| self.instance_colors[i].1)
    }

    /// All camera definitions in source order, including unused definitions.
    pub fn cameras(&self) -> &[GltfCamera] {
        &self.cameras
    }

    /// Camera references by original source node ordinal, independent of scene selection.
    /// Resolve the node through the selected instance's node mapping; an excluded
    /// node has no live ID. Generated mesh-instance children do not inherit cameras.
    pub fn camera_bindings(&self) -> &[GltfCameraBinding] {
        &self.camera_bindings
    }

    /// Ordered authored material variant names. Names may be empty or repeated;
    /// select by source ordinal, not by name.
    pub fn material_variant_names(&self) -> &[String] {
        &self.material_variant_names
    }

    /// Load-time choice, or `None` for the core/default material assignment.
    /// A named variant need not have a mapping on every primitive.
    pub fn active_material_variant(&self) -> Option<usize> {
        self.active_material_variant
    }
}

/// Load JSON glTF or GLB from memory. Embedded resources work out of the box.
/// An external buffer needs [`load_gltf_with`]. Unresolved images remain URIs.
pub fn load_gltf(bytes: &[u8]) -> Result<Asset> {
    load_gltf_with(bytes, Limits::default(), |_| None)
}

/// Load a binary glTF 2.0 container, rejecting plain JSON.
pub fn load_glb(bytes: &[u8]) -> Result<Asset> {
    if !bytes.starts_with(b"glTF") {
        return Err(AssetError::Invalid("GLB magic"));
    }
    load_gltf(bytes)
}

/// Load JSON glTF or GLB under explicit budgets. The application decides which
/// URIs are allowed and supplies the corresponding bytes. No filesystem, URL
/// decoding or network access is implicit. External names are untrusted.
///
/// ```
/// let model = br#"{"asset":{"version":"2.0"},"buffers":[{"uri":"a.bin","byteLength":4}]}"#;
/// let bank = [0_u8; 4];
/// let asset = tria_assets::load_gltf_with(model, Default::default(), |uri| {
///     (uri == "a.bin").then_some(bank.as_slice())
/// })?;
/// assert!(asset.meshes.is_empty());
/// # Ok::<(), tria_assets::AssetError>(())
/// ```
pub fn load_gltf_with<'a>(
    bytes: &'a [u8],
    limits: Limits,
    mut resolve: impl FnMut(&str) -> Option<&'a [u8]>,
) -> Result<Asset> {
    load_gltf_from(bytes, limits, |uri| resolve(uri).map(Cow::Borrowed))
}

/// Same as [`load_gltf_with`] for resources that are produced on demand, such as files. The
/// whole of an owned resource counts towards [`Limits::max_buffer_bytes`].
///
/// ```
/// let model = br#"{"asset":{"version":"2.0"},"buffers":[{"uri":"a.bin","byteLength":4}]}"#;
/// let asset = tria_assets::load_gltf_from(model, Default::default(), |uri| {
///     (uri == "a.bin").then(|| vec![0; 4].into())
/// })?;
/// assert!(asset.meshes.is_empty());
/// # Ok::<(), tria_assets::AssetError>(())
/// ```
pub fn load_gltf_from<'a>(
    bytes: &'a [u8],
    limits: Limits,
    resolve: impl FnMut(&str) -> Option<Cow<'a, [u8]>>,
) -> Result<Asset> {
    load_gltf_impl(bytes, limits, resolve, false, None, None).map(|parsed| parsed.asset)
}

/// Parse JSON glTF or GLB with the same resource and metadata budgets as
/// [`load_gltf_from`], retaining explicitly authored NEAREST/NEAREST and
/// LINEAR/LINEAR level-zero sampling for a filter-aware renderer, and retaining
/// authored material variant names (no active variant), camera definitions,
/// source-node references and the bounded instance RGB
/// convention. Other non-default or mixed filter pairs still
/// warn and use the existing linear sampling policy. No resources are fetched
/// except through the caller's resolver; the document is parsed only once.
pub fn load_gltf_with_sampler_filters<'a>(
    bytes: &'a [u8],
    limits: Limits,
    resolve: impl FnMut(&str) -> Option<Cow<'a, [u8]>>,
) -> Result<ParsedGltf> {
    load_gltf_impl(bytes, limits, resolve, true, None, None)
}

/// Inspect ordered material variant names without reading resources. Validates
/// the source container, version, required extensions and variant metadata.
/// This does not validate all buffer declarations, accessors or image data;
/// use [`inspect_gltf_dependencies`] for the external dependency preflight.
/// An ordinary document returns an empty list.
pub fn inspect_gltf_material_variants(bytes: &[u8], mut limits: Limits) -> Result<Vec<String>> {
    let (_, _, names) = parse_document(bytes, &mut limits, None)?;
    Ok(names)
}

/// Parse one authored material variant by its source ordinal. Unmapped
/// primitives keep their core material, including the glTF implicit default.
/// The same budgets and resolver policy as [`load_gltf_with_sampler_filters`]
/// apply. All variant metadata and the ordinal are checked before resolving
/// resources. A variant is selected before decoding geometry (including its
/// primary UV stream). The parsed asset owns its chosen ordinary materials;
/// selecting another variant requires a new import, not an in-place switch.
pub fn load_gltf_with_material_variant<'a>(
    bytes: &'a [u8],
    limits: Limits,
    ordinal: usize,
    resolve: impl FnMut(&str) -> Option<Cow<'a, [u8]>>,
) -> Result<ParsedGltf> {
    load_gltf_impl(bytes, limits, resolve, true, Some(ordinal), None)
}

/// Parse JSON glTF or GLB for an explicitly authored scene ordinal, retaining
/// renderer metadata and core materials. The ordinal is checked against the
/// source scene array before any resource resolver runs. No authored scenes
/// means no explicit selection, even though the legacy loader can synthesize
/// an implicit scene. The complete parsed asset and its default are preserved;
/// the caller instantiates the selected scene separately.
pub fn load_gltf_with_scene<'a>(
    bytes: &'a [u8],
    limits: Limits,
    ordinal: usize,
    resolve: impl FnMut(&str) -> Option<Cow<'a, [u8]>>,
) -> Result<ParsedGltf> {
    load_gltf_impl(bytes, limits, resolve, true, None, Some(ordinal))
}

fn validate_authored_scene(count: usize, ordinal: Option<usize>) -> Result<()> {
    if ordinal.is_some_and(|ordinal| ordinal >= count) {
        return Err(AssetError::Invalid("scene index"));
    }
    Ok(())
}

fn load_gltf_impl<'a>(
    bytes: &'a [u8],
    mut limits: Limits,
    mut resolve: impl FnMut(&str) -> Option<Cow<'a, [u8]>>,
    retain_renderer_metadata: bool,
    active_material_variant: Option<usize>,
    scene_ordinal: Option<usize>,
) -> Result<ParsedGltf> {
    let (doc, bin, material_variant_names) =
        parse_document(bytes, &mut limits, active_material_variant)?;
    let authored_scene_count = doc.scenes.len();
    validate_authored_scene(authored_scene_count, scene_ordinal)?;
    let (cameras, camera_bindings) = camera::load(&doc, &mut limits)?;
    let mut texture_filters = Vec::new();
    let mut texture_linear_level_zero = Vec::new();
    let mut instance_colors = Vec::new();
    let inferred = meshopt_admitted_placeholders(&doc, bin.is_some())?;
    let mut asset = Asset::default();
    for ext in &doc.extensions_used {
        if !SUPPORTED_EXTENSIONS.contains(&ext.as_str()) {
            asset
                .warnings
                .push(format!("optional extension ignored: {ext}"));
        }
    }
    if !retain_renderer_metadata && !material_variant_names.is_empty() {
        asset.warnings.push(
            "material variant choices are not retained by this asset loader; uses core materials"
                .into(),
        );
    }
    let buffers = buffers(&doc.buffers, bin, &inferred, &mut limits, &mut resolve)?;
    let reader = Reader::new(&doc, &buffers, &mut limits)?;
    material::load(
        &doc,
        &reader,
        &mut asset,
        &mut limits,
        &mut resolve,
        retain_renderer_metadata.then_some((&mut texture_filters, &mut texture_linear_level_zero)),
    )?;
    geometry::load(&doc, &reader, &mut asset, &mut limits)?;
    // Resolve the format's implicit material after all authored references were checked.
    // A single appended resource keeps those source indices stable and avoids applying
    // the renderer's native (non-glTF) defaults to an unspecified glTF material.
    let mut implicit = None;
    for mesh in &mut asset.meshes {
        for primitive in &mut mesh.primitives {
            if primitive.material.is_none() {
                primitive.material = Some(*implicit.get_or_insert_with(|| {
                    let id = asset.materials.len();
                    asset.materials.push(crate::Material::default());
                    id
                }));
            }
        }
    }
    hierarchy(&doc, &mut asset)?;
    motion::load(&doc, &reader, &mut asset, &mut limits)?;
    expand_instances(
        &doc,
        &reader,
        &mut asset,
        &mut limits,
        retain_renderer_metadata.then_some(&mut instance_colors),
    )?;
    Ok(ParsedGltf {
        asset,
        authored_scene_count,
        texture_filters,
        texture_linear_level_zero,
        instance_colors,
        cameras,
        camera_bindings,
        material_variant_names,
        active_material_variant,
    })
}

/// Inspect JSON glTF or a GLB for its external resource URI strings before resolving them.
///
/// The source and metadata limits, version, material variant validation and feature-gated required-extension check
/// are shared with the full importer. External buffer declarations and a GLB's declared BIN
/// buffer count toward the logical buffer budget even when several external buffers refer
/// to the same URI. This is only a lower bound: actual resource lengths and other import
/// limits are checked on import, and image decoding has separate limits. URI strings are
/// returned once, in first-occurrence order (buffers then images), without path or URL
/// normalization. Embedded resources are omitted; GLB BIN length and padding and
/// meshopt parent view bounds and stride agreement are checked. The
/// `KHR_meshopt_compression` Release Candidate additionally validates declared
/// compressed layouts and fallback ownership; proven tagged KHR fallbacks
/// are omitted from external dependencies.
///
/// This function does not resolve resources, decode embedded data or images, or validate
/// accessor contents. A successful manifest is not a guarantee that the full asset loads.
///
/// ```
/// let model = br#"{"asset":{"version":"2.0"},"buffers":[{"uri":"a.bin","byteLength":4}]}"#;
/// let names = tria_assets::inspect_gltf_dependencies(model, Default::default())?;
/// assert_eq!(names, vec!["a.bin".to_owned()]);
/// # Ok::<(), tria_assets::AssetError>(())
/// ```
pub fn inspect_gltf_dependencies(bytes: &[u8], limits: Limits) -> Result<Vec<String>> {
    inspect_gltf_dependencies_impl(bytes, limits, None, None, DependencyScope::BuffersAndImages)
}

/// Inspect literal external buffer URI strings, rejecting any external image URI.
/// Embedded images (data URIs or buffer views) remain valid. The metadata checks
/// and logical buffer budget are identical to [`inspect_gltf_dependencies`]; an
/// image URI is rejected even if it has the same spelling as an external buffer.
/// This preflight never resolves resources and does not guarantee a full import.
pub fn inspect_gltf_buffer_dependencies(bytes: &[u8], limits: Limits) -> Result<Vec<String>> {
    inspect_gltf_dependencies_impl(bytes, limits, None, None, DependencyScope::BuffersOnly)
}

/// Validate the external resource declarations for one explicitly selected JSON
/// glTF, one named binary buffer and one named PNG. The full loader still
/// validates and resolves resource contents. Count declarations before any
/// dependency deduplication, and deny alternate texture image sources on this
/// narrow companion route. Names are literal and case-sensitive.
pub fn validate_gltf_textured_trio(
    bytes: &[u8],
    bin_name: &str,
    png_name: &str,
    mut limits: Limits,
) -> Result<()> {
    if bytes.iter().find(|v| !v.is_ascii_whitespace()) != Some(&b'{') {
        return Err(AssetError::Invalid("JSON glTF textured companion source"));
    }
    let plain_name = |name: &str, extension: &str| {
        name.len() > extension.len()
            && name.len() <= 255
            && name.to_ascii_lowercase().ends_with(extension)
            && name
                .as_bytes()
                .first()
                .copied()
                .is_some_and(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-'))
            && name
                .bytes()
                .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-' | b'.'))
    };
    if !plain_name(bin_name, ".bin") || !plain_name(png_name, ".png") {
        return Err(AssetError::Invalid(
            "textured glTF companion plain local filename",
        ));
    }
    let (doc, bin, _) = parse_document(bytes, &mut limits, None)?;
    let inferred = meshopt_admitted_placeholders(&doc, bin.is_some())?;
    let mut external_buffer = false;
    for (index, buffer) in doc.buffers.iter().enumerate() {
        let length = buffer_length(buffer)?;
        if let Some(uri) = buffer.uri.as_deref()
            && !uri.starts_with("data:")
        {
            if external_buffer
                || uri != bin_name
                || meshopt_placeholder(buffer, inferred.get(index).copied().unwrap_or(false))
            {
                return Err(AssetError::Invalid(
                    "choose exactly one declared external .bin with its literal local filename",
                ));
            }
            charge(
                &mut limits.max_buffer_bytes,
                length,
                "external buffer bytes",
            )?;
            external_buffer = true;
        }
    }
    if !external_buffer {
        return Err(AssetError::Invalid(
            "exactly one named external .bin is required",
        ));
    }
    let mut external_image = false;
    for image in &doc.images {
        if let material::ImageSource::External(uri) = material::image_source(image)? {
            if external_image || uri != png_name || uri == bin_name {
                return Err(AssetError::Invalid(
                    "choose exactly one declared external PNG image with its literal local filename",
                ));
            }
            if image
                .mime_type
                .as_deref()
                .is_some_and(|mime| mime != "image/png")
            {
                return Err(AssetError::Invalid("PNG companion image MIME type"));
            }
            external_image = true;
        }
    }
    if !external_image {
        return Err(AssetError::Invalid(
            "exactly one named external PNG image is required",
        ));
    }
    if doc.textures.iter().any(|texture| {
        ["EXT_texture_webp", "EXT_texture_avif", "KHR_texture_basisu"]
            .iter()
            .any(|extension| texture.extensions.contains_key(*extension))
            || texture
                .extensions
                .values()
                .any(|extension| extension.get("source").is_some())
    }) {
        return Err(AssetError::Invalid(
            "alternate texture image sources are not supported by the PNG companion route",
        ));
    }
    Ok(())
}

/// Inspect literal dependencies for a selected material variant, with the
/// same validation and limits as [`inspect_gltf_dependencies`]. The ordinal
/// and all variant mappings are validated before any resource is resolved.
pub fn inspect_gltf_dependencies_with_material_variant(
    bytes: &[u8],
    limits: Limits,
    ordinal: usize,
) -> Result<Vec<String>> {
    inspect_gltf_dependencies_impl(
        bytes,
        limits,
        Some(ordinal),
        None,
        DependencyScope::BuffersAndImages,
    )
}

/// Inspect literal dependencies for an explicitly authored scene ordinal,
/// under the same source and dependency limits as [`inspect_gltf_dependencies`].
/// The source ordinal is validated before resource declarations are processed.
/// The dependency manifest remains for the complete document, not a pruned
/// subset; no resource is resolved and no scene is instantiated.
pub fn inspect_gltf_dependencies_with_scene(
    bytes: &[u8],
    limits: Limits,
    ordinal: usize,
) -> Result<Vec<String>> {
    inspect_gltf_dependencies_impl(
        bytes,
        limits,
        None,
        Some(ordinal),
        DependencyScope::BuffersAndImages,
    )
}

#[derive(Clone, Copy)]
enum DependencyScope {
    BuffersAndImages,
    BuffersOnly,
}

fn inspect_gltf_dependencies_impl(
    bytes: &[u8],
    mut limits: Limits,
    ordinal: Option<usize>,
    scene_ordinal: Option<usize>,
    scope: DependencyScope,
) -> Result<Vec<String>> {
    let is_glb = bytes.starts_with(b"glTF");
    let (doc, bin, _) = parse_document(bytes, &mut limits, ordinal)?;
    validate_authored_scene(doc.scenes.len(), scene_ordinal)?;
    let inferred = meshopt_admitted_placeholders(&doc, bin.is_some())?;
    let mut names = Vec::new();
    let mut seen = HashSet::new();
    for (index, buffer) in doc.buffers.iter().enumerate() {
        let length = buffer_length(buffer)?;
        if meshopt_placeholder(buffer, inferred.get(index).copied().unwrap_or(false)) {
            continue;
        }
        match buffer.uri.as_deref() {
            Some(uri) if !uri.starts_with("data:") => {
                // Count every logical external buffer before deduplicating the download names.
                charge(
                    &mut limits.max_buffer_bytes,
                    length,
                    "external buffer bytes",
                )?;
                if seen.insert(uri) {
                    names.push(uri.to_owned());
                }
            }
            None if is_glb => {
                glb_buffer(bin, index, length, &mut limits.max_buffer_bytes)?;
            }
            _ => (),
        }
    }
    for image in &doc.images {
        if let material::ImageSource::External(uri) = material::image_source(image)? {
            if matches!(scope, DependencyScope::BuffersOnly) {
                return Err(AssetError::Unsupported(
                    "external image dependencies in buffer-only glTF inspection".into(),
                ));
            }
            if seen.insert(uri) {
                names.push(uri.to_owned());
            }
        }
    }
    Ok(names)
}

type AdmittedSource<'a> = (raw::Document, Option<&'a [u8]>, Vec<String>);

// Parse and admit only the source document. Both dependency inspection and full
// import must reject unsupported required extensions before resource resolution.
fn parse_document<'a>(
    bytes: &'a [u8],
    limits: &mut Limits,
    selected: Option<usize>,
) -> Result<AdmittedSource<'a>> {
    charge(&mut limits.max_file_bytes, bytes.len(), "source bytes")?;
    let (json, bin) = if bytes.starts_with(b"glTF") {
        container(bytes)?
    } else {
        (bytes, None)
    };
    bound_json(json, limits.max_entries)?;
    let mut doc: raw::Document =
        serde_json::from_slice(json).map_err(|e| AssetError::Decode(e.to_string()))?;
    if doc.asset.version != "2.0" || doc.asset.min_version.as_deref().is_some_and(|v| v != "2.0") {
        return Err(AssetError::Unsupported(
            "glTF version (expected 2.0)".into(),
        ));
    }
    for ext in &doc.extensions_required {
        if !SUPPORTED_EXTENSIONS.contains(&ext.as_str()) {
            return Err(AssetError::Unsupported(format!("required extension {ext}")));
        }
    }
    let names = variants::validate(&mut doc, limits, selected)?;
    Ok((doc, bin, names))
}

// Bound the size of the metadata tree before Serde creates its vectors. A large
// base64 value only counts once. Serde remains responsible for JSON syntax.
fn bound_json(bytes: &[u8], mut remaining: usize) -> Result<()> {
    let mut quoted = false;
    let mut escaped = false;
    let mut depth = 0_usize;
    for &byte in bytes {
        if quoted {
            if escaped {
                escaped = false;
            } else if byte == b'\\' {
                escaped = true;
            } else if byte == b'"' {
                quoted = false;
            }
        } else {
            match byte {
                b'"' => quoted = true,
                b'[' | b'{' => {
                    charge(&mut remaining, 1, "JSON entries")?;
                    depth += 1;
                    if depth > 64 {
                        return Err(AssetError::Limit("JSON depth"));
                    }
                }
                b',' | b':' => charge(&mut remaining, 1, "JSON entries")?,
                b']' | b'}' => depth = depth.saturating_sub(1),
                _ => (),
            }
        }
    }
    Ok(())
}

fn word(bytes: &mut &[u8]) -> Result<u32> {
    let (head, tail) = bytes
        .split_first_chunk::<4>()
        .ok_or(AssetError::Invalid("truncated GLB header"))?;
    *bytes = tail;
    Ok(u32::from_le_bytes(*head))
}

fn container(mut bytes: &[u8]) -> Result<(&[u8], Option<&[u8]>)> {
    let length = bytes.len();
    if word(&mut bytes)? != u32::from_le_bytes(*b"glTF")
        || word(&mut bytes)? != 2
        || word(&mut bytes)? as usize != length
    {
        return Err(AssetError::Invalid("GLB version or length"));
    }
    let mut json = None;
    let mut bin = None;
    let mut chunks = 0;
    while !bytes.is_empty() {
        let size = word(&mut bytes)? as usize;
        let kind = word(&mut bytes)?.to_le_bytes();
        if !size.is_multiple_of(4) || size > bytes.len() {
            return Err(AssetError::Invalid("GLB chunk length or alignment"));
        }
        let (data, tail) = bytes.split_at(size);
        match (&kind, chunks) {
            (b"JSON", 0) => json = Some(data),
            (b"BIN\0", 1) => bin = Some(data),
            (_, 0) | (b"JSON" | b"BIN\0", _) => return Err(AssetError::Invalid("GLB chunk order")),
            _ => (), // Extension chunks following the standard chunks.
        }
        bytes = tail;
        chunks += 1;
    }
    Ok((json.ok_or(AssetError::Invalid("missing GLB JSON"))?, bin))
}

// Consume exactly one URI body byte or one percent escape. Bytes produced by
// escapes are not scanned again, so %252B is not a spelling of '+'.
fn data_uri_byte(input: &mut &[u8]) -> Result<u8> {
    let (&byte, tail) = input
        .split_first()
        .ok_or(AssetError::Invalid("data URI escape"))?;
    if byte != b'%' {
        *input = tail;
        return Ok(byte);
    }
    let (pair, tail) = tail
        .split_first_chunk::<2>()
        .ok_or(AssetError::Invalid("data URI escape"))?;
    let digit = |byte| match byte {
        b'0'..=b'9' => Ok(byte - b'0'),
        b'A'..=b'F' => Ok(byte - b'A' + 10),
        b'a'..=b'f' => Ok(byte - b'a' + 10),
        _ => Err(AssetError::Invalid("data URI escape")),
    };
    let byte = (digit(pair[0])? << 4) | digit(pair[1])?;
    *input = tail;
    Ok(byte)
}

fn data_uri(uri: &str, remaining: &mut usize) -> Result<Vec<u8>> {
    let (header, payload) = uri.split_once(',').ok_or(AssetError::Invalid("data URI"))?;
    if !header.ends_with(";base64") {
        return Err(AssetError::Unsupported("non-base64 data URI".into()));
    }
    let bytes = payload.as_bytes();
    let escaped = bytes.contains(&b'%');
    let (length, padding) = if escaped {
        // Validate the whole body and measure its normalized length and final
        // two bytes without allocating. Charge the cumulative decoded budget
        // before materializing the normalized Base64 text.
        let mut input = bytes;
        let mut length = 0;
        let mut end = [0; 2];
        while !input.is_empty() {
            end = [end[1], data_uri_byte(&mut input)?];
            length += 1;
        }
        (
            length,
            usize::from(end.ends_with(b"=")) + usize::from(end.ends_with(b"==")),
        )
    } else {
        (
            bytes.len(),
            usize::from(bytes.ends_with(b"=")) + usize::from(bytes.ends_with(b"==")),
        )
    };
    if length % 4 != 0 {
        return Err(AssetError::Invalid("base64 length"));
    }
    charge(
        remaining,
        length / 4 * 3 - padding,
        "decoded resource bytes",
    )?;
    let payload = if escaped {
        let mut normalized = Vec::new();
        normalized
            .try_reserve_exact(length)
            .map_err(|_| AssetError::Limit("decoded resource bytes"))?;
        let mut input = bytes;
        while !input.is_empty() {
            normalized.push(data_uri_byte(&mut input)?);
        }
        Cow::Owned(normalized)
    } else {
        Cow::Borrowed(bytes)
    };
    STANDARD
        .decode(payload)
        .map_err(|_| AssetError::Invalid("data URI base64"))
}

fn buffer_length(buffer: &raw::Buffer) -> Result<usize> {
    if buffer.byte_length == 0 {
        return Err(AssetError::Invalid("empty buffer"));
    }
    Ok(buffer.byte_length)
}

// Validate new RC descriptor constraints before either manifest inspection
// or the full import resolves external bytes. The existing decoder still
// validates the actual bitstream and charges the decoded allocation budget.
fn validate_khr_meshopt(
    doc: &raw::Document,
    view: &raw::View,
    parent: &raw::Buffer,
    ext: &raw::ViewMeshopt,
    has_bin: bool,
) -> Result<()> {
    use meshopt::{Filter, Mode};
    use raw::MeshoptFlavor;

    if parent.extensions.fallback() == Some(MeshoptFlavor::Ext) {
        return Err(AssetError::Invalid("meshopt fallback namespace mismatch"));
    }
    let source = doc
        .buffers
        .get(ext.buffer)
        .ok_or(AssetError::Invalid("meshopt source buffer index"))?;
    if source.extensions.fallback().is_some() {
        return Err(AssetError::Invalid("meshopt source is fallback buffer"));
    }
    if source.uri.is_none() && !(has_bin && ext.buffer == 0) {
        return Err(AssetError::Invalid("meshopt KHR compressed source absent"));
    }
    if ext.byte_length == 0
        || ext
            .byte_offset
            .checked_add(ext.byte_length)
            .is_none_or(|end| end > source.byte_length)
    {
        return Err(AssetError::Invalid("meshopt source span"));
    }
    if ext.count == 0
        || view
            .byte_stride
            .is_some_and(|stride| !(4..=252).contains(&stride) || !stride.is_multiple_of(4))
    {
        return Err(AssetError::Invalid("meshopt count or parent stride"));
    }
    let expected = ext
        .count
        .checked_mul(ext.byte_stride)
        .ok_or(AssetError::Limit("meshopt output size overflow"))?;
    if expected != view.byte_length {
        return Err(AssetError::Invalid("meshopt output byteLength mismatch"));
    }
    let mode = Mode::parse(&ext.mode)?;
    let filter = Filter::parse(ext.filter.as_deref())?;
    let stride = ext.byte_stride;
    let mode_valid = match mode {
        Mode::Attributes => (4..=256).contains(&stride) && stride.is_multiple_of(4),
        Mode::Triangles => matches!(stride, 2 | 4) && ext.count.is_multiple_of(3),
        Mode::Indices => matches!(stride, 2 | 4),
    };
    if !mode_valid {
        return Err(AssetError::Invalid("meshopt mode, count or stride"));
    }
    if mode != Mode::Attributes && filter != Filter::None {
        return Err(AssetError::Invalid("meshopt filter on index mode"));
    }
    let filter_valid = match filter {
        Filter::None => true,
        Filter::Octahedral | Filter::Color => matches!(stride, 4 | 8),
        Filter::Quaternion => stride == 8,
        Filter::Exponential => stride.is_multiple_of(4),
    };
    if !filter_valid {
        return Err(AssetError::Invalid("meshopt filter stride"));
    }
    Ok(())
}

// Validate declared layout and fallback ownership before resolving resources.
// EXT's existing parent checks and untagged required placeholder inference are
// retained. Track both namespaces separately so a required EXT view cannot
// authorize an absent optional KHR fallback (or vice versa). Only a verified
// KHR-tagged fallback may skip a physical external resource; real GLB BIN
// bytes still undergo the ordinary length/padding/budget check.
fn meshopt_admitted_placeholders(doc: &raw::Document, has_bin: bool) -> Result<Vec<bool>> {
    use raw::MeshoptFlavor;

    const EXT_PARENT: u8 = 1;
    const KHR_PARENT: u8 = 2;
    const OTHER: u8 = 4;
    let mut required = 0;
    for ext in &doc.extensions_required {
        match ext.as_str() {
            "EXT_meshopt_compression" => required |= EXT_PARENT,
            "KHR_meshopt_compression" => required |= KHR_PARENT,
            _ => (),
        }
    }
    let mut khr_present = false;
    for buffer in &doc.buffers {
        if buffer.extensions.meshopt_khr.is_some() {
            if buffer.extensions.meshopt.is_some() {
                return Err(AssetError::Invalid("meshopt buffer extension conflict"));
            }
            khr_present = true;
        }
    }
    khr_present |= doc
        .buffer_views
        .iter()
        .any(|view| view.extensions.meshopt_khr.is_some());
    let mut usage = if required != 0 || khr_present {
        vec![0_u8; doc.buffers.len()]
    } else {
        Vec::new()
    };
    for view in &doc.buffer_views {
        if view.extensions.meshopt.is_some() && view.extensions.meshopt_khr.is_some() {
            return Err(AssetError::Invalid("meshopt bufferView extension conflict"));
        }
        if let Some((flavor, ext)) = view.extensions.compression() {
            let parent = doc
                .buffers
                .get(view.buffer)
                .ok_or(AssetError::Invalid("meshopt parent buffer index"))?;
            if view
                .byte_offset
                .checked_add(view.byte_length)
                .is_none_or(|end| end > parent.byte_length)
            {
                return Err(AssetError::Invalid(
                    "meshopt parent bufferView outside buffer",
                ));
            }
            if view
                .byte_stride
                .is_some_and(|stride| stride != ext.byte_stride)
            {
                return Err(AssetError::Invalid("meshopt parent byteStride mismatch"));
            }
            let flag = match flavor {
                MeshoptFlavor::Ext => EXT_PARENT,
                MeshoptFlavor::Khr => {
                    validate_khr_meshopt(doc, view, parent, ext, has_bin)?;
                    KHR_PARENT
                }
            };
            if let Some(flags) = usage.get_mut(view.buffer) {
                *flags |= flag;
            }
            if let Some(flags) = usage.get_mut(ext.buffer) {
                *flags |= OTHER;
            }
        } else if let Some(flags) = usage.get_mut(view.buffer) {
            *flags |= OTHER;
        }
    }
    usage
        .into_iter()
        .enumerate()
        .map(|(index, flags)| {
            let buffer = &doc.buffers[index];
            let real_bin = buffer.uri.is_none() && has_bin && index == 0;
            let physical = buffer.uri.is_some() || real_bin;
            if buffer.extensions.fallback() == Some(MeshoptFlavor::Khr) {
                if flags & !KHR_PARENT != 0 {
                    return Err(AssetError::Invalid("meshopt KHR fallback buffer ownership"));
                }
                if !physical && required & KHR_PARENT == 0 {
                    return Err(AssetError::Invalid("meshopt optional KHR fallback absent"));
                }
                return Ok(!real_bin);
            }

            // All references to an untagged absent fallback must be eligible
            // compressed parent references with their own namespaces required.
            // Plain views and compressed source references set OTHER, a bit
            // which is never present in required.
            if !physical && flags & KHR_PARENT != 0 && flags & !required != 0 {
                return Err(AssetError::Invalid("meshopt KHR fallback absent or shared"));
            }
            Ok(!physical && flags != 0 && flags & !required == 0)
        })
        .collect()
}

fn meshopt_placeholder(buffer: &raw::Buffer, admitted_skip: bool) -> bool {
    admitted_skip
        || (buffer.uri.is_none() && buffer.extensions.fallback() == Some(raw::MeshoptFlavor::Ext))
}

// A GLB may contain one embedded buffer, with up to three zero padding bytes.
// Count its logical size, not its container alignment bytes.
fn glb_buffer<'a>(
    bin: Option<&'a [u8]>,
    index: usize,
    n: usize,
    remaining: &mut usize,
) -> Result<&'a [u8]> {
    let bytes = bin.ok_or(AssetError::Invalid("missing GLB BIN chunk"))?;
    if index != 0 || bytes.len() < n || bytes.len() - n > 3 || bytes[n..].iter().any(|&x| x != 0) {
        return Err(AssetError::Invalid("GLB buffer index, length or padding"));
    }
    charge(remaining, n, "GLB buffer bytes")?;
    Ok(&bytes[..n])
}

fn buffers<'a>(
    descriptions: &[raw::Buffer],
    bin: Option<&'a [u8]>,
    inferred: &[bool],
    limits: &mut Limits,
    resolve: &mut impl FnMut(&str) -> Option<Cow<'a, [u8]>>,
) -> Result<Vec<Cow<'a, [u8]>>> {
    let mut resources = Vec::with_capacity(descriptions.len());
    for (index, buffer) in descriptions.iter().enumerate() {
        let n = buffer_length(buffer)?;
        if meshopt_placeholder(buffer, inferred.get(index).copied().unwrap_or(false)) {
            resources.push(Cow::Borrowed(&[][..]));
            continue;
        }
        let bytes = match buffer.uri.as_deref() {
            Some(uri) if uri.starts_with("data:") => {
                let mut bytes = data_uri(uri, &mut limits.max_buffer_bytes)?;
                if bytes.len() < n {
                    return Err(AssetError::Invalid("short data URI buffer"));
                }
                bytes.truncate(n);
                Cow::Owned(bytes)
            }
            Some(uri) => {
                charge(&mut limits.max_buffer_bytes, n, "external buffer bytes")?;
                let bytes = resolve(uri).ok_or_else(|| AssetError::MissingResource(uri.into()))?;
                if bytes.len() < n {
                    return Err(AssetError::Invalid("short external buffer"));
                }
                match bytes {
                    Cow::Borrowed(bytes) => Cow::Borrowed(&bytes[..n]),
                    Cow::Owned(mut bytes) => {
                        let rest = bytes.len() - n;
                        charge(&mut limits.max_buffer_bytes, rest, "external buffer bytes")?;
                        bytes.truncate(n);
                        Cow::Owned(bytes)
                    }
                }
            }
            None => Cow::Borrowed(glb_buffer(bin, index, n, &mut limits.max_buffer_bytes)?),
        };
        resources.push(bytes);
    }
    Ok(resources)
}

fn vec3([x, y, z]: [f32; 3]) -> Vec3 {
    Vec3::new(x, y, z)
}

// Complete only matrices whose rank loss comes from explicitly zero scale
// columns. The missing directions are not recoverable from the file; choose
// a deterministic right-handed orthonormal completion of the surviving
// directions, keeping their lengths and signs in the resulting matrix.
// This is local glTF admission, not a change to Transform::from_matrix.
fn zero_scale_matrix(matrix: Mat4) -> Option<Transform> {
    if !matrix.is_affine() {
        return None;
    }
    let m = matrix.elements;
    let columns = [
        Vec3::new(m[0], m[1], m[2]),
        Vec3::new(m[4], m[5], m[6]),
        Vec3::new(m[8], m[9], m[10]),
    ];
    if !columns.contains(&Vec3::ZERO) {
        return None;
    }
    let lengths = columns.map(Vec3::length);
    let axes = columns.map(Vec3::try_normalize);
    for i in 0..3 {
        if !lengths[i].is_finite()
            || (columns[i] != Vec3::ZERO && (lengths[i] == 0.0 || axes[i].is_none()))
        {
            return None;
        }
    }
    // Start with the canonical direction least aligned with the known axis.
    // The cyclic cross products below then give a proper rotation basis.
    let perpendicular = |axis: Vec3| {
        let [x, y, z] = axis.to_array().map(f32::abs);
        let seed = if x <= y && x <= z {
            Vec3::X
        } else if y <= z {
            Vec3::Y
        } else {
            Vec3::Z
        };
        axis.cross(seed).try_normalize()
    };
    let (x, y, z) = match axes {
        [Some(x), Some(y), None] => (x, y, x.cross(y).try_normalize()?),
        [Some(x), None, Some(z)] => (x, z.cross(x).try_normalize()?, z),
        [None, Some(y), Some(z)] => (y.cross(z).try_normalize()?, y, z),
        [Some(x), None, None] => {
            let y = perpendicular(x)?;
            (x, y, x.cross(y).try_normalize()?)
        }
        [None, Some(y), None] => {
            let z = perpendicular(y)?;
            (y.cross(z).try_normalize()?, y, z)
        }
        [None, None, Some(z)] => {
            let x = perpendicular(z)?;
            (x, z.cross(x).try_normalize()?, z)
        }
        [None, None, None] => (Vec3::X, Vec3::Y, Vec3::Z),
        _ => return None,
    };
    // from_basis rejects dependent/sheared surviving columns. Check the
    // actual reconstructed axes as well, relative to each original length,
    // with a tolerance comparable to the existing full-rank decomposition.
    let transform = Transform::new(
        Vec3::new(m[12], m[13], m[14]),
        Quat::from_basis(x, y, z)?,
        Vec3::from_array(lengths),
    );
    let rebuilt = transform.matrix()?.elements;
    for (axis, &length) in lengths.iter().enumerate() {
        let tolerance = 2e-5_f64 * f64::from(length);
        for k in 0..3 {
            let i = axis * 4 + k;
            if (f64::from(rebuilt[i]) - f64::from(m[i])).abs() > tolerance {
                return None;
            }
        }
    }
    Some(transform)
}

fn transform(node: &raw::Node) -> Result<Transform> {
    if let Some(matrix) = node.matrix {
        if node.translation.is_some() || node.rotation.is_some() || node.scale.is_some() {
            return Err(AssetError::Invalid("matrix and TRS on one node"));
        }
        let matrix = Mat4::from_cols(matrix);
        return Transform::from_matrix(matrix)
            .or_else(|| zero_scale_matrix(matrix))
            .ok_or(AssetError::Invalid("matrix cannot be represented as TRS"));
    }
    let [x, y, z, w] = node.rotation.unwrap_or([0., 0., 0., 1.]);
    if (x * x + y * y + z * z + w * w - 1.).abs() > 0.01 {
        return Err(AssetError::Invalid("non-unit rotation"));
    }
    let rotation = Quat::new(w, x, y, z)
        .try_normalize()
        .ok_or(AssetError::Invalid("rotation"))?;
    let transform = Transform::new(
        vec3(node.translation.unwrap_or_default()),
        rotation,
        vec3(node.scale.unwrap_or([1.; 3])),
    );
    if !transform
        .matrix()
        .is_some_and(|m| m.elements.iter().all(|v| v.is_finite()))
    {
        return Err(AssetError::Invalid("non-finite node transform"));
    }
    Ok(transform)
}

fn hierarchy(doc: &raw::Document, asset: &mut Asset) -> Result<()> {
    let mut parented = vec![false; doc.nodes.len()];
    for node in &doc.nodes {
        if node.mesh.is_some_and(|i| i >= asset.meshes.len()) {
            return Err(AssetError::Invalid("node mesh index"));
        }
        let light = if let Some(ext) = &node.extensions.light {
            if ext.light >= asset.lights.len() {
                return Err(AssetError::Invalid("node light index"));
            }
            Some(ext.light)
        } else {
            None
        };
        for &child in &node.children {
            let entered = parented
                .get_mut(child)
                .ok_or(AssetError::Invalid("child node index"))?;
            if *entered {
                return Err(AssetError::Invalid("node with multiple parents"));
            }
            *entered = true;
        }
        asset.nodes.push(AssetNode {
            name: node.name.clone(),
            transform: transform(node)?,
            mesh: node.mesh,
            light,
            skin: node.skin,
            weights: node.weights.clone(),
            children: node.children.clone(),
        });
    }
    let roots: Vec<_> = (0..parented.len()).filter(|&n| !parented[n]).collect();
    let mut work = roots.clone();
    let mut count = 0;
    while let Some(i) = work.pop() {
        count += 1;
        work.extend(&asset.nodes[i].children);
    }
    if count != asset.nodes.len() {
        return Err(AssetError::Invalid("node cycle"));
    }
    if doc.scene.is_some_and(|i| i >= doc.scenes.len()) {
        return Err(AssetError::Invalid("default scene index"));
    }
    for scene in &doc.scenes {
        let mut seen = HashSet::new();
        for &root in &scene.nodes {
            if parented.get(root) != Some(&false) || !seen.insert(root) {
                return Err(AssetError::Invalid("scene root index, parent or duplicate"));
            }
        }
        asset.scenes.push(AssetScene {
            name: scene.name.clone(),
            roots: scene.nodes.clone(),
        });
    }
    if asset.scenes.is_empty() {
        asset.scenes.push(AssetScene {
            name: String::new(),
            roots,
        });
    }
    asset.default_scene = doc.scene;
    Ok(())
}

// Store one copy of the geometry. An authored transform remains the parent
// of the instance-local transforms, so animated parents continue to work.
// Shared morph channels also keep their authored source node; generated
// children resolve only their weights through disjoint alias ranges.
fn expand_instances(
    doc: &raw::Document,
    reader: &Reader<'_>,
    asset: &mut Asset,
    limits: &mut Limits,
    mut instance_colors: Option<&mut Vec<(usize, [f32; 3])>>,
) -> Result<()> {
    use access::{FLOAT, Usage};
    let mut morph_aliases = Vec::new();
    for (parent, raw) in doc.nodes.iter().enumerate() {
        let Some(group) = &raw.extensions.instances else {
            continue;
        };
        if raw.skin.is_some() {
            return Err(AssetError::Unsupported("per-instance skin".into()));
        }
        let mesh = asset.nodes[parent]
            .mesh
            .take()
            .ok_or(AssetError::Invalid("instances missing mesh"))?;
        let attr = &group.attributes;
        let first = attr
            .values()
            .next()
            .ok_or(AssetError::Invalid("missing instance attributes"))?;
        let count = reader.at(*first)?.count;
        charge(&mut limits.max_entries, count, "instance nodes")?;
        if count == 0
            || attr
                .values()
                .any(|&i| !reader.at(i).is_ok_and(|a| a.count == count))
        {
            return Err(AssetError::Invalid("instance count"));
        }
        // The original node's weights were validated by motion::load while
        // it still owned the mesh. Its override is shared by every instance,
        // not a change to the mesh defaults or an individual instance attribute.
        // Charge the logical output vectors before allocating any child copies.
        let shared_weights = asset.nodes[parent].weights.take();
        if let Some(weights) = &shared_weights {
            if weights.is_empty() {
                return Err(AssetError::Invalid("node morph weight count or value"));
            }
            let samples = count
                .checked_mul(weights.len())
                .ok_or(AssetError::Limit("instance morph weight samples"))?;
            charge(
                &mut limits.max_samples,
                samples,
                "instance morph weight samples",
            )?;
        }
        let vectors = |key: &str| {
            attr.get(key)
                .map(|&i| reader.values::<3>(i, Usage::InstanceVector, count))
                .transpose()
        };
        let positions = vectors("TRANSLATION")?;
        let scales = vectors("SCALE")?;
        let rotations = attr
            .get("ROTATION")
            .map(|&i| reader.values::<4>(i, Usage::InstanceRotation, count))
            .transpose()?;
        // _COLOR_0 is an optional custom convention emitted as FLOAT VEC3 by
        // the Three.js exporter, not a standardized EXT instance attribute.
        // Admit the representable linear RGB subset only for triangle groups
        // and the renderer-aware wrapper. The legacy Asset API still warns.
        let mut colors = None;
        if instance_colors.is_some()
            && let Some(&index) = attr.get("_COLOR_0")
            && !asset.meshes[mesh].primitives.is_empty()
            && asset.meshes[mesh]
                .primitives
                .iter()
                .all(|p| p.mesh.topology() == tria_geometry::Topology::TriangleList)
        {
            let a = reader.at(index)?;
            if a.shape == "VEC3" && a.component_type == FLOAT && !a.normalized {
                charge(&mut limits.max_samples, count, "instance color samples")?;
                let values = reader.values::<3>(index, Usage::InstanceVector, count)?;
                if values.iter().flatten().all(|c| (0.0..=1.0).contains(c)) {
                    colors = Some(values);
                }
                // Other finite ranges are legal application-specific data but
                // not this bounded RGB convention: retain the omission warning.
            }
        }
        if attr
            .keys()
            .any(|key| key.starts_with('_') && !(key == "_COLOR_0" && colors.is_some()))
        {
            asset
                .warnings
                .push("custom instance attributes ignored".into());
        }
        if let (Some(tints), Some(values)) = (instance_colors.as_mut(), colors.as_ref()) {
            // The declared sample and node budgets have already been charged;
            // only the nonwhite entries need additional retained metadata.
            let nonwhite = values.iter().filter(|rgb| **rgb != [1.; 3]).count();
            tints
                .try_reserve(nonwhite)
                .map_err(|_| AssetError::Limit("instance color samples"))?;
        }
        let first_child = asset.nodes.len();
        for i in 0..count {
            let translation = positions.as_ref().map_or(Vec3::ZERO, |v| vec3(v[i]));
            let scale = scales.as_ref().map_or(Vec3::ONE, |v| vec3(v[i]));
            let [x, y, z, w] = rotations.as_ref().map_or([0., 0., 0., 1.], |v| v[i]);
            let rotation = Quat::new(w, x, y, z)
                .try_normalize()
                .ok_or(AssetError::Invalid("instance rotation"))?;
            let id = asset.nodes.len();
            if let (Some(tints), Some(values)) = (instance_colors.as_mut(), colors.as_ref())
                && values[i] != [1.; 3]
            {
                // Canonical zero makes identical color keys share variants.
                let rgb = values[i].map(|v| if v == 0. { 0. } else { v });
                tints.push((id, rgb));
            }
            let weights = if let Some(shared) = &shared_weights {
                let mut weights = Vec::new();
                weights
                    .try_reserve_exact(shared.len())
                    .map_err(|_| AssetError::Limit("instance morph weight samples"))?;
                weights.extend_from_slice(shared);
                Some(weights)
            } else {
                None
            };
            asset.nodes[parent].children.push(id);
            asset.nodes.push(AssetNode {
                name: format!("instance {i}"),
                transform: Transform::new(translation, rotation, scale),
                mesh: Some(mesh),
                light: None,
                skin: None,
                weights,
                children: Vec::new(),
            });
        }
        if !asset.animations.is_empty() && !asset.meshes[mesh].weights.is_empty() {
            morph_aliases.push(motion::InstanceMorphAlias {
                source_node: parent,
                children: first_child..asset.nodes.len(),
            });
        }
    }
    motion::bind_instance_morph_aliases(&mut asset.animations, morph_aliases);
    Ok(())
}

#[cfg(test)]
mod zero_scale_matrix_tests {
    use super::*;

    #[test]
    fn exact_zero_columns_do_not_erase_nonzero_extreme_axes() {
        // Both nonzero columns remain bit-exact for representable diagonal
        // matrices, including a subnormal scale and the maximum finite scale.
        for scale in [
            Vec3::new(f32::from_bits(1), 0., 2.),
            Vec3::new(0., f32::MAX, 1.),
        ] {
            let matrix = Mat4::from_scale(scale);
            assert!(Transform::from_matrix(matrix).is_none());
            let result = zero_scale_matrix(matrix).unwrap().matrix().unwrap();
            assert_eq!(
                matrix.elements.map(f32::to_bits),
                result.elements.map(f32::to_bits)
            );
        }
        // A surviving column whose Euclidean length cannot fit f32 must
        // still be rejected, not reinterpreted as a missing direction.
        let huge = Mat4::from_cols([
            f32::MAX,
            f32::MAX,
            0.,
            0.,
            0.,
            0.,
            1.,
            0.,
            0.,
            0.,
            0.,
            0.,
            0.,
            0.,
            0.,
            1.,
        ]);
        assert!(zero_scale_matrix(huge).is_none());
        let tiny = f32::from_bits(1);
        let dependent = Mat4::from_cols([
            tiny, 0., 0., 0., tiny, 0., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
        ]);
        assert!(Transform::from_matrix(dependent).is_none());
        assert!(zero_scale_matrix(dependent).is_none());
    }
}
