//! Actual cold/warm GPU resource evidence for decoded, color-only material
//! maps on genuine off-camera shadow-only triangles. No production hooks,
//! elapsed-time assertion, driver memory estimate or hardware claim.
use super::*;
use std::sync::{Arc, Weak};
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CsmSettings, Draw, LightShadow, Material, NodeShadows, ParticleBatch,
    ParticleInstance, PointLight, SpotLight, Sun, Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 97;
const SIDE: u32 = 64;
const CASTERS: usize = 16;
const LOGICAL_MAP_BYTES: u64 = 21_844;
const ALL_SIDE_BYTES: u64 = 1_398_016;
const MODES: [(&str, bool, u32, RenderTier); 3] = [
    ("full1", false, 1, RenderTier::WebGpuFull),
    ("full4", false, 4, RenderTier::WebGpuFull),
    ("tier1", true, 1, RenderTier::WebGl2Downlevel),
];

fn bare() -> Frame {
    // The already admitted R51 active sun/spot/point receiver geometry and
    // 11-layer shadow array. Shadow-only casters are wholly beyond +X NDC.
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 16.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.05; 3];
    frame.sun = Sun {
        direction: Vec3::new(4.0, 0.0, 3.0).try_normalize().unwrap(),
        color: [0.6, 0.1, 0.1],
    };
    frame.lights.sun = Some(frame.sun);
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    let light_position = Vec3::new(4.0, 0.0, 3.0);
    frame.lights.spots.push(SpotLight {
        position: light_position,
        direction: -light_position,
        color: [0.1, 0.9, 0.1],
        intensity: 20.0,
        range: 10.0,
        inner_angle: 0.35,
        outer_angle: 0.55,
    });
    frame.lights.points.push(PointLight {
        position: light_position,
        color: [0.1, 0.1, 0.9],
        intensity: 20.0,
        range: 10.0,
    });
    frame.csm = Some(CsmSettings {
        resolution: 256,
        max_distance: 12.0,
        ..Default::default()
    });
    frame.lights.spot_shadows.push(LightShadow::default());
    frame.lights.point_shadows.push(LightShadow::default());
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.layer_mask = 1;
    frame.draws.push(
        Draw::new(
            Scene::new().add_root(Node::new("R68 receiver")).unwrap(),
            Arc::new(MeshData::plane(2.25, 2.25).unwrap()),
            Arc::new(Material {
                base_color: [0.6, 0.6, 0.6, 1.0],
                roughness: 0.7,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: true,
        })
        .with_layer_mask(1),
    );
    frame
}

fn mask_base(solid: bool) -> Arc<Texture> {
    let pixels: Vec<u8> = (0..64)
        .flat_map(|i| [255, 255, 255, if solid || i % 8 < 4 { 255 } else { 0 }])
        .collect();
    Arc::new(
        Texture::new(8, 8, pixels)
            .unwrap()
            .with_filter(TextureFilter::Nearest),
    )
}

fn side_map(i: usize, slot: usize) -> Arc<Texture> {
    let k = u8::try_from(i).unwrap();
    let color = match slot {
        0 => [220 - k, 128, 210, 255],
        1 => [255, 24 + k, 16 + k, 255],
        2 => [24 + k, 255, 255, 255],
        3 => [60 + k, 220, 25 + k, 255],
        _ => unreachable!(),
    };
    Arc::new(
        Texture::new(SIDE, SIDE, color.repeat((SIDE * SIDE) as usize))
            .unwrap()
            .with_color_space(ColorSpace::Linear),
    )
}

fn sides(m: &Material) -> [&Option<Arc<Texture>>; 4] {
    [
        &m.normal_texture,
        &m.metallic_roughness_texture,
        &m.occlusion_texture,
        &m.emissive_texture,
    ]
}

fn key(t: &Arc<Texture>) -> usize {
    Arc::as_ptr(t) as usize
}

fn group_key(m: &Material) -> [usize; 5] {
    [
        &m.texture,
        &m.normal_texture,
        &m.metallic_roughness_texture,
        &m.occlusion_texture,
        &m.emissive_texture,
    ]
    .map(|t| t.as_ref().map_or(0, key))
}

