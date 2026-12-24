//! R30 composition witness: strict PLY -> projected EWA splat, with a shared-source
//! varying raw LineList MASK in front of or behind the splat's center-depth plane.
//! Within each backend, ordinary accepted-only lines provide an exact reference.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, Material, SoftwareFramebuffer, SplatBatch, SplatRecord, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_splats::{SH_C0, SplatCloud};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 65;
const CENTER: u32 = SIZE / 2;
const CASES: [(f32, i32); 2] = [
    (core::f32::consts::FRAC_PI_4, 1),
    (-core::f32::consts::FRAC_PI_4, -1),
];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

fn strict_ply_splat(angle: f32) -> Frame {
    let eye = Vec3::new(0.0, 0.0, 3.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 10.0).unwrap();

    // Self-authored standard float PLY: DC red, raw log-scales/logit opacity,
    // scalar-first Z rotation. Strict parser performs training activation.
    let fields = [
        "x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2", "opacity", "scale_0", "scale_1", "scale_2",
        "rot_0", "rot_1", "rot_2", "rot_3",
    ];
    let half = angle * 0.5;
    let values = [
        0.0_f32,
        0.0,
        0.0,
        0.5 / SH_C0,
        -0.5 / SH_C0,
        -0.5 / SH_C0,
        9.0_f32.ln(),
        0.45_f32.ln(),
        0.055_f32.ln(),
        0.08_f32.ln(),
        half.cos(),
        0.0,
        0.0,
        half.sin(),
    ];
    let mut ply = b"ply\nformat ascii 1.0\nelement vertex 1\n".to_vec();
    for name in fields {
        ply.extend(format!("property float {name}\n").as_bytes());
    }
    ply.extend(b"end_header\n");
    ply.extend(
        values
            .iter()
            .map(f32::to_string)
            .collect::<Vec<_>>()
            .join(" ")
            .as_bytes(),
    );
    ply.push(b'\n');
    let cloud = SplatCloud::parse_3dgs_ply(&ply, 1).unwrap();
    assert_eq!(cloud.len(), 1);
    assert_eq!(cloud.sh_degree(), 0);
    let s = &cloud.splats()[0];
    assert!((s.opacity - 0.9).abs() < 1e-6);
    assert!((s.scale.x - 0.45).abs() < 1e-6);
    assert!((s.scale.y - 0.055).abs() < 1e-6);
    let projected = cloud.project_and_sort(view, projection, SIZE, SIZE, 0.05);
    assert_eq!(projected.len(), 1);
    let p = projected[0];
    assert!(p.ndc_pos[0].abs() < 1e-6 && p.ndc_pos[1].abs() < 1e-6);
    assert!((p.ndc_pos[2] - 3.0).abs() < 1e-6);
    assert!(p.radius_px > 8.0);
    assert!(p.conic[1] * angle < -0.05);
    assert!(p.rgba[0] > 0.99 && p.rgba[1].abs() < 1e-6 && p.rgba[2].abs() < 1e-6);
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    f.splat_batches.push(SplatBatch {
        splats: vec![SplatRecord {
            position: p.ndc_pos,
            opacity: p.rgba[3],
            scale_or_conic: p.conic,
            radius_px: p.radius_px,
            rotation: [0.0, 0.0, 0.0, 1.0],
            color: p.rgba,
        }]
        .into(),
        projected: true,
        model: Mat4::IDENTITY,
    });
    f
}

fn raw_lines(f: &Frame, sign: i32, z: f32, both: bool) -> Arc<MeshData> {
    let depth = f.eye.z - z;
    let world_per_pixel = 2.0 * depth / (SIZE as f32 * f.projection.elements[0]);
    let vertex = |x: f32, y: f32| Vertex {
        position: Vec3::new(x * world_per_pixel, y * world_per_pixel, z),
        normal: Vec3::Z,
        uv: [0.0, 0.0],
    };
    let y = 5.0 * sign as f32;
    // These two disjoint lines cover opposite bright lobes of the tilted
    // splat. High-min line survives cutoff .6; low-max line is entirely cut.
    // Keep all vertices/attributes in the reference, only change its indices.
    Arc::new(
        MeshData::from_lines(
            vec![
                vertex(2.0, y),
                vertex(8.0, y),
                vertex(-8.0, -y),
                vertex(-2.0, -y),
            ],
            if both { vec![0, 1, 2, 3] } else { vec![0, 1] },
        )
        .unwrap()
        .with_colors(vec![
            [0.0, 0.0, 1.0, 0.75],
            [0.0, 0.0, 1.0, 0.85],
            [0.0, 0.0, 1.0, 0.15],
            [0.0, 0.0, 1.0, 0.25],
        ])
        .unwrap(),
    )
}

