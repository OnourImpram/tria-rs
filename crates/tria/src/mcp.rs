//! Model Context Protocol server, so that a coding agent can check and render scenes.
//!
//! [`serve`] speaks JSON-RPC 2.0 with one message per line, as the stdio transport of the
//! protocol asks for. `tria mcp` connects it to standard input and output. Scenes come in and
//! images go out inside the messages. The server opens no file and no connection, and needs
//! no GPU or window.
//!
//! ```
//! let request = r#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{
//!     "name":"check_scene","arguments":{"scene":{"nodes":[{"primitive":"box"}]}}}}"#;
//! let mut replies = Vec::new();
//! tria::mcp::serve(request.replace('\n', " ").as_bytes(), &mut replies).unwrap();
//! let reply = String::from_utf8(replies).unwrap();
//! assert!(reply.starts_with(r#"{"jsonrpc":"2.0","id":1,"result":{"content":"#));
//! assert!(reply.contains("visible"));
//! ```
use std::{
    collections::HashMap,
    fmt::Write as _,
    io::{self, BufRead, Write},
    panic::{AssertUnwindSafe, catch_unwind},
};

use tria_camera::PerspectiveCamera;
use tria_render::{Frame, SoftwareFramebuffer, Stage, encode_png};

use crate::{
    export::GlbExport,
    inspect::{drawing_work, inspect, inspect_image},
    json::{JsonValue, parse, write_json_str},
    serialize::SceneDocument,
};

/// Longest accepted message in bytes. A longer one is skipped and answered with an error.
pub const MAX_MESSAGE_BYTES: usize = 16 * 1024 * 1024;
/// Largest width and height in pixels.
pub const MAX_IMAGE_SIDE: u32 = 2048;
/// Most work that one message may ask for, in pixels: every surface that covers a pixel counts,
/// so a glass pane in front of a wall counts twice. More than one lamp and very many triangles
/// add to it. This is 16 images of the largest size or about 130 of the default size, and takes
/// some 10 seconds on two cores. Nothing can stop a tool once it runs.
pub const MAX_SHADED_PIXELS: u64 = 1 << 26;
/// Largest PNG or GLB file that fits into a reply, in bytes before base64.
pub const MAX_FILE_BYTES: usize = 8 * 1024 * 1024;
/// Most requests in one batch.
const MAX_BATCH: usize = 32;
/// Revisions of the protocol, newest first. They agree on everything used here.
const VERSIONS: [&str; 4] = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];

const PARSE_ERROR: i32 = -32700;
const INVALID_REQUEST: i32 = -32600;
const METHOD_NOT_FOUND: i32 = -32601;
const INVALID_PARAMS: i32 = -32602;
const INTERNAL_ERROR: i32 = -32603;

const INSTRUCTIONS: &str = "\
Builds and renders 3D scenes from JSON on the CPU. Work in this loop: start from \
scene_example, change it, call check_scene, fix what `findings` says, then render_scene. \
scene_schema lists every field with meaning, default and range. Right-handed axes, +Y up, \
angles in radians, linear RGB colors. Faces are drawn from the front only unless the material \
is double_sided. A `plane` stands upright and faces +Z, so turn it by -90 degrees about X for \
a floor.";

const EXAMPLE: &str = r#"{
  "camera": {"eye": [3, 2.4, 5], "target": [0, 0.7, 0], "fov_y": 0.7},
  "clear": [0.02, 0.03, 0.05, 1],
  "sun": {"direction": [0.5, 0.8, 0.4], "color": [3, 2.9, 2.7]},
  "csm": {"max_distance": 30},
  "materials": [
    {"base_color": [0.35, 0.38, 0.42, 1], "roughness": 0.9},
    {"base_color": [0.9, 0.35, 0.12, 1], "metallic": 0.6, "roughness": 0.3},
    {"base_color": [0.1, 0.45, 0.8, 1], "double_sided": true}
  ],
  "meshes": [
    {"positions": [0, 0, 0, 0.7, 0.35, 0, 0, 0.7, 0]}
  ],
  "nodes": [
    {"name": "floor", "primitive": "plane", "material": 0,
     "rotation": [-0.7071068, 0, 0, 0.7071068], "scale": [6, 6, 1]},
    {"name": "ball", "primitive": "sphere", "material": 1, "translation": [-0.6, 0.5, 0]},
    {"name": "pole", "primitive": "cylinder", "material": 0,
     "translation": [0.9, 0.9, 0], "scale": [0.08, 1.8, 0.08]},
    {"name": "flag", "parent": 2, "mesh": 0, "material": 2,
     "translation": [0, 0.1, 0], "scale": [12.5, 0.5555556, 12.5]}
  ]
}"#;

