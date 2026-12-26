//! Existing world-sized sprite API: exact perspective tile extent and pixel picking.
//! Independent authored camera-facing triangles and literal full RGBA/depth masks.
use std::sync::Arc;

use tria_camera::{CameraView, OrthographicCamera, PerspectiveCamera};
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, Material, NodeShadows, PickPrimitive, PointStyle,
    SizeUnit, SoftwareFramebuffer, Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};

const FULL: [u32; 2] = [64, 64];
const TILE: [u32; 2] = [32, 32];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const PALETTE: [[u8; 4]; 4] = [RED, [0, 255, 0, 255], [0, 0, 255, 255], [255, 255, 0, 255]];

#[derive(Clone, Copy, PartialEq, Eq)]
enum Kind {
    World,
    Pixels,
    Raw,
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    offset: [u32; 2],
    size: [u32; 2],
    ortho: bool,
    kind: Kind,
    target: bool,
    combined_only: bool,
}
const fn base(name: &'static str, offset: [u32; 2], size: [u32; 2]) -> Case {
    Case {
        name,
        offset,
        size,
        ortho: false,
        kind: Kind::World,
        target: false,
        combined_only: false,
    }
}
const fn target(name: &'static str, offset: [u32; 2]) -> Case {
    Case {
        target: true,
        ..base(name, offset, TILE)
    }
}
const fn ortho(name: &'static str, offset: [u32; 2], size: [u32; 2]) -> Case {
    Case {
        ortho: true,
        ..base(name, offset, size)
    }
}
const fn pixels(name: &'static str, offset: [u32; 2], size: [u32; 2]) -> Case {
    Case {
        kind: Kind::Pixels,
        ..base(name, offset, size)
    }
}
const CASES: [Case; 20] = [
    base("perspective-full", [0, 0], FULL),
    target("perspective-nw", [0, 0]),
    target("perspective-ne", [32, 0]),
    target("perspective-sw", [0, 32]),
    target("perspective-se", [32, 32]),
    base("perspective-center", [16, 16], TILE),
    base("perspective-west", [0, 0], [32, 64]),
    base("perspective-east", [32, 0], [32, 64]),
    ortho("orthographic-full", [0, 0], FULL),
    ortho("orthographic-nw", [0, 0], TILE),
    ortho("orthographic-ne", [32, 0], TILE),
    ortho("orthographic-sw", [0, 32], TILE),
    ortho("orthographic-se", [32, 32], TILE),
    pixels("pixels-full", [0, 0], FULL),
    pixels("pixels-nw", [0, 0], TILE),
    pixels("pixels-ne", [32, 0], TILE),
    pixels("pixels-sw", [0, 32], TILE),
    pixels("pixels-se", [32, 32], TILE),
    Case {
        combined_only: true,
        ..base("combined-only-nw", [0, 0], TILE)
    },
    Case {
        kind: Kind::Raw,
        ..base("raw-point-se", [32, 32], TILE)
    },
];

impl Case {
    fn depth(self) -> f32 {
        if self.ortho { 0.5 } else { 0.75 }
    }
    fn view(self) -> CameraView {
        let camera = if self.ortho {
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
                1.,
                3.,
            )
            .unwrap()
            .snapshot()
            .unwrap()
        };
        let p = camera.projection_matrix().elements;
        let expected = if self.ortho { 0.5 } else { 1. };
        assert!((p[0] - expected).abs() < 1e-6 && (p[5] - expected).abs() < 1e-6);
        let tile = camera.sub_view(FULL, self.offset, self.size).unwrap();
        // A tight representation guard, not a fit to the observed render:
        // each crop scales the projected world half extent by its pixel span.
        let p = tile.projection_matrix().elements;
        for (axis, &index) in [0, 5].iter().enumerate() {
            let diag = expected * 64. / self.size[axis] as f32;
            assert!((p[index] - diag).abs() < 2e-6);
        }
        let center = tile
            .view_projection_matrix()
            .transform_vec4([0., 0., -2., 1.]);
        let expected_x = 2. * (32. - self.offset[0] as f32) / self.size[0] as f32 - 1.;
        let expected_y = 1. - 2. * (32. - self.offset[1] as f32) / self.size[1] as f32;
        assert!((center[0] / center[3] - expected_x).abs() < 1e-6);
        assert!((center[1] / center[3] - expected_y).abs() < 1e-6);
        assert_eq!((center[2] / center[3]).to_bits(), self.depth().to_bits());
        if self.target {
            assert_eq!(p[9].abs(), 1.);
            assert_eq!(center[3], 2.);
        }
        tile
    }

    // A 32px intended square has analytic integer edges 16 and 48 in
    // the full viewport. The old quarter row norm sqrt5 produces the
    // represented enlarged square with edges ~14.111 and 49.889.
    // Neither fractional edge is close to a pixel center.
    fn old_enlarged(self) -> bool {
        self.target || self.combined_only
    }
    fn wanted_enlarged(self) -> bool {
        self.combined_only
    }
    fn literal(self, x: u32, y: u32, enlarged: bool) -> ([u8; 4], f32) {
        let x = x + self.offset[0];
        let y = y + self.offset[1];
        if self.kind == Kind::Raw {
            return if [x, y] == [32, 32] {
                (RED, self.depth())
            } else {
                (BLACK, 1.)
            };
        }
        let range = if enlarged { 14..50 } else { 16..48 };
        if range.contains(&x) && range.contains(&y) {
            let k = usize::from(x >= 32) + 2 * usize::from(y >= 32);
            (PALETTE[k], self.depth())
        } else {
            (BLACK, 1.)
        }
    }
}

