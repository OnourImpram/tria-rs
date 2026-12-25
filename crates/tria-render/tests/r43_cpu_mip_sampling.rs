//! A deliberately finite screen-footprint witness for opt-in CPU mip
//! sampling. The legacy CPU contract is level zero even when mips exist.
//! An independently authored constant one-texel image is the minified
//! checkerboard reference; no GPU parity or arbitrary anisotropy claim.
use std::sync::Arc;

use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, Draw, Frame, Material, ShadingModel,
    SoftwareFramebuffer, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;

#[derive(Clone, Copy, Debug)]
enum Camera {
    Identity,
    Ortho,
    Perspective,
    Slanted,
    NearClip,
}

impl Camera {
    fn frame(self) -> Frame {
        let mut f = match self {
            Self::Identity => Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0),
            Self::Ortho => Frame::new_with_camera(
                Mat4::IDENTITY,
                Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap(),
                Vec3::ZERO,
            ),
            Self::Perspective | Self::Slanted | Self::NearClip => {
                let mut p =
                    Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, 0.5, 8.0).unwrap();
                p.elements[0] = 1.0;
                p.elements[5] = 1.0;
                Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO)
            }
        };
        f.clear = [0.0, 0.0, 0.0, 1.0];
        f.post_process.tone_map = ToneMapMode::Linear;
        f
    }

    fn mesh(self, secondary: bool) -> Arc<MeshData> {
        let xy = [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]];
        let uv = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
        let positions = xy.into_iter().enumerate().map(|(i, [x, y])| {
            let pos = match self {
                Self::Identity => Vec3::new(x, y, 0.5),
                Self::Ortho => Vec3::new(x, y, -2.0),
                Self::Perspective => Vec3::new(2.0 * x, 2.0 * y, -2.0),
                Self::Slanted => {
                    let w = if i == 0 || i == 3 { 1.0 } else { 4.0 };
                    Vec3::new(x * w, y * w, -w)
                }
                Self::NearClip => {
                    let w = if i == 3 { 0.25 } else { 2.0 };
                    Vec3::new(x * w, y * w, -w)
                }
            };
            Vertex {
                position: pos,
                normal: Vec3::Z,
                uv: if secondary { [0.25, 0.25] } else { uv[i] },
            }
        });
        let mut mesh = MeshData::from_vertices_with_topology(
            positions.collect(),
            vec![0, 1, 2, 0, 2, 3],
            Topology::TriangleList,
        )
        .unwrap();
        if secondary {
            mesh.set_uv1(Some(uv.to_vec())).unwrap();
        }
        Arc::new(mesh)
    }
}

fn checker(size: u32, space: ColorSpace) -> Texture {
    let raw = (0..size)
        .flat_map(|y| {
            (0..size).flat_map(move |x| {
                let v = if (x + y).is_multiple_of(2) { 255 } else { 0 };
                [v, v, v, 255]
            })
        })
        .collect();
    Texture::new(size, size, raw)
        .unwrap()
        .with_color_space(space)
}

fn uniform(space: ColorSpace) -> Texture {
    let v = if space == ColorSpace::Srgb { 188 } else { 128 };
    Texture::new(1, 1, vec![v, v, v, 255])
        .unwrap()
        .with_color_space(space)
}

#[derive(Clone, Copy, Debug)]
enum Slot {
    Base,
    MaskedBase,
    EmissiveSecondary,
}

