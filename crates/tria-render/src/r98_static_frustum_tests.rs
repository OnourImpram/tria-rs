//! Test-only private observation of the original ScreenMesh constructor and
//! the exact current represented prior-plane rounding counterexample.
use super::{Corner, ScreenMesh, VERTEX_BATCH};
use crate as render_api;
use historical::dense;

#[allow(dead_code)]
#[path = "../tests/r98_static_frustum_support/mod.rs"]
pub(super) mod historical;

#[test]
fn r98_static_frustum_old_screenmesh_observation() {
    assert_eq!(VERTEX_BATCH, 131072);
    for perspective in [false, true] {
        let f = dense::dense_frame(perspective);
        let vp = f.unjittered_view_projection();
        let mut calls = 0;
        let mut corners = 0;
        for d in f.draws.iter().filter(|d| {
            d.layer_mask & f.layer_mask != 0
                && !d.mesh.indices().is_empty()
                && !d.material.fully_masked()
        }) {
            // Invoke the literal original constructor. This is actual
            // constructor work, not a counter inferred from staged source.
            let m = ScreenMesh::new_with_complementary(&f, d, vp, [dense::SIZE as usize; 2], false)
                .unwrap();
            assert!(!m.flat);
            assert_eq!(m.corners.len(), dense::GRID_VERTICES);
            assert_eq!(m.triangle_count(d), dense::GRID_TRIANGLES);
            calls += 1;
            corners += m.corners.len();
        }
        assert_eq!(calls, 26);
        assert_eq!(corners, 109850);
        let case = if perspective {
            "persp-six"
        } else {
            "ortho-six"
        };
        println!(
            "R98_FRUSTUM_SCREENMESH case={case} actual_constructor_calls={calls} actual_prepared_corners={corners}"
        );
    }
}

#[test]
fn r98_static_frustum_corner_margin_observation() {
    let z = f32::from_bits(1.0_f32.to_bits() + 1);
    let a = Corner {
        clip: [-0.75, 0., z, 1.],
        ..Default::default()
    };
    let b = Corner {
        clip: [-1.5, 0., z, 1.],
        ..Default::default()
    };
    let da = a.distances();
    let db = b.distances();
    assert_eq!(da[0], 0.25);
    assert_eq!(db[0], -0.5);
    assert_eq!(da[5], -f32::EPSILON);
    assert_eq!(db[5], -f32::EPSILON);
    let t = da[0] / (da[0] - db[0]);
    let mixed = a.mix(b, t);
    assert_eq!(t.to_bits(), 0x3eaa_aaab);
    assert_eq!(mixed.clip[2].to_bits(), 1.0_f32.to_bits());
    assert_eq!(mixed.clip[3].to_bits(), 1.0_f32.to_bits());
    assert_eq!(mixed.distances()[5].to_bits(), 0);
    println!(
        "R98_FRUSTUM_MARGIN initial_far=negative-epsilon mixed_far=positive-zero actual_corner_mix=true"
    );
}
