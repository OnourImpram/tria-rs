//! Exact per-segment range controls for varying raw MASKs, including shared indices
//! and the original geometry cache's morph/skin/center-color semantics.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;

use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SkinPalette, SoftwareFramebuffer};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer};

const SIZE: u32 = 65;
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

fn renderer(force_tier1: bool, sample_count: u32, tier: RenderTier) -> Renderer {
    let gpu = pollster::block_on(Renderer::headless(Options {
        force_tier1,
        sample_count,
        shadow_size: 0,
        ..Default::default()
    }))
    .unwrap();
    assert_eq!(gpu.tier(), tier);
    assert_eq!(gpu.sample_count(), sample_count);
    eprintln!(
        "R29_SEGMENT {tier:?} samples={sample_count} {:?}",
        gpu.adapter_info()
    );
    gpu
}

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.13, 0.67],
    }
}

fn material(cutoff: Option<f32>, factor: f32, rgb: [f32; 3], blend: bool) -> Arc<Material> {
    Arc::new(Material {
        base_color: [rgb[0], rgb[1], rgb[2], factor],
        unlit: true,
        alpha_cutoff: cutoff,
        blend,
        double_sided: true,
        ..Default::default()
    })
}

fn add(frame: &mut Frame, mesh: Arc<MeshData>, material: Arc<Material>) {
    frame.draws.push(
        Draw::new(
            Scene::new().add_root(Node::new("raw extrema")).unwrap(),
            mesh,
            material,
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
}

fn background() -> Frame {
    let eye = Vec3::Z * 4.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_3, 1., 0.1, 30.).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0., 0., 0., 1.];
    frame.lights.sun = None;
    add(
        &mut frame,
        Arc::new(MeshData::plane(6., 6.).unwrap()),
        material(None, 1., [0., 1., 0.], false),
    );
    frame
}

fn diffuse_difference(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}

fn cpu(frame: &Frame) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    fb.render_with_workers(frame, 1).unwrap();
    fb
}

fn gpu_image(gpu: &mut Renderer, frame: &Frame) -> Vec<u8> {
    gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba
}

/// The first two segments share a vertex behind the near plane. Their visible
/// parts are disjoint, and the last segment has unrelated extrema. A single
/// mesh-wide maximum/minimum cannot certify the first segment's coverage.
fn lines(alphas: [f32; 5], which: usize, reverse: bool) -> Arc<MeshData> {
    let vertices = [
        Vec3::new(-0.01, 0., 3.95),
        Vec3::new(0.30, 0., 3.0),
        Vec3::new(-0.4, 0.3, 3.0),
        Vec3::new(-0.45, -0.4, 3.0),
        Vec3::new(-0.10, -0.4, 3.0),
    ]
    .map(vertex)
    .to_vec();
    let mut indices = match which {
        0 => vec![0, 1, 0, 2, 3, 4],
        1 => vec![0, 1],
        2 => vec![0, 2, 3, 4],
        _ => unreachable!(),
    };
    if reverse {
        for pair in indices.as_chunks_mut::<2>().0 {
            pair.swap(0, 1);
        }
    }
    let colors = [
        [1., 0.1, 0.5, alphas[0]],
        [0.2, 0.7, 1., alphas[1]],
        [0.8, 0.1, 0.3, alphas[2]],
        [0.1, 0.2, 0.8, alphas[3]],
        [0.8, 0.1, 0.9, alphas[4]],
    ];
    Arc::new(
        MeshData::from_lines(vertices, indices)
            .unwrap()
            .with_colors(colors.to_vec())
            .unwrap(),
    )
}

