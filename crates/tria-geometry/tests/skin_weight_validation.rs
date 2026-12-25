//! Public skin-weight ingestion errors must be atomic and preserve valid rest fallbacks.
use tria_geometry::{MeshData, MeshError};

#[test]
fn invalid_skin_weight_updates_are_rejected_atomically() {
    let mesh = MeshData::plane(1., 1.).unwrap();
    let count = mesh.vertices().len();
    let joints = vec![[0, 1, 0, 0]; count];
    let initial = vec![[1., 0., 0., 0.]; count];
    let mut mesh = mesh.with_skinning(joints.clone(), initial.clone()).unwrap();
    assert!(mesh.is_fully_weighted());
    let before = mesh.clone();
    for (weights, error) in [
        (
            vec![[2., -1., 0., 0.]; count],
            MeshError::InvalidSkinWeights,
        ),
        (
            vec![[f32::MAX, f32::MAX, 0., 0.]; count],
            MeshError::InvalidSkinWeights,
        ),
        (
            vec![[f32::NAN, 0., 0., 0.]; count],
            MeshError::NonFiniteVertex,
        ),
        (
            vec![[f32::INFINITY, 0., 0., 0.]; count],
            MeshError::NonFiniteVertex,
        ),
        (
            vec![[1., 0., 0., 0.]; count - 1],
            MeshError::AttributeLengthMismatch,
        ),
    ] {
        assert_eq!(mesh.set_weights(Some(weights.clone())), Err(error));
        assert_eq!(
            mesh, before,
            "rejected edit must preserve the entire mesh and cached flag"
        );
        assert_eq!(
            MeshData::plane(1., 1.)
                .unwrap()
                .with_skinning(joints.clone(), weights),
            Err(error)
        );
    }
    // Even an invalid later vertex must not be hidden by an earlier zero
    // weight (which makes fully_weighted false).
    mesh.set_weights(Some(vec![[0.; 4]; count])).unwrap();
    assert!(!mesh.is_fully_weighted());
    let before = mesh.clone();
    let mut bad = vec![[0.; 4]; count];
    bad[count - 1] = [1., -1., 0., 0.];
    assert_eq!(
        mesh.set_weights(Some(bad)),
        Err(MeshError::InvalidSkinWeights)
    );
    assert_eq!(mesh, before);
}

#[test]
fn valid_positive_unnormalized_zero_and_tiny_streams_keep_existing_semantics() {
    let mut mesh = MeshData::plane(1., 1.).unwrap();
    let count = mesh.vertices().len();
    for (w, fully_weighted) in [
        ([0.5, 0.5, 0., 0.], true),
        ([2., 2., 0., 0.], true),
        ([f32::MAX, 0., 0., 0.], true),
        ([0., 0., 0., -0.], false),
        ([1e-6, 0., 0., 0.], false),
    ] {
        let stream = vec![w; count];
        mesh.set_weights(Some(stream.clone())).unwrap();
        assert_eq!(mesh.weights(), Some(stream.as_slice()));
        assert_eq!(mesh.is_fully_weighted(), fully_weighted);
        assert!(mesh.validate().is_ok());
    }
    mesh.set_weights(None).unwrap();
    assert!(mesh.weights().is_none());
    assert!(!mesh.is_fully_weighted());
}

#[test]
fn cached_active_joints_track_both_streams_and_renderer_rest_threshold() {
    let mut mesh = MeshData::plane(1., 1.).unwrap();
    assert_eq!(mesh.vertices().len(), 4);
    let weights = vec![
        [1., 0., 0., 0.],
        [0.5, 0.5, 0., 0.],
        [1e-6, 0., 0., 0.],
        [f32::MAX, f32::from_bits(1), 0., 0.],
    ];
    let joints = vec![
        [4, 8, 9, 10],
        [2, 4, 65535, 0],
        [60000, 0, 0, 0],
        [u16::MAX, 55, 0, 0],
    ];
    // Independently authored streams in either order must update the cache.
    mesh.set_weights(Some(weights.clone())).unwrap();
    assert!(mesh.active_skin_joints().is_empty());
    mesh.set_joints(Some(joints.clone())).unwrap();
    assert_eq!(mesh.active_skin_joints(), &[2, 4, u16::MAX]);
    assert!(!mesh.is_fully_weighted());
    let built = MeshData::plane(1., 1.)
        .unwrap()
        .with_skinning(joints.clone(), weights.clone())
        .unwrap();
    assert_eq!(mesh, built);
    mesh.set_joints(Some(vec![[11, 12, 13, 14]; 4])).unwrap();
    assert_eq!(mesh.active_skin_joints(), &[11, 12]);
    let before = mesh.clone();
    assert_eq!(
        mesh.set_joints(Some(vec![[0; 4]; 3])),
        Err(MeshError::AttributeLengthMismatch)
    );
    assert_eq!(mesh, before);
    assert_eq!(
        mesh.set_weights(Some(vec![[2., -1., 0., 0.]; 4])),
        Err(MeshError::InvalidSkinWeights)
    );
    assert_eq!(mesh, before);
    mesh.set_weights(None).unwrap();
    assert!(mesh.active_skin_joints().is_empty());
    mesh.set_weights(Some(weights.clone())).unwrap();
    assert_eq!(mesh.active_skin_joints(), &[11, 12]);
    mesh.set_joints(None).unwrap();
    assert!(mesh.active_skin_joints().is_empty());
    mesh.set_joints(Some(joints)).unwrap();
    assert_eq!(mesh.active_skin_joints(), &[2, 4, u16::MAX]);
    mesh.set_weights(Some(vec![[0.; 4]; 4])).unwrap();
    assert!(mesh.active_skin_joints().is_empty());
}
