use crate::{MeshData, MeshError, Vertex};
use core::f32::consts::{PI, TAU};
use tria_math::Vec3;

/// Largest vertex count of a generated mesh. With at most 6 indices per vertex, the two
/// output buffers use up to 224 MiB.
const MAX_VERTICES: u64 = 1 << 22;

/// Reject huge caller-controlled counts before arithmetic or allocation.
pub(crate) fn budget(vertices: u64) -> Result<(), MeshError> {
    if vertices > MAX_VERTICES {
        return Err(MeshError::TooManyVertices);
    }
    Ok(())
}

/// [`budget`] of a grid with this many segments along each side.
pub(crate) fn grid_budget(a: u32, b: u32) -> Result<(), MeshError> {
    budget((u64::from(a) + 1).saturating_mul(u64::from(b) + 1))
}

fn dimensions(values: &[f32]) -> Result<(), MeshError> {
    if values.iter().any(|&x| !x.is_finite() || x <= 0.0) {
        return Err(MeshError::InvalidPrimitive);
    }
    Ok(())
}

fn radial(index: u32, count: u32) -> Vec3 {
    Arc::FULL.spoke(index, count)
}

/// Settings of [`cylinder`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CylinderOptions {
    /// Radius at the top. 0 gives a cone.
    pub top: f32,
    /// Radius at the bottom. 0 gives a cone that stands on its tip.
    pub bottom: f32,
    /// Length along Y, centered on the origin.
    pub height: f32,
    /// Faces around the axis, at least 3 for a full turn.
    pub segments: u32,
    /// Rows of faces along the axis.
    pub rings: u32,
    /// Leaves out the caps, and the cut sides of a part of a turn.
    pub open: bool,
    /// Angle in radians where the side begins, from +X towards +Z.
    pub start: f32,
    /// Angle in radians that the side covers, up to `TAU` for a full turn.
    pub sweep: f32,
}

impl Default for CylinderOptions {
    /// A closed cylinder of radius 1 and height 1 with 32 faces around it.
    fn default() -> Self {
        Self {
            top: 1.0,
            bottom: 1.0,
            height: 1.0,
            segments: 32,
            rings: 1,
            open: false,
            start: 0.0,
            sweep: TAU,
        }
    }
}

/// Settings of [`sphere`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SphereOptions {
    /// Distance from the origin to the surface.
    pub radius: f32,
    /// Faces around the Y axis, at least 3 for a full turn.
    pub sectors: u32,
    /// Rows of faces from the top to the bottom, at least 2 from pole to pole.
    pub stacks: u32,
    /// Angle in radians where the surface begins, from +X towards +Z.
    pub start: f32,
    /// Angle in radians that it covers around Y, up to `TAU` for a full turn.
    pub sweep: f32,
    /// Angle in radians between +Y and the upper border.
    pub polar_start: f32,
    /// Angle in radians from the upper to the lower border. Both together reach up to `PI`.
    pub polar_sweep: f32,
}

impl Default for SphereOptions {
    /// A whole sphere of radius 1 with 32 sectors and 16 stacks.
    fn default() -> Self {
        Self {
            radius: 1.0,
            sectors: 32,
            stacks: 16,
            start: 0.0,
            sweep: TAU,
            polar_start: 0.0,
            polar_sweep: PI,
        }
    }
}

/// Angles that are this close to a full or half turn count as one.
const ANGLE_SLACK: f32 = 1e-5;

/// Part of a turn around Y, from +X towards +Z.
#[derive(Clone, Copy)]
struct Arc {
    start: f32,
    sweep: f32,
}

impl Arc {
    const FULL: Self = Self {
        start: 0.0,
        sweep: TAU,
    };

    fn new(start: f32, sweep: f32, segments: u32) -> Result<Self, MeshError> {
        dimensions(&[sweep])?;
        let arc = Self { start, sweep };
        let least = if arc.closed() { 3 } else { 1 };
        if !start.is_finite() || sweep > TAU + ANGLE_SLACK || segments < least {
            return Err(MeshError::InvalidPrimitive);
        }
        Ok(arc)
    }

    fn closed(self) -> bool {
        self.sweep >= TAU - ANGLE_SLACK
    }

