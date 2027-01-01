//! Finite represented ring radii must not overflow during radial interpolation.
use std::f32::consts::TAU;

use tria_geometry::{MeshData, MeshError, ring};
use tria_math::Vec3;

fn words(values: &[f32]) -> String {
    values
        .iter()
        .map(|v| format!("{:08x}", v.to_bits()))
        .collect::<Vec<_>>()
        .join(" ")
}

fn vertex_words(v: &tria_geometry::Vertex) -> [u32; 8] {
    let [x, y, z] = v.position.to_array();
    let [nx, ny, nz] = v.normal.to_array();
    [x, y, z, nx, ny, nz, v.uv[0], v.uv[1]].map(f32::to_bits)
}

fn report(name: &str, result: Result<MeshData, MeshError>, segments: u32) -> MeshData {
    match &result {
        Ok(mesh) => {
            let radii: Vec<_> = mesh
                .vertices()
                .iter()
                .step_by(segments as usize + 1)
                .map(|v| v.position.x)
                .collect();
            println!(
                "R111_RING {name} OK {} {} {}",
                mesh.vertices().len(),
                mesh.triangle_count(),
                words(&radii)
            );
        }
        Err(error) => println!("R111_RING {name} ERR {error:?}"),
    }
    result.unwrap_or_else(|error| panic!("R111 expected representable ring: {error:?}"))
}

fn check_closed(mesh: &MeshData, segments: u32, inner: f32, outer: f32, radii: &[f32]) {
    mesh.validate().unwrap();
    assert_eq!(mesh.vertices().len(), radii.len() * (segments as usize + 1));
    assert_eq!(
        mesh.triangle_count(),
        (radii.len() - 1) * segments as usize * 2
            - if inner == 0.0 { segments as usize } else { 0 }
    );
    assert_eq!(mesh.bounds().unwrap().max().x.to_bits(), outer.to_bits());
    for (r, row) in mesh.vertices().chunks(segments as usize + 1).enumerate() {
        assert_eq!(row[0].position.x.to_bits(), radii[r].to_bits());
        assert_eq!(row[0].position.y.to_bits(), 0);
        assert_eq!(vertex_words(&row[0]), vertex_words(row.last().unwrap()));
        for v in row {
            let p = v.position.to_array().map(f64::from);
            let expected = f64::from(radii[r]);
            let length = p[0].hypot(p[1]);
            assert!((length - expected).abs() <= expected * 2e-7);
            assert_eq!(v.position.z.to_bits(), 0);
            assert_eq!(v.normal, Vec3::Z);
            let u = 0.5 + p[0] / f64::from(outer) * 0.5;
            let w = 0.5 - p[1] / f64::from(outer) * 0.5;
            assert!((f64::from(v.uv[0]) - u).abs() <= 1e-7);
            assert!((f64::from(v.uv[1]) - w).abs() <= 1e-7);
        }
    }
    // Widen the represented positions before the determinant; the genuine
    // triangle areas exceed f32, but vertex coordinates do not.
    for t in mesh.indices().as_chunks::<3>().0 {
        let [a, b, c] = t.map(|i| {
            mesh.vertices()[i as usize]
                .position
                .to_array()
                .map(f64::from)
        });
        let area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
        assert!(area > 0.0 && area.is_finite());
    }
}

#[test]
fn large_annulus_four_rows() {
    let inner = f32::from_bits(0x7e80_0000);
    let outer = f32::from_bits(0x7f00_0000);
    // Independent dyadic values: 2^126 times [1, 1.25, 1.5, 1.75, 2].
    let radii = [
        0x7e80_0000,
        0x7ea0_0000,
        0x7ec0_0000,
        0x7ee0_0000,
        0x7f00_0000,
    ]
    .map(f32::from_bits);
    let mesh = report("annulus", ring(inner, outer, 4, 4, 0.0, TAU), 4);
    check_closed(&mesh, 4, inner, outer, &radii);
}

