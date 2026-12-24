//! R35 test-only CPU billboard coverage. A textured world-space quad must
//! composite only pixel centers inside its actual projected rectangle.
//! Independent explicit RGBA reference and ordinary unlit triangle controls;
//! no CPU/GPU edge-parity or particle projection redesign claim.
use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, Draw, Frame, Material, ParticleBatch, ParticleInstance, SoftwareFramebuffer,
    Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const QUADRANTS: [[u8; 4]; 4] = [
    [255, 0, 0, 255],
    [0, 255, 0, 255],
    [0, 0, 255, 255],
    [255, 255, 0, 255],
];

#[derive(Clone, Copy, Debug)]
enum Blend {
    Alpha,
    Additive,
}

const BLENDS: [Blend; 2] = [Blend::Alpha, Blend::Additive];

#[derive(Clone, Copy)]
enum Camera {
    Identity,
    Perspective,
    Orthographic,
}

impl Camera {
    fn frame(self) -> Frame {
        let mut frame = match self {
            Self::Identity => Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0),
            Self::Perspective => {
                let mut projection = Mat4::perspective_rh_zo(
                    core::f32::consts::FRAC_PI_2,
                    1.0,
                    0.5,
                    8.0,
                )
                .unwrap();
                // Powers-of-two authored footprint and exact W=2.
                projection.elements[0] = 1.0;
                projection.elements[5] = 1.0;
                Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO)
            }
            Self::Orthographic => Frame::new_with_camera(
                Mat4::IDENTITY,
                Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap(),
                Vec3::ZERO,
            ),
        };
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        frame.post_process.tone_map = ToneMapMode::Linear;
        frame
    }

    fn world(self, screen: [f32; 2], depth: f32) -> Vec3 {
        let [x, y] = screen;
        let x = x * (2.0 / SIZE as f32) - 1.0;
        let y = 1.0 - y * (2.0 / SIZE as f32);
        match self {
            Self::Identity => Vec3::new(x, y, depth),
            Self::Perspective => Vec3::new(x * 2.0, y * 2.0, -2.0),
            Self::Orthographic => Vec3::new(x, y, -depth * 4.0),
        }
    }

    fn radius(self, pixels: f32) -> f32 {
        let w = if matches!(self, Self::Perspective) {
            2.0
        } else {
            1.0
        };
        pixels * (2.0 / SIZE as f32) * w
    }
}

#[derive(Clone, Copy, Debug)]
enum Sprite {
    Solid,
    Quadrants(AddressMode),
}

impl Sprite {
    fn texture(self) -> Arc<Texture> {
        let texture = match self {
            Self::Solid => Texture::new(1, 1, vec![255; 4]).unwrap(),
            Self::Quadrants(mode) => Texture::new(2, 2, QUADRANTS.into_iter().flatten().collect())
                .unwrap()
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(mode, mode),
        };
        Arc::new(texture)
    }

    fn color(self, alpha: f32) -> [f32; 4] {
        match self {
            Self::Solid => [1.0, 0.0, 0.0, alpha],
            Self::Quadrants(_) => [1.0, 1.0, 1.0, alpha],
        }
    }
}

#[derive(Clone, Copy, Debug)]
enum Blocker {
    None,
    Front,
    Equal,
    Behind,
}

impl Blocker {
    fn depth(self) -> Option<f32> {
        match self {
            Self::None => None,
            Self::Front => Some(0.25),
            Self::Equal => Some(0.5),
            Self::Behind => Some(0.75),
        }
    }

    fn color(self) -> [u8; 4] {
        if self.depth().is_some() {
            BLUE
        } else {
            BLACK
        }
    }
}

// Explicit hand-derived pixel bounds [left, top, right-exclusive,
// bottom-exclusive]. Neither these expected bounds nor the independently
// predicted old candidate bounds are derived by calling the particle code.
struct Case {
    name: &'static str,
    camera: Camera,
    center: [f32; 2],
    half: f32,
    expected: [u32; 4],
    legacy: [u32; 4],
}

const INTEGER: Case = Case {
    name: "integer",
    camera: Camera::Identity,
    center: [32.0, 32.0],
    half: 2.0,
    expected: [30, 30, 34, 34],
    legacy: [30, 30, 34, 34],
};
const QUARTER: Case = Case {
    name: "quarter",
    camera: Camera::Identity,
    center: [32.25, 32.25],
    half: 2.0,
    expected: [30, 30, 34, 34],
    legacy: [30, 30, 35, 35],
};

