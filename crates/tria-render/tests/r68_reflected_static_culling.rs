//! R68 actual finite static reflected single-sided winding and coverage.
//! Baked world vertices and independently reversed authored triangle indices
//! form a reference without using the renderer's parity classification.
//! These are test-only fixtures; no general posed, shadow, optical or
//! custom shader culling claim.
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

use tria_render::{PickPrimitive, SoftwareFramebuffer};

fn depths(case: Case, visible: bool) -> Vec<f32> {
    let mut depth = Vec::with_capacity((SIZE * SIZE) as usize);
    for y in 0..SIZE {
        for x in 0..SIZE {
            depth.push(
                if case.surface != Surface::Blend && expected_red(case, visible, x, y) {
                    0.25
                } else {
                    0.75
                },
            );
        }
    }
    depth
}
fn save_capture(frame: &Frame, workers: usize, name: &str) -> (Vec<u8>, Vec<f32>) {
    let mut output = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    output.render_with_workers(frame, workers).unwrap();
    let rgba = output.pixels().as_flattened().to_vec();
    let depth = output.depth().to_vec();
    let depth_bytes: Vec<u8> = depth
        .iter()
        .flat_map(|v| v.to_bits().to_le_bytes())
        .collect();
    raw(name, "rgba", &rgba);
    raw(name, "depth", &depth_bytes);
    (rgba, depth)
}
fn depth_diff(a: &[f32], b: &[f32]) -> usize {
    assert_eq!(a.len(), (SIZE * SIZE) as usize);
    assert_eq!(b.len(), a.len());
    a.iter()
        .zip(b)
        .filter(|(a, b)| a.to_bits() != b.to_bits())
        .count()
}

fn picks(frame: &Frame, case: Case, visible: bool) -> Vec<usize> {
    let prepared = frame.pixel_picker([SIZE; 2]).unwrap();
    [[20, 24], [43, 39], [31, 32], [2, 2], [62, 62]]
        .into_iter()
        .map(|pixel| {
            let direct = frame.pick_pixel(pixel, [SIZE; 2]).unwrap().unwrap();
            let cached = prepared.pick_pixel(pixel).unwrap().unwrap();
            assert_eq!(direct, cached, "direct/prepared {}", case.name);
            let draw = usize::from(visible && inside(case, pixel[0], pixel[1]));
            // Geometric picker intentionally ignores alpha/MASK, including
            // the transparent texel of this test.
            assert_eq!(direct.draw, draw, "independent pick {}", case.name);
            assert_eq!(direct.node, frame.draws[draw].node);
            assert!(matches!(direct.primitive, PickPrimitive::Triangle(0 | 1)));
            assert_eq!(direct.depth, if draw == 1 { 0.25 } else { 0.75 });
            draw
        })
        .collect()
}

#[test]
fn r68_cpu_reflected_static_front_face() {
    let mut gaps = 0;
    for case in CASES {
        let desired = desired_visible(case);
        let actual_frame = frame(case, false);
        let ref_frame = frame(case, true);
        let mut worker_baseline: Option<(Vec<u8>, Vec<f32>)> = None;
        for workers in [1, 4] {
            let name = format!("cpu{workers}--{}", case.name);
            let (reference, reference_depth) =
                save_capture(&ref_frame, workers, &format!("{name}--reference"));
            assert!(
                reference == colors(case, desired),
                "independent baked color {}",
                case.name
            );
            assert_eq!(depth_diff(&reference_depth, &depths(case, desired)), 0);
            let (actual, actual_depth) =
                save_capture(&actual_frame, workers, &format!("{name}--actual"));
            let diff = rgba_diff(&actual, &reference);
            let old_visible = desired || case.reflected;
            let old_diff = rgba_diff(&colors(case, old_visible), &reference);
            // An expected old failure must be the complete independent
            // old two-sided image, not an arbitrary nonzero difference.
            let actual_visible = if diff == 0 {
                desired
            } else {
                assert!(
                    old_diff > 0 && diff == old_diff,
                    "unexpected cull mismatch {}",
                    case.name
                );
                assert!(actual == colors(case, old_visible));
                old_visible
            };
            assert_eq!(depth_diff(&actual_depth, &depths(case, actual_visible)), 0);
            let dd = depth_diff(&actual_depth, &reference_depth);
            let a = picks(&actual_frame, case, actual_visible);
            let b = picks(&ref_frame, case, desired);
            let pd = a.iter().zip(b).filter(|(a, b)| **a != *b).count();
            assert_eq!(pd, if diff == 0 { 0 } else { 3 });
            if let Some((prev_color, prev_depth)) = &worker_baseline {
                assert!(prev_color == &actual);
                assert_eq!(depth_diff(prev_depth, &actual_depth), 0);
            } else {
                worker_baseline = Some((actual, actual_depth));
            }
            gaps += usize::from(diff != 0);
            println!(
                "R68_CULL_ROW mode=cpu{workers} case={} desired_red={} observed_red={} rgba_diff={diff} depth_diff={dd} pick_diff={pd}",
                case.name,
                reference
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .filter(|p| **p == RED)
                    .count(),
                colors(case, actual_visible)
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .filter(|p| **p == RED)
                    .count()
            );
        }
    }
    println!("R68_CULL_SUMMARY backend=cpu rows=38 gaps={gaps}");
    assert_eq!(
        gaps, 0,
        "R68 static authored backfaces admitted after model reflection"
    );
}
