//! Existing styled world-width line API: exact perspective tile width.
//! Independent camera-plane rectangles and literal whole RGBA/depth masks.
use std::sync::Arc;

use tria_camera::{CameraView, OrthographicCamera, PerspectiveCamera};
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, LineStyle, Material, NodeShadows, PickPrimitive, PointStyle, SizeUnit,
    SoftwareFramebuffer, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};

const FULL: [u32; 2] = [64, 64];
const TILE: [u32; 2] = [32, 32];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];

#[derive(Clone, Copy, PartialEq, Eq)]
enum Kind {
    H,
    V,
    Dash,
    Raw,
    Sprite,
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    offset: [u32; 2],
    size: [u32; 2],
    kind: Kind,
    ortho: bool,
    pixels: bool,
    target: bool,
    combined_only: bool,
}
const fn base(name: &'static str, kind: Kind, offset: [u32; 2], size: [u32; 2]) -> Case {
    Case {
        name,
        offset,
        size,
        kind,
        ortho: false,
        pixels: false,
        target: false,
        combined_only: false,
    }
}
const fn target(name: &'static str, kind: Kind, offset: [u32; 2]) -> Case {
    Case {
        target: true,
        ..base(name, kind, offset, TILE)
    }
}
const fn ortho(name: &'static str, offset: [u32; 2], size: [u32; 2]) -> Case {
    Case {
        ortho: true,
        ..base(name, Kind::H, offset, size)
    }
}
const fn pixels(name: &'static str, kind: Kind, offset: [u32; 2]) -> Case {
    Case {
        pixels: true,
        ..base(name, kind, offset, TILE)
    }
}
const CASES: [Case; 31] = [
    base("h-full", Kind::H, [0, 0], FULL),
    base("v-full", Kind::V, [0, 0], FULL),
    base("dash-h-full", Kind::Dash, [0, 0], FULL),
    target("h-nw", Kind::H, [0, 0]),
    target("h-ne", Kind::H, [32, 0]),
    target("h-sw", Kind::H, [0, 32]),
    target("h-se", Kind::H, [32, 32]),
    target("v-nw", Kind::V, [0, 0]),
    target("v-ne", Kind::V, [32, 0]),
    target("v-sw", Kind::V, [0, 32]),
    target("v-se", Kind::V, [32, 32]),
    target("dash-h-nw", Kind::Dash, [0, 0]),
    target("dash-h-ne", Kind::Dash, [32, 0]),
    target("dash-h-sw", Kind::Dash, [0, 32]),
    target("dash-h-se", Kind::Dash, [32, 32]),
    base("h-center", Kind::H, [16, 16], TILE),
    base("v-center", Kind::V, [16, 16], TILE),
    base("h-west", Kind::H, [0, 0], [32, 64]),
    base("h-east", Kind::H, [32, 0], [32, 64]),
    base("dash-h-center", Kind::Dash, [16, 16], TILE),
    base("dash-h-west", Kind::Dash, [0, 0], [32, 64]),
    ortho("ortho-h-full", [0, 0], FULL),
    ortho("ortho-h-nw", [0, 0], TILE),
    ortho("ortho-h-se", [32, 32], TILE),
    pixels("pixels-h-nw", Kind::H, [0, 0]),
    pixels("pixels-v-se", Kind::V, [32, 32]),
    Case {
        combined_only: true,
        ..base("combined-h-nw", Kind::H, [0, 0], TILE)
    },
    Case {
        combined_only: true,
        ..base("combined-v-se", Kind::V, [32, 32], TILE)
    },
    base("raw-h-full", Kind::Raw, [0, 0], FULL),
    base("raw-h-se", Kind::Raw, [32, 32], TILE),
    base("r72-sprite-nw", Kind::Sprite, [0, 0], TILE),
];

