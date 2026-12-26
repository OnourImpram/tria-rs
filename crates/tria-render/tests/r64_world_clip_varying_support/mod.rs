//! Separate varying-W retained interpolation control for per-draw CPU cutaways.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, Material, SoftwareFramebuffer, Texture, TextureFilter,
    ToneMapMode,
};
use tria_scene::{Node, Scene};

const BLACK: [u8; 4] = [0, 0, 0, 255];
const PALETTE: [[u8; 4]; 4] = [
    [255, 0, 0, 255],
    [0, 255, 0, 255],
    [0, 255, 255, 255],
    [255, 255, 0, 255],
];

fn scene(manual_cut: bool) -> Frame {
    let mut projection = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
    projection.elements[0] = 1.;
    projection.elements[5] = 1.;
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0., 0., 0., 1.];
    frame.post_process.tone_map = ToneMapMode::Linear;
    // Original world trapezoid has left W=1.5/right W=2.5, x/w=±.5.
    // Its independently authored plane x=0 intersection has t=3/8,
    // W=1.875 exactly, u=.375, and projected x/w=0. The manual cut
    // preserves the correct projected coverage and perspective UV field,
    // but rebuilding triangles is not required to preserve f32 depth bits.
    let (left, wl, ul) = if manual_cut {
        (0., 1.875, 0.375)
    } else {
        (-0.5, 1.5, 0.)
    };
    let vertices = [
        (left, -0.5, wl, ul, 1.),
        (0.5, -0.5, 2.5, 1., 1.),
        (0.5, 0.5, 2.5, 1., 0.),
        (left, 0.5, wl, ul, 0.),
    ]
    .into_iter()
    .map(|(x, y, w, u, v)| Vertex {
        position: Vec3::new(x * w, y * w, -w),
        normal: Vec3::Z,
        uv: [u, v],
    })
    .collect();
    let mesh = MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap();
    let texture = Texture::new(4, 1, PALETTE.into_iter().flatten().collect())
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    let material = Material {
        unlit: true,
        double_sided: true,
        texture: Some(Arc::new(texture)),
        ..Default::default()
    };
    let mut scene = Scene::new();
    let node = scene.add_root(Node::new("R64 varying W cutaway")).unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
    frame
}

// Independent continuous screen-space depth and perspective U oracle.
// A represented old depth may differ from the analytic number by rounding;
// this bound is NOT used for the retained old-vs-new raw equality.
fn analytic(fb: &SoftwareFramebuffer, cut: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = y * 64 + x;
            let visible = (16..48).contains(&x) && (16..48).contains(&y) && (!cut || x >= 32);
            if visible {
                let s = (x as f64 + 0.5 - 16.) / 32.;
                let u = 3. * s / (5. - 2. * s);
                let texel = (u * 4.).floor() as usize;
                assert_eq!(fb.pixels()[i], PALETTE[texel], "UV sample ({x},{y})");
                let ideal = 0.5 + (f64::from(0.9_f32) - 0.5) * s;
                assert!(
                    (f64::from(fb.depth()[i]) - ideal).abs() <= 2e-7,
                    "analytic depth ({x},{y})"
                );
            } else {
                assert_eq!(fb.pixels()[i], BLACK);
                assert_eq!(fb.depth()[i], 1.);
            }
        }
    }
}
fn ordinary(frame: &Frame) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
    fb.render_with_workers(frame, 1).unwrap();
    fb
}
fn record(label: &str, color: &[[u8; 4]], depth: &[f32]) {
    if let Some(dir) = std::env::var_os("TRIA_R64_WORLD_CLIP_VARYING_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let bytes: Vec<_> = color.iter().flatten().copied().collect();
        let ds: Vec<_> = depth.iter().flat_map(|v| v.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("varying-{label}.rgba")), bytes).unwrap();
        std::fs::write(dir.join(format!("varying-{label}.depth-f32le")), ds).unwrap();
    }
}
pub fn exercise(
    phase: &str,
    render: impl Fn(&Frame, usize) -> SoftwareFramebuffer,
    corrected: bool,
) {
    let frame = scene(false);
    let old = ordinary(&frame);
    let manual = ordinary(&scene(true));
    analytic(&old, false);
    analytic(&manual, true);
    let mut expected_color = old.pixels().to_vec();
    let mut expected_depth = old.depth().to_vec();
    // Independent halfspace mask: sign of world x equals sign of projected
    // x because every point of this trapezoid has strictly positive W.
    // The plane falls between pixel centers. Keep the actual original raw
    // values at retained pixels, not newly triangulated approximations.
    for y in 0..64 {
        for x in 0..32 {
            let i = y * 64 + x;
            expected_color[i] = BLACK;
            expected_depth[i] = 1.;
        }
    }
    assert_eq!(manual.pixels(), expected_color.as_slice());
    let (mut manual_depth_differing, mut manual_max_delta) = (0, 0.0_f32);
    for (&a, &b) in manual.depth().iter().zip(&expected_depth) {
        if a != b {
            manual_depth_differing += 1;
        }
        manual_max_delta = manual_max_delta.max((a - b).abs());
    }
    // Supplemental diagnostic only: two independently triangulated
    // approximations may round differently, while the target may not.
    assert!(manual_max_delta <= 4e-7);
    let target = render(&frame, 1);
    let worker = render(&frame, 4);
    assert_eq!(target, worker);
    if corrected {
        assert_eq!(target.pixels(), expected_color.as_slice());
        assert_eq!(target.depth(), expected_depth.as_slice());
    } else {
        assert_eq!(target, old);
    }
    let old_color = old
        .pixels()
        .iter()
        .zip(&expected_color)
        .filter(|(a, b)| a != b)
        .count();
    let old_depth = old
        .depth()
        .iter()
        .zip(&expected_depth)
        .filter(|(a, b)| a != b)
        .count();
    let target_color = target
        .pixels()
        .iter()
        .zip(&expected_color)
        .filter(|(a, b)| a != b)
        .count();
    let target_depth = target
        .depth()
        .iter()
        .zip(&expected_depth)
        .filter(|(a, b)| a != b)
        .count();
    assert_eq!((old_color, old_depth), (512, 512));
    assert_eq!(
        (target_color, target_depth),
        if corrected { (0, 0) } else { (512, 512) }
    );
    let old_coverage = old.depth().iter().filter(|&&d| d < 1.).count();
    let kept = expected_depth.iter().filter(|&&d| d < 1.).count();
    assert_eq!((old_coverage, kept), (1024, 512));
    for y in 16..48 {
        for x in 32..48 {
            let i = y * 64 + x;
            assert_eq!(target.pixels()[i], old.pixels()[i]);
            assert_eq!(target.depth()[i].to_bits(), old.depth()[i].to_bits());
        }
    }
    record("old", old.pixels(), old.depth());
    record("target", target.pixels(), target.depth());
    record("worker", worker.pixels(), worker.depth());
    record("literal", &expected_color, &expected_depth);
    record("manual", manual.pixels(), manual.depth());
    println!(
        "R64_WORLD_CLIP_VARYING phase={phase} old_coverage=1024 retained=512 old_color=512 old_depth=512 target_color={target_color} target_depth={target_depth} manual_depth_differing={manual_depth_differing} manual_max_delta_bits={:08x} retained_exact=true worker=exact",
        manual_max_delta.to_bits()
    );
}
