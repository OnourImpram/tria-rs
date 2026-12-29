//! Light of an environment map on glossy surfaces, prepared once for both renderers.
//!
//! The split-sum approximation: the reflection is the environment, blurred by the GGX lobe
//! ([`EnvironmentCube`]), times the share that the surface reflects ([`split_sum_table`]).
//! `clustered_pbr_v5.wgsl` in `tria-wgpu` reads the same tables as textures.
use std::f32::consts::{PI, TAU};
use std::sync::{Arc, Mutex, OnceLock, PoisonError};

use tria_math::Vec3;

use crate::bands::{auto_workers, for_rows};
use crate::{EnvironmentLighting, EnvironmentMap, IblData, Material, environment_yaw::YawLookup};

/// Side of a cube face at the sharpest level.
const FACE: usize = 64;
/// GGX samples per texel. Each level is twice as coarse as the one before.
const SAMPLES: [u32; EnvironmentCube::LEVELS] = [1, 32, 64, 256, 512];

impl EnvironmentMap {
    /// Linear radiance from a direction, which needs no unit length. Texels of an image are
    /// blended bilinearly.
    #[must_use]
    pub fn sample(&self, direction: Vec3) -> [f32; 3] {
        self.sample_unit(direction.try_normalize().unwrap_or(Vec3::Y))
    }

    fn sample_unit(&self, d: Vec3) -> [f32; 3] {
        match self {
            Self::ProceduralSky {
                zenith,
                horizon,
                ground,
            } => {
                let far = if d.y >= 0.0 { zenith } else { ground };
                let t = d.y.abs().powf(0.6);
                std::array::from_fn(|k| horizon[k] * (1.0 - t) + far[k] * t)
            }
            Self::EquirectangularHdr {
                width,
                height,
                data,
            } => {
                let (w, h) = (*width as usize, *height as usize);
                if w == 0 || h == 0 {
                    return [0.0; 3];
                }
                let u = (d.z.atan2(d.x) / TAU).rem_euclid(1.0) * w as f32 - 0.5;
                let v = d.y.clamp(-1.0, 1.0).acos() / PI * h as f32 - 0.5;
                let (left, top) = (u.floor(), v.floor());
                let (tx, ty) = (u - left, v - top);
                let column = |x: f32| (x as isize).rem_euclid(w as isize) as usize;
                let row = |y: f32| y.clamp(0.0, (h - 1) as f32) as usize;
                let texel = |x: f32, y: f32| {
                    let at = 3 * (row(y) * w + column(x));
                    data.get(at..at + 3)
                        .map_or([0.0; 3], |rgb| [rgb[0], rgb[1], rgb[2]])
                };
                mix(
                    mix(texel(left, top), texel(left + 1.0, top), tx),
                    mix(texel(left, top + 1.0), texel(left + 1.0, top + 1.0), tx),
                    ty,
                )
            }
        }
    }
}

fn mix(a: [f32; 3], b: [f32; 3], t: f32) -> [f32; 3] {
    std::array::from_fn(|k| a[k] * (1.0 - t) + b[k] * t)
}

/// Environment blurred for roughness from 0 to 1, as six faces of a cube with several levels.
///
/// ```
/// use tria_render::{EnvironmentCube, IblData};
/// use tria_math::Vec3;
/// let studio = IblData::procedural_studio(1.0);
/// let cube = EnvironmentCube::new(&studio.map);
/// // The rough lobe above sees some of the darker ground.
/// assert!(cube.sample(Vec3::Y, 1.0)[1] > cube.sample(-Vec3::Y, 1.0)[1]);
/// ```
#[derive(Clone, Debug)]
pub struct EnvironmentCube {
    levels: Vec<Vec<[f32; 4]>>,
}

impl EnvironmentCube {
    /// Number of levels. Level `i` holds roughness `i / (LEVELS - 1)`.
    pub const LEVELS: usize = 5;

