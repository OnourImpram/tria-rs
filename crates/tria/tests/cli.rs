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
