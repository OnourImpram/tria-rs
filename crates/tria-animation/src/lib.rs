//! Immutable animation clips, transactional scene updates and CPU skeletal deformation.
//!
//! All times are seconds. A track addresses one property of one scene node.
//! A clip never owns the scene, so stale targets are detected on application.

mod clip;
mod skin;
mod track;

use tria_geometry::MeshError;
use tria_scene::{NodeId, SceneError};

pub use clip::{Clip, ClipRemapError, Layer, Mixer, Playback, Pose};
pub use skin::{Influences, JointPalette, Skin};
pub use track::{Interpolation, Property, Sample, Track};

/// Validation and evaluation failures. No partial scene changes are committed
/// when evaluating a clip or a mixer returns an error.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AnimationError {
    /// Key times are empty, unordered, negative or not finite.
    InvalidKeyTimes,
    /// An invalid value, zero rotation or wrong number of key values was supplied.
    InvalidKeyValues,
    /// A clip has no tracks.
    EmptyClip,
    /// More than one track targets the same property on one node.
    DuplicateChannel,
    /// Invalid time, duration or attempted clip truncation.
    InvalidTime,
    /// A requested node is absent from the given scene.
    MissingTarget(NodeId),
    /// The evaluated transform is not representable.
    InvalidPose,
    /// A blend weight is negative or non-finite, or exceeds one for an
    /// additive layer.
    InvalidWeight,
    /// The mixer has no captured rest value for this property.
    UnknownChannel,
    /// Joint IDs, inverse-bind matrices or palette dimensions are invalid.
    InvalidSkin,
    /// Invalid influence count, joint index or weight.
    InvalidInfluences,
    /// A required inverse does not exist.
    SingularTransform,
    /// The scene hierarchy could not be evaluated.
    Scene(SceneError),
    /// The deformed mesh failed validation.
    Mesh(MeshError),
}

impl std::fmt::Display for AnimationError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidKeyTimes => {
                f.write_str("expected strictly increasing, finite, non-negative key times")
            }
            Self::InvalidKeyValues => f.write_str("invalid animation values or key count"),
            Self::EmptyClip => f.write_str("a clip requires at least one track"),
            Self::DuplicateChannel => f.write_str("duplicate animation channel"),
            Self::InvalidTime => f.write_str("invalid animation time or duration"),
            Self::MissingTarget(id) => write!(f, "missing target node {}", id.get()),
            Self::InvalidPose => f.write_str("unrepresentable animation pose"),
            Self::InvalidWeight => f.write_str("expected non-negative finite blend weight"),
            Self::UnknownChannel => f.write_str("missing captured rest channel"),
            Self::InvalidSkin => f.write_str("invalid joint or inverse bind data"),
            Self::InvalidInfluences => f.write_str("invalid skin influences"),
            Self::SingularTransform => f.write_str("non-invertible skin transform"),
            Self::Scene(error) => error.fmt(f),
            Self::Mesh(error) => error.fmt(f),
        }
    }
}

impl std::error::Error for AnimationError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Scene(error) => Some(error),
            Self::Mesh(error) => Some(error),
            _ => None,
        }
    }
}

mod ik;
pub use ik::{
    BlendTree1D, SpringDamper3, TwoBoneIkResult, apply_fabrik_to_scene, apply_two_bone_ik_to_scene,
    solve_fabrik, solve_two_bone_ik,
};
