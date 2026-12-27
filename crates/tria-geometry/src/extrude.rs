//! Solids swept from flat shapes: straight, with beveled edges, or along a curve.
use tria_math::Vec3;

use crate::{
    Aabb, BoundsBvh, MeshData, MeshError, SampleCurve3, Vertex,
    advanced::sampled_frame_normal,
    polygon::{Point, area, triangulate, turn},
    primitives::budget,
};

/// Longest way of a corner that points outward, as a multiple of the way of its sides.
/// Corners sharper than 60 degrees would reach further, up to infinity for a spike.
const MITER_LIMIT: f32 = 2.0;

/// Settings of [`extrude_with`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ExtrudeOptions {
    /// Length of the straight part, which begins at Z = 0.
    pub depth: f32,
    /// Rows of faces along the straight part, so that it can bend or twist later.
    pub steps: u32,
    /// Slanted or rounded edges in front of and behind the straight part.
    pub bevel: Option<Bevel>,
}

impl Default for ExtrudeOptions {
    /// One unit deep, without a bevel.
    fn default() -> Self {
        Self {
            depth: 1.0,
            steps: 1,
            bevel: None,
        }
    }
}

/// Slanted or rounded edges of an extruded shape.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Bevel {
    /// How far it reaches along Z beyond each end of the straight part.
    pub thickness: f32,
    /// How far the straight part stands out from the front and back faces.
    pub size: f32,
    /// How far the front and back faces reach beyond the given contour. With `-size` the
    /// straight part has the given contour and the faces are smaller.
    pub offset: f32,
    /// Rows of faces, up to 64. One gives a flat slant, more follow a quarter of an ellipse.
    pub segments: u32,
}

impl Default for Bevel {
    fn default() -> Self {
        Self {
            thickness: 0.2,
            size: 0.1,
            offset: 0.0,
            segments: 3,
        }
    }
}

/// One cross-section of a sweep.
#[derive(Clone, Copy)]
struct Level {
    origin: Vec3,
    /// X and Y of the shape, and the direction of the sweep.
    axes: [Vec3; 3],
    /// How far the contour moves away from the solid.
    shift: f32,
    /// Surface normal, as parts away from the solid and along the sweep.
    normal: [f32; 2],
}

/// The contour and the holes, all with the solid on the left and without repeated points.
fn oriented(contour: &[Point], holes: &[&[Point]]) -> Vec<Vec<Point>> {
    let rings = std::iter::once(contour).chain(holes.iter().copied());
    rings
        .enumerate()
        .map(|(i, ring)| {
            let mut ring = ring.to_vec();
            ring.dedup();
            while ring.len() > 1 && ring.first() == ring.last() {
                ring.pop();
            }
            if !ring.is_empty() && (area(&ring) > 0.0) != (i == 0) {
                ring.reverse();
            }
            ring
        })
        .collect()
}

/// Moves the sides of a ring by `shift` away from the solid, or into it when negative.
fn moved(ring: &[Point], shift: f32) -> Vec<Point> {
    let n = ring.len();
    let side = |k: usize| {
        let (a, b) = (ring[k % n], ring[(k + 1) % n]);
        Vec3::new(b[0] - a[0], b[1] - a[1], 0.0)
            .try_normalize()
            .unwrap_or(Vec3::X)
    };
    (0..n)
        .map(|k| {
            let (before, after) = (side(k + n - 1), side(k));
            let (out, next) = (before.cross(Vec3::Z), after.cross(Vec3::Z));
            // Both sides stay parallel to themselves when the corner moves by `way`.
            let open = 1.0 + out.dot(next);
            let way = (out + next) * (1.0 / open.max(1e-6));
            // Only a corner that points where it moves becomes a longer spike.
            let grows = (before.cross(after).z > 0.0) == (shift > 0.0);
            let way = if grows && way.length() > MITER_LIMIT {
                let along = way.try_normalize().or((before - after).try_normalize());
                along.unwrap_or(out) * MITER_LIMIT
            } else {
                way
            };
            [ring[k][0] + way.x * shift, ring[k][1] + way.y * shift]
        })
        .collect()
}

