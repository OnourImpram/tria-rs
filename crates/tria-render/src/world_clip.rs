//! Explicit, ephemeral world halfspaces for native CPU triangle rendering.
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{Frame, FrameError};

/// Keep the part of one original triangle draw whose world-plane value is nonnegative.
///
/// The plane is evaluated on the represented posed/model-transformed triangle,
/// at the existing raster samples. It is not stored in the material or frame.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CpuDrawClipPlane {
    /// Original index in `Frame::draws`, before filtering or batching.
    pub draw_index: usize,
    /// Finite nonzero world normal. Normalization is not required.
    pub normal: Vec3,
    /// Finite constant in `normal.dot(world) + constant >= 0`.
    pub constant: f32,
}

/// Rejected per-draw halfspace binding or ordinary framebuffer rendering error.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuWorldClipError {
    /// Draw ordinal outside the frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one plane refers to the same draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// A zero or nonfinite normal, or a nonfinite constant.
    InvalidPlane {
        /// Affected draw.
        draw_index: usize,
    },
    /// Only triangle lists are supported.
    UnsupportedTopology {
        /// Affected draw.
        draw_index: usize,
    },
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuWorldClipError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidDraw { draw_index } => {
                write!(f, "world clipping draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate world clipping plane for draw {draw_index}")
            }
            Self::InvalidPlane { draw_index } => {
                write!(
                    f,
                    "world clipping draw {draw_index} requires a finite nonzero plane"
                )
            }
            Self::UnsupportedTopology { draw_index } => {
                write!(
                    f,
                    "world clipping draw {draw_index} requires triangle topology"
                )
            }
            Self::Frame(source) => write!(f, "world clipping rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuWorldClipError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuWorldClipError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

pub(crate) fn prepare(
    frame: &Frame,
    requests: &[CpuDrawClipPlane],
) -> Result<Vec<CpuDrawClipPlane>, CpuWorldClipError> {
    use CpuWorldClipError as Error;
    let mut planes = Vec::new();
    planes
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    for &plane in requests {
        let draw_index = plane.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !plane.normal.is_finite() || plane.normal == Vec3::ZERO || !plane.constant.is_finite() {
            return Err(Error::InvalidPlane { draw_index });
        }
        if draw.mesh.topology() != Topology::TriangleList {
            return Err(Error::UnsupportedTopology { draw_index });
        }
        planes.push(plane);
    }
    planes.sort_unstable_by_key(|plane| plane.draw_index);
    if let Some(pair) = planes
        .windows(2)
        .find(|p| p[0].draw_index == p[1].draw_index)
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index,
        });
    }
    Ok(planes)
}

pub(crate) fn for_draw(
    planes: &[CpuDrawClipPlane],
    draw_index: usize,
) -> Option<&CpuDrawClipPlane> {
    planes
        .binary_search_by_key(&draw_index, |plane| plane.draw_index)
        .ok()
        .map(|i| &planes[i])
}

impl CpuDrawClipPlane {
    /// All represented finite f32 products and their short sum fit in f64.
    /// Work with affine plane values rather than separately rounded world
    /// components. Exact zero plane values remain zero under interpolation.
    pub(crate) fn distances(self, world: [Vec3; 3]) -> Option<[f64; 3]> {
        if world.iter().any(|p| !p.is_finite()) {
            return None;
        }
        let n = self.normal;
        Some(world.map(|p| {
            f64::from(n.x) * f64::from(p.x)
                + f64::from(n.y) * f64::from(p.y)
                + f64::from(n.z) * f64::from(p.z)
                + f64::from(self.constant)
        }))
    }
}

/// Perspective-correct sign at an existing sample. Its already validated,
/// positive perspective-weight sum can be omitted when comparing against
/// zero. Do not re-triangulate or alter the old shading/depth weights.
pub(crate) fn keeps(distances: [f64; 3], weights: [f32; 3]) -> bool {
    let [a, b, c] = distances;
    let [u, v, w] = weights.map(f64::from);
    a * u + b * v + c * w >= 0.0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn widened_halfspace_and_coplanar_perspective_weights() {
        let plane = CpuDrawClipPlane {
            draw_index: 0,
            normal: Vec3::X * f32::MAX,
            constant: -f32::MAX,
        };
        let d = plane
            .distances([Vec3::ZERO, Vec3::X, Vec3::X * 2.0])
            .unwrap();
        assert_eq!(d, [-f64::from(f32::MAX), 0.0, f64::from(f32::MAX)]);
        assert!(keeps(d, [1.0, 9.0, 1.0]));
        assert!(!keeps(d, [2.0, 9.0, 1.0]));
        assert!(keeps(d, [1.0, 9.0, 2.0]));
        assert!(keeps(
            plane.distances([Vec3::X; 3]).unwrap(),
            [0.4, 0.4, 0.4]
        ));
        assert!(
            plane
                .distances([Vec3::new(f32::NAN, 0.0, 0.0); 3])
                .is_none()
        );
        assert!(
            plane
                .distances([Vec3::X * f32::MAX; 3])
                .unwrap()
                .iter()
                .all(|d| d.is_finite() && *d > 0.0)
        );
    }
}
