//! Prospective additive method; expected single missing-method diagnostic on accepted R60.
mod r61_morph_bake_support;
use r61_morph_bake_support::*;
use tria_geometry::{MeshData, MeshError, MorphTarget, Topology, Vertex};
use tria_math::{Mat4, Vec3};

fn bake(mesh: &MeshData, transform: Mat4) -> Result<MeshData, MeshError> {
    mesh.transformed_with_position_morphs(transform)
}

#[test]
fn r61_bakes_position_morphs_without_translation_into_deltas() {
    let src = source();
    let before = src.clone();
    for reflected in [false, true] {
        let out = bake(&src, matrix(reflected)).unwrap();
        assert_bake(&out, reflected);
        print_words(&out, reflected);
        same(
            &plain(&out),
            &plain(&src).transformed(matrix(reflected)).unwrap(),
        );
    }
    same(&src, &before);
    println!("R61_AFFINE_DESIRED rich=true old_base_exact=true source_exact=true");
}
#[test]
fn r61_rejects_all_present_skin_and_dependent_morph_streams() {
    for (joints, weights) in [(true, false), (false, true), (true, true)] {
        let mut mesh = source();
        if joints {
            mesh.set_joints(Some(vec![[0; 4]; 3])).unwrap();
        }
        if weights {
            mesh.set_weights(Some(vec![[0.; 4]; 3])).unwrap();
        }
        let before = mesh.clone();
        assert_eq!(bake(&mesh, matrix(false)), Err(MeshError::InvalidPrimitive));
        same(&mesh, &before);
        println!("R61_AFFINE_REJECT skin_joints={joints} skin_weights={weights} exact=true");
    }
    for normal in [false, true] {
        let mut mesh = source();
        let mut target = MorphTarget {
            name: Some("zero but present".into()),
            ..Default::default()
        };
        if normal {
            target.normal_deltas = vec![[0.; 3]; 3];
        } else {
            target.tangent_deltas = vec![[0.; 3]; 3];
        }
        mesh.set_morph_targets(vec![target]).unwrap();
        let before = mesh.clone();
        assert_eq!(bake(&mesh, matrix(false)), Err(MeshError::InvalidPrimitive));
        same(&mesh, &before);
        println!("R61_AFFINE_REJECT normal_delta={normal} zero_present=true exact=true");
    }
    for joints in [false, true] {
        let mut mesh = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
        if joints {
            mesh.set_joints(Some(Vec::new())).unwrap();
        } else {
            mesh.set_weights(Some(Vec::new())).unwrap();
        }
        let before = mesh.clone();
        assert_eq!(bake(&mesh, matrix(false)), Err(MeshError::InvalidPrimitive));
        same(&mesh, &before);
        println!("R61_AFFINE_REJECT empty_skin_joints={joints} exact=true");
    }
}
#[test]
fn r61_invalid_or_unrepresentable_transform_rejects_atomically() {
    let src = source();
    let before = src.clone();
    let mut projective = Mat4::IDENTITY;
    projective.elements[3] = 0.125;
    let mut nonfinite = Mat4::IDENTITY;
    nonfinite.elements[12] = f32::NAN;
    for (label, transform) in [
        ("projective", projective),
        ("nonfinite", nonfinite),
        ("singular", Mat4::from_scale(Vec3::new(0., 1., 1.))),
    ] {
        assert_eq!(bake(&src, transform), Err(MeshError::InvalidPrimitive));
        same(&src, &before);
        println!("R61_AFFINE_REJECT transform={label} exact=true");
    }
    let mut huge = source();
    huge.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[f32::MAX, 0., 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    let before = huge.clone();
    let scale = Mat4::from_scale(Vec3::new(2., 1., 1.));
    assert!(plain(&huge).transformed(scale).is_ok());
    assert_eq!(bake(&huge, scale), Err(MeshError::InvalidMorphTarget));
    same(&huge, &before);
    println!("R61_AFFINE_REJECT delta_overflow=true base_finite=true exact=true");
    let huge = MeshData::from_vertices(
        vec![Vertex {
            position: Vec3::X * f32::MAX,
            normal: Vec3::Z,
            uv: [0.; 2],
        }],
        Vec::new(),
    )
    .unwrap();
    let before = huge.clone();
    assert_eq!(bake(&huge, scale), Err(MeshError::NonFiniteVertex));
    same(&huge, &before);
    println!("R61_AFFINE_REJECT base_overflow=true exact=true");
}
#[test]
fn r61_morph_free_empty_and_raw_topologies_preserve_existing_semantics() {
    let no_morphs = plain(&source());
    for reflected in [false, true] {
        same(
            &bake(&no_morphs, matrix(reflected)).unwrap(),
            &no_morphs.transformed(matrix(reflected)).unwrap(),
        );
    }
    let src = source();
    for (topology, indices) in [
        (Topology::LineList, vec![1, 0, 2, 1]),
        (Topology::PointList, vec![2, 0, 1, 0]),
    ] {
        let mut mesh = MeshData::from_vertices_with_topology(
            src.vertices().to_vec(),
            indices.clone(),
            topology,
        )
        .unwrap();
        mesh.set_morph_targets(src.morph_targets().to_vec())
            .unwrap();
        let before = mesh.clone();
        let out = bake(&mesh, matrix(true)).unwrap();
        let expected = manual(true);
        assert_eq!(out.vertices(), expected.vertices());
        assert_eq!(out.morph_targets(), expected.morph_targets());
        assert_eq!(out.topology(), topology);
        assert_eq!(out.indices(), indices);
        assert_eq!(
            out.morphed_bounds(&WEIGHTS[2]),
            expected.morphed_bounds(&WEIGHTS[2])
        );
        same(&mesh, &before);
        println!("R61_AFFINE_RAW topology={topology:?} exact=true");
    }
    let mut empty =
        MeshData::from_vertices_with_topology(Vec::new(), Vec::new(), Topology::PointList).unwrap();
    empty.set_tangents(Some(Vec::new())).unwrap();
    empty.set_uv1(Some(Vec::new())).unwrap();
    empty.set_source_uv0(Some(Vec::new())).unwrap();
    empty.set_colors(Some(Vec::new())).unwrap();
    empty
        .set_morph_targets(vec![MorphTarget {
            name: Some("empty".into()),
            ..Default::default()
        }])
        .unwrap();
    let before = empty.clone();
    let out = bake(&empty, matrix(true)).unwrap();
    same(&out, &before);
    assert_eq!(out.bounds(), None);
    assert_eq!(out.morphed_bounds(&[1.]), None);
    println!("R61_AFFINE_EMPTY named_empty=true streams_exact=true");
}
