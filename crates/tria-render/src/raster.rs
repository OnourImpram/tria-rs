//! Six-plane homogeneous clipping, half-open coverage and perspective interpolation.
use crate::{Draw, Frame, FrameError, Material, SoftwareFramebuffer};
use tria_math::Vec3;

#[derive(Clone, Copy, Default)]
struct Corner {
    clip: [f32; 4],
    world: Vec3,
    normal: Vec3,
    uv: [f32; 2],
}
impl Corner {
    fn mix(self, b: Self, t: f32) -> Self {
        Self {
            clip: std::array::from_fn(|i| self.clip[i] * (1. - t) + b.clip[i] * t),
            world: self.world.lerp(b.world, t),
            normal: self.normal.lerp(b.normal, t),
            uv: std::array::from_fn(|i| self.uv[i] * (1. - t) + b.uv[i] * t),
        }
    }
    fn distances(self) -> [f32; 6] {
        let [x, y, z, w] = self.clip;
        [w + x, w - x, w + y, w - y, z, w - z]
    }
}
fn clip(tri: [Corner; 3], mut emit: impl FnMut([Corner; 3])) {
    let mut poly = [Corner::default(); 12];
    poly[..3].copy_from_slice(&tri);
    let mut scratch = poly;
    let mut n = 3;
    for plane in 0..6 {
        let mut prev = poly[n - 1];
        let mut d0 = prev.distances()[plane];
        let mut next = 0;
        for &p in &poly[..n] {
            let d = p.distances()[plane];
            if (d0 < 0.) != (d < 0.) && d != 0. && d0 != 0. {
                if next == scratch.len() {
                    return;
                }
                scratch[next] = prev.mix(p, d0 / (d0 - d));
                next += 1;
            }
            if d >= 0. {
                if next == scratch.len() {
                    return;
                }
                scratch[next] = p;
                next += 1
            }
            prev = p;
            d0 = d;
        }
        if next < 3 {
            return;
        }
        n = next;
        std::mem::swap(&mut poly, &mut scratch);
    }
    for i in 2..n {
        emit([poly[0], poly[i - 1], poly[i]])
    }
}
pub(crate) fn encode(c: f32) -> u8 {
    let v = if c <= 0.0031308 {
        12.92 * c
    } else {
        1.055 * c.powf(1. / 2.4) - 0.055
    };
    (v.clamp(0., 1.) * 255.).round() as u8
}
pub(crate) fn decode(c: u8) -> f32 {
    let v = c as f32 / 255.;
    if v <= 0.04045 {
        v / 12.92
    } else {
        ((v + 0.055) / 1.055).powf(2.4)
    }
}
fn rgba(c: [f32; 4]) -> [u8; 4] {
    [
        encode(c[0]),
        encode(c[1]),
        encode(c[2]),
        (c[3].clamp(0., 1.) * 255.).round() as u8,
    ]
}
fn shade(
    frame: &Frame,
    m: &Material,
    pos: Vec3,
    normal: Vec3,
    uv: [f32; 2],
    light: Vec3,
) -> Option<[f32; 4]> {
    let mut base = m.base_color;
    if let Some(tex) = &m.texture {
        for (c, t) in base.iter_mut().zip(tex.sample(uv)) {
            *c *= t
        }
    }
    if let Some(cutoff) = m.alpha_cutoff {
        if base[3] < cutoff {
            return None;
        }
        base[3] = 1.0;
    }
    if m.unlit {
        return Some(base);
    }
    let view = (frame.eye - pos).try_normalize().unwrap_or(Vec3::Z);
    let h = (view + light).try_normalize().unwrap_or(Vec3::ZERO);
    let n = if normal.dot(view) < 0. {
        -normal
    } else {
        normal
    };
    let nl = n.dot(light).clamp(0., 1.);
    let nv = n.dot(view).max(0.0001);
    let nh = n.dot(h).clamp(0., 1.);
    let vh = view.dot(h).clamp(0., 1.);
    let r = m.roughness.max(0.045);
    let a2 = r.powi(4);
    let pi = std::f32::consts::PI;
    let d = a2 / (pi * (nh * nh * (a2 - 1.) + 1.).powi(2));
    let k = (r + 1.).powi(2) / 8.;
    let g = |x: f32| x / (x * (1. - k) + k);
    let spec = d * g(nl) * g(nv) / (4. * nl * nv).max(0.0001);
    for (i, c) in base[..3].iter_mut().enumerate() {
        let f0 = 0.04 * (1. - m.metallic) + *c * m.metallic;
        let f = f0 + (1. - f0) * (1. - vh).powi(5);
        let diffuse = (1. - f) * (1. - m.metallic) * *c / pi;
        let linear =
            (diffuse + spec * f) * frame.sun.color[i] * nl + frame.ambient[i] * *c + m.emissive[i];
        *c = linear / (1. + linear)
    }
    Some(base)
}
type Point = [f32; 2];
fn edge(a: Point, b: Point, p: Point) -> f32 {
    (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
}
fn inclusive(a: Point, b: Point) -> bool {
    a[1] > b[1] || (a[1] == b[1] && a[0] < b[0])
}
impl SoftwareFramebuffer {
    /// Draw a complete frame. Uses sRGB output, GGX directional lighting, alpha
    /// masking and source-over blending. Input draws must be sorted. Unlike
    /// the GPU path, this reference implementation does not cast shadows.
    pub fn render(&mut self, frame: &Frame) -> Result<(), FrameError> {
        frame.validate()?;
        self.clear(rgba(frame.clear), 1.);
        let light = frame
            .sun
            .direction
            .try_normalize()
            .ok_or(FrameError::Lighting)?;
        let mut cache = Vec::new();
        for draw in &frame.draws {
            cache.clear();
            cache
                .try_reserve(draw.mesh.vertices().len())
                .map_err(|_| FrameError::Size)?;
            for v in draw.mesh.vertices() {
                let p = draw
                    .model
                    .transform_point(v.position)
                    .ok_or(FrameError::Transform(draw.node))?;
                let clip = frame.view_projection.transform_vec4([p.x, p.y, p.z, 1.]);
                if clip.iter().any(|x| !x.is_finite()) {
                    return Err(FrameError::Transform(draw.node));
                }
                cache.push(Corner {
                    world: p,
                    normal: draw.normal.transform_vector(v.normal),
                    clip,
                    uv: v.uv,
                });
            }
            for ids in draw.mesh.indices().chunks_exact(3) {
                let tri = [
                    cache[ids[0] as usize],
                    cache[ids[1] as usize],
                    cache[ids[2] as usize],
                ];
                if tri.iter().all(|p| p.distances().iter().all(|d| *d >= 0.)) {
                    self.triangle(frame, draw, tri, light)
                } else {
                    clip(tri, |t| self.triangle(frame, draw, t, light))
                }
            }
        }
        Ok(())
    }
    /// Flatten the current sRGB target for an image encoder or canvas.
    pub fn rgba8(&self) -> &[u8] {
        self.pixels().as_flattened()
    }
    fn triangle(&mut self, frame: &Frame, draw: &Draw, mut tri: [Corner; 3], sun: Vec3) {
        if tri.iter().any(|p| p.clip[3] <= 0.) {
            return;
        }
        let (width, height) = (self.width() as usize, self.height() as usize);
        let mut p = tri.map(|v| {
            [
                (v.clip[0] / v.clip[3] + 1.) * 0.5 * width as f32,
                (1. - v.clip[1] / v.clip[3]) * 0.5 * height as f32,
            ]
        });
        let area = edge(p[0], p[1], p[2]);
        if area.abs() < 1e-7 {
            return;
        }
        if area < 0. {
            p.swap(1, 2);
            tri.swap(1, 2)
        }
        let area = area.abs();
        let pairs = [(p[1], p[2]), (p[2], p[0]), (p[0], p[1])];
        let rules = pairs.map(|(a, b)| inclusive(a, b));
        let lo = |k: usize| p.iter().map(|q| q[k]).fold(f32::INFINITY, f32::min).floor() as usize;
        let hi = |k: usize| {
            p.iter()
                .map(|q| q[k])
                .fold(f32::NEG_INFINITY, f32::max)
                .ceil() as usize
        };
        let min_x = lo(0);
        let max_x = hi(0).min(width);
        let flat = (tri[1].world - tri[0].world)
            .cross(tri[2].world - tri[0].world)
            .try_normalize()
            .unwrap_or(Vec3::Y);
        let iw = tri.map(|v| 1. / v.clip[3]);
        let z = tri.map(|v| v.clip[2] / v.clip[3]);
        for y in lo(1)..hi(1).min(height) {
            for x in min_x..max_x {
                let e = pairs.map(|(a, b)| edge(a, b, [x as f32 + 0.5, y as f32 + 0.5]));
                if (0..3).any(|i| e[i] < 0. || (e[i] == 0. && !rules[i])) {
                    continue;
                }
                let depth = (e[0] * z[0] + e[1] * z[1] + e[2] * z[2]) / area;
                let i = y * width + x;
                if !(0.0..self.depth[i]).contains(&depth) {
                    continue;
                }
                let w = [e[0] * iw[0], e[1] * iw[1], e[2] * iw[2]];
                let sum = w.iter().sum::<f32>();
                if !sum.is_finite() || sum <= 0. {
                    continue;
                }
                let [a, b, c] = w.map(|v| v / sum);
                let pos = tri[0].world * a + tri[1].world * b + tri[2].world * c;
                let n = tri[0].normal * a + tri[1].normal * b + tri[2].normal * c;
                let uv =
                    std::array::from_fn(|k| tri[0].uv[k] * a + tri[1].uv[k] * b + tri[2].uv[k] * c);
                let Some(mut src) = shade(
                    frame,
                    &draw.material,
                    pos,
                    n.try_normalize().unwrap_or(flat),
                    uv,
                    sun,
                ) else {
                    continue;
                };
                if draw.material.transparent() {
                    let alpha = src[3];
                    let dst = self.color[i];
                    for k in 0..3 {
                        src[k] = src[k] * alpha + decode(dst[k]) * (1. - alpha)
                    }
                    src[3] = alpha + (dst[3] as f32 / 255.) * (1. - alpha);
                } else {
                    self.depth[i] = depth
                }
                self.color[i] = rgba(src);
            }
        }
    }
}
