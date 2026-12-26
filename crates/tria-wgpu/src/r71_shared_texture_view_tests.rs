//! Real descriptor identity for decoded ordinary single-level sampling views.
//! Exact same immutable backing, distinct outer Arc and sampler policies. No hardware VRAM claim.
use super::*;
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CpuBakedLightmapUv, Draw, Material, NodeShadows, Sun, Texture,
    TextureFilter, TextureTransform, ToneMapMode,
};

const SIZE: u32 = 96;
const SIDE: u32 = 64;

fn base() -> Texture {
    let mut bytes = Vec::with_capacity((SIDE * SIDE * 4) as usize);
    for y in 0..SIDE {
        for x in 0..SIDE {
            let pixel = match (x < SIDE / 2, y < SIDE / 2) {
                (true, true) => [128, 0, 0, 255],
                (false, true) => [0, 192, 0, 255],
                (true, false) => [0, 0, 255, 255],
                (false, false) => [255, 255, 0, 255],
            };
            bytes.extend(pixel);
        }
    }
    Texture::new(SIDE, SIDE, bytes)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
}
fn a(t: Texture) -> Arc<Texture> {
    Arc::new(
        t.with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::Repeat, AddressMode::Repeat),
    )
}
fn b(t: Texture) -> Arc<Texture> {
    Arc::new(
        t.with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::Repeat),
    )
}
fn c(t: Texture) -> Arc<Texture> {
    Arc::new(
        t.with_filter(TextureFilter::Linear)
            .with_linear_level_zero(true)
            .with_address_modes(AddressMode::Repeat, AddressMode::Repeat),
    )
}
fn srgb(t: Texture) -> Arc<Texture> {
    Arc::new(t.with_color_space(ColorSpace::Srgb))
}
fn mips(t: Texture) -> Arc<Texture> {
    Arc::new(
        t.with_filter(TextureFilter::Linear)
            .with_address_modes(AddressMode::Repeat, AddressMode::Repeat),
    )
}
fn key(tex: &Arc<Texture>) -> usize {
    Arc::as_ptr(tex) as usize
}
fn same_backing(a: &Arc<Texture>, b: &Arc<Texture>) {
    assert!(!Arc::ptr_eq(a, b));
    assert_eq!(
        (a.width(), a.height(), a.rgba().len(), a.mip_levels()),
        (SIDE, SIDE, (SIDE * SIDE * 4) as usize, 1)
    );
    assert_eq!(
        (b.width(), b.height(), b.rgba().len(), b.mip_levels()),
        (a.width(), a.height(), a.rgba().len(), a.mip_levels())
    );
    assert_eq!(a.rgba().as_ptr(), b.rgba().as_ptr());
    assert_eq!(a.rgba(), b.rgba());
    assert!(a.compressed_data().is_none() && b.compressed_data().is_none());
}
fn frame() -> Frame {
    // Constant, exactly dyadic UV: repeat nearest selects the left midtone,
    // clamped nearest the right midtone, explicit linear blends 3/4 and 1/4.
    let uv = [1.0 + 31.75 / 64.0, 15.5 / 64.0];
    let vertices = [[-0.25, -0.25], [0.25, -0.25], [0.25, 0.25], [-0.25, 0.25]]
        .into_iter()
        .map(|[x, y]| Vertex {
            position: Vec3::new(x, y, 0.5),
            normal: Vec3::Z,
            uv,
        })
        .collect();
    let mesh = Arc::new(MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap());
    let material = Arc::new(Material {
        base_color: [1.; 4],
        unlit: true,
        double_sided: true,
        ..Default::default()
    });
    let mut scene = tria_scene::Scene::new();
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.sun = Sun {
        direction: Vec3::Z,
        color: [0.; 3],
    };
    f.lights.sun = Some(f.sun);
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    for (x, y) in [(-0.5, 0.5), (0.5, 0.5), (-0.5, -0.5), (0.5, -0.5)] {
        f.draws.push(
            Draw::new(
                scene
                    .add_root(tria_scene::Node::new("R71 decoded texture sampling view"))
                    .unwrap(),
                Arc::clone(&mesh),
                Arc::clone(&material),
                Mat4::from_translation(Vec3::new(x, y, 0.)),
            )
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
        );
    }
    f.validate().unwrap();
    f
}
fn mapped(f: &Frame, s: [&Arc<Texture>; 4]) -> Frame {
    let mut out = f.clone();
    for (draw, tex) in out.draws.iter_mut().zip(s) {
        Arc::make_mut(&mut draw.material).texture = Some(Arc::clone(tex));
    }
    out.validate().unwrap();
    out
}
fn handle(gpu: &Renderer, t: &Arc<Texture>) -> wgpu::Texture {
    gpu.cache.r68_test_texture(key(t)).unwrap().clone()
}
fn inventory(gpu: &Renderer, sources: &[&Arc<Texture>]) -> (usize, usize, usize) {
    let mut handles = Vec::new();
    let mut ones = 0;
    let mut full = 0;
    for t in sources {
        let h = handle(gpu, t);
        assert_eq!((h.width(), h.height(), h.sample_count()), (SIDE, SIDE, 1));
        assert_eq!(
            h.format(),
            if t.color_space() == ColorSpace::Srgb {
                wgpu::TextureFormat::Rgba8UnormSrgb
            } else {
                wgpu::TextureFormat::Rgba8Unorm
            }
        );
        match h.mip_level_count() {
            1 => ones += 1,
            7 => full += 1,
            n => panic!("unexpected actual mip descriptor {n}"),
        }
        if !handles.contains(&h) {
            handles.push(h);
        }
    }
    (handles.len(), ones, full)
}
fn row(
    mode: &str,
    role: &str,
    gpu: &Renderer,
    image: &crate::RenderedImage,
    sources: &[&Arc<Texture>],
) -> usize {
    assert_eq!((image.width, image.height), (SIZE, SIZE));
    assert_eq!(&image.rgba[..4], &[0; 4]);
    assert_eq!(image.stats.shadow_draws, 0);
    assert_eq!(image.stats.triangles, image.stats.instances as u64 * 2);
    assert_eq!(image.stats.resident_textures, sources.len());
    let (unique, one, full) = inventory(gpu, sources);
    if let Some(root) = std::env::var_os("TRIA_R71_SHARED_VIEW_EVIDENCE") {
        let p = PathBuf::from(root).join(format!("{mode}-{role}.rgba"));
        assert!(!p.exists());
        std::fs::write(p, &image.rgba).unwrap();
    }
    println!(
        "R71_SHARED_VIEW_ROW mode={mode} role={role} mesh={} uploads={} resident={} unique={unique} mip1={one} mip7={full} instances={} draws={}",
        image.stats.mesh_uploads,
        image.stats.texture_uploads,
        image.stats.resident_textures,
        image.stats.instances,
        image.stats.color_draws
    );
    unique
}
fn pixel(image: &crate::RenderedImage, x: usize, y: usize) -> [u8; 4] {
    let i = (y * SIZE as usize + x) * 4;
    image.rgba[i..i + 4].try_into().unwrap()
}
fn ordinary_lit(f: &Frame, tex: &Arc<Texture>) -> Frame {
    let mut r = f.clone();
    let m = Arc::make_mut(&mut r.draws[0].material);
    m.emissive = [0.5; 3];
    m.emissive_texture = Some(Arc::clone(tex));
    r.validate().unwrap();
    r
}
fn baked_binding(tex: &Arc<Texture>) -> GpuBakedLightmap<'_> {
    GpuBakedLightmap {
        draw_index: 0,
        source: tex,
        uv: CpuBakedLightmapUv::Primary,
        transform: TextureTransform::default(),
        intensity: std::f32::consts::PI * 0.5,
    }
}

