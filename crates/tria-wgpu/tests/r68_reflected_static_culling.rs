//! R68 actual finite static reflected single-sided winding and coverage.
//! Baked world vertices and independently reversed authored triangle indices
//! form a reference without using the renderer's parity classification.
//! These are test-only fixtures; no general posed, shadow, optical or
//! custom shader culling claim.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, Material, NodeShadows, Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];

#[derive(Clone, Copy, PartialEq, Eq)]
enum Surface {
    Opaque,
    Mask,
    // Deliberately excluded from the first static single-sided correction.
    Selected,
    Blend,
    Posed,
}
impl Surface {
    fn fallback(self) -> bool {
        matches!(self, Self::Selected | Self::Blend | Self::Posed)
    }
}

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    scale: [f32; 2],
    rect: [u32; 4],
    reflected: bool,
    front: bool,
    double: bool,
    surface: Surface,
}
const fn basic(name: &'static str, scale: [f32; 2], reflected: bool, front: bool) -> Case {
    Case {
        name,
        scale,
        rect: [16, 16, 48, 48],
        reflected,
        front,
        double: false,
        surface: Surface::Opaque,
    }
}
const CASES: [Case; 19] = [
    basic("identity-front", [1., 1.], false, true),
    basic("identity-back", [1., 1.], false, false),
    basic("flip-x-front", [-1., 1.], true, true),
    basic("flip-x-back", [-1., 1.], true, false),
    basic("flip-y-front", [1., -1.], true, true),
    basic("flip-y-back", [1., -1.], true, false),
    basic("flip-xy-front", [-1., -1.], false, true),
    basic("flip-xy-back", [-1., -1.], false, false),
    Case {
        rect: [8, 20, 56, 44],
        ..basic("scaled-x-front", [-1.5, 0.75], true, true)
    },
    Case {
        rect: [8, 20, 56, 44],
        ..basic("scaled-x-back", [-1.5, 0.75], true, false)
    },
    Case {
        double: true,
        ..basic("double-x-front", [-1., 1.], true, true)
    },
    Case {
        double: true,
        ..basic("double-x-back", [-1., 1.], true, false)
    },
    Case {
        surface: Surface::Mask,
        ..basic("mask-id-front", [1., 1.], false, true)
    },
    Case {
        surface: Surface::Mask,
        ..basic("mask-id-back", [1., 1.], false, false)
    },
    Case {
        surface: Surface::Mask,
        ..basic("mask-x-front", [-1., 1.], true, true)
    },
    Case {
        surface: Surface::Mask,
        ..basic("mask-x-back", [-1., 1.], true, false)
    },
    Case {
        surface: Surface::Selected,
        ..basic("selected-x-back", [-1., 1.], true, false)
    },
    Case {
        surface: Surface::Blend,
        ..basic("blend-x-back", [-1., 1.], true, false)
    },
    Case {
        surface: Surface::Posed,
        ..basic("posed-x-back", [-1., 1.], true, false)
    },
];

fn camera() -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    // The selected flag is a retained exclusion control, not an outline test.
    frame.post_process.outline_width = 0.;
    frame
}

fn solid(color: [f32; 4]) -> Material {
    Material {
        unlit: true,
        base_color: color,
        ..Default::default()
    }
}

fn near_material(case: Case, baked: bool) -> Material {
    let mut material = solid([1., 0., 0., 1.]);
    // Preserve the old no-cull contract for the explicitly excluded lanes.
    // For ordinary cases the baked reference keeps the authored cull flag.
    material.double_sided = case.double || (baked && case.surface.fallback());
    if case.surface == Surface::Mask {
        // Source local +X is opaque, -X discarded. Under reflected X,
        // the surviving half is on the left in world/screen coordinates.
        material.alpha_cutoff = Some(0.5);
        material.texture = Some(Arc::new(
            Texture::new(2, 1, vec![255, 255, 255, 0, 255, 255, 255, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        ));
    }
    // Full alpha deliberately exercises the order-dependent blend lane
    // with an exact color oracle; no claim about fractional blending.
    material.blend = case.surface == Surface::Blend;
    material
}

fn quad(half: [f32; 2], depth: f32, case: Case, baked: bool, offset: [f32; 2]) -> Arc<MeshData> {
    let [hx, hy] = half;
    let [sx, sy] = if baked { case.scale } else { [1., 1.] };
    let pose = if case.surface == Surface::Posed {
        0.125
    } else {
        0.
    };
    let vertices = [[-hx, -hy, 0.], [hx, -hy, 1.], [hx, hy, 1.], [-hx, hy, 0.]]
        .map(|[x, y, u]| Vertex {
            // Active authored morph translates the local geometry by +1/8;
            // baked reference transforms both the base and the delta.
            position: Vec3::new((x - pose) * sx + offset[0], y * sy + offset[1], depth),
            normal: Vec3::Z,
            uv: [u, 0.5],
        })
        .to_vec();
    let mut indices = if case.front {
        vec![0, 1, 2, 0, 2, 3]
    } else {
        vec![0, 2, 1, 0, 3, 2]
    };
    if baked && case.reflected {
        // This is authored parity from the fixture table, not a determinant
        // computed by Mat4 or by the renderer.
        for triangle in indices.as_chunks_mut::<3>().0 {
            triangle.swap(1, 2);
        }
    }
    let mut mesh = MeshData::from_vertices(vertices, indices).unwrap();
    if pose != 0. {
        mesh = mesh
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[pose * sx, 0., 0.]; 4],
                ..Default::default()
            }])
            .unwrap();
    }
    Arc::new(mesh)
}

