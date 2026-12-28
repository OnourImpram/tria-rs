//! Actual ordinary transient descriptor, not a read of discarded depth.
use super::{Options, RenderTier, Renderer};
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, ToneMapMode};

#[test]
#[ignore = "requires native Full1 actual GPU; ordinary graph must not acquire depth export usage"]
fn r86_ordinary_depth_graph_has_no_export() {
    let mut r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: false,
        sample_count: 1,
        shadow_size: 0,
    }))
    .unwrap();
    assert_eq!(r.tier(), RenderTier::WebGpuFull);
    assert_eq!(r.sample_count(), 1);
    if std::env::var_os("TRIA_R86_GPU_DEPTH_EVIDENCE").is_some() {
        let a = r.adapter_info();
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    let mut f = Frame::new_with_camera(
        Mat4::IDENTITY,
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 9.).unwrap(),
        Vec3::ZERO,
    );
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R86 actual ordinary graph target"),
        size: wgpu::Extent3d {
            width: 64,
            height: 64,
            depth_or_array_layers: 1,
        },
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: r.format(),
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
        view_formats: &[],
    });
    let stats = r.render(&f, &t).unwrap();
    let _ = r.device().poll(wgpu::Maintain::Wait);
    r.check_errors().unwrap();
    assert_eq!(
        (
            stats.instances,
            stats.triangles,
            stats.color_draws,
            stats.shadow_draws
        ),
        (0, 0, 0, 0)
    );
    let pool = r.pool.as_ref().unwrap();
    let plan = &pool.plan;
    let texture = &pool.slot(plan.res_depth)._texture;
    assert_eq!(texture.format(), wgpu::TextureFormat::Depth32Float);
    assert_eq!(
        (texture.width(), texture.height(), texture.sample_count()),
        (64, 64, 1)
    );
    assert_eq!(texture.usage(), wgpu::TextureUsages::RENDER_ATTACHMENT);
    assert!(
        !plan.key.screen_refraction
            && plan.pass_ssao.is_none()
            && plan.pass_hiz.is_none()
            && plan.pass_velocity.is_none()
            && !plan.key.effects.read_depth()
    );
    // These are actual completed ordinary pool/plan values. The bound
    // ordinary source's keep_depth expression selects Discard when all false.
    // No read/copy of that discarded allocation is attempted or claimed.
    println!(
        "R86_ORDINARY_GRAPH actual_format={:?} actual_usage_bits={} actual_samples={} consumers=false source_selects_discard=true adapter={:?}",
        texture.format(),
        texture.usage().bits(),
        texture.sample_count(),
        r.adapter_info()
    );
}
