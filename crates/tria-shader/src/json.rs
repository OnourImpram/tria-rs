//! Deterministic zero-dependency RFC 8259 JSON serialization and schema validation
//! for [`ShaderGraph`] documents.
use std::collections::BTreeMap;
use std::fmt::Write as _;

use crate::{
    MAX_SHADER_GRAPH_NODES, PbrSurfaceOutput, SHADER_GRAPH_SCHEMA_VERSION, ShaderError,
    ShaderGraph, ShaderGraphDocument, ShaderNode, ShaderNodeId,
};

const MAX_JSON_BYTES: usize = 2 * 1024 * 1024;
const MAX_JSON_DEPTH: usize = 32;

fn write_f32(out: &mut String, value: f32) -> Result<(), ShaderError> {
    if !value.is_finite() {
        return Err(ShaderError::NonFiniteLiteral);
    }
    let normalized = if value == 0.0 { 0.0 } else { value };
    let _ = write!(out, "{normalized}");
    Ok(())
}

fn write_f32_array(out: &mut String, values: &[f32]) -> Result<(), ShaderError> {
    out.push('[');
    for (idx, &v) in values.iter().enumerate() {
        if idx > 0 {
            out.push(',');
        }
        write_f32(out, v)?;
    }
    out.push(']');
    Ok(())
}

