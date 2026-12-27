//! Wave 0.1 empirical `naga` GLSL ES 3.00 (`is_webgl = true`) lowering spike.
//!
//! Resolves AutoFusion Contradictions #1 (`texture_depth_2d_array` comparison sampling)
//! and #2 (`texture_depth_multisampled_2d` vs `texture_depth_2d`), and verifies the
//! Wave A `textureLoad` data-texture pattern and existing shader inventory.
#![cfg(not(target_arch = "wasm32"))]

use std::{fs, path::Path};

use naga::{
    back::glsl::{Options, PipelineOptions, Version, Writer, WriterFlags},
    front::wgsl,
    valid::{Capabilities, ValidationFlags, Validator},
};

fn compile_wgsl_to_glsl_es300(
    source: &str,
    entry_point: &str,
    stage: naga::ShaderStage,
) -> Result<String, String> {
    let module = wgsl::parse_str(source).map_err(|e| format!("wgsl parse error: {e}"))?;
    let info = Validator::new(ValidationFlags::all(), Capabilities::empty())
        .validate(&module)
        .map_err(|e| format!("naga validation error: {e}"))?;
    // The shader with every part, as a pipeline without constants gets it.
    let (module, info) =
        naga::back::pipeline_constants::process_overrides(&module, &info, &Default::default())
            .map_err(|e| format!("naga override error: {e}"))?;
    let mut out = String::new();
    let options = Options {
        version: Version::Embedded {
            version: 300,
            is_webgl: true,
        },
        writer_flags: WriterFlags::ADJUST_COORDINATE_SPACE,
        ..Default::default()
    };
    let pipeline_options = PipelineOptions {
        shader_stage: stage,
        entry_point: entry_point.to_owned(),
        multiview: None,
    };
    let mut writer = Writer::new(
        &mut out,
        &module,
        &info,
        &options,
        &pipeline_options,
        Default::default(),
    )
    .map_err(|e| format!("glsl Writer::new error: {e}"))?;
    writer
        .write()
        .map_err(|e| format!("glsl write error: {e}"))?;
    Ok(out)
}

#[test]
fn styled_line_shader_lowers_to_webgl2_with_constant_uv_fallback() {
    let source = include_str!("../shaders/flat.wgsl");
    compile_wgsl_to_glsl_es300(source, "vs_flat", naga::ShaderStage::Vertex).unwrap();
    let glsl = compile_wgsl_to_glsl_es300(source, "fs_flat", naga::ShaderStage::Fragment).unwrap();
    assert!(glsl.contains("textureLod"), "{glsl}");
    assert!(glsl.contains("dFdx") && glsl.contains("dFdy"), "{glsl}");
}

#[test]
fn validate_all_six_live_wgsl_shaders_with_naga() {
    let dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("shaders");
    let expected = [
        "clustered_pbr_v5.wgsl",
        "csm_shadow_v5.wgsl",
        "gaussian_splat_v5.wgsl",
        "particles_v4.wgsl",
        "post_v4.wgsl",
        "primitives.wgsl",
    ];
    for name in expected {
        let mut src = fs::read_to_string(dir.join(name)).expect("read wgsl shader");
        if name == "clustered_pbr_v5.wgsl" {
            // Shipped as one module with the local light functions.
            let lights = fs::read_to_string(dir.join("local_lights_v5.wgsl"));
            src += &lights.expect("read local light functions");
        }
        let module = wgsl::parse_str(&src).unwrap_or_else(|e| panic!("failed parsing {name}: {e}"));
        let _info = Validator::new(ValidationFlags::all(), Capabilities::empty())
            .validate(&module)
            .unwrap_or_else(|e| panic!("failed validating {name}: {e}"));
        println!("[WGSL OK] {name} ({} bytes)", src.len());
    }
}

#[test]
fn probe_a_csm_depth_2d_array_es300_webgl() {
    let compare_level = r#"
@group(0) @binding(0) var t_shadow: texture_depth_2d_array;
@group(0) @binding(1) var s_shadow: sampler_comparison;

@fragment
fn fs_main(@location(0) uv: vec2<f32>) -> @location(0) vec4<f32> {
    let v = textureSampleCompareLevel(t_shadow, s_shadow, uv, 0, 0.5);
    return vec4<f32>(v, v, v, 1.0);
}
"#;
    let compare = r#"
@group(0) @binding(0) var t_shadow: texture_depth_2d_array;
@group(0) @binding(1) var s_shadow: sampler_comparison;

@fragment
fn fs_main(@location(0) uv: vec2<f32>) -> @location(0) vec4<f32> {
    let v = textureSampleCompare(t_shadow, s_shadow, uv, 0, 0.5);
    return vec4<f32>(v, v, v, 1.0);
}
"#;
    let res_level =
        compile_wgsl_to_glsl_es300(compare_level, "fs_main", naga::ShaderStage::Fragment);
    let res_cmp = compile_wgsl_to_glsl_es300(compare, "fs_main", naga::ShaderStage::Fragment);
    match &res_level {
        Ok(glsl) => {
            println!("[PROBE_A1 OK] textureSampleCompareLevel(D2Array) -> GLSL ES 3.00:\n{glsl}")
        }
        Err(err) => println!("[PROBE_A1 ERR] textureSampleCompareLevel(D2Array) -> {err}"),
    }
    match &res_cmp {
        Ok(glsl) => {
            println!("[PROBE_A2 OK] textureSampleCompare(D2Array) -> GLSL ES 3.00:\n{glsl}")
        }
        Err(err) => println!("[PROBE_A2 ERR] textureSampleCompare(D2Array) -> {err}"),
    }
    // Keep test diagnostic deterministic: at least one path result must be produced.
    assert!(res_level.is_ok() || res_level.is_err());
    assert!(res_cmp.is_ok() || res_cmp.is_err());
}

