//! R98 desired raw bridge: exactly one absent method reference for old E0599.
use super::r98_world_matrix_controls::{fixture, literal, placed, snapshot, world};
use super::{Mat4, Result, TriaEngine};

fn edit(e: &mut TriaEngine, n: u32, m: &[f32], cap: u32) -> Result<()> {
    e.set_node_world_matrix(n, m, cap)
}

#[test]
fn r98_world_matrix_native_atomic_state() {
    let mut f = fixture();
    let mut r = fixture();
    let n = f.target;
    for a in [&mut f, &mut r] {
        assert_eq!(a.e.render_cpu().unwrap(), literal(false));
        assert_eq!(
            a.e.pick_pixel(24, 54).unwrap().first().copied(),
            Some(f64::from(a.target))
        );
        a.e.set_node_selected(a.target, true).unwrap();
    }
    let before = snapshot(&f.e);
    let held = f.e.node_world(n).unwrap();
    let g = f.e.geometries.get(f.g[0]).unwrap().handle;
    let m = *f.e.materials.get(f.m[0]).unwrap();
    let ga = f.e.stage.meshes.get(g).unwrap().clone();
    let ma = f.e.stage.materials.get(m).unwrap().clone();
    let old_uses = f.e.resource_node_uses(0, f.g[0], 5, 4).unwrap();
    let mut desired = world(1., -0.75, 0.);
    edit(&mut f.e, n, &desired, 3).unwrap();
    r.e.set_node_position(r.target, 0., 0., 0.).unwrap();
    let after = snapshot(&f.e);
    let manual = snapshot(&r.e);
    assert_ne!(after.revision, before.revision);
    assert_eq!(after.records, manual.records);
    assert_eq!(after.glb, manual.glb);
    assert_eq!(after.counts, before.counts);
    assert_eq!(after.roots, before.roots);
    assert_eq!(after.telemetry, before.telemetry);
    assert_eq!(f.e.node_parent(n).unwrap(), Some(f.parent));
    assert_eq!(f.e.node_children(Some(f.parent)).unwrap(), [n, f.sibling]);
    assert_eq!(f.e.node_world(f.hidden).unwrap(), world(1., 1.25, 0.));
    assert!(!f.e.node_visible(f.hidden).unwrap());
    assert_eq!(f.e.resource_node_uses(0, f.g[0], 5, 4).unwrap(), old_uses);
    assert_eq!(
        f.e.node_part_bindings_snapshot(n, 1, 4).unwrap(),
        [0, f.g[0], f.m[0], 1]
    );
    assert_eq!(
        f.e.node_part_bindings_snapshot(f.peer, 1, 4).unwrap(),
        [0, f.g[1], f.m[1], 2]
    );
    assert!(f.e.stage.is_node_selected(*f.e.nodes.get(n).unwrap()));
    assert!(!f.e.node_casts_shadow(n).unwrap());
    assert!(f.e.node_receives_shadow(n).unwrap());
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.meshes.get(g).unwrap(),
        &ga
    ));
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.materials.get(m).unwrap(),
        &ma
    ));
    desired.fill(0.);
    assert_eq!(held, world(-1., -0.75, 0.));
    assert_eq!(f.e.node_world(n).unwrap(), world(1., -0.75, 0.));
    let stable = snapshot(&f.e);
    edit(&mut f.e, n, &world(1., -0.75, 0.), 16_384).unwrap();
    assert_eq!(snapshot(&f.e), stable);
    f.e.set_node_selected(n, false).unwrap();
    r.e.set_node_selected(r.target, false).unwrap();
    assert_eq!(f.e.render_cpu().unwrap(), literal(true));
    assert_eq!(r.e.render_cpu().unwrap(), literal(true));
    assert_eq!(
        f.e.pick_pixel(72, 54).unwrap().first().copied(),
        Some(f64::from(n))
    );
    assert!(f.e.pick_pixel(24, 54).unwrap().is_empty());
    println!(
        "R98_WORLD_NATIVE ATOMIC changed=true no_op=true owned=true same_parent=true descendant_local=true reverse_uses=true arc_identity=true no_render=true selection=true manual_glb=true"
    );
    println!(
        "R98_WORLD_NATIVE ATOMIC_GLB {}",
        super::r97_part_batch_controls::hex(&after.glb)
    );
    println!(
        "R98_WORLD_NATIVE ATOMIC_RGBA {}",
        super::r97_part_batch_controls::hex(&literal(true))
    );
}

