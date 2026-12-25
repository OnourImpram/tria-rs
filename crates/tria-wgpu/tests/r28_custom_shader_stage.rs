//! Actual native custom-stage ABI detection with independent Naga grammar controls.
//! This test-only fixture needs a real native adapter; it does not change the scanner.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{CustomShaderSource, Draw, Frame, Material, ShadingModel, Stage};
use tria_scene::{Node, Scene};
use tria_wgpu::{GpuError, Options, RenderTier, Renderer};

const W: u32 = 64;
const H: u32 = 64;
const FRAGMENT: &str =
    "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(1.0,0.0,0.0,1.0); }";
const VERTEX_BODY: &str = r#"fn vs_main(@location(0) pos: vec3<f32>) -> @builtin(position) vec4<f32> {
    return vec4<f32>(pos.xy * 0.5 + vec2<f32>(0.55, 0.0), 0.4, 1.0);
}
"#;

fn fragment_cases() -> Vec<(&'static str, String)> {
    [
        ("plain fragment", ""),
        ("line comment", "// Tria supplies the @vertex stage\n"),
        ("CRLF line comment", "// not a user @vertex function\r\n"),
        (
            "nested block comments",
            "/* fragment only /* ignored @vertex */ still ignored @vertex */\n",
        ),
        ("Unicode line separator", "// ignored @vertex\u{2028}"),
        (
            "Unicode nonterminating comment whitespace",
            "// \u{200e}\u{200f} still ignored @vertex\u{2029}",
        ),
    ]
    .into_iter()
    .map(|(label, prefix)| (label, format!("{prefix}{FRAGMENT}")))
    .collect()
}

fn vertex_cases() -> Vec<(&'static str, String)> {
    [
        ("plain custom vertex", "@vertex"),
        ("space between attribute and name", "@ vertex"),
        (
            "nested comment between attribute and name",
            "@/* stage /* nested */ annotation */vertex",
        ),
        (
            "line comment between attribute and name",
            "@ // stage follows\nvertex",
        ),
        (
            "Unicode Pattern_White_Space",
            "@\u{200e}\u{2029}\u{200f}vertex",
        ),
        (
            "Unicode line terminator between @ and vertex",
            "@// stage follows\u{0085}vertex",
        ),
        (
            "comment after exact stage token",
            "@vertex/* declaration */",
        ),
        ("Unicode space after exact stage token", "@vertex\u{200f}"),
    ]
    .into_iter()
    .map(|(label, attribute)| (label, format!("{attribute} {VERTEX_BODY}\n{FRAGMENT}")))
    .collect()
}

fn parse_vertex_entries(label: &str, wgsl: &str, expected: &[&str]) {
    let module = naga::front::wgsl::parse_str(wgsl)
        .unwrap_or_else(|error| panic!("invalid fixture {label}: {error}"));
    naga::valid::Validator::new(
        naga::valid::ValidationFlags::all(),
        naga::valid::Capabilities::empty(),
    )
    .validate(&module)
    .unwrap_or_else(|error| panic!("invalid fixture {label}: {error}"));
    let names: Vec<_> = module
        .entry_points
        .iter()
        .filter(|entry| entry.stage == naga::ShaderStage::Vertex)
        .map(|entry| entry.name.as_str())
        .collect();
    assert_eq!(names, expected, "{label}");
    assert!(
        module
            .entry_points
            .iter()
            .any(|entry| { entry.stage == naga::ShaderStage::Fragment && entry.name == "fs_main" })
    );
}

#[test]
fn naga_grammar_distinguishes_comments_and_spaced_vertex_attributes() {
    for (label, source) in fragment_cases() {
        parse_vertex_entries(label, &source, &[]);
    }
    for (label, source) in vertex_cases() {
        parse_vertex_entries(label, &source, &["vs_main"]);
    }
    let wrong_name = vertex_cases()[1]
        .1
        .replace("fn vs_main(", "fn other_vertex(");
    // Legal WGSL, but not the renderer's custom vertex ABI. It must not
    // silently select the builtin stage merely because the name differs.
    parse_vertex_entries(
        "wrong custom ABI entry point",
        &wrong_name,
        &["other_vertex"],
    );
}