    /// Blurs `map`. This takes some milliseconds, so keep the result while the map stays.
    #[must_use]
    pub fn new(map: &EnvironmentMap) -> Self {
        // A texel costs about as much as some shaded pixels.
        Self::with_workers(map, auto_workers(1 << 20))
    }

    fn with_workers(map: &EnvironmentMap, workers: usize) -> Self {
        let levels = (0..Self::LEVELS).map(|level| {
            let size = Self::size(level);
            let roughness = level as f32 / (Self::LEVELS - 1) as f32;
            let lobe = GgxLobe::new(roughness, SAMPLES[level]);
            let mut texels = vec![[1.0; 4]; 6 * size * size];
            for_rows(&mut texels, size, workers, |row, texels| {
                let t = (row % size) as f32;
                for (x, texel) in texels.iter_mut().enumerate() {
                    let [s, t] = [x as f32, t].map(|i| (i + 0.5) / size as f32 * 2.0 - 1.0);
                    texel[..3].copy_from_slice(&lobe.blur(map, cube_direction(row / size, s, t)));
                }
            });
            texels
        });
        Self {
            levels: levels.collect(),
        }
    }

    /// Side of a face in texels at `level`.
    #[must_use]
    pub const fn size(level: usize) -> usize {
        FACE >> level
    }

    /// Linear radiance of all texels of one level with alpha one, or nothing beyond the last.
    /// Faces follow each other in the order `+X, -X, +Y, -Y, +Z, -Z`, rows from top to bottom,
    /// laid out as in a WebGPU cube texture.
    #[must_use]
    pub fn level(&self, level: usize) -> &[[f32; 4]] {
        self.levels.get(level).map_or(&[], Vec::as_slice)
    }

    /// Blurred radiance around `direction`, blended between texels, faces and levels like a
    /// GPU does it.
    #[must_use]
    pub fn sample(&self, direction: Vec3, roughness: f32) -> [f32; 3] {
        let level = Self::position(roughness);
        let at = CubePosition::new(direction);
        // A whole level reads the one before, so that both are always in range.
        let near = (level as usize).min(Self::LEVELS - 2);
        mix(
            self.sample_level(at, near),
            self.sample_level(at, near + 1),
            level - near as f32,
        )
    }

    /// Level for a roughness, with a fraction.
    fn position(roughness: f32) -> f32 {
        roughness.clamp(0.0, 1.0) * (Self::LEVELS - 1) as f32
    }

    fn sample_level(&self, CubePosition { face, s, t }: CubePosition, level: usize) -> [f32; 3] {
        let size = Self::size(level);
        let texels = &self.levels[level];
        let [u, v] = [s, t].map(|c| (c * 0.5 + 0.5) * size as f32 - 0.5);
        // Rounds down, because both are above -1.
        let [x, y] = [u, v].map(|c| (c + 1.0) as i32 - 1);
        let (tx, ty) = (u - x as f32, v - y as f32);
        let inside = 0..size as i32 - 1;
        let corners = if inside.contains(&x) && inside.contains(&y) {
            let first = (face * size + y as usize) * size + x as usize;
            let (top, bottom) = (&texels[first..first + 2], &texels[first + size..][..2]);
            [top[0], top[1], bottom[0], bottom[1]]
        } else {
            [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)].map(|(x, y)| {
                // Beyond the border lies the outermost row of the neighbouring face.
                let [s, t] = [x, y].map(|i| (i as f32 + 0.5) / size as f32 * 2.0 - 1.0);
                let at = CubePosition::new(cube_direction(face, s, t));
                let index = |c: f32| (((c * 0.5 + 0.5) * size as f32) as usize).min(size - 1);
                texels[(at.face * size + index(at.t)) * size + index(at.s)]
            })
        };
        let weights = [
            (1.0 - tx) * (1.0 - ty),
            tx * (1.0 - ty),
            (1.0 - tx) * ty,
            tx * ty,
        ];
        let mut sum = [0.0; 4];
        for (texel, weight) in corners.iter().zip(weights) {
            for (sum, value) in sum.iter_mut().zip(texel) {
                *sum += value * weight;
            }
        }
        [sum[0], sum[1], sum[2]]
    }
}

