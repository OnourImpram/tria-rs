//! Projected splat depths are view-space distances, not clip-space NDC z.
//! Mixing raw and projected Gaussian batches must preserve painter order.
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SoftwareFramebuffer, SplatBatch, SplatRecord};
use tria_scene::{Node, Scene};
const SIZE: u32 = 64;

fn camera(eye_z: f32) -> Frame {
    let eye = Vec3::Z * eye_z;
    let view = Mat4::from_translation(-eye);
    let projection = Mat4::perspective_rh_zo(1., 1., 0.1, 10.).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0., 0., 0., 1.];
    f
}
fn batch(f: &Frame, depth: f32, red: bool, projected: bool) -> SplatBatch {
    let scale = depth * 0.125;
    let fx = f.projection.elements[0] * SIZE as f32 * 0.5;
    let fy = f.projection.elements[5] * SIZE as f32 * 0.5;
    let var_x = ((fx * scale) / depth).powi(2) + 0.3;
    let var_y = ((fy * scale) / depth).powi(2) + 0.3;
    let det = (var_x * var_y).max(1e-6);
    let record = SplatRecord {
        // Raw path uses a local origin and a nontrivial model translation;
        // the sort must use its actual transformed view-space depth.
        position: if projected { [0., 0., depth] } else { [0.; 3] },
        opacity: 0.5,
        scale_or_conic: if projected {
            [var_y / det, 0., var_x / det]
        } else {
            [scale; 3]
        },
        rotation: [0., 0., 0., 1.],
        radius_px: 3. * var_x.max(var_y).sqrt(),
        color: if red {
            [1., 0., 0., 0.5]
        } else {
            [0., 0., 1., 0.5]
        },
    };
    SplatBatch {
        splats: vec![record].into(),
        projected,
        model: if projected {
            Mat4::IDENTITY
        } else {
            Mat4::from_translation(Vec3::Z * (f.eye.z - depth))
        },
    }
}
fn scene(
    eye_z: f32,
    red_depth: f32,
    blue_depth: f32,
    red_first: bool,
    red_projected: bool,
    blue_projected: bool,
    wall: bool,
) -> Frame {
    let mut f = camera(eye_z);
    for red in [red_first, !red_first] {
        let splat = batch(
            &f,
            if red { red_depth } else { blue_depth },
            red,
            if red { red_projected } else { blue_projected },
        );
        f.splat_batches.push(splat);
    }
    if wall {
        f.draws.push(
            Draw::new(
                Scene::new()
                    .add_root(Node::new("opaque depth control"))
                    .unwrap(),
                Arc::new(MeshData::plane(4., 4.).unwrap()),
                Arc::new(Material {
                    unlit: true,
                    base_color: [0., 1., 0., 1.],
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::Z * (eye_z - 3.)),
            )
            .unwrap(),
        );
    }
    f
}
fn image(f: &Frame) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    out.render(f).unwrap();
    out
}
fn center(im: &SoftwareFramebuffer) -> [u8; 4] {
    im.pixels()[(SIZE / 2 * SIZE + SIZE / 2) as usize]
}

#[test]
fn mixed_perspective_splat_batches_match_single_representation_at_crossings_and_ties() {
    let mut failures = Vec::new();
    for eye_z in [0., 3.] {
        for (r, b) in [(2., 4.), (4., 2.), (2., 2.)] {
            for red_first in [false, true] {
                let raw = image(&scene(eye_z, r, b, red_first, false, false, false));
                let projected = image(&scene(eye_z, r, b, red_first, true, true, false));
                assert!(
                    raw == projected,
                    "equivalent isotropic projection control {eye_z}/{r}/{b}/{red_first}"
                );
                let expected = center(&raw);
                let red_top = if r == b { !red_first } else { r < b };
                if red_top {
                    assert!(expected[0] > expected[2].saturating_add(30));
                } else {
                    assert!(expected[2] > expected[0].saturating_add(30));
                }
                for red_projected in [false, true] {
                    let mixed = image(&scene(
                        eye_z,
                        r,
                        b,
                        red_first,
                        red_projected,
                        !red_projected,
                        false,
                    ));
                    let exact = mixed == raw;
                    println!(
                        "eye={eye_z} r={r} b={b} first_red={red_first} red_projected={red_projected}: mixed={:?} expected={expected:?} exact={exact}",
                        center(&mixed)
                    );
                    if !exact {
                        failures.push((eye_z, r, b, red_first, red_projected));
                    }
                }
            }
        }
    }
    assert!(
        failures.is_empty(),
        "raw and projected batches used different depth units: {failures:?}"
    );
}

#[test]
fn mixed_splats_keep_opaque_depth_testing_and_identity_projection_order() {
    for eye_z in [0., 3.] {
        for red_projected in [false, true] {
            let raw = image(&scene(eye_z, 2., 4., true, false, false, true));
            let projected = image(&scene(eye_z, 2., 4., true, true, true, true));
            let mixed = image(&scene(
                eye_z,
                2.,
                4.,
                true,
                red_projected,
                !red_projected,
                true,
            ));
            assert!(raw == projected && raw == mixed, "opaque depth control");
            let c = center(&mixed);
            assert!(
                c[0] > 100 && c[1] > 100 && c[2] == 0,
                "far blue splat must stay behind opaque green plane, near red blends {c:?}"
            );
        }
    }
    // Combined/identity projection uses the existing NDC fallback.
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0., 0., 0., 1.];
    let var = (SIZE as f32 * 0.5 * 0.125).powi(2) + 0.3;
    for (red, depth, projected) in [(true, 0.25, true), (false, 0.75, false)] {
        f.splat_batches.push(SplatBatch {
            splats: vec![SplatRecord {
                position: [0., 0., depth],
                opacity: 0.5,
                scale_or_conic: if projected {
                    [var / (var * var), 0., var / (var * var)]
                } else {
                    [0.125; 3]
                },
                radius_px: 3. * var.sqrt(),
                rotation: [0., 0., 0., 1.],
                color: if red {
                    [1., 0., 0., 0.5]
                } else {
                    [0., 0., 1., 0.5]
                },
            }]
            .into(),
            projected,
            model: Mat4::IDENTITY,
        });
    }
    let mixed = image(&f);
    f.splat_batches[0].projected = false;
    let mut red = f.splat_batches[0].splats[0];
    red.scale_or_conic = [0.125; 3];
    f.splat_batches[0].splats = vec![red].into();
    assert!(mixed == image(&f), "NDC fallback unchanged");
    assert!(center(&mixed)[0] > center(&mixed)[2].saturating_add(30));
}
