//! Command-line access to scene documents. Needs no GPU, window or extra packages.
#[cfg(feature = "assets")]
use std::path::Component;
use std::{
    io::{Read, Write},
    path::Path,
    process::ExitCode,
    time::{Duration, Instant},
};

use tria::{
    camera::PerspectiveCamera,
    export::GlbExport,
    inspect::{SceneReport, inspect, inspect_image},
    prelude::{SoftwareFramebuffer, Stage},
    serialize::SceneDocument,
};

const HELP: &str = "\
Render and check Tria.rs scene documents.

Usage:
  tria new                          print a small scene to start from
  tria schema                       print the JSON Schema of the scene format
  tria check SCENE [options]        report what the camera sees, and likely mistakes
  tria render SCENE OUT.png [options]
                                    draw the scene on the CPU and report as `check` does
  tria export SCENE OUT.glb         save the scene for Blender, three.js or a game engine
  tria mcp                          serve these tools to an AI agent over standard input
                                    and output (Model Context Protocol)

SCENE is a JSON file, or - for standard input. `check` and `render` also open a .glb or
.gltf model and look at all of it. A scene and a .gltf can use only files inside their own
folder, and a scene from standard input those in the current folder.

Options:
  --size WIDTHxHEIGHT               image size, default 960x540, also sets the aspect ratio
  --json                            print one JSON object instead of text
  --strict                          exit with 3 when there are findings

Exit codes: 0 fine, 1 the scene is invalid or a file failed, 2 wrong usage, 3 findings
with --strict.";

const STARTER: &str = r#"{
  "camera": {"eye": [2, 1.6, 3.4], "target": [0, 0.4, 0]},
  "sun": {"direction": [0.5, 0.8, 0.4], "color": [3, 2.9, 2.7]},
  "csm": {"max_distance": 30},
  "materials": [
    {"base_color": [0.35, 0.38, 0.42, 1], "roughness": 0.9},
    {"base_color": [0.9, 0.35, 0.12, 1], "metallic": 0.6, "roughness": 0.3}
  ],
  "nodes": [
    {"name": "floor", "primitive": "plane", "material": 0,
     "rotation": [-0.7071068, 0, 0, 0.7071068], "scale": [4, 4, 1]},
    {"name": "ball", "primitive": "sphere", "material": 1, "translation": [0, 0.5, 0]}
  ]
}"#;

enum Failure {
    Usage(String),
    Scene(String),
}

struct Options {
    files: Vec<String>,
    size: [u32; 2],
    json: bool,
    strict: bool,
}

fn main() -> ExitCode {
    let mut args = std::env::args().skip(1);
    let command = args.next().unwrap_or_default();
    match run(&command, args) {
        Ok(code) => code,
        Err(Failure::Usage(message)) => {
            note(&format!("{message}\n\n{HELP}"));
            ExitCode::from(2)
        }
        Err(Failure::Scene(message)) => {
            note(&message);
            ExitCode::FAILURE
        }
    }
}

/// Writes text to standard output and ends the last line. A reader that has seen enough, as in `tria new | head -1`,
/// is no error: the rest of the text has no use and the exit code stays the one of the work.
fn say(text: &str) -> Result<(), Failure> {
    let mut out = std::io::stdout().lock();
    let end = if text.is_empty() || text.ends_with('\n') {
        ""
    } else {
        "\n"
    };
    quiet(write!(out, "{text}{end}").and_then(|()| out.flush()))
}

fn quiet(written: std::io::Result<()>) -> Result<(), Failure> {
    match written {
        Err(e) if e.kind() != std::io::ErrorKind::BrokenPipe => {
            Err(scene(format!("cannot write the output: {e}")))
        }
        _ => Ok(()),
    }
}

/// Writes a line to standard error, which may be closed as well.
fn note(text: &str) {
    let _ = writeln!(std::io::stderr(), "{text}");
}

