//! Explicit native activation of an authored glTF camera at a live scene node.

use crate::{
    assets::{AssetError, GltfCamera, GltfCameraProjection},
    camera::{CameraError, OrthographicCamera, PerspectiveCamera},
    math::Vec3,
    scene::{NodeId, Scene, Transform},
};

/// A finite native camera evaluated from an authored glTF definition and a live node.
/// The camera is a snapshot, not an attachment that automatically follows the scene.
#[derive(Clone, Copy, Debug, PartialEq)]
#[non_exhaustive]
pub enum ImportedCamera {
    /// Finite native perspective camera.
    Perspective(PerspectiveCamera),
    /// Native orthographic camera.
    Orthographic(OrthographicCamera),
}

impl ImportedCamera {
    /// Evaluate an authored projection at the current world pose of a live scene node.
    ///
    /// Use the definition indexed by a parsed camera binding and the corresponding
    /// live node ID from the selected instance's source-node mapping. Call again
    /// after animation or reparenting. No stage/default camera is changed.
    ///
    /// The viewport aspect must be finite and positive. An authored perspective
    /// aspect takes precedence; use a matching viewport or letterbox externally.
    /// Orthographic magnifications are not rescaled to the viewport. Infinite
    /// perspective projections and fields of view outside the finite native
    /// camera profile remain available as metadata but cannot be activated.
    ///
    /// The eye uses the full world translation, while orientation omits scale
    /// using the native global TRS decomposition (negative-X reflection convention).
    /// Sheared/singular poses cannot be activated; a missing node or unrepresentable
    /// native look-at pose is invalid. The rounded unit target must preserve the
    /// forward unit vector within a Euclidean distance of 0.001; large coordinates
    /// can otherwise silently rotate the camera. A caller may keep the authored data
    /// in either case.
    pub fn from_gltf(
        definition: &GltfCamera,
        scene: &Scene,
        node: NodeId,
        viewport_aspect: f32,
    ) -> Result<Self, AssetError> {
        if !viewport_aspect.is_finite() || viewport_aspect <= 0.0 {
            return Err(AssetError::Invalid("camera viewport aspect"));
        }
        let world = scene
            .world_matrix(node)
            .map_err(|_| AssetError::Invalid("camera scene node or transform"))?;
        let pose = Transform::from_matrix(world).ok_or_else(|| {
            AssetError::Unsupported("camera world transform is not nonsingular TRS".into())
        })?;
        let eye = pose.translation();
        let forward = pose
            .rotation()
            .rotate_vec3(-Vec3::Z)
            .and_then(Vec3::try_normalize)
            .ok_or(AssetError::Invalid("camera orientation"))?;
        let up = pose
            .rotation()
            .rotate_vec3(Vec3::Y)
            .ok_or(AssetError::Invalid("camera orientation"))?;
        let target = eye + forward;
        // Native cameras represent orientation with a finite eye/target pair.
        // A rounded unit target can lose an axis while remaining a valid look-at.
        // Reject that loss rather than activating a different authored direction.
        let represented = (target - eye)
            .try_normalize()
            .ok_or(AssetError::Invalid("native camera direction precision"))?;
        if (represented - forward).length_squared() > 1e-6 {
            return Err(AssetError::Invalid("native camera direction precision"));
        }
        let native = match definition.projection {
            GltfCameraProjection::Perspective {
                aspect_ratio,
                yfov,
                znear,
                zfar,
            } => {
                let far = zfar
                    .ok_or_else(|| AssetError::Unsupported("infinite perspective camera".into()))?;
                if yfov >= std::f32::consts::PI {
                    return Err(AssetError::Unsupported(
                        "perspective camera field of view is outside native finite profile".into(),
                    ));
                }
                PerspectiveCamera::new(
                    eye,
                    target,
                    up,
                    yfov,
                    aspect_ratio.unwrap_or(viewport_aspect),
                    znear,
                    far,
                )
                .map(Self::Perspective)
            }
            GltfCameraProjection::Orthographic {
                xmag,
                ymag,
                znear,
                zfar,
            } => OrthographicCamera::new(eye, target, up, -xmag, xmag, -ymag, ymag, znear, zfar)
                .map(Self::Orthographic),
            _ => return Err(AssetError::Unsupported("camera projection".into())),
        };
        native.map_err(|error| match error {
            CameraError::InvalidProjection => AssetError::Invalid("native camera projection"),
            _ => AssetError::Invalid("native camera view"),
        })
    }
}