/// Whether the rings moved by `shift` still have every side, and no sides that cross.
fn intact(rings: &[Vec<Point>], shift: f32) -> bool {
    let mut sides: Vec<(usize, usize, [Point; 2])> = Vec::new();
    for (r, ring) in rings.iter().enumerate() {
        let moved = moved(ring, shift);
        let n = ring.len();
        for k in 0..n {
            let side = |ring: &[Point]| {
                let (a, b) = (ring[k], ring[(k + 1) % n]);
                Vec3::new(b[0] - a[0], b[1] - a[1], 0.0)
            };
            if side(ring).dot(side(&moved)) <= 0.0 {
                return false;
            }
            sides.push((r, k, [moved[k], moved[(k + 1) % n]]));
        }
    }
    let bounds = |[a, b]: [Point; 2]| {
        let [a, b] = [a, b].map(|p| Vec3::new(p[0], p[1], 0.0));
        Aabb::new(a.min(b), a.max(b))
    };
    let boxes = sides.iter().enumerate();
    let tree = BoundsBvh::new(boxes.filter_map(|(i, side)| Some((i, bounds(side.2)?))));
    let mut crossed = false;
    tree.pairs(|i, j| {
        let ((r, k, one), (s, l, two)) = (sides[i], sides[j]);
        let n = rings[r].len();
        let neighbors = r == s && ((k + 1) % n == l || (l + 1) % n == k);
        let apart = |[a, b]: [Point; 2], [c, d]: [Point; 2]| {
            let (c, d) = (turn(a, b, c), turn(a, b, d));
            (c > 0.0 && d > 0.0) || (c < 0.0 && d < 0.0)
        };
        crossed |= !neighbors
            && !apart(one, two)
            && !apart(two, one)
            && matches!((bounds(one), bounds(two)), (Some(a), Some(b)) if a.touches(b));
    });
    !crossed
}

/// Walls between neighboring levels and a cap at both ends.
fn sweep(rings: &[Vec<Point>], levels: &[Level]) -> Result<MeshData, MeshError> {
    let (first, last) = match levels {
        [first, .., last] => (first, last),
        _ => return Err(MeshError::InvalidPrimitive),
    };
    let count = rings.iter().map(Vec::len).sum::<usize>();
    budget((count as u64 * 2).saturating_mul(levels.len() as u64 + 1))?;
    let place =
        |level: &Level, p: Point| level.origin + level.axes[0] * p[0] + level.axes[1] * p[1];

    let shifted = |shift: f32| -> Vec<_> { rings.iter().map(|r| moved(r, shift)).collect() };
    let face = shifted(first.shift);
    let holes: Vec<&[Point]> = face[1..].iter().map(Vec::as_slice).collect();
    let caps = triangulate(&face[0], &holes)?;
    let mut vertices = Vec::with_capacity(count * 2 * (levels.len() + 1));
    let mut indices = Vec::with_capacity(caps.len() * 2 + count * 6 * (levels.len() - 1));
    for (level, side) in [(last, 1.0), (first, -1.0)] {
        vertices.extend(face.iter().flatten().map(|p| Vertex {
            position: place(level, *p),
            normal: level.axes[2] * side,
            uv: *p,
        }));
    }
    indices.extend(&caps);
    let below = count as u32;
    for t in caps.as_chunks::<3>().0 {
        indices.extend([t[0] + below, t[2] + below, t[1] + below]);
    }

    // V runs from the last level to the first, measured along the surface.
    let mut v = vec![0.0; levels.len()];
    for k in (0..levels.len() - 1).rev() {
        let (a, b) = (&levels[k], &levels[k + 1]);
        let way = (a.origin - b.origin).length();
        v[k] = v[k + 1] + way.hypot(a.shift - b.shift);
    }
    let contours: Vec<_> = levels.iter().map(|l| shifted(l.shift)).collect();
    for (r, ring) in rings.iter().enumerate() {
        let n = ring.len();
        let mut along = 0.0;
        for k in 0..n {
            let next = (k + 1) % n;
            let (a, b) = (ring[k], ring[next]);
            let ends = [along, along + (b[0] - a[0]).hypot(b[1] - a[1])];
            along = ends[1];
            let base = vertices.len() as u32;
            for (i, level) in levels.iter().enumerate() {
                let contour = &contours[i][r];
                let [a, b] = [contour[k], contour[next]];
                let [out, forward] = level.normal;
                let [x, y, z] = level.axes;
                let normal = (x * (b[1] - a[1]) - y * (b[0] - a[0])).try_normalize();
                let normal = normal.unwrap_or(Vec3::ZERO) * out + z * forward;
                for (p, u) in [a, b].into_iter().zip(ends) {
                    vertices.push(Vertex {
                        position: place(level, p),
                        normal,
                        uv: [u, v[i]],
                    });
                }
                let Some(before) = i.checked_sub(1).map(|i| &levels[i]) else {
                    continue;
                };
                // Two levels in one place only change the normal.
                if (before.origin, before.shift) != (level.origin, level.shift) {
                    let a = base + i as u32 * 2;
                    indices.extend([a - 2, a - 1, a + 1, a - 2, a + 1, a]);
                }
            }
        }
    }
    MeshData::from_vertices(vertices, indices)
}