#[test]
fn large_disc_two_rows() {
    let outer = f32::from_bits(0x7f00_0000);
    let radii = [0, 0x7e80_0000, 0x7f00_0000].map(f32::from_bits);
    let mesh = report("disc", ring(0.0, outer, 4, 2, 0.0, TAU), 4);
    check_closed(&mesh, 4, 0.0, outer, &radii);
}

#[test]
fn large_safe_multiplication_control() {
    let inner = f32::from_bits(0x7e80_0000);
    let outer = f32::from_bits(0x7f00_0000);
    let radii = [0x7e80_0000, 0x7ec0_0000, 0x7f00_0000].map(f32::from_bits);
    let mesh = report("safe", ring(inner, outer, 4, 2, 0.0, TAU), 4);
    check_closed(&mesh, 4, inner, outer, &radii);
}

#[test]
fn ordinary_closed_exact_control() {
    let mesh = report("ordinary", ring(1.0, 3.0, 4, 2, 0.0, TAU), 4);
    check_closed(&mesh, 4, 1.0, 3.0, &[1.0, 2.0, 3.0]);
    // Retain the existing represented complete vertex and topology ordering.
    for (r, row) in mesh.vertices().chunks(5).enumerate() {
        let radius = 1.0 + 2.0 * r as f32 / 2.0;
        for (s, v) in row.iter().enumerate() {
            let share = if s == 4 { 0.0 } else { s as f32 / 4.0 };
            let (sin, cos) = (TAU * share).sin_cos();
            let (x, y) = (radius * cos, radius * sin);
            let expected = [
                x,
                y,
                0.0,
                0.0,
                0.0,
                1.0,
                0.5 + x / 3.0 * 0.5,
                0.5 - y / 3.0 * 0.5,
            ]
            .map(f32::to_bits);
            assert_eq!(vertex_words(v), expected);
        }
    }
    let expected = [
        0, 5, 6, 0, 6, 1, 1, 6, 7, 1, 7, 2, 2, 7, 8, 2, 8, 3, 3, 8, 9, 3, 9, 4, 5, 10, 11, 5, 11,
        6, 6, 11, 12, 6, 12, 7, 7, 12, 13, 7, 13, 8, 8, 13, 14, 8, 14, 9,
    ];
    assert_eq!(mesh.indices(), expected);
}

#[test]
fn ordinary_partial_exact_control() {
    let mesh = ring(0.5, 2.0, 4, 3, 0.25, 1.25).unwrap();
    mesh.validate().unwrap();
    assert_eq!((mesh.vertices().len(), mesh.triangle_count()), (20, 24));
    for (r, row) in mesh.vertices().chunks(5).enumerate() {
        let radius = 0.5 + 1.5 * r as f32 / 3.0;
        for (s, v) in row.iter().enumerate() {
            let (sin, cos) = (0.25_f32 + 1.25 * (s as f32 / 4.0)).sin_cos();
            let (x, y) = (radius * cos, radius * sin);
            let expected = [
                x,
                y,
                0.0,
                0.0,
                0.0,
                1.0,
                0.5 + x / 2.0 * 0.5,
                0.5 - y / 2.0 * 0.5,
            ]
            .map(f32::to_bits);
            assert_eq!(vertex_words(v), expected);
        }
        assert_ne!(vertex_words(&row[0]), vertex_words(&row[4]));
    }
    println!("R111_RING partial OK 20 24 exact");
}

#[test]
fn typed_invalid_controls() {
    let cases = [
        ring(-1.0, 2.0, 4, 2, 0.0, TAU),
        ring(2.0, 2.0, 4, 2, 0.0, TAU),
        ring(0.0, f32::INFINITY, 4, 2, 0.0, TAU),
        ring(0.0, f32::NAN, 4, 2, 0.0, TAU),
        ring(0.0, 2.0, 4, 0, 0.0, TAU),
        ring(0.0, 2.0, 2, 2, 0.0, TAU),
        ring(0.0, 2.0, 4, 2, 0.0, 0.0),
    ];
    for result in cases {
        assert_eq!(result.err(), Some(MeshError::InvalidPrimitive));
    }
    println!("R111_RING invalid OK 7 InvalidPrimitive");
}
