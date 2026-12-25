//! Authored projection resources and source-node references, independent of rendering.

use super::raw;
use crate::{AssetError, Limits, Result, charge};

/// Authored glTF projection parameters. No implicit finite far plane is invented.
#[derive(Clone, Copy, Debug, PartialEq)]
#[non_exhaustive]
pub enum GltfCameraProjection {
    /// Perspective projection with a possibly infinite far plane.
    Perspective {
        /// Optional fixed aspect ratio. When absent, use the render viewport.
        aspect_ratio: Option<f32>,
        /// Vertical field of view in radians.
        yfov: f32,
        /// Positive near clipping distance.
        znear: f32,
        /// Far clipping distance, or an infinite projection when absent.
        zfar: Option<f32>,
    },
    /// Orthographic projection.
    Orthographic {
        /// Signed horizontal half-extent.
        xmag: f32,
        /// Signed vertical half-extent.
        ymag: f32,
        /// Nonnegative near clipping distance.
        znear: f32,
        /// Far clipping distance.
        zfar: f32,
    },
}

/// A camera resource, which can be referenced by more than one source node.
#[derive(Clone, Debug, PartialEq)]
pub struct GltfCamera {
    /// Optional authored name. Names need not be unique.
    pub name: Option<String>,
    /// Authored projection; independent of any node's transform.
    pub projection: GltfCameraProjection,
}

/// An authored camera reference by original glTF source index.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct GltfCameraBinding {
    /// Source node ordinal, before any generated instancing children.
    pub source_node: usize,
    /// Camera definition ordinal in the parsed camera slice.
    pub camera_index: usize,
}

pub(super) fn load(
    doc: &raw::Document,
    limits: &mut Limits,
) -> Result<(Vec<GltfCamera>, Vec<GltfCameraBinding>)> {
    // The lexical JSON budget has already bounded the source arrays. Account
    // for retained definitions/references in the expansion budget as well.
    charge(
        &mut limits.max_entries,
        doc.cameras.len(),
        "camera metadata",
    )?;
    let mut cameras = Vec::with_capacity(doc.cameras.len());
    for camera in &doc.cameras {
        let positive = |x: f32| x.is_finite() && x > 0.0;
        let projection = match camera.kind.as_str() {
            "perspective" => {
                let p = camera
                    .perspective
                    .as_ref()
                    .filter(|_| camera.orthographic.is_none())
                    .ok_or(AssetError::Invalid("camera projection block"))?;
                if !positive(p.yfov)
                    || !positive(p.znear)
                    || p.aspect_ratio.is_some_and(|x| !positive(x))
                    || p.zfar.is_some_and(|far| !far.is_finite() || far <= p.znear)
                {
                    return Err(AssetError::Invalid("perspective camera projection"));
                }
                GltfCameraProjection::Perspective {
                    aspect_ratio: p.aspect_ratio,
                    yfov: p.yfov,
                    znear: p.znear,
                    zfar: p.zfar,
                }
            }
            "orthographic" => {
                let p = camera
                    .orthographic
                    .as_ref()
                    .filter(|_| camera.perspective.is_none())
                    .ok_or(AssetError::Invalid("camera projection block"))?;
                if !p.xmag.is_finite()
                    || p.xmag == 0.0
                    || !p.ymag.is_finite()
                    || p.ymag == 0.0
                    || !p.znear.is_finite()
                    || p.znear < 0.0
                    || !p.zfar.is_finite()
                    || p.zfar <= p.znear
                {
                    return Err(AssetError::Invalid("orthographic camera projection"));
                }
                GltfCameraProjection::Orthographic {
                    xmag: p.xmag,
                    ymag: p.ymag,
                    znear: p.znear,
                    zfar: p.zfar,
                }
            }
            _ => {
                return Err(AssetError::Unsupported(format!(
                    "camera type {}",
                    camera.kind
                )));
            }
        };
        cameras.push(GltfCamera {
            name: camera.name.clone(),
            projection,
        });
    }

    let mut bindings = Vec::new();
    for (source_node, node) in doc.nodes.iter().enumerate() {
        if let Some(camera_index) = node.camera {
            if camera_index >= cameras.len() {
                return Err(AssetError::Invalid("node camera index"));
            }
            charge(&mut limits.max_entries, 1, "camera metadata")?;
            bindings.push(GltfCameraBinding {
                source_node,
                camera_index,
            });
        }
    }
    Ok((cameras, bindings))
}
