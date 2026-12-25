//! Actual styled MASK coverage at exact constant alpha, not a CPU/GPU
//! image-parity assertion. Independent within-backend depth and gradient
//! controls ensure that the equality oracle cannot pass on blank images.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, LineStyle, Material, PointStyle, SizeUnit,
    SoftwareFramebuffer, Texture, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer};

const W: u32 = 128;
const H: u32 = 96;

#[derive(Clone, Copy, Debug)]
enum Shape {
    LegacyLine,
    TiltedLine,
    ClippedLine,
    RotatedSprite,
}

const SHAPES: [Shape; 4] = [
    Shape::LegacyLine,
    Shape::TiltedLine,
    Shape::ClippedLine,
    Shape::RotatedSprite,
];

#[derive(Clone, Copy)]
struct Alpha {
    label: &'static str,
    factor: f32,
    vertex: Option<f32>,
    texel: Option<u8>,
}

impl Alpha {
    fn effective(self) -> f32 {
        // The public flat expansion first multiplies tint by vertex color,
        // then the fragment multiplies by decoded texture alpha.
        (self.factor * self.vertex.unwrap_or(1.0)) * (f32::from(self.texel.unwrap_or(255)) / 255.0)
    }
}

const ALPHAS: [Alpha; 5] = [
    Alpha {
        label: "factor-half",
        factor: 0.5,
        vertex: None,
        texel: None,
    },
    Alpha {
        label: "vertex-half",
        factor: 1.0,
        vertex: Some(0.5),
        texel: None,
    },
    Alpha {
        label: "texel128",
        factor: 1.0,
        vertex: None,
        texel: Some(128),
    },
    Alpha {
        label: "composed128",
        factor: 0.5,
        vertex: Some(0.5),
        texel: Some(128),
    },
    Alpha {
        label: "composed17",
        factor: 0.1,
        vertex: Some(0.1),
        texel: Some(17),
    },
];

fn vertex(position: [f32; 3], uv: [f32; 2]) -> Vertex {
    Vertex {
        position: Vec3::from_array(position),
        uv,
        normal: Vec3::Z,
    }
}

fn frame(shape: Shape) -> Frame {
    let proj = Mat4::perspective_rh_zo(0.94, W as f32 / H as f32, 0.25, 10.0).unwrap();
    let mut f = if matches!(shape, Shape::LegacyLine) {
        Frame::new(Mat4::IDENTITY, Vec3::ZERO)
    } else {
        Frame::new_with_camera(Mat4::IDENTITY, proj, Vec3::ZERO)
    };
    f.clear = [0., 0., 0., 1.];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}

fn geometry(shape: Shape) -> MeshData {
    if matches!(shape, Shape::RotatedSprite) {
        return MeshData::from_points(vec![vertex([0., 0., -2.], [0.5; 2])], vec![0]).unwrap();
    }
    let endpoints = match shape {
        Shape::LegacyLine => [[-1.5, -0.4, 0.25], [0.7, 0.3, 0.75]],
        Shape::TiltedLine => [[-0.9, -0.35, -2.4], [0.45, 0.35, -0.9]],
        Shape::ClippedLine => [[-1.7, -0.5, -2.5], [0.12, 0.15, -0.1]],
        Shape::RotatedSprite => unreachable!(),
    };
    MeshData::from_lines(
        vec![
            vertex(endpoints[0], [0., 0.5]),
            vertex(endpoints[1], [1., 0.5]),
        ],
        vec![0, 1],
    )
    .unwrap()
}

fn texture(alpha: [u8; 4], vary_rgb: bool) -> Arc<Texture> {
    let bytes = alpha
        .into_iter()
        .enumerate()
        .flat_map(|(i, a)| {
            let r = if vary_rgb {
                [80, 240, 100, 220][i]
            } else {
                255
            };
            [r, 32, 0, a]
        })
        .collect();
    Arc::new(
        Texture::new(2, 2, bytes)
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
    )
}

