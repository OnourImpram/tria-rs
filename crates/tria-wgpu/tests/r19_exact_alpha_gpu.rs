//! Actual-adapter audit of the strict glTF MASK threshold. A mathematically
//! constant alpha stays visible at equality, and an immediately higher cutoff
//! must discard (no epsilon). Varying sources must still vary spatially.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, LineStyle, Material, Texture, TextureFilter,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, Renderer};

const W: u32 = 192;
const H: u32 = 144;

fn triangle(tilted: bool, alpha: Option<[f32; 3]>) -> MeshData {
    let positions = if tilted {
        [
            Vec3::new(-1., -1., -1.),
            Vec3::new(1., -1., 1.),
            Vec3::new(0., 1., -0.2),
        ]
    } else {
        [
            Vec3::new(-1., -1., 0.),
            Vec3::new(1., -1., 0.),
            Vec3::new(0., 1., 0.),
        ]
    };
    let uv = [[0., 0.], [1., 0.], [0.5, 1.]];
    let mut mesh = MeshData::from_vertices(
        positions
            .into_iter()
            .zip(uv)
            .map(|(position, uv)| Vertex {
                position,
                normal: Vec3::Z,
                uv,
            })
            .collect(),
        vec![0, 1, 2],
    )
    .unwrap();
    if let Some(alpha) = alpha {
        mesh.set_colors(Some(alpha.map(|a| [1., 1., 1., a]).to_vec()))
            .unwrap();
    }
    mesh
}

fn fitted(mesh: &MeshData) -> Frame {
    // Match the camera of the minimal GLB `check_glb` CPU reproducer.
    let bounds = mesh.bounds().unwrap();
    let r = bounds.half_extents().length();
    let target = bounds.center();
    let eye = target + Vec3::new(0.87, 0.48, 2.44) * r;
    let view = Mat4::look_at_rh(eye, target, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.94, 4. / 3., r * 0.02, r * 6.).unwrap();
    let mut frame = Frame::new(projection.mul_mat4(view), eye);
    frame.clear = [0.; 4];
    frame
}

fn solid_texture(alpha: u8) -> Arc<Texture> {
    Arc::new(Texture::new(2, 2, [255, 255, 255, alpha].repeat(4)).unwrap())
}

fn draw(mesh: MeshData, material: Material, model: Mat4) -> Draw {
    Draw::new(
        Scene::new().add_root(Node::new("alpha threshold")).unwrap(),
        Arc::new(mesh),
        Arc::new(material),
        model,
    )
    .unwrap()
}

fn mask_material(factor: f32, texture: Option<Arc<Texture>>) -> Material {
    Material {
        base_color: [1., 0., 0., factor],
        texture,
        unlit: true,
        double_sided: true,
        ..Default::default()
    }
}

fn read(gpu: &mut Renderer, frame: &Frame) -> Vec<u8> {
    gpu.render_to_rgba(frame, W, H).unwrap().rgba
}

fn masked(gpu: &mut Renderer, frame: &mut Frame, cutoff: f32) -> Vec<u8> {
    Arc::make_mut(&mut frame.draws.last_mut().unwrap().material).alpha_cutoff = Some(cutoff);
    read(gpu, frame)
}

fn covered(rgba: &[u8]) -> usize {
    rgba.as_chunks::<4>().0.iter().filter(|p| p[0] > 0).count()
}

fn differing(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}

fn sample(rgba: &[u8], x: u32, y: u32) -> &[u8] {
    let i = (4 * (y * W + x)) as usize;
    &rgba[i..i + 4]
}

