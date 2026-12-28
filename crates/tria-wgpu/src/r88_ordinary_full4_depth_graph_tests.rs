//! Actual ordinary Full4 transient policy, never sample or copy discarded depth.
use super::{Options, RenderTier, Renderer};
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, ToneMapMode};

#[test]
#[ignore = "requires native Full4 actual software GPU"]
fn r88_ordinary_full4_depth_graph_has_no_export() {
    let mut r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: false,
        sample_count: 4,
        shadow_size: 0,
    }))
    .unwrap();
    assert_eq!(r.tier(), RenderTier::WebGpuFull);
    assert_eq!(r.sample_count(), 4);
    if std::env::var_os("TRIA_R88_DEPTH_RESOLVE_EVIDENCE").is_some() {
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
    f.clear = [0., 1., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R88 ordinary Full4 graph target"),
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
    let s = r.render(&f, &t).unwrap();
    let _ = r.device().poll(wgpu::Maintain::Wait);
    r.check_errors().unwrap();
    assert_eq!(
        (s.instances, s.triangles, s.color_draws, s.shadow_draws),
        (0, 0, 0, 0)
    );
    let pool = r.pool.as_ref().unwrap();
    let plan = &pool.plan;
    let depth = &pool.slot(plan.res_depth)._texture;
    assert_eq!(depth.format(), wgpu::TextureFormat::Depth32Float);
    assert_eq!(
        (depth.width(), depth.height(), depth.sample_count()),
        (64, 64, 4)
    );
    assert_eq!(depth.usage(), wgpu::TextureUsages::RENDER_ATTACHMENT);
    assert!(
        !plan.key.depth_capture
            && plan.pass_depth_capture.is_none()
            && !plan.key.screen_refraction
            && plan.pass_ssao.is_none()
            && plan.pass_hiz.is_none()
            && plan.pass_velocity.is_none()
            && !plan.key.effects.read_depth()
    );
    println!(
        "R88_ORDINARY_GRAPH mode=full4 format={:?} usage={} samples=4 consumers=false no_export=true adapter={:?}",
        depth.format(),
        depth.usage().bits(),
        r.adapter_info()
    );
}
