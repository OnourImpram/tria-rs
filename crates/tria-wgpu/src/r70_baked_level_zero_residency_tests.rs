//! Actual descriptor-level baked-only LOD0 residency, then the same Arc
//! as an ordinary texture. No injected resource result, timing or VRAM claim.
use super::*;
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CpuBakedLightmapError, CpuBakedLightmapUv, Draw, Material, NodeShadows, Sun,
    Texture, TextureFilter, TextureTransform, ToneMapMode,
};

const SIZE: u32 = 96;
const SIDE: u32 = 64;
const LEVEL_ZERO_BYTES: u64 = 16384;
const FULL_CHAIN_BYTES: u64 = 21844;
const MODES: [(&str, bool, u32, RenderTier); 3] = [
    ("full1", false, 1, RenderTier::WebGpuFull),
    ("full4", false, 4, RenderTier::WebGpuFull),
    ("tier1", true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    stored: bool,
    filter: TextureFilter,
    ordinary_level_zero: bool,
    ordinary_mips: u32,
    distinct_implicit: bool,
}
const CASES: [Case; 5] = [
    Case {
        name: "linear-stored",
        stored: true,
        filter: TextureFilter::Linear,
        ordinary_level_zero: false,
        ordinary_mips: 7,
        distinct_implicit: true,
    },
    Case {
        name: "linear-autogen",
        stored: false,
        filter: TextureFilter::Linear,
        ordinary_level_zero: false,
        ordinary_mips: 7,
        distinct_implicit: true,
    },
    Case {
        name: "nearest-stored",
        stored: true,
        filter: TextureFilter::Nearest,
        ordinary_level_zero: false,
        ordinary_mips: 7,
        distinct_implicit: false,
    },
    Case {
        name: "linear-explicit-stored",
        stored: true,
        filter: TextureFilter::Linear,
        ordinary_level_zero: true,
        ordinary_mips: 7,
        distinct_implicit: false,
    },
    Case {
        name: "linear-explicit-baseonly",
        stored: false,
        filter: TextureFilter::Linear,
        ordinary_level_zero: true,
        ordinary_mips: 1,
        distinct_implicit: false,
    },
];

fn source(case: Case) -> Arc<Texture> {
    // Exact preceding R69 checkerboard minification witness on a smaller
    // panel. RGB and alpha follow distinct authored values; alpha is ignored.
    let mut data = Vec::with_capacity((SIDE * SIDE * 4) as usize);
    for y in 0..SIDE {
        for x in 0..SIDE {
            let rgb = match (x % 2, y % 2) {
                (0, 0) => [255, 0, 0],
                (1, 0) => [0, 255, 0],
                (0, 1) => [0, 0, 255],
                _ => [255, 255, 0],
            };
            data.extend([rgb[0], rgb[1], rgb[2], (x + y) as u8]);
        }
    }
    let mut tex = Texture::new(SIDE, SIDE, data)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(case.filter)
        .with_linear_level_zero(case.ordinary_level_zero);
    if case.stored {
        tex.generate_mipmaps();
    }
    assert_eq!(tex.mip_levels(), if case.stored { 7 } else { 1 });
    Arc::new(tex)
}

fn dark_frame() -> Frame {
    let vertices = [
        ([-0.25, -0.25], [0., 1.]),
        ([0.25, -0.25], [1., 1.]),
        ([0.25, 0.25], [1., 0.]),
        ([-0.25, 0.25], [0., 0.]),
    ]
    .into_iter()
    .map(|(p, uv)| Vertex {
        position: Vec3::new(p[0], p[1], 0.5),
        normal: Vec3::Z,
        uv,
    })
    .collect();
    let mesh = Arc::new(MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap());
    let mut scene = tria_scene::Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    frame.clear = [0.; 4];
    frame.ambient = [0.; 3];
    frame.sun = Sun {
        direction: Vec3::Z,
        color: [0.; 3],
    };
    frame.lights.sun = Some(frame.sun);
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.environment = None;
    frame.csm = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.draws.push(
        Draw::new(
            scene
                .add_root(tria_scene::Node::new("R70 baked mip residency"))
                .unwrap(),
            mesh,
            Arc::new(Material {
                base_color: [1., 0.5, 0.25, 1.],
                double_sided: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        }),
    );
    frame.validate().unwrap();
    frame
}

fn ordinary_emissive(frame: &Frame, source: &Arc<Texture>) -> Frame {
    let mut f = frame.clone();
    let material = Arc::make_mut(&mut f.draws[0].material);
    material.emissive = [0.5, 0.25, 0.125];
    material.emissive_texture = Some(Arc::clone(source));
    f.validate().unwrap();
    f
}

fn key(source: &Arc<Texture>) -> usize {
    Arc::as_ptr(source) as usize
}

fn request(source: &Arc<Texture>) -> GpuBakedLightmap<'_> {
    GpuBakedLightmap {
        draw_index: 0,
        source,
        uv: CpuBakedLightmapUv::Primary,
        transform: TextureTransform::default(),
        intensity: std::f32::consts::PI * 0.5,
    }
}

fn actual_descriptor(gpu: &Renderer, k: usize) -> (u32, u64) {
    let Some(t) = gpu.cache.r68_test_texture(k) else {
        return (0, 0);
    };
    assert_eq!(
        (t.width(), t.height(), t.sample_count(), t.format()),
        (SIDE, SIDE, 1, wgpu::TextureFormat::Rgba8Unorm)
    );
    let count = t.mip_level_count();
    assert!(matches!(count, 1 | 7));
    let logical = (0..count)
        .map(|level| {
            u64::from((t.width() >> level).max(1)) * u64::from((t.height() >> level).max(1)) * 4
        })
        .sum();
    assert_eq!(
        logical,
        if count == 1 {
            LEVEL_ZERO_BYTES
        } else {
            FULL_CHAIN_BYTES
        }
    );
    (count, logical)
}

fn pixels(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), (SIZE * SIZE * 4) as usize);
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(x, y)| x != y)
        .count()
}