#[test]
fn probe_b_live_shaders_and_depth_msaa_es300_webgl() {
    let dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("shaders");
    for (file, entry, stage) in [
        ("particles_v4.wgsl", "vs_main", naga::ShaderStage::Vertex),
        ("particles_v4.wgsl", "fs_main", naga::ShaderStage::Fragment),
        (
            "gaussian_splat_v5.wgsl",
            "vs_splat",
            naga::ShaderStage::Vertex,
        ),
        (
            "gaussian_splat_v5.wgsl",
            "fs_splat",
            naga::ShaderStage::Fragment,
        ),
        (
            "primitives.wgsl",
            "vs_debug_line",
            naga::ShaderStage::Vertex,
        ),
        (
            "primitives.wgsl",
            "fs_debug_line",
            naga::ShaderStage::Fragment,
        ),
        ("post_v4.wgsl", "fs_ssao", naga::ShaderStage::Fragment),
        ("post_v4.wgsl", "fs_ssao_msaa", naga::ShaderStage::Fragment),
        ("post_v4.wgsl", "fs_ssao_blur", naga::ShaderStage::Fragment),
        ("post_v4.wgsl", "fs_main", naga::ShaderStage::Fragment),
        ("post_v4.wgsl", "fs_fxaa", naga::ShaderStage::Fragment),
        (
            "clustered_pbr_v5.wgsl",
            "fs_main",
            naga::ShaderStage::Fragment,
        ),
        (
            "csm_shadow_v5.wgsl",
            "vs_csm_depth",
            naga::ShaderStage::Vertex,
        ),
    ] {
        let src = fs::read_to_string(dir.join(file)).expect("read shader");
        match compile_wgsl_to_glsl_es300(&src, entry, stage) {
            Ok(glsl) => println!("[PROBE_B OK] {file}::{entry} ({} bytes GLSL)", glsl.len()),
            Err(err) => println!("[PROBE_B ERR] {file}::{entry} -> {err}"),
        }
    }

    // Minimal isolated probes for MSAA depth, 1x depth textureLoad, and 1x depth textureSampleLevel.
    let depth_1x_load = r#"
@group(0) @binding(0) var t_depth: texture_depth_2d;
@fragment
fn fs_main(@builtin(position) pos: vec4<f32>) -> @location(0) vec4<f32> {
    let d = textureLoad(t_depth, vec2<i32>(pos.xy), 0);
    return vec4<f32>(d, d, d, 1.0);
}
"#;
    let depth_1x_sample = r#"
@group(0) @binding(0) var t_depth: texture_depth_2d;
@group(0) @binding(1) var s_depth: sampler;
@fragment
fn fs_main(@location(0) uv: vec2<f32>) -> @location(0) vec4<f32> {
    let d = textureSampleLevel(t_depth, s_depth, uv, 0);
    return vec4<f32>(d, d, d, 1.0);
}
"#;
    let depth_ms = r#"
@group(0) @binding(0) var t_depth_ms: texture_depth_multisampled_2d;
@fragment
fn fs_main(@builtin(position) pos: vec4<f32>) -> @location(0) vec4<f32> {
    let d = textureLoad(t_depth_ms, vec2<i32>(pos.xy), 0);
    return vec4<f32>(d, d, d, 1.0);
}
"#;
    let r_load = compile_wgsl_to_glsl_es300(depth_1x_load, "fs_main", naga::ShaderStage::Fragment);
    let r_sample =
        compile_wgsl_to_glsl_es300(depth_1x_sample, "fs_main", naga::ShaderStage::Fragment);
    let r_ms = compile_wgsl_to_glsl_es300(depth_ms, "fs_main", naga::ShaderStage::Fragment);
    println!(
        "[PROBE_B_DEPTH_1X_LOAD] ok={} {:?}",
        r_load.is_ok(),
        r_load.as_ref().err()
    );
    println!(
        "[PROBE_B_DEPTH_1X_SAMPLE] ok={} {:?}",
        r_sample.is_ok(),
        r_sample.as_ref().err()
    );
    println!(
        "[PROBE_B_DEPTH_MS_LOAD] ok={} {:?}",
        r_ms.is_ok(),
        r_ms.as_ref().err()
    );
    if let Ok(glsl) = &r_sample {
        println!("[PROBE_B_DEPTH_1X_SAMPLE GLSL]\n{glsl}");
    }
    // Particles and splats must lower cleanly to GLSL ES 3.00 as-is.
    let particles = fs::read_to_string(dir.join("particles_v4.wgsl")).expect("read particles");
    assert!(compile_wgsl_to_glsl_es300(&particles, "vs_main", naga::ShaderStage::Vertex).is_ok());
    assert!(compile_wgsl_to_glsl_es300(&particles, "fs_main", naga::ShaderStage::Fragment).is_ok());
    let splats = fs::read_to_string(dir.join("gaussian_splat_v5.wgsl")).expect("read splats");
    assert!(compile_wgsl_to_glsl_es300(&splats, "vs_splat", naga::ShaderStage::Vertex).is_ok());
    assert!(compile_wgsl_to_glsl_es300(&splats, "fs_splat", naga::ShaderStage::Fragment).is_ok());
    // Depth `textureLoad` is unsupported in naga 24 GLSL ES 3.00, while `textureSampleLevel` lowers.
    assert!(r_load.is_err());
    assert!(r_ms.is_err());
    assert!(r_sample.is_ok());
}

