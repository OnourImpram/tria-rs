//! Explicit native travel-distance absorption, independent full color/depth and atomic option admission.
mod r90_screen_absorption_support;
use r90_screen_absorption_support as s;
use s::Medium;
use std::sync::Arc;
use tria_math::Vec3;
use tria_render::{
    Frame, FrameError, ScreenRefractionAbsorptionError as E, ScreenRefractionSettings,
    ScreenRefractionStatus, SoftwareFramebuffer,
};

fn observed(
    target: &mut SoftwareFramebuffer,
    frame: &Frame,
    m: Medium,
    worker: usize,
) -> Result<ScreenRefractionStatus, E> {
    target.render_with_screen_refraction_absorption(
        frame,
        ScreenRefractionSettings {
            ray_length: m.length,
        },
        m.color,
        m.distance,
        worker,
    )
}
fn actual(
    target: &mut SoftwareFramebuffer,
    frame: &Frame,
    m: Medium,
    worker: usize,
) -> ScreenRefractionStatus {
    observed(target, frame, m, worker).unwrap()
}

fn invalid_options(worker: usize) {
    use E::{
        InvalidAttenuationColor as Color, InvalidAttenuationDistance as Distance,
        InvalidRayLength as Length,
    };
    let f = s::valid_frame();
    let m = s::DEFAULT_MEDIUM;
    let cases = [
        (
            "color-negative",
            Medium {
                color: [-0.25, 0.5, 1.],
                ..m
            },
            Color,
        ),
        (
            "color-over-one",
            Medium {
                color: [1.25, 0.5, 1.],
                ..m
            },
            Color,
        ),
        (
            "color-nan",
            Medium {
                color: [f32::NAN, 0.5, 1.],
                ..m
            },
            Color,
        ),
        (
            "color-positive-infinite",
            Medium {
                color: [f32::INFINITY, 0.5, 1.],
                ..m
            },
            Color,
        ),
        (
            "color-negative-infinite",
            Medium {
                color: [f32::NEG_INFINITY, 0.5, 1.],
                ..m
            },
            Color,
        ),
        (
            "color-green-negative",
            Medium {
                color: [0.25, -0.5, 1.],
                ..m
            },
            Color,
        ),
        (
            "color-blue-over",
            Medium {
                color: [0.25, 0.5, 1.5],
                ..m
            },
            Color,
        ),
        (
            "color-green-nan",
            Medium {
                color: [0.25, f32::NAN, 1.],
                ..m
            },
            Color,
        ),
        (
            "color-blue-infinite",
            Medium {
                color: [0.25, 0.5, f32::INFINITY],
                ..m
            },
            Color,
        ),
        ("distance-zero", Medium { distance: 0., ..m }, Distance),
        (
            "distance-negative-zero",
            Medium { distance: -0., ..m },
            Distance,
        ),
        ("distance-negative", Medium { distance: -1., ..m }, Distance),
        (
            "distance-nan",
            Medium {
                distance: f32::NAN,
                ..m
            },
            Distance,
        ),
        (
            "distance-negative-infinite",
            Medium {
                distance: f32::NEG_INFINITY,
                ..m
            },
            Distance,
        ),
        ("length-negative", Medium { length: -1., ..m }, Length),
        (
            "length-nan",
            Medium {
                length: f32::NAN,
                ..m
            },
            Length,
        ),
        (
            "length-positive-infinite",
            Medium {
                length: f32::INFINITY,
                ..m
            },
            Length,
        ),
        (
            "length-negative-infinite",
            Medium {
                length: f32::NEG_INFINITY,
                ..m
            },
            Length,
        ),
        (
            "zero-length-invalid-color",
            Medium {
                length: 0.,
                color: [0.25, -1., 1.],
                ..m
            },
            Color,
        ),
        (
            "infinite-distance-invalid-color",
            Medium {
                distance: f32::INFINITY,
                color: [0.25, 0.5, 2.],
                ..m
            },
            Color,
        ),
        (
            "white-color-invalid-distance",
            Medium {
                color: [1.; 3],
                distance: 0.,
                ..m
            },
            Distance,
        ),
        (
            "zero-length-invalid-distance",
            Medium {
                length: 0.,
                distance: 0.,
                ..m
            },
            Distance,
        ),
    ];
    let check = |name: &str, f: &Frame, medium: Medium, err: E| {
        let mut target = s::sentinel();
        assert_eq!(observed(&mut target, f, medium, worker), Err(err));
        s::unchanged(&target);
        s::record(&format!("desired-invalid-{name}"), worker, &target);
        println!(
            "R90_ABSORPTION role=desired case=invalid-{name} workers={worker} typed=exact atomic=exact"
        );
    };
    assert_eq!(cases.len(), 22);
    for (name, medium, error) in cases {
        check(name, &f, medium, error);
    }
    let mut absent = f.clone();
    let _ = absent.draws.pop();
    check(
        "absent-target-color",
        &absent,
        Medium {
            color: [f32::NAN, 0.5, 1.],
            ..m
        },
        Color,
    );
    let mut hidden = f.clone();
    hidden.draws.last_mut().unwrap().layer_mask = 0;
    check(
        "hidden-target-distance",
        &hidden,
        Medium { distance: 0., ..m },
        Distance,
    );
    let mut unsupported = f.clone();
    Arc::make_mut(&mut unsupported.draws.last_mut().unwrap().material).roughness = 0.5;
    check(
        "unsupported-material-length",
        &unsupported,
        Medium { length: -1., ..m },
        Length,
    );
    let mut invalid = f.clone();
    invalid.eye = Vec3::new(f32::NAN, 0., 0.);
    check("camera", &invalid, m, E::Frame(FrameError::InvalidCamera));
    check(
        "camera-precedence",
        &invalid,
        Medium {
            color: [-1., 0.5, 1.],
            ..m
        },
        E::Frame(FrameError::InvalidCamera),
    );
}

#[test]
fn r90_desired_screen_refraction_absorption_and_atomic_admission() {
    for worker in [1, 4] {
        s::run(actual, true, worker);
        let frame = s::valid_frame();
        let m = s::DEFAULT_MEDIUM;
        let mut expected = s::sentinel();
        assert_eq!(
            actual(&mut expected, &frame, m, worker),
            s::applied(s::SIZE)
        );
        for (name, w) in [("worker-clamp-low", 0), ("worker-clamp-high", usize::MAX)] {
            let mut target = s::sentinel();
            assert_eq!(actual(&mut target, &frame, m, w), s::applied(s::SIZE));
            s::exact(&target, &expected);
            s::record(&format!("desired-{name}"), worker, &target);
            println!("R90_ABSORPTION role=desired case={name} workers={worker} complete=exact");
        }
        invalid_options(worker);
    }
    println!(
        "R90_ABSORPTION_DESIRED_TERMINAL charts=23 changed=19 baked=22 reflection=2 stripes=9 fallbacks=17 reuse=4 clamps=2 denials=27 workers=2 raw_buffers=336"
    );
}
