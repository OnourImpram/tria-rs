//! Actual adapter oracle for the existing separate raw mesh/debug depth
//! policies. The CPU regression checks exposed depth in addition to color.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{DebugLineBatch, Draw, Frame, LineStyle, Material};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer};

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
    f.draws.push(
        Draw::new(
            Scene::new().add_root(Node::new("depth probe")).unwrap(),
            Arc::new(mesh),
            Arc::new(Material {
                unlit: true,
                base_color: color,
                line: styled.then_some(LineStyle::default()),
                ..Default::default()
            }),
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
fn image(gpu: &mut Renderer, f: &Frame) -> Vec<u8> {
    gpu.render_to_rgba(f, SIZE, SIZE).unwrap().rgba
}
fn check(label: &str, a: &[u8], b: &[u8], equal: bool) {
    let diff = a
        .as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count();
    eprintln!("{label}: differing pixels={diff}, expected_equal={equal}");
    // Compare each GPU renderer to itself; native line coverage need
    // not hit the same pixels as the software DDA line rasterizer.
    assert_eq!(diff == 0, equal, "{label}");
}

#[test]
#[ignore = "requires WebGPU adapter with full and forced downlevel tiers"]
fn mesh_and_debug_lines_have_distinct_depth_policies() {
    for (force_tier1, expected_tier) in [
        (false, RenderTier::WebGpuFull),
        (true, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), expected_tier);
        eprintln!("R26 {expected_tier:?} {:?}", gpu.adapter_info());
        let clear = image(&mut gpu, &frame());
        for (label, mesh, styled) in [
            ("raw line at far depth", line(), false),
            ("styled line far", line(), true),
            ("raw point far", point(), false),
        ] {
            let mut f = frame();
            add(&mut f, mesh, 1., RED, styled);
            check(label, &image(&mut gpu, &f), &clear, true);
        }
        let mut plane = frame();
        add(
            &mut plane,
            MeshData::plane(1.8, 1.8).unwrap(),
            0.5,
            BLUE,
            false,
        );
        let back = image(&mut gpu, &plane);
        for (label, z, equal) in [
            ("raw line equal opaque", 0.5, true),
            ("raw line nearer", 0.49, false),
            ("raw line behind", 0.51, true),
        ] {
            let mut f = plane.clone();
            add(&mut f, line(), z, RED, false);
            check(label, &image(&mut gpu, &f), &back, equal);
        }
        let mut first = frame();
        add(&mut first, line(), 0.5, RED, false);
        let red = image(&mut gpu, &first);
        check("first raw line visible", &red, &clear, false);
        add(&mut first, line(), 0.5, GREEN, false);
        check(
            "equal later raw line rejected",
            &image(&mut gpu, &first),
            &red,
            true,
        );

        let mut overlay = frame();
        debug(&mut overlay, 0.3, RED, false);
        debug(&mut overlay, 0.7, BLUE, false);
        let expected = image(&mut gpu, &overlay);
        check("debug overlay visible", &expected, &clear, false);
        let mut tested = frame();
        debug(&mut tested, 0.3, RED, true);
        debug(&mut tested, 0.7, BLUE, true);
        check(
            "near then far debug",
            &image(&mut gpu, &tested),
            &expected,
            true,
        );

        let mut equal = plane.clone();
        debug(&mut equal, 0.5, GREEN, true);
        let expected = image(&mut gpu, &equal);
        check("debug equality overlays scene", &expected, &back, false);
        let mut tested = plane.clone();
        debug(&mut tested, 0.3, RED, true);
        debug(&mut tested, 0.5, GREEN, true);
        debug(&mut tested, 0.7, RED, true);
        check(
            "debug near/equal/behind",
            &image(&mut gpu, &tested),
            &expected,
            true,
        );
        let mut f = plane.clone();
        debug(&mut f, 0.7, RED, true);
        check("debug behind scene", &image(&mut gpu, &f), &back, true);
        let mut f = plane;
        debug(&mut f, 0.7, RED, false);
        check(
            "always-on-top debug behind scene",
            &image(&mut gpu, &f),
            &back,
            false,
        );
        let mut f = frame();
        debug(&mut f, 1., RED, true);
        check(
            "debug at equal clear-far",
            &image(&mut gpu, &f),
            &clear,
            false,
        );
        gpu.check_errors().unwrap();
    }
}
