//! Runs the `tria` command the way a script or coding agent does.
use std::{
    io::Write,
    process::{Command, Output, Stdio},
};

fn tria(args: &[&str], input: &str) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_tria"))
        .args(args)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    child
        .stdin
        .take()
        .unwrap()
        .write_all(input.as_bytes())
        .unwrap();
    child.wait_with_output().unwrap()
}

fn text(bytes: &[u8]) -> &str {
    std::str::from_utf8(bytes).unwrap()
}

#[test]
fn the_starter_scene_renders_without_findings_and_repeats_exactly() {
    let starter = tria(&["new"], "");
    let scene = text(&starter.stdout);
    let path = std::env::temp_dir().join(format!("tria-cli-{}.png", std::process::id()));
    let path = path.to_str().unwrap();
    let args = [
        "render", "-", path, "--size", "320x180", "--json", "--strict",
    ];
    let first = tria(&args, scene);
    assert_eq!(first.status.code(), Some(0), "{}", text(&first.stderr));
    let png = std::fs::read(path).unwrap();
    assert_eq!(&png[..8], b"\x89PNG\r\n\x1a\n");
    assert_eq!(first.stdout, tria(&args, scene).stdout);
    assert_eq!(png, std::fs::read(path).unwrap());
    std::fs::remove_file(path).unwrap();
    assert!(text(&first.stdout).contains("\"checksum\":\""));
}

#[test]
fn mistakes_are_named_and_change_the_exit_code() {
    let typo = tria(&["check", "-"], r#"{"nodes":[{"primitve":"box"}]}"#);
    assert_eq!(typo.status.code(), Some(1));
    assert!(text(&typo.stderr).contains("did you mean `primitive`?"));

    let range = r#"{"materials":[{},{"roughness":3}],"nodes":[]}"#;
    let message = tria(&["check", "-"], range).stderr;
    assert!(
        text(&message).contains("materials[1]"),
        "{}",
        text(&message)
    );

    let empty = r#"{"camera":{"eye":[0,0,5],"target":[0,0,9]},"nodes":[{"primitive":"box"}]}"#;
    let report = tria(&["check", "-", "--strict"], empty);
    assert_eq!(report.status.code(), Some(3));
    assert!(text(&report.stdout).contains("nothing_visible"));

    let usage = tria(&["check", "-", "--size", "10"], "");
    assert_eq!(usage.status.code(), Some(2));
    assert!(text(&usage.stderr).contains("960x540"));
}

/// Regenerate with `cargo run -p tria -- schema > docs/scene.schema.json`.
#[test]
fn the_committed_schema_is_current() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../docs/scene.schema.json");
    let Ok(saved) = std::fs::read_to_string(path) else {
        return; // The published crate does not contain the repository docs.
    };
    assert_eq!(saved.trim(), text(&tria(&["schema"], "").stdout).trim());
}

#[test]
fn a_scene_file_becomes_a_glb() {
    let scene = tria(&["new"], "");
    let path = std::env::temp_dir().join(format!("tria-cli-{}.glb", std::process::id()));
    let path = path.to_str().unwrap();
    let output = tria(&["export", "-", path], text(&scene.stdout));
    assert_eq!(output.status.code(), Some(0), "{}", text(&output.stderr));
    assert_eq!(&std::fs::read(path).unwrap()[..4], b"glTF");
    std::fs::remove_file(path).unwrap();
}

#[test]
fn the_scene_in_the_agent_guide_is_valid() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../AGENTS.md");
    let Ok(guide) = std::fs::read_to_string(path) else {
        return; // The published crate does not contain the guide.
    };
    // A checkout on Windows may use CRLF line ends.
    let guide = guide.replace("\r\n", "\n");
    let scene = guide.split("```json\n").nth(1).unwrap();
    let scene = scene.split("```").next().unwrap();
    let output = tria(&["check", "-", "--strict"], scene);
    assert_eq!(output.status.code(), Some(0), "{}", text(&output.stdout));
}

