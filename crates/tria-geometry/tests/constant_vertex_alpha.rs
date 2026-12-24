//! Exact constant alpha metadata is a proof, not a tolerance or RGB uniformity test.
use tria_geometry::{MeshData, MeshError};

#[test]
fn constant_vertex_alpha_cache_tracks_validated_color_stream_atomically() {
    let mut mesh = MeshData::plane(1., 1.).unwrap();
    assert!(mesh.has_constant_vertex_alpha());
    let count = mesh.vertices().len();
    let uniform = (0..count)
        .map(|i| [i as f32, 0., 1., 0.5])
        .collect::<Vec<_>>();
    mesh.set_colors(Some(uniform.clone())).unwrap();
    assert!(
        mesh.has_constant_vertex_alpha(),
        "RGB can vary independently"
    );
    let mut varying = uniform.clone();
    varying[0][3] = 0.5_f32.next_down();
    mesh.set_colors(Some(varying.clone())).unwrap();
    assert!(
        !mesh.has_constant_vertex_alpha(),
        "one ULP is still varying"
    );
    let before = mesh.clone();
    assert_eq!(
        mesh.set_colors(Some(vec![[1.; 4]; count - 1])),
        Err(MeshError::AttributeLengthMismatch)
    );
    let mut invalid = uniform.clone();
    invalid[count - 1][0] = f32::NAN;
    assert_eq!(
        mesh.set_colors(Some(invalid)),
        Err(MeshError::NonFiniteVertex)
    );
    assert_eq!(mesh, before, "invalid edit preserves metadata and colors");
    mesh.set_colors(Some(uniform)).unwrap();
    assert!(mesh.has_constant_vertex_alpha());
    // Bit identity deliberately does not assume signed zeros share storage.
    let mut zero = vec![[1., 1., 1., 0.]; count];
    zero[0][3] = -0.;
    mesh.set_colors(Some(zero)).unwrap();
    assert!(!mesh.has_constant_vertex_alpha());
    mesh.set_colors(None).unwrap();
    assert!(mesh.has_constant_vertex_alpha());
    assert!(mesh.colors().is_none());
    let empty = MeshData::from_vertices(vec![], vec![])
        .unwrap()
        .with_colors(vec![])
        .unwrap();
    assert!(empty.has_constant_vertex_alpha());
}