fn run(command: &str, args: impl Iterator<Item = String>) -> Result<ExitCode, Failure> {
    let wanted = match command {
        "" | "help" | "--help" | "-h" => {
            say(HELP)?;
            return Ok(ExitCode::SUCCESS);
        }
        "new" => {
            say(STARTER)?;
            return Ok(ExitCode::SUCCESS);
        }
        "schema" => {
            say(&SceneDocument::json_schema())?;
            return Ok(ExitCode::SUCCESS);
        }
        "mcp" => {
            let served = tria::mcp::serve(std::io::stdin().lock(), std::io::stdout().lock());
            return quiet(served).map(|()| ExitCode::SUCCESS);
        }
        "check" => 1,
        "export" => 2,
        "render" => 2,
        other => return Err(Failure::Usage(format!("unknown command `{other}`"))),
    };
    let options = parse(args)?;
    if options.files.len() != wanted {
        let files = if wanted == 1 {
            "SCENE"
        } else {
            "SCENE and an output file"
        };
        return Err(Failure::Usage(format!("`tria {command}` needs {files}")));
    }
    let [width, height] = options.size;
    let (source, aspect) = (&options.files[0], width as f32 / height as f32);
    let opened = match model_kind(source) {
        // Skins and clips would get lost on the way.
        Some(_) if command == "export" => {
            let hint = format!("`tria export` needs a scene document, and {source} is a model");
            return Err(Failure::Usage(hint));
        }
        Some(json) => load_model(source, json, aspect)?,
        None => load(source, aspect)?,
    };
    let Opened { stage, camera, .. } = &opened;
    if command == "export" {
        let path = &options.files[1];
        let glb = GlbExport::new(stage)
            .camera(*camera)
            .to_bytes()
            .map_err(scene)?;
        std::fs::write(path, &glb).map_err(|e| scene(format!("cannot write {path}: {e}")))?;
        say(&format!("wrote {path} ({} bytes)", glb.len()))?;
        return Ok(ExitCode::SUCCESS);
    }
    let report = inspect(stage, *camera, width, height).map_err(scene)?;
    let picture = match options.files.get(1) {
        Some(path) => Some(draw(&opened, options.size, path)?),
        None => None,
    };
    say(&describe(&report, picture.as_ref(), options.json))?;
    if options.strict && !report.findings.is_empty() {
        return Ok(ExitCode::from(3));
    }
    Ok(ExitCode::SUCCESS)
}

fn parse(mut args: impl Iterator<Item = String>) -> Result<Options, Failure> {
    let mut out = Options {
        files: Vec::new(),
        size: [960, 540],
        json: false,
        strict: false,
    };
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--json" => out.json = true,
            "--strict" => out.strict = true,
            "--size" => {
                let text = args.next().unwrap_or_default();
                let size = text
                    .split_once('x')
                    .and_then(|(w, h)| Some([w.parse().ok()?, h.parse().ok()?]))
                    .filter(|size| !size.contains(&0));
                out.size = size.ok_or_else(|| {
                    Failure::Usage(format!("--size is `{text}`, expected a form like 960x540"))
                })?;
            }
            flag if flag.starts_with("--") => {
                return Err(Failure::Usage(format!("unknown option `{flag}`")));
            }
            _ => out.files.push(arg),
        }
    }
    Ok(out)
}

fn scene(error: impl std::fmt::Display) -> Failure {
    Failure::Scene(error.to_string())
}

struct Opened {
    stage: Stage,
    camera: PerspectiveCamera,
    /// Background and even light of a scene document.
    surroundings: Option<([f32; 4], [f32; 3])>,
}

