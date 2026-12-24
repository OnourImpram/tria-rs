//! Shared real-frame oracle for native one-pixel material MASK coverage.
use std::sync::{Arc, OnceLock};

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material};
use tria_scene::{Node, NodeId, Scene};

pub const SIZE: u32 = 65;

#[derive(Clone, Copy, Debug)]
pub enum Shape {
    Line,
    Point,
    NearClipped,
    NearClippedReversed,
}

pub const SHAPES: [Shape; 4] = [
    Shape::Line,
    Shape::Point,
    Shape::NearClipped,
    Shape::NearClippedReversed,
];

#[derive(Clone, Copy, Debug)]
pub struct Alpha {
    pub name: &'static str,
    pub factor: f32,
    pub vertex: Option<[f32; 2]>,
}

impl Alpha {
    pub fn effective(self) -> f32 {
        self.factor * self.vertex.map_or(1., |a| a[0])
    }
}

pub const ALPHAS: [Alpha; 7] = [
    Alpha {
        name: "factor",
        factor: 0.5,
        vertex: None,
    },
    Alpha {
        name: "vertex",
        factor: 1.,
        vertex: Some([0.5; 2]),
    },
    Alpha {
        name: "product",
        factor: 0.5,
        vertex: Some([0.5; 2]),
    },
    Alpha {
        name: "fractional product",
        factor: 0.63,
        vertex: Some([0.37; 2]),
    },
    Alpha {
        name: "zero factor",
        factor: 0.,
        vertex: None,
    },
    Alpha {
        name: "zero vertex",
        factor: 1.,
        vertex: Some([0.; 2]),
    },
    Alpha {
        name: "one",
        factor: 1.,
        vertex: None,
    },
];

#[derive(Clone, Copy, Debug)]
pub struct Raw {
    pub shape: Shape,
    pub alpha: Alpha,
    pub cutoff: Option<f32>,
    pub behind: bool,
}

impl Raw {
    pub fn masked(shape: Shape, alpha: Alpha, cutoff: f32) -> Self {
        Self {
            shape,
            alpha,
            cutoff: Some(cutoff),
            behind: false,
        }
    }

    pub fn with_cutoff(self, cutoff: Option<f32>) -> Self {
        Self { cutoff, ..self }
    }
}

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.; 2],
    }
}

fn primitive(raw: Raw) -> (MeshData, Mat4) {
    let (mut mesh, z) = match raw.shape {
        Shape::Point => (
            MeshData::from_points(vec![vertex(Vec3::ZERO)], vec![0]).unwrap(),
            1.,
        ),
        Shape::Line => (
            MeshData::from_lines(
                vec![
                    vertex(Vec3::new(-0.8, 0., 0.)),
                    vertex(Vec3::new(0.8, 0., 0.)),
                ],
                vec![0, 1],
            )
            .unwrap(),
            1.,
        ),
        Shape::NearClipped | Shape::NearClippedReversed => (
            MeshData::from_lines(
                vec![
                    vertex(Vec3::new(-0.01, 0., 3.95)),
                    vertex(Vec3::new(0.30, 0., 3.0)),
                ],
                if matches!(raw.shape, Shape::NearClippedReversed) {
                    vec![1, 0]
                } else {
                    vec![0, 1]
                },
            )
            .unwrap(),
            0.,
        ),
    };
    if let Some(alpha) = raw.alpha.vertex {
        let colors = alpha[..mesh.vertices().len()]
            .iter()
            .map(|&a| [1., 1., 1., a])
            .collect();
        mesh.set_colors(Some(colors)).unwrap();
    }
    let z = if raw.behind { -0.5 } else { z };
    (mesh, Mat4::from_translation(Vec3::Z * z))
}

// Node IDs are globally allocated across independent scenes. Reuse the
// same three immutable IDs in every snapshot so the full geometric pick
// comparison checks real identity rather than unrelated fixture allocation.
fn fixture_nodes() -> [NodeId; 3] {
    static NODES: OnceLock<[NodeId; 3]> = OnceLock::new();
    *NODES.get_or_init(|| {
        let mut scene = Scene::new();
        [
            scene.add_root(Node::new("opaque green")).unwrap(),
            scene.add_root(Node::new("blended blue")).unwrap(),
            scene.add_root(Node::new("raw red")).unwrap(),
        ]
    })
}

/// The nearer raw geometry crosses the center of a green opaque plane.
/// A later blended blue plane sits between the two: discarding raw coverage
/// must leave both the background color and its ability to receive the blue
/// blend unchanged. Neither renderer needs to match the other's line samples.
pub fn frame(raw: Option<Raw>, witness: bool) -> Frame {
    let eye = Vec3::Z * 4.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_3, 1., 0.1, 30.).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0., 0., 0., 1.];
    frame.lights.sun = None;
    let [back, blue, foreground] = fixture_nodes();
    let plane = Arc::new(MeshData::plane(6., 6.).unwrap());
    frame.draws.push(
        Draw::new(
            back,
            plane.clone(),
            Arc::new(Material {
                base_color: [0., 1., 0., 1.],
                unlit: true,
                double_sided: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    if witness {
        frame.draws.push(
            Draw::new(
                blue,
                plane,
                Arc::new(Material {
                    base_color: [0., 0., 1., 0.5],
                    unlit: true,
                    double_sided: true,
                    blend: true,
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::Z * 0.5),
            )
            .unwrap(),
        );
    }
    if let Some(raw) = raw {
        let (mesh, model) = primitive(raw);
        frame.draws.push(
            Draw::new(
                foreground,
                Arc::new(mesh),
                Arc::new(Material {
                    base_color: [1., 0., 0., raw.alpha.factor],
                    alpha_cutoff: raw.cutoff,
                    unlit: true,
                    ..Default::default()
                }),
                model,
            )
            .unwrap(),
        );
    }
    frame
}

pub fn count_diff(a: &[[u8; 4]], b: &[[u8; 4]]) -> usize {
    assert_eq!(a.len(), b.len());
    a.iter().zip(b).filter(|(a, b)| a != b).count()
}
