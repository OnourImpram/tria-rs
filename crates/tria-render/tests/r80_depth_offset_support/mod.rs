//! Authored integer-panel charts and independent full CPU color/depth expectations.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, Material, NodeShadows, PixelPick, SoftwareFramebuffer, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
const BASE: [i32; 4] = [8, 8, 56, 56];
const DECAL: [i32; 4] = [20, 20, 44, 44];
const BLUE_STRIP: [i32; 4] = [20, 20, 28, 44];
const YELLOW_STRIP: [i32; 4] = [36, 20, 44, 44];
const LEFT: [i32; 4] = [8, 20, 24, 44];
const RIGHT: [i32; 4] = [40, 20, 56, 44];
const PERSPECTIVE: [i32; 4] = [16, 28, 48, 36];
const CLIPPED: [i32; 4] = [0, 20, 16, 44];
const CLEAR: [u8; 4] = [0; 4];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const YELLOW: [u8; 4] = [255, 255, 0, 255];
const BIAS: f32 = 1. / 64.;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Chronology,
    PositiveFirst,
    ShiftNegative,
    ShiftPositive,
    StrictTie,
    HiddenOrdinal,
    Backface,
    DoubleSided,
    ReflectedFront,
    ReflectedBack,
    NearNegative,
    NearExactZero,
    FarEdgeNegative,
    FarExactOne,
    MaxNegative,
    MaxPositive,
    Subulp,
    Perspective,
    SideClipped,
    SharedOrdinal,
    Budget,
}
pub const CASES: [Case; 21] = [
    Case::Chronology,
    Case::PositiveFirst,
    Case::ShiftNegative,
    Case::ShiftPositive,
    Case::StrictTie,
    Case::HiddenOrdinal,
    Case::Backface,
    Case::DoubleSided,
    Case::ReflectedFront,
    Case::ReflectedBack,
    Case::NearNegative,
    Case::NearExactZero,
    Case::FarEdgeNegative,
    Case::FarExactOne,
    Case::MaxNegative,
    Case::MaxPositive,
    Case::Subulp,
    Case::Perspective,
    Case::SideClipped,
    Case::SharedOrdinal,
    Case::Budget,
];

pub fn name(case: Case) -> &'static str {
    match case {
        Case::Chronology => "chronology",
        Case::PositiveFirst => "positive-first",
        Case::ShiftNegative => "shift-negative",
        Case::ShiftPositive => "shift-positive",
        Case::StrictTie => "strict-tie",
        Case::HiddenOrdinal => "hidden-ordinal",
        Case::Backface => "backface",
        Case::DoubleSided => "double-sided",
        Case::ReflectedFront => "reflected-front",
        Case::ReflectedBack => "reflected-back",
        Case::NearNegative => "near-negative",
        Case::NearExactZero => "near-exact-zero",
        Case::FarEdgeNegative => "far-edge-negative",
        Case::FarExactOne => "far-exact-one",
        Case::MaxNegative => "max-negative",
        Case::MaxPositive => "max-positive",
        Case::Subulp => "subulp",
        Case::Perspective => "perspective",
        Case::SideClipped => "side-clipped",
        Case::SharedOrdinal => "shared-ordinal",
        Case::Budget => "budget-256",
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Request {
    pub index: usize,
    pub offset: f32,
}

fn mesh(rect: [i32; 4], depth: f32, reverse: bool) -> MeshData {
    let [l, t, r, b] = rect;
    let z = -1. - 4. * depth;
    let vertices = [(l, b), (r, b), (r, t), (l, t)]
        .map(|(x, y)| Vertex {
            position: Vec3::new(x as f32 / 32. - 1., 1. - y as f32 / 32., z),
            normal: Vec3::Z,
            uv: [0.; 2],
        })
        .to_vec();
    let indices = if reverse {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    MeshData::from_vertices(vertices, indices).unwrap()
}

fn perspective_mesh() -> MeshData {
    // Authored sloped plane with varying positive clip W=1.5..2.5.
    // Projection is the 32x8 rectangle above; its depth is .5+.4s.
    let vertices = [
        (-0.5, -0.125, 1.5),
        (0.5, -0.125, 2.5),
        (0.5, 0.125, 2.5),
        (-0.5, 0.125, 1.5),
    ]
    .map(|(x, y, w)| Vertex {
        position: Vec3::new(x * w, y * w, -w),
        normal: Vec3::Z,
        uv: [0.; 2],
    })
    .to_vec();
    MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap()
}

fn material(color: [u8; 4], double_sided: bool) -> Arc<Material> {
    Arc::new(Material {
        base_color: color.map(|v| f32::from(v) / 255.),
        unlit: true,
        double_sided,
        ..Default::default()
    })
}

struct Builder {
    scene: Scene,
    frame: Frame,
}
impl Builder {
    fn push(
        &mut self,
        mesh: Arc<MeshData>,
        material: Arc<Material>,
        model: Mat4,
        layer: u32,
    ) -> usize {
        let node = self
            .scene
            .add_root(Node::new("R80 authored depth offset chart"))
            .unwrap();
        let draw = Draw::new(node, mesh, material, model)
            .unwrap()
            .with_layer_mask(layer)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            });
        let index = self.frame.draws.len();
        self.frame.draws.push(draw);
        index
    }
    fn panel(
        &mut self,
        rect: [i32; 4],
        d: f32,
        color: [u8; 4],
        reverse: bool,
        double_sided: bool,
    ) -> usize {
        self.push(
            Arc::new(mesh(rect, d, reverse)),
            material(color, double_sided),
            Mat4::IDENTITY,
            1,
        )
    }
    fn plain(&mut self, rect: [i32; 4], d: f32, color: [u8; 4]) -> usize {
        self.panel(rect, d, color, false, false)
    }
    fn base(&mut self, d: f32) -> usize {
        self.plain(BASE, d, RED)
    }
}

