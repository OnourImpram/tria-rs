//! Canonical orthographic volumetric froxel ray geometry.
//! Exact same-world view-projection camera pairs, independent axial optical
//! depth and Henyey-Greenstein sensitivity. No temporal reprojection, arbitrary
//! camera projection, physical GPU, browser or performance claim.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Fog, Frame, Material, NodeShadows, PostProcessConfig, Sun, ToneMapMode};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: usize = 128;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const WHITE: [u8; 4] = [255; 4];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy)]
enum Camera {
    Center,
    XShift,
    YShift,
    Perspective,
    Legacy,
    Scaled,
}

#[derive(Clone, Copy)]
enum Style {
    PlusOff,
    PlusZero,
    Plus,
    Minus,
    Isotropic,
    WhiteOff,
    WhiteZero,
    WhiteFog,
    FallbackOff,
    FallbackOn,
    FallbackExplicit,
}

impl Style {
    fn enabled(self) -> bool {
        !matches!(
            self,
            Self::PlusOff | Self::WhiteOff | Self::FallbackOff | Self::FallbackExplicit
        )
    }

    fn density(self) -> f32 {
        if matches!(self, Self::PlusZero | Self::WhiteZero) {
            0.0
        } else {
            0.03
        }
    }

    fn anisotropy(self) -> f32 {
        if matches!(
            self,
            Self::PlusOff | Self::PlusZero | Self::Plus | Self::Minus
        ) {
            0.8
        } else {
            0.0
        }
    }

    fn lit(self) -> bool {
        matches!(
            self,
            Self::FallbackOff | Self::FallbackOn | Self::FallbackExplicit
        )
    }

    fn white(self) -> bool {
        matches!(self, Self::WhiteOff | Self::WhiteZero | Self::WhiteFog)
    }

    fn fog(self) -> Fog {
        match self {
            Self::FallbackOff | Self::FallbackOn => Fog::None,
            Self::FallbackExplicit => Fog::Exp2 {
                color: [0.55, 0.65, 0.78],
                density: 0.03,
            },
            _ => Fog::Exp {
                color: [0.; 3],
                density: 0.,
            },
        }
    }
}

use Camera::{Center, Legacy, Perspective, Scaled, XShift, YShift};
use Style::{
    FallbackExplicit, FallbackOff, FallbackOn, Isotropic, Minus, Plus, PlusOff, PlusZero, WhiteFog,
    WhiteOff, WhiteZero,
};

const CASES: [(&str, Camera, Style); 27] = [
    ("dir-off-center", Center, PlusOff),
    ("dir-off-xshift", XShift, PlusOff),
    ("dir-zero-center", Center, PlusZero),
    ("dir-zero-xshift", XShift, PlusZero),
    ("dir-plus-center", Center, Plus),
    ("dir-plus-xshift", XShift, Plus),
    ("dir-plus-repeat", Center, Plus),
    ("dir-minus-center", Center, Minus),
    ("dir-minus-xshift", XShift, Minus),
    ("iso-center", Center, Isotropic),
    ("iso-xshift", XShift, Isotropic),
    ("white-off-center", Center, WhiteOff),
    ("white-off-yshift", YShift, WhiteOff),
    ("white-zero-center", Center, WhiteZero),
    ("white-zero-yshift", YShift, WhiteZero),
    ("white-center", Center, WhiteFog),
    ("white-yshift", YShift, WhiteFog),
    ("white-repeat", Center, WhiteFog),
    ("perspective-off", Perspective, PlusOff),
    ("perspective-plus", Perspective, Plus),
    ("perspective-repeat", Perspective, Plus),
    ("legacy-off", Legacy, PlusOff),
    ("legacy-plus", Legacy, Plus),
    ("legacy-repeat", Legacy, Plus),
    ("scaled-off", Scaled, PlusOff),
    ("scaled-plus", Scaled, Plus),
    ("scaled-repeat", Scaled, Plus),
];

const FALLBACKS: [(&str, Camera, Style); 4] = [
    ("fallback-off", Center, FallbackOff),
    ("fallback-active", Center, FallbackOn),
    ("fallback-explicit", Center, FallbackExplicit),
    ("fallback-repeat", Center, FallbackOn),
];