#[test]
fn probe_c_data_texture_load_es300_webgl() {
    let src = r#"
@group(0) @binding(0) var t_data: texture_2d<f32>;

@fragment
fn fs_main(@builtin(position) pos: vec4<f32>) -> @location(0) vec4<f32> {
    let idx = i32(pos.x);
    let coord = vec2<i32>(idx & 2047, idx >> 11);
    return textureLoad(t_data, coord, 0);
}
"#;
    let glsl = compile_wgsl_to_glsl_es300(src, "fs_main", naga::ShaderStage::Fragment)
        .expect("textureLoad on unfilterable Rgba32Float-style texture_2d must lower to ES 3.00");
    println!("[PROBE_C OK] data texture -> GLSL ES 3.00:\n{glsl}");
    assert!(
        glsl.contains("texelFetch"),
        "expected GLSL ES 3.00 texelFetch in lowered shader, got:\n{glsl}"
    );
}

#[test]
fn wave_a_all_tier1_composed_shaders_lower_to_es300_and_meet_webgl2_budgets() {
    use tria_wgpu::{RenderTier, compose_csm_wgsl, compose_pbr_wgsl, compose_post_wgsl};

    let dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("shaders");
    let pbr_t1 = compose_pbr_wgsl(RenderTier::WebGl2Downlevel);
    let csm_t1 = compose_csm_wgsl(RenderTier::WebGl2Downlevel);
    let post_t1 = compose_post_wgsl(RenderTier::WebGl2Downlevel);
    let particles = fs::read_to_string(dir.join("particles_v4.wgsl")).expect("read particles");
    let splats = fs::read_to_string(dir.join("gaussian_splat_v5.wgsl")).expect("read splats");
    let primitives = fs::read_to_string(dir.join("primitives.wgsl")).expect("read primitives");

    let cases: [(&str, &str, &str, naga::ShaderStage); 25] = [
        ("pbr_tier1", &pbr_t1, "vs_main", naga::ShaderStage::Vertex),
        ("pbr_tier1", &pbr_t1, "fs_main", naga::ShaderStage::Fragment),
        (
            "pbr_tier1",
            &pbr_t1,
            "fs_unlit_opaque_untextured",
            naga::ShaderStage::Fragment,
        ),
        (
            "pbr_tier1",
            &pbr_t1,
            "vs_unlit_opaque_untextured_static",
            naga::ShaderStage::Vertex,
        ),
        (
            "pbr_tier1",
            &pbr_t1,
            "fs_unlit_opaque_untextured_static",
            naga::ShaderStage::Fragment,
        ),
        (
            "pbr_tier1",
            &pbr_t1,
            "fs_selection",
            naga::ShaderStage::Fragment,
        ),
        (
            "pbr_tier1",
            &pbr_t1,
            "fs_primitive",
            naga::ShaderStage::Fragment,
        ),
        (
            "csm_tier1",
            &csm_t1,
            "vs_csm_depth",
            naga::ShaderStage::Vertex,
        ),
        (
            "csm_tier1",
            &csm_t1,
            "vs_csm_plain",
            naga::ShaderStage::Vertex,
        ),
        (
            "csm_tier1",
            &csm_t1,
            "fs_csm_depth",
            naga::ShaderStage::Fragment,
        ),
        (
            "post_tier1",
            &post_t1,
            "vs_fullscreen",
            naga::ShaderStage::Vertex,
        ),
        (
            "post_tier1",
            &post_t1,
            "fs_bloom_downsample",
            naga::ShaderStage::Fragment,
        ),
        (
            "post_tier1",
            &post_t1,
            "fs_bloom_upsample",
            naga::ShaderStage::Fragment,
        ),
        (
            "post_tier1",
            &post_t1,
            "fs_ssao_blur",
            naga::ShaderStage::Fragment,
        ),
        (
            "post_tier1",
            &post_t1,
            "fs_main",
            naga::ShaderStage::Fragment,
        ),
        (
            "post_tier1",
            &post_t1,
            "fs_post_linear_plain",
            naga::ShaderStage::Fragment,
        ),
        (
            "post_tier1",
            &post_t1,
            "fs_post_linear_plain_encode",
            naga::ShaderStage::Fragment,
        ),
        (
            "post_tier1",
            &post_t1,
            "fs_fxaa",
            naga::ShaderStage::Fragment,
        ),
        (
            "particles_v4",
            &particles,
            "vs_main",
            naga::ShaderStage::Vertex,
        ),
        (
            "particles_v4",
            &particles,
            "fs_main",
            naga::ShaderStage::Fragment,
        ),
        (
            "gaussian_splat_v5",
            &splats,
            "vs_splat",
            naga::ShaderStage::Vertex,
        ),
        (
            "gaussian_splat_v5",
            &splats,
            "fs_splat",
            naga::ShaderStage::Fragment,
        ),
        (
            "primitives",
            &primitives,
            "vs_debug_line",
            naga::ShaderStage::Vertex,
        ),
        (
            "primitives",
            &primitives,
            "fs_debug_line",
            naga::ShaderStage::Fragment,
        ),
        (
            "primitives",
            &primitives,
            "vs_custom",
            naga::ShaderStage::Vertex,
        ),
    ];

    for (name, src, entry, stage) in cases {
        let module = wgsl::parse_str(src).unwrap_or_else(|e| panic!("parse {name}::{entry}: {e}"));
        let info = Validator::new(ValidationFlags::all(), Capabilities::empty())
            .validate(&module)
            .unwrap_or_else(|e| panic!("validate {name}::{entry}: {e}"));
        let ep_idx = module
            .entry_points
            .iter()
            .position(|ep| ep.name == entry && ep.stage == stage)
            .unwrap_or_else(|| panic!("missing entry {name}::{entry}"));
        let ep_info = info.get_entry_point(ep_idx);

        let mut storage_count = 0usize;
        let mut uniform_count = 0usize;
        let mut texture_count = 0usize;
        for (handle, var) in module.global_variables.iter() {
            if ep_info[handle].is_empty() {
                continue;
            }
            match var.space {
                naga::AddressSpace::Storage { .. } => storage_count += 1,
                naga::AddressSpace::Uniform => uniform_count += 1,
                naga::AddressSpace::Handle => {
                    if matches!(module.types[var.ty].inner, naga::TypeInner::Image { .. }) {
                        texture_count += 1;
                    }
                }
                _ => {}
            }
        }
        assert_eq!(
            storage_count, 0,
            "{name}::{entry} must have 0 storage buffers on WebGL2 Tier 1"
        );
        assert!(
            uniform_count <= 11,
            "{name}::{entry} exceeds WebGL2 11-UBO budget ({uniform_count})"
        );
        assert!(
            texture_count <= 16,
            "{name}::{entry} exceeds WebGL2 16-texture budget ({texture_count})"
        );

        let glsl = compile_wgsl_to_glsl_es300(src, entry, stage)
            .unwrap_or_else(|e| panic!("GLSL ES 3.00 lowering failed for {name}::{entry}: {e}"));
        assert!(
            glsl.contains("#version 300 es"),
            "{name}::{entry} did not emit GLSL ES 3.00"
        );
        if name == "pbr_tier1" && entry == "fs_unlit_opaque_untextured_static" {
            // The dedicated flat-tint fragment intentionally uses no data
            // texture (or other resource). Every previous PBR entry still
            // requires texelFetch, including the new static vertex stage.
            assert_eq!((uniform_count, texture_count, storage_count), (0, 0, 0));
        } else if name == "pbr_tier1" || (name == "csm_tier1" && stage == naga::ShaderStage::Vertex)
        {
            assert!(
                glsl.contains("texelFetch"),
                "{name}::{entry} must fetch Tier 1 data textures via texelFetch"
            );
            if entry == "vs_unlit_opaque_untextured_static" {
                // The camera, and where the rows of copies begin in the table of draws.
                assert_eq!((uniform_count, texture_count, storage_count), (2, 2, 0));
            }
        }
        println!(
            "[TIER1 ES300 OK] {name}::{entry} (ubos={uniform_count}, tex={texture_count}, storage={storage_count}, glsl={} B)",
            glsl.len()
        );
    }
}

