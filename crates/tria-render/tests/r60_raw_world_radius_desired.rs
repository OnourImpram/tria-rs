//! Prospective R60 additive native world-radius picker fixture. The old
//! legacy target is separate so it can execute before the new API exists.
//! Shared numeric helpers below are copied verbatim from that target.
use std::sync::Arc;
use tria_geometry::{MeshData, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, ToneMapMode};
use tria_scene::{Node, Scene};

fn v(p: [f32; 3], uv: [f32; 2]) -> Vertex {
    Vertex {
        position: Vec3::new(p[0], p[1], p[2]),
        normal: Vec3::Z,
        uv,
    }
}

fn material(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    }
}

fn append(frame: &mut Frame, scene: &mut Scene, mesh: MeshData, mat: Material, model: Mat4) {
    let node = scene.add_root(Node::new("raw radius witness")).unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(mat), model).unwrap());
}

fn empty_frame() -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0., 0., 0., 1.];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.layer_mask = 1;
    frame
}

fn line_mesh() -> MeshData {
    // First pair is a true zero-length source segment, but beyond the far
    // clip and proposed ordinary picking interval. The visible second pair
    // is source segment ordinal 1 with endpoint indices [2, 0], not [0, 1].
    MeshData::from_lines(
        vec![
            v([0.5, 0.125, 0.375], [1., 0.75]),
            v([0., 0., 2.], [0.75, 0.25]),
            v([-0.5, 0.125, 0.375], [0., 0.25]),
            v([0., -0.75, 0.25], [0.5, 0.5]), // unindexed
        ],
        vec![1, 1, 2, 0],
    )
    .unwrap()
}

fn point_mesh() -> MeshData {
    // First occurrence is outside the viewport and far from the world ray.
    // The visible second and third occurrences repeat index 1.
    MeshData::from_points(
        vec![
            v([-2., 0., 0.25], [0., 0.]),
            v([0.125, 0., 0.25], [0.375, 0.625]),
            v([0.0, -0.5, 0.125], [0.5, 0.]), // unindexed
        ],
        vec![0, 1, 1],
    )
    .unwrap()
}

fn fixture() -> (Frame, Scene) {
    let mut frame = empty_frame();
    let mut scene = Scene::new();
    append(
        &mut frame,
        &mut scene,
        line_mesh(),
        material([1., 0., 0., 1.]),
        Mat4::IDENTITY,
    );
    append(
        &mut frame,
        &mut scene,
        point_mesh(),
        material([0., 1., 0., 1.]),
        Mat4::IDENTITY,
    );
    (frame, scene)
}

fn forward(x: f32, y: f32) -> Ray {
    Ray::new(Vec3::new(x, y, 0.), Vec3::Z).unwrap()
}

// Prospective additive API tests. Append only after the actual legacy
// baseline passes and the accepted source is pinned. These are not built
// against R59 yet; the new API is intentionally absent there.
use tria_geometry::MorphTarget;
use tria_render::{
    FrameError, LineStyle, PointStyle, RawRayPickSettings, RawRayPrimitive, SkinPalette,
};

#[derive(Clone, Copy, Debug)]
struct ExpectedRawRayHit {
    draw: usize,
    primitive: RawRayPrimitive,
    position: Vec3,
    uv: [f32; 2],
    ray_distance: f64,
    separation: f64,
    segment_fraction: Option<f64>,
}

fn expected_line(ray_distance: f64, separation: f64) -> ExpectedRawRayHit {
    ExpectedRawRayHit {
        draw: 0,
        primitive: RawRayPrimitive::Line {
            segment: 1,
            vertices: [2, 0],
        },
        position: Vec3::new(0., 0.125, 0.375),
        uv: [0.5, 0.5],
        ray_distance,
        separation,
        segment_fraction: Some(0.5),
    }
}

fn expected_point(ray_distance: f64, separation: f64) -> ExpectedRawRayHit {
    ExpectedRawRayHit {
        draw: 1,
        primitive: RawRayPrimitive::Point {
            occurrence: 1,
            vertex: 1,
        },
        position: Vec3::new(0.125, 0., 0.25),
        uv: [0.375, 0.625],
        ray_distance,
        separation,
        segment_fraction: None,
    }
}

