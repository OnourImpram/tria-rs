//! Independent smooth screen-refraction absorption charts and unchanged legacy witnesses.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, IblData, Material, PostProcessConfig, ScreenRefractionFallback,
    ScreenRefractionSettings, ScreenRefractionStatus, ShadingModel, SoftwareFramebuffer, Sun,
    ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const SENTINEL: ([u8; 4], u32) = ([37, 19, 71, 43], 0x7fc0_2345);
const WHITE: [f32; 3] = [1.; 3];
const BLACK: [f32; 3] = [0.; 3];
const MEDIA: [f32; 3] = [0.25, 0.5, 1.];
const STRIPES_MEDIA: [f32; 3] = [0.25, 0.5, 0.125];

#[derive(Clone, Copy)]
pub struct Medium {
    pub length: f32,
    pub color: [f32; 3],
    pub distance: f32,
}

pub const DEFAULT_MEDIUM: Medium = Medium {
    length: 1.,
    color: MEDIA,
    distance: 1.,
};

#[derive(Clone, Copy)]
pub struct Chart {
    pub name: &'static str,
    pub medium: Medium,
    pub source: [f32; 3],
    pub tint: [f32; 3],
    pub transmission: f32,
    pub ior: f32,
    pub specular: f32,
    pub ambient: [f32; 3],
    pub emission: [f32; 3],
    pub perspective: bool,
    pub physical: bool,
    pub scaled: bool,
    pub baked: bool,
}

const CHART: Chart = Chart {
    name: "unit",
    medium: DEFAULT_MEDIUM,
    source: WHITE,
    tint: WHITE,
    transmission: 1.,
    ior: 1.,
    specular: 0.,
    ambient: BLACK,
    emission: BLACK,
    perspective: false,
    physical: false,
    scaled: false,
    baked: true,
};