fn material(shape: Shape, alpha: Alpha, cutoff: Option<f32>) -> Material {
    let mut m = Material {
        base_color: [1., 1., 1., alpha.factor],
        alpha_cutoff: cutoff,
        unlit: true,
        texture: alpha.texel.map(|a| texture([a; 4], true)),
        ..Default::default()
    };
    if matches!(shape, Shape::RotatedSprite) {
        m.point = Some(PointStyle {
            size: [77., 61.],
            units: SizeUnit::Pixels,
            rotation: 0.31,
            ..Default::default()
        });
    } else {
        m.line = Some(LineStyle {
            width: 14.,
            ..Default::default()
        });
    }
    m
}

fn draw(node: &str, mesh: MeshData, m: Material) -> Draw {
    Draw::new(
        Scene::new().add_root(Node::new(node)).unwrap(),
        Arc::new(mesh),
        Arc::new(m),
        Mat4::IDENTITY,
    )
    .unwrap()
}

fn candidate(shape: Shape, alpha: Alpha, cutoff: Option<f32>) -> Frame {
    let mut f = frame(shape);
    let mut mesh = geometry(shape);
    if let Some(a) = alpha.vertex {
        let len = mesh.vertices().len();
        mesh.set_colors(Some(vec![[1., 1., 1., a]; len])).unwrap();
    }
    f.draws.push(draw(
        "styled masked source",
        mesh,
        material(shape, alpha, cutoff),
    ));
    f
}

fn backdrop(f: &mut Frame, shape: Shape) {
    let z = if matches!(shape, Shape::LegacyLine) {
        0.95
    } else {
        -8.0
    };
    let mesh = MeshData::from_points(vec![vertex([0., 0., z], [0.5; 2])], vec![0]).unwrap();
    f.draws.push(draw(
        "far blue styled depth witness",
        mesh,
        Material {
            base_color: [0., 0., 1., 1.],
            point: Some(PointStyle {
                size: [W as f32, H as f32],
                units: SizeUnit::Pixels,
                ..Default::default()
            }),
            ..Default::default()
        },
    ));
}

fn diff(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), (W * H * 4) as usize);
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}

fn set_cutoff(f: &mut Frame, cutoff: Option<f32>) {
    Arc::make_mut(&mut f.draws[0].material).alpha_cutoff = cutoff;
}