fn check_raw_ray(
    name: &str,
    frame: &Frame,
    ray: Ray,
    [radius, near, far]: [f32; 3],
    expected: Option<ExpectedRawRayHit>,
) {
    let settings = RawRayPickSettings::new(radius, near, far).unwrap();
    let actual = frame.pick_raw_ray(ray, settings).unwrap();
    match (expected, actual) {
        (None, None) => println!("R60_RAW_RAY_RESULT {name} miss=1"),
        (Some(e), Some(h)) => {
            assert_eq!(h.node, frame.draws[e.draw].node, "{name}");
            assert_eq!(h.draw, e.draw, "{name}");
            assert_eq!(h.primitive, e.primitive, "{name}");
            assert_eq!(h.position, e.position, "{name}");
            assert_eq!(h.uv, e.uv, "{name}");
            assert!((h.ray_distance - e.ray_distance).abs() <= 1e-12, "{name}");
            assert!((h.separation - e.separation).abs() <= 1e-12, "{name}");
            assert_eq!(h.segment_fraction, e.segment_fraction, "{name}");
            println!(
                "R60_RAW_RAY_RESULT {name} draw={} primitive={:?} world={:?} uv={:?} ray_distance={:.17} separation={:.17} fraction={:?}",
                h.draw,
                h.primitive,
                h.position,
                h.uv,
                h.ray_distance,
                h.separation,
                h.segment_fraction,
            );
        }
        (e, h) => panic!("{name}: expected {e:?}, actual {h:?}"),
    }
}

#[test]
fn bounded_world_radius_picks_raw_line_and_point_source_identity() {
    let (frame, _) = fixture();
    let ray = forward(0., 0.);
    let below = f32::from_bits(0.125f32.to_bits() - 1);
    let diagonal = (2.0_f64 * 0.125 * 0.125).sqrt();
    for (name, ray, settings, expected) in [
        (
            "radius-boundary",
            ray,
            [0.125, 0., 1.],
            Some(expected_point(0.25, 0.125)),
        ),
        ("radius-one-ulp-below", ray, [below, 0., 1.], None),
        ("unindexed-raw-point", forward(0., -0.5), [0., 0., 1.], None),
        (
            "unindexed-raw-line-vertex",
            forward(0., -0.75),
            [0., 0., 1.],
            None,
        ),
        (
            "line-exact-zero-radius",
            forward(0., 0.125),
            [0., 0., 1.],
            Some(expected_line(0.375, 0.)),
        ),
        (
            "point-exact-zero-radius",
            forward(0.125, 0.),
            [0., 0., 1.],
            Some(expected_point(0.25, 0.)),
        ),
        (
            "closed-zero-length-interval",
            ray,
            [0.125, 0.375, 0.375],
            Some(expected_line(0.375, 0.125)),
        ),
        // This line's unrestricted closest parameter is .375, before the
        // near plane. The bounded interval's closest pair has t=.5.
        (
            "near-cap-inclusive",
            ray,
            [0.1875, 0.5, 0.75],
            Some(expected_line(0.5, diagonal)),
        ),
        ("near-cap-reject", ray, [0.125, 0.5, 0.75], None),
        // The point's unrestricted nearest distance is .25, beyond far.
        (
            "far-cap-inclusive",
            ray,
            [0.1875, 0., 0.125],
            Some(expected_point(0.125, diagonal)),
        ),
        ("far-cap-reject", ray, [0.125, 0., 0.125], None),
    ] {
        check_raw_ray(name, &frame, ray, settings, expected);
    }
}

fn line_only(vertices: Vec<Vertex>, indices: Vec<u32>, model: Mat4) -> (Frame, Scene) {
    let mut frame = empty_frame();
    let mut scene = Scene::new();
    append(
        &mut frame,
        &mut scene,
        MeshData::from_lines(vertices, indices).unwrap(),
        material([1., 0., 0., 1.]),
        model,
    );
    (frame, scene)
}