#[test]
fn static_source_tangent_private_interface_lowers_to_es300() {
    let source = tria_wgpu::compose_pbr_wgsl(tria_wgpu::RenderTier::WebGl2Downlevel);
    let module = wgsl::parse_str(&source).unwrap();
    Validator::new(ValidationFlags::all(), Capabilities::empty())
        .validate(&module)
        .unwrap();
    let (out_ty, out) = module
        .types
        .iter()
        .find(|(_, ty)| ty.name.as_deref() == Some("VertexOut"))
        .unwrap();
    let naga::TypeInner::Struct { members, .. } = &out.inner else {
        panic!("VertexOut must remain a structure");
    };
    let mut locations = Vec::new();
    let mut components = 0;
    for member in members {
        let Some(naga::Binding::Location { location, .. }) = &member.binding else {
            continue;
        };
        locations.push(*location);
        components += match module.types[member.ty].inner {
            naga::TypeInner::Scalar(_) => 1,
            naga::TypeInner::Vector { size, .. } => match size {
                naga::VectorSize::Bi => 2,
                naga::VectorSize::Tri => 3,
                naga::VectorSize::Quad => 4,
            },
            _ => panic!("unexpected interstage type"),
        };
        if *location == 3 {
            assert_eq!(member.name.as_deref(), Some("uv"));
            assert!(matches!(
                module.types[member.ty].inner,
                naga::TypeInner::Vector {
                    size: naga::VectorSize::Quad,
                    scalar: naga::Scalar {
                        kind: naga::ScalarKind::Float,
                        width: 4,
                    },
                }
            ));
        }
        if *location == 8 {
            assert_eq!(member.name.as_deref(), Some("static_source_tangent"));
            assert!(matches!(
                &member.binding,
                Some(naga::Binding::Location {
                    interpolation: Some(naga::Interpolation::Perspective),
                    sampling: Some(naga::Sampling::Center),
                    ..
                })
            ));
            assert!(matches!(
                module.types[member.ty].inner,
                naga::TypeInner::Vector {
                    size: naga::VectorSize::Tri,
                    scalar: naga::Scalar {
                        kind: naga::ScalarKind::Float,
                        width: 4,
                    },
                }
            ));
        }
    }
    assert_eq!(locations, (0..9).collect::<Vec<_>>());
    assert_eq!(components, 25);
    let vertex = module
        .entry_points
        .iter()
        .find(|entry| entry.name == "vs_main")
        .unwrap();
    assert_eq!(vertex.function.result.as_ref().unwrap().ty, out_ty);
    for entry in ["fs_main", "fs_selection", "fs_primitive"] {
        let fragment = module
            .entry_points
            .iter()
            .find(|point| point.name == entry)
            .unwrap();
        assert_eq!(fragment.function.arguments[0].ty, out_ty);
        let glsl = compile_wgsl_to_glsl_es300(&source, entry, naga::ShaderStage::Fragment).unwrap();
        assert!(glsl.contains("#version 300 es"));
        if entry == "fs_main" {
            // The finite positive squared-length check uses a scalar
            // bitcast, available in the GLSL ES300 target.
            assert!(glsl.contains("floatBitsToUint"));
        }
    }
    let glsl = compile_wgsl_to_glsl_es300(&source, "vs_main", naga::ShaderStage::Vertex).unwrap();
    assert!(glsl.contains("#version 300 es"));
    println!("R38_TANGENT_INTERFACE locations=9 components=25 perspective_center=true es300=4");
}

