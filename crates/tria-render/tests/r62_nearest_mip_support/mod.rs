//! Independent dyadic screen-footprint and nearest-address oracle.
//! This is an additive CPU native texture policy, not a defect in legacy Nearest.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, Material, SoftwareFramebuffer, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;
const BASE: [u8; 8] = [0, 255, 0, 0, 255, 255, 0, 255];
const LINEAR1: [u8; 4] = [128, 0, 255, 128];
const LINEAR2: [u8; 2] = [64, 192];
const LINEAR3: [u8; 1] = [128];
const SRGB1: [u8; 4] = [188, 0, 255, 188];
const SRGB2: [u8; 2] = [137, 225];
const SRGB3: [u8; 1] = [188];

#[derive(Clone, Copy, PartialEq, Eq)]
enum Slot {
    Base,
    Secondary,
    Mask,
}

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    scale: f32,
    offset: f32,
    rotate: bool,
    mode: AddressMode,
    space: ColorSpace,
    level: usize,
    slot: Slot,
    perspective: bool,
    old_diff: usize,
}

const fn base(name: &'static str, scale: f32, level: usize, old_diff: usize) -> Case {
    Case {
        name,
        scale,
        offset: -1. / 64.,
        rotate: false,
        mode: AddressMode::Repeat,
        space: ColorSpace::Linear,
        level,
        slot: Slot::Base,
        perspective: false,
        old_diff,
    }
}

const CASES: [Case; 18] = [
    base("repeat-low", 10., 1, 512),
    base("repeat-high", 12., 2, 1024),
    base("integer-two", 8., 1, 512),
    base("integer-four", 16., 2, 1024),
    base("cap", 128., 3, 1024),
    base("rho-one", 4., 0, 0),
    Case {
        offset: -1. / 128.,
        ..base("magnify", 1., 0, 0)
    },
    base("half-below", 5.5, 0, 0),
    base("half-above", 5.75, 1, 480),
    base("rect-unrotated", 6., 1, 512),
    Case {
        rotate: true,
        offset: -1. / 128.,
        ..base("rect-rotated", 6., 0, 0)
    },
    Case {
        mode: AddressMode::MirrorRepeat,
        offset: -65. / 64.,
        ..base("mirror", 12., 2, 1024)
    },
    Case {
        mode: AddressMode::ClampToEdge,
        offset: -257. / 64.,
        ..base("clamp", 10., 1, 992)
    },
    Case {
        space: ColorSpace::Srgb,
        ..base("srgb-low", 10., 1, 512)
    },
    Case {
        space: ColorSpace::Srgb,
        ..base("srgb-high", 12., 2, 1024)
    },
    Case {
        slot: Slot::Secondary,
        ..base("secondary-emissive", 12., 2, 1024)
    },
    Case {
        perspective: true,
        ..base("perspective", 10., 1, 512)
    },
    Case {
        slot: Slot::Mask,
        ..base("mask", 10., 0, 0)
    },
];

fn level_row(case: Case, level: usize) -> &'static [u8] {
    match (case.space, level) {
        (_, 0) => &BASE,
        (ColorSpace::Linear, 1) => &LINEAR1,
        (ColorSpace::Linear, 2) => &LINEAR2,
        (ColorSpace::Linear, 3) => &LINEAR3,
        (ColorSpace::Srgb, 1) => &SRGB1,
        (ColorSpace::Srgb, 2) => &SRGB2,
        (ColorSpace::Srgb, 3) => &SRGB3,
        _ => unreachable!(),
    }
}

fn texture(case: Case, level: usize) -> Texture {
    let row = level_row(case, level);
    let raw = row
        .iter()
        .flat_map(|&v| {
            if case.slot == Slot::Mask {
                [255, 255, 255, v]
            } else {
                [v, v, v, 255]
            }
        })
        .collect();
    Texture::new(row.len() as u32, 1, raw)
        .unwrap()
        .with_color_space(case.space)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(case.mode, AddressMode::Repeat)
}