#[test]
fn parallel_collinear_zero_length_and_equal_distance_ties_are_deterministic() {
    let ray = forward(0., 0.);
    let uv0 = [0.125, 0.25];
    let uv1 = [0.625, 0.75];
    for reverse in [false, true] {
        let ids = if reverse { [1, 0] } else { [0, 1] };
        let (frame, _) = line_only(
            vec![v([0.125, 0., 0.25], uv0), v([0.125, 0., 0.75], uv1)],
            ids.to_vec(),
            Mat4::IDENTITY,
        );
        let e = ExpectedRawRayHit {
            draw: 0,
            primitive: RawRayPrimitive::Line {
                segment: 0,
                vertices: ids,
            },
            position: Vec3::new(0.125, 0., 0.25),
            uv: uv0,
            ray_distance: 0.25,
            separation: 0.125,
            segment_fraction: Some(if reverse { 1. } else { 0. }),
        };
        check_raw_ray(
            if reverse {
                "parallel-reverse"
            } else {
                "parallel-forward"
            },
            &frame,
            ray,
            [0.125, 0., 1.],
            Some(e),
        );
        check_raw_ray(
            if reverse {
                "parallel-near-reverse"
            } else {
                "parallel-near-forward"
            },
            &frame,
            ray,
            [0.125, 0.5, 0.75],
            Some(ExpectedRawRayHit {
                position: Vec3::new(0.125, 0., 0.5),
                uv: [0.375, 0.5],
                ray_distance: 0.5,
                segment_fraction: Some(0.5),
                ..e
            }),
        );
    }
    let (collinear, _) = line_only(
        vec![v([0., 0., 0.25], uv0), v([0., 0., 0.75], uv1)],
        vec![0, 1],
        Mat4::IDENTITY,
    );
    check_raw_ray(
        "collinear-zero-radius",
        &collinear,
        ray,
        [0., 0., 1.],
        Some(ExpectedRawRayHit {
            draw: 0,
            primitive: RawRayPrimitive::Line {
                segment: 0,
                vertices: [0, 1],
            },
            position: Vec3::Z * 0.25,
            uv: uv0,
            ray_distance: 0.25,
            separation: 0.,
            segment_fraction: Some(0.),
        }),
    );

    let p = [0.125, 0., 0.25];
    let (mut degenerate, mut scene) =
        line_only(vec![v(p, uv0), v(p, uv1)], vec![1, 0, 0, 1], Mat4::IDENTITY);
    append(
        &mut degenerate,
        &mut scene,
        MeshData::from_points(vec![v([0.0625, 0., 0.25], uv0)], vec![0, 0]).unwrap(),
        material([0., 1., 0., 1.]),
        Mat4::IDENTITY,
    );
    let line = ExpectedRawRayHit {
        draw: 0,
        primitive: RawRayPrimitive::Line {
            segment: 0,
            vertices: [1, 0],
        },
        position: Vec3::new(p[0], p[1], p[2]),
        uv: uv1,
        ray_distance: 0.25,
        separation: 0.125,
        segment_fraction: Some(0.),
    };
    check_raw_ray(
        "zero-length-line-first-draw",
        &degenerate,
        ray,
        [0.125, 0., 1.],
        Some(line),
    );
    degenerate.draws.swap(0, 1);
    check_raw_ray(
        "duplicate-point-first-draw",
        &degenerate,
        ray,
        [0.125, 0., 1.],
        Some(ExpectedRawRayHit {
            primitive: RawRayPrimitive::Point {
                occurrence: 0,
                vertex: 0,
            },
            position: Vec3::new(0.0625, 0., 0.25),
            separation: 0.0625,
            uv: uv0,
            segment_fraction: None,
            ..line
        }),
    );
}

