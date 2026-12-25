//! Test-first witness: an off-axis sphere influences a visible surface in
//! a froxel omitted by a center +/- depth-only projected radius estimate.
//! Independent same-device all-lights and no-light controls. No change to
//! light attenuation, spotlight direction, shading, or GPU layout.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ClusterGrid, Draw, Frame, Material, NodeShadows, PointLight, SpotLight, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_shadows::extract_perspective_params;
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const W: u32 = 640;
const H: u32 = 360;
const NEAR: f32 = 0.1;
const FAR: f32 = 10.0;
const TILES_X: u32 = 16;
const TILES_Y: u32 = 9;
const SLICES: u32 = 16;
const BLACK: [u8; 4] = [0, 0, 0, 255];

#[derive(Clone, Copy)]
enum Kind {
    Point,
    Spot,
}

fn perspective() -> Mat4 {
    Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, W as f32 / H as f32, NEAR, FAR).unwrap()
}

fn ortho() -> Mat4 {
    Mat4::orthographic_rh_zo(-2.0, 2.0, -1.125, 1.125, NEAR, FAR).unwrap()
}

struct Case {
    name: &'static str,
    kind: Kind,
    target: bool,
    lit: bool,
    projection: Mat4,
    orthographic: bool,
    light: Vec3,
    range: f32,
    center: Vec3,
    half: [f32; 2],
}

impl Case {
    fn off_axis(name: &'static str, kind: Kind, sign: f32) -> Self {
        let projection = perspective();
        let fx = projection.elements[0];
        // Typical wide 16:9 perspective: fx~0.5625. The light's center
        // projects to x=+/-0.65, radius/depth=0.28. The old bound reaches
        // +/-0.86875, but geometry at x=+/-0.92 lies inside its sphere.
        Self {
            name,
            kind,
            target: true,
            lit: true,
            projection,
            orthographic: false,
            light: Vec3::new(sign * 0.65 * 4.0 / fx, 0.0, -4.0),
            range: 1.12,
            center: Vec3::new(sign * 0.92 * 3.15 / fx, 0.0, -3.15),
            half: [0.06, 0.07],
        }
    }

    fn central(name: &'static str, kind: Kind) -> Self {
        Self {
            name,
            kind,
            target: false,
            lit: true,
            projection: perspective(),
            orthographic: false,
            light: Vec3::new(0.0, 0.0, -2.6),
            range: 1.12,
            center: Vec3::new(0.0, 0.0, -3.15),
            half: [0.10, 0.10],
        }
    }

    fn corners(&self) -> ([Vec3; 4], Vec3) {
        // A true geometric receiver plane facing both the light and camera,
        // not a backwards face rescued by an authored normal or double-side.
        let l = (self.light - self.center).try_normalize().unwrap();
        let v = (-self.center).try_normalize().unwrap();
        let n = (l + v).try_normalize().unwrap();
        let u = Vec3::Y.cross(n).try_normalize().unwrap() * self.half[0];
        let up = Vec3::Y * self.half[1];
        (
            [
                self.center - u - up,
                self.center + u - up,
                self.center + u + up,
                self.center - u + up,
            ],
            n,
        )
    }

    fn lights(&self) -> (Vec<PointLight>, Vec<SpotLight>) {
        match self.kind {
            Kind::Point => (
                vec![PointLight {
                    position: self.light,
                    color: [0.0, 1.0, 0.0],
                    intensity: 30.0,
                    range: self.range,
                }],
                vec![],
            ),
            Kind::Spot => (
                vec![],
                vec![SpotLight {
                    position: self.light,
                    direction: (self.center - self.light).try_normalize().unwrap(),
                    color: [0.0, 1.0, 0.0],
                    intensity: 30.0,
                    range: self.range,
                    inner_angle: 0.30,
                    outer_angle: 0.50,
                }],
            ),
        }
    }

