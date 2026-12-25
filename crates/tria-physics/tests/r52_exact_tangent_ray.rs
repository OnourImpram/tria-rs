//! Exact represented Pythagorean tangent rays, including strict cutoff
//! and independent inward/outward controls. No general CCD assertion.
use tria_math::Vec3;
use tria_physics::{PhysicsWorld, RigidBody};

#[test]
fn rounded_primitive_exact_tangent_hits_respect_ray_contract() {
    let mut misses = Vec::new();
    for (family, (dx, dy, r, k)) in [(4., -3., 5., 2.), (12., -5., 13., 2.), (40., -9., 41., 1.)]
        .into_iter()
        .enumerate()
    {
        for (scale_id, scale) in [0.0625_f32, 1.0].into_iter().enumerate() {
            for (orientation, reverse) in [false, true].into_iter().enumerate() {
                for (translation, center) in [Vec3::ZERO, Vec3::new(16., -32., 8.)]
                    .into_iter()
                    .enumerate()
                {
                    for capsule in [false, true] {
                        // Permute the tangent plane as well as reverse the
                        // travel direction without changing the exact sphere.
                        let d = if reverse {
                            Vec3::new(-dx, 0., -dy)
                        } else {
                            Vec3::new(dx, dy, 0.)
                        };
                        let p = if reverse {
                            Vec3::new(-dy, 0., dx)
                        } else {
                            Vec3::new(-dy, dx, 0.)
                        } * scale;
                        let radius = r * scale;
                        let distance = k * radius;
                        let ray = d * if reverse { 0.25 } else { 1.0 };
                        let centerline = d * (k * scale);
                        let mut world = PhysicsWorld::new(Vec3::ZERO);
                        let body = world.add_body(if capsule {
                            RigidBody::dynamic_capsule(center, radius, 0.0, 0.0)
                        } else {
                            RigidBody::static_sphere(center, radius)
                        });
                        let inset = 1.0 / 1024.0;
                        let before = f32::from_bits(distance.to_bits() - 1);
                        for (case, factor, limit) in [
                            ("tangent", 1.0, distance),
                            ("extended", 1.0, distance + radius * 0.25),
                            ("short", 1.0, before),
                            ("inward", 1.0 - inset, distance),
                            ("outward", 1.0 + inset, distance + radius * 0.25),
                        ] {
                            let start = center + p * factor - centerline;
                            // Every coordinate is dyadic; ensure the f32
                            // construction has not changed the analytic ray.
                            let wide = |v: Vec3| v.to_array().map(f64::from);
                            let [s, c, pp, dd] = [start, center, p, centerline].map(wide);
                            for i in 0..3 {
                                assert_eq!(s[i] - c[i], pp[i] * f64::from(factor) - dd[i]);
                            }
                            let dot =
                                |a: [f64; 3], b: [f64; 3]| (0..3).map(|i| a[i] * b[i]).sum::<f64>();
                            assert_eq!(dot(pp, dd), 0.0);
                            assert_eq!(dot(pp, pp), f64::from(radius).powi(2));
                            assert_eq!(dot(dd, dd), f64::from(distance).powi(2));
                            let hit = world.raycast(start, ray, limit);
                            assert_eq!(
                                hit,
                                world.raycast_filtered(start, ray, limit, |id, _| id == body)
                            );
                            let expected = case != "outward" && case != "short";
                            let key = format!(
                                "family={family} scale={scale_id} orientation={orientation} translation={translation} capsule={capsule} case={case}"
                            );
                            if let Some(hit) = hit {
                                assert!(expected, "unexpected hit: {key}: {hit:?}");
                                let radial = f64::from(factor);
                                let retreat =
                                    f64::from(radius) * (1.0 - radial * radial).max(0.0).sqrt();
                                let want_dist = f64::from(distance) - retreat;
                                let unit = wide(d).map(|x| x / f64::from(r));
                                let actual = wide(hit.point);
                                let normal = wide(hit.normal);
                                assert_eq!(hit.body, body);
                                let err = (f64::from(hit.distance) - want_dist).abs();
                                assert!(
                                    err < 2e-5 * f64::from(radius).max(1.0),
                                    "distance {key} {hit:?} {err}"
                                );
                                for i in 0..3 {
                                    let local = radial * pp[i] - retreat * unit[i];
                                    assert!(
                                        (actual[i] - c[i] - local).abs()
                                            < 2e-5 * f64::from(radius).max(1.0),
                                        "point {key}: {hit:?}"
                                    );
                                    assert!(
                                        (normal[i] - local / f64::from(radius)).abs() < 2e-5,
                                        "normal {key}: {hit:?}"
                                    );
                                }
                            } else if expected {
                                assert!(
                                    matches!(case, "tangent" | "extended"),
                                    "inward control missing: {key}"
                                );
                                misses.push(key.clone());
                            }
                            println!("R52_TANGENT {key} expected={expected} hit={hit:?}");
                        }
                    }
                }
            }
        }
    }
    assert!(
        misses.is_empty(),
        "exact represented tangent rays absent: {} rows: {misses:?}",
        misses.len()
    );
}
