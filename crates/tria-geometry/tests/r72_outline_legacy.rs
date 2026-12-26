//! R72 legacy positive controls: exact occurrence order and unchanged policies.
mod r72_outline_support;
use r72_outline_support::*;
use tria_geometry::{MeshData, MeshError, Vertex};
use tria_math::Vec3;

#[test]
fn r72_legacy_ordinary_cube_and_ordered_square() {
    let cube = MeshData::cuboid(1., 1., 1.).unwrap();
    let before = cube.clone();
    assert_eq!(cube.wireframe().unwrap().primitive_count(), 18);
    assert_eq!(cube.edges(0.02).unwrap().primitive_count(), 12);
    assert_eq!(cube, before);
    println!("R72_OUTLINE_CUBE wire=18 sharp=12 source_exact=true");

    let source = decorated(&square(1.), &QUAD);
    assert!(observe("unit", &source, &QUAD_WIRE, &QUAD_BORDER, 0.02));
}

#[test]
fn r72_legacy_seams_creases_and_nonmanifold() {
    // Distinct vertex attributes and raw signed zero endpoint bits, but equal
    // geometric keys along the shared diagonal. Preserve first occurrence.
    let positions = [
        Vec3::new(-0., 0., 0.),
        Vec3::new(1., -0., 0.),
        Vec3::new(1., 1., -0.),
        Vec3::new(0., -0., 0.),
        Vec3::new(1., 1., 0.),
        Vec3::new(-0., 1., 0.),
    ];
    let vertices: Vec<_> = positions
        .into_iter()
        .enumerate()
        .map(|(i, position)| Vertex {
            position,
            normal: Vec3::Z,
            uv: [i as f32 * 0.125, -0.],
        })
        .collect();
    let source = MeshData::from_vertices(vertices, vec![0, 1, 2, 3, 4, 5]).unwrap();
    assert!(observe(
        "seam",
        &source,
        &[[0, 1], [1, 2], [2, 0], [4, 5], [5, 3]],
        &[[0, 1], [1, 2], [4, 5], [5, 3]],
        0.02,
    ));

    let source = decorated(&fold(1.), &FOLD);
    assert!(observe("fold_low", &source, &FOLD_WIRE, &FOLD_WIRE, 0.5));
    assert!(observe(
        "fold_high",
        &source,
        &FOLD_WIRE,
        &[[1, 2], [2, 0], [0, 3], [3, 1]],
        2.0,
    ));

    let points = [Vec3::ZERO, Vec3::X, Vec3::Y, Vec3::Z, -Vec3::Y];
    let source = decorated(&points, &[0, 1, 2, 1, 0, 3, 0, 1, 4]);
    let expected = [[0, 1], [1, 2], [2, 0], [0, 3], [3, 1], [1, 4], [4, 0]];
    assert!(observe(
        "nonmanifold",
        &source,
        &expected,
        &expected,
        std::f32::consts::PI,
    ));
}

#[test]
fn r72_legacy_degenerate_empty_and_topology() {
    let degenerate = decorated(
        &[Vec3::ZERO, Vec3::X, Vec3::X * 2.],
        &[0, 1, 2, 0, 0, 1],
    );
    assert!(observe("degenerate", &degenerate, &[], &[], 0.02));
    let mixed = decorated(&square(1.), &[0, 1, 2, 0, 2, 3, 0, 2, 0]);
    assert!(observe("mixed", &mixed, &QUAD_WIRE, &QUAD_BORDER, 0.02));
    let empty = MeshData::from_positions(Vec::new(), Vec::new()).unwrap();
    assert!(observe("empty", &empty, &[], &[], 0.02));

    let vertices = vec![
        Vertex {
            position: Vec3::ZERO,
            normal: Vec3::ZERO,
            uv: [0.; 2],
        },
        Vertex {
            position: Vec3::X,
            normal: Vec3::ZERO,
            uv: [0.; 2],
        },
    ];
    let lines = MeshData::from_lines(vertices.clone(), vec![0, 1]).unwrap();
    let points = MeshData::from_points(vertices, vec![0, 1]).unwrap();
    for source in [&lines, &points] {
        let before = source.clone();
        assert_eq!(source.wireframe(), Err(MeshError::InvalidIndexCount));
        assert_eq!(source.edges(0.02), Err(MeshError::InvalidIndexCount));
        assert_eq!(source, &before);
    }
    println!("R72_OUTLINE_DOMAIN unsupported_raw_topologies=2 typed=true source_exact=true");
}