fn load(path: &str, aspect: f32) -> Result<Opened, Failure> {
    let text = if path == "-" {
        let mut text = String::new();
        std::io::stdin().read_to_string(&mut text).map(|_| text)
    } else {
        std::fs::read_to_string(path)
    };
    let text = text.map_err(|e| scene(format!("cannot read {path}: {e}")))?;
    let mut document = SceneDocument::from_json(&text).map_err(scene)?;
    document.camera.aspect = aspect;
    #[cfg(not(feature = "assets"))]
    let built = document.into_stage().map_err(scene);
    #[cfg(feature = "assets")]
    let built = {
        let folder = match path {
            "-" => Path::new(""),
            path => Path::new(path).parent().unwrap_or(Path::new("")),
        };
        let mut refused = None;
        let built = document.into_stage_with(|file| {
            let bytes = sidecar(folder, file);
            bytes
                .map_err(|why| refused = Some(format!("`{file}` {why}")))
                .ok()
        });
        built.map_err(|e| {
            let why = refused.unwrap_or_else(|| e.to_string());
            scene(format!("cannot open {path}: {why}"))
        })
    };
    let (stage, camera) = built?;
    Ok(Opened {
        stage,
        camera,
        surroundings: Some((document.clear, document.ambient)),
    })
}

/// True for JSON glTF, false for GLB, and nothing for a scene document.
fn model_kind(path: &str) -> Option<bool> {
    let kind = Path::new(path).extension()?.to_str()?.to_ascii_lowercase();
    match kind.as_str() {
        "gltf" => Some(true),
        "glb" => Some(false),
        _ => None,
    }
}

/// Opens a model with a camera that sees all of it.
#[cfg(feature = "assets")]
fn load_model(path: &str, json: bool, aspect: f32) -> Result<Opened, Failure> {
    use tria::{
        Imported,
        geometry::Aabb,
        math::{Mat4, Vec3},
    };
    let bytes = std::fs::read(path).map_err(|e| scene(format!("cannot read {path}: {e}")))?;
    let mut refused = None;
    let model = if json {
        let text =
            String::from_utf8(bytes).map_err(|e| scene(format!("cannot read {path}: {e}")))?;
        let folder = Path::new(path).parent().unwrap_or(Path::new(""));
        Imported::gltf(&text, |uri| {
            let name = unescape(uri).ok_or_else(|| "is not a valid path".to_owned());
            let file = name.and_then(|name| sidecar(folder, &name));
            file.map_err(|why| refused.get_or_insert(format!("`{uri}` {why}")).clone())
                .ok()
        })
    } else {
        Imported::glb(&bytes)
    };
    let model = model.map_err(|e| {
        scene(format!(
            "cannot open {path}: {}",
            refused.unwrap_or(e.to_string())
        ))
    })?;
    for warning in &model.warnings {
        note(&format!("warning: {warning}"));
    }
    let stage = model.stage;
    let frame = stage
        .extract(Mat4::IDENTITY, Vec3::Z, false)
        .map_err(scene)?;
    let boxes = frame
        .draws
        .iter()
        .filter_map(|d| d.mesh.bounds()?.transformed(d.model));
    let bounds = boxes
        .reduce(Aabb::union)
        .ok_or_else(|| scene(format!("{path} has nothing to show")))?;
    let (center, radius) = (bounds.center(), bounds.half_extents().length().max(1e-3));
    let half = 0.4_f32;
    let distance = radius / half.min((half.tan() * aspect).atan()).sin();
    let away = Vec3::new(0.35, 0.25, 0.9)
        .try_normalize()
        .unwrap_or(Vec3::Z);
    let camera = PerspectiveCamera::new(
        center + away * distance * 1.05,
        center,
        Vec3::Y,
        2.0 * half,
        aspect,
        radius * 0.02,
        distance + radius * 2.0,
    );
    Ok(Opened {
        stage,
        camera: camera.map_err(scene)?,
        surroundings: None,
    })
}

#[cfg(not(feature = "assets"))]
fn load_model(path: &str, _: bool, _: f32) -> Result<Opened, Failure> {
    Err(scene(format!(
        "cannot open {path}: this build has no `assets` feature"
    )))
}

