//! Explicit, ephemeral world halfspaces for native CPU triangle rendering.
use std::{fmt, sync::Arc};

use tria_geometry::{MeshData, MeshHit, Ray, Topology};
use tria_math::{Mat4, Vec3};

use crate::raster::upper3_det;
use crate::{Draw, FieldIssue, Frame, FrameError, Material, ShadingModel};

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
        Some(represented_plane_values(self.normal, self.constant, world))
    }
}

fn represented_plane_values(normal: Vec3, constant: f32, world: [Vec3; 3]) -> [f64; 3] {
    world.map(|p| {
        f64::from(normal.x) * f64::from(p.x)
            + f64::from(normal.y) * f64::from(p.y)
            + f64::from(normal.z) * f64::from(p.z)
            + f64::from(constant)
    })
}

/// Perspective-correct sign at an existing sample. Its already validated,
/// positive perspective-weight sum can be omitted when comparing against
/// zero. Do not re-triangulate or alter the old shading/depth weights.
pub(crate) fn keeps(distances: [f64; 3], weights: [f32; 3]) -> bool {
    let [a, b, c] = distances;
    let [u, v, w] = weights.map(f64::from);
    a * u + b * v + c * w >= 0.0
}

const MAX_VOLUME_PLANES: usize = 6;
const MAX_DRAW_VOLUMES: usize = 256;

/// A world-space halfspace with no draw identity of its own.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CpuWorldClipPlane {
    /// Finite nonzero world normal; normalization is not required.
    pub normal: Vec3,
    /// Finite constant in the closed halfspace `normal.dot(world) + constant >= 0`.
    pub constant: f32,
}

/// A plane of [`Frame::clip_planes`].
pub type ClipPlane = CpuWorldClipPlane;

impl ClipPlane {
    pub(crate) fn validate(planes: &[Self]) -> Result<(), FrameError> {
        let refuse = |field, value, expected| {
            Err(FrameError::Lighting(FieldIssue {
                field,
                value,
                expected,
            }))
        };
        if planes.len() > Frame::MAX_CLIP_PLANES {
            return refuse("clip_planes.len()", planes.len() as f32, "at most 6 planes");
        }
        for plane in planes {
            let length = plane.normal.length();
            if !(length.is_finite() && length > 0.0) {
                return refuse(
                    "clip_planes.normal length",
                    length,
                    "a finite vector that is not zero, pointing to what is kept",
                );
            }
            if !plane.constant.is_finite() {
                return refuse("clip_planes.constant", plane.constant, "a finite number");
            }
        }
        Ok(())
    }
}

/// How a cut through a solid looks, see [`Frame::clip_caps`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ClipCaps {
    /// As the material of the mesh without its textures and without light of its own.
    Material,
    /// The same in this linear color.
    Color([f32; 3]),
}

/// Whether a material is that of a solid, which has an inside.
#[doc(hidden)]
#[must_use]
pub fn is_solid(material: &Material) -> bool {
    !material.double_sided
        && !material.transparent()
        && material.alpha_cutoff.is_none()
        && !matches!(material.shading_model, ShadingModel::CustomShader(..))
}

/// A frame whose solids show their insides, and what paints the cuts for each of its draws.
pub(crate) struct Capped {
    pub frame: Frame,
    pub caps: Vec<Option<Draw>>,
}

impl Capped {
    pub fn new(frame: &Frame) -> Option<Self> {
        let caps = frame.clip_caps.filter(|_| !frame.clip_planes.is_empty())?;
        let mut frame = frame.clone();
        let caps = frame.draws.iter_mut().map(|draw| {
            if draw.mesh.topology() != Topology::TriangleList || !is_solid(&draw.material) {
                return None;
            }
            let mut material = Material::clone(&draw.material);
            material.double_sided = true;
            draw.material = Arc::new(material.clone());
            material.texture = None;
            material.normal_texture = None;
            material.metallic_roughness_texture = None;
            material.occlusion_texture = None;
            material.emissive_texture = None;
            material.emissive = [0.0; 3];
            material.anisotropy = 0.0;
            if let ClipCaps::Color([r, g, b]) = caps {
                material.base_color = [r, g, b, 1.0];
            }
            let mut cap = draw.clone();
            cap.material = Arc::new(material);
            Some(cap)
        });
        let caps = caps.collect();
        Some(Self { frame, caps })
    }
}

/// What a pixel of a solid shows.
pub(crate) enum Inside {
    /// Its outside.
    No,
    /// Its inside, and no plane has cut it open on the way there.
    Uncut,
    /// Where the way of the eye enters the solid through a cut, and the direction out of it.
    Cut(Vec3, Vec3),
}