/// Unit direction to a point of a cube face. `s` runs right and `t` down from -1 to 1.
fn cube_direction(face: usize, s: f32, t: f32) -> Vec3 {
    let raw = match face {
        0 => Vec3::new(1.0, -t, -s),
        1 => Vec3::new(-1.0, -t, s),
        2 => Vec3::new(s, 1.0, t),
        3 => Vec3::new(s, -1.0, -t),
        4 => Vec3::new(s, -t, 1.0),
        _ => Vec3::new(-s, -t, -1.0),
    };
    raw * (1.0 / raw.length())
}

/// Point of a cube that a direction of any length hits, the inverse of [`cube_direction`].
#[derive(Clone, Copy)]
struct CubePosition {
    face: usize,
    s: f32,
    t: f32,
}

impl CubePosition {
    fn new(d: Vec3) -> Self {
        let (x, y, z) = (d.x.abs(), d.y.abs(), d.z.abs());
        let (face, s, t, depth) = if x >= y && x >= z {
            if d.x > 0.0 {
                (0, -d.z, -d.y, x)
            } else {
                (1, d.z, -d.y, x)
            }
        } else if y >= z {
            if d.y > 0.0 {
                (2, d.x, d.z, y)
            } else {
                (3, d.x, -d.z, y)
            }
        } else if d.z > 0.0 {
            (4, d.x, -d.y, z)
        } else {
            (5, -d.x, -d.y, z)
        };
        let scale = 1.0 / depth.max(1e-20);
        Self {
            face,
            s: s * scale,
            t: t * scale,
        }
    }
}

/// Half vectors around +Z, spread like the GGX distribution. The angle about Z takes
/// `offset` as its first step.
fn ggx_half_vectors(roughness: f32, count: u32, offset: f32) -> impl Iterator<Item = Vec3> {
    let a2 = roughness.powi(4);
    (0..count).map(move |i| {
        let (sin, cos) = (TAU * (i as f32 + offset) / count as f32).sin_cos();
        // The bits of `i` behind the binary point in reverse order.
        let spread = i.reverse_bits() as f32 * 2.328_306_4e-10;
        let z2 = ((1.0 - spread) / (1.0 + (a2 - 1.0) * spread)).max(0.0);
        let side = (1.0 - z2).max(0.0).sqrt();
        Vec3::new(cos * side, sin * side, z2.sqrt())
    })
}

/// Light directions of a mirror with this roughness, seen head-on along +Z, and their weights.
struct GgxLobe(Vec<(Vec3, f32)>);

impl GgxLobe {
    fn new(roughness: f32, count: u32) -> Self {
        if count <= 1 {
            return Self(vec![(Vec3::Z, 1.0)]);
        }
        let lights = ggx_half_vectors(roughness, count, 0.5).map(|h| h * (2.0 * h.z) - Vec3::Z);
        let lit: Vec<_> = lights.filter(|l| l.z > 0.0).map(|l| (l, l.z)).collect();
        let sum: f32 = lit.iter().map(|(_, weight)| weight).sum();
        Self(lit.into_iter().map(|(l, w)| (l, w / sum)).collect())
    }

    /// Mean radiance of the lobe around the unit vector `n`.
    fn blur(&self, map: &EnvironmentMap, n: Vec3) -> [f32; 3] {
        let up = if n.y.abs() < 0.999 { Vec3::Y } else { Vec3::X };
        let x = up.cross(n).try_normalize().unwrap_or(Vec3::X);
        let y = n.cross(x);
        let mut sum = [0.0; 3];
        for (l, weight) in &self.0 {
            let light = map.sample_unit(x * l.x + y * l.y + n * l.z);
            for (sum, light) in sum.iter_mut().zip(light) {
                *sum += light * weight;
            }
        }
        sum
    }
}