#[test]
fn r98_world_matrix_native_denials() {
    let mut f = fixture();
    let n = f.target;
    let old = f.e.node_world(n).unwrap();
    let stale = placed(&mut f.e, "stale", None, None, None, [0.; 3], true);
    f.e.remove_node(stale).unwrap();
    let saved = snapshot(&f.e);
    let desired = world(1., -0.75, 0.);
    let mut bad = desired;
    bad[3] = 1.;
    let mut nan = desired;
    nan[12] = f32::NAN;
    let mut inf = desired;
    inf[0] = f32::INFINITY;
    let mut zero = desired;
    zero[0] = 0.;
    let mut shear = desired;
    shear[4] = 1.;
    let long = [desired.as_slice(), &[0.]].concat();
    for (id, m, cap) in [
        (n, &desired[..15], 3),
        (n, long.as_slice(), 3),
        (n, &bad, 3),
        (n, &nan, 3),
        (n, &inf, 3),
        (n, &zero, 3),
        (n, &shear, 3),
        (n, &desired, 0),
        (n, &desired, 16_385),
        (n, &desired, 2),
        (n, &old, 2),
        (u32::MAX, &desired, 3),
        (stale, &desired, 3),
    ] {
        assert!(edit(&mut f.e, id, m, cap).is_err());
        assert_eq!(snapshot(&f.e), saved);
    }
    let key = *f.e.nodes.get(n).unwrap();
    let removed = f.e.node_numbers.remove(&key).unwrap();
    assert_eq!(removed, n);
    let rev = f.e.stage.scene.revision();
    assert!(edit(&mut f.e, n, &desired, 3).is_err());
    assert_eq!(f.e.stage.scene.revision(), rev);
    f.e.node_numbers.insert(key, n);
    assert_eq!(snapshot(&f.e), saved);
    assert_eq!(
        placed(&mut f.e, "next", None, None, None, [0.; 3], false),
        stale + 1
    );

    let mut e = TriaEngine::new(8, 8).unwrap();
    let far = placed(&mut e, "far", None, None, None, [1e20, 0., 0.], true);
    let near = placed(&mut e, "near", Some(far), None, None, [0.; 3], true);
    let before = e.node_world(near).unwrap();
    let rev = e.stage.scene.revision();
    assert!(edit(&mut e, near, &world(1., 0., 0.), 2).is_err());
    assert_eq!(e.node_world(near).unwrap(), before);
    assert_eq!(e.stage.scene.revision(), rev);
    let parent = placed(&mut e, "parent", None, None, None, [0.; 3], true);
    let hidden = placed(&mut e, "hidden", Some(parent), None, None, [0.; 3], false);
    e.set_node_scale(hidden, f32::MAX / 4., 1., 1.).unwrap();
    let before = e.node_world(hidden).unwrap();
    let rev = e.stage.scene.revision();
    let mut big = Mat4::IDENTITY.elements;
    big[0] = 8.;
    assert!(edit(&mut e, parent, &big, 2).is_err());
    assert_eq!(e.node_world(hidden).unwrap(), before);
    assert_eq!(e.stage.scene.revision(), rev);
    println!(
        "R98_WORLD_NATIVE DENIAL typed=16 atomic=true next_id=true stale_absent=true reverse_registration=true cancellation=true hidden_overflow=true"
    );
}
