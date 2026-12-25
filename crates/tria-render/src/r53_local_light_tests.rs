//! Exact native local-light route, actual work-count red oracle, and
//! opt-in full-frame paired benchmark. No timing threshold in tests.
use super::*;
use std::{hint::black_box, sync::Arc, time::Instant};
use tria_geometry::{MeshData, Vertex};
use tria_scene::{Node, Scene};

const ACTIVE: bool = true;
const BLACK: [u8; 4] = [0, 0, 0, 255];

fn quad(z: f32, half: f32) -> Arc<MeshData> {
    let corners = [[-half, -half], [half, -half], [half, half], [-half, half]];
    Arc::new(
        MeshData::from_vertices(
            corners
                .map(|[x, y]| Vertex {
                    position: Vec3::new(x, y, z),
                    normal: Vec3::Z,
                    uv: [0.; 2],
                })
                .to_vec(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap(),
    )
}

fn add(frame: &mut Frame, mesh: Arc<MeshData>, material: Material, model: Mat4) {
    let node = Scene::new()
        .add_root(Node::new("R53 local light surface"))
        .unwrap();
    frame
        .draws
        .push(Draw::new(node, mesh, Arc::new(material), model).unwrap());
}

fn surface() -> Material {
    Material {
        base_color: [0.5, 0.65, 0.8, 1.],
        roughness: 0.8,
        metallic: 0.08,
        ..Default::default()
    }
}

fn base() -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
    f.clear = [0., 0., 0., 1.];
    f.lights.sun = None;
    f.ambient = [0.03; 3];
    f.post_process.tone_map = ToneMapMode::Linear;
    add(&mut f, quad(0.5, 1.), surface(), Mat4::IDENTITY);
    f
}

fn point(i: usize, active: bool, intensity: f32) -> crate::PointLight {
    crate::PointLight {
        position: if active {
            Vec3::new(
                (i % 4) as f32 * 0.22 - 0.33,
                (i / 4 % 4) as f32 * 0.22 - 0.33,
                2.5,
            )
        } else {
            Vec3::new(8. + i as f32 * 0.25, -3. + (i % 5) as f32, 2.)
        },
        color: [0.9, 0.65, 0.5],
        intensity,
        range: if active { 4. } else { 0.7 },
    }
}
fn spot(i: usize, active: bool, intensity: f32) -> crate::SpotLight {
    let p = point(i, active, intensity);
    crate::SpotLight {
        position: p.position,
        direction: Vec3::new(0.1, -0.08, -1.),
        color: [0.4, 0.7, 0.95],
        intensity: p.intensity,
        range: p.range,
        inner_angle: 0.35,
        outer_angle: 0.95,
    }
}

fn lit(points: usize, spots: usize, active_each: usize) -> Frame {
    let mut f = base();
    let intensity = if active_each > 4 { 0.25 } else { 2.0 };
    f.lights.points = (0..points)
        .map(|i| point(i, i < active_each, intensity))
        .collect();
    f.lights.spots = (0..spots)
        .map(|i| spot(i, i < active_each, intensity))
        .collect();
    f
}

fn shadowed() -> Frame {
    let eye = Vec3::Z * 20.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::orthographic_rh_zo(-5., 5., -5., 5., 0.1, 40.).unwrap();
    let mut f = Frame::new_with_camera(view, proj, eye);
    f.lights.sun = None;
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.03; 3];
    f.post_process.tone_map = ToneMapMode::Linear;
    f.csm = Some(crate::CsmSettings {
        resolution: 128,
        cascade_count: 1,
        ..Default::default()
    });
    add(&mut f, quad(0., 6.), surface(), Mat4::IDENTITY);
    add(
        &mut f,
        Arc::new(MeshData::cuboid(2., 2., 0.1).unwrap()),
        surface(),
        Mat4::from_translation(Vec3::Z * 3.),
    );
    // The first source in each list is far away. The second light owns
    // the shadow map, so light compaction/reindexing would be observable.
    f.lights.points = vec![
        point(8, false, 20.),
        crate::PointLight {
            position: Vec3::new(-1., 0., 6.),
            range: 20.,
            intensity: 25.,
            color: [0.8, 0.2, 0.1],
        },
    ];
    f.lights.spots = vec![
        spot(8, false, 20.),
        crate::SpotLight {
            position: Vec3::new(1., 0., 6.),
            direction: -Vec3::Z,
            range: 20.,
            intensity: 35.,
            color: [0.1, 0.3, 0.9],
            inner_angle: 0.6,
            outer_angle: 0.9,
        },
    ];
    f.lights.point_shadows.push(crate::LightShadow {
        light: 1,
        ..Default::default()
    });
    f.lights.spot_shadows.push(crate::LightShadow {
        light: 1,
        ..Default::default()
    });
    f
}

