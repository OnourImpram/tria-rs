//! Mathematical error types for `tria-math`.

use core::fmt;

/// Errors returned by validated math operations on degenerate or non-finite inputs.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MathError {
    /// An input contained `NaN` or `±inf`.
    NonFiniteInput {
        /// Operation name.
        context: &'static str,
    },
    /// A vector or quaternion had near-zero length.
    DegenerateInput {
        /// Operation name.
        context: &'static str,
    },
    /// A matrix was singular and could not be inverted.
    SingularMatrix,
    /// A parameter was outside its valid domain.
    InvalidRange {
        /// Operation name.
        context: &'static str,
    },
    /// Not enough points were supplied for a curve or bounding volume.
    InsufficientPoints {
        /// Minimum required points.
        min: usize,
        /// Number of points supplied.
        got: usize,
    },
}

impl fmt::Display for MathError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::NonFiniteInput { context } => {
                write!(f, "non-finite (NaN/Inf) value in {context}")
            }
            Self::DegenerateInput { context } => write!(f, "degenerate input in {context}"),
            Self::SingularMatrix => f.write_str("matrix is singular and cannot be inverted"),
            Self::InvalidRange { context } => write!(f, "invalid parameter range in {context}"),
            Self::InsufficientPoints { min, got } => {
                write!(f, "insufficient points: expected at least {min}, got {got}")
            }
        }
    }
}

impl std::error::Error for MathError {}
