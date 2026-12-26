//! Independent old public perspective + native orthographic reference controls.
use super::*;
use tria::camera::OrthographicCamera;
use tria::render::SoftwareFramebuffer;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const W2: u32 = 120;
pub(super) const EYE: [f32; 3] = [0., 0., 4.];
pub(super) const TARGET: [f32; 3] = [0.; 3];
pub(super) const UP: [f32; 3] = [0., 1., 0.];
pub(super) const XMAG: f32 = 2.;
pub(super) const YMAG: f32 = 1.5;
pub(super) const NEAR: f32 = 0.5;
pub(super) const FAR: f32 = 10.;
pub(super) const RED: [u8; 4] = [255, 0, 0, 255];
pub(super) const BLUE: [u8; 4] = [0, 0, 255, 255];
pub(super) const BLACK: [u8; 4] = [0, 0, 0, 255];

pub(super) fn camera() -> OrthographicCamera {
    OrthographicCamera::new(
        Vec3::from_array(EYE),
        Vec3::from_array(TARGET),
        Vec3::from_array(UP),
        -XMAG,
        XMAG,
        -YMAG,
        YMAG,
        NEAR,
        FAR,
    )
    .unwrap()
}
pub(super) fn scene() -> (TriaEngine, [u32; 2]) {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_camera_with_up(&EYE, &TARGET, &UP, 0.9, NEAR, FAR)
        .unwrap();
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
    let mut ids = [0; 2];
    for (i, (name, center, z, color)) in [
        ("near", -0.75, 0.5, [1., 0., 0., 1.]),
        ("far", 0.75, -0.5, [0., 0., 1., 1.]),
    ]
    .into_iter()
    .enumerate()
    {
        let mat = e
            .set_material(
                None,
                "unlit,baseColor",
                &[1., color[0], color[1], color[2], color[3]],
            )
            .unwrap();
        let trs = [center, 0., z, 0., 0., 0., 1., 1., 1., 1.];
        ids[i] = e
            .add_node(name, None, Some(geo), Some(mat), &trs, true)
            .unwrap();
    }
    (e, ids)
}
pub(super) fn literal(w: u32, h: u32) -> Vec<u8> {
    // Independent orthographic screen oracle: evaluate pixel centers in the
    // authored symmetric box, with no edge centers on either square.
    let mut rgba = Vec::with_capacity((w * h * 4) as usize);
    for y in 0..h {
        for x in 0..w {
            let world_x = ((f64::from(x) + 0.5) * 2. / f64::from(w) - 1.) * f64::from(XMAG);
            let world_y = (1. - (f64::from(y) + 0.5) * 2. / f64::from(h)) * f64::from(YMAG);
            let pixel = if world_y.abs() < 0.25 && (world_x + 0.75).abs() < 0.25 {
                RED
            } else if world_y.abs() < 0.25 && (world_x - 0.75).abs() < 0.25 {
                BLUE
            } else {
                BLACK
            };
            rgba.extend(pixel);
        }
    }
    rgba
}
pub(super) fn native_reference(e: &TriaEngine, w: u32, h: u32) -> Vec<u8> {
    let c = camera();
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
pub(super) fn count(frame: &[u8], color: [u8; 4]) -> usize {
    frame
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| **p == color)
        .count()
}
pub(super) fn approx(actual: &[f32], expected: &[f32]) {
    assert_eq!(actual.len(), expected.len());
    for (a, b) in actual.iter().zip(expected) {
        assert!((a - b).abs() < 3e-5, "{actual:?} != {expected:?}");
    }
}
pub(super) fn explicit_values() -> Vec<f32> {
    let mut p = EYE.to_vec();
    p.extend(TARGET);
    p.extend(UP);
    p.extend([XMAG, YMAG, NEAR, FAR]);
    p
}

#[test]
fn r69_orthographic_legacy_and_native_reference() {
    let (mut e, ids) = scene();
    let old = e.camera_values();
    assert_eq!(old.len(), 9);
    approx(&old[..6], &[0., 0., 4., 0., 0., 0.]);
    assert_eq!(e.camera_up(), UP);
    let before = e.render_cpu().unwrap();
    assert!(count(&before, RED) > count(&before, BLUE) && count(&before, BLUE) > 0);
    assert_ne!(before, literal(W, H));
    let golden = native_reference(&e, W, H);
    assert_eq!(golden, literal(W, H));
    assert_eq!((count(&golden, RED), count(&golden, BLUE)), (144, 144));
    let golden2 = native_reference(&e, W2, H);
    assert_eq!(golden2, literal(W2, H));
    assert_eq!((count(&golden2, RED), count(&golden2, BLUE)), (180, 180));
    let c = camera();
    let r0 = c.ray_from_ndc(-0.5, 0.25).unwrap();
    let r1 = c.ray_from_ndc(0.5, 0.25).unwrap();
    approx(&r0.origin().to_array(), &[-1., 0.375, 3.5]);
    approx(&r1.origin().to_array(), &[1., 0.375, 3.5]);
    approx(&r0.direction().to_array(), &[0., 0., -1.]);
    approx(&r1.direction().to_array(), &[0., 0., -1.]);
    let ray0 = e.camera_ray(-0.5, 0.25).unwrap();
    let ray1 = e.camera_ray(0.5, 0.25).unwrap();
    assert!(ray0[3] < 0. && ray1[3] > 0.);
    let projects = [
        e.project_point(-0.75, 0., 0.5).unwrap(),
        e.project_point(0.75, 0., -0.5).unwrap(),
    ];
    assert_eq!(
        e.pick_pixel(projects[0][0] as u32, projects[0][1] as u32)
            .unwrap()[0],
        f64::from(ids[0])
    );
    assert_eq!(
        e.pick_pixel(projects[1][0] as u32, projects[1][1] as u32)
            .unwrap()[0],
        f64::from(ids[1])
    );
    assert!(e.project_point(0., 0., 4.5).unwrap().is_empty());
    assert_eq!(e.render_cpu().unwrap(), before);
    let rig = e.resolved_export_lights().unwrap();
    let glb = tria::export::GlbExport::new(&e.stage)
        .lighting_rig(&rig)
        .orthographic_camera(c)
        .to_bytes()
        .unwrap();
    let len = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    let json = std::str::from_utf8(&glb[20..20 + len]).unwrap();
    assert!(
        json.contains("\"type\":\"orthographic\"")
            && json.contains("\"xmag\":2.0")
            && json.contains("\"ymag\":1.5")
    );
    assert_eq!(e.camera_values(), old);
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    println!(
        "R69_RAW_ORTHOGRAPHIC_CONTROL perspective_retained=true native_orthographic=true analytic_full_rgba=true equal_pixels=144,144 resized_pixels=180,180 parallel_rays=true legacy_divergent=true symmetric_glb=true"
    );
}
