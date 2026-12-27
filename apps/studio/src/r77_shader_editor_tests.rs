//! R77 test-only native canonical ordinal editor oracle; CPU fallback only.
use super::*;

const HOLOGRAM: &str = r#"{"schema_version":1,"nodes":[{"op":"WorldPosition"},{"op":"SwizzleComponent","input":0,"channel":1},{"op":"ConstFloat","value":18},{"op":"Time"},{"op":"ConstFloat","value":3},{"op":"Mul","a":3,"b":4},{"op":"Mul","a":1,"b":2},{"op":"Add","a":6,"b":5},{"op":"Sin","input":7},{"op":"ConstFloat","value":0.5},{"op":"Mul","a":8,"b":9},{"op":"Add","a":10,"b":9},{"op":"ConstFloat","value":2.5},{"op":"Fresnel","power":12},{"op":"Add","a":13,"b":11},{"op":"ConstVec3","value":[0.96,0.62,0.16]},{"op":"Mul","a":15,"b":14},{"op":"ConstVec3","value":[0.12,0.14,0.16]},{"op":"ConstFloat","value":0.1},{"op":"ConstFloat","value":0.25},{"op":"Saturate","input":13}],"output":{"base_color":17,"metallic":18,"roughness":19,"emissive":16,"alpha":20},"displacement":null}"#;

fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let path = dir.join(name);
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}

fn pixels(e: &mut Exhibit) -> Vec<u8> {
    let (frame, _) = e
        .frame_sized(96, 72, 0.0, 0.45, 0.28, 1.0, -0.28)
        .unwrap();
    assert!(!frame.custom_shaders.is_empty());
    assert!(e.selected_name().is_empty() && !e.can_undo() && !e.can_redo());
    let mut fb = SoftwareFramebuffer::new(96, 72).unwrap();
    fb.render(&frame).unwrap();
    let raw = fb.rgba8();
    assert_eq!(raw.len(), 96 * 72 * 4);
    assert!(raw.as_chunks::<4>().0.iter().any(|v| v != &raw[..4]));
    raw.to_vec()
}

fn capture(e: &mut Exhibit, out: &Option<std::path::PathBuf>, name: &str) {
    let json = e.shader_graph_json();
    let d = tria_shader::ShaderGraph::from_json(json).unwrap();
    assert_eq!(d.graph.to_json(d.output, d.displacement).unwrap(), json);
    let compiled = if let Some(displacement) = d.displacement {
        d.graph
            .compile_wgsl_with_displacement(d.output, displacement)
            .unwrap()
    } else {
        d.graph.compile_wgsl(d.output).unwrap()
    };
    assert_eq!(compiled.wgsl, e.shader_wgsl());
    assert!(e.shader_wgsl().contains("@fragment") && e.shader_wgsl().contains("fn fs_main"));
    assert_eq!(compiled.has_vertex_stage, d.displacement.is_some());
    save(out, &format!("{name}.json"), json.as_bytes());
    save(out, &format!("{name}.wgsl"), e.shader_wgsl().as_bytes());
    save(out, &format!("{name}.rgba"), &pixels(e));
    println!("R77_SHADER_NATIVE {name}");
}

#[test]
fn r77_native_shader_graph_ordinals_constants_and_transaction() {
    let out = std::env::var_os("TRIA_R77_SHADER_EDITOR_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let mut e = Exhibit::new(7).unwrap();
    assert_eq!(e.shader_graph_json(), HOLOGRAM);
    let original = e.shader_wgsl().to_owned();
    capture(&mut e, &out, "hologram");
    e.set_shader_preset(4, 0.0).unwrap();
    assert!(
        e.shader_graph_json()
            .contains(r#"{"op":"UniformFloat","slot":0}"#)
    );
    capture(&mut e, &out, "dissolve");
    e.set_shader_preset(6, 0.0).unwrap();
    assert!(e.shader_wgsl().contains("fn vs_main"));
    assert!(e.shader_graph_json().ends_with(r#""displacement":10}"#));
    capture(&mut e, &out, "waves");
    e.set_shader_preset(0, 0.0).unwrap();
    assert_eq!(e.shader_graph_json(), HOLOGRAM);
    assert_eq!(e.shader_wgsl(), original);
    let scalar = HOLOGRAM.replacen(
        r#"{"op":"ConstFloat","value":18}"#,
        r#"{"op":"ConstFloat","value":12}"#,
        1,
    );
    assert_ne!(scalar, HOLOGRAM);
    e.load_shader_graph_json(&scalar, 0.0).unwrap();
    assert_eq!(e.shader_graph_json(), scalar);
    assert_ne!(e.shader_wgsl(), original);
    capture(&mut e, &out, "scalar");
    e.load_shader_graph_json(HOLOGRAM, 0.0).unwrap();
    assert_eq!(e.shader_wgsl(), original);
    let vector = HOLOGRAM.replacen(
        r#"{"op":"ConstVec3","value":[0.96,0.62,0.16]}"#,
        r#"{"op":"ConstVec3","value":[0.25,0.5,0.75]}"#,
        1,
    );
    assert_ne!(vector, HOLOGRAM);
    e.load_shader_graph_json(&vector, 0.0).unwrap();
    assert_eq!(e.shader_graph_json(), vector);
    assert_ne!(e.shader_wgsl(), original);
    capture(&mut e, &out, "vector");
    let stable_wgsl = e.shader_wgsl().to_owned();
    let stable_info = e.shader_info_json();
    let stable_frame = pixels(&mut e);
    save(&out, "rejection-before.rgba", &stable_frame);
    for (kind, before, after) in [
        (
            "id",
            r#"{"op":"WorldPosition"}"#,
            r#"{"op":"WorldPosition","id":0}"#,
        ),
        (
            "values",
            r#"{"op":"ConstVec3","value":[0.25,0.5,0.75]}"#,
            r#"{"op":"ConstVec3","values":[0.25,0.5,0.75]}"#,
        ),
        (
            "short",
            r#"{"op":"ConstVec3","value":[0.25,0.5,0.75]}"#,
            r#"{"op":"ConstVec3","value":[0.25,0.5]}"#,
        ),
        (
            "overflow",
            r#"{"op":"ConstFloat","value":18}"#,
            r#"{"op":"ConstFloat","value":1e999}"#,
        ),
    ] {
        let bad = vector.replacen(before, after, 1);
        assert_ne!(bad, vector);
        assert!(e.load_shader_graph_json(&bad, 0.0).is_err());
        assert_eq!(e.shader_graph_json(), vector);
        assert_eq!(e.shader_wgsl(), stable_wgsl);
        assert_eq!(e.shader_info_json(), stable_info);
        let after = pixels(&mut e);
        assert_eq!(after, stable_frame);
        save(&out, &format!("rejection-after-{kind}.rgba"), &after);
        println!("R77_SHADER_DENIAL {kind}");
    }
    e.load_shader_graph_json(HOLOGRAM, 0.0).unwrap();
    assert_eq!(e.shader_graph_json(), HOLOGRAM);
    assert_eq!(e.shader_wgsl(), original);
    capture(&mut e, &out, "restored");
    let oracle = r#"{"schema":"tria-r77-native-shader-editor-v1","presets":["hologram","dissolve","waves"],"variants":["scalar","vector","restored"],"denied":["id","values","short","overflow"],"viewport":[96,72],"cpuFallbackOnly":true}"#;
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R77_SHADER_CONTROL {oracle}");
}
