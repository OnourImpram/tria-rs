//! Image effects of the CPU renderer. They follow the shaders in
//! `tria-wgpu/shaders/post_v4.wgsl` and `effects_v7.wgsl` step by step, so a preview shows what
//! a GPU shows. The CPU lens uses complete source footprints on odd image extents;
//! the GPU reduction is unchanged.
use tria_math::{Mat4, Vec3};

use crate::{Frame, PostProcessConfig, bands::for_rows, effects::luma, frame::mip_footprint};

/// A small image that is sampled like a texture: bilinear and clamped at the edges.
pub(crate) struct Layer<const N: usize> {
    width: usize,
    height: usize,
    texels: Vec<[f32; N]>,
}

impl<const N: usize> Layer<N> {
    pub(crate) fn new(
        width: usize,
        height: usize,
        workers: usize,
        texel: impl Fn(usize, usize) -> [f32; N] + Sync,
    ) -> Self {
        let mut texels = vec![[0.0; N]; width * height];
        for_rows(&mut texels, width, workers, |y, row| {
            for (x, out) in row.iter_mut().enumerate() {
                *out = texel(x, y);
            }
        });
        Self {
            width,
            height,
            texels,
        }
    }

    /// The texel at (x, y), or the nearest one on the edge.
    pub(crate) fn texel(&self, x: i32, y: i32) -> [f32; N] {
        let x = x.clamp(0, self.width as i32 - 1) as usize;
        let y = y.clamp(0, self.height as i32 - 1) as usize;
        self.texels[y * self.width + x]
    }

    pub(crate) fn sample(&self, u: f32, v: f32) -> [f32; N] {
        let axis = |t: f32, n: usize| {
            let at = (t * n as f32 - 0.5).clamp(0.0, (n - 1) as f32);
            let low = at as usize;
            (low, (low + 1).min(n - 1), at - low as f32)
        };
        let (x0, x1, fx) = axis(u, self.width);
        let (y0, y1, fy) = axis(v, self.height);
        let row = |y: usize| {
            let (a, b) = (
                self.texels[y * self.width + x0],
                self.texels[y * self.width + x1],
            );
            std::array::from_fn::<f32, N, _>(|k| a[k] + (b[k] - a[k]) * fx)
        };
        let (a, b) = (row(y0), row(y1));
        std::array::from_fn(|k| a[k] + (b[k] - a[k]) * fy)
    }

    /// Weighted sum of samples around the center of texel (x, y) of a `width` by `height`
    /// target. `reach` is one step of the kernel in texture coordinates.
    fn gather(
        &self,
        [x, y]: [usize; 2],
        [width, height]: [usize; 2],
        kernel: &[(f32, f32, f32)],
    ) -> [f32; N] {
        let u = (x as f32 + 0.5) / width as f32;
        let v = (y as f32 + 0.5) / height as f32;
        let mut sum = [0.0; N];
        for (dx, dy, weight) in kernel {
            let c = self.sample(u + dx / self.width as f32, v + dy / self.height as f32);
            for k in 0..N {
                sum[k] += c[k] * weight;
            }
        }
        sum
    }
}

const TAPS: usize = 16;

/// Share of ambient light that reaches each point, at half the image size.
///
/// Scalable Ambient Obscurance (McGuire, Mara and Luebke, 2012). Distances are measured
/// against the plane of the surface, so a flat surface does not darken itself.
pub(crate) fn ambient_occlusion(
    depth: &[f32],
    [width, height]: [usize; 2],
    view_projection: Mat4,
    cfg: &PostProcessConfig,
    workers: usize,
) -> Layer<1> {
    let inverse = view_projection.inverse().unwrap_or(Mat4::IDENTITY);
    let e = view_projection.elements;
    let pixels_per_unit = Vec3::new(e[1], e[5], e[9]).length() * 0.5 * height as f32;
    let radius = cfg.ssao_radius;
    let clamped = |x: i32, y: i32| {
        (
            x.clamp(0, width as i32 - 1) as usize,
            y.clamp(0, height as i32 - 1) as usize,
        )
    };
    let point = |x: i32, y: i32| {
        let (x, y) = clamped(x, y);
        let ndc = Vec3::new(
            (x as f32 + 0.5) / width as f32 * 2.0 - 1.0,
            1.0 - (y as f32 + 0.5) / height as f32 * 2.0,
            depth[y * width + x],
        );
        inverse.transform_point(ndc).unwrap_or(Vec3::ZERO)
    };
    let (w, h) = ((width / 2).max(1), (height / 2).max(1));
    let raw = Layer::new(w, h, workers, |hx, hy| {
        let x = ((hx as f32 + 0.5) / w as f32 * width as f32) as i32;
        let y = ((hy as f32 + 0.5) / h as f32 * height as f32) as i32;
        let (cx, cy) = clamped(x, y);
        if depth[cy * width + cx] >= 0.99999 {
            return [1.0];
        }
        let p = point(x, y);
        // The nearer neighbor on each axis keeps the normal of the surface at an edge.
        let step = |a: Vec3, b: Vec3| {
            let (aa, bb) = (a.length_squared(), b.length_squared());
            if (aa < bb && aa > 0.0) || bb == 0.0 {
                a
            } else {
                -b
            }
        };
        let dx = step(point(x + 1, y) - p, point(x - 1, y) - p);
        let dy = step(point(x, y - 1) - p, point(x, y + 1) - p);
        let n = dx.cross(dy).try_normalize().unwrap_or(Vec3::ZERO);
        let clip = view_projection.transform_vec4([p.x, p.y, p.z, 1.0]);
        let spread = (radius * pixels_per_unit / clip[3].max(1e-4)).clamp(2.0, 128.0);
        let turn = dither(hx, hy) * std::f32::consts::TAU;
        let mut sum = 0.0;
        for i in 0..TAPS {
            let r = ((i as f32 + 0.5) / TAPS as f32).sqrt() * spread;
            let (sin, cos) = (i as f32 * 2.399_963_2 + turn).sin_cos();
            let at = [cos * r, sin * r].map(|v| v.round_ties_even() as i32);
            // Clear depth represents no surface, so it cannot occlude this point.
            let (qx, qy) = clamped(x + at[0], y + at[1]);
            if depth[qy * width + qx] >= 0.99999 {
                continue;
            }
            let v = point(x + at[0], y + at[1]) - p;
            let vv = v.length_squared();
            let near = (1.0 - vv / (radius * radius)).max(0.0);
            sum += near * near * (v.dot(n) - cfg.ssao_bias).max(0.0) / (vv + 1e-6).sqrt();
        }
        [(1.0 - 5.0 * cfg.ssao_intensity * sum / TAPS as f32).clamp(0.0, 1.0)]
    });
    let ninth = 1.0 / 9.0;
    let kernel: [(f32, f32, f32); 9] =
        std::array::from_fn(|i| ((i % 3) as f32 - 1.0, (i / 3) as f32 - 1.0, ninth));
    Layer::new(w, h, workers, |x, y| raw.gather([x, y], [w, h], &kernel))
}