/// A triangle in a separate buffer, with `uri` as the name of that buffer.
#[cfg(feature = "assets")]
fn triangle_gltf(uri: &str) -> String {
    format!(
        r#"{{"asset":{{"version":"2.0"}},"buffers":[{{"uri":"{uri}","byteLength":36}}],
        "bufferViews":[{{"buffer":0,"byteLength":36}}],"accessors":[{{"bufferView":0,
        "componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}}],
        "meshes":[{{"primitives":[{{"attributes":{{"POSITION":0}}}}]}}],
        "nodes":[{{"name":"sail","mesh":0}}],"scenes":[{{"nodes":[0]}}],"scene":0}}"#
    )
}

#[cfg(feature = "assets")]
#[test]
fn a_gltf_model_uses_files_in_its_own_folder_only() {
    let outer = std::env::temp_dir().join(format!("tria-gltf-{}", std::process::id()));
    let folder = outer.join("model");
    std::fs::create_dir_all(folder.join("parts")).unwrap();
    let corners = [0.0_f32, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0];
    let bytes: Vec<u8> = corners.iter().flat_map(|v| v.to_le_bytes()).collect();
    std::fs::write(folder.join("parts/my shape.bin"), &bytes).unwrap();
    std::fs::write(outer.join("secret.bin"), &bytes).unwrap();
    let path = folder.join("sail.gltf");
    let path = path.to_str().unwrap();
    let check = |uri: &str| {
        std::fs::write(path, triangle_gltf(uri)).unwrap();
        tria(&["check", path, "--json"], "")
    };

    let good = check("parts/my%20shape.bin");
    assert_eq!(good.status.code(), Some(0), "{}", text(&good.stderr));
    assert!(text(&good.stdout).contains("\"visible\""));
    let picture = folder.join("sail.png");
    let drawn = tria(&["render", path, picture.to_str().unwrap()], "");
    assert_eq!(drawn.status.code(), Some(0), "{}", text(&drawn.stderr));

    let absolute = outer.join("secret.bin");
    for uri in [
        "../secret.bin",
        "parts/../../secret.bin",
        "%2e%2e/secret.bin",
        "..%2Fsecret.bin",
        "..\\\\secret.bin",
        absolute.to_str().unwrap(),
        "file:///etc/hostname",
        "https://example.com/shape.bin",
        "",
    ] {
        let bad = check(uri);
        assert_eq!(bad.status.code(), Some(1), "{uri}");
        let expected = "inside the folder of the model";
        assert!(
            text(&bad.stderr).contains(expected),
            "{uri}: {}",
            text(&bad.stderr)
        );
    }
    #[cfg(unix)]
    {
        std::os::unix::fs::symlink(&absolute, folder.join("link.bin")).unwrap();
        let bad = check("link.bin");
        assert_eq!(bad.status.code(), Some(1));
        assert!(text(&bad.stderr).contains("inside the folder of the model"));
    }
    let missing = check("gone.bin");
    assert_eq!(missing.status.code(), Some(1));
    assert!(text(&missing.stderr).contains("`gone.bin` cannot be read"));

    std::fs::write(path, triangle_gltf("parts/my%20shape.bin")).unwrap();
    let export = tria(&["export", path, "out.glb"], "");
    assert_eq!(export.status.code(), Some(2));
    std::fs::remove_dir_all(outer).unwrap();
}

#[cfg(feature = "assets")]
#[test]
fn an_exported_scene_can_be_checked_as_a_model() {
    let scene = tria(&["new"], "");
    let path = std::env::temp_dir().join(format!("tria-cli-model-{}.glb", std::process::id()));
    let path = path.to_str().unwrap();
    let output = tria(&["export", "-", path], text(&scene.stdout));
    assert_eq!(output.status.code(), Some(0), "{}", text(&output.stderr));
    let output = tria(&["check", path, "--json"], "");
    assert_eq!(output.status.code(), Some(0), "{}", text(&output.stderr));
    assert!(text(&output.stdout).contains("\"ball\""));
    std::fs::remove_file(path).unwrap();
}
