//! Desired additive inverse bridge; intentionally absent on the exact old source.
use super::r81_screen_world_controls::*;
use super::*;

fn query(e: &TriaEngine, p: [f32; 3]) -> Result<Vec<f32>> {
    let [x, y, depth] = p;
    e.unproject_point(x, y, depth)
}
fn verify(e: &TriaEngine, cases: &[Case]) {
    let before = state(e);
    for &c in cases {
        let p = query(e, c.screen).unwrap();
        close(&p, &c.world, 2e-5);
        let q = <[f32; 3]>::try_from(p).unwrap();
        projection(e, Case { world: q, ..c });
        if c.screen[2] == 0.5 {
            let [x, y, z] = c.world;
            let screen = e.project_point(x, y, z).unwrap();
            let screen = <[f32; 3]>::try_from(screen).unwrap();
            close(&query(e, screen).unwrap(), &c.world, 2e-5);
        }
    }
    assert_eq!(state(e), before);
}
#[test]
fn r81_screen_world_native_perspective_roundtrip() {
    let mut e = engine();
    let glb = e.export_scene_glb(false).unwrap();
    verify(&e, &PERSPECTIVE);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    e.resize(W2, H).unwrap();
    verify(&e, &[WIDE]);
    assert_eq!(e.render_cpu().unwrap(), literal(W2));
    e.resize(W, H).unwrap();
    perspective(&mut e, ROLL, 1., 3.);
    verify(&e, &[ROLLED]);
    let mut owned = query(&e, ROLLED.screen).unwrap();
    owned[0] = 99.;
    assert_eq!(owned[0], 99.);
    close(&query(&e, ROLLED.screen).unwrap(), &ROLLED.world, 2e-5);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    println!(
        "R81_SCREEN_WORLD_NATIVE perspective_rows=5 near_far_closed=true actual_roundtrip=true resize=true rolled=true owned=true complete_rgba=true no_render_query=true"
    );
}
#[test]
fn r81_screen_world_native_orthographic_and_offscreen() {
    let mut e = engine();
    let glb = e.export_scene_glb(false).unwrap();
    orthographic(&mut e, false);
    verify(&e, &[SYMMETRIC]);
    orthographic(&mut e, true);
    verify(&e, &ASYMMETRIC);
    e.resize(W2, H).unwrap();
    verify(&e, &ASYM_WIDE);
    e.resize(W, H).unwrap();
    perspective(&mut e, UP, 1., 3.);
    verify(&e, &PERSPECTIVE);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    println!(
        "R81_SCREEN_WORLD_NATIVE ortho_rows=5 asymmetric=true offscreen=true resize_fixed=true perspective_restored=true glb_exact=true complete_rgba=true no_render_query=true"
    );
}
#[test]
fn r81_screen_world_native_denials() {
    let mut e = engine();
    let before = state(&e);
    for bad in [
        [f32::NAN, 0., 0.5],
        [0., f32::INFINITY, 0.5],
        [f32::NEG_INFINITY, 0., 0.5],
        [0., 0., f32::NAN],
        [0., 0., f32::INFINITY],
        [0., 0., -0.01],
        [0., 0., 1.01],
    ] {
        assert!(query(&e, bad).is_err());
    }
    assert_eq!(state(&e), before);
    for [w, h] in [[0, H], [W, 0]] {
        e.width = w;
        e.height = h;
        assert!(query(&e, [0., 0., 0.5]).is_err());
        assert_eq!([e.width, e.height], [w, h]);
    }
    e.width = W;
    e.height = H;
    assert_eq!(state(&e), before);
    e.resize(1, 1).unwrap();
    let before = state(&e);
    assert!(query(&e, [f32::MAX, 0., 0.5]).is_err());
    assert_eq!(state(&e), before);
    e.resize(W, H).unwrap();
    perspective(&mut e, UP, 1., 1e8);
    let before = state(&e);
    close(&query(&e, [48., 36., 0.]).unwrap(), &[0., 0., 7.], 2e-5);
    assert!(query(&e, [48., 36., 1.]).is_err());
    assert_eq!(state(&e), before);
    perspective(&mut e, UP, 1., 3.);
    verify(&e, &PERSPECTIVE);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    println!(
        "R81_SCREEN_WORLD_NATIVE nonfinite_depth_denials=7 zero_viewports=2 finite_overflow=true represented_far_failure=true near_valid=true atomic=true complete_rgba=true"
    );
}