/// Interleaved gradient noise (Jimenez, 2014) in `[0, 1)`. Neighbors differ a lot, so a small
/// blur hides the pattern.
fn dither(x: usize, y: usize) -> f32 {
    (52.982_918 * (0.067_110_56 * x as f32 + 0.005_837_15 * y as f32).fract()).fract()
}

const LENS_TAPS: usize = 48;
/// Half-size pixels along one side of a tile. No blur reaches further than one tile.
const LENS_TILE: usize = 32;
/// Weight of a background that is only seen past the edge of something in front of it.
const LENS_FILL: f32 = 1.0 / 16.0;

/// Blur radius per pixel, negative in front of the focus distance and positive behind it.
struct Lens {
    rows: [[f32; 4]; 2],
    focus: f32,
    /// Radius in pixels of an infinitely far point, and the largest radius.
    aperture: f32,
    max: f32,
}

impl Lens {
    fn new(frame: &Frame, height: usize) -> Self {
        let cfg = &frame.post_process;
        Self {
            rows: frame.view_distance_rows(),
            focus: cfg.dof_focus_distance,
            aperture: cfg.dof_aperture * height as f32,
            max: (cfg.dof_max_blur * height as f32).min(2.0 * LENS_TILE as f32),
        }
    }

    fn radius(&self, ndc: [f32; 2], depth: f32) -> f32 {
        let along = |r: [f32; 4]| r[0] * ndc[0] + r[1] * ndc[1] + r[2] * depth + r[3];
        let (distance, scale) = (along(self.rows[0]), along(self.rows[1]));
        if distance <= 0.0 {
            return -self.max;
        }
        let radius = self.aperture * (1.0 - self.focus * scale.max(0.0) / distance);
        radius.clamp(-self.max, self.max)
    }
}

/// How much of the blurred image a radius shows. Below half a pixel there is nothing to blur.
fn blurred_share(radius: f32) -> f32 {
    (radius.abs() - 0.5).clamp(0.0, 1.0)
}

fn center_ndc(x: usize, y: usize, [width, height]: [usize; 2]) -> [f32; 2] {
    [
        (x as f32 + 0.5) / width as f32 * 2.0 - 1.0,
        1.0 - (y as f32 + 0.5) / height as f32 * 2.0,
    ]
}

