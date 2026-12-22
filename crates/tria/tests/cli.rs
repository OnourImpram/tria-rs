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

/// Renders a scene from standard input and returns the line with the report.
fn picture(scene: &str) -> String {
    let path = std::env::temp_dir().join(format!("tria-cli-view-{}.png", std::process::id()));
    let args = ["render", "-", path.to_str().unwrap(), "--size", "160x90"];
    let output = tria(&args, scene);
    assert_eq!(output.status.code(), Some(0), "{}", text(&output.stderr));
    let report = text(&output.stdout);
    let checksum = report.find("checksum").unwrap();
    report[checksum..].to_owned()
}

// One test, because `picture` writes to one path.
#[test]
fn background_and_cascades_of_the_file_reach_the_image() {
    let starter = tria(&["new"], "");
    let starter = text(&starter.stdout);
    let first = picture(starter);
    let edited = |from: &str, to: &str| {
        assert_eq!(starter.matches(from).count(), 1);
        picture(&starter.replace(from, to))
    };
    let csm = r#"{"max_distance": 30}"#;
    assert_eq!(
        first,
        edited(csm, r#"{"max_distance": 30, "cascade_count": 4}"#)
    );
    let others = [
        edited(csm, r#"{"max_distance": 30, "cascade_count": 1}"#),
        edited(csm, r#"{"max_distance": 30, "lambda": 0}"#),
        edited(csm, r#"{"max_distance": 3.7}"#),
        edited(csm, "null"),
        edited(r#""csm""#, r#""clear": [1, 1, 1, 1], "csm""#),
    ];
    for (i, other) in others.iter().enumerate() {
        assert!(*other != first && !others[..i].contains(other), "{i}");
    }
}

#[test]
fn nodes_without_names_are_told_apart() {
    let scene = r#"{"camera":{"eye":[0,0,6]},"nodes":[{"primitive":"box"},
        {"primitive":"box","translation":[2,0,0]},{"name":"","primitive":"box","translation":[-2,0,0]}]}"#;
    let report = tria(&["check", "-", "--strict"], scene);
    let report_text = text(&report.stdout);
    assert_eq!(report.status.code(), Some(0), "{report_text}");
    assert!(report_text.contains("node 0") && report_text.contains("node 1"));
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
fn the_scenes_in_the_agent_guide_are_valid() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../AGENTS.md");
    let Ok(guide) = std::fs::read_to_string(path) else {
        return; // The published crate does not contain the guide.
    };
    // A checkout on Windows may use CRLF line ends.
    let guide = guide.replace("\r\n", "\n");
    let folder = std::env::temp_dir().join(format!("tria-guide-{}", std::process::id()));
    std::fs::create_dir_all(folder.join("textures")).unwrap();
    let wood = tria::render::encode_png(1, 1, &[150, 100, 50, 255]).unwrap();
    std::fs::write(folder.join("textures/wood.png"), wood).unwrap();
    let path = folder.join("scene.json");
    let scenes: Vec<&str> = guide.split("```json\n").skip(1).collect();
    assert_eq!(scenes.len(), 4);
    for scene in scenes {
        let scene = scene.split("```").next().unwrap();
        if scene.contains("\"file\"") && cfg!(not(feature = "assets")) {
            continue;
        }
        std::fs::write(&path, scene).unwrap();
        let output = tria(&["check", path.to_str().unwrap(), "--strict"], "");
        let report = [text(&output.stdout), text(&output.stderr)];
        assert_eq!(output.status.code(), Some(0), "{report:?}");
    }
    std::fs::remove_dir_all(folder).unwrap();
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
    // A Windows path has backslashes, which JSON wants doubled.
    let absolute_uri = absolute.to_str().unwrap().replace('\\', "\\\\");
    for uri in [
        "../secret.bin",
        "parts/../../secret.bin",
        "%2e%2e/secret.bin",
        "..%2Fsecret.bin",
        "..\\\\secret.bin",
        &absolute_uri,
        "file:///etc/hostname",
        "https://example.com/shape.bin",
        "",
    ] {
        let bad = check(uri);
        assert_eq!(bad.status.code(), Some(1), "{uri}");
        let expected = "inside the folder of the file that names it";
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
        assert!(text(&bad.stderr).contains("inside the folder of the file that names it"));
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
fn a_scene_uses_images_in_its_own_folder_only() {
    use tria::render::encode_png;
    let outer = std::env::temp_dir().join(format!("tria-scene-{}", std::process::id()));
    let folder = outer.join("scene");
    std::fs::create_dir_all(folder.join("img")).unwrap();
    let green = encode_png(1, 1, &[0, 255, 0, 255]).unwrap();
    std::fs::write(folder.join("img/my%20leaf.png"), &green).unwrap();
    std::fs::write(outer.join("secret.png"), &green).unwrap();
    std::fs::write(folder.join("notes.png"), "no image").unwrap();
    let path = folder.join("wall.json");
    let path = path.to_str().unwrap();
    let render = |file: &str| {
        let scene = format!(
            r#"{{"camera":{{"eye":[0,0,1]}},"nodes":[{{"primitive":"plane","material":0}}],
            "materials":[{{"unlit":true,"base_color_texture":{{"file":"{file}"}}}}]}}"#
        );
        std::fs::write(path, scene).unwrap();
        let picture = folder.join("wall.png");
        let args = [
            "render",
            path,
            picture.to_str().unwrap(),
            "--size",
            "8x8",
            "--strict",
        ];
        (tria(&args, ""), picture)
    };

    // A file name is not a URI, so the percent sign stands for itself.
    let (good, picture) = render("img/my%20leaf.png");
    let picture = std::fs::read(picture).unwrap();
    let picture = tria::assets::decode_image(&picture, Default::default()).unwrap();
    assert_eq!(picture.pixels[4 * 27..4 * 28], [0, 255, 0, 255]);
    assert!(text(&good.stderr).is_empty());

    #[cfg(unix)]
    std::os::unix::fs::symlink(outer.join("secret.png"), folder.join("link.png")).unwrap();
    for (file, message) in [
        ("../secret.png", "`materials[0].base_color_texture.file` is"),
        ("/etc/hostname", "`materials[0].base_color_texture.file` is"),
        #[cfg(unix)]
        ("link.png", "`link.png` is not a file of up to"),
        ("img", "`img` is not a file of up to"),
        ("gone.png", "`gone.png` cannot be read"),
        ("notes.png", "names `notes.png`, which cannot be used"),
    ] {
        let (bad, _) = render(file);
        assert_eq!(bad.status.code(), Some(1), "{file}");
        let error = text(&bad.stderr);
        assert!(error.contains(message), "{file}: {error}");
    }

    // The exported model carries the image.
    render("img/my%20leaf.png");
    let model = folder.join("wall.glb");
    let export = tria(&["export", path, model.to_str().unwrap()], "");
    assert_eq!(export.status.code(), Some(0), "{}", text(&export.stderr));
    let model = tria::Imported::glb(&std::fs::read(model).unwrap()).unwrap();
    assert_eq!(model.stage.textures.len(), 1);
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

/// `tria new | head -1` closes the pipe before everything is written.
#[test]
fn a_reader_that_stops_early_is_no_error() {
    let starter = tria(&["new"], "");
    let folder = std::env::temp_dir().join(format!("tria-cli-pipe-{}", std::process::id()));
    std::fs::create_dir_all(&folder).unwrap();
    let file = |name: &str| folder.join(name).to_str().unwrap().to_owned();
    std::fs::write(file("s.json"), &starter.stdout).unwrap();
    let away = r#"{"camera":{"eye":[0,0,5],"target":[0,0,9]},"nodes":[{"primitive":"box"}]}"#;
    std::fs::write(file("away.json"), away).unwrap();
    let (scene, away) = (file("s.json"), file("away.json"));
    let (png, glb) = (file("o.png"), file("o.glb"));
    for (args, code) in [
        (vec![], 0),
        (vec!["new"], 0),
        (vec!["schema"], 0),
        (vec!["check", &scene, "--size", "64x36"], 0),
        (vec!["check", &scene, "--size", "64x36", "--json"], 0),
        (vec!["check", &away, "--size", "64x36", "--strict"], 3),
        (vec!["render", &scene, &png, "--size", "64x36"], 0),
        (vec!["export", &scene, &glb], 0),
        (vec!["mcp"], 0),
        // Usage errors go to the other stream, which is closed as well.
        (vec!["dance"], 2),
    ] {
        let mut child = Command::new(env!("CARGO_BIN_EXE_tria"))
            .args(&args)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .unwrap();
        drop(child.stdout.take());
        let errors = child.stderr.take().filter(|_| code != 2);
        if args == ["mcp"] {
            let ping = b"{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"ping\"}\n";
            child.stdin.as_mut().unwrap().write_all(ping).unwrap();
        }
        drop(child.stdin.take());
        let errors = errors.map(|e| std::io::read_to_string(e).unwrap());
        assert_eq!(child.wait().unwrap().code(), Some(code), "{args:?}");
        assert_eq!(errors.unwrap_or_default(), "", "{args:?}");
    }
    assert!(std::fs::read(&png).is_ok() && std::fs::read(&glb).is_ok());
    std::fs::remove_dir_all(&folder).unwrap();
}