fn write_node_json(out: &mut String, node: &ShaderNode) -> Result<(), ShaderError> {
    match *node {
        ShaderNode::ConstFloat(v) => {
            out.push_str("{\"op\":\"ConstFloat\",\"value\":");
            write_f32(out, v)?;
            out.push('}');
        }
        ShaderNode::ConstVec2(v) => {
            out.push_str("{\"op\":\"ConstVec2\",\"value\":");
            write_f32_array(out, &v)?;
            out.push('}');
        }
        ShaderNode::ConstVec3(v) => {
            out.push_str("{\"op\":\"ConstVec3\",\"value\":");
            write_f32_array(out, &v)?;
            out.push('}');
        }
        ShaderNode::ConstVec4(v) => {
            out.push_str("{\"op\":\"ConstVec4\",\"value\":");
            write_f32_array(out, &v)?;
            out.push('}');
        }
        ShaderNode::Uv => out.push_str("{\"op\":\"Uv\"}"),
        ShaderNode::WorldPosition => out.push_str("{\"op\":\"WorldPosition\"}"),
        ShaderNode::WorldNormal => out.push_str("{\"op\":\"WorldNormal\"}"),
        ShaderNode::ViewDir => out.push_str("{\"op\":\"ViewDir\"}"),
        ShaderNode::Time => out.push_str("{\"op\":\"Time\"}"),
        ShaderNode::UniformFloat(slot) => {
            if slot >= 16 {
                return Err(ShaderError::InvalidUniformSlot(slot));
            }
            let _ = write!(out, "{{\"op\":\"UniformFloat\",\"slot\":{slot}}}");
        }
        ShaderNode::UniformVec3(slot) => {
            if slot >= 4 {
                return Err(ShaderError::InvalidUniformSlot(slot));
            }
            let _ = write!(out, "{{\"op\":\"UniformVec3\",\"slot\":{slot}}}");
        }
        ShaderNode::UniformVec4(slot) => {
            if slot >= 4 {
                return Err(ShaderError::InvalidUniformSlot(slot));
            }
            let _ = write!(out, "{{\"op\":\"UniformVec4\",\"slot\":{slot}}}");
        }
        ShaderNode::Add(a, b) => write_binary(out, "Add", a, b),
        ShaderNode::Sub(a, b) => write_binary(out, "Sub", a, b),
        ShaderNode::Mul(a, b) => write_binary(out, "Mul", a, b),
        ShaderNode::Div(a, b) => write_binary(out, "Div", a, b),
        ShaderNode::Pow(a, b) => write_binary(out, "Pow", a, b),
        ShaderNode::Min(a, b) => write_binary(out, "Min", a, b),
        ShaderNode::Max(a, b) => write_binary(out, "Max", a, b),
        ShaderNode::Clamp { x, lo, hi } => {
            let _ = write!(
                out,
                "{{\"op\":\"Clamp\",\"x\":{},\"lo\":{},\"hi\":{}}}",
                x.0, lo.0, hi.0
            );
        }
        ShaderNode::Abs(x) => write_unary(out, "Abs", x),
        ShaderNode::Length(x) => write_unary(out, "Length", x),
        ShaderNode::Normalize(x) => write_unary(out, "Normalize", x),
        ShaderNode::Cross(a, b) => write_binary(out, "Cross", a, b),
        ShaderNode::Reflect(a, b) => write_binary(out, "Reflect", a, b),
        ShaderNode::Refract {
            incident,
            normal,
            eta,
        } => {
            let _ = write!(
                out,
                "{{\"op\":\"Refract\",\"incident\":{},\"normal\":{},\"eta\":{}}}",
                incident.0, normal.0, eta.0
            );
        }
        ShaderNode::Step { edge, x } => {
            let _ = write!(out, "{{\"op\":\"Step\",\"edge\":{},\"x\":{}}}", edge.0, x.0);
        }
        ShaderNode::Sin(x) => write_unary(out, "Sin", x),
        ShaderNode::Cos(x) => write_unary(out, "Cos", x),
        ShaderNode::Fract(x) => write_unary(out, "Fract", x),
        ShaderNode::Dot(a, b) => write_binary(out, "Dot", a, b),
        ShaderNode::Mix { a, b, t } => {
            let _ = write!(
                out,
                "{{\"op\":\"Mix\",\"a\":{},\"b\":{},\"t\":{}}}",
                a.0, b.0, t.0
            );
        }
        ShaderNode::Smoothstep { edge0, edge1, x } => {
            let _ = write!(
                out,
                "{{\"op\":\"Smoothstep\",\"edge0\":{},\"edge1\":{},\"x\":{}}}",
                edge0.0, edge1.0, x.0
            );
        }
        ShaderNode::Saturate(x) => write_unary(out, "Saturate", x),
        ShaderNode::Fresnel { power } => {
            let _ = write!(out, "{{\"op\":\"Fresnel\",\"power\":{}}}", power.0);
        }
        ShaderNode::Noise3D(x) => write_unary(out, "Noise3D", x),
        ShaderNode::SimplexNoise3D(x) => write_unary(out, "SimplexNoise3D", x),
        ShaderNode::Voronoi2D(x) => write_unary(out, "Voronoi2D", x),
        ShaderNode::SampleTexture2D(x) => write_unary(out, "SampleTexture2D", x),
        ShaderNode::ComposeVec2(a, b) => write_binary(out, "ComposeVec2", a, b),
        ShaderNode::ComposeVec3(x, y, z) => {
            let _ = write!(
                out,
                "{{\"op\":\"ComposeVec3\",\"x\":{},\"y\":{},\"z\":{}}}",
                x.0, y.0, z.0
            );
        }
        ShaderNode::ComposeVec4(x, y, z, w) => {
            let _ = write!(
                out,
                "{{\"op\":\"ComposeVec4\",\"x\":{},\"y\":{},\"z\":{},\"w\":{}}}",
                x.0, y.0, z.0, w.0
            );
        }
        ShaderNode::SwizzleComponent(input, channel) => {
            let _ = write!(
                out,
                "{{\"op\":\"SwizzleComponent\",\"input\":{},\"channel\":{channel}}}",
                input.0
            );
        }
    }
    Ok(())
}

fn write_unary(out: &mut String, op: &str, input: ShaderNodeId) {
    let _ = write!(out, "{{\"op\":\"{op}\",\"input\":{}}}", input.0);
}

fn write_binary(out: &mut String, op: &str, a: ShaderNodeId, b: ShaderNodeId) {
    let _ = write!(out, "{{\"op\":\"{op}\",\"a\":{},\"b\":{}}}", a.0, b.0);
}