/// Reads a file that a scene or model refers to. The name may come from a stranger, so only a
/// relative path to a file inside `folder` is followed, links included.
#[cfg(feature = "assets")]
fn sidecar(folder: &Path, name: &str) -> Result<Vec<u8>, String> {
    let limit = tria::assets::Limits::default().max_buffer_bytes as u64;
    let mut parts = Path::new(name).components();
    // A colon starts a URL scheme or a Windows drive.
    let inside = !name.contains([':', '\\'])
        && parts.all(|part| matches!(part, Component::Normal(_) | Component::CurDir));
    if !inside {
        return Err("is not a relative path inside the folder of the file that names it".into());
    }
    let folder = if folder.as_os_str().is_empty() {
        Path::new(".")
    } else {
        folder
    };
    let read = || {
        let file = folder.join(name).canonicalize()?;
        let inside = file.starts_with(folder.canonicalize()?);
        let about = file.metadata()?;
        if !inside || !about.is_file() || about.len() > limit {
            return Ok(None);
        }
        std::fs::read(file).map(Some)
    };
    let bytes: std::io::Result<Option<Vec<u8>>> = read();
    bytes
        .map_err(|e| format!("cannot be read: {e}"))?
        .ok_or_else(|| {
            format!(
                "is not a file of up to {limit} bytes inside the folder of the file that names it"
            )
        })
}

/// Resolves `%20` and the like.
#[cfg(feature = "assets")]
fn unescape(uri: &str) -> Option<String> {
    let mut parts = uri.split('%');
    let mut out = parts.next()?.as_bytes().to_vec();
    for part in parts {
        let digits = part
            .get(..2)
            .filter(|d| d.bytes().all(|b| b.is_ascii_hexdigit()))?;
        out.push(u8::from_str_radix(digits, 16).ok()?);
        out.extend(&part.as_bytes()[2..]);
    }
    String::from_utf8(out).ok()
}

struct Picture {
    image: SoftwareFramebuffer,
    path: String,
    time: Duration,
}

fn draw(opened: &Opened, [width, height]: [u32; 2], path: &str) -> Result<Picture, Failure> {
    let start = Instant::now();
    let camera = opened.camera;
    let view = camera.view_matrix().map_err(scene)?;
    let projection = camera.projection_matrix().map_err(scene)?;
    // Shadow cascades need the two matrices one by one.
    let mut frame = opened
        .stage
        .extract_with_camera(view, projection, camera.eye(), true)
        .map_err(scene)?;
    (frame.clear, frame.ambient) = opened.surroundings.unwrap_or((frame.clear, frame.ambient));
    let mut image = SoftwareFramebuffer::new(width, height)
        .ok_or_else(|| scene(format!("{width}x{height} is too large for an image")))?;
    image.render(&frame).map_err(scene)?;
    let time = start.elapsed();
    image
        .write_png(path)
        .map_err(|e| scene(format!("cannot write {path}: {e}")))?;
    Ok(Picture {
        image,
        path: path.to_owned(),
        time,
    })
}

fn describe(report: &SceneReport, picture: Option<&Picture>, json: bool) -> String {
    if !json {
        let mut out = report.to_string();
        if let Some(p) = picture {
            let stats = inspect_image(&p.image);
            out.push_str(&format!(
                "wrote {} ({}x{}, {:.1} ms, mean brightness {:.2}, {:.1}% clipped, checksum {:016x})",
                p.path,
                report.width,
                report.height,
                p.time.as_secs_f64() * 1e3,
                stats.mean,
                stats.clipped * 100.0,
                p.image.checksum()
            ));
        }
        return out;
    }
    let mut out = report.to_json();
    if let Some(p) = picture {
        let stats = inspect_image(&p.image);
        out.pop();
        out.push_str(&format!(
            ",\"image\":{{\"mean\":{},\"range\":[{},{}],\"clipped\":{},\"checksum\":\"{:016x}\"}}}}",
            stats.mean,
            stats.range[0],
            stats.range[1],
            stats.clipped,
            p.image.checksum()
        ));
    }
    out
}