const TOOLS: &str = r#"[
{"name":"scene_schema","title":"Scene schema",
 "description":"JSON Schema of the scene format: every field with its meaning, default and range.",
 "inputSchema":{"type":"object","properties":{},"additionalProperties":false},
 "annotations":{"readOnlyHint":true,"openWorldHint":false}},
{"name":"scene_example","title":"Example scene",
 "description":"A small valid scene to start from, with materials, a sun, built-in shapes, a mesh and a child node.",
 "inputSchema":{"type":"object","properties":{},"additionalProperties":false},
 "annotations":{"readOnlyHint":true,"openWorldHint":false}},
{"name":"check_scene","title":"Check a scene",
 "description":"Reports without a picture what the camera sees: for every node its status, share of the image and rectangle in pixels, and `findings` that name likely mistakes with the values that fix them.",
 "inputSchema":{"type":"object","properties":{
  "scene":{"type":"object","description":"Scene document, see scene_schema. Only `nodes` is required."},
  "width":{"type":"integer","minimum":1,"maximum":2048,"default":960,"description":"Image width in pixels. Width / height is the aspect ratio of the camera."},
  "height":{"type":"integer","minimum":1,"maximum":2048,"default":540,"description":"Image height in pixels."}},
  "required":["scene"],"additionalProperties":false},
 "annotations":{"readOnlyHint":true,"openWorldHint":false}},
{"name":"render_scene","title":"Render a scene",
 "description":"Draws the scene and returns a PNG image, followed by the report of check_scene with the brightness of the image and a checksum.",
 "inputSchema":{"type":"object","properties":{
  "scene":{"type":"object","description":"Scene document, see scene_schema. Only `nodes` is required."},
  "width":{"type":"integer","minimum":1,"maximum":2048,"default":960,"description":"Image width in pixels. Width / height is the aspect ratio of the camera."},
  "height":{"type":"integer","minimum":1,"maximum":2048,"default":540,"description":"Image height in pixels."}},
  "required":["scene"],"additionalProperties":false},
 "annotations":{"readOnlyHint":true,"openWorldHint":false}},
{"name":"export_scene","title":"Export a scene",
 "description":"Converts the scene to a binary glTF file (.glb) for Blender, three.js or a game engine. The file comes back inside the reply as a base64 resource of up to 8 MiB. Nothing is written to disk.",
 "inputSchema":{"type":"object","properties":{
  "scene":{"type":"object","description":"Scene document, see scene_schema. Only `nodes` is required."}},
  "required":["scene"],"additionalProperties":false},
 "annotations":{"readOnlyHint":true,"openWorldHint":false}}
]"#;

/// A JSON-RPC error.
struct Fault(i32, String);

/// Answers messages from `input` on `output` until the input ends.
///
/// Nothing but protocol messages is written, one per line. Fails only when reading or writing
/// does.
pub fn serve(mut input: impl BufRead, mut output: impl Write) -> io::Result<()> {
    loop {
        let reply = match read_message(&mut input)? {
            Message::End => return Ok(()),
            Message::TooLong => Some(error_reply(
                "null",
                &Fault(
                    INVALID_REQUEST,
                    format!("a message may have up to {MAX_MESSAGE_BYTES} bytes"),
                ),
            )),
            Message::Line(line) => answer_line(&line),
        };
        if let Some(mut reply) = reply {
            reply.push('\n');
            output.write_all(reply.as_bytes())?;
            output.flush()?;
        }
    }
}

enum Message {
    Line(Vec<u8>),
    TooLong,
    End,
}

