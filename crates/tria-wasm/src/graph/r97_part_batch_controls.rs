//! Existing one-part atomic replacement has no transaction across multiple calls.
use super::r83_part_layer_controls::{ALL, Fixture, HIGH, direct_masks, fixture, literal};
use super::r91_part_bindings_controls::{rows, scene_state};

pub(super) fn make() -> Fixture {
    let mut f = fixture();
    direct_masks(&mut f);
    f.e.set_active_draw_layer_mask(ALL);
    for (i, (&g, &m)) in f.g.iter().zip(&f.m).enumerate() {
        assert_eq!(f.e.clone_geometry(g).unwrap(), i as u32 + 2);
        assert_eq!(f.e.clone_material(m).unwrap(), i as u32 + 2);
    }
    f
}

pub(super) fn hex(b: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut out = String::with_capacity(b.len() * 2);
    for v in b {
        write!(&mut out, "{v:02x}").unwrap();
    }
    out
}

#[test]
fn r97_part_batch_native_existing_partial() {
    let mut f = make();
    let p = f.panel;
    let baseline = rows(&f, p);
    let peer = rows(&f, f.peer);
    assert_eq!(baseline, [0, 0, 0, 1, 1, 1, 1, HIGH]);
    assert_eq!(peer, [0, 0, 0, 2, 1, 1, 1, 2]);
    assert_eq!(f.e.render_cpu().unwrap(), literal(15));
    let raw = f.e.export_scene_glb(false).unwrap();
    let old = scene_state(&f.e);
    let gu = f.e.resource_node_uses(0, 0, 3, 4).unwrap();
    assert_eq!(gu, [1, 0, 1, 2, 0, 2]);
    f.e.replace_node_part_binding(p, 0, 2, 2, HIGH, 2).unwrap();
    let partial = rows(&f, p);
    assert_eq!(partial, [0, 2, 2, HIGH, 1, 1, 1, HIGH]);
    assert!(f.e.replace_node_part_binding(p, 1, 3, ALL, 0, 2).is_err());
    assert_eq!(rows(&f, p), partial);
    assert_eq!(rows(&f, f.peer), peer);
    assert_eq!(f.e.resource_node_uses(0, 2, 3, 4).unwrap(), [1, 0, HIGH]);
    assert_eq!(f.e.resource_node_uses(0, 0, 3, 4).unwrap(), [2, 0, 2]);
    assert_eq!(f.e.telemetry_json(), old.0);
    f.e.replace_node_part_binding(p, 0, 0, 0, 1, 2).unwrap();
    assert_eq!(scene_state(&f.e), old);
    assert_eq!(rows(&f, p), baseline);
    f.e.replace_node_part_binding(p, 1, 3, 3, 0, 2).unwrap();
    f.e.replace_node_part_binding(p, 0, 2, 2, HIGH, 2).unwrap();
    let final_rows = rows(&f, p);
    assert_eq!(final_rows, [0, 2, 2, HIGH, 1, 3, 3, 0]);
    let rgba = f.e.render_cpu().unwrap();
    assert_eq!(rgba, literal(13));
    assert_eq!(
        f.e.pick_pixel(24, 54).unwrap().first().copied(),
        Some(f64::from(p))
    );
    assert!(f.e.pick_pixel(72, 54).unwrap().is_empty());
    println!(
        "R97_PART_BATCH_NATIVE CONTROL_ROWS {:?}",
        [baseline, partial, final_rows, peer, gu]
    );
    println!("R97_PART_BATCH_NATIVE CONTROL_GLB {}", hex(&raw));
    println!(
        "R97_PART_BATCH_NATIVE CONTROL_MANUAL_GLB {}",
        hex(&f.e.export_scene_glb(false).unwrap())
    );
    println!("R97_PART_BATCH_NATIVE CONTROL_RGBA {}", hex(&rgba));
    println!(
        "R97_PART_BATCH_NATIVE CONTROL old_late_failure_partial=true old_single_atomic=true manual_reference=true peer=true reverse_uses=true"
    );
}
