//! The resident cloud against the reference projection, on the same device.
use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, Material, PackedSplats, SplatBatch, SplatCloudBatch, SplatRecord, SplatSorter,
};
use tria_scene::{Node, Scene};

use super::SPLAT_CLOUD_WGSL;
use crate::{Options, Renderer};

const SIZE: (u32, u32) = (160, 112);

fn numbers() -> impl FnMut(f32) -> f32 {
    let mut state = 11_u32;
    move |size| {
        state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        ((state >> 8) as f32 / (1 << 24) as f32 - 0.5) * size
    }
}

fn cloud(count: usize, degree: u8) -> SplatCloudBatch {
    let mut around = numbers();
    let mut sh = Vec::new();
    let records: Vec<_> = (0..count)
        .map(|_| {
            sh.push(std::array::from_fn(|_| {
                [around(0.5), around(0.5), around(0.5)]
            }));
            let opacity = 0.55 + around(0.9);
            SplatRecord {
                position: [around(3.6), around(2.4), around(3.0)],
                opacity,
                scale_or_conic: [
                    0.01 + around(0.019),
                    0.08 + around(0.15),
                    0.05 + around(0.09),
                ],
                radius_px: 0.0,
                rotation: [around(2.0), around(2.0), around(2.0), around(2.0)],
                color: [
                    0.5 + around(1.0),
                    0.5 + around(1.0),
                    0.5 + around(1.0),
                    opacity,
                ],
            }
        })
        .collect();
    SplatCloudBatch {
        splats: PackedSplats::pack(records, Some(&sh), degree).unwrap(),
        ..Default::default()
    }
}

fn look(eye: Vec3, flat: bool) -> Frame {
    let view = Mat4::look_at_rh(eye, Vec3::new(0.1, 0.0, 0.0), Vec3::Y).unwrap();
    let projection = if flat {
        Mat4::orthographic_rh_zo(-2.0, 2.2, -1.5, 1.4, 0.1, 30.0)
    } else {
        Mat4::perspective_rh_zo(0.8, SIZE.0 as f32 / SIZE.1 as f32, 0.1, 30.0)
    };
    Frame::new_with_camera(view, projection.unwrap(), eye)
}

fn with_cube(mut frame: Frame) -> Frame {
    let node = Scene::new().add_root(Node::new("cube")).unwrap();
    let mesh = Arc::new(MeshData::cuboid(0.9, 0.9, 0.9).unwrap());
    let material = Arc::new(Material::default());
    let draw = Draw::new(node, mesh, material, Mat4::IDENTITY).unwrap();
    frame.draws.push(draw);
    frame
}

fn renderer(force_tier1: bool, sample_count: u32) -> Renderer {
    pollster::block_on(Renderer::headless(Options {
        sample_count,
        force_tier1,
        ..Default::default()
    }))
    .unwrap()
}