fn row(mode: &str, c: Case, role: &str, gpu: &Renderer, k: usize, image: &crate::RenderedImage) {
    assert_eq!((image.width, image.height), (SIZE, SIZE));
    assert_eq!(
        (
            image.stats.instances,
            image.stats.triangles,
            image.stats.color_draws,
            image.stats.shadow_draws
        ),
        (1, 2, 1, 0)
    );
    assert_eq!(&image.rgba[..4], &[0, 0, 0, 0]);
    let i = ((48 * SIZE + 48) * 4) as usize;
    assert_eq!(image.rgba[i + 3], 255);
    let (mips, logical) = actual_descriptor(gpu, k);
    if let Some(root) = std::env::var_os("TRIA_R70_BAKED_RESIDENCY_EVIDENCE") {
        let path = PathBuf::from(root).join(format!("{mode}-{}-{role}.rgba", c.name));
        assert!(!path.exists());
        std::fs::write(path, &image.rgba).unwrap();
    }
    println!(
        "R70_BAKED_MIP_ROW mode={mode} case={} role={role} mips={mips} logical_bytes={logical} mesh_uploads={} texture_uploads={} resident_textures={}",
        c.name,
        image.stats.mesh_uploads,
        image.stats.texture_uploads,
        image.stats.resident_textures
    );
}