fn constant_case(
    gpu: &mut Renderer,
    frame: &mut Frame,
    label: &str,
    alpha: f32,
    failures: &mut Vec<String>,
) {
    let mut empty = frame.clone();
    empty.draws.clear();
    let blank = read(gpu, &empty);
    let lower = masked(gpu, frame, alpha * 0.5);
    let equal = masked(gpu, frame, alpha);
    let above = masked(gpu, frame, alpha.next_up());
    assert!(
        covered(&lower) > 200,
        "nonblank lower-cutoff control {label}"
    );
    let missing = differing(&lower, &equal);
    let leaked = differing(&blank, &above);
    let row = format!(
        "{} {label} alpha={alpha:?}: covered lower/equal/above={}/{}/{}; equal differs={missing}, next_up leaks={leaked}",
        gpu.backend_label(),
        covered(&lower),
        covered(&equal),
        covered(&above)
    );
    eprintln!("{row}");
    if missing != 0 || leaked != 0 {
        failures.push(row);
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn exact_constant_alpha_mask_threshold_with_varying_controls() {
    let mut failures = Vec::new();
    for (force_tier1, samples) in [(false, 1), (false, 4), (true, 1)] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: samples,
            force_tier1,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        for tilted in [false, true] {
            for (label, factor, vertex, texel, alpha) in [
                ("default vertex and texture alpha", 1., None, None, 1.),
                ("factor alpha half", 0.5, None, None, 0.5),
                ("explicit vertex alpha one", 1., Some([1.; 3]), None, 1.),
                ("constant vertex alpha half", 1., Some([0.5; 3]), None, 0.5),
                ("opaque texture alpha", 1., None, Some(255), 1.),
                ("opaque texture with half factor", 0.5, None, Some(255), 0.5),
                ("constant RGBA8 alpha 128", 1., None, Some(128), 128. / 255.),
                (
                    "constant RGBA8 alpha 128 with half factor",
                    0.5,
                    None,
                    Some(128),
                    (128. / 255.) * 0.5,
                ),
                (
                    "constant RGBA8 alpha 128 with half vertex alpha",
                    1.,
                    Some([0.5; 3]),
                    Some(128),
                    (128. / 255.) * 0.5,
                ),
                (
                    "constant RGBA8 alpha 17, factor and vertex 0.1 (non-associative)",
                    0.1,
                    Some([0.1; 3]),
                    Some(17),
                    (0.1_f32 * 0.1) * (17.0_f32 / 255.0),
                ),
            ] {
                let mesh = triangle(tilted, vertex);
                let mut frame = fitted(&mesh);
                frame.draws.push(draw(
                    mesh,
                    mask_material(factor, texel.map(solid_texture)),
                    Mat4::IDENTITY,
                ));
                constant_case(
                    &mut gpu,
                    &mut frame,
                    &format!("{label}, tilted={tilted}"),
                    alpha,
                    &mut failures,
                );
            }
        }
        // Styled lines use the CPU-expanded FlatVertex and distinct fragment
        // shader. Include clip expansion to distinguish corrupted corners
        // from subsequent GPU perspective interpolation.
        let mut line = MeshData::from_lines(
            vec![
                Vertex {
                    position: Vec3::new(-1.5, -0.4, 0.25),
                    normal: Vec3::Z,
                    uv: [0., 0.],
                },
                Vertex {
                    position: Vec3::new(0.7, 0.3, 0.75),
                    normal: Vec3::Z,
                    uv: [1., 0.],
                },
            ],
            vec![0, 1],
        )
        .unwrap();
        line.set_colors(Some(vec![[1., 1., 1., 0.5]; 2])).unwrap();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
        frame.clear = [0.; 4];
        frame.draws.push(draw(
            line,
            Material {
                line: Some(LineStyle {
                    width: 14.,
                    ..Default::default()
                }),
                ..mask_material(1., None)
            },
            Mat4::IDENTITY,
        ));
        let corners = frame
            .flat_triangles(&frame.draws[0], frame.view_projection, [W, H])
            .unwrap();
        eprintln!(
            "{} styled line alpha corners not exact: {}/{}",
            gpu.backend_label(),
            corners.iter().filter(|v| v.color[3] != 0.5).count(),
            corners.len()
        );
        constant_case(
            &mut gpu,
            &mut frame,
            "clipped styled line vertex half",
            0.5,
            &mut failures,
        );

        // For a varying vertex/texture alpha the left and right interior
        // pixels have values safely on opposite sides of .5. No constant
        // shortcut may erase that gradient or draw all fragments.
        for texture_gradient in [false, true] {
            let mesh = triangle(false, (!texture_gradient).then_some([0.25, 0.75, 0.5]));
            let texture = texture_gradient.then(|| {
                Arc::new(
                    Texture::new(
                        2,
                        2,
                        vec![
                            255, 255, 255, 64, 255, 255, 255, 192, 255, 255, 255, 64, 255, 255,
                            255, 192,
                        ],
                    )
                    .unwrap()
                    .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
                )
            });
            let mut f = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
            f.clear = [0.; 4];
            f.draws.push(draw(
                mesh,
                mask_material(1., texture),
                Mat4::from_translation(Vec3::Z * 0.5),
            ));
            let lower = masked(&mut gpu, &mut f, 0.125);
            let middle = masked(&mut gpu, &mut f, 0.5);
            let higher = masked(&mut gpu, &mut f, 0.875);
            assert!(covered(&lower) > 1000);
            assert!(covered(&middle) > 100 && covered(&middle) < covered(&lower));
            assert_eq!(covered(&higher), 0);
            assert_eq!(sample(&middle, W / 4, 3 * H / 4)[0], 0, "left below cutoff");
            assert!(
                sample(&middle, 3 * W / 4, 3 * H / 4)[0] > 200,
                "right above cutoff"
            );
            eprintln!(
                "{} varying texture={texture_gradient}: low/mid/high coverage {}/{}/{}",
                gpu.backend_label(),
                covered(&lower),
                covered(&middle),
                covered(&higher)
            );
        }
        gpu.check_errors().unwrap();
    }
    assert!(
        failures.is_empty(),
        "constant threshold mismatches: {failures:#?}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn uniform_decoded_texture_alpha_preserves_rgb_mips_filters_and_warm_replacement() {
    let mut failures = Vec::new();
    let alpha = 128.0_f32 / 255.0;
    for (force_tier1, samples) in [(false, 1), (false, 4), (true, 1)] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: samples,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for (space, filter, explicit_mips, wrap, minified) in [
            (
                ColorSpace::Srgb,
                TextureFilter::Linear,
                false,
                AddressMode::Repeat,
                false,
            ),
            (
                ColorSpace::Linear,
                TextureFilter::Linear,
                true,
                AddressMode::MirrorRepeat,
                false,
            ),
            (
                ColorSpace::Srgb,
                TextureFilter::Nearest,
                true,
                AddressMode::ClampToEdge,
                false,
            ),
            (
                ColorSpace::Srgb,
                TextureFilter::Linear,
                true,
                AddressMode::Repeat,
                true,
            ),
        ] {
            let pixels = (0..15)
                .flat_map(|i| [48 + 13 * i, 40 + 7 * i, 255, 128])
                .collect();
            let mut texture = Texture::new(5, 3, pixels)
                .unwrap()
                .with_color_space(space)
                .with_filter(filter)
                .with_address_modes(wrap, wrap);
            if explicit_mips {
                texture.generate_mipmaps();
            }
            let mesh = triangle(true, None);
            let mut frame = fitted(&mesh);
            let mut material = mask_material(1., Some(Arc::new(texture)));
            if minified {
                material.base_color_uv.scale = [64.0, 64.0];
            }
            frame.draws.push(draw(mesh, material, Mat4::IDENTITY));
            let label = format!(
                "uniform alpha with varying RGB 5x3 {space:?}/{filter:?} explicit_mips={explicit_mips} wrap={wrap:?} minified={minified}"
            );
            constant_case(&mut gpu, &mut frame, &label, alpha, &mut failures);
            let lower = masked(&mut gpu, &mut frame, alpha * 0.5);
            let colors = lower
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|p| p[0] > 0)
                .map(|p| p[0])
                .collect::<std::collections::HashSet<_>>();
            if !minified {
                assert!(
                    colors.len() > 3,
                    "constant alpha proof must retain sampled RGB: {label}"
                );
            }
        }
        // Warm replacement with one independent, similarly sized texture
        // must invalidate proof without affecting the old frame snapshot.
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
        frame.clear = [0.; 4];
        let with_pixels = |bytes| {
            Arc::new(
                Texture::new(2, 2, bytes)
                    .unwrap()
                    .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
            )
        };
        let constant = with_pixels([255, 255, 255, 128].repeat(4));
        frame.draws.push(draw(
            triangle(false, None),
            mask_material(1., Some(constant.clone())),
            Mat4::from_translation(Vec3::Z * 0.5),
        ));
        let equal = masked(&mut gpu, &mut frame, alpha);
        assert!(covered(&equal) > 1000);
        let above = masked(&mut gpu, &mut frame, alpha.next_up());
        assert_eq!(covered(&above), 0);
        let old = frame.clone();
        let varied = with_pixels(vec![
            255, 255, 255, 64, 255, 255, 255, 192, 255, 255, 255, 64, 255, 255, 255, 192,
        ]);
        Arc::make_mut(&mut frame.draws[0].material).texture = Some(varied);
        let updated = read(&mut gpu, &frame);
        assert!(covered(&updated) > 100 && covered(&updated) < covered(&equal));
        assert_eq!(sample(&updated, W / 4, 3 * H / 4)[0], 0);
        assert!(sample(&updated, 3 * W / 4, 3 * H / 4)[0] > 200);
        assert_eq!(read(&mut gpu, &old), above);
        Arc::make_mut(&mut frame.draws[0].material).texture = Some(constant);
        assert_eq!(read(&mut gpu, &frame), above);
        assert_eq!(masked(&mut gpu, &mut frame, alpha), equal);
        // A proven uniform texture must not flatten genuinely varying
        // vertex alpha either (nor an interpolated RGB gradient).
        let mut varied_vertex = frame.clone();
        varied_vertex.draws[0].mesh = Arc::new(triangle(false, Some([0.25, 0.75, 0.5])));
        let varied_image = masked(&mut gpu, &mut varied_vertex, alpha * 0.5);
        assert!(covered(&varied_image) > 100 && covered(&varied_image) < covered(&equal));
        assert_eq!(sample(&varied_image, W / 4, 3 * H / 4)[0], 0);
        assert!(sample(&varied_image, 3 * W / 4, 3 * H / 4)[0] > 200);
        gpu.check_errors().unwrap();
        eprintln!(
            "{} uniform RGB/mips/filter scenarios and warm uniform→varying→uniform exact",
            gpu.backend_label()
        );
    }
    assert!(
        failures.is_empty(),
        "constant texture alpha mismatches: {failures:#?}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn exact_constant_alpha_in_gpu_color_shadow_and_selection_passes() {
    let mut failures = Vec::new();
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            force_tier1,
            shadow_size: 512,
            ..Default::default()
        }))
        .unwrap();
        let mut frame = Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.);
        frame.sun.direction = Vec3::new(1., 0., -1.).try_normalize().unwrap();
        frame.sun.color = [5.; 3];
        frame.ambient = [0.06; 3];
        frame.post_process.outline_width = 3.;
        frame.post_process.outline_color = [1., 0., 1., 1.];
        frame.post_process.outline_hidden_color = [1., 0., 1., 1.];
        frame.draws.push(draw(
            MeshData::plane(2., 2.).unwrap(),
            Material::default(),
            Mat4::from_translation(Vec3::Z * 0.75),
        ));
        let non_dyadic = (0.1_f32 * 0.1) * (17.0_f32 / 255.0);
        assert_eq!(non_dyadic.to_bits(), 0x3a2e_c340);
        assert_eq!(((17.0_f32 / 255.0) * 0.1 * 0.1).to_bits(), 0x3a2e_c33f);
        for (label, factor, vertex_alpha, texture_alpha, threshold) in [
            ("factor half", 0.5, None, None, 0.5_f32),
            ("vertex half", 1., Some(0.5), None, 0.5_f32),
            ("texture byte 128", 1., None, Some(128), 128.0_f32 / 255.0),
            (
                "texture byte 128 with vertex half",
                1.,
                Some(0.5),
                Some(128),
                (128.0_f32 / 255.0) * 0.5,
            ),
            (
                "texture byte 17, factor and vertex 0.1 (non-associative)",
                0.1,
                Some(0.1),
                Some(17),
                non_dyadic,
            ),
        ] {
            let mut caster = MeshData::plane(0.34, 0.34).unwrap();
            if let Some(alpha) = vertex_alpha {
                caster
                    .set_colors(Some(vec![[1., 1., 1., alpha]; caster.vertices().len()]))
                    .unwrap();
            }
            let caster = draw(
                caster,
                mask_material(factor, texture_alpha.map(solid_texture)),
                Mat4::from_translation(Vec3::Z * 0.25),
            )
            .with_selected(true);
            frame.draws.truncate(1);
            frame.draws.push(caster);
            let lower = masked(&mut gpu, &mut frame, threshold * 0.5);
            let equal = masked(&mut gpu, &mut frame, threshold);
            let above = masked(&mut gpu, &mut frame, threshold.next_up());
            Arc::make_mut(&mut frame.draws[1].material).base_color[3] = 0.;
            let hole = masked(&mut gpu, &mut frame, threshold * 0.5);
            // Same geometric caster/selection and shadow fit in every image.
            // Show this really exercised all three render paths.
            let shadow = sample(&lower, W / 4, H / 2)[0];
            let lit = sample(&lower, 3 * W / 4, H / 2)[0];
            assert!(
                lit > shadow.saturating_add(55),
                "meaningful shadow control {lit}/{shadow}"
            );
            assert!(sample(&hole, W / 4, H / 2)[0] > shadow.saturating_add(55));
            assert_eq!(sample(&lower, W / 2, H / 2), [255, 0, 0, 255]);
            assert_ne!(sample(&hole, W / 2, H / 2), [255, 0, 0, 255]);
            let outlines = |rgba: &[u8]| {
                rgba.as_chunks::<4>()
                    .0
                    .iter()
                    .filter(|p| p[0] > 200 && p[1] < 50 && p[2] > 200)
                    .count()
            };
            assert!(outlines(&lower) > 0, "meaningful selection control");
            assert_eq!(outlines(&hole), 0);
            let missing = differing(&lower, &equal);
            let leaked = differing(&hole, &above);
            let row = format!(
                "{} shadow+selection {label} vertex_alpha={vertex_alpha:?}: lit/shade={lit}/{shadow}; outlines={}; equal differs={missing}, next_up leaks={leaked}",
                gpu.backend_label(),
                outlines(&lower)
            );
            eprintln!("{row}");
            if missing != 0 || leaked != 0 {
                failures.push(row);
            }
        }
        gpu.check_errors().unwrap();
    }
    assert!(
        failures.is_empty(),
        "constant threshold mismatches: {failures:#?}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn constant_mask_proof_is_per_mesh_and_updates_after_color_edits() {
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
        frame.clear = [0.; 4];
        let uniform_alpha_varying_rgb =
            vec![[0.25, 1., 1., 0.5], [1., 1., 1., 0.5], [0.5, 1., 1., 0.5]];
        let mut left = triangle(false, None);
        left.set_colors(Some(uniform_alpha_varying_rgb.clone()))
            .unwrap();
        let right = triangle(false, Some([0.25, 0.75, 0.5]));
        for (x, mesh) in [(-0.5, left), (0.5, right)] {
            frame.draws.push(draw(
                mesh,
                mask_material(1., None),
                Mat4::from_translation(Vec3::new(x, 0., 0.5))
                    .mul_mat4(Mat4::from_scale(Vec3::new(0.45, 0.9, 1.))),
            ));
        }
        let cut_both = |gpu: &mut Renderer, frame: &mut Frame, cutoff| {
            let material = Arc::new(Material {
                alpha_cutoff: Some(cutoff),
                ..mask_material(1., None)
            });
            for draw in &mut frame.draws {
                draw.material = material.clone();
            }
            read(gpu, frame)
        };
        let half_count = |image: &[u8], left: bool| {
            image
                .as_chunks::<4>()
                .0
                .iter()
                .enumerate()
                .filter(|(i, p)| ((*i % W as usize) < W as usize / 2) == left && p[0] > 0)
                .count()
        };
        let same_left = |a: &[u8], b: &[u8]| {
            a.as_chunks::<4>()
                .0
                .iter()
                .zip(b.as_chunks::<4>().0)
                .enumerate()
                .all(|(i, (a, b))| i % W as usize >= W as usize / 2 || a == b)
        };
        let low = cut_both(&mut gpu, &mut frame, 0.125);
        let equal = cut_both(&mut gpu, &mut frame, 0.5);
        assert!(
            same_left(&low, &equal),
            "constant alpha must not flatten RGB or lose equality fragments"
        );
        assert!(half_count(&equal, true) > 500);
        let rgb_levels = equal
            .as_chunks::<4>()
            .0
            .iter()
            .enumerate()
            .filter(|(i, p)| i % (W as usize) < W as usize / 2 && p[0] > 0)
            .map(|(_, p)| p[0])
            .collect::<std::collections::HashSet<_>>();
        assert!(rgb_levels.len() > 10, "RGB gradient remains interpolated");
        assert!(
            half_count(&equal, false) > 200 && half_count(&equal, false) < half_count(&low, false)
        );
        assert_eq!(sample(&equal, 5 * W / 8, 3 * H / 4)[0], 0);
        assert!(sample(&equal, 7 * W / 8, 3 * H / 4)[0] > 200);
        // Mutate only COLOR_0, leave the mask material shared in each draw,
        // then clear and restore it. Same renderer and draw index exercise
        // exact metadata uploads and mesh cache refresh, not just cold draws.
        let mut varying = uniform_alpha_varying_rgb.clone();
        varying[0][3] = 0.25;
        varying[1][3] = 0.75;
        Arc::make_mut(&mut frame.draws[0].mesh)
            .set_colors(Some(varying))
            .unwrap();
        let edited = cut_both(&mut gpu, &mut frame, 0.5);
        assert!(
            half_count(&edited, true) > 200 && half_count(&edited, true) < half_count(&equal, true)
        );
        assert_eq!(half_count(&edited, false), half_count(&equal, false));
        Arc::make_mut(&mut frame.draws[0].mesh)
            .set_colors(None)
            .unwrap();
        let cleared = cut_both(&mut gpu, &mut frame, 0.5);
        assert_eq!(half_count(&cleared, true), half_count(&equal, true));
        assert_eq!(half_count(&cleared, false), half_count(&equal, false));
        Arc::make_mut(&mut frame.draws[0].mesh)
            .set_colors(Some(uniform_alpha_varying_rgb))
            .unwrap();
        let restored = cut_both(&mut gpu, &mut frame, 0.5);
        assert_eq!(differing(&restored, &equal), 0);
        gpu.check_errors().unwrap();
        eprintln!(
            "{} shared-mask varying RGB preserved; color edit/clear/restore images exact",
            gpu.backend_label()
        );
    }
}