pub const CHARTS: [Chart; 23] = [
    CHART,
    Chart {
        name: "half",
        medium: Medium {
            length: 0.5,
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "double",
        medium: Medium {
            length: 2.,
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "quadruple",
        medium: Medium {
            length: 4.,
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "ratio-half",
        medium: Medium {
            length: 0.5,
            distance: 0.5,
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "ratio-double",
        medium: Medium {
            length: 2.,
            distance: 2.,
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "zero-path-black",
        medium: Medium {
            length: 0.,
            color: BLACK,
            distance: 1.,
        },
        ..CHART
    },
    Chart {
        name: "negative-zero-path",
        medium: Medium {
            length: -0.,
            color: BLACK,
            distance: 1.,
        },
        ..CHART
    },
    Chart {
        name: "infinite-distance-black",
        medium: Medium {
            distance: f32::INFINITY,
            color: BLACK,
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "white-medium",
        medium: Medium {
            color: WHITE,
            length: f32::MAX,
            distance: f32::from_bits(1),
        },
        ..CHART
    },
    Chart {
        name: "black-medium",
        medium: Medium {
            color: BLACK,
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "zero-channel",
        medium: Medium {
            color: [0., 0.5, 1.],
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "subnormal-distance",
        medium: Medium {
            distance: f32::from_bits(1),
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "extreme-ratio",
        medium: Medium {
            length: f32::MAX,
            distance: f32::from_bits(1),
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "subnormal-ratio",
        medium: Medium {
            length: f32::from_bits(1),
            distance: f32::MAX,
            color: [0., 0.5, 1.],
        },
        ..CHART
    },
    Chart {
        name: "negative-zero-channel",
        medium: Medium {
            color: [-0., 0.5, 1.],
            ..DEFAULT_MEDIUM
        },
        ..CHART
    },
    Chart {
        name: "partial-tint",
        source: [0.5, 0.75, 1.],
        tint: [1., 0.5, 0.25],
        transmission: 0.5,
        ..CHART
    },
    Chart {
        name: "partial-ambient",
        source: [0.5, 0.75, 1.],
        tint: [1., 0.5, 0.25],
        transmission: 0.5,
        ambient: [0.125; 3],
        baked: false,
        ..CHART
    },
    Chart {
        name: "fresnel",
        ior: 1.5,
        specular: 1.,
        ..CHART
    },
    Chart {
        name: "emission",
        medium: Medium {
            color: BLACK,
            ..DEFAULT_MEDIUM
        },
        emission: [0.125, 0.0625, 0.],
        ..CHART
    },
    Chart {
        name: "perspective",
        perspective: true,
        ..CHART
    },
    Chart {
        name: "physical",
        physical: true,
        ..CHART
    },
    Chart {
        name: "scaled-model",
        scaled: true,
        ..CHART
    },
];

pub type Apply = fn(&mut SoftwareFramebuffer, &Frame, Medium, usize) -> ScreenRefractionStatus;

fn rgba(c: [f32; 3]) -> [f32; 4] {
    [c[0], c[1], c[2], 1.]
}

fn sheet(x: [f32; 2], y: [f32; 2], z: f32, tilt: f32) -> MeshData {
    let n = Vec3::new(tilt, 0., 1.).try_normalize().unwrap();
    let corners = [[x[0], y[0]], [x[1], y[0]], [x[1], y[1]], [x[0], y[1]]];
    MeshData::from_vertices(
        corners
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, z - tilt * x),
                normal: n,
                uv: [0.; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap()
}

fn draw_model(frame: &mut Frame, mesh: MeshData, material: Material, model: Mat4) {
    let node = Scene::new()
        .add_root(Node::new("R90 synthetic optical witness"))
        .unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), model).unwrap());
}

fn draw(frame: &mut Frame, mesh: MeshData, material: Material) {
    draw_model(frame, mesh, material, Mat4::IDENTITY);
}

fn flat(c: [f32; 3]) -> Material {
    Material {
        base_color: rgba(c),
        unlit: true,
        ..Default::default()
    }
}

fn glass() -> Material {
    Material {
        base_color: [1.; 4],
        metallic: 0.,
        roughness: 0.045,
        ior: 1.,
        transmission: 1.,
        specular: 0.,
        shading_model: ShadingModel::Standard,
        ..Default::default()
    }
}

fn base(perspective: bool) -> Frame {
    let eye = Vec3::Z * 4.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = if perspective {
        Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 3., 9.).unwrap()
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 2., 10.).unwrap()
    };
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = BLACK;
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn chart(c: Chart) -> (Frame, Frame) {
    let mut frame = base(c.perspective);
    frame.ambient = c.ambient;
    let extent = if c.perspective { 8. } else { 1. };
    draw(
        &mut frame,
        sheet([-extent, extent], [-extent, extent], -2., 0.),
        flat(c.source),
    );
    let background = frame.clone();
    let m = Material {
        base_color: rgba(c.tint),
        transmission: c.transmission,
        ior: c.ior,
        specular: c.specular,
        emissive: c.emission,
        shading_model: if c.physical {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        ..glass()
    };
    let (extent, model) = if c.scaled {
        (0.25, Mat4::from_scale(Vec3::new(2., 2., 3.)))
    } else {
        (if c.perspective { 2. } else { 0.5 }, Mat4::IDENTITY)
    };
    draw_model(
        &mut frame,
        sheet([-extent, extent], [-extent, extent], 0., 0.),
        m,
        model,
    );
    (frame, background)
}

// An independent widened Beer-Lambert oracle. In particular, zero channel at
// zero travel and +infinite mean free path are explicitly neutral, not log(0)*0.
fn absorption(m: Medium) -> [f64; 3] {
    if m.length == 0. || m.distance == f32::INFINITY {
        return [1.; 3];
    }
    let r = f64::from(m.length) / f64::from(m.distance);
    m.color
        .map(|c| if c == 0. { 0. } else { f64::from(c).powf(r) })
}

fn code(x: f64) -> u8 {
    let p = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    };
    (p.clamp(0., 1.) * 255.).round() as u8
}

fn encoded(c: [f64; 3]) -> [u8; 4] {
    let [r, g, b] = c.map(code);
    [r, g, b, 255]
}

fn chart_pixels(c: Chart, absorb: bool) -> ([u8; 4], [u8; 4]) {
    let a = if absorb {
        absorption(c.medium)
    } else {
        [1.; 3]
    };
    // Only normal-incidence nonzero Fresnel is used; perspective charts hold
    // F0 and F90 exactly zero. No lighting except explicitly modeled ambient/emission.
    let ior = f64::from(c.ior);
    let f = ((ior - 1.) / (ior + 1.)).powi(2) * f64::from(c.specular);
    let t = f64::from(c.transmission);
    let inside = std::array::from_fn(|k| {
        f64::from(c.emission[k])
            + f64::from(c.ambient[k]) * f64::from(c.tint[k]) * (1. - t)
            + f64::from(c.source[k]) * f64::from(c.tint[k]) * t * (1. - f) * a[k]
    });
    (encoded(c.source.map(f64::from)), encoded(inside))
}

pub fn applied(size: [u32; 2]) -> ScreenRefractionStatus {
    ScreenRefractionStatus::Applied {
        snapshot_bytes: size[0] as usize * size[1] as usize * 20,
    }
}

pub fn old_apply(
    target: &mut SoftwareFramebuffer,
    frame: &Frame,
    m: Medium,
    worker: usize,
) -> ScreenRefractionStatus {
    target
        .render_with_screen_refraction(
            frame,
            ScreenRefractionSettings {
                ray_length: m.length,
            },
            worker,
        )
        .unwrap()
}

pub fn ordinary(f: &Frame, size: [u32; 2], w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    t.render_with_workers(f, w).unwrap();
    t
}

fn capture(
    f: &Frame,
    size: [u32; 2],
    m: Medium,
    w: usize,
    apply: Apply,
    wanted: ScreenRefractionStatus,
) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    assert_eq!(apply(&mut t, f, m, w), wanted);
    t
}

pub fn exact_depth(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!((a.width(), a.height()), (b.width(), b.height()));
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(x, y)| x.to_bits() == y.to_bits())
    );
}

pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    exact_depth(a, b);
}

pub fn sentinel() -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.clear(SENTINEL.0, f32::from_bits(SENTINEL.1));
    t
}

pub fn unchanged(t: &SoftwareFramebuffer) {
    assert!(t.pixels().iter().all(|c| *c == SENTINEL.0));
    assert!(t.depth().iter().all(|z| z.to_bits() == SENTINEL.1));
}

pub fn record(label: &str, worker: usize, target: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R90_SCREEN_ABSORPTION_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = target
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{label}-w{worker}.rgba")), target.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{label}-w{worker}.depth")), depth).unwrap();
    }
}

