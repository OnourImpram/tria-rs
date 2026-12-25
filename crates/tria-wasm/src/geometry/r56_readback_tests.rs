use super::*;

const POSITIONS: [f32; 9] = [-0.5, -0.5, -0.0, 0.5, -0.5, 0.0, 0.0, 0.5, 0.0];
const INDICES: [u32; 3] = [1, 2, 0];

fn mesh(e: &mut TriaEngine, p: &[f32], i: Option<&[u32]>, topology: Option<&str>) -> u32 {
    e.create_geometry(
        p.to_vec(),
        i.map(<[_]>::to_vec),
        None,
        None,
        None,
        None,
        None,
        topology.map(str::to_owned),
    )
    .unwrap()
}

fn expect_packet(topology: u32, p: &[f32], i: &[u32]) -> Vec<u8> {
    let mut expected = Vec::new();
    for v in [topology, (p.len() / 3) as u32, i.len() as u32] {
        expected.extend(v.to_le_bytes());
    }
    expected.extend(p.iter().flat_map(|value| value.to_le_bytes()));
    expected.extend(i.iter().flat_map(|value| value.to_le_bytes()));
    expected
}

#[test]
fn r56_exact_local_packet_for_all_topologies_and_current_stored_mesh() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = mesh(&mut e, &POSITIONS, Some(&INDICES), None);
    let implicit = mesh(&mut e, &POSITIONS, None, None);
    let line = mesh(&mut e, &POSITIONS[..6], None, Some("lines"));
    let points = mesh(&mut e, &POSITIONS, Some(&[2, 0]), Some("points"));
    let box_id = e.primitive_geometry("box").unwrap();
    let empty = e.geometry_edges(box_id, std::f64::consts::PI).unwrap();
    let first = e.geometry_mesh_snapshot(id, 48).unwrap();
    assert_eq!(first, expect_packet(0, &POSITIONS, &INDICES));
    assert_eq!(first.len(), 60);
    assert_eq!(
        e.geometry_mesh_snapshot(implicit, 48).unwrap(),
        expect_packet(0, &POSITIONS, &[0, 1, 2])
    );
    assert_eq!(
        e.geometry_mesh_snapshot(line, 32).unwrap(),
        expect_packet(1, &POSITIONS[..6], &[0, 1])
    );
    assert_eq!(
        e.geometry_mesh_snapshot(points, 44).unwrap(),
        expect_packet(2, &POSITIONS, &[2, 0])
    );
    assert_eq!(
        e.geometry_mesh_snapshot(empty, 0).unwrap(),
        expect_packet(1, &[], &[])
    );
    let mut changed = POSITIONS;
    changed[0] = -2.0;
    e.update_geometry(
        id,
        Some(changed.to_vec()),
        Some(vec![0, 1, 2]),
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
    assert_eq!(
        e.geometry_mesh_snapshot(id, 48).unwrap(),
        expect_packet(0, &changed, &[0, 1, 2])
    );
    assert_eq!(first, expect_packet(0, &POSITIONS, &INDICES));
    e.remove_geometry(id).unwrap();
    assert!(e.geometry_mesh_snapshot(id, 48).is_err());
    assert_eq!(first, expect_packet(0, &POSITIONS, &INDICES));
}

#[test]
fn r56_combined_payload_budget_and_invalid_ids_leave_scene_and_resources_unchanged() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = mesh(&mut e, &POSITIONS, Some(&INDICES), None);
    let retired = mesh(&mut e, &POSITIONS, None, None);
    e.remove_geometry(retired).unwrap();
    let material = e.set_material(None, "unlit", &[1.0]).unwrap();
    e.add_node(
        "moved",
        None,
        Some(id),
        Some(material),
        &[10.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0],
        true,
    )
    .unwrap();
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let counts = (e.geometries.len(), e.stage.meshes.len());
    for budget in [0, 36, 47, 64 * 1024 * 1024 + 1, u32::MAX] {
        assert!(
            e.geometry_mesh_snapshot(id, budget)
                .unwrap_err()
                .0
                .contains("maxBytes")
        );
    }
    for dead in [retired, u32::MAX] {
        assert!(
            e.geometry_mesh_snapshot(dead, 48)
                .unwrap_err()
                .0
                .contains("geometryId")
        );
    }
    assert_eq!(
        e.geometry_mesh_snapshot(id, 48).unwrap(),
        expect_packet(0, &POSITIONS, &INDICES)
    );
    assert_eq!(
        e.geometry_mesh_snapshot(id, 64 * 1024 * 1024).unwrap(),
        expect_packet(0, &POSITIONS, &INDICES)
    );
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
    assert_eq!(
        mesh(&mut e, &POSITIONS, None, None),
        retired + 1,
        "reads and rejections must not consume IDs"
    );
}
