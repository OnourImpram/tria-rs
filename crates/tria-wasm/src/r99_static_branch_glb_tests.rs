//! Desired branch raw ABI; old source must fail at the sole new method.
use super::r99_static_branch_glb_controls::*;
use super::*;
fn bounded(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.export_scene_glb_branch(id, cap)
}
#[test]
fn r99_raw_bounded_branch_full_identity_and_wire() {
    for (tag, textured) in [("plain", false), ("texture", true)] {
        let (mut e, id) = engine(false, textured);
        let image = e.render_cpu().unwrap();
        let stamp = raw_stamp(&e);
        let node = *e.nodes.get(id).unwrap();
        let old = e.export_scene_glb(false).unwrap();
        let (reference, _) = engine(true, textured);
        let expected = legacy(&reference.stage, reference.stage.scene.roots()[0]);
        // Selecting the actual shell as a root in the reference has identical admitted
        // geometry because the independently authored shell has no geometry.
        let expected_selected = legacy(&e.stage, node);
        assert_eq!(expected_selected, expected);
        let cap = u32::try_from(expected.len()).unwrap();
        let mut bytes = bounded(&e, id, cap).unwrap();
        assert_eq!(bytes, expected);
        bytes[0] ^= 255;
        assert_eq!(bounded(&e, id, cap + 1).unwrap(), expected);
        for bad in [0, cap - 1, CAP as u32 + 1] {
            assert!(bounded(&e, id, bad).unwrap_err().0.contains("`max_bytes`"));
        }
        assert!(
            bounded(&e, u32::MAX, CAP as u32)
                .unwrap_err()
                .0
                .contains("no such object")
        );
        assert_eq!(raw_stamp(&e), stamp);
        assert_eq!(e.export_scene_glb(false).unwrap(), old);
        round_trip(&expected, &reference.stage, tag);
        assert_eq!(e.render_cpu().unwrap(), image);
        let old_id = e.nodes.len() as u32;
        let next = e
            .add_node(
                "next",
                None,
                None,
                None,
                &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
                true,
            )
            .unwrap();
        assert_eq!(next, old_id);
        assert_eq!(e.remove_node(next).unwrap(), 1);
        assert!(
            bounded(&e, next, CAP as u32)
                .unwrap_err()
                .0
                .contains("no such object")
        );
        println!(
            "R99_BRANCH_RAW {tag} cap=exact,under,over,zero,max+1 stale=true owned=true no_id=true unchanged=true"
        );
    }
}
#[test]
fn r99_raw_bounded_scope_rejects_only_selected_active() {
    let (mut e, id) = engine(false, false);
    let n = *e.nodes.get(id).unwrap();
    let child = add(&mut e.stage, Some(n), "point", Vec3::ZERO, Vec3::ONE, true);
    let g = e
        .stage
        .meshes
        .insert(tria::geometry::MeshData::from_points(vertices(0.), vec![0]).unwrap());
    let m = e.stage.materials.insert(simple_color(RED));
    e.stage.attach(child, g, m).unwrap();
    let child_id = e.register_node(child);
    let old = legacy(&e.stage, n);
    let stamp = raw_stamp(&e);
    assert!(
        bounded(&e, id, CAP as u32)
            .unwrap_err()
            .0
            .contains("`topology`")
    );
    assert_eq!(raw_stamp(&e), stamp);
    assert_eq!(legacy(&e.stage, n), old);
    e.set_node_draw_layer_mask(child_id, 0).unwrap();
    let filtered = bounded(&e, id, CAP as u32).unwrap();
    assert_eq!(filtered, legacy(&e.stage, n));
    e.set_node_visible(child_id, false).unwrap();
    let hidden = bounded(&e, id, CAP as u32).unwrap();
    assert_eq!(hidden, legacy(&e.stage, n));
    assert!(
        bounded(&e, child_id, CAP as u32)
            .unwrap_err()
            .0
            .contains("`node`")
    );
    e.set_node_visible(id, false).unwrap();
    assert!(
        bounded(&e, id, CAP as u32)
            .unwrap_err()
            .0
            .contains("`node`")
    );
    wire("scope", "filtered", &filtered);
    wire("scope", "hidden", &hidden);
    println!(
        "R99_BRANCH_RAW scope active-point-denied=true mask-allowed=true hidden-allowed=true hidden-root-denied=true unchanged=true"
    );
}
