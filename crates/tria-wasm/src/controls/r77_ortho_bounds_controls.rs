//! R77 fixed-eye asymmetric orthographic reference, independent of the new bridge.
use super::*;
use tria::render::SoftwareFramebuffer;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const W2: u32 = 128;
pub(super) const EYE: [f32; 3] = [0., 0., 8.];
pub(super) const TARGET: [f32; 3] = [0.; 3];
pub(super) const UP: [f32; 3] = [0., 1., 0.];
pub(super) const BOUNDS: [f32; 6] = [-1., 3., -0.5, 2.5, 0.5, 16.5];
pub(super) const SYMMETRIC: [f32; 6] = [-2., 2., -1.5, 1.5, 0.5, 16.5];
pub(super) const COLOURS: [[u8; 4]; 3] = [[255, 0, 0, 255], [0, 0, 255, 255], [0, 255, 0, 255]];
pub(super) const CENTERS: [(f32, f32); 3] = [(0., 0.), (2., 1.5), (-1.5, 1.5)];
pub(super) const SPLAT: [f32; 14] = [0., 0., 0., 0.1, 0.1, 0.1, 0., 0., 0., 1., 1., 0., 0., 1.];

pub(super) fn scene() -> (TriaEngine, [u32; 3]) {
    let mut e = TriaEngine::new(W, H).unwrap();
    perspective(&mut e);
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let geo = e
        .create_geometry(
            vec![
                -0.25, -0.25, 0., 0.25, -0.25, 0., 0.25, 0.25, 0., -0.25, 0.25, 0.,
            ],
            Some(vec![0, 1, 2, 0, 2, 3]),
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let mut ids = [0; 3];
    for (i, ((x, y), col)) in CENTERS.into_iter().zip(COLOURS).enumerate() {
        let c = col.map(|v| f64::from(v) / 255.);
        let mat = e
            .set_material(None, "unlit,baseColor", &[1., c[0], c[1], c[2], c[3]])
            .unwrap();
        ids[i] = e
            .add_node(
                ["red", "blue", "green"][i],
                None,
                Some(geo),
                Some(mat),
                &[x, y, 0., 0., 0., 0., 1., 1., 1., 1.],
                true,
            )
            .unwrap();
    }
    (e, ids)
}
pub(super) fn perspective(e: &mut TriaEngine) {
    e.set_camera_with_up(&EYE, &TARGET, &UP, 0.9, BOUNDS[4], BOUNDS[5])
        .unwrap();
}
pub(super) fn symmetric(e: &mut TriaEngine, shifted: bool) {
    let (eye, target) = if shifted {
        ([1., 1., 8.], [1., 1., 0.])
    } else {
        (EYE, TARGET)
    };
    e.set_orthographic_camera(&eye, &target, &UP, 2., 1.5, BOUNDS[4], BOUNDS[5])
        .unwrap();
}
pub(super) fn packet(bounds: [f32; 6]) -> Vec<f32> {
    let mut p = EYE.to_vec();
    p.extend(TARGET);
    p.extend(UP);
    p.extend(bounds);
    p
}
pub(super) fn approx(a: &[f32], b: &[f32]) {
    assert_eq!(a.len(), b.len());
    for (x, y) in a.iter().zip(b) {
        assert!((x - y).abs() < 3e-5, "{a:?} != {b:?}");
    }
}
pub(super) fn literal(w: u32, h: u32, bounds: [f32; 6]) -> Vec<u8> {
    let [l, r, b, t, _, _] = bounds.map(f64::from);
    let mut out = Vec::with_capacity((w * h * 4) as usize);
    for y in 0..h {
        for x in 0..w {
            let wx = l + (f64::from(x) + 0.5) * (r - l) / f64::from(w);
            let wy = t - (f64::from(y) + 0.5) * (t - b) / f64::from(h);
            let mut colour = [0, 0, 0, 255];
            for ((cx, cy), rgb) in CENTERS.into_iter().zip(COLOURS) {
                if (wx - f64::from(cx)).abs() < 0.25 && (wy - f64::from(cy)).abs() < 0.25 {
                    colour = rgb;
                }
            }
            out.extend(colour);
        }
    }
    out
}
pub(super) fn counts(b: &[u8]) -> [usize; 3] {
    COLOURS.map(|c| b.as_chunks::<4>().0.iter().filter(|p| **p == c).count())
}
pub(super) fn reference(e: &TriaEngine, w: u32, h: u32, bounds: [f32; 6]) -> Vec<u8> {
    let [l, r, b, t, n, f] = bounds;
    let c = OrthographicCamera::new(
        Vec3::from_array(EYE),
        Vec3::from_array(TARGET),
        Vec3::from_array(UP),
        l,
        r,
        b,
        t,
        n,
        f,
    )
    .unwrap();
    let mut frame = e
        .stage
        .extract_with_camera(
            c.view_matrix().unwrap(),
            c.projection_matrix().unwrap(),
            c.eye(),
            true,
        )
        .unwrap();
    frame.clear = [0., 0., 0., 1.];
    if let Some(ambient) = e.ambient {
        frame.ambient = ambient;
    }
    let mut fb = SoftwareFramebuffer::new(w, h).unwrap();
    fb.render(&frame).unwrap();
    fb.pixels().as_flattened().to_vec()
}
#[test]
fn r77_ortho_bounds_native_old_symmetric_shift_and_direct_reference() {
    let (mut e, ids) = scene();
    let static_glb = e.export_scene_glb(false).unwrap();
    let old = e.camera_values();
    let original = e.render_cpu().unwrap();
    assert_eq!(old.len(), 9);
    let analytic = literal(W, H, BOUNDS);
    assert_eq!(reference(&e, W, H, BOUNDS), analytic);
    assert_eq!(counts(&analytic), [144, 144, 0]);
    assert_eq!(reference(&e, W2, H, BOUNDS), literal(W2, H, BOUNDS));
    assert_eq!(counts(&literal(W2, H, BOUNDS)), [192, 192, 0]);
    let c = OrthographicCamera::new(
        Vec3::from_array(EYE),
        Vec3::from_array(TARGET),
        Vec3::Y,
        -1.,
        3.,
        -0.5,
        2.5,
        0.5,
        16.5,
    )
    .unwrap();
    for (ndc, x) in [(-0.5, 0.), (0.5, 2.)] {
        let ray = c.ray_from_ndc(ndc, 0.).unwrap();
        approx(&ray.origin().to_array(), &[x, 1., 7.5]);
        approx(&ray.direction().to_array(), &[0., 0., -1.]);
    }
    symmetric(&mut e, false);
    assert_eq!(
        e.orthographic_camera_values(),
        [0., 0., 8., 0., 0., 0., 0., 1., 0., 2., 1.5, 0.5, 16.5]
    );
    let sym = e.render_cpu().unwrap();
    assert_eq!(sym, literal(W, H, SYMMETRIC));
    assert_eq!(counts(&sym), [144, 36, 72]);
    assert_ne!(sym, analytic);
    assert!(e.export_scene_glb(true).is_ok());
    symmetric(&mut e, true);
    assert_eq!(
        &e.orthographic_camera_values()[..6],
        &[1., 1., 8., 1., 1., 0.]
    );
    assert_eq!(e.render_cpu().unwrap(), analytic);
    assert_eq!(e.pick_pixel(24, 60).unwrap()[0], f64::from(ids[0]));
    assert_eq!(e.pick_pixel(72, 24).unwrap()[0], f64::from(ids[1]));
    assert_eq!(e.project_point(-1.5, 1.5, 0.).unwrap()[0], -12.);
    e.resize(W2, H).unwrap();
    assert_eq!(e.render_cpu().unwrap(), literal(W2, H, BOUNDS));
    e.resize(W, H).unwrap();
    assert_eq!(e.export_scene_glb(false).unwrap(), static_glb);
    perspective(&mut e);
    assert_eq!(e.render_cpu().unwrap(), original);
    assert_eq!(e.camera_values(), old);
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    println!(
        "R77_ORTHO_BOUNDS_NATIVE direct_asymmetric=true analytic_full_rgba=true symmetric_counts=144,36,72 shifted_counts=144,144,0 resized_counts=192,192,0 old_shift_pose_distinct=true parallel_rays=true legacy_glb=true perspective_restored=true"
    );
}
