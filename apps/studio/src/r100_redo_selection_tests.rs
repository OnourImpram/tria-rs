//! Test-only witness for the stale selected node after Redo of a tombstoned
//! branch. The retained historical R97 test is deliberately not altered here.
use super::*;
use std::path::PathBuf;

const WIRE: &[u8] = include_bytes!("../../../scripts/r100-studio-redo-selection/fixture.glb");
const BRANCH: &str = "R100Branch";
const CHILD: &str = "R100Child";
const PEER: &str = "R100Peer";

#[derive(Debug, PartialEq)]
struct Shot {
    rgba: Vec<u8>,
    document: String,
    glb: Vec<u8>,
    hierarchy: String,
    peer_roughness: f32,
    peer_metallic: f32,
}

fn write_once(dir: &Option<PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = dir {
        let path = dir.join(name);
        assert!(!path.exists(), "{path:?}");
        std::fs::write(path, bytes).unwrap();
    }
}

fn load_fixture() -> (Exhibit, NodeId, NodeId, NodeId) {
    let e = Exhibit::load(WIRE).unwrap();
    assert!(e.static_local_glb && e.can_export_static_glb());
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), 3);
    let find = |name| {
        world
            .iter()
            .find(|n| e.stage.scene.node(n.id).unwrap().name() == name)
            .unwrap()
            .id
    };
    let (branch, child, peer) = (find(BRANCH), find(CHILD), find(PEER));
    assert_eq!(e.stage.scene.node(child).unwrap().parent(), Some(branch));
    assert!(e.stage.node_bindings(branch).is_empty());
    assert_ne!(child, peer);
    assert_eq!(e.stage.node_bindings(child).len(), 1);
    assert_eq!(e.stage.node_bindings(peer).len(), 1);
    (e, branch, child, peer)
}

fn select(e: &mut Exhibit, id: NodeId, name: &str) {
    assert_eq!(e.select_hierarchy_node_raw(id.get()), name);
    assert_eq!(e.chosen, Some(id));
    assert_eq!(e.gizmo.target, Some(id));
}

fn override_control(e: &mut Exhibit, enabled: bool) {
    e.set_material_override(MaterialOverride {
        active: enabled,
        roughness: 0.35,
        metallic: 0.50,
        clearcoat: 0.0,
        sheen: 0.0,
        iridescence: 0.0,
    });
}

fn shot(e: &mut Exhibit, peer: NodeId, label: &str, out: &Option<PathBuf>) -> Shot {
    let (f, _) = e
        .frame_sized(128, 96, 0.0, 0.45, 0.24, 1.0, -0.28)
        .unwrap();
    let draw = f.draws.iter().find(|d| d.node == peer).unwrap();
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let rgba = fb.rgba8().to_vec();
    assert_eq!(rgba.len(), 128 * 96 * 4);
    assert!(rgba.as_chunks::<4>().0.iter().any(|p| p != &rgba[..4]));
    let document = e.export_scene_json().unwrap();
    let glb = e.export_static_glb().unwrap();
    let hierarchy = format!(
        r#"{{"tree":{},"parents":{}}}"#,
        e.scene_tree_json(),
        e.scene_tree_parents_json()
    );
    for (ext, bytes) in [
        ("rgba", rgba.as_slice()),
        ("json", document.as_bytes()),
        ("tree.json", hierarchy.as_bytes()),
        ("glb", glb.as_slice()),
    ] {
        write_once(out, &format!("{label}.{ext}"), bytes);
    }
    Shot {
        rgba,
        document,
        glb,
        hierarchy,
        peer_roughness: draw.material.roughness,
        peer_metallic: draw.material.metallic,
    }
}

fn assert_authored_same(a: &Shot, b: &Shot) {
    assert_eq!(a.document, b.document);
    assert_eq!(a.glb, b.glb);
    assert_eq!(a.hierarchy, b.hierarchy);
}

fn check_stack(e: &Exhibit, undo: usize, redo: usize) {
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (undo, redo));
    assert_eq!((e.can_undo(), e.can_redo()), (undo != 0, redo != 0));
}

