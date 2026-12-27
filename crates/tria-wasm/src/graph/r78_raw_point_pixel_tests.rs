//! Desired additive bridge, intentionally unavailable on the exact old head.
use super::r78_raw_point_pixel_controls::*;
use super::*;

fn query(e: &mut TriaEngine, x: u32, y: u32) -> Result<Vec<f64>> {
    e.pick_raw_point_pixel(x, y)
}

#[test]
fn r78_raw_point_pixel_native_identity_and_resize() {
    let mut f = fixture();
    let rg = f.e.export_scene_glb(false).unwrap();
    let before = f.e.telemetry_json();
    for [x, y] in [
        [0, 0],
        [48, 36],
        [72, 48],
        [96, 36],
        [48, 72],
        [24, 48],
        [72, 24],
        [49, 36],
    ] {
        assert_eq!(query(&mut f.e, x, y).unwrap(), packet(&f.e, x, y));
    }
    assert_eq!(f.e.telemetry_json(), before);
    assert_eq!(f.e.export_scene_glb(false).unwrap(), rg);
    assert_eq!(f.e.render_cpu().unwrap(), literal_red(W));
    f.e.resize(W2, H).unwrap();
    let before = f.e.telemetry_json();
    for [x, y] in [[0, 0], [64, 36], [96, 48], [128, 36], [64, 72]] {
        assert_eq!(query(&mut f.e, x, y).unwrap(), packet(&f.e, x, y));
    }
    assert_eq!(f.e.telemetry_json(), before);
    assert_eq!(f.e.render_cpu().unwrap(), literal_red(W2));
    f.e.resize(W, H).unwrap();
    let before = f.e.telemetry_json();
    f.e.set_camera_with_up(&EYE, &[0.; 3], &[0., 1., 0.], 0.9, 0.5, 16.5)
        .unwrap();
    let expected = packet(&f.e, W / 2, H / 2);
    assert_eq!(expected[0], f64::from(f.a));
    assert_eq!(query(&mut f.e, W / 2, H / 2).unwrap(), expected);
    assert_eq!(f.e.telemetry_json(), before);
    println!(
        "R78_RAW_POINT_PIXEL_NATIVE exact_packet=true source_occurrence=true finite_depth=true clipped_misses=true resize=true both_projections=true complete_rgba=true no_render=true glb_unchanged=true"
    );
}

#[test]
fn r78_raw_point_pixel_native_order_masks_pose_and_legacy() {
    let mut f = fixture();
    let first = query(&mut f.e, W / 2, H / 2).unwrap();
    assert_eq!(first[0], f64::from(f.a));
    assert_eq!(first[2..4], [1., 2.]);
    f.e.set_node_visible(f.a, false).unwrap();
    assert_eq!(query(&mut f.e, W / 2, H / 2).unwrap()[0], f64::from(f.b));
    f.e.set_node_visible(f.a, true).unwrap();
    f.e.set_active_draw_layer_mask(2);
    let hit = query(&mut f.e, W / 2, H / 2).unwrap();
    assert_eq!(hit, packet(&f.e, W / 2, H / 2));
    assert_eq!(hit[0], f64::from(f.masked));
    f.e.set_active_draw_layer_mask(0);
    assert!(query(&mut f.e, W / 2, H / 2).unwrap().is_empty());
    f.e.set_active_draw_layer_mask(1);
    assert_eq!(query(&mut f.e, W / 2, H / 2).unwrap(), first);
    let [tri, line] = mixed(&mut f);
    let rgba = f.e.render_cpu().unwrap();
    let before = f.e.telemetry_json();
    assert_eq!(f.e.pick_ndc(0., 0.).unwrap()[0], f64::from(tri));
    assert_eq!(f.e.pick_pixel(W / 2, H / 2).unwrap()[0], f64::from(line));
    assert_eq!(
        f.e.pick_raw_ray(&EYE, &DIRECTION, 0., 0., 16.).unwrap()[0],
        f64::from(f.far)
    );
    assert_eq!(
        query(&mut f.e, W / 2, H / 2).unwrap(),
        packet(&f.e, W / 2, H / 2)
    );
    assert_eq!(query(&mut f.e, W / 2, H / 2).unwrap()[0], f64::from(f.a));
    assert_eq!(f.e.telemetry_json(), before);
    assert_eq!(f.e.render_cpu().unwrap(), rgba);
    let (mut e, id) = pose_fixture();
    let before = e.telemetry_json();
    let p = query(&mut e, 42, 30).unwrap();
    assert_eq!(p, packet(&e, 42, 30));
    assert_eq!(p[0], f64::from(id));
    assert_eq!(p[5..8], [-0.25, 0.25, 2.]);
    assert!(query(&mut e, 36, 36).unwrap().is_empty());
    assert_eq!(e.telemetry_json(), before);
    assert_eq!(e.render_cpu().unwrap(), literal(W, &[[42, 30]], RED));
    println!(
        "R78_RAW_POINT_PIXEL_NATIVE stable_tie=true repeated_source=true hidden=true layer_masks=true occlusion_independent=true legacy_queries=true posed_point=true rgba_retained=true no_render=true"
    );
}

#[test]
fn r78_raw_point_pixel_native_invalid_viewport_and_outside() {
    let mut f = fixture();
    let before = f.e.telemetry_json();
    assert!(query(&mut f.e, u32::MAX, u32::MAX).unwrap().is_empty());
    assert_eq!(f.e.telemetry_json(), before);
    for [w, h] in [[0, H], [W, 0], [4097, 4096]] {
        f.e.width = w;
        f.e.height = h;
        let before = f.e.telemetry_json();
        assert!(query(&mut f.e, 0, 0).is_err());
        assert!(query(&mut f.e, u32::MAX, u32::MAX).is_err());
        assert_eq!(f.e.telemetry_json(), before);
    }
    f.e.width = W;
    f.e.height = H;
    assert_eq!(f.e.telemetry_json(), before);
    assert_eq!(
        query(&mut f.e, W / 2, H / 2).unwrap(),
        packet(&f.e, W / 2, H / 2)
    );
    assert_eq!(f.e.render_cpu().unwrap(), literal_red(W));
    println!(
        "R78_RAW_POINT_PIXEL_NATIVE invalid_viewports=3 outside_valid=true invalid_before_outside=true atomic=true restored=true complete_rgba=true"
    );
}
