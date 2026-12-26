//! Isolated native CPU baked diffuse-lightmap oracle.
//! Legacy rendering intentionally lacks a separate baked irradiance map.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, Material, SoftwareFramebuffer, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [64, 64];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const SENTINEL: [u8; 4] = [255, 0, 255, 255];
const OUTLINE: [f32; 4] = [1., 0.5, 0., 1.];
const UV: [[f32; 2]; 4] = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Chart {
    Primary,
    Secondary,
    Swapped,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Mapping {
    Identity,
    Rotate,
    Repeat,
}

#[derive(Clone, Copy)]
pub struct Case {
    name: &'static str,
    chart: Chart,
    mapping: Mapping,
    perspective: bool,
    uniform: bool,
    metal: f32,
    ao: f32,
    emission: [f32; 3],
    mask: bool,
    selected: bool,
    zero: bool,
    empty: bool,
}

const fn base(name: &'static str) -> Case {
    Case {
        name,
        chart: Chart::Primary,
        mapping: Mapping::Identity,
        perspective: false,
        uniform: false,
        metal: 0.,
        ao: 1.,
        emission: [0.; 3],
        mask: false,
        selected: false,
        zero: false,
        empty: false,
    }
}

pub const CASES: [Case; 15] = [
    base("primary"),
    Case {
        chart: Chart::Secondary,
        ..base("secondary")
    },
    Case {
        chart: Chart::Swapped,
        ..base("swapped-source-uv0")
    },
    Case {
        mapping: Mapping::Rotate,
        ..base("rotate")
    },
    Case {
        mapping: Mapping::Repeat,
        ..base("negative-repeat")
    },
    Case {
        perspective: true,
        ..base("perspective")
    },
    Case {
        uniform: true,
        ..base("linear-uniform")
    },
    Case {
        metal: 0.5,
        ..base("metal-half")
    },
    Case {
        ao: 0.5,
        emission: [0.125, 0.0625, 0.],
        ..base("ao-half-emissive")
    },
    Case {
        mask: true,
        ..base("mask")
    },
    Case {
        uniform: true,
        selected: true,
        ..base("selected-outline")
    },
    Case {
        zero: true,
        ..base("zero-intensity")
    },
    Case {
        metal: 1.,
        emission: [0.125, 0.0625, 0.],
        ..base("metal-one")
    },
    Case {
        ao: 0.,
        emission: [0.125, 0.0625, 0.],
        ..base("ao-zero")
    },
    Case {
        empty: true,
        ..base("empty-bindings")
    },
];

#[derive(Clone, Copy)]
pub struct Request<'a> {
    pub draw_index: usize,
    pub source: &'a Texture,
    pub chart: Chart,
    pub transform: TextureTransform,
    pub intensity: f32,
}

pub fn source(case: Case) -> Texture {
    if case.uniform {
        return Texture::new(
            2,
            2,
            vec![
                0, 255, 255, 0, 0, 255, 255, 64, 0, 255, 255, 128, 0, 255, 255, 255,
            ],
        )
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Linear);
    }
    Texture::new(
        2,
        2,
        vec![
            255, 0, 0, 0, 0, 255, 0, 64, 0, 0, 255, 128, 255, 255, 0, 255,
        ],
    )
    .unwrap()
    .with_color_space(ColorSpace::Linear)
    .with_filter(TextureFilter::Nearest)
    .with_address_modes(AddressMode::Repeat, AddressMode::Repeat)
}

fn transform(case: Case) -> TextureTransform {
    match case.mapping {
        Mapping::Identity => TextureTransform::default(),
        Mapping::Rotate => TextureTransform {
            offset: [1., 0.],
            rotation: core::f32::consts::FRAC_PI_2,
            ..Default::default()
        },
        Mapping::Repeat => TextureTransform {
            offset: [-0.5, 0.],
            ..Default::default()
        },
    }
}

