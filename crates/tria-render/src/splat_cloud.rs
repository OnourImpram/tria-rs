//! Gaussian clouds that stay where they are while the camera moves.
//!
//! A [`SplatCloudBatch`] holds the cloud itself, packed as the GPU reads it, and not its picture
//! for one camera as [`crate::SplatBatch`] does. The GPU renderer uploads it once, projects it in
//! the vertex shader, and gets a new drawing order only when the direction of view changes. This
//! module also has the reference projection, which the CPU renderer uses and the shader is
//! compared with.

use tria_geometry::Aabb;
use tria_math::{Mat4, Vec3};

use crate::{SharedBuffer, SplatRecord};

/// The faintest contribution of a splat to a pixel that is still drawn.
pub(crate) const MIN_ALPHA: f32 = 0.004;
/// Bits that number a splat in a drawing order.
const INDEX_BITS: u32 = 21;

/// Gaussians in 32 bytes each, and the view-dependent part of their color beside them.
///
/// Words of one splat: the position as three `f32`, the scale as three `f16`, the rotation as its
/// smallest three components in 15 bits each with two bits that name the fourth, and color and
/// opacity as four `f16`. Clones share the data.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct PackedSplats {
    words: SharedBuffer<[u32; 8]>,
    harmonics: SharedBuffer<[u32; 4]>,
    degree: u8,
    bounds: Option<Aabb>,
}

impl PackedSplats {
    /// Most splats in one cloud.
    pub const MAX_SPLATS: usize = 1 << INDEX_BITS;

    /// Packs raw records. The ones that cannot be seen or are not finite are left out.
    ///
    /// `harmonics` are the coefficients above degree 0 for each record, in the order of the 3DGS
    /// `f_rest` properties, and `degree` (at most 3) says how many of them count.
    ///
    /// # Errors
    /// More than [`Self::MAX_SPLATS`] records, or a number of coefficients that differs from the
    /// number of records.
    pub fn pack(
        records: impl IntoIterator<Item = SplatRecord>,
        harmonics: Option<&[[[f32; 3]; 15]]>,
        degree: u8,
    ) -> Result<Self, &'static str> {
        let degree = if harmonics.is_some() {
            degree.min(3)
        } else {
            0
        };
        let (mut words, mut sh) = (Vec::new(), Vec::new());
        let (mut min, mut max) = (Vec3::ONE * f32::INFINITY, Vec3::ONE * f32::NEG_INFINITY);
        let mut count = 0;
        for (i, s) in records.into_iter().enumerate() {
            count = i + 1;
            if count > Self::MAX_SPLATS {
                return Err("too many splats in one cloud");
            }
            let numbers = s
                .position
                .iter()
                .chain(&s.scale_or_conic)
                .chain(&s.rotation);
            if !numbers.chain(&s.color).all(|v| v.is_finite())
                || s.opacity.is_nan()
                || s.opacity < MIN_ALPHA
            {
                continue;
            }
            let rest = harmonics.map(|all| all.get(i).ok_or("fewer coefficients than splats"));
            if let Some(rest) = rest.transpose()?.filter(|_| degree > 0) {
                let used = &rest[..usize::from(degree) * (usize::from(degree) + 2)];
                let halves: Vec<f32> = used.iter().flatten().copied().collect();
                let mut row = [0_u32; 24];
                for (word, pair) in row.iter_mut().zip(halves.chunks(2)) {
                    *word = halves_word(pair[0], pair.get(1).copied().unwrap_or(0.0));
                }
                sh.extend_from_slice(&row.as_chunks::<4>().0[..harmonic_texels(degree)]);
            }
            let p = Vec3::from_array(s.position);
            (min, max) = (min.min(p), max.max(p));
            words.push(pack_splat(&s));
        }
        if harmonics.is_some_and(|all| all.len() != count) {
            return Err("more coefficients than splats");
        }
        Ok(Self {
            bounds: if words.is_empty() {
                None
            } else {
                Aabb::new(min, max)
            },
            words: words.into(),
            harmonics: sh.into(),
            degree,
        })
    }

    /// Number of splats.
    #[must_use]
    pub fn len(&self) -> usize {
        self.words.len()
    }

    /// Whether there is nothing to draw.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.words.is_empty()
    }

    /// Box around the centers.
    #[must_use]
    pub const fn bounds(&self) -> Option<Aabb> {
        self.bounds
    }

    /// Degree of the spherical harmonics, 0 when the color does not depend on the view.
    #[must_use]
    pub const fn degree(&self) -> u8 {
        self.degree
    }

    /// Where the splats are.
    pub fn centers(&self) -> impl Iterator<Item = [f32; 3]> {
        self.words
            .iter()
            .map(|w| [w[0], w[1], w[2]].map(f32::from_bits))
    }

    /// The packed splats, eight words each.
    #[must_use]
    pub const fn words(&self) -> &SharedBuffer<[u32; 8]> {
        &self.words
    }

    /// The packed coefficients, 2, 3 or 6 groups of four words for each splat of degree 1, 2, 3.
    #[must_use]
    pub const fn harmonics(&self) -> &SharedBuffer<[u32; 4]> {
        &self.harmonics
    }

    fn coefficient(&self, splat: usize, k: usize) -> [f32; 3] {
        let texels = harmonic_texels(self.degree);
        let row = &self.harmonics[splat * texels..][..texels];
        std::array::from_fn(|c| {
            let i = 3 * k + c;
            half_to_f32((row[i / 8][i / 2 % 4] >> (16 * (i % 2))) as u16)
        })
    }
}