fn chart_reference(c: Chart, target: &SoftwareFramebuffer, absorb: bool) {
    let (outer, inner) = chart_pixels(c, absorb);
    for y in 0..64 {
        for x in 0..64 {
            let i = y * 64 + x;
            assert_eq!(
                target.pixels()[i],
                if (16..48).contains(&x) && (16..48).contains(&y) {
                    inner
                } else {
                    outer
                },
                "{} color ({x},{y})",
                c.name
            );
            let d = target.depth()[i];
            if c.perspective {
                assert!(
                    (f64::from(d) - 0.75).abs() < 2e-7,
                    "{} depth ({x},{y})",
                    c.name
                );
            } else {
                assert_eq!(d.to_bits(), 0.5_f32.to_bits(), "{} depth ({x},{y})", c.name);
            }
        }
    }
}

fn baked(c: Chart, frame: &Frame, worker: usize) -> SoftwareFramebuffer {
    // This reference uses the existing authored surface tint, not the new
    // absorption API. Ambient is separately tested analytically and excluded.
    assert_eq!(c.ambient, BLACK);
    let mut f = frame.clone();
    let m = Arc::make_mut(&mut f.draws.last_mut().unwrap().material);
    for (k, a) in absorption(c.medium).into_iter().enumerate() {
        m.base_color[k] = (f64::from(c.tint[k]) * a) as f32;
    }
    capture(&f, SIZE, c.medium, worker, old_apply, applied(SIZE))
}

fn run_charts(apply: Apply, mapped: bool, worker: usize, role: &str) {
    let mut changed = 0;
    for c in CHARTS {
        let (f, bg) = chart(c);
        assert!(f.validate().is_ok());
        let t = capture(&f, SIZE, c.medium, worker, apply, applied(SIZE));
        let label = format!("{role}-{}", c.name);
        record(&label, worker, &t);
        chart_reference(c, &t, mapped);
        exact_depth(&t, &ordinary(&bg, SIZE, worker));
        let different = chart_pixels(c, false) != chart_pixels(c, true);
        changed += usize::from(different);
        if c.baked {
            let reference = baked(c, &f, worker);
            if !mapped {
                record(&format!("legacy-baked-{}", c.name), worker, &reference);
            }
            chart_reference(c, &reference, true);
            exact_depth(&reference, &t);
            assert_eq!(
                reference.pixels() == t.pixels(),
                mapped || !different,
                "independent authored tint reference {}",
                c.name
            );
        }
        println!(
            "R90_ABSORPTION role={role} case={} workers={worker} changed={different} complete=exact",
            c.name
        );
    }
    assert_eq!(changed, 19);
}