fn without_sides(draw: &mut Draw) {
    let m = Arc::make_mut(&mut draw.material);
    m.normal_texture = None;
    m.metallic_roughness_texture = None;
    m.occlusion_texture = None;
    m.emissive_texture = None;
}

fn rich(bare: &Frame, base: &Arc<Texture>) -> Frame {
    let mut f = bare.clone();
    // Distinct mesh Arcs retain the exact 16 shadow batches even in the
    // independent side-map-free reference. All geometry deliberately shares
    // the known R51 shadow projection; no batching or culling shortcut.
    for i in 0..CASTERS {
        let m = Material {
            base_color: [0.45, 0.45, 0.45, 1.0],
            metallic: 0.75,
            roughness: 0.8,
            normal_scale: 1.0,
            occlusion_strength: 1.0,
            emissive: [0.2, 0.18, 0.24],
            texture: Some(base.clone()),
            normal_texture: Some(side_map(i, 0)),
            metallic_roughness_texture: Some(side_map(i, 1)),
            occlusion_texture: Some(side_map(i, 2)),
            emissive_texture: Some(side_map(i, 3)),
            alpha_cutoff: Some(0.5),
            ..Default::default()
        };
        f.shadow_casters.push(
            Draw::new(
                Scene::new()
                    .add_root(Node::new("R68 offscreen caster"))
                    .unwrap(),
                Arc::new(MeshData::plane(0.6, 0.6).unwrap()),
                Arc::new(m),
                Mat4::from_translation(Vec3::new(2.0, 0.0, 1.5)),
            )
            .unwrap()
            .with_layer_mask(1),
        );
    }
    for x in [1.7, 2.3] {
        for y in [-0.3, 0.3] {
            let q = f
                .view_projection
                .transform_point(Vec3::new(x, y, 1.5))
                .unwrap();
            assert!(q.x > 1.0 && (0.0..=1.0).contains(&q.z));
        }
    }
    f.validate().unwrap();
    f
}

fn stripped(f: &Frame) -> Frame {
    let mut f = f.clone();
    for d in &mut f.shadow_casters {
        without_sides(d);
    }
    f
}

fn reveal(f: &Frame) -> Frame {
    let mut f = f.clone();
    let mut d = f.shadow_casters.remove(0);
    d.set_model(Mat4::from_translation(Vec3::new(0.0, 0.0, 1.5)))
        .unwrap();
    d.prev_model = d.model;
    f.draws.push(d);
    f
}

fn share_visible(f: &Frame, source: &Arc<Texture>, mesh: &Arc<MeshData>) -> Frame {
    let mut f = f.clone();
    f.draws.push(
        Draw::new(
            Scene::new()
                .add_root(Node::new("R68 shared visible base"))
                .unwrap(),
            mesh.clone(),
            Arc::new(Material {
                texture: Some(source.clone()),
                unlit: true,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(-0.55, -0.5, 1.6)),
        )
        .unwrap()
        .with_layer_mask(1)
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        }),
    );
    f
}