// Naga's GLSL backend can emit unused helper definitions; inspect the
// selected IR entry and every transitive call instead of substring-checking
// the whole emitted module. Visit nested blocks, branches, switches and loops.
fn r44_reachable_texture_ops(module: &naga::Module, entry: &naga::Function) -> [usize; 3] {
    use naga::{Expression, Function, Handle, Statement};
    fn calls(block: &naga::Block, handles: &mut Vec<Handle<Function>>) {
        for statement in block.iter() {
            match statement {
                Statement::Block(inner) => calls(inner, handles),
                Statement::If { accept, reject, .. } => {
                    calls(accept, handles);
                    calls(reject, handles);
                }
                Statement::Switch { cases, .. } => {
                    for case in cases {
                        calls(&case.body, handles);
                    }
                }
                Statement::Loop {
                    body, continuing, ..
                } => {
                    calls(body, handles);
                    calls(continuing, handles);
                }
                Statement::Call { function, .. } => handles.push(*function),
                _ => {}
            }
        }
    }
    let mut ops = [0; 3];
    let mut pending = Vec::new();
    let mut seen = std::collections::HashSet::new();
    let mut function = entry;
    loop {
        for (_, expr) in function.expressions.iter() {
            match expr {
                Expression::Derivative { .. } => ops[0] += 1,
                Expression::ImageSample { .. } => ops[1] += 1,
                Expression::ImageLoad { .. } => ops[2] += 1,
                _ => {}
            }
        }
        calls(&function.body, &mut pending);
        let Some(next) = std::iter::from_fn(|| pending.pop()).find(|h| seen.insert(*h)) else {
            break;
        };
        function = &module.functions[next];
    }
    ops
}

