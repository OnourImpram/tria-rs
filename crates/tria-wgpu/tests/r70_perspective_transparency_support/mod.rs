//! Independent camera-space rectangles and full-image witnesses for the
//! bounded perspective transparency opt-in. Ordinary render paths stay legacy.
use std::{path::PathBuf, sync::Arc};

use tria_geometry::{MeshData, MorphTarget, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CustomShaderSource, Draw, Frame, Material, NodeShadows, ShadingModel, SoftwareFramebuffer,
    Stage, Store, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, RenderedImage, Renderer, wgpu};

const SIZE: u32 = 64;
const FAR: Rect = Rect([12, 22, 42, 42]);
const NEAR: Rect = Rect([34, 22, 58, 42]);
const CENTER: Rect = Rect([20, 22, 44, 42]);
const TIE_FAR: Rect = Rect([16, 22, 40, 42]);
const TIE_NEAR: Rect = Rect([24, 22, 48, 42]);
const COVER: Rect = Rect([36, 28, 40, 36]);
const RED: [f32; 4] = [1., 0., 0., 0.5];
const BLUE: [f32; 4] = [0., 0., 1., 0.5];
const GREEN: [f32; 4] = [0., 1., 0., 1.];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const NO_SHADOWS: NodeShadows = NodeShadows {
    cast: false,
    receive: false,
};

#[derive(Clone, Copy)]
enum CameraKind {
    Axis,
    Rotated,
    Jitter,
    Combined,
    Nonrigid,
}
#[derive(Clone, Copy, PartialEq, Eq)]
enum Layout {
    Cross,
    Centered,
    DepthTie,
    EqualTie,
    Mask,
    Empty,
}
#[derive(Clone, Copy)]
enum Extra {
    None,
    Optical,
    Morph,
    Point,
    Custom,
    HiddenCustom,
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    camera: CameraKind,
    layout: Layout,
    extra: Extra,
    status: &'static str,
}
const AXIS: Case = Case {
    name: "axis",
    camera: CameraKind::Axis,
    layout: Layout::Cross,
    extra: Extra::None,
    status: "applied",
};
const CASES: [Case; 15] = [
    AXIS,
    Case {
        name: "rotated-translated",
        camera: CameraKind::Rotated,
        ..AXIS
    },
    Case {
        name: "jitter",
        camera: CameraKind::Jitter,
        ..AXIS
    },
    Case {
        name: "centered",
        layout: Layout::Centered,
        ..AXIS
    },
    Case {
        name: "depth-tie-offaxis",
        layout: Layout::DepthTie,
        ..AXIS
    },
    Case {
        name: "equal-metrics-tie",
        layout: Layout::EqualTie,
        ..AXIS
    },
    Case {
        name: "opaque-mask-cover",
        layout: Layout::Mask,
        ..AXIS
    },
    Case {
        name: "combined-only",
        camera: CameraKind::Combined,
        status: "unsupported-camera",
        ..AXIS
    },
    Case {
        name: "compensated-nonrigid",
        camera: CameraKind::Nonrigid,
        status: "unsupported-camera",
        ..AXIS
    },
    Case {
        name: "optical-mixed",
        extra: Extra::Optical,
        status: "unsupported-group",
        ..AXIS
    },
    Case {
        name: "posed-mixed",
        extra: Extra::Morph,
        status: "unsupported-group",
        ..AXIS
    },
    Case {
        name: "point-mixed",
        extra: Extra::Point,
        status: "unsupported-group",
        ..AXIS
    },
    Case {
        name: "custom-mixed",
        extra: Extra::Custom,
        status: "unsupported-group",
        ..AXIS
    },
    Case {
        name: "hidden-custom",
        extra: Extra::HiddenCustom,
        ..AXIS
    },
    Case {
        name: "empty",
        layout: Layout::Empty,
        status: "no-transparent",
        ..AXIS
    },
];