    fn spoke(self, index: u32, count: u32) -> Vec3 {
        // Duplicate the exact first position at U=1 to avoid a seam crack.
        let index = if self.closed() { index % count } else { index };
        let (sin, cos) = (self.start + self.sweep * (index as f32 / count as f32)).sin_cos();
        Vec3::new(cos, 0.0, sin)
    }
}

/// A cylinder, cone or truncated cone around Y, or a slice of one.
///
/// Sides are smooth and caps are flat. A slice that is not `open` is closed by flat sides
/// from the axis to the surface.
///
/// ```
/// use tria_geometry::{CylinderOptions, cylinder};
/// let lampshade = CylinderOptions { top: 0.2, bottom: 0.4, open: true, ..Default::default() };
/// assert_eq!(cylinder(&lampshade).unwrap().triangle_count(), 32 * 2);
/// ```
pub fn cylinder(options: &CylinderOptions) -> Result<MeshData, MeshError> {
    let CylinderOptions {
        top,
        bottom,
        height,
        segments,
        rings,
        open,
        start,
        sweep,
    } = *options;
    dimensions(&[top.max(bottom), height * 0.5])?;
    let arc = Arc::new(start, sweep, segments)?;
    if !(top >= 0.0 && bottom >= 0.0) || rings == 0 {
        return Err(MeshError::InvalidPrimitive);
    }
    // The side first, then the caps and cut sides.
    budget((u64::from(segments) + 1).saturating_mul(u64::from(rings) + 1))?;
    budget((u64::from(segments) + 1) * 4 + (u64::from(rings) + 1) * 4)?;
    let mut mesh = Builder::default();
    let row = |j: u32| {
        let v = j as f32 / rings as f32;
        let (y, radius) = (height * (0.5 - v), top + (bottom - top) * v);
        (v, y, if j == rings { bottom } else { radius })
    };
    for j in 0..=rings {
        let (v, y, radius) = row(j);
        for i in 0..=segments {
            // A tip has a vertex for each face, turned like the middle of the face.
            let (r, u) = if radius == 0.0 {
                let face = if j == 0 {
                    i.saturating_sub(1)
                } else {
                    i.min(segments - 1)
                };
                let u = (face as f32 + 0.5) / segments as f32;
                (arc.spoke(face * 2 + 1, segments * 2), u)
            } else {
                (arc.spoke(i, segments), i as f32 / segments as f32)
            };
            let normal = if top == bottom {
                r
            } else {
                (r * height + Vec3::Y * (bottom - top))
                    .try_normalize()
                    .ok_or(MeshError::InvalidPrimitive)?
            };
            mesh.vertex(r * radius + Vec3::Y * y, normal, u, v);
        }
    }
    mesh.connect(segments, rings, top == 0.0, bottom == 0.0);
    if open {
        return mesh.finish();
    }
    if top > 0.0 {
        mesh.cap(top, height * 0.5, segments, arc);
    }
    if bottom > 0.0 {
        mesh.cap(bottom, -height * 0.5, segments, arc);
    }
    if !arc.closed() {
        for (column, side) in [(0, -1.0), (segments, 1.0)] {
            let r = arc.spoke(column, segments);
            let normal = r.cross(Vec3::Y) * side;
            let first = mesh.next();
            for j in 0..=rings {
                let (v, y, radius) = row(j);
                mesh.vertex(Vec3::Y * y, normal, 0.0, v);
                mesh.vertex(
                    r * radius + Vec3::Y * y,
                    normal,
                    radius / top.max(bottom),
                    v,
                );
            }
            for j in 0..rings {
                let [a, b, c, d] = [0, 1, 2, 3].map(|k| first + j * 2 + k);
                let mut face = |[p, q, r]: [u32; 3]| {
                    mesh.indices
                        .extend(if side > 0.0 { [p, q, r] } else { [p, r, q] });
                };
                // The axis runs through `a` and `c`, and a tip has no side of its own.
                if row(j).2 > 0.0 {
                    face([a, c, b]);
                }
                if row(j + 1).2 > 0.0 {
                    face([b, c, d]);
                }
            }
        }
    }
    mesh.finish()
}

