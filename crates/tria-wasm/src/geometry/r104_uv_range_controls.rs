//! Frozen healthy OLD controls for isolated, bounded primary sampling UV edits.
use super::*;
use std::sync::Arc;

#[test]
fn r104_uv_range_native_existing_whole_edit_and_hidden_uv0_control() {
    // Existing R95 test-only authored fixture includes UV1 and hidden UV0,
    // distinct non-unit normals, signed zeros and a complete literal packet.
    use super::r95_vertex_attribute_range_controls::{
        GREEN, PAYLOAD, U, U0, U1, allocation, authored, packet, words,
    };
    let mut e = TriaEngine::new(16, 16).unwrap();
    let g = authored(&mut e);
    let clone = e.clone_geometry(g).unwrap();
    let original = allocation(&e, g);
    let before = e.geometry_attributes_snapshot(g, PAYLOAD).unwrap();
    assert_eq!(before, packet(GREEN));
    assert_eq!(static_mesh_payload(&original), Some(PAYLOAD as usize));
    assert!(e.geometry_attributes_snapshot(g, PAYLOAD - 1).is_err());
    let prior = e.geometry_attribute_range(g, 2, 3, 2, 16).unwrap();
    assert_eq!(words(&prior), words(&U[6..10]));
    let patch = [-0., 1.5, 2., -0.25];
    assert!(
        e.update_geometry(
            g,
            None,
            None,
            None,
            Some(patch.to_vec()),
            None,
            None,
            None,
            None,
        )
        .is_err()
    );
    assert!(Arc::ptr_eq(&original, &allocation(&e, g)));
    assert_eq!(e.geometry_attributes_snapshot(g, PAYLOAD).unwrap(), before);
    let mut full = U;
    full[6..10].copy_from_slice(&patch);
    e.update_geometry(
        g,
        None,
        None,
        None,
        Some(full.to_vec()),
        None,
        None,
        None,
        None,
    )
    .unwrap();
    let updated = allocation(&e, g);
    assert!(!Arc::ptr_eq(&original, &updated));
    assert!(Arc::ptr_eq(&original, &allocation(&e, clone)));
    assert_eq!(
        words(&e.geometry_attribute_range(g, 2, 0, 6, 48).unwrap()),
        words(&full)
    );
    assert_eq!(
        words(&e.geometry_attribute_range(g, 3, 0, 6, 48).unwrap()),
        words(&U1)
    );
    assert_eq!(
        words(&e.geometry_attribute_range(g, 4, 0, 6, 48).unwrap()),
        words(&U0)
    );
    assert_eq!(words(&prior), words(&U[6..10]));
    assert_eq!(
        e.geometry_attributes_snapshot(clone, PAYLOAD).unwrap(),
        before
    );
    let mut expected = before;
    // Header 20 bytes, then six xyz positions and six xyz normals.
    let uv_start = 20 + 6 * 3 * 4 * 2;
    for (i, value) in full.iter().enumerate() {
        expected[uv_start + i * 4..uv_start + i * 4 + 4].copy_from_slice(&value.to_le_bytes());
    }
    assert_eq!(
        e.geometry_attributes_snapshot(g, PAYLOAD).unwrap(),
        expected
    );
    println!(
        "R104_UV_RANGE_NATIVE_LEGACY payload=504 selected=16 full_partial_denied=true complete_cap=true hidden_uv0=true uv1=true owned=true clone=true exact_packet=true"
    );
}
