//! Lines with a width, points with a size and sprites, as triangles that face the camera.
//!
//! No graphics interface has lines wider than a pixel everywhere, so both renderers draw the
//! triangles of [`Frame::flat_triangles`] and agree on every corner.
use std::collections::{HashMap, hash_map::Entry};

use tria_geometry::{MeshData, Topology};
use tria_math::{Mat4, Vec3};

use crate::error::{FieldIssue, Span, check};
use crate::raster::deform_vertices;
use crate::world_clip::SeenPlanes;
use crate::{Draw, Frame, Material};

/// What the size of a line or point is measured in.
#[derive(Clone, Copy, Debug, Default, Eq, Hash, PartialEq)]
pub enum SizeUnit {
    /// Pixels of the image, at any distance from the camera.
    Pixels,
    /// World units, so that far things look smaller. On screen nothing gets thinner than a pixel.
    #[default]
    World,
}

/// Width and dashes of a line mesh, see [`Material::line`].
///
/// The line is a flat band that faces the camera. Where consecutive segments of the index list
/// share a vertex they meet in a mitered corner, a sharp one is round, and free ends are cut
/// straight. A see-through line is even along its length, but covers itself twice where it
/// crosses itself or turns by more than 120 degrees. Without `line` a line mesh is one pixel
/// wide.
///
/// ```
/// use tria_render::{LineStyle, Material};
/// let dashed = Material {
///     line: Some(LineStyle { width: 4.0, dash: 0.2, gap: 0.1, ..Default::default() }),
///     ..Default::default()
/// };
/// assert!(dashed.validate().is_ok());
/// ```
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct LineStyle {
    /// Width across the line (`> 0.0`, default `1.0`), not scaled by the node.
    pub width: f32,
    /// Unit of `width` (default [`SizeUnit::Pixels`]).
    pub units: SizeUnit,
    /// Length of a dash in world units along the line (`>= 0.0`, default `0.0` for a solid
    /// line). The pattern runs on through consecutive segments that share a vertex. Dashes much
    /// smaller than a pixel are drawn as fewer, longer ones.
    pub dash: f32,
    /// Length of the gap after each dash in world units (`>= 0.0`, default `0.0`).
    pub gap: f32,
    /// World units by which the pattern has moved on at the start of the line (default `0.0`).
    /// Change it over time to let the dashes walk.
    pub dash_offset: f32,
}

impl Default for LineStyle {
    fn default() -> Self {
        Self {
            width: 1.0,
            units: SizeUnit::Pixels,
            dash: 0.0,
            gap: 0.0,
            dash_offset: 0.0,
        }
    }
}

/// Size and placement of the picture that a point mesh shows at every point, see
/// [`Material::point`].
///
/// A mesh with one point is a sprite. The picture is [`Material::texture`], or a rectangle in the
/// color of the material, and faces the camera. Without `point` a point mesh shows single
/// pixels.
///
/// ```
/// use tria_render::{Material, PointStyle, SizeUnit};
/// // A tree that stands on its node: the lower edge of the picture is at the point.
/// let tree = Material {
///     point: Some(PointStyle { size: [2.0, 3.0], anchor: [0.5, 1.0], ..Default::default() }),
///     alpha_cutoff: Some(0.5),
///     ..Default::default()
/// };
/// // A round marker of the same size at any distance needs a picture of a disc and `blend`.
/// let marker = PointStyle { size: [24.0; 2], units: SizeUnit::Pixels, ..Default::default() };
/// assert!(tree.validate().is_ok() && marker.size[0] == 24.0);
/// ```
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PointStyle {
    /// Width and height (`> 0.0`, default `1.0`). In world units the X and Y scale of the node
    /// multiply it.
    pub size: [f32; 2],
    /// Unit of `size` (default [`SizeUnit::World`]).
    pub units: SizeUnit,
    /// Counter-clockwise turn on the screen around the point in radians (default `0.0`).
    pub rotation: f32,
    /// Texture coordinate of the picture that lies on the point (default `[0.5, 0.5]`, the
    /// middle). `[0.5, 1.0]` is the middle of the lower edge.
    pub anchor: [f32; 2],
}

impl Default for PointStyle {
    fn default() -> Self {
        Self {
            size: [1.0; 2],
            units: SizeUnit::World,
            rotation: 0.0,
            anchor: [0.5; 2],
        }
    }
}

/// Corner of a triangle in [`Frame::flat_triangles`].
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct FlatVertex {
    /// Position in clip space.
    pub clip: [f32; 4],
    /// Linear RGBA: base color times vertex color.
    pub color: [f32; 4],
    /// Where to read [`Material::texture`], [`Material::base_color_uv`] included.
    pub uv: [f32; 2],
}