/// Reflected share of an even environment, as factor and summand of the reflectance.
///
/// The table has `size` rows for roughness and as many columns for the cosine between normal
/// and view, both from 0 to 1 at texel centers.
#[must_use]
pub fn split_sum_table(size: usize) -> Vec<[f32; 2]> {
    const COUNT: u32 = 64;
    let center = |i: usize| (i as f32 + 0.5) / size as f32;
    let mut table = Vec::with_capacity(size * size);
    for row in 0..size {
        let roughness = center(row).max(0.02);
        let k = roughness * roughness * 0.5;
        let open = |cosine: f32| cosine / (cosine * (1.0 - k) + k).max(1e-5);
        let halves: Vec<Vec3> = ggx_half_vectors(roughness, COUNT, 0.0).collect();
        for column in 0..size {
            let nv = center(column).max(0.01);
            let side = (1.0 - nv * nv).sqrt();
            let mut sum = [0.0; 2];
            for h in &halves {
                let vh = (side * h.x + nv * h.z).max(0.0);
                let nl = 2.0 * vh * h.z - nv;
                if nl > 0.0 {
                    let seen = open(nv) * open(nl) * vh / (h.z * nv).max(1e-5);
                    let grazing = (1.0 - vh).powi(5);
                    sum[0] += (1.0 - grazing) * seen;
                    sum[1] += grazing * seen;
                }
            }
            table.push(sum.map(|s| s / COUNT as f32));
        }
    }
    table
}

/// Bilinear lookup in a [`split_sum_table`] of this size.
const TABLE: usize = 64;

fn split_sum(nv: f32, roughness: f32) -> [f32; 2] {
    static SHARES: OnceLock<Vec<[f32; 2]>> = OnceLock::new();
    let table = SHARES.get_or_init(|| split_sum_table(TABLE));
    let place = |v: f32| {
        let v = (v * TABLE as f32 - 0.5).clamp(0.0, (TABLE - 1) as f32);
        let low = (v as usize).min(TABLE - 2);
        (low, v - low as f32)
    };
    let ((x, tx), (y, ty)) = (place(nv), place(roughness));
    let at = y * TABLE + x;
    std::array::from_fn(|k| {
        let row = |at: usize| table[at][k] * (1.0 - tx) + table[at + 1][k] * tx;
        row(at) * (1.0 - ty) + row(at + TABLE) * ty
    })
}

/// Blurred cubes of the environments drawn last, so that they are made once and not per image.
fn cached_cube(map: &EnvironmentMap, workers: usize) -> Arc<EnvironmentCube> {
    const KEPT: usize = 4;
    static CUBES: Mutex<Vec<(EnvironmentMap, Arc<EnvironmentCube>)>> = Mutex::new(Vec::new());
    let find = |cubes: &mut Vec<(EnvironmentMap, Arc<EnvironmentCube>)>| {
        let i = cubes.iter().position(|(known, _)| same(known, map))?;
        let hit = cubes.remove(i);
        cubes.push(hit.clone());
        Some(hit.1)
    };
    let lock = || CUBES.lock().unwrap_or_else(PoisonError::into_inner);
    if let Some(cube) = find(&mut lock()) {
        return cube;
    }
    // Made outside the lock, so that images with other environments do not wait.
    let cube = Arc::new(EnvironmentCube::with_workers(map, workers));
    let mut cubes = lock();
    if let Some(first) = find(&mut cubes) {
        return first;
    }
    if cubes.len() == KEPT {
        cubes.remove(0);
    }
    cubes.push((map.clone(), cube.clone()));
    cube
}

/// Equality without reading the texels: a revision belongs to one content.
fn same(a: &EnvironmentMap, b: &EnvironmentMap) -> bool {
    use EnvironmentMap::EquirectangularHdr as Hdr;
    match (a, b) {
        (
            Hdr {
                width,
                height,
                data,
            },
            Hdr {
                width: w,
                height: h,
                data: d,
            },
        ) => (width, height, data.revision()) == (w, h, d.revision()),
        (Hdr { .. }, _) | (_, Hdr { .. }) => false,
        _ => a == b,
    }
}

