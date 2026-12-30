//! Desired bounded writer: old compile must fail at this sole new API.
#![cfg(feature = "assets")]
#[allow(dead_code)]
#[path = "support/r99_static_branch_glb.rs"]
mod support;
use std::sync::Arc;
use support::*;
use tria::{
    export::GlbExport,
    math::{Quat, Vec3},
    render::{Material, ShadingModel, Stage, Texture},
    scene::NodeId,
};
fn bounded(s: &Stage, n: NodeId, cap: usize) -> Result<Vec<u8>, tria::export::ExportError> {
    GlbExport::visible_static_branch_bounded(s, n, cap)
}
#[test]
fn r99_bounded_branch_exact_wire_and_placement() {
    for (tag, textured) in [("plain", false), ("texture", true)] {
        let mut f = chart(false, textured);
        let r = chart(true, textured);
        let before = snapshot(&f.stage);
        let all = whole(&f.stage);
        let g = f.stage.meshes.get(f.mesh).unwrap().clone();
        let m = f.stage.materials.get(f.red).unwrap().clone();
        let expected = legacy(&r.stage, r.selected);
        let len = expected.len();
        let mut b = bounded(&f.stage, f.selected, len).unwrap();
        assert_eq!(b, expected);
        b[0] ^= 255;
        assert_eq!(bounded(&f.stage, f.selected, len + 1).unwrap(), expected);
        for cap in [len - 1, 0, CAP + 1] {
            deny(bounded(&f.stage, f.selected, cap).unwrap_err(), "max_bytes");
        }
        assert_eq!(snapshot(&f.stage), before);
        assert_eq!(whole(&f.stage), all);
        assert!(Arc::ptr_eq(&g, f.stage.meshes.get(f.mesh).unwrap()));
        assert!(Arc::ptr_eq(&m, f.stage.materials.get(f.red).unwrap()));
        round_trip(&expected, &r.stage, tag);
        let leaf = bounded(&f.stage, f.red_a, CAP).unwrap();
        assert_eq!(leaf, legacy(&f.stage, f.red_a));
        wire(tag, "leaf", &leaf);
        f.stage.scene.reparent(f.selected, f.outside).unwrap();
        let moved = bounded(&f.stage, f.selected, CAP).unwrap();
        assert_eq!(moved, legacy(&f.stage, f.selected));
        assert_ne!(moved, expected);
        wire(tag, "moved", &moved);
        f.stage
            .scene
            .reparent(f.selected, Some(f.ancestor))
            .unwrap();
        assert_eq!(bounded(&f.stage, f.selected, CAP).unwrap(), expected);
        f.stage
            .scene
            .node_mut(f.selected)
            .unwrap()
            .transform_mut()
            .set_rotation(Quat::new(0., 0., 3., 4.));
        let shear = bounded(&f.stage, f.selected, CAP).unwrap();
        assert_eq!(shear, legacy(&f.stage, f.selected));
        wire(tag, "shear", &shear);
        f.stage
            .scene
            .node_mut(f.selected)
            .unwrap()
            .transform_mut()
            .set_scale(Vec3::new(-1., 0., 1.));
        let singular = bounded(&f.stage, f.selected, CAP).unwrap();
        assert_eq!(singular, legacy(&f.stage, f.selected));
        wire(tag, "singular", &singular);
    }
    let mut f = chart(false, false);
    let before = f
        .stage
        .scene
        .world_nodes()
        .unwrap()
        .into_iter()
        .find(|w| w.id == f.selected)
        .unwrap()
        .world;
    f.stage
        .scene
        .reparent_preserving_world(f.selected, None)
        .unwrap();
    let after = f
        .stage
        .scene
        .world_nodes()
        .unwrap()
        .into_iter()
        .find(|w| w.id == f.selected)
        .unwrap()
        .world;
    assert_eq!(before, after);
    let b = bounded(&f.stage, f.selected, CAP).unwrap();
    assert_eq!(b, legacy(&f.stage, f.selected));
    wire("promoted", "glb", &b);
}
#[test]
fn r99_bounded_branch_typed_admission_and_exclusions() {
    for (which, field) in BAD {
        let (mut s, n, g, m) = plain();
        let bad = add(&mut s, Some(n), "bad", Vec3::ZERO, Vec3::ONE, true);
        unsupported(&mut s, bad, which);
        let stamp = snapshot(&s);
        deny(bounded(&s, n, CAP).unwrap_err(), field);
        assert_eq!(snapshot(&s), stamp);
        s.scene.node_mut(bad).unwrap().set_visible(false);
        let hidden = bounded(&s, n, CAP).unwrap();
        assert_eq!(hidden, legacy(&s, n));
        let (r, rid, _, _) = plain();
        assert_eq!(hidden, legacy(&r, rid));
        s.scene.node_mut(bad).unwrap().set_visible(true);
        s.set_node_layer_mask(bad, 0);
        assert_eq!(bounded(&s, n, CAP).unwrap(), legacy(&s, n));
        s.set_node_layer_mask(bad, u32::MAX);
        s.scene.reparent(bad, None).unwrap();
        assert_eq!(bounded(&s, n, CAP).unwrap(), hidden);
        s.scene.reparent(n, Some(bad)).unwrap();
        assert_eq!(bounded(&s, n, CAP).unwrap(), legacy(&s, n));
        assert!(s.meshes.get(g).is_some() && s.materials.get(m).is_some());
        println!(
            "R99_BRANCH_DENIAL {which} {field} hidden/masked/unrelated/shell=true unchanged=true"
        );
    }
    let (mut s, n, _, _) = plain();
    deny(bounded(&s, plain().1, CAP).unwrap_err(), "node");
    let h = add(&mut s, None, "invisible", Vec3::ZERO, Vec3::ONE, false);
    s.scene.reparent(n, Some(h)).unwrap();
    deny(bounded(&s, n, CAP).unwrap_err(), "node");
    deny(bounded(&s, h, CAP).unwrap_err(), "node");
    s.scene.reparent(n, None).unwrap();
    s.detach(n);
    deny(bounded(&s, n, CAP).unwrap_err(), "meshes");
    let g = s.meshes.insert(empty_mesh());
    let m = s.materials.insert(Material {
        shading_model: ShadingModel::Depth,
        ..Default::default()
    });
    s.attach(n, g, m).unwrap();
    deny(bounded(&s, n, CAP).unwrap_err(), "meshes");
    let (mut s, n, g, m) = plain();
    let empty = s.meshes.insert(empty_mesh());
    let bad = s.materials.insert(Material {
        shading_model: ShadingModel::Depth,
        ..Default::default()
    });
    s.attach(n, empty, bad).unwrap();
    let (r, rn, _, _) = plain();
    assert_eq!(bounded(&s, n, CAP).unwrap(), legacy(&r, rn));
    let p = add(
        &mut s,
        None,
        "overflow",
        Vec3::ZERO,
        Vec3::new(f32::MAX, 1., 1.),
        true,
    );
    let sub = add(
        &mut s,
        Some(p),
        "overflow-child",
        Vec3::ZERO,
        Vec3::new(2., 1., 1.),
        true,
    );
    s.attach(sub, g, m).unwrap();
    deny(bounded(&s, sub, CAP).unwrap_err(), "transform");
    println!("R99_BRANCH_DENIAL additional node=3 meshes=2 empty-with-valid=true transform=1");
}
#[test]
fn r99_bounded_branch_exact_work_limits() {
    for (tag, v, i, field) in [
        ("vertices", 1000, 3, "vertices"),
        ("indices", 3, 3000, "indices"),
    ] {
        let (mut s, n, _, m) = plain();
        s.detach(n);
        let g = s.meshes.insert(count_mesh(v, i));
        for _ in 0..250 {
            s.attach(n, g, m).unwrap();
        }
        let b = bounded(&s, n, CAP).unwrap();
        assert_eq!(b, legacy(&s, n));
        marker(tag, &b);
        s.attach(n, g, m).unwrap();
        deny(bounded(&s, n, CAP).unwrap_err(), field);
    }
    let (mut s, n, g, _) = plain();
    s.detach(n);
    let texture = Arc::new(Texture::new(1024, 1024, vec![255; 4 * 1024 * 1024]).unwrap());
    let m = s.materials.insert(Material {
        texture: Some(texture),
        ..simple_color(RED)
    });
    for _ in 0..16 {
        s.attach(n, g, m).unwrap();
    }
    let b = bounded(&s, n, CAP).unwrap();
    assert_eq!(b, legacy(&s, n));
    marker("texture-bytes", &b);
    s.attach(n, g, m).unwrap();
    deny(bounded(&s, n, CAP).unwrap_err(), "texture bytes");
    let (mut s, n, _, m) = plain();
    let empty = s.meshes.insert(empty_mesh());
    for _ in 1..65_536 {
        s.attach(n, empty, m).unwrap();
    }
    let b = bounded(&s, n, CAP).unwrap();
    assert_eq!(b, legacy(&s, n));
    marker("bindings", &b);
    s.attach(n, empty, m).unwrap();
    deny(bounded(&s, n, CAP).unwrap_err(), "bindings");
    let (mut s, n, _, _) = plain();
    for _ in 1..4096 {
        add(&mut s, Some(n), "", Vec3::ZERO, Vec3::ONE, true);
    }
    let b = bounded(&s, n, CAP).unwrap();
    assert_eq!(b, legacy(&s, n));
    marker("nodes", &b);
    add(&mut s, Some(n), "", Vec3::ZERO, Vec3::ONE, true);
    deny(bounded(&s, n, CAP).unwrap_err(), "nodes");
    let (mut s, n, _, _) = plain();
    for _ in 1..65_536 {
        add(&mut s, None, "", Vec3::ZERO, Vec3::ONE, false);
    }
    let b = bounded(&s, n, CAP).unwrap();
    assert_eq!(b, legacy(&s, n));
    marker("candidates", &b);
    add(&mut s, None, "", Vec3::ZERO, Vec3::ONE, false);
    deny(bounded(&s, n, CAP).unwrap_err(), "candidates");
    let (mut s, n, _, _) = plain();
    let name = "é".repeat(524_288);
    s.scene.node_mut(n).unwrap().set_name(name.clone());
    let b = bounded(&s, n, CAP).unwrap();
    assert_eq!(b, legacy(&s, n));
    marker("name-bytes", &b);
    s.scene.node_mut(n).unwrap().set_name(name + "x");
    deny(bounded(&s, n, CAP).unwrap_err(), "name bytes");
    println!("R99_BRANCH_LIMITS 7 exact and 7 over");
}
