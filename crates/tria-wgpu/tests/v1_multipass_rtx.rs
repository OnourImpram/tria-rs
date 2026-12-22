//! Comprehensive RTX 5080 multi-pass GPU verification & CPU<->GPU pixel parity tests.
//! Covers all 7 live `tria-wgpu` passes, `RenderGraph` physical transient aliasing,
//! all 7 `tria-shader` presets (including vertex displacement), and PNG evidence renders.
#![cfg(not(target_arch = "wasm32"))]

use std::{f32::consts::TAU, path::Path, sync::Arc};

use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    ColorSpace, CsmSettings, CustomShaderSource, DebugLineBatch, Draw, Fog, Frame, IblData,
    Material, ParticleBatch, ParticleInstance, PointLight, PostProcessConfig, ShadingModel,
    SkinPalette, SoftwareFramebuffer, SplatBatch, SplatRecord, SpotLight, Stage, Texture,
    TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene, Transform};
use tria_shader::{PbrSurfaceOutput, ShaderGraph, ShaderNode, presets as shader_presets};
use tria_wgpu::{Options, Renderer};

fn make_renderer(samples: u32, shadow_size: u32) -> Renderer {
    pollster::block_on(Renderer::headless(Options {
        sample_count: samples,
        shadow_size,
        ..Default::default()
    }))
    .expect("create headless wgpu renderer")
}

fn solid_checker_tex(w: u32, h: u32) -> Texture {
    let mut rgba = Vec::with_capacity((w * h * 4) as usize);
    for y in 0..h {
        for x in 0..w {
            let check = ((x / 8) + (y / 8)) % 2 == 0;
            if check {
                rgba.extend_from_slice(&[235, 195, 150, 255]);
            } else {
                rgba.extend_from_slice(&[65, 105, 145, 255]);
            }
        }
    }
    Texture::new(w, h, rgba).unwrap().with_mipmaps()
}

