//! Exact same-device generic/specialized color, submission, depth-visible and
//! eligibility controls. A test-only selector never changes the public API.
use super::*;
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Material, ShadingModel, SkinPalette, Texture, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [81, 63];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

fn plain(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    }
}
fn scene() -> (Scene, Frame) {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    (Scene::new(), frame)
}
fn plane(size: f32) -> Arc<MeshData> {
    Arc::new(MeshData::plane(size, size).unwrap())
}
fn add(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: &Arc<MeshData>,
    material: Material,
    model: Mat4,
) {
    let id = scene.add_root(Node::new("R44 witness")).unwrap();
    frame
        .draws
        .push(Draw::new(id, mesh.clone(), Arc::new(material), model).unwrap());
}
fn offset(x: f32, y: f32, z: f32) -> Mat4 {
    Mat4::from_translation(Vec3::new(x, y, z))
}
fn pixel(image: &crate::RenderedImage, x: u32, y: u32) -> [u8; 4] {
    image.rgba.as_chunks::<4>().0[(y * SIZE[0] + x) as usize]
}
fn red() -> Material {
    plain([1.0, 0.0, 0.0, 1.0])
}
fn blue() -> Material {
    plain([0.0, 0.0, 1.0, 1.0])
}

struct Case {
    name: &'static str,
    frame: Frame,
    expected_fast_draws: u32,
    expected_color_draws: Option<u32>,
    check: fn(&crate::RenderedImage),
}
fn seen(image: &crate::RenderedImage) {
    assert!(
        image
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .any(|p| p[..3] != [0; 3])
    );
}
fn cases() -> Vec<Case> {
    let mut out = Vec::new();
    let mesh = plane(0.875);
    let (mut s, mut f) = scene();
    add(&mut s, &mut f, &mesh, red(), offset(0.0, 0.0, 0.25));
    add(&mut s, &mut f, &mesh, blue(), offset(0.0, 0.0, 0.25));
    add(&mut s, &mut f, &mesh, blue(), offset(0.0, 0.0, 0.75));
    add(
        &mut s,
        &mut f,
        &mesh,
        Material {
            unlit: false,
            shading_model: ShadingModel::Unlit,
            ..plain([0.0, 1.0, 0.0, 1.0])
        },
        offset(0.75, 0.0, 0.25),
    );
    out.push(Case {
        name: "same_key_tie_depth",
        frame: f,
        expected_fast_draws: 1,
        expected_color_draws: Some(1),
        check: |im| {
            assert_eq!(pixel(im, 40, 31), [255, 0, 0, 255]);
            assert_eq!(pixel(im, 72, 31), [0, 255, 0, 255]);
        },
    });

    for (name, varying) in [
        ("signed_varying_alpha", true),
        ("negative_constant_alpha", false),
    ] {
        let (mut s, mut f) = scene();
        let base = MeshData::plane(1.125, 1.125).unwrap();
        let colors = base
            .vertices()
            .iter()
            .map(|v| {
                let right = varying && v.position.x > 0.0;
                [
                    1.0,
                    if right { 0.25 } else { 0.75 },
                    1.0,
                    if right { 1.0 } else { -1.0 },
                ]
            })
            .collect();
        let tinted = Arc::new(base.with_colors(colors).unwrap());
        add(
            &mut s,
            &mut f,
            &tinted,
            plain([1.0, 0.5, 0.0, 1.0]),
            offset(0.0, 0.0, 0.25),
        );
        add(
            &mut s,
            &mut f,
            &plane(1.125),
            blue(),
            offset(0.0, 0.0, 0.75),
        );
        out.push(Case {
            name,
            frame: f,
            expected_fast_draws: 2,
            expected_color_draws: Some(2),
            check: if varying {
                |im| {
                    assert_eq!(pixel(im, 25, 31), [0, 0, 255, 255]);
                    let p = pixel(im, 55, 31);
                    assert_eq!([p[0], p[2], p[3]], [255, 0, 255]);
                    assert!(p[1] > 0 && p[1] < 255);
                }
            } else {
                |im| {
                    assert_eq!(pixel(im, 25, 31), [0, 0, 255, 255]);
                    assert_eq!(pixel(im, 55, 31), [0, 0, 255, 255]);
                }
            },
        });
    }

    let (mut s, mut f) = scene();
    add(&mut s, &mut f, &mesh, red(), offset(-0.5, 0.0, 0.25));
    add(
        &mut s,
        &mut f,
        &mesh,
        blue(),
        offset(0.5, 0.0, 0.25) * Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0)),
    );
    out.push(Case {
        name: "mirrored_cull",
        frame: f,
        expected_fast_draws: 2,
        expected_color_draws: Some(2),
        check: |im| {
            assert_eq!(pixel(im, 20, 31), [255, 0, 0, 255]);
            assert_eq!(pixel(im, 60, 31), [0, 0, 255, 255]);
        },
    });

    let (mut s, mut f) = scene();
    let posed = MeshData::plane(0.625, 0.625).unwrap();
    let n = posed.vertices().len();
    let posed = Arc::new(
        posed
            .with_skinning(vec![[0; 4]; n], vec![[1.0, 0.0, 0.0, 0.0]; n])
            .unwrap()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0.5, 0.0, 0.0]; n],
                ..Default::default()
            }])
            .unwrap(),
    );
    f.skin_palettes
        .push(SkinPalette::new(vec![offset(0.25, 0.0, 0.0)]));
    add(&mut s, &mut f, &posed, red(), offset(0.0, 0.0, 0.25));
    f.draws[0] = f.draws[0]
        .clone()
        .with_skin(0)
        .with_morph_weights(vec![0.5]);
    out.push(Case {
        name: "morph_skin",
        frame: f,
        expected_fast_draws: 1,
        expected_color_draws: Some(1),
        check: |im| {
            assert_eq!(pixel(im, 40, 31), [0, 0, 0, 255]);
            assert_eq!(pixel(im, 60, 31), [255, 0, 0, 255]);
        },
    });

    // Real homogeneous near clipping with a varying-W triangle. Use independent
    // nonempty/not-full coverage controls, then compare every resolved byte.
    let mut s = Scene::new();
    let projection =
        Mat4::perspective_rh_zo(1.0, SIZE[0] as f32 / SIZE[1] as f32, 0.1, 10.0).unwrap();
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    let clip = Arc::new(
        MeshData::from_vertices(
            vec![
                Vertex {
                    position: Vec3::new(-0.2, -0.2, -0.5),
                    normal: Vec3::Z,
                    uv: [0.0, 0.0],
                },
                Vertex {
                    position: Vec3::new(0.2, -0.2, -0.5),
                    normal: Vec3::Z,
                    uv: [1.0, 0.0],
                },
                Vertex {
                    position: Vec3::new(0.0, 0.025, -0.05),
                    normal: Vec3::Z,
                    uv: [0.5, 1.0],
                },
            ],
            vec![0, 1, 2],
        )
        .unwrap(),
    );
    add(&mut s, &mut f, &clip, red(), Mat4::IDENTITY);
    out.push(Case {
        name: "near_clipped_perspective",
        frame: f,
        expected_fast_draws: 1,
        expected_color_draws: Some(1),
        check: |im| {
            let count = im
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|p| p[0] != 0)
                .count();
            assert!(count > 100 && count < (SIZE[0] * SIZE[1]) as usize);
        },
    });

    // The color specialization may share records with selection and CSM;
    // both other passes must still use their original fragment entry points.
    let (mut s, mut f) = scene();
    f.csm = Some(tria_render::CsmSettings {
        cascade_count: 1,
        resolution: 32,
        ..Default::default()
    });
    f.post_process.outline_width = 2.0;
    f.post_process.outline_color = [0.0, 1.0, 0.0, 1.0];
    add(&mut s, &mut f, &mesh, red(), offset(0.0, 0.0, 0.25));
    f.draws[0].selected = true;
    out.push(Case {
        name: "selected_shadow",
        frame: f,
        expected_fast_draws: 1,
        expected_color_draws: Some(1),
        check: |im| {
            assert_eq!(pixel(im, 40, 31), [255, 0, 0, 255]);
            assert!(im.rgba.as_chunks::<4>().0.iter().any(|p| p[1] > 0));
            assert!(im.stats.shadow_draws > 0);
        },
    });

    for (name, material) in [
        (
            "mixed_lit",
            Material {
                unlit: false,
                shading_model: ShadingModel::Standard,
                ..blue()
            },
        ),
        (
            "mixed_explicit_mask_zero",
            Material {
                alpha_cutoff: Some(0.0),
                ..blue()
            },
        ),
        (
            "mixed_other_flag",
            Material {
                sheen_color: [0.1; 3],
                ..blue()
            },
        ),
    ] {
        let (mut s, mut f) = scene();
        add(&mut s, &mut f, &mesh, red(), offset(-0.5, 0.0, 0.25));
        add(&mut s, &mut f, &mesh, material, offset(0.5, 0.0, 0.25));
        out.push(Case {
            name,
            frame: f,
            expected_fast_draws: 0,
            expected_color_draws: Some(1),
            check: |im| {
                assert_eq!(pixel(im, 20, 31), [255, 0, 0, 255]);
                assert_ne!(pixel(im, 60, 31), [0, 0, 0, 255]);
            },
        });
    }

    for (i, name) in [
        "texture_base",
        "texture_normal",
        "texture_mr",
        "texture_ao",
        "texture_emissive",
    ]
    .into_iter()
    .enumerate()
    {
        let white = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
        let mut material = red();
        let slot = match i {
            0 => &mut material.texture,
            1 => &mut material.normal_texture,
            2 => &mut material.metallic_roughness_texture,
            3 => &mut material.occlusion_texture,
            _ => &mut material.emissive_texture,
        };
        *slot = Some(white);
        let (mut s, mut f) = scene();
        add(&mut s, &mut f, &mesh, material, offset(0.0, 0.0, 0.25));
        out.push(Case {
            name,
            frame: f,
            expected_fast_draws: 0,
            expected_color_draws: Some(1),
            check: |im| {
                assert_eq!(pixel(im, 40, 31), [255, 0, 0, 255]);
            },
        });
    }
    for (name, material) in [
        (
            "mask_only_zero",
            Material {
                alpha_cutoff: Some(0.0),
                ..red()
            },
        ),
        (
            "mask_only_half",
            Material {
                alpha_cutoff: Some(0.5),
                ..red()
            },
        ),
        (
            "blend",
            Material {
                blend: true,
                ..plain([1.0, 0.0, 0.0, 0.5])
            },
        ),
        (
            "transmission",
            Material {
                transmission: 0.5,
                ..red()
            },
        ),
    ] {
        let (mut s, mut f) = scene();
        add(&mut s, &mut f, &mesh, material, offset(0.0, 0.0, 0.25));
        out.push(Case {
            name,
            frame: f,
            expected_fast_draws: 0,
            expected_color_draws: Some(1),
            check: seen,
        });
    }
    out
}

