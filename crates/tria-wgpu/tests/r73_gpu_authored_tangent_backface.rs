//! R73: actual native GPU ordinary authored tangent rear-face orientation.
//! Same independent no-map basis construction as R71 CPU; no cross-backend byte claim.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel, Texture,
    TextureFilter, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, Stats};

const SIZE: u32 = 64;
const COVERED: usize = 32 * 32;
const CLEAR: [u8; 4] = [0, 0, 0, 255];
// Independent decode: x=z=1, y=105/255; avoid RGB half-code boundaries.
const CYAN: [u8; 4] = [0, 255, 255, 255];
const TEXEL: [u8; 4] = [255, 180, 255, 255];

#[derive(Clone, Copy, PartialEq, Eq)]
enum Basis {
    Authored,
    Contracted,
    Derivative,
    Reflected,
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    back: bool,
    hand: f32,
    basis: Basis,
    mapped: bool,
    scale: f32,
    double_sided: bool,
    perspective: bool,
    lit: bool,
    selected: bool,
}
const fn base(name: &'static str) -> Case {
    Case {
        name,
        back: false,
        hand: 1.0,
        basis: Basis::Authored,
        mapped: true,
        scale: 1.0,
        double_sided: true,
        perspective: false,
        lit: false,
        selected: false,
    }
}
const CASES: [Case; 20] = [
    base("front-positive"),
    Case {
        back: true,
        ..base("back-positive")
    },
    Case {
        hand: -1.,
        ..base("front-negative")
    },
    Case {
        back: true,
        hand: -1.,
        ..base("back-negative")
    },
    Case {
        basis: Basis::Derivative,
        ..base("front-derivative")
    },
    Case {
        back: true,
        basis: Basis::Derivative,
        ..base("back-derivative")
    },
    Case {
        double_sided: false,
        ..base("front-single")
    },
    Case {
        back: true,
        double_sided: false,
        ..base("back-single")
    },
    Case {
        mapped: false,
        ..base("front-no-map")
    },
    Case {
        back: true,
        mapped: false,
        ..base("back-no-map")
    },
    Case {
        scale: 0.,
        ..base("front-zero-scale")
    },
    Case {
        back: true,
        scale: 0.,
        ..base("back-zero-scale")
    },
    Case {
        basis: Basis::Contracted,
        ..base("front-contracted")
    },
    Case {
        back: true,
        basis: Basis::Contracted,
        ..base("back-contracted")
    },
    Case {
        back: true,
        basis: Basis::Reflected,
        ..base("back-reflected-legacy")
    },
    Case {
        perspective: true,
        ..base("front-perspective")
    },
    Case {
        back: true,
        perspective: true,
        ..base("back-perspective")
    },
    Case {
        lit: true,
        ..base("front-standard-light")
    },
    Case {
        back: true,
        lit: true,
        ..base("back-standard-light")
    },
    Case {
        back: true,
        selected: true,
        ..base("back-selected-legacy")
    },
];
impl Case {
    fn visible(self) -> bool {
        self.double_sided || !self.back
    }
    fn is_target(self) -> bool {
        self.back
            && !self.selected
            && self.double_sided
            && self.mapped
            && self.scale != 0.0
            && matches!(self.basis, Basis::Authored | Basis::Contracted)
    }
    fn side(self) -> f64 {
        if self.back { -1.0 } else { 1.0 }
    }
    fn old_and_desired_normal(self) -> ([f64; 3], [f64; 3]) {
        let side = self.side();
        if !self.mapped || self.scale == 0.0 {
            let n = [0.0, 0.0, side];
            return (n, n);
        }
        let y = 105_f64 / 255.0;
        let len = (2.0 + y * y).sqrt();
        let x = 1.0 / len;
        let z = x * side;
        let y = y / len;
        // Authored +X tangent and its signed bitangent. The old back-face
        // basis flips N and B but retains T. r188's authored tangent path
        // flips all three axes. Derivative / reflection are retained controls,
        // not claimed as independent r188 parity.
        let old = match self.basis {
            Basis::Derivative => [x, y, z],
            Basis::Reflected => [-x, y * f64::from(self.hand) * side, z],
            _ => [x, y * f64::from(self.hand) * side, z],
        };
        let desired = if self.is_target() {
            [-old[0], old[1], old[2]]
        } else {
            old
        };
        (old, desired)
    }
}
fn quad(extent: f32, source_x_scale: f32, normal: [f64; 3], tangent: Option<f32>) -> MeshData {
    let normal = Vec3::new(normal[0] as f32, normal[1] as f32, normal[2] as f32);
    let corners = [
        (-extent, -extent, [0., 1.]),
        (extent, -extent, [1., 1.]),
        (extent, extent, [1., 0.]),
        (-extent, extent, [0., 0.]),
    ];
    let mut mesh = MeshData::from_vertices(
        corners
            .into_iter()
            .map(|(x, y, uv)| Vertex {
                position: Vec3::new(x / source_x_scale, y, 0.),
                normal,
                uv,
            })
            .collect(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    if let Some(hand) = tangent {
        mesh.set_tangents(Some(vec![[1., 0., 0., hand]; 4]))
            .unwrap();
    }
    mesh
}
fn frame(case: Case, node: NodeId, reference: Option<[f64; 3]>) -> Frame {
    let eye = Vec3::Z * (2.0 * case.side() as f32);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = if case.perspective {
        // Exact represented RH perspective, z near 1/far 3, f=1.
        // z=-2 -> clip.z=1.5, clip.w=2, NDC depth 0.75.
        Mat4::from_cols([
            1., 0., 0., 0., 0., 1., 0., 0., 0., 0., -1.5, -1., 0., 0., -1.5, 0.,
        ])
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 3.).unwrap()
    };
    // Either projection covers exactly the half-width central square.
    let extent = if case.perspective { 1. } else { 0.5 };
    let source_x_scale = if reference.is_none() && case.basis == Basis::Contracted {
        0.25
    } else {
        1.
    };
    let sx = if reference.is_none() && case.basis == Basis::Reflected {
        -1.
    } else {
        source_x_scale
    };
    // References are independently authored final world normals on the
    // untransformed square, not samples through the renderer's tangent path.
    let mesh = quad(
        extent,
        source_x_scale,
        reference.unwrap_or([0., 0., 1.]),
        (reference.is_none() && case.basis != Basis::Derivative).then_some(case.hand),
    );
    let normal_texture = (reference.is_none() && case.mapped).then(|| {
        Arc::new(
            Texture::new(1, 1, TEXEL.to_vec())
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        )
    });
    let material = Material {
        shading_model: if case.lit {
            ShadingModel::Standard
        } else {
            ShadingModel::Normal
        },
        base_color: [1., 0., 0., 1.],
        roughness: 1.,
        specular: 0.,
        double_sided: case.double_sided,
        normal_texture,
        normal_scale: case.scale,
        ..Material::default()
    };
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.csm = None;
    f.environment = None;
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = if case.selected { 2. } else { 0. };
    f.post_process.outline_color = [1., 0., 1., 1.];
    f.post_process.outline_hidden_color = [1., 0., 1., 1.];
    if case.lit {
        // With zero dielectric specular, pure red albedo and one radiance-pi
        // directional light, the Standard result is max(n dot L,0) red.
        f.lights.directionals.push(DirectionalLight {
            direction: Vec3::X * case.side() as f32,
            color: [1.; 3],
            intensity: std::f32::consts::PI,
        });
    }
    f.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(material),
            Mat4::from_scale(Vec3::new(sx, 1., 1.)),
        )
        .unwrap()
        .with_selected(case.selected)
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        }),
    );
    f.validate().unwrap();
    f
}
struct Capture {
    rgba: Vec<u8>,
    stats: Stats,
}
fn render(renderer: &mut Renderer, frame: &Frame) -> Capture {
    let image = renderer.render_to_rgba(frame, SIZE, SIZE).unwrap();
    assert_eq!((image.width, image.height), (SIZE, SIZE));
    assert_eq!(image.rgba.len(), (SIZE * SIZE * 4) as usize);
    renderer.check_errors().unwrap();
    assert_eq!(
        (
            image.stats.instances,
            image.stats.triangles,
            image.stats.color_draws,
            image.stats.shadow_draws
        ),
        (1, 2, 1, 0)
    );
    Capture {
        rgba: image.rgba,
        stats: image.stats,
    }
}
fn coverage_frame(frame: &Frame) -> Frame {
    // Independent literal endpoint for represented geometry even when the
    // legacy lit subject has black RGB indistinguishable from the clear.
    // Keep the subject's actual mesh, transform, cull and camera.
    let mut f = frame.clone();
    let d = &mut f.draws[0];
    d.selected = false;
    d.material = Arc::new(Material {
        base_color: [0., 1., 1., 1.],
        double_sided: d.material.double_sided,
        unlit: true,
        ..Material::default()
    });
    f.post_process.outline_width = 0.;
    f.validate().unwrap();
    f
}
fn pixel(raw: &[u8], x: usize, y: usize) -> [u8; 4] {
    let i = (y * SIZE as usize + x) * 4;
    raw[i..i + 4].try_into().unwrap()
}
fn display_code(linear: f64) -> f64 {
    let x = linear.clamp(0., 1.);
    255. * if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    }
}
fn analytic_codes(case: Case, n: [f64; 3]) -> [f64; 4] {
    if case.lit {
        [display_code((n[0] * case.side()).max(0.)), 0., 0., 255.]
    } else {
        [
            (n[0] * case.side() + 1.) * 127.5,
            (n[1] + 1.) * 127.5,
            (n[2] * case.side() + 1.) * 127.5,
            255.,
        ]
    }
}
fn check_codes(case: Case, rgba: [u8; 4], codes: [f64; 4], x: usize, y: usize) {
    for (actual, code) in rgba.into_iter().zip(codes) {
        // Independent display-code ambiguity only at an exact half-code,
        // never a tolerance for subject/reference byte equality.
        if code == 127.5 {
            assert!(
                actual == 127 || actual == 128,
                "{} half-code ({x},{y})",
                case.name
            );
        } else {
            assert_eq!(
                actual,
                code.round() as u8,
                "{} analytic channel ({x},{y})",
                case.name
            );
        }
    }
}
fn check_reference(case: Case, raw: &[u8], n: [f64; 3]) -> usize {
    let codes = analytic_codes(case, n);
    let mut outline = 0;
    for y in 0..SIZE as usize {
        for x in 0..SIZE as usize {
            let rgba = pixel(raw, x, y);
            let covered = case.visible() && (16..48).contains(&x) && (16..48).contains(&y);
            if case.selected {
                // An actual selected pass must produce an outline; don't
                // presume the exact boundary mask geometry from CPU. Inner
                // panel and far background are independently analytic, and
                // every complete subject/reference RGBA remains exact.
                if (24..40).contains(&x) && (24..40).contains(&y) {
                    check_codes(case, rgba, codes, x, y);
                }
                if !(8..56).contains(&x) || !(8..56).contains(&y) {
                    assert_eq!(rgba, CLEAR, "{} far clear ({x},{y})", case.name);
                }
                outline += usize::from(rgba[0] > 200 && rgba[1] < 50 && rgba[2] > 200);
            } else if covered {
                check_codes(case, rgba, codes, x, y);
            } else {
                assert_eq!(rgba, CLEAR, "{} background ({x},{y})", case.name);
            }
        }
    }
    assert_eq!(
        outline > 0,
        case.selected,
        "{} actual selected outline witness",
        case.name
    );
    outline
}
fn check_coverage(case: Case, raw: &[u8]) -> usize {
    let mut count = 0;
    for y in 0..SIZE as usize {
        for x in 0..SIZE as usize {
            let covered = case.visible() && (16..48).contains(&x) && (16..48).contains(&y);
            let rgba = pixel(raw, x, y);
            assert_eq!(
                rgba,
                if covered { CYAN } else { CLEAR },
                "{} literal geometry ({x},{y})",
                case.name
            );
            count += usize::from(covered);
        }
    }
    count
}
fn different(a: &[u8], b: &[u8]) -> usize {
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}
fn save(scope: &str, case: Case, arm: &str, image: &Capture) {
    if let Some(dir) = std::env::var_os("TRIA_R73_GPU_TANGENT_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        let name = format!("{scope}-{}-{arm}.rgba", case.name);
        let path = dir.join(name);
        assert!(!path.exists(), "fresh actual evidence");
        std::fs::write(path, &image.rgba).unwrap();
    }
}
#[test]
#[ignore = "requires genuine native Vulkan Full1 Full4 forced Tier1"]
fn r73_gpu_authored_tangent_backface_matches_baked_reference() {
    // Each case uses a distinct same-scene cold/warm subject and two
    // independently authored final normals, not a second sampled texture.
    let node = Scene::new()
        .add_root(Node::new("R73 GPU normal map panel"))
        .unwrap();
    let mut unresolved = 0;
    for (scope, forced, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut renderer = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: forced,
            sample_count: samples,
            shadow_size: 0,
        }))
        .unwrap();
        assert_eq!(renderer.tier(), tier);
        assert_eq!(renderer.sample_count(), samples);
        assert_eq!(renderer.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let adapter = renderer.adapter_info();
        assert_eq!(
            (adapter.backend, adapter.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(adapter.name.to_lowercase().contains("llvmpipe"));
        println!(
            "R73_GPU_TANGENT_ADAPTER scope={scope} tier={tier:?} samples={samples} {adapter:?}"
        );
        let mut red = 0;
        for case in CASES {
            renderer.clear_cache();
            let (legacy_normal, wanted_normal) = case.old_and_desired_normal();
            let subject = frame(case, node, None);
            let cold = render(&mut renderer, &subject);
            let warm = render(&mut renderer, &subject);
            let legacy = render(&mut renderer, &frame(case, node, Some(legacy_normal)));
            let wanted = render(&mut renderer, &frame(case, node, Some(wanted_normal)));
            let coverage = render(&mut renderer, &coverage_frame(&subject));
            let outline_old = check_reference(case, &legacy.rgba, legacy_normal);
            let outline_new = check_reference(case, &wanted.rgba, wanted_normal);
            assert_eq!(
                outline_old, outline_new,
                "{} selected legacy/wanted witness",
                case.name
            );
            let covered = check_coverage(case, &coverage.rgba);
            assert_eq!(covered, if case.visible() { COVERED } else { 0 });
            assert_eq!(
                (warm.stats.mesh_uploads, warm.stats.texture_uploads),
                (0, 0)
            );
            assert_eq!(cold.rgba, warm.rgba, "{} warm full RGBA", case.name);
            let gap = different(&legacy.rgba, &wanted.rgba);
            let actual_diff = different(&cold.rgba, &wanted.rgba);
            assert_eq!(
                gap,
                if case.is_target() { COVERED } else { 0 },
                "{} independent whole reference separation",
                case.name
            );
            assert!(
                cold.rgba == legacy.rgba || cold.rgba == wanted.rgba,
                "{} neither full expected endpoint",
                case.name
            );
            assert!(actual_diff == 0 || case.is_target() && actual_diff == COVERED);
            assert!(cold.stats.mesh_uploads > 0);
            for (arm, image) in [
                ("subject-cold", &cold),
                ("subject-warm", &warm),
                ("legacy-ref", &legacy),
                ("wanted-ref", &wanted),
                ("coverage", &coverage),
            ] {
                save(scope, case, arm, image);
            }
            println!(
                "R73_GPU_TANGENT_ROW scope={scope} case={} target={} gap={gap} actual_diff={actual_diff} covered={covered} outline={outline_old} cold_mesh={} warm_mesh={} warm_texture={} instances={} triangles={} draws={} shadow={} warm_exact=true reference_exact=true analytic=true",
                case.name,
                u8::from(case.is_target()),
                cold.stats.mesh_uploads,
                warm.stats.mesh_uploads,
                warm.stats.texture_uploads,
                cold.stats.instances,
                cold.stats.triangles,
                cold.stats.color_draws,
                cold.stats.shadow_draws,
            );
            red += usize::from(actual_diff != 0);
        }
        println!(
            "R73_GPU_TANGENT_MODE scope={scope} rows={} red={red} raw={}",
            CASES.len(),
            CASES.len() * 5
        );
        unresolved += red;
    }
    println!(
        "R73_GPU_TANGENT_DONE profiles=3 rows={} unresolved={unresolved} raw={}",
        CASES.len() * 3,
        CASES.len() * 3 * 5
    );
    assert_eq!(
        unresolved, 0,
        "R73 GPU authored tangent back-face X orientation differs from independent reference"
    );
}