/// Groups of four words that hold the coefficients of one splat.
#[must_use]
pub(crate) const fn harmonic_texels(degree: u8) -> usize {
    match degree {
        0 => 0,
        1 => 2,
        2 => 3,
        _ => 6,
    }
}

/// A resident Gaussian cloud of [`crate::Stage::splat_clouds`].
#[derive(Clone, Debug, PartialEq)]
pub struct SplatCloudBatch {
    /// The splats.
    pub splats: PackedSplats,
    /// Object-to-world transform. It may scale unevenly.
    pub model: Mat4,
    /// Reads the colors as sRGB. Clouds trained on photographs hold such colors, and the renderer
    /// works with linear ones.
    pub srgb: bool,
}

impl Default for SplatCloudBatch {
    fn default() -> Self {
        Self {
            splats: PackedSplats::default(),
            model: Mat4::IDENTITY,
            srgb: false,
        }
    }
}

/// One splat of a cloud on the screen.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CloudSplat2D {
    /// Center and depth in normalized device coordinates.
    pub ndc: [f32; 3],
    /// Orders the splats of several clouds, larger is farther: the distance along the view of a
    /// perspective camera, the depth of an orthographic one.
    pub sort_depth: f32,
    /// Inverse covariance `(a, b, c)` in pixels, Y up.
    pub conic: [f32; 3],
    /// Radius in pixels out to which the splat can be seen.
    pub radius_px: f32,
    /// Linear color and opacity.
    pub rgba: [f32; 4],
}

/// What a camera means for one cloud, for the shader and for [`SplatCloudBatch::project`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SplatCloudView {
    /// From the space of the cloud to clip space.
    pub clip_from_local: Mat4,
    /// Position of a perspective camera in the space of the cloud (`w = 1`), or the reversed
    /// direction of view of an orthographic one (`w = 0`).
    pub camera: [f32; 4],
    /// Direction in the space of the cloud along which the depth grows.
    pub axis: Vec3,
}

impl SplatCloudBatch {
    /// The view of `self` through a camera. `None` if the matrices cannot be used.
    #[must_use]
    pub fn view(&self, view_projection: Mat4, eye: Vec3) -> Option<SplatCloudView> {
        let clip_from_local = view_projection.mul_mat4(self.model);
        let [x, y, z, w] = rows(&clip_from_local).map(|r| Vec3::new(r[0], r[1], r[2]));
        let perspective = w.length() > 1e-6 * x.length().max(y.length());
        let camera = if perspective {
            let eye = self.model.inverse()?.transform_point(eye)?;
            [eye.x, eye.y, eye.z, 1.0]
        } else {
            let mut d = x.cross(y).try_normalize()?;
            if d.dot(z) < 0.0 {
                d = -d;
            }
            [-d.x, -d.y, -d.z, 0.0]
        };
        let axis = if perspective { w } else { z }.try_normalize()?;
        (clip_from_local.is_finite() && camera.iter().all(|c| c.is_finite())).then_some(
            SplatCloudView {
                clip_from_local,
                camera,
                axis,
            },
        )
    }