impl Case {
    fn depth(self) -> f32 {
        // The perspective chart uses near=1.5, far=3 and view distance=2:
        // clip Z=1 and W=2. The dyadic ratio 1/2 remains exact through
        // homogeneous clipping, independently of triangle fan order.
        let distance = 2.;
        if self.ortho {
            (distance - 1.) / (3. - 1.)
        } else {
            3. / (3. - 1.5) * (1. - 1.5 / distance)
        }
    }
    fn view(self) -> CameraView {
        let c = if self.ortho {
            OrthographicCamera::new(Vec3::ZERO, -Vec3::Z, Vec3::Y, -2., 2., -2., 2., 1., 3.)
                .unwrap()
                .snapshot()
                .unwrap()
        } else {
            PerspectiveCamera::new(
                Vec3::ZERO,
                -Vec3::Z,
                Vec3::Y,
                std::f32::consts::FRAC_PI_2,
                1.,
                1.5,
                3.,
            )
            .unwrap()
            .snapshot()
            .unwrap()
        };
        let tile = c.sub_view(FULL, self.offset, self.size).unwrap();
        let p = tile.projection_matrix().elements;
        let focal = if self.ortho { 0.5 } else { 1. };
        for (a, &index) in [0, 5].iter().enumerate() {
            assert!((p[index] - focal * 64. / self.size[a] as f32).abs() < 2e-6);
        }
        let center = tile
            .view_projection_matrix()
            .transform_vec4([0., 0., -2., 1.]);
        assert_eq!((center[2] / center[3]).to_bits(), self.depth().to_bits());
        if self.target {
            assert_eq!(p[9].abs(), 1.);
            assert_eq!(center[3], 2.);
        }
        tile
    }
    fn old_enlarged(self) -> bool {
        self.target || self.combined_only
    }
    fn wanted_enlarged(self) -> bool {
        self.combined_only
    }
    fn literal(self, x: u32, y: u32, enlarged: bool) -> ([u8; 4], f32) {
        let x = x + self.offset[0];
        let y = y + self.offset[1];
        let cross = if enlarged { 14..50 } else { 16..48 };
        let span = 16..48;
        // Old enlargement acts only perpendicular to the styled segment.
        // True world length and world dash phase never use that width term.
        let hit = match self.kind {
            Kind::H => span.contains(&x) && cross.contains(&y),
            Kind::V => span.contains(&y) && cross.contains(&x),
            Kind::Dash => ((16..24).contains(&x) || (32..40).contains(&x)) && cross.contains(&y),
            Kind::Raw => (16..48).contains(&x) && y == 32,
            Kind::Sprite => span.contains(&x) && span.contains(&y),
        };
        if hit {
            (RED, self.depth())
        } else {
            (BLACK, 1.)
        }
    }
    fn use_crop(self) -> bool {
        !self.combined_only
    }
}