#[test]
fn world_radius_uses_represented_nonuniform_model_and_raw_pose() {
    let ray = forward(0., 0.);
    let uv0 = [0., 0.25];
    let uv1 = [1., 0.75];
    let model =
        Mat4::from_translation(Vec3::Z * 0.125).mul_mat4(Mat4::from_scale(Vec3::new(2., 0.5, 2.)));
    let (scaled, _) = line_only(
        vec![v([-0.25, 0.25, 0.125], uv0), v([0.25, 0.25, 0.125], uv1)],
        vec![0, 1],
        model,
    );
    let line = ExpectedRawRayHit {
        primitive: RawRayPrimitive::Line {
            segment: 0,
            vertices: [0, 1],
        },
        ..expected_line(0.375, 0.125)
    };
    check_raw_ray(
        "nonuniform-world-radius",
        &scaled,
        ray,
        [0.125, 0., 1.],
        Some(line),
    );
    check_raw_ray(
        "nonuniform-radius-one-ulp-below",
        &scaled,
        ray,
        [f32::from_bits(0.125f32.to_bits() - 1), 0., 1.],
        None,
    );

    let source = MeshData::from_lines(
        vec![v([-0.5, 0., 0.25], uv0), v([0.5, 0., 0.25], uv1)],
        vec![0, 1],
    )
    .unwrap()
    .with_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0., 0.125, 0.]; 2],
        ..Default::default()
    }])
    .unwrap()
    .with_skinning(vec![[0; 4]; 2], vec![[1., 0., 0., 0.]; 2])
    .unwrap();
    let mut frame = empty_frame();
    let mut scene = Scene::new();
    frame
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_translation(
            Vec3::Z * 0.125,
        )]));
    append(
        &mut frame,
        &mut scene,
        source,
        material([1., 0., 0., 1.]),
        Mat4::IDENTITY,
    );
    for (name, morph, skin, y, z) in [
        ("raw-line-rest", false, false, 0., 0.25),
        ("raw-line-morph", true, false, 0.125, 0.25),
        ("raw-line-skin", false, true, 0., 0.375),
        ("raw-line-pose", true, true, 0.125, 0.375),
    ] {
        frame.draws[0].morph_weights = vec![if morph { 1. } else { 0. }];
        frame.draws[0].skin_index = skin.then_some(0);
        check_raw_ray(
            name,
            &frame,
            ray,
            [0.125, 0., 1.],
            Some(ExpectedRawRayHit {
                position: Vec3::new(0., y, z),
                ray_distance: f64::from(z),
                separation: f64::from(y),
                ..line
            }),
        );
    }
    let mut pframe = empty_frame();
    let mut pscene = Scene::new();
    pframe.skin_palettes = frame.skin_palettes.clone();
    let uv = [0.375, 0.625];
    let source = MeshData::from_points(vec![v([0.125, -0.125, 0.125], uv)], vec![0])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0., 0.125, 0.]],
            ..Default::default()
        }])
        .unwrap()
        .with_skinning(vec![[0; 4]], vec![[1., 0., 0., 0.]])
        .unwrap();
    append(
        &mut pframe,
        &mut pscene,
        source,
        material([0., 1., 0., 1.]),
        Mat4::IDENTITY,
    );
    pframe.draws[0].morph_weights = vec![1.];
    pframe.draws[0].skin_index = Some(0);
    check_raw_ray(
        "raw-point-pose",
        &pframe,
        ray,
        [0.125, 0., 1.],
        Some(ExpectedRawRayHit {
            draw: 0,
            primitive: RawRayPrimitive::Point {
                occurrence: 0,
                vertex: 0,
            },
            ..expected_point(0.25, 0.125)
        }),
    );
}

#[test]
fn radius_query_ignores_alpha_but_retains_topology_and_layer_scope() {
    let (mut frame, mut scene) = fixture();
    // Only active raw point draw remains; its material alpha zero is not a
    // geometric selection filter. A material UV transform is not source UV.
    frame.draws[0].layer_mask = 2;
    let mut m = (*frame.draws[1].material).clone();
    m.base_color[3] = 0.;
    m.blend = true;
    m.base_color_uv = tria_render::TextureTransform {
        offset: [0.125, 0.25],
        scale: [2., 0.5],
        rotation: 0.,
    };
    frame.draws[1].material = Arc::new(m);
    let at = [0., 0., 0.125];
    append(
        &mut frame,
        &mut scene,
        MeshData::from_points(vec![v(at, [0., 0.])], vec![0]).unwrap(),
        Material {
            point: Some(PointStyle::default()),
            ..material([1.; 4])
        },
        Mat4::IDENTITY,
    );
    append(
        &mut frame,
        &mut scene,
        MeshData::from_lines(
            vec![
                v([-0.25, 0., 0.125], [0., 0.]),
                v([0.25, 0., 0.125], [1., 0.]),
            ],
            vec![0, 1],
        )
        .unwrap(),
        Material {
            line: Some(LineStyle::default()),
            ..material([1.; 4])
        },
        Mat4::IDENTITY,
    );
    append(
        &mut frame,
        &mut scene,
        MeshData::plane(0.5, 0.5).unwrap(),
        material([1.; 4]),
        Mat4::from_translation(Vec3::Z * 0.0625),
    );
    append(
        &mut frame,
        &mut scene,
        MeshData::from_points(vec![v(at, [0., 0.])], vec![0]).unwrap(),
        material([1.; 4]),
        Mat4::IDENTITY,
    );
    let shadow = frame.draws.pop().unwrap();
    frame.shadow_casters.push(shadow);
    check_raw_ray(
        "geometric-alpha-layer-styled-shadow-triangle-scope",
        &frame,
        forward(0., 0.),
        [0.125, 0., 1.],
        Some(expected_point(0.25, 0.125)),
    );

    // Retained off-viewport geometry is eligible for a world query if its
    // world ray is nearby; old screen picking and camera culling semantics
    // are not changed. The point at x=-2 is occurrence 0.
    let (outside, _) = fixture();
    check_raw_ray(
        "off-viewport-retained-raw-point",
        &outside,
        forward(-2., 0.),
        [0., 0., 1.],
        Some(ExpectedRawRayHit {
            position: Vec3::new(-2., 0., 0.25),
            uv: [0., 0.],
            primitive: RawRayPrimitive::Point {
                occurrence: 0,
                vertex: 0,
            },
            ..expected_point(0.25, 0.)
        }),
    );
}