fn image(
    camera: Camera,
    slot: Slot,
    texture: Texture,
    transform: TextureTransform,
    workers: usize,
) -> SoftwareFramebuffer {
    let secondary = matches!(slot, Slot::EmissiveSecondary);
    let mut f = camera.frame();
    f.ambient = [0.0; 3];
    f.sun.color = [0.0; 3];
    let material = match slot {
        Slot::Base | Slot::MaskedBase => Material {
            unlit: true,
            texture: Some(Arc::new(texture)),
            base_color_uv: transform,
            alpha_cutoff: matches!(slot, Slot::MaskedBase).then_some(0.75),
            double_sided: true,
            ..Default::default()
        },
        Slot::EmissiveSecondary => Material {
            base_color: [0., 0., 0., 1.],
            emissive: [1.0; 3],
            emissive_texture: Some(Arc::new(texture.with_secondary_uv(true))),
            emissive_uv: transform,
            double_sided: true,
            ..Default::default()
        },
    };
    let node = Scene::new().add_root(Node::new("R43 mip oracle")).unwrap();
    f.draws.push(
        Draw::new(
            node,
            camera.mesh(secondary),
            Arc::new(material),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    let mut fb = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}

fn differing(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth(), "same exact geometry/depth");
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}

#[test]
fn opt_in_cpu_mip_minification_matches_an_independent_uniform_reference() {
    let mut failures = Vec::new();
    for camera in [
        Camera::Identity,
        Camera::Ortho,
        Camera::Perspective,
        Camera::Slanted,
        Camera::NearClip,
    ] {
        for space in [ColorSpace::Linear, ColorSpace::Srgb] {
            for phase in [0.5, 1.5] {
                for slot in [Slot::Base, Slot::EmissiveSecondary] {
                    // For the square W-constant controls, exactly four
                    // texels per pixel (eight on the varying-W controls).
                    let (size, scale) = match (camera, slot) {
                        (Camera::Slanted | Camera::NearClip, _) => (256, [4.0, 4.0]),
                        (_, Slot::EmissiveSecondary) => (16, [8.0, 8.0]),
                        _ => (128, [1.0, 1.0]),
                    };
                    let transform = TextureTransform {
                        offset: [phase / size as f32, 0.5 / size as f32],
                        scale,
                        rotation: 0.0,
                    };
                    let old = checker(size, space);
                    let legacy = image(camera, slot, old.clone(), transform, 1);
                    // Automatic surface minification is explicitly opted in.
                    // Existing with_mipmaps and direct samples remain level zero.
                    let requested = old.clone().with_cpu_mip_sampling(true);
                    let current = image(camera, slot, requested.clone(), transform, 1);
                    let worker = image(camera, slot, requested, transform, 4);
                    let desired = image(camera, slot, uniform(space), transform, 1);
                    let coverage = desired.depth().iter().filter(|&&d| d < 1.).count();
                    let legacy_diff = differing(&legacy, &desired);
                    let delta = differing(&current, &desired);
                    assert!(coverage > 200, "positive actual reference coverage");
                    assert!(
                        legacy_diff > coverage / 2,
                        "nonvacuous old alias separation"
                    );
                    assert_eq!(current, worker, "same requested worker 1/4 bytes/depth");
                    println!(
                        "R43_CPU_MIP_WITNESS camera={camera:?} slot={slot:?} space={space:?} phase={phase} coverage={coverage} legacy_diff={legacy_diff} reference_diff={delta} worker=exact"
                    );
                    if delta != 0 {
                        failures.push((camera, slot, space, phase, delta));
                    }
                }
            }
        }
    }
    println!(
        "R43_CPU_MIP_SUMMARY witnesses=40 differing={}",
        failures.len()
    );
    assert!(
        failures.is_empty(),
        "R43 missing CPU mip minification: {failures:?}"
    );
}

#[test]
fn stored_mipmaps_default_to_existing_level_zero_and_magnification_is_nonuniform() {
    for space in [ColorSpace::Linear, ColorSpace::Srgb] {
        for mode in [
            AddressMode::Repeat,
            AddressMode::ClampToEdge,
            AddressMode::MirrorRepeat,
        ] {
            let plain = checker(8, space).with_address_modes(mode, mode);
            let old = image(
                Camera::Identity,
                Slot::Base,
                plain.clone(),
                TextureTransform::default(),
                1,
            );
            let generated = image(
                Camera::Identity,
                Slot::Base,
                plain.clone().with_mipmaps(),
                TextureTransform::default(),
                4,
            );
            let opted = image(
                Camera::Identity,
                Slot::Base,
                plain.with_cpu_mip_sampling(true),
                TextureTransform::default(),
                4,
            );
            assert_eq!(
                old, opted,
                "magnification with explicit CPU sampling remains exact"
            );
            let desired = image(
                Camera::Identity,
                Slot::Base,
                uniform(space),
                TextureTransform::default(),
                1,
            );
            assert_eq!(old, generated);
            assert!(differing(&old, &desired) > 500, "positive magnified detail");
        }
    }
}

#[test]
fn direct_fractional_lod_uses_independent_decoded_levels_and_wrapping() {
    // Independently integrated 3x5 linear area footprint: actual R10 data,
    // but the two expected smaller levels below are authored separately.
    let rgba: Vec<u8> = (0..5)
        .flat_map(|y| {
            (0..3).flat_map(move |x| {
                [
                    [0, 60, 240][x],
                    [0, 20, 100, 180, 240][y],
                    if x == 2 || y == 4 { 255 } else { 0 },
                    (x * 50 + y * 25) as u8,
                ]
            })
        })
        .collect();
    let mut checked = 0;
    for u in [
        AddressMode::Repeat,
        AddressMode::MirrorRepeat,
        AddressMode::ClampToEdge,
    ] {
        for v in [
            AddressMode::Repeat,
            AddressMode::MirrorRepeat,
            AddressMode::ClampToEdge,
        ] {
            let make = |w, h, raw| {
                Texture::new(w, h, raw)
                    .unwrap()
                    .with_color_space(ColorSpace::Linear)
                    .with_address_modes(u, v)
            };
            let base = make(3, 5, rgba.clone());
            let l1 = make(1, 2, vec![100, 28, 85, 70, 100, 188, 153, 130]);
            let l2 = make(1, 1, vec![100, 108, 119, 100]);
            let tex = base.clone().with_cpu_mip_sampling(true);
            assert!(tex.cpu_mip_sampling());
            assert_eq!(tex.mip_levels(), 3);
            let disabled = tex.clone().with_cpu_mip_sampling(false);
            assert!(!disabled.cpu_mip_sampling());
            assert_eq!(disabled.mip_levels(), 3, "disable keeps chain");
            assert!(
                tex.cpu_mip_sampling(),
                "clone sampling policy is independent"
            );
            for uv in [[-1.23, -0.17], [-0.005, 1.03], [0.17, 0.62], [1.17, 2.36]] {
                let a = base.sample(uv);
                let b = l1.sample(uv);
                let c = l2.sample(uv);
                assert_eq!(tex.sample(uv), a);
                assert_eq!(tex.sample_lod(uv, 0.), a);
                assert_eq!(tex.sample_lod(uv, 1.), b);
                assert_eq!(tex.sample_lod(uv, 2.), c);
                assert_eq!(tex.sample_lod(uv, 100.), c);
                assert_eq!(
                    disabled.sample_lod(uv, 1.),
                    b,
                    "explicit query needs no automatic policy"
                );
                for invalid in [-1., f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
                    assert_eq!(tex.sample_lod(uv, invalid), a);
                }
                for (lod, p, q) in [(0.25_f32, a, b), (1.75, b, c)] {
                    let f = lod - lod.floor();
                    let expected: [f32; 4] = std::array::from_fn(|i| p[i] * (1. - f) + q[i] * f);
                    for (actual, want) in tex.sample_lod(uv, lod).into_iter().zip(expected) {
                        assert!((actual - want).abs() <= f32::EPSILON);
                    }
                }
                let nearest = tex.clone().with_filter(TextureFilter::Nearest);
                assert!(!nearest.cpu_mip_sampling());
                assert_eq!(nearest.sample_lod(uv, 2.5), nearest.sample(uv));
                assert_eq!(base.sample_lod(uv, 2.5), a, "no stored chain");
                checked += 1;
            }
        }
    }
    println!("R43_CPU_MIP_EXPLICIT npot_wrap_rows={checked}");
    assert_eq!(checked, 36);
}

#[test]
fn lod_interpolation_decodes_srgb_and_keeps_constant_alpha_and_compressed_fallback() {
    for alpha in [0, 1, 128, 254, 255] {
        for space in [ColorSpace::Linear, ColorSpace::Srgb] {
            let base = Texture::new(
                2,
                2,
                [
                    [0, 0, 0, alpha],
                    [255, 255, 255, alpha],
                    [255, 255, 255, alpha],
                    [0, 0, 0, alpha],
                ]
                .into_iter()
                .flatten()
                .collect(),
            )
            .unwrap()
            .with_color_space(space);
            let tex = base.clone().with_cpu_mip_sampling(true);
            let mip = Texture::new(
                1,
                1,
                vec![
                    if space == ColorSpace::Srgb { 188 } else { 128 },
                    if space == ColorSpace::Srgb { 188 } else { 128 },
                    if space == ColorSpace::Srgb { 188 } else { 128 },
                    alpha,
                ],
            )
            .unwrap()
            .with_color_space(space);
            for uv in [[0.25, 0.25], [0.63, 0.79], [-0.001, 1.37]] {
                let a = base.sample(uv);
                let b = mip.sample(uv);
                assert_eq!(tex.sample_lod(uv, 1.0), b);
                for lod in [0.125, 0.5, 0.875] {
                    let v = tex.sample_lod(uv, lod);
                    for k in 0..3 {
                        let expected = a[k] * (1. - lod) + b[k] * lod;
                        assert!((v[k] - expected).abs() <= f32::EPSILON);
                    }
                    assert_eq!(v[3].to_bits(), (f32::from(alpha) / 255.).to_bits());
                }
            }
        }
    }
    let compressed = Texture::from_compressed(
        4,
        4,
        CompressedFormat::Bc7RgbaUnorm,
        vec![CompressedMip {
            width: 4,
            height: 4,
            data: vec![0; 16],
        }],
    )
    .unwrap()
    .with_cpu_mip_sampling(true);
    assert!(!compressed.cpu_mip_sampling());
    assert_eq!(compressed.sample_lod([1.2, -0.3], 1.5), [1.0; 4]);
    let mut one = Texture::new(1, 1, vec![1, 2, 3, 128])
        .unwrap()
        .with_cpu_mip_sampling(true);
    assert!(!one.cpu_mip_sampling());
    one.generate_mipmaps();
    assert_eq!(one.mip_levels(), 1);
    assert_eq!(one.sample_lod([0.5, 0.5], 50.), one.sample([0.5, 0.5]));
}

#[test]
fn fractional_screen_lod_is_neither_level_zero_nor_the_last_mip() {
    // A 32-pixel projected square, 8x1 authored texture, U scale 6:
    // rho exactly 1.5 texels/pixel, LOD log2(1.5). The independently
    // authored first two expected level rows are nonconstant, so a
    // sampler hardwired to any integer level cannot pass this test.
    let bytes = [0_u8, 0, 0, 255, 64, 64, 128, 255];
    let data = bytes.into_iter().flat_map(|r| [r, r, r, 255]).collect();
    let base = Texture::new(8, 1, data)
        .unwrap()
        .with_color_space(ColorSpace::Linear);
    let tex = base.clone().with_cpu_mip_sampling(true);
    let transform = TextureTransform {
        offset: [1.0 / 32.0, 0.0],
        scale: [6.0, 1.0],
        rotation: 0.0,
    };
    let actual = image(Camera::Identity, Slot::Base, tex, transform, 4);
    let repeat_sample = |row: &[u8], uv: f64| {
        let x = uv * row.len() as f64 - 0.5;
        let i = x.floor() as i64;
        let f = x - x.floor();
        let get = |i: i64| f64::from(row[i.rem_euclid(row.len() as i64) as usize]) / 255.;
        get(i) * (1. - f) + get(i + 1) * f
    };
    let display = |v: f64| {
        let encoded = if v <= 0.003_130_8 {
            12.92 * v
        } else {
            1.055 * v.powf(1.0 / 2.4) - 0.055
        };
        (encoded.clamp(0.0, 1.0) * 255.).round() as u8
    };
    let mip1 = [0_u8, 128, 64, 192];
    let f = 1.5_f64.log2();
    let mut different_lower = 0;
    let mut different_upper = 0;
    let mut all = 0;
    for y in 16..48 {
        for x in 16..48 {
            let uv = (x as f64 - 16.0 + 0.5) * 6.0 / 32.0 + 1.0 / 32.0;
            let a = repeat_sample(&bytes, uv);
            let b = repeat_sample(&mip1, uv);
            let expected = display(a * (1. - f) + b * f);
            let p = actual.pixels()[y * SIZE as usize + x];
            assert_eq!(actual.depth()[y * SIZE as usize + x], 0.5);
            assert_eq!(
                p,
                [expected, expected, expected, 255],
                "fractional LOD pixel ({x},{y})"
            );
            different_lower += usize::from(expected != display(a));
            different_upper += usize::from(expected != display(b));
            all += 1;
        }
    }
    assert_eq!(all, 1024);
    assert!(different_lower > 500 && different_upper > 500);
    println!(
        "R43_CPU_MIP_FRACTIONAL coverage={all} lower_separation={different_lower} upper_separation={different_upper}"
    );

    // On the rectangular texture, rotation is not LOD-invariant:
    // swapping the derivative axes sends scale 6 to the 1-texel V
    // axis and scale 1 to the 8-texel U axis; rho=0.25. This must
    // match the exact transformed level-zero image, unlike the
    // unrotated 1.5-texel footprint above.
    let rotated = TextureTransform {
        rotation: core::f32::consts::FRAC_PI_2,
        ..transform
    };
    let legacy = image(Camera::Identity, Slot::Base, base.clone(), rotated, 1);
    let requested = image(
        Camera::Identity,
        Slot::Base,
        base.with_cpu_mip_sampling(true),
        rotated,
        4,
    );
    assert_eq!(legacy, requested);
    assert!(differing(&actual, &requested) > 500);
    println!("R43_CPU_MIP_RECT_ROTATION rho_unrotated=1.5 rho_rotated=0.25 level_zero_exact=true");
}

#[test]
fn explicit_cpu_mips_do_not_change_nearest_or_masked_base_coverage() {
    let space = ColorSpace::Linear;
    let phase = TextureTransform {
        offset: [0.5 / 128.0, 0.5 / 128.0],
        ..Default::default()
    };
    let nearest = checker(128, space).with_filter(TextureFilter::Nearest);
    let a = image(Camera::Identity, Slot::Base, nearest.clone(), phase, 1);
    let b = image(
        Camera::Identity,
        Slot::Base,
        nearest.with_cpu_mip_sampling(true),
        phase,
        4,
    );
    assert_eq!(a, b);
    let raw = (0..128_u32)
        .flat_map(|y| {
            (0..128).flat_map(move |x| {
                [
                    255,
                    255,
                    255,
                    if (x + y).is_multiple_of(2) { 255 } else { 0 },
                ]
            })
        })
        .collect();
    let alpha = Texture::new(128, 128, raw).unwrap().with_color_space(space);
    for (p, expected_coverage) in [(0.5, 1024), (1.5, 0)] {
        let transform = TextureTransform {
            offset: [p / 128., 0.5 / 128.],
            ..Default::default()
        };
        let mask = image(
            Camera::Identity,
            Slot::MaskedBase,
            alpha.clone(),
            transform,
            1,
        );
        let requested = image(
            Camera::Identity,
            Slot::MaskedBase,
            alpha.clone().with_cpu_mip_sampling(true),
            transform,
            4,
        );
        assert_eq!(mask, requested);
        assert_eq!(
            mask.depth().iter().filter(|&&v| v < 1.).count(),
            expected_coverage
        );
        println!("R43_CPU_MIP_MASK phase={p} coverage={expected_coverage} exact=true");
    }
}

#[derive(Clone, Copy, Debug)]
enum PbrMap {
    Normal,
    MetallicRoughness,
    OcclusionSecondary,
}

fn pbr_image(
    slot: PbrMap,
    texture: Texture,
    transform: TextureTransform,
    workers: usize,
) -> SoftwareFramebuffer {
    let mut f = Camera::Identity.frame();
    let tex = Arc::new(texture);
    let mut m = Material {
        base_color: [0.8, 0.62, 0.42, 1.],
        roughness: 0.75,
        metallic: 0.8,
        double_sided: true,
        ..Default::default()
    };
    match slot {
        PbrMap::Normal => {
            m.shading_model = ShadingModel::Normal;
            m.normal_texture = Some(tex);
            m.normal_uv = transform;
        }
        PbrMap::MetallicRoughness => {
            m.metallic_roughness_texture = Some(tex);
            m.metallic_roughness_uv = transform;
        }
        PbrMap::OcclusionSecondary => {
            f.sun.color = [0.; 3];
            f.ambient = [0.5; 3];
            m.occlusion_texture = Some(Arc::new((*tex).clone().with_secondary_uv(true)));
            m.occlusion_uv = transform;
        }
    }
    let node = Scene::new().add_root(Node::new("PBR mip slot")).unwrap();
    f.draws.push(
        Draw::new(
            node,
            Camera::Identity.mesh(matches!(slot, PbrMap::OcclusionSecondary)),
            Arc::new(m),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    let mut fb = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}

#[test]
fn normal_metallic_roughness_and_secondary_ao_use_their_own_transformed_footprint() {
    // Texture 16x16 on a 32x32 square would magnify with identity UV,
    // but the actual per-slot UV scale 8 minifies by 4 in each axis.
    // Rotation changes the direction, not the footprint magnitude.
    for (slot, a, b, average) in [
        (
            PbrMap::Normal,
            [128, 128, 255, 255],
            [255, 128, 128, 255],
            [192, 128, 192, 255],
        ),
        (
            PbrMap::MetallicRoughness,
            [255, 32, 32, 255],
            [255, 224, 224, 255],
            [255, 128, 128, 255],
        ),
        (
            PbrMap::OcclusionSecondary,
            [32, 255, 255, 255],
            [224, 255, 255, 255],
            [128, 255, 255, 255],
        ),
    ] {
        for rotation in [0., core::f32::consts::FRAC_PI_2] {
            let raw = (0..16_u32)
                .flat_map(|y| {
                    (0..16).flat_map(move |x| if (x + y).is_multiple_of(2) { a } else { b })
                })
                .collect();
            let base = Texture::new(16, 16, raw)
                .unwrap()
                .with_color_space(ColorSpace::Linear);
            let desired = Texture::new(1, 1, average.to_vec())
                .unwrap()
                .with_color_space(ColorSpace::Linear);
            let transform = TextureTransform {
                offset: [0.5 / 16., 0.5 / 16.],
                scale: [8., 8.],
                rotation,
            };
            let old = pbr_image(slot, base.clone(), transform, 1);
            let got = pbr_image(slot, base.clone().with_cpu_mip_sampling(true), transform, 1);
            let workers = pbr_image(slot, base.with_cpu_mip_sampling(true), transform, 4);
            let reference = pbr_image(slot, desired, transform, 1);
            let separation = differing(&old, &reference);
            assert!(
                separation > 500,
                "{slot:?} nonvacuous positive separation {separation}"
            );
            let delta = differing(&got, &reference);
            assert_eq!(delta, 0, "{slot:?} rotation {rotation}");
            assert_eq!(got, workers);
            println!(
                "R43_CPU_MIP_PBR slot={slot:?} rotation={rotation} legacy_diff={separation} reference_diff={delta} worker=exact"
            );
        }
    }
}