fn observe_case(target_child: bool, out: &Option<PathBuf>) -> bool {
    let (mut e, branch, child, peer) = load_fixture();
    let name = if target_child { CHILD } else { BRANCH };
    let target = if target_child { child } else { branch };
    let tag = if target_child { "child" } else { "root" };

    select(&mut e, branch, BRANCH);
    e.set_gizmo_visible(true);
    e.set_gizmo_mode(GizmoMode::Scale);
    e.set_gizmo_space(GizmoSpace::World);
    override_control(&mut e, true);
    assert!(e.delete_selected().unwrap()); // Direct delete has always cleared both.
    assert!(e.chosen.is_none() && e.gizmo.target.is_none());
    assert!(e.history.is_tombstoned(branch) && e.history.is_tombstoned(child));
    assert!(!e.history.is_tombstoned(peer));
    check_stack(&e, 1, 0);
    let direct_on = shot(&mut e, peer, &format!("{tag}-direct-on"), out);
    assert_eq!(
        (direct_on.peer_roughness, direct_on.peer_metallic),
        (0.35, 0.50)
    );
    override_control(&mut e, false);
    let direct_off = shot(&mut e, peer, &format!("{tag}-direct-off"), out);
    assert_eq!(
        (direct_off.peer_roughness, direct_off.peer_metallic),
        (0.75, 0.0)
    );
    assert_authored_same(&direct_on, &direct_off);
    assert_ne!(direct_on.rgba, direct_off.rgba);
    override_control(&mut e, true);
    assert!(e.undo().unwrap());
    check_stack(&e, 0, 1);
    assert!(!e.history.is_tombstoned(branch) && !e.history.is_tombstoned(child));
    select(&mut e, target, name);
    e.gizmo.hovered_axis = Some(tria_extras::GizmoAxis::X);
    assert!(e.redo().unwrap());
    check_stack(&e, 1, 0);
    assert!(e.history.is_tombstoned(branch) && e.history.is_tombstoned(child));
    assert!(e.gizmo_visible);
    assert_eq!(e.gizmo.mode, GizmoMode::Scale);
    assert_eq!(e.gizmo.space, GizmoSpace::World);
    assert!(!e.gizmo.is_dragging() && e.gizmo.hovered_axis.is_none());
    let redo = shot(&mut e, peer, &format!("{tag}-redo"), out);
    assert_authored_same(&direct_on, &redo);
    let actual_clean = e.chosen.is_none()
        && e.gizmo.target.is_none()
        && e.selected_raw_id() == 0
        && e.selected_name().is_empty();
    if actual_clean {
        assert_eq!(redo, direct_on);
    } else {
        assert_eq!(e.chosen, Some(target));
        assert_eq!(e.gizmo.target, Some(target));
        assert_eq!(e.selected_name(), name);
        assert_eq!(redo, direct_off);
    }
    // Recovery is explicitly after the bad observation, never masks it.
    e.clear_hierarchy_selection();
    let cleared = shot(&mut e, peer, &format!("{tag}-cleared"), out);
    assert_eq!(cleared, direct_on);
    check_stack(&e, 1, 0);
    println!(
        "R100_REDO_OBS target={tag} selection_cleared={} override_on_pixels={} override_off_pixels={}",
        actual_clean, redo.rgba == direct_on.rgba, redo.rgba == direct_off.rgba
    );
    actual_clean
}

#[test]
fn r100_native_existing_redo_selection_reference_and_raw_observation() {
    let out = std::env::var_os("TRIA_R100_STUDIO_NATIVE_EVIDENCE").map(PathBuf::from);
    if let Some(out) = &out {
        assert!(out.is_dir());
    }
    write_once(&out, "authored.glb", WIRE);
    let root = observe_case(false, &out);
    let child = observe_case(true, &out);
    assert_eq!(root, child);
    println!("R100_REDO_REFERENCE root={root} child={child}");
}

#[test]
fn r100_native_desired_redo_reconciles_selected_root_and_descendant() {
    // Evaluate both paths before the assertion so the exact old observations
    // remain visible in a desired test's genuine red result.
    let root = observe_case(false, &None);
    let child = observe_case(true, &None);
    assert!(
        root && child,
        "R100_REDO_STALE_SELECTION: re-tombstoned chosen root/child must clear selection and restore global override"
    );
}

#[test]
fn r100_native_retained_sibling_and_authored_visibility_controls() {
    let (mut e, branch, child, peer) = load_fixture();
    select(&mut e, branch, BRANCH);
    assert!(e.delete_selected().unwrap());
    assert!(e.undo().unwrap());
    select(&mut e, peer, PEER);
    assert!(e.redo().unwrap());
    assert_eq!(e.chosen, Some(peer));
    assert_eq!(e.gizmo.target, Some(peer));
    assert_eq!(e.selected_name(), PEER);
    assert_eq!(e.local_visibility_flags(peer), Some((true, true)));
    check_stack(&e, 1, 0);
    assert!(e.undo().unwrap());
    select(&mut e, child, CHILD);
    // This is the independent authored visibility action, not a tombstone.
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetVisibility {
                node: child,
                before: true,
                after: false,
            },
        )
        .unwrap();
    assert!(e.undo().unwrap());
    assert!(e.redo().unwrap());
    assert_eq!(e.chosen, Some(child));
    assert_eq!(e.gizmo.target, Some(child));
    assert!(!e.gizmo_target_available());
    assert_eq!(e.selected_name(), CHILD);
    assert_eq!(e.local_visibility_flags(child), Some((false, false)));
    assert!(!e.history.is_tombstoned(child));
    check_stack(&e, 1, 0);
    println!("R100_REDO_RETAINED sibling=1 authored_visibility=1");
}