#[test]
#[ignore = "requires a real adapter"]
fn raw_mask_segment_extrema_are_not_mesh_wide_extrema() {
    let mut failures = Vec::new();
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = renderer(force_tier1, samples, tier);
        let back = gpu_image(&mut gpu, &background());
        for reverse in [false, true] {
            // The first segment has maximum .8, but other segments reach 1.
            // The high threshold must never retain the first segment.
            let alphas = [0.2, 0.8, 1., 1., 1.];
            for cutoff in [0.9, 1.] {
                let mask = material(Some(cutoff), 1., [1.; 3], false);
                let mut combined = background();
                add(&mut combined, lines(alphas, 0, reverse), mask.clone());
                let mut expected = background();
                add(&mut expected, lines(alphas, 2, reverse), mask);
                assert!(cpu(&combined) == cpu(&expected));
                let actual = gpu_image(&mut gpu, &combined);
                let reference = gpu_image(&mut gpu, &expected);
                assert!(diffuse_difference(&reference, &back) > 0);
                let diff = diffuse_difference(&actual, &reference);
                eprintln!(
                    "R29_SEGMENT_MAX {tier:?} samples={samples} reverse={reverse} cutoff={cutoff:?} difference={diff}"
                );
                if diff != 0 {
                    failures.push(format!(
                        "{tier:?} {samples}× reverse={reverse} max={cutoff}"
                    ));
                }
            }
            // The first segment has minimum .4, but the shared and disjoint
            // segments have lower alpha. Equality must keep every sample of
            // the first segment, including partially covered MSAA endpoints.
            let alphas = [0.8, 0.4, 0.1, 0.1, 0.1];
            let mask = material(Some(0.4), 1., [1.; 3], false);
            let mut combined = background();
            add(&mut combined, lines(alphas, 0, reverse), mask.clone());
            let mut expected = background();
            add(
                &mut expected,
                lines(alphas, 1, reverse),
                material(None, 1., [1.; 3], false),
            );
            add(&mut expected, lines(alphas, 2, reverse), mask);
            assert!(cpu(&combined) == cpu(&expected));
            let actual = gpu_image(&mut gpu, &combined);
            let reference = gpu_image(&mut gpu, &expected);
            assert!(diffuse_difference(&reference, &back) > 0);
            let diff = diffuse_difference(&actual, &reference);
            eprintln!(
                "R29_SEGMENT_MIN {tier:?} samples={samples} reverse={reverse} cutoff=0.4 difference={diff}"
            );
            if diff != 0 {
                failures.push(format!("{tier:?} {samples}× reverse={reverse} min"));
            }
        }
        // Different alphas in a PointList are still singleton primitive values.
        let points = |indices| {
            Arc::new(
                MeshData::from_points(
                    vec![
                        vertex(Vec3::new(-0.3, 0., 1.)),
                        vertex(Vec3::new(0.3, 0., 1.)),
                    ],
                    indices,
                )
                .unwrap()
                .with_colors(vec![[1., 0., 0., 0.2], [0., 0., 1., 0.8]])
                .unwrap(),
            )
        };
        for (cutoff, ids) in [
            (0.2, vec![0, 1]),
            (0.8, vec![1]),
            (0.8_f32.next_up(), Vec::new()),
        ] {
            let mut actual = background();
            add(
                &mut actual,
                points(vec![0, 1]),
                material(Some(cutoff), 1., [1.; 3], false),
            );
            let mut expected = background();
            if !ids.is_empty() {
                add(
                    &mut expected,
                    points(ids),
                    material(None, 1., [1.; 3], false),
                );
            }
            assert!(cpu(&actual) == cpu(&expected));
            let actual = gpu_image(&mut gpu, &actual);
            let expected = gpu_image(&mut gpu, &expected);
            let diff = diffuse_difference(&actual, &expected);
            eprintln!(
                "R29_POINT_SINGLETON {tier:?} samples={samples} cutoff={cutoff:?} difference={diff}"
            );
            if diff != 0 {
                failures.push(format!("{tier:?} {samples}× point {cutoff:?}"));
            }
        }
        gpu.check_errors().unwrap();
    }
    assert!(
        failures.is_empty(),
        "R29 exact segment extrema failures: {failures:?}"
    );
}

/// Use sparse, repeated original indices above 65535 with distinct per-vertex
/// morph deltas and skin joints. Only six index occurrences are rendered.
fn posed_mesh() -> Arc<MeshData> {
    const N: usize = 65540;
    let mut vertices = vec![vertex(Vec3::new(0., 0., 0.3)); N];
    let mut colors = vec![[1., 1., 1., 0.3]; N];
    let mut deltas = vec![[0.; 3]; N];
    let mut joints = vec![[0; 4]; N];
    let mut weights = vec![[0.; 4]; N];
    for (slot, position) in [
        Vec3::new(-0.65, -0.25, 0.3),
        Vec3::new(-0.3, 0.4, 0.3),
        Vec3::new(0.2, -0.25, 0.3),
        Vec3::new(0.45, 0.25, 0.3),
    ]
    .into_iter()
    .enumerate()
    {
        let i = 65536 + slot;
        vertices[i] = vertex(position);
        colors[i] = [0.2 + 0.2 * slot as f32, 0.8, 0.1, 0.25 + 0.2 * slot as f32];
        deltas[i] = [0.03125 * (slot as f32 + 1.), 0.0625, 0.];
        joints[i] = [slot as u16 % 2, 0, 0, 0];
        weights[i] = [1., 0., 0., 0.];
    }
    Arc::new(
        MeshData::from_lines(vertices, vec![65538, 65536, 65536, 65539, 65539, 65537])
            .unwrap()
            .with_colors(colors)
            .unwrap()
            .with_skinning(joints, weights)
            .unwrap()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: deltas,
                ..Default::default()
            }])
            .unwrap(),
    )
}