/// Depth of field: gathers a blurred background and a blurred foreground at half the image size
/// and puts them under and over the sharp image.
///
/// The background takes in only what is itself behind the focus, so nothing sharp bleeds into
/// it. The foreground spreads over its silhouette with the share of its disc that covers a
/// pixel. `ao` is multiplied in first, because occluded places blur too.
pub(crate) fn depth_of_field(
    hdr: &[[f32; 4]],
    depth: &[f32],
    [width, height]: [usize; 2],
    frame: &Frame,
    ao: Option<&Layer<1>>,
    workers: usize,
) -> Vec<[f32; 4]> {
    let lens = Lens::new(frame, height);
    let radius =
        |x: usize, y: usize| lens.radius(center_ndc(x, y, [width, height]), depth[y * width + x]);
    let lit = |x: usize, y: usize| {
        let [r, g, b, a] = hdr[y * width + x];
        let open = ao.map_or(1.0, |ao| {
            let u = (x as f32 + 0.5) / width as f32;
            let v = (y as f32 + 0.5) / height as f32;
            ao.sample(u, v)[0]
        });
        [r * open, g * open, b * open, a]
    };

    // Color with the radius of the nearest contributing pixel. Pixels at another depth count less.
    let (w, h) = ((width / 2).max(1), (height / 2).max(1));
    // A center-mapped 2×2 block can omit an entire source row or column when
    // an axis has odd extent. Use proportional source-cell overlap there,
    // including all nonzero-area taps in the nearest-depth decision. The
    // framebuffer's pixel budget keeps each extent representable as u32.
    let odd = (width > 1 && !width.is_multiple_of(2))
        || (height > 1 && !height.is_multiple_of(2));
    let half = if odd {
        Layer::new(w, h, workers, |hx, hy| {
            let xs = mip_footprint(hx as u32, width as u32, w as u32);
            let ys = mip_footprint(hy as u32, height as u32, h as u32);
            let taps: [(usize, usize, f32, f32); 9] = std::array::from_fn(|k| {
                let (x, wx) = xs[k % 3];
                let (y, wy) = ys[k / 3];
                let area = wx * wy;
                let r = if area > 0.0 {
                    radius(x, y)
                } else {
                    f32::INFINITY
                };
                (x, y, area, r)
            });
            let nearest = taps.iter().fold(f32::INFINITY, |n, tap| n.min(tap.3));
            let (mut sum, mut total) = ([0.0; 3], 0.0);
            for (x, y, area, r) in taps {
                if area == 0.0 {
                    continue;
                }
                let weight = area * (1.0 - (r - nearest)).clamp(0.0, 1.0);
                let c = lit(x, y);
                for k in 0..3 {
                    sum[k] += c[k] * weight;
                }
                total += weight;
            }
            [sum[0] / total, sum[1] / total, sum[2] / total, nearest]
        })
    } else {
        // Keep the existing even-axis and singleton 2×2 arithmetic unchanged.
        Layer::new(w, h, workers, |hx, hy| {
            let x = ((hx as f32 + 0.5) / w as f32 * width as f32 - 0.5) as usize;
            let y = ((hy as f32 + 0.5) / h as f32 * height as f32 - 0.5) as usize;
            let at: [[usize; 2]; 4] =
                std::array::from_fn(|k| [(x + k % 2).min(width - 1), (y + k / 2).min(height - 1)]);
            let radii = at.map(|[x, y]| radius(x, y));
            let nearest = radii[0].min(radii[1]).min(radii[2].min(radii[3]));
            let (mut sum, mut total) = ([0.0; 3], 0.0);
            for ([x, y], r) in at.into_iter().zip(radii) {
                let weight = (1.0 - (r - nearest)).clamp(0.0, 1.0);
                let c = lit(x, y);
                for k in 0..3 {
                    sum[k] += c[k] * weight;
                }
                total += weight;
            }
            [sum[0] / total, sum[1] / total, sum[2] / total, nearest]
        })
    };

    // Largest radius per tile. With its neighbors it bounds what can reach a pixel.
    let tiles = Layer::new(
        w.div_ceil(LENS_TILE),
        h.div_ceil(LENS_TILE),
        workers,
        |tx, ty| {
            let mut largest = 0.0_f32;
            for y in ty * LENS_TILE..((ty + 1) * LENS_TILE).min(h) {
                for x in tx * LENS_TILE..((tx + 1) * LENS_TILE).min(w) {
                    largest = largest.max(half.texels[y * w + x][3].abs());
                }
            }
            [largest]
        },
    );

    // Every pixel turns the same spiral of taps.
    let spiral: [(f32, f32); LENS_TAPS] =
        std::array::from_fn(|i| (i as f32 * 2.399_963_2).sin_cos());
    // Lanes: background color and its weight, foreground color and its opacity. The colors are
    // multiplied with their last lane. Where a pixel is no background itself, its background is
    // what the taps find behind it. That only counts next to pixels without a better one.
    let gathered = Layer::new(w, h, workers, |hx, hy| {
        let (tx, ty) = ((hx / LENS_TILE) as i32, (hy / LENS_TILE) as i32);
        let mut reach = 0.0_f32;
        for y in -1..=1 {
            for x in -1..=1 {
                reach = reach.max(tiles.texel(tx + x, ty + y)[0]);
            }
        }
        if reach < 0.5 {
            return [0.0; 8];
        }
        reach += 1.0; // the soft rim
        let own = half.texels[hy * w + hx][3];
        let (turn_sin, turn_cos) = (dither(hx, hy) * std::f32::consts::TAU).sin_cos();
        let (mut far, mut near, mut behind) = ([0.0_f32; 4], [0.0_f32; 4], [0.0_f32; 4]);
        let add = |sum: &mut [f32; 4], c: [f32; 4], weight: f32| {
            for k in 0..3 {
                sum[k] += c[k] * weight;
            }
            sum[3] += weight;
        };
        for (i, (sin, cos)) in spiral.iter().enumerate() {
            // Denser at the center for small discs, so a tap stands for an area that grows
            // outwards: `r` times the step between two radii.
            let t = (i as f32 + 0.5) / LENS_TAPS as f32;
            let r = t * (1.5 - 0.5 * t) * reach;
            let ring = r * (1.5 - t);
            let turned = [
                cos * turn_cos - sin * turn_sin,
                sin * turn_cos + cos * turn_sin,
            ];
            let at = turned.map(|v| (v * r * 0.5).round_ties_even() as i32);
            let c = half.texel(hx as i32 + at[0], hy as i32 + at[1]);
            let size = c[3].abs();
            let share = blurred_share(size);
            if c[3] > 0.0 {
                let limit = if own > 0.0 { size.min(own) } else { size };
                add(
                    &mut far,
                    c,
                    ring * share * (limit - r + 1.0).clamp(0.0, 1.0),
                );
            } else {
                // The disc of the tap has the area `size^2 + size + 1/3` with its soft rim.
                let area = 2.0 * ring * reach / LENS_TAPS as f32 / (size * size + size + 1.0 / 3.0);
                add(
                    &mut near,
                    c,
                    area * share * (size - r + 1.0).clamp(0.0, 1.0),
                );
            }
            add(&mut behind, c, ring * (c[3] - own - 1.0).clamp(0.0, 1.0));
        }
        let mut out = [0.0; 8];
        let back = if own < 0.0 { behind } else { far };
        if back[3] > 0.0 {
            let own = if own > 0.0 { blurred_share(own) } else { 0.0 };
            out[3] = LENS_FILL + (1.0 - LENS_FILL) * own;
            for k in 0..3 {
                out[k] = back[k] / back[3] * out[3];
            }
        }
        if near[3] > 0.0 {
            out[7] = near[3].min(1.0);
            for k in 0..3 {
                out[4 + k] = near[k] / near[3] * out[7];
            }
        }
        out
    });
    let ninth = 1.0 / 9.0;
    let soft = Layer::new(w, h, workers, |x, y| {
        let mut sum = [0.0; 8];
        for i in 0..9 {
            let c = gathered.texel(x as i32 + i % 3 - 1, y as i32 + i / 3 - 1);
            for k in 0..8 {
                sum[k] += c[k] * ninth;
            }
        }
        sum
    });

    let mut out = vec![[0.0; 4]; width * height];
    for_rows(&mut out, width, workers, |y, row| {
        for (x, out) in row.iter_mut().enumerate() {
            let sharp = lit(x, y);
            let layers = soft.sample(
                (x as f32 + 0.5) / width as f32,
                (y as f32 + 0.5) / height as f32,
            );
            // Without anything behind it a foreground shows its own color at the rim.
            let own = radius(x, y);
            let under = if layers[3] > 1e-3 {
                [0, 1, 2].map(|k| layers[k] / layers[3])
            } else if own < 0.0 && layers[7] > 1e-3 {
                [4, 5, 6].map(|k| layers[k] / layers[7])
            } else {
                [sharp[0], sharp[1], sharp[2]]
            };
            let (share, opacity) = (blurred_share(own), layers[7]);
            // The rim of a foreground replaces the sharp pixel, background shows through it.
            let (sharp_part, under_part) = if own < 0.0 {
                (1.0 - share.max(opacity), (share - opacity).max(0.0))
            } else {
                ((1.0 - share) * (1.0 - opacity), share * (1.0 - opacity))
            };
            for k in 0..3 {
                out[k] = sharp[k] * sharp_part + under[k] * under_part + layers[4 + k];
            }
            out[3] = sharp[3];
        }
    });
    out
}