pub(crate) fn validate(m: &Material) -> Result<(), FieldIssue> {
    if let Some(line) = &m.line {
        check(&[
            ("line.width", line.width, Span::Positive),
            ("line.dash", line.dash, Span::NonNegative),
            ("line.gap", line.gap, Span::NonNegative),
            ("line.dash_offset", line.dash_offset, Span::Finite),
        ])?;
    }
    if let Some(point) = &m.point {
        check(&[
            ("point.size[0]", point.size[0], Span::Positive),
            ("point.size[1]", point.size[1], Span::Positive),
            ("point.rotation", point.rotation, Span::Finite),
            ("point.anchor[0]", point.anchor[0], Span::Finite),
            ("point.anchor[1]", point.anchor[1], Span::Finite),
        ])?;
    }
    Ok(())
}

/// How far the picture of a line or point reaches beyond the positions of its mesh, and in
/// which unit. `None` for everything that is drawn as its mesh.
pub(crate) fn spread(mesh: &MeshData, m: &Material, model: Mat4) -> Option<(f32, SizeUnit)> {
    spread_at_least(mesh, m, model, 0.0)
}

/// Conservative reach after a minimum width/size in the style's own units.
/// The public physical spread stays unchanged; Stage alone supplies a world
/// pixel floor when its camera can bound one without a viewport.
pub(crate) fn spread_at_least(
    mesh: &MeshData,
    m: &Material,
    model: Mat4,
    minimum: f32,
) -> Option<(f32, SizeUnit)> {
    match (mesh.topology(), &m.line, &m.point) {
        // A miter is at most twice as long as half the width.
        (Topology::LineList, Some(line), _) => Some((
            if minimum == 0.0 {
                line.width
            } else {
                line.width.max(minimum)
            },
            line.units,
        )),
        (Topology::PointList, _, Some(point)) => {
            let scale = point_scale(point, model);
            let [x, y] = [0, 1].map(|k| {
                let anchor = point.anchor[k];
                let reach = anchor.abs().max((1.0 - anchor).abs());
                if minimum == 0.0 {
                    // Keep the existing physical spread arithmetic.
                    reach * point.size[k] * scale[k]
                } else {
                    reach * (point.size[k] * scale[k]).max(minimum)
                }
            });
            Some((x.hypot(y), point.units))
        }
        _ => None,
    }
}

fn point_scale(point: &PointStyle, model: Mat4) -> [f32; 2] {
    let e = model.elements;
    match point.units {
        SizeUnit::Pixels => [1.0; 2],
        SizeUnit::World => [0, 4].map(|c| Vec3::new(e[c], e[c + 1], e[c + 2]).length()),
    }
}

impl Draw {
    /// How far the picture of a line or point reaches beyond the positions of its mesh, and in
    /// which unit. `None` for triangles, and for lines and points without a style.
    #[must_use]
    pub fn spread(&self) -> Option<(f32, SizeUnit)> {
        spread(&self.mesh, &self.material, self.model)
    }
}

impl Frame {
    /// Triangles of a line or point mesh whose material has a [`LineStyle`] or [`PointStyle`],
    /// three vertices each, for an image of this size. `None` for every other draw.
    ///
    /// Draw them without culling, in this order, in the color of the vertex times the texture
    /// plus the emissive light of the material. They ignore lights and fog, as lines of one
    /// pixel do. This work is done for every image, so it suits thousands of segments and
    /// points rather than millions.
    #[must_use]
    pub fn flat_triangles(
        &self,
        draw: &Draw,
        view_projection: Mat4,
        [width, height]: [u32; 2],
    ) -> Option<Vec<FlatVertex>> {
        let m = &draw.material;
        spread(&draw.mesh, m, draw.model)?;
        let e = view_projection.elements;
        let view = View {
            size: [width as f32, height as f32],
            per_unit: Vec3::new(e[1], e[5], e[9]).length() * 0.5 * height as f32,
        };
        let colors = draw.mesh.colors();
        let vertices = draw.mesh.vertices();
        let ends: Vec<End> = deform_vertices(self, draw)
            .into_iter()
            .enumerate()
            .map(|(i, (position, ..))| {
                let world = draw.model.transform_point(position).unwrap_or(position);
                let tint = colors.map_or([1.0; 4], |c| c[i]);
                End {
                    world,
                    vertex: FlatVertex {
                        clip: view_projection.transform_vec4([world.x, world.y, world.z, 1.0]),
                        color: std::array::from_fn(|k| m.base_color[k] * tint[k]),
                        uv: m.base_color_uv.apply(vertices[i].uv),
                    },
                }
            })
            .collect();
        let mut out = Vec::new();
        let indices = draw.mesh.indices();
        match (draw.mesh.topology(), &m.line, &m.point) {
            (Topology::LineList, Some(style), _) => {
                // A world-width stroke uses the same isotropic view-plane
                // magnification as a world-sized billboard. Keep its
                // endpoint, width floor, clipping and dash arithmetic.
                let view = if style.units == SizeUnit::World {
                    View {
                        per_unit: world_flat_subview_per_unit(
                            self,
                            view_projection,
                            [width, height],
                        )
                        .unwrap_or(view.per_unit),
                        ..view
                    }
                } else {
                    view
                };
                stroke(view, style, &ends, indices.as_chunks::<2>().0, &mut out);
            }
            (Topology::PointList, _, Some(style)) => {
                // A perspective subview shifts the center through P[8]/P[9],
                // not the focal scale of an ordinary world-sized billboard.
                // Keep pixel-sized points and unsupported cameras on the
                // existing combined-row norm path.
                let view = if style.units == SizeUnit::World {
                    View {
                        per_unit: world_flat_subview_per_unit(
                            self,
                            view_projection,
                            [width, height],
                        )
                        .unwrap_or(view.per_unit),
                        ..view
                    }
                } else {
                    view
                };
                let scale = point_scale(style, draw.model);
                let size = [style.size[0] * scale[0], style.size[1] * scale[1]];
                let uv = |u, v| m.base_color_uv.apply([u, v]);
                let picture = [uv(0.0, 0.0), uv(1.0, 0.0), uv(1.0, 1.0), uv(0.0, 1.0)];
                let picture = Picture {
                    style,
                    size,
                    uv: picture,
                };
                for i in indices {
                    picture.place(view, &ends[*i as usize].vertex, &mut out);
                }
            }
            _ => {}
        }
        if !self.clip_planes.is_empty() {
            let planes = SeenPlanes::new(&self.clip_planes, view_projection);
            out = planes.cut(out, |v| v.clip, at);
        }
        Some(out)
    }
}