/// [`IblData`] prepared for shading.
pub(crate) struct Environment<'a> {
    ibl: &'a IblData,
    irradiance: EnvironmentLighting,
    cube: Arc<EnvironmentCube>,
    yaw: Option<YawLookup>,
}

/// Inputs of one surface point, after textures. Factors are clamped to their range.
pub(crate) struct EnvironmentSurface<'a> {
    pub material: &'a Material,
    pub normal: Vec3,
    /// Normal that mirrors the environment, bent by a stretched highlight.
    pub mirror: Vec3,
    /// Unit direction to the eye.
    pub view: Vec3,
    pub albedo: [f32; 3],
    pub metallic: f32,
    pub roughness: f32,
    pub f0: [f32; 3],
    pub f90: f32,
    pub clearcoat: f32,
    pub transmission: f32,
}

impl<'a> Environment<'a> {
    pub(crate) fn new(ibl: &'a IblData, workers: usize, yaw: Option<YawLookup>) -> Self {
        Self {
            ibl,
            irradiance: EnvironmentLighting {
                intensity: ibl.intensity,
                ..ibl.sh9
            },
            cube: cached_cube(&ibl.map, workers),
            yaw,
        }
    }

    fn lookup_direction(&self, direction: Vec3) -> Vec3 {
        self.yaw.map_or(direction, |yaw| yaw.rotate(direction))
    }

    /// Radiance from around `direction`. A mirror reads the map itself, which can be sharper
    /// than the cube.
    fn blurred(&self, direction: Vec3, roughness: f32) -> [f32; 3] {
        let direction = self.lookup_direction(direction);
        let level = EnvironmentCube::position(roughness);
        let light = if level < 1.0 {
            let sharp = self.ibl.map.sample(direction);
            let blurred = self.cube.sample_level(CubePosition::new(direction), 1);
            mix(sharp, blurred, level)
        } else {
            self.cube.sample(direction, roughness)
        };
        light.map(|c| c * self.ibl.intensity)
    }

    /// Radiance reflected and let through to the eye, the environment part of `fs_main` in
    /// WGSL.
    pub(crate) fn shade(&self, s: &EnvironmentSurface<'_>) -> [f32; 3] {
        self.shade_impl::<true>(s)
    }

    pub(crate) fn shade_without_through(&self, s: &EnvironmentSurface<'_>) -> [f32; 3] {
        self.shade_impl::<false>(s)
    }

    // Only the separately preflighted static opaque profile reaches this path.
    // Keep the existing split-sum, irradiance, Fresnel and reflected direction;
    // the two already separated indirect contributions receive different visibility.
    pub(crate) fn shade_occluded(
        &self,
        s: &EnvironmentSurface<'_>,
        visibility: f32,
    ) -> [f32; 3] {
        let ao = visibility.clamp(0.0, 1.0);
        if ao == 0.0 {
            return [0.0; 3];
        }
        if ao == 1.0 {
            return self.shade(s);
        }
        let (n, v) = (s.normal, s.view);
        let reflected = |n: Vec3| n * (2.0 * n.dot(v)) - v;
        let nv = n.dot(v).max(0.0001);
        let grazing = (1.0 - nv.min(1.0)).powi(5);
        let irradiance = self.irradiance.evaluate_irradiance(self.lookup_direction(n));
        let mirrored = self.blurred(reflected(s.mirror), s.roughness);
        let [factor, summand] = split_sum(nv, s.roughness);
        let spec_visibility =
            crate::ibl_occlusion::specular_visibility(n.dot(v), ao, s.roughness);
        std::array::from_fn(|c| {
            let f0 = s.f0[c];
            let f = f0 + ((s.f90 * (1.0 - s.roughness)).max(f0) - f0) * grazing;
            let body = (1.0 - f) * (1.0 - s.metallic);
            let diffuse = body * irradiance[c] * s.albedo[c];
            let specular = mirrored[c] * (f * factor + s.f90 * summand);
            diffuse * crate::ibl_occlusion::multi_bounce(ao, s.albedo[c] * (1.0 - s.metallic))
                + specular * crate::ibl_occlusion::multi_bounce(spec_visibility, f0)
        })
    }