#[test]
#[ignore = "actual software Vulkan adapter required; use explicit Vulkan ICD in the native gate"]
fn r44_unlit_opaque_specialization_preserves_exact_images_and_batches() {
    let cases = cases();
    assert_eq!(cases.len(), 19);
    let mut red_cases = 0;
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .expect("real requested GPU adapter");
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.effective_samples, samples);
        assert_eq!(gpu.adapter.backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter.device_type, wgpu::DeviceType::Cpu);
        println!(
            "R44_UNLIT_ADAPTER {tier:?} samples={samples} {:?}",
            gpu.adapter
        );
        for case in &cases {
            case.frame.validate().unwrap();
            gpu.r44_force_general_unlit = true;
            gpu.r44_unlit_draws = 0;
            let _warm = gpu.render_to_rgba(&case.frame, SIZE[0], SIZE[1]).unwrap();
            let reference = gpu.render_to_rgba(&case.frame, SIZE[0], SIZE[1]).unwrap();
            assert_eq!(gpu.r44_unlit_draws, 0);
            (case.check)(&reference);
            assert_eq!(reference.rgba.len(), (SIZE[0] * SIZE[1] * 4) as usize);
            assert_eq!(
                reference.stats.mesh_uploads + reference.stats.texture_uploads,
                0
            );
            if let Some(count) = case.expected_color_draws {
                assert_eq!(reference.stats.color_draws, count, "{}", case.name);
            }
            gpu.r44_force_general_unlit = false;
            gpu.r44_unlit_draws = 0;
            let actual = gpu.render_to_rgba(&case.frame, SIZE[0], SIZE[1]).unwrap();
            assert_eq!(actual.rgba, reference.rgba, "{}: full RGBA", case.name);
            assert_eq!(
                actual.stats, reference.stats,
                "{}: full submission/cache stats",
                case.name
            );
            let got = gpu.r44_unlit_draws;
            let expected = case.expected_fast_draws;
            println!(
                "R44_UNLIT_CASE {tier:?} samples={samples} name={} specialized={got} expected={expected} rgba_exact=true stats_exact=true color_draws={} instances={}",
                case.name, actual.stats.color_draws, actual.stats.instances
            );
            if got != expected {
                red_cases += 1;
            }
            gpu.check_errors().unwrap();
        }
    }
    println!(
        "R44_UNLIT_SUMMARY modes=3 cases={} differing={red_cases}",
        cases.len() * 3
    );
    assert_eq!(
        red_cases, 0,
        "R44 missing opaque untextured unlit specialization"
    );
}

