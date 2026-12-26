//! Prospective checked merge (expected sole missing function E0425 before implementation).
mod r62_compatible_merge_support;
use r62_compatible_merge_support::*;
use tria_geometry::{MeshData, MeshError, MorphTarget, Topology, merge_meshes};
fn merge(
    meshes: &[&MeshData],
    max_vertices: usize,
    max_indices: usize,
) -> Result<MeshData, MeshError> {
    tria_geometry::merge_meshes_compatible(meshes, max_vertices, max_indices)
}
#[test]
fn r62_compatible_merge_preserves_all_occurrences_and_morph_streams() {
    let (a, b) = (source(false), source(true));
    let (aa, bb) = (a.clone(), b.clone());
    let out = merge(&[&a, &b], 7, 6).unwrap();
    assert_join(&out, &a, &b);
    print_words(&out);
    let (plain_a, plain_b) = (plain(&a), plain(&b));
    same(
        &merge(&[&plain_a, &plain_b], 7, 6).unwrap(),
        &merge_meshes(&[&plain_a, &plain_b]).unwrap(),
    );
    same(&a, &aa);
    same(&b, &bb);
    println!(
        "R62_MERGE_DESIRED all_streams=true indices=true unused=true old_plain_exact=true source_exact=true"
    );
}
#[test]
fn r62_checked_budgets_reject_before_output() {
    let (a, b) = (source(false), source(true));
    let (aa, bb) = (a.clone(), b.clone());
    assert_eq!(merge(&[&a, &b], 6, 6), Err(MeshError::TooManyVertices));
    assert_eq!(merge(&[&a, &b], 7, 5), Err(MeshError::InvalidIndexCount));
    assert_eq!(merge(&[], 7, 6), Err(MeshError::InvalidPrimitive));
    assert!(merge(&[&a, &b], 7, 6).is_ok());
    same(&a, &aa);
    same(&b, &bb);
    println!(
        "R62_MERGE_BUDGET vertex_rejected=true index_rejected=true empty_slice=true exact_fit=true source_exact=true"
    );
}
#[test]
fn r62_incompatible_topology_optional_streams_and_skin_reject() {
    let a = source(false);
    let aa = a.clone();
    for label in ["tangent", "uv1", "source_uv0", "color"] {
        let mut b = source(true);
        match label {
            "tangent" => b.set_tangents(None).unwrap(),
            "uv1" => b.set_uv1(None).unwrap(),
            "source_uv0" => b.set_source_uv0(None).unwrap(),
            "color" => b.set_colors(None).unwrap(),
            _ => unreachable!(),
        }
        let bb = b.clone();
        assert_eq!(merge(&[&a, &b], 7, 6), Err(MeshError::InvalidPrimitive));
        same(&b, &bb);
        println!("R62_MERGE_REJECT optional={label} exact=true");
    }
    let b = MeshData::from_vertices_with_topology(
        source(true).vertices().to_vec(),
        vec![0, 1],
        Topology::LineList,
    )
    .unwrap();
    let bb = b.clone();
    assert_eq!(merge(&[&a, &b], 7, 6), Err(MeshError::InvalidPrimitive));
    same(&b, &bb);
    println!("R62_MERGE_REJECT topology=true exact=true");
    for (joints, weights) in [(true, false), (false, true), (true, true)] {
        let mut b = source(true);
        if joints {
            b.set_joints(Some(vec![[0; 4]; 3])).unwrap();
        }
        if weights {
            b.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
        }
        let bb = b.clone();
        assert_eq!(merge(&[&a, &b], 7, 6), Err(MeshError::InvalidPrimitive));
        same(&b, &bb);
        println!("R62_MERGE_REJECT joints={joints} weights={weights} exact=true");
    }
    for joint in [false, true] {
        let mut b = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
        if joint {
            b.set_joints(Some(Vec::new())).unwrap();
        } else {
            b.set_weights(Some(Vec::new())).unwrap();
        }
        let bb = b.clone();
        assert_eq!(merge(&[&b], 0, 0), Err(MeshError::InvalidPrimitive));
        same(&b, &bb);
        println!("R62_MERGE_REJECT empty_skin_joints={joint} exact=true");
    }
    same(&a, &aa);
}
#[test]
fn r62_incompatible_morph_names_order_streams_and_counts_reject() {
    let a = source(false);
    let aa = a.clone();
    for label in [
        "count",
        "name",
        "order",
        "position",
        "normal",
        "tangent",
        "present_zero",
    ] {
        let mut b = source(true);
        let mut targets = b.morph_targets().to_vec();
        match label {
            "count" => {
                targets.pop();
            }
            "name" => targets[0].name = Some("Other".into()),
            "order" => targets.swap(0, 1),
            "position" => targets[0].position_deltas.clear(),
            "normal" => targets[0].normal_deltas.clear(),
            "tangent" => targets[0].tangent_deltas.clear(),
            "present_zero" => targets[2].position_deltas = vec![[0.; 3]; 3],
            _ => unreachable!(),
        }
        b.set_morph_targets(targets).unwrap();
        let bb = b.clone();
        assert_eq!(merge(&[&a, &b], 7, 6), Err(MeshError::InvalidPrimitive));
        same(&b, &bb);
        println!("R62_MERGE_REJECT morph={label} exact=true");
    }
    same(&a, &aa);
}
#[test]
fn r62_raw_topology_and_empty_matching_schema_preserve_indices_and_presence() {
    for (topology, indices, expected) in [
        (
            Topology::LineList,
            vec![0, 1, 1, 0],
            vec![0, 1, 1, 0, 4, 5, 5, 4],
        ),
        (Topology::PointList, vec![2, 0, 2], vec![2, 0, 2, 6, 4, 6]),
    ] {
        let make = |right: bool| {
            let src = source(right);
            let mut m = MeshData::from_vertices_with_topology(
                src.vertices().to_vec(),
                indices.clone(),
                topology,
            )
            .unwrap();
            m.set_morph_targets(src.morph_targets().to_vec()).unwrap();
            m
        };
        let (a, b) = (make(false), make(true));
        let (aa, bb) = (a.clone(), b.clone());
        let out = merge(&[&a, &b], 7, expected.len()).unwrap();
        assert_eq!(out.indices(), expected);
        assert_eq!(out.topology(), topology);
        assert_eq!(out.vertices(), [a.vertices(), b.vertices()].concat());
        for (got, (l, r)) in out
            .morph_targets()
            .iter()
            .zip(a.morph_targets().iter().zip(b.morph_targets()))
        {
            assert_eq!(got.name, l.name);
            assert_eq!(
                got.position_deltas,
                [l.position_deltas.as_slice(), r.position_deltas.as_slice()].concat()
            );
            assert_eq!(
                got.normal_deltas,
                [l.normal_deltas.as_slice(), r.normal_deltas.as_slice()].concat()
            );
            assert_eq!(
                got.tangent_deltas,
                [l.tangent_deltas.as_slice(), r.tangent_deltas.as_slice()].concat()
            );
        }
        same(&a, &aa);
        same(&b, &bb);
        println!("R62_MERGE_RAW topology={topology:?} exact=true");
    }
    let mut a = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    a.set_colors(Some(Vec::new())).unwrap();
    a.set_uv1(Some(Vec::new())).unwrap();
    a.set_source_uv0(Some(Vec::new())).unwrap();
    a.set_tangents(Some(Vec::new())).unwrap();
    a.set_morph_targets(vec![MorphTarget {
        name: Some("empty".into()),
        ..Default::default()
    }])
    .unwrap();
    let before = a.clone();
    let out = merge(&[&a, &a], 0, 0).unwrap();
    same(&out, &before);
    same(&a, &before);
    assert_eq!(out.bounds(), None);
    assert_eq!(out.morphed_bounds(&[1.]), None);
    let mut b = a.clone();
    b.set_colors(None).unwrap();
    assert_eq!(merge(&[&a, &b], 0, 0), Err(MeshError::InvalidPrimitive));
    println!("R62_MERGE_EMPTY matching_presence=true mismatch_reject=true source_exact=true");
}
