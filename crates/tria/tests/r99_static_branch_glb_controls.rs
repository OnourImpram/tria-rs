//! Genuine existing writer controls, no desired API.
#![cfg(feature = "assets")]
#[allow(dead_code)]
#[path = "support/r99_static_branch_glb.rs"]
mod support;
use support::*;
use tria::{export::GlbExport, math::Vec3};
#[test]
fn r99_existing_whole_and_visible_branch() {
    for (tag, textured) in [("plain", false), ("texture", true)] {
        let f = chart(false, textured);
        let r = chart(true, textured);
        let before = snapshot(&f.stage);
        let b = legacy(&f.stage, f.selected);
        let all = whole(&f.stage);
        assert_eq!(b, legacy(&r.stage, r.selected));
        assert_ne!(all, b);
        assert_eq!(snapshot(&f.stage), before);
        round_trip(&b, &r.stage, tag);
        wire(tag, "whole", &all);
    }
}
#[test]
fn r99_existing_permissive_branch_and_placement() {
    let (mut s, n, _, _) = plain();
    let p = add(&mut s, Some(n), "point", Vec3::ZERO, Vec3::ONE, true);
    unsupported(&mut s, p, "points");
    let old = legacy(&s, n);
    wire("permissive", "glb", &old);
    assert_ne!(old, legacy(&s, p));
    let f = chart(false, false);
    wire("leaf", "glb", &legacy(&f.stage, f.red_a));
    assert!(GlbExport::visible_branch(&f.stage, f.masked).is_err());
    println!(
        "R99_BRANCH_CORE existing permissive=points ancestor_shells=true masked_empty_denied=true"
    );
}
