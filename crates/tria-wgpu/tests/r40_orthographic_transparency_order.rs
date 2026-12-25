//! R40 test-only, ordinary orthographic transparent draw-center ordering.
//! Independently baked disjoint panels and exact compensated VP pairs.
//! Not per-triangle/OIT, custom shader, or general perspective parity.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SoftwareFramebuffer, Stage, ToneMapMode};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const FAR: Rect = Rect([20, 24, 44, 40]);
const NEAR: Rect = Rect([36, 24, 52, 40]);
const PARTS: [Rect; 3] = [
    Rect([20, 24, 36, 40]),
    Rect([36, 24, 44, 40]),
    Rect([44, 24, 52, 40]),
];
const TIE_BLUE: Rect = Rect([20, 24, 36, 40]);
const TIE_RED: Rect = Rect([28, 24, 44, 40]);
const TIE_PARTS: [Rect; 3] = [
    Rect([20, 24, 28, 40]),
    Rect([28, 24, 36, 40]),
    Rect([36, 24, 44, 40]),
];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy)]
struct Rect([u32; 4]);

impl Rect {
    fn contains(self, x: u32, y: u32) -> bool {
        let [left, top, right, bottom] = self.0;
        (left..right).contains(&x) && (top..bottom).contains(&y)
    }

    fn mesh_and_center(self, camera: Camera, depth: f32) -> (MeshData, Vec3) {
        let [left, top, right, bottom] = self.0.map(|v| v as f32);
        let span = if camera.perspective { depth } else { 4.0 };
        let unit = 2.0 / SIZE as f32;
        let center = Vec3::new(
            ((left + right) * 0.5 * unit - 1.0) * span,
            (1.0 - (top + bottom) * 0.5 * unit) * span,
            -depth,
        );
        let mesh =
            MeshData::plane((right - left) * unit * span, (bottom - top) * unit * span).unwrap();
        (mesh, center)
    }
}

#[derive(Clone, Copy)]
enum Orientation {
    Axis,
    Rotated,
}

impl Orientation {
    fn name(self) -> &'static str {
        match self {
            Self::Axis => "axis",
            Self::Rotated => "rotated",
        }
    }

    fn transforms(self) -> (Mat4, Mat4, Vec3) {
        match self {
            Self::Axis => (Mat4::IDENTITY, Mat4::IDENTITY, Vec3::Z),
            Self::Rotated => {
                // Camera rows right=-Z, up=Y, back=X; exact 90 degree
                // right-handed rotation, not approximate trig coefficients.
                let view = Mat4::from_cols([
                    0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0,
                ]);
                let inverse = Mat4::from_cols([
                    0.0, 0.0, -1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0,
                ]);
                assert_eq!(view.mul_mat4(inverse), Mat4::IDENTITY);
                (view, inverse, Vec3::X)
            }
        }
    }
}

#[derive(Clone, Copy)]
struct Camera {
    view: Mat4,
    projection: Mat4,
    eye: Vec3,
    world_from_camera: Mat4,
    separate: bool,
    perspective: bool,
    parallel: Option<Vec3>,
}

impl Camera {
    fn canonical(orientation: Orientation, shifted: bool) -> Self {
        let (view, world_from_camera, back) = orientation.transforms();
        let shift = if shifted { 2.0 } else { 0.0 };
        let eye = world_from_camera
            .transform_point(Vec3::new(shift, 0.0, 0.0))
            .unwrap();
        let view = Mat4::from_translation(Vec3::new(-shift, 0.0, 0.0)).mul_mat4(view);
        let projection =
            Mat4::orthographic_rh_zo(-4.0 - shift, 4.0 - shift, -4.0, 4.0, 0.0, 4.0).unwrap();
        Self {
            view,
            projection,
            eye,
            world_from_camera,
            separate: true,
            perspective: false,
            parallel: Some(back),
        }
    }

    fn combined() -> Self {
        Self {
            separate: false,
            parallel: None,
            ..Self::canonical(Orientation::Axis, false)
        }
    }