// Existing color contribution is captured before the absorption filter. This
// scene's source is black; any dimming of reflection is independently wrong.
fn run_reflections(apply: Apply, mapped: bool, worker: usize, role: &str) {
    for name in ["direct", "ibl"] {
        let mut f = base(false);
        draw(&mut f, sheet([-1., 1.], [-1., 1.], -2., 0.), flat(BLACK));
        let mut m = glass();
        m.ior = 1.5;
        m.specular = 1.;
        m.base_color = [0., 0., 0., 1.];
        m.transmission = 0.;
        if name == "ibl" {
            f.environment = Some(IblData::procedural_studio(1.));
        } else {
            f.sun = Sun {
                direction: Vec3::new(0.03, 0., 1.),
                color: [1.; 3],
            };
            f.lights.sun = Some(f.sun);
        }
        draw(&mut f, sheet([-0.5, 0.5], [-0.5, 0.5], 0., 0.), m);
        let opaque = ordinary(&f, SIZE, worker);
        Arc::make_mut(&mut f.draws.last_mut().unwrap().material).transmission = 1.;
        let t = capture(
            &f,
            SIZE,
            Medium {
                color: BLACK,
                ..DEFAULT_MEDIUM
            },
            worker,
            apply,
            applied(SIZE),
        );
        record(&format!("{role}-reflection-{name}"), worker, &t);
        if !mapped {
            record(
                &format!("legacy-reflection-reference-{name}"),
                worker,
                &opaque,
            );
        }
        assert_eq!(opaque.pixels(), t.pixels(), "{name} reflection remains");
        assert_ne!(t.pixels()[32 * 64 + 32], [0, 0, 0, 255]);
        let mut bg = f.clone();
        let _ = bg.draws.pop();
        exact_depth(&t, &ordinary(&bg, SIZE, worker));
        println!(
            "R90_ABSORPTION role={role} case=reflection-{name} workers={worker} reflection=exact"
        );
    }
}

#[derive(Clone, Copy)]
struct Stripe {
    name: &'static str,
    perspective: bool,
    swap: bool,
    blocked: bool,
    occluded: bool,
    ior: f32,
    length: f32,
    distance: f32,
    center: [u8; 4],
}
const STRIPE: Stripe = Stripe {
    name: "ortho",
    perspective: false,
    swap: false,
    blocked: false,
    occluded: false,
    ior: 1.5,
    length: 1.,
    distance: 1.,
    center: [255, 0, 0, 255],
};
const STRIPES: [Stripe; 9] = [
    STRIPE,
    Stripe {
        name: "ortho-swap",
        swap: true,
        center: [0, 0, 255, 255],
        ..STRIPE
    },
    Stripe {
        name: "perspective",
        perspective: true,
        ..STRIPE
    },
    Stripe {
        name: "perspective-swap",
        perspective: true,
        swap: true,
        center: [0, 0, 255, 255],
        ..STRIPE
    },
    Stripe {
        name: "blocked",
        blocked: true,
        center: [0, 0, 255, 255],
        ..STRIPE
    },
    Stripe {
        name: "offscreen",
        length: f32::MAX,
        distance: f32::MAX,
        center: [0, 0, 255, 255],
        ..STRIPE
    },
    Stripe {
        name: "foreground",
        occluded: true,
        center: [0, 255, 0, 255],
        ..STRIPE
    },
    Stripe {
        name: "zero-path",
        length: 0.,
        center: [0, 0, 255, 255],
        ..STRIPE
    },
    Stripe {
        name: "straight-ior1",
        ior: 1.,
        center: [0, 0, 255, 255],
        ..STRIPE
    },
];

fn stripe_frame(c: Stripe) -> (Frame, Frame) {
    // A separate 65x65 odd-centered chart; center ray follows the independent
    // tilted-plane R54 geometry, with anchored red/blue source stripe split.
    let mut f = base(c.perspective);
    // Use a near plane that includes the nearest tilted surface and blockers.
    let projection = if c.perspective {
        Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 0.1, 20.).unwrap()
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 0.1, 20.).unwrap()
    };
    f = Frame::new_with_camera(f.view, projection, f.eye);
    f.clear = [0., 0., 0., 1.];
    f.ambient = BLACK;
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let boundary = if c.perspective { -0.18 } else { -0.1 };
    let (red, blue) = ([1., 0., 0.], [0., 0., 1.]);
    let (left, right) = if c.swap { (blue, red) } else { (red, blue) };
    draw(
        &mut f,
        sheet([-10., boundary], [-10., 10.], -2., 0.),
        flat(left),
    );
    draw(
        &mut f,
        sheet([boundary, 10.], [-10., 10.], -2., 0.),
        flat(right),
    );
    if c.blocked {
        draw(
            &mut f,
            sheet([-0.28, -0.18], [-0.12, 0.12], 1., 0.),
            flat([0., 1., 0.]),
        );
    }
    if c.occluded {
        draw(
            &mut f,
            sheet([-0.06, 0.06], [-0.06, 0.06], 1., 0.),
            flat([0., 1., 0.]),
        );
    }
    let bg = f.clone();
    draw(
        &mut f,
        sheet([-0.65, 0.65], [-0.65, 0.65], 0., 0.75),
        Material {
            ior: c.ior,
            ..glass()
        },
    );
    (f, bg)
}

