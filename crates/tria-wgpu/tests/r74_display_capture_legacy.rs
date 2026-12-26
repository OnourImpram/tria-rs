//! Real old healthy workaround: render, map, and upload a portable texture.
//! No claim this existing route is broken.
#![cfg(not(target_arch = "wasm32"))]
#[path = "r74_display_capture_support/mod.rs"]
mod support;
use support::*;
use tria_wgpu::wgpu;

#[test]
#[ignore = "requires genuine native Vulkan Full1 fallback adapter"]
fn r74_display_capture_legacy_host_copy() {
    let mut gpu = renderer(
        "legacy-full1",
        1,
        false,
        wgpu::TextureFormat::Rgba8UnormSrgb,
    );
    let a = gpu
        .render_to_rgba(&source_frame(Chart::A), SOURCE, SOURCE)
        .unwrap();
    let b = gpu
        .render_to_rgba(&source_frame(Chart::B), SOURCE, SOURCE)
        .unwrap();
    observe(
        "legacy-source-a",
        SOURCE,
        SOURCE,
        &a.rgba,
        &source_literal(Chart::A),
    );
    observe(
        "legacy-source-b",
        SOURCE,
        SOURCE,
        &b.rgba,
        &source_literal(Chart::B),
    );
    let f = monitor_frame(Some(copied_texture(a.rgba)), Some(copied_texture(b.rgba)));
    let t = target(&gpu, WIDTH, HEIGHT);
    let stats = ordinary(&mut gpu, &f, &t);
    assert_eq!(stats.texture_uploads, 2);
    observe(
        "legacy-monitor",
        WIDTH,
        HEIGHT,
        &read_target(&gpu, &t),
        &monitor_literal(Some(Chart::A), Some(Chart::B)),
    );
    let f = monitor_frame(None, None);
    ordinary(&mut gpu, &f, &t);
    observe(
        "legacy-unbound",
        WIDTH,
        HEIGHT,
        &read_target(&gpu, &t),
        &solid(WIDTH, HEIGHT, WHITE),
    );
    ordinary(&mut gpu, &sentinel_frame(), &t);
    observe(
        "legacy-sentinel",
        WIDTH,
        HEIGHT,
        &read_target(&gpu, &t),
        &solid(WIDTH, HEIGHT, SENTINEL),
    );
    println!("R74_CAPTURE_LEGACY host_copy=true texture_uploads=2 complete=5");
}