    fn custom() -> Self {
        // Same represented VP, but separate nonrigid view and compensated
        // projection. Do not reinterpret custom camera depth semantics.
        Self {
            view: Mat4::from_scale(Vec3::new(2.0, 1.0, 1.0)),
            projection: Mat4::orthographic_rh_zo(-8.0, 8.0, -4.0, 4.0, 0.0, 4.0).unwrap(),
            parallel: None,
            ..Self::canonical(Orientation::Axis, false)
        }
    }

    fn perspective() -> Self {
        let mut projection =
            Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, 0.5, 8.0).unwrap();
        projection.elements[0] = 1.0;
        projection.elements[5] = 1.0;
        Self {
            projection,
            perspective: true,
            parallel: None,
            ..Self::canonical(Orientation::Axis, false)
        }
    }

    fn vp(self) -> Mat4 {
        self.projection.mul_mat4(self.view)
    }

    fn frame(self) -> Frame {
        let mut frame = if self.separate {
            Frame::new_with_camera(self.view, self.projection, self.eye)
        } else {
            Frame::new(self.vp(), self.eye)
        };
        assert_eq!(frame.view_projection, self.vp());
        assert_eq!(frame.orthographic_mesh_view_direction(), self.parallel);
        neutral(&mut frame);
        frame
    }

    fn far_depth(self) -> f32 {
        if self.perspective { 33.0 / 16.0 } else { 2.25 }
    }
}

fn neutral(frame: &mut Frame) {
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
}

fn material(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        double_sided: true,
        blend: color[3] < 1.0,
        ..Default::default()
    }
}

#[derive(Clone, Copy)]
enum Order {
    BlueRed,
    RedBlue,
}

impl Order {
    fn indices(self) -> [usize; 2] {
        match self {
            Self::BlueRed => [0, 1],
            Self::RedBlue => [1, 0],
        }
    }

    fn name(self) -> &'static str {
        match self {
            Self::BlueRed => "blue_red",
            Self::RedBlue => "red_blue",
        }
    }
}

#[derive(Clone, Copy)]
enum Subject {
    Transparent,
    Tie,
    Opaque,
}

fn subject_parts(camera: Camera, subject: Subject) -> [(Rect, f32, [f32; 4]); 2] {
    let (blue, red, far, near, alpha) = match subject {
        Subject::Transparent => (FAR, NEAR, camera.far_depth(), 2.0, 0.5),
        Subject::Tie => (TIE_BLUE, TIE_RED, 2.25, 2.25, 0.5),
        Subject::Opaque => (FAR, NEAR, 2.25, 2.0, 1.0),
    };
    [
        (blue, far, [0.0, 0.0, 1.0, alpha]),
        (red, near, [1.0, 0.0, 0.0, alpha]),
    ]
}

fn draw(node: NodeId, camera: Camera, rect: Rect, depth: f32, color: [f32; 4]) -> Draw {
    let (mesh, center) = rect.mesh_and_center(camera, depth);
    let model = camera
        .world_from_camera
        .mul_mat4(Mat4::from_translation(center));
    Draw::new(node, Arc::new(mesh), Arc::new(material(color)), model).unwrap()
}

fn direct(camera: Camera, order: Order, subject: Subject, ids: [NodeId; 2]) -> Frame {
    let mut frame = camera.frame();
    let parts = subject_parts(camera, subject);
    for i in order.indices() {
        let (rect, depth, color) = parts[i];
        frame.draws.push(draw(ids[i], camera, rect, depth, color));
    }
    frame
}

fn sort_name(frame: &Frame, ids: [NodeId; 2]) -> &'static str {
    assert_eq!(frame.draws.len(), 2);
    if frame.draws[0].node == ids[0] && frame.draws[1].node == ids[1] {
        "blue_red"
    } else {
        assert_eq!(frame.draws[0].node, ids[1]);
        assert_eq!(frame.draws[1].node, ids[0]);
        "red_blue"
    }
}

#[derive(Clone, Copy)]
enum Reference {
    Desired,
    Legacy,
    Tie(Order),
    Opaque,
}

