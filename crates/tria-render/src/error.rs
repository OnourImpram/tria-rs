//! Render errors that name the bad input and say how to fix it.
use std::fmt;

use tria_scene::{NodeId, SceneError};

use crate::WorldExtractError;

/// One rejected number: which field, what it held and what it may hold.
///
/// ```
/// use tria_render::Material;
/// let error = Material { roughness: 1.4, ..Default::default() }.validate().unwrap_err();
/// assert_eq!(error.code(), "invalid_material");
/// assert_eq!(
///     error.to_string(),
///     "invalid material: `roughness` is 1.4, expected a number from 0 to 1"
/// );
/// ```
#[derive(Clone, Copy, Debug)]
pub struct FieldIssue {
    /// Path of the field as written in code, such as `csm.max_distance`.
    pub field: &'static str,
    /// Rejected value.
    pub value: f32,
    /// Accepted values in plain words.
    pub expected: &'static str,
}

impl PartialEq for FieldIssue {
    fn eq(&self, other: &Self) -> bool {
        // Bitwise, so an error that reports NaN equals itself.
        (self.field, self.value.to_bits(), self.expected)
            == (other.field, other.value.to_bits(), other.expected)
    }
}

impl fmt::Display for FieldIssue {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let Self {
            field,
            value,
            expected,
        } = self;
        write!(f, "`{field}` is {value}, expected {expected}")
    }
}

/// Accepted range of a scalar setting. Every range rejects NaN and infinity.
#[derive(Clone, Copy, Debug)]
pub(crate) enum Span {
    Finite,
    Unit,
    NonNegative,
    Positive,
    AtLeastOne,
    ZeroOrAtLeastOne,
    Between(f32, f32),
}

impl Span {
    fn accepts(self, v: f32) -> bool {
        v.is_finite()
            && match self {
                Self::Finite => true,
                Self::Unit => (0.0..=1.0).contains(&v),
                Self::NonNegative => v >= 0.0,
                Self::Positive => v > 0.0,
                Self::AtLeastOne => v >= 1.0,
                Self::ZeroOrAtLeastOne => v == 0.0 || v >= 1.0,
                Self::Between(lo, hi) => (lo..=hi).contains(&v),
            }
    }

    fn words(self) -> &'static str {
        match self {
            Self::Finite => "a finite number",
            Self::Unit => "a number from 0 to 1",
            Self::NonNegative => "a finite number that is 0 or more",
            Self::Positive => "a finite number above 0",
            Self::AtLeastOne => "a finite number that is 1 or more",
            Self::ZeroOrAtLeastOne => "0 or a finite number that is 1 or more",
            Self::Between(1.0, 4.0) => "a whole number from 1 to 4",
            Self::Between(16.0, _) => "a whole number from 16 to 65536",
            Self::Between(0.0, 0.1) => "a number from 0 to 0.1",
            Self::Between(0.0, 16.0) => "a number from 0 to 16",
            Self::Between(0.0, _) => "a number from 0 to 0.95",
            Self::Between(..) => "a number from -0.95 to 0.95",
        }
    }
}