pub fn chart(case: Case) -> (Frame, Vec<Request>) {
    let mut proj = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 5.).unwrap();
    if case == Case::Perspective {
        proj = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        proj.elements[0] = 1.;
        proj.elements[5] = 1.;
    }
    let mut frame = if case == Case::ShiftNegative {
        // Bias is a final represented-depth operation, not a separate-camera mode.
        Frame::new(proj, Vec3::ZERO)
    } else {
        Frame::new_with_camera(Mat4::IDENTITY, proj, Vec3::ZERO)
    };
    frame.layer_mask = 1;
    frame.clear = [0.; 4];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    if case != Case::Perspective {
        for d in [
            0.,
            1. / 64.,
            31. / 64.,
            0.5,
            63. / 128.,
            15. / 32.,
            63. / 64.,
            1.,
        ] {
            assert_eq!(
                proj.transform_vec4([0., 0., -1. - 4. * d, 1.]),
                [0., 0., d, 1.]
            );
        }
    }
    let mut b = Builder {
        scene: Scene::new(),
        frame,
    };
    let r = |index, offset| Request { index, offset };
    let mut requests = Vec::new();
    match case {
        Case::Chronology => {
            assert_eq!(b.base(0.5), 0);
            requests.push(r(b.plain(DECAL, 0.5, GREEN), -BIAS));
            assert_eq!(b.plain(BLUE_STRIP, 15. / 32., BLUE), 2);
            assert_eq!(b.plain(YELLOW_STRIP, 63. / 128., YELLOW), 3);
        }
        Case::PositiveFirst => {
            requests.push(r(b.plain(DECAL, 0.5, GREEN), BIAS));
            b.base(0.5);
        }
        Case::ShiftNegative
        | Case::ShiftPositive
        | Case::MaxNegative
        | Case::MaxPositive
        | Case::NearNegative
        | Case::NearExactZero
        | Case::FarEdgeNegative
        | Case::FarExactOne => {
            let (depth, off) = match case {
                Case::ShiftNegative => (0.5, -BIAS),
                Case::ShiftPositive => (0.5, BIAS),
                Case::MaxNegative => (0.5, -1. / 16.),
                Case::MaxPositive => (0.5, 1. / 16.),
                Case::NearNegative => (0., -BIAS),
                Case::NearExactZero => (BIAS, -BIAS),
                Case::FarEdgeNegative => (1., -BIAS),
                Case::FarExactOne => (1. - BIAS, BIAS),
                _ => unreachable!(),
            };
            requests.push(r(b.plain(DECAL, depth, GREEN), off));
        }
        Case::StrictTie => {
            b.base(31. / 64.);
            requests.push(r(b.plain(DECAL, 0.5, GREEN), -BIAS));
        }
        Case::HiddenOrdinal => {
            let hidden = b.plain(DECAL, 0.25, BLUE);
            b.frame.draws[hidden].layer_mask = 2;
            b.base(0.5);
            requests.extend([r(b.plain(DECAL, 0.5, GREEN), -BIAS), r(hidden, BIAS)]);
            assert_eq!(requests.iter().map(|v| v.index).collect::<Vec<_>>(), [2, 0]);
        }
        Case::Backface | Case::DoubleSided | Case::ReflectedFront | Case::ReflectedBack => {
            b.base(0.5);
            let index = b.panel(
                DECAL,
                0.5,
                GREEN,
                case != Case::ReflectedFront,
                case == Case::DoubleSided,
            );
            if matches!(case, Case::ReflectedFront | Case::ReflectedBack) {
                b.frame.draws[index]
                    .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
                    .unwrap();
                assert!(b.frame.draws[index].uses_reflected_static_color_culling());
            }
            requests.push(r(index, -BIAS));
        }
        Case::Subulp => {
            b.base(0.5);
            requests.push(r(b.plain(DECAL, 0.5, GREEN), f32::from_bits(0x8000_0001)));
        }
        Case::Perspective => requests.push(r(
            b.push(
                Arc::new(perspective_mesh()),
                material(GREEN, false),
                Mat4::IDENTITY,
                1,
            ),
            -BIAS,
        )),
        Case::SideClipped => requests.push(r(b.plain([-8, 20, 16, 44], 0.5, GREEN), -BIAS)),
        Case::SharedOrdinal => {
            b.base(0.5);
            let mesh = Arc::new(mesh(LEFT, 0.5, false));
            let mat = material(GREEN, false);
            let left = b.push(Arc::clone(&mesh), Arc::clone(&mat), Mat4::IDENTITY, 1);
            let right = b.push(mesh, mat, Mat4::from_translation(Vec3::X), 1);
            assert!(Arc::ptr_eq(
                &b.frame.draws[left].mesh,
                &b.frame.draws[right].mesh
            ));
            assert!(Arc::ptr_eq(
                &b.frame.draws[left].material,
                &b.frame.draws[right].material
            ));
            requests.push(r(right, -BIAS));
        }
        Case::Budget => {
            b.base(0.5);
            requests.push(r(b.plain(DECAL, 0.5, GREEN), -BIAS));
            let hidden_mesh = Arc::new(mesh(DECAL, 0.25, false));
            let hidden_mat = material(BLUE, false);
            for _ in 0..255 {
                requests.push(r(
                    b.push(
                        Arc::clone(&hidden_mesh),
                        Arc::clone(&hidden_mat),
                        Mat4::IDENTITY,
                        2,
                    ),
                    BIAS,
                ));
            }
            requests.reverse();
            assert_eq!(requests.len(), 256);
            assert_eq!(requests[255].index, 1);
        }
    }
    b.frame.validate().unwrap();
    (b.frame, requests)
}