    fn geometry_controls(&self) -> (Vec<Vec3>, f32, f32) {
        let (corners, n) = self.corners();
        let mut samples = corners.to_vec();
        samples.push(self.center);
        let mut min_margin = f32::INFINITY;
        let mut min_axis = f32::INFINITY;
        let (_, spots) = self.lights();
        for &p in &samples {
            let depth = -p.z;
            assert!(depth > NEAR && depth < FAR);
            let ndc = self.projection.transform_point(p).unwrap();
            assert!(ndc.x.abs() < 0.99 && ndc.y.abs() < 0.99 && (0.0..1.0).contains(&ndc.z));
            let len = (self.light - p).length();
            let l = (self.light - p).try_normalize().unwrap();
            let v = (-p).try_normalize().unwrap();
            assert!(
                n.dot(l) > 0.15 && n.dot(v) > 0.15,
                "receiver faces light/camera {}",
                self.name
            );
            min_margin = min_margin.min(self.range - len);
            min_axis = min_axis.min(ndc.x.abs());
            if self.lit {
                assert!(
                    len < self.range - 0.025,
                    "entire convex patch strictly inside light sphere {}",
                    self.name
                );
                if let Some(spot) = spots.first() {
                    assert!(
                        (-l).dot(spot.direction) > spot.inner_angle.cos(),
                        "entire patch in bright spot cone {}",
                        self.name
                    );
                }
            }
        }
        if !self.lit {
            assert!(
                (self.light - self.center).length() - (self.half[0].hypot(self.half[1]))
                    > self.range
            );
            assert!(min_margin < 0.0);
        }
        if self.target {
            assert!(
                min_axis > 0.880,
                "entire receiver in outermost X tile {}",
                self.name
            );
            // Independent analytic positive-X slope bound of a sphere.
            // A ray at slope t in the X/depth plane is tangent when
            // (x_l - t*d)^2 = r^2*(1+t^2).
            let d = -self.light.z;
            let q = self.range / d;
            let cx = self.projection.transform_point(self.light).unwrap().x.abs();
            let fx = self.projection.elements[0].abs();
            let tangent = (cx + q * (cx * cx + fx * fx * (1.0 - q * q)).sqrt()) / (1.0 - q * q);
            let old = cx + self.range * fx / (d - self.range);
            assert!(old < 0.875 && tangent > 0.95);
            assert!(tangent > min_axis);
            println!(
                "R48_CLUSTER_GEOMETRY case={} old_abs_max={old:.6} true_abs_max={tangent:.6} receiver_min_abs={min_axis:.6} range_margin={min_margin:.6}",
                self.name
            );
        }
        (samples, min_margin, min_axis)
    }

    fn draw(&self) -> Draw {
        let (corner, normal) = self.corners();
        let mesh = MeshData::from_vertices(
            corner
                .map(|position| Vertex {
                    position,
                    normal,
                    uv: [0.0, 0.0],
                })
                .to_vec(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap();
        let material = Material {
            base_color: [1.0; 4],
            roughness: 0.75,
            emissive: [0.035, 0.0, 0.0],
            // In the orthographic fallback control, the two camera
            // representations legitimately use different view rays. A
            // diffuse-only dielectric makes the light oracle independent.
            specular: if self.orthographic { 0.0 } else { 1.0 },
            ..Default::default()
        };
        let node = Scene::new().add_root(Node::new(self.name)).unwrap();
        Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            })
    }

    fn frame(&self, draw: &Draw, separate: bool, lights: bool) -> Frame {
        let mut f = if separate {
            Frame::new_with_camera(Mat4::IDENTITY, self.projection, Vec3::ZERO)
        } else {
            Frame::new(self.projection, Vec3::ZERO)
        };
        assert_eq!(f.view_projection, self.projection);
        assert_eq!(f.view, Mat4::IDENTITY);
        assert_eq!(
            extract_perspective_params(f.unjittered_projection_matrix()).is_some(),
            separate && !self.orthographic
        );
        f.clear = [0.0, 0.0, 0.0, 1.0];
        f.ambient = [0.0; 3];
        f.lights.sun = None;
        f.lights.hemisphere = None;
        f.lights.environment = None;
        f.post_process.tone_map = ToneMapMode::Linear;
        if lights {
            (f.lights.points, f.lights.spots) = self.lights();
        }
        f.draws.push(draw.clone());
        f.validate().unwrap();
        f
    }
}