fn posed_frame(mesh: Arc<MeshData>, material: Arc<Material>, posed: bool) -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0.; 4];
    frame.skin_palettes.push(SkinPalette::new(vec![
        Mat4::from_translation(Vec3::new(0.125, 0., 0.)),
        Mat4::from_translation(Vec3::new(-0.125, 0.0625, 0.)),
    ]));
    add(&mut frame, mesh, material);
    if posed {
        frame.draws[0].skin_index = Some(0);
        frame.draws[0].morph_weights = vec![1.];
    }
    frame
}

#[test]
#[ignore = "requires a real adapter"]
fn raw_mask_expansion_preserves_pose_center_color_and_bounded_cache_reuse() {
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = renderer(force_tier1, samples, tier);
        let mesh = posed_mesh();
        let opaque = material(None, 1., [1.; 3], false);
        let blend = material(None, 0.5, [1.; 3], true);
        let mask = material(Some(0.), 1., [1.; 3], false);
        let opaque_frame = posed_frame(mesh.clone(), opaque.clone(), true);
        let blend_frame = posed_frame(mesh.clone(), blend, true);
        let mask_frame = posed_frame(mesh.clone(), mask, true);

        let rest = gpu_image(&mut gpu, &posed_frame(mesh.clone(), opaque, false));
        let before = gpu_image(&mut gpu, &opaque_frame);
        let blend_before = gpu_image(&mut gpu, &blend_frame);
        assert!(
            diffuse_difference(&rest, &before) > 0,
            "pose must move raw coverage"
        );
        assert!(
            diffuse_difference(&blend_before, &before) > 0,
            "blend control"
        );
        let first = gpu.render_to_rgba(&mask_frame, SIZE, SIZE).unwrap();
        // Cutoff zero preserves every segment's original color and depth. The
        // alternate buffer must use the original source vertex indices in
        // both morph delta lookup and skinning.
        assert_eq!(diffuse_difference(&first.rgba, &before), 0);
        assert_eq!(first.stats.mesh_uploads, 1, "one lazy alternate buffer");
        assert_eq!(first.stats.resident_meshes, 1);
        let repeat = gpu.render_to_rgba(&mask_frame, SIZE, SIZE).unwrap();
        assert_eq!(diffuse_difference(&repeat.rgba, &first.rgba), 0);
        assert_eq!(
            repeat.stats.mesh_uploads, 0,
            "reuse the same source-bound buffer"
        );
        assert_eq!(
            diffuse_difference(&gpu_image(&mut gpu, &opaque_frame), &before),
            0
        );
        assert_eq!(
            diffuse_difference(&gpu_image(&mut gpu, &blend_frame), &blend_before),
            0
        );

        // A masked draw, then ordinary draw, then another masked draw with
        // equal depth and a different color. The last must remain behind
        // the ordinary draw, even where the first draw has mask holes.
        let mut ordered = posed_frame(
            mesh.clone(),
            material(Some(0.5), 1., [1., 0.3, 0.2], false),
            true,
        );
        let mut fill = ordered.draws[0].clone();
        fill.material = material(None, 1., [0.2, 1., 0.3], false);
        ordered.draws.push(fill);
        let expected = gpu_image(&mut gpu, &ordered);
        let mut later = ordered.draws[0].clone();
        later.material = material(Some(0.), 1., [0.2, 0.3, 1.], false);
        ordered.draws.push(later);
        assert_eq!(
            diffuse_difference(&gpu_image(&mut gpu, &ordered), &expected),
            0
        );

        drop(ordered);
        drop(mask_frame);
        drop(blend_frame);
        drop(opaque_frame);
        drop(mesh);
        let retired = gpu
            .render_to_rgba(&Frame::new(Mat4::IDENTITY, Vec3::Z), SIZE, SIZE)
            .unwrap();
        assert_eq!(
            retired.stats.resident_meshes, 0,
            "retire both buffers with source"
        );
        gpu.check_errors().unwrap();
        eprintln!(
            "R29_SEGMENT_CACHE {tier:?} samples={samples} lazy_upload=1 reuse=0 retire=0 exact_pose_rgba=true"
        );
    }
}