/// `view` leads from the point to the eye, which is `distance` away.
pub(crate) fn inside(
    planes: &[ClipPlane],
    [point, normal, winding, view]: [Vec3; 4],
    distance: f32,
) -> Inside {
    if normal.dot(winding) * view.dot(winding) >= 0.0 {
        return Inside::No;
    }
    // The plane that the way to the eye leaves the kept side of first.
    let ways = planes.iter().filter_map(|plane| {
        let fall = plane.normal.dot(view);
        let way = (plane.normal.dot(point) + plane.constant) / -fall;
        (fall < 0.0 && way < distance).then_some((way, plane.normal))
    });
    match ways.min_by(|a, b| a.0.total_cmp(&b.0)) {
        Some((way, normal)) => Inside::Cut(
            point + view * way,
            (-normal).try_normalize().unwrap_or(view),
        ),
        None => Inside::Uncut,
    }
}

/// The part of a ray on the side of all planes that is kept, which is one piece.
#[derive(Clone, Copy)]
pub(crate) struct KeptRay {
    /// Starts where that part does.
    pub ray: Ray,
    pub start: f32,
    pub end: f32,
}

impl KeptRay {
    /// `None` where all of the ray is cut away.
    pub fn new(planes: &[ClipPlane], ray: Ray) -> Option<Self> {
        let (mut start, mut end) = (0.0_f32, f32::INFINITY);
        for plane in planes {
            let from = plane.normal.dot(ray.origin()) + plane.constant;
            let climb = plane.normal.dot(ray.direction());
            if climb > 0.0 {
                start = start.max(-from / climb);
            } else if climb < 0.0 {
                end = end.min(from / -climb);
            } else if from < 0.0 {
                return None;
            }
        }
        if start > end {
            return None;
        }
        let ray = if start > 0.0 {
            Ray::new(ray.at(start), ray.direction())?
        } else {
            ray
        };
        Some(Self { ray, start, end })
    }

    /// The hit of [`Self::ray`] as one of the whole ray. `None` if it is behind a plane. A ray that
    /// is in a solid where it starts has met the filled cut there.
    pub fn hit(
        &self,
        mut hit: MeshHit,
        solid: bool,
        mesh: &MeshData,
        model: Mat4,
    ) -> Option<MeshHit> {
        if hit.distance > self.end - self.start {
            return None;
        }
        let from_within = || {
            let corners = &mesh.indices()[3 * hit.triangle..][..3];
            let [a, b, c] = [0, 1, 2].map(|i| {
                let corner = mesh.vertices()[corners[i] as usize].position;
                model.transform_point(corner).unwrap_or(corner)
            });
            let out = (b - a).cross(c - a).dot(self.ray.direction());
            out * upper3_det(model).signum() > 0.0
        };
        if solid && self.start > 0.0 && from_within() {
            hit.position = self.ray.origin();
            hit.distance = 0.0;
        }
        hit.distance += self.start;
        Some(hit)
    }
}

/// Whether a place in the world is on the side of all planes that is kept.
pub(crate) fn is_kept(planes: &[ClipPlane], at: Vec3) -> bool {
    planes
        .iter()
        .all(|plane| plane.normal.dot(at) + plane.constant >= 0.0)
}

/// The part of the way from `a` to `b` that the planes keep, as shares of it.
pub(crate) fn kept_part(planes: &[ClipPlane], a: Vec3, b: Vec3) -> Option<[f64; 2]> {
    let (mut from, mut to) = (0.0_f64, 1.0_f64);
    for plane in planes {
        let [a, b] = [a, b].map(|p| f64::from(plane.normal.dot(p) + plane.constant));
        if a < 0.0 && b < 0.0 {
            return None;
        } else if a < 0.0 {
            from = from.max(a / (a - b));
        } else if b < 0.0 {
            to = to.min(a / (a - b));
        }
    }
    (from <= to).then_some([from, to])
}

/// The planes of a frame where a camera has put everything, for what has no place in the world of
/// its own: sprites, wide lines and single pixels.
pub(crate) struct SeenPlanes(Vec<[f64; 4]>);

