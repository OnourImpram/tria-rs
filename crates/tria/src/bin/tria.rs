//! Command-line access to scene documents. Needs no GPU, window or extra packages.
use std::{
    io::Read,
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

SCENE is a JSON file, or - for standard input.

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
            eprintln!("{message}\n\n{HELP}");
            ExitCode::from(2)
        }
        Err(Failure::Scene(message)) => {
            eprintln!("{message}");
            ExitCode::FAILURE
        }
    }
}

fn run(command: &str, args: impl Iterator<Item = String>) -> Result<ExitCode, Failure> {
    let wanted = match command {
        "" | "help" | "--help" | "-h" => {
            println!("{HELP}");
            return Ok(ExitCode::SUCCESS);
        }
        "new" => {
            println!("{STARTER}");
            return Ok(ExitCode::SUCCESS);
        }
        "schema" => {
            println!("{}", SceneDocument::json_schema());
            return Ok(ExitCode::SUCCESS);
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
    let (stage, camera) = load(&options.files[0], width as f32 / height as f32)?;
    if command == "export" {
        let path = &options.files[1];
        let glb = GlbExport::new(&stage)
            .camera(camera)
            .to_bytes()
            .map_err(scene)?;
        std::fs::write(path, &glb).map_err(|e| scene(format!("cannot write {path}: {e}")))?;
        println!("wrote {path} ({} bytes)", glb.len());
        return Ok(ExitCode::SUCCESS);
    }
    let report = inspect(&stage, camera, width, height).map_err(scene)?;
    let picture = match options.files.get(1) {
        Some(path) => Some(draw(&stage, camera, options.size, path)?),
        None => None,
    };
    print(&report, picture.as_ref(), options.json);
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

fn load(path: &str, aspect: f32) -> Result<(Stage, PerspectiveCamera), Failure> {
    let text = if path == "-" {
        let mut text = String::new();
        std::io::stdin().read_to_string(&mut text).map(|_| text)
    } else {
        std::fs::read_to_string(path)
    };
    let text = text.map_err(|e| scene(format!("cannot read {path}: {e}")))?;
    let mut document = SceneDocument::from_json(&text).map_err(scene)?;
    document.camera.aspect = aspect;
    document.into_stage().map_err(scene)
}

struct Picture {
    image: SoftwareFramebuffer,
    path: String,
    time: Duration,
}

fn draw(
    stage: &Stage,
    camera: PerspectiveCamera,
    [width, height]: [u32; 2],
    path: &str,
) -> Result<Picture, Failure> {
    let start = Instant::now();
    let view_projection = camera.view_projection_matrix().map_err(scene)?;
    let frame = stage.frame(view_projection, camera.eye()).map_err(scene)?;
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

fn print(report: &SceneReport, picture: Option<&Picture>, json: bool) {
    if !json {
        print!("{report}");
        if let Some(p) = picture {
            let stats = inspect_image(&p.image);
            println!(
                "wrote {} ({}x{}, {:.1} ms, mean brightness {:.2}, {:.1}% clipped, checksum {:016x})",
                p.path,
                report.width,
                report.height,
                p.time.as_secs_f64() * 1e3,
                stats.mean,
                stats.clipped * 100.0,
                p.image.checksum()
            );
        }
        return;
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
    println!("{out}");
}