fn model(case: Case, depth: f32, offset: [f32; 2]) -> Mat4 {
    Mat4::from_translation(Vec3::new(offset[0], offset[1], depth))
        * Mat4::from_scale(Vec3::new(case.scale[0], case.scale[1], 1.))
}

fn add(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: Arc<MeshData>,
    material: Arc<Material>,
    transform: Mat4,
    case: Case,
) {
    let node = scene.add_root(Node::new(case.name)).unwrap();
    let mut draw = Draw::new(node, mesh, material, transform)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        })
        .with_selected(case.surface == Surface::Selected);
    if case.surface == Surface::Posed {
        draw = draw.with_morph_weights(vec![1.]);
    }
    frame.draws.push(draw);
}

fn background(scene: &mut Scene, frame: &mut Frame) {
    let far = basic("far-blue", [1., 1.], false, true);
    add(
        scene,
        frame,
        quad([1., 1.], 0.75, far, true, [0.; 2]),
        Arc::new(solid([0., 0., 1., 1.])),
        Mat4::IDENTITY,
        far,
    );
}

fn frame(case: Case, baked: bool) -> Frame {
    let mut scene = Scene::new();
    let mut frame = camera();
    background(&mut scene, &mut frame);
    let mesh = quad([0.5, 0.5], 0.25, case, baked, [0.; 2]);
    let transform = if baked {
        Mat4::IDENTITY
    } else {
        model(case, 0., [0.; 2])
    };
    add(
        &mut scene,
        &mut frame,
        mesh,
        Arc::new(near_material(case, baked)),
        transform,
        case,
    );
    frame
}

fn inside(case: Case, x: u32, y: u32) -> bool {
    let [l, t, r, b] = case.rect;
    (l..r).contains(&x) && (t..b).contains(&y)
}

fn desired_visible(case: Case) -> bool {
    case.front || case.double || case.surface.fallback()
}

fn expected_red(case: Case, visible: bool, x: u32, y: u32) -> bool {
    visible
        && inside(case, x, y)
        && (case.surface != Surface::Mask || if case.scale[0] < 0. { x < 32 } else { x >= 32 })
}

fn colors(case: Case, visible: bool) -> Vec<u8> {
    let mut bytes = Vec::with_capacity((SIZE * SIZE * 4) as usize);
    for y in 0..SIZE {
        for x in 0..SIZE {
            bytes.extend_from_slice(if expected_red(case, visible, x, y) {
                &RED
            } else {
                &BLUE
            });
        }
    }
    bytes
}

fn raw(name: &str, suffix: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R68_CULL_RAW_DIR").map(PathBuf::from) {
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join(format!("{name}.{suffix}")), bytes).unwrap();
    }
}
fn rgba_diff(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), (SIZE * SIZE * 4) as usize);
    assert_eq!(b.len(), a.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}

use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

fn capture(gpu: &mut Renderer, frame: &Frame, name: &str, instances: u32) -> Vec<u8> {
    let image = gpu.render_to_rgba(frame, SIZE, SIZE).unwrap();
    gpu.check_errors().unwrap();
    assert_eq!([image.width, image.height], [SIZE; 2]);
    assert_eq!(image.stats.instances, instances);
    assert_eq!(image.stats.triangles, u64::from(instances) * 2);
    assert_eq!(image.stats.shadow_draws, 0);
    assert_eq!(image.stats.color_draws, instances);
    raw(name, "rgba", &image.rgba);
    image.rgba
}

fn one(gpu: &mut Renderer, mode: &str, case: Case) -> usize {
    let desired = desired_visible(case);
    let name = format!("{mode}--{}", case.name);
    let reference = capture(gpu, &frame(case, true), &format!("{name}--reference"), 2);
    assert!(
        reference == colors(case, desired),
        "independent baked RGBA {}",
        case.name
    );
    let actual = capture(gpu, &frame(case, false), &format!("{name}--actual"), 2);
    let diff = rgba_diff(&actual, &reference);
    let old_visible = desired || case.reflected;
    let old_diff = rgba_diff(&colors(case, old_visible), &reference);
    if diff != 0 {
        assert!(
            old_diff > 0 && diff == old_diff,
            "unexpected whole GPU difference {}",
            case.name
        );
        assert!(actual == colors(case, old_visible));
    }
    println!(
        "R68_CULL_ROW mode={mode} case={} desired_red={} observed_red={} rgba_diff={diff} depth_diff=na pick_diff=na",
        case.name,
        reference
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| **p == RED)
            .count(),
        actual
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| **p == RED)
            .count()
    );
    usize::from(diff != 0)
}