fn invalid_and_boundary() -> Frame {
    let mut f = lit(1, 1, 1);
    // Native Frame currently permits some unusual point/spot fields.
    // The optimized route must reproduce the legacy result, not add validation.
    for range in [
        0.,
        -1.,
        f32::NAN,
        f32::INFINITY,
        0.5_f32.next_down(),
        0.5,
        0.5_f32.next_up(),
        f32::MIN_POSITIVE,
    ] {
        f.lights.points.push(crate::PointLight {
            position: Vec3::Z,
            range,
            ..point(0, true, 1.)
        });
        f.lights.spots.push(crate::SpotLight {
            position: Vec3::Z,
            range,
            ..spot(0, true, 1.)
        });
    }
    f.lights.points.push(crate::PointLight {
        position: Vec3::new(f32::NAN, 0., 0.),
        ..point(0, true, 1.)
    });
    f.lights.points.push(crate::PointLight {
        position: Vec3::new(f32::MAX, f32::MAX, 2.5),
        ..point(0, true, 1.)
    });
    f.lights.points.push(crate::PointLight {
        intensity: f32::INFINITY,
        position: Vec3::new(10., 0., 0.),
        ..point(0, true, 1.)
    });
    for direction in [
        Vec3::ZERO,
        Vec3::new(f32::NAN, 0., 0.),
        Vec3::new(f32::MAX, 0., -f32::MAX),
    ] {
        f.lights.spots.push(crate::SpotLight {
            direction,
            ..spot(0, true, 1.)
        });
    }
    f.lights.spots.push(crate::SpotLight {
        inner_angle: f32::NAN,
        ..spot(0, true, 1.)
    });
    f.lights.spots.push(crate::SpotLight {
        outer_angle: f32::INFINITY,
        ..spot(0, true, 1.)
    });
    f
}

fn toon_and_blend() -> Frame {
    let mut f = lit(8, 8, 2);
    let m = Arc::make_mut(&mut f.draws[0].material);
    m.shading_model = ShadingModel::Toon { steps: 4 };
    add(
        &mut f,
        quad(0.25, 0.5),
        Material {
            blend: true,
            base_color: [0.7, 0.15, 0.35, 0.65],
            ..surface()
        },
        Mat4::IDENTITY,
    );
    f
}

fn render<const OPT: bool, const TRACK: bool>(
    f: &Frame,
    size: [u32; 2],
    workers: usize,
) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    fb.render_with_local_lights::<true, OPT, TRACK>(f, workers)
        .unwrap();
    fb
}

fn marker(fb: &SoftwareFramebuffer) -> (usize, u64, u64) {
    let mut rgba = 0xcbf29ce484222325_u64;
    let mut depth = rgba;
    let mut covered = 0;
    for &v in fb.rgba8() {
        rgba = (rgba ^ u64::from(v)).wrapping_mul(0x100000001b3);
    }
    for &v in fb.depth() {
        depth = (depth ^ u64::from(v.to_bits())).wrapping_mul(0x100000001b3);
        covered += usize::from(v < 1.);
    }
    (covered, rgba, depth)
}

