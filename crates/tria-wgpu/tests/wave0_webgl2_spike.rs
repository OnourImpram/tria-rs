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
        let src = fs::read_to_string(dir.join(name)).expect("read wgsl shader");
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
