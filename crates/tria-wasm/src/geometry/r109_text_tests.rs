use super::*;
const FONT: &[u8] = &[
    0, 1, 0, 0, 0, 7, 0, 64, 0, 2, 0, 48, 99, 109, 97, 112, 0, 103, 0, 128, 0, 0, 0, 124, 0, 0, 0,
    52, 103, 108, 121, 102, 11, 117, 8, 129, 0, 0, 0, 176, 0, 0, 0, 92, 104, 101, 97, 100, 97, 204,
    67, 154, 0, 0, 1, 12, 0, 0, 0, 54, 104, 104, 101, 97, 3, 33, 255, 59, 0, 0, 1, 68, 0, 0, 0, 36,
    104, 109, 116, 120, 6, 64, 0, 150, 0, 0, 1, 104, 0, 0, 0, 12, 108, 111, 99, 97, 0, 0, 0, 128,
    0, 0, 1, 116, 0, 0, 0, 16, 109, 97, 120, 112, 0, 8, 0, 16, 0, 0, 1, 132, 0, 0, 0, 32, 0, 0, 0,
    1, 0, 3, 0, 1, 0, 0, 0, 12, 0, 4, 0, 40, 0, 0, 0, 6, 0, 4, 0, 1, 0, 2, 0, 73, 0, 79, 255, 255,
    0, 0, 0, 73, 0, 79, 255, 255, 255, 184, 255, 179, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 100, 0, 0,
    1, 44, 2, 188, 0, 3, 0, 0, 1, 1, 1, 1, 0, 100, 0, 0, 0, 200, 0, 0, 0, 0, 2, 188, 0, 0, 253, 68,
    0, 0, 0, 2, 0, 50, 0, 0, 2, 138, 2, 188, 0, 3, 0, 7, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 50, 0, 0,
    2, 88, 0, 0, 254, 62, 1, 44, 0, 0, 254, 212, 0, 0, 2, 188, 0, 0, 253, 68, 0, 150, 0, 0, 1, 144,
    0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 95, 15, 60, 245, 0, 0, 3, 232, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 188, 2, 188, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0,
    1, 0, 0, 3, 32, 255, 56, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 3, 1, 244, 0, 0, 1, 144, 0, 100, 2, 188, 0, 50, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    36, 0, 0, 0, 92, 0, 1, 0, 0, 0, 3, 0, 16, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0,
];

#[test]
fn r109_text_rejection_is_atomic_across_registry_and_mesh_store() {
    let mut e = TriaEngine::new(32, 32).unwrap();
    let good = [1.0, 0.2, 0.0, 0.0];
    let anchor = e.create_text_geometry(FONT, "I", &good, 912.0).unwrap();
    let original = e.geometry_attributes_snapshot(anchor, 912).unwrap();
    let before = (e.geometries.len(), e.stage.meshes.len());
    for (next, (font, text, opt, bytes)) in (anchor + 1..).zip([
        (FONT, "I", good, 911.0),
        (FONT, "I", [1.0, 0.2, 0.01, 1.0], 912.0),
        (FONT, "I", [f64::NAN, 0.0, 0.0, 0.0], 912.0),
        (&[1, 2, 3][..], "I", good, 912.0),
        (FONT, "", good, 912.0),
    ]) {
        assert!(e.create_text_geometry(font, text, &opt, bytes).is_err());
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), before);
        assert!(e.geometries.get(next).is_err());
        assert_eq!(
            e.geometry_attributes_snapshot(anchor, 912).unwrap(),
            original
        );
        let id = e.create_text_geometry(FONT, "I", &good, 912.0).unwrap();
        assert_eq!(id, next);
        e.remove_geometry(id).unwrap();
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), before);
    }
}

#[test]
fn r109_text_raw_snapshot_preserves_authored_world_bounds() {
    let mut e = TriaEngine::new(32, 32).unwrap();
    for size in [0.01_f64, 1.0, 2.5] {
        let id = e
            .create_text_geometry(FONT, "I", &[size, 0.0, 0.0, 0.0], 152.0)
            .unwrap();
        let packet = e.geometry_attributes_snapshot(id, 152).unwrap();
        assert_eq!(packet.len(), 172);
        let read = |at: usize| f32::from_le_bytes(packet[at..at + 4].try_into().unwrap());
        let points: Vec<[f32; 3]> = (0..4)
            .map(|i| [read(20 + i * 12), read(24 + i * 12), read(28 + i * 12)])
            .collect();
        for (axis, min, max) in [(0, 0.1, 0.3), (1, 0.0, 0.7), (2, 0.0, 0.0)] {
            let lo = points.iter().map(|p| p[axis]).fold(f32::INFINITY, f32::min);
            let hi = points
                .iter()
                .map(|p| p[axis])
                .fold(f32::NEG_INFINITY, f32::max);
            assert!((lo - min * size as f32).abs() < 1e-6 * size as f32);
            assert!((hi - max * size as f32).abs() < 1e-6 * size as f32);
        }
        e.remove_geometry(id).unwrap();
    }
}
