//! Test-only independent actual traversal observation of the old ordinary
//! loop entries and actual prepared spot closure. No former R53 counters are
//! changed, no native timing claim, and the thread-local is disabled by default.
use super::{
    Corner, PixelTriangle, SUBPIXEL, ScreenMesh, TriangleFaceCull, VERTEX_BATCH, edge, inclusive,
    outside_local_range, visit_clipped_triangle,
};
use crate as render_api;
use std::cell::Cell;
use tria_math::Vec3;
#[path = "../tests/r99_local_light_list_support/mod.rs"]
mod support;
use support::*;

std::thread_local! {
    static VISITS: Cell<Option<Counts>> = const { Cell::new(None) };
}
pub(super) fn visit(slot: usize) {
    VISITS.with(|v| {
        if let Some(mut n) = v.get() {
            n[slot] += 1;
            v.set(Some(n));
        }
    });
}
#[test]
fn r99_local_light_list_old_trace() {
    assert_eq!(VERTEX_BATCH, 131072);
    for case in TRACE_CASES {
        let f = chart(case);
        let mut t = target(case);
        VISITS.with(|v| assert!(v.replace(Some([0; 3])).is_none()));
        t.render_with_local_lights::<true, true, true>(&f, 1)
            .unwrap();
        let visited = VISITS.with(|v| v.replace(None).unwrap());
        assert_eq!(
            visited,
            old_counts(case),
            "{case}: genuine original loop entries"
        );
        check(case, &t);
        let mut ordinary = target(case);
        ordinary.render_with_workers(&f, 1).unwrap();
        exact(&ordinary, &t);
        VISITS.with(|v| assert!(v.get().is_none()));
        println!(
            "R99_LOCAL_OLD_TRACE case={case} point={} spot={} prepared_spot={}",
            visited[0], visited[1], visited[2]
        );
    }
    println!("R99_LOCAL_OLD_TRACE_COMPLETE cases=22 actual_single_worker=true");
}

#[test]
fn r99_local_light_list_clip_fan_actual() {
    let frame = chart("clip-fan");
    let d = &frame.draws[0];
    let s = ScreenMesh::new_with_complementary(
        &frame,
        d,
        frame.unjittered_view_projection(),
        [96, 96],
        false,
    )
    .unwrap();
    let mut p = Vec::new();
    visit_clipped_triangle(s.triangle(d, 0), |t| {
        p.push(PixelTriangle::new(t, [96, 96], TriangleFaceCull::Ccw).unwrap());
    });
    assert_eq!(p.len(), 2);
    let expect = [[[0, 60], [72, 72], [0, 72]], [[0, 60], [36, 42], [72, 72]]];
    let iw = [[0.4_f32, 0.5, 0.5], [0.4, 0.25, 0.5]];
    let world = [
        [
            Vec3::new(-2.5, -0.625, 1.5),
            Vec3::new(1., -1., 2.),
            Vec3::new(-2., -1., 2.),
        ],
        [
            Vec3::new(-2.5, -0.625, 1.5),
            Vec3::new(-1., 0.5, 0.),
            Vec3::new(1., -1., 2.),
        ],
    ];
    let mut mask = [[false; 96 * 96]; 2];
    let mut strip = [[0_usize; 12]; 2];
    for (i, t) in p.iter().enumerate() {
        assert_eq!(t.points, expect[i].map(|x| x.map(|y| y * SUBPIXEL)));
        assert_eq!(t.corners.map(|c| c.world), world[i]);
        assert_eq!(
            t.corners.map(|c| (1.0 / c.clip[3]).to_bits()),
            iw[i].map(f32::to_bits)
        );
        let [a, b, c] = t.points;
        let pairs = [(b, c), (c, a), (a, b)];
        for y in 0..96 {
            for x in 0..96 {
                let point = [
                    x as i64 * SUBPIXEL + SUBPIXEL / 2,
                    y as i64 * SUBPIXEL + SUBPIXEL / 2,
                ];
                if pairs
                    .iter()
                    .all(|&(a, b)| edge(a, b, point) >= i64::from(!inclusive(a, b)))
                {
                    mask[i][y * 96 + x] = true;
                    strip[i][y / 8] += 1;
                }
            }
        }
    }
    assert_eq!(strip[0], [0, 0, 0, 0, 0, 0, 0, 48, 384, 0, 0, 0]);
    assert_eq!(strip[1], [0, 0, 0, 0, 0, 58, 256, 397, 153, 0, 0, 0]);
    assert!(mask[0].into_iter().zip(mask[1]).all(|(a, b)| !(a && b)));
    println!(
        "R99_LOCAL_CLIP_FAN actual_world_snap_iw=true fan_counts=432,864 strip_counts=48,384;58,256,397,153"
    );
}