fn run_stripes(apply: Apply, mapped: bool, worker: usize, role: &str) {
    let size = [65, 65];
    let eta = 2.0_f64 / 3.;
    let term = eta * 0.8 - (1. - eta * eta * (1. - 0.8_f64.powi(2))).sqrt();
    let x = 0.6 * term;
    let z = 0.8 * term - eta;
    assert_eq!(((1. + x) * 32.5).floor() as usize, 25);
    assert_eq!(((1. + x / (4. - z)) * 32.5).floor() as usize, 30);
    for c in STRIPES {
        let (f, background) = stripe_frame(c);
        let medium = Medium {
            length: c.length,
            color: STRIPES_MEDIA,
            distance: c.distance,
        };
        let t = capture(&f, size, medium, worker, apply, applied(size));
        record(&format!("{role}-stripe-{}", c.name), worker, &t);
        let old = if mapped {
            capture(&f, size, medium, worker, old_apply, applied(size))
        } else {
            t.clone()
        };
        let b = ordinary(&background, size, worker);
        let mut mask_frame = f.clone();
        mask_frame.draws.last_mut().unwrap().material = Arc::new(flat([1., 0., 1.]));
        let mask = ordinary(&mask_frame, size, worker);
        if !mapped {
            record(&format!("legacy-stripe-background-{}", c.name), worker, &b);
            record(&format!("legacy-stripe-mask-{}", c.name), worker, &mask);
        }
        exact_depth(&t, &old);
        exact_depth(&t, &b);
        let center = 32 * 65 + 32;
        assert_eq!(
            old.pixels()[center],
            c.center,
            "independent projected center source {}",
            c.name
        );
        let a = absorption(medium);
        let mut glass_pixels = 0;
        for (i, p) in old.pixels().iter().enumerate() {
            let through = mask.pixels()[i] == [255, 0, 255, 255];
            if through {
                glass_pixels += 1;
                assert!(matches!(
                    *p,
                    [255, 0, 0, 255] | [0, 0, 255, 255] | [0, 255, 0, 255]
                ));
                if mapped {
                    let wanted = encoded(std::array::from_fn(|k| (f64::from(p[k]) / 255.) * a[k]));
                    assert_eq!(t.pixels()[i], wanted, "{} optical pixel {i}", c.name);
                }
            } else {
                assert_eq!(*p, b.pixels()[i], "outside source {}", c.name);
                assert_eq!(t.pixels()[i], b.pixels()[i], "outside unchanged {}", c.name);
            }
        }
        assert!(glass_pixels > 0 && glass_pixels < 65 * 65);
        assert_eq!(mask.pixels()[center] == [255, 0, 255, 255], !c.occluded);
        println!(
            "R90_ABSORPTION role={role} case=stripe-{} workers={worker} source={:?} complete=exact",
            c.name, c.center
        );
    }
}