// 128 distinct physical mesh allocations, 129 color draws including blue
// background, both authored windings and both model parities. Repeated
// warm submissions retain exact mesh/material identities. No claim that a
// particular private batch or bundle optimization must be admitted.
fn tile(index: usize, phase: usize) -> (Case, [f32; 2]) {
    let reflected = (index + phase) % 2 == 1;
    let c = basic(
        "grid-tile",
        [if reflected { -1. } else { 1. }, 1.],
        reflected,
        index % 4 < 2,
    );
    let offset = [
        -1. + (2. * (index % 16) as f32 + 1.) / 16.,
        1. - (2. * (index / 16) as f32 + 1.) / 8.,
    ];
    (c, offset)
}

fn tiles(phase: usize, baked: bool) -> Frame {
    let mut s = Scene::new();
    let mut f = camera();
    background(&mut s, &mut f);
    let material = Arc::new(solid([1., 0., 0., 1.]));
    for i in 0..128 {
        let (c, offset) = tile(i, phase);
        let mesh = quad(
            [1. / 16., 1. / 8.],
            if baked { 0.25 } else { 0. },
            c,
            baked,
            if baked { offset } else { [0.; 2] },
        );
        let transform = if baked {
            Mat4::IDENTITY
        } else {
            model(c, 0.25, offset)
        };
        add(&mut s, &mut f, mesh, material.clone(), transform, c);
    }
    f
}

fn grid_colors(phase: usize, old: bool) -> Vec<u8> {
    let mut out = Vec::with_capacity((SIZE * SIZE * 4) as usize);
    for y in 0..SIZE {
        for x in 0..SIZE {
            let index = ((y / 8) * 16 + x / 4) as usize;
            let front = index % 4 < 2;
            // Independent whole-tile mask in pixel space, not mesh culling.
            let legacy_double = old && (index + phase) % 2 == 1;
            out.extend_from_slice(if front || legacy_double { &RED } else { &BLUE });
        }
    }
    out
}

fn grid(gpu: &mut Renderer, mode: &str) -> usize {
    gpu.clear_cache();
    let mut actual = tiles(0, false);
    let mut images = Vec::new();
    // Actual warm stream stays uninterrupted: no independent reference draw
    // can invalidate the preceding actual command cache.
    for (step, phase) in [0, 0, 1, 1, 0].into_iter().enumerate() {
        for i in 0..128 {
            let (c, offset) = tile(i, phase);
            actual.draws[i + 1]
                .set_model(model(c, 0.25, offset))
                .unwrap();
        }
        images.push((
            step,
            phase,
            capture(gpu, &actual, &format!("{mode}--grid-{step}--actual"), 129),
        ));
    }
    assert!(images[0].2 == images[1].2 && images[0].2 == images[4].2 && images[2].2 == images[3].2);
    let mut gaps = 0;
    for (step, phase, image) in images {
        let reference = capture(
            gpu,
            &tiles(phase, true),
            &format!("{mode}--grid-{step}--reference"),
            129,
        );
        assert!(
            reference == grid_colors(phase, false),
            "independent 128-tile reference"
        );
        let diff = rgba_diff(&image, &reference);
        if diff != 0 {
            assert_eq!(diff, 1024);
            assert!(
                image == grid_colors(phase, true),
                "unexpected warm reflected grid mismatch"
            );
        }
        gaps += usize::from(diff != 0);
        println!(
            "R68_CULL_GRID mode={mode} step={step} phase={phase} draws=129 desired_red=2048 observed_red={} rgba_diff={diff}",
            image
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|p| **p == RED)
                .count()
        );
    }
    gaps
}

#[test]
#[ignore = "requires an actual native GPU adapter"]
fn r68_gpu_reflected_static_front_face() {
    let mut gaps = 0;
    for (mode, force_tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("down1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if std::env::var_os("TRIA_R68_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
        }
        println!(
            "R68_CULL_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        for case in CASES {
            gaps += one(&mut gpu, mode, case);
        }
        gaps += grid(&mut gpu, mode);
        gpu.check_errors().unwrap();
    }
    println!("R68_CULL_SUMMARY backend=gpu rows=72 gaps={gaps}");
    assert_eq!(
        gaps, 0,
        "R68 static authored backfaces admitted after model reflection"
    );
}