fn share_particle(f: &Frame, source: &Arc<Texture>) -> Frame {
    let mut f = f.clone();
    f.particle_batches.push(ParticleBatch {
        instances: vec![ParticleInstance {
            position_size: [0.55, -0.5, 1.6, 0.3],
            color: [1.0; 4],
        }]
        .into(),
        additive: false,
        texture: Some(source.clone()),
    });
    f
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Resources {
    uploads: u32,
    resident: usize,
    sides: usize,
    bytes: u64,
    groups: usize,
    singles: usize,
    rich_groups: usize,
}

fn resources(u: u32, r: usize, s: usize, g: usize, b: usize, p: usize) -> Resources {
    Resources {
        uploads: u,
        resident: r,
        sides: s,
        bytes: s as u64 * LOGICAL_MAP_BYTES,
        groups: g,
        singles: b,
        rich_groups: p,
    }
}

fn actual_resources(
    gpu: &Renderer,
    stats: Stats,
    side_keys: &[usize],
    rich_keys: &[[usize; 5]],
) -> Resources {
    let mut resident_sides = 0usize;
    let mut side_bytes = 0u64;
    for &source in side_keys {
        if let Some(texture) = gpu.cache.r68_test_texture(source) {
            assert_eq!(texture.width(), SIDE);
            assert_eq!(texture.height(), SIDE);
            assert_eq!(texture.mip_level_count(), 7);
            assert_eq!(texture.depth_or_array_layers(), 1);
            assert_eq!(texture.sample_count(), 1);
            assert_eq!(texture.format(), wgpu::TextureFormat::Rgba8Unorm);
            let logical: u64 = (0..texture.mip_level_count())
                .map(|l| {
                    u64::from((texture.width() >> l).max(1))
                        * u64::from((texture.height() >> l).max(1))
                        * 4
                })
                .sum();
            assert_eq!(logical, LOGICAL_MAP_BYTES);
            side_bytes += logical;
            resident_sides += 1;
        }
    }
    let (resident, groups, singles) = gpu.cache.r68_test_group_inventory();
    assert_eq!(resident, stats.resident_textures);
    let rich_groups = rich_keys
        .iter()
        .filter(|key| gpu.cache.r68_test_has_material_group(key))
        .count();
    Resources {
        uploads: stats.texture_uploads,
        resident,
        sides: resident_sides,
        bytes: side_bytes,
        groups,
        singles,
        rich_groups,
    }
}

struct Observation {
    rgba: Vec<u8>,
    resources: Resources,
}

struct ExpectedDraws {
    casters: usize,
    visible: usize,
    mesh_uploads: u32,
    resident_meshes: usize,
}

fn draws(
    casters: usize,
    visible: usize,
    mesh_uploads: u32,
    resident_meshes: usize,
) -> ExpectedDraws {
    ExpectedDraws {
        casters,
        visible,
        mesh_uploads,
        resident_meshes,
    }
}

fn observe(
    gpu: &mut Renderer,
    mode: &str,
    name: &str,
    frame: &Frame,
    side_keys: &[usize],
    rich_keys: &[[usize; 5]],
    expected: ExpectedDraws,
) -> Observation {
    frame.validate().unwrap();
    let actual = gpu.render_to_rgba(frame, SIZE, SIZE).unwrap();
    gpu.check_errors().unwrap();
    let plan = &gpu.pool.as_ref().unwrap().plan;
    let layers = if expected.casters > 0 { 11 } else { 0 };
    assert_eq!(plan.key.shadow_layers, layers);
    assert_eq!(plan.pass_csm.is_some(), layers != 0);
    assert_eq!(gpu.r51_shadow_passes, layers);
    let allocated = plan.res_shadow_array.map_or(0, |res| {
        let slot = gpu.pool.as_ref().unwrap().slot(res);
        assert_eq!(slot._texture.format(), wgpu::TextureFormat::Depth32Float);
        assert_eq!(slot._texture.width(), 256);
        assert_eq!(slot._texture.height(), 256);
        slot._texture.depth_or_array_layers()
    });
    assert_eq!(allocated, layers);
    let stats = actual.stats;
    assert_eq!(stats.instances, expected.visible as u32);
    assert_eq!(stats.triangles, (2 * expected.visible) as u64);
    assert_eq!(stats.color_draws, expected.visible as u32);
    assert_eq!(stats.shadow_draws, expected.casters as u32 * layers);
    assert_eq!(stats.mesh_uploads, expected.mesh_uploads);
    assert_eq!(stats.resident_meshes, expected.resident_meshes);
    let resources = actual_resources(gpu, stats, side_keys, rich_keys);
    assert_eq!(actual.rgba.len(), (SIZE * SIZE * 4) as usize);
    let coverage = actual
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| p[..3] != [0, 0, 0])
        .count();
    assert!(coverage > 1000);
    assert!(actual.rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
    if let Some(path) = std::env::var_os("TRIA_R68_SHADOW_MAP_EVIDENCE") {
        let path = std::path::PathBuf::from(path).join(format!("{mode}-{name}.rgba"));
        assert!(!path.exists());
        std::fs::write(path, &actual.rgba).unwrap();
    }
    println!(
        "R68_SHADOW_MAP_ROW mode={mode} role={name} tu={} tr={} sides={} logical={} groups={} singles={} rich_groups={} mesh_uploads={} meshes={} instances={} triangles={} color_draws={} shadow_draws={} layers={layers} coverage={coverage}",
        resources.uploads,
        resources.resident,
        resources.sides,
        resources.bytes,
        resources.groups,
        resources.singles,
        resources.rich_groups,
        stats.mesh_uploads,
        stats.resident_meshes,
        stats.instances,
        stats.triangles,
        stats.color_draws,
        stats.shadow_draws
    );
    Observation {
        rgba: actual.rgba,
        resources,
    }
}

fn different(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}

fn darker(clear: &[u8], shadow: &[u8]) -> usize {
    clear
        .as_chunks::<4>()
        .0
        .iter()
        .zip(shadow.as_chunks::<4>().0)
        .filter(|(a, b)| (0..3).any(|k| a[k].saturating_sub(b[k]) >= 8))
        .count()
}

// One selected native fixture. All rows reach terminal, old is a specific
// coherent legacy-resource signature (not arbitrary setup/image failure).
#[test]
#[ignore = "requires a real native GPU adapter"]
fn shadow_only_decoded_maps_do_not_consume_color_resources() {
    let mut old_modes = 0;
    for (mode, force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            force_fallback_adapter: true,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        println!(
            "R68_SHADOW_MAP_ADAPTER mode={mode} tier={tier:?} samples={samples} {:?}",
            gpu.adapter_info()
        );
        let bare = bare();
        let mut side_weak: Vec<Weak<Texture>> = Vec::new();
        let bare_pixels;
        let old;
        let side_keys;
        let rich_keys;
        {
            let base = mask_base(false);
            let rich = rich(&bare, &base);
            let all_sides: Vec<_> = rich
                .shadow_casters
                .iter()
                .flat_map(|d| sides(&d.material).map(|t| t.as_ref().unwrap().clone()))
                .collect();
            side_keys = all_sides.iter().map(key).collect::<Vec<_>>();
            rich_keys = rich
                .shadow_casters
                .iter()
                .map(|d| group_key(&d.material))
                .collect::<Vec<_>>();
            assert_eq!(side_keys.len(), 64);
            assert_eq!(
                side_keys
                    .iter()
                    .collect::<std::collections::HashSet<_>>()
                    .len(),
                64
            );
            assert_eq!(64 * LOGICAL_MAP_BYTES, ALL_SIDE_BYTES);
            side_weak.extend(all_sides.iter().map(Arc::downgrade));
            side_weak.push(Arc::downgrade(&base));

            let base_ref = stripped(&rich);
            let mut opaque_ref = base_ref.clone();
            let solid = mask_base(true);
            let mut fallback_ref = base_ref.clone();
            for d in &mut opaque_ref.shadow_casters {
                Arc::make_mut(&mut d.material).texture = Some(solid.clone());
            }
            for d in &mut fallback_ref.shadow_casters {
                Arc::make_mut(&mut d.material).texture = None;
            }
            let reveal = reveal(&rich);
            let reveal_ref = stripped(&reveal);
            let share_mesh = Arc::new(MeshData::plane(0.4, 0.4).unwrap());
            let shared_visible = share_visible(&rich, &all_sides[4], &share_mesh);
            let shared_visible_ref = stripped(&shared_visible);
            let shared_particle = share_particle(&rich, &all_sides[11]);
            let shared_particle_ref = stripped(&shared_particle);

            // Capture all cold independent references first on the same
            // renderer/device, then clear before the rich cold measurement.
            let b = observe(
                &mut gpu,
                mode,
                "bare",
                &bare,
                &side_keys,
                &rich_keys,
                draws(0, 1, 1, 1),
            );
            assert_eq!(b.resources, resources(0, 0, 0, 1, 0, 0));
            bare_pixels = b.rgba;
            gpu.clear_cache();
            let m = observe(
                &mut gpu,
                mode,
                "mask-ref",
                &base_ref,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 17, 17),
            );
            assert!(
                m.resources == resources(1, 1, 0, 2, 1, 0)
                    || m.resources == resources(1, 1, 0, 1, 1, 0)
            );
            gpu.clear_cache();
            let opaque = observe(
                &mut gpu,
                mode,
                "opaque-ref",
                &opaque_ref,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 17, 17),
            );
            gpu.clear_cache();
            let fallback = observe(
                &mut gpu,
                mode,
                "fallback-ref",
                &fallback_ref,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 17, 17),
            );
            assert_eq!(fallback.resources, resources(0, 0, 0, 1, 0, 0));
            assert_eq!(fallback.rgba, opaque.rgba);
            let shadow_pixels = darker(&bare_pixels, &m.rgba);
            let mask_pixels = different(&m.rgba, &opaque.rgba);
            assert!(shadow_pixels > 5 && mask_pixels > 5);
            println!(
                "R68_SHADOW_MAP_SHADOW mode={mode} darker={shadow_pixels} mask_diff={mask_pixels}"
            );

            gpu.clear_cache();
            let shown = observe(
                &mut gpu,
                mode,
                "reveal-ref",
                &reveal_ref,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 2, 17, 17),
            );
            assert!(different(&shown.rgba, &m.rgba) > 20);
            let mut slot_pixels = [0usize; 4];
            let mut slot_resources = Vec::new();
            for (i, name) in [
                "reveal-no-normal",
                "reveal-no-mr",
                "reveal-no-ao",
                "reveal-no-emissive",
            ]
            .into_iter()
            .enumerate()
            {
                let mut control = reveal_ref.clone();
                let mat = Arc::make_mut(&mut control.draws[1].material);
                match i {
                    0 => mat.normal_texture = None,
                    1 => mat.metallic_roughness_texture = None,
                    2 => mat.occlusion_texture = None,
                    3 => mat.emissive_texture = None,
                    _ => unreachable!(),
                }
                gpu.clear_cache();
                let img = observe(
                    &mut gpu,
                    mode,
                    name,
                    &control,
                    &side_keys,
                    &rich_keys,
                    draws(CASTERS, 2, 17, 17),
                );
                slot_resources.push(img.resources);
                slot_pixels[i] = different(&shown.rgba, &img.rgba);
                assert!(slot_pixels[i] > 5, "genuine visible map use: {name}");
            }
            println!(
                "R68_SHADOW_MAP_SLOT mode={mode} normal={} mr={} ao={} emissive={}",
                slot_pixels[0], slot_pixels[1], slot_pixels[2], slot_pixels[3]
            );
            gpu.clear_cache();
            let share_v = observe(
                &mut gpu,
                mode,
                "shared-visible-ref",
                &shared_visible_ref,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 2, 18, 18),
            );
            assert!(different(&share_v.rgba, &m.rgba) > 10);
            gpu.clear_cache();
            let share_p = observe(
                &mut gpu,
                mode,
                "shared-particle-ref",
                &shared_particle_ref,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 17, 17),
            );
            assert!(different(&share_p.rgba, &m.rgba) > 10);

            gpu.clear_cache();
            let first = observe(
                &mut gpu,
                mode,
                "rich-cold",
                &rich,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 17, 17),
            );
            assert_eq!(first.rgba, m.rgba);
            let previous = resources(65, 65, 64, 17, 1, 16);
            let desired = resources(1, 1, 0, 1, 1, 0);
            assert!(first.resources == previous || first.resources == desired);
            old = first.resources == previous;
            let choose = |a, b| if old { a } else { b };
            let check = |img: &Observation, a, b, rgba: &[u8]| {
                assert_eq!(img.resources, choose(a, b));
                assert_eq!(img.rgba, rgba);
            };
            check(
                &m,
                resources(1, 1, 0, 2, 1, 0),
                resources(1, 1, 0, 1, 1, 0),
                &first.rgba,
            );
            check(
                &opaque,
                resources(1, 1, 0, 2, 1, 0),
                resources(1, 1, 0, 1, 1, 0),
                &fallback.rgba,
            );
            assert_eq!(
                shown.resources,
                choose(resources(5, 5, 4, 3, 1, 1), resources(5, 5, 4, 2, 1, 1))
            );
            assert_eq!(
                slot_resources,
                vec![choose(resources(4, 4, 3, 3, 1, 0), resources(4, 4, 3, 2, 1, 0)); 4]
            );
            assert_eq!(
                share_v.resources,
                choose(resources(2, 2, 1, 3, 2, 0), resources(2, 2, 1, 2, 2, 0))
            );
            assert_eq!(
                share_p.resources,
                choose(resources(2, 2, 1, 2, 2, 0), resources(2, 2, 1, 1, 2, 0))
            );

            let base_handle = gpu.cache.r68_test_texture(key(&base)).unwrap().clone();
            assert_eq!(base_handle.width(), 8);
            assert_eq!(base_handle.height(), 8);
            assert_eq!(base_handle.mip_level_count(), 1);
            let warm = observe(
                &mut gpu,
                mode,
                "rich-warm",
                &rich,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 0, 17),
            );
            check(
                &warm,
                resources(0, 65, 64, 17, 1, 16),
                resources(0, 1, 0, 1, 1, 0),
                &m.rgba,
            );
            assert_eq!(
                gpu.cache.r68_test_texture(key(&base)).unwrap(),
                &base_handle
            );
            let mut reversed = rich.clone();
            reversed.shadow_casters.reverse();
            let reversed_img = observe(
                &mut gpu,
                mode,
                "rich-reversed",
                &reversed,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 0, 17),
            );
            check(
                &reversed_img,
                resources(0, 65, 64, 17, 1, 16),
                resources(0, 1, 0, 1, 1, 0),
                &m.rgba,
            );

            let revealed = observe(
                &mut gpu,
                mode,
                "reveal",
                &reveal,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 2, 0, 17),
            );
            check(
                &revealed,
                resources(0, 65, 64, 17, 1, 16),
                resources(4, 5, 4, 2, 1, 1),
                &shown.rgba,
            );
            let shown_handles: Vec<_> = side_keys[..4]
                .iter()
                .map(|&k| gpu.cache.r68_test_texture(k).unwrap().clone())
                .collect();
            let again = observe(
                &mut gpu,
                mode,
                "shadow-only-again",
                &rich,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 0, 17),
            );
            check(
                &again,
                resources(0, 65, 64, 17, 1, 16),
                resources(0, 5, 4, 2, 1, 1),
                &m.rgba,
            );
            let reveal_again = observe(
                &mut gpu,
                mode,
                "reveal-again",
                &reveal,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 2, 0, 17),
            );
            check(
                &reveal_again,
                resources(0, 65, 64, 17, 1, 16),
                resources(0, 5, 4, 2, 1, 1),
                &shown.rgba,
            );
            for (k, handle) in side_keys[..4].iter().zip(&shown_handles) {
                assert_eq!(gpu.cache.r68_test_texture(*k).unwrap(), handle);
            }

            let shared = observe(
                &mut gpu,
                mode,
                "shared-visible",
                &shared_visible,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 2, 1, 18),
            );
            check(
                &shared,
                resources(0, 65, 64, 18, 2, 16),
                resources(1, 6, 5, 3, 2, 1),
                &share_v.rgba,
            );
            let shared_again = observe(
                &mut gpu,
                mode,
                "shared-visible-again",
                &shared_visible,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 2, 0, 18),
            );
            check(
                &shared_again,
                resources(0, 65, 64, 18, 2, 16),
                resources(0, 6, 5, 3, 2, 1),
                &share_v.rgba,
            );
            let particle = observe(
                &mut gpu,
                mode,
                "shared-particle",
                &shared_particle,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 0, 18),
            );
            check(
                &particle,
                resources(0, 65, 64, 18, 3, 16),
                resources(1, 7, 6, 3, 3, 1),
                &share_p.rgba,
            );
            let particle_again = observe(
                &mut gpu,
                mode,
                "shared-particle-again",
                &shared_particle,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 0, 18),
            );
            check(
                &particle_again,
                resources(0, 65, 64, 18, 3, 16),
                resources(0, 7, 6, 3, 3, 1),
                &share_p.rgba,
            );
            assert_eq!(
                gpu.cache.r68_test_texture(key(&base)).unwrap(),
                &base_handle
            );

            // Distinct invalidated-by-layer and fully-MASKed sources must
            // never become resident. Their geometry is not part of the
            // prepared caster stream; source portable validation still runs.
            let mut filtered = rich.clone();
            for i in 0..2 {
                let mut d = rich.shadow_casters[0].clone();
                let source = side_map(0, 3);
                Arc::make_mut(&mut d.material).normal_texture = Some(source.clone());
                if i == 0 {
                    d.layer_mask = 2;
                } else {
                    Arc::make_mut(&mut d.material).alpha_cutoff = Some(2.0);
                }
                filtered.shadow_casters.push(d);
                assert!(gpu.cache.r68_test_texture(key(&source)).is_none());
            }
            let filtered_img = observe(
                &mut gpu,
                mode,
                "filtered",
                &filtered,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 0, 18),
            );
            check(
                &filtered_img,
                resources(0, 65, 64, 18, 3, 16),
                resources(0, 7, 6, 3, 3, 1),
                &m.rgba,
            );
            for d in &filtered.shadow_casters[CASTERS..] {
                assert!(
                    gpu.cache
                        .r68_test_texture(key(d.material.normal_texture.as_ref().unwrap()))
                        .is_none()
                );
            }
            println!(
                "R68_SHADOW_MAP_HANDLES mode={mode} base_reused=true revealed_reused=true filtered_absent=true"
            );

            // Release the inspection handles before explicit cache clear.
            drop(base_handle);
            drop(shown_handles);
            gpu.clear_cache();
            let cold = observe(
                &mut gpu,
                mode,
                "rich-cold-again",
                &rich,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 17, 17),
            );
            assert_eq!(cold.rgba, m.rgba);
            assert_eq!(cold.resources, choose(previous, desired));

            // Keep the old typed extent admission even for a side map with
            // no GPU consumer. One oversized row is small host storage.
            let mut invalid = rich.clone();
            let max = gpu.device().limits().max_texture_dimension_2d;
            let width = max.checked_add(1).unwrap();
            assert!(width <= 64 * 1024 * 1024);
            let too_wide = Arc::new(Texture::new(width, 1, vec![255; width as usize * 4]).unwrap());
            Arc::make_mut(&mut invalid.shadow_casters[0].material).normal_texture =
                Some(too_wide.clone());
            invalid.validate().unwrap();
            assert!(
                matches!(gpu.render_to_rgba(&invalid, SIZE, SIZE), Err(GpuError::Size { width: w, height: 1, max: limit }) if w == width && limit == max)
            );
            assert!(gpu.cache.r68_test_texture(key(&too_wide)).is_none());
            gpu.check_errors().unwrap();
            drop(invalid);
            drop(too_wide);
            let recovery = observe(
                &mut gpu,
                mode,
                "extent-recovery",
                &rich,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 1, 0, 17),
            );
            check(
                &recovery,
                resources(0, 65, 64, 17, 1, 16),
                resources(0, 1, 0, 1, 1, 0),
                &m.rgba,
            );
            println!(
                "R68_SHADOW_MAP_EXTENT mode={mode} max={max} width={width} typed=true absent=true recovered=true"
            );
            // Candidate retirement must include genuinely uploaded side
            // textures, not only a base map after a cold shadow-only frame.
            let pre_retire = observe(
                &mut gpu,
                mode,
                "pre-retire-reveal",
                &reveal,
                &side_keys,
                &rich_keys,
                draws(CASTERS, 2, 0, 17),
            );
            check(
                &pre_retire,
                resources(0, 65, 64, 17, 1, 16),
                resources(4, 5, 4, 2, 1, 1),
                &shown.rgba,
            );
        }
        assert_eq!(side_weak.len(), 65);
        assert!(side_weak.iter().all(|w| w.strong_count() == 0));
        let retired = observe(
            &mut gpu,
            mode,
            "retired",
            &bare,
            &side_keys,
            &rich_keys,
            draws(0, 1, 0, 1),
        );
        assert_eq!(retired.rgba, bare_pixels);
        assert_eq!(retired.resources, resources(0, 0, 0, 1, 0, 0));
        println!("R68_SHADOW_MAP_RETIRED mode={mode} dead_sources=65 live_maps=0 exact=true");
        println!("R68_SHADOW_MAP_MODE_DONE mode={mode} old={}", u8::from(old));
        old_modes += usize::from(old);
    }
    println!("R68_SHADOW_MAP_DONE modes=3 old={old_modes}");
    assert_eq!(
        old_modes, 0,
        "R68 caster-only color resources were uploaded without a consumer"
    );
}
