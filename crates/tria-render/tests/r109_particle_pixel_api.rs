//! Frozen additive capability probe. The old source must fail compilation
//! only because the selector is absent. After implementation, run literal
//! coverage and stable ordinal checks without changing this source.
mod r109_particle_pixel_support;
use r109_particle_pixel_support::{CASES, Case, Hit, SIZE, hit_bytes};
use tria_render::{Frame, FrameError};

fn query(frame: &Frame, pixel: [u32; 2], size: [u32; 2]) -> Result<Option<Hit>, FrameError> {
    frame.pick_particle_pixel(pixel, size).map(|hit| {
        hit.map(|h| Hit {
            batch: h.batch,
            instance: h.instance,
            position: h.position,
            depth: h.depth,
            uv: h.uv,
            alpha: h.coverage_alpha,
        })
    })
}

#[test]
fn r109_particle_additive_query_contract() {
    let out = std::env::var_os("TRIA_R109_PARTICLE_RAW").map(std::path::PathBuf::from);
    for case in CASES {
        let frame = case.frame();
        let mut actual = Vec::new();
        let mut expected_count = 0;
        for y in 0..SIZE[1] {
            for x in 0..SIZE[0] {
                let expected = case.oracle(x, y).1;
                let hit = query(&frame, [x, y], SIZE).unwrap();
                assert_eq!(
                    hit_bytes(hit),
                    hit_bytes(expected),
                    "{} ({x},{y})",
                    case.name()
                );
                expected_count += usize::from(expected.is_some());
                actual.extend(hit_bytes(hit));
            }
        }
        if let Some(root) = &out {
            std::fs::write(root.join(format!("{}.actual-picks", case.name())), actual).unwrap();
        }
        println!(
            "R109_PARTICLE_API case={} exact_coverage={} identity_exact=true",
            case.name(),
            expected_count
        );
    }
    let f = Case::Textured.frame();
    assert_eq!(query(&f, [64, 32], SIZE).unwrap(), None);
    assert_eq!(query(&f, [32, 64], SIZE).unwrap(), None);
    for size in [[0, 64], [64, 0], [4097, 4096]] {
        assert!(matches!(query(&f, [0, 0], size), Err(FrameError::Size)));
    }
    let mut f = f;
    f.eye.x = f32::NAN;
    assert!(matches!(
        query(&f, [64, 64], SIZE),
        Err(FrameError::InvalidCamera)
    ));
    println!("R109_PARTICLE_API_DONE cases=11 outside=2 bad_size=3 invalid_camera=1");
}
