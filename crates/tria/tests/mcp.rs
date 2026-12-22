//! Talks to `tria mcp` over pipes the way an MCP client does.
use std::{
    io::{BufRead, BufReader, Write},
    process::{Child, ChildStdin, ChildStdout, Command, Stdio},
};

struct Session {
    child: Child,
    input: Option<ChildStdin>,
    output: BufReader<ChildStdout>,
}

impl Session {
    fn start() -> Self {
        let mut child = Command::new(env!("CARGO_BIN_EXE_tria"))
            .arg("mcp")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .unwrap();
        Self {
            input: child.stdin.take(),
            output: BufReader::new(child.stdout.take().unwrap()),
            child,
        }
    }

    fn send(&mut self, line: &str) {
        let input = self.input.as_mut().unwrap();
        input.write_all(line.as_bytes()).unwrap();
        input.write_all(b"\n").unwrap();
        input.flush().unwrap();
    }

    /// Sends a request and returns the next line, which has to be its answer.
    fn ask(&mut self, id: u32, method: &str, params: &str) -> String {
        self.send(&format!(
            r#"{{"jsonrpc":"2.0","id":{id},"method":"{method}","params":{params}}}"#
        ));
        let mut line = String::new();
        self.output.read_line(&mut line).unwrap();
        let start = format!(r#"{{"jsonrpc":"2.0","id":{id},"#);
        assert!(line.starts_with(&start), "{line:.300}");
        assert!(line.ends_with("}\n"), "{line:.300}");
        line
    }

    fn tool(&mut self, id: u32, name: &str, arguments: &str) -> String {
        let params = format!(r#"{{"name":"{name}","arguments":{arguments}}}"#);
        self.ask(id, "tools/call", &params)
    }

    /// Closes the input. The server has to end by itself, with nothing more to say.
    fn finish(mut self) {
        drop(self.input.take());
        let mut rest = String::new();
        std::io::Read::read_to_string(&mut self.output, &mut rest).unwrap();
        assert_eq!(rest, "");
        let result = self.child.wait_with_output().unwrap();
        assert_eq!(result.status.code(), Some(0));
        assert_eq!(result.stderr, b"");
    }
}

/// The string after `key`, without its JSON escapes.
fn string_after(line: &str, key: &str) -> String {
    let rest = &line[line
        .find(key)
        .unwrap_or_else(|| panic!("{key} in {line:.300}"))
        + key.len()..];
    let mut out = String::new();
    let mut chars = rest.chars();
    while let Some(c) = chars.next() {
        match c {
            '"' => return out,
            '\\' => match chars.next().unwrap() {
                'n' => out.push('\n'),
                other => out.push(other),
            },
            _ => out.push(c),
        }
    }
    panic!("no end of string after {key}");
}

fn decode(text: &str) -> Vec<u8> {
    let digits = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = Vec::new();
    let (mut bits, mut count) = (0_u32, 0);
    for c in text.trim_end_matches('=').bytes() {
        let digit = digits.iter().position(|d| *d == c).unwrap();
        bits = bits << 6 | digit as u32;
        count += 6;
        if count >= 8 {
            count -= 8;
            out.push((bits >> count) as u8);
        }
    }
    out
}

#[test]
fn a_whole_session_from_the_handshake_to_the_picture() {
    let mut session = Session::start();
    let hello = session.ask(
        0,
        "initialize",
        r#"{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"test","version":"1"}}"#,
    );
    assert!(hello.contains(r#""protocolVersion":"2025-06-18""#));
    assert!(hello.contains(r#""capabilities":{"tools":{}}"#));
    assert!(hello.contains(r#""serverInfo":{"name":"tria","version":"#));
    // Notifications get no reply, so the next line belongs to the next request.
    session.send(r#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#);
    session.send(r#"{"jsonrpc":"2.0","method":"notifications/unheard_of","params":{"a":1}}"#);
    assert!(session.ask(1, "ping", "{}").contains(r#""result":{}"#));

    let tools = session.ask(2, "tools/list", "{}");
    for name in [
        "scene_schema",
        "scene_example",
        "check_scene",
        "render_scene",
        "export_scene",
    ] {
        assert!(tools.contains(&format!(r#""name":"{name}""#)), "{name}");
    }
    let schema = session.tool(3, "scene_schema", "{}");
    assert!(string_after(&schema, r#""text":""#).contains("\"nodes\""));

    // An agent starts from the example and gets a picture of it.
    let example = string_after(&session.tool(4, "scene_example", "{}"), r#""text":""#);
    let example = example.replace('\n', " ");
    let check = session.tool(5, "check_scene", &format!(r#"{{"scene":{example}}}"#));
    assert!(check.contains(r#"\"findings\":[]"#), "{check}");
    assert!(check.contains(r#""isError":false"#));
    let wanted = format!(r#"{{"scene":{example},"width":160,"height":90}}"#);
    let picture = session.tool(6, "render_scene", &wanted);
    assert!(picture.contains(r#""content":[{"type":"image","data":""#));
    assert!(picture.contains(r#""mimeType":"image/png""#));
    assert!(picture.contains(r#"\"checksum\":\""#));
    let png = decode(&string_after(&picture, r#""data":""#));
    assert_eq!(&png[..8], b"\x89PNG\r\n\x1a\n");
    assert_eq!(png[16..24], [0, 0, 0, 160, 0, 0, 0, 90]);
    assert_eq!(&png[png.len() - 8..png.len() - 4], b"IEND");

    let export = session.tool(7, "export_scene", &format!(r#"{{"scene":{example}}}"#));
    assert!(export.contains(r#""mimeType":"model/gltf-binary""#));
    let glb = decode(&string_after(&export, r#""blob":""#));
    assert_eq!(&glb[..4], b"glTF");
    assert_eq!(glb[8..12], (glb.len() as u32).to_le_bytes());
    session.finish();
}

#[test]
fn an_unknown_protocol_version_is_answered_with_the_newest() {
    let mut session = Session::start();
    let hello = |version: &str| format!(r#"{{"protocolVersion":"{version}"}}"#);
    let old = session.ask(1, "initialize", &hello("2024-11-05"));
    assert!(old.contains(r#""protocolVersion":"2024-11-05""#));
    let future = session.ask(2, "initialize", &hello("2999-01-01"));
    assert!(future.contains(r#""protocolVersion":"2025-11-25""#));
    session.finish();
}

#[test]
fn mistakes_are_explained_and_the_session_goes_on() {
    let mut session = Session::start();
    for (tool, arguments, expected) in [
        ("check_scene", "{}", "`scene` is missing"),
        ("check_scene", r#"{"scene":3}"#, "`scene` must be an object"),
        (
            "check_scene",
            r#"{"scene":{"nodes":[{"primitve":"box"}]}}"#,
            "did you mean `primitive`?",
        ),
        (
            "render_scene",
            r#"{"scene":{"nodes":[]},"width":4000}"#,
            "`width` must be a whole number from 1 to 2048",
        ),
        (
            "render_scene",
            r#"{"scene":{"nodes":[]},"height":0.5}"#,
            "`height` must be a whole number",
        ),
        (
            "render_scene",
            r#"{"scene":{"nodes":[]},"out":"/tmp/x.png"}"#,
            "unknown argument `out`, `render_scene` takes scene, width, height",
        ),
        (
            "export_scene",
            r#"{"scene":{"nodes":[]},"width":4}"#,
            "unknown argument `width`",
        ),
        (
            "check_scene",
            r#"{"scene":{"camera":{"eye":[0,0,-5]},"nodes":[{"name":"sign","primitive":"plane"}]}}"#,
            "`sign` is not visible: it turns its back to the camera",
        ),
    ] {
        let reply = session.tool(1, tool, arguments);
        assert!(reply.contains(expected), "{expected}: {reply}");
        let failed = !expected.contains("sign");
        assert!(reply.contains(&format!(r#""isError":{failed}"#)), "{reply}");
    }
    let unknown = session.ask(2, "resources/list", "{}");
    assert!(unknown.contains(r#""error":{"code":-32601"#), "{unknown}");
    let tool = session.tool(3, "delete_everything", "{}");
    assert!(tool.contains(r#""error":{"code":-32602"#), "{tool}");
    session.send("{not json");
    let mut line = String::new();
    session.output.read_line(&mut line).unwrap();
    let start = r#"{"jsonrpc":"2.0","id":null,"error":{"code":-32700"#;
    assert!(line.starts_with(start), "{line}");

    // A scene as text, a deep chain of parents and a huge message do no harm.
    let text = r#"{"scene":"{\"nodes\":[{\"primitive\":\"box\"}]}"}"#;
    assert!(session.tool(4, "check_scene", text).contains("visible"));
    let chain: Vec<String> = (0..20_000)
        .map(|i| match i {
            0 => r#"{"name":"n0"}"#.into(),
            _ => format!(r#"{{"name":"n{i}","parent":{}}}"#, i - 1),
        })
        .collect();
    let chain = format!(r#"{{"scene":{{"nodes":[{}]}}}}"#, chain.join(","));
    assert!(
        session
            .tool(5, "check_scene", &chain)
            .contains("no_geometry")
    );
    let huge = format!(
        r#"{{"scene":{{"nodes":[]}},"pad":"{}"}}"#,
        "x".repeat(17 << 20)
    );
    session.send(&huge);
    line.clear();
    session.output.read_line(&mut line).unwrap();
    assert!(
        line.contains(r#""id":null,"error":{"code":-32600"#),
        "{line}"
    );
    assert!(session.ask(6, "ping", "{}").contains(r#""result":{}"#));
    session.finish();
}

/// `count` panes that fill the image, one behind the other.
fn panes(count: usize, more: &str) -> String {
    let pane = |i| {
        let place = format!(
            r#""translation":[0,0,{}],"scale":[9,9,1]"#,
            i as f32 * -0.01
        );
        format!(r#"{{"name":"{i}","primitive":"plane","material":0,{place}}}"#)
    };
    let panes: Vec<String> = (0..count).map(pane).collect();
    format!(
        r#"{{"scene":{{"camera":{{"eye":[0,0,5]}},"materials":[{{"base_color":[1,1,1,0.05]}}],
        "nodes":[{}]}}{more}}}"#,
        panes.join(",")
    )
    .replace('\n', " ")
}

/// A request of 4 KiB with 50 panes took two minutes, and nothing can stop it.
#[test]
fn a_small_request_cannot_ask_for_minutes_of_work() {
    let mut session = Session::start();
    let start = std::time::Instant::now();
    let large = r#","width":2048,"height":2048"#;
    for (id, tool) in [(1, "render_scene"), (2, "check_scene")] {
        let reply = session.tool(id, tool, &panes(50, large));
        assert!(reply.contains(r#""isError":true"#), "{reply:.300}");
        let text = string_after(&reply, r#""text":""#);
        assert!(text.starts_with("too much to draw: "), "{text}");
        // The size it names fits.
        let size = text.rsplit("about ").next().unwrap().split(" x ").next();
        let size: u32 = size.unwrap().parse().unwrap();
        assert!((800..1400).contains(&size), "{text}");
        if tool == "check_scene" {
            let smaller = format!(r#","width":{size},"height":{size}"#);
            let reply = session.tool(id, tool, &panes(50, &smaller));
            assert!(reply.contains(r#""isError":false"#), "{reply:.300}");
        }
    }
    // The messages of a batch share one limit.
    let half = panes(10, r#","width":1024,"height":1024"#);
    let call = |id| {
        format!(
            r#"{{"jsonrpc":"2.0","id":{id},"method":"tools/call","params":{{"name":"check_scene",
            "arguments":{half}}}}}"#
        )
        .replace('\n', " ")
    };
    let calls: Vec<String> = (0..20).map(call).collect();
    session.send(&format!("[{}]", calls.join(",")));
    let mut line = String::new();
    session.output.read_line(&mut line).unwrap();
    let count = |text: &str| line.matches(text).count();
    assert!(count(r#""isError":false"#) >= 3, "{line:.300}");
    assert!(count("too much to draw") >= 10, "{line:.300}");
    let time = start.elapsed().as_secs();
    assert!(cfg!(debug_assertions) || time < 60, "{time} seconds");
    session.finish();
}