impl SeenPlanes {
    pub fn new(planes: &[ClipPlane], view_projection: Mat4) -> Self {
        let seen = |plane: &ClipPlane| {
            // What gives the same for a place in the world and for where the camera puts it.
            let n = plane.normal;
            let right = [n.x, n.y, n.z, plane.constant];
            let mut rows: [[f64; 5]; 4] = std::array::from_fn(|i| {
                std::array::from_fn(|k| match k {
                    4 => f64::from(right[i]),
                    _ => f64::from(view_projection.elements[4 * i + k]),
                })
            });
            for k in 0..4 {
                let largest = |a: &usize, b: &usize| {
                    let [a, b] = [a, b].map(|i| rows[*i][k].abs());
                    a.total_cmp(&b)
                };
                let pivot = (k..4).max_by(largest)?;
                rows.swap(k, pivot);
                let row = rows[k];
                // A camera that sees nothing.
                if row[k] == 0.0 {
                    return None;
                }
                for (i, other) in rows.iter_mut().enumerate() {
                    if i != k {
                        let by = other[k] / row[k];
                        for (v, own) in other.iter_mut().zip(row) {
                            *v -= by * own;
                        }
                    }
                }
            }
            Some(std::array::from_fn(|k| rows[k][4] / rows[k][k]))
        };
        Self(planes.iter().filter_map(seen).collect())
    }

    /// Whether a pixel shows something kept, by its place in clip space with a positive W.
    pub fn keep(&self, clip: [f32; 4]) -> bool {
        self.0.iter().all(|plane| side(plane, clip) >= 0.0)
    }

    /// Cuts triangles, three corners each, and leaves what is kept in their order.
    pub fn cut<T: Copy>(
        &self,
        corners: Vec<T>,
        clip: impl Fn(&T) -> [f32; 4],
        mix: impl Fn(&T, &T, f64) -> T,
    ) -> Vec<T> {
        self.0.iter().fold(corners, |corners, plane| {
            let mut kept = Vec::with_capacity(corners.len());
            for corners in corners.as_chunks::<3>().0 {
                let sides = corners.each_ref().map(|c| side(plane, clip(c)));
                if sides.iter().all(|side| *side >= 0.0) {
                    kept.extend_from_slice(corners);
                    continue;
                }
                let mut rest = Vec::with_capacity(4);
                for i in 0..3 {
                    let k = (i + 1) % 3;
                    if sides[i] >= 0.0 {
                        rest.push(corners[i]);
                    }
                    if (sides[i] < 0.0) != (sides[k] < 0.0) {
                        // The same point for both triangles at this edge, whichever way they go.
                        let [from, to] = if sides[i] < 0.0 { [k, i] } else { [i, k] };
                        let share = sides[from] / (sides[from] - sides[to]);
                        rest.push(mix(&corners[from], &corners[to], share));
                    }
                }
                for i in 2..rest.len() {
                    kept.extend([rest[0], rest[i - 1], rest[i]]);
                }
            }
            kept
        })
    }
}

fn side(plane: &[f64; 4], clip: [f32; 4]) -> f64 {
    plane.iter().zip(clip).map(|(a, b)| a * f64::from(b)).sum()
}

/// Whether the planes of a frame cut this draw.
pub(crate) fn cuts(frame: &Frame, draw: &Draw) -> bool {
    !frame.clip_planes.is_empty()
        && draw.mesh.topology() == Topology::TriangleList
        && !matches!(draw.material.shading_model, ShadingModel::CustomShader(..))
}

/// The planes of a frame for each of its draws of triangles.
pub(crate) fn of_frame(frame: &Frame) -> Vec<CpuDrawClipVolume<'_>> {
    if frame.clip_planes.is_empty() {
        return Vec::new();
    }
    let triangles = frame.draws.iter().enumerate().filter(|(_, draw)| {
        draw.mesh.topology() == Topology::TriangleList
            && !matches!(draw.material.shading_model, ShadingModel::CustomShader(..))
    });
    triangles
        .map(|(draw_index, _)| CpuDrawClipVolume {
            draw_index,
            planes: &frame.clip_planes,
            keep: CpuClipKeep::All,
        })
        .collect()
}

/// Combine the closed halfspaces of one section-volume request.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CpuClipKeep {
    /// Keep a sample only if every plane's represented value is nonnegative.
    All,
    /// Keep a sample if at least one plane's represented value is nonnegative.
    Any,
}

/// Borrowed, ephemeral section volume for one original triangle draw.
///
/// One to six finite, nonzero planes are required. Plane order is irrelevant;
/// repeated planes are permitted. This is a sample predicate, not new mesh
/// geometry or a persistent material clipping setting.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CpuDrawClipVolume<'a> {
    /// Original index in `Frame::draws`, before filtering or batching.
    pub draw_index: usize,
    /// Borrowed closed world halfspaces, one to six.
    pub planes: &'a [CpuWorldClipPlane],
    /// Keep the intersection or union of the halfspaces.
    pub keep: CpuClipKeep,
}