const STREAK_TAPS: usize = 16;

/// Smears the image along the way that each point moved on it because the camera moved. `None`
/// when the camera stood still.
pub(crate) fn motion_blur(
    hdr: &[[f32; 4]],
    depth: &[f32],
    size: [usize; 2],
    frame: &Frame,
    workers: usize,
) -> Option<Vec<[f32; 4]>> {
    let [width, height] = size;
    let now = frame.unjittered_view_projection();
    let before = frame.prev_view_projection;
    let shutter = frame.post_process.motion_blur_shutter;
    if before == now || before == Mat4::IDENTITY || shutter == 0.0 {
        return None;
    }
    let previous = before.mul_mat4(now.inverse()?);
    let longest = height as f32 * 0.05;
    // Way of each pixel while the shutter is open, and the length of it.
    let streaks = Layer::new(width, height, workers, |x, y| {
        let ndc = center_ndc(x, y, size);
        let p = previous.transform_vec4([ndc[0], ndc[1], depth[y * width + x], 1.0]);
        if p[3] <= 0.0 {
            return [0.0; 3];
        }
        let way = [
            (ndc[0] - p[0] / p[3]) * 0.5 * width as f32 * shutter,
            (p[1] / p[3] - ndc[1]) * 0.5 * height as f32 * shutter,
        ];
        let length = (way[0] * way[0] + way[1] * way[1]).sqrt();
        let shorter = longest / length.max(longest);
        [way[0] * shorter, way[1] * shorter, length * shorter]
    });
    let mut out = vec![[0.0; 4]; width * height];
    for_rows(&mut out, width, workers, |y, row| {
        for (x, out) in row.iter_mut().enumerate() {
            let own = hdr[y * width + x];
            *out = own;
            let [way_x, way_y, length] = streaks.texels[y * width + x];
            if length < 0.5 {
                continue;
            }
            let shift = dither(x, y);
            let mut sum = [own[0], own[1], own[2], 1.0];
            for i in 0..STREAK_TAPS {
                let t = (i as f32 + shift) / STREAK_TAPS as f32 - 0.5;
                let at = [way_x, way_y].map(|v| (v * t).round_ties_even() as i32);
                let qx = (x as i32 + at[0]).clamp(0, width as i32 - 1) as usize;
                let qy = (y as i32 + at[1]).clamp(0, height as i32 - 1) as usize;
                // A tap counts when its own streak is long enough to come by here.
                let reach = streaks.texels[qy * width + qx][2] * 0.5;
                let weight = (reach - length * t.abs() + 1.0).clamp(0.0, 1.0);
                let c = hdr[qy * width + qx];
                for k in 0..3 {
                    sum[k] += c[k] * weight;
                }
                sum[3] += weight;
            }
            for k in 0..3 {
                out[k] = sum[k] / sum[3];
            }
        }
    });
    Some(out)
}

