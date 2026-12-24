//! Shadow maps of point and spot lights for the CPU renderer.
//!
//! The rules match the GPU path: the same matrices, the same offset of the shaded point and
//! a 3 by 3 filter of bilinear comparisons.
use tria_geometry::Topology;
use tria_math::{Mat4, Vec3};

use crate::bands::for_each;
use crate::local_lights::{LightShadowView, ShadowedLight};
use crate::{Draw, Frame, ShadingModel};

/// Map size without [`Frame::csm`], and the size that the GPU renderer uses by default.
const RESOLUTION: u32 = 1024;
/// Memory limit. The GPU renderer follows larger settings.
const MAX_RESOLUTION: u32 = 2048;

struct Map {
    view: LightShadowView,
    depth: Vec<f32>,
}

pub(crate) struct LocalShadows {
    resolution: usize,
    maps: Vec<Map>,
    spots: Vec<Option<usize>>,
    points: Vec<Option<usize>>,
}

impl LocalShadows {
    /// `None` when no light casts a shadow. `positions` returns posed object positions.
    pub(crate) fn build(
        frame: &Frame,
        workers: usize,
        positions: impl Fn(&Draw) -> Vec<Vec3> + Sync,
    ) -> Option<Self> {
        let rig = &frame.lights;
        if rig.spot_shadows.is_empty() && rig.point_shadows.is_empty() {
            return None;
        }
        let resolution = frame
            .csm
            .map_or(RESOLUTION, |csm| csm.resolution)
            .clamp(16, MAX_RESOLUTION);
        let views = rig.shadow_views(resolution);
        let first = |light| views.iter().position(|v| v.light == light);
        let spots = (0..rig.spots.len()).map(|i| first(ShadowedLight::Spot(i)));
        let points = (0..rig.points.len()).map(|i| first(ShadowedLight::Point(i)));
        let (spots, points) = (spots.collect(), points.collect());

        let casters = frame.draws.iter().chain(&frame.shadow_casters);
        let mut casters: Vec<(&Draw, Vec<Vec3>)> = casters
            .filter(|draw| casts(frame, draw))
            .map(|draw| (draw, Vec::new()))
            .collect();
        let rows = casters.len().div_ceil(workers * 4).max(1);
        for_each(casters.chunks_mut(rows).collect(), workers, |chunk| {
            for (draw, world) in chunk {
                *world = positions(draw)
                    .iter()
                    .map(|p| draw.model.transform_point(*p).unwrap_or(*p))
                    .collect();
            }
        });
        let size = resolution as usize;
        let mut maps: Vec<Map> = views
            .into_iter()
            .map(|view| Map {
                view,
                depth: vec![1.0; size * size],
            })
            .collect();
        for_each(maps.iter_mut().collect(), workers, |map| {
            for (draw, world) in &casters {
                map.draw(size, draw, world);
            }
        });
        Some(Self {
            resolution: size,
            maps,
            spots,
            points,
        })
    }

    /// Lit share of a surface point from 0 to 1 for spot light `index`.
    pub(crate) fn spot(&self, index: usize, surface: &Receiver) -> f32 {
        match self.spots.get(index) {
            Some(Some(map)) => self.lit(*map, self.biased_position(*map, surface)),
            _ => 1.0,
        }
    }

    /// Lit share of a surface point from 0 to 1 for point light `index`.
    pub(crate) fn point(&self, index: usize, light_position: Vec3, surface: &Receiver) -> f32 {
        let Some(Some(first)) = self.points.get(index) else {
            return 1.0;
        };
        // All six point views have the same texel size and bias. Choose the
        // cube face of the actual biased receiver, not the original direction:
        // a tilted surface near a seam can leave even the old face's overscan.
        let position = self.biased_position(*first, surface);
        self.lit(first + cube_face(position - light_position), position)
    }

    fn biased_position(&self, map: usize, s: &Receiver) -> Vec3 {
        let view = &self.maps[map].view;
        // Three texels along the normal clear the widest filter tap on a sloped surface.
        let slope = (1.0 - s.facing * s.facing).max(0.0).sqrt();
        s.position + s.normal * (3.0 * view.texel * s.distance * slope) + s.to_light * view.bias
    }