/// Reads up to the next line end and keeps no more than [`MAX_MESSAGE_BYTES`] in memory.
fn read_message(input: &mut impl BufRead) -> io::Result<Message> {
    let mut line = Vec::new();
    let mut length = 0_usize;
    loop {
        let chunk = match input.fill_buf() {
            Ok(chunk) => chunk,
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e),
        };
        if chunk.is_empty() && length == 0 {
            return Ok(Message::End);
        }
        let end = chunk.iter().position(|b| *b == b'\n');
        let part = &chunk[..end.unwrap_or(chunk.len())];
        length = length.saturating_add(part.len());
        if length <= MAX_MESSAGE_BYTES {
            line.extend_from_slice(part);
        } else {
            line = Vec::new();
        }
        let done = end.is_some() || chunk.is_empty();
        let used = part.len() + usize::from(end.is_some());
        input.consume(used);
        if done {
            return Ok(if length > MAX_MESSAGE_BYTES {
                Message::TooLong
            } else {
                Message::Line(line)
            });
        }
    }
}

fn answer_line(line: &[u8]) -> Option<String> {
    if line.trim_ascii().is_empty() {
        return None;
    }
    let mut budget = MAX_SHADED_PIXELS as f64;
    let text = std::str::from_utf8(line).map_err(|e| e.to_string());
    let message = text.and_then(|text| parse(text).map_err(|e| e.to_string()));
    let batch = match message {
        Err(e) => return Some(error_reply("null", &Fault(PARSE_ERROR, e))),
        Ok(JsonValue::Array(batch)) => batch,
        // The parser keeps a list of numbers in another form. None of them is a request.
        Ok(JsonValue::Numbers(numbers)) => numbers.into_iter().map(JsonValue::Number).collect(),
        Ok(single) => return answer(&single, &mut budget),
    };
    if batch.is_empty() || batch.len() > MAX_BATCH {
        let message = format!("a batch holds 1 to {MAX_BATCH} messages");
        return Some(error_reply("null", &Fault(INVALID_REQUEST, message)));
    }
    let replies: Vec<String> = batch
        .iter()
        .filter_map(|message| answer(message, &mut budget))
        .collect();
    (!replies.is_empty()).then(|| format!("[{}]", replies.join(",")))
}

/// Answers one message and takes its work off the `budget`. Notifications and replies to the server get none.
fn answer(message: &JsonValue, budget: &mut f64) -> Option<String> {
    let invalid =
        |id: &str, text: &str| Some(error_reply(id, &Fault(INVALID_REQUEST, text.to_owned())));
    let JsonValue::Object(fields) = message else {
        return invalid("null", "a message is a JSON object");
    };
    let id = match fields.get("id") {
        None => None,
        Some(id) => match id_text(id) {
            Some(id) => Some(id),
            None => return invalid("null", "`id` must be a string or a whole number"),
        },
    };
    let shown = id.as_deref().unwrap_or("null");
    let Some(method) = fields.get("method") else {
        let is_reply = fields.contains_key("result") || fields.contains_key("error");
        return if is_reply {
            None
        } else {
            invalid(shown, "`method` is missing")
        };
    };
    let JsonValue::String(method) = method else {
        return invalid(shown, "`method` must be a string");
    };
    if fields.get("jsonrpc") != Some(&JsonValue::String("2.0".into())) {
        return invalid(shown, "`jsonrpc` must be \"2.0\"");
    }
    // A notification never gets a reply, not even an error.
    let id = id?;
    let empty = HashMap::new();
    let params = match fields.get("params") {
        None => &empty,
        Some(JsonValue::Object(params)) => params,
        Some(_) => {
            let fault = Fault(INVALID_PARAMS, "`params` must be an object".into());
            return Some(error_reply(&id, &fault));
        }
    };
    // Scenes are untrusted input. Should one of them hit a bug, the session goes on.
    let result = catch_unwind(AssertUnwindSafe(|| call(method, params, budget)));
    let result = result.unwrap_or_else(|_| {
        let message = "internal error, please report the request that caused it";
        Err(Fault(INTERNAL_ERROR, message.into()))
    });
    Some(match result {
        Ok(result) => format!("{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{result}}}"),
        Err(fault) => error_reply(&id, &fault),
    })
}

/// The identifier as JSON, if it is one that can be sent back unchanged.
fn id_text(id: &JsonValue) -> Option<String> {
    let mut out = String::new();
    match id {
        JsonValue::String(_) => {}
        // Whole numbers are exact up to 2^53.
        JsonValue::Number(n) if n.fract() == 0.0 && n.abs() < 9_007_199_254_740_992.0 => {}
        _ => return None,
    }
    write_json(&mut out, id);
    Some(out)
}