    /// Projects every splat with its full covariance and sorts them from back to front.
    ///
    /// Works for perspective, orthographic and off-axis cameras alike, because it differentiates
    /// the projection itself.
    #[must_use]
    pub fn project(&self, view_projection: Mat4, eye: Vec3, size: [f32; 2]) -> Vec<CloudSplat2D> {
        let Some(view) = self.view(view_projection, eye) else {
            return Vec::new();
        };
        let [x, y, z, w] = rows(&view.clip_from_local);
        let row = |r: [f32; 4], p: Vec3| r[0] * p.x + r[1] * p.y + r[2] * p.z + r[3];
        let xyz = |r: [f32; 4]| Vec3::new(r[0], r[1], r[2]);
        let mut out: Vec<CloudSplat2D> = (self.splats.words.iter().enumerate())
            .filter_map(|(i, words)| {
                let s = unpack_splat(words);
                let p = Vec3::from_array(s.position);
                let d = row(w, p);
                if d.is_nan() || d <= 0.05 {
                    return None;
                }
                let ndc = [row(x, p) / d, row(y, p) / d, row(z, p) / d];
                if ndc[0].abs() > 1.3 || ndc[1].abs() > 1.3 || !(0.0..=1.0).contains(&ndc[2]) {
                    return None;
                }
                // How the pixel moves when the point does.
                let g0 = (xyz(x) - xyz(w) * ndc[0]) * (0.5 * size[0] / d);
                let g1 = (xyz(y) - xyz(w) * ndc[1]) * (0.5 * size[1] / d);
                let (mut xx, mut xy, mut yy) = (0.3, 0.0, 0.3);
                for (axis, scale) in s.axes.iter().zip(s.scale) {
                    let (u, v) = (g0.dot(*axis) * scale, g1.dot(*axis) * scale);
                    (xx, xy, yy) = (xx + u * u, xy + u * v, yy + v * v);
                }
                let det = xx * yy - xy * xy;
                if !det.is_finite() || det <= 1e-6 {
                    return None;
                }
                let (mid, half) = (0.5 * (xx + yy), 0.5 * (xx - yy));
                let largest = mid + (half * half + xy * xy).sqrt();
                let reach = (2.0 * (s.opacity / MIN_ALPHA).ln()).max(0.0).sqrt();
                let mut rgb = self.color(i, &s, view.camera);
                if self.srgb {
                    rgb = rgb.map(srgb_to_linear);
                }
                Some(CloudSplat2D {
                    ndc,
                    sort_depth: if view.camera[3] > 0.0 { d } else { ndc[2] },
                    conic: [yy / det, -xy / det, xx / det],
                    radius_px: (reach * largest.sqrt()).clamp(1.0, 1.15 * size[0].hypot(size[1])),
                    rgba: [rgb[0], rgb[1], rgb[2], s.opacity],
                })
            })
            .collect();
        out.sort_by(|a, b| b.sort_depth.total_cmp(&a.sort_depth));
        out
    }

    fn color(&self, i: usize, s: &Splat, camera: [f32; 4]) -> [f32; 3] {
        if self.splats.degree == 0 {
            return s.color;
        }
        let c = Vec3::new(camera[0], camera[1], camera[2]);
        let d = (Vec3::from_array(s.position) * camera[3] - c)
            .try_normalize()
            .unwrap_or(Vec3::new(0.0, 0.0, -1.0));
        let count = usize::from(self.splats.degree) * (usize::from(self.splats.degree) + 2);
        let mut rgb = s.color;
        for (k, basis) in harmonic_basis(d).into_iter().take(count).enumerate() {
            for (sum, c) in rgb.iter_mut().zip(self.splats.coefficient(i, k)) {
                *sum += basis * c;
            }
        }
        rgb.map(|v| v.max(0.0))
    }
}