    fn lit(&self, map: usize, p: Vec3) -> f32 {
        let Map { view, depth } = &self.maps[map];
        let [x, y, z, w] = view.view_projection.transform_vec4([p.x, p.y, p.z, 1.0]);
        if w <= 0.0 || x.abs() > w || y.abs() > w || z < 0.0 || z > w {
            return 1.0;
        }
        let size = self.resolution as f32;
        let u = (0.5 + 0.5 * x / w) * size - 0.5;
        let v = (0.5 - 0.5 * y / w) * size - 0.5;
        let z = z / w;
        let (left, top) = (u.floor(), v.floor());
        let (fx, fy) = (u - left, v - top);
        let last = self.resolution as i32 - 1;
        // Nine bilinear taps one texel apart read four by four texels with these weights.
        let across = [1.0 - fx, 1.0, 1.0, fx];
        let down = [1.0 - fy, 1.0, 1.0, fy];
        let mut lit = 0.0;
        for (j, wy) in (-1..).zip(down) {
            let row = (top as i32 + j).clamp(0, last) as usize * self.resolution;
            for (i, wx) in (-1..).zip(across) {
                let column = (left as i32 + i).clamp(0, last) as usize;
                if z <= depth[row + column] {
                    lit += wx * wy;
                }
            }
        }
        lit / 9.0
    }
}

/// Surface point as a shadow test sees it.
pub(crate) struct Receiver {
    pub position: Vec3,
    pub normal: Vec3,
    /// Unit direction to the light.
    pub to_light: Vec3,
    pub distance: f32,
    /// Cosine between normal and `to_light`, from 0 to 1.
    pub facing: f32,
}

/// Index of the view in `+X, -X, +Y, -Y, +Z, -Z` that looks along `d`.
fn cube_face(d: Vec3) -> usize {
    let (x, y, z) = (d.x.abs(), d.y.abs(), d.z.abs());
    let (axis, value) = if x >= y && x >= z {
        (0, d.x)
    } else if y >= z {
        (2, d.y)
    } else {
        (4, d.z)
    };
    axis + usize::from(value < 0.0)
}

fn casts(frame: &Frame, draw: &Draw) -> bool {
    (draw.layer_mask & frame.layer_mask) != 0
        && draw.shadows.cast
        && !draw.material.transparent()
        && !draw.material.fully_masked()
        && draw.mesh.topology() == Topology::TriangleList
        && !matches!(
            draw.material.effective_shading_model(),
            ShadingModel::CustomShader(_)
        )
}

#[derive(Clone, Copy)]
struct Vertex {
    clip: [f32; 4],
    uv: [f32; 2],
    alpha: f32,
}

impl Vertex {
    fn mix(self, b: Self, t: f32) -> Self {
        Self {
            clip: std::array::from_fn(|i| self.clip[i] + (b.clip[i] - self.clip[i]) * t),
            uv: std::array::from_fn(|i| self.uv[i] + (b.uv[i] - self.uv[i]) * t),
            // A near-plane intersection carries interpolated vertex alpha.
            // Preserve constants exactly just as color-pass clipping does.
            alpha: if self.alpha == b.alpha {
                self.alpha
            } else {
                self.alpha * (1.0 - t) + b.alpha * t
            },
        }
    }
}

impl Map {
    fn draw(&mut self, size: usize, draw: &Draw, world: &[Vec3]) {
        let vp: Mat4 = self.view.view_projection;
        let clip: Vec<[f32; 4]> = world
            .iter()
            .map(|p| vp.transform_vec4([p.x, p.y, p.z, 1.0]))
            .collect();
        let outside = |test: fn(&[f32; 4]) -> bool| clip.iter().all(test);
        if outside(|c| c[0] > c[3])
            || outside(|c| c[0] < -c[3])
            || outside(|c| c[1] > c[3])
            || outside(|c| c[1] < -c[3])
            || outside(|c| c[2] > c[3])
            || outside(|c| c[2] < 0.0)
        {
            return;
        }
        let vertices = draw.mesh.vertices();
        let colors = if draw.material.alpha_cutoff.is_some() {
            draw.mesh.colors()
        } else {
            None
        };
        for tri in draw.mesh.indices().as_chunks::<3>().0 {
            let tri = tri.map(|i| Vertex {
                clip: clip[i as usize],
                uv: vertices[i as usize].uv,
                alpha: colors.map_or(1.0, |c| c[i as usize][3]),
            });
            if tri.iter().any(|v| !v.clip.iter().all(|c| c.is_finite())) {
                continue;
            }
            // Clip at the near plane, where depth is 0. The other planes only bound pixels.
            let mut fan = [tri[0]; 4];
            let mut corners = 0;
            for i in 0..3 {
                let (a, b) = (tri[i], tri[(i + 1) % 3]);
                if a.clip[2] >= 0.0 {
                    fan[corners] = a;
                    corners += 1;
                }
                if (a.clip[2] < 0.0) != (b.clip[2] < 0.0) {
                    fan[corners] = a.mix(b, a.clip[2] / (a.clip[2] - b.clip[2]));
                    corners += 1;
                }
            }
            for i in 2..corners {
                self.fill(size, draw, [fan[0], fan[i - 1], fan[i]]);
            }
        }
    }