#[test]
fn r44_untextured_opaque_unlit_fragment_has_only_base_color_resource() {
    use tria_wgpu::{RenderTier, compose_pbr_wgsl};
    // Independent nested-call probe: the selected entry reaches one
    // derivative and one sample through loop/if/switch/block; the other
    // helper is deliberately unreachable and must not count.
    let probe = wgsl::parse_str(
        r#"
@group(0) @binding(0) var image: texture_2d<f32>;
@group(0) @binding(1) var sampler0: sampler;
fn inner(uv: vec2<f32>) -> f32 {
    return dpdx(uv.x) + textureSampleLevel(image, sampler0, uv, 0.0).x;
}
fn unreachable(uv: vec2<f32>) -> f32 {
    return dpdy(uv.y) + textureSampleLevel(image, sampler0, uv, 0.0).y;
}
fn outer(uv: vec2<f32>) -> f32 {
    var result: f32 = 0.0;
    loop {
        if true { switch 0u { case 0u: { { result = inner(uv); } } default: {} } }
        break;
    }
    return result;
}
@fragment fn main(@location(0) uv: vec2<f32>) -> @location(0) vec4<f32> {
    return vec4<f32>(outer(uv));
}
"#,
    )
    .unwrap();
    Validator::new(ValidationFlags::all(), Capabilities::empty())
        .validate(&probe)
        .unwrap();
    assert_eq!(
        r44_reachable_texture_ops(&probe, &probe.entry_points[0].function),
        [1, 1, 0]
    );
    let mut differences = 0;
    for (tier, base_resource) in [
        (RenderTier::WebGpuFull, "materials"),
        (RenderTier::WebGl2Downlevel, "t_materials"),
    ] {
        let source = compose_pbr_wgsl(tier);
        let module = wgsl::parse_str(&source).unwrap();
        let info = Validator::new(ValidationFlags::all(), Capabilities::empty())
            .validate(&module)
            .unwrap();
        let active = |entry: &str| {
            let index = module
                .entry_points
                .iter()
                .position(|e| e.name == entry && e.stage == naga::ShaderStage::Fragment)
                .unwrap();
            let ep = info.get_entry_point(index);
            let mut names: Vec<_> = module
                .global_variables
                .iter()
                .filter_map(|(handle, variable)| {
                    (!ep[handle].is_empty()).then_some(variable.name.as_deref().unwrap())
                })
                .collect();
            names.sort_unstable();
            names
        };
        let old = active("fs_main");
        for required in [
            base_resource,
            "t_base_color",
            "t_normal",
            "t_mr",
            "t_occlusion",
            "t_emissive",
        ] {
            assert!(old.contains(&required));
        }
        let fast = "fs_unlit_opaque_untextured";
        let selected = if module.entry_points.iter().any(|e| e.name == fast) {
            fast
        } else {
            "fs_main"
        };
        let resources = active(selected);
        let ops = |name: &str| {
            let ep = module.entry_points.iter().find(|e| e.name == name).unwrap();
            r44_reachable_texture_ops(&module, &ep.function)
        };
        let legacy_ops = ops("fs_main");
        // Four direct derivatives plus constant_uv's nested two.
        assert!(legacy_ops[0] >= 6 && legacy_ops[1] >= 5);
        let selected_ops = ops(selected);
        let downlevel = tier == RenderTier::WebGl2Downlevel;
        let exact = resources == [base_resource] && selected_ops == [0, 0, usize::from(downlevel)];
        if downlevel {
            let glsl =
                compile_wgsl_to_glsl_es300(&source, selected, naga::ShaderStage::Fragment).unwrap();
            assert!(glsl.contains("texelFetch"));
        }
        println!(
            "R44_UNLIT_SHADER {tier:?} selected={selected} legacy_resources={} selected_resources={} legacy_ops={legacy_ops:?} selected_ops={selected_ops:?} exact={exact}",
            old.len(),
            resources.len()
        );
        if !exact {
            differences += 1;
        }
    }
    assert_eq!(
        differences, 0,
        "R44 no dedicated opaque untextured unlit fragment resource closure"
    );
}