/// Serializes a validated shader graph document to canonical deterministic RFC 8259 JSON.
pub(crate) fn serialize_graph(
    graph: &ShaderGraph,
    output: PbrSurfaceOutput,
    displacement: Option<ShaderNodeId>,
) -> Result<String, ShaderError> {
    graph.validate(output, displacement)?;

    let nodes = graph.nodes();
    let mut out = String::with_capacity(nodes.len() * 48 + 160);
    let _ = write!(
        out,
        "{{\"schema_version\":{SHADER_GRAPH_SCHEMA_VERSION},\"nodes\":["
    );
    for (idx, node) in nodes.iter().enumerate() {
        if idx > 0 {
            out.push(',');
        }
        write_node_json(&mut out, node)?;
    }
    let _ = write!(
        out,
        "],\"output\":{{\"base_color\":{},\"metallic\":{},\"roughness\":{},\"emissive\":{},\"alpha\":{}}},\"displacement\":",
        output.base_color.0,
        output.metallic.0,
        output.roughness.0,
        output.emissive.0,
        output.alpha.0,
    );
    match displacement {
        Some(id) => {
            let _ = write!(out, "{}", id.0);
        }
        None => out.push_str("null"),
    }
    out.push('}');
    Ok(out)
}

#[derive(Debug)]
enum JsonValue {
    Null,
    Bool,
    Number(String),
    String(String),
    Array(Vec<JsonValue>),
    Object(BTreeMap<String, JsonValue>),
}

struct Parser<'a> {
    bytes: &'a [u8],
    pos: usize,
    depth: usize,
}

impl<'a> Parser<'a> {
    fn new(input: &'a str) -> Self {
        Self {
            bytes: input.as_bytes(),
            pos: 0,
            depth: 0,
        }
    }

    fn err(&self, msg: impl Into<String>) -> ShaderError {
        ShaderError::InvalidJson(format!("byte {}: {}", self.pos, msg.into()))
    }

    fn skip_ws(&mut self) {
        while let Some(&b) = self.bytes.get(self.pos) {
            if matches!(b, b' ' | b'\t' | b'\n' | b'\r') {
                self.pos += 1;
            } else {
                break;
            }
        }
    }

    fn peek(&self) -> Option<u8> {
        self.bytes.get(self.pos).copied()
    }

    fn parse_root(&mut self) -> Result<JsonValue, ShaderError> {
        self.skip_ws();
        let val = self.parse_value()?;
        self.skip_ws();
        if self.pos != self.bytes.len() {
            return Err(self.err("unexpected trailing characters"));
        }
        Ok(val)
    }

    fn parse_value(&mut self) -> Result<JsonValue, ShaderError> {
        self.skip_ws();
        let b = self.peek().ok_or_else(|| self.err("unexpected EOF"))?;
        match b {
            b'{' => self.parse_object(),
            b'[' => self.parse_array(),
            b'"' => self.parse_string().map(JsonValue::String),
            b't' => self.parse_literal(b"true", JsonValue::Bool),
            b'f' => self.parse_literal(b"false", JsonValue::Bool),
            b'n' => self.parse_literal(b"null", JsonValue::Null),
            b'-' | b'0'..=b'9' => self.parse_number(),
            _ => Err(self.err(format!("unexpected byte 0x{b:02x}"))),
        }
    }

    fn parse_literal(&mut self, lit: &[u8], value: JsonValue) -> Result<JsonValue, ShaderError> {
        if self.bytes.get(self.pos..self.pos + lit.len()) == Some(lit) {
            self.pos += lit.len();
            Ok(value)
        } else {
            Err(self.err("invalid literal"))
        }
    }