    // Double precision keeps the edges of large triangles exact.
    fn fill(&mut self, size: usize, draw: &Draw, tri: [Vertex; 3]) {
        let n = size as f64;
        let inv_w = tri.map(|v| 1.0 / f64::from(v.clip[3]));
        let at: [[f64; 3]; 3] = std::array::from_fn(|i| {
            let [x, y, z, _] = tri[i].clip.map(|c| f64::from(c) * inv_w[i]);
            [(0.5 + 0.5 * x) * n, (0.5 - 0.5 * y) * n, z]
        });
        let [a, b, c] = at;
        let area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]);
        if !area.is_finite() || area.abs() < 1e-9 {
            return;
        }
        let bounds = |k: usize| {
            let low = a[k].min(b[k]).min(c[k]).floor().max(0.0);
            let high = a[k].max(b[k]).max(c[k]).ceil().min(n);
            low as usize..high.max(0.0) as usize
        };
        let (columns, rows) = (bounds(0), bounds(1));
        // Weight of each corner as `x * dx + y * dy + base`.
        let weights: [[f64; 3]; 3] = std::array::from_fn(|i| {
            let (p, q) = (at[(i + 1) % 3], at[(i + 2) % 3]);
            [
                (p[1] - q[1]) / area,
                (q[0] - p[0]) / area,
                (p[0] * q[1] - q[0] * p[1]) / area,
            ]
        });
        let plane: [f64; 3] =
            std::array::from_fn(|k| (0..3).map(|i| weights[i][k] * at[i][2]).sum());
        // The depth bias of the GPU pipeline: 1.5 times the steepest slope.
        let push = 1.5 * plane[0].abs().max(plane[1].abs());
        let cutoff = draw.material.alpha_cutoff;
        let [a0, a1, a2] = tri.map(|v| v.alpha);
        let constant_alpha = (a0 == a1 && a1 == a2).then_some(a0);
        for y in rows {
            let py = y as f64 + 0.5;
            // The run of pixels where every weight is positive.
            let (mut from, mut to) = (columns.start as f64, columns.end as f64 - 1.0);
            for [dx, dy, base] in weights {
                let rest = dy * py + base + 0.5 * dx;
                if dx > 0.0 {
                    from = from.max((-rest / dx).ceil());
                } else if dx < 0.0 {
                    to = to.min((-rest / dx).floor());
                } else if rest < 0.0 {
                    to = -1.0;
                }
            }
            if from > to {
                continue;
            }
            let row = &mut self.depth[y * size..][..size];
            for (x, stored) in row
                .iter_mut()
                .enumerate()
                .take(to as usize + 1)
                .skip(from as usize)
            {
                let px = x as f64 + 0.5;
                let z = plane[0] * px + plane[1] * py + plane[2];
                let depth = (z + push).min(1.0) as f32;
                if z > 1.0 || depth >= *stored {
                    continue;
                }
                if let Some(cutoff) = cutoff {
                    let mut uv = [0.0; 2];
                    let mut sum = 0.0;
                    let mut vertex_alpha = 0.0;
                    for ([dx, dy, base], (v, inv_w)) in weights.iter().zip(tri.iter().zip(inv_w)) {
                        let share = (dx * px + dy * py + base) * inv_w;
                        sum += share;
                        uv[0] += share * f64::from(v.uv[0]);
                        uv[1] += share * f64::from(v.uv[1]);
                        if constant_alpha.is_none() {
                            vertex_alpha += share * f64::from(v.alpha);
                        }
                    }
                    let uv = uv.map(|c| (c / sum) as f32);
                    let m = &draw.material;
                    let uv = m.base_color_uv.apply(uv);
                    let tex_alpha = m.texture.as_ref().map_or(1.0, |t| t.sample(uv)[3]);
                    // Same perspective-correct weights as UV, but avoid
                    // interpolation drift for a mathematically constant alpha.
                    let vertex_alpha = match constant_alpha {
                        Some(alpha) => alpha,
                        None => (vertex_alpha / sum) as f32,
                    };
                    if (m.base_color[3] * vertex_alpha) * tex_alpha < cutoff {
                        continue;
                    }
                }
                *stored = depth;
            }
        }
    }
}

#[cfg(test)]
mod vertex_alpha_tests {
    use super::*;
    use crate::Material;
    use std::sync::Arc;
    use tria_geometry::{MeshData, Vertex as MeshVertex};
    use tria_scene::{Node, Scene};

    const SIZE: usize = 64;

    fn map(view_projection: Mat4) -> Map {
        Map {
            view: LightShadowView {
                light: ShadowedLight::Spot(0),
                view_projection,
                texel: 0.01,
                bias: 0.0,
            },
            depth: vec![1.; SIZE * SIZE],
        }
    }