/// What a pixel shows of the selected objects.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) enum Selection {
    #[default]
    None,
    /// Behind another object.
    Hidden,
    Visible,
}

/// Largest outline width in pixels, rounded up.
const OUTLINE_REACH: i32 = 16;

/// Share of each pixel that the outline covers: where the nearest selected pixel can be seen,
/// and where it is hidden. The line lies outside of the selected objects.
///
/// Distances are exact. The first step finds the nearest selected pixel in each row, the second
/// one looks for the best row.
pub(crate) fn outline(
    mask: &[Selection],
    [width, height]: [usize; 2],
    line: f32,
    workers: usize,
) -> Layer<2> {
    let reach = (line.ceil() as i32).min(OUTLINE_REACH);
    let kinds = [Selection::Visible, Selection::Hidden];
    let along_rows = Layer::new(width, height, workers, |x, y| {
        let row = &mask[y * width..][..width];
        kinds.map(|kind| {
            let hit = |x: i32| x >= 0 && row.get(x as usize) == Some(&kind);
            (0..=reach)
                .find(|d| hit(x as i32 - d) || hit(x as i32 + d))
                .map_or(f32::INFINITY, |d| d as f32)
        })
    });
    Layer::new(width, height, workers, |x, y| {
        if mask[y * width + x] != Selection::None {
            return [0.0; 2];
        }
        let mut nearest = [f32::INFINITY; 2];
        for dy in -reach..=reach {
            let row = y as i32 + dy;
            if row < 0 || row >= height as i32 {
                continue;
            }
            let across = along_rows.texels[row as usize * width + x];
            for k in 0..2 {
                nearest[k] = nearest[k].min((across[k] * across[k] + (dy * dy) as f32).sqrt());
            }
        }
        let [visible, hidden] = nearest;
        let cover = (line + 1.0 - visible.min(hidden)).clamp(0.0, 1.0);
        if visible <= hidden {
            [cover, 0.0]
        } else {
            [0.0, cover]
        }
    })
}

/// Puts the outline over a display color. `cover` comes from [`outline`].
pub(crate) fn draw_outline(color: [f32; 3], cover: [f32; 2], cfg: &PostProcessConfig) -> [f32; 3] {
    let lines = [cfg.outline_color, cfg.outline_hidden_color];
    lines.iter().zip(cover).fold(color, |color, (line, cover)| {
        std::array::from_fn(|k| color[k] + (line[k] - color[k]) * (cover * line[3]))
    })
}

/// Film grain for one display color. The noise is even in brightness steps as the eye sees them.
pub(crate) fn film_grain(
    color: [f32; 3],
    x: usize,
    y: usize,
    seed: u32,
    strength: f32,
) -> [f32; 3] {
    let scramble = |v: u32| {
        let state = v.wrapping_mul(747_796_405).wrapping_add(2_891_336_453);
        let word = ((state >> ((state >> 28) + 4)) ^ state).wrapping_mul(277_803_737);
        (word >> 22) ^ word
    };
    let bits = scramble((x as u32).wrapping_add(scramble((y as u32).wrapping_add(scramble(seed)))));
    let noise = (bits >> 8) as f32 / 16_777_216.0 - 0.5;
    color.map(|c| {
        let v = (c.max(0.0).sqrt() + noise * strength * 0.25).max(0.0);
        v * v
    })
}