pub fn request(case: Case, source: &Texture) -> Option<Request<'_>> {
    if case.empty {
        return None;
    }
    Some(Request {
        draw_index: 1,
        source,
        chart: case.chart,
        transform: transform(case),
        intensity: if case.zero {
            0.
        } else {
            core::f32::consts::PI * 0.5
        },
    })
}

fn camera(case: Case) -> Frame {
    let mut f = if case.perspective {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO)
    } else {
        Frame::new(Mat4::IDENTITY, Vec3::Z * 2.)
    };
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.clear = [0., 0., 0., 1.];
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = if case.selected { 2. } else { 0. };
    f.post_process.outline_color = OUTLINE;
    f
}

fn quad(case: Case, rect: [u32; 4], chart: Chart, target: bool) -> MeshData {
    let [x0, y0, x1, y1] = rect;
    let ndc_x = |x: u32| x as f32 / 32. - 1.;
    let ndc_y = |y: u32| 1. - y as f32 / 32.;
    let points = [[x0, y1], [x1, y1], [x1, y0], [x0, y0]];
    let vertices = points
        .into_iter()
        .enumerate()
        .map(|(i, [x, y])| {
            let x = ndc_x(x);
            let y = ndc_y(y);
            Vertex {
                position: if case.perspective {
                    Vec3::new(x * 2., y * 2., -2.)
                } else {
                    Vec3::new(x, y, if target { 0.5 } else { 0.25 })
                },
                normal: Vec3::Z,
                uv: if chart == Chart::Primary {
                    UV[i]
                } else {
                    [0.25, 0.25]
                },
            }
        })
        .collect();
    let mut mesh = MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap();
    if chart == Chart::Secondary {
        mesh.set_uv1(Some(UV.to_vec())).unwrap();
    } else if chart == Chart::Swapped {
        // Imported primary=authored UV1. The complementary stream must prefer
        // retained source_uv0 over an intentionally different stored UV1.
        mesh.set_uv1(Some(vec![[0.75, 0.75]; 4])).unwrap();
        mesh.set_source_uv0(Some(UV.to_vec())).unwrap();
        assert_eq!(mesh.secondary_sampling_uv(), Some(UV.as_slice()));
    }
    mesh
}