fn error_reply(id: &str, Fault(code, message): &Fault) -> String {
    let mut out =
        format!("{{\"jsonrpc\":\"2.0\",\"id\":{id},\"error\":{{\"code\":{code},\"message\":");
    write_json_str(&mut out, message);
    out.push_str("}}");
    out
}

type Fields = HashMap<String, JsonValue>;

fn call(method: &str, params: &Fields, budget: &mut f64) -> Result<String, Fault> {
    match method {
        "initialize" => initialize(params),
        "ping" => Ok("{}".into()),
        "tools/list" => Ok(format!("{{\"tools\":{}}}", TOOLS.replace('\n', ""))),
        "tools/call" => call_tool(params, budget),
        _ => Err(Fault(
            METHOD_NOT_FOUND,
            format!("unknown method `{method}`"),
        )),
    }
}

fn initialize(params: &Fields) -> Result<String, Fault> {
    let Some(JsonValue::String(wanted)) = params.get("protocolVersion") else {
        let message = "`protocolVersion` must be a string";
        return Err(Fault(INVALID_PARAMS, message.into()));
    };
    let known = VERSIONS.iter().find(|version| *version == wanted);
    let version = known.unwrap_or(&VERSIONS[0]);
    let mut out = format!(
        "{{\"protocolVersion\":\"{version}\",\"capabilities\":{{\"tools\":{{}}}},\
         \"serverInfo\":{{\"name\":\"tria\",\"version\":\"{}\"}},\"instructions\":",
        env!("CARGO_PKG_VERSION")
    );
    write_json_str(&mut out, INSTRUCTIONS);
    out.push('}');
    Ok(out)
}

fn call_tool(params: &Fields, budget: &mut f64) -> Result<String, Fault> {
    let Some(JsonValue::String(name)) = params.get("name") else {
        return Err(Fault(INVALID_PARAMS, "`name` must be a string".into()));
    };
    let empty = HashMap::new();
    let arguments = match params.get("arguments") {
        None | Some(JsonValue::Null) => &empty,
        Some(JsonValue::Object(arguments)) => arguments,
        Some(_) => {
            let message = "`arguments` must be an object";
            return Err(Fault(INVALID_PARAMS, message.into()));
        }
    };
    let allowed: &[&str] = match name.as_str() {
        "scene_schema" | "scene_example" => &[],
        "check_scene" | "render_scene" => &["scene", "width", "height"],
        "export_scene" => &["scene"],
        _ => return Err(Fault(INVALID_PARAMS, format!("unknown tool `{name}`"))),
    };
    let unknown = arguments
        .keys()
        .filter(|key| !allowed.contains(&key.as_str()));
    let content = match unknown.min() {
        Some(key) => Err(format!(
            "unknown argument `{key}`, `{name}` takes {}",
            if allowed.is_empty() {
                "none".to_owned()
            } else {
                allowed.join(", ")
            }
        )),
        None => run_tool(name, arguments, budget),
    };
    // The model that made the call can act on these errors, so they are results.
    let (content, failed) = match content {
        Ok(content) => (content, false),
        Err(message) => (text_content(&message), true),
    };
    Ok(format!("{{\"content\":[{content}],\"isError\":{failed}}}"))
}