    fn parse_object(&mut self) -> Result<JsonValue, ShaderError> {
        self.depth += 1;
        if self.depth > MAX_JSON_DEPTH {
            return Err(self.err("maximum JSON nesting depth exceeded"));
        }
        self.pos += 1; // '{'
        self.skip_ws();
        let mut map = BTreeMap::new();
        if self.peek() == Some(b'}') {
            self.pos += 1;
            self.depth -= 1;
            return Ok(JsonValue::Object(map));
        }
        loop {
            self.skip_ws();
            if self.peek() != Some(b'"') {
                return Err(self.err("expected object key string"));
            }
            let key = self.parse_string()?;
            self.skip_ws();
            if self.peek() != Some(b':') {
                return Err(self.err("expected ':' after object key"));
            }
            self.pos += 1;
            let val = self.parse_value()?;
            if map.insert(key.clone(), val).is_some() {
                return Err(self.err(format!("duplicate object key `{key}`")));
            }
            self.skip_ws();
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b'}') => {
                    self.pos += 1;
                    self.depth -= 1;
                    return Ok(JsonValue::Object(map));
                }
                _ => return Err(self.err("expected ',' or '}' in object")),
            }
        }
    }

    fn parse_array(&mut self) -> Result<JsonValue, ShaderError> {
        self.depth += 1;
        if self.depth > MAX_JSON_DEPTH {
            return Err(self.err("maximum JSON nesting depth exceeded"));
        }
        self.pos += 1; // '['
        self.skip_ws();
        let mut items = Vec::new();
        if self.peek() == Some(b']') {
            self.pos += 1;
            self.depth -= 1;
            return Ok(JsonValue::Array(items));
        }
        loop {
            items.push(self.parse_value()?);
            self.skip_ws();
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b']') => {
                    self.pos += 1;
                    self.depth -= 1;
                    return Ok(JsonValue::Array(items));
                }
                _ => return Err(self.err("expected ',' or ']' in array")),
            }
        }
    }

    fn parse_string(&mut self) -> Result<String, ShaderError> {
        self.pos += 1; // '"'
        let mut out = String::new();
        while let Some(&b) = self.bytes.get(self.pos) {
            self.pos += 1;
            match b {
                b'"' => return Ok(out),
                b'\\' => {
                    let esc = *self
                        .bytes
                        .get(self.pos)
                        .ok_or_else(|| self.err("unterminated escape sequence"))?;
                    self.pos += 1;
                    match esc {
                        b'"' => out.push('"'),
                        b'\\' => out.push('\\'),
                        b'/' => out.push('/'),
                        b'b' => out.push('\u{0008}'),
                        b'f' => out.push('\u{000c}'),
                        b'n' => out.push('\n'),
                        b'r' => out.push('\r'),
                        b't' => out.push('\t'),
                        b'u' => {
                            let code = self.parse_hex4()?;
                            if (0xD800..=0xDBFF).contains(&code) {
                                if self.bytes.get(self.pos..self.pos + 2) != Some(b"\\u") {
                                    return Err(self.err("unpaired high surrogate"));
                                }
                                self.pos += 2;
                                let low = self.parse_hex4()?;
                                if !(0xDC00..=0xDFFF).contains(&low) {
                                    return Err(self.err("invalid low surrogate"));
                                }
                                let cp = 0x10000
                                    + ((u32::from(code) - 0xD800) << 10)
                                    + (u32::from(low) - 0xDC00);
                                let ch = char::from_u32(cp)
                                    .ok_or_else(|| self.err("invalid unicode scalar"))?;
                                out.push(ch);
                            } else {
                                let ch = char::from_u32(u32::from(code))
                                    .ok_or_else(|| self.err("invalid unicode escape"))?;
                                out.push(ch);
                            }
                        }
                        _ => return Err(self.err("unknown escape sequence")),
                    }
                }
                0x00..=0x1f => return Err(self.err("unescaped control character in string")),
                _ => {
                    // Preserve valid UTF-8 sequences directly from the `&str` slice.
                    let start = self.pos - 1;
                    while let Some(&c) = self.bytes.get(self.pos) {
                        if c == b'"' || c == b'\\' || c <= 0x1f {
                            break;
                        }
                        self.pos += 1;
                    }
                    let slice = std::str::from_utf8(&self.bytes[start..self.pos])
                        .map_err(|_| self.err("invalid UTF-8 in string"))?;
                    out.push_str(slice);
                }
            }
        }
        Err(self.err("unterminated string"))
    }

    fn parse_hex4(&mut self) -> Result<u16, ShaderError> {
        let slice = self
            .bytes
            .get(self.pos..self.pos + 4)
            .ok_or_else(|| self.err("truncated \\uXXXX escape"))?;
        self.pos += 4;
        let text = std::str::from_utf8(slice).map_err(|_| self.err("invalid hex escape"))?;
        u16::from_str_radix(text, 16).map_err(|_| self.err("invalid hex digits in \\uXXXX"))
    }

    fn parse_number(&mut self) -> Result<JsonValue, ShaderError> {
        let start = self.pos;
        if self.peek() == Some(b'-') {
            self.pos += 1;
        }
        match self.peek() {
            Some(b'0') => self.pos += 1,
            Some(b'1'..=b'9') => {
                self.pos += 1;
                while matches!(self.peek(), Some(b'0'..=b'9')) {
                    self.pos += 1;
                }
            }
            _ => return Err(self.err("invalid JSON number")),
        }
        if self.peek() == Some(b'.') {
            self.pos += 1;
            if !matches!(self.peek(), Some(b'0'..=b'9')) {
                return Err(self.err("expected digit after decimal point"));
            }
            while matches!(self.peek(), Some(b'0'..=b'9')) {
                self.pos += 1;
            }
        }
        if matches!(self.peek(), Some(b'e' | b'E')) {
            self.pos += 1;
            if matches!(self.peek(), Some(b'+' | b'-')) {
                self.pos += 1;
            }
            if !matches!(self.peek(), Some(b'0'..=b'9')) {
                return Err(self.err("expected digit in exponent"));
            }
            while matches!(self.peek(), Some(b'0'..=b'9')) {
                self.pos += 1;
            }
        }
        let text = std::str::from_utf8(&self.bytes[start..self.pos])
            .map_err(|_| self.err("invalid UTF-8 in number"))?;
        Ok(JsonValue::Number(text.to_owned()))
    }
}

