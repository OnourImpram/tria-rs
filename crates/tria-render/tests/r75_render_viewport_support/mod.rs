//! Independent authored panels and literal pixel/depth oracle, shared with the old positive.
use std::path::PathBuf;
use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

pub const ATLAS: [u32; 2] = [24, 18];
pub const SENTINEL: ([u8; 4], u32) = ([19, 37, 73, 101], 0x7fc0_1234);

#[derive(Clone, Copy)]
pub enum Chart {
    A,
    B,
    C,
    Clear,
}

#[derive(Clone, Copy)]
pub struct Panel {
    pub name: &'static str,
    pub origin: [u32; 2],
    pub size: [u32; 2],
    pub chart: Chart,
}

pub const PANELS: [Panel; 7] = [
    Panel {
        name: "a",
        origin: [2, 3],
        size: [8, 6],
        chart: Chart::A,
    },
    Panel {
        name: "b",
        origin: [16, 1],
        size: [6, 8],
        chart: Chart::B,
    },
    Panel {
        name: "overlap",
        // Replaces six existing near (.25) pixels with farther (.75) white.
        origin: [5, 4],
        size: [8, 6],
        chart: Chart::C,
    },
    Panel {
        name: "edge",
        origin: [18, 12],
        size: [6, 6],
        chart: Chart::C,
    },
    Panel {
        name: "odd-clear",
        origin: [11, 13],
        size: [3, 1],
        chart: Chart::Clear,
    },
    Panel {
        name: "one-pixel",
        origin: [0, 0],
        size: [1, 1],
        chart: Chart::Clear,
    },
    Panel {
        name: "full",
        origin: [0, 0],
        size: ATLAS,
        chart: Chart::A,
    },
];

fn add_quad(
    scene: &mut Scene,
    frame: &mut Frame,
    eye: Vec3,
    [l, b, r, t]: [f32; 4],
    z: f32,
    rgba: [f32; 4],
) {
    // World coordinates independently authored against the orthographic
    // volume [-1,1]^2. Several rectangles cross its sides intentionally.
    let vertices = [[l, b], [r, b], [r, t], [l, t]]
        .into_iter()
        .map(|[x, y]| Vertex {
            position: eye + Vec3::new(x, y, z),
            normal: Vec3::Z,
            uv: [0.; 2],
        })
        .collect();
    let mesh = Arc::new(MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap());
    let material = Arc::new(Material {
        base_color: rgba,
        unlit: true,
        double_sided: true,
        ..Default::default()
    });
    let id = scene
        .add_root(Node::new("R75 independently authored panel"))
        .unwrap();
    frame.draws.push(
        Draw::new(id, mesh, material, Mat4::IDENTITY)
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}

pub fn frame(chart: Chart) -> Frame {
    // Different real camera positions/scene geometry for the panels.
    let eye = match chart {
        Chart::A | Chart::Clear => Vec3::ZERO,
        Chart::B => Vec3::new(4., 2., 0.),
        Chart::C => Vec3::new(-2., 4., 0.),
    };
    let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 5.).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.clear = match chart {
        Chart::A => [0., 0., 1., 0.25],
        Chart::B => [1., 0., 1., 0.5],
        Chart::C => [0., 1., 0., 0.],
        Chart::Clear => [0.25, 0., 0.125, 0.75],
    };
    // Near/far depth is the exact affine (world depth - 1)/4.
    for (z, expected) in [(-2., 0.25), (-4., 0.75)] {
        assert_eq!(
            frame.view_projection.transform_vec4([eye.x, eye.y, z, 1.]),
            [0., 0., expected, 1.]
        );
    }
    let mut scene = Scene::new();
    let mut quad = |rect, z, rgba| add_quad(&mut scene, &mut frame, eye, rect, z, rgba);
    match chart {
        Chart::A => {
            quad([-2., -2., 0., 2.], -4., [1., 0., 0., 1.]);
            quad([-0.5, 0., 0.5, 2.], -2., [0., 1., 0., 1.]);
        }
        Chart::B => {
            quad([-2., -2., 2., 0.], -4., [1., 1., 0., 1.]);
            quad([0., -2., 2., 0.5], -2., [0., 1., 1., 1.]);
        }
        Chart::C => {
            quad([-2., 0., 2., 2.], -4., [1., 1., 1., 1.]);
            quad([0., -2., 2., 0.], -2., [1., 0., 0., 1.]);
        }
        Chart::Clear => {}
    }
    frame
}

// Analytic top-left viewport-local pixel center tests. No render output,
// raster geometry, framebuffer slicing, or product viewport code is used.
pub fn literal(chart: Chart, [w, h]: [u32; 2], x: u32, y: u32) -> ([u8; 4], u32) {
    let p = |rgba, depth: f32| (rgba, depth.to_bits());
    match chart {
        Chart::A => {
            if (w / 4..3 * w / 4).contains(&x) && y < h / 2 {
                p([0, 255, 0, 255], 0.25)
            } else if x < w / 2 {
                p([255, 0, 0, 255], 0.75)
            } else {
                p([0, 0, 255, 64], 1.)
            }
        }
        Chart::B => {
            if x >= w / 2 && y >= h / 4 {
                p([0, 255, 255, 255], 0.25)
            } else if y >= h / 2 {
                p([255, 255, 0, 255], 0.75)
            } else {
                p([255, 0, 255, 128], 1.)
            }
        }
        Chart::C => {
            if y < h / 2 {
                p([255, 255, 255, 255], 0.75)
            } else if x >= w / 2 {
                p([255, 0, 0, 255], 0.25)
            } else {
                p([0, 255, 0, 0], 1.)
            }
        }
        Chart::Clear => {
            // Exact IEC sRGB outputs for .25 and .125; linear alpha .75.
            p([137, 0, 99, 191], 1.)
        }
    }
}

pub fn sentinel(size: [u32; 2]) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    fb.clear(SENTINEL.0, f32::from_bits(SENTINEL.1));
    fb
}

pub fn check(fb: &SoftwareFramebuffer, mut expected: impl FnMut(u32, u32) -> ([u8; 4], u32)) {
    for y in 0..fb.height() {
        for x in 0..fb.width() {
            let i = (y * fb.width() + x) as usize;
            let (rgba, depth) = expected(x, y);
            assert_eq!(fb.pixels()[i], rgba, "RGBA at ({x},{y})");
            assert_eq!(fb.depth()[i].to_bits(), depth, "depth bits at ({x},{y})");
        }
    }
}

pub fn record(name: &str, fb: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R75_VIEWPORT_RAW_DIR") {
        let dir = PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join(format!("{name}.rgba")), fb.rgba8()).unwrap();
        let depth: Vec<u8> = fb
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}.depth")), depth).unwrap();
    }
}