fn run_tool(name: &str, arguments: &Fields, budget: &mut f64) -> Result<String, String> {
    match name {
        "scene_schema" => return Ok(text_content(&SceneDocument::json_schema())),
        "scene_example" => return Ok(text_content(EXAMPLE)),
        _ => {}
    }
    let mut document = scene(arguments)?;
    let show = |e: &dyn std::fmt::Display| e.to_string();
    if name == "export_scene" {
        let (stage, camera) = document.into_stage().map_err(|e| show(&e))?;
        let glb = GlbExport::new(&stage).camera(camera).to_bytes();
        let glb = glb.map_err(|e| show(&e))?;
        let file = file_text(&glb, "the scene has too much geometry")?;
        return Ok(format!(
            "{},{{\"type\":\"resource\",\"resource\":{{\"uri\":\"tria://scene.glb\",\
             \"mimeType\":\"model/gltf-binary\",\"blob\":\"{file}\"}}}}",
            text_content(&format!("scene.glb, {} bytes", glb.len())),
        ));
    }
    let size = [
        side(arguments, "width", 960)?,
        side(arguments, "height", 540)?,
    ];
    document.camera.aspect = size[0] as f32 / size[1] as f32;
    let (stage, camera) = document.into_stage().map_err(|e| show(&e))?;
    let mut frame = view(&stage, camera)?;
    (frame.clear, frame.ambient) = (document.clear, document.ambient);
    // `inspect` looks at the same surfaces, so the limit is for both tools.
    let work = drawing_work(&frame, size);
    if work > *budget {
        let limit = MAX_SHADED_PIXELS as f64;
        let fits = (limit / work).sqrt().min(1.0);
        let [width, height] = size.map(|side| (f64::from(side) * fits).max(1.0) as u32);
        return Err(format!(
            "too much to draw: every surface that covers a pixel and every lamp count, which is \
             about {:.0} million pixels here, and a message may ask for {:.0} million. Use fewer \
             surfaces behind each other, or a smaller image of about {width} x {height}",
            work / 1e6,
            limit / 1e6
        ));
    }
    *budget -= work;
    let report = inspect(&stage, camera, size[0], size[1]).map_err(|e| show(&e))?;
    let mut report = report.to_json();
    if name == "check_scene" {
        return Ok(text_content(&report));
    }
    let image = draw(&frame, size)?;
    let png = encode_png(size[0], size[1], image.rgba8()).ok_or("cannot encode the image")?;
    let file = file_text(&png, "choose a smaller width and height")?;
    let stats = inspect_image(&image);
    report.pop();
    let _ = write!(
        report,
        ",\"image\":{{\"mean\":{},\"range\":[{},{}],\"clipped\":{},\"checksum\":\"{:016x}\"}}}}",
        stats.mean,
        stats.range[0],
        stats.range[1],
        stats.clipped,
        image.checksum()
    );
    Ok(format!(
        "{{\"type\":\"image\",\"data\":\"{file}\",\"mimeType\":\"image/png\"}},{}",
        text_content(&report)
    ))
}

fn view(stage: &Stage, camera: PerspectiveCamera) -> Result<Frame, String> {
    let view_projection = camera.view_projection_matrix().map_err(|e| e.to_string())?;
    stage
        .frame(view_projection, camera.eye())
        .map_err(|e| e.to_string())
}

fn draw(frame: &Frame, [width, height]: [u32; 2]) -> Result<SoftwareFramebuffer, String> {
    let mut image = SoftwareFramebuffer::new(width, height).ok_or("the image is too large")?;
    image.render(frame).map_err(|e| e.to_string())?;
    Ok(image)
}

fn scene(arguments: &Fields) -> Result<SceneDocument, String> {
    let text = match arguments.get("scene") {
        Some(scene @ JsonValue::Object(_)) => {
            let mut text = String::new();
            write_json(&mut text, scene);
            text
        }
        // Models sometimes send an object as text.
        Some(JsonValue::String(text)) => text.clone(),
        Some(_) => return Err("`scene` must be an object".into()),
        None => return Err("`scene` is missing".into()),
    };
    SceneDocument::from_json(&text).map_err(|e| e.to_string())
}

fn side(arguments: &Fields, name: &str, default: u32) -> Result<u32, String> {
    match arguments.get(name) {
        None => Ok(default),
        Some(JsonValue::Number(n))
            if n.fract() == 0.0 && (1.0..=f64::from(MAX_IMAGE_SIDE)).contains(n) =>
        {
            Ok(*n as u32)
        }
        Some(_) => Err(format!(
            "`{name}` must be a whole number from 1 to {MAX_IMAGE_SIDE}"
        )),
    }
}

fn text_content(text: &str) -> String {
    let mut out = "{\"type\":\"text\",\"text\":".to_owned();
    write_json_str(&mut out, text);
    out.push('}');
    out
}

fn file_text(bytes: &[u8], advice: &str) -> Result<String, String> {
    if bytes.len() > MAX_FILE_BYTES {
        return Err(format!(
            "the file has {} bytes and a reply holds up to {MAX_FILE_BYTES}: {advice}",
            bytes.len()
        ));
    }
    Ok(base64(bytes))
}