#[derive(Clone, Copy)]
pub enum Insertion {
    BlueRed,
    RedBlue,
}
impl Insertion {
    fn indices(self) -> [usize; 2] {
        match self {
            Self::BlueRed => [0, 1],
            Self::RedBlue => [1, 0],
        }
    }
    fn name(self) -> &'static str {
        match self {
            Self::BlueRed => "blue-red",
            Self::RedBlue => "red-blue",
        }
    }
    fn last_red(self) -> bool {
        matches!(self, Self::BlueRed)
    }
}

#[derive(Clone, Copy)]
struct Rect([u32; 4]);
impl Rect {
    fn contains(self, x: u32, y: u32) -> bool {
        let [l, t, r, b] = self.0;
        (l..r).contains(&x) && (t..b).contains(&y)
    }
    fn mesh_center(self, d: f32) -> (MeshData, Vec3) {
        let [l, t, r, b] = self.0.map(|x| x as f32);
        let center = Vec3::new(
            ((l + r) / SIZE as f32 - 1.) * d,
            (1. - (t + b) / SIZE as f32) * d,
            -d,
        );
        let mesh = MeshData::plane(
            (r - l) * 2. * d / SIZE as f32,
            (b - t) * 2. * d / SIZE as f32,
        )
        .unwrap();
        (mesh, center)
    }
}
impl Case {
    fn parts(self) -> [(Rect, f32, [f32; 4]); 2] {
        let (far, near, d) = match self.layout {
            Layout::Centered => (FAR, CENTER, 33. / 16.),
            Layout::DepthTie => (FAR, NEAR, 2.),
            Layout::EqualTie => (TIE_FAR, TIE_NEAR, 2.),
            _ => (FAR, NEAR, 33. / 16.),
        };
        [(far, d, BLUE), (near, 2., RED)]
    }
    fn old_last_red(self, order: Insertion) -> bool {
        match self.layout {
            Layout::Centered => true,
            Layout::EqualTie => order.last_red(),
            _ => false,
        }
    }
    fn wanted_last_red(self, order: Insertion) -> bool {
        match self.layout {
            Layout::DepthTie | Layout::EqualTie => order.last_red(),
            _ => true,
        }
    }
    fn color(self, x: u32, y: u32, last_red: bool) -> [f32; 4] {
        if self.layout == Layout::Empty {
            return [0., 0., 0., 1.];
        }
        if self.layout == Layout::Mask && COVER.contains(x, y) {
            return GREEN;
        }
        let [far, near] = self.parts().map(|(r, _, _)| r.contains(x, y));
        match (far, near) {
            (true, true) if last_red => [0.5, 0., 0.25, 1.],
            (true, true) => [0.25, 0., 0.5, 1.],
            (true, false) => [0., 0., 0.5, 1.],
            (false, true) => [0.5, 0., 0., 1.],
            _ => [0., 0., 0., 1.],
        }
    }
    fn gap(self, order: Insertion) -> usize {
        if self.layout == Layout::Empty || self.old_last_red(order) == self.wanted_last_red(order) {
            0
        } else if self.layout == Layout::Mask {
            128
        } else {
            160
        }
    }
}

#[derive(Clone, Copy)]
pub struct Camera {
    pub view: Mat4,
    pub projection: Mat4,
    pub eye: Vec3,
    world: Mat4,
    kind: CameraKind,
}
impl Camera {
    fn new(kind: CameraKind) -> Self {
        let mut projection =
            Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        projection.elements[0] = 1.;
        projection.elements[5] = 1.;
        let (view, world, eye) = match kind {
            CameraKind::Rotated => {
                let view_rotation = Mat4::from_cols([
                    0., 0., 1., 0., 0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 0., 1.,
                ]);
                let inverse_rotation = Mat4::from_cols([
                    0., 0., -1., 0., 0., 1., 0., 0., 1., 0., 0., 0., 0., 0., 0., 1.,
                ]);
                let eye = Vec3::new(3., -1., 2.);
                let view = view_rotation.mul_mat4(Mat4::from_translation(-eye));
                let world = Mat4::from_translation(eye).mul_mat4(inverse_rotation);
                assert_eq!(view.mul_mat4(world), Mat4::IDENTITY);
                (view, world, eye)
            }
            CameraKind::Nonrigid => {
                projection.elements[0] = 0.5;
                (
                    Mat4::from_scale(Vec3::new(2., 1., 1.)),
                    Mat4::IDENTITY,
                    Vec3::ZERO,
                )
            }
            _ => (Mat4::IDENTITY, Mat4::IDENTITY, Vec3::ZERO),
        };
        Self {
            view,
            projection,
            eye,
            world,
            kind,
        }
    }
    fn frame(self) -> Frame {
        let mut f = if matches!(self.kind, CameraKind::Combined) {
            Frame::new(self.projection.mul_mat4(self.view), self.eye)
        } else {
            Frame::new_with_camera(self.view, self.projection, self.eye)
        };
        if matches!(self.kind, CameraKind::Jitter) {
            f.apply_subpixel_jitter([2. / SIZE as f32, 0.]).unwrap();
        }
        neutral(&mut f);
        f
    }
}