fn ortho(x: [f32; 2], y: [f32; 2]) -> Mat4 {
    Mat4::orthographic_rh_zo(x[0], x[1], y[0], y[1], 0.1, 100.).unwrap()
}

fn view(eye: Vec3) -> Mat4 {
    Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap()
}

fn camera(which: Camera) -> Frame {
    let parallel = ortho([-64., 64.], [-4., -2.]);
    let f = match which {
        Center => Frame::new_with_camera(Mat4::IDENTITY, parallel, Vec3::ZERO),
        XShift => {
            let eye = Vec3::new(32., 0., 0.);
            Frame::new_with_camera(view(eye), ortho([-96., 32.], [-4., -2.]), eye)
        }
        YShift => {
            let eye = Vec3::new(0., 8., 0.);
            Frame::new_with_camera(view(eye), ortho([-64., 64.], [-12., -10.]), eye)
        }
        Perspective => Frame::new_with_camera(
            Mat4::IDENTITY,
            Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 0.1, 100.).unwrap(),
            Vec3::ZERO,
        ),
        Legacy => Frame::new(parallel, Vec3::ZERO),
        Scaled => Frame::new_with_camera(
            Mat4::from_scale(Vec3::new(2., 1., 1.)),
            ortho([-128., 128.], [-4., -2.]),
            Vec3::ZERO,
        ),
    };
    if !matches!(which, Perspective) {
        // Exactly the same represented world-to-clip mapping; no tolerance.
        assert_eq!(f.view_projection, parallel);
    }
    assert_eq!(
        f.orthographic_mesh_view_direction(),
        if matches!(which, Center | XShift | YShift) {
            Some(Vec3::Z)
        } else {
            None
        }
    );
    f
}

fn phase(cos_theta: f64, g: f64) -> f64 {
    (1. - g * g) / (4. * std::f64::consts::PI * (1. + g * g - 2. * g * cos_theta).powf(1.5))
}

fn transmittance() -> f64 {
    // Current 24 logarithmic axial slices, near=.1/far=100.
    // The stored value is cumulative at each slice end; texture centers
    // and linear Z sampling imply the independent end-slice interpolation.
    let w = (50_f64 / 0.1).ln() / 1000_f64.ln() * 24. - 0.5;
    assert!((21.0..22.0).contains(&w));
    let t = |end: f64| (-0.03 * (0.1 * 1000_f64.powf(end / 24.) - 0.1)).exp();
    t(22.) * (22. - w) + t(23.) * (w - 21.)
}

fn srgb8(n: f64) -> u8 {
    (255.
        * if n <= 0.003_130_8 {
            12.92 * n
        } else {
            1.055 * n.powf(1. / 2.4) - 0.055
        })
    .round() as u8
}

#[test]
fn orthographic_froxel_parallel_geometry_and_optical_oracle() {
    for cam in [Center, XShift, YShift, Perspective, Legacy, Scaled] {
        camera(cam).validate().unwrap();
    }
    // Correct physical rays throughout the orthographic plate look along
    // -Z; dot with either signed X source is exactly zero, and all genuine
    // world column origins remain below ground even with elevated eye.
    let t = transmittance();
    assert!((0.178..0.179).contains(&t));
    assert_eq!(srgb8(t), 117);
    assert_eq!(srgb8(16. * 0.65 * phase(0., 0.8) * (1. - t)), 96);
    assert_eq!(srgb8(16. * 0.65 * phase(0., 0.) * (1. - t)), 215);
    // Old single-eye radial direction is independently nonparallel. The
    // same-world plate at x=±48 has |cos(theta)|≈.43 at far=100.
    let c = 48_f64 / (48_f64.powi(2) + 3_f64.powi(2) + 99.9_f64.powi(2)).sqrt();
    assert!(c > 0.43 && c < 0.44);
    let low = srgb8(16. * 0.65 * phase(-c, 0.8) * (1. - t));
    let high = srgb8(16. * 0.65 * phase(c, 0.8) * (1. - t));
    assert!(high - low > 60);
}

struct Plate {
    node: NodeId,
    mesh: Arc<MeshData>,
}

