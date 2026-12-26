//! Independent native CPU per-draw world-cutaway witness. No new API here.
use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, Material, SoftwareFramebuffer, Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [64, 64];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const MAGENTA: [u8; 4] = [255, 0, 255, 255];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Cut {
    Right,
    Left,
    Diagonal,
    ShiftedRight,
    Top,
    Inside,
    Outside,
    Empty,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Surface {
    Red,
    Texture,
    Mask,
    Blend,
    Selected,
    Foreground,
}
#[derive(Clone, Copy)]
pub struct Case {
    name: &'static str,
    cut: Cut,
    surface: Surface,
    perspective: bool,
    scaled_normal: bool,
}
const fn base(name: &'static str, cut: Cut) -> Case {
    Case {
        name,
        cut,
        surface: Surface::Red,
        perspective: false,
        scaled_normal: false,
    }
}

pub const CASES: [Case; 15] = [
    base("positive-x", Cut::Right),
    base("negative-x", Cut::Left),
    base("tilted", Cut::Diagonal),
    base("translated-world", Cut::ShiftedRight),
    Case {
        perspective: true,
        ..base("perspective", Cut::Right)
    },
    Case {
        surface: Surface::Texture,
        ..base("texture-chart", Cut::Right)
    },
    Case {
        surface: Surface::Mask,
        ..base("mask", Cut::Right)
    },
    Case {
        surface: Surface::Blend,
        ..base("blend", Cut::Right)
    },
    Case {
        surface: Surface::Selected,
        ..base("selected", Cut::Right)
    },
    Case {
        surface: Surface::Foreground,
        ..base("foreground", Cut::Right)
    },
    base("all-outside", Cut::Outside),
    Case {
        scaled_normal: true,
        ..base("positive-scale", Cut::Right)
    },
    base("positive-y", Cut::Top),
    base("all-inside", Cut::Inside),
    base("empty-bindings", Cut::Empty),
];

#[derive(Clone, Copy, Debug)]
pub struct Request {
    pub draw_index: usize,
    pub normal: Vec3,
    pub constant: f32,
}

pub fn request(case: Case) -> Option<Request> {
    let (normal, constant) = match case.cut {
        Cut::Right => (
            if case.scaled_normal {
                Vec3::X * 2.
            } else {
                Vec3::X
            },
            0.,
        ),
        Cut::Left => (-Vec3::X, 0.),
        Cut::Diagonal => (Vec3::new(1., 1., 0.), -1. / 64.),
        Cut::ShiftedRight => (Vec3::X, -0.25),
        Cut::Top => (Vec3::Y, 0.),
        Cut::Inside => (Vec3::X, 1.),
        Cut::Outside => (Vec3::X, -1.),
        Cut::Empty => return None,
    };
    Some(Request {
        draw_index: 2,
        normal,
        constant,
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
    f.post_process.outline_width = if case.surface == Surface::Selected {
        2.
    } else {
        0.
    };
    f.post_process.outline_color = [1., 0.5, 0., 1.];
    f
}

fn shift(case: Case) -> f32 {
    if case.cut == Cut::ShiftedRight {
        0.25
    } else {
        0.
    }
}

// Vertex positions are authored directly in NDC-shaped, dyadic world units.
// Under the separate perspective camera z=-2 gives exactly W=2/depth .75.
fn quad(l: f32, b: f32, r: f32, t: f32) -> Vec<[f32; 2]> {
    vec![[l, b], [r, b], [r, t], [l, t]]
}
fn mesh(case: Case, xy: &[[f32; 2]], depth: f32, source_shift: f32) -> MeshData {
    let vertices = xy
        .iter()
        .map(|&[x, y]| Vertex {
            position: if case.perspective {
                Vec3::new(x * 2., y * 2., -2.)
            } else {
                Vec3::new(x, y, depth)
            },
            normal: Vec3::Z,
            uv: [x - source_shift + 0.5, 0.5 - y],
        })
        .collect();
    let indices = if xy.len() == 3 {
        vec![0, 1, 2]
    } else {
        assert_eq!(xy.len(), 4);
        vec![0, 1, 2, 0, 2, 3]
    };
    MeshData::from_vertices(vertices, indices).unwrap()
}
fn add(
    scene: &mut Scene,
    f: &mut Frame,
    mesh: MeshData,
    material: Material,
    model: Mat4,
    layer: u32,
    selected: bool,
) {
    let node = scene.add_root(Node::new("R64 world cutaway")).unwrap();
    let mut draw = Draw::new(node, Arc::new(mesh), Arc::new(material), model).unwrap();
    draw.layer_mask = layer;
    draw.selected = selected;
    f.draws.push(draw);
}
fn solid(rgb: [f32; 3]) -> Material {
    Material {
        unlit: true,
        base_color: [rgb[0], rgb[1], rgb[2], 1.],
        double_sided: true,
        ..Default::default()
    }
}
fn target_material(case: Case) -> Material {
    let mut m = solid([1., 0., 0.]);
    match case.surface {
        Surface::Texture => {
            m.base_color = [1.; 4];
            m.texture = Some(Arc::new(
                Texture::new(
                    2,
                    2,
                    vec![
                        255, 0, 0, 255, 0, 255, 0, 255, 0, 255, 255, 255, 255, 255, 0, 255,
                    ],
                )
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
            ));
        }
        Surface::Mask => {
            m.alpha_cutoff = Some(0.5);
            m.texture = Some(Arc::new(
                Texture::new(1, 2, vec![255, 255, 255, 255, 255, 255, 255, 0])
                    .unwrap()
                    .with_color_space(ColorSpace::Linear)
                    .with_filter(TextureFilter::Nearest),
            ));
        }
        Surface::Blend => {
            m.base_color[3] = 0.5;
            m.blend = true;
        }
        _ => {}
    }
    m
}
fn setup(case: Case) -> (Frame, Scene) {
    let mut f = camera(case);
    let mut scene = Scene::new();
    // Hidden draw zero makes the true ordinal differ from the filtered array.
    add(
        &mut scene,
        &mut f,
        mesh(case, &quad(-0.5, -0.5, 0.5, 0.5), 0.125, 0.),
        solid([0., 1., 0.]),
        Mat4::IDENTITY,
        0,
        false,
    );
    let tx = shift(case);
    // Underlay is drawn first and is visible through a cut or alpha mask.
    // The perspective case deliberately omits it to use exact depth .75/1.
    add(
        &mut scene,
        &mut f,
        mesh(case, &quad(-0.5 + tx, -0.5, 0.5 + tx, 0.5), 0.75, tx),
        solid([0., 0., 1.]),
        Mat4::IDENTITY,
        if case.perspective { 0 } else { u32::MAX },
        false,
    );
    (f, scene)
}
fn finish(case: Case, f: &mut Frame, scene: &mut Scene) {
    // Independently visible sentinel outside the target. Never cut this draw.
    add(
        scene,
        f,
        mesh(case, &quad(-0.875, 0.625, -0.625, 0.875), 0.25, 0.),
        solid([1., 0., 1.]),
        Mat4::IDENTITY,
        u32::MAX,
        false,
    );
    if case.surface == Surface::Foreground {
        // Fixed nearer green rectangle x=28..36, y=20..44.
        add(
            scene,
            f,
            mesh(case, &quad(-0.125, -0.375, 0.125, 0.375), 0.25, 0.),
            solid([0., 1., 0.]),
            Mat4::IDENTITY,
            u32::MAX,
            false,
        );
    }
}

pub fn frame(case: Case) -> Frame {
    let (mut f, mut scene) = setup(case);
    let model = Mat4::from_translation(Vec3::X * shift(case));
    add(
        &mut scene,
        &mut f,
        mesh(case, &quad(-0.5, -0.5, 0.5, 0.5), 0.5, 0.),
        target_material(case),
        model,
        u32::MAX,
        case.surface == Surface::Selected,
    );
    assert_eq!(f.draws.len(), 3);
    finish(case, &mut f, &mut scene);
    f
}

// Independent authored intersection vertices, not a clipping algorithm and not
// the proposed API. Old source quad and cut mesh can have different triangles.
// Dyadic intersections preserve the original UV chart and equal W.
fn cut_geometry(case: Case) -> Vec<[f32; 2]> {
    match case.cut {
        Cut::Right => quad(0., -0.5, 0.5, 0.5),
        Cut::Left => quad(-0.5, -0.5, 0., 0.5),
        // x+y>=1/64 intersects the top and right at -31/64 exactly.
        Cut::Diagonal => vec![[0.5, -31. / 64.], [0.5, 0.5], [-31. / 64., 0.5]],
        Cut::ShiftedRight => quad(0.25, -0.5, 0.75, 0.5),
        Cut::Top => quad(-0.5, 0., 0.5, 0.5),
        Cut::Inside | Cut::Empty => quad(-0.5, -0.5, 0.5, 0.5),
        Cut::Outside => Vec::new(),
    }
}
fn reference(case: Case) -> SoftwareFramebuffer {
    let (mut f, mut scene) = setup(case);
    let xy = cut_geometry(case);
    if !xy.is_empty() {
        add(
            &mut scene,
            &mut f,
            mesh(case, &xy, 0.5, shift(case)),
            target_material(case),
            Mat4::IDENTITY,
            u32::MAX,
            case.surface == Surface::Selected,
        );
    }
    finish(case, &mut f, &mut scene);
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&f, 1).unwrap();
    fb
}

// Pixel-center halfspace inequalities derived independently of polygon vertices.
fn literal(case: Case, x: u32, y: u32, clipped: bool) -> ([u8; 4], f32) {
    let left = if case.cut == Cut::ShiftedRight {
        24
    } else {
        16
    };
    if (4..12).contains(&x) && (4..12).contains(&y) {
        return (MAGENTA, if case.perspective { 0.75 } else { 0.25 });
    }
    let in_rect = (left..left + 32).contains(&x) && (16..48).contains(&y);
    let under = if in_rect && !case.perspective {
        (BLUE, 0.75)
    } else {
        (BLACK, 1.)
    };
    if case.surface == Surface::Foreground && (28..36).contains(&x) && (20..44).contains(&y) {
        return (GREEN, 0.25);
    }
    let retained = !clipped
        || match case.cut {
            Cut::Right => x >= 32,
            Cut::Left => x < 32,
            Cut::Diagonal => x > y,
            Cut::ShiftedRight => x >= 40,
            Cut::Top => y < 32,
            Cut::Inside | Cut::Empty => true,
            Cut::Outside => false,
        };
    if !in_rect || !retained || case.surface == Surface::Mask && y >= 32 {
        return under;
    }
    let color = match case.surface {
        Surface::Texture => match (x >= 32, y >= 32) {
            (false, false) => RED,
            (true, false) => GREEN,
            (false, true) => [0, 255, 255, 255],
            (true, true) => [255, 255, 0, 255],
        },
        Surface::Blend => [188, 0, 188, 255],
        _ => RED,
    };
    (
        color,
        if case.surface == Surface::Blend || case.perspective {
            0.75
        } else {
            0.5
        },
    )
}

fn analytic(case: Case, img: &SoftwareFramebuffer, clipped: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = (y * 64 + x) as usize;
            let (color, depth) = literal(case, x, y, clipped);
            assert_eq!(img.depth()[i], depth, "{} depth ({x},{y})", case.name);
            // Outline color itself has its existing independent renderer
            // kernel; compare whole output to authored reference below.
            // Interior plateaus on either side and distant exterior remain
            // an independent literal color check.
            let far_exterior = !(12..52).contains(&x) || !(12..52).contains(&y);
            let plateau = (20..44).contains(&y) && ((20..28).contains(&x) || (36..44).contains(&x));
            if case.surface != Surface::Selected || far_exterior || plateau {
                assert_eq!(img.pixels()[i], color, "{} RGBA ({x},{y})", case.name);
            }
        }
    }
}
fn difference(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> (usize, usize) {
    (
        a.pixels()
            .iter()
            .zip(b.pixels())
            .filter(|(a, b)| a != b)
            .count(),
        a.depth()
            .iter()
            .zip(b.depth())
            .filter(|(a, b)| a != b)
            .count(),
    )
}
fn record(case: Case, label: &str, img: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R64_WORLD_CLIP_EVIDENCE") {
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
    render: impl Fn(&Frame, Option<Request>, usize) -> SoftwareFramebuffer,
    corrected: bool,
) {
    let mut gaps = 0;
    let mut controls = 0;
    for case in CASES {
        let f = frame(case);
        let req = request(case);
        if let Some(r) = req {
            assert_eq!(r.draw_index, 2);
            assert!(r.normal.is_finite());
            assert!(r.constant.is_finite());
        }
        let before = f
            .pick_pixel([20, 24], SIZE)
            .unwrap()
            .map(|hit| (hit.draw, hit.depth));
        if case.name == "positive-x" {
            assert_eq!(before, Some((2, 0.5)));
        }
        let mut old = SoftwareFramebuffer::new(64, 64).unwrap();
        old.render_with_workers(&f, 1).unwrap();
        let target = render(&f, req, 1);
        let worker = render(&f, req, 4);
        let want = reference(case);
        assert_eq!(target, worker);
        assert_eq!(target, if corrected { want.clone() } else { old.clone() });
        analytic(case, &old, false);
        analytic(case, &want, true);
        analytic(case, &target, corrected);
        let after = f
            .pick_pixel([20, 24], SIZE)
            .unwrap()
            .map(|hit| (hit.draw, hit.depth));
        assert_eq!(after, before);
        let (old_color, old_depth) = difference(&old, &want);
        let (target_color, target_depth) = difference(&target, &want);
        let expected_color = match case.name {
            "tilted" => 528,
            "mask" => 256,
            "foreground" => 416,
            "all-outside" => 1024,
            "all-inside" | "empty-bindings" => 0,
            _ => 512,
        };
        let expected_depth = if case.surface == Surface::Blend {
            0
        } else {
            expected_color
        };
        if case.surface == Surface::Selected {
            assert!((400..=800).contains(&old_color));
        } else {
            assert_eq!(old_color, expected_color);
        }
        assert_eq!(old_depth, expected_depth);
        assert_eq!(
            (target_color, target_depth),
            if corrected {
                (0, 0)
            } else {
                (old_color, old_depth)
            }
        );
        if old_color > 0 {
            gaps += 1;
        } else {
            controls += 1;
        }
        for (label, img) in [
            ("old", &old),
            ("target", &target),
            ("worker", &worker),
            ("reference", &want),
        ] {
            record(case, label, img);
        }
        println!(
            "R64_WORLD_CLIP_ROW phase={phase} case={} old_color={old_color} old_depth={old_depth} target_color={target_color} target_depth={target_depth} worker=exact picker=unchanged",
            case.name
        );
    }
    assert_eq!((gaps, controls), (13, 2));
    println!(
        "R64_WORLD_CLIP_TERMINAL phase={phase} rows=15 targets=13 controls=2 gaps={}",
        if corrected { 0 } else { gaps }
    );
}