    fn caster(
        positions: [Vec3; 3],
        colors: Option<[f32; 3]>,
        factor: f32,
        cutoff: Option<f32>,
    ) -> Draw {
        let mut mesh = MeshData::from_vertices(
            positions
                .map(|position| MeshVertex {
                    position,
                    normal: Vec3::Z,
                    uv: [0.; 2],
                })
                .to_vec(),
            vec![0, 1, 2],
        )
        .unwrap();
        if let Some(colors) = colors {
            mesh.set_colors(Some(colors.map(|alpha| [1., 1., 1., alpha]).to_vec()))
                .unwrap();
        }
        Draw::new(
            Scene::new().add_root(Node::new("clipped mask")).unwrap(),
            Arc::new(mesh),
            Arc::new(Material {
                base_color: [1., 1., 1., factor],
                alpha_cutoff: cutoff,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap()
    }

    fn covered(m: &Map) -> usize {
        m.depth.iter().filter(|&&z| z < 1.).count()
    }

    #[test]
    fn vertex_alpha_follows_perspective_correct_weights_in_local_map() {
        let positions = [Vec3::ZERO, Vec3::X, Vec3::Y];
        let d = caster(positions, None, 1., Some(0.5));
        let tri = [(-0.9, -0.9, 1., 0.), (0.9, -0.9, 4., 1.), (0., 0.9, 1., 0.)].map(
            |(x, y, w, alpha)| Vertex {
                clip: [x * w, y * w, 0.5 * w, w],
                uv: [0.; 2],
                alpha,
            },
        );
        let mut m = map(Mat4::IDENTITY);
        m.fill(SIZE, &d, tri);
        // At (46,50) the screen-space weight of the right vertex exceeds
        // .5, but its perspective-correct weight with w=4 is about .33.
        // The farther lower-right pixel has perspective alpha above .5.
        assert_eq!(
            m.depth[50 * SIZE + 46],
            1.,
            "affine alpha would incorrectly cast here"
        );
        assert!(
            m.depth[57 * SIZE + 55] < 1.,
            "truly opaque part must still cast"
        );
        let mut solid = map(Mat4::IDENTITY);
        solid.fill(SIZE, &caster(positions, None, 1., None), tri);
        assert!(covered(&m) > 0 && covered(&m) < covered(&solid));
    }

    #[test]
    fn local_near_clip_interpolates_alpha_and_preserves_constant_strict_cutoff() {
        // With n=1/f=2 these authored depths give clip-z -1,+1,+1;
        // both near-plane intersections have exactly half-edge weight.
        let projection = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 1., 2.).unwrap();
        let positions = [
            Vec3::new(0., 0.4, -0.5),
            Vec3::new(-0.9, -0.8, -1.5),
            Vec3::new(0.9, -0.8, -1.5),
        ];
        let clip = positions.map(|p| projection.transform_vec4([p.x, p.y, p.z, 1.]));
        assert_eq!(clip.map(|p| p[2]), [-1., 1., 1.]);
        let authored = [0.5, 0., 1.];
        let d = caster(positions, Some(authored), 1., Some(0.5));
        let mut actual = map(projection);
        actual.draw(SIZE, &d, &positions);
        // Independent analytic alpha at each new corner (AB=.25, CA=.75).
        // The geometry uses the existing clip interpolation, not a new
        // coverage/depth algorithm; the sampled mask must match the manually
        // clipped quad, including both its varying transparent and opaque parts.
        let midpoint =
            |a: [f32; 4], b: [f32; 4]| std::array::from_fn(|i| a[i] + (b[i] - a[i]) * 0.5);
        let v = |clip, alpha| Vertex {
            clip,
            uv: [0.; 2],
            alpha,
        };
        let ab = v(midpoint(clip[0], clip[1]), 0.25);
        let b = v(clip[1], 0.);
        let c = v(clip[2], 1.);
        let ca = v(midpoint(clip[2], clip[0]), 0.75);
        let mut expected = map(projection);
        expected.fill(SIZE, &d, [ab, b, c]);
        expected.fill(SIZE, &d, [ab, c, ca]);
        assert_eq!(
            actual.depth, expected.depth,
            "near clipping must carry the true alpha"
        );
        let mut solid = map(projection);
        solid.draw(SIZE, &caster(positions, None, 1., None), &positions);
        assert!(covered(&actual) > 0 && covered(&actual) < covered(&solid));
        let mut equal = map(projection);
        equal.draw(
            SIZE,
            &caster(positions, Some([0.5; 3]), 1., Some(0.5)),
            &positions,
        );
        let mut factor = map(projection);
        factor.draw(SIZE, &caster(positions, None, 0.5, Some(0.5)), &positions);
        assert_eq!(equal.depth, factor.depth);
        assert_eq!(equal.depth, solid.depth);
        let mut above = map(projection);
        above.draw(
            SIZE,
            &caster(positions, Some([0.5; 3]), 1., Some(0.5_f32.next_up())),
            &positions,
        );
        assert_eq!(
            covered(&above),
            0,
            "no epsilon or clipping drift at next-up cutoff"
        );
    }
}