/// Smooths steps in brightness along their edge. `image` has linear color and, as the last
/// value, the brightness as the eye sees it. `fs_fxaa` in `post_v4.wgsl` is the same code.
pub(crate) fn fxaa(image: &Layer<4>, x: usize, y: usize) -> [f32; 3] {
    let (at_x, at_y) = (x as i32, y as i32);
    let [r, g, b, middle] = image.texel(at_x, at_y);
    let [nw, ne, sw, se] =
        [(-1, -1), (1, -1), (-1, 1), (1, 1)].map(|(i, j)| image.texel(at_x + i, at_y + j)[3]);
    let low = middle.min(nw.min(ne)).min(sw.min(se));
    let high = middle.max(nw.max(ne)).max(sw.max(se));
    if high - low <= 0.0312_f32.max(high * 0.125) {
        return [r, g, b];
    }
    let along = [(sw + se) - (nw + ne), (nw + sw) - (ne + se)];
    let spare = ((nw + ne + sw + se) * 0.03125).max(1.0 / 128.0);
    let scale = 1.0 / (along[0].abs().min(along[1].abs()) + spare);
    let along = along.map(|d| (d * scale).clamp(-8.0, 8.0));
    let tap = |t: f32| {
        let u = (x as f32 + 0.5 + along[0] * t) / image.width as f32;
        let v = (y as f32 + 0.5 + along[1] * t) / image.height as f32;
        image.sample(u, v)
    };
    let mean = |a: [f32; 4], b: [f32; 4]| [0, 1, 2].map(|k| (a[k] + b[k]) * 0.5);
    let near = mean(tap(1.0 / 3.0 - 0.5), tap(2.0 / 3.0 - 0.5));
    let far = mean(tap(-0.5), tap(0.5));
    let wide = [0, 1, 2].map(|k| (near[k] + far[k]) * 0.5);
    if (low..=high).contains(&luma(wide).max(0.0).sqrt()) {
        wide
    } else {
        near
    }
}