/// Rejected per-draw section-volume binding or ordinary framebuffer error.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuWorldClipVolumeError {
    /// More than 256 volume requests were supplied.
    TooManyVolumes {
        /// Supplied volume count.
        count: usize,
    },
    /// Draw ordinal outside the frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one volume refers to the same draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// Plane count is outside the inclusive range one to six.
    PlaneCount {
        /// Affected draw.
        draw_index: usize,
        /// Supplied plane count.
        count: usize,
    },
    /// A zero or nonfinite normal, or a nonfinite constant.
    InvalidPlane {
        /// Affected draw.
        draw_index: usize,
        /// Index of the invalid plane within that request.
        plane_index: usize,
    },
    /// Only triangle lists are supported.
    UnsupportedTopology {
        /// Affected draw.
        draw_index: usize,
    },
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuWorldClipVolumeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyVolumes { count } => write!(
                f,
                "world clipping permits at most {MAX_DRAW_VOLUMES} volumes, got {count}"
            ),
            Self::InvalidDraw { draw_index } => {
                write!(f, "world clipping draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate world clipping volume for draw {draw_index}")
            }
            Self::PlaneCount { draw_index, count } => write!(
                f,
                "world clipping draw {draw_index} requires 1 to {MAX_VOLUME_PLANES} planes, got {count}"
            ),
            Self::InvalidPlane {
                draw_index,
                plane_index,
            } => write!(
                f,
                "world clipping draw {draw_index}, plane {plane_index} requires a finite nonzero plane"
            ),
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

impl std::error::Error for CpuWorldClipVolumeError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuWorldClipVolumeError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

pub(crate) fn prepare_volumes<'a>(
    frame: &Frame,
    requests: &[CpuDrawClipVolume<'a>],
) -> Result<Vec<CpuDrawClipVolume<'a>>, CpuWorldClipVolumeError> {
    use CpuWorldClipVolumeError as Error;
    if requests.len() > MAX_DRAW_VOLUMES {
        return Err(Error::TooManyVolumes {
            count: requests.len(),
        });
    }
    let mut volumes = Vec::new();
    volumes
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    for &volume in requests {
        let draw_index = volume.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        let count = volume.planes.len();
        if !(1..=MAX_VOLUME_PLANES).contains(&count) {
            return Err(Error::PlaneCount { draw_index, count });
        }
        if draw.mesh.topology() != Topology::TriangleList {
            return Err(Error::UnsupportedTopology { draw_index });
        }
        for (plane_index, plane) in volume.planes.iter().enumerate() {
            if !plane.normal.is_finite()
                || plane.normal == Vec3::ZERO
                || !plane.constant.is_finite()
            {
                return Err(Error::InvalidPlane {
                    draw_index,
                    plane_index,
                });
            }
        }
        volumes.push(volume);
    }
    volumes.sort_unstable_by_key(|volume| volume.draw_index);
    if let Some(pair) = volumes
        .windows(2)
        .find(|p| p[0].draw_index == p[1].draw_index)
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index,
        });
    }
    Ok(volumes)
}

pub(crate) fn volume_for_draw<'a>(
    volumes: &[CpuDrawClipVolume<'a>],
    draw_index: usize,
) -> Option<CpuDrawClipVolume<'a>> {
    volumes
        .binary_search_by_key(&draw_index, |volume| volume.draw_index)
        .ok()
        .map(|i| volumes[i])
}

/// Stack-bounded, widened plane values for one existing clipped triangle.
pub(crate) struct VolumeDistances {
    values: [[f64; 3]; MAX_VOLUME_PLANES],
    count: usize,
    keep: CpuClipKeep,
}

impl CpuDrawClipVolume<'_> {
    pub(crate) fn distances(self, world: [Vec3; 3]) -> Option<VolumeDistances> {
        if world.iter().any(|p| !p.is_finite()) {
            return None;
        }
        // The request was already admitted by prepare_volumes, so at most
        // six triplets can be needed. Share the legacy one-plane arithmetic.
        let mut values = [[0.0; 3]; MAX_VOLUME_PLANES];
        for (out, plane) in values.iter_mut().zip(self.planes) {
            *out = represented_plane_values(plane.normal, plane.constant, world);
        }
        Some(VolumeDistances {
            values,
            count: self.planes.len(),
            keep: self.keep,
        })
    }
}

impl VolumeDistances {
    pub(crate) fn keeps(&self, weights: [f32; 3]) -> bool {
        let values = &self.values[..self.count];
        match self.keep {
            CpuClipKeep::All => values.iter().all(|&d| keeps(d, weights)),
            CpuClipKeep::Any => values.iter().any(|&d| keeps(d, weights)),
        }
    }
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