fn neutral(f: &mut Frame) {
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.post_process.tone_map = ToneMapMode::Linear;
}
fn material(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        double_sided: true,
        blend: color[3] < 1.,
        ..Default::default()
    }
}
fn draw(scene: &mut Scene, camera: Camera, rect: Rect, depth: f32, m: Material) -> Draw {
    let (mesh, center) = rect.mesh_center(depth);
    let node = scene.add_root(Node::new("rectangle")).unwrap();
    Draw::new(
        node,
        Arc::new(mesh),
        Arc::new(m),
        camera.world.mul_mat4(Mat4::from_translation(center)),
    )
    .unwrap()
    .with_shadows(NO_SHADOWS)
}
fn subject(case: Case, order: Insertion) -> Frame {
    let camera = Camera::new(case.camera);
    let mut f = camera.frame();
    if matches!(case.camera, CameraKind::Combined | CameraKind::Nonrigid) {
        assert_eq!(
            f.view_projection,
            Camera::new(CameraKind::Axis).frame().view_projection
        );
    }
    if case.layout == Layout::Cross {
        let [blue, red] = case.parts().map(|(r, d, _)| r.mesh_center(d).1);
        assert_eq!(blue, Vec3::new(-165. / 512., 0., -33. / 16.));
        assert_eq!(red, Vec3::new(7. / 8., 0., -2.));
        assert_eq!(blue.length_squared(), f32::from_bits(0x408b72c8));
        assert_eq!(red.length_squared(), 4.765625);
    }
    if case.layout == Layout::Empty {
        return f;
    }
    let mut scene = Scene::new();
    for i in order.indices() {
        let (rect, depth, color) = case.parts()[i];
        f.draws
            .push(draw(&mut scene, camera, rect, depth, material(color)));
    }
    if case.layout == Layout::Mask {
        let m = Material {
            alpha_cutoff: Some(0.5),
            ..material(GREEN)
        };
        f.draws.push(draw(&mut scene, camera, COVER, 1.5, m));
    }
    if !matches!(case.extra, Extra::None) {
        let mut extra = material([0., 1., 0., 0.5]);
        let mut mesh = MeshData::plane(0.25, 0.25).unwrap();
        match case.extra {
            Extra::Optical => {
                extra.transmission = 0.25;
            }
            Extra::Morph => {
                let count = mesh.vertices().len();
                mesh = mesh
                    .with_morph_targets(vec![MorphTarget {
                        position_deltas: vec![[0.; 3]; count],
                        ..Default::default()
                    }])
                    .unwrap();
            }
            Extra::Point => {
                mesh = MeshData::from_vertices_with_topology(
                    vec![Vertex {
                        position: Vec3::ZERO,
                        normal: Vec3::Z,
                        uv: [0., 0.],
                    }],
                    vec![0],
                    Topology::PointList,
                )
                .unwrap();
            }
            Extra::Custom | Extra::HiddenCustom => {
                let s = CustomShaderSource::new(
                    "transparent sort control",
                    "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(0.0,1.0,0.0,0.5); }",
                );
                let mut store = Store::default();
                let id = store.insert(s.clone());
                f.custom_shaders.insert(id, Arc::new(s));
                extra.unlit = false;
                extra.shading_model = ShadingModel::CustomShader(id);
            }
            Extra::None => unreachable!(),
        }
        let node = scene
            .add_root(Node::new("offscreen admission control"))
            .unwrap();
        let mut d = Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(extra),
            Mat4::from_translation(Vec3::new(10., 0., -2.)),
        )
        .unwrap()
        .with_shadows(NO_SHADOWS);
        if matches!(case.extra, Extra::Morph) {
            d = d.with_morph_weights(vec![1.]);
        }
        if matches!(case.extra, Extra::HiddenCustom) {
            f.layer_mask = 1;
            d = d.with_layer_mask(2);
        }
        f.draws.push(d);
    }
    f.validate().unwrap();
    f
}