// Only separately represented, ordinary unjittered perspective cameras
// with matched effective pixel aspect use this correction. The combined
// VP Y row contains p5*up + p9*back; its norm increases when the subview
// shifts vertically even though the local view-plane magnification is p5.
fn world_flat_subview_per_unit(
    frame: &Frame,
    view_projection: Mat4,
    [width, height]: [u32; 2],
) -> Option<f32> {
    let p = frame.unjittered_projection_matrix().elements;
    if p[9] == 0.
        || width == 0
        || height == 0
        || view_projection != frame.view_projection
        || !view_projection.is_finite()
        || !crate::refraction::canonical_camera_pose(frame)
        || p[10] >= -1.
        || p[14] >= 0.
        || p[11] != -1.
        || p[15] != 0.
        || [p[1], p[2], p[3], p[4], p[6], p[7], p[12], p[13]]
            .into_iter()
            .any(|v| v != 0.)
    {
        return None;
    }
    // Bounded represented focal and shift terms. Preserve the original
    // conservative legacy route rather than inferring arbitrary projective
    // geometry, reversed axes, or an extreme camera/profile.
    const LIMIT: f64 = 1024.;
    let focal = [f64::from(p[0]), f64::from(p[5])];
    if focal
        .into_iter()
        .any(|v| !(1. / LIMIT..=LIMIT).contains(&v))
        || [p[8], p[9]].into_iter().zip(focal).any(|(shift, f)| {
            (shift != 0. && !shift.is_normal()) || (f64::from(shift) / f).abs() > LIMIT
        })
    {
        return None;
    }
    // Existing flat geometry expands in isotropic pixel units. Only
    // admit X/Y world-to-pixel scales that agree within the represented
    // f32 camera-aspect rounding budget; no new stretched-viewport policy.
    let x = focal[0] * f64::from(width);
    let y = focal[1] * f64::from(height);
    if (x - y).abs() > 8. * f64::from(f32::EPSILON) * x.max(y) {
        return None;
    }
    let per_unit = p[5] * 0.5 * height as f32;
    per_unit.is_normal().then_some(per_unit)
}

/// A vertex of the mesh in the image.
#[derive(Clone, Copy)]
struct End {
    world: Vec3,
    vertex: FlatVertex,
}

#[derive(Clone, Copy)]
struct View {
    size: [f32; 2],
    /// Pixels that one world unit covers where clip W is 1.
    per_unit: f32,
}

impl View {
    /// Position in pixels from the top left.
    fn pixel(&self, clip: [f32; 4]) -> [f32; 2] {
        [
            (0.5 + 0.5 * clip[0] / clip[3]) * self.size[0],
            (0.5 - 0.5 * clip[1] / clip[3]) * self.size[1],
        ]
    }

    /// Pixels in one `unit` at this depth.
    fn pixels_in(&self, unit: SizeUnit, clip: [f32; 4]) -> f32 {
        match unit {
            SizeUnit::Pixels => 1.0,
            SizeUnit::World => self.per_unit / clip[3],
        }
    }

    /// The vertex moved to the right and down in the image, at the same depth.
    fn moved(&self, v: &FlatVertex, [right, down]: [f32; 2]) -> FlatVertex {
        let [x, y, z, w] = v.clip;
        FlatVertex {
            clip: [
                x + 2.0 * right / self.size[0] * w,
                y - 2.0 * down / self.size[1] * w,
                z,
                w,
            ],
            ..*v
        }
    }
}

/// Adds a quad, unless a number in it is too large.
fn quad(corners: [FlatVertex; 4], out: &mut Vec<FlatVertex>) {
    if corners.iter().flat_map(|v| v.clip).all(f32::is_finite) {
        let [a, b, c, d] = corners;
        out.extend([a, b, c, a, c, d]);
    }
}