fn material(kind: Kind, sprite: bool) -> Material {
    let texture = (kind != Kind::Raw).then(|| {
        Arc::new(
            Texture::new(2, 2, PALETTE.into_iter().flatten().collect())
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
        )
    });
    let point = if sprite && kind != Kind::Raw {
        Some(PointStyle {
            size: if kind == Kind::Pixels {
                [32.; 2]
            } else {
                [2.; 2]
            },
            units: if kind == Kind::Pixels {
                SizeUnit::Pixels
            } else {
                SizeUnit::World
            },
            ..Default::default()
        })
    } else {
        None
    };
    Material {
        base_color: if kind == Kind::Raw {
            [1., 0., 0., 1.]
        } else {
            [1.; 4]
        },
        texture,
        point,
        unlit: true,
        double_sided: true,
        ..Default::default()
    }
}
fn point() -> MeshData {
    MeshData::from_vertices_with_topology(
        vec![Vertex {
            position: Vec3::new(0., 0., -2.),
            normal: Vec3::Z,
            uv: [0.; 2],
        }],
        vec![0],
        Topology::PointList,
    )
    .unwrap()
}
fn authored_quad(kind: Kind, enlarged: bool) -> MeshData {
    // This is an independently authored camera-facing world quad.
    // No FlatVertex or PointStyle path constructs either reference.
    // Its known projected 1 world unit half extent is 16 full pixels.
    // A combined-only legacy quarter has sqrt(5)/2 world half extent.
    let e = if enlarged {
        (5_f64.sqrt() / 2.) as f32
    } else {
        1.
    };
    let (l, r, b, t) = if kind == Kind::Raw {
        // Independent 1-pixel plane at global pixel (32,32); a raw POINT
        // uses floor(center), unlike a centered world-sized sprite.
        (0., 1. / 16., -1. / 16., 0.)
    } else {
        (-e, e, -e, e)
    };
    MeshData::from_vertices(
        [
            (l, b, [0., 1.]),
            (r, b, [1., 1.]),
            (r, t, [1., 0.]),
            (l, t, [0., 0.]),
        ]
        .into_iter()
        .map(|(x, y, uv)| Vertex {
            position: Vec3::new(x, y, -2.),
            normal: Vec3::Z,
            uv,
        })
        .collect(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap()
}
fn scene(case: Case, node: NodeId, sprite: bool, enlarged: bool) -> Frame {
    let camera = case.view();
    let mut frame = if case.combined_only {
        Frame::new(camera.view_projection_matrix(), camera.eye())
    } else {
        Frame::new_with_camera(
            camera.view_matrix(),
            camera.projection_matrix(),
            camera.eye(),
        )
    };
    frame.clear = [0., 0., 0., 1.];
    frame.lights.sun = None;
    frame.ambient = [0.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.exposure = 1.;
    let mesh = if sprite {
        point()
    } else {
        authored_quad(case.kind, enlarged)
    };
    let draw = Draw::new(
        node,
        Arc::new(mesh),
        Arc::new(material(case.kind, sprite)),
        Mat4::IDENTITY,
    )
    .unwrap()
    .with_shadows(NodeShadows {
        cast: false,
        receive: false,
    });
    frame.draws.push(draw);
    frame
}
fn render(frame: &Frame, [w, h]: [u32; 2], workers: usize) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(w, h).unwrap();
    image.render_with_workers(frame, workers).unwrap();
    image
}
fn equal(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> bool {
    a.pixels() == b.pixels()
        && a.depth()
            .iter()
            .zip(b.depth())
            .all(|(x, y)| x.to_bits() == y.to_bits())
}
fn literal(image: &SoftwareFramebuffer, case: Case, enlarged: bool) -> usize {
    let mut count = 0;
    for y in 0..case.size[1] {
        for x in 0..case.size[0] {
            let i = (y * case.size[0] + x) as usize;
            let (color, depth) = case.literal(x, y, enlarged);
            assert_eq!(image.pixels()[i], color, "{} ({x},{y})", case.name);
            assert_eq!(
                image.depth()[i].to_bits(),
                depth.to_bits(),
                "{} ({x},{y})",
                case.name
            );
            count += usize::from(depth < 1.);
        }
    }
    count
}
fn crop_equal(tile: &SoftwareFramebuffer, full: &SoftwareFramebuffer, case: Case) {
    for y in 0..case.size[1] {
        for x in 0..case.size[0] {
            let local = (y * case.size[0] + x) as usize;
            let original = ((case.offset[1] + y) * 64 + case.offset[0] + x) as usize;
            assert_eq!(
                tile.pixels()[local],
                full.pixels()[original],
                "{} color crop ({x},{y})",
                case.name
            );
            assert_eq!(
                tile.depth()[local].to_bits(),
                full.depth()[original].to_bits(),
                "{} depth crop ({x},{y})",
                case.name
            );
        }
    }
}
fn flat_extent(frame: &Frame, case: Case, enlarged: bool) {
    let flat = frame.flat_triangles(
        &frame.draws[0],
        frame.unjittered_view_projection(),
        case.size,
    );
    if case.kind == Kind::Raw {
        assert!(flat.is_none());
        return;
    }
    let vs = flat.unwrap();
    assert_eq!(vs.len(), 6);
    // The projected world extent is measured on the original expanded
    // triangles before raster clipping. One guard only tolerates the small
    // represented float arithmetic, never a different raster pixel.
    let half = if enlarged { 8. * 5_f32.sqrt() } else { 16. };
    let center = [32. - case.offset[0] as f32, 32. - case.offset[1] as f32];
    let mut min = [f32::INFINITY; 2];
    let mut max = [f32::NEG_INFINITY; 2];
    for v in vs {
        let [x, y, z, w] = v.clip;
        assert_eq!((z / w).to_bits(), case.depth().to_bits());
        let p = [
            (x / w * 0.5 + 0.5) * case.size[0] as f32,
            (0.5 - y / w * 0.5) * case.size[1] as f32,
        ];
        for k in 0..2 {
            min[k] = min[k].min(p[k]);
            max[k] = max[k].max(p[k]);
        }
    }
    for k in 0..2 {
        assert!(
            (min[k] - (center[k] - half)).abs() < 1e-4,
            "{} min {k}: {:?}",
            case.name,
            min
        );
        assert!(
            (max[k] - (center[k] + half)).abs() < 1e-4,
            "{} max {k}: {:?}",
            case.name,
            max
        );
    }
}
fn pick(frame: &Frame, case: Case, node: NodeId, enlarged: bool) -> usize {
    let prepared = frame.pixel_picker(case.size).unwrap();
    let mut covered = 0;
    let mut first_inside = None;
    let mut first_outside = None;
    let mut first_gap = None;
    for y in 0..case.size[1] {
        for x in 0..case.size[0] {
            let p = [x, y];
            let (_, depth) = case.literal(x, y, enlarged);
            let hit = prepared.pick_pixel(p).unwrap();
            if case.kind == Kind::Raw {
                assert!(hit.is_none());
                continue;
            }
            assert_eq!(hit.is_some(), depth < 1., "{} pick {x},{y}", case.name);
            if let Some(h) = hit {
                assert_eq!(h.node, node);
                assert_eq!(h.draw, 0);
                assert!(matches!(h.primitive, PickPrimitive::FlatTriangle(0 | 1)));
                assert_eq!(h.depth.to_bits(), depth.to_bits());
                covered += 1;
                first_inside.get_or_insert(p);
            } else {
                first_outside.get_or_insert(p);
            }
            if case.target && case.literal(x, y, false) != case.literal(x, y, true) {
                first_gap.get_or_insert(p);
            }
        }
    }
    if case.kind == Kind::Raw {
        assert!(frame.pick_pixel([0, 0], case.size).unwrap().is_none());
        let h = frame
            .pick_raw_point_pixel([0, 0], case.size)
            .unwrap()
            .unwrap();
        assert_eq!(h.node, node);
        assert_eq!(h.draw, 0);
        assert_eq!(h.occurrence, 0);
        assert_eq!(h.depth.to_bits(), case.depth().to_bits());
        assert!(
            frame
                .pick_raw_point_pixel([1, 0], case.size)
                .unwrap()
                .is_none()
        );
        return 1;
    }
    // Direct and prepared query paths agree at deterministic inside/outside
    // and target excess-rim probes; full prepared coverage compared above.
    assert!(first_inside.is_some());
    if case.target {
        assert!(first_gap.is_some());
    }
    for p in [first_inside, first_outside, first_gap]
        .into_iter()
        .flatten()
    {
        let direct = frame.pick_pixel(p, case.size).unwrap();
        assert_eq!(direct, prepared.pick_pixel(p).unwrap());
        assert!(frame.pick_raw_point_pixel(p, case.size).unwrap().is_none());
    }
    covered
}
fn dump(case: Case, arm: &str, image: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R72_SPRITE_RAW_DIR") {
        let dir = std::path::Path::new(&dir);
        std::fs::create_dir_all(dir).unwrap();
        let rgba: Vec<_> = image.pixels().iter().flatten().copied().collect();
        let depth: Vec<_> = image.depth().iter().flat_map(|d| d.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{}--{arm}.rgba", case.name)), rgba).unwrap();
        std::fs::write(dir.join(format!("{}--{arm}.depth", case.name)), depth).unwrap();
    }
}

#[test]
fn r72_world_sprite_perspective_subviews_preserve_projected_extent() {
    let node = Scene::new().add_root(Node::new("world sprite")).unwrap();
    let full_p = render(&scene(CASES[0], node, false, false), FULL, 1);
    let full_o = render(&scene(CASES[8], node, false, false), FULL, 1);
    assert_eq!(literal(&full_p, CASES[0], false), 1024);
    assert_eq!(literal(&full_o, CASES[8], false), 1024);
    let mut unresolved = 0;
    for case in CASES {
        let frame = scene(case, node, true, false);
        let want_frame = scene(case, node, false, case.wanted_enlarged());
        let old_frame = scene(case, node, false, case.old_enlarged());
        let one = render(&frame, case.size, 1);
        let four = render(&frame, case.size, 4);
        let wanted = render(&want_frame, case.size, 1);
        let wanted4 = render(&want_frame, case.size, 4);
        let legacy = render(&old_frame, case.size, 1);
        let legacy4 = render(&old_frame, case.size, 4);
        let want_count = literal(&wanted, case, case.wanted_enlarged());
        let old_count = literal(&legacy, case, case.old_enlarged());
        assert!(equal(&one, &four));
        assert!(equal(&wanted, &wanted4));
        assert!(equal(&legacy, &legacy4));
        if !case.combined_only && case.kind != Kind::Raw {
            crop_equal(&wanted, if case.ortho { &full_o } else { &full_p }, case);
        }
        let actual_is_wanted = equal(&one, &wanted);
        let actual_is_old = equal(&one, &legacy);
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
            assert_eq!((want_count, old_count), (256, 324));
            // Accept recognizable prior behavior in the guard, then fail
            // solely at the terminal unresolved count; arbitrary mismatch
            // must stop before admission.
            assert_ne!(actual_is_old, actual_is_wanted, "{}", case.name);
            assert_eq!(diff, if actual_is_old { 68 } else { 0 });
            assert_eq!(depth_diff, diff);
            unresolved += usize::from(actual_is_old);
        } else {
            assert!(actual_is_wanted && actual_is_old, "{}", case.name);
            assert_eq!((diff, depth_diff), (0, 0));
        }
        let enlarged = case.combined_only || case.target && actual_is_old;
        let actual_count = literal(&one, case, enlarged);
        flat_extent(&frame, case, enlarged);
        let picks = pick(&frame, case, node, enlarged);
        assert_eq!(picks, actual_count);
        for (arm, image) in [
            ("subject1", &one),
            ("subject4", &four),
            ("wanted-ref1", &wanted),
            ("wanted-ref4", &wanted4),
            ("legacy-ref1", &legacy),
            ("legacy-ref4", &legacy4),
        ] {
            dump(case, arm, image);
        }
        println!(
            "R72_SPRITE_ROW case={} target={} want={} legacy={} actual={} color_diff={} depth_diff={} picks={} worker_exact=true crop_checked={} extent=true analytic=true",
            case.name,
            u8::from(case.target),
            want_count,
            old_count,
            actual_count,
            diff,
            depth_diff,
            picks,
            !case.combined_only && case.kind != Kind::Raw,
        );
    }
    println!(
        "R72_SPRITE_DONE rows={} unresolved={unresolved}",
        CASES.len()
    );
    assert_eq!(
        unresolved, 0,
        "R72 world-sized perspective sprite is expanded by the subview shift"
    );
}