/// Light that spills out of bright areas, at half the image size, or `None` when nothing
/// reaches the threshold.
pub(crate) fn bloom(
    hdr: &[[f32; 4]],
    [width, height]: [usize; 2],
    threshold: f32,
    workers: usize,
) -> Option<Layer<3>> {
    let knee = threshold * 0.25 + 1e-4;
    if !hdr
        .iter()
        .any(|c| luma([c[0], c[1], c[2]]) > threshold - knee)
    {
        return None;
    }
    let source = Layer {
        width,
        height,
        texels: hdr.iter().map(|c| [c[0], c[1], c[2]]).collect(),
    };
    let down = [
        (0.0, 0.0, 0.25),
        (-1.0, -1.0, 0.125),
        (1.0, -1.0, 0.125),
        (-1.0, 1.0, 0.125),
        (1.0, 1.0, 0.125),
        (-2.0, 0.0, 0.0625),
        (2.0, 0.0, 0.0625),
        (0.0, -2.0, 0.0625),
        (0.0, 2.0, 0.0625),
    ];
    let bright = |c: [f32; 3]| {
        let c = c.map(|v| v.max(0.0));
        let lum = luma(c);
        let soft = (lum - threshold + knee).clamp(0.0, 2.0 * knee);
        let share = (lum - threshold).max(soft * soft / (4.0 * knee)) / lum.max(1e-5);
        c.map(|v| v * share)
    };
    let half = |w: usize, h: usize| ((w / 2).max(1), (h / 2).max(1));
    let (w, h) = half(width, height);
    let mut mips = vec![Layer::new(w, h, workers, |x, y| {
        bright(source.gather([x, y], [w, h], &down))
    })];
    for _ in 1..4 {
        let last = &mips[mips.len() - 1];
        let (w, h) = half(last.width, last.height);
        let next = Layer::new(w, h, workers, |x, y| last.gather([x, y], [w, h], &down));
        mips.push(next);
    }
    let tent: [(f32, f32, f32); 9] = std::array::from_fn(|i| {
        let (x, y) = ((i % 3) as f32 - 1.0, (i / 3) as f32 - 1.0);
        (x, y, (2.0 - x.abs()) * (2.0 - y.abs()) / 16.0)
    });
    let mut sum = mips.pop()?;
    while let Some(mut finer) = mips.pop() {
        let (w, h) = (finer.width, finer.height);
        for_rows(&mut finer.texels, w, workers, |y, row| {
            for (x, out) in row.iter_mut().enumerate() {
                let spill = sum.gather([x, y], [w, h], &tent);
                for k in 0..3 {
                    out[k] += spill[k];
                }
            }
        });
        sum = finer;
    }
    Some(sum)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Material, SoftwareFramebuffer, Stage};
    use tria_camera::PerspectiveCamera;
    use tria_geometry::MeshData;
    use tria_math::Quat;
    use tria_scene::Node;

    fn add(stage: &mut Stage, mesh: MeshData, at: Vec3, turn: Quat) {
        let mesh = stage.meshes.insert(mesh);
        let material = stage.materials.insert(Material::default());
        let mut node = Node::new("");
        node.transform_mut().set_translation(at);
        node.transform_mut().set_rotation(turn);
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, mesh, material).unwrap();
    }

    fn depth_of(stage: &Stage) -> (Vec<f32>, Mat4) {
        let eye = Vec3::new(1.0, 2.0, 4.0);
        let camera = PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 0.8, 1.5, 0.1, 50.0).unwrap();
        let vp = camera.view_projection_matrix().unwrap();
        let mut image = SoftwareFramebuffer::new(240, 160).unwrap();
        image.render(&stage.frame(vp, eye).unwrap()).unwrap();
        (image.depth().to_vec(), vp)
    }

    #[test]
    fn a_flat_floor_stays_open_and_a_contact_darkens() {
        let cfg = PostProcessConfig {
            ssao_enabled: true,
            ..Default::default()
        };
        let mut stage = Stage::default();
        let floor = Quat::from_axis_angle(Vec3::X, -std::f32::consts::FRAC_PI_2).unwrap();
        add(
            &mut stage,
            MeshData::plane(8.0, 8.0).unwrap(),
            Vec3::ZERO,
            floor,
        );
        let (depth, vp) = depth_of(&stage);
        let open = ambient_occlusion(&depth, [240, 160], vp, &cfg, 1);
        let darkest = open.texels.iter().fold(1.0_f32, |m, t| m.min(t[0]));
        assert!(darkest > 0.97, "a floor without objects has {darkest}");

        add(
            &mut stage,
            MeshData::cuboid(1.0, 1.0, 1.0).unwrap(),
            Vec3::Y * 0.5,
            Quat::IDENTITY,
        );
        let (depth, vp) = depth_of(&stage);
        let closed = ambient_occlusion(&depth, [240, 160], vp, &cfg, 1);
        let darkest = closed.texels.iter().fold(1.0_f32, |m, t| m.min(t[0]));
        assert!(
            (0.1..0.8).contains(&darkest),
            "the foot of a box has {darkest}"
        );
        // Far from the box nothing changes.
        assert!(closed.sample(0.05, 0.95)[0] > 0.97);
    }

    #[test]
    fn bloom_spreads_around_a_light_and_skips_dark_images() {
        let mut hdr = vec![[0.1, 0.1, 0.1, 1.0]; 64 * 48];
        assert!(bloom(&hdr, [64, 48], 1.0, 2).is_none());
        hdr[24 * 64 + 32] = [40.0, 0.0, 0.0, 1.0];
        let glow = bloom(&hdr, [64, 48], 1.0, 2).unwrap();
        let at = |x: f32| glow.sample(x / 64.0, 24.5 / 48.0)[0];
        assert!(at(32.5) > at(37.0) && at(37.0) > at(44.0) && at(44.0) > 0.0);
        assert!((at(28.0) - at(37.0)).abs() < 0.2 * at(28.0));
    }

    const SIZE: [usize; 2] = [128, 96];

    /// Clip space of a perspective or an orthographic camera at the eye, looking along -Z.
    fn clip(perspective: bool) -> Mat4 {
        if perspective {
            Mat4::perspective_rh_zo(0.8, 4.0 / 3.0, 0.5, 100.0).unwrap()
        } else {
            Mat4::orthographic_rh_zo(-4.0, 4.0, -3.0, 3.0, 0.5, 100.0).unwrap()
        }
    }

    /// A picture without geometry whose pixels lie `distance(x)` in front of the eye. The
    /// camera stands away from the origin and is turned, and the frame has no view matrix.
    fn scene(perspective: bool, distance: impl Fn(usize) -> f32) -> (Frame, Vec<f32>) {
        let eye = Vec3::new(3.0, -2.0, 5.0);
        let view = Mat4::look_at_rh(eye, Vec3::new(-4.0, 1.0, 2.0), Vec3::Y).unwrap();
        let projection = clip(perspective);
        let depth = (0..SIZE[0] * SIZE[1]).map(|i| {
            let at = Vec3::new(0.0, 0.0, -distance(i % SIZE[0]));
            projection.transform_point(at).unwrap().z
        });
        let frame = Frame::new(projection.mul_mat4(view), eye);
        (frame, depth.collect())
    }

    /// Red on the left half, a green pattern on the right half.
    fn two_sides() -> Vec<[f32; 4]> {
        (0..SIZE[0] * SIZE[1])
            .map(|i| {
                let (x, y) = (i % SIZE[0], i / SIZE[0]);
                if x < SIZE[0] / 2 {
                    [1.0, 0.0, 0.0, 1.0]
                } else {
                    [0.0, 0.25 + ((x * 7 + y * 13) % 11) as f32 * 0.05, 0.0, 1.0]
                }
            })
            .collect()
    }

    fn lens(frame: &mut Frame, focus: f32) {
        frame.post_process.dof_enabled = true;
        frame.post_process.dof_focus_distance = focus;
        frame.post_process.dof_aperture = 0.08;
        frame.post_process.dof_max_blur = 0.1;
        frame.validate().unwrap();
    }

    #[test]
    fn the_blur_radius_follows_the_distance_along_the_view() {
        for perspective in [true, false] {
            for distance in [1.0_f32, 2.0, 6.0, 40.0] {
                let (mut frame, depth) = scene(perspective, |_| distance);
                lens(&mut frame, 4.0);
                frame.post_process.dof_max_blur = 0.1;
                let lens = Lens::new(&frame, SIZE[1]);
                let expected = (0.08 * 96.0 * (1.0 - 4.0 / distance)).max(-9.6);
                for (x, y) in [(0, 0), (64, 48), (127, 90)] {
                    let radius = lens.radius(center_ndc(x, y, SIZE), depth[0]);
                    assert!(
                        (radius - expected).abs() < 0.03,
                        "{perspective} {distance}: {radius}, expected {expected}"
                    );
                }
            }
        }
    }

    #[test]
    fn a_sharp_foreground_stays_exact_and_does_not_bleed_into_the_background() {
        for perspective in [true, false] {
            let near = |x| if x < SIZE[0] / 2 { 2.0 } else { 20.0 };
            let (mut frame, depth) = scene(perspective, near);
            lens(&mut frame, 2.0);
            let hdr = two_sides();
            let out = depth_of_field(&hdr, &depth, SIZE, &frame, None, 2);
            let (mut before, mut after) = (Vec::new(), Vec::new());
            for (i, (a, b)) in hdr.iter().zip(&out).enumerate() {
                if i % SIZE[0] < SIZE[0] / 2 {
                    assert_eq!(a, b, "a pixel in focus changed at {i}");
                } else {
                    assert_eq!(b[0], 0.0, "red bled to {i}");
                    before.push(a[1]);
                    after.push(b[1]);
                }
            }
            let mean = |v: &[f32]| v.iter().sum::<f32>() / v.len() as f32;
            let contrast = |v: &[f32]| {
                let m = mean(v);
                (v.iter().map(|c| (c - m) * (c - m)).sum::<f32>() / v.len() as f32).sqrt()
            };
            assert!((mean(&before) / mean(&after) - 1.0).abs() < 0.01);
            assert!(contrast(&after) < 0.15 * contrast(&before));
        }
    }

    #[test]
    fn a_blurred_foreground_spreads_by_its_radius_over_a_sharp_background() {
        let near = |x| if x < SIZE[0] / 2 { 2.0 } else { 4.0 };
        let (mut frame, depth) = scene(true, near);
        lens(&mut frame, 4.0);
        // 0.08 * 96 * |1 - 4 / 2| pixels
        let radius = 7.68;
        let hdr = two_sides();
        let out = depth_of_field(&hdr, &depth, SIZE, &frame, None, 2);
        let red = |x: usize| {
            let column = (20..76).map(|y| out[y * SIZE[0] + x][0]);
            column.sum::<f32>() / 56.0
        };
        assert!(red(40) > 0.999, "the inside has {}", red(40));
        assert!((0.35..0.65).contains(&red(64)), "the edge has {}", red(64));
        for x in 52..75 {
            assert!(red(x) + 0.02 > red(x + 1), "red grows at {x}");
        }
        for y in 0..SIZE[1] {
            // The half-size image and its last blur add three pixels.
            for x in 64 + radius as usize + 5..SIZE[0] {
                let i = y * SIZE[0] + x;
                assert_eq!(hdr[i], out[i], "pixel {x}, {y}");
            }
        }
        // What the rim loses on the inside it gains on the outside.
        let total = |hdr: &[[f32; 4]]| hdr.iter().map(|c| c[0]).sum::<f32>();
        assert!((total(&out) / total(&hdr) - 1.0).abs() < 0.02);
    }

    #[test]
    fn motion_blur_smears_an_edge_by_the_way_of_the_camera() {
        let (mut frame, depth) = scene(true, |_| 5.0);
        let hdr = two_sides();
        assert!(motion_blur(&hdr, &depth, SIZE, &frame, 1).is_none());

        // The camera moved right, so that the image went eight pixels to the left.
        let ndc = Mat4::from_translation(Vec3::new(16.0 / SIZE[0] as f32, 0.0, 0.0));
        let clip = frame.view_projection;
        frame.prev_view_projection = ndc.mul_mat4(clip);
        frame.post_process.motion_blur_shutter = 0.5;
        let out = motion_blur(&hdr, &depth, SIZE, &frame, 2).unwrap();
        let red = |x: usize| {
            let column = (0..SIZE[1]).map(|y| out[y * SIZE[0] + x][0]);
            column.sum::<f32>() / SIZE[1] as f32
        };
        // Half of the way is four pixels, two on each side.
        assert_eq!(red(60), 1.0);
        assert_eq!(red(67), 0.0);
        assert!((0.55..0.85).contains(&red(63)), "{}", red(63));
        assert!((0.15..0.45).contains(&red(64)), "{}", red(64));
    }

    #[test]
    fn outline_distances_are_exact() {
        let mut mask = vec![Selection::None; SIZE[0] * SIZE[1]];
        mask[48 * SIZE[0] + 40] = Selection::Visible;
        mask[48 * SIZE[0] + 90] = Selection::Hidden;
        let line = outline(&mask, SIZE, 5.0, 2);
        for y in 0..SIZE[1] as i32 {
            for x in 0..SIZE[0] as i32 {
                let cover = |cx: i32| {
                    let d = (((x - cx).pow(2) + (y - 48).pow(2)) as f32).sqrt();
                    let own = d == 0.0;
                    if own { 0.0 } else { (6.0 - d).clamp(0.0, 1.0) }
                };
                assert_eq!(line.texel(x, y), [cover(40), cover(90)], "{x}, {y}");
            }
        }
    }

    #[test]
    fn grain_keeps_the_brightness_and_repeats() {
        let mut sums = [0.0_f64; 2];
        for i in 0..10_000 {
            let [r, g, b] = film_grain([0.25; 3], i % 100, i / 100, 7, 1.0);
            assert_eq!([r, g], [g, b]);
            assert_eq!(r, film_grain([0.25; 3], i % 100, i / 100, 7, 1.0)[0]);
            sums[0] += f64::from(r.sqrt());
            sums[1] += f64::from((r.sqrt() - 0.5).abs());
        }
        assert!((sums[0] / 10_000.0 - 0.5).abs() < 0.005);
        // Even noise of a quarter has the mean size of a sixteenth.
        assert!((sums[1] / 10_000.0 - 0.0625).abs() < 0.002);
    }
}