fn image(case: Case, texture: Texture, workers: usize) -> SoftwareFramebuffer {
    let mut frame = if case.perspective {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO)
    } else {
        Frame::new(Mat4::IDENTITY, Vec3::Z * 2.)
    };
    frame.clear = [0., 0., 0., 1.];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    let uv = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
    let secondary = case.slot == Slot::Secondary;
    let vertices = [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]]
        .into_iter()
        .enumerate()
        .map(|(i, [x, y])| Vertex {
            position: if case.perspective {
                Vec3::new(2. * x, 2. * y, -2.)
            } else {
                Vec3::new(x, y, 0.5)
            },
            normal: Vec3::Z,
            uv: if secondary { [0.25, 0.25] } else { uv[i] },
        })
        .collect();
    let mut mesh = MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap();
    if secondary {
        mesh.set_uv1(Some(uv.to_vec())).unwrap();
    }
    let transform = TextureTransform {
        scale: [case.scale, 1.],
        offset: [case.offset, 0.],
        rotation: if case.rotate {
            core::f32::consts::FRAC_PI_2
        } else {
            0.
        },
    };
    let material = if secondary {
        Material {
            base_color: [0., 0., 0., 1.],
            emissive: [1.; 3],
            emissive_texture: Some(Arc::new(texture.with_secondary_uv(true))),
            emissive_uv: transform,
            double_sided: true,
            ..Default::default()
        }
    } else {
        Material {
            unlit: true,
            texture: Some(Arc::new(texture)),
            base_color_uv: transform,
            alpha_cutoff: (case.slot == Slot::Mask).then_some(0.75),
            double_sided: true,
            ..Default::default()
        }
    };
    let n = Scene::new().add_root(Node::new("R62 nearest mip")).unwrap();
    frame
        .draws
        .push(Draw::new(n, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
    let mut fb = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    fb.render_with_workers(&frame, workers).unwrap();
    fb
}

// Independently choose a nearest texel from the authored row. All tested
// coordinates avoid texel boundaries; rotation swaps derivative axes of
// the rectangular 8x1 texture. No call to Texture::sample is used.
fn nearest(case: Case, u: f64, row: &[u8]) -> u8 {
    let v = match case.mode {
        AddressMode::Repeat => u - u.floor(),
        AddressMode::MirrorRepeat => {
            let t = u - 2. * (u / 2.).floor();
            if t > 1. { 2. - t } else { t }
        }
        AddressMode::ClampToEdge => u.clamp(0., 1.),
    };
    let index = ((v * row.len() as f64).floor() as usize).min(row.len() - 1);
    row[index]
}

fn displayed(space: ColorSpace, v: u8) -> u8 {
    if space == ColorSpace::Srgb {
        return v;
    }
    let v = f64::from(v) / 255.;
    let s = if v <= 0.003_130_8 {
        12.92 * v
    } else {
        1.055 * v.powf(1. / 2.4) - 0.055
    };
    (s * 255.).round() as u8
}

fn verify_analytic(case: Case, level: usize, img: &SoftwareFramebuffer) -> usize {
    let (mut covered, mut outside) = (0, 0);
    let row = level_row(case, level);
    for y in 0..SIZE {
        for x in 0..SIZE {
            let i = (y * SIZE + x) as usize;
            let inside = (16..48).contains(&x) && (16..48).contains(&y);
            let (color, depth) = if inside {
                let u = (f64::from(x) - 15.5) / 32.;
                let v = (f64::from(y) - 15.5) / 32.;
                let q = if case.rotate {
                    -v
                } else {
                    u * f64::from(case.scale)
                };
                let c = nearest(case, q + f64::from(case.offset), row);
                if case.slot == Slot::Mask && c == 0 {
                    ([0, 0, 0, 255], 1.)
                } else {
                    let c = if case.slot == Slot::Mask {
                        255
                    } else {
                        displayed(case.space, c)
                    };
                    covered += 1;
                    ([c, c, c, 255], if case.perspective { 0.75 } else { 0.5 })
                }
            } else {
                outside += 1;
                ([0, 0, 0, 255], 1.)
            };
            assert_eq!(
                img.pixels()[i],
                color,
                "{} level {level} pixel ({x},{y})",
                case.name
            );
            assert_eq!(img.depth()[i], depth, "{} depth ({x},{y})", case.name);
        }
    }
    assert_eq!(outside, 3072);
    assert_eq!(covered, if case.slot == Slot::Mask { 512 } else { 1024 });
    covered
}

fn difference(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}

fn record(case: Case, label: &str, image: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R62_NEAREST_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let rgba: Vec<u8> = image.pixels().iter().flatten().copied().collect();
        let depth: Vec<u8> = image.depth().iter().flat_map(|d| d.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{}-{label}.rgba", case.name)), rgba).unwrap();
        std::fs::write(
            dir.join(format!("{}-{label}.depth-f32le", case.name)),
            depth,
        )
        .unwrap();
    }
}

pub fn exercise(phase: &str, policy: impl Fn(Texture) -> Texture, corrected: bool) {
    let mut targets = 0;
    let mut controls = 0;
    for case in CASES {
        let rho = if case.rotate {
            0.25
        } else {
            f64::from(case.scale) / 4.
        };
        let analytic_level = if case.slot == Slot::Mask || rho <= 1. {
            0
        } else {
            (rho.log2().round() as usize).min(3)
        };
        assert_eq!(analytic_level, case.level, "independent footprint");
        let plain = texture(case, 0);
        let stored = plain.clone().with_mipmaps();
        let old_policy = plain.clone().with_cpu_mip_sampling(true);
        assert_eq!(stored.mip_levels(), 4);
        assert_eq!(old_policy.mip_levels(), 4);
        assert!(!old_policy.cpu_mip_sampling());
        for uv in [[-0.17, 0.37], [0.23, 0.3], [1.49, -0.1]] {
            for lod in [-1., 0., 1.25, 99., f32::NAN] {
                assert_eq!(stored.sample_lod(uv, lod), plain.sample(uv));
                assert_eq!(old_policy.sample_lod(uv, lod), plain.sample(uv));
            }
        }
        let old = image(case, plain.clone(), 1);
        assert_eq!(old, image(case, stored, 4), "stored mips not CPU policy");
        assert_eq!(
            old,
            image(case, old_policy, 1),
            "old linear opt-in cannot reinterpret nearest"
        );
        let requested = policy(plain);
        assert_eq!(requested.mip_levels(), 4);
        assert!(
            !requested.cpu_mip_sampling(),
            "legacy linear getter remains false"
        );
        let target = image(case, requested.clone(), 1);
        let worker = image(case, requested, 4);
        let reference = image(case, texture(case, case.level), 1);
        let coverage = verify_analytic(case, 0, &old);
        assert_eq!(coverage, verify_analytic(case, case.level, &reference));
        assert_eq!(
            coverage,
            verify_analytic(case, if corrected { case.level } else { 0 }, &target)
        );
        assert_eq!(target, worker);
        let old_diff = difference(&old, &reference);
        let target_diff = difference(&target, &reference);
        assert_eq!(old_diff, case.old_diff);
        assert_eq!(target_diff, if corrected { 0 } else { case.old_diff });
        if case.level > 0 {
            targets += 1;
        } else {
            controls += 1;
        }
        for (label, img) in [
            ("old", &old),
            ("target", &target),
            ("worker", &worker),
            ("reference", &reference),
        ] {
            record(case, label, img);
        }
        println!(
            "R62_NEAREST_ROW phase={phase} case={} rho={rho} level={} coverage={coverage} old_diff={old_diff} target_diff={target_diff} depth_exact=1 worker_exact=1 analytic=1",
            case.name, case.level
        );
    }
    assert_eq!((targets, controls), (13, 5));
    println!(
        "R62_NEAREST_TERMINAL phase={phase} targets={targets} controls={controls} gap={} rows=18",
        if corrected { 0 } else { targets }
    );
}

pub fn verify_toggle(phase: &str, policy: impl Fn(Texture, bool) -> Texture, corrected: bool) {
    let case = CASES[1];
    let base = texture(case, 0);
    let enabled = policy(base.clone(), true);
    let disabled = policy(enabled.clone(), false);
    let old = image(case, base, 1);
    let active = image(case, enabled, 1);
    let inactive = image(case, disabled, 4);
    assert_eq!(old, inactive);
    let enabled_diff = difference(&old, &active);
    assert_eq!(enabled_diff, if corrected { 1024 } else { 0 });
    assert_eq!(verify_analytic(case, 0, &inactive), 1024);
    record(case, "disabled", &inactive);
    println!(
        "R62_NEAREST_TOGGLE phase={phase} case=repeat-high enabled_diff={enabled_diff} disabled_exact=1 worker=4"
    );
}