impl Plate {
    fn new() -> Self {
        let mut scene = Scene::new();
        let node = scene.add_root(Node::new("R62 exact fog plate")).unwrap();
        // Extends beyond the ortho frustum on every side. The same authored
        // plane is visible through perspective interior probes as well.
        let points = [(-80., -6.), (80., -6.), (80., -1.), (-80., -1.)];
        let uv = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
        let mesh = Arc::new(
            MeshData::from_vertices(
                points
                    .into_iter()
                    .zip(uv)
                    .map(|((x, y), uv)| Vertex {
                        position: Vec3::new(x, y, -50.),
                        normal: Vec3::Z,
                        uv,
                    })
                    .collect(),
                vec![0, 1, 2, 0, 2, 3],
            )
            .unwrap(),
        );
        Self { node, mesh }
    }

    fn frame(&self, which: Camera, style: Style) -> Frame {
        let mut f = camera(which);
        f.clear = [0., 0., 0., 1.];
        f.ambient = [0.; 3];
        f.lights.sun = None;
        f.lights.hemisphere = None;
        f.lights.environment = None;
        f.lights.fog = style.fog();
        f.environment = None;
        f.sun = Sun {
            direction: if matches!(style, Minus) {
                -Vec3::X
            } else {
                Vec3::X
            },
            color: if style.white() || style.lit() {
                [0.; 3]
            } else {
                [16., 0., 0.]
            },
        };
        f.post_process = PostProcessConfig {
            tone_map: ToneMapMode::Linear,
            volumetric_fog_enabled: style.enabled(),
            volumetric_fog_density: style.density(),
            volumetric_fog_anisotropy: style.anisotropy(),
            ..Default::default()
        };
        f.draws.push(
            Draw::new(
                self.node,
                self.mesh.clone(),
                Arc::new(Material {
                    unlit: !style.lit(),
                    base_color: if style.white() {
                        [1.; 4]
                    } else {
                        [0., 0., 0., 1.]
                    },
                    emissive: if style.lit() { [1.; 3] } else { [0.; 3] },
                    double_sided: true,
                    ..Default::default()
                }),
                Mat4::IDENTITY,
            )
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
        );
        f.validate().unwrap();
        // Independent actual geometry witness for the same interior screen
        // probes, not a visible black/clear pixel coincidence.
        for x in [18usize, 110usize] {
            let y = 68usize;
            let nx = (x as f32 + 0.5) / 64. - 1.;
            let ny = 1. - (y as f32 + 0.5) / 64.;
            let ray = if matches!(which, Perspective) {
                Ray::new(Vec3::ZERO, Vec3::new(nx, ny, -1.)).unwrap()
            } else {
                Ray::new(Vec3::new(64. * nx, -3. + ny, 0.), -Vec3::Z).unwrap()
            };
            let hit = f.pick(ray).unwrap();
            assert_eq!(hit.node, self.node);
            assert!((hit.position.z + 50.).abs() < 0.001);
        }
        f
    }
}

fn px(image: &[u8], x: usize, y: usize) -> [u8; 4] {
    let i = (y * SIZE + x) * 4;
    image[i..i + 4].try_into().unwrap()
}
fn image_is(image: &[u8], color: [u8; 4]) -> bool {
    image.as_chunks::<4>().0.iter().all(|p| *p == color)
}
fn probes(image: &[u8]) -> (Vec<[u8; 4]>, Vec<[u8; 4]>) {
    let roi = |x0| {
        (66..70)
            .flat_map(|y| (x0..x0 + 4).map(move |x| px(image, x, y)))
            .collect()
    };
    (roi(16), roi(108))
}
fn red_probe(image: &[u8]) -> (i32, i32) {
    let (l, r) = probes(image);
    assert!(
        l.iter()
            .chain(&r)
            .all(|p| p[1] == 0 && p[2] == 0 && p[3] == 255)
    );
    let sum = |p: &[[u8; 4]]| p.iter().map(|x| i32::from(x[0])).sum::<i32>();
    (sum(&l), sum(&r))
}
fn red_band(image: &[u8], low: u8, high: u8) -> bool {
    let (l, r) = probes(image);
    let first = l[0];
    l.iter().chain(&r).all(|p| {
        *p == first && (low..=high).contains(&p[0]) && p[1] == 0 && p[2] == 0 && p[3] == 255
    })
}
fn gray_band(image: &[u8], low: u8, high: u8) -> bool {
    let (l, r) = probes(image);
    l.iter()
        .chain(&r)
        .all(|p| p[0] == p[1] && p[0] == p[2] && (low..=high).contains(&p[0]) && p[3] == 255)
}
fn raw(name: &str, bytes: &[u8]) {
    if let Some(path) = std::env::var_os("TRIA_R62_FROXEL_RAW") {
        let p = PathBuf::from(path);
        std::fs::create_dir_all(&p).unwrap();
        std::fs::write(p.join(name), bytes).unwrap();
    }
}