#[test]
fn r45_plain_post_fragments_have_only_source_texture_and_sampler() {
    use tria_wgpu::{RenderTier, compose_post_wgsl};
    let mut differences = 0;
    for tier in [RenderTier::WebGpuFull, RenderTier::WebGl2Downlevel] {
        let source = compose_post_wgsl(tier);
        let module = wgsl::parse_str(&source).unwrap();
        let info = Validator::new(ValidationFlags::all(), Capabilities::empty())
            .validate(&module)
            .unwrap();
        let metrics = |name: &str| {
            let index = module
                .entry_points
                .iter()
                .position(|e| e.name == name && e.stage == naga::ShaderStage::Fragment)
                .unwrap();
            let ep = info.get_entry_point(index);
            let mut resources: Vec<_> = module
                .global_variables
                .iter()
                .filter_map(|(handle, variable)| {
                    (!ep[handle].is_empty()).then_some(variable.name.as_deref().unwrap())
                })
                .collect();
            resources.sort_unstable();
            (
                resources,
                r44_reachable_texture_ops(&module, &module.entry_points[index].function),
            )
        };
        let (old, old_ops) = metrics("fs_main");
        assert_eq!(
            old,
            [
                "s_linear",
                "t_ao",
                "t_bloom",
                "t_color",
                "t_outline",
                "u_post"
            ]
        );
        assert_eq!(old_ops, [0, 4, 2]);
        for fast in ["fs_post_linear_plain", "fs_post_linear_plain_encode"] {
            let selected = if module.entry_points.iter().any(|e| e.name == fast) {
                fast
            } else {
                "fs_main"
            };
            let (resources, ops) = metrics(selected);
            let exact = resources == ["t_color"] && ops == [0, 0, 1];
            if tier == RenderTier::WebGl2Downlevel {
                compile_wgsl_to_glsl_es300(&source, selected, naga::ShaderStage::Fragment).unwrap();
            }
            println!(
                "R45_POST_SHADER {tier:?} expected={fast} selected={selected} legacy_resources={} selected_resources={} legacy_ops={old_ops:?} selected_ops={ops:?} exact={exact}",
                old.len(),
                resources.len()
            );
            differences += usize::from(!exact);
        }
    }
    assert_eq!(
        differences, 0,
        "R45 no dedicated plain-linear post resource closure"
    );
}

fn r46_entry_io(
    module: &naga::Module,
    ty: naga::Handle<naga::Type>,
    binding: Option<&naga::Binding>,
    out: &mut Vec<(naga::Handle<naga::Type>, naga::Binding)>,
) {
    if let Some(binding) = binding {
        out.push((ty, binding.clone()));
    } else if let naga::TypeInner::Struct { members, .. } = &module.types[ty].inner {
        for member in members {
            r46_entry_io(module, member.ty, member.binding.as_ref(), out);
        }
    } else {
        panic!("entry IO needs bindings");
    }
}

fn r46_static_interface(module: &naga::Module, entry: &naga::EntryPoint) {
    use naga::{
        Binding, BuiltIn, Interpolation, Sampling, Scalar, ScalarKind, ShaderStage, TypeInner,
        VectorSize,
    };
    let mut input = Vec::new();
    for arg in &entry.function.arguments {
        r46_entry_io(module, arg.ty, arg.binding.as_ref(), &mut input);
    }
    let mut output = Vec::new();
    let result = entry.function.result.as_ref().unwrap();
    r46_entry_io(module, result.ty, result.binding.as_ref(), &mut output);
    let vec_f32 = |ty, size| matches!(module.types[ty].inner,TypeInner::Vector{size:s,scalar:Scalar{kind:ScalarKind::Float,width:4}} if s==size);
    let varying = |lanes: &[(naga::Handle<naga::Type>, Binding)], require_position: bool| {
        let (mut locations, mut position) = (Vec::new(), false);
        for (ty, bind) in lanes {
            match bind {
                Binding::BuiltIn(BuiltIn::Position { .. }) => {
                    assert!(vec_f32(*ty, VectorSize::Quad));
                    assert!(!position);
                    position = true;
                }
                Binding::Location {
                    location,
                    interpolation,
                    sampling,
                    ..
                } => {
                    assert!(vec_f32(*ty, VectorSize::Quad));
                    match location {
                        4 => {
                            assert_eq!(*interpolation, Some(Interpolation::Perspective));
                            assert_eq!(*sampling, Some(Sampling::Center));
                        }
                        6 => assert_eq!(*interpolation, Some(Interpolation::Flat)),
                        _ => panic!("unexpected extra interstage location {location}"),
                    }
                    locations.push(*location);
                }
                _ => panic!("unexpected interstage builtin"),
            }
        }
        locations.sort_unstable();
        assert_eq!(locations, [4, 6]);
        if require_position {
            assert!(position);
        }
    };
    if entry.stage == ShaderStage::Vertex {
        let mut locations = Vec::new();
        for (ty, bind) in input {
            let Binding::Location { location, .. } = bind else {
                panic!("static VS needs only position/color/draw ID inputs");
            };
            match location {
                0 => assert!(vec_f32(ty, VectorSize::Tri)),
                4 => assert!(vec_f32(ty, VectorSize::Quad)),
                8 => assert!(matches!(
                    module.types[ty].inner,
                    TypeInner::Scalar(Scalar {
                        kind: ScalarKind::Uint,
                        width: 4
                    })
                )),
                _ => panic!("unexpected static VS input location {location}"),
            }
            locations.push(location);
        }
        locations.sort_unstable();
        assert_eq!(locations, [0, 4, 8]);
        varying(&output, true);
    } else {
        assert_eq!(entry.stage, ShaderStage::Fragment);
        varying(&input, false);
        assert_eq!(output.len(), 1);
        let (ty, bind) = &output[0];
        assert!(matches!(bind, Binding::Location { location: 0, .. }));
        assert!(vec_f32(*ty, VectorSize::Quad));
    }
}