const CASES: [Case; 10] = [
    INTEGER,
    QUARTER,
    Case {
        name: "opposite_quarter",
        camera: Camera::Identity,
        center: [32.75, 32.75],
        half: 2.0,
        expected: [31, 31, 35, 35],
        legacy: [30, 30, 35, 35],
    },
    Case {
        // Top/left inclusive, right/bottom exclusive at exact centers.
        name: "half_edge",
        camera: Camera::Identity,
        center: [32.5, 32.5],
        half: 2.0,
        expected: [30, 30, 34, 34],
        legacy: [30, 30, 35, 35],
    },
    Case {
        name: "left_clipped",
        camera: Camera::Identity,
        center: [0.25, 32.25],
        half: 2.0,
        expected: [0, 30, 2, 34],
        legacy: [0, 30, 3, 35],
    },
    Case {
        name: "right_clipped",
        camera: Camera::Identity,
        center: [63.75, 32.75],
        half: 2.0,
        expected: [62, 31, 64, 35],
        legacy: [61, 30, 64, 35],
    },
    Case {
        name: "larger",
        camera: Camera::Identity,
        center: [32.25, 32.25],
        half: 8.0,
        expected: [24, 24, 40, 40],
        legacy: [24, 24, 41, 41],
    },
    Case {
        name: "perspective_integer",
        camera: Camera::Perspective,
        ..INTEGER
    },
    Case {
        name: "perspective_quarter",
        camera: Camera::Perspective,
        ..QUARTER
    },
    Case {
        name: "orthographic_quarter",
        camera: Camera::Orthographic,
        ..QUARTER
    },
];

fn covers([left, top, right, bottom]: [u32; 4], x: u32, y: u32) -> bool {
    (left..right).contains(&x) && (top..bottom).contains(&y)
}

fn area([left, top, right, bottom]: [u32; 4]) -> usize {
    ((right - left) * (bottom - top)) as usize
}

fn add_quad(
    frame: &mut Frame,
    scene: &mut Scene,
    camera: Camera,
    center: [f32; 2],
    half: f32,
    depth: f32,
    material: Material,
) {
    let width = camera.radius(half) * 2.0;
    let mesh = MeshData::plane(width, width).unwrap();
    let node = scene.add_root(Node::new("independent quad")).unwrap();
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(material),
            Mat4::from_translation(camera.world(center, depth)),
        )
        .unwrap(),
    );
}

fn base(case: &Case, blocker: Blocker) -> (Frame, Scene) {
    let mut frame = case.camera.frame();
    let mut scene = Scene::new();
    if let Some(depth) = blocker.depth() {
        assert!(matches!(case.camera, Camera::Identity));
        add_quad(
            &mut frame,
            &mut scene,
            case.camera,
            [32.0, 32.0],
            32.0,
            depth,
            Material {
                unlit: true,
                base_color: [0.0, 0.0, 1.0, 1.0],
                double_sided: true,
                ..Default::default()
            },
        );
    }
    frame.sort();
    (frame, scene)
}

fn particle(
    frame: &mut Frame,
    case: &Case,
    blend: Blend,
    texture: Option<Arc<Texture>>,
    color: [f32; 4],
    copies: usize,
    half: f32,
) {
    let [x, y, z] = case.camera.world(case.center, 0.5).to_array();
    frame.particle_batches.push(ParticleBatch {
        instances: vec![
            ParticleInstance {
                position_size: [x, y, z, case.camera.radius(half)],
                color,
            };
            copies
        ]
        .into(),
        additive: matches!(blend, Blend::Additive),
        texture,
    });
}

fn image(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    out.render_with_workers(frame, workers).unwrap();
    out
}

fn worker_guard(frame: &Frame, actual: &SoftwareFramebuffer) {
    let other = image(frame, 4);
    assert_eq!(other.pixels(), actual.pixels(), "worker color");
    assert_eq!(other.depth(), actual.depth(), "worker depth");
}

fn solid_color(
    blend: Blend,
    alpha: f32,
    copies: usize,
    blocker: Blocker,
) -> ([f32; 4], [u8; 4]) {
    // Analytic linear blend results and independently fixed sRGB code values.
    let (linear, code) = match (blend, alpha, copies) {
        (_, 0.0, 1) => (0.0, 0),
        (_, 0.5, 1) => (0.5, 188),
        (Blend::Alpha, 0.5, 2) => (0.75, 225),
        (Blend::Additive, 0.5, 2) | (_, 1.0, 1) => (1.0, 255),
        _ => unreachable!(),
    };
    let blue = matches!(blend, Blend::Additive) && blocker.depth().is_some();
    (
        [linear, 0.0, if blue { 1.0 } else { 0.0 }, 1.0],
        [code, 0, if blue { 255 } else { 0 }, 255],
    )
}

fn quad_material(color: [f32; 4]) -> Material {
    Material {
        unlit: true,
        base_color: color,
        blend: true,
        double_sided: true,
        ..Default::default()
    }
}