/// A solid from a flat shape, with rows along its depth and beveled edges.
///
/// Without a bevel it reaches from Z = 0 to Z = `depth`, and with one further by the
/// thickness at both ends. Sharp corners of the contour are cut short instead of running
/// far out. A bevel that makes the contour cross itself, or closes a hole or a gap, is an
/// error, so use a smaller `size` there. Side UVs measure lengths, and those of the front
/// and back equal the coordinates.
///
/// ```
/// use tria_geometry::{Bevel, ExtrudeOptions, extrude_with};
/// let key = [[0., 0.], [1., 0.], [1., 1.], [0., 1.]];
/// let bevel = Bevel { thickness: 0.1, size: 0.1, offset: -0.1, segments: 4 };
/// let options = ExtrudeOptions { depth: 0.3, bevel: Some(bevel), ..Default::default() };
/// let bounds = extrude_with(&key, &[], &options).unwrap().bounds().unwrap();
/// assert!((bounds.max().z - 0.4).abs() < 1e-6 && (bounds.max().x - 1.0).abs() < 1e-6);
/// ```
pub fn extrude_with(
    contour: &[Point],
    holes: &[&[Point]],
    options: &ExtrudeOptions,
) -> Result<MeshData, MeshError> {
    let ExtrudeOptions {
        depth,
        steps,
        bevel,
    } = *options;
    if !(depth.is_finite() && depth > 0.0) || steps == 0 {
        return Err(MeshError::InvalidPrimitive);
    }
    let points = holes.iter().fold(contour.len(), |n, h| n + h.len()) as u64;
    budget((points * 2).saturating_mul(u64::from(steps) + 1))?;
    let rings = oriented(contour, holes);
    let level = |z: f32, shift: f32, normal: [f32; 2]| Level {
        origin: Vec3::Z * z,
        axes: [Vec3::X, Vec3::Y, Vec3::Z],
        shift,
        normal,
    };
    let mut levels = Vec::new();
    let mut wide = 0.0;
    if let Some(bevel) = bevel {
        let Bevel {
            thickness,
            size,
            offset,
            segments,
        } = bevel;
        let positive = |v: f32| v.is_finite() && v > 0.0;
        if !positive(thickness)
            || !positive(size)
            || !offset.is_finite()
            || !(1..=64).contains(&segments)
        {
            return Err(MeshError::InvalidPrimitive);
        }
        wide = offset + size;
        if rings.iter().any(|ring| ring.len() < 3) {
            return Err(MeshError::InvalidPrimitive);
        }
        for shift in [offset, wide] {
            if shift != 0.0 && !intact(&rings, shift) {
                return Err(MeshError::InvalidPrimitive);
            }
        }
        for k in 0..=segments {
            let share = k as f32 / segments as f32;
            let (sin, cos) = (std::f32::consts::FRAC_PI_2 * share).sin_cos();
            let (sin, cos) = match k {
                0 => (0.0, 1.0),
                _ if k == segments => (1.0, 0.0),
                _ => (sin, cos),
            };
            let normal = if segments == 1 {
                [thickness, -size]
            } else {
                [thickness * sin, -size * cos]
            };
            let length = normal[0].hypot(normal[1]);
            let normal = normal.map(|v| v / length);
            levels.push(level(-thickness * cos, offset + size * sin, normal));
        }
        if segments > 1 {
            // The straight part begins with the same normal.
            levels.pop();
        }
    }
    let ends = levels.clone();
    levels.extend((0..=steps).map(|k| {
        let share = k as f32 / steps as f32;
        level(depth * share, wide, [1.0, 0.0])
    }));
    levels.extend(ends.iter().rev().map(|l| {
        let [out, forward] = l.normal;
        level(depth - l.origin.z, l.shift, [out, -forward])
    }));
    sweep(&rings, &levels)
}

