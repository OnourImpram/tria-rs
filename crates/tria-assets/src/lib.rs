//! Bounded, in-memory imports of polygonal OBJ, glTF 2.0 and GLB assets.
//!
//! Loading never touches disk or the network. To allow sidecar files, resolve
//! exact URI strings against your own trusted collection with [`load_gltf_with`],
//! [`load_gltf_from`] or [`load_obj_with`]. Use [`inspect_gltf_dependencies`] to learn glTF
//! resource names before any resolution. Image decoding is explicit and can be deferred.
//!
//! ```
//! let model = tria_assets::load_obj("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3")?;
//! let instance = model.instantiate()?;
//! let (node, mesh) = instance.bindings[0];
//! assert_eq!(model.meshes[mesh].primitives[0].mesh.triangle_count(), 1);
//! assert!(instance.scene.node(node).is_some());
//! # Ok::<(), tria_assets::AssetError>(())
//! ```

mod gltf;
mod gltf_extensions;
pub mod image_decoders;
mod model;
mod obj;

use std::fmt;

pub use gltf::{
    Animation, AssetSkin, GltfCamera, GltfCameraBinding, GltfCameraProjection, GltfTextureFilter,
    MorphWeightChannel, ParsedGltf, inspect_gltf_buffer_dependencies, inspect_gltf_dependencies,
    inspect_gltf_dependencies_with_material_variant, inspect_gltf_dependencies_with_scene,
    inspect_gltf_material_variants, load_glb, load_gltf, load_gltf_from, load_gltf_with,
    load_gltf_with_material_variant, load_gltf_with_sampler_filters, load_gltf_with_scene,
    validate_gltf_textured_trio,
};
pub use gltf_extensions::{
    GltfExtensionReport, GltfPunctualLight, MaterialPbrExtensions, PunctualLightKind,
};
#[cfg(feature = "ktx2")]
pub use image_decoders::{
    CompressedKtx2Image, Ktx2CompressedTarget, decode_ktx2, decode_ktx2_compressed,
};
pub use image_decoders::{HdrImage, decode_exr, decode_hdr, decode_tga};
pub use model::*;
pub use obj::{load_obj, load_obj_with};

/// Import budgets. Vertex and index limits apply to the entire document,
/// including triangle conversion and flat-normal vertex expansion.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Limits {
    /// Maximum bytes of source JSON, GLB or OBJ.
    pub max_file_bytes: usize,
    /// Cumulative referenced buffer, material library and encoded image bytes,
    /// including retained copies and meshopt decoded bytes. Image decoders also
    /// use this as their per-call encoded-byte cap.
    pub max_buffer_bytes: usize,
    /// Maximum number of vertices in all output primitives combined.
    pub max_vertices: usize,
    /// Maximum indices in all primitives combined, after topology conversion.
    pub max_indices: usize,
    /// Combined animation input/output elements, declared inverse-bind matrices,
    /// morph vertex samples, additional UV vertex samples, recognized
    /// instance color samples and generated instance morph-weight override elements.
    pub max_samples: usize,
    /// JSON structural tokens, camera and material-variant metadata, instance expansion entries,
    /// or OBJ metadata entries.
    pub max_entries: usize,
    /// Maximum width or height of an image during explicit texture decoding.
    pub max_image_dimension: u32,
    /// Maximum number of pixels per decoded texture.
    pub max_image_pixels: usize,
    /// Allow adjacent equal animation key timestamps by deterministically collapsing duplicates.
    /// Defaults to `false`, requiring strictly increasing glTF key times.
    pub allow_duplicate_key_times: bool,
}

impl Default for Limits {
    fn default() -> Self {
        Self {
            max_file_bytes: 64 << 20,
            max_buffer_bytes: 128 << 20,
            max_vertices: 2_000_000,
            max_indices: 6_000_000,
            max_entries: 500_000,
            max_samples: 3_000_000,
            max_image_dimension: 8192,
            max_image_pixels: 4096 * 4096,
            allow_duplicate_key_times: false,
        }
    }
}

/// Asset import or scene construction failure.
#[derive(Debug, Clone, PartialEq, Eq)]
#[non_exhaustive]
pub enum AssetError {
    /// Syntax error, with one-based OBJ or MTL line number.
    Wavefront {
        /// Offending line.
        line: usize,
        /// Problem description.
        reason: &'static str,
    },
    /// Malformed glTF JSON or image data.
    Decode(String),
    /// Invalid bounds, reference, topology or attribute data.
    Invalid(&'static str),
    /// The file requires a feature outside this importer's scope.
    Unsupported(String),
    /// No bytes were supplied for an external resource.
    MissingResource(String),
    /// A configurable or hard safety bound was reached.
    Limit(&'static str),
}

impl fmt::Display for AssetError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Wavefront { line, reason } => write!(f, "Wavefront line {line}: {reason}"),
            Self::Decode(message) => write!(f, "decoding failed: {message}"),
            Self::Invalid(reason) => write!(f, "invalid asset: {reason}"),
            Self::Unsupported(feature) => write!(f, "unsupported asset feature: {feature}"),
            Self::MissingResource(uri) => write!(f, "missing resource {uri:?}"),
            Self::Limit(which) => write!(f, "asset limit exceeded: {which}"),
        }
    }
}

impl std::error::Error for AssetError {}

type Result<T> = std::result::Result<T, AssetError>;

fn charge(remaining: &mut usize, amount: usize, kind: &'static str) -> Result<()> {
    *remaining = remaining
        .checked_sub(amount)
        .ok_or(AssetError::Limit(kind))?;
    Ok(())
}

// In f64, where the largest f32 positions cannot overflow and the smallest do not vanish.
fn face_normal(p: tria_math::Vec3, q: tria_math::Vec3, r: tria_math::Vec3) -> tria_math::Vec3 {
    let [p, q, r] = [p, q, r].map(|v| v.to_array().map(f64::from));
    let [a, b]: [[f64; 3]; 2] = [q, r].map(|v| std::array::from_fn(|i| v[i] - p[i]));
    let n: [f64; 3] = std::array::from_fn(|i| {
        let (j, k) = ((i + 1) % 3, (i + 2) % 3);
        a[j] * b[k] - a[k] * b[j]
    });
    let length = n.iter().map(|x| x * x).sum::<f64>().sqrt();
    if length > 0.0 {
        let [x, y, z] = n.map(|x| (x / length) as f32);
        tria_math::Vec3::new(x, y, z)
    } else {
        tria_math::Vec3::ZERO
    }
}
