//! Existing public manual expansion is a positive oracle, not an old bug.
mod r59_corner_support;
use r59_corner_support::*;
use tria_geometry::Topology;
#[test]
fn legacy_manual_rich_copy_retains_every_authored_corner() {
    let source = rich_source();
    let before = source.clone();
    let welded = source.welded(0.).unwrap();
    assert_eq!(welded.vertices().len(), 4);
    let manual = manual_expand(&source);
    assert_rich(&source, &manual);
    assert_eq!(source, before);
    print_rich_bits(&manual);
    println!(
        "R59_LEGACY_CORNERS vertex_count=6 topology=triangles source_unchanged=true rich_streams_exact=true active_joints=3 bounds_exact=true picks_exact=true"
    );
}
#[test]
fn legacy_manual_nontriangle_and_empty_copy_controls() {
    for (topology, order) in [
        (Topology::LineList, &[2, 0, 2, 1][..]),
        (Topology::PointList, &[2, 2, 0][..]),
        (Topology::TriangleList, &[][..]),
    ] {
        let source = simple(topology, order);
        let manual = manual_expand(&source);
        assert_mapping(&source, &manual);
        println!(
            "R59_LEGACY_TOPOLOGY topology={topology:?} occurrences={} explicit_copy=true",
            order.len()
        );
    }
}