/// A solid that follows a curve with a flat shape as its cross-section.
///
/// At the start, Y of the shape points up as far as the curve allows, and X to the left
/// seen along the curve. Subsequent samples retain the ordinary acute frame projection;
/// nonacute or ill-conditioned turns use widened cross-axis transport where available.
/// Exactly antiparallel samples retain a valid old phase because the sampled pair does not
/// determine a unique turn axis. Both ends are closed. Where the curve bends tighter than
/// the shape is wide, faces overlap.
///
/// ```
/// use tria_geometry::extrude_along_curve;
/// use tria_math::{CubicBezierCurve3, Vec3};
/// // A rail with a flat bottom.
/// let rail = [[-0.1, 0.0], [0.1, 0.0], [0.0, 0.2]];
/// let points = [[0., 0., 0.], [0., 0., 2.], [2., 1., 2.], [2., 1., 4.]].map(Vec3::from_array);
/// let curve = CubicBezierCurve3::new(points[0], points[1], points[2], points[3]).unwrap();
/// let solid = extrude_along_curve(&rail, &[], &curve, 20).unwrap();
/// assert_eq!(solid.triangle_count(), 2 + 3 * 2 * 20);
/// ```
pub fn extrude_along_curve<C: SampleCurve3>(
    contour: &[Point],
    holes: &[&[Point]],
    curve: &C,
    segments: u32,
) -> Result<MeshData, MeshError> {
    if segments == 0 {
        return Err(MeshError::InvalidPrimitive);
    }
    let points = holes.iter().fold(contour.len(), |n, h| n + h.len()) as u64;
    budget((points * 2).saturating_mul(u64::from(segments) + 1))?;
    let mut axes: Option<[Vec3; 3]> = None;
    let mut levels = Vec::with_capacity(segments as usize + 1);
    for i in 0..=segments {
        let t = i as f32 / segments as f32;
        let tangent = curve.sample_tangent(t).try_normalize();
        let along = tangent.or(axes.map(|a| a[2])).unwrap_or(Vec3::Z);
        let up = axes.map_or(Vec3::Y, |a| a[1]);
        let level = |up: Vec3| (up - along * up.dot(along)).try_normalize();
        let steep = up.dot(along).abs() > 0.999;
        let y = if axes.is_none() && steep {
            None
        } else {
            level(up)
        };
        let y = y.or_else(|| level(-Vec3::Z)).or_else(|| level(Vec3::X));
        let y = y.unwrap_or(up);
        // Keep the initial frame and old fallback. At subsequent samples, share
        // the tube's stable sampled transport. Retain the original represented
        // frame when the result is numerically equal (including signed zeros).
        let y = if let Some(previous) = axes
            && let Some(transported) = sampled_frame_normal(previous[2], along, up)
            && transported != y
        {
            transported
        } else {
            y
        };
        let frame = [y.cross(along), y, along];
        axes = Some(frame);
        levels.push(Level {
            origin: curve.sample_point(t),
            axes: frame,
            shift: 0.0,
            normal: [1.0, 0.0],
        });
    }
    sweep(&oriented(contour, holes), &levels)
}

#[cfg(test)]
mod tests {
    use std::f32::consts::{PI, TAU};

    use super::*;
    use crate::shapes::tests::closed_volume;
    use tria_math::{CatmullRomCurve3, CatmullRomType};

    fn circle(r: f32, n: usize) -> Vec<Point> {
        let angle = |i| TAU * i as f32 / n as f32;
        (0..n)
            .map(|i| [r * angle(i).cos(), r * angle(i).sin()])
            .collect()
    }

    /// Normals of length one that lie on the outer side of their triangles.
    fn check_normals(mesh: &MeshData) {
        for t in mesh.indices().as_chunks::<3>().0 {
            let v = t.map(|i| mesh.vertices()[i as usize]);
            let face = (v[1].position - v[0].position).cross(v[2].position - v[0].position);
            for v in v {
                assert!((v.normal.length() - 1.0).abs() < 1e-5);
                assert!(face.dot(v.normal) > 0.0, "{v:?}");
            }
        }
    }

    fn beveled(depth: f32, bevel: Bevel) -> ExtrudeOptions {
        ExtrudeOptions {
            depth,
            steps: 3,
            bevel: Some(bevel),
        }
    }