struct Picture<'a> {
    style: &'a PointStyle,
    size: [f32; 2],
    /// Texture coordinates of the corners from the top left on clockwise.
    uv: [[f32; 2]; 4],
}

impl Picture<'_> {
    fn place(&self, view: View, center: &FlatVertex, out: &mut Vec<FlatVertex>) {
        let [_, _, z, w] = center.clip;
        // The quad has one depth, so it is in range as a whole or not at all.
        if !(w > 0.0 && (0.0..=w).contains(&z)) {
            return;
        }
        let unit = view.pixels_in(self.style.units, center.clip);
        let size = self.size.map(|s| (s * unit).max(1.0));
        let (sin, cos) = self.style.rotation.sin_cos();
        let corners = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]];
        let corner = |i: usize| {
            let [x, y] = [0, 1].map(|k: usize| (corners[i][k] - self.style.anchor[k]) * size[k]);
            FlatVertex {
                uv: self.uv[i],
                ..view.moved(center, [x * cos + y * sin, y * cos - x * sin])
            }
        };
        quad(std::array::from_fn(corner), out);
    }
}

/// Cosine of the sharpest turn with a mitered corner, 120 degrees. The tip is then at twice half
/// the width.
const SHARPEST: f32 = -0.5;
/// Half widths in pixels below which a notch at a corner cannot be seen.
const FINE: f32 = 0.75;
/// Dashes of one segment. A longer row than this ends solid.
const MOST_DASHES: usize = 1 << 14;

/// One line segment that can be seen, with a parameter from 0 at its start to 1 at its end.
struct Segment {
    ends: [FlatVertex; 2],
    /// Part inside the view.
    seen: [f64; 2],
    /// Unit direction in the image.
    along: [f32; 2],
    /// Pixels of the part that is seen.
    pixels: f32,
    /// Distance from the start of the line to the start and the end, in world units.
    travelled: [f64; 2],
    /// Offset from the line to its left side at each end, where it meets a neighbor in a miter.
    miters: [Option<[f32; 2]>; 2],
    /// Starts where the segment before it in the list ends.
    follows: bool,
}

fn at(a: &FlatVertex, b: &FlatVertex, t: f64) -> FlatVertex {
    let mix = |a: f32, b: f32| (f64::from(a) * (1.0 - t) + f64::from(b) * t) as f32;
    FlatVertex {
        clip: std::array::from_fn(|k| mix(a.clip[k], b.clip[k])),
        color: std::array::from_fn(|k| mix(a.color[k], b.color[k])),
        uv: std::array::from_fn(|k| mix(a.uv[k], b.uv[k])),
    }
}

/// Cuts off the part of `range` where a value that runs from `a` to `b` is negative.
fn cut(range: &mut [f64; 2], a: f32, b: f32) {
    let (a, b) = (f64::from(a), f64::from(b));
    if a < 0.0 && b < 0.0 {
        range[1] = -1.0;
    } else if a < 0.0 {
        range[0] = range[0].max(a / (a - b));
    } else if b < 0.0 {
        range[1] = range[1].min(a / (a - b));
    }
}

fn half_width(view: View, style: &LineStyle, clip: [f32; 4]) -> f32 {
    // Half a pixel to each side always covers a pixel in every column or row.
    (0.5 * style.width * view.pixels_in(style.units, clip)).max(0.5)
}

/// The part of a segment inside the view and somewhat beyond, or nothing.
fn visible(view: View, style: &LineStyle, a: &FlatVertex, b: &FlatVertex) -> Option<[f64; 2]> {
    let mut seen = [0.0, 1.0];
    let [p, q] = [a.clip, b.clip];
    if !p.iter().chain(&q).all(|v| v.is_finite()) {
        return None;
    }
    cut(&mut seen, p[2], q[2]);
    cut(&mut seen, p[3] - p[2], q[3] - q[2]);
    if seen[0] >= seen[1] {
        return None;
    }
    let near = seen.map(|t| at(a, b, t).clip);
    if near.iter().any(|c| c[3] <= 0.0) {
        return None;
    }
    // Corners reach out by twice half the width.
    let reach = near.map(|c| 2.0 * half_width(view, style, c) + 2.0);
    let reach = reach[0].max(reach[1]);
    for k in 0..2 {
        let room = 1.0 + 2.0 * reach / view.size[k];
        cut(&mut seen, p[3] * room + p[k], q[3] * room + q[k]);
        cut(&mut seen, p[3] * room - p[k], q[3] * room - q[k]);
    }
    (seen[0] < seen[1]).then_some(seen)
}

/// Left offset of the corner between two directions for half a width of one, and how far the
/// corner reaches back into both segments.
fn miter(a: [f32; 2], b: [f32; 2]) -> Option<([f32; 2], f32)> {
    let cos = a[0] * b[0] + a[1] * b[1];
    let sin = a[0] * b[1] - a[1] * b[0];
    (cos > SHARPEST).then(|| {
        let share = 1.0 / (1.0 + cos);
        let left = [(a[1] + b[1]) * share, -(a[0] + b[0]) * share];
        (left, sin.abs() * share)
    })
}