fn cases() -> Vec<Case> {
    let mut near = Case::central("near_point", Kind::Point);
    near.light = Vec3::new(0.0, 0.0, -0.2);
    near.center = Vec3::new(0.0, 0.0, -0.7);
    near.range = 1.0;
    near.half = [0.045, 0.045];
    let mut covered = Case::off_axis("covered_point", Kind::Point, 1.0);
    covered.target = false;
    covered.center = Vec3::new(0.82 * 3.2 / covered.projection.elements[0], 0.0, -3.2);
    let mut outside = Case::off_axis("outside_point", Kind::Point, 1.0);
    outside.target = false;
    outside.lit = false;
    outside.range = 0.5; // Its sphere projects well short of the outermost tile.
    let mut orthographic = Case::central("ortho_point", Kind::Point);
    orthographic.projection = ortho();
    orthographic.orthographic = true;
    orthographic.half = [0.15, 0.15];
    vec![
        Case::off_axis("right_point", Kind::Point, 1.0),
        Case::off_axis("left_point", Kind::Point, -1.0),
        Case::off_axis("right_spot", Kind::Spot, 1.0),
        Case::off_axis("left_spot", Kind::Spot, -1.0),
        Case::central("central_point", Kind::Point),
        Case::central("central_spot", Kind::Spot),
        near,
        covered,
        outside,
        orthographic,
    ]
}

#[test]
fn r48_cluster_sphere_membership_covers_valid_off_axis_receiver() {
    let (mut witnesses, mut controls, mut red) = (0, 0, 0);
    for case in cases() {
        if case.orthographic {
            continue;
        }
        let (samples, margin, _) = case.geometry_controls();
        let (points, spots) = case.lights();
        let mut grid = ClusterGrid::new(TILES_X, TILES_Y, SLICES, NEAR, FAR);
        grid.assign_lights(Mat4::IDENTITY, case.projection, &points, &spots);
        let mut included = 0;
        for p in samples {
            let ndc = case.projection.transform_point(p).unwrap();
            let x = ((ndc.x * 0.5 + 0.5) * TILES_X as f32).floor() as u32;
            let y = ((0.5 - ndc.y * 0.5) * TILES_Y as f32).floor() as u32;
            let z = grid.depth_slice(-p.z);
            assert!(x < TILES_X && y < TILES_Y && z < SLICES);
            if case.target {
                assert_eq!(x, if case.center.x > 0.0 { 15 } else { 0 });
            }
            included += usize::from(grid.lights_in_cluster(x, y, z).contains(&0));
        }
        if case.target {
            assert!(
                included == 0 || included == 5,
                "unexpected partial witness inventory"
            );
            witnesses += 1;
            red += usize::from(included != 5);
        } else {
            controls += 1;
            assert_eq!(
                included,
                if case.lit { 5 } else { 0 },
                "ordinary membership control {}",
                case.name
            );
        }
        println!(
            "R48_CLUSTER_PURE case={} target={} lit={} included={included}/5 range_margin={margin:.6}",
            case.name, case.target, case.lit
        );
    }
    assert_eq!((witnesses, controls), (4, 5));
    println!("R48_CLUSTER_PURE_SUMMARY witnesses={witnesses} controls={controls} omissions={red}");
    assert_eq!(
        red, 0,
        "R48 projected sphere omitted valid off-axis light cells"
    );
}