fn check(name: &str, f: &Frame, size: [u32; 2], workers: usize) -> (usize, u64, u64) {
    let old = render::<false, false>(f, size, workers);
    let fast = render::<true, false>(f, size, workers);
    let mut public = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    public.render_with_workers(f, workers).unwrap();
    assert_eq!(old, fast, "RGBA/depth {name} {workers}");
    assert_eq!(old, public, "public default {name} {workers}");
    assert_eq!(
        old,
        render::<false, false>(f, size, 1),
        "worker exact {name}"
    );
    let m = marker(&old);
    assert!(m.0 > 50 && old.pixels().iter().any(|&p| p != BLACK));
    println!(
        "R53_LIGHT_CONTROL name={name} size={}x{} workers={workers} points={} spots={} coverage={} rgba={:016x} depth={:016x} exact=true active={ACTIVE}",
        size[0],
        size[1],
        f.lights.points.len(),
        f.lights.spots.len(),
        m.0,
        m.1,
        m.2
    );
    m
}

#[test]
fn r53_local_light_range_rejects_zero_support_and_prepares_spot_cone_once() {
    let f = lit(9, 9, 1);
    let size = [64, 48];
    let counted = |opt| {
        R53_LIGHT_WORK.with(|c| c.set([0; 3]));
        let fb = if opt {
            render::<true, true>(&f, size, 1)
        } else {
            render::<false, true>(&f, size, 1)
        };
        (fb, R53_LIGHT_WORK.with(|c| c.get()))
    };
    let (old, old_work) = counted(false);
    let (candidate, fast_work) = counted(true);
    assert_eq!(old, candidate);
    let n = (size[0] * size[1]) as u64;
    assert_eq!(marker(&old).0, n as usize);
    let baseline = [n * 9, n * 9, n * 9];
    let expected = [n, n, 9];
    assert_eq!(old_work, baseline, "legacy actual operation count");
    println!(
        "R53_LIGHT_WORK coverage={n} legacy={old_work:?} candidate={fast_work:?} expected={expected:?} active={ACTIVE}"
    );
    assert_eq!(
        fast_work, expected,
        "finite out-of-range lights must skip normalization and the spotlight cone is prepared once per frame"
    );
}

#[test]
fn r53_local_light_exact_native_controls() {
    for (name, f) in [
        ("sparse", lit(16, 16, 2)),
        ("dense", lit(8, 8, 8)),
        ("none", lit(0, 0, 0)),
        ("few", lit(1, 1, 1)),
        ("shadow_index", shadowed()),
        ("invalid_boundary", invalid_and_boundary()),
        ("toon_blend", toon_and_blend()),
    ] {
        for workers in [1, 4] {
            check(name, &f, [129, 97], workers);
        }
        if name == "shadow_index" {
            let shadow = render::<false, false>(&f, [129, 97], 1);
            let mut open = f.clone();
            open.lights.point_shadows.clear();
            open.lights.spot_shadows.clear();
            let open = render::<false, false>(&open, [129, 97], 1);
            let diff = shadow
                .pixels()
                .iter()
                .zip(open.pixels())
                .filter(|(a, b)| a != b)
                .count();
            assert!(diff > 20, "nonvacuous shadow index");
            assert_eq!(shadow.depth(), open.depth());
            println!("R53_LIGHT_SHADOW_WITNESS differing={diff} depth_exact=true");
        } else if f.lights.points.len() + f.lights.spots.len() > 0 {
            let lit = render::<false, false>(&f, [129, 97], 1);
            let mut dark = f.clone();
            dark.lights.points.clear();
            dark.lights.spots.clear();
            let dark = render::<false, false>(&dark, [129, 97], 1);
            let diff = lit
                .pixels()
                .iter()
                .zip(dark.pixels())
                .filter(|(a, b)| a != b)
                .count();
            assert!(diff > 20, "nonvacuous local illumination {name}");
            println!("R53_LIGHT_NONEMPTY name={name} differing={diff}");
        }
    }
}