/// A sphere, or the part of its surface between two longitudes and two latitudes.
///
/// A part is an open surface that looks outward, like a dome or a peel.
///
/// ```
/// use tria_geometry::{SphereOptions, sphere};
/// let dome = SphereOptions { polar_sweep: std::f32::consts::FRAC_PI_2, ..Default::default() };
/// assert!(sphere(&dome).unwrap().bounds().unwrap().min().y.abs() < 1e-6);
/// ```
pub fn sphere(options: &SphereOptions) -> Result<MeshData, MeshError> {
    let SphereOptions {
        radius,
        sectors,
        stacks,
        start,
        sweep,
        polar_start,
        polar_sweep,
    } = *options;
    dimensions(&[radius, polar_sweep])?;
    let arc = Arc::new(start, sweep, sectors)?;
    let end = polar_start + polar_sweep;
    let (top, bottom) = (polar_start == 0.0, end >= PI - ANGLE_SLACK);
    if !(polar_start >= 0.0 && end <= PI + ANGLE_SLACK)
        || stacks < if top && bottom { 2 } else { 1 }
    {
        return Err(MeshError::InvalidPrimitive);
    }
    grid_budget(sectors, stacks)?;
    let mut mesh = Builder::default();
    for j in 0..=stacks {
        let v = j as f32 / stacks as f32;
        let (sin, cos) = (polar_start + polar_sweep * v).sin_cos();
        for i in 0..=sectors {
            let (normal, offset) = if j == 0 && top {
                (Vec3::Y, -0.5)
            } else if j == stacks && bottom {
                (-Vec3::Y, 0.5)
            } else {
                (arc.spoke(i, sectors) * sin + Vec3::Y * cos, 0.0)
            };
            let u = ((i as f32 + offset) / sectors as f32).clamp(0.0, 1.0);
            mesh.vertex(normal * radius, normal, u, v);
        }
    }
    mesh.connect(sectors, stacks, top, bottom);
    mesh.finish()
}

#[derive(Default)]
struct Builder {
    vertices: Vec<Vertex>,
    indices: Vec<u32>,
}

impl Builder {
    fn finish(self) -> Result<MeshData, MeshError> {
        MeshData::from_vertices(self.vertices, self.indices)
    }

    fn next(&self) -> u32 {
        self.vertices.len() as u32
    }

    fn vertex(&mut self, position: Vec3, normal: Vec3, u: f32, v: f32) {
        self.vertices.push(Vertex {
            position,
            normal,
            uv: [u, v],
        });
    }

    fn face(&mut self, center: Vec3, right: Vec3, up: Vec3, normal: Vec3) {
        let i = self.next();
        self.vertex(center - right + up, normal, 0.0, 0.0);
        self.vertex(center - right - up, normal, 0.0, 1.0);
        self.vertex(center + right - up, normal, 1.0, 1.0);
        self.vertex(center + right + up, normal, 1.0, 0.0);
        self.indices.extend([i, i + 1, i + 2, i, i + 2, i + 3]);
    }

    fn connect(&mut self, columns: u32, rows: u32, top_pole: bool, bottom_pole: bool) {
        for j in 0..rows {
            for i in 0..columns {
                let a = j * (columns + 1) + i;
                let c = a + columns + 1;
                if !(top_pole && j == 0) {
                    self.indices.extend([a, a + 1, c]);
                }
                if !(bottom_pole && j == rows - 1) {
                    self.indices.extend([a + 1, c + 1, c]);
                }
            }
        }
    }

    fn cap(&mut self, radius: f32, y: f32, segments: u32, arc: Arc) {
        let center = self.next();
        let normal = Vec3::Y * y.signum();
        self.vertex(Vec3::Y * y, normal, 0.5, 0.5);
        let rim = if arc.closed() { segments } else { segments + 1 };
        for i in 0..rim {
            let r = arc.spoke(i, segments);
            self.vertex(
                r * radius + Vec3::Y * y,
                normal,
                0.5 + r.x * 0.5,
                0.5 + r.z * 0.5 * y.signum(),
            );
        }
        for i in 0..segments {
            let a = center + 1 + i;
            let b = center + 1 + (i + 1) % rim;
            self.indices.extend(if y > 0.0 {
                [center, b, a]
            } else {
                [center, a, b]
            });
        }
    }
}