fn reject_unknown_keys(
    obj: &BTreeMap<String, JsonValue>,
    allowed: &[&str],
    ctx: &str,
) -> Result<(), ShaderError> {
    for key in obj.keys() {
        if !allowed.contains(&key.as_str()) {
            return Err(ShaderError::InvalidJson(format!(
                "unknown field `{key}` in {ctx}"
            )));
        }
    }
    Ok(())
}

fn require_field<'a>(
    obj: &'a BTreeMap<String, JsonValue>,
    key: &str,
    ctx: &str,
) -> Result<&'a JsonValue, ShaderError> {
    obj.get(key)
        .ok_or_else(|| ShaderError::InvalidJson(format!("missing field `{key}` in {ctx}")))
}

fn as_object<'a>(
    val: &'a JsonValue,
    ctx: &str,
) -> Result<&'a BTreeMap<String, JsonValue>, ShaderError> {
    match val {
        JsonValue::Object(m) => Ok(m),
        _ => Err(ShaderError::InvalidJson(format!(
            "expected object for {ctx}"
        ))),
    }
}

fn as_array<'a>(val: &'a JsonValue, ctx: &str) -> Result<&'a [JsonValue], ShaderError> {
    match val {
        JsonValue::Array(a) => Ok(a),
        _ => Err(ShaderError::InvalidJson(format!(
            "expected array for {ctx}"
        ))),
    }
}

fn as_str<'a>(val: &'a JsonValue, ctx: &str) -> Result<&'a str, ShaderError> {
    match val {
        JsonValue::String(s) => Ok(s),
        _ => Err(ShaderError::InvalidJson(format!(
            "expected string for {ctx}"
        ))),
    }
}

fn as_usize(val: &JsonValue, ctx: &str) -> Result<usize, ShaderError> {
    match val {
        JsonValue::Number(s) => s.parse::<usize>().map_err(|_| {
            ShaderError::InvalidJson(format!("expected non-negative integer for {ctx}"))
        }),
        _ => Err(ShaderError::InvalidJson(format!(
            "expected integer for {ctx}"
        ))),
    }
}

fn as_u8(val: &JsonValue, ctx: &str) -> Result<u8, ShaderError> {
    let n = as_usize(val, ctx)?;
    u8::try_from(n)
        .map_err(|_| ShaderError::InvalidJson(format!("integer out of u8 range for {ctx}")))
}

fn as_f32(val: &JsonValue, ctx: &str) -> Result<f32, ShaderError> {
    match val {
        JsonValue::Number(s) => {
            let v: f32 = s
                .parse()
                .map_err(|_| ShaderError::InvalidJson(format!("invalid float for {ctx}")))?;
            if !v.is_finite() {
                return Err(ShaderError::NonFiniteLiteral);
            }
            Ok(v)
        }
        _ => Err(ShaderError::InvalidJson(format!(
            "expected float for {ctx}"
        ))),
    }
}