fn reference(
    case: &Case,
    blend: Blend,
    sprite: Sprite,
    alpha: f32,
    copies: usize,
    blocker: Blocker,
) -> SoftwareFramebuffer {
    let (mut frame, mut scene) = base(case, blocker);
    if alpha > 0.0 {
        match sprite {
            Sprite::Solid => {
                add_quad(
                    &mut frame,
                    &mut scene,
                    case.camera,
                    case.center,
                    case.half,
                    0.5,
                    quad_material(solid_color(blend, alpha, copies, blocker).0),
                );
            }
            Sprite::Quadrants(_) => {
                // Four independent colored triangle quads, NOT a texture
                // or billboard. The 2x2 nearest texel oracle has four
                // nonblack primary-color quadrants with no sample boundary
                // ambiguity at any covered pixel in QUARTER.
                assert_eq!(case.name, QUARTER.name);
                for (i, rgba) in QUADRANTS.into_iter().enumerate() {
                    let x = if i % 2 == 0 { -0.5 } else { 0.5 };
                    let y = if i / 2 == 0 { -0.5 } else { 0.5 };
                    let center = [
                        case.center[0] + x * case.half,
                        case.center[1] + y * case.half,
                    ];
                    add_quad(
                        &mut frame,
                        &mut scene,
                        case.camera,
                        center,
                        case.half * 0.5,
                        0.5,
                        quad_material(rgba.map(|c| f32::from(c) / 255.0)),
                    );
                }
            }
        }
    }
    frame.sort();
    image(&frame, 1)
}

fn textured(
    case: &Case,
    blend: Blend,
    sprite: Sprite,
    alpha: f32,
    copies: usize,
    blocker: Blocker,
) -> (bool, bool, usize) {
    let (mut frame, _) = base(case, blocker);
    let base_capture = image(&frame, 1);
    particle(
        &mut frame,
        case,
        blend,
        Some(sprite.texture()),
        sprite.color(alpha),
        copies,
        case.half,
    );
    let actual = image(&frame, 1);
    worker_guard(&frame, &actual);
    let expected = reference(case, blend, sprite, alpha, copies, blocker);
    let base_color = blocker.color();
    let base_depth = blocker.depth().unwrap_or(1.0);
    assert!(base_capture.pixels().iter().all(|&p| p == base_color));
    assert!(base_capture.depth().iter().all(|&z| z == base_depth));
    assert_eq!(
        actual.depth(),
        base_capture.depth(),
        "particle never writes depth"
    );
    assert_eq!(expected.depth(), base_capture.depth(), "reference depth");

    let visible = alpha > 0.0 && blocker.depth().is_none_or(|z| z > 0.5);
    let mut coverage = 0;
    let mut diff = 0;
    let mut matches_legacy = true;
    for y in 0..SIZE {
        for x in 0..SIZE {
            let i = (y * SIZE + x) as usize;
            let intended = visible && covers(case.expected, x, y);
            let legacy = visible && covers(case.legacy, x, y);
            // Full-image analytic reference from explicit pixel ranges.
            // The four exact quadrant colors are indexed by the manually
            // known x/y split at pixel 32, not by sampler output.
            let oracle = if intended {
                match sprite {
                    Sprite::Solid => solid_color(blend, alpha, copies, blocker).1,
                    Sprite::Quadrants(_) => {
                        QUADRANTS[usize::from(x >= 32) + 2 * usize::from(y >= 32)]
                    }
                }
            } else {
                base_color
            };
            assert_eq!(
                expected.pixels()[i],
                oracle,
                "independent triangle and analytic reference disagreement: {} ({x},{y})",
                case.name
            );
            let pixel = actual.pixels()[i];
            let covered = pixel != base_color;
            coverage += usize::from(covered);
            diff += usize::from(pixel != oracle);
            matches_legacy &= covered == legacy;
            assert_eq!(pixel[3], 255, "opaque clear alpha invariant");
            if intended {
                assert_eq!(pixel, oracle, "covered interior color and UV are unchanged");
            } else if covered {
                assert!(
                    legacy,
                    "unexpected exterior outside the old candidate bounds"
                );
                match sprite {
                    Sprite::Solid => {
                        assert_eq!(pixel, solid_color(blend, alpha, copies, blocker).1);
                    }
                    Sprite::Quadrants(_) => assert!(QUADRANTS.contains(&pixel)),
                }
            }
        }
    }
    let expected_count = if visible { area(case.expected) } else { 0 };
    let old_count = if visible { area(case.legacy) } else { 0 };
    let old_extra = old_count - expected_count;
    let witness = old_extra != 0;
    let label = if witness { "WITNESS" } else { "CONTROL" };
    // Strict baseline classification: the only permitted red is the exact
    // known exterior footprint, with no missing or altered interior pixels.
    assert!(
        (diff == 0 && coverage == expected_count)
            || (witness && matches_legacy && diff == old_extra && coverage == old_count),
        "unexpected coverage failure, not the guarded exterior witness"
    );
    println!(
        "R35_PARTICLE_{label} case={} blend={blend:?} sprite={sprite:?} alpha_bits={:08x} copies={copies} blocker={blocker:?} expected_coverage={expected_count} actual_coverage={coverage} pixel_diff={diff} old_extra={old_extra} depth_diff=0 reference_exact=true inside_exact=true worker_exact=true",
        case.name,
        alpha.to_bits()
    );
    (witness, diff != 0, diff)
}