fn stroke(
    view: View,
    style: &LineStyle,
    ends: &[End],
    lines: &[[u32; 2]],
    out: &mut Vec<FlatVertex>,
) {
    let mut segments: Vec<Segment> = Vec::with_capacity(lines.len());
    // Vertex and distance where the last segment ended, and whether it was seen up to there.
    let mut last: Option<(Vec3, f64, bool)> = None;
    for ids in lines {
        let [a, b] = ids.map(|i| &ends[i as usize]);
        let (start, unbroken) = match last {
            Some((end, distance, seen)) if end == a.world => (distance, seen),
            _ => (0.0, false),
        };
        let end = start + f64::from((b.world - a.world).length());
        let seen = visible(view, style, &a.vertex, &b.vertex);
        let line = seen.map(|seen| {
            let [p, q] = seen.map(|t| view.pixel(at(&a.vertex, &b.vertex, t).clip));
            let along = [q[0] - p[0], q[1] - p[1]];
            (seen, along, along[0].hypot(along[1]))
        });
        match line {
            Some((seen, along, pixels)) if pixels > 1e-4 => {
                segments.push(Segment {
                    ends: [a.vertex, b.vertex],
                    seen,
                    along: along.map(|v| v / pixels),
                    pixels,
                    travelled: [start, end],
                    miters: [None; 2],
                    follows: unbroken && seen[0] == 0.0,
                });
                last = Some((b.world, end, seen[1] == 1.0));
            }
            // Seen from its end a segment is a dot, and its neighbors still meet there.
            Some(([_, 1.0], ..)) => last = Some((b.world, end, unbroken)),
            _ => last = Some((b.world, end, false)),
        }
    }

    join(view, style, &mut segments);
    for segment in &segments {
        segment.draw(view, style, out);
    }
    round_corners(view, style, &segments, out);
}

/// Gives neighbors in the list a common corner, and the first and last of a closed line too.
fn join(view: View, style: &LineStyle, segments: &mut [Segment]) {
    let meet = |segments: &mut [Segment], first: usize, second: usize| {
        let (a, b) = (&segments[first], &segments[second]);
        let half = half_width(view, style, b.ends[0].clip);
        let Some((left, back)) = miter(a.along, b.along) else {
            return;
        };
        // Two corners may not cross within one segment.
        if back * half <= 0.5 * a.pixels.min(b.pixels) {
            let left = Some(left.map(|v| v * half));
            segments[first].miters[1] = left;
            segments[second].miters[0] = left;
        }
    };
    let mut first = 0;
    for i in 0..segments.len() {
        if segments[i].follows {
            meet(segments, i - 1, i);
        } else {
            first = i;
        }
        let ends_here = segments.get(i + 1).is_none_or(|next| !next.follows);
        let closed = segments[i].ends[1].clip == segments[first].ends[0].clip;
        let whole = segments[i].seen[1] == 1.0 && segments[first].seen[0] == 0.0;
        if ends_here && i > first + 1 && closed && whole {
            meet(segments, i, first);
        }
    }
}

impl LineStyle {
    /// Whether the line shows at this distance from its start.
    fn shows(&self, distance: f64) -> bool {
        let (dash, period) = (f64::from(self.dash), self.period());
        !self.dashed() || (distance + f64::from(self.dash_offset)).rem_euclid(period) < dash
    }

    fn dashed(&self) -> bool {
        self.dash > 0.0 && self.gap > 0.0
    }

    fn period(&self) -> f64 {
        f64::from(self.dash) + f64::from(self.gap)
    }
}

impl Segment {
    fn draw(&self, view: View, style: &LineStyle, out: &mut Vec<FlatVertex>) {
        let [from, to] = self.travelled;
        let length = to - from;
        if !style.dashed() || length <= 0.0 {
            return self.band(view, style, self.seen, out);
        }
        let (dash, period) = (f64::from(style.dash), style.period());
        let begin = from + f64::from(style.dash_offset);
        // From the pattern to the segment and back.
        let parameter = |distance: f64| (distance - begin) / length;
        let mut k = ((begin + self.seen[0] * length) / period).floor();
        for _ in 0..MOST_DASHES {
            let start = parameter(k * period);
            if start >= self.seen[1] {
                return;
            }
            // Draw several periods as one where they are smaller than a pixel.
            let here = start.max(self.seen[0]);
            let next = (here + period / length).min(self.seen[1]);
            let [p, q] = [here, next].map(|t| view.pixel(self.at(t).clip));
            let share = (next - here) * length / period;
            let pixels = f64::from((q[0] - p[0]).hypot(q[1] - p[1])) / share.max(1e-9);
            let together = (1.0 / pixels.max(1e-9)).ceil().clamp(1.0, 1e9);
            let end = parameter(k * period + dash * together);
            self.band(view, style, [here, end.min(self.seen[1])], out);
            k += together;
        }
        let rest = parameter(k * period).max(self.seen[0]);
        self.band(view, style, [rest, self.seen[1]], out);
    }

    fn at(&self, t: f64) -> FlatVertex {
        at(&self.ends[0], &self.ends[1], t)
    }