#[test]
fn r99_local_light_list_represented_margin_actual() {
    let f = chart("rounding-margin");
    let d = &f.draws[0];
    let s = ScreenMesh::new_with_complementary(
        &f,
        d,
        f.unjittered_view_projection(),
        [100, 100],
        false,
    )
    .unwrap();
    let t = PixelTriangle::new(s.triangle(d, 0), [100, 100], TriangleFaceCull::Ccw).unwrap();
    assert_eq!(t.points, [[0, 0], [100 * SUBPIXEL, 0], [0, 100 * SUBPIXEL]]);
    let [a, b, c] = t.points;
    let q = [59 * SUBPIXEL + SUBPIXEL / 2, 7 * SUBPIXEL + SUBPIXEL / 2];
    let edges = [edge(b, c, q), edge(c, a, q), edge(a, b, q)];
    assert_eq!(edges, [14173392076800, 25555055411200, 3221225472000]);
    let e = edges.map(|v| v as f32);
    let w = std::array::from_fn::<_, 3, _>(|i| e[i] * (1.0 / t.corners[i].clip[3]));
    let sum = w.iter().sum::<f32>();
    let [a, b, c] = w.map(|v| v / sum);
    let pos = t.corners[0].world * a + t.corners[1].world * b + t.corners[2].world * c;
    assert_eq!(
        pos.to_array().map(f32::to_bits),
        [0x3f80_0001, 0x3f59_999b, 0xbe42_8f5d]
    );
    let light = f.lights.points[17];
    let distance = (light.position - pos).length();
    assert_eq!(distance.to_bits(), 0x3f7f_fffe);
    assert_eq!(light.range.to_bits(), 0x3f7f_ffff);
    assert!(!outside_local_range(distance, light.range));
    assert!(light.attenuation(distance) * light.intensity > 0.49);
    let naive = light.position.x - t.corners[0].world.x;
    assert!(naive > light.range);
    // Exact independent strict outward comparison witness. These are authored
    // expected inequalities, not a call to the future product classifier.
    let gap = 1.0_f64.next_down();
    let margin = 512.0 * f64::from(f32::EPSILON);
    for (r, want) in [
        (0x3f7f_fbff, true),
        (0x3f7f_fc00, false),
        (0x3f7f_fc01, false),
    ] {
        assert_eq!(
            gap > (f64::from(f32::from_bits(r)) + margin).next_up(),
            want
        );
    }
    let negative_zero = Corner {
        world: Vec3::new(-0., f32::from_bits(1), 0.),
        ..Default::default()
    };
    assert_eq!(
        negative_zero.world.to_array().map(f32::to_bits),
        [0x8000_0000, 1, 0]
    );
    println!(
        "R99_LOCAL_MARGIN actual_pos=3f800001,3f59999b,be428f5d actual_dist=3f7ffffe range=3f7fffff naive_outside=true old_keeps=true strict_threshold=true,false,false"
    );
}

#[test]
fn r99_local_light_list_unusual_spot_observation() {
    let f = chart("unusual");
    assert!(super::SpotCone::prepare(&f.lights.spots[13]).is_none());
    let before = f.lights.spots[13].attenuation_at(Vec3::ZERO);
    assert!(before > 0.1);
    let mut t = target("unusual");
    let mut ordinary = f.clone();
    ordinary.lights.spots[13].intensity = 0.;
    let mut no_fallback = target("unusual");
    t.render_with_workers(&f, 1).unwrap();
    no_fallback.render_with_workers(&ordinary, 1).unwrap();
    assert!(
        t.pixels()
            .iter()
            .zip(no_fallback.pixels())
            .any(|(a, b)| a != b)
    );
    println!("R99_LOCAL_UNUSUAL actual_cone_none=true positive_old_fallback=true");
}