fn as_f32_array<const N: usize>(val: &JsonValue, ctx: &str) -> Result<[f32; N], ShaderError> {
    let arr = as_array(val, ctx)?;
    if arr.len() != N {
        return Err(ShaderError::InvalidJson(format!(
            "expected {N} floats for {ctx}, got {}",
            arr.len()
        )));
    }
    let mut out = [0.0_f32; N];
    for (dst, item) in out.iter_mut().zip(arr.iter()) {
        *dst = as_f32(item, ctx)?;
    }
    Ok(out)
}

fn req_id(
    obj: &BTreeMap<String, JsonValue>,
    key: &str,
    ctx: &str,
) -> Result<ShaderNodeId, ShaderError> {
    Ok(ShaderNodeId(as_usize(require_field(obj, key, ctx)?, ctx)?))
}

fn parse_node(val: &JsonValue, index: usize) -> Result<ShaderNode, ShaderError> {
    let ctx = format!("nodes[{index}]");
    let obj = as_object(val, &ctx)?;
    let op = as_str(require_field(obj, "op", &ctx)?, &ctx)?;
    let node = match op {
        "ConstFloat" => {
            reject_unknown_keys(obj, &["op", "value"], &ctx)?;
            ShaderNode::ConstFloat(as_f32(require_field(obj, "value", &ctx)?, &ctx)?)
        }
        "ConstVec2" => {
            reject_unknown_keys(obj, &["op", "value"], &ctx)?;
            ShaderNode::ConstVec2(as_f32_array::<2>(require_field(obj, "value", &ctx)?, &ctx)?)
        }
        "ConstVec3" => {
            reject_unknown_keys(obj, &["op", "value"], &ctx)?;
            ShaderNode::ConstVec3(as_f32_array::<3>(require_field(obj, "value", &ctx)?, &ctx)?)
        }
        "ConstVec4" => {
            reject_unknown_keys(obj, &["op", "value"], &ctx)?;
            ShaderNode::ConstVec4(as_f32_array::<4>(require_field(obj, "value", &ctx)?, &ctx)?)
        }
        "Uv" => {
            reject_unknown_keys(obj, &["op"], &ctx)?;
            ShaderNode::Uv
        }
        "WorldPosition" => {
            reject_unknown_keys(obj, &["op"], &ctx)?;
            ShaderNode::WorldPosition
        }
        "WorldNormal" => {
            reject_unknown_keys(obj, &["op"], &ctx)?;
            ShaderNode::WorldNormal
        }
        "ViewDir" => {
            reject_unknown_keys(obj, &["op"], &ctx)?;
            ShaderNode::ViewDir
        }
        "Time" => {
            reject_unknown_keys(obj, &["op"], &ctx)?;
            ShaderNode::Time
        }
        "UniformFloat" => {
            reject_unknown_keys(obj, &["op", "slot"], &ctx)?;
            let slot = as_u8(require_field(obj, "slot", &ctx)?, &ctx)?;
            if slot >= 16 {
                return Err(ShaderError::InvalidUniformSlot(slot));
            }
            ShaderNode::UniformFloat(slot)
        }
        "UniformVec3" => {
            reject_unknown_keys(obj, &["op", "slot"], &ctx)?;
            let slot = as_u8(require_field(obj, "slot", &ctx)?, &ctx)?;
            if slot >= 4 {
                return Err(ShaderError::InvalidUniformSlot(slot));
            }
            ShaderNode::UniformVec3(slot)
        }
        "UniformVec4" => {
            reject_unknown_keys(obj, &["op", "slot"], &ctx)?;
            let slot = as_u8(require_field(obj, "slot", &ctx)?, &ctx)?;
            if slot >= 4 {
                return Err(ShaderError::InvalidUniformSlot(slot));
            }
            ShaderNode::UniformVec4(slot)
        }
        "Add" => parse_binary(obj, &ctx, ShaderNode::Add)?,
        "Sub" => parse_binary(obj, &ctx, ShaderNode::Sub)?,
        "Mul" => parse_binary(obj, &ctx, ShaderNode::Mul)?,
        "Div" => parse_binary(obj, &ctx, ShaderNode::Div)?,
        "Pow" => parse_binary(obj, &ctx, ShaderNode::Pow)?,
        "Min" => parse_binary(obj, &ctx, ShaderNode::Min)?,
        "Max" => parse_binary(obj, &ctx, ShaderNode::Max)?,
        "Cross" => parse_binary(obj, &ctx, ShaderNode::Cross)?,
        "Reflect" => parse_binary(obj, &ctx, ShaderNode::Reflect)?,
        "Dot" => parse_binary(obj, &ctx, ShaderNode::Dot)?,
        "ComposeVec2" => parse_binary(obj, &ctx, ShaderNode::ComposeVec2)?,
        "Clamp" => {
            reject_unknown_keys(obj, &["op", "x", "lo", "hi"], &ctx)?;
            ShaderNode::Clamp {
                x: req_id(obj, "x", &ctx)?,
                lo: req_id(obj, "lo", &ctx)?,
                hi: req_id(obj, "hi", &ctx)?,
            }
        }
        "Abs" => parse_unary(obj, &ctx, ShaderNode::Abs)?,
        "Length" => parse_unary(obj, &ctx, ShaderNode::Length)?,
        "Normalize" => parse_unary(obj, &ctx, ShaderNode::Normalize)?,
        "Sin" => parse_unary(obj, &ctx, ShaderNode::Sin)?,
        "Cos" => parse_unary(obj, &ctx, ShaderNode::Cos)?,
        "Fract" => parse_unary(obj, &ctx, ShaderNode::Fract)?,
        "Saturate" => parse_unary(obj, &ctx, ShaderNode::Saturate)?,
        "Noise3D" => parse_unary(obj, &ctx, ShaderNode::Noise3D)?,
        "SimplexNoise3D" => parse_unary(obj, &ctx, ShaderNode::SimplexNoise3D)?,
        "Voronoi2D" => parse_unary(obj, &ctx, ShaderNode::Voronoi2D)?,
        "SampleTexture2D" => parse_unary(obj, &ctx, ShaderNode::SampleTexture2D)?,
        "Refract" => {
            reject_unknown_keys(obj, &["op", "incident", "normal", "eta"], &ctx)?;
            ShaderNode::Refract {
                incident: req_id(obj, "incident", &ctx)?,
                normal: req_id(obj, "normal", &ctx)?,
                eta: req_id(obj, "eta", &ctx)?,
            }
        }
        "Step" => {
            reject_unknown_keys(obj, &["op", "edge", "x"], &ctx)?;
            ShaderNode::Step {
                edge: req_id(obj, "edge", &ctx)?,
                x: req_id(obj, "x", &ctx)?,
            }
        }
        "Mix" => {
            reject_unknown_keys(obj, &["op", "a", "b", "t"], &ctx)?;
            ShaderNode::Mix {
                a: req_id(obj, "a", &ctx)?,
                b: req_id(obj, "b", &ctx)?,
                t: req_id(obj, "t", &ctx)?,
            }
        }
        "Smoothstep" => {
            reject_unknown_keys(obj, &["op", "edge0", "edge1", "x"], &ctx)?;
            ShaderNode::Smoothstep {
                edge0: req_id(obj, "edge0", &ctx)?,
                edge1: req_id(obj, "edge1", &ctx)?,
                x: req_id(obj, "x", &ctx)?,
            }
        }
        "Fresnel" => {
            reject_unknown_keys(obj, &["op", "power"], &ctx)?;
            ShaderNode::Fresnel {
                power: req_id(obj, "power", &ctx)?,
            }
        }
        "ComposeVec3" => {
            reject_unknown_keys(obj, &["op", "x", "y", "z"], &ctx)?;
            ShaderNode::ComposeVec3(
                req_id(obj, "x", &ctx)?,
                req_id(obj, "y", &ctx)?,
                req_id(obj, "z", &ctx)?,
            )
        }
        "ComposeVec4" => {
            reject_unknown_keys(obj, &["op", "x", "y", "z", "w"], &ctx)?;
            ShaderNode::ComposeVec4(
                req_id(obj, "x", &ctx)?,
                req_id(obj, "y", &ctx)?,
                req_id(obj, "z", &ctx)?,
                req_id(obj, "w", &ctx)?,
            )
        }
        "SwizzleComponent" => {
            reject_unknown_keys(obj, &["op", "input", "channel"], &ctx)?;
            let input = req_id(obj, "input", &ctx)?;
            let channel = as_u8(require_field(obj, "channel", &ctx)?, &ctx)?;
            if channel >= 4 {
                return Err(ShaderError::InvalidSwizzle);
            }
            ShaderNode::SwizzleComponent(input, channel)
        }
        other => {
            return Err(ShaderError::InvalidJson(format!(
                "unknown shader op `{other}` in {ctx}"
            )));
        }
    };
    Ok(node)
}