fn capture(
    renderer: &mut Renderer,
    p: &Plate,
    mode: usize,
    name: &str,
    cam: Camera,
    style: Style,
) -> Vec<u8> {
    let frame = p.frame(cam, style);
    // Cold history on every draw, including the repeated immutable inputs.
    renderer.invalidate_temporal_history();
    let actual = renderer
        .render_to_rgba(&frame, SIZE as u32, SIZE as u32)
        .unwrap();
    renderer.check_errors().unwrap();
    assert_eq!((actual.width, actual.height), (SIZE as u32, SIZE as u32));
    assert_eq!(
        (
            actual.stats.instances,
            actual.stats.triangles,
            actual.stats.color_draws,
            actual.stats.shadow_draws
        ),
        (1, 2, 1, 0)
    );
    assert_eq!(actual.rgba.len(), SIZE * SIZE * 4);
    assert!(actual.rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
    let names: Vec<_> = renderer.plan().ordered_names().collect();
    let compute = names.iter().position(|n| *n == "froxel_scatter");
    let apply = names.iter().position(|n| *n == "froxel_apply");
    let active = mode != 2 && style.enabled();
    assert_eq!(compute.is_some(), active);
    assert_eq!(apply.is_some(), active);
    assert_eq!(names.contains(&"hiz_pyramid"), active);
    assert!(!names.contains(&"ssr") && !names.contains(&"taa"));
    if active {
        assert!(compute.unwrap() < apply.unwrap());
        assert_eq!(names.iter().filter(|n| **n == "froxel_scatter").count(), 1);
        assert_eq!(names.iter().filter(|n| **n == "froxel_apply").count(), 1);
    }
    raw(&format!("mode{mode}-{name}.rgba"), &actual.rgba);
    println!(
        "R62_FROXEL_ROW mode={mode} case={name} enabled={} density={} aniso={} graph={active} left={:?} right={:?} bytes={} instances=1 triangles=2 draws=1 shadows=0 fence=true cold=true geometry=true",
        style.enabled(),
        style.density(),
        style.anisotropy(),
        px(&actual.rgba, 18, 68),
        px(&actual.rgba, 110, 68),
        actual.rgba.len()
    );
    actual.rgba
}

#[test]
#[ignore = "requires actual software Vulkan adapter"]
fn actual_orthographic_froxel_parallel_directions_and_world_origins() {
    orthographic_froxel_parallel_geometry_and_optical_oracle();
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
        assert_eq!(renderer.adapter_info().driver, "llvmpipe");
        println!(
            "R62_FROXEL_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {:?}",
            renderer.hdr_format(),
            renderer.adapter_info()
        );
        let p = Plate::new();
        let mut images = std::collections::BTreeMap::new();
        for (name, cam, style) in CASES
            .into_iter()
            .chain(FALLBACKS.into_iter().filter(|_| mode == 2))
        {
            assert!(
                images
                    .insert(name, capture(&mut renderer, &p, mode, name, cam, style))
                    .is_none()
            );
            rows += 1;
        }
        let b = |name| images.get(name).unwrap().as_slice();
        for n in [
            "dir-off-center",
            "dir-off-xshift",
            "dir-zero-center",
            "dir-zero-xshift",
            "perspective-off",
            "legacy-off",
            "scaled-off",
        ] {
            assert!(image_is(b(n), BLACK));
        }
        for n in [
            "white-off-center",
            "white-off-yshift",
            "white-zero-center",
            "white-zero-yshift",
        ] {
            assert!(image_is(b(n), WHITE));
        }
        for (a, repeat) in [
            ("dir-plus-center", "dir-plus-repeat"),
            ("white-center", "white-repeat"),
            ("perspective-plus", "perspective-repeat"),
            ("legacy-plus", "legacy-repeat"),
            ("scaled-plus", "scaled-repeat"),
        ] {
            assert_eq!(b(a), b(repeat), "complete cold repeat");
        }
        assert_eq!(
            b("iso-center"),
            b("iso-xshift"),
            "isotropic below-ground exact compensated cameras"
        );
        if mode == 2 {
            for n in [
                "dir-plus-center",
                "dir-plus-xshift",
                "dir-minus-center",
                "dir-minus-xshift",
                "iso-center",
                "perspective-plus",
                "legacy-plus",
                "scaled-plus",
            ] {
                assert!(image_is(b(n), BLACK));
            }
            assert!(image_is(b("white-center"), WHITE) && image_is(b("white-yshift"), WHITE));
            assert_eq!(b("fallback-active"), b("fallback-explicit"));
            assert_eq!(b("fallback-active"), b("fallback-repeat"));
            assert_ne!(
                b("fallback-off"),
                b("fallback-active"),
                "genuine documented Exp2 downlevel positive"
            );
            println!(
                "R62_FROXEL_CONTROL mode={mode} kind=downlevel complete=true fallback_positive=true"
            );
            continue;
        }
        assert!(red_band(b("iso-center"), 212, 218));
        for (name, shift, sign) in [
            ("dir-plus-center", "dir-plus-xshift", 1),
            ("dir-minus-center", "dir-minus-xshift", -1),
        ] {
            let (l, r) = red_probe(b(name));
            let old = sign * (r - l) >= 20 * 16 && b(name) != b(shift);
            let corrected = red_band(b(name), 93, 99) && b(name) == b(shift);
            assert_ne!(old, corrected, "mixed/inconclusive directional fog");
            red += usize::from(old);
            println!(
                "R62_FROXEL_TARGET mode={mode} kind={name} old={old} exact_shift={} left_sum={l} right_sum={r}",
                b(name) == b(shift)
            );
        }
        let (l, r) = red_probe(b("perspective-plus"));
        assert!(
            r - l >= 12 * 16,
            "healthy actual perspective directional sensitivity"
        );
        let (l, r) = red_probe(b("scaled-plus"));
        assert!(
            r - l >= 20 * 16,
            "healthy noncanonical view retains radial behavior"
        );
        if red_band(b("dir-plus-center"), 93, 99) {
            assert_ne!(
                b("scaled-plus"),
                b("dir-plus-center"),
                "noncanonical view is not admitted to corrected parallel path"
            );
        } else {
            assert_eq!(
                b("scaled-plus"),
                b("dir-plus-center"),
                "old same-VP radial baseline exact"
            );
        }
        assert_ne!(
            b("legacy-plus"),
            b("legacy-off"),
            "healthy combined-only finite fog control"
        );
        println!(
            "R62_FROXEL_CONTROL mode={mode} kind=noncanonical complete=true perspective_positive=true legacy_positive=true scaled_positive=true"
        );
        // Physical independent below-ground transmittance for a white
        // plate, with all directional and ambient scattering set to zero.
        let center = b("white-center");
        let shifted = b("white-yshift");
        assert!(gray_band(center, 114, 120));
        let (l, r) = probes(center);
        let (sl, sr) = probes(shifted);
        let old = center != shifted
            && sl.iter().chain(&sr).zip(l.iter().chain(&r)).all(|(a, b)| {
                a[0] == a[1] && a[0] == a[2] && i32::from(a[0]) - i32::from(b[0]) >= 15
            });
        let corrected = gray_band(shifted, 114, 120) && center == shifted;
        assert_ne!(
            old, corrected,
            "mixed/inconclusive world-origin height attenuation"
        );
        red += usize::from(old);
        println!(
            "R62_FROXEL_TARGET mode={mode} kind=height old={old} exact_shift={}",
            center == shifted
        );
        if red_band(b("dir-plus-center"), 93, 99) {
            assert_eq!(
                b("dir-plus-center"),
                b("dir-minus-center"),
                "parallel zero phase cosine for either X source"
            );
        }
    }
    assert_eq!(rows, 85);
    println!("R62_FROXEL_DONE rows={rows} red={red} full_actual=true");
    assert_eq!(
        red, 0,
        "R62 canonical orthographic froxel direction and origin gap"
    );
}
