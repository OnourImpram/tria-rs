//! Additive CPU viewport replacement and atomic bounds, with full literal attachments.
mod r75_render_viewport_support;
use r75_render_viewport_support as s;
use std::sync::Arc;
use tria_math::Mat4;
use tria_render::{Frame, FrameError, Material, SoftwareFramebuffer};

fn render(
    target: &mut SoftwareFramebuffer,
    frame: &Frame,
    origin: [u32; 2],
    size: [u32; 2],
    workers: usize,
) -> Result<(), FrameError> {
    target.render_viewport(frame, origin, size, workers)
}

fn atlas_literal(history: &[s::Panel], x: u32, y: u32) -> ([u8; 4], u32) {
    // Find the last independently authored rectangle containing this global
    // pixel. No slice-copy oracle, no dependence on earlier raster output.
    for panel in history.iter().rev() {
        let [l, t] = panel.origin;
        let [w, h] = panel.size;
        if (l..l + w).contains(&x) && (t..t + h).contains(&y) {
            return s::literal(panel.chart, panel.size, x - l, y - t);
        }
    }
    s::SENTINEL
}

fn verify(
    target: &SoftwareFramebuffer,
    history: &[s::Panel],
    name: &str,
    worker: &str,
    reason: &str,
) {
    assert_eq!([target.width(), target.height()], s::ATLAS);
    s::check(target, |x, y| atlas_literal(history, x, y));
    s::record(&format!("desired-{name}-w{worker}"), target);
    println!(
        "R75_VIEWPORT_DESIRED case={name} workers={worker} width=24 height=18 rgba=exact depth_bits=exact result={reason}"
    );
}

#[test]
fn r75_desired_render_viewport_and_atomic_rejections() {
    // Exact top-left atlas, mixed destination depth including NaN payloads.
    // The replacement must not use destination depth to occlude a new view.
    let invalid = [
        ("width-zero", [0, 0], [0, 1]),
        ("height-zero", [0, 0], [1, 0]),
        ("start-right", [24, 0], [1, 1]),
        ("start-bottom", [0, 18], [1, 1]),
        ("right-over", [23, 0], [2, 1]),
        ("bottom-over", [0, 17], [1, 2]),
        ("x-overflow", [u32::MAX - 1, 0], [4, 1]),
        ("y-overflow", [0, u32::MAX - 1], [1, 4]),
        ("extent-max", [0, 0], [u32::MAX, u32::MAX]),
        ("origin-max", [u32::MAX, u32::MAX], [1, 1]),
    ];
    for workers in [1, 4] {
        let worker = workers.to_string();
        let mut target = s::sentinel(s::ATLAS);
        let mut history = Vec::new();
        verify(&target, &history, "initial", &worker, "sentinel");
        for panel in &s::PANELS[..6] {
            let frame = s::frame(panel.chart);
            render(&mut target, &frame, panel.origin, panel.size, workers).unwrap();
            history.push(*panel);
            verify(&target, &history, panel.name, &worker, "replaced");
        }
        let frame = s::frame(s::Chart::A);
        for (name, origin, size) in invalid {
            let err = render(&mut target, &frame, origin, size, workers).unwrap_err();
            assert_eq!(err, FrameError::Size);
            verify(&target, &history, name, &worker, "invalid_size");
        }
        // Valid rectangles with genuinely invalid ordinary frame inputs.
        // No earlier panel bytes or untouched NaN depth payload may change.
        let mut bad_clear = s::frame(s::Chart::A);
        bad_clear.clear[0] = f32::NAN;
        let mut bad_camera = s::frame(s::Chart::A);
        bad_camera.view_projection = Mat4::from_cols([0.; 16]);
        let mut bad_material = s::frame(s::Chart::A);
        bad_material.draws.last_mut().unwrap().material = Arc::new(Material {
            roughness: 2.,
            ..Default::default()
        });
        for (name, bad, reason) in [
            ("bad-clear", bad_clear, "invalid_lighting"),
            ("bad-camera", bad_camera, "invalid_camera"),
            ("bad-material", bad_material, "invalid_material"),
        ] {
            let err = render(&mut target, &bad, [2, 3], [8, 6], workers).unwrap_err();
            assert_eq!(err.code(), reason);
            verify(&target, &history, name, &worker, reason);
        }

        let panel = s::PANELS[6];
        render(
            &mut target,
            &s::frame(panel.chart),
            panel.origin,
            panel.size,
            workers,
        )
        .unwrap();
        history.push(panel);
        verify(&target, &history, panel.name, &worker, "replaced");
        let mut ordinary = s::sentinel(s::ATLAS);
        ordinary
            .render_with_workers(&s::frame(panel.chart), workers)
            .unwrap();
        assert_eq!(ordinary.rgba8(), target.rgba8());
        assert!(
            ordinary
                .depth()
                .iter()
                .zip(target.depth())
                .all(|(a, b)| a.to_bits() == b.to_bits())
        );
        println!(
            "R75_VIEWPORT_FULL workers={worker} ordinary_rgba=exact ordinary_depth_bits=exact"
        );
    }

    // The new explicit API must bound its worker scheduling before ordinary
    // arithmetic (not pass usize::MAX to a workers * 4 expression).
    let panel = s::PANELS[0];
    for (name, workers) in [("zero", 0), ("max", usize::MAX)] {
        let mut target = s::sentinel(s::ATLAS);
        render(
            &mut target,
            &s::frame(panel.chart),
            panel.origin,
            panel.size,
            workers,
        )
        .unwrap();
        verify(&target, &[panel], "worker-bound", name, "replaced");
    }
}