fn inside([l, t, r, b]: [i32; 4], x: i32, y: i32) -> bool {
    l <= x && x < r && t <= y && y < b
}

// Explicit authored pixel intervals, not actual renderer interpolation or a
// copy of the proposed depth-offset implementation. Equal-depth chronology is
// enumerated as literal winning colors and depth words.
fn expected(case: Case, shifted: bool, x: i32, y: i32) -> ([u8; 4], f32) {
    let background = (CLEAR, 1.);
    let in_base = inside(BASE, x, y);
    let in_decal = inside(DECAL, x, y);
    match case {
        Case::Chronology => {
            if !in_base {
                background
            } else if inside(BLUE_STRIP, x, y) {
                (BLUE, 15. / 32.)
            } else if shifted && in_decal {
                (GREEN, 31. / 64.)
            } else if inside(YELLOW_STRIP, x, y) {
                (YELLOW, 63. / 128.)
            } else {
                (RED, 0.5)
            }
        }
        Case::PositiveFirst => {
            if !in_base {
                background
            } else if !shifted && in_decal {
                (GREEN, 0.5)
            } else {
                (RED, 0.5)
            }
        }
        Case::StrictTie => {
            if in_base {
                (RED, 31. / 64.)
            } else {
                background
            }
        }
        Case::HiddenOrdinal | Case::DoubleSided | Case::ReflectedFront | Case::Budget => {
            if shifted && in_decal {
                (GREEN, 31. / 64.)
            } else if in_base {
                (RED, 0.5)
            } else {
                background
            }
        }
        Case::Backface | Case::ReflectedBack | Case::Subulp => {
            if in_base {
                (RED, 0.5)
            } else {
                background
            }
        }
        Case::ShiftNegative => {
            if in_decal {
                (GREEN, if shifted { 31. / 64. } else { 0.5 })
            } else {
                background
            }
        }
        Case::ShiftPositive => {
            if in_decal {
                (GREEN, if shifted { 33. / 64. } else { 0.5 })
            } else {
                background
            }
        }
        Case::MaxNegative => {
            if in_decal {
                (GREEN, if shifted { 7. / 16. } else { 0.5 })
            } else {
                background
            }
        }
        Case::MaxPositive => {
            if in_decal {
                (GREEN, if shifted { 9. / 16. } else { 0.5 })
            } else {
                background
            }
        }
        Case::NearNegative => {
            if in_decal && !shifted {
                (GREEN, 0.)
            } else {
                background
            }
        }
        Case::NearExactZero => {
            if in_decal {
                (GREEN, if shifted { 0. } else { 1. / 64. })
            } else {
                background
            }
        }
        Case::FarEdgeNegative => background,
        Case::FarExactOne => {
            if in_decal && !shifted {
                (GREEN, 63. / 64.)
            } else {
                background
            }
        }
        Case::Perspective => {
            if inside(PERSPECTIVE, x, y) {
                let s = f64::from(2 * (x - 16) + 1) / 64.;
                let d = 0.5 + 0.4 * s - (if shifted { 1. / 64. } else { 0. });
                (GREEN, d as f32)
            } else {
                background
            }
        }
        Case::SideClipped => {
            if inside(CLIPPED, x, y) {
                (GREEN, if shifted { 31. / 64. } else { 0.5 })
            } else {
                background
            }
        }
        Case::SharedOrdinal => {
            if shifted && inside(RIGHT, x, y) {
                (GREEN, 31. / 64.)
            } else if in_base {
                (RED, 0.5)
            } else {
                background
            }
        }
    }
}
pub fn check(target: &SoftwareFramebuffer, case: Case, shifted: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = (y * 64 + x) as usize;
            let (color, depth) = expected(case, shifted, x, y);
            assert_eq!(target.pixels()[i], color, "{} RGBA ({x},{y})", name(case));
            if case == Case::Perspective && depth != 1. {
                assert!(
                    (target.depth()[i] - depth).abs() <= 2e-7,
                    "{} varying-W depth ({x},{y})",
                    name(case)
                );
            } else {
                assert_eq!(
                    target.depth()[i].to_bits(),
                    depth.to_bits(),
                    "{} depth ({x},{y})",
                    name(case)
                );
            }
        }
    }
}