    fn shade_impl<const ENVIRONMENT_THROUGH: bool>(&self, s: &EnvironmentSurface<'_>) -> [f32; 3] {
        let (n, v) = (s.normal, s.view);
        let reflected = |n: Vec3| n * (2.0 * n.dot(v)) - v;
        let nv = n.dot(v).max(0.0001);
        let grazing = (1.0 - nv.min(1.0)).powi(5);
        let irradiance = self
            .irradiance
            .evaluate_irradiance(self.lookup_direction(n));
        let mirrored = self.blurred(reflected(s.mirror), s.roughness);
        let [factor, summand] = split_sum(nv, s.roughness);

        let coat = if s.clearcoat > 0.0 {
            let roughness = s.material.clearcoat_roughness.clamp(0.045, 1.0);
            let [factor, summand] = split_sum(nv, roughness);
            let share = s.clearcoat * ((0.04 + 0.96 * grazing) * factor + summand);
            self.blurred(reflected(n), roughness).map(|c| c * share)
        } else {
            [0.0; 3]
        };
        let behind = if ENVIRONMENT_THROUGH && s.transmission > 0.0 {
            let eta = 1.0 / s.material.effective_ior();
            let cosine = n.dot(v);
            let inner = (1.0 - eta * eta * (1.0 - cosine * cosine)).max(0.0).sqrt();
            let bent = n * (eta * cosine - inner) - v * eta;
            let share = s.transmission * (1.0 - s.metallic);
            self.blurred(bent, s.roughness).map(|c| c * share)
        } else {
            [0.0; 3]
        };
        std::array::from_fn(|c| {
            let f0 = s.f0[c];
            let f = f0 + ((s.f90 * (1.0 - s.roughness)).max(f0) - f0) * grazing;
            let body = (1.0 - f) * (1.0 - s.metallic) * (1.0 - s.transmission);
            (body * irradiance[c] + behind[c]) * s.albedo[c]
                + mirrored[c] * (f * factor + s.f90 * summand)
                + coat[c]
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sky() -> EnvironmentMap {
        EnvironmentMap::ProceduralSky {
            zenith: [0.35, 0.65, 1.4],
            horizon: [1.1, 0.85, 0.6],
            ground: [0.12, 0.10, 0.09],
        }
    }

    #[test]
    fn faces_meet_at_all_twelve_edges_and_have_an_inverse() {
        type At = (usize, f32, f32);
        let edges: [(At, At); 12] = [
            ((0, 1.0, 0.25), (5, -1.0, 0.25)),
            ((0, -1.0, -0.35), (4, 1.0, -0.35)),
            ((0, 0.4, -1.0), (2, 1.0, -0.4)),
            ((0, 0.4, 1.0), (3, 1.0, 0.4)),
            ((1, 1.0, -0.2), (4, -1.0, -0.2)),
            ((1, -1.0, 0.6), (5, 1.0, 0.6)),
            ((1, -0.3, -1.0), (2, -1.0, -0.3)),
            ((1, -0.3, 1.0), (3, -1.0, 0.3)),
            ((4, 0.5, -1.0), (2, 0.5, 1.0)),
            ((4, 0.5, 1.0), (3, 0.5, -1.0)),
            ((5, 0.5, -1.0), (2, -0.5, -1.0)),
            ((5, 0.5, 1.0), (3, -0.5, 1.0)),
        ];
        for ((face, s, t), (other, u, v)) in edges {
            let gap = cube_direction(face, s, t) - cube_direction(other, u, v);
            assert!(gap.length() < 1e-6, "face {face} and face {other}");
        }
        for face in 0..6 {
            let at = CubePosition::new(cube_direction(face, 0.3, -0.8) * 7.0);
            assert_eq!(at.face, face);
            assert!((at.s - 0.3).abs() < 1e-6 && (at.t + 0.8).abs() < 1e-6);
        }
    }

    #[test]
    fn blur_keeps_an_even_light_and_matches_many_samples() {
        let even = EnvironmentMap::ProceduralSky {
            zenith: [1.5, 0.75, 0.25],
            horizon: [1.5, 0.75, 0.25],
            ground: [1.5, 0.75, 0.25],
        };
        let cube = EnvironmentCube::new(&even);
        for level in 0..EnvironmentCube::LEVELS {
            assert_eq!(
                cube.level(level).len(),
                6 * EnvironmentCube::size(level).pow(2)
            );
            for texel in cube.level(level) {
                for (got, expected) in texel.iter().zip([1.5, 0.75, 0.25, 1.0]) {
                    assert!((got - expected).abs() < 1e-4, "level {level}: {got}");
                }
            }
        }
        assert!(cube.level(EnvironmentCube::LEVELS).is_empty());

        let n = Vec3::new(0.3, 0.8, -0.5).try_normalize().unwrap();
        let few = GgxLobe::new(0.5, 64).blur(&sky(), n);
        let many = GgxLobe::new(0.5, 2048).blur(&sky(), n);
        for (a, b) in few.iter().zip(many) {
            assert!((a - b).abs() < 0.02, "{few:?} is not {many:?}");
        }
    }

    #[test]
    fn a_cube_reads_like_its_map_and_has_no_seams() {
        let (map, mut worst) = (sky(), 0.0_f32);
        let cube = EnvironmentCube::new(&map);
        for i in 0..4000 {
            let (y, turn) = ((i as f32 + 0.5) / 2000.0 - 1.0, i as f32 * 2.4);
            let side = (1.0 - y * y).sqrt();
            let d = Vec3::new(side * turn.cos(), y, side * turn.sin());
            for (a, b) in cube.sample(d, 0.0).iter().zip(map.sample(d)) {
                worst = worst.max((a - b).abs());
            }
        }
        // The sky has a sharp bend at the horizon, which the texels round off.
        assert!(worst < 0.09, "{worst}");
        // Steps of 1/500 of a face across the edge from +X to +Y, at the coarsest level.
        let at = |i: i32| cube.sample(Vec3::new(1.0, 1.0 + i as f32 * 0.004, 0.3), 1.0);
        for i in -50..50 {
            let jump = (at(i)[2] - at(i + 1)[2]).abs();
            assert!(jump < 0.004, "step {i} jumps by {jump}");
        }
    }

    #[test]
    fn an_even_environment_reflects_the_split_sum() {
        // Head-on the smoothest surface reflects its reflectance and nothing on top.
        let [factor, summand] = split_sum(1.0, 0.02);
        assert!((factor - 1.0).abs() < 0.01 && summand.abs() < 0.001);
        // A lookup agrees with a finer table.
        let fine = split_sum_table(256);
        for (nv, roughness) in [(0.1, 0.3), (0.35, 0.8), (0.8, 0.1), (0.95, 1.0)] {
            let index = |v: f32| ((v * 256.0) as usize).min(255);
            let expected = fine[index(roughness) * 256 + index(nv)];
            let got = split_sum(nv, roughness);
            for k in 0..2 {
                assert!(
                    (got[k] - expected[k]).abs() < 0.02,
                    "{nv}, {roughness}: {got:?} is not {expected:?}"
                );
            }
        }
    }

    #[test]
    fn an_edited_map_never_reads_an_old_cube() {
        let map = |value: f32| EnvironmentMap::EquirectangularHdr {
            width: 4,
            height: 2,
            data: vec![value; 24].into(),
        };
        let mut edited = map(1.0);
        for round in 0..12 {
            let light = cached_cube(&edited, 1).sample(Vec3::X, 1.0)[0];
            assert!((light - 1.0 - round as f32).abs() < 1e-3);
            assert_eq!(
                cached_cube(&sky(), 1).level(4),
                EnvironmentCube::new(&sky()).level(4)
            );
            let EnvironmentMap::EquirectangularHdr { data, .. } = &mut edited else {
                unreachable!()
            };
            data.to_mut().fill(2.0 + round as f32);
        }
    }
}