impl Reference {
    fn panels(self) -> [Rect; 3] {
        if matches!(self, Self::Tie(_)) {
            TIE_PARTS
        } else {
            PARTS
        }
    }

    fn colors(self) -> [[f32; 4]; 3] {
        let last_red = !matches!(self, Self::Legacy | Self::Tie(Order::RedBlue));
        let overlap = if last_red {
            [0.5, 0.0, 0.25, 1.0]
        } else {
            [0.25, 0.0, 0.5, 1.0]
        };
        if matches!(self, Self::Opaque) {
            [
                [0.0, 0.0, 1.0, 1.0],
                [1.0, 0.0, 0.0, 1.0],
                [1.0, 0.0, 0.0, 1.0],
            ]
        } else {
            [[0.0, 0.0, 0.5, 1.0], overlap, [0.5, 0.0, 0.0, 1.0]]
        }
    }

    fn coverage(self) -> usize {
        if matches!(self, Self::Tie(_)) {
            384
        } else {
            512
        }
    }

    fn probe(self) -> (u32, u32) {
        if matches!(self, Self::Tie(_)) {
            (32, 32)
        } else {
            (40, 32)
        }
    }
}

fn reference(camera: Camera, kind: Reference, ids: [NodeId; 3]) -> Frame {
    let mut frame = camera.frame();
    let depth = if camera.perspective { 2.0 } else { 1.0 };
    for ((rect, color), node) in kind.panels().into_iter().zip(kind.colors()).zip(ids) {
        frame.draws.push(draw(node, camera, rect, depth, color));
    }
    frame
}

struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<f32>>,
}

impl Capture {
    fn pixel(&self, (x, y): (u32, u32)) -> [u8; 4] {
        let offset = ((y * SIZE + x) * 4) as usize;
        self.rgba[offset..offset + 4].try_into().unwrap()
    }

    fn coverage(&self) -> usize {
        assert_eq!(self.rgba.len(), (SIZE * SIZE * 4) as usize);
        self.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| **p != BLACK)
            .count()
    }

    fn diff(&self, other: &Self) -> usize {
        assert_eq!(self.rgba.len(), other.rgba.len());
        self.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .zip(other.rgba.as_chunks::<4>().0)
            .filter(|(a, b)| a != b)
            .count()
    }

    fn depth_guard(&self, opaque: bool) {
        if let Some(depth) = &self.depth {
            assert_eq!(depth.len(), (SIZE * SIZE) as usize);
            for y in 0..SIZE {
                for x in 0..SIZE {
                    let expected = if opaque && NEAR.contains(x, y) {
                        0.5
                    } else if opaque && FAR.contains(x, y) {
                        0.5625
                    } else {
                        1.0
                    };
                    assert_eq!(depth[(y * SIZE + x) as usize], expected, "subject depth");
                }
            }
        }
    }

    fn geometry(&self) -> &'static str {
        if self.depth.is_some() { "exact" } else { "na" }
    }
}

fn analytic_code(v: f32) -> u8 {
    // Independent exact chosen display-code approximations; allow one code
    // of rounding on this analytic control only, never image comparisons.
    if v == 0.0 {
        0
    } else if v == 0.25 {
        137
    } else if v == 0.5 {
        188
    } else {
        assert_eq!(v, 1.0);
        255
    }
}

fn reference_guard(actual: &Capture, kind: Reference) {
    let panels = kind.panels();
    let colors = kind.colors();
    assert_eq!(actual.coverage(), kind.coverage(), "reference union");
    for y in 0..SIZE {
        for x in 0..SIZE {
            let expected = panels.iter().position(|p| p.contains(x, y));
            let pixel = actual.pixel((x, y));
            if let Some(i) = expected {
                assert_eq!(pixel[3], 255);
                for (v, p) in colors[i][..3].iter().zip(&pixel[..3]) {
                    let code = analytic_code(*v);
                    if code == 0 || code == 255 {
                        assert_eq!(*p, code, "reference color {x},{y}");
                    } else {
                        assert!(p.abs_diff(code) <= 1, "reference color {x},{y}");
                    }
                }
            } else {
                assert_eq!(pixel, BLACK, "reference exterior");
            }
        }
    }
}