fn parse_unary(
    obj: &BTreeMap<String, JsonValue>,
    ctx: &str,
    ctor: fn(ShaderNodeId) -> ShaderNode,
) -> Result<ShaderNode, ShaderError> {
    reject_unknown_keys(obj, &["op", "input"], ctx)?;
    Ok(ctor(req_id(obj, "input", ctx)?))
}

fn parse_binary(
    obj: &BTreeMap<String, JsonValue>,
    ctx: &str,
    ctor: fn(ShaderNodeId, ShaderNodeId) -> ShaderNode,
) -> Result<ShaderNode, ShaderError> {
    reject_unknown_keys(obj, &["op", "a", "b"], ctx)?;
    Ok(ctor(req_id(obj, "a", ctx)?, req_id(obj, "b", ctx)?))
}

/// Parses and validates a deterministic JSON shader graph document.
pub(crate) fn deserialize_graph(json: &str) -> Result<ShaderGraphDocument, ShaderError> {
    if json.len() > MAX_JSON_BYTES {
        return Err(ShaderError::InvalidJson(format!(
            "JSON payload exceeds {MAX_JSON_BYTES} byte limit"
        )));
    }
    let root = Parser::new(json).parse_root()?;
    let obj = as_object(&root, "root")?;
    reject_unknown_keys(
        obj,
        &["schema_version", "nodes", "output", "displacement"],
        "root",
    )?;

    let schema_version = as_usize(
        require_field(obj, "schema_version", "root")?,
        "schema_version",
    )?;
    if schema_version != SHADER_GRAPH_SCHEMA_VERSION as usize {
        return Err(ShaderError::InvalidJson(format!(
            "unsupported schema_version {schema_version} (expected {SHADER_GRAPH_SCHEMA_VERSION})"
        )));
    }

    let raw_nodes = as_array(require_field(obj, "nodes", "root")?, "nodes")?;
    if raw_nodes.len() > MAX_SHADER_GRAPH_NODES {
        return Err(ShaderError::NodeLimitExceeded {
            count: raw_nodes.len(),
            max: MAX_SHADER_GRAPH_NODES,
        });
    }
    let mut graph = ShaderGraph::new();
    for (idx, item) in raw_nodes.iter().enumerate() {
        let _ = graph.add_node(parse_node(item, idx)?);
    }

    let out_obj = as_object(require_field(obj, "output", "root")?, "output")?;
    reject_unknown_keys(
        out_obj,
        &["base_color", "metallic", "roughness", "emissive", "alpha"],
        "output",
    )?;
    let output = PbrSurfaceOutput {
        base_color: req_id(out_obj, "base_color", "output")?,
        metallic: req_id(out_obj, "metallic", "output")?,
        roughness: req_id(out_obj, "roughness", "output")?,
        emissive: req_id(out_obj, "emissive", "output")?,
        alpha: req_id(out_obj, "alpha", "output")?,
    };

    let displacement = match obj.get("displacement") {
        None | Some(JsonValue::Null) => None,
        Some(v) => Some(ShaderNodeId(as_usize(v, "displacement")?)),
    };

    graph.validate(output, displacement)?;

    Ok(ShaderGraphDocument {
        schema_version: SHADER_GRAPH_SCHEMA_VERSION,
        graph,
        output,
        displacement,
    })
}