// Reference to the original public spot attenuation operation order.
fn old_spot(s: &crate::SpotLight, pos: Vec3) -> f32 {
    let q = pos - s.position;
    let dist = q.length();
    if dist <= 1e-6 || s.range <= 0. {
        return 0.;
    }
    let ratio = (dist / s.range).clamp(0., 1.);
    let window = (1. - ratio.powi(4)).max(0.);
    let radial = (window * window) / (dist * dist + 1.);
    let dir = s.direction.try_normalize().unwrap_or(-Vec3::Y);
    let cos_theta = (q / dist).dot(dir);
    let cos_outer = s.outer_angle.cos();
    let cos_inner = s.inner_angle.cos().max(cos_outer + 1e-4);
    let angular = ((cos_theta - cos_outer) / (cos_inner - cos_outer)).clamp(0., 1.);
    radial * angular * angular
}

#[test]
fn r53_spot_public_ieee_attenuation_matches_reference() {
    let mut count = 0;
    for range in [
        0.,
        -1.,
        f32::NAN,
        f32::INFINITY,
        f32::MIN_POSITIVE,
        0.5_f32.next_down(),
        0.5,
        0.5_f32.next_up(),
        f32::MAX,
    ] {
        for direction in [
            Vec3::ZERO,
            Vec3::Z,
            Vec3::new(0.125, 0., 1.),
            Vec3::new(f32::NAN, 0., 1.),
            Vec3::new(f32::MAX, f32::MAX, 1.),
        ] {
            for (inner_angle, outer_angle) in [
                (0.2, 0.9),
                (0.9, 0.2),
                (f32::NAN, 0.8),
                (0.3, f32::INFINITY),
            ] {
                let s = crate::SpotLight {
                    position: Vec3::ZERO,
                    range,
                    direction,
                    inner_angle,
                    outer_angle,
                    ..spot(0, true, 1.)
                };
                for p in [
                    Vec3::ZERO,
                    Vec3::Z * f32::MIN_POSITIVE,
                    Vec3::Z * 0.5_f32.next_down(),
                    Vec3::Z * 0.5,
                    Vec3::Z * 0.5_f32.next_up(),
                    Vec3::new(0.125, 0.25, 0.5),
                    Vec3::new(f32::MAX, f32::MAX, 0.),
                    Vec3::new(f32::NAN, 0., 0.),
                ] {
                    let old = old_spot(&s, p);
                    let got = s.attenuation_at(p);
                    assert!(
                        old.to_bits() == got.to_bits() || (old.is_nan() && got.is_nan()),
                        "public attenuation {s:?} {p:?}"
                    );
                    count += 1;
                }
            }
        }
    }
    println!("R53_LIGHT_IEEE spottests={count} exact=true");
}