// 16x16 cells, each 16 pixels wide/high; each 8x8 solid square has exact
// integer screen edges and therefore full MSAA coverage.
const TABLE_SIZE: u32 = 256;
const TABLE_GROUPS: usize = 6;
// Binary-exact linear/HDR values whose IEC sRGB transfer avoids
// byte-rounding half thresholds by >0.34 byte. The independent oracle
// remains exact without depending on the backend's approximation at 0.5.
const TABLE_LINEAR: [f32; 7] = [0.0, 0.125, 0.1875, 0.25, 0.625, 0.6875, 1.0];
const TABLE_SRGB: [u8; 7] = [0, 99, 120, 137, 207, 216, 255];

struct TableCase {
    name: &'static str,
    frame: Frame,
    expected: Vec<u8>,
    per_group: usize,
    reversed: bool,
    phase: usize,
}

impl TableCase {
    fn new(
        name: &'static str,
        meshes: &[Arc<MeshData>; TABLE_GROUPS],
        per_group: usize,
        reversed: bool,
        phase: usize,
    ) -> Self {
        let (mut s, mut f) = scene();
        let mut expected = [0, 0, 0, 255].repeat((TABLE_SIZE * TABLE_SIZE) as usize);
        for g in 0..TABLE_GROUPS {
            let group = if reversed { TABLE_GROUPS - 1 - g } else { g };
            // Encounter ineligible MASK only last in every generic group.
            let eligible = (group + phase).is_multiple_of(2);
            for j in 0..per_group {
                let within = if reversed { per_group - 1 - j } else { j };
                let cell = group * 32 + within;
                // Unique nonblack RGB in every used row, edited palette.
                let code = 1 + (cell + phase * 37) % 342;
                let digits = [code % 7, code / 7 % 7, code / 49];
                let color = digits.map(|d| TABLE_LINEAR[d]);
                let srgb = digits.map(|d| TABLE_SRGB[d]);
                let mut m = plain([color[0], color[1], color[2], 1.0]);
                m.double_sided = group % 3 == 1;
                if !eligible && j == per_group - 1 {
                    m.alpha_cutoff = Some(0.0);
                }
                let x = (cell % 16) as u32 * 16 + 8;
                let y = (cell / 16) as u32 * 16 + 8;
                let mut model = offset(x as f32 / 128.0 - 1.0, 1.0 - y as f32 / 128.0, 0.25);
                if group % 3 == 2 {
                    // Mirrored, identical screen square.
                    model = model * Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0));
                }
                add(&mut s, &mut f, &meshes[group], m, model);
                for py in y - 4..y + 4 {
                    for px in x - 4..x + 4 {
                        let start = ((py * TABLE_SIZE + px) * 4) as usize;
                        expected[start..start + 4]
                            .copy_from_slice(&[srgb[0], srgb[1], srgb[2], 255]);
                    }
                }
            }
        }
        Self {
            name,
            frame: f,
            expected,
            per_group,
            reversed,
            phase,
        }
    }

    fn check_prepared(&self, gpu: &Renderer) -> usize {
        let p = Prepared::new(
            &self.frame,
            gpu.options.shadow_size,
            TABLE_SIZE,
            TABLE_SIZE,
            gpu.format.is_srgb(),
            gpu.tier() == RenderTier::WebGpuFull,
            gpu.hdr_format == TextureFormat::Rgba8Unorm,
        )
        .unwrap();
        let count = TABLE_GROUPS * self.per_group;
        assert_eq!(p.draw_records.len(), count);
        assert_eq!(p.materials.len(), count);
        assert_eq!(p.batches.len(), TABLE_GROUPS);
        for (g, batch) in p.batches.iter().enumerate() {
            let group = if self.reversed {
                TABLE_GROUPS - 1 - g
            } else {
                g
            };
            let start = (g * self.per_group) as u32;
            assert_eq!(batch.range, start..start + self.per_group as u32);
            assert_eq!(batch.key.double_sided, group % 3 != 0);
            assert_eq!(batch.key.textures, [0; 5]);
            assert!(!batch.flat && !batch.transparent);
            assert_eq!(
                batch.untextured_unlit_opaque,
                (group + self.phase).is_multiple_of(2)
            );
        }
        for (i, (record, draw)) in p.draw_records.iter().zip(&self.frame.draws).enumerate() {
            assert_eq!(record.meta[0] as usize, i);
            assert_eq!(p.materials[i].base_color, draw.material.base_color);
        }
        let next_row_materials = (0..count)
            .filter(|i| i * 15 >= crate::shader_compose::DATA_TEX_WIDTH as usize)
            .count();
        assert_eq!(
            next_row_materials,
            if self.per_group == 32 { 55 } else { 0 }
        );
        next_row_materials
    }
}

