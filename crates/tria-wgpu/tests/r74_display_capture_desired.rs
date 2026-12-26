//! Desired real native capture -> static unlit display sampling. Only final
//! observation targets are mapped; no source pixels or portable upload.
#![cfg(not(target_arch = "wasm32"))]
#[path = "r74_display_capture_support/mod.rs"]
mod support;
use std::sync::Arc;
use support::*;
use tria_render::Material;
use tria_wgpu::{
    GpuDisplayCapture, GpuDisplayCaptureError, GpuDisplayMap, GpuError, Renderer, wgpu,
};

fn binding(draw_index: usize, capture: &GpuDisplayCapture) -> GpuDisplayMap<'_> {
    GpuDisplayMap {
        draw_index,
        capture,
    }
}

fn denied<T>(result: Result<T, GpuError>, expected: GpuDisplayCaptureError) {
    match result {
        Err(GpuError::DisplayCapture(e)) => assert_eq!(e, expected),
        Err(e) => panic!("wrong typed display-capture rejection: {e:?}"),
        Ok(_) => panic!("unexpected accepted display capture request"),
    }
}

fn monitor(
    gpu: &mut Renderer,
    f: &tria_render::Frame,
    t: &wgpu::Texture,
    maps: &[GpuDisplayMap<'_>],
    name: &str,
    a: Option<Chart>,
    b: Option<Chart>,
) {
    let stats = gpu.render_with_display_maps(f, t, maps).unwrap();
    assert_eq!(stats.texture_uploads, 0);
    observe(
        name,
        WIDTH,
        HEIGHT,
        &read_target(gpu, t),
        &monitor_literal(a, b),
    );
}

#[test]
#[ignore = "requires genuine native Vulkan Full1, Full4 and forced Tier1 fallback adapters"]
fn r74_display_capture_direct_monitor_and_atomic_rejections() {
    let mut gpu = renderer(
        "desired-full1",
        1,
        false,
        wgpu::TextureFormat::Rgba8UnormSrgb,
    );
    let a = gpu
        .capture_display(&source_frame(Chart::A), SOURCE, SOURCE)
        .unwrap();
    let b = gpu
        .capture_display(&source_frame(Chart::B), SOURCE, SOURCE)
        .unwrap();
    let f = monitor_frame(None, None);
    assert!(
        f.draws
            .windows(2)
            .all(|w| Arc::ptr_eq(&w[0].material, &w[1].material))
    );
    let t = target(&gpu, WIDTH, HEIGHT);
    let maps = [binding(3, &b), binding(1, &a)];
    monitor(
        &mut gpu,
        &f,
        &t,
        &maps,
        "direct-cold",
        Some(Chart::A),
        Some(Chart::B),
    );
    monitor(
        &mut gpu,
        &f,
        &t,
        &[binding(1, &a), binding(3, &b)],
        "direct-warm",
        Some(Chart::A),
        Some(Chart::B),
    );
    monitor(
        &mut gpu,
        &f,
        &t,
        &[binding(1, &b), binding(3, &a)],
        "direct-swapped",
        Some(Chart::B),
        Some(Chart::A),
    );
    gpu.clear_cache();
    monitor(
        &mut gpu,
        &f,
        &t,
        &maps,
        "direct-after-clear",
        Some(Chart::A),
        Some(Chart::B),
    );
    let resize = target(&gpu, 24, 24);
    ordinary(&mut gpu, &sentinel_frame(), &resize);
    observe(
        "ordinary-resize",
        24,
        24,
        &read_target(&gpu, &resize),
        &solid(24, 24, SENTINEL),
    );
    monitor(
        &mut gpu,
        &f,
        &t,
        &maps,
        "direct-after-resize",
        Some(Chart::A),
        Some(Chart::B),
    );
    monitor(&mut gpu, &f, &t, &[], "direct-empty", None, None);

    let mut foreign_gpu = renderer(
        "foreign-full1",
        1,
        false,
        wgpu::TextureFormat::Rgba8UnormSrgb,
    );
    let foreign = foreign_gpu
        .capture_display(&source_frame(Chart::A), SOURCE, SOURCE)
        .unwrap();
    let mut mapped = f.clone();
    mapped.draws[1].material = Arc::new(Material {
        unlit: true,
        double_sided: true,
        texture: Some(copied_texture(source_literal(Chart::A))),
        ..Default::default()
    });
    let mut selected = f.clone();
    selected.draws[1].selected = true;
    let mut effects = f.clone();
    effects.post_process.exposure = 2.;
    let sentinel = solid(WIDTH, HEIGHT, SENTINEL);

    ordinary(&mut gpu, &sentinel_frame(), &t);
    observe(
        "sentinel-before",
        WIDTH,
        HEIGHT,
        &read_target(&gpu, &t),
        &sentinel,
    );
    for (name, frame, maps, error) in [
        (
            "reject-duplicate",
            &f,
            [binding(1, &a), binding(1, &b)],
            GpuDisplayCaptureError::DuplicateDraw(1),
        ),
        (
            "reject-index",
            &f,
            [binding(1, &a), binding(99, &b)],
            GpuDisplayCaptureError::InvalidDraw(99),
        ),
        (
            "reject-hidden",
            &f,
            [binding(1, &a), binding(0, &b)],
            GpuDisplayCaptureError::InvalidDraw(0),
        ),
        (
            "reject-authored-map",
            &mapped,
            [binding(3, &b), binding(1, &a)],
            GpuDisplayCaptureError::UnsupportedDraw(1),
        ),
        (
            "reject-selected",
            &selected,
            [binding(3, &b), binding(1, &a)],
            GpuDisplayCaptureError::UnsupportedDraw(1),
        ),
        (
            "reject-frame",
            &effects,
            [binding(1, &a), binding(3, &b)],
            GpuDisplayCaptureError::UnsupportedFrame,
        ),
        (
            "reject-owner",
            &f,
            [binding(1, &a), binding(3, &foreign)],
            GpuDisplayCaptureError::ForeignCapture(3),
        ),
    ] {
        denied(gpu.render_with_display_maps(frame, &t, &maps), error);
        observe(name, WIDTH, HEIGHT, &read_target(&gpu, &t), &sentinel);
    }
    assert!(matches!(
        gpu.capture_display(&source_frame(Chart::A), 0, SOURCE),
        Err(GpuError::Size { width: 0, .. })
    ));
    assert!(matches!(
        gpu.capture_display(&source_frame(Chart::A), u32::MAX, SOURCE),
        Err(GpuError::Size {
            width: u32::MAX,
            ..
        })
    ));
    let mut unsupported = source_frame(Chart::A);
    unsupported.post_process.taa_enabled = true;
    denied(
        gpu.capture_display(&unsupported, SOURCE, SOURCE),
        GpuDisplayCaptureError::UnsupportedFrame,
    );
    println!("R74_CAPTURE_SOURCE_REJECTIONS zero=true excessive=true effects=true");
    monitor(
        &mut gpu,
        &f,
        &t,
        &maps,
        "direct-after-rejections",
        Some(Chart::A),
        Some(Chart::B),
    );

    for (scope, samples, tier1, format) in [
        ("full4", 4, false, wgpu::TextureFormat::Rgba8UnormSrgb),
        ("tier1", 1, true, wgpu::TextureFormat::Rgba8UnormSrgb),
        ("plain-unorm", 1, false, wgpu::TextureFormat::Rgba8Unorm),
    ] {
        let mut other = renderer(scope, samples, tier1, format);
        let other_target = target(&other, SOURCE, SOURCE);
        ordinary(&mut other, &sentinel_frame(), &other_target);
        observe(
            &format!("mode-{scope}-ordinary"),
            SOURCE,
            SOURCE,
            &read_target(&other, &other_target),
            &solid(SOURCE, SOURCE, SENTINEL),
        );
        denied(
            other.capture_display(&source_frame(Chart::A), SOURCE, SOURCE),
            GpuDisplayCaptureError::UnsupportedProfile,
        );
        println!("R74_CAPTURE_DENIED_MODE scope={scope} typed=true");
    }
    println!(
        "R74_CAPTURE_DESIRED direct_texture_uploads=0 retained=true atomic=7 invalid_sources=3 unsupported_modes=3 complete=19"
    );
}