#[test]
#[ignore = "requires actual native software Vulkan"]
fn r71_shared_decoded_level_zero_texture_views() {
    let mut old_red = 0;
    for (mode, tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: tier1,
            sample_count: samples,
            shadow_size: 0,
        }))
        .unwrap();
        let ad = gpu.adapter_info();
        assert_eq!(
            (gpu.tier(), gpu.sample_count(), gpu.hdr_format()),
            (tier, samples, wgpu::TextureFormat::Rgba16Float)
        );
        assert_eq!(
            (ad.backend, ad.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(ad.name.to_lowercase().contains("llvmpipe"));
        println!("R71_SHARED_VIEW_ADAPTER mode={mode} tier={tier:?} samples={samples} {ad:?}");
        let f = frame();
        // Independently allocated byte-equal references for each view, never eligible for pointer reuse.
        let ar = a(base());
        let br = b(base());
        let cr = c(base());
        let sr = srgb(c(base()).as_ref().clone());
        let mr = mips(base());
        assert_ne!(ar.rgba().as_ptr(), br.rgba().as_ptr());
        assert_ne!(ar.rgba().as_ptr(), cr.rgba().as_ptr());
        let plain = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap();
        row(mode, "plain-reference", &gpu, &plain, &[]);
        let reference = gpu
            .render_to_rgba(&mapped(&f, [&ar, &br, &cr, &ar]), SIZE, SIZE)
            .unwrap();
        assert_eq!(
            row(mode, "reference", &gpu, &reference, &[&ar, &br, &cr]),
            3
        );
        assert_eq!(reference.stats.texture_uploads, 3);
        let p = pixel(&reference, 24, 24);
        let q = pixel(&reference, 72, 24);
        let r = pixel(&reference, 24, 72);
        assert!(p[0] > 0 && p[1] == 0 && p[2] == 0 && p[3] == 255);
        assert!(q[0] == 0 && q[1] > 0 && q[2] == 0 && q[3] == 255);
        assert!(r[0] > r[1] && r[1] > 0 && r[2] == 0 && r[3] == 255);
        assert_eq!(pixel(&reference, 72, 72), p);
        let sr_ref = gpu
            .render_to_rgba(&mapped(&f, [&ar, &br, &cr, &sr]), SIZE, SIZE)
            .unwrap();
        row(mode, "srgb-reference", &gpu, &sr_ref, &[&ar, &br, &cr, &sr]);
        assert_ne!(pixel(&sr_ref, 72, 72), pixel(&reference, 24, 72));
        let mip_ref = gpu
            .render_to_rgba(&mapped(&f, [&ar, &br, &cr, &mr]), SIZE, SIZE)
            .unwrap();
        row(
            mode,
            "mip-reference",
            &gpu,
            &mip_ref,
            &[&ar, &br, &cr, &sr, &mr],
        );
        assert_eq!(handle(&gpu, &mr).mip_level_count(), 7);
        let drop_ref = gpu
            .render_to_rgba(&mapped(&f, [&br, &cr, &ar, &br]), SIZE, SIZE)
            .unwrap();
        row(
            mode,
            "retired-representative-reference",
            &gpu,
            &drop_ref,
            &[&ar, &br, &cr, &sr, &mr],
        );
        gpu.clear_cache();
        // Three divergent sampling views, exact shared live decoded backing, distinct outer identities.
        let av = a(base());
        let bv = b(av.as_ref().clone());
        let cv = c(av.as_ref().clone());
        same_backing(&av, &bv);
        same_backing(&av, &cv);
        assert_eq!(
            (av.color_space(), bv.color_space(), cv.color_space()),
            (ColorSpace::Linear, ColorSpace::Linear, ColorSpace::Linear)
        );
        assert!(
            av.filter() == TextureFilter::Nearest
                && bv.filter() == TextureFilter::Nearest
                && cv.filter() == TextureFilter::Linear
                && cv.linear_level_zero()
        );
        assert_ne!(av.address_modes(), bv.address_modes());
        let cold = gpu
            .render_to_rgba(&mapped(&f, [&av, &bv, &cv, &av]), SIZE, SIZE)
            .unwrap();
        let n = row(mode, "shared-cold", &gpu, &cold, &[&av, &bv, &cv]);
        assert!(n == 1 || n == 3);
        assert_eq!(cold.stats.texture_uploads, n as u32);
        assert_eq!(cold.rgba, reference.rgba);
        let legacy = n == 3;
        old_red += usize::from(legacy);
        let ah = handle(&gpu, &av);
        let bh = handle(&gpu, &bv);
        let ch = handle(&gpu, &cv);
        assert_eq!(ah == bh, !legacy);
        assert_eq!(bh == ch, !legacy);
        let warm = gpu
            .render_to_rgba(&mapped(&f, [&av, &bv, &cv, &av]), SIZE, SIZE)
            .unwrap();
        assert_eq!(row(mode, "shared-warm", &gpu, &warm, &[&av, &bv, &cv]), n);
        assert_eq!(warm.stats.texture_uploads, 0);
        assert_eq!(warm.rgba, reference.rgba);
        assert_eq!(
            (handle(&gpu, &av), handle(&gpu, &bv), handle(&gpu, &cv)),
            (ah.clone(), bh.clone(), ch.clone())
        );
        let separate = a(base());
        assert_eq!(separate.rgba(), av.rgba());
        assert_ne!(separate.rgba().as_ptr(), av.rgba().as_ptr());
        let distinct = gpu
            .render_to_rgba(&mapped(&f, [&av, &bv, &cv, &separate]), SIZE, SIZE)
            .unwrap();
        assert_eq!(
            row(
                mode,
                "separate-allocation",
                &gpu,
                &distinct,
                &[&av, &bv, &cv, &separate]
            ),
            n + 1
        );
        assert_eq!(distinct.stats.texture_uploads, 1);
        assert_eq!(distinct.rgba, reference.rgba);
        assert_ne!(handle(&gpu, &separate), ah);
        let s = srgb(cv.as_ref().clone());
        same_backing(&cv, &s);
        assert_ne!(cv.color_space(), s.color_space());
        let mixed_s = gpu
            .render_to_rgba(&mapped(&f, [&av, &bv, &cv, &s]), SIZE, SIZE)
            .unwrap();
        assert_eq!(
            row(
                mode,
                "srgb-separate",
                &gpu,
                &mixed_s,
                &[&av, &bv, &cv, &separate, &s]
            ),
            n + 2
        );
        assert_eq!(mixed_s.stats.texture_uploads, 1);
        assert_eq!(mixed_s.rgba, sr_ref.rgba);
        assert_ne!(handle(&gpu, &s), ch);
        let m = mips(cv.as_ref().clone());
        same_backing(&cv, &m);
        assert!(!m.linear_level_zero());
        let mixed_m = gpu
            .render_to_rgba(&mapped(&f, [&av, &bv, &cv, &m]), SIZE, SIZE)
            .unwrap();
        assert_eq!(
            row(
                mode,
                "mip-policy-separate",
                &gpu,
                &mixed_m,
                &[&av, &bv, &cv, &separate, &s, &m]
            ),
            n + 3
        );
        assert_eq!(mixed_m.stats.texture_uploads, 1);
        assert_eq!(mixed_m.rgba, mip_ref.rgba);
        assert_eq!(handle(&gpu, &m).mip_level_count(), 7);
        assert_ne!(handle(&gpu, &m), ch);
        // Retire the first outer source, keep its backing live through twins,
        // and create another different outer Arc while the former Weak still exists.
        let old_key = key(&av);
        let old_weak = Arc::downgrade(&av);
        let copy_key = key(&separate);
        let s_key = key(&s);
        let m_key = key(&m);
        let next = a(bv.as_ref().clone());
        same_backing(&bv, &next);
        assert_ne!(key(&next), old_key);
        drop(av);
        drop(separate);
        drop(s);
        drop(m);
        assert!(old_weak.upgrade().is_none());
        let after = gpu
            .render_to_rgba(&mapped(&f, [&bv, &cv, &next, &bv]), SIZE, SIZE)
            .unwrap();
        assert_eq!(
            row(
                mode,
                "after-representative-drop",
                &gpu,
                &after,
                &[&bv, &cv, &next]
            ),
            n
        );
        assert_eq!(after.stats.texture_uploads, u32::from(legacy));
        assert_eq!(after.rgba, drop_ref.rgba);
        assert_eq!(handle(&gpu, &bv), bh);
        assert_eq!(handle(&gpu, &cv), ch);
        assert_eq!(handle(&gpu, &next) == bh, !legacy);
        for k in [old_key, copy_key, s_key, m_key] {
            assert!(gpu.cache.r68_test_texture(k).is_none());
            assert!(!gpu.cache.r68_test_has_material_group(&[k, 0, 0, 0, 0]));
        }
        old_red += usize::from(legacy);
        gpu.clear_cache();
        let again = gpu
            .render_to_rgba(&mapped(&f, [&bv, &cv, &next, &bv]), SIZE, SIZE)
            .unwrap();
        assert_eq!(
            row(mode, "after-clear", &gpu, &again, &[&bv, &cv, &next]),
            n
        );
        assert_eq!(again.stats.texture_uploads, n as u32);
        assert_eq!(again.rgba, drop_ref.rgba);
        old_red += usize::from(legacy);
        let retired_keys = [key(&bv), key(&cv), key(&next)];
        drop(bv);
        drop(cv);
        drop(next);
        drop(ah);
        drop(bh);
        drop(ch);
        let retired = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap();
        row(mode, "all-views-retired", &gpu, &retired, &[]);
        assert_eq!(retired.rgba, plain.rgba);
        for k in retired_keys {
            assert!(gpu.cache.r68_test_texture(k).is_none());
            assert!(!gpu.cache.r68_test_has_material_group(&[k, 0, 0, 0, 0]));
        }
        // R70 boundary: an ordinary nearest view shares the decoded backing
        // with an auto-mip source first used by the explicit baked LOD0 path.
        // Do not alias the baked-only allocation or disturb later promotion.
        gpu.clear_cache();
        let mut lit = f.clone();
        lit.draws.truncate(1);
        Arc::make_mut(&mut lit.draws[0].material).unlit = false;
        lit.validate().unwrap();
        let lr = c(base());
        let im = mips(base());
        let dark = gpu.render_to_rgba(&lit, SIZE, SIZE).unwrap();
        row(mode, "baked-dark-reference", &gpu, &dark, &[]);
        let lod = gpu
            .render_to_rgba(&ordinary_lit(&lit, &lr), SIZE, SIZE)
            .unwrap();
        row(mode, "baked-lod-reference", &gpu, &lod, &[&lr]);
        assert_ne!(dark.rgba, lod.rgba);
        let implicit = gpu
            .render_to_rgba(&ordinary_lit(&lit, &im), SIZE, SIZE)
            .unwrap();
        row(
            mode,
            "baked-implicit-reference",
            &gpu,
            &implicit,
            &[&lr, &im],
        );
        gpu.clear_cache();
        let ordinary = a(base());
        let bake = mips(ordinary.as_ref().clone());
        same_backing(&ordinary, &bake);
        assert!(!bake.linear_level_zero() && bake.filter() == TextureFilter::Linear);
        let bg = gpu
            .render_to_rgba(
                &mapped(&f, [&ordinary, &ordinary, &ordinary, &ordinary]),
                SIZE,
                SIZE,
            )
            .unwrap();
        row(mode, "baked-ordinary-view", &gpu, &bg, &[&ordinary]);
        let oh = handle(&gpu, &ordinary);
        let (active, status) = gpu
            .render_to_rgba_with_baked_lightmaps(&lit, SIZE, SIZE, &[baked_binding(&bake)])
            .unwrap();
        let expected_status = if tier1 {
            GpuBakedLightmapStatus::LegacyFallback(crate::GpuBakedLightmapFallback::UnsupportedTier)
        } else {
            GpuBakedLightmapStatus::Applied
        };
        assert_eq!(status, expected_status);
        assert_eq!(&active.rgba, if tier1 { &dark.rgba } else { &lod.rgba });
        let baked_handles = if tier1 {
            vec![&ordinary]
        } else {
            vec![&ordinary, &bake]
        };
        row(mode, "baked-active", &gpu, &active, &baked_handles);
        assert_eq!(active.stats.texture_uploads, u32::from(!tier1));
        let before = gpu.cache.r68_test_texture(key(&bake)).cloned();
        if let Some(h) = &before {
            assert_eq!(h.mip_level_count(), 1);
            assert_ne!(h, &oh);
        }
        let promoted = gpu
            .render_to_rgba(&ordinary_lit(&lit, &bake), SIZE, SIZE)
            .unwrap();
        row(mode, "baked-promoted", &gpu, &promoted, &[&ordinary, &bake]);
        assert_eq!(promoted.rgba, implicit.rgba);
        assert_eq!(promoted.stats.texture_uploads, 1);
        let ph = handle(&gpu, &bake);
        assert_eq!(ph.mip_level_count(), 7);
        assert_ne!(ph, oh);
        assert!(before.as_ref().is_none_or(|h| h != &ph));
        assert_eq!(handle(&gpu, &ordinary), oh);
        let (reused, same) = gpu
            .render_to_rgba_with_baked_lightmaps(&lit, SIZE, SIZE, &[baked_binding(&bake)])
            .unwrap();
        row(
            mode,
            "baked-after-ordinary",
            &gpu,
            &reused,
            &[&ordinary, &bake],
        );
        assert_eq!(same, expected_status);
        assert_eq!(&reused.rgba, if tier1 { &dark.rgba } else { &lod.rgba });
        assert_eq!(reused.stats.texture_uploads, 0);
        assert_eq!(handle(&gpu, &bake), ph);
        assert_eq!(handle(&gpu, &ordinary), oh);
        let bg_warm = gpu
            .render_to_rgba(
                &mapped(&f, [&ordinary, &ordinary, &ordinary, &ordinary]),
                SIZE,
                SIZE,
            )
            .unwrap();
        row(
            mode,
            "baked-ordinary-warm",
            &gpu,
            &bg_warm,
            &[&ordinary, &bake],
        );
        assert_eq!(bg_warm.rgba, bg.rgba);
        assert_eq!(bg_warm.stats.texture_uploads, 0);
        drop(baked_handles);
        drop(ordinary);
        drop(bake);
        drop(oh);
        drop(ph);
        drop(before);
        let end = gpu.render_to_rgba(&lit, SIZE, SIZE).unwrap();
        row(mode, "baked-retired", &gpu, &end, &[]);
        assert_eq!(end.rgba, dark.rgba);
        gpu.check_errors().unwrap();
        println!(
            "R71_SHARED_VIEW_CASE mode={mode} old={} shared_backing_exact=true sampler_outputs_distinct=true representative_retired=true baked_promotion_exact=true",
            if legacy { 3 } else { 0 }
        );
    }
    println!("R71_SHARED_VIEW_DONE modes=3 rows=66 old={old_red}");
    assert_eq!(
        old_red, 0,
        "R71 immutable decoded one-level sampling views have separate native storage allocations"
    );
}