fn capture_cpu(frame: &Frame) -> Capture {
    let mut one = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    one.render_with_workers(frame, 1).unwrap();
    let mut many = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    many.render_with_workers(frame, 4).unwrap();
    assert_eq!(one.pixels(), many.pixels(), "worker-budget full color");
    assert_eq!(one.depth(), many.depth(), "worker-budget full depth");
    Capture {
        rgba: one.pixels().as_flattened().to_vec(),
        depth: Some(one.depth().to_vec()),
    }
}

#[derive(Clone, Copy)]
struct Nodes {
    subject: [NodeId; 2],
    reference: [NodeId; 3],
}

impl Nodes {
    fn new() -> Self {
        let mut scene = Scene::new();
        let five = ["blue", "red", "ref blue", "ref overlap", "ref red"]
            .map(|name| scene.add_root(Node::new(name)).unwrap());
        Self {
            subject: [five[0], five[1]],
            reference: [five[2], five[3], five[4]],
        }
    }
}

struct Row {
    mode: String,
    path: &'static str,
    camera: &'static str,
    order: Order,
    repeats: usize,
    pair_diff: usize,
}

fn witness(
    row: &Row,
    camera: Camera,
    subject: &Capture,
    sorting: &str,
    nodes: Nodes,
    render: &mut impl FnMut(&Frame) -> Capture,
    failures: &mut Vec<String>,
) {
    let desired = render(&reference(camera, Reference::Desired, nodes.reference));
    let legacy = render(&reference(camera, Reference::Legacy, nodes.reference));
    reference_guard(&desired, Reference::Desired);
    reference_guard(&legacy, Reference::Legacy);
    let separation = desired.diff(&legacy);
    assert_eq!(separation, 128, "independent overlap-only references");
    subject.depth_guard(false);
    assert_eq!(subject.coverage(), 512, "subject union");
    // Exclusive and exterior areas independently unaffected regardless of
    // the transparent overlap order.
    for y in 0..SIZE {
        for x in 0..SIZE {
            if !PARTS[1].contains(x, y) {
                assert_eq!(
                    subject.pixel((x, y)),
                    desired.pixel((x, y)),
                    "exclusive/exterior"
                );
            }
        }
    }
    let diff = subject.diff(&desired);
    let old = subject.diff(&legacy);
    assert_eq!(row.pair_diff, diff, "same-VP image pair difference");
    let probe = Reference::Desired.probe();
    println!(
        "R40_ORTHO_TRANSPARENCY_WITNESS {} path={} camera={} order={} repeats={} pair_diff={} diff={diff} legacy_diff={old} separation={separation} coverage={} actual={:?} desired={:?} legacy={:?} sorting={sorting} depth={} worker={}",
        row.mode,
        row.path,
        row.camera,
        row.order.name(),
        row.repeats,
        row.pair_diff,
        subject.coverage(),
        subject.pixel(probe),
        desired.pixel(probe),
        legacy.pixel(probe),
        subject.geometry(),
        subject.geometry()
    );
    if diff != 0 {
        failures.push(format!(
            "{} {} {} {}",
            row.mode,
            row.path,
            row.camera,
            row.order.name()
        ));
    }
}

fn control(
    row: &Row,
    camera: Camera,
    actual: &Capture,
    sorting: &str,
    kind: Reference,
    nodes: Nodes,
    render: &mut impl FnMut(&Frame) -> Capture,
) {
    let expected = render(&reference(camera, kind, nodes.reference));
    reference_guard(&expected, kind);
    actual.depth_guard(matches!(kind, Reference::Opaque));
    let diff = actual.diff(&expected);
    assert_eq!(diff, 0, "independent control image {}", row.camera);
    let name = match kind {
        Reference::Desired => "desired",
        Reference::Legacy => "legacy",
        Reference::Tie(_) => "tie",
        Reference::Opaque => "opaque",
    };
    println!(
        "R40_ORTHO_TRANSPARENCY_CONTROL {} path={} camera={} order={} repeats={} reference={name} diff={diff} coverage={} center={:?} sorting={sorting} depth={} worker={}",
        row.mode,
        row.path,
        row.camera,
        row.order.name(),
        row.repeats,
        actual.coverage(),
        actual.pixel(kind.probe()),
        actual.geometry(),
        actual.geometry()
    );
}