fn draw_lines(frame: &Frame, mesh: Arc<MeshData>, mask: bool) -> Frame {
    let mut f = frame.clone();
    let node = Scene::new()
        .add_root(Node::new("raw MASK + PLY EWA"))
        .unwrap();
    f.draws.push(
        Draw::new(
            node,
            mesh,
            Arc::new(Material {
                unlit: true,
                base_color: [1.0; 4],
                alpha_cutoff: mask.then_some(0.6),
                double_sided: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    f
}

fn cpu(f: &Frame) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    target.render_with_workers(f, 1).unwrap();
    target
}

fn pixel(rgba: &[u8], x: u32, y: u32) -> [u8; 4] {
    let at = (4 * (y * SIZE + x)) as usize;
    rgba[at..at + 4].try_into().unwrap()
}

fn lobe_centers(sign: i32) -> [(u32, u32); 2] {
    [
        (CENTER + 5, (CENTER as i32 - 5 * sign) as u32),
        (CENTER - 5, (CENTER as i32 + 5 * sign) as u32),
    ]
}

// Use a local 5×5 pixel neighborhood for positive coverage, not as an image
// tolerance. Different MSAA sample locations/raster edge rules don't have to
// paint the exact same single pixel on every backend.
fn region_witness(
    base: &[u8],
    actual: &[u8],
    (x, y): (u32, u32),
    predicate: impl Fn([u8; 4], [u8; 4]) -> bool,
) -> bool {
    (y - 2..=y + 2)
        .any(|py| (x - 2..=x + 2).any(|px| predicate(pixel(base, px, py), pixel(actual, px, py))))
}

fn positive_witnesses(
    splat_only: &[u8],
    all_opaque: &[u8],
    masked: &[u8],
    behind: &[u8],
    sign: i32,
) {
    let [high, low] = lobe_centers(sign);
    for (x, y) in [high, low] {
        let p = pixel(splat_only, x, y);
        assert!(p[0] > 100 && p[1] <= 2 && p[2] <= 2 && p[3] == 255);
    }
    assert_ne!(all_opaque, masked, "rejected segment must reveal splat");
    assert_ne!(behind, masked, "true center depth must affect visibility");
    assert!(
        region_witness(splat_only, masked, high, |s, m| s[0] > 100
            && m[2] > 0
            && m[0] < s[0]),
        "surviving near line occludes the bright high-alpha lobe"
    );
    assert!(
        region_witness(masked, all_opaque, low, |m, o| m[0] > 100
            && m[2] <= 2
            && o[2] > 0
            && o[0] < m[0]),
        "cut-out low-alpha line reveals an actual bright PLY lobe"
    );
    assert!(
        region_witness(masked, behind, high, |m, b| m[2] > 0 && b[0] > m[0]),
        "same accepted line behind the splat does not hide it"
    );
}

#[test]
fn cpu_strict_ply_projected_splat_respects_raw_mask_depth() {
    for (angle, sign) in CASES {
        let base = strict_ply_splat(angle);
        let near = raw_lines(&base, sign, 1.0, true);
        let splat_only = cpu(&base);
        let all_opaque = cpu(&draw_lines(&base, near.clone(), false));
        let masked_frame = draw_lines(&base, near, true);
        let masked = cpu(&masked_frame);
        let reference = cpu(&draw_lines(
            &base,
            raw_lines(&base, sign, 1.0, false),
            false,
        ));
        let mut behind_frame = draw_lines(&base, raw_lines(&base, sign, -1.0, false), false);
        let behind = cpu(&behind_frame);
        assert_eq!(masked.pixels(), reference.pixels());
        assert_eq!(masked.depth(), reference.depth());
        let mut no_splat = masked_frame;
        no_splat.splat_batches.clear();
        behind_frame.splat_batches.clear();
        let near_only = cpu(&no_splat);
        let far_only = cpu(&behind_frame);
        // Both lines have identical screen coordinates (depth 2 vs 4,
        // proportional x/y). Rule out a change in bare line coverage as the
        // cause of the behind-line positive witness.
        assert_eq!(near_only.pixels(), far_only.pixels());
        assert_eq!(
            masked.depth(),
            near_only.depth(),
            "splat never writes depth"
        );
        assert_eq!(behind.depth(), far_only.depth(), "splat never writes depth");
        let [high, low] = lobe_centers(sign);
        let index = |(x, y): (u32, u32)| (y * SIZE + x) as usize;
        assert!(masked.depth()[index(high)] < behind.depth()[index(high)]);
        assert!(behind.depth()[index(high)] < 1.0);
        assert_eq!(masked.depth()[index(low)], 1.0);
        assert_eq!(behind.depth()[index(low)], 1.0);
        positive_witnesses(
            splat_only.pixels().as_flattened(),
            all_opaque.pixels().as_flattened(),
            masked.pixels().as_flattened(),
            behind.pixels().as_flattened(),
            sign,
        );
        eprintln!(
            "R30_SPLAT_RAW_MASK_CPU angle={angle} exact_rgba_depth=true bare_coverage_equal=true"
        );
    }
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_strict_ply_projected_splat_respects_raw_mask_depth_and_cache() {
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if std::env::var_os("TRIA_EWA_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        }
        eprintln!(
            "R30_SPLAT_RAW_MASK_ADAPTER {tier:?} samples={samples} {:?}",
            gpu.adapter_info()
        );
        for (angle, sign) in CASES {
            let base = strict_ply_splat(angle);
            let only = gpu.render_to_rgba(&base, SIZE, SIZE).unwrap();
            assert_eq!(only.stats.resident_meshes, 0);
            assert_eq!(only.stats.mesh_uploads, 0);

            let near = raw_lines(&base, sign, 1.0, true);
            let all_frame = draw_lines(&base, near.clone(), false);
            let all = gpu.render_to_rgba(&all_frame, SIZE, SIZE).unwrap();
            assert_eq!(all.stats.mesh_uploads, 1);
            assert_eq!(all.stats.resident_meshes, 1);

            let masked_frame = draw_lines(&base, near, true);
            let actual = gpu.render_to_rgba(&masked_frame, SIZE, SIZE).unwrap();
            assert_eq!(actual.stats.mesh_uploads, 1, "one lazy alternate");
            assert_eq!(actual.stats.resident_meshes, 1);
            let repeat = gpu.render_to_rgba(&masked_frame, SIZE, SIZE).unwrap();
            assert_eq!(repeat.rgba, actual.rgba);
            assert_eq!(repeat.stats.mesh_uploads, 0);
            assert_eq!(repeat.stats.resident_meshes, 1);

            let mut reference_frame = draw_lines(&base, raw_lines(&base, sign, 1.0, false), false);
            let reference = gpu.render_to_rgba(&reference_frame, SIZE, SIZE).unwrap();
            assert_eq!(actual.rgba, reference.rgba);
            assert_eq!(
                reference.stats.mesh_uploads, 1,
                "independent accepted-only mesh"
            );
            assert_eq!(reference.stats.resident_meshes, 2);
            let mut behind_frame = draw_lines(&base, raw_lines(&base, sign, -1.0, false), false);
            let behind = gpu.render_to_rgba(&behind_frame, SIZE, SIZE).unwrap();
            assert_eq!(behind.stats.mesh_uploads, 1, "independent behind mesh");
            assert_eq!(behind.stats.resident_meshes, 3);
            positive_witnesses(&only.rgba, &all.rgba, &actual.rgba, &behind.rgba, sign);

            // The behind witness must not be explained by different bare
            // line coverage. Both frames still own their independent meshes.
            reference_frame.splat_batches.clear();
            behind_frame.splat_batches.clear();
            let near_only = gpu.render_to_rgba(&reference_frame, SIZE, SIZE).unwrap();
            let far_only = gpu.render_to_rgba(&behind_frame, SIZE, SIZE).unwrap();
            assert_eq!(near_only.rgba, far_only.rgba);
            assert_eq!(near_only.stats.mesh_uploads, 0);
            assert_eq!(far_only.stats.mesh_uploads, 0);
            assert_eq!(near_only.stats.resident_meshes, 3);
            assert_eq!(far_only.stats.resident_meshes, 3);

            // The splat batches use their separate dynamic instance storage;
            // keeping only the projected cloud must not keep raw mesh buffers.
            drop(all_frame);
            drop(masked_frame);
            drop(reference_frame);
            drop(behind_frame);
            let retired = gpu.render_to_rgba(&base, SIZE, SIZE).unwrap();
            assert_eq!(retired.rgba, only.rgba);
            assert_eq!(retired.stats.resident_meshes, 0);
            assert_eq!(retired.stats.mesh_uploads, 0);
            gpu.check_errors().unwrap();
            eprintln!(
                "R30_SPLAT_RAW_MASK_GPU {tier:?} samples={samples} angle={angle} exact_rgba=true bare_coverage_equal=true lazy=1 repeat=0 retired=0"
            );
        }
    }
}