fn base64(bytes: &[u8]) -> String {
    const DIGITS: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(bytes.len().div_ceil(3) * 4);
    for chunk in bytes.chunks(3) {
        let at = |i: usize| chunk.get(i).map_or(0, |b| u32::from(*b));
        let bits = at(0) << 16 | at(1) << 8 | at(2);
        for i in 0..4 {
            if i <= chunk.len() {
                out.push(char::from(DIGITS[(bits >> (18 - 6 * i) & 63) as usize]));
            } else {
                out.push('=');
            }
        }
    }
    out
}

/// Writes a parsed value back as JSON. The parser limits the depth.
fn write_json(out: &mut String, value: &JsonValue) {
    let list = |out: &mut String, count: usize, item: &mut dyn FnMut(&mut String, usize)| {
        out.push('[');
        for i in 0..count {
            if i > 0 {
                out.push(',');
            }
            item(out, i);
        }
        out.push(']');
    };
    match value {
        JsonValue::Null => out.push_str("null"),
        JsonValue::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
        JsonValue::Number(n) => {
            let _ = write!(out, "{n}");
        }
        JsonValue::String(s) => write_json_str(out, s),
        JsonValue::Numbers(n) => list(out, n.len(), &mut |out, i| {
            let _ = write!(out, "{}", n[i]);
        }),
        JsonValue::Array(a) => list(out, a.len(), &mut |out, i| write_json(out, &a[i])),
        JsonValue::Object(map) => {
            out.push('{');
            for (i, (key, value)) in map.iter().enumerate() {
                if i > 0 {
                    out.push(',');
                }
                write_json_str(out, key);
                out.push(':');
                write_json(out, value);
            }
            out.push('}');
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn talk(input: &[u8]) -> Vec<JsonValue> {
        let mut out = Vec::new();
        serve(input, &mut out).unwrap();
        let text = String::from_utf8(out).unwrap();
        text.lines().map(|line| parse(line).unwrap()).collect()
    }

    fn get<'a>(value: &'a JsonValue, path: &str) -> &'a JsonValue {
        path.split('.').fold(value, |value, key| match value {
            JsonValue::Object(map) => &map[key],
            JsonValue::Array(list) => &list[key.parse::<usize>().unwrap()],
            _ => panic!("{key} of {value:?}"),
        })
    }

    #[test]
    fn base64_matches_the_vectors_of_rfc_4648() {
        for (plain, coded) in [
            ("", ""),
            ("f", "Zg=="),
            ("fo", "Zm8="),
            ("foo", "Zm9v"),
            ("foob", "Zm9vYg=="),
            ("fooba", "Zm9vYmE="),
            ("foobar", "Zm9vYmFy"),
        ] {
            assert_eq!(base64(plain.as_bytes()), coded);
        }
        assert_eq!(base64(&[0xFB, 0xFF, 0xBF]), "+/+/");
    }

    #[test]
    fn the_example_has_no_findings_and_the_tool_list_is_valid() {
        let (stage, camera) = SceneDocument::from_json(EXAMPLE)
            .unwrap()
            .into_stage()
            .unwrap();
        let report = inspect(&stage, camera, 960, 540).unwrap();
        assert!(report.findings.is_empty(), "{report}");
        let JsonValue::Array(tools) = parse(TOOLS).unwrap() else {
            panic!("a list of tools");
        };
        for tool in &tools {
            let JsonValue::Object(properties) = get(tool, "inputSchema.properties") else {
                panic!("properties");
            };
            // The numbers in the text have to follow the constants.
            if let Some(width) = properties.get("width") {
                let most = f64::from(MAX_IMAGE_SIDE);
                assert_eq!(get(width, "maximum"), &JsonValue::Number(most));
            }
        }
        assert!(TOOLS.contains(&format!("{} MiB", MAX_FILE_BYTES >> 20)));
    }

    #[test]
    fn long_messages_are_skipped_without_keeping_them() {
        /// Endless text in small pieces.
        struct Long(usize);
        impl io::Read for Long {
            fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
                let count = buffer.len().min(self.0);
                buffer[..count].fill(b' ');
                self.0 -= count;
                Ok(count)
            }
        }
        use io::Read as _;
        let ping = &b"\n{\"jsonrpc\":\"2.0\",\"id\":7,\"method\":\"ping\"}"[..];
        let input = io::BufReader::new(Long(MAX_MESSAGE_BYTES + 1).chain(ping));
        let mut out = Vec::new();
        serve(input, &mut out).unwrap();
        let out = String::from_utf8(out).unwrap();
        let lines: Vec<&str> = out.lines().collect();
        assert_eq!(lines.len(), 2, "{out}");
        assert!(lines[0].contains("\"id\":null,\"error\":{\"code\":-32600"));
        assert_eq!(lines[1], r#"{"jsonrpc":"2.0","id":7,"result":{}}"#);
        // One byte less is read, and white space alone is no message.
        let mut out = Vec::new();
        let input = io::BufReader::new(Long(MAX_MESSAGE_BYTES).chain(ping));
        serve(input, &mut out).unwrap();
        assert_eq!(out.iter().filter(|b| **b == b'\n').count(), 1);
    }

    #[test]
    fn broken_messages_get_the_right_code() {
        let code = |text: &str| match talk(text.as_bytes()).as_slice() {
            [] => 0,
            [reply] => match get(reply, "error.code") {
                JsonValue::Number(code) => *code as i32,
                other => panic!("{other:?}"),
            },
            more => panic!("{more:?}"),
        };
        let deep = "[".repeat(100_000);
        for (text, expected) in [
            ("{", PARSE_ERROR),
            ("nonsense", PARSE_ERROR),
            (deep.as_str(), PARSE_ERROR),
            ("1", INVALID_REQUEST),
            ("[]", INVALID_REQUEST),
            ("{}", INVALID_REQUEST),
            (
                r#"{"jsonrpc":"2.0","id":null,"method":"ping"}"#,
                INVALID_REQUEST,
            ),
            (
                r#"{"jsonrpc":"2.0","id":1.5,"method":"ping"}"#,
                INVALID_REQUEST,
            ),
            (r#"{"jsonrpc":"2.0","id":1,"method":3}"#, INVALID_REQUEST),
            (
                r#"{"jsonrpc":"1.0","id":1,"method":"ping"}"#,
                INVALID_REQUEST,
            ),
            (
                r#"{"jsonrpc":"2.0","id":1,"method":"resources/list"}"#,
                METHOD_NOT_FOUND,
            ),
            (
                r#"{"jsonrpc":"2.0","id":1,"method":"ping","params":[1]}"#,
                INVALID_PARAMS,
            ),
            (
                r#"{"jsonrpc":"2.0","id":1,"method":"initialize"}"#,
                INVALID_PARAMS,
            ),
            (
                r#"{"jsonrpc":"2.0","id":1,"method":"tools/call"}"#,
                INVALID_PARAMS,
            ),
            (
                r#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"rm"}}"#,
                INVALID_PARAMS,
            ),
            // No reply: a notification, even an unknown one, and a reply to the server.
            (
                r#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#,
                0,
            ),
            (r#"{"jsonrpc":"2.0","method":"tools/call","params":{}}"#, 0),
            (r#"{"jsonrpc":"2.0","id":4,"result":{}}"#, 0),
            ("", 0),
            ("\r\n  \n", 0),
        ] {
            assert_eq!(code(text), expected, "{:.100}", text);
        }
        assert_eq!(talk(b"\xFF\xFE\n").len(), 1);
    }

    #[test]
    fn batches_answer_only_requests() {
        let replies = talk(
            br#"[{"jsonrpc":"2.0","id":"a","method":"ping"},
                 {"jsonrpc":"2.0","method":"notifications/cancelled"},7]"#
                .map(|b| if b == b'\n' { b' ' } else { b })
                .as_slice(),
        );
        assert_eq!(replies.len(), 1);
        assert_eq!(get(&replies[0], "0.id"), &JsonValue::String("a".into()));
        assert_eq!(
            get(&replies[0], "1.error.code"),
            &JsonValue::Number(-32600.0)
        );
        assert_eq!(talk(b"[1,2]").len(), 1);
        let many = format!("[{}7]", "7,".repeat(MAX_BATCH));
        assert_eq!(get(&talk(many.as_bytes())[0], "id"), &JsonValue::Null);
        let quiet = br#"[{"jsonrpc":"2.0","method":"notifications/initialized"}]"#;
        assert!(talk(quiet).is_empty());
    }
}
