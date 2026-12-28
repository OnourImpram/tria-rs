//! Many copies of one mesh, as `EXT_mesh_gpu_instancing` writes them. The usual reading makes a
//! node of each copy. Read as a list, thousands of them stay one node.
use super::{ParsedGltf, load_gltf_impl};
use crate::{AssetError, Limits, Result};
use std::borrow::Cow;
use tria_math::Quat;

/// What becomes of the copies in `EXT_mesh_gpu_instancing`.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum GltfCopies {
    /// Each copy is a child node of its own that can be found, moved and hidden.
    #[default]
    Nodes,
    /// The node of the file keeps its mesh, and [`ParsedGltf::copy_lists`] says where the copies
    /// are. A renderer that draws many copies at once needs one draw for them.
    List,
}

/// How to read a glTF file.
#[derive(Clone, Copy, Debug, Default)]
#[non_exhaustive]
pub struct GltfOptions {
    /// Import budgets.
    pub limits: Limits,
    /// Ordinal of an authored material variant, as in [`super::load_gltf_with_material_variant`].
    pub material_variant: Option<usize>,
    /// What becomes of the copies in `EXT_mesh_gpu_instancing`.
    pub copies: GltfCopies,
}

/// The copies of one node.
#[derive(Clone, Debug, PartialEq)]
pub struct GltfCopyList {
    node: usize,
    transforms: Vec<f32>,
    colors: Option<Vec<[f32; 3]>>,
}

impl GltfCopyList {
    pub(super) fn new(
        node: usize,
        count: usize,
        positions: Option<Vec<[f32; 3]>>,
        rotations: Option<Vec<[f32; 4]>>,
        scales: Option<Vec<[f32; 3]>>,
        colors: Option<Vec<[f32; 3]>>,
    ) -> Result<Self> {
        let mut transforms = Vec::new();
        count
            .checked_mul(10)
            .and_then(|values| transforms.try_reserve_exact(values).ok())
            .ok_or(AssetError::Limit("instance nodes"))?;
        for i in 0..count {
            let [x, y, z, w] = rotations.as_ref().map_or([0.0, 0.0, 0.0, 1.0], |v| v[i]);
            let turn = Quat::new(w, x, y, z)
                .try_normalize()
                .ok_or(AssetError::Invalid("instance rotation"))?;
            transforms.extend(positions.as_ref().map_or([0.0; 3], |v| v[i]));
            transforms.extend([turn.x, turn.y, turn.z, turn.w]);
            transforms.extend(scales.as_ref().map_or([1.0; 3], |v| v[i]));
        }
        Ok(Self {
            node,
            transforms,
            colors,
        })
    }

    /// Source index of the node in `asset().nodes`.
    #[must_use]
    pub const fn node(&self) -> usize {
        self.node
    }

    /// Ten values for each copy, relative to the node: position, unit quaternion XYZW and scale.
    #[must_use]
    pub fn transforms(&self) -> &[f32] {
        &self.transforms
    }

    /// Linear RGB color of each copy, where the file has it in the way of Three.js.
    #[must_use]
    pub fn colors(&self) -> Option<&[[f32; 3]]> {
        self.colors.as_deref()
    }
}

impl ParsedGltf {
    /// The copies of the nodes that have many, in the order of the nodes. Empty unless the file
    /// was read with [`GltfCopies::List`].
    #[must_use]
    pub fn copy_lists(&self) -> &[GltfCopyList] {
        &self.copy_lists
    }
}

/// Reads a JSON glTF or GLB file like [`super::load_gltf_with_sampler_filters`], in the way that
/// `options` say.
pub fn load_gltf_with_options<'a>(
    bytes: &'a [u8],
    options: &GltfOptions,
    resolve: impl FnMut(&str) -> Option<Cow<'a, [u8]>>,
) -> Result<ParsedGltf> {
    let lists = options.copies == GltfCopies::List;
    let variant = options.material_variant;
    load_gltf_impl(bytes, options.limits, resolve, true, variant, lists)
}