#[test]
fn r53_prepared_spot_and_radial_reject_match_legacy_ieee() {
    let mut ranged = 0;
    let mut spots = 0;
    for range in [
        -1.0,
        0.0,
        f32::from_bits(1),
        f32::MIN_POSITIVE,
        0.5,
        1.0,
        f32::MAX,
        f32::INFINITY,
        f32::NAN,
    ] {
        for dist in [
            -1.,
            -0.,
            0.,
            f32::from_bits(1),
            range.next_down(),
            range,
            range.next_up(),
            1.,
            f32::MAX,
            f32::INFINITY,
            f32::NAN,
        ] {
            let l = crate::PointLight {
                range,
                ..point(0, true, 1.)
            };
            let rejected = outside_local_range(dist, range);
            if rejected {
                assert_eq!(l.attenuation(dist), 0., "{dist:?}/{range:?}");
                for intensity in [-1., 0., 1., f32::INFINITY, f32::NAN] {
                    let att = l.attenuation(dist) * intensity;
                    assert!(att <= 0. || att.is_nan());
                }
            } else if range.is_finite() && range > 0.0 && dist == range {
                panic!("equal positive range must be a proven zero");
            }
            if !range.is_finite() || !dist.is_finite() || range <= 0. {
                assert!(!rejected, "unknown values keep old route");
            }
            ranged += 1;
        }
        for direction in [
            Vec3::Z,
            Vec3::new(0.125, 0., 1.),
            Vec3::new(f32::MAX, f32::MAX, 1.),
            Vec3::ZERO,
            Vec3::new(f32::NAN, 0., 1.),
        ] {
            for (inner_angle, outer_angle) in [
                (0.2, 0.9),
                (0.9, 0.2),
                (f32::NAN, 0.8),
                (0.3, f32::INFINITY),
            ] {
                let s = crate::SpotLight {
                    position: Vec3::ZERO,
                    range,
                    direction,
                    inner_angle,
                    outer_angle,
                    ..spot(0, true, 1.)
                };
                let cone = SpotCone::prepare(&s);
                if !range.is_finite()
                    || range <= 0.
                    || !direction.is_finite()
                    || direction == Vec3::ZERO
                    || !inner_angle.is_finite()
                    || !outer_angle.is_finite()
                {
                    assert!(cone.is_none(), "unknown authored spot uses legacy");
                }
                if let Some(cone) = cone {
                    for p in [
                        Vec3::ZERO,
                        Vec3::Z * f32::MIN_POSITIVE,
                        Vec3::Z * range.next_down(),
                        Vec3::Z * range,
                        Vec3::Z * range.next_up(),
                        Vec3::new(0.125, 0.25, 0.5),
                    ] {
                        let q = p - s.position;
                        let dist = q.length();
                        if !dist.is_finite() {
                            continue;
                        }
                        let old = old_spot(&s, p);
                        let prepared = cone.attenuation(q, dist, s.range);
                        assert_eq!(old.to_bits(), prepared.to_bits(), "{s:?} {p:?}");
                        if outside_local_range(dist, s.range) {
                            assert_eq!(prepared, 0.);
                        }
                        spots += 1;
                    }
                }
            }
        }
    }
    assert!(spots > 50);
    println!("R53_LIGHT_PREPARED_IEEE radial={ranged} spots={spots} exact=true");
}

fn time_batch<const OPT: bool>(
    fb: &mut SoftwareFramebuffer,
    f: &Frame,
    reps: u32,
    d: (usize, u64, u64),
) -> u128 {
    let start = Instant::now();
    for _ in 0..reps {
        fb.render_with_local_lights::<true, OPT, false>(black_box(f), 1)
            .unwrap();
        black_box(fb.pixels());
    }
    let elapsed = start.elapsed().as_nanos() / u128::from(reps);
    assert_eq!(marker(fb), d, "timed exact");
    elapsed
}

#[test]
#[ignore = "opt-in native release timing, no timing assertion"]
fn r53_local_light_full_render_paired() {
    for (name, f, size, reps) in [
        ("sparse_points", lit(128, 0, 4), [320, 180], 1),
        ("sparse_spots", lit(0, 128, 4), [320, 180], 1),
        ("mixed_sparse", lit(64, 64, 4), [320, 180], 1),
        ("mixed_sparse", lit(64, 64, 4), [480, 270], 1),
        ("dense", lit(16, 16, 16), [192, 144], 1),
        ("few", lit(1, 1, 1), [320, 180], 2),
        ("none", lit(0, 0, 0), [320, 180], 2),
    ] {
        let d = check(name, &f, size, 1);
        let mut a = render::<false, false>(&f, size, 1);
        let mut b = render::<true, false>(&f, size, 1);
        for _ in 0..2 {
            time_batch::<false>(&mut a, &f, 1, d);
            time_batch::<true>(&mut b, &f, 1, d);
        }
        for block in 0..12 {
            let order = if block % 2 == 0 {
                [false, true, true, false]
            } else {
                [true, false, false, true]
            };
            for (slot, opt) in order.into_iter().enumerate() {
                let ns = if opt {
                    time_batch::<true>(&mut b, &f, reps, d)
                } else {
                    time_batch::<false>(&mut a, &f, reps, d)
                };
                println!(
                    "R53_LIGHT_TIMING name={name} size={}x{} block={block} slot={slot} route={} reps={reps} ns={ns} active={ACTIVE}",
                    size[0],
                    size[1],
                    if opt { "candidate" } else { "legacy" }
                );
            }
        }
    }
}
