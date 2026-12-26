//! R71: bounded static authored tangent orientation on a double-sided back face.
//! Existing CPU normal map API; independent no-map baked normals, no GPU claim.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel,
    SoftwareFramebuffer, Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};

const SIZE: u32 = 64;
const COVERED: usize = 32 * 32;
const CLEAR: [u8; 4] = [0, 0, 0, 255];
// Independent decode: x=z=1, y=105/255; avoid RGB half-code boundaries.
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
    }
}
const CASES: [Case; 19] = [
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
];
impl Case {
    fn visible(self) -> bool {
        self.double_sided || !self.back
    }
    fn is_target(self) -> bool {
        self.back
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
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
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
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        }),
    );
    f
}
fn render(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    out.render_with_workers(frame, workers).unwrap();
    out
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
fn check_literal(case: Case, reference: &SoftwareFramebuffer, n: [f64; 3]) {
    let codes = analytic_codes(case, n);
    for y in 0..SIZE as usize {
        for x in 0..SIZE as usize {
            let i = y * SIZE as usize + x;
            let covered = case.visible() && (16..48).contains(&x) && (16..48).contains(&y);
            let expected_depth: f32 = if covered {
                if case.perspective { 0.75 } else { 0.5 }
            } else {
                1.0
            };
            assert_eq!(
                reference.depth()[i].to_bits(),
                expected_depth.to_bits(),
                "{} depth ({x},{y})",
                case.name
            );
            let rgba = reference.pixels()[i];
            if covered {
                for (actual, code) in rgba.into_iter().zip(codes) {
                    // Exact half-code at zero signed normal (127.5) is allowed
                    // either neighbor after the independent display transfer.
                    // Every non-half code and background/alpha remains exact.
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
            } else {
                assert_eq!(rgba, CLEAR, "{} background ({x},{y})", case.name);
            }
        }
    }
}
fn different(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}
fn save(case: Case, arm: &str, image: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R71_TANGENT_RAW_DIR") {
        let dir = std::path::PathBuf::from(dir);
        let name = format!("{}--{arm}", case.name);
        std::fs::write(dir.join(format!("{name}.rgba")), image.rgba8()).unwrap();
        let d: Vec<_> = image
            .depth()
            .iter()
            .flat_map(|v| v.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}.depth")), d).unwrap();
    }
}
#[test]
fn r71_authored_tangent_backface_normal_map_matches_baked_reference() {
    let node = Scene::new()
        .add_root(Node::new("normal map panel"))
        .unwrap();
    let mut unresolved = 0;
    for case in CASES {
        let (legacy_normal, wanted_normal) = case.old_and_desired_normal();
        let subject = frame(case, node, None);
        let one = render(&subject, 1);
        let many = render(&subject, 4);
        let legacy = render(&frame(case, node, Some(legacy_normal)), 1);
        let wanted = render(&frame(case, node, Some(wanted_normal)), 1);
        // Both independently authored references match complete analytic
        // screen/normal/light expectations before subject admission.
        check_literal(case, &legacy, legacy_normal);
        check_literal(case, &wanted, wanted_normal);
        assert_eq!(one.rgba8(), many.rgba8(), "{} worker pixels", case.name);
        assert_eq!(one.depth(), many.depth(), "{} worker depth", case.name);
        assert_eq!(one.depth(), legacy.depth(), "{} legacy depth", case.name);
        assert_eq!(one.depth(), wanted.depth(), "{} desired depth", case.name);
        let gap = different(&legacy, &wanted);
        let actual_diff = different(&one, &wanted);
        assert_eq!(
            gap,
            if case.is_target() { COVERED } else { 0 },
            "{} independent reference separation",
            case.name
        );
        assert!(
            one.rgba8() == legacy.rgba8() || one.rgba8() == wanted.rgba8(),
            "{} neither complete expected image",
            case.name
        );
        assert!(actual_diff == 0 || case.is_target() && actual_diff == COVERED);
        let covered = one.depth().iter().filter(|&&d| d < 1.).count();
        assert_eq!(covered, if case.visible() { COVERED } else { 0 });
        for (arm, img) in [
            ("subject1", &one),
            ("subject4", &many),
            ("legacy-ref", &legacy),
            ("wanted-ref", &wanted),
        ] {
            save(case, arm, img);
        }
        println!(
            "R71_TANGENT_ROW case={} target={} gap={gap} actual_diff={actual_diff} covered={covered} worker_exact=true depth_exact=true analytic=true",
            case.name,
            u8::from(case.is_target())
        );
        unresolved += usize::from(actual_diff != 0);
    }
    println!(
        "R71_TANGENT_DONE rows={} unresolved={unresolved}",
        CASES.len()
    );
    assert_eq!(
        unresolved, 0,
        "R71 authored tangent back-face X orientation differs from independent reference"
    );
}