#[test]
#[ignore = "requires genuine native GPU adapter"]
fn r70_baked_level_zero_residency_and_promotion() {
    let mut old_red = 0usize;
    for (mode, tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: tier1,
            sample_count: samples,
            shadow_size: 0,
        }))
        .unwrap();
        let adapter = gpu.adapter_info();
        assert_eq!(
            (gpu.tier(), gpu.sample_count(), gpu.hdr_format()),
            (tier, samples, wgpu::TextureFormat::Rgba16Float)
        );
        assert_eq!(
            (adapter.backend, adapter.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(adapter.name.to_lowercase().contains("llvmpipe"));
        println!("R70_BAKED_MIP_ADAPTER mode={mode} tier={tier:?} samples={samples} {adapter:?}");
        for c in CASES {
            gpu.clear_cache();
            let tex = source(c);
            let k = key(&tex);
            let weak = Arc::downgrade(&tex);
            let frame = dark_frame();
            let lod_src = Arc::new(tex.as_ref().clone().with_linear_level_zero(true));
            let lod_frame = ordinary_emissive(&frame, &lod_src);
            let ordinary = ordinary_emissive(&frame, &tex);
            let group_key = [0, 0, 0, 0, k];
            let dark = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
            row(mode, c, "dark", &gpu, k, &dark);
            assert_eq!(actual_descriptor(&gpu, k), (0, 0));
            let lod = gpu.render_to_rgba(&lod_frame, SIZE, SIZE).unwrap();
            row(mode, c, "lod-reference", &gpu, k, &lod);
            assert_eq!(actual_descriptor(&gpu, k), (0, 0));
            let ordinary_ref = gpu.render_to_rgba(&ordinary, SIZE, SIZE).unwrap();
            row(mode, c, "ordinary-reference", &gpu, k, &ordinary_ref);
            assert_eq!(actual_descriptor(&gpu, k).0, c.ordinary_mips);
            assert!(pixels(&dark.rgba, &lod.rgba) > 100);
            let implicit_diff = pixels(&lod.rgba, &ordinary_ref.rgba);
            assert_eq!(
                implicit_diff > 0,
                c.distinct_implicit,
                "actual ordinary mip reference must be nonvacuous"
            );

            gpu.clear_cache();
            assert!(gpu.cache.r68_test_texture(k).is_none());
            let (zero, zs) = gpu
                .render_to_rgba_with_baked_lightmaps(
                    &frame,
                    SIZE,
                    SIZE,
                    &[GpuBakedLightmap {
                        intensity: 0.,
                        ..request(&tex)
                    }],
                )
                .unwrap();
            row(mode, c, "zero", &gpu, k, &zero);
            assert_eq!(zs, GpuBakedLightmapStatus::NoActiveDraws);
            assert_eq!(zero.rgba, dark.rgba);
            assert_eq!(zero.stats.texture_uploads, 0);
            assert!(gpu.cache.r68_test_texture(k).is_none());
            let duplicate = [
                request(&tex),
                GpuBakedLightmap {
                    intensity: 0.,
                    ..request(&tex)
                },
            ];
            assert!(matches!(
                gpu.render_to_rgba_with_baked_lightmaps(&frame, SIZE, SIZE, &duplicate),
                Err(GpuError::BakedLightmap(
                    CpuBakedLightmapError::DuplicateDraw { draw_index: 0 }
                ))
            ));
            assert!(gpu.cache.r68_test_texture(k).is_none());
            assert!(!gpu.cache.r68_test_has_material_group(&group_key));
            let status = if tier1 {
                GpuBakedLightmapStatus::LegacyFallback(
                    crate::GpuBakedLightmapFallback::UnsupportedTier,
                )
            } else {
                GpuBakedLightmapStatus::Applied
            };
            let expected_baked = if tier1 { &dark.rgba } else { &lod.rgba };

            let (baked, applied) = gpu
                .render_to_rgba_with_baked_lightmaps(&frame, SIZE, SIZE, &[request(&tex)])
                .unwrap();
            row(mode, c, "baked-cold", &gpu, k, &baked);
            assert_eq!(applied, status);
            assert_eq!(&baked.rgba, expected_baked);
            assert_eq!(baked.stats.texture_uploads, u32::from(!tier1));
            assert_eq!(baked.stats.resident_textures, usize::from(!tier1));
            let (baked_mips, _) = actual_descriptor(&gpu, k);
            assert!(if tier1 {
                baked_mips == 0
            } else {
                baked_mips == 1 || baked_mips == c.ordinary_mips
            });
            let was_old = !tier1 && c.ordinary_mips > 1 && baked_mips == c.ordinary_mips;
            old_red += usize::from(was_old);
            let baked_handle = gpu.cache.r68_test_texture(k).cloned();
            let (warm, ws) = gpu
                .render_to_rgba_with_baked_lightmaps(&frame, SIZE, SIZE, &[request(&tex)])
                .unwrap();
            row(mode, c, "baked-warm", &gpu, k, &warm);
            assert_eq!(ws, status);
            assert_eq!(warm.rgba, baked.rgba);
            assert_eq!(warm.stats.mesh_uploads + warm.stats.texture_uploads, 0);
            assert_eq!(gpu.cache.r68_test_texture(k), baked_handle.as_ref());
            assert_eq!(actual_descriptor(&gpu, k).0, baked_mips);
            assert!(!gpu.cache.r68_test_has_material_group(&group_key));

            let promoted = gpu.render_to_rgba(&ordinary, SIZE, SIZE).unwrap();
            row(mode, c, "ordinary-after-baked", &gpu, k, &promoted);
            assert_eq!(promoted.rgba, ordinary_ref.rgba);
            assert_eq!(actual_descriptor(&gpu, k).0, c.ordinary_mips);
            let promoted_handle = gpu.cache.r68_test_texture(k).unwrap().clone();
            let did_promote = !tier1 && baked_mips < c.ordinary_mips;
            assert_eq!(
                promoted.stats.texture_uploads,
                u32::from(tier1 || did_promote)
            );
            assert_eq!(promoted.stats.resident_textures, 1);
            assert_eq!(
                baked_handle.as_ref().is_some_and(|h| h != &promoted_handle),
                did_promote
            );
            assert!(gpu.cache.r68_test_has_material_group(&group_key));
            let promoted_warm = gpu.render_to_rgba(&ordinary, SIZE, SIZE).unwrap();
            row(mode, c, "ordinary-warm", &gpu, k, &promoted_warm);
            assert_eq!(promoted_warm.rgba, ordinary_ref.rgba);
            assert_eq!(
                promoted_warm.stats.mesh_uploads + promoted_warm.stats.texture_uploads,
                0
            );
            assert_eq!(gpu.cache.r68_test_texture(k), Some(&promoted_handle));

            let (baked_again, again) = gpu
                .render_to_rgba_with_baked_lightmaps(&frame, SIZE, SIZE, &[request(&tex)])
                .unwrap();
            row(mode, c, "baked-after-ordinary", &gpu, k, &baked_again);
            assert_eq!(again, status);
            assert_eq!(&baked_again.rgba, expected_baked);
            assert_eq!(baked_again.stats.texture_uploads, 0);
            assert_eq!(actual_descriptor(&gpu, k).0, c.ordinary_mips);
            assert_eq!(gpu.cache.r68_test_texture(k), Some(&promoted_handle));
            drop(baked_handle);
            drop(promoted_handle);

            gpu.clear_cache();
            let first = gpu.render_to_rgba(&ordinary, SIZE, SIZE).unwrap();
            row(mode, c, "ordinary-first", &gpu, k, &first);
            assert_eq!(first.rgba, ordinary_ref.rgba);
            assert_eq!(first.stats.texture_uploads, 1);
            assert_eq!(actual_descriptor(&gpu, k).0, c.ordinary_mips);
            let handle = gpu.cache.r68_test_texture(k).unwrap().clone();
            let (after_first, first_status) = gpu
                .render_to_rgba_with_baked_lightmaps(&frame, SIZE, SIZE, &[request(&tex)])
                .unwrap();
            row(mode, c, "baked-after-ordinary-first", &gpu, k, &after_first);
            assert_eq!(first_status, status);
            assert_eq!(&after_first.rgba, expected_baked);
            assert_eq!(
                after_first.stats.mesh_uploads + after_first.stats.texture_uploads,
                0
            );
            assert_eq!(actual_descriptor(&gpu, k).0, c.ordinary_mips);
            assert_eq!(gpu.cache.r68_test_texture(k), Some(&handle));
            drop(handle);
            drop(ordinary);
            drop(lod_frame);
            drop(lod_src);
            drop(tex);
            assert!(weak.upgrade().is_none());
            let retired = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
            row(mode, c, "retired", &gpu, k, &retired);
            assert_eq!(retired.rgba, dark.rgba);
            assert_eq!(retired.stats.resident_textures, 0);
            assert_eq!(retired.stats.texture_uploads, 0);
            assert!(gpu.cache.r68_test_texture(k).is_none());
            assert!(!gpu.cache.r68_test_has_material_group(&group_key));
            gpu.check_errors().unwrap();
            println!(
                "R70_BAKED_MIP_CASE mode={mode} case={} authored_mips={} ordinary_mips={} baked_mips={baked_mips} implicit_diff={implicit_diff} old={} promoted={} handle_exact=true retirement_exact=true invalid_zero_exact=true",
                c.name,
                if c.stored { 7 } else { 1 },
                c.ordinary_mips,
                u8::from(was_old),
                u8::from(did_promote)
            );
        }
    }
    println!("R70_BAKED_MIP_DONE modes=3 cases=15 raw=180 old={old_red}");
    assert_eq!(
        old_red, 0,
        "R70 baked-only LOD0 texture retains an unnecessary ordinary mip pyramid"
    );
}