fn renderer(force_tier1: bool) -> Renderer {
    let renderer = pollster::block_on(Renderer::headless(Options {
        force_tier1,
        sample_count: 1,
        ..Default::default()
    }))
    .unwrap();
    assert_eq!(
        renderer.tier(),
        if force_tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    renderer
}

fn frame(label: &str, wgsl: &str, mesh: &Arc<MeshData>) -> Frame {
    let mut stage = Stage::default();
    let shader = CustomShaderSource::new(label, wgsl);
    let handle = stage.register_shader(shader.clone());
    let node = Scene::new()
        .add_root(Node::new("custom stage fixture"))
        .unwrap();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.custom_shaders.insert(handle, Arc::new(shader));
    frame.draws.push(
        Draw::new(
            node,
            mesh.clone(),
            Arc::new(Material {
                shading_model: ShadingModel::CustomShader(handle),
                double_sided: true,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::Z * 0.4),
        )
        .unwrap(),
    );
    frame.validate().unwrap();
    frame
}

fn pixel(rgba: &[u8], x: u32, y: u32) -> [u8; 4] {
    let offset = ((y * W + x) * 4) as usize;
    rgba[offset..offset + 4].try_into().unwrap()
}

fn red(p: [u8; 4]) -> bool {
    // Same semantic red control as the prior real custom-pipeline test:
    // do not assume exact untonemapped 255 on every color target.
    p[0] > 120 && p[1] < 10 && p[2] < 10 && p[3] > 245
}

fn black(p: [u8; 4]) -> bool {
    p[0] < 10 && p[1] < 10 && p[2] < 10 && p[3] > 245
}

fn differences(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}

#[test]
#[ignore = "requires actual native GPU adapter"]
fn custom_shader_comments_and_spaced_vertex_stage_preserve_exact_images() {
    let mesh = Arc::new(MeshData::plane(1.0, 1.0).unwrap());
    let fragment = fragment_cases();
    let vertex = vertex_cases();
    let mut failures = Vec::new();
    for force_tier1 in [false, true] {
        let mut gpu = renderer(force_tier1);
        println!(
            "actual adapter {:?}, tier {:?}",
            gpu.adapter_info(),
            gpu.tier()
        );
        let plain = frame(fragment[0].0, &fragment[0].1, &mesh);
        let plain_image = gpu.render_to_rgba(&plain, W, H).unwrap();
        let shifted = frame(vertex[0].0, &vertex[0].1, &mesh);
        let shifted_image = gpu.render_to_rgba(&shifted, W, H).unwrap();
        let plain_center = pixel(&plain_image.rgba, W / 2, H / 2);
        let plain_right = pixel(&plain_image.rgba, 7 * W / 8, H / 2);
        let shifted_center = pixel(&shifted_image.rgba, W / 2, H / 2);
        let shifted_right = pixel(&shifted_image.rgba, 7 * W / 8, H / 2);
        assert!(
            red(plain_center) && black(plain_right),
            "builtin control {plain_center:?}/{plain_right:?}"
        );
        assert!(
            black(shifted_center) && red(shifted_right),
            "custom control {shifted_center:?}/{shifted_right:?}"
        );
        assert_ne!(
            plain_image.rgba, shifted_image.rgba,
            "actual user vertex stage must move the image away from builtin vertex stage"
        );
        println!(
            "builtin vs custom positive control differs {} pixels; center/right {plain_center:?}/{plain_right:?} vs {shifted_center:?}/{shifted_right:?}",
            differences(&plain_image.rgba, &shifted_image.rgba)
        );
        for (cases, expected, entries) in [
            (&fragment, &plain_image.rgba, &[][..]),
            (&vertex, &shifted_image.rgba, &["vs_main"][..]),
        ] {
            for (label, source) in cases.iter().skip(1) {
                parse_vertex_entries(label, source, entries);
                let candidate = frame(label, source, &mesh);
                match gpu.render_to_rgba(&candidate, W, H) {
                    Ok(image) => {
                        let diff = differences(&image.rgba, expected);
                        println!(
                            "tier {:?}, {label}: differing pixels {diff}, center {:?}, right {:?}",
                            gpu.tier(),
                            pixel(&image.rgba, W / 2, H / 2),
                            pixel(&image.rgba, 7 * W / 8, H / 2)
                        );
                        if diff != 0 {
                            failures
                                .push(format!("{:?} {label}: {diff} differing pixels", gpu.tier()));
                        }
                    }
                    Err(error) => {
                        println!(
                            "tier {:?}, {label}: unexpected backend error {error:?}",
                            gpu.tier()
                        );
                        failures.push(format!("{:?} {label}: {error}", gpu.tier()));
                    }
                }
                // Actual recovery after any backend rejection: known-valid
                // builtin and custom vertex still render bit-for-bit.
                assert_eq!(
                    gpu.render_to_rgba(&plain, W, H).unwrap().rgba,
                    plain_image.rgba
                );
                assert_eq!(
                    gpu.render_to_rgba(&shifted, W, H).unwrap().rgba,
                    shifted_image.rgba
                );
                gpu.check_errors().unwrap();
            }
        }
        // A real non-vs_main vertex entry is still an ABI error, even when
        // its stage annotation is separated from @ by legal WGSL trivia.
        let wrong_name = vertex[1].1.replace("fn vs_main(", "fn other_vertex(");
        parse_vertex_entries(
            "wrong custom ABI entry point",
            &wrong_name,
            &["other_vertex"],
        );
        let wrong = frame("wrong custom ABI entry point", &wrong_name, &mesh);
        match gpu.render_to_rgba(&wrong, W, H) {
            Err(GpuError::Backend(message)) => println!(
                "tier {:?}: preserved missing vs_main ABI rejection {message}",
                gpu.tier()
            ),
            Err(error) => failures.push(format!("{:?} unexpected ABI error {error}", gpu.tier())),
            Ok(_) => failures.push(format!(
                "{:?} silently ignored actual vertex stage missing vs_main",
                gpu.tier()
            )),
        }
        assert_eq!(
            gpu.render_to_rgba(&plain, W, H).unwrap().rgba,
            plain_image.rgba
        );
        gpu.check_errors().unwrap();
    }
    assert!(
        failures.is_empty(),
        "custom stage mismatches: {failures:#?}"
    );
}