#[test]
fn near_parallel_nonaxis_and_invalid_settings_controls() {
    let ray = forward(0., 0.);
    let e = 2.0f32.powi(-20);
    let (frame, _) = line_only(
        vec![v([e, 0., 0.25], [0., 0.25]), v([-e, 0., 0.75], [1., 0.75])],
        vec![0, 1],
        Mat4::IDENTITY,
    );
    check_raw_ray(
        "near-parallel-interior",
        &frame,
        ray,
        [0., 0., 1.],
        Some(ExpectedRawRayHit {
            primitive: RawRayPrimitive::Line {
                segment: 0,
                vertices: [0, 1],
            },
            position: Vec3::Z * 0.5,
            ray_distance: 0.5,
            separation: 0.,
            ..expected_line(0.5, 0.)
        }),
    );
    // A source point behind the ray origin is not automatically rejected;
    // the permitted forward interval starts at t=0, whose endpoint can
    // reach the point within the world-radius ball. No negative ray t.
    let mut behind = empty_frame();
    let mut bscene = Scene::new();
    append(
        &mut behind,
        &mut bscene,
        MeshData::from_points(vec![v([0., 0., -0.125], [0.5, 0.5])], vec![0]).unwrap(),
        material([1.; 4]),
        Mat4::IDENTITY,
    );
    check_raw_ray(
        "behind-outside-radius",
        &behind,
        ray,
        [0.0625, 0., 1.],
        None,
    );
    check_raw_ray(
        "origin-cap-inclusive",
        &behind,
        ray,
        [0.125, 0., 0.],
        Some(ExpectedRawRayHit {
            draw: 0,
            primitive: RawRayPrimitive::Point {
                occurrence: 0,
                vertex: 0,
            },
            position: Vec3::new(0., 0., -0.125),
            uv: [0.5, 0.5],
            ray_distance: 0.,
            separation: 0.125,
            segment_fraction: None,
        }),
    );
    // Exact on-ray certificate in the original represented (not f64
    // renormalized and then reconstructed) direction. A purely numerical
    // projected residual can spuriously turn this radius-zero hit into a miss.
    let ray = Ray::new(Vec3::ZERO, Vec3::new(3., 0., 4.)).unwrap();
    let d = ray.direction();
    assert_eq!(d.x.to_bits(), 0x3f19_999a);
    assert_eq!(d.z.to_bits(), 0x3f4c_cccd);
    let off_x = f32::from_bits(d.x.to_bits() + 1);
    let (dx, dz) = (f64::from(d.x), f64::from(d.z));
    let length = (dx * dx + dz * dz).sqrt();
    // Offset only x by one represented ULP. Its perpendicular distance
    // follows the 2D area of a parallelogram, independent of a closest-pair
    // algorithm; the actual radius-zero admission must not use a tolerance.
    let off_separation = (f64::from(off_x) - dx) * dz / length;
    assert!(off_separation > 0. && off_separation < 1e-7);
    for (name, x) in [("exact", d.x), ("one-ulp-off", off_x)] {
        let (nonaxis, _) = line_only(
            vec![v([x, -0.5, d.z], [0., 0.25]), v([x, 0.5, d.z], [1., 0.75])],
            vec![0, 1],
            Mat4::IDENTITY,
        );
        let mut points = empty_frame();
        let mut scene = Scene::new();
        append(
            &mut points,
            &mut scene,
            MeshData::from_points(vec![v([x, 0., d.z], [0.375, 0.625])], vec![0]).unwrap(),
            material([0., 1., 0., 1.]),
            Mat4::IDENTITY,
        );
        let exact = x == d.x;
        for (topology, frame, primitive, uv, fraction) in [
            (
                "line",
                &nonaxis,
                RawRayPrimitive::Line {
                    segment: 0,
                    vertices: [0, 1],
                },
                [0.5, 0.5],
                Some(0.5),
            ),
            (
                "point",
                &points,
                RawRayPrimitive::Point {
                    occurrence: 0,
                    vertex: 0,
                },
                [0.375, 0.625],
                None,
            ),
        ] {
            let zero = frame
                .pick_raw_ray(ray, RawRayPickSettings::new(0., 0., 2.).unwrap())
                .unwrap();
            if exact {
                let h = zero.unwrap();
                assert_eq!(h.node, frame.draws[0].node);
                assert_eq!(h.draw, 0);
                assert_eq!(h.primitive, primitive);
                assert_eq!(h.position, Vec3::new(x, 0., d.z));
                assert_eq!(h.uv, uv);
                assert_eq!(h.segment_fraction, fraction);
                assert_eq!(
                    h.separation, 0.0,
                    "{topology} exact represented nonaxis separation"
                );
                assert!((h.ray_distance - length).abs() < 2e-14);
                println!(
                    "R60_RAW_RAY_NONAXIS {name}-{topology} radius=0 exact_hit=1 ray_distance={:.17e} separation={:.17e}",
                    h.ray_distance, h.separation
                );
            } else {
                assert_eq!(zero, None, "{topology} one ULP off-axis radius-zero miss");
                println!("R60_RAW_RAY_NONAXIS {name}-{topology} radius=0 miss=1");
                // The same represented geometry must be accepted at a real,
                // small positive threshold, not merely fail all queries.
                let h = frame
                    .pick_raw_ray(ray, RawRayPickSettings::new(1e-7, 0., 2.).unwrap())
                    .unwrap()
                    .unwrap();
                assert_eq!(h.node, frame.draws[0].node);
                assert_eq!(h.draw, 0);
                assert_eq!(h.primitive, primitive);
                assert_eq!(h.position, Vec3::new(x, 0., d.z));
                assert_eq!(h.uv, uv);
                assert_eq!(h.segment_fraction, fraction);
                assert!(h.separation > 0.);
                assert!((h.separation - off_separation).abs() < 2e-15);
                let expected_t = (f64::from(x) * dx + dz * dz) / length;
                assert!((h.ray_distance - expected_t).abs() < 2e-14);
                println!(
                    "R60_RAW_RAY_NONAXIS {name}-{topology} radius=1e-7 positive_hit=1 ray_distance={:.17e} separation={:.17e}",
                    h.ray_distance, h.separation
                );
            }
        }
    }

    for [radius, near, far] in [
        [-0.125, 0., 1.],
        [f32::NAN, 0., 1.],
        [f32::INFINITY, 0., 1.],
        [0.125, -0.1, 1.],
        [0.125, 1., 0.],
        [0.125, 0., f32::INFINITY],
        [0.125, f32::NAN, 1.],
        [0.125, 0., f32::NAN],
    ] {
        assert!(RawRayPickSettings::new(radius, near, far).is_none());
    }
    assert!(RawRayPickSettings::new(0., 0., 0.).is_some());
    let mut invalid = frame;
    invalid.eye.x = f32::NAN;
    assert!(matches!(
        invalid.pick_raw_ray(
            forward(0., 0.),
            RawRayPickSettings::new(0., 0., 1.).unwrap()
        ),
        Err(FrameError::InvalidCamera)
    ));
    println!("R60_RAW_RAY_INVALID settings=8 zero_closed_valid=1 camera=1");
}