fn run_fallbacks(apply: Apply, worker: usize, role: &str) {
    use ScreenRefractionFallback as F;
    use ScreenRefractionStatus as S;
    let (f, bg) = chart(CHART);
    let mut hidden = f.clone();
    hidden.draws.last_mut().unwrap().layer_mask = 0;
    let mut camera = f.clone();
    camera.view = Mat4::IDENTITY;
    camera.projection = Mat4::IDENTITY;
    camera.unjittered_projection = Mat4::IDENTITY;
    let mut jitter = f.clone();
    jitter.apply_subpixel_jitter([0.01, 0.]).unwrap();
    let mut reinhard = f.clone();
    reinhard.post_process = PostProcessConfig::default();
    let mut fxaa = f.clone();
    fxaa.post_process.fxaa_enabled = true;
    let mut clear = f.clone();
    clear.clear[3] = 0.5;
    let mut selected = f.clone();
    selected.draws.last_mut().unwrap().selected = true;
    type Edit = (&'static str, fn(&mut Material));
    let edits: [Edit; 6] = [
        ("rough", |m| m.roughness = 0.5),
        ("metal", |m| m.metallic = 1.),
        ("double", |m| m.double_sided = true),
        ("blend", |m| m.blend = true),
        ("mask", |m| m.alpha_cutoff = Some(0.)),
        ("legacy-ior", |m| m.ior = 0.),
    ];
    let mut cases = vec![
        ("no-target", bg, S::NoOpticalDraw),
        ("hidden-target", hidden, S::NoOpticalDraw),
        ("camera", camera, S::LegacyFallback(F::UnsupportedCamera)),
        ("jitter", jitter, S::LegacyFallback(F::UnsupportedCamera)),
        ("reinhard", reinhard, S::LegacyFallback(F::UnsupportedPost)),
        ("fxaa", fxaa, S::LegacyFallback(F::UnsupportedPost)),
        ("clear", clear, S::LegacyFallback(F::UnsupportedPost)),
        ("selected", selected, S::LegacyFallback(F::UnsupportedPost)),
    ];
    for (name, edit) in edits {
        let mut bad = f.clone();
        edit(Arc::make_mut(&mut bad.draws.last_mut().unwrap().material));
        cases.push((name, bad, S::LegacyFallback(F::UnsupportedMaterial)));
    }
    let mut two = f.clone();
    let other = two.draws.last().unwrap().clone();
    two.draws.push(other);
    let mut unsorted = f.clone();
    unsorted.draws.swap(0, 1);
    let mut mixed = f.clone();
    draw(
        &mut mixed,
        sheet([-0.25, 0.25], [-0.25, 0.25], -1., 0.),
        Material {
            blend: true,
            base_color: [1., 1., 0., 0.4],
            unlit: true,
            ..Default::default()
        },
    );
    cases.extend([
        ("two", two, S::LegacyFallback(F::UnsupportedScene)),
        ("unsorted", unsorted, S::LegacyFallback(F::UnsupportedScene)),
        ("mixed", mixed, S::LegacyFallback(F::UnsupportedScene)),
    ]);
    assert_eq!(cases.len(), 17);
    for (name, f, expected) in cases {
        assert!(f.validate().is_ok(), "ordinary frame valid {name}");
        let t = capture(&f, SIZE, DEFAULT_MEDIUM, worker, apply, expected);
        record(&format!("{role}-fallback-{name}"), worker, &t);
        exact(&t, &ordinary(&f, SIZE, worker));
        println!(
            "R90_ABSORPTION role={role} case=fallback-{name} workers={worker} status={expected:?} complete=exact"
        );
    }
}

fn run_reuse(apply: Apply, mapped: bool, worker: usize, role: &str) {
    let mut target = sentinel();
    let rows = [
        Chart {
            name: "red",
            source: [1., 0., 0.],
            ..CHART
        },
        Chart {
            name: "blue",
            source: [0., 0., 1.],
            medium: Medium {
                color: [0.25, 0.5, 0.125],
                ..DEFAULT_MEDIUM
            },
            ..CHART
        },
        Chart {
            name: "red-again",
            source: [1., 0., 0.],
            ..CHART
        },
    ];
    for c in rows {
        let (f, bg) = chart(c);
        assert_eq!(apply(&mut target, &f, c.medium, worker), applied(SIZE));
        record(&format!("{role}-reuse-{}", c.name), worker, &target);
        chart_reference(c, &target, mapped);
        exact_depth(&target, &ordinary(&bg, SIZE, worker));
        println!(
            "R90_ABSORPTION role={role} case=reuse-{} workers={worker} complete=exact",
            c.name
        );
    }
    let (f, _) = chart(CHART);
    target.render_with_workers(&f, worker).unwrap();
    exact(&target, &ordinary(&f, SIZE, worker));
    record(&format!("{role}-reuse-ordinary"), worker, &target);
    println!("R90_ABSORPTION role={role} case=reuse-ordinary workers={worker} complete=exact");
}

pub fn valid_frame() -> Frame {
    chart(CHART).0
}

pub fn run(apply: Apply, mapped: bool, worker: usize) {
    let role = if mapped { "desired" } else { "legacy" };
    run_charts(apply, mapped, worker, role);
    run_reflections(apply, mapped, worker, role);
    run_stripes(apply, mapped, worker, role);
    run_fallbacks(apply, worker, role);
    run_reuse(apply, mapped, worker, role);
}