fn different(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(x, y)| x != y)
        .count()
}
fn coverage(rgba: &[u8]) -> usize {
    assert_eq!(rgba.len(), (W * H * 4) as usize);
    assert!(rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
    rgba.as_chunks::<4>()
        .0
        .iter()
        .filter(|p| **p != BLACK)
        .count()
}
fn green(rgba: &[u8]) -> usize {
    rgba.as_chunks::<4>().0.iter().filter(|p| p[1] > 0).count()
}
fn at(rgba: &[u8], case: &Case) -> [u8; 4] {
    let p = case.projection.transform_point(case.center).unwrap();
    let x = ((0.5 + p.x * 0.5) * W as f32) as u32;
    let y = ((0.5 - p.y * 0.5) * H as f32) as u32;
    rgba.as_chunks::<4>().0[(y * W + x) as usize]
}

#[test]
#[ignore = "actual software Vulkan adapter required"]
fn r48_clustered_punctual_lighting_matches_all_lights_at_off_axis_receiver() {
    let (mut witnesses, mut controls, mut red) = (0, 0, 0);
    for (force_tier1, samples, tier) in [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .expect("actual software Vulkan adapter");
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        assert!(gpu.adapter_info().name.to_lowercase().contains("llvmpipe"));
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        println!(
            "R48_CLUSTER_ADAPTER {tier:?} samples={samples} {:?}",
            gpu.adapter_info()
        );
        for case in cases() {
            case.geometry_controls();
            let draw = case.draw();
            let all = case.frame(&draw, false, true);
            let dark = case.frame(&draw, false, false);
            let clustered = case.frame(&draw, true, true);
            let reference = gpu.render_to_rgba(&all, W, H).unwrap();
            let unlit = gpu.render_to_rgba(&dark, W, H).unwrap();
            let actual = gpu.render_to_rgba(&clustered, W, H).unwrap();
            for im in [&reference, &unlit, &actual] {
                assert_eq!(im.stats.instances, 1);
                assert_eq!(im.stats.triangles, 2);
                assert_eq!(im.stats.color_draws, 1);
                assert_eq!(im.stats.shadow_draws, 0);
            }
            assert_eq!(unlit.stats, actual.stats);
            assert_eq!(unlit.stats.mesh_uploads + unlit.stats.texture_uploads, 0);
            let cov = coverage(&unlit.rgba);
            assert!(cov > 8, "visible geometry control {}", case.name);
            assert_eq!(coverage(&reference.rgba), cov);
            assert_eq!(coverage(&actual.rgba), cov);
            assert_eq!(green(&unlit.rgba), 0);
            let ref_center = at(&reference.rgba, &case);
            let dark_center = at(&unlit.rgba, &case);
            let actual_center = at(&actual.rgba, &case);
            assert!(
                dark_center[0] > 0 && dark_center[1] == 0,
                "emissive geometry center"
            );
            let sep = different(&reference.rgba, &unlit.rgba);
            let diff = different(&reference.rgba, &actual.rgba);
            if case.lit {
                assert!(
                    sep > 8 && green(&reference.rgba) >= cov / 2 && ref_center[1] > 24,
                    "independently lit all-lights reference {} center={ref_center:?} sep={sep} cov={cov}",
                    case.name
                );
            } else {
                assert_eq!(sep, 0);
                assert_eq!(reference.rgba, unlit.rgba);
            }
            if case.target {
                witnesses += 1;
                // On the bad source the entire patch is in an omitted tile;
                // the only accepted red is exact no-light output, not any
                // arbitrary mismatch. The corrected expectation is exact all.
                if diff != 0 {
                    red += 1;
                    assert_eq!(diff, sep);
                    assert_eq!(actual.rgba, unlit.rgba);
                } else {
                    assert_eq!(actual.rgba, reference.rgba);
                }
            } else {
                controls += 1;
                assert_eq!(diff, 0, "positive GPU control {}", case.name);
                assert_eq!(actual.rgba, reference.rgba);
            }
            gpu.check_errors().unwrap();
            println!(
                "R48_CLUSTER_GPU {tier:?} samples={samples} case={} target={} lit={} coverage={cov} separation={sep} reference_diff={diff} actual={actual_center:?} expected={ref_center:?} dark={dark_center:?} stats_exact=true",
                case.name, case.target, case.lit
            );
        }
    }
    assert_eq!((witnesses, controls), (12, 18));
    println!("R48_CLUSTER_GPU_SUMMARY witnesses={witnesses} controls={controls} differing={red}");
    assert_eq!(
        red, 0,
        "R48 projected sphere omitted valid off-axis point/spot lighting"
    );
}
