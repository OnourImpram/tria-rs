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
    // Duplicate the exact first position at U=1 to avoid a seam crack.
    let (sin, cos) = (TAU * ((index % count) as f32 / count as f32)).sin_cos();
    Vec3::new(cos, 0.0, sin)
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

    fn cap(&mut self, radius: f32, y: f32, segments: u32) {
        let center = self.next();
        let normal = Vec3::Y * y.signum();
        self.vertex(Vec3::Y * y, normal, 0.5, 0.5);
        for i in 0..segments {
            let r = radial(i, segments);
            self.vertex(
                r * radius + Vec3::Y * y,
                normal,
                0.5 + r.x * 0.5,
                0.5 + r.z * 0.5 * y.signum(),
            );
            let a = center + 1 + i;
            let b = center + 1 + (i + 1) % segments;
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
        dimensions(&[radius])?;
        if sectors < 3 || stacks < 2 {
            return Err(MeshError::InvalidPrimitive);
        }
        budget((u64::from(sectors) + 1).saturating_mul(u64::from(stacks) + 1))?;
        let mut mesh = Builder::default();
        for j in 0..=stacks {
            let v = j as f32 / stacks as f32;
            let (sin, cos) = (PI * v).sin_cos();
            for i in 0..=sectors {
                let (normal, offset) = if j == 0 {
                    (Vec3::Y, -0.5)
                } else if j == stacks {
                    (-Vec3::Y, 0.5)
                } else {
                    (radial(i, sectors) * sin + Vec3::Y * cos, 0.0)
                };
                let u = ((i as f32 + offset) / sectors as f32).clamp(0.0, 1.0);
                mesh.vertex(normal * radius, normal, u, v);
            }
        }
        mesh.connect(sectors, stacks, true, true);
        mesh.finish()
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
    pub fn cylinder(radius: f32, height: f32, segments: u32) -> Result<Self, MeshError> {
        Self::revolved(radius, height, segments, false)
    }

    /// Closed Y-axis cone pointing toward +Y. Requires at least 3 segments.
    pub fn cone(radius: f32, height: f32, segments: u32) -> Result<Self, MeshError> {
        Self::revolved(radius, height, segments, true)
    }

    fn revolved(radius: f32, height: f32, segments: u32, cone: bool) -> Result<Self, MeshError> {
        dimensions(&[radius, height * 0.5])?;
        if segments < 3 {
            return Err(MeshError::InvalidPrimitive);
        }
        budget((u64::from(segments) + 1) * if cone { 3 } else { 4 })?;
        let mut mesh = Builder::default();
        for top in [true, false] {
            let y = height * if top { 0.5 } else { -0.5 };
            for i in 0..=segments {
                let (r, u, ring_radius) = if top && cone {
                    let step = i.saturating_sub(1);
                    (
                        radial(step * 2 + 1, segments * 2),
                        (step as f32 + 0.5) / segments as f32,
                        0.0,
                    )
                } else {
                    (radial(i, segments), i as f32 / segments as f32, radius)
                };
                let normal = if cone {
                    (r * height + Vec3::Y * radius)
                        .try_normalize()
                        .ok_or(MeshError::InvalidPrimitive)?
                } else {
                    r
                };
                mesh.vertex(
                    r * ring_radius + Vec3::Y * y,
                    normal,
                    u,
                    if top { 0.0 } else { 1.0 },
                );
            }
        }
        mesh.connect(segments, 1, cone, false);
        if !cone {
            mesh.cap(radius, height * 0.5, segments);
        }
        mesh.cap(radius, -height * 0.5, segments);
        mesh.finish()
    }
}