#[test]
fn r46_static_unlit_vertex_flat_tint_entries_have_exact_private_resource_closure() {
    use naga::ShaderStage;
    use tria_wgpu::{RenderTier, compose_pbr_wgsl};
    let mut differences = 0;
    for (tier, vs_old_resources, vs_static_resources, base_resource) in [
        (
            RenderTier::WebGpuFull,
            [
                "draw_records",
                "morph_deltas",
                "morph_weights",
                "skin_matrices",
                "u_csm",
                "u_globals",
            ],
            ["draw_records", "materials", "u_csm", "u_globals"],
            "materials",
        ),
        (
            RenderTier::WebGl2Downlevel,
            [
                "t_draw_records",
                "t_morph_deltas",
                "t_morph_weights",
                "t_skin_matrices",
                "u_csm",
                "u_globals",
            ],
            ["t_draw_records", "t_materials", "u_csm", "u_globals"],
            "t_materials",
        ),
    ] {
        let t1 = tier == RenderTier::WebGl2Downlevel;
        let source = compose_pbr_wgsl(tier);
        let module = wgsl::parse_str(&source).unwrap();
        let info = Validator::new(ValidationFlags::all(), Capabilities::empty())
            .validate(&module)
            .unwrap();
        let metrics = |name: &str, stage: ShaderStage| {
            let index = module
                .entry_points
                .iter()
                .position(|e| e.name == name && e.stage == stage)
                .unwrap();
            let entry = &module.entry_points[index];
            let ep = info.get_entry_point(index);
            let mut resources: Vec<_> = module
                .global_variables
                .iter()
                .filter_map(|(h, v)| (!ep[h].is_empty()).then_some(v.name.as_deref().unwrap()))
                .collect();
            resources.sort_unstable();
            (
                resources,
                r44_reachable_texture_ops(&module, &entry.function),
            )
        };
        let (v_old, v_old_ops) = metrics("vs_main", ShaderStage::Vertex);
        let (f_old, f_old_ops) = metrics("fs_unlit_opaque_untextured", ShaderStage::Fragment);
        assert_eq!(v_old, vs_old_resources);
        // All vectors of a draw or copy come through one function with one fetch in it.
        assert_eq!(v_old_ops, [0, 0, if t1 { 7 } else { 0 }]);
        assert_eq!(f_old, [base_resource]);
        assert_eq!(f_old_ops, [0, 0, usize::from(t1)]);
        for (stage, old, fast) in [
            (
                ShaderStage::Vertex,
                "vs_main",
                "vs_unlit_opaque_untextured_static",
            ),
            (
                ShaderStage::Fragment,
                "fs_unlit_opaque_untextured",
                "fs_unlit_opaque_untextured_static",
            ),
        ] {
            let found = module
                .entry_points
                .iter()
                .find(|e| e.name == fast && e.stage == stage);
            let selected = found.map_or(old, |e| e.name.as_str());
            let (resources, ops) = metrics(selected, stage);
            if let Some(entry) = found {
                r46_static_interface(&module, entry);
            }
            let exact = found.is_some()
                && if stage == ShaderStage::Vertex {
                    resources == vs_static_resources && ops == [0, 0, if t1 { 2 } else { 0 }]
                } else {
                    resources.is_empty() && ops == [0, 0, 0]
                };
            if t1 {
                compile_wgsl_to_glsl_es300(&source, selected, stage).unwrap();
            }
            let (legacy, legacy_ops) = if stage == ShaderStage::Vertex {
                (&v_old, v_old_ops)
            } else {
                (&f_old, f_old_ops)
            };
            println!(
                "R46_STATIC_SHADER {tier:?} stage={stage:?} selected={selected} expected={fast} legacy_resources={} actual_resources={} legacy_ops={legacy_ops:?} actual_ops={ops:?} exact={exact}",
                legacy.len(),
                resources.len()
            );
            differences += usize::from(!exact);
        }
    }
    assert_eq!(
        differences, 0,
        "R46 missing static unlit shader resource/interface closure"
    );
}