#[test]
fn exact_rational_zero_crossing_and_shifted_line() {
    // The represented f32 horizontal segment crosses the +Z ray exactly,
    // but neither 1/49 nor 48/49 is a representable binary fraction. A
    // rounded fraction reconstructed before testing separation may miss.
    for reverse in [false, true] {
        let ids = if reverse { [1, 0] } else { [0, 1] };
        let order = if reverse { "reverse" } else { "forward" };
        let expected_fraction = if reverse { 48.0 / 49.0 } else { 1.0 / 49.0 };
        let off_y = f32::from_bits(1.0f32.to_bits() + 1);
        for (name, line_y, ray_y, radius, near, far, exact) in [
            ("cross", 0., 0., 0., 0., 4., true),
            ("closed-cap", 0., 0., 0., 2., 2., true),
            ("translated", 1., 1., 0., 0., 4., true),
            ("one-ulp-off", off_y, 1., 0., 0., 4., false),
            ("one-ulp-positive", off_y, 1., 1e-6, 0., 4., true),
        ] {
            let (frame, _) = line_only(
                vec![
                    v([-1., line_y, 2.], [0., 0.]),
                    v([48., line_y, 2.], [1., 1.]),
                ],
                ids.to_vec(),
                Mat4::IDENTITY,
            );
            let hit = frame
                .pick_raw_ray(
                    forward(0., ray_y),
                    RawRayPickSettings::new(radius, near, far).unwrap(),
                )
                .unwrap();
            if !exact {
                assert_eq!(hit, None, "{name}-{order}");
                println!("R60_RAW_RAY_RATIONAL {name}-{order} miss=1");
                continue;
            }
            let hit = hit.unwrap();
            assert_eq!(hit.node, frame.draws[0].node);
            assert_eq!(hit.draw, 0);
            assert_eq!(
                hit.primitive,
                RawRayPrimitive::Line {
                    segment: 0,
                    vertices: ids
                }
            );
            assert_eq!(hit.ray_distance, 2.0);
            assert!((hit.segment_fraction.unwrap() - expected_fraction).abs() < 1e-15);
            let expected_uv = (1.0f64 / 49.0) as f32;
            assert_eq!(hit.uv, [expected_uv; 2]);
            assert_eq!(hit.position.y, line_y);
            assert_eq!(hit.position.z, 2.0);
            let expected_separation = f64::from(line_y) - f64::from(ray_y);
            if expected_separation == 0.0 {
                assert_eq!(hit.position.x, 0.0, "{name}-{order}");
                assert_eq!(hit.separation, 0.0, "{name}-{order}");
            } else {
                assert!(hit.position.x.abs() < 1e-12);
                assert!(hit.separation > 0.0);
                assert!((hit.separation - expected_separation).abs() < 2e-15);
            }
            println!(
                "R60_RAW_RAY_RATIONAL {name}-{order} hit=1 distance={:.17e} separation={:.17e} fraction={:.17e} x={:.17e}",
                hit.ray_distance,
                hit.separation,
                hit.segment_fraction.unwrap(),
                hit.position.x
            );
        }
    }

    // A represented small endpoint can be lost if reconstructed as a+u*(b-a)
    // when its partner is much larger than the wide arithmetic can distinguish.
    // The true closest pair is at x=1, not x=0, in both authored orders.
    for reverse in [false, true] {
        let ids = if reverse { [1, 0] } else { [0, 1] };
        let order = if reverse { "reverse" } else { "forward" };
        let (frame, _) = line_only(
            vec![
                v([2.0f32.powi(60), 0., 2.], [0.125, 0.25]),
                v([1., 0., 2.], [0.625, 0.75]),
            ],
            ids.to_vec(),
            Mat4::IDENTITY,
        );
        let ray = forward(0., 0.);
        assert_eq!(
            frame
                .pick_raw_ray(ray, RawRayPickSettings::new(0., 0., 4.).unwrap())
                .unwrap(),
            None
        );
        println!("R60_RAW_RAY_RATIONAL endpoint-zero-{order} miss=1");
        let hit = frame
            .pick_raw_ray(ray, RawRayPickSettings::new(1., 0., 4.).unwrap())
            .unwrap()
            .unwrap();
        assert_eq!(hit.node, frame.draws[0].node);
        assert_eq!(hit.draw, 0);
        assert_eq!(
            hit.primitive,
            RawRayPrimitive::Line {
                segment: 0,
                vertices: ids
            }
        );
        assert_eq!(hit.position, Vec3::new(1., 0., 2.));
        assert_eq!(hit.uv, [0.625, 0.75]);
        assert_eq!(hit.ray_distance, 2.);
        assert_eq!(hit.separation, 1.);
        assert_eq!(hit.segment_fraction, Some(if reverse { 0. } else { 1. }));
        println!(
            "R60_RAW_RAY_RATIONAL endpoint-inclusive-{order} hit=1 distance={:.17e} separation={:.17e} fraction={:.17e} x={:.17e}",
            hit.ray_distance,
            hit.separation,
            hit.segment_fraction.unwrap(),
            hit.position.x
        );
    }
}