/// Real spherical harmonics of degree 1 to 3 with the signs of the 3DGS reference.
fn harmonic_basis(d: Vec3) -> [f32; 15] {
    let (x, y, z) = (d.x, d.y, d.z);
    let (xx, yy, zz) = (x * x, y * y, z * z);
    [
        -0.488_602_5 * y,
        0.488_602_5 * z,
        -0.488_602_5 * x,
        1.092_548_4 * x * y,
        -1.092_548_4 * y * z,
        0.315_391_57 * (2.0 * zz - xx - yy),
        -1.092_548_4 * x * z,
        0.546_274_2 * (xx - yy),
        -0.590_043_6 * y * (3.0 * xx - yy),
        2.890_611_4 * x * y * z,
        -0.457_045_8 * y * (4.0 * zz - xx - yy),
        0.373_176_34 * z * (2.0 * zz - 3.0 * xx - 3.0 * yy),
        -0.457_045_8 * x * (4.0 * zz - xx - yy),
        1.445_305_7 * z * (xx - yy),
        -0.590_043_6 * x * (xx - 3.0 * yy),
    ]
}

fn srgb_to_linear(v: f32) -> f32 {
    if v <= 0.040_45 {
        v.max(0.0) / 12.92
    } else {
        ((v + 0.055) / 1.055).powf(2.4)
    }
}

fn rows(m: &Mat4) -> [[f32; 4]; 4] {
    let e = &m.elements;
    std::array::from_fn(|r| [e[r], e[4 + r], e[8 + r], e[12 + r]])
}

struct Splat {
    position: [f32; 3],
    scale: [f32; 3],
    axes: [Vec3; 3],
    color: [f32; 3],
    opacity: f32,
}

fn pack_splat(s: &SplatRecord) -> [u32; 8] {
    let scale = s.scale_or_conic.map(|v| v.max(1e-5));
    let length = s.rotation.iter().map(|v| v * v).sum::<f32>().sqrt();
    let mut q = if length.is_finite() && length > 1e-12 {
        s.rotation.map(|v| v / length)
    } else {
        [0.0, 0.0, 0.0, 1.0]
    };
    let largest = (0..4).fold(0, |a, b| if q[b].abs() > q[a].abs() { b } else { a });
    if q[largest] < 0.0 {
        q = q.map(|v| -v);
    }
    let mut small = (0..4).filter(|i| *i != largest).map(|i| {
        let unit = q[i] * std::f32::consts::FRAC_1_SQRT_2 + 0.5;
        (unit.clamp(0.0, 1.0) * 32767.0).round() as u32
    });
    let mut next = || small.next().unwrap_or(0);
    let (a, b, c, name) = (next(), next(), next(), largest as u32);
    [
        s.position[0].to_bits(),
        s.position[1].to_bits(),
        s.position[2].to_bits(),
        halves_word(scale[0], scale[1]),
        u32::from(f32_to_half(scale[2])) | a << 16 | (name & 1) << 31,
        b | c << 15 | (name >> 1) << 30,
        halves_word(s.color[0], s.color[1]),
        halves_word(s.color[2], s.opacity.min(1.0)),
    ]
}