// Independent opaque panel reference; partition screen using rectangle edges,
// not subject geometry, raster output, renderer sorting, or sampled pixels.
fn reference(case: Case, last_red: bool) -> Frame {
    let camera = Camera::new(case.camera);
    let mut f = camera.frame();
    if case.layout == Layout::Empty {
        return f;
    }
    let mut scene = Scene::new();
    let mut xs = vec![0, SIZE];
    let mut ys = vec![0, SIZE];
    for (r, _, _) in case.parts() {
        let [l, t, r, b] = r.0;
        xs.extend([l, r]);
        ys.extend([t, b]);
    }
    if case.layout == Layout::Mask {
        let [l, t, r, b] = COVER.0;
        xs.extend([l, r]);
        ys.extend([t, b]);
    }
    xs.sort_unstable();
    xs.dedup();
    ys.sort_unstable();
    ys.dedup();
    for x in xs.windows(2) {
        for y in ys.windows(2) {
            let color = case.color(x[0], y[0], last_red);
            if color == [0., 0., 0., 1.] {
                continue;
            }
            f.draws.push(draw(
                &mut scene,
                camera,
                Rect([x[0], y[0], x[1], y[1]]),
                2.,
                material(color),
            ));
        }
    }
    f
}

fn order_name(f: &Frame) -> &'static str {
    let order = f
        .draws
        .iter()
        .filter(|d| d.material.transparent())
        .filter_map(|d| {
            if d.material.base_color == RED {
                Some(1)
            } else if d.material.base_color == BLUE {
                Some(0)
            } else {
                None
            }
        })
        .collect::<Vec<_>>();
    match order.as_slice() {
        [0, 1] => "blue-red",
        [1, 0] => "red-blue",
        [] => "none",
        _ => panic!("unexpected painter subjects"),
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<u32>>,
}
impl Capture {
    fn cpu(f: &Frame, workers: usize) -> Self {
        let mut fb = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        fb.render_with_workers(f, workers).unwrap();
        Self {
            rgba: fb.pixels().as_flattened().to_vec(),
            depth: Some(fb.depth().iter().map(|d| d.to_bits()).collect()),
        }
    }
    fn gpu(image: RenderedImage) -> Self {
        assert_eq!((image.width, image.height), (SIZE, SIZE));
        Self {
            rgba: image.rgba,
            depth: None,
        }
    }
    fn pixel(&self, x: u32, y: u32) -> [u8; 4] {
        let i = 4 * (y * SIZE + x) as usize;
        self.rgba[i..i + 4].try_into().unwrap()
    }
    fn diff(&self, other: &Self) -> usize {
        assert_eq!(self.rgba.len(), (SIZE * SIZE * 4) as usize);
        assert_eq!(other.rgba.len(), self.rgba.len());
        self.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .zip(other.rgba.as_chunks::<4>().0)
            .filter(|(a, b)| a != b)
            .count()
    }
    fn save(&self, mode: &str, case: Case, order: Insertion, arm: &str) {
        if let Some(root) = std::env::var_os("TRIA_R70_TRANSPARENCY_RAW_DIR") {
            let root = PathBuf::from(root);
            let name = format!("{mode}--{}--{}--{arm}", case.name, order.name());
            let p = root.join(format!("{name}.rgba"));
            assert!(!p.exists());
            std::fs::write(p, &self.rgba).unwrap();
            if let Some(depth) = &self.depth {
                let p = root.join(format!("{name}.depth"));
                assert!(!p.exists());
                let bytes: Vec<_> = depth.iter().flat_map(|v| v.to_le_bytes()).collect();
                std::fs::write(p, bytes).unwrap();
            }
        }
    }
}