pub fn picks(frame: &Frame, case: Case) -> Vec<Option<PixelPick>> {
    type Probe = ([u32; 2], Option<(usize, f32)>);
    let probes: &[Probe] = match case {
        Case::Chronology => &[
            ([24, 24], Some((2, 15. / 32.))),
            ([30, 24], Some((0, 0.5))),
            ([40, 24], Some((3, 63. / 128.))),
            ([10, 10], Some((0, 0.5))),
            ([2, 2], None),
        ],
        Case::SharedOrdinal => &[
            ([12, 28], Some((0, 0.5))),
            ([44, 28], Some((0, 0.5))),
            ([30, 28], Some((0, 0.5))),
            ([2, 2], None),
        ],
        _ => return Vec::new(),
    };
    let picker = frame.pixel_picker(SIZE).unwrap();
    probes
        .iter()
        .map(|&(pixel, expected)| {
            let direct = frame.pick_pixel(pixel, SIZE).unwrap();
            assert_eq!(
                direct,
                picker.pick_pixel(pixel).unwrap(),
                "complete geometric query"
            );
            assert_eq!(direct.map(|h| (h.draw, h.depth)), expected);
            direct
        })
        .collect()
}
pub fn ordinary(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut f = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    f.render_with_workers(frame, workers).unwrap();
    f
}
pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(x, y)| x.to_bits() == y.to_bits())
    );
}
pub fn record(name: &str, worker: usize, f: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R80_DEPTH_OFFSET_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = f
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}-w{worker}.rgba")), f.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{name}-w{worker}.depth")), depth).unwrap();
    }
}
