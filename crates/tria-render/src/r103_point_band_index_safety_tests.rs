//! Additional direct structure and renderer fallback tests for R103.
use super::*;
use crate::{Draw, Frame, Material, SoftwareFramebuffer};
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_scene::{Node, Scene};

fn fixture() -> Frame {
    let v = |x, y, z| Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [0.0; 2],
    };
    let vertices = vec![
        v(-0.5, 0.75, 0.5),
        v(-0.5, 0.75, 0.5),
        v(-0.5, 0.75, 0.5),
        v(0.5, -0.75, 0.25),
        v(1.0, 0.0, 0.5),
        v(0.0, -1.0, 0.5),
        v(0.0, 0.0, -0.1),
    ];
    let ids: Vec<u32> = [0, 1, 2, 1, 3, 4, 5, 6].repeat(256);
    let colors = vec![
        [1.0, 0.0, 0.0, 0.25],
        [0.0, 1.0, 0.0, 0.5],
        [1.0, 0.0, 0.0, 1.0],
        [0.0, 0.0, 1.0, 1.0],
        [1.0; 4],
        [1.0; 4],
        [1.0; 4],
    ];
    let mesh = MeshData::from_points(vertices, ids)
        .unwrap()
        .with_colors(colors)
        .unwrap();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let node = Scene::new()
        .add_root(Node::new("R103 bounded fallback"))
        .unwrap();
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material {
                unlit: true,
                alpha_cutoff: Some(0.5),
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_selected(true),
    );
    frame
}

#[test]
fn r103_point_band_index_safety_shared_budget_and_order() {
    let frame = fixture();
    let draw = &frame.draws[0];
    let size = [128, 512];
    let mesh = ScreenMesh::new(&frame, draw, Mat4::IDENTITY, size).unwrap();
    let index = BandPointIndex::new(&mesh, draw, size, 8, &BandIndexBudget::new()).unwrap();
    assert_eq!(index.reference_count, 1280);
    assert_eq!(index.indices(64).unwrap(), [0, 1, 2, 1].repeat(256));
    assert_eq!(index.indices(448).unwrap(), [3].repeat(256));
    assert!(BandPointIndex::new(&mesh, draw, size, 1, &BandIndexBudget::new()).is_none());
    assert!(
        BandPointIndex::new(
            &mesh,
            draw,
            size,
            8,
            &BandIndexBudget {
                references: 2047,
                cells: usize::MAX
            }
        )
        .is_none()
    );
    assert!(
        BandPointIndex::new(
            &mesh,
            draw,
            size,
            8,
            &BandIndexBudget {
                references: usize::MAX,
                cells: 0
            }
        )
        .is_none()
    );
    let mut budget = BandIndexBudget {
        references: 2048,
        cells: 64,
    };
    let mut first = ScreenMesh::new(&frame, draw, Mat4::IDENTITY, size).unwrap();
    first.prepare_band_triangles(draw, size, 8, &mut budget);
    assert!(first.band_points.is_some());
    assert_eq!(budget.references, 768);
    let mut second = ScreenMesh::new(&frame, draw, Mat4::IDENTITY, size).unwrap();
    second.prepare_band_triangles(draw, size, 8, &mut budget);
    assert!(second.band_points.is_none());
    assert_eq!(budget.references, 768);
}

#[test]
fn r103_point_band_index_safety_dense_mask_and_selection_parity() {
    let frame = fixture();
    let mut one = SoftwareFramebuffer::new(128, 512).unwrap();
    one.render_with_workers(&frame, 1).unwrap();
    for workers in [2, 8, 17] {
        let mut image = SoftwareFramebuffer::new(128, 512).unwrap();
        image.render_with_workers(&frame, workers).unwrap();
        assert_eq!(image.rgba8(), one.rgba8());
        assert!(
            image
                .depth()
                .iter()
                .zip(one.depth())
                .all(|(a, b)| a.to_bits() == b.to_bits())
        );
    }
}