fn direct_capture(
    camera: Camera,
    order: Order,
    subject: Subject,
    nodes: Nodes,
    cpu: bool,
    render: &mut impl FnMut(&Frame) -> Capture,
) -> (Capture, &'static str) {
    let mut frame = direct(camera, order, subject, nodes.subject);
    assert_eq!(sort_name(&frame, nodes.subject), order.name());
    let sorting = if cpu {
        frame.sort();
        sort_name(&frame, nodes.subject)
    } else {
        // Submit unsorted on the actual GPU. Its independent scene sorter
        // must determine the correct order; a CPU-sort cannot hide a bug.
        "na"
    };
    let capture = render(&frame);
    (capture, sorting)
}

fn direct_cases(
    mode: &str,
    cpu: bool,
    render: &mut impl FnMut(&Frame) -> Capture,
    failures: &mut Vec<String>,
) {
    let nodes = Nodes::new();
    for orientation in [Orientation::Axis, Orientation::Rotated] {
        let base = Camera::canonical(orientation, false);
        let shifted = Camera::canonical(orientation, true);
        assert_eq!(base.vp(), shifted.vp(), "compensated exact VP");
        for order in [Order::BlueRed, Order::RedBlue] {
            let (a, a_sorting) =
                direct_capture(base, order, Subject::Transparent, nodes, cpu, render);
            let (b, b_sorting) =
                direct_capture(shifted, order, Subject::Transparent, nodes, cpu, render);
            assert_eq!(a.depth, b.depth, "same VP subject depth");
            let row = Row {
                mode: mode.to_owned(),
                path: "direct",
                camera: orientation.name(),
                order,
                repeats: 1,
                pair_diff: a.diff(&b),
            };
            witness(&row, base, &a, a_sorting, nodes, render, failures);
            let camera_name = if matches!(orientation, Orientation::Axis) {
                "axis_shift"
            } else {
                "rotated_shift"
            };
            let row = Row {
                camera: camera_name,
                ..row
            };
            control(
                &row,
                shifted,
                &b,
                b_sorting,
                Reference::Desired,
                nodes,
                render,
            );
        }
    }

    let original = Camera::canonical(Orientation::Axis, false);
    assert_eq!(Camera::combined().vp(), original.vp());
    assert_eq!(Camera::custom().vp(), original.vp());
    for (name, camera) in [
        ("combined", Camera::combined()),
        ("custom", Camera::custom()),
        ("perspective", Camera::perspective()),
    ] {
        for order in [Order::BlueRed, Order::RedBlue] {
            let (actual, sorting) =
                direct_capture(camera, order, Subject::Transparent, nodes, cpu, render);
            let row = Row {
                mode: mode.to_owned(),
                path: "direct",
                camera: name,
                order,
                repeats: 1,
                pair_diff: 0,
            };
            control(
                &row,
                camera,
                &actual,
                sorting,
                Reference::Legacy,
                nodes,
                render,
            );
        }
    }

    for order in [Order::BlueRed, Order::RedBlue] {
        let (actual, sorting) = direct_capture(original, order, Subject::Tie, nodes, cpu, render);
        let row = Row {
            mode: mode.to_owned(),
            path: "direct",
            camera: "tie",
            order,
            repeats: 1,
            pair_diff: 0,
        };
        // Equal both eye distances and parallel depths: original input tie.
        control(
            &row,
            original,
            &actual,
            sorting,
            Reference::Tie(order),
            nodes,
            render,
        );
    }
    for (name, camera) in [
        ("opaque_axis", original),
        ("opaque_shift", Camera::canonical(Orientation::Axis, true)),
    ] {
        let order = Order::RedBlue;
        let (actual, _) = direct_capture(camera, order, Subject::Opaque, nodes, cpu, render);
        let row = Row {
            mode: mode.to_owned(),
            path: "direct",
            camera: name,
            order,
            repeats: 1,
            pair_diff: 0,
        };
        control(
            &row,
            camera,
            &actual,
            "na",
            Reference::Opaque,
            nodes,
            render,
        );
    }
}