fn audit(mut render: impl FnMut(&Frame) -> Vec<u8>, label: &str, failures: &mut Vec<String>) {
    for shape in SHAPES {
        let blank = render(&frame(shape));
        let mut far = frame(shape);
        backdrop(&mut far, shape);
        let far = render(&far);
        assert!(
            diff(&blank, &far) > (W * H * 9 / 10) as usize,
            "depth witness visible"
        );
        for alpha in ALPHAS {
            let effective = alpha.effective();
            let mut f = candidate(shape, alpha, Some(effective * 0.5));
            // The flat CPU expansion itself must have an exact common tint
            // alpha; this separates GPU interpolation/filtering from malformed
            // geometry or a different alpha arithmetic association.
            let flat = f
                .flat_triangles(&f.draws[0], f.view_projection, [W, H])
                .unwrap();
            let tint_alpha = alpha.factor * alpha.vertex.unwrap_or(1.);
            assert!(!flat.is_empty());
            assert!(flat.iter().all(|v| v.color[3] == tint_alpha));
            let lower = render(&f);
            let covered = diff(&lower, &blank);
            assert!(
                covered > 150,
                "{label} {shape:?} {} positive lower coverage {covered}",
                alpha.label
            );
            set_cutoff(&mut f, Some(effective));
            let equal = render(&f);
            set_cutoff(&mut f, Some(effective.next_up()));
            let above = render(&f);
            backdrop(&mut f, shape);
            let above_depth = render(&f);
            set_cutoff(&mut f, Some(effective * 0.5));
            let lower_depth = render(&f);
            assert!(
                diff(&lower_depth, &far) > 150,
                "near accepted source covers later far sprite"
            );
            let missing = diff(&lower, &equal);
            let leaked = diff(&above, &blank);
            let depth_leak = diff(&above_depth, &far);
            let row = format!(
                "R51 styled {label} {shape:?} {} alpha={effective:?} covered={covered} equal_diff={missing} above_diff={leaked} depth_diff={depth_leak}",
                alpha.label
            );
            eprintln!("{row}");
            if missing != 0 || leaked != 0 || depth_leak != 0 {
                failures.push(row);
            }
            // With no explicit mask, Opaque (factor 1) ignores the vertex
            // or texture coverage, leaving the exact same sampled RGB.
            if alpha.factor == 1.0 {
                f.draws.pop();
                set_cutoff(&mut f, None);
                let opaque = render(&f);
                assert_eq!(diff(&lower, &opaque), 0, "opaque RGB/coverage retained");
            }
        }
    }
    // A genuine varying input must not become a constant mask proof.
    let alpha = Alpha {
        label: "gradient",
        factor: 1.,
        vertex: None,
        texel: None,
    };
    for (shape, gradient_texture) in [
        (Shape::TiltedLine, false),
        (Shape::TiltedLine, true),
        (Shape::RotatedSprite, true),
    ] {
        let mut f = candidate(shape, alpha, Some(0.));
        if gradient_texture {
            Arc::make_mut(&mut f.draws[0].material).texture =
                Some(texture([64, 192, 64, 192], false));
        } else {
            Arc::make_mut(&mut f.draws[0].mesh)
                .set_colors(Some(vec![[1., 1., 1., 0.25], [1., 1., 1., 0.75]]))
                .unwrap();
        }
        let blank = render(&frame(shape));
        let low = render(&f);
        set_cutoff(&mut f, Some(0.5));
        let mid = render(&f);
        set_cutoff(&mut f, Some(0.875));
        let high = render(&f);
        set_cutoff(&mut f, None);
        let opaque = render(&f);
        let (lo, middle, hi) = (diff(&low, &blank), diff(&mid, &blank), diff(&high, &blank));
        assert!(
            middle > 50 && middle + 50 < lo && hi == 0,
            "varying input remains spatial"
        );
        assert_eq!(diff(&low, &opaque), 0, "explicit mask zero/opaque coverage");
        // BLEND is a different coverage policy, with the same varying input
        // and a non-opaque intermediate image, not flattened to MASK.
        Arc::make_mut(&mut f.draws[0].material).blend = true;
        let blend = render(&f);
        assert!(
            diff(&blend, &opaque) > 50 && diff(&blend, &blank) > 50,
            "blend remains distinct"
        );
        eprintln!(
            "R51 control {label} {shape:?} texture={gradient_texture} low={lo} mid={middle} high={hi} opaque_diff=0 blend_diff={}",
            diff(&blend, &opaque)
        );
    }
}

#[test]
fn styled_exact_constant_mask_cpu_control() {
    let mut failures = Vec::new();
    audit(
        |f| {
            let mut fb = SoftwareFramebuffer::new(W, H).unwrap();
            fb.render_with_workers(f, 1).unwrap();
            let mut parallel = SoftwareFramebuffer::new(W, H).unwrap();
            parallel.render_with_workers(f, 4).unwrap();
            assert_eq!(fb, parallel, "exact per-frame worker RGBA/depth");
            fb.rgba8().to_vec()
        },
        "CPU",
        &mut failures,
    );
    assert!(
        failures.is_empty(),
        "CPU constant MASK mismatches: {failures:#?}"
    );
}

#[test]
#[ignore = "requires actual GPU adapter"]
fn styled_exact_constant_mask_gpu() {
    let mut failures = Vec::new();
    for (downlevel, samples, tier) in [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1: downlevel,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.tier(), tier);
        eprintln!("R51 actual {tier:?}/{samples} {:?}", gpu.adapter_info());
        audit(
            |f| gpu.render_to_rgba(f, W, H).unwrap().rgba,
            &format!("{tier:?}/{samples}"),
            &mut failures,
        );
        gpu.check_errors().unwrap();
    }
    assert!(
        failures.is_empty(),
        "styled constant MASK mismatches: {failures:#?}"
    );
}