    /// Volume between Z = -thickness and the end, for a cross-section of
    /// `area + rim * s + corners * s * s` when the contour moves out by `s`.
    fn expected(depth: f32, b: Bevel, [area, rim, corners]: [f32; 3]) -> f32 {
        let at = |s: f32| area + rim * s + corners * s * s;
        let point = |k: u32| {
            let (sin, cos) = (PI / 2.0 * k as f32 / b.segments as f32).sin_cos();
            (b.thickness * cos, b.offset + b.size * sin)
        };
        // Simpson's rule is exact for a slice between two straight levels.
        let slice = |k: u32| {
            let ((z, s), (y, t)) = (point(k), point(k + 1));
            (z - y) * (at(s) + 4.0 * at((s + t) / 2.0) + at(t)) / 6.0
        };
        depth * at(b.offset + b.size) + 2.0 * (0..b.segments).map(slice).sum::<f32>()
    }

    #[test]
    fn bevels_are_closed_with_the_exact_volume_and_size() {
        let square = [[0., 0.], [4., 0.], [4., 4.], [0., 4.]];
        let hole = [[1., 1.], [3., 1.], [3., 3.], [1., 3.]];
        let ell = [[0., 0.], [6., 0.], [6., 2.], [2., 2.], [2., 5.], [0., 5.]];
        for segments in [1, 2, 5] {
            for offset in [-0.3, 0.0, 0.1] {
                let bevel = Bevel {
                    thickness: 0.4,
                    size: 0.3,
                    offset,
                    segments,
                };
                let options = beveled(1.5, bevel);
                let holes: [&[Point]; 1] = [&hole];
                for (contour, holes, polynomial) in [
                    (&square[..], &[][..], [16.0, 16.0, 4.0]),
                    // The hole gives back 2 for each of its sides.
                    (&square[..], &holes[..], [12.0, 24.0, 0.0]),
                    (&ell[..], &[][..], [18.0, 22.0, 4.0]),
                ] {
                    let mesh = extrude_with(contour, holes, &options).unwrap();
                    let (volume, exact) = (
                        closed_volume(&mesh),
                        expected(options.depth, bevel, polynomial),
                    );
                    assert!((volume / exact - 1.0).abs() < 1e-4, "{volume} {exact}");
                    check_normals(&mesh);
                    let bounds = mesh.bounds().unwrap();
                    assert!((bounds.min().z + 0.4).abs() < 1e-6);
                    assert!((bounds.max().z - 1.9).abs() < 1e-6);
                    assert!((bounds.min().x + offset + 0.3).abs() < 1e-6);
                }
            }
        }
    }

    #[test]
    fn sharp_corners_are_cut_short() {
        // Tips of 11 degrees would reach out by ten times the size.
        let star: Vec<Point> = circle(1.0, 10)
            .into_iter()
            .enumerate()
            .map(|(i, p)| p.map(|v| if i % 2 == 0 { v * 3.0 } else { v * 0.6 }))
            .collect();
        for offset in [0.0, -0.1] {
            let bevel = Bevel {
                thickness: 0.1,
                size: 0.1,
                offset,
                segments: 4,
            };
            let mesh = extrude_with(&star, &[], &beveled(0.5, bevel)).unwrap();
            assert!(closed_volume(&mesh) > 0.0);
            check_normals(&mesh);
            let reach = mesh.vertices().iter().map(|v| {
                let p = v.position;
                p.x.hypot(p.y)
            });
            let reach = reach.fold(0.0, f32::max);
            assert!(reach <= 3.2 + offset * 2.0 + 1e-5, "{offset}: {reach}");
        }
    }