fn guard_ref(im: &Capture, case: Case, last_red: bool) {
    // The GPU camera's explicit one-pixel jitter moves screen coverage by +1;
    // the CPU uses its unjittered matrix. All rectangle edges stay integer.
    let shift = u32::from(im.depth.is_none() && matches!(case.camera, CameraKind::Jitter));
    for y in 0..SIZE {
        for x in 0..SIZE {
            let p = im.pixel(x, y);
            let c = x
                .checked_sub(shift)
                .map_or([0., 0., 0., 1.], |x| case.color(x, y, last_red));
            assert_eq!(p[3], 255);
            for (channel, v) in p[..3].iter().zip(&c[..3]) {
                let (code, margin) = if *v == 0. {
                    (0, 0)
                } else if *v == 1. {
                    (255, 0)
                } else if *v == 0.5 {
                    (188, 1)
                } else {
                    assert_eq!(*v, 0.25);
                    (137, 1)
                };
                assert!(
                    channel.abs_diff(code) <= margin,
                    "analytic reference pixel {x},{y}"
                );
            }
        }
    }
}
fn guard_subject_depth(im: &Capture, case: Case) {
    if let Some(depth) = &im.depth {
        assert_eq!(depth.len(), (SIZE * SIZE) as usize);
        for y in 0..SIZE {
            for x in 0..SIZE {
                let expected = if case.layout == Layout::Mask && COVER.contains(x, y) {
                    0.5_f32
                } else {
                    1.
                };
                assert_eq!(
                    depth[(y * SIZE + x) as usize],
                    expected.to_bits(),
                    "subject depth {x},{y}"
                );
            }
        }
    }
}

struct Row<'a> {
    mode: &'a str,
    case: Case,
    order: Insertion,
    corrected: bool,
    status: &'a str,
    ordinary_sort: &'a str,
    request_sort: &'a str,
}
fn record(
    row: Row<'_>,
    a: &Capture,
    q: &Capture,
    retry: &Capture,
    old: &Capture,
    wanted: &Capture,
) -> usize {
    let Row {
        mode,
        case,
        order,
        corrected,
        status,
        ordinary_sort,
        request_sort,
    } = row;
    guard_ref(old, case, case.old_last_red(order));
    guard_ref(wanted, case, case.wanted_last_red(order));
    guard_subject_depth(a, case);
    guard_subject_depth(q, case);
    guard_subject_depth(retry, case);
    assert_eq!(a.depth, q.depth);
    assert_eq!(q, retry, "full repeat comparison");
    assert_eq!(a.diff(old), 0, "ordinary API retains actual legacy image");
    let gap = old.diff(wanted);
    assert_eq!(
        gap,
        case.gap(order),
        "independent painter overlap separation"
    );
    let active = case.status == "applied";
    let expected = if corrected && active { wanted } else { old };
    assert_eq!(
        q.diff(expected),
        0,
        "exact requested/fallback same-backend image"
    );
    assert_eq!(status, if corrected { case.status } else { "legacy" });
    if ordinary_sort != "na" {
        let want_order = |last_red| {
            if case.layout == Layout::Empty {
                "none"
            } else if last_red {
                "blue-red"
            } else {
                "red-blue"
            }
        };
        assert_eq!(ordinary_sort, want_order(case.old_last_red(order)));
        assert_eq!(
            request_sort,
            want_order(if corrected && active {
                case.wanted_last_red(order)
            } else {
                case.old_last_red(order)
            })
        );
    }
    let unresolved = usize::from(active && gap > 0 && q.diff(wanted) != 0);
    for (arm, image) in [
        ("default", a),
        ("request", q),
        ("repeat", retry),
        ("legacy-ref", old),
        ("view-ref", wanted),
    ] {
        image.save(mode, case, order, arm);
    }
    let coverage = a
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| **p != BLACK)
        .count();
    let coverage_oracle = (0..SIZE)
        .flat_map(|y| (0..SIZE).map(move |x| case.color(x, y, false)))
        .filter(|c| *c != [0., 0., 0., 1.])
        .count();
    assert_eq!(coverage, coverage_oracle);
    assert_eq!(
        coverage,
        match case.layout {
            Layout::Empty => 0,
            Layout::Centered | Layout::EqualTie => 640,
            _ => 920,
        }
    );
    println!(
        "R70_TRANSPARENCY_ROW mode={mode} case={} insertion={} status={status} active={} gap={gap} requested_diff={} default_diff=0 coverage={coverage} old_order={ordinary_sort} requested_order={request_sort} depth={} repeat=exact unresolved={unresolved}",
        case.name,
        order.name(),
        u8::from(active),
        q.diff(wanted),
        if a.depth.is_some() { "exact" } else { "na" }
    );
    unresolved
}