fn add(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: MeshData,
    material: Material,
    layer: u32,
    selected: bool,
) {
    let n = scene.add_root(Node::new("R63 baked diffuse")).unwrap();
    let mut draw = Draw::new(n, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap();
    draw.layer_mask = layer;
    draw.selected = selected;
    frame.draws.push(draw);
}

fn setup(case: Case) -> (Frame, Scene) {
    let mut frame = camera(case);
    let mut scene = Scene::new();
    // Original draw zero is excluded by layer, not by changing the ordinal.
    add(
        &mut scene,
        &mut frame,
        quad(case, [16, 16, 48, 48], Chart::Primary, false),
        Material {
            unlit: true,
            base_color: [1., 0., 0., 1.],
            double_sided: true,
            ..Default::default()
        },
        0,
        false,
    );
    (frame, scene)
}

fn sentinel(case: Case, scene: &mut Scene, frame: &mut Frame) {
    add(
        scene,
        frame,
        quad(case, [4, 4, 12, 12], Chart::Primary, false),
        Material {
            unlit: true,
            base_color: [1., 0., 1., 1.],
            double_sided: true,
            ..Default::default()
        },
        u32::MAX,
        false,
    );
}

pub fn frame(case: Case) -> Frame {
    let (mut f, mut scene) = setup(case);
    let mut material = Material {
        base_color: [0.5, 0.25, 1., 1.],
        metallic: case.metal,
        emissive: case.emission,
        double_sided: true,
        ..Default::default()
    };
    if case.ao != 1. {
        material.occlusion_texture = Some(Arc::new(
            Texture::new(1, 1, vec![0, 0, 0, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear),
        ));
        material.occlusion_strength = 1. - case.ao;
    }
    if case.mask {
        material.alpha_cutoff = Some(0.5);
        material.texture = Some(Arc::new(
            Texture::new(2, 1, vec![255, 255, 255, 0, 255, 255, 255, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        ));
    }
    add(
        &mut scene,
        &mut f,
        quad(case, [16, 16, 48, 48], case.chart, true),
        material,
        u32::MAX,
        case.selected,
    );
    sentinel(case, &mut scene, &mut f);
    assert_eq!(f.draws.len(), 3);
    f
}

// Independent quadrant chart mapping, not Texture::sample. All test pixel
// centers and selected plateaus avoid sampling/coverage boundaries.
fn rgb(case: Case, qx: usize, qy: usize, desired: bool) -> [f32; 3] {
    let energy = if desired && !case.empty && !case.zero {
        0.5
    } else {
        0.
    };
    let (sx, sy) = match case.mapping {
        Mapping::Identity => (qx, qy),
        Mapping::Rotate => (1 - qy, qx),
        Mapping::Repeat => (1 - qx, qy),
    };
    let light = if case.uniform {
        [0., 1., 1.]
    } else {
        [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.], [1., 1., 0.]][sy * 2 + sx]
    };
    let base = [0.5, 0.25, 1.];
    std::array::from_fn(|k| {
        case.emission[k] + light[k] * energy * base[k] * (1. - case.metal) * case.ao
    })
}

fn reference(case: Case, desired: bool) -> SoftwareFramebuffer {
    let (mut f, mut scene) = setup(case);
    if case.selected {
        let c = rgb(case, 0, 0, desired);
        add(
            &mut scene,
            &mut f,
            quad(case, [16, 16, 48, 48], Chart::Primary, true),
            Material {
                unlit: true,
                base_color: [c[0], c[1], c[2], 1.],
                double_sided: true,
                ..Default::default()
            },
            u32::MAX,
            true,
        );
    } else {
        for qy in 0..2 {
            for qx in 0..2 {
                if case.mask && qx == 0 {
                    continue;
                }
                let c = rgb(case, qx, qy, desired);
                let x = 16 + 16 * qx as u32;
                let y = 16 + 16 * qy as u32;
                add(
                    &mut scene,
                    &mut f,
                    quad(case, [x, y, x + 16, y + 16], Chart::Primary, true),
                    Material {
                        unlit: true,
                        base_color: [c[0], c[1], c[2], 1.],
                        double_sided: true,
                        ..Default::default()
                    },
                    u32::MAX,
                    false,
                );
            }
        }
    }
    sentinel(case, &mut scene, &mut f);
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&f, 1).unwrap();
    fb
}

fn srgb(x: f32) -> u8 {
    let x = f64::from(x).clamp(0., 1.);
    let s = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    };
    (s * 255.).round() as u8
}
fn index(x: u32, y: u32) -> usize {
    (y * SIZE[0] + x) as usize
}

fn analytic(case: Case, image: &SoftwareFramebuffer, desired: bool) {
    let dp = if case.perspective { 0.75 } else { 0.5 };
    let ds = if case.perspective { 0.75 } else { 0.25 };
    for y in 0..64 {
        for x in 0..64 {
            let in_target =
                (16..48).contains(&x) && (16..48).contains(&y) && (!case.mask || x >= 32);
            let in_sentinel = (4..12).contains(&x) && (4..12).contains(&y);
            let (expected, depth) = if in_target {
                let c = rgb(
                    case,
                    ((x - 16) / 16) as usize,
                    ((y - 16) / 16) as usize,
                    desired,
                );
                ([srgb(c[0]), srgb(c[1]), srgb(c[2]), 255], dp)
            } else if in_sentinel {
                (SENTINEL, ds)
            } else {
                (BLACK, 1.)
            };
            assert_eq!(
                image.depth()[index(x, y)],
                depth,
                "{} depth ({x},{y})",
                case.name
            );
            // Outline geometry is independently retained via the full selected
            // reference; avoid assuming its separate postprocess edge kernel.
            if !case.selected || ((24..40).contains(&x) && (24..40).contains(&y)) || in_sentinel {
                assert_eq!(
                    image.pixels()[index(x, y)],
                    expected,
                    "{} pixel ({x},{y})",
                    case.name
                );
            }
        }
    }
}
fn differing(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}
fn record(case: Case, label: &str, img: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R63_LIGHTMAP_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let b: Vec<u8> = img.pixels().iter().flatten().copied().collect();
        let d: Vec<u8> = img.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{}-{label}.rgba", case.name)), b).unwrap();
        std::fs::write(dir.join(format!("{}-{label}.depth-f32le", case.name)), d).unwrap();
    }
}

