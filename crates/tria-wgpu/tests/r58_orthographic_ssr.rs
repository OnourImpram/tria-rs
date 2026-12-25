//! Real native SSR under a canonical orthographic camera. Exact VP equality
//! under compensated lateral camera translation; independently constructed
//! analytic reflected target and distinct red/blue positive sensitivity.
//! No arbitrary camera, volumetric, physical GPU or performance claim.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Fog, Frame, Material, NodeShadows, PostProcessConfig, ToneMapMode};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const W: usize = 256;
const H: usize = 256;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];
const COLORS: [(&str, [f32; 4], usize); 2] =
    [("red", [1., 0., 0., 1.], 0), ("blue", [0., 0., 1., 1.], 2)];
const STAGES: [(&str, bool, f32, f32); 6] = [
    ("off", false, 1., 0.5),
    ("off-short", false, 1., 0.05),
    ("zero", true, 0., 0.5),
    ("short", true, 1., 0.05),
    ("long", true, 1., 0.5),
    ("repeat", true, 1., 0.5),
];
const TARGET_Z: f32 = -1.0625;

fn pixel(image: &[u8], x: usize, y: usize) -> [u8; 4] {
    let i = (y * W + x) * 4;
    image[i..i + 4].try_into().unwrap()
}
fn roi() -> impl Iterator<Item = (usize, usize)> {
    (126..130).flat_map(|y| (126..130).map(move |x| (x, y)))
}
fn roi_bytes(image: &[u8]) -> Vec<[u8; 4]> {
    roi().map(|(x, y)| pixel(image, x, y)).collect()
}
fn world_xy(x: usize, y: usize) -> (f64, f64) {
    ((x as f64 + 0.5) / 128. - 1., 1. - (y as f64 + 0.5) / 128.)
}

// Independently computed scalar geometry. The desired parallel camera rays
// originate on each screen column and travel along -Z. Ray offset .03 and
// finite authored max .5 are the existing SSR algorithm's stated policy.
#[test]
fn orthographic_ssr_analytic_target_and_shifted_radial_miss() {
    for (x, y) in roi() {
        let (x, y) = world_xy(x, y);
        let z = -1. - 4. * x / 3.;
        let origin = [x + 0.03 * 0.8, y, z + 0.03 * 0.6];
        let direction = [0.96, 0., -0.28];
        let t = (f64::from(TARGET_Z) - origin[2]) / direction[2];
        assert!(t > 0.23 && t < 0.35);
        let hx = origin[0] + t * direction[0];
        assert!(hx > 0.25 && hx < 0.35 && y.abs() < 0.012);
        assert!(origin[0] + 0.05 * direction[0] < 0.125);
        // Old shifted eye at x=1, same on-screen geometry; incorrect
        // perspective incident vector in the translated view points away
        // from the deeper actual target after reflection.
        let incident = [x - 1., y, z];
        let len = (incident[0] * incident[0] + y * y + z * z).sqrt();
        let cos = (0.8 * incident[0] + 0.6 * incident[2]) / len;
        let wrong_z = incident[2] / len - 2. * cos * 0.6;
        assert!(wrong_z > 0.46 && wrong_z < 0.50);
        assert!(origin[2] > f64::from(TARGET_Z));
    }
}