pub type StageRequest = fn(&Stage, Camera, bool) -> (Frame, &'static str);
fn stage_fixture(case: Case, order: Insertion) -> Stage {
    let mut stage = Stage::default();
    stage.lights.sun = None;
    for i in order.indices() {
        let (rect, depth, color) = case.parts()[i];
        let (mesh, center) = rect.mesh_center(depth);
        let mesh = stage.meshes.insert(mesh);
        let mat = stage.materials.insert(material(color));
        let mut node = Node::new("stage painter");
        node.transform_mut().set_translation(center);
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, mesh, mat).unwrap();
        stage.set_node_shadows(node, NO_SHADOWS).unwrap();
    }
    stage
}

pub fn exercise_cpu(
    corrected: bool,
    mut request: impl FnMut(&mut Frame) -> &'static str,
    stage_request: StageRequest,
) {
    let mut unresolved = 0;
    let mut rows = 0;
    for case in CASES {
        for order in [Insertion::BlueRed, Insertion::RedBlue] {
            let f = subject(case, order);
            let mut ordinary = f.clone();
            ordinary.sort();
            let mut requested = f;
            let status = request(&mut requested);
            let a = Capture::cpu(&ordinary, 1);
            let many = Capture::cpu(&ordinary, 4);
            assert_eq!(a, many, "ordinary full worker equality");
            many.save("cpu-direct", case, order, "default-many");
            let q = Capture::cpu(&requested, 1);
            let retry = Capture::cpu(&requested, 4);
            let old = Capture::cpu(&reference(case, case.old_last_red(order)), 1);
            let wanted = Capture::cpu(&reference(case, case.wanted_last_red(order)), 1);
            unresolved += record(
                Row {
                    mode: "cpu-direct",
                    case,
                    order,
                    corrected,
                    status,
                    ordinary_sort: order_name(&ordinary),
                    request_sort: order_name(&requested),
                },
                &a,
                &q,
                &retry,
                &old,
                &wanted,
            );
            rows += 1;
        }
    }
    for case in [CASES[0], CASES[3], CASES[4]] {
        for order in [Insertion::BlueRed, Insertion::RedBlue] {
            let camera = Camera::new(CameraKind::Axis);
            let stage = stage_fixture(case, order);
            let mut prior = None;
            // First cold traversal, then settled and culling; do not re-sort
            // the Stage result, since this is a distinct extraction path.
            for cull in [false, true, true] {
                let mut ordinary = stage
                    .extract_with_camera(camera.view, camera.projection, camera.eye, cull)
                    .unwrap();
                let (mut requested, status) = stage_request(&stage, camera, cull);
                neutral(&mut ordinary);
                neutral(&mut requested);
                let a = Capture::cpu(&ordinary, 1);
                let many = Capture::cpu(&ordinary, 4);
                assert_eq!(a, many);
                let q = Capture::cpu(&requested, 1);
                let retry = Capture::cpu(&requested, 4);
                assert_eq!(q, retry);
                let now = (
                    a,
                    many,
                    q,
                    retry,
                    order_name(&ordinary),
                    order_name(&requested),
                    status,
                );
                if let Some(previous) = &prior {
                    assert_eq!(&now, previous, "cold/settled/cull exact");
                }
                prior = Some(now);
            }
            let (a, many, q, retry, ordinary_sort, request_sort, status) = prior.unwrap();
            many.save("cpu-stage", case, order, "default-many");
            let old = Capture::cpu(&reference(case, case.old_last_red(order)), 1);
            let wanted = Capture::cpu(&reference(case, case.wanted_last_red(order)), 1);
            unresolved += record(
                Row {
                    mode: "cpu-stage",
                    case,
                    order,
                    corrected,
                    status,
                    ordinary_sort,
                    request_sort,
                },
                &a,
                &q,
                &retry,
                &old,
                &wanted,
            );
            rows += 1;
        }
    }
    assert_eq!(rows, 36);
    println!("R70_TRANSPARENCY_DONE backend=cpu rows={rows} unresolved={unresolved}");
    terminal(corrected, unresolved, 14);
}