impl MeshData {
    /// Centered XY rectangle facing +Z, with one UV square.
    pub fn plane(width: f32, height: f32) -> Result<Self, MeshError> {
        dimensions(&[width * 0.5, height * 0.5])?;
        let mut mesh = Builder::default();
        mesh.face(
            Vec3::ZERO,
            Vec3::X * (width * 0.5),
            Vec3::Y * (height * 0.5),
            Vec3::Z,
        );
        mesh.finish()
    }

    /// Centered box with 24 vertices, flat normals and a full UV square per face.
    pub fn cuboid(width: f32, height: f32, depth: f32) -> Result<Self, MeshError> {
        dimensions(&[width * 0.5, height * 0.5, depth * 0.5])?;
        let x = Vec3::X * (width * 0.5);
        let y = Vec3::Y * (height * 0.5);
        let z = Vec3::Z * (depth * 0.5);
        let mut mesh = Builder::default();
        mesh.face(z, x, y, Vec3::Z);
        mesh.face(-z, -x, y, -Vec3::Z);
        mesh.face(x, -z, y, Vec3::X);
        mesh.face(-x, z, y, -Vec3::X);
        mesh.face(y, x, -z, Vec3::Y);
        mesh.face(-y, x, z, -Vec3::Y);
        mesh.finish()
    }

    /// Y-up UV sphere with at least 3 longitudes and 2 latitude bands.
    /// Pole triangles have separate texture coordinates and no zero-area partner.
    pub fn uv_sphere(radius: f32, sectors: u32, stacks: u32) -> Result<Self, MeshError> {
        sphere(&SphereOptions {
            radius,
            sectors,
            stacks,
            ..Default::default()
        })
    }

    /// Y-axis ring torus. The major radius exceeds the positive tube radius.
    /// Both segment counts must be at least 3.
    pub fn torus(major: f32, minor: f32, segments: u32, sides: u32) -> Result<Self, MeshError> {
        dimensions(&[major, minor, major + minor])?;
        if major <= minor || segments < 3 || sides < 3 {
            return Err(MeshError::InvalidPrimitive);
        }
        budget((u64::from(segments) + 1).saturating_mul(u64::from(sides) + 1))?;
        let mut mesh = Builder::default();
        for j in 0..=sides {
            let tube = radial(j, sides);
            for i in 0..=segments {
                let r = radial(i, segments);
                let normal = r * tube.x - Vec3::Y * tube.z;
                let position = r * major + normal * minor;
                mesh.vertex(
                    position,
                    normal,
                    i as f32 / segments as f32,
                    j as f32 / sides as f32,
                );
            }
        }
        mesh.connect(segments, sides, false, false);
        mesh.finish()
    }

    /// Closed Y-axis cylinder with separate flat-shaded caps. Requires at least 3 segments.
    /// See [`cylinder`] for other shapes.
    pub fn cylinder(radius: f32, height: f32, segments: u32) -> Result<Self, MeshError> {
        cylinder(&CylinderOptions {
            top: radius,
            bottom: radius,
            height,
            segments,
            ..Default::default()
        })
    }