fn bumpy_normal_tex(w: u32, h: u32) -> Texture {
    let mut rgba = Vec::with_capacity((w * h * 4) as usize);
    for y in 0..h {
        for x in 0..w {
            let u = x as f32 / w as f32 * TAU * 4.0;
            let v = y as f32 / h as f32 * TAU * 4.0;
            let nx = (u.cos() * 0.55).clamp(-0.9, 0.9);
            let ny = (v.sin() * 0.55).clamp(-0.9, 0.9);
            let nz = (1.0 - nx * nx - ny * ny).max(0.05).sqrt();
            rgba.push(((nx * 0.5 + 0.5) * 255.0).round() as u8);
            rgba.push(((ny * 0.5 + 0.5) * 255.0).round() as u8);
            rgba.push(((nz * 0.5 + 0.5) * 255.0).round() as u8);
            rgba.push(255);
        }
    }
    Texture::new(w, h, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_mipmaps()
}

fn studio_hdr_ibl() -> IblData {
    let (w, h) = (32u32, 16u32);
    let mut data = Vec::with_capacity((w * h * 3) as usize);
    for y in 0..h {
        let v = (y as f32 + 0.5) / h as f32;
        for x in 0..w {
            let u = (x as f32 + 0.5) / w as f32;
            let mut r = if v < 0.5 {
                0.35 + (0.5 - v) * 0.8
            } else {
                0.12
            };
            let mut g = if v < 0.5 {
                0.42 + (0.5 - v) * 0.9
            } else {
                0.11
            };
            let mut b = if v < 0.5 {
                0.58 + (0.5 - v) * 1.1
            } else {
                0.10
            };
            // Studio softbox highlight
            if (u - 0.25).abs() < 0.1 && (v - 0.28).abs() < 0.12 {
                r += 3.2;
                g += 2.9;
                b += 2.4;
            }
            if (u - 0.78).abs() < 0.08 && (v - 0.32).abs() < 0.1 {
                r += 1.2;
                g += 2.0;
                b += 3.5;
            }
            data.extend_from_slice(&[r, g, b]);
        }
    }
    IblData::from_equirectangular_hdr(w, h, data, 0.85).unwrap()
}

fn mean_luma(rgba: &[u8]) -> f64 {
    let mut sum = 0.0_f64;
    let count = rgba.len() / 4;
    for p in rgba.as_chunks::<4>().0 {
        sum += 0.2126 * f64::from(p[0]) + 0.7152 * f64::from(p[1]) + 0.0722 * f64::from(p[2]);
    }
    sum / count.max(1) as f64
}

fn diff_metrics(a: &[u8], b: &[u8]) -> (f64, f64, f64, u8) {
    assert_eq!(a.len(), b.len());
    let mut mse = 0.0_f64;
    let mut abs_sum = 0.0_f64;
    let mut max_diff = 0u8;
    let mut channels = 0usize;
    // Compute RGB MSE, MAE, Max Diff, and global SSIM over luminance
    let n_pix = a.len() / 4;
    let mut mu_a = 0.0_f64;
    let mut mu_b = 0.0_f64;
    let mut lum_a = Vec::with_capacity(n_pix);
    let mut lum_b = Vec::with_capacity(n_pix);
    for (pa, pb) in a.as_chunks::<4>().0.iter().zip(b.as_chunks::<4>().0.iter()) {
        for c in 0..3 {
            let d = pa[c].abs_diff(pb[c]);
            max_diff = max_diff.max(d);
            let df = f64::from(d);
            abs_sum += df;
            mse += df * df;
            channels += 1;
        }
        let la = 0.2126 * f64::from(pa[0]) + 0.7152 * f64::from(pa[1]) + 0.0722 * f64::from(pa[2]);
        let lb = 0.2126 * f64::from(pb[0]) + 0.7152 * f64::from(pb[1]) + 0.0722 * f64::from(pb[2]);
        mu_a += la;
        mu_b += lb;
        lum_a.push(la);
        lum_b.push(lb);
    }
    mse /= channels.max(1) as f64;
    let mae = abs_sum / channels.max(1) as f64;
    let psnr = if mse <= 1e-12 {
        99.0
    } else {
        10.0 * ((255.0 * 255.0) / mse).log10()
    };
    mu_a /= n_pix.max(1) as f64;
    mu_b /= n_pix.max(1) as f64;
    let mut var_a = 0.0_f64;
    let mut var_b = 0.0_f64;
    let mut cov = 0.0_f64;
    for (la, lb) in lum_a.iter().zip(lum_b.iter()) {
        let da = la - mu_a;
        let db = lb - mu_b;
        var_a += da * da;
        var_b += db * db;
        cov += da * db;
    }
    var_a /= n_pix.max(1) as f64;
    var_b /= n_pix.max(1) as f64;
    cov /= n_pix.max(1) as f64;
    let c1 = (0.01 * 255.0_f64).powi(2);
    let c2 = (0.03 * 255.0_f64).powi(2);
    let ssim = ((2.0 * mu_a * mu_b + c1) * (2.0 * cov + c2))
        / ((mu_a * mu_a + mu_b * mu_b + c1) * (var_a + var_b + c2));
    (psnr, ssim, mae, max_diff)
}

/// Zero-dependency RFC 2083 RGBA PNG writer using uncompressed zlib stored blocks.
fn write_png(path: &Path, width: u32, height: u32, rgba: &[u8]) {
    fn crc32(data: &[u8]) -> u32 {
        let mut crc = 0xffff_ffff_u32;
        for &b in data {
            crc ^= u32::from(b);
            for _ in 0..8 {
                crc = if (crc & 1) != 0 {
                    (crc >> 1) ^ 0xedb8_8320
                } else {
                    crc >> 1
                };
            }
        }
        !crc
    }
    fn adler32(data: &[u8]) -> u32 {
        let (mut a, mut b) = (1u32, 0u32);
        for &byte in data {
            a = (a + u32::from(byte)) % 65_521;
            b = (b + a) % 65_521;
        }
        (b << 16) | a
    }
    fn push_chunk(out: &mut Vec<u8>, tag: &[u8; 4], payload: &[u8]) {
        out.extend_from_slice(&(payload.len() as u32).to_be_bytes());
        let start = out.len();
        out.extend_from_slice(tag);
        out.extend_from_slice(payload);
        let crc = crc32(&out[start..]);
        out.extend_from_slice(&crc.to_be_bytes());
    }

    if let Some(parent) = path.parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    let row_bytes = (width as usize) * 4;
    let mut raw = Vec::with_capacity((row_bytes + 1) * (height as usize));
    for y in 0..height as usize {
        raw.push(0u8); // filter None
        raw.extend_from_slice(&rgba[y * row_bytes..(y + 1) * row_bytes]);
    }
    let mut zlib = Vec::with_capacity(raw.len() + (raw.len() / 65_535 + 1) * 5 + 6);
    zlib.push(0x78);
    zlib.push(0x01);
    let mut offset = 0usize;
    while offset < raw.len() {
        let chunk_len = (raw.len() - offset).min(65_535);
        let is_final = offset + chunk_len >= raw.len();
        zlib.push(u8::from(is_final));
        let len16 = chunk_len as u16;
        zlib.extend_from_slice(&len16.to_le_bytes());
        zlib.extend_from_slice(&(!len16).to_le_bytes());
        zlib.extend_from_slice(&raw[offset..offset + chunk_len]);
        offset += chunk_len;
    }
    zlib.extend_from_slice(&adler32(&raw).to_be_bytes());

    let mut png = Vec::with_capacity(zlib.len() + 64);
    png.extend_from_slice(&[137, 80, 78, 71, 13, 10, 26, 10]);
    let mut ihdr = [0u8; 13];
    ihdr[0..4].copy_from_slice(&width.to_be_bytes());
    ihdr[4..8].copy_from_slice(&height.to_be_bytes());
    ihdr[8] = 8; // bit depth
    ihdr[9] = 6; // RGBA
    push_chunk(&mut png, b"IHDR", &ihdr);
    push_chunk(&mut png, b"IDAT", &zlib);
    push_chunk(&mut png, b"IEND", &[]);
    std::fs::write(path, &png).expect("write PNG file");
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass1_four_cascade_csm_shadows_on_real_gpu() {
    let mut gpu = make_renderer(1, 512);
    let eye = Vec3::new(0.0, 5.0, 8.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.85, 1.0, 0.2, 60.0).unwrap();
    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.clear = [0.02, 0.03, 0.05, 1.0];
    frame.ambient = [0.04; 3];
    frame.sun.direction = Vec3::new(0.0, 1.0, 0.0);
    frame.sun.color = [6.0; 3];
    frame.csm = Some(CsmSettings {
        cascade_count: 4,
        resolution: 512,
        max_distance: 40.0,
        depth_bias: 0.0015,
        normal_bias: 0.02,
        ..Default::default()
    });

    let mut scene = Scene::new();
    let n_floor = scene.add_root(Node::new("floor")).unwrap();
    let n_caster = scene.add_root(Node::new("caster")).unwrap();
    let floor = Arc::new(MeshData::cuboid(10.0, 0.2, 10.0).unwrap());
    let caster = Arc::new(MeshData::cuboid(1.6, 0.4, 1.6).unwrap());
    frame.draws.push(
        Draw::new(
            n_floor,
            floor,
            Arc::new(Material {
                base_color: [0.85, 0.85, 0.85, 1.0],
                roughness: 0.8,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(0.0, -0.5, 0.0)),
        )
        .unwrap(),
    );
    frame.draws.push(
        Draw::new(
            n_caster,
            caster,
            Arc::new(Material {
                base_color: [0.9, 0.2, 0.2, 1.0],
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(0.0, 2.2, 0.0)),
        )
        .unwrap(),
    );

    let shadowed = gpu.render_to_rgba(&frame, 128, 128).unwrap();
    // 2 opaque batches x 4 CSM cascades = 8 shadow draws
    assert_eq!(shadowed.stats.shadow_draws, 8);

    // Sample floor directly under caster (0, -0.4, 0) vs sunlit floor at (2.8, -0.4, 0)
    let px_at = |world: Vec3, img: &[u8]| -> u8 {
        let ndc = frame.view_projection.transform_point(world).unwrap();
        let x = ((ndc.x * 0.5 + 0.5) * 128.0) as usize;
        let y = ((0.5 - ndc.y * 0.5) * 128.0) as usize;
        img[4 * (y * 128 + x)]
    };
    let dark = px_at(Vec3::new(0.0, -0.39, 0.0), &shadowed.rgba);
    let lit = px_at(Vec3::new(2.8, -0.39, 0.0), &shadowed.rgba);
    assert!(
        lit > dark.saturating_add(60),
        "expected strong 4-CSM cast shadow: dark={dark}, lit={lit}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass2_clustered_forward_plus_128_dynamic_lights() {
    let mut gpu = make_renderer(1, 0);
    let eye = Vec3::new(0.0, 6.5, 10.5);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.85, 1.5, 0.2, 60.0).unwrap();
    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.0; 3];
    frame.lights.sun = None;

    // 96 point lights + 32 spot lights = 128 dynamic clustered lights!
    for i in 0..96u32 {
        let gx = (i % 12) as f32 - 5.5;
        let gz = (i / 12) as f32 - 3.5;
        let color = if gx < -1.5 {
            [1.0, 0.15, 0.1]
        } else if gx > 1.5 {
            [0.1, 0.35, 1.0]
        } else {
            [0.15, 1.0, 0.25]
        };
        frame.lights.points.push(PointLight {
            position: Vec3::new(gx * 1.1, 1.0, gz * 1.1),
            color,
            intensity: 4.5,
            range: 3.2,
        });
    }
    for i in 0..32u32 {
        let angle = i as f32 * TAU / 32.0;
        frame.lights.spots.push(SpotLight {
            position: Vec3::new(angle.cos() * 4.0, 3.0, angle.sin() * 3.0),
            direction: Vec3::new(0.0, -1.0, 0.0),
            color: [1.0, 0.9, 0.5],
            intensity: 6.0,
            range: 8.0,
            inner_angle: 0.25,
            outer_angle: 0.65,
        });
    }

    let mut scene = Scene::new();
    let id = scene.add_root(Node::new("floor")).unwrap();
    let floor = Arc::new(MeshData::cuboid(16.0, 0.2, 12.0).unwrap());
    frame.draws.push(
        Draw::new(
            id,
            floor,
            Arc::new(Material {
                base_color: [0.9, 0.9, 0.9, 1.0],
                roughness: 0.45,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(0.0, -0.1, 0.0)),
        )
        .unwrap(),
    );

    let img = gpu.render_to_rgba(&frame, 192, 128).unwrap();
    // Verify left side is red-dominant, middle is green-dominant, right is blue-dominant
    let sample = |x: usize, y: usize| -> [u8; 4] {
        let o = 4 * (y * 192 + x);
        [
            img.rgba[o],
            img.rgba[o + 1],
            img.rgba[o + 2],
            img.rgba[o + 3],
        ]
    };
    let left = sample(40, 72);
    let mid = sample(96, 72);
    let right = sample(152, 72);
    assert!(
        left[0] > left[2].saturating_add(40) && left[0] > 60,
        "expected red-lit left region from clustered point lights, got {left:?}"
    );
    assert!(
        mid[1] > mid[2].saturating_add(20) && mid[1] > 60,
        "expected green-lit center region, got {mid:?}"
    );
    assert!(
        right[2] > right[0].saturating_add(30) && right[2] > 60,
        "expected blue-lit right region, got {right:?}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass3_physical_pbr_5maps_clearcoat_sheen_iridescence_ibl_and_fog() {
    let mut gpu = make_renderer(4, 256);
    let eye = Vec3::new(0.0, 0.3, 3.2);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 40.0).unwrap();

    let base_tex = Arc::new(solid_checker_tex(32, 32));
    let normal_tex = Arc::new(bumpy_normal_tex(32, 32));
    let mr_tex = Arc::new(
        Texture::new(2, 2, [0, 90, 220, 255].repeat(4))
            .unwrap()
            .with_color_space(ColorSpace::Linear),
    );
    let ao_tex = Arc::new(
        Texture::new(2, 2, [180, 180, 180, 255].repeat(4))
            .unwrap()
            .with_color_space(ColorSpace::Linear),
    );
    let em_tex = Arc::new(Texture::new(2, 2, [255, 160, 40, 255].repeat(4)).unwrap());

    let sphere = Arc::new(MeshData::uv_sphere(1.0, 40, 24).unwrap());
    let id = Scene::new().add_root(Node::new("hero")).unwrap();

    let mut base_frame = Frame::new_with_camera(view, proj, eye);
    base_frame.environment = Some(studio_hdr_ibl());
    base_frame.lights.fog = Fog::Exp2 {
        color: [0.05, 0.07, 0.11],
        density: 0.04,
    };

    let mat_plain = Material {
        base_color: [0.7, 0.5, 0.4, 1.0],
        metallic: 0.2,
        roughness: 0.45,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    };
    base_frame.draws.push(
        Draw::new(
            id,
            sphere.clone(),
            Arc::new(mat_plain.clone()),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    let plain_img = gpu.render_to_rgba(&base_frame, 128, 128).unwrap();

    let mat_full = Material {
        texture: Some(base_tex),
        normal_texture: Some(normal_tex),
        normal_scale: 1.4,
        metallic_roughness_texture: Some(mr_tex),
        occlusion_texture: Some(ao_tex),
        occlusion_strength: 0.85,
        emissive: [0.25, 0.12, 0.03],
        emissive_texture: Some(em_tex),
        emissive_strength: 2.0,
        base_color_uv: TextureTransform {
            offset: [0.1, 0.0],
            scale: [2.0, 2.0],
            rotation: 0.4,
        },
        clearcoat: 0.9,
        clearcoat_roughness: 0.08,
        sheen_color: [0.9, 0.3, 0.8],
        sheen_roughness: 0.4,
        iridescence: 0.85,
        iridescence_ior: 1.45,
        iridescence_thickness: 440.0,
        ior: 1.55,
        ..mat_plain
    };
    base_frame.draws[0] = Draw::new(id, sphere, Arc::new(mat_full), Mat4::IDENTITY).unwrap();
    let full_img = gpu.render_to_rgba(&base_frame, 128, 128).unwrap();

    let (_, _, mae, max_diff) = diff_metrics(&plain_img.rgba, &full_img.rgba);
    assert!(
        mae > 5.0 && max_diff > 40,
        "5-map + clearcoat/sheen/iridescence PBR must visibly alter GPU output (mae={mae:.2}, max={max_diff})"
    );
    assert!(mean_luma(&full_img.rgba) > 25.0);
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass3_gpu_skinning_and_morph_targets_zero_mesh_reupload() {
    let mut gpu = make_renderer(1, 256);
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 20.0).unwrap();

    let raw = MeshData::plane(0.9, 0.9).unwrap();
    let v_count = raw.vertices().len();
    let skinned_mesh = Arc::new(
        raw.with_skinning(
            vec![[0, 1, 0, 0]; v_count],
            vec![[0.5, 0.5, 0.0, 0.0]; v_count],
        )
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            name: Some("shift_up".into()),
            position_deltas: vec![[0.0, 0.65, 0.0]; v_count],
            normal_deltas: Vec::new(),
            tangent_deltas: Vec::new(),
        }])
        .unwrap(),
    );

    let id = Scene::new().add_root(Node::new("skinned")).unwrap();
    let mat = Arc::new(Material {
        base_color: [1.0, 0.4, 0.1, 1.0],
        unlit: true,
        ..Default::default()
    });

    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY, Mat4::IDENTITY]));
    frame.draws.push(
        Draw::new(id, skinned_mesh.clone(), mat.clone(), Mat4::IDENTITY)
            .unwrap()
            .with_skin(0)
            .with_morph_weights(vec![0.0]),
    );

    let rest = gpu.render_to_rgba(&frame, 128, 128).unwrap();
    assert_eq!(rest.stats.mesh_uploads, 1);

    // Move joint 1 right by +1.6 (weight 0.5 => +0.8 X) and morph target up (+0.65 Y)
    frame.skin_palettes[0] = SkinPalette::new(vec![
        Mat4::IDENTITY,
        Mat4::from_translation(Vec3::new(1.6, 0.0, 0.0)),
    ]);
    frame.draws[0].morph_weights = vec![1.0];

    let animated = gpu.render_to_rgba(&frame, 128, 128).unwrap();
    assert_eq!(
        animated.stats.mesh_uploads, 0,
        "GPU skinning + morph animation MUST NOT re-upload mesh vertices"
    );

    // Center pixel (64, 64) was lit in rest pose, now moved up-right so center is black and top-right is lit
    let rest_center = rest.rgba[4 * (64 * 128 + 64)];
    let anim_center = animated.rgba[4 * (64 * 128 + 64)];
    let anim_upper_right = animated.rgba[4 * (36 * 128 + 94)];
    assert!(
        rest_center > 200,
        "rest center should be lit: {rest_center}"
    );
    assert!(
        anim_center < 20,
        "animated center should be uncovered after GPU skin+morph: {anim_center}"
    );
    assert!(
        anim_upper_right > 200,
        "animated upper-right should receive GPU-deformed mesh: {anim_upper_right}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass3_linelist_pointlist_and_debug_lines() {
    let mut gpu = make_renderer(1, 0);
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0);
    frame.clear = [0.0, 0.0, 0.0, 1.0];

    let mut scene = Scene::new();
    let n_line = scene.add_root(Node::new("lines")).unwrap();
    let n_pts = scene.add_root(Node::new("points")).unwrap();

    let lines = Arc::new(
        MeshData::from_lines(
            vec![
                Vertex {
                    position: Vec3::new(-0.8, 0.0, 0.5),
                    normal: Vec3::Z,
                    uv: [0.0, 0.0],
                },
                Vertex {
                    position: Vec3::new(0.8, 0.0, 0.5),
                    normal: Vec3::Z,
                    uv: [1.0, 0.0],
                },
            ],
            vec![0, 1],
        )
        .unwrap(),
    );
    let points = Arc::new(
        MeshData::from_points(
            vec![
                Vertex {
                    position: Vec3::new(-0.35, 0.5, 0.5),
                    normal: Vec3::Z,
                    uv: [0.0, 0.0],
                },
                Vertex {
                    position: Vec3::new(0.35, 0.5, 0.5),
                    normal: Vec3::Z,
                    uv: [0.0, 0.0],
                },
            ],
            vec![0, 1],
        )
        .unwrap(),
    );
    frame.draws.push(
        Draw::new(
            n_line,
            lines,
            Arc::new(Material {
                base_color: [0.0, 1.0, 0.0, 1.0],
                unlit: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    frame.draws.push(
        Draw::new(
            n_pts,
            points,
            Arc::new(Material {
                base_color: [1.0, 1.0, 0.0, 1.0],
                unlit: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );

    let mut dbg = DebugLineBatch {
        vertices: Vec::new(),
        depth_test: false,
    };
    dbg.push_line(
        Vec3::new(0.0, -0.8, 0.2),
        Vec3::new(0.0, 0.8, 0.2),
        [1.0, 0.0, 1.0, 1.0],
    );
    frame.debug_lines.push(dbg);

    let img = gpu.render_to_rgba(&frame, 64, 64).unwrap();
    let green_px = img
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| p[1] > 200 && p[0] < 30 && p[2] < 30)
        .count();
    let yellow_px = img
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| p[0] > 200 && p[1] > 200 && p[2] < 30)
        .count();
    let magenta_px = img
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| p[0] > 200 && p[2] > 200 && p[1] < 30)
        .count();
    assert!(green_px >= 20, "expected LineList pixels, got {green_px}");
    assert!(yellow_px >= 2, "expected PointList pixels, got {yellow_px}");
    assert!(
        magenta_px >= 20,
        "expected DebugLineBatch pixels, got {magenta_px}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass4_all_seven_tria_shader_presets_live_gpu_pipeline_cache() {
    let mut gpu = make_renderer(1, 0);
    let eye = Vec3::new(0.0, 0.5, 3.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.85, 1.0, 0.1, 30.0).unwrap();

    let sphere = MeshData::uv_sphere(1.0, 32, 20).unwrap();
    let presets_frag = [
        ("hologram", shader_presets::hologram(), true),
        ("marble", shader_presets::marble(), false),
        ("toon", shader_presets::toon(), false),
        ("water", shader_presets::water(), true),
        ("dissolve", shader_presets::dissolve(), true),
        (
            "iridescent_plasma",
            shader_presets::iridescent_plasma(),
            false,
        ),
    ];

    for (name, (graph, out), transparent) in presets_frag {
        let compiled = graph.compile_wgsl(out).unwrap();
        let mut stage = Stage::default();
        let node = stage.scene.add_root(Node::new(name)).unwrap();
        let mesh = stage.meshes.insert(sphere.clone());
        let mut params = [0.0_f32; 16];
        params[0] = 0.25;
        let sh = stage.register_shader(
            CustomShaderSource::new(name, compiled.wgsl).with_uniform_params(params),
        );
        let mat = stage.materials.insert(Material {
            blend: transparent,
            shading_model: ShadingModel::CustomShader(sh),
            ..Default::default()
        });
        stage.attach(node, mesh, mat).unwrap();
        stage.time = 1.2;
        let frame = stage.extract_with_camera(view, proj, eye, false).unwrap();
        let img = gpu.render_to_rgba(&frame, 96, 96).unwrap();
        let lit = img
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| p[0] > 20 || p[1] > 20 || p[2] > 20)
            .count();
        assert!(
            lit > 1000,
            "custom preset {name} rendered too few pixels: {lit}"
        );
    }

    // Also test vertex-displaced preset (`displaced_waves`, custom `@vertex fn vs_main` + `@fragment fn fs_main`)
    let (graph, out, disp) = shader_presets::displaced_waves();
    let compiled = graph.compile_wgsl_with_displacement(out, disp).unwrap();
    let mut stage = Stage::default();
    let node = stage.scene.add_root(Node::new("waves")).unwrap();
    let mesh = stage.meshes.insert(sphere.clone());
    let sh = stage.register_shader(CustomShaderSource::new("displaced_waves", compiled.wgsl));
    let mat = stage.materials.insert(Material {
        shading_model: ShadingModel::CustomShader(sh),
        ..Default::default()
    });
    stage.attach(node, mesh, mat).unwrap();
    stage.time = 0.0;
    let f0 = stage.extract_with_camera(view, proj, eye, false).unwrap();
    let img0 = gpu.render_to_rgba(&f0, 96, 96).unwrap();
    stage.time = 2.0;
    let f1 = stage.extract_with_camera(view, proj, eye, false).unwrap();
    let img1 = gpu.render_to_rgba(&f1, 96, 96).unwrap();
    let (_, _, mae, _) = diff_metrics(&img0.rgba, &img1.rgba);
    assert!(
        mae > 1.0,
        "displaced_waves must animate vertices/shading with time (mae={mae:.3})"
    );

    // Also test custom shader using `SampleTexture2D` (`@group(1) @binding(1..2)`)
    let mut tg = ShaderGraph::new();
    let uv = tg.add_node(ShaderNode::Uv);
    let tex = tg.add_node(ShaderNode::SampleTexture2D(uv));
    let r = tg.add_node(ShaderNode::SwizzleComponent(tex, 0));
    let g = tg.add_node(ShaderNode::SwizzleComponent(tex, 1));
    let b = tg.add_node(ShaderNode::SwizzleComponent(tex, 2));
    let base = tg.add_node(ShaderNode::ComposeVec3(r, g, b));
    let z = tg.add_node(ShaderNode::ConstFloat(0.0));
    let o = tg.add_node(ShaderNode::ConstFloat(1.0));
    let rough = tg.add_node(ShaderNode::ConstFloat(0.4));
    let em = tg.add_node(ShaderNode::ConstVec3([0.0, 0.0, 0.0]));
    let tex_wgsl = tg
        .compile_wgsl(PbrSurfaceOutput {
            base_color: base,
            metallic: z,
            roughness: rough,
            emissive: em,
            alpha: o,
        })
        .unwrap()
        .wgsl;
    let mut tstage = Stage::default();
    let tn = tstage.scene.add_root(Node::new("tex_custom")).unwrap();
    let tm = tstage.meshes.insert(sphere);
    let tsh = tstage.register_shader(CustomShaderSource::new("tex_custom", tex_wgsl));
    let tmat = tstage.materials.insert(Material {
        texture: Some(Arc::new(solid_checker_tex(32, 32))),
        shading_model: ShadingModel::CustomShader(tsh),
        ..Default::default()
    });
    tstage.attach(tn, tm, tmat).unwrap();
    let tf = tstage.extract_with_camera(view, proj, eye, false).unwrap();
    let timg = gpu.render_to_rgba(&tf, 96, 96).unwrap();
    assert!(mean_luma(&timg.rgba) > 15.0);
    assert_eq!(gpu.custom_pipeline_count(), 8);
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass5_gaussian_splatting_depth_tested_against_opaque() {
    let mut gpu = make_renderer(1, 0);
    let eye = Vec3::new(0.0, 0.0, 5.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.85, 1.0, 0.1, 40.0).unwrap();
    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];

    // Opaque dark-blue wall at z = 0.0
    let id = Scene::new().add_root(Node::new("wall")).unwrap();
    frame.draws.push(
        Draw::new(
            id,
            Arc::new(MeshData::plane(4.0, 4.0).unwrap()),
            Arc::new(Material {
                base_color: [0.05, 0.05, 0.35, 1.0],
                unlit: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );

    // Front red splat on left (z = +1.0, in front of wall) + back green splat on right (z = -1.5, behind wall!)
    frame.splat_batches.push(SplatBatch {
        splats: vec![
            SplatRecord {
                position: [-0.8, 0.0, 1.0],
                opacity: 0.95,
                scale_or_conic: [0.35, 0.35, 0.35],
                radius_px: 20.0,
                rotation: [0.0, 0.0, 0.0, 1.0],
                color: [1.0, 0.1, 0.1, 0.95],
            },
            SplatRecord {
                position: [0.8, 0.0, -1.5],
                opacity: 0.95,
                scale_or_conic: [0.4, 0.4, 0.4],
                radius_px: 20.0,
                rotation: [0.0, 0.0, 0.0, 1.0],
                color: [0.1, 1.0, 0.1, 0.95],
            },
        ]
        .into(),
        projected: false,
        model: Mat4::IDENTITY,
    });

    let img = gpu.render_to_rgba(&frame, 128, 128).unwrap();
    let sample = |world: Vec3| -> [u8; 4] {
        let ndc = frame.view_projection.transform_point(world).unwrap();
        let x = ((ndc.x * 0.5 + 0.5) * 128.0) as usize;
        let y = ((0.5 - ndc.y * 0.5) * 128.0) as usize;
        let o = 4 * (y * 128 + x);
        [
            img.rgba[o],
            img.rgba[o + 1],
            img.rgba[o + 2],
            img.rgba[o + 3],
        ]
    };
    let front_px = sample(Vec3::new(-0.8, 0.0, 1.0));
    let occluded_px = sample(Vec3::new(0.8, 0.0, -1.5));
    assert!(
        front_px[0] > 180,
        "front Gaussian splat must render visibly over opaque wall: {front_px:?}"
    );
    assert!(
        occluded_px[1] < 90 && occluded_px[2] > 140,
        "back Gaussian splat must be depth-occluded by opaque wall: {occluded_px:?}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass6_billboard_particles_additive_alpha_and_textured() {
    let mut gpu = make_renderer(1, 0);
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.85, 1.0, 0.1, 30.0).unwrap();
    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];

    let sprite = Arc::new(Texture::new(2, 2, [255, 255, 255, 255].repeat(4)).unwrap());

    // Stacked additive orange particles on the left + alpha cyan textured particle on the right
    frame.particle_batches.push(ParticleBatch {
        instances: vec![
            ParticleInstance {
                position_size: [-0.7, 0.0, 0.0, 0.45],
                color: [0.45, 0.25, 0.05, 0.9],
            },
            ParticleInstance {
                position_size: [-0.7, 0.0, 0.0, 0.45],
                color: [0.45, 0.25, 0.05, 0.9],
            },
        ]
        .into(),
        additive: true,
        texture: None,
    });
    frame.particle_batches.push(ParticleBatch {
        instances: vec![ParticleInstance {
            position_size: [0.7, 0.0, 0.0, 0.45],
            color: [0.1, 0.8, 1.0, 0.85],
        }]
        .into(),
        additive: false,
        texture: Some(sprite),
    });

    let img = gpu.render_to_rgba(&frame, 128, 128).unwrap();
    let left_o = 4 * (64 * 128 + 38);
    let right_o = 4 * (64 * 128 + 90);
    assert!(
        img.rgba[left_o] > 200,
        "stacked additive particles should sum brightly: {:?}",
        &img.rgba[left_o..left_o + 4]
    );
    assert!(
        img.rgba[right_o + 2] > 200,
        "textured alpha particle should render cyan: {:?}",
        &img.rgba[right_o..right_o + 4]
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pass7_hdr_bloom_ssao_aces_agx_fxaa_and_rg_aliasing() {
    let mut gpu = make_renderer(4, 256);
    let eye = Vec3::new(0.0, 1.5, 4.5);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.85, 1.0, 0.1, 30.0).unwrap();

    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.clear = [0.01, 0.01, 0.02, 1.0];
    frame.ambient = [0.25; 3];
    let mut scene = Scene::new();
    let n_glow = scene.add_root(Node::new("glow")).unwrap();
    let n_wall = scene.add_root(Node::new("wall")).unwrap();
    let n_floor = scene.add_root(Node::new("floor")).unwrap();
    let sphere = Arc::new(MeshData::uv_sphere(0.45, 24, 16).unwrap());
    let wall = Arc::new(MeshData::cuboid(4.5, 3.0, 0.2).unwrap());
    let floor = Arc::new(MeshData::cuboid(4.5, 0.2, 4.5).unwrap());

    frame.draws.push(
        Draw::new(
            n_glow,
            sphere,
            Arc::new(Material {
                base_color: [1.0, 0.6, 0.2, 1.0],
                emissive: [1.0, 0.55, 0.15],
                emissive_strength: 8.0,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(0.0, 0.5, 0.5)),
        )
        .unwrap(),
    );
    frame.draws.push(
        Draw::new(
            n_wall,
            wall,
            Arc::new(Material {
                base_color: [0.65, 0.68, 0.72, 1.0],
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(0.0, 0.5, -1.2)),
        )
        .unwrap(),
    );
    frame.draws.push(
        Draw::new(
            n_floor,
            floor,
            Arc::new(Material {
                base_color: [0.65, 0.68, 0.72, 1.0],
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(0.0, -0.8, 0.0)),
        )
        .unwrap(),
    );

    // 1) ACES without bloom/SSAO
    frame.post_process = PostProcessConfig {
        bloom_enabled: false,
        ssao_enabled: false,
        tone_map: ToneMapMode::Aces,
        fxaa_enabled: false,
        ..PostProcessConfig::default()
    };
    let no_fx = gpu.render_to_rgba(&frame, 128, 128).unwrap();

    // 2) Full cinematic: ACES + Bloom + SSAO + Vignette + FXAA
    frame.post_process = PostProcessConfig::cinematic();
    let cinematic = gpu.render_to_rgba(&frame, 128, 128).unwrap();
    let (logical, physical) = gpu.transient_aliasing_stats();
    assert!(
        physical < logical,
        "RenderGraph MUST physically alias transient GPU textures (logical={logical}, physical={physical})"
    );

    // 3) AgX + Chromatic Aberration
    frame.post_process = PostProcessConfig {
        tone_map: ToneMapMode::AgX,
        chromatic_aberration: 0.65,
        ..PostProcessConfig::cinematic()
    };
    let agx = gpu.render_to_rgba(&frame, 128, 128).unwrap();

    let (_, _, mae_cin, max_cin) = diff_metrics(&no_fx.rgba, &cinematic.rgba);
    let (_, _, mae_agx, max_agx) = diff_metrics(&cinematic.rgba, &agx.rgba);
    assert!(
        mae_cin > 2.0 && max_cin > 20,
        "Bloom + SSAO + Vignette + FXAA must visibly change HDR render (mae={mae_cin:.2}, max={max_cin})"
    );
    assert!(
        mae_agx > 2.0 && max_agx > 15,
        "AgX + CA must produce a distinct filmic look vs ACES (mae={mae_agx:.2}, max={max_agx})"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn cpu_gpu_pixel_parity_and_showcase_captures() {
    // 1. CPU <-> GPU Reference Parity Measurement (256x256, 1x MSAA, textured + multi-light + fog + physical PBR)
    let mut gpu_parity = make_renderer(1, 0);
    let eye = Vec3::new(0.0, 2.2, 5.2);
    let view = Mat4::look_at_rh(eye, Vec3::new(0.0, 0.2, 0.0), Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.82, 1.0, 0.1, 40.0).unwrap();

    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.clear = [0.02, 0.03, 0.05, 1.0];
    frame.ambient = [0.14, 0.16, 0.20];
    frame.sun.direction = Vec3::new(-0.5, 0.85, 0.45).try_normalize().unwrap();
    frame.sun.color = [4.0, 3.8, 3.5];
    frame.lights.points.push(PointLight {
        position: Vec3::new(-1.8, 1.6, 1.8),
        color: [1.0, 0.45, 0.2],
        intensity: 6.5,
        range: 10.0,
    });
    frame.lights.spots.push(SpotLight {
        position: Vec3::new(2.0, 2.6, 1.8),
        direction: Vec3::new(-0.45, -1.0, -0.35),
        color: [0.3, 0.7, 1.0],
        intensity: 7.0,
        range: 12.0,
        inner_angle: 0.25,
        outer_angle: 0.7,
    });
    frame.lights.fog = Fog::Exp2 {
        color: [0.02, 0.03, 0.05],
        density: 0.03,
    };
    frame.post_process = PostProcessConfig {
        tone_map: ToneMapMode::Aces,
        exposure: 1.05,
        ..PostProcessConfig::default()
    };

    let mut scene = Scene::new();
    let n_floor = scene.add_root(Node::new("floor")).unwrap();
    let n_left = scene.add_root(Node::new("left")).unwrap();
    let n_right = scene.add_root(Node::new("right")).unwrap();
    let floor = Arc::new(MeshData::cuboid(7.0, 0.2, 7.0).unwrap());
    let sphere = Arc::new(MeshData::uv_sphere(0.85, 36, 22).unwrap());
    let checker = Arc::new(solid_checker_tex(64, 64));

    frame.draws.push(
        Draw::new(
            n_floor,
            floor,
            Arc::new(Material {
                base_color: [0.75, 0.78, 0.82, 1.0],
                texture: Some(checker),
                roughness: 0.65,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(0.0, -0.75, 0.0)),
        )
        .unwrap(),
    );
    frame.draws.push(
        Draw::new(
            n_left,
            sphere.clone(),
            Arc::new(Material {
                base_color: [0.88, 0.35, 0.22, 1.0],
                metallic: 0.15,
                roughness: 0.4,
                clearcoat: 0.7,
                clearcoat_roughness: 0.1,
                shading_model: ShadingModel::Physical,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(-1.15, 0.25, 0.2)),
        )
        .unwrap(),
    );
    frame.draws.push(
        Draw::new(
            n_right,
            sphere,
            Arc::new(Material {
                base_color: [0.25, 0.65, 0.92, 1.0],
                metallic: 0.75,
                roughness: 0.28,
                iridescence: 0.5,
                shading_model: ShadingModel::Physical,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(1.15, 0.25, 0.2)),
        )
        .unwrap(),
    );

    let gpu_img = gpu_parity.render_to_rgba(&frame, 256, 256).unwrap();
    let mut cpu_fb = SoftwareFramebuffer::new(256, 256).unwrap();
    cpu_fb.render(&frame).unwrap();
    let (psnr, ssim, mae, max_diff) = diff_metrics(&gpu_img.rgba, cpu_fb.rgba8());
    eprintln!(
        "CPU<->GPU Parity (256x256, {:?}): PSNR={psnr:.2} dB, SSIM={ssim:.4}, MAE={mae:.2}, max_diff={max_diff}",
        gpu_parity.adapter_info().backend
    );
    assert!(
        psnr >= 30.0 && ssim >= 0.95,
        "CPU<->GPU parity below threshold: PSNR={psnr:.2} dB, SSIM={ssim:.4}, MAE={mae:.2}, max={max_diff}"
    );

    // 2. Render Showcase PNGs (saved when TRIA_WRITE_EVIDENCE is set on Vulkan)
    if std::env::var_os("TRIA_WRITE_EVIDENCE").is_some()
        && matches!(
            gpu_parity.adapter_info().backend,
            tria_wgpu::wgpu::Backend::Vulkan
        )
    {
        let evidence_dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../docs/evidence/images");
        let extra_dir = std::env::var_os("TRIA_EXTRA_EVIDENCE_DIR").map(std::path::PathBuf::from);
        let save_png = |name: &str, w: u32, h: u32, rgba: &[u8]| {
            write_png(&evidence_dir.join(name), w, h, rgba);
            if let Some(dir) = &extra_dir {
                write_png(&dir.join(name), w, h, rgba);
            }
        };

        // Side-by-side GPU (left) vs CPU (right) parity image (512x256)
        let mut side = vec![0u8; 512 * 256 * 4];
        for y in 0..256 {
            let src_off = y * 256 * 4;
            let dst_left = y * 512 * 4;
            let dst_right = dst_left + 256 * 4;
            side[dst_left..dst_left + 256 * 4]
                .copy_from_slice(&gpu_img.rgba[src_off..src_off + 256 * 4]);
            side[dst_right..dst_right + 256 * 4]
                .copy_from_slice(&cpu_fb.rgba8()[src_off..src_off + 256 * 4]);
        }
        save_png("v1_cpu_gpu_parity.png", 512, 256, &side);

        // Showcase 1: Full Multi-Pass Physical PBR + 4-CSM + Clustered Lights + IBL + Bloom + SSAO + ACES + FXAA
        let mut gpu_hi = make_renderer(4, 1024);
        let (sw, sh) = (800u32, 500u32);
        let s_eye = Vec3::new(0.0, 2.8, 7.6);
        let s_view = Mat4::look_at_rh(s_eye, Vec3::new(0.0, 0.5, 0.0), Vec3::Y).unwrap();
        let s_proj = Mat4::perspective_rh_zo(0.72, sw as f32 / sh as f32, 0.1, 60.0).unwrap();

        let mut pbr_frame = Frame::new_with_camera(s_view, s_proj, s_eye);
        pbr_frame.clear = [0.015, 0.022, 0.038, 1.0];
        pbr_frame.sun.direction = Vec3::new(-0.45, 0.82, 0.50).try_normalize().unwrap();
        pbr_frame.sun.color = [4.8, 4.4, 3.9];
        pbr_frame.environment = Some(studio_hdr_ibl());
        pbr_frame.csm = Some(CsmSettings {
            cascade_count: 4,
            resolution: 1024,
            max_distance: 45.0,
            ..Default::default()
        });
        pbr_frame.post_process = PostProcessConfig::cinematic();
        pbr_frame.lights.fog = Fog::Exp2 {
            color: [0.015, 0.022, 0.038],
            density: 0.022,
        };
        for i in 0..16u32 {
            let a = i as f32 * TAU / 16.0;
            pbr_frame.lights.points.push(PointLight {
                position: Vec3::new(a.cos() * 4.2, 1.2 + (i % 2) as f32 * 0.6, a.sin() * 3.0),
                color: [
                    0.5 + 0.5 * a.cos(),
                    0.5 + 0.5 * (a + 2.09).cos(),
                    0.5 + 0.5 * (a + 4.18).cos(),
                ],
                intensity: 3.5,
                range: 5.5,
            });
        }
        let mut sc = Scene::new();
        let sphere_hi = Arc::new(MeshData::uv_sphere(0.72, 48, 32).unwrap());
        let torus_hi = Arc::new(MeshData::torus(0.62, 0.22, 48, 24).unwrap());
        let plinth = Arc::new(MeshData::cuboid(12.0, 0.3, 9.0).unwrap());
        let checker_hi = Arc::new(solid_checker_tex(128, 128));
        let bump_hi = Arc::new(bumpy_normal_tex(128, 128));

        let n0 = sc.add_root(Node::new("plinth")).unwrap();
        pbr_frame.draws.push(
            Draw::new(
                n0,
                plinth,
                Arc::new(Material {
                    base_color: [0.55, 0.58, 0.64, 1.0],
                    texture: Some(checker_hi),
                    roughness: 0.42,
                    metallic: 0.1,
                    base_color_uv: TextureTransform {
                        offset: [0.0, 0.0],
                        scale: [3.0, 2.0],
                        rotation: 0.0,
                    },
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::new(0.0, -0.85, 0.0)),
            )
            .unwrap(),
        );

        let showcase_mats = [
            // Clearcoat crimson lacquer
            (
                -2.6,
                0.2,
                Material {
                    base_color: [0.85, 0.08, 0.12, 1.0],
                    metallic: 0.25,
                    roughness: 0.24,
                    clearcoat: 1.0,
                    clearcoat_roughness: 0.05,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                },
            ),
            // Bumpy normal-mapped brushed gold
            (
                -1.3,
                0.2,
                Material {
                    base_color: [1.0, 0.76, 0.34, 1.0],
                    metallic: 0.95,
                    roughness: 0.28,
                    normal_texture: Some(bump_hi),
                    normal_scale: 0.85,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                },
            ),
            // Thin-film iridescent chrome + HDR bloom emissive ring
            (
                0.0,
                0.3,
                Material {
                    base_color: [0.92, 0.94, 0.98, 1.0],
                    metallic: 0.9,
                    roughness: 0.16,
                    iridescence: 1.0,
                    iridescence_ior: 1.45,
                    iridescence_thickness: 430.0,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                },
            ),
            // Charlie sheen velvet plum
            (
                1.3,
                0.2,
                Material {
                    base_color: [0.22, 0.08, 0.34, 1.0],
                    metallic: 0.0,
                    roughness: 0.82,
                    sheen_color: [0.95, 0.55, 0.95],
                    sheen_roughness: 0.35,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                },
            ),
            // HDR Emissive Bloom Beacon
            (
                2.6,
                0.2,
                Material {
                    base_color: [0.15, 0.65, 1.0, 1.0],
                    emissive: [0.25, 0.75, 1.0],
                    emissive_strength: 5.0,
                    roughness: 0.2,
                    ..Default::default()
                },
            ),
        ];
        for (i, (x, y, mat)) in showcase_mats.into_iter().enumerate() {
            let nid = sc.add_root(Node::new(format!("hero_{i}"))).unwrap();
            let mesh = if i == 2 {
                torus_hi.clone()
            } else {
                sphere_hi.clone()
            };
            let model = if i == 2 {
                Mat4::from_translation(Vec3::new(x, y + 0.15, 0.2)).mul_mat4(
                    Mat4::from_quat(Quat::from_axis_angle(Vec3::X, 0.65).unwrap()).unwrap(),
                )
            } else {
                Mat4::from_translation(Vec3::new(x, y, 0.2))
            };
            pbr_frame
                .draws
                .push(Draw::new(nid, mesh, Arc::new(mat), model).unwrap());
        }
        let pbr_img = gpu_hi.render_to_rgba(&pbr_frame, sw, sh).unwrap();
        save_png("v1_pbr_csm_ibl_bloom.png", sw, sh, &pbr_img.rgba);

        // Showcase 2: Live `tria-shader` presets + 3D Gaussian Splats + Particles + Debug AABB
        let mut st = Stage::default();
        st.time = 1.4;
        st.csm = Some(CsmSettings::default());
        st.environment = Some(studio_hdr_ibl());
        st.post_process = PostProcessConfig::cinematic();
        let m_sphere = st.meshes.insert(MeshData::uv_sphere(0.75, 44, 28).unwrap());
        let m_floor = st.meshes.insert(MeshData::cuboid(11.0, 0.2, 8.0).unwrap());
        let mat_floor = st.materials.insert(Material {
            base_color: [0.16, 0.19, 0.24, 1.0],
            roughness: 0.45,
            metallic: 0.15,
            ..Default::default()
        });
        let nf = st.scene.add_root(Node::new("floor")).unwrap();
        st.scene
            .node_mut(nf)
            .unwrap()
            .transform_mut()
            .set_translation(Vec3::new(0.0, -0.85, 0.0));
        st.attach(nf, m_floor, mat_floor).unwrap();

        let shader_entries: Vec<(&str, String, f32, bool)> = vec![
            (
                "hologram",
                {
                    let (g, o) = shader_presets::hologram();
                    g.compile_wgsl(o).unwrap().wgsl
                },
                -2.4,
                true,
            ),
            (
                "marble",
                {
                    let (g, o) = shader_presets::marble();
                    g.compile_wgsl(o).unwrap().wgsl
                },
                -0.8,
                false,
            ),
            (
                "iridescent_plasma",
                {
                    let (g, o) = shader_presets::iridescent_plasma();
                    g.compile_wgsl(o).unwrap().wgsl
                },
                0.8,
                false,
            ),
            (
                "displaced_waves",
                {
                    let (g, o, d) = shader_presets::displaced_waves();
                    g.compile_wgsl_with_displacement(o, d).unwrap().wgsl
                },
                2.4,
                false,
            ),
        ];
        for (name, wgsl, x, blend) in shader_entries {
            let mut n = Node::new(name);
            *n.transform_mut() = Transform::new(Vec3::new(x, 0.15, 0.0), Quat::IDENTITY, Vec3::ONE);
            let nid = st.scene.add_root(n).unwrap();
            let sh = st.register_shader(CustomShaderSource::new(name, wgsl));
            let mat = st.materials.insert(Material {
                blend,
                shading_model: ShadingModel::CustomShader(sh),
                ..Default::default()
            });
            st.attach(nid, m_sphere, mat).unwrap();
        }
        // Add a ring of colorful 3D Gaussian splats floating above
        let mut splats = Vec::new();
        for i in 0..36u32 {
            let a = i as f32 * TAU / 36.0;
            splats.push(SplatRecord {
                position: [a.cos() * 2.8, 1.55 + (a * 3.0).sin() * 0.2, a.sin() * 1.4],
                opacity: 0.85,
                scale_or_conic: [0.16, 0.16, 0.16],
                radius_px: 12.0,
                rotation: [0.0, 0.0, 0.0, 1.0],
                color: [
                    0.5 + 0.5 * a.cos(),
                    0.5 + 0.5 * (a + 2.09).cos(),
                    0.5 + 0.5 * (a + 4.18).cos(),
                    0.85,
                ],
            });
        }
        st.splat_batches.push(SplatBatch {
            splats: splats.into(),
            projected: false,
            model: Mat4::IDENTITY,
        });
        // Add glowing additive sparks
        let mut parts = Vec::new();
        for i in 0..48u32 {
            let a = i as f32 * TAU / 48.0;
            parts.push(ParticleInstance {
                position_size: [
                    a.cos() * 3.4,
                    -0.35 + (i % 6) as f32 * 0.25,
                    1.2 + a.sin() * 0.9,
                    0.14,
                ],
                color: [1.0, 0.65, 0.18, 0.85],
            });
        }
        st.particle_batches.push(ParticleBatch {
            instances: parts.into(),
            additive: true,
            texture: None,
        });
        let mut dbg = DebugLineBatch {
            vertices: Vec::new(),
            depth_test: true,
        };
        if let Some(aabb) =
            tria_geometry::Aabb::new(Vec3::new(-3.4, -0.7, -1.0), Vec3::new(3.4, 1.9, 1.0))
        {
            dbg.push_aabb(aabb, [0.25, 0.95, 0.65, 0.85]);
        }
        st.debug_lines.push(dbg);

        let fx_frame = st
            .extract_with_camera(s_view, s_proj, s_eye, false)
            .unwrap();
        let fx_img = gpu_hi.render_to_rgba(&fx_frame, sw, sh).unwrap();
        save_png("v1_shaders_splats_particles.png", sw, sh, &fx_img.rgba);
    }
}