fn material(case: Case, subject: bool) -> Material {
    let line = (subject && !matches!(case.kind, Kind::Raw | Kind::Sprite)).then_some(LineStyle {
        width: if case.pixels { 32. } else { 2. },
        units: if case.pixels {
            SizeUnit::Pixels
        } else {
            SizeUnit::World
        },
        dash: if case.kind == Kind::Dash { 0.5 } else { 0. },
        gap: if case.kind == Kind::Dash { 0.5 } else { 0. },
        ..Default::default()
    });
    let point = (subject && case.kind == Kind::Sprite).then_some(PointStyle {
        size: [2.; 2],
        ..Default::default()
    });
    Material {
        base_color: [1., 0., 0., 1.],
        unlit: true,
        double_sided: true,
        line,
        point,
        ..Default::default()
    }
}
fn vertex(x: f32, y: f32) -> Vertex {
    Vertex {
        position: Vec3::new(x, y, -2.),
        normal: Vec3::Z,
        uv: [0.; 2],
    }
}
fn primitive(kind: Kind) -> MeshData {
    if kind == Kind::Sprite {
        return MeshData::from_vertices_with_topology(
            vec![vertex(0., 0.)],
            vec![0],
            Topology::PointList,
        )
        .unwrap();
    }
    let ends = match kind {
        Kind::V => [vertex(0., -1.), vertex(0., 1.)],
        // Endpoints at pixel centers, not integer boundaries: independent
        // raw one-pixel line floor control, 32 pixels inclusive.
        Kind::Raw => [vertex(-31. / 32., -1. / 32.), vertex(31. / 32., -1. / 32.)],
        _ => [vertex(-1., 0.), vertex(1., 0.)],
    };
    MeshData::from_vertices_with_topology(ends.to_vec(), vec![0, 1], Topology::LineList).unwrap()
}
fn rectangles(kind: Kind, enlarged: bool) -> MeshData {
    // Independent authored triangles, never the flat-expansion result.
    // At z=-2, conventional 64x64 f=1 camera gives 16 pixels/world.
    // The old quarter width is sqrt(5)/2 times the intended world width.
    let e = if enlarged {
        (5_f64.sqrt() / 2.) as f32
    } else {
        1.
    };
    let boxes: Vec<[f32; 4]> = match kind {
        Kind::H | Kind::Sprite => vec![[-1., 1., -e, e]],
        Kind::V => vec![[-e, e, -1., 1.]],
        Kind::Dash => vec![[-1., -0.5, -e, e], [0., 0.5, -e, e]],
        Kind::Raw => vec![[-1., 1., -1. / 16., 0.]],
    };
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    for [l, r, b, t] in boxes {
        let i = vertices.len() as u32;
        vertices.extend([vertex(l, b), vertex(r, b), vertex(r, t), vertex(l, t)]);
        indices.extend([i, i + 1, i + 2, i, i + 2, i + 3]);
    }
    MeshData::from_vertices(vertices, indices).unwrap()
}
fn scene(case: Case, node: NodeId, subject: bool, enlarged: bool) -> Frame {
    let c = case.view();
    let mut f = if case.combined_only {
        Frame::new(c.view_projection_matrix(), c.eye())
    } else {
        Frame::new_with_camera(c.view_matrix(), c.projection_matrix(), c.eye())
    };
    f.clear = [0., 0., 0., 1.];
    f.lights.sun = None;
    f.ambient = [0.; 3];
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.exposure = 1.;
    let mesh = if subject {
        primitive(case.kind)
    } else {
        rectangles(case.kind, enlarged)
    };
    f.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(material(case, subject)),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        }),
    );
    f
}
fn image(f: &Frame, [w, h]: [u32; 2], workers: usize) -> SoftwareFramebuffer {
    let mut b = SoftwareFramebuffer::new(w, h).unwrap();
    b.render_with_workers(f, workers).unwrap();
    b
}
fn same(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> bool {
    a.pixels() == b.pixels()
        && a.depth()
            .iter()
            .zip(b.depth())
            .all(|(x, y)| x.to_bits() == y.to_bits())
}
fn literal(case: Case, b: &SoftwareFramebuffer, enlarged: bool) -> usize {
    let mut count = 0;
    for y in 0..case.size[1] {
        for x in 0..case.size[0] {
            let i = (y * case.size[0] + x) as usize;
            let (c, d) = case.literal(x, y, enlarged);
            assert_eq!(b.pixels()[i], c, "{} rgba {x},{y}", case.name);
            assert_eq!(
                b.depth()[i].to_bits(),
                d.to_bits(),
                "{} depth {x},{y}",
                case.name
            );
            count += usize::from(d < 1.);
        }
    }
    count
}
fn crop(case: Case, b: &SoftwareFramebuffer, full: &SoftwareFramebuffer) {
    for y in 0..case.size[1] {
        for x in 0..case.size[0] {
            let i = (y * case.size[0] + x) as usize;
            let j = ((case.offset[1] + y) * 64 + case.offset[0] + x) as usize;
            assert_eq!(
                b.pixels()[i],
                full.pixels()[j],
                "{} crop rgba {x},{y}",
                case.name
            );
            assert_eq!(
                b.depth()[i].to_bits(),
                full.depth()[j].to_bits(),
                "{} crop depth {x},{y}",
                case.name
            );
        }
    }
}
fn flat_geometry(case: Case, f: &Frame, enlarged: bool) {
    let flat = f.flat_triangles(&f.draws[0], f.unjittered_view_projection(), case.size);
    if case.kind == Kind::Raw {
        assert!(flat.is_none());
        return;
    }
    let v = flat.unwrap();
    assert_eq!(v.len(), if case.kind == Kind::Dash { 12 } else { 6 });
    let half = if enlarged { 8. * 5_f32.sqrt() } else { 16. };
    let axis = usize::from(case.kind != Kind::V); // horizontal segment width is screen Y
    let center = [32. - case.offset[0] as f32, 32. - case.offset[1] as f32];
    let mut min = f32::INFINITY;
    let mut max = f32::NEG_INFINITY;
    for c in v {
        let [x, y, z, w] = c.clip;
        assert_eq!((z / w).to_bits(), case.depth().to_bits());
        let p = [
            (x / w * 0.5 + 0.5) * case.size[0] as f32,
            (0.5 - y / w * 0.5) * case.size[1] as f32,
        ];
        min = min.min(p[axis]);
        max = max.max(p[axis]);
    }
    assert!(
        (min - (center[axis] - half)).abs() < 1e-4,
        "{} min width {min}",
        case.name
    );
    assert!(
        (max - (center[axis] + half)).abs() < 1e-4,
        "{} max width {max}",
        case.name
    );
}
fn picks(case: Case, f: &Frame, node: NodeId, enlarged: bool) -> usize {
    let p = f.pixel_picker(case.size).unwrap();
    let mut count = 0;
    let mut inside = None;
    let mut outside = None;
    let mut rim = None;
    for y in 0..case.size[1] {
        for x in 0..case.size[0] {
            let pixel = [x, y];
            let (_, d) = case.literal(x, y, enlarged);
            let hit = p.pick_pixel(pixel).unwrap();
            if case.kind == Kind::Raw {
                assert!(hit.is_none());
                // Direct viewport query also excludes raw lines, even a
                // genuinely occupied sample of the independent raw mask.
                if d < 1. && inside.is_none() {
                    inside = Some(pixel);
                }
                continue;
            }
            assert_eq!(hit.is_some(), d < 1., "{} pick {x},{y}", case.name);
            if let Some(h) = hit {
                assert_eq!(h.node, node);
                assert_eq!(h.draw, 0);
                let limit = if case.kind == Kind::Dash { 4 } else { 2 };
                assert!(matches!(h.primitive,PickPrimitive::FlatTriangle(i) if i<limit));
                assert_eq!(h.depth.to_bits(), d.to_bits());
                count += 1;
                inside.get_or_insert(pixel);
            } else {
                outside.get_or_insert(pixel);
            }
            if case.target && case.literal(x, y, false) != case.literal(x, y, true) {
                rim.get_or_insert(pixel);
            }
        }
    }
    assert!(inside.is_some());
    if case.target {
        assert!(rim.is_some());
    }
    for q in [inside, outside, rim].into_iter().flatten() {
        assert_eq!(
            f.pick_pixel(q, case.size).unwrap(),
            p.pick_pixel(q).unwrap()
        );
    }
    count
}
fn dump(case: Case, arm: &str, b: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R73_LINE_RAW_DIR") {
        let dir = std::path::Path::new(&dir);
        std::fs::create_dir_all(dir).unwrap();
        let rgba: Vec<_> = b.pixels().iter().flatten().copied().collect();
        let depth: Vec<_> = b.depth().iter().flat_map(|d| d.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{}--{arm}.rgba", case.name)), rgba).unwrap();
        std::fs::write(dir.join(format!("{}--{arm}.depth", case.name)), depth).unwrap();
    }
}

#[test]
fn r73_world_line_perspective_subviews_preserve_projected_width() {
    let node = Scene::new().add_root(Node::new("world line")).unwrap();
    let full_h = image(&scene(CASES[0], node, false, false), FULL, 1);
    let full_v = image(&scene(CASES[1], node, false, false), FULL, 1);
    let full_dash = image(&scene(CASES[2], node, false, false), FULL, 1);
    let full_ortho = image(&scene(CASES[21], node, false, false), FULL, 1);
    let full_raw = image(&scene(CASES[28], node, false, false), FULL, 1);
    assert_eq!(literal(CASES[0], &full_h, false), 1024);
    assert_eq!(literal(CASES[1], &full_v, false), 1024);
    assert_eq!(literal(CASES[2], &full_dash, false), 512);
    assert_eq!(literal(CASES[21], &full_ortho, false), 1024);
    assert_eq!(literal(CASES[28], &full_raw, false), 32);
    let mut unresolved = 0;
    for case in CASES {
        let f = scene(case, node, true, false);
        let wanted_frame = scene(case, node, false, case.wanted_enlarged());
        let legacy_frame = scene(case, node, false, case.old_enlarged());
        let one = image(&f, case.size, 1);
        let four = image(&f, case.size, 4);
        let wanted = image(&wanted_frame, case.size, 1);
        let wanted4 = image(&wanted_frame, case.size, 4);
        let legacy = image(&legacy_frame, case.size, 1);
        let legacy4 = image(&legacy_frame, case.size, 4);
        let want_count = literal(case, &wanted, case.wanted_enlarged());
        let old_count = literal(case, &legacy, case.old_enlarged());
        assert!(same(&one, &four) && same(&wanted, &wanted4) && same(&legacy, &legacy4));
        if case.use_crop() {
            let full = if case.ortho {
                &full_ortho
            } else {
                match case.kind {
                    Kind::V => &full_v,
                    Kind::Dash => &full_dash,
                    Kind::Raw => &full_raw,
                    _ => &full_h,
                }
            };
            crop(case, &wanted, full);
        }
        let is_wanted = same(&one, &wanted);
        let is_old = same(&one, &legacy);
        let diff = one
            .pixels()
            .iter()
            .zip(wanted.pixels())
            .filter(|(a, b)| a != b)
            .count();
        let depth_diff = one
            .depth()
            .iter()
            .zip(wanted.depth())
            .filter(|(a, b)| a.to_bits() != b.to_bits())
            .count();
        if case.target {
            let expected = if case.kind == Kind::Dash {
                (128, 144)
            } else {
                (256, 288)
            };
            assert_eq!((want_count, old_count), expected);
            assert_ne!(is_old, is_wanted, "{}", case.name);
            assert_eq!(diff, if is_old { old_count - want_count } else { 0 });
            assert_eq!(depth_diff, diff);
            unresolved += usize::from(is_old);
        } else {
            assert!(is_wanted && is_old, "{}", case.name);
            assert_eq!((diff, depth_diff), (0, 0));
        }
        let enlarged = case.combined_only || case.target && is_old;
        let actual = literal(case, &one, enlarged);
        flat_geometry(case, &f, enlarged);
        let count = picks(case, &f, node, enlarged);
        assert_eq!(count, if case.kind == Kind::Raw { 0 } else { actual });
        for (arm, b) in [
            ("subject1", &one),
            ("subject4", &four),
            ("wanted-ref1", &wanted),
            ("wanted-ref4", &wanted4),
            ("legacy-ref1", &legacy),
            ("legacy-ref4", &legacy4),
        ] {
            dump(case, arm, b);
        }
        println!(
            "R73_LINE_ROW case={} target={} want={} legacy={} actual={} color_diff={} depth_diff={} picks={} worker_exact=true crop_checked={} extent=true analytic=true",
            case.name,
            u8::from(case.target),
            want_count,
            old_count,
            actual,
            diff,
            depth_diff,
            count,
            case.use_crop()
        );
    }
    println!("R73_LINE_DONE rows={} unresolved={unresolved}", CASES.len());
    assert_eq!(
        unresolved, 0,
        "R73 world-width perspective line is expanded by the subview shift"
    );
}