/// The cloud drawn from the GPU and through [`SplatCloudBatch::project`]. An empty batch beside
/// it is enough to send it the second way.
fn both_ways(gpu: &mut Renderer, frame: &mut Frame, cloud: SplatCloudBatch) -> [Vec<u8>; 2] {
    frame.splat_clouds = vec![cloud];
    frame.splat_batches.clear();
    let resident = gpu.render_to_rgba(frame, SIZE.0, SIZE.1).unwrap().rgba;
    frame.splat_batches = vec![SplatBatch::default()];
    let projected = gpu.render_to_rgba(frame, SIZE.0, SIZE.1).unwrap().rgba;
    [resident, projected]
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn the_shader_draws_what_the_reference_projection_does() {
    let turned = Mat4::from_translation(Vec3::new(0.2, 0.1, -0.3))
        .mul_mat4(Mat4::from_scale(Vec3::new(1.2, 0.6, 1.4)));
    for (tier1, samples) in [(false, 1), (false, 4), (true, 1)] {
        let mut gpu = renderer(tier1, samples);
        for degree in 0..=3 {
            for (flat, srgb, model) in [
                (false, false, Mat4::IDENTITY),
                (false, true, turned),
                (true, false, turned),
            ] {
                let mut frame = with_cube(look(Vec3::new(2.0, 1.4, 3.6), flat));
                let empty = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
                let cloud = SplatCloudBatch {
                    model,
                    srgb,
                    ..cloud(400, degree)
                };
                let [a, b] = both_ways(&mut gpu, &mut frame, cloud);
                let far = a
                    .iter()
                    .zip(&b)
                    .filter(|(a, b)| a.abs_diff(**b) > 3)
                    .count();
                let sum: u64 = a
                    .iter()
                    .zip(&b)
                    .map(|(a, b)| u64::from(a.abs_diff(*b)))
                    .sum();
                let what = format!("tier 1 {tier1}, {samples}x, degree {degree}, flat {flat}");
                assert!(
                    far * 500 < a.len(),
                    "{what}: {far} of {} values differ",
                    a.len()
                );
                assert!(
                    sum < a.len() as u64 / 8,
                    "{what}: the sum of differences is {sum}"
                );
                let seen = a
                    .iter()
                    .zip(&empty)
                    .filter(|(a, b)| a.abs_diff(**b) > 20)
                    .count();
                assert!(
                    seen * 5 > a.len(),
                    "{what}: the cloud covers only {seen} values"
                );
            }
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn moving_uploads_nothing_and_turning_only_the_order() {
    let mut gpu = renderer(false, 1);
    let first = cloud(3000, 1);
    let mut draw = |cloud: &SplatCloudBatch, eye: Vec3, target: Vec3| {
        let view = Mat4::look_at_rh(eye, target, Vec3::Y).unwrap();
        let projection = Mat4::perspective_rh_zo(0.8, 1.4, 0.1, 30.0).unwrap();
        let mut frame = Frame::new_with_camera(view, projection, eye);
        frame.splat_clouds = vec![cloud.clone()];
        gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap();
        gpu.splat_cloud.as_ref().unwrap().uploads
    };
    let eye = Vec3::new(0.0, 0.0, 4.0);
    assert_eq!(draw(&first, eye, Vec3::ZERO), (1, 1));
    assert_eq!(draw(&first, eye, Vec3::ZERO), (1, 1));
    assert_eq!(
        draw(&first, eye + Vec3::X, Vec3::X),
        (1, 1),
        "moved without turning"
    );
    assert_eq!(draw(&first, eye + Vec3::X, Vec3::ZERO), (1, 2), "turned");
    let moved = SplatCloudBatch {
        model: Mat4::from_translation(Vec3::Y),
        srgb: true,
        ..first.clone()
    };
    assert_eq!(
        draw(&moved, eye + Vec3::X, Vec3::ZERO),
        (1, 2),
        "the cloud moved"
    );
    assert_eq!(
        draw(&cloud(3000, 1), eye, Vec3::ZERO),
        (2, 3),
        "another cloud"
    );
}

/// A program that sorts on another thread sees the same picture as soon as its order is there,
/// and until then the one of the last order. Nothing old or broken takes its place.
#[test]
#[ignore = "requires WebGPU adapter"]
fn an_order_from_elsewhere_draws_the_same_picture() {
    let cloud = cloud(40_000, 0);
    let at = |angle: f32| {
        let eye = Vec3::new(5.0 * angle.sin(), 0.4, 5.0 * angle.cos());
        let mut frame = look(eye, false);
        frame.splat_clouds.push(cloud.clone());
        frame
    };
    for tier1 in [false, true] {
        let mut here = renderer(tier1, 1);
        let mut gpu = renderer(tier1, 1);
        gpu.live_readback = true;
        gpu.sort_splats_elsewhere(true);
        let picture = |gpu: &mut Renderer, angle: f32| {
            gpu.render_to_rgba(&at(angle), SIZE.0, SIZE.1).unwrap().rgba
        };
        let order = |sort: crate::SplatSort| {
            let mut sorter = SplatSorter::default();
            let [x, y, z] = sort.axis;
            sorter.sort_now(&cloud.splats, Vec3::new(x, y, z));
            sorter.order().to_vec()
        };
        // The first picture is sorted before it is drawn.
        let first = picture(&mut gpu, 0.0);
        assert_eq!(first, picture(&mut here, 0.0));
        assert_eq!(gpu.take_splat_sort(), None);

        let stale = picture(&mut gpu, 0.1);
        let wanted = picture(&mut here, 0.1);
        assert_ne!(stale, wanted);
        let sort = gpu.take_splat_sort().unwrap();
        assert_eq!(gpu.take_splat_sort(), None);
        picture(&mut gpu, 0.1);
        assert_eq!(gpu.take_splat_sort(), None, "it is on its way");
        assert!(gpu.bring_splat_order(sort, &order(sort)));
        assert!(!gpu.bring_splat_order(sort, &order(sort)), "only once");
        assert_eq!(picture(&mut gpu, 0.1), wanted);
        assert_eq!(gpu.take_splat_sort(), None);

        // Orders that do not fit, and one that a cut has overtaken.
        let twice = (0..40_000).map(|i: u32| i.max(1)).collect();
        for broken in [vec![0; 3], vec![40_000; 40_000], twice] {
            picture(&mut gpu, 0.2);
            let sort = gpu.take_splat_sort().unwrap();
            assert!(!gpu.bring_splat_order(sort, &broken));
        }
        picture(&mut gpu, 0.2);
        let late = gpu.take_splat_sort().unwrap();
        let cut = picture(&mut gpu, 2.0);
        assert_eq!(cut, picture(&mut here, 2.0));
        assert!(!gpu.bring_splat_order(late, &order(late)));
        assert_eq!(picture(&mut gpu, 2.0), cut);

        // Back to sorting here, after an order that the sorter does not know.
        picture(&mut gpu, 2.1);
        let sort = gpu.take_splat_sort().unwrap();
        assert!(gpu.bring_splat_order(sort, &order(sort)));
        gpu.sort_splats_elsewhere(false);
        assert_eq!(picture(&mut gpu, 2.0), cut);
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn two_clouds_are_sorted_into_each_other() {
    let mut gpu = renderer(false, 1);
    let whole = cloud(600, 0);
    let mut frame = look(Vec3::new(1.0, 0.8, 4.0), false);
    frame.splat_clouds = vec![whole.clone()];
    let one = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
    // The same splats in two clouds, each with every second one.
    let mut around = numbers();
    let mut halves = [Vec::new(), Vec::new()];
    for i in 0..600 {
        for _ in 0..45 {
            around(1.0);
        }
        let opacity = 0.55 + around(0.9);
        halves[i % 2].push(SplatRecord {
            position: [around(3.6), around(2.4), around(3.0)],
            opacity,
            scale_or_conic: [
                0.01 + around(0.019),
                0.08 + around(0.15),
                0.05 + around(0.09),
            ],
            radius_px: 0.0,
            rotation: [around(2.0), around(2.0), around(2.0), around(2.0)],
            color: [
                0.5 + around(1.0),
                0.5 + around(1.0),
                0.5 + around(1.0),
                opacity,
            ],
        });
    }
    frame.splat_clouds = halves
        .map(|half| SplatCloudBatch {
            splats: PackedSplats::pack(half, None, 0).unwrap(),
            ..Default::default()
        })
        .into();
    let two = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
    let far = one
        .iter()
        .zip(&two)
        .filter(|(a, b)| a.abs_diff(**b) > 3)
        .count();
    assert!(
        far * 200 < one.len(),
        "{far} of {} values differ",
        one.len()
    );
}

#[test]
fn the_shader_is_valid_and_can_become_glsl_for_webgl2() {
    let module = naga::front::wgsl::parse_str(SPLAT_CLOUD_WGSL).unwrap();
    let info = naga::valid::Validator::new(
        naga::valid::ValidationFlags::all(),
        naga::valid::Capabilities::empty(),
    )
    .validate(&module)
    .unwrap();
    for (entry, stage) in [
        ("vs_cloud", naga::ShaderStage::Vertex),
        ("fs_cloud", naga::ShaderStage::Fragment),
    ] {
        let mut text = String::new();
        let options = naga::back::glsl::Options {
            version: naga::back::glsl::Version::Embedded {
                version: 300,
                is_webgl: true,
            },
            ..Default::default()
        };
        let pipeline = naga::back::glsl::PipelineOptions {
            shader_stage: stage,
            entry_point: entry.into(),
            multiview: None,
        };
        let policy = naga::proc::BoundsCheckPolicies::default();
        naga::back::glsl::Writer::new(&mut text, &module, &info, &options, &pipeline, policy)
            .unwrap()
            .write()
            .unwrap();
        assert!(text.contains("void main"));
    }
}

/// The turn of a raw splat has its scalar last. Read as the first number it stood still.
#[test]
#[ignore = "requires WebGPU adapter"]
fn a_raw_splat_turns_like_the_same_splat_in_a_cloud() {
    let record = |rotation| SplatRecord {
        position: [0.0; 3],
        opacity: 0.9,
        scale_or_conic: [0.6, 0.08, 0.08],
        radius_px: 0.0,
        rotation,
        color: [1.0, 0.4, 0.2, 0.9],
    };
    let mut gpu = renderer(false, 1);
    let mut draw = |rotation: [f32; 4], raw: bool| {
        let mut frame = look(Vec3::new(0.0, 0.0, 5.0), false);
        let splats = vec![record(rotation)];
        if raw {
            frame.splat_batches.push(SplatBatch {
                splats: splats.into(),
                ..Default::default()
            });
        } else {
            frame.splat_clouds.push(SplatCloudBatch {
                splats: PackedSplats::pack(splats, None, 0).unwrap(),
                ..Default::default()
            });
        }
        gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba
    };
    let (sin, cos) = 0.55_f32.sin_cos();
    let turn = [0.0, 0.0, sin, cos];
    let raw = draw(turn, true);
    let apart = |a: &[u8], b: &[u8]| (a.iter().zip(b)).map(|(a, b)| a.abs_diff(*b)).max();
    let (cloud, still) = (draw(turn, false), draw([0.0, 0.0, 0.0, 1.0], true));
    // Both leave out what covers less than 0.004 of a pixel, and a cloud holds its numbers in half
    // the bits. So a pixel at that very edge can be in one picture only. All others are the same.
    let bare = gpu.render_to_rgba(&look(Vec3::new(0.0, 0.0, 5.0), false), SIZE.0, SIZE.1);
    let bare = bare.unwrap().rgba;
    let mut edge = 0;
    for ((raw, cloud), bare) in (raw.chunks(4).zip(cloud.chunks(4))).zip(bare.chunks(4)) {
        if (raw == bare) != (cloud == bare) {
            edge += 1;
            assert!(apart(raw, cloud).unwrap() <= 8, "the edge itself is faint");
        } else {
            assert!(apart(raw, cloud).unwrap() <= 2);
        }
    }
    assert!(edge <= 4, "{edge} pixels are in one picture only");
    assert!(apart(&raw, &still).unwrap() > 60);
}

/// A raw batch and a packed cloud in one frame are both there, whichever is in front.
#[test]
#[ignore = "requires WebGPU adapter"]
fn a_raw_batch_and_a_cloud_share_a_picture() {
    let record = |x: f32, z: f32, color: [f32; 3]| SplatRecord {
        position: [x, 0.0, z],
        opacity: 1.0,
        scale_or_conic: [0.25; 3],
        radius_px: 0.0,
        rotation: [0.0, 0.0, 0.0, 1.0],
        color: [color[0], color[1], color[2], 1.0],
    };
    let (red, green) = ([1.0, 0.0, 0.0], [0.0, 1.0, 0.0]);
    for (force_tier1, sample_count) in [(false, 1), (false, 4), (true, 1)] {
        let mut gpu = renderer(force_tier1, sample_count);
        // `beside` moves them apart, or puts them behind each other in the middle.
        let mut draw = |raw: Option<f32>, cloud: Option<f32>, beside: f32| {
            let mut frame = look(Vec3::new(0.0, 0.0, 5.0), false);
            if let Some(z) = raw {
                frame.splat_batches.push(SplatBatch {
                    splats: vec![record(-beside, z, red)].into(),
                    ..Default::default()
                });
            }
            if let Some(z) = cloud {
                let splats = [record(beside, z, green)];
                frame.splat_clouds.push(SplatCloudBatch {
                    splats: PackedSplats::pack(splats, None, 0).unwrap(),
                    ..Default::default()
                });
            }
            let rgba = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
            let count = |a: usize, b: usize| {
                let pixels = rgba.as_chunks::<4>().0.iter();
                pixels.filter(|p| p[a] > 120 && p[a] > 2 * p[b]).count()
            };
            (count(0, 1), count(1, 0))
        };
        let what = format!("tier 1 {force_tier1}, {sample_count}x");
        let (raw, none) = draw(Some(0.0), None, 0.8);
        assert!(raw > 200 && none == 0, "{what}");
        let (none, cloud) = draw(None, Some(0.0), 0.8);
        assert!(cloud > 200 && none == 0, "{what}");
        let both = draw(Some(0.0), Some(0.0), 0.8);
        assert!(
            both.0.abs_diff(raw) <= 4 && both.1.abs_diff(cloud) <= 4,
            "{what}: {both:?}"
        );
        let (front, behind) = draw(Some(1.0), Some(-1.0), 0.0);
        assert!(
            front > 3 * behind,
            "{what}: raw in front, {front} and {behind}"
        );
        let (behind, front) = draw(Some(-1.0), Some(1.0), 0.0);
        assert!(
            front > 3 * behind,
            "{what}: cloud in front, {front} and {behind}"
        );
    }
}

/// The recorded commands of still unlit meshes stand for a whole pass, and the cloud belongs in it.
#[test]
#[ignore = "requires WebGPU adapter"]
fn a_cloud_stays_beside_many_still_unlit_meshes() {
    let mut frame = look(Vec3::new(0.0, 0.0, 5.0), false);
    let node = Scene::new().add_root(Node::new("cube")).unwrap();
    let material = Arc::new(Material {
        unlit: true,
        base_color: [0.0, 0.0, 1.0, 1.0],
        ..Material::default()
    });
    for i in 0..130 {
        let mesh = Arc::new(MeshData::cuboid(0.05, 0.05, 0.05).unwrap());
        let at = Vec3::new(
            (i % 13) as f32 * 0.2 - 1.2,
            (i / 13) as f32 * 0.2 - 1.0,
            -1.5,
        );
        let draw = Draw::new(node, mesh, material.clone(), Mat4::from_translation(at)).unwrap();
        let still = tria_render::NodeShadows {
            cast: false,
            receive: false,
        };
        frame.draws.push(draw.with_shadows(still));
    }
    frame.splat_clouds.push(cloud(200, 0));
    let mut gpu = renderer(false, 1);
    let first = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
    for _ in 0..3 {
        let next = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
        assert_eq!(first, next);
    }
    frame.splat_clouds.clear();
    let bare = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
    let changed = first.iter().zip(&bare).filter(|(a, b)| a != b).count();
    assert!(changed > 2000, "the cloud covers much of the picture");
}

/// A splat that is larger than the picture reaches its far corner from a center outside of it.
#[test]
#[ignore = "requires WebGPU adapter"]
fn a_splat_larger_than_the_picture_is_not_cut() {
    let record = SplatRecord {
        position: [2.3, 1.6, 0.0],
        opacity: 1.0,
        scale_or_conic: [3.0, 2.5, 3.0],
        radius_px: 0.0,
        rotation: [0.0, 0.0, 0.38, 0.92],
        color: [1.0, 0.6, 0.2, 1.0],
    };
    let splats = PackedSplats::pack([record], None, 0).unwrap();
    let mut frame = look(Vec3::new(0.0, 0.0, 5.0), false);
    frame.splat_clouds.push(SplatCloudBatch {
        splats,
        ..Default::default()
    });
    let mut gpu = renderer(false, 1);
    let image = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
    // The bell falls smoothly: no two neighbours are far apart, so there is no edge.
    let row = 4 * SIZE.0 as usize;
    for i in (0..image.len()).step_by(4) {
        if (i + 4) % row != 0 {
            assert!(image[i].abs_diff(image[i + 4]) < 12, "texel {}", i / 4);
        }
        if i + row < image.len() {
            assert!(image[i].abs_diff(image[i + row]) < 12, "texel {}", i / 4);
        }
    }
    assert!(image[0] < 250 && *image.iter().step_by(4).max().unwrap() > 150);
}

#[test]
fn a_cloud_beyond_the_texture_size_of_a_device_is_projected() {
    let cloud = cloud(3000, 3);
    assert!(super::fits(&cloud, 2048));
    assert!(!super::fits(&cloud, 64));
}