    /// The part of the line between two parameters.
    fn band(&self, view: View, style: &LineStyle, [from, to]: [f64; 2], out: &mut Vec<FlatVertex>) {
        if from >= to {
            return;
        }
        let side = |t: f64, end: usize| {
            let middle = self.at(t);
            let half = half_width(view, style, middle.clip);
            let straight = [self.along[1] * half, -self.along[0] * half];
            let left = self.miters[end].filter(|_| t == end as f64);
            let left = left.unwrap_or(straight);
            [
                view.moved(&middle, left),
                view.moved(&middle, left.map(|v| -v)),
            ]
        };
        let ([a, b], [d, c]) = (side(from, 0), side(to, 1));
        quad([a, b, c, d], out);
    }
}

/// Fills the notch between lines that meet without a miter with a disc.
fn round_corners(view: View, style: &LineStyle, segments: &[Segment], out: &mut Vec<FlatVertex>) {
    // Whether the line shows at a corner that waits for a second line, `None` once it is round.
    let mut corners: HashMap<[u32; 4], Option<bool>> = HashMap::new();
    for segment in segments {
        for (end, vertex) in segment.ends.iter().enumerate() {
            let inside = segment.seen[end] == end as f64;
            let straight = inside && segment.miters[end].is_none();
            if !straight || half_width(view, style, vertex.clip) <= FINE {
                continue;
            }
            let shown = style.shows(segment.travelled[end]);
            match corners.entry(vertex.clip.map(f32::to_bits)) {
                Entry::Vacant(first) => {
                    first.insert(Some(shown));
                }
                Entry::Occupied(mut known) => {
                    if known.get().is_some_and(|before| before || shown) {
                        known.insert(None);
                        disc(view, style, vertex, out);
                    }
                }
            }
        }
    }
}