    #[test]
    fn bevels_that_close_gaps_and_wrong_settings_are_errors() {
        // A slot of width 0.4 between two arms.
        let fork = [
            [0., 0.],
            [2.4, 0.],
            [2.4, 2.],
            [1.4, 2.],
            [1.4, 1.],
            [1., 1.],
            [1., 2.],
            [0., 2.],
        ];
        let plate = [[-1., -1.], [3., -1.], [3., 3.], [-1., 3.]];
        let try_size = |contour: &[Point], holes: &[&[Point]], size: f32, offset: f32| {
            let bevel = Bevel {
                size,
                offset,
                ..Default::default()
            };
            extrude_with(contour, holes, &beveled(1.0, bevel)).map(|mesh| closed_volume(&mesh))
        };
        assert!(try_size(&fork, &[], 0.19, 0.0).is_ok());
        assert!(try_size(&fork, &[], 0.21, 0.0).is_err());
        assert!(try_size(&fork, &[], 0.9, 0.0).is_err());
        // The arms are 1 wide and vanish when the contour shrinks by half of that.
        assert!(try_size(&fork, &[], 0.1, -0.45).is_ok());
        assert!(try_size(&fork, &[], 0.1, -0.55).is_err());
        // Holes shrink with the size and grow into the border with a negative offset.
        let hole = [[0., 0.], [2., 0.], [2., 2.], [0., 2.]];
        assert!(try_size(&plate, &[&hole], 0.95, 0.0).is_ok());
        assert!(try_size(&plate, &[&hole], 1.05, 0.0).is_err());
        assert!(try_size(&plate, &[&hole], 0.1, -0.55).is_err());

        let error = Err(MeshError::InvalidPrimitive);
        for (steps, bevel) in [
            (0, Bevel::default()),
            (
                1,
                Bevel {
                    segments: 0,
                    ..Default::default()
                },
            ),
            (
                1,
                Bevel {
                    segments: 65,
                    ..Default::default()
                },
            ),
            (
                1,
                Bevel {
                    thickness: 0.0,
                    ..Default::default()
                },
            ),
            (
                1,
                Bevel {
                    size: -0.1,
                    ..Default::default()
                },
            ),
            (
                1,
                Bevel {
                    offset: f32::NAN,
                    ..Default::default()
                },
            ),
        ] {
            let options = ExtrudeOptions {
                depth: 1.0,
                steps,
                bevel: Some(bevel),
            };
            assert_eq!(extrude_with(&hole, &[], &options), error);
        }
        let huge = ExtrudeOptions {
            steps: u32::MAX,
            ..Default::default()
        };
        assert_eq!(
            extrude_with(&hole, &[], &huge),
            Err(MeshError::TooManyVertices)
        );
    }

    #[test]
    fn steps_add_rows_and_side_uvs_measure_lengths() {
        let square = [[0., 0.], [2., 0.], [2., 2.], [0., 2.]];
        let options = ExtrudeOptions {
            depth: 3.0,
            steps: 6,
            bevel: None,
        };
        let mesh = extrude_with(&square, &[], &options).unwrap();
        assert_eq!(mesh.triangle_count(), 4 + 4 * 6 * 2);
        assert!((closed_volume(&mesh) - 12.0).abs() < 1e-4);
        for v in mesh.vertices().iter().filter(|v| v.normal.z == 0.0) {
            assert!((0.0..=8.0).contains(&v.uv[0]));
            assert!((v.uv[1] - (3.0 - v.position.z)).abs() < 1e-5);
        }
    }

    #[test]
    fn shapes_follow_curves_without_turning_around_them() {
        // A quarter of a ring with a square frame of area 0.75 around its center line.
        let square = [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]];
        let hole = circle(0.25, 4)
            .into_iter()
            .map(|p| p.map(|v| v * 2.0 * 0.5_f32.sqrt()));
        let hole: Vec<Point> = hole.collect();
        let corner = |i: u32| {
            let (sin, cos) = (PI / 2.0 * i as f32 / 8.0).sin_cos();
            Vec3::new(3.0 * cos, 0.0, 3.0 * sin)
        };
        let points = (0..=8).map(corner).collect();
        let curve = CatmullRomCurve3::new(points, false, CatmullRomType::Centripetal).unwrap();
        let mesh = extrude_along_curve(&square, &[&hole], &curve, 64).unwrap();
        let exact = (1.0 - 0.25) * 3.0 * PI / 2.0;
        let volume = closed_volume(&mesh);
        assert!((volume / exact - 1.0).abs() < 0.01, "{volume} {exact}");
        check_normals(&mesh);
        // The path is level, so the shape keeps its upright sides.
        let bounds = mesh.bounds().unwrap();
        assert!((bounds.max().y - 0.5).abs() < 1e-5 && (bounds.min().y + 0.5).abs() < 1e-5);
        assert!(extrude_along_curve(&square, &[], &curve, 0).is_err());
        assert!(extrude_along_curve(&square, &[], &curve, u32::MAX).is_err());

        // Straight up, where no direction is upright.
        let up = vec![Vec3::ZERO, Vec3::Y, Vec3::Y * 2.0];
        let up = CatmullRomCurve3::new(up, false, CatmullRomType::Centripetal).unwrap();
        let post = extrude_along_curve(&square, &[], &up, 4).unwrap();
        assert!((closed_volume(&post) - 2.0).abs() < 1e-4);
    }
}
