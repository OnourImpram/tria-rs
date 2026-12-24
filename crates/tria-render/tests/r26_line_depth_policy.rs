//! Actual CPU image/depth controls for ordinary raw mesh lines and
//! diagnostic overlays, matching their separate GPU depth policies.
use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{DebugLineBatch, Draw, Frame, LineStyle, Material, SoftwareFramebuffer};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;
const RED: [f32; 4] = [1., 0., 0., 1.];
const GREEN: [f32; 4] = [0., 1., 0., 1.];
const BLUE: [f32; 4] = [0., 0., 1., 1.];

fn vertex(x: f32) -> Vertex {
    Vertex {
        position: Vec3::new(x, 0., 0.),
        normal: Vec3::Z,
        uv: [0.; 2],
    }
}
fn line() -> MeshData {
    MeshData::from_lines(vec![vertex(-0.75), vertex(0.75)], vec![0, 1]).unwrap()
}
fn point() -> MeshData {
    MeshData::from_points(vec![vertex(0.)], vec![0]).unwrap()
}
fn frame() -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    f.clear = [0., 0., 0., 1.];
    f
}
fn add(f: &mut Frame, mesh: MeshData, z: f32, color: [f32; 4], styled: bool) {
    let material = Material {
        unlit: true,
        base_color: color,
        line: styled.then_some(LineStyle::default()),
        ..Default::default()
    };
    f.draws.push(
        Draw::new(
            Scene::new().add_root(Node::new("depth probe")).unwrap(),
            Arc::new(mesh),
            Arc::new(material),
            Mat4::from_translation(Vec3::Z * z),
        )
        .unwrap(),
    );
}
fn debug(f: &mut Frame, z: f32, color: [f32; 4], depth_test: bool) {
    let mut d = DebugLineBatch {
        depth_test,
        ..Default::default()
    };
    d.push_line(Vec3::new(-0.75, 0., z), Vec3::new(0.75, 0., z), color);
    f.debug_lines.push(d);
}
fn image(f: &Frame) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    out.render_with_workers(f, 1).unwrap();
    out
}
fn count_diff(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> (usize, usize) {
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
fn check(
    label: &str,
    actual: &SoftwareFramebuffer,
    expected: &SoftwareFramebuffer,
    expected_diff: (usize, usize),
) {
    let (color, depth) = count_diff(actual, expected);
    let center = (32 * SIZE + 32) as usize;
    println!(
        "{label}: color_diff={color} depth_diff={depth} center actual/ref={:?}/{:?} center depth={}/{}",
        actual.pixels()[center],
        expected.pixels()[center],
        actual.depth()[center],
        expected.depth()[center]
    );
    assert_eq!((color, depth), expected_diff, "{label}");
}

#[test]
fn ordinary_mesh_lines_require_strictly_nearer_scene_depth() {
    let clear = image(&frame());
    let make = |z, styled, raw_point| {
        let mut f = frame();
        add(
            &mut f,
            if raw_point { point() } else { line() },
            z,
            RED,
            styled,
        );
        image(&f)
    };
    // Ordinary raw points and styled triangles already had a strict
    // comparison to the clear depth. Raw lines must agree at the far edge.
    for (label, im) in [
        ("raw line at far depth", make(1., false, false)),
        ("styled line far", make(1., true, false)),
        ("raw point far", make(1., false, true)),
    ] {
        check(label, &im, &clear, (0, 0));
    }
    let near = make(1.0_f32.next_down(), false, false);
    check("raw line next-down", &near, &clear, (49, 49));

    let mut plane = frame();
    add(
        &mut plane,
        MeshData::plane(1.8, 1.8).unwrap(),
        0.5,
        BLUE,
        false,
    );
    let back = image(&plane);
    for (label, z, expected) in [
        ("raw line equal opaque", 0.5, (0, 0)),
        ("raw line nearer", 0.49, (49, 49)),
        ("raw line behind", 0.51, (0, 0)),
    ] {
        let mut f = plane.clone();
        add(&mut f, line(), z, RED, false);
        check(label, &image(&f), &back, expected);
    }
    let mut first = frame();
    add(&mut first, line(), 0.5, RED, false);
    let red = image(&first);
    check("first opaque line", &red, &clear, (49, 49));
    add(&mut first, line(), 0.5, GREEN, false);
    check(
        "equal second mesh line preserves first",
        &image(&first),
        &red,
        (0, 0),
    );
}

#[test]
fn debug_scene_lines_test_scene_depth_without_writing_it() {
    let clear = image(&frame());
    let mut overlay = frame();
    debug(&mut overlay, 0.3, RED, false);
    debug(&mut overlay, 0.7, BLUE, false);
    let expected = image(&overlay);
    check(
        "ordinary overlay is visible without depth",
        &expected,
        &clear,
        (49, 0),
    );

    let mut tested = frame();
    debug(&mut tested, 0.3, RED, true);
    debug(&mut tested, 0.7, BLUE, true);
    // Both test against the empty scene, not depth written by another
    // debug line. The later blue line should therefore match the oracle.
    check(
        "near then far debug over clear",
        &image(&tested),
        &expected,
        (0, 0),
    );
    let mut plane = frame();
    add(
        &mut plane,
        MeshData::plane(1.8, 1.8).unwrap(),
        0.5,
        BLUE,
        false,
    );
    let back = image(&plane);
    let mut equal = plane.clone();
    debug(&mut equal, 0.5, GREEN, true);
    let expected = image(&equal);
    check("debug equal to opaque scene", &expected, &back, (49, 0));
    let mut tested = plane.clone();
    debug(&mut tested, 0.3, RED, true);
    debug(&mut tested, 0.5, GREEN, true);
    debug(&mut tested, 0.7, RED, true);
    check(
        "debug near/equal/behind",
        &image(&tested),
        &expected,
        (0, 0),
    );

    let mut f = plane.clone();
    debug(&mut f, 0.7, RED, true);
    check("debug behind scene depth", &image(&f), &back, (0, 0));
    let mut f = plane;
    debug(&mut f, 0.7, RED, false);
    check(
        "debug behind scene always overlay",
        &image(&f),
        &back,
        (49, 0),
    );

    let mut f = frame();
    debug(&mut f, 1., RED, true);
    check(
        "debug equal clear-far is visible",
        &image(&f),
        &clear,
        (49, 0),
    );
}