/// Reports the first field outside its range.
pub(crate) fn check(rules: &[(&'static str, f32, Span)]) -> Result<(), FieldIssue> {
    match rules.iter().find(|(_, v, span)| !span.accepts(*v)) {
        Some(&(field, value, span)) => Err(FieldIssue {
            field,
            value,
            expected: span.words(),
        }),
        None => Ok(()),
    }
}

/// Errors when validating scene and frame data.
///
/// The message says what to change. [`Self::code`] is stable across releases, so
/// tools and coding agents can branch on it without parsing text.
#[derive(Clone, Debug, PartialEq)]
pub enum FrameError {
    /// Zero, oversized or inconsistent pixel data.
    InvalidTexture,
    /// Post-processing parameter out of range.
    InvalidEffect(FieldIssue),
    /// Invalid camera matrix or eye.
    InvalidCamera,
    /// Invalid color, material factor or custom shader input.
    InvalidMaterial(FieldIssue),
    /// Singular or non-affine instance transform.
    Transform(NodeId),
    /// Absent mesh, material, skin palette, or custom shader for this visible node.
    StaleResource(NodeId),
    /// Scene traversal could not produce a consistent snapshot.
    Scene(WorldExtractError),
    /// Invalid attachment dimensions or allocation failure.
    Size,
    /// Invalid sun, ambient, clear color, CSM, or environment setting.
    Lighting(FieldIssue),
    /// Invalid skin palette, morph weight, particle, splat, or debug-line batch.
    InvalidBatch,
}

impl FrameError {
    /// Stable machine-readable identifier.
    #[must_use]
    pub const fn code(&self) -> &'static str {
        match self {
            Self::InvalidTexture => "invalid_texture",
            Self::InvalidEffect(_) => "invalid_effect",
            Self::InvalidCamera => "invalid_camera",
            Self::InvalidMaterial(_) => "invalid_material",
            Self::Transform(_) => "invalid_transform",
            Self::StaleResource(_) => "stale_resource",
            Self::Scene(_) => "invalid_scene",
            Self::Size => "invalid_size",
            Self::Lighting(_) => "invalid_lighting",
            Self::InvalidBatch => "invalid_batch",
        }
    }

    /// Node the error points at, when it concerns one.
    #[must_use]
    pub const fn node(&self) -> Option<NodeId> {
        match self {
            Self::Transform(node) | Self::StaleResource(node) => Some(*node),
            _ => None,
        }
    }
}

impl fmt::Display for FrameError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidTexture => f.write_str(
                "invalid texture: the pixel data must hold width * height * 4 bytes, with 1 to \
                 64 Mi pixels. Compressed textures also need multiples of 4 and full mip levels",
            ),
            Self::InvalidEffect(issue) => write!(f, "invalid post-processing: {issue}"),
            Self::InvalidCamera => f.write_str(
                "invalid camera: the eye must be finite and the view-projection matrix \
                 invertible. Build both with PerspectiveCamera or OrthographicCamera",
            ),
            Self::InvalidMaterial(issue) => write!(f, "invalid material: {issue}"),
            Self::Transform(node) => write!(
                f,
                "invalid transform on node {}: its world matrix cannot be inverted. Give the node \
                 and all its parents finite values and a nonzero scale on every axis",
                node.get()
            ),
            Self::StaleResource(node) => write!(
                f,
                "missing resource on node {}: its mesh, material, skin palette or custom shader \
                 is not in this stage. Insert it into the same stage, or call Stage::detach \
                 before removing it",
                node.get()
            ),
            Self::Scene(source) => write!(f, "invalid scene: {source}"),
            Self::Size => f.write_str(
                "invalid target: width and height must be above 0, with at most 16 Mi pixels, \
                 enough free memory and at least one worker",
            ),
            Self::Lighting(issue) => write!(f, "invalid lighting: {issue}"),
            Self::InvalidBatch => f.write_str(
                "invalid batch: skin matrices, morph weights, particles, splats and debug lines \
                 must be finite, debug lines need an even number of vertices, and copies in one \
                 batch have to be opaque triangles without a pose, an outline or a custom shader",
            ),
        }
    }
}

impl std::error::Error for FrameError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Scene(source) => Some(source),
            _ => None,
        }
    }
}

/// Typed preflight failure while duplicating an unskinned authoring subtree.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SubtreeCloneError {
    /// Missing source/destination, invalid destination transform, or exhausted scene IDs.
    Scene(SceneError),
    /// An authored mesh, material or effective custom shader handle is not live.
    StaleResource(NodeId),
    /// A source binding refers to a skin palette; rig remapping is not supported.
    SkinnedBinding(NodeId),
    /// An authored morph weight is not finite.
    InvalidMorphWeights(NodeId),
}

impl SubtreeCloneError {
    /// Stable machine-readable reason; existing [`FrameError`] codes are unchanged.
    #[must_use]
    pub const fn code(self) -> &'static str {
        match self {
            Self::Scene(_) => "invalid_scene",
            Self::StaleResource(_) => "stale_resource",
            Self::SkinnedBinding(_) => "skinned_binding",
            Self::InvalidMorphWeights(_) => "invalid_morph_weights",
        }
    }

    /// Original source node associated with a binding/weight failure.
    #[must_use]
    pub const fn node(self) -> Option<NodeId> {
        match self {
            Self::Scene(_) => None,
            Self::StaleResource(node)
            | Self::SkinnedBinding(node)
            | Self::InvalidMorphWeights(node) => Some(node),
        }
    }
}

impl fmt::Display for SubtreeCloneError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Scene(source) => write!(f, "cannot duplicate subtree: {source}"),
            Self::StaleResource(node) => write!(
                f,
                "cannot duplicate node {}: a mesh, material or custom shader is not live in this stage",
                node.get()
            ),
            Self::SkinnedBinding(node) => write!(
                f,
                "cannot duplicate node {}: use an unskinned subtree; duplicating a rig requires explicit skin remapping",
                node.get()
            ),
            Self::InvalidMorphWeights(node) => write!(
                f,
                "cannot duplicate node {}: morph weights must be finite",
                node.get()
            ),
        }
    }
}

impl std::error::Error for SubtreeCloneError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Scene(source) => Some(source),
            _ => None,
        }
    }
}