fn stat_counts(image: &RenderedImage) -> [u64; 4] {
    [
        u64::from(image.stats.instances),
        image.stats.triangles,
        u64::from(image.stats.color_draws),
        u64::from(image.stats.shadow_draws),
    ]
}
pub fn exercise_gpu(
    corrected: bool,
    mut request: impl FnMut(&mut Renderer, &Frame) -> (RenderedImage, &'static str),
) {
    let modes = [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("downlevel1", true, 1, RenderTier::WebGl2Downlevel),
    ];
    let mut rows = 0;
    let mut unresolved = 0;
    for (mode, force_tier1, samples, tier) in modes {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            force_fallback_adapter: true,
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let ad = gpu.adapter_info();
        assert_eq!(ad.backend, wgpu::Backend::Vulkan);
        assert_eq!(ad.device_type, wgpu::DeviceType::Cpu);
        assert!(ad.name.to_lowercase().contains("llvmpipe"));
        println!(
            "R70_TRANSPARENCY_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {ad:?}",
            gpu.hdr_format()
        );
        for case in CASES {
            for order in [Insertion::BlueRed, Insertion::RedBlue] {
                let f = subject(case, order);
                let ordinary = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap();
                let (requested, status) = request(&mut gpu, &f);
                let (repeat, status2) = request(&mut gpu, &f);
                assert_eq!(status, status2);
                assert_eq!(stat_counts(&ordinary), stat_counts(&requested));
                assert_eq!(stat_counts(&ordinary), stat_counts(&repeat));
                let a = Capture::gpu(ordinary);
                let q = Capture::gpu(requested);
                let retry = Capture::gpu(repeat);
                let old = Capture::gpu(
                    gpu.render_to_rgba(&reference(case, case.old_last_red(order)), SIZE, SIZE)
                        .unwrap(),
                );
                let wanted = Capture::gpu(
                    gpu.render_to_rgba(&reference(case, case.wanted_last_red(order)), SIZE, SIZE)
                        .unwrap(),
                );
                unresolved += record(
                    Row {
                        mode,
                        case,
                        order,
                        corrected,
                        status,
                        ordinary_sort: "na",
                        request_sort: "na",
                    },
                    &a,
                    &q,
                    &retry,
                    &old,
                    &wanted,
                );
                gpu.check_errors().unwrap();
                rows += 1;
            }
        }
    }
    assert_eq!(rows, 90);
    println!("R70_TRANSPARENCY_DONE backend=gpu rows={rows} unresolved={unresolved}");
    terminal(corrected, unresolved, 33);
}

fn terminal(corrected: bool, unresolved: usize, legacy_gaps: usize) {
    // A hosted baseline opts into a deliberate missing-capability terminal.
    // The retained ordinary test always asserts the precise legacy policy.
    if corrected || std::env::var_os("TRIA_R70_EXPECT_OLD_RED").is_some() {
        assert_eq!(
            unresolved, 0,
            "R70 explicit perspective view-depth ordering is absent"
        );
    } else {
        assert_eq!(
            unresolved, legacy_gaps,
            "default perspective radial order remains exact"
        );
    }
}
pub const IMAGE_SIZE: u32 = SIZE;
