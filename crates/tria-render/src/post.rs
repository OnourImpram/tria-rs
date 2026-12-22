//! Ambient occlusion and bloom of the CPU renderer. Both follow the shaders in
//! `tria-wgpu/shaders/post_v4.wgsl` step by step, so a preview shows what a GPU shows.
use tria_math::{Mat4, Vec3};

use crate::{PostProcessConfig, bands::for_rows, effects::luma};

/// A small image that is sampled like a texture: bilinear and clamped at the edges.
pub(crate) struct Layer<const N: usize> {
    width: usize,
    height: usize,
    texels: Vec<[f32; N]>,
}

impl<const N: usize> Layer<N> {
    fn new(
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
        let turn = (52.982_918 * (0.067_110_56 * hx as f32 + 0.005_837_15 * hy as f32).fract())
            .fract()
            * std::f32::consts::TAU;
        let mut sum = 0.0;
        for i in 0..TAPS {
            let r = ((i as f32 + 0.5) / TAPS as f32).sqrt() * spread;
            let (sin, cos) = (i as f32 * 2.399_963_2 + turn).sin_cos();
            let at = [cos * r, sin * r].map(|v| v.round_ties_even() as i32);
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
}