// Avoid a multi-megabyte test panic: every pixel is still compared, with a concise first-difference report.
fn table_exact(actual: &[u8], expected: &[u8], label: &str) {
    assert_eq!(actual.len(), expected.len(), "{label} length");
    let mut bad = actual
        .as_chunks::<4>()
        .0
        .iter()
        .zip(expected.as_chunks::<4>().0)
        .enumerate()
        .filter(|(_, (a, b))| a != b);
    if let Some((i, (a, b))) = bad.next() {
        panic!(
            "{label}: {} different pixels, first ({}, {}) actual={a:?} expected={b:?}",
            1 + bad.count(),
            i % TABLE_SIZE as usize,
            i / TABLE_SIZE as usize
        );
    }
}

#[test]
#[ignore = "actual software Vulkan adapter required; use explicit Vulkan ICD in the native gate"]
fn r44_unlit_material_table_rollover_and_batch_transitions() {
    // Same live meshes and old Frames across table growth, flips, reorder,
    // recolor, shrink and replay. Retain old Frame ownership, no cache clear.
    let meshes = std::array::from_fn(|_| plane(0.0625));
    let small = TableCase::new("small", &meshes, 4, false, 0);
    let large = TableCase::new("grow", &meshes, 32, false, 0);
    let switched = TableCase::new("swap_reorder_recolor", &meshes, 32, true, 1);
    let shrink = TableCase::new("shrink_mixed", &meshes, 4, true, 1);
    let sequence = [&small, &large, &switched, &shrink, &large, &switched];
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .expect("real requested GPU adapter");
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.effective_samples, samples);
        assert_eq!(gpu.adapter.backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter.device_type, wgpu::DeviceType::Cpu);
        assert_eq!(gpu.hdr_format, TextureFormat::Rgba16Float);
        if force_tier1 {
            assert!(!gpu.supports_first_instance);
            assert!(matches!(
                gpu.cache.frame_data,
                FrameDataStore::DataTextures(_)
            ));
        } else {
            assert!(matches!(
                gpu.cache.frame_data,
                FrameDataStore::StorageBuffers(_)
            ));
        }
        println!(
            "R44_TABLE_ADAPTER {tier:?} samples={samples} first_instance={} {:?}",
            gpu.supports_first_instance, gpu.adapter
        );
        for (step, case) in sequence.iter().enumerate() {
            let next_row = case.check_prepared(&gpu);
            let instances = (TABLE_GROUPS * case.per_group) as u32;
            // Actual normal render immediately after prior frame/reallocation.
            gpu.r44_force_general_unlit = false;
            let first = gpu
                .render_to_rgba(&case.frame, TABLE_SIZE, TABLE_SIZE)
                .unwrap();
            assert_eq!(gpu.r44_unlit_draws, 3, "{} first", case.name);
            assert_eq!(first.stats.instances, instances);
            assert_eq!(first.stats.color_draws, TABLE_GROUPS as u32);
            assert_eq!(
                first.stats.mesh_uploads,
                if step == 0 { TABLE_GROUPS as u32 } else { 0 }
            );
            assert_eq!(first.stats.texture_uploads, 0);
            gpu.r44_force_general_unlit = true;
            let reference = gpu
                .render_to_rgba(&case.frame, TABLE_SIZE, TABLE_SIZE)
                .unwrap();
            assert_eq!(gpu.r44_unlit_draws, 0);
            table_exact(
                &first.rgba,
                &reference.rgba,
                "first/forced generic full RGBA",
            );
            println!(
                "R44_TABLE_DIAGNOSTIC {tier:?} samples={samples} step={step} first_generic_exact=true"
            );
            table_exact(&first.rgba, &case.expected, "first full analytical RGBA");
            table_exact(
                &reference.rgba,
                &case.expected,
                "generic full analytical RGBA",
            );
            gpu.r44_force_general_unlit = false;
            let actual = gpu
                .render_to_rgba(&case.frame, TABLE_SIZE, TABLE_SIZE)
                .unwrap();
            assert_eq!(gpu.r44_unlit_draws, 3, "{} repeated", case.name);
            table_exact(
                &actual.rgba,
                &reference.rgba,
                "repeat/forced generic full RGBA",
            );
            table_exact(&actual.rgba, &first.rgba, "first/repeat full RGBA");
            assert_eq!(actual.stats, reference.stats);
            assert_eq!(actual.stats.mesh_uploads + actual.stats.texture_uploads, 0);
            let colored = actual
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|p| p[..3] != [0; 3])
                .count();
            assert_eq!(colored, instances as usize * 64);
            gpu.check_errors().unwrap();
            println!(
                "R44_TABLE_CASE {tier:?} samples={samples} step={step} name={} materials={instances} next_row={next_row} specialized=3 color_draws={} colored={colored} analytic_exact=true generic_exact=true stats_exact=true first_mesh_uploads={}",
                case.name, actual.stats.color_draws, first.stats.mesh_uploads
            );
        }
    }
    println!("R44_TABLE_SUMMARY modes=3 steps=18 actual_renders=54");
}