fn unpack_splat(w: &[u32; 8]) -> Splat {
    let half = |word: u32, high: u32| half_to_f32((word >> (16 * high)) as u16);
    let unit = |bits: u32| ((bits & 0x7fff) as f32 / 32767.0 - 0.5) * std::f32::consts::SQRT_2;
    let small = [unit(w[4] >> 16), unit(w[5]), unit(w[5] >> 15)];
    let name = (w[4] >> 31 | (w[5] >> 30 & 1) << 1) as usize;
    let rest = (1.0 - small.iter().map(|v| v * v).sum::<f32>())
        .max(0.0)
        .sqrt();
    let mut left = small.into_iter();
    let [x, y, z, r]: [f32; 4] = std::array::from_fn(|i| {
        if i == name {
            rest
        } else {
            left.next().unwrap_or(0.0)
        }
    });
    Splat {
        position: [w[0], w[1], w[2]].map(f32::from_bits),
        scale: [half(w[3], 0), half(w[3], 1), half(w[4], 0)],
        axes: [
            Vec3::new(
                1.0 - 2.0 * (y * y + z * z),
                2.0 * (x * y + z * r),
                2.0 * (x * z - y * r),
            ),
            Vec3::new(
                2.0 * (x * y - z * r),
                1.0 - 2.0 * (x * x + z * z),
                2.0 * (y * z + x * r),
            ),
            Vec3::new(
                2.0 * (x * z + y * r),
                2.0 * (y * z - x * r),
                1.0 - 2.0 * (x * x + y * y),
            ),
        ],
        color: [half(w[6], 0), half(w[6], 1), half(w[7], 0)],
        opacity: half(w[7], 1),
    }
}

fn halves_word(low: f32, high: f32) -> u32 {
    u32::from(f32_to_half(low)) | u32::from(f32_to_half(high)) << 16
}

/// Nearest half-precision number, the largest finite one for anything beyond it.
fn f32_to_half(v: f32) -> u16 {
    let sign = ((v.to_bits() >> 16) & 0x8000) as u16;
    let a = v.abs().min(65504.0);
    if a < 6.103_515_6e-5 {
        // Subnormal halves are multiples of 2^-24.
        return sign | (a * 16_777_216.0).round() as u16;
    }
    // Rounding may carry into the exponent, which is what it should do.
    let bits = a.to_bits() + 0x0fff + ((a.to_bits() >> 13) & 1);
    sign | ((bits >> 13) - (112 << 10)) as u16
}

fn half_to_f32(h: u16) -> f32 {
    let (sign, rest) = (u32::from(h & 0x8000) << 16, u32::from(h & 0x7fff));
    let a = if rest < 0x400 {
        rest as f32 / 16_777_216.0
    } else {
        f32::from_bits((rest + (112 << 10)) << 13)
    };
    f32::from_bits(a.to_bits() | sign)
}

const DIGIT: u32 = 11;
const DIGITS: usize = 1 << DIGIT;
/// Splats that one call of [`SplatSorter::update`] moves through one of its three passes.
const STEP: usize = 1 << 20;
/// Up to here a cloud is sorted for every direction, larger ones may lag by [`LAG`].
const ALWAYS: usize = 1 << 18;
/// Cosine of the angle that a large cloud may lag behind a turning camera, about half a degree.
const LAG: f32 = 0.999_96;
/// Cosine of the angle from which a cloud is sorted to the end at once, about 12 degrees.
const JUMP: f32 = 0.978;

/// Drawing order of one cloud, from back to front, with 22 bits of depth.
///
/// Moving the camera without turning it does not change the order. A large cloud is sorted in
/// parts over a few frames while the camera turns, and always to the end after a cut, for the
/// first picture, for a camera that rests and for cameras that take turns.
#[derive(Clone, Debug, Default)]
pub struct SplatSorter {
    revision: u64,
    sorted: Option<Vec3>,
    /// The directions of the last two calls, the newest first.
    last: [Option<Vec3>; 2],
    running: Option<(Vec3, usize)>,
    keys: Vec<u32>,
    half_sorted: Vec<u32>,
    order: Vec<u32>,
    low: Vec<u32>,
    high: Vec<u32>,
}