    /// Closed Y-axis cone pointing toward +Y. Requires at least 3 segments.
    pub fn cone(radius: f32, height: f32, segments: u32) -> Result<Self, MeshError> {
        cylinder(&CylinderOptions {
            top: 0.0,
            bottom: radius,
            height,
            segments,
            ..Default::default()
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::shapes::tests::closed_volume;

    /// Normals of length one on the outer side of their triangles, and UVs inside the image.
    fn check(mesh: &MeshData) {
        for v in mesh.vertices() {
            assert!((v.normal.length() - 1.0).abs() < 1e-5);
            assert!(v.uv.iter().all(|c| (0.0..=1.0).contains(c)), "{v:?}");
        }
        for t in mesh.indices().as_chunks::<3>().0 {
            let v = t.map(|i| mesh.vertices()[i as usize]);
            let face = (v[1].position - v[0].position).cross(v[2].position - v[0].position);
            assert!(face.length() > 1e-9);
            assert!(v.iter().all(|v| face.dot(v.normal) > 0.0), "{v:?}");
        }
    }

    #[test]
    fn slices_of_cones_are_closed_with_the_exact_volume() {
        for (top, bottom) in [(1.0, 1.0), (0.5, 2.0), (2.0, 0.5), (0.0, 1.5), (1.5, 0.0)] {
            for sweep in [TAU, PI, 1.0, 5.0] {
                for rings in [1, 4] {
                    let options = CylinderOptions {
                        top,
                        bottom,
                        height: 3.0,
                        segments: 24,
                        rings,
                        start: 0.7,
                        sweep,
                        ..Default::default()
                    };
                    let mesh = cylinder(&options).unwrap();
                    check(&mesh);
                    // Triangles between the axis and each side of the regular outline.
                    let sector = 24.0 * (sweep / 24.0).sin() / 2.0;
                    let exact = sector * (top * top + top * bottom + bottom * bottom);
                    let volume = closed_volume(&mesh);
                    assert!((volume / exact - 1.0).abs() < 1e-4, "{volume} {exact}");
                    let open = cylinder(&CylinderOptions {
                        open: true,
                        ..options
                    });
                    let open = open.unwrap();
                    check(&open);
                    let tips = u32::from(top == 0.0) + u32::from(bottom == 0.0);
                    let faces = 24 * (2 * rings - tips);
                    assert_eq!(open.triangle_count(), faces as usize);
                }
            }
        }
    }

    #[test]
    fn parts_of_spheres_cover_their_area_and_look_outward() {
        for (sweep, polar_start, polar_sweep) in [
            (TAU, 0.0, PI),
            (TAU, 0.0, 1.0),
            (TAU, 2.0, PI - 2.0),
            (1.5, 0.5, 1.5),
            (0.3, 0.0, PI),
        ] {
            let mesh = sphere(&SphereOptions {
                radius: 2.0,
                sectors: 96,
                stacks: 64,
                start: -0.4,
                sweep,
                polar_start,
                polar_sweep,
            })
            .unwrap();
            check(&mesh);
            let area: f32 = mesh
                .indices()
                .as_chunks::<3>()
                .0
                .iter()
                .map(|t| {
                    let p = t.map(|i| mesh.vertices()[i as usize].position);
                    (p[1] - p[0]).cross(p[2] - p[0]).length() * 0.5
                })
                .sum();
            let exact = 4.0 * sweep * (polar_start.cos() - (polar_start + polar_sweep).cos());
            assert!((area / exact - 1.0).abs() < 2e-3, "{area} {exact}");
            for v in mesh.vertices() {
                assert!((v.position.length() - 2.0).abs() < 1e-5);
            }
        }
    }

    #[test]
    fn wrong_angles_and_sizes_are_errors() {
        let base = CylinderOptions::default();
        for options in [
            CylinderOptions {
                top: 0.0,
                bottom: 0.0,
                ..base
            },
            CylinderOptions { top: -1.0, ..base },
            CylinderOptions {
                top: f32::NAN,
                ..base
            },
            CylinderOptions {
                height: 0.0,
                ..base
            },
            CylinderOptions { rings: 0, ..base },
            CylinderOptions {
                segments: 2,
                ..base
            },
            CylinderOptions {
                segments: 0,
                sweep: 1.0,
                ..base
            },
            CylinderOptions {
                segments: u32::MAX,
                ..base
            },
            CylinderOptions {
                rings: u32::MAX,
                ..base
            },
            CylinderOptions { sweep: 0.0, ..base },
            CylinderOptions { sweep: 7.0, ..base },
            CylinderOptions {
                start: f32::INFINITY,
                ..base
            },
        ] {
            assert!(cylinder(&options).is_err(), "{options:?}");
        }
        let base = SphereOptions::default();
        for options in [
            SphereOptions {
                radius: 0.0,
                ..base
            },
            SphereOptions { stacks: 1, ..base },
            SphereOptions {
                stacks: 0,
                polar_sweep: 1.0,
                ..base
            },
            SphereOptions { sectors: 2, ..base },
            SphereOptions {
                sectors: u32::MAX,
                ..base
            },
            SphereOptions {
                polar_start: -0.1,
                ..base
            },
            SphereOptions {
                polar_start: 0.1,
                ..base
            },
            SphereOptions {
                polar_start: f32::NAN,
                ..base
            },
        ] {
            assert!(sphere(&options).is_err(), "{options:?}");
        }
    }
}