pub fn exercise(
    phase: &str,
    render: impl for<'a> Fn(&Frame, Option<Request<'a>>, usize) -> SoftwareFramebuffer,
    corrected: bool,
) {
    let mut positive = 0;
    let mut controls = 0;
    for case in CASES {
        let f = frame(case);
        let source = source(case);
        let req = request(case, &source);
        if let Some(r) = req {
            assert_eq!(r.draw_index, 1);
            assert_eq!(r.source.width(), 2);
            assert_eq!(r.chart, case.chart);
            assert_eq!(r.transform, transform(case));
            assert_eq!(
                r.intensity,
                if case.zero {
                    0.
                } else {
                    core::f32::consts::PI * 0.5
                }
            );
        }
        let hit_before = f.pick_pixel([40, 20], SIZE).unwrap().unwrap();
        assert_eq!(hit_before.draw, 1);
        let mut old = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
        old.render_with_workers(&f, 1).unwrap();
        let target = render(&f, req, 1);
        let worker = render(&f, req, 4);
        let reference_old = reference(case, false);
        let want = reference(case, true);
        // Same-engine independent baked material and analytic literal oracle.
        assert_eq!(old, reference_old);
        assert_eq!(target, worker);
        assert_eq!(target, if corrected { want.clone() } else { old.clone() });
        analytic(case, &old, false);
        analytic(case, &want, true);
        analytic(case, &target, corrected);
        let hit_after = f.pick_pixel([40, 20], SIZE).unwrap().unwrap();
        assert_eq!(
            (hit_after.draw, hit_after.depth),
            (hit_before.draw, hit_before.depth)
        );
        let old_diff = differing(&old, &want);
        let target_diff = differing(&target, &want);
        let active = !(case.empty || case.zero || case.metal == 1. || case.ao == 0.);
        if active {
            positive += 1;
            if case.selected {
                assert!(old_diff >= 700 && old_diff <= 1024);
                for y in 0..64 {
                    for x in 0..64 {
                        if !(16..48).contains(&x) || !(16..48).contains(&y) {
                            assert_eq!(old.pixels()[index(x, y)], want.pixels()[index(x, y)]);
                        }
                    }
                }
            } else {
                assert_eq!(old_diff, if case.mask { 512 } else { 1024 });
            }
        } else {
            controls += 1;
            assert_eq!(old_diff, 0);
        }
        assert_eq!(target_diff, if corrected { 0 } else { old_diff });
        let coverage = target.depth().iter().filter(|&&d| d < 1.).count();
        assert_eq!(coverage, if case.mask { 576 } else { 1088 });
        for (label, img) in [
            ("old", &old),
            ("target", &target),
            ("worker", &worker),
            ("reference", &want),
        ] {
            record(case, label, img);
        }
        println!(
            "R63_LIGHTMAP_ROW phase={phase} case={} coverage={coverage} old_diff={old_diff} target_diff={target_diff} exact_depth=1 worker=exact pick=exact outline={}",
            case.name,
            usize::from(case.selected)
        );
    }
    assert_eq!((positive, controls), (11, 4));
    println!(
        "R63_LIGHTMAP_TERMINAL phase={phase} rows=15 targets={positive} controls={controls} gaps={}",
        if corrected { 0 } else { positive }
    );
}