fn procedural(blend: Blend) {
    let case = &CASES[3];
    let (mut frame, _) = base(case, Blocker::None);
    particle(
        &mut frame,
        case,
        blend,
        None,
        [1.0, 0.0, 0.0, 1.0],
        1,
        2.0,
    );
    let actual = image(&frame, 1);
    worker_guard(&frame, &actual);
    // Exact half-pixel center, radius 2: radial squared falloff is
    // 1, .5625 and .25 at center, axial and diagonal neighbor. All
    // other pixel centers produce zero, including the exact radius edge.
    let mut coverage = 0;
    for y in 0..SIZE {
        for x in 0..SIZE {
            let distance2 = x.abs_diff(32).pow(2) + y.abs_diff(32).pow(2);
            let red = match distance2 {
                0 => 255,
                1 => 198,
                2 => 137,
                _ => 0,
            };
            coverage += usize::from(red != 0);
            assert_eq!(
                actual.pixels()[(y * SIZE + x) as usize],
                [red, 0, 0, 255]
            );
        }
    }
    assert_eq!(coverage, 9);
    assert!(actual.depth().iter().all(|&z| z == 1.0));
    println!(
        "R35_PARTICLE_PROCEDURAL blend={blend:?} coverage=9 pixel_diff=0 depth_diff=0 worker_exact=true"
    );
}

fn zero_size(blend: Blend) {
    let (mut frame, _) = base(&QUARTER, Blocker::None);
    particle(
        &mut frame,
        &QUARTER,
        blend,
        Some(Sprite::Solid.texture()),
        [1.0, 0.0, 0.0, 1.0],
        1,
        0.0,
    );
    let actual = image(&frame, 1);
    worker_guard(&frame, &actual);
    assert!(actual.pixels().iter().all(|&p| p == BLACK));
    assert!(actual.depth().iter().all(|&z| z == 1.0));
    println!(
        "R35_PARTICLE_ZERO_SIZE blend={blend:?} coverage=0 pixel_diff=0 depth_diff=0 worker_exact=true"
    );
}

#[test]
fn cpu_textured_billboards_cover_only_pixel_centers_inside_their_quad() {
    let mut witnesses = 0;
    let mut controls = 0;
    let mut failures = 0;
    let mut difference = 0;
    let mut record = |(witness, failed, diff): (bool, bool, usize)| {
        witnesses += usize::from(witness);
        controls += usize::from(!witness);
        failures += usize::from(failed);
        difference += diff;
    };
    for case in &CASES {
        for blend in BLENDS {
            record(textured(case, blend, Sprite::Solid, 1.0, 1, Blocker::None));
        }
    }
    for blend in BLENDS {
        for mode in [AddressMode::ClampToEdge, AddressMode::Repeat] {
            record(textured(
                &QUARTER,
                blend,
                Sprite::Quadrants(mode),
                1.0,
                1,
                Blocker::None,
            ));
        }
        for copies in [1, 2] {
            for case in [&INTEGER, &QUARTER] {
                record(textured(
                    case,
                    blend,
                    Sprite::Solid,
                    0.5,
                    copies,
                    Blocker::None,
                ));
            }
        }
        record(textured(
            &QUARTER,
            blend,
            Sprite::Solid,
            0.0,
            1,
            Blocker::None,
        ));
        for blocker in [Blocker::Front, Blocker::Equal, Blocker::Behind] {
            record(textured(&QUARTER, blend, Sprite::Solid, 1.0, 1, blocker));
        }
        procedural(blend);
        zero_size(blend);
    }
    // Forty textured rows (26 witnesses and 14 positive controls), plus
    // two procedural and two zero-size guards. Terminal assertion only
    // after every exact independent image and depth control has run.
    assert_eq!((witnesses, controls), (26, 14));
    assert!(
        (failures == 0 && difference == 0) || (failures == 26 && difference == 274),
        "unexpected partially corrected/exterior mismatch"
    );
    println!(
        "R35_PARTICLE_GUARDS_OK witnesses={witnesses} controls={controls} procedural=2 zero_size=2 failures={failures} exterior_pixel_diff_sum={difference}"
    );
    assert_eq!(
        failures, 0,
        "R35 textured particle quad has exterior pixels outside pixel-center geometry"
    );
}
