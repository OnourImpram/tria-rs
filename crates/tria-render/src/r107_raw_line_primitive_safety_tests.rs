//! Additional R107 product safety, separate from frozen OLD fixture.
use super::{BandIndexBudget, BandLineIndex, Corner, ScreenMesh, raw_line_pixel_bounds};
use crate::{Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, Scene};

const SIZE: [usize; 2] = [128, 512];

fn corner(x: f32, y: f32, w: f32) -> Corner {
    Corner {
        clip: [(x / 64. - 1.) * w, (1. - y / 256.) * w, 0.5 * w, w],
        color: [1.; 4],
        ..Corner::default()
    }
}

#[test]
fn represented_bounds_exact_for_asymmetric_and_fractional_steps() {
    for (a, b) in [
        (corner(1.25, 7.875, 1.), corner(17.75, 8.125, 2.)),
        (corner(17.75, 8.125, 2.), corner(1.25, 7.875, 1.)),
        (corner(127.75, 511.875, 1.), corner(128., 512., 3.)),
        (corner(-0.25, -0.25, 2.), corner(0.25, 0.25, 1.)),
        (corner(16.25, 7.25, 1.), corner(16.75, 9.25, 1.)),
        (corner(16.25, 128., 1.), corner(16.75, 128., 3.)),
        (corner(0., -0., 1.), corner(-0., 0., 1.)),
        (corner(255., 4., 1.), corner(256., 6., 1.)),
    ] {
        let ax = (a.clip[0] / a.clip[3] * 0.5 + 0.5) * SIZE[0] as f32;
        let ay = (0.5 - a.clip[1] / a.clip[3] * 0.5) * SIZE[1] as f32;
        let bx = (b.clip[0] / b.clip[3] * 0.5 + 0.5) * SIZE[0] as f32;
        let by = (0.5 - b.clip[1] / b.clip[3] * 0.5) * SIZE[1] as f32;
        let steps = (bx - ax).abs().max((by - ay).abs()).ceil().max(1.) as usize;
        let ranges = std::array::from_fn(|axis| {
            let (a, b, extent) = if axis == 0 {
                (ax, bx, SIZE[0])
            } else {
                (ay, by, SIZE[1])
            };
            let mut values = (0..=steps).map(|s| {
                let t = s as f32 / steps as f32;
                (a + (b - a) * t).floor() as isize
            });
            let one = values.next().unwrap();
            let (lo, hi) = values.fold((one, one), |(lo, hi), v| (lo.min(v), hi.max(v)));
            let clamp = |v: isize| v.clamp(0, extent as isize) as usize;
            clamp(lo)..clamp(hi.saturating_add(1))
        });
        assert_eq!(raw_line_pixel_bounds(a, b, SIZE), Some(ranges));
    }
    let a = corner(0., 0., 1.);
    assert!(raw_line_pixel_bounds(a, corner(f32::NAN, 1., 1.), SIZE).is_none());
    assert!(raw_line_pixel_bounds(a, corner(1., 1., 0.), SIZE).is_none());
    assert!(raw_line_pixel_bounds(a, corner(1e20, 1., 1.), SIZE).is_none());
    println!("R107_RAW_LINE_BOUNDS_SAFETY_OK");
}

fn frame(spanning: bool) -> Frame {
    let mut vertices = Vec::new();
    let mut colors = Vec::new();
    let mut ids = Vec::new();
    let mut line = |x: f32, y: f32, a: f32, b: f32, c: [f32; 4]| {
        let id = vertices.len() as u32;
        for (x, y) in [(x, y), (a, b)] {
            vertices.push(Vertex {
                position: Vec3::new(x / 64. - 1., 1. - y / 256., 0.5),
                normal: Vec3::Z,
                uv: [0.; 2],
            });
            colors.push(c);
        }
        ids.extend([id, id + 1]);
    };
    for i in 0..1024 {
        let y = (1 + 4 * (i % 128)) as f32;
        if spanning {
            line(0., 0., 1., 511., [1., 0., 0., 0.5]);
        } else {
            line(0., y, 1., y, [1., 0., 0., 0.5]);
        }
    }
    if !spanning {
        line(0., 7., 0., 9., [0., 1., 0., 0.5]);
        ids.extend([0, 1]);
    }
    let mesh = MeshData::from_lines(vertices, ids)
        .unwrap()
        .with_colors(colors)
        .unwrap();
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0., 0., 0., 1.];
    f.post_process.tone_map = ToneMapMode::Linear;
    let node = Scene::new()
        .add_root(Node::new("R107 line safety"))
        .unwrap();
    f.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material {
                unlit: true,
                blend: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    f.validate().unwrap();
    f
}

#[test]
fn crossing_duplicate_budget_and_unprofitable_fallback() {
    let f = frame(false);
    let draw = &f.draws[0];
    let mut mesh = ScreenMesh::new(&f, draw, Mat4::IDENTITY, SIZE).unwrap();
    let index = BandLineIndex::new(&mesh, draw, SIZE, 17, &BandIndexBudget::new()).unwrap();
    assert_eq!(
        (
            index.first_band,
            index.band_height,
            index.cells.len(),
            index.reference_count
        ),
        (0, 8, 64, 1027)
    );
    let mut expected = vec![Vec::<u32>::new(); 64];
    for i in 0..1024 {
        expected[(1 + 4 * (i % 128)) / 8].push(i as u32);
    }
    expected[0].push(1024);
    expected[1].push(1024);
    expected[0].push(1025);
    assert_eq!(&index.cells, &expected);
    // Whole boundary bands are old admissions even when a represented
    // sample falls outside the numeric source row interval.
    mesh.rows = 2..510;
    let edge = BandLineIndex::new(&mesh, draw, SIZE, 17, &BandIndexBudget::new()).unwrap();
    assert_eq!(edge.cells, expected);
    let limited = BandIndexBudget {
        references: 1026,
        cells: 64,
    };
    assert!(BandLineIndex::new(&mesh, draw, SIZE, 17, &limited).is_none());
    let limited = BandIndexBudget {
        references: 1 << 20,
        cells: 63,
    };
    assert!(BandLineIndex::new(&mesh, draw, SIZE, 17, &limited).is_none());
    assert!(BandLineIndex::new(&mesh, draw, SIZE, 1, &BandIndexBudget::new()).is_none());
    let all = frame(true);
    let draw = &all.draws[0];
    let mesh = ScreenMesh::new(&all, draw, Mat4::IDENTITY, SIZE).unwrap();
    assert!(BandLineIndex::new(&mesh, draw, SIZE, 17, &BandIndexBudget::new()).is_none());
    let mut one = SoftwareFramebuffer::new(128, 512).unwrap();
    let mut many = SoftwareFramebuffer::new(128, 512).unwrap();
    one.render_with_workers(&f, 1).unwrap();
    many.render_with_workers(&f, 17).unwrap();
    assert_eq!(one.rgba8(), many.rgba8());
    assert!(
        one.depth()
            .iter()
            .zip(many.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits() && *a == 1.)
    );
    for y in [7, 8] {
        assert_eq!(many.pixels()[y * 128], [0, 188, 0, 255]);
    }
    assert!(many.pixels()[9 * 128][0] > 0 && many.pixels()[9 * 128][1] == 188);
    println!("R107_RAW_LINE_INDEX_SAFETY_OK");
}
