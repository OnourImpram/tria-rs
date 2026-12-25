//! Additive explicit per-original-index corner expansion.
mod r59_corner_support;
use r59_corner_support::*;
use tria_geometry::{MeshError, Topology};

#[test]
fn expanded_corner_streams_and_rest_queries_preserve_every_source_value() {
    let source = rich_source();
    let before = source.clone();
    let expanded = source.expanded_indices(6).unwrap();
    assert_rich(&source, &expanded);
    assert_eq!(source, before);
    assert_eq!(expanded, manual_expand(&source));
    print_rich_bits(&expanded);
    println!(
        "R59_CORNERS vertex_count=6 topology=triangles source_unchanged=true rich_streams_exact=true active_joints=3 bounds_exact=true picks_exact=true"
    );
}
#[test]
fn expanded_lines_points_and_empty_retain_assembly_and_optional_presence() {
    for (topology, order) in [
        (Topology::LineList, &[2, 0, 2, 1][..]),
        (Topology::PointList, &[2, 2, 0][..]),
        (Topology::TriangleList, &[][..]),
        (Topology::LineList, &[][..]),
        (Topology::PointList, &[][..]),
    ] {
        let source = simple(topology, order);
        let before = source.clone();
        let expanded = source.expanded_indices(order.len()).unwrap();
        assert_mapping(&source, &expanded);
        assert_eq!(expanded, manual_expand(&source));
        assert_eq!(source, before);
        if order.is_empty() {
            assert!(expanded.bounds().is_none());
            assert_eq!(expanded.colors(), Some(&[][..]));
        }
        println!(
            "R59_TOPOLOGY topology={topology:?} occurrences={} preserved=true empty={}",
            order.len(),
            order.is_empty()
        );
    }
}
#[test]
fn expanded_budget_and_unreferenced_rest_weight_metadata_are_explicit() {
    let mut source = rich_source();
    let mut weights = source.weights().unwrap().to_vec();
    weights[3] = [1., 0., 0., 0.];
    weights[4] = [0.; 4];
    source.set_weights(Some(weights)).unwrap();
    assert!(!source.is_fully_weighted());
    let before = source.clone();
    for limit in [0, 5] {
        assert_eq!(
            source.expanded_indices(limit),
            Err(MeshError::TooManyVertices)
        );
        assert_eq!(source, before);
    }
    let expanded = source.expanded_indices(6).unwrap();
    assert_mapping(&source, &expanded);
    assert!(expanded.is_fully_weighted());
    assert_eq!(expanded.active_skin_joints(), [0, 1, 2, 3]);
    assert_eq!(source, before);
    println!(
        "R59_BUDGET rejected=2 exact_limit=6 input_unchanged=true used_weight_metadata_rebuilt=true"
    );
}
#[test]
fn independent_skin_stream_presence_and_repeated_reverse_indices_are_preserved() {
    for (joints, weights) in [(true, false), (false, true)] {
        let mut source = rich_source();
        if !joints {
            source.set_joints(None).unwrap();
        }
        if !weights {
            source.set_weights(None).unwrap();
        }
        let expanded = source.expanded_indices(6).unwrap();
        assert_mapping(&source, &expanded);
        assert_eq!(expanded.joints().is_some(), joints);
        assert_eq!(expanded.weights().is_some(), weights);
        assert!(expanded.active_skin_joints().is_empty());
        println!("R59_UNPAIRED joints={joints} weights={weights} preserved=true");
    }
    let mut source = simple(Topology::TriangleList, &[2, 1, 0, 2, 1, 0, 0, 1, 2]);
    source.set_colors(None).unwrap();
    let expanded = source.expanded_indices(9).unwrap();
    assert_mapping(&source, &expanded);
    assert_eq!(expanded.vertices().len(), 9);
    assert_eq!(expanded.triangle_count(), 3);
    println!("R59_REPEATED triangles=3 corners=9 original_order=true");
}