impl SplatSorter {
    /// Brings the order up to date for depth growing along `axis`, which has length 1 and is in
    /// the space of the cloud. Tells whether [`Self::order`] changed.
    pub fn update(&mut self, splats: &PackedSplats, axis: Vec3) -> bool {
        let n = splats.len();
        if self.revision != splats.words.revision() || self.order.len() != n {
            *self = Self {
                revision: splats.words.revision(),
                order: (0..n as u32).collect(),
                ..Self::default()
            };
        }
        let [last, before] = self.last;
        self.last = [Some(axis), last];
        let resting = self.last[1] == Some(axis);
        // One turning camera is always closest to where it was last. Two that take turns are
        // not, and sorting in parts for both of them would never finish for either.
        let turns = match (last, before) {
            (Some(last), Some(before)) => before.dot(axis) > last.dot(axis),
            _ => false,
        };
        if self.sorted == Some(axis) {
            self.running = None;
            return false;
        }
        let near = self.sorted.map_or(-1.0, |s| s.dot(axis));
        let at_once = resting || turns || near < JUMP;
        if at_once || self.running.is_none() {
            if !at_once && n > ALWAYS && near > LAG {
                return false;
            }
            self.running = Some((axis, 0));
        }
        let Some((axis, mut done)) = self.running else {
            return false;
        };
        let end = if at_once {
            3 * n
        } else {
            (done + STEP).min(3 * n)
        };
        while done < end {
            let from = done % n;
            let to = (from + end - done).min(n);
            match done / n {
                0 => self.measure(splats, axis, from, to),
                1 => self.scatter_low(from, to),
                _ => self.scatter_high(from, to),
            }
            done += to - from;
        }
        self.running = Some((axis, done));
        if done < 3 * n {
            return false;
        }
        (self.running, self.sorted) = (None, Some(axis));
        true
    }

    /// Brings the order up to date like [`Self::update`], in one go: for a single picture.
    pub fn sort_now(&mut self, splats: &PackedSplats, axis: Vec3) -> bool {
        self.last = [Some(axis); 2];
        self.update(splats, axis)
    }

    /// Numbers of the splats, the farthest first. Read it when [`Self::update`] returned `true`:
    /// between two such calls a new order may be half written.
    #[must_use]
    pub fn order(&self) -> &[u32] {
        &self.order
    }

    /// The direction that [`Self::order`] is for, none before the first one.
    #[must_use]
    pub fn sorted_along(&self) -> Option<Vec3> {
        self.sorted
    }

    fn measure(&mut self, splats: &PackedSplats, axis: Vec3, from: usize, to: usize) {
        if from == 0 {
            self.keys.resize(splats.len(), 0);
            self.low = vec![0; DIGITS];
            self.high = vec![0; DIGITS];
        }
        let Some(bounds) = splats.bounds else { return };
        let reach = bounds.half_extents();
        let reach = reach.x * axis.x.abs() + reach.y * axis.y.abs() + reach.z * axis.z.abs();
        let far = bounds.center().dot(axis) + reach;
        let scale = ((1_u32 << (2 * DIGIT)) - 1) as f32 / (2.0 * reach).max(1e-30);
        for (key, w) in self.keys[from..to].iter_mut().zip(&splats.words[from..to]) {
            let depth = f32::from_bits(w[0]) * axis.x
                + f32::from_bits(w[1]) * axis.y
                + f32::from_bits(w[2]) * axis.z;
            *key = (((far - depth) * scale) as u32).min((1 << (2 * DIGIT)) - 1);
            self.low[*key as usize % DIGITS] += 1;
            self.high[(*key >> DIGIT) as usize % DIGITS] += 1;
        }
    }

    fn scatter_low(&mut self, from: usize, to: usize) {
        if from == 0 {
            self.half_sorted.resize(self.keys.len(), 0);
            starts(&mut self.low);
            starts(&mut self.high);
        }
        for (i, key) in (from as u32..).zip(&self.keys[from..to]) {
            let slot = &mut self.low[*key as usize % DIGITS];
            // The upper digit travels along, so the last pass reads memory in order.
            self.half_sorted[*slot as usize] = i | (key >> DIGIT) << INDEX_BITS;
            *slot += 1;
        }
    }

    fn scatter_high(&mut self, from: usize, to: usize) {
        for entry in &self.half_sorted[from..to] {
            let slot = &mut self.high[(entry >> INDEX_BITS) as usize % DIGITS];
            self.order[*slot as usize] = entry & ((1 << INDEX_BITS) - 1);
            *slot += 1;
        }
    }
}

/// Turns counts into the first place of each digit.
fn starts(counts: &mut [u32]) {
    let mut sum = 0;
    for c in counts {
        sum += std::mem::replace(c, sum);
    }
}

#[cfg(test)]
#[path = "splat_cloud_tests.rs"]
mod tests;