fn quad(x: [f32; 2], y: [f32; 2], z: impl Fn(f32) -> f32, normal: Vec3) -> Arc<MeshData> {
    let points = [(x[0], y[0]), (x[1], y[0]), (x[1], y[1]), (x[0], y[1])];
    let uv = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
    Arc::new(
        MeshData::from_vertices(
            points
                .into_iter()
                .zip(uv)
                .map(|((a, b), uv)| Vertex {
                    position: Vec3::new(a, b, z(a)),
                    normal,
                    uv,
                })
                .collect(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap(),
    )
}
struct SceneSetup {
    receiver: NodeId,
    target: NodeId,
    receiver_mesh: Arc<MeshData>,
    target_mesh: Arc<MeshData>,
}
impl SceneSetup {
    fn new() -> Self {
        let mut scene = Scene::new();
        let receiver = scene
            .add_root(Node::new("R58 tilted neutral receiver"))
            .unwrap();
        let target = scene
            .add_root(Node::new("R58 disjoint reflected target"))
            .unwrap();
        let receiver_mesh = quad(
            [-1. / 32., 1. / 32.],
            [-0.25, 0.25],
            |x| -1. - 4. * x / 3.,
            Vec3::new(0.8, 0., 0.6),
        );
        let target_mesh = quad([0.125, 0.5], [-0.375, 0.375], |_| TARGET_Z, Vec3::Z);
        Self {
            receiver,
            target,
            receiver_mesh,
            target_mesh,
        }
    }

    fn frame(&self, camera: &str, color: [f32; 4], stage: (bool, f32, f32)) -> Frame {
        let ortho = |shift: f32| {
            Mat4::orthographic_rh_zo(-1. - shift, 1. - shift, -1., 1., 0., 4.).unwrap()
        };
        let parallel = ortho(0.);
        let mut f = match camera {
            "center" | "shift" => {
                let shift = if camera == "shift" { 1. } else { 0. };
                let eye = Vec3::new(shift, 0., 0.);
                let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
                let f = Frame::new_with_camera(view, ortho(shift), eye);
                assert_eq!(f.view_projection, parallel);
                assert_eq!(f.orthographic_mesh_view_direction(), Some(Vec3::Z));
                f
            }
            "perspective" => {
                let f = Frame::new_with_camera(
                    Mat4::IDENTITY,
                    Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 0.125, 4.).unwrap(),
                    Vec3::ZERO,
                );
                assert_eq!(f.orthographic_mesh_view_direction(), None);
                f
            }
            "legacy" => {
                let f = Frame::new(parallel, Vec3::ZERO);
                assert_eq!(f.orthographic_mesh_view_direction(), None);
                f
            }
            _ => panic!("unknown camera"),
        };
        f.clear = [0., 0., 0., 1.];
        f.ambient = [0.; 3];
        f.lights.sun = None;
        f.lights.hemisphere = None;
        f.lights.environment = None;
        f.lights.fog = Fog::None;
        f.environment = None;
        f.post_process = PostProcessConfig {
            tone_map: ToneMapMode::Linear,
            ssr_enabled: stage.0,
            ssr_intensity: stage.1,
            ssr_max_distance: stage.2,
            ..Default::default()
        };
        for (node, mesh, base_color) in [
            (
                self.receiver,
                &self.receiver_mesh,
                [0.125, 0.125, 0.125, 1.],
            ),
            (self.target, &self.target_mesh, color),
        ] {
            f.draws.push(
                Draw::new(
                    node,
                    mesh.clone(),
                    Arc::new(Material {
                        unlit: true,
                        base_color,
                        double_sided: true,
                        ..Default::default()
                    }),
                    Mat4::IDENTITY,
                )
                .unwrap()
                .with_shadows(NodeShadows {
                    cast: false,
                    receive: true,
                }),
            );
        }
        f.validate().unwrap();
        // Actual public geometry verifies independent rays hit the distinct
        // authored receiver/target and not an accidental background alias.
        if camera == "center" || camera == "shift" {
            for (x, y) in roi() {
                let (x, y) = world_xy(x, y);
                let hit = f
                    .pick(Ray::new(Vec3::new(x as f32, y as f32, 0.), -Vec3::Z).unwrap())
                    .unwrap();
                assert_eq!(hit.node, self.receiver);
                assert!((f64::from(hit.position.z) - (-1. - 4. * x / 3.)).abs() < 1e-6);
            }
            assert_eq!(
                f.pick(Ray::new(Vec3::new(0.3125, 0., 0.), -Vec3::Z).unwrap())
                    .unwrap()
                    .node,
                self.target
            );
            assert!(
                f.pick(Ray::new(Vec3::new(-0.8, 0., 0.), -Vec3::Z).unwrap())
                    .is_none()
            );
        }
        f
    }
}
fn raw(name: &str, bytes: &[u8]) {
    if let Some(path) = std::env::var_os("TRIA_R58_ORTHO_SSR_RAW") {
        let p = PathBuf::from(path);
        std::fs::create_dir_all(&p).unwrap();
        std::fs::write(p.join(name), bytes).unwrap();
    }
}

fn captures(
    renderer: &mut Renderer,
    setup: &SceneSetup,
    mode: usize,
    label: &str,
    color: [f32; 4],
    camera: &str,
    channel: usize,
) -> Vec<Vec<u8>> {
    let mut captures = Vec::new();
    for (name, enabled, intensity, distance) in STAGES {
        let frame = setup.frame(camera, color, (enabled, intensity, distance));
        let actual = renderer.render_to_rgba(&frame, W as u32, H as u32).unwrap();
        assert_eq!((actual.width, actual.height), (W as u32, H as u32));
        assert_eq!(
            (
                actual.stats.instances,
                actual.stats.triangles,
                actual.stats.color_draws,
                actual.stats.shadow_draws
            ),
            (2, 4, 2, 0)
        );
        assert_eq!(actual.rgba.len(), W * H * 4);
        assert!(actual.rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
        assert_eq!(pixel(&actual.rgba, 24, 128), BLACK);
        let target = pixel(&actual.rgba, 168, 128);
        assert_eq!(target, color.map(|c| (c * 255.) as u8));
        let center = pixel(&actual.rgba, 128, 128);
        if !enabled || intensity == 0. {
            for p in roi_bytes(&actual.rgba) {
                assert!((40..=200).contains(&p[0]) && p[0] == p[1] && p[1] == p[2]);
            }
        }
        renderer.check_errors().unwrap();
        raw(
            &format!("mode{mode}-{label}-{camera}-{name}.rgba"),
            &actual.rgba,
        );
        println!(
            "R58_SSR_ROW mode={mode} color={label} camera={camera} stage={name} enabled={enabled} intensity={intensity} distance={distance} channel={channel} center={center:?} target={target:?} bytes={} instances=2 triangles=4 draws=2 fence=true",
            actual.rgba.len()
        );
        captures.push(actual.rgba);
    }
    assert_eq!(
        captures[0], captures[1],
        "disabled full max-distance invariance"
    );
    assert_eq!(captures[4], captures[5], "long repeat full image exact");
    // In this controlled unlit input, off and zero both present the same
    // neutral interior, with no reflected primary contribution.
    assert_eq!(roi_bytes(&captures[0]), roi_bytes(&captures[2]));
    captures
}
fn sensitivity(before: &[u8], after: &[u8], channel: usize) -> (usize, i32, i32) {
    let mut positive = 0;
    let mut total = 0;
    let mut nonprimary = 0;
    for (x, y) in roi() {
        let a = pixel(before, x, y);
        let b = pixel(after, x, y);
        let d = i32::from(b[channel]) - i32::from(a[channel]);
        if d >= 8 {
            positive += 1;
            total += d;
        }
        for c in 0..3 {
            if c != channel {
                nonprimary = nonprimary.max(i32::from(b[c]) - i32::from(a[c]));
            }
        }
    }
    (positive, total, nonprimary)
}

#[test]
#[ignore = "requires actual software Vulkan adapter"]
fn actual_orthographic_ssr_parallel_camera_invariance() {
    orthographic_ssr_analytic_target_and_shifted_radial_miss();
    let mut red = 0;
    let mut rows = 0;
    for (mode, (force_tier1, samples, tier)) in MODES.into_iter().enumerate() {
        let mut renderer = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(renderer.tier(), tier);
        assert_eq!(renderer.sample_count(), samples);
        assert_eq!(renderer.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        assert_eq!(renderer.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(renderer.adapter_info().device_type, wgpu::DeviceType::Cpu);
        println!(
            "R58_SSR_ADAPTER mode={mode} tier={tier:?} samples={samples} {:?}",
            renderer.adapter_info()
        );
        let setup = SceneSetup::new();
        for (label, color, channel) in COLORS {
            let centered = captures(&mut renderer, &setup, mode, label, color, "center", channel);
            let shifted = captures(&mut renderer, &setup, mode, label, color, "shift", channel);
            rows += 2 * STAGES.len();
            for i in 0..=2 {
                assert_eq!(
                    centered[i], shifted[i],
                    "same VP full disabled/zero camera invariance"
                );
            }
            assert_eq!(
                roi_bytes(&centered[3]),
                roi_bytes(&centered[2]),
                "short primary absent"
            );
            assert_eq!(
                roi_bytes(&shifted[3]),
                roi_bytes(&shifted[2]),
                "short primary absent"
            );
            if mode == 2 {
                assert!(
                    centered
                        .iter()
                        .chain(shifted.iter())
                        .all(|r| *r == centered[0]),
                    "actual forced downlevel no SSR effect"
                );
                println!("R58_SSR_CASE mode={mode} color={label} classification=healthy_control");
                continue;
            }
            let c = sensitivity(&centered[2], &centered[4], channel);
            let s = sensitivity(&shifted[2], &shifted[4], channel);
            assert_eq!(c.0, 16, "genuine centered target sensitivity");
            assert!(c.2 <= 2, "wrong-channel positive contribution");
            let old = roi_bytes(&shifted[4]) == roi_bytes(&shifted[2]) && centered[4] != shifted[4];
            let corrected = s.0 == 16 && s.2 <= 2 && centered[4] == shifted[4];
            assert!(
                old != corrected,
                "mixed or inconclusive orthographic SSR output"
            );
            red += usize::from(old);
            println!(
                "R58_SSR_CASE mode={mode} color={label} classification={} center_pixels={} center_total={} center_wrong={} shift_pixels={} shift_total={} shift_wrong={} exact_long={}",
                if old {
                    "confirmed_guarded_red"
                } else {
                    "no_gap_observed"
                },
                c.0,
                c.1,
                c.2,
                s.0,
                s.1,
                s.2,
                centered[4] == shifted[4]
            );
        }
        // Existing perspective and unknown combined-only input remain separate
        // controls. Preserve all actual full images for later old/new comparison.
        for camera in ["perspective", "legacy"] {
            let a = captures(&mut renderer, &setup, mode, "red", COLORS[0].1, camera, 0);
            rows += STAGES.len();
            if mode == 2 {
                assert!(a.iter().all(|r| *r == a[0]));
            } else if camera == "perspective" {
                assert_eq!(roi_bytes(&a[3]), roi_bytes(&a[2]));
                let s = sensitivity(&a[2], &a[4], 0);
                assert_eq!(s.0, 16, "genuine perspective long sensitivity control");
                assert!(s.2 <= 2);
            }
            println!("R58_SSR_CONTROL mode={mode} camera={camera} complete=true");
        }
    }
    assert_eq!(rows, 108);
    println!("R58_SSR_DONE rows={rows} red={red} full_actual=true");
    assert_eq!(
        red, 0,
        "R58 canonical orthographic SSR parallel camera direction"
    );
}