fn disc(view: View, style: &LineStyle, center: &FlatVertex, out: &mut Vec<FlatVertex>) {
    let radius = half_width(view, style, center.clip);
    // Chords stay within a quarter of a pixel of the circle.
    let step = (1.0 - 0.25 / radius).clamp(0.5, 1.0).acos() * 2.0;
    let count = (std::f32::consts::TAU / step).ceil().clamp(8.0, 64.0) as usize;
    let rim = |i: usize| {
        let angle = (i % count) as f32 / count as f32 * std::f32::consts::TAU;
        view.moved(center, [radius * angle.cos(), radius * angle.sin()])
    };
    for i in 0..count {
        let corner = [*center, rim(i), rim(i + 1)];
        if corner.iter().flat_map(|v| v.clip).all(f32::is_finite) {
            out.extend(corner);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Arc;
    use tria_geometry::Vertex;
    use tria_scene::{Node, Scene};

    const SIZE: [u32; 2] = [100, 100];

    fn mesh(points: &[[f32; 3]], indices: &[u32], topology: Topology) -> MeshData {
        let vertices = points.iter().map(|p| Vertex {
            position: Vec3::from_array(*p),
            normal: Vec3::ZERO,
            uv: [0.0; 2],
        });
        let vertices = vertices.collect();
        MeshData::from_vertices_with_topology(vertices, indices.to_vec(), topology).unwrap()
    }

    fn triangles_in(vp: Mat4, mesh: MeshData, material: Material) -> Vec<FlatVertex> {
        let node = Scene::new().add_root(Node::new("flat")).unwrap();
        let draw = Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap();
        let frame = Frame::new(vp, Vec3::Z);
        frame.flat_triangles(&draw, vp, SIZE).unwrap()
    }

    /// Without a camera one world unit is 50 pixels, and (0, 0) is the middle of the image.
    fn line(points: &[[f32; 3]], indices: &[u32], style: LineStyle) -> Vec<FlatVertex> {
        let material = Material {
            line: Some(style),
            ..Default::default()
        };
        let mesh = mesh(points, indices, Topology::LineList);
        triangles_in(Mat4::IDENTITY, mesh, material)
    }

    fn has(out: &[FlatVertex], x: f32, y: f32) -> usize {
        let near = |v: &&FlatVertex| (v.clip[0] - x).abs() < 1e-5 && (v.clip[1] - y).abs() < 1e-5;
        out.iter().filter(near).count()
    }

    /// Left and right end of every quad of a level line.
    fn spans(out: &[FlatVertex]) -> Vec<[f32; 2]> {
        let quads = out.as_chunks::<6>().0.iter();
        quads.map(|q| [q[0].clip[0], q[2].clip[0]]).collect()
    }

    fn close(a: &[[f32; 2]], b: &[[f32; 2]]) {
        let near = |(a, b): (&[f32; 2], &[f32; 2])| (0..2).all(|k| (a[k] - b[k]).abs() < 1e-5);
        assert!(a.len() == b.len() && a.iter().zip(b).all(near), "{a:?}");
    }

    #[test]
    fn width_is_measured_in_pixels_or_world_units() {
        let ends = [[-0.5, 0.0, 0.5], [0.5, 0.0, 0.5]];
        let pixels = LineStyle {
            width: 4.0,
            ..Default::default()
        };
        // 2 of 50 pixels to each side are 0.04.
        let out = line(&ends, &[0, 1], pixels);
        assert_eq!(out.len(), 6);
        for (x, y) in [(-0.5, 0.04), (-0.5, -0.04), (0.5, 0.04), (0.5, -0.04)] {
            assert!(has(&out, x, y) > 0, "{out:?}");
        }
        let world = LineStyle {
            width: 0.3,
            units: SizeUnit::World,
            ..Default::default()
        };
        let out = line(&ends, &[0, 1], world);
        assert!(has(&out, -0.5, 0.15) > 0 && has(&out, 0.5, -0.15) > 0);
        // Never thinner than one pixel, half of one is 0.01.
        let thin = LineStyle {
            width: 1e-6,
            ..world
        };
        assert!(has(&line(&ends, &[0, 1], thin), 0.5, 0.01) > 0);

        // At distance 2 a camera with a field of view of 90 degrees shows 4 units in 100
        // pixels, so half of 0.4 units are 5 pixels and 0.1 in the image.
        let camera = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, 1.0, 9.0).unwrap();
        let away = mesh(
            &[[-1.0, 0.0, -2.0], [1.0, 0.0, -2.0]],
            &[0, 1],
            Topology::LineList,
        );
        let material = Material {
            line: Some(LineStyle {
                width: 0.4,
                ..world
            }),
            ..Default::default()
        };
        let out = triangles_in(camera, away, material);
        let top = out[0].clip[1] / out[0].clip[3];
        assert!((top - 0.1).abs() < 1e-5, "{top}");
    }

    #[test]
    fn neighbors_share_the_corners_of_a_miter() {
        let style = LineStyle {
            width: 10.0,
            ..Default::default()
        };
        let bend = [[-0.5, 0.0, 0.5], [0.0, 0.0, 0.5], [0.0, 0.5, 0.5]];
        // Right, then up: the outer corner is at (0.1, -0.1), the inner one at (-0.1, 0.1).
        let out = line(&bend, &[0, 1, 1, 2], style);
        assert_eq!(out.len(), 12);
        for (x, y) in [(0.1, -0.1), (-0.1, 0.1)] {
            let (first, second) = out.split_at(6);
            assert!(has(first, x, y) > 0 && has(second, x, y) > 0, "{out:?}");
        }
        // A closed square has four miters, so its first corner is one too.
        let square = [
            [-0.5, -0.5, 0.5],
            [0.5, -0.5, 0.5],
            [0.5, 0.5, 0.5],
            [-0.5, 0.5, 0.5],
        ];
        let out = line(&square, &[0, 1, 1, 2, 2, 3, 3, 0], style);
        assert_eq!(out.len(), 24);
        for (x, y) in [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)] {
            assert!(has(&out, 0.6 * x, 0.6 * y) > 0 && has(&out, 0.4 * x, 0.4 * y) > 0);
        }
        // Turning back by more than 120 degrees ends in a disc instead.
        let sharp = [[-0.5, 0.0, 0.5], [0.0, 0.0, 0.5], [-0.5, 0.1, 0.5]];
        let out = line(&sharp, &[0, 1, 1, 2], style);
        let (straight, round) = out.split_at(12);
        assert_eq!(has(straight, 0.0, 0.1) + has(straight, 0.0, -0.1), 3);
        assert!(round.len() >= 8 * 3);
        for corner in round.as_chunks::<3>().0 {
            let far = corner.map(|v| v.clip[0].hypot(v.clip[1]));
            assert_eq!(far[0], 0.0);
            assert!((far[1] - 0.1).abs() < 1e-5 && (far[2] - 0.1).abs() < 1e-5);
        }
    }

    #[test]
    fn dashes_run_on_through_a_polyline() {
        let style = LineStyle {
            width: 2.0,
            dash: 0.2,
            gap: 0.1,
            ..Default::default()
        };
        let ends = [[-0.5, 0.0, 0.5], [0.5, 0.0, 0.5]];
        let out = line(&ends, &[0, 1], style);
        close(
            &spans(&out),
            &[[-0.5, -0.3], [-0.2, 0.0], [0.1, 0.3], [0.4, 0.5]],
        );
        let moved = LineStyle {
            dash_offset: 0.1,
            ..style
        };
        let out = line(&ends, &[0, 1], moved);
        close(
            &spans(&out),
            &[[-0.5, -0.4], [-0.3, -0.1], [0.0, 0.2], [0.3, 0.5]],
        );
        // The same line in two parts: the second dash goes over the point between them.
        let parts = [[-0.5, 0.0, 0.5], [-0.1, 0.0, 0.5], [0.5, 0.0, 0.5]];
        let out = line(&parts, &[0, 1, 1, 2], style);
        close(
            &spans(&out),
            &[
                [-0.5, -0.3],
                [-0.2, -0.1],
                [-0.1, 0.0],
                [0.1, 0.3],
                [0.4, 0.5],
            ],
        );
        // Without a gap or a dash the line is solid.
        for solid in [
            LineStyle { gap: 0.0, ..style },
            LineStyle { dash: 0.0, ..style },
        ] {
            close(&spans(&line(&ends, &[0, 1], solid)), &[[-0.5, 0.5]]);
        }
    }

    #[test]
    fn dashes_below_a_pixel_stay_few_and_keep_their_share() {
        let ends = [[-0.5, 0.0, 0.5], [0.5, 0.0, 0.5]];
        let tiny = LineStyle {
            dash: 3e-7,
            gap: 1e-7,
            ..Default::default()
        };
        // 50 pixels, so about 50 dashes that cover three quarters of them.
        let spans = spans(&line(&ends, &[0, 1], tiny));
        assert!((40..=60).contains(&spans.len()), "{}", spans.len());
        let covered: f32 = spans.iter().map(|[a, b]| b - a).sum();
        assert!((covered - 0.75).abs() < 0.03, "{covered}");
    }

    #[test]
    fn lines_through_the_camera_are_cut_at_the_near_plane() {
        let camera = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 50.0).unwrap();
        for (a, b) in [
            ([0.1, -0.2, 5.0], [0.0, 0.3, -5.0]),
            ([1e6, 0.0, -1.0], [-1e6, 0.1, -1.5]),
            ([0.0, 0.0, 5.0], [0.0, 0.0, 9.0]),
            ([0.0, 0.0, -1.0], [0.0, 0.0, -9.0]),
        ] {
            for units in [SizeUnit::Pixels, SizeUnit::World] {
                let style = LineStyle {
                    width: 3.0,
                    units,
                    dash: 0.01,
                    gap: 0.01,
                    ..Default::default()
                };
                let material = Material {
                    line: Some(style),
                    ..Default::default()
                };
                let line = mesh(&[a, b], &[0, 1], Topology::LineList);
                let out = triangles_in(camera, line, material);
                assert!(out.len() <= 6 * 2000, "{} vertices", out.len());
                let fine = |v: &FlatVertex| v.clip.iter().all(|c| c.is_finite()) && v.clip[3] > 0.0;
                assert!(out.iter().all(fine));
                assert_eq!(out.is_empty(), a[2] > 0.0 && b[2] > 0.0 || a[0] == 0.0);
            }
        }
    }

    fn point(style: PointStyle) -> [[f32; 2]; 4] {
        let material = Material {
            point: Some(style),
            ..Default::default()
        };
        let out = triangles_in(
            Mat4::IDENTITY,
            mesh(&[[0.2, 0.0, 0.5]], &[0], Topology::PointList),
            material,
        );
        assert_eq!(out.len(), 6);
        [0, 1, 2, 5].map(|i| [out[i].clip[0], out[i].clip[1]])
    }

    #[test]
    fn a_point_is_a_picture_around_its_anchor() {
        // Top left, top right, bottom right, bottom left.
        let plain = PointStyle {
            size: [0.4, 0.2],
            ..Default::default()
        };
        close(
            &point(plain),
            &[[0.0, 0.1], [0.4, 0.1], [0.4, -0.1], [0.0, -0.1]],
        );
        let pixels = PointStyle {
            size: [20.0, 10.0],
            units: SizeUnit::Pixels,
            ..Default::default()
        };
        close(&point(pixels), &point(plain));
        // Standing on the point.
        let standing = PointStyle {
            anchor: [0.5, 1.0],
            ..plain
        };
        close(
            &point(standing),
            &[[0.0, 0.2], [0.4, 0.2], [0.4, 0.0], [0.0, 0.0]],
        );
        // A quarter turn to the left takes the top left corner to the bottom left.
        let turned = PointStyle {
            rotation: std::f32::consts::FRAC_PI_2,
            ..plain
        };
        close(
            &point(turned),
            &[[0.1, -0.2], [0.1, 0.2], [0.3, 0.2], [0.3, -0.2]],
        );
        // Around the anchor: the picture that stood on the point now lies to its left.
        let fallen = PointStyle {
            rotation: std::f32::consts::FRAC_PI_2,
            ..standing
        };
        close(
            &point(fallen),
            &[[0.0, -0.2], [0.0, 0.2], [0.2, 0.2], [0.2, -0.2]],
        );
    }

    #[test]
    fn bad_styles_are_named() {
        let line = |line| Material {
            line: Some(line),
            ..Default::default()
        };
        let point = |point| Material {
            point: Some(point),
            ..Default::default()
        };
        for (material, text) in [
            (
                line(LineStyle {
                    width: 0.0,
                    ..Default::default()
                }),
                "`line.width` is 0, expected a finite number above 0",
            ),
            (
                line(LineStyle {
                    gap: -1.0,
                    ..Default::default()
                }),
                "`line.gap` is -1, expected a finite number that is 0 or more",
            ),
            (
                point(PointStyle {
                    size: [1.0, f32::NAN],
                    ..Default::default()
                }),
                "`point.size[1]` is NaN, expected a finite number above 0",
            ),
        ] {
            let error = material.validate().unwrap_err().to_string();
            assert_eq!(error, format!("invalid material: {text}"));
        }
    }
}