fn stage_capture(camera: Camera, order: Order) -> (Capture, &'static str) {
    let mut stage = Stage::default();
    stage.post_process.tone_map = ToneMapMode::Linear;
    let parts = subject_parts(camera, Subject::Transparent);
    let mut ids = [None; 2];
    for i in order.indices() {
        let (rect, depth, color) = parts[i];
        let (mesh, center) = rect.mesh_and_center(camera, depth);
        let mesh = stage.meshes.insert(mesh);
        let mat = stage.materials.insert(material(color));
        let mut node = Node::new(if i == 0 { "blue" } else { "red" });
        node.transform_mut().set_translation(center);
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, mesh, mat).unwrap();
        ids[i] = Some(node);
    }
    let ids = ids.map(Option::unwrap);
    let mut prior: Option<(Capture, &'static str)> = None;
    // Cold extraction, then settled/reuse; also exercise both cull settings.
    // Do not re-sort the Stage output: Stage has its own internal key path.
    for cull in [false, true, true] {
        let mut frame = stage
            .extract_with_camera(camera.view, camera.projection, camera.eye, cull)
            .unwrap();
        assert_eq!(frame.view_projection, camera.vp());
        assert_eq!(frame.orthographic_mesh_view_direction(), camera.parallel);
        neutral(&mut frame);
        let sorting = sort_name(&frame, ids);
        let capture = capture_cpu(&frame);
        if let Some((previous, previous_sort)) = &prior {
            assert_eq!(sorting, *previous_sort, "cold/settled/cull sort");
            assert_eq!(capture.rgba, previous.rgba, "cold/settled/cull color");
            assert_eq!(capture.depth, previous.depth, "cold/settled/cull depth");
        }
        prior = Some((capture, sorting));
    }
    prior.unwrap()
}

fn stage_cases(failures: &mut Vec<String>) {
    let base = Camera::canonical(Orientation::Axis, false);
    let shifted = Camera::canonical(Orientation::Axis, true);
    assert_eq!(base.vp(), shifted.vp());
    let nodes = Nodes::new();
    for order in [Order::BlueRed, Order::RedBlue] {
        let (a, a_sorting) = stage_capture(base, order);
        let (b, b_sorting) = stage_capture(shifted, order);
        assert_eq!(a.depth, b.depth);
        let row = Row {
            mode: "CPU".to_owned(),
            path: "stage",
            camera: "axis",
            order,
            repeats: 3,
            pair_diff: a.diff(&b),
        };
        witness(&row, base, &a, a_sorting, nodes, &mut capture_cpu, failures);
        let row = Row {
            camera: "axis_shift",
            ..row
        };
        control(
            &row,
            shifted,
            &b,
            b_sorting,
            Reference::Desired,
            nodes,
            &mut capture_cpu,
        );
    }
}

#[test]
fn cpu_canonical_orthographic_transparency_is_view_depth_ordered() {
    let mut failures = Vec::new();
    direct_cases("CPU", true, &mut capture_cpu, &mut failures);
    stage_cases(&mut failures);
    println!(
        "R40_ORTHO_TRANSPARENCY_SUMMARY CPU witnesses=6 controls=16 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R40 orthographic transparent camera pan changed depth order {failures:#?}"
    );
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_canonical_orthographic_transparency_is_view_depth_ordered() {
    let mut failures = Vec::new();
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if std::env::var_os("TRIA_R40_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R40_ORTHO_TRANSPARENCY_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        let mut render = |frame: &Frame| Capture {
            rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
            depth: None,
        };
        direct_cases(&mode, false, &mut render, &mut failures);
        gpu.check_errors().unwrap();
    }
    println!(
        "R40_ORTHO_TRANSPARENCY_SUMMARY GPU witnesses=12 controls=42 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R40 orthographic transparent camera pan changed depth order {failures:#?}"
    );
}
