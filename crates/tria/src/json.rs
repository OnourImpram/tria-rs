//! Strict JSON reading and writing without dependencies.
use std::{collections::HashMap, fmt::Write as _};

use crate::serialize::SerializeError;

/// Maximum JSON nesting depth accepted by [`parse`].
const MAX_JSON_DEPTH: usize = 64;
/// Most values outside lists of numbers, with an object counted as [`OBJECT_COST`]. A few
/// bytes such as `{"a":0}` take hundreds in memory, so the text length alone is no bound.
const MAX_JSON_VALUES: usize = 1 << 22;
const OBJECT_COST: usize = 8;

/// Parses one complete JSON document.
pub(crate) fn parse(input: &str) -> Result<JsonValue, SerializeError> {
    let mut parser = JsonParser::new(input);
    let root = parser.parse_value(0)?;
    parser.skip_ws();
    if parser.pos != parser.bytes.len() {
        return Err(parser.err("trailing characters after JSON document"));
    }
    Ok(root)
}

/// Appends `s` as a quoted, escaped JSON string.
pub(crate) fn write_json_str(out: &mut String, s: &str) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                let _ = write!(out, "\\u{:04x}", c as u32);
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

/// Parsed JSON.
#[derive(Clone, Debug, PartialEq)]
pub(crate) enum JsonValue {
    Null,
    Bool(bool),
    Number(f64),
    String(String),
    /// A list with at least one entry and nothing but numbers. It takes 8 bytes per entry.
    Numbers(Vec<f64>),
    /// Any other list.
    Array(Vec<JsonValue>),
    Object(HashMap<String, JsonValue>),
}

impl JsonValue {
    pub(crate) fn as_object(
        &self,
        ctx: &str,
    ) -> Result<&HashMap<String, JsonValue>, SerializeError> {
        match self {
            Self::Object(map) => Ok(map),
            _ => Err(SerializeError::Schema(format!(
                "expected object at `{ctx}`"
            ))),
        }
    }
}

pub(crate) struct JsonParser<'a> {
    pub(crate) bytes: &'a [u8],
    pub(crate) pos: usize,
    values: usize,
}

impl<'a> JsonParser<'a> {
    pub(crate) fn new(src: &'a str) -> Self {
        Self {
            bytes: src.as_bytes(),
            pos: 0,
            values: 0,
        }
    }

    fn count(&mut self, values: usize) -> Result<(), SerializeError> {
        self.values += values;
        if self.values > MAX_JSON_VALUES {
            return Err(SerializeError::LimitExceeded("too many JSON values"));
        }
        Ok(())
    }

    fn err(&self, message: impl Into<String>) -> SerializeError {
        SerializeError::Parse {
            offset: self.pos,
            message: message.into(),
        }
    }

    pub(crate) fn skip_ws(&mut self) {
        while self.pos < self.bytes.len() {
            match self.bytes[self.pos] {
                b' ' | b'\n' | b'\r' | b'\t' => self.pos += 1,
                _ => break,
            }
        }
    }

    pub(crate) fn parse_value(&mut self, depth: usize) -> Result<JsonValue, SerializeError> {
        if depth > MAX_JSON_DEPTH {
            return Err(SerializeError::LimitExceeded("JSON nesting depth exceeded"));
        }
        self.count(1)?;
        self.skip_ws();
        let b = *self
            .bytes
            .get(self.pos)
            .ok_or_else(|| self.err("unexpected end of input"))?;
        match b {
            b'n' => {
                self.expect_literal(b"null")?;
                Ok(JsonValue::Null)
            }
            b't' => {
                self.expect_literal(b"true")?;
                Ok(JsonValue::Bool(true))
            }
            b'f' => {
                self.expect_literal(b"false")?;
                Ok(JsonValue::Bool(false))
            }
            b'"' => Ok(JsonValue::String(self.parse_string()?)),
            b'[' => self.parse_array(depth + 1),
            b'{' => self.parse_object(depth + 1),
            b'-' | b'0'..=b'9' => Ok(JsonValue::Number(self.parse_number()?)),
            _ => Err(self.err("unexpected token")),
        }
    }

    fn expect_literal(&mut self, lit: &[u8]) -> Result<(), SerializeError> {
        if self.bytes.get(self.pos..self.pos + lit.len()) == Some(lit) {
            self.pos += lit.len();
            Ok(())
        } else {
            Err(self.err("invalid literal"))
        }
    }

    fn parse_string(&mut self) -> Result<String, SerializeError> {
        if self.bytes.get(self.pos) != Some(&b'"') {
            return Err(self.err("expected '\"'"));
        }
        self.pos += 1;
        let mut out = String::new();
        while self.pos < self.bytes.len() {
            let b = self.bytes[self.pos];
            if b == b'"' {
                self.pos += 1;
                return Ok(out);
            }
            if b == b'\\' {
                self.pos += 1;
                let esc = *self
                    .bytes
                    .get(self.pos)
                    .ok_or_else(|| self.err("unterminated escape"))?;
                self.pos += 1;
                match esc {
                    b'"' => out.push('"'),
                    b'\\' => out.push('\\'),
                    b'/' => out.push('/'),
                    b'b' => out.push('\x08'),
                    b'f' => out.push('\x0c'),
                    b'n' => out.push('\n'),
                    b'r' => out.push('\r'),
                    b't' => out.push('\t'),
                    b'u' => {
                        let ch = self.escaped_char()?;
                        out.push(ch);
                    }
                    _ => return Err(self.err("invalid escape sequence")),
                }
            } else if b < 0x20 {
                return Err(self.err("unescaped control character in string"));
            } else {
                // The source is a `str`, and none of these stop bytes lie inside a character.
                let run = &self.bytes[self.pos..];
                let stop = |b: &u8| matches!(b, b'"' | b'\\') || *b < 0x20;
                let run = &run[..run.iter().position(stop).unwrap_or(run.len())];
                out.push_str(std::str::from_utf8(run).map_err(|_| self.err("invalid UTF-8"))?);
                self.pos += run.len();
            }
        }
        Err(self.err("unterminated string"))
    }

    /// Reads the hexadecimal digits of a `\u` escape, and the second half of a pair.
    fn escaped_char(&mut self) -> Result<char, SerializeError> {
        let high = self.hex4()?;
        let code = if (0xD800..0xDC00).contains(&high) {
            if self.bytes.get(self.pos..self.pos + 2) != Some(b"\\u") {
                return Err(self.err("unpaired surrogate in \\u escape"));
            }
            self.pos += 2;
            let low = self.hex4()?;
            if !(0xDC00..0xE000).contains(&low) {
                return Err(self.err("unpaired surrogate in \\u escape"));
            }
            0x10000 + ((high - 0xD800) << 10) + (low - 0xDC00)
        } else {
            high
        };
        char::from_u32(code).ok_or_else(|| self.err("unpaired surrogate in \\u escape"))
    }

    fn hex4(&mut self) -> Result<u32, SerializeError> {
        let digits = self
            .bytes
            .get(self.pos..self.pos + 4)
            .filter(|d| d.iter().all(u8::is_ascii_hexdigit))
            .and_then(|d| std::str::from_utf8(d).ok())
            .ok_or_else(|| self.err("expected 4 hexadecimal digits after \\u"))?;
        self.pos += 4;
        u32::from_str_radix(digits, 16).map_err(|_| self.err("invalid hex in \\u escape"))
    }

    fn parse_number(&mut self) -> Result<f64, SerializeError> {
        let start = self.pos;
        if self.bytes.get(self.pos) == Some(&b'-') {
            self.pos += 1;
        }
        let int_start = self.pos;
        while self.pos < self.bytes.len() && self.bytes[self.pos].is_ascii_digit() {
            self.pos += 1;
        }
        if self.pos == int_start {
            return Err(self.err("expected digit"));
        }
        if self.bytes[int_start] == b'0' && self.pos > int_start + 1 {
            return Err(self.err("a number must not start with 0"));
        }
        if self.bytes.get(self.pos) == Some(&b'.') {
            self.pos += 1;
            let frac_start = self.pos;
            while self.pos < self.bytes.len() && self.bytes[self.pos].is_ascii_digit() {
                self.pos += 1;
            }
            if self.pos == frac_start {
                return Err(self.err("expected fractional digit"));
            }
        }
        if matches!(self.bytes.get(self.pos), Some(b'e' | b'E')) {
            self.pos += 1;
            if matches!(self.bytes.get(self.pos), Some(b'+' | b'-')) {
                self.pos += 1;
            }
            let exp_start = self.pos;
            while self.pos < self.bytes.len() && self.bytes[self.pos].is_ascii_digit() {
                self.pos += 1;
            }
            if self.pos == exp_start {
                return Err(self.err("expected exponent digit"));
            }
        }
        let slice = std::str::from_utf8(&self.bytes[start..self.pos])
            .map_err(|_| self.err("invalid UTF-8 number"))?;
        let val: f64 = slice.parse().map_err(|_| self.err("invalid float"))?;
        if !val.is_finite() {
            return Err(self.err("non-finite number"));
        }
        Ok(val)
    }

    fn parse_array(&mut self, depth: usize) -> Result<JsonValue, SerializeError> {
        self.pos += 1; // '['
        let mut items = Vec::new();
        self.skip_ws();
        if self.bytes.get(self.pos) == Some(&b']') {
            self.pos += 1;
            return Ok(JsonValue::Array(items));
        }
        let mut numbers = Vec::new();
        loop {
            self.skip_ws();
            if items.is_empty() && matches!(self.bytes.get(self.pos), Some(b'-' | b'0'..=b'9')) {
                numbers.push(self.parse_number()?);
            } else {
                self.count(numbers.len())?;
                items.extend(numbers.drain(..).map(JsonValue::Number));
                items.push(self.parse_value(depth)?);
            }
            self.skip_ws();
            match self.bytes.get(self.pos) {
                Some(b',') => self.pos += 1,
                Some(b']') => {
                    self.pos += 1;
                    return Ok(if items.is_empty() {
                        JsonValue::Numbers(numbers)
                    } else {
                        JsonValue::Array(items)
                    });
                }
                _ => return Err(self.err("expected ',' or ']'")),
            }
        }
    }

    fn parse_object(&mut self, depth: usize) -> Result<JsonValue, SerializeError> {
        self.count(OBJECT_COST)?;
        self.pos += 1; // '{'
        let mut map = HashMap::new();
        self.skip_ws();
        if self.bytes.get(self.pos) == Some(&b'}') {
            self.pos += 1;
            return Ok(JsonValue::Object(map));
        }
        loop {
            self.skip_ws();
            let key = self.parse_string()?;
            self.skip_ws();
            if self.bytes.get(self.pos) != Some(&b':') {
                return Err(self.err("expected ':'"));
            }
            self.pos += 1;
            let val = self.parse_value(depth)?;
            if map.contains_key(&key) {
                return Err(self.err(format!("field `{key}` appears twice in one object")));
            }
            map.insert(key, val);
            self.skip_ws();
            match self.bytes.get(self.pos) {
                Some(b',') => self.pos += 1,
                Some(b'}') => {
                    self.pos += 1;
                    return Ok(JsonValue::Object(map));
                }
                _ => return Err(self.err("expected ',' or '}'")),
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strings_take_linear_time_and_keep_every_character() {
        // Checking the rest of the document again for each character made this take minutes.
        let long = "aÇ漢😀".repeat(200_000);
        assert_eq!(
            parse(&format!("\"{long}\"")).unwrap(),
            JsonValue::String(long)
        );
        // Python and JavaScript write characters beyond 16 bits as two escapes.
        let escaped = parse(r#""\ud83d\ude00 \u00e7 \n""#).unwrap();
        assert_eq!(escaped, JsonValue::String("😀 ç \n".into()));
        for bad in [
            r#""\ud83d""#,
            r#""\ud83d\u0041""#,
            r#""\ude00""#,
            r#""\u+123""#,
            "\"\u{1}\"",
        ] {
            assert!(parse(bad).is_err(), "{bad}");
        }
    }

    #[test]
    fn repeated_fields_and_leading_zeros_are_errors() {
        let twice = parse(r#"{"a": 1, "a": 2}"#).unwrap_err().to_string();
        assert!(twice.contains("`a` appears twice"), "{twice}");
        assert!(parse("[012]").is_err());
        assert!(parse("[0, 0.5, -0, 10]").is_ok());
    }

    #[test]
    fn lists_of_numbers_are_compact_and_other_values_are_counted() {
        assert_eq!(parse("[1, 2]").unwrap(), JsonValue::Numbers(vec![1.0, 2.0]));
        let mixed = vec![
            JsonValue::Number(1.0),
            JsonValue::Null,
            JsonValue::Number(2.0),
        ];
        assert_eq!(parse("[1, null, 2]").unwrap(), JsonValue::Array(mixed));
        assert!(parse(&format!("[{}0]", "0,".repeat(MAX_JSON_VALUES))).is_ok());
        for item in ["{},", "[],", "null,"] {
            let many = format!("[{}null]", item.repeat(MAX_JSON_VALUES));
            assert_eq!(
                parse(&many),
                Err(SerializeError::LimitExceeded("too many JSON values"))
            );
        }
        // Numbers followed by one other value would take six times the memory.
        let turned = format!("[{}null]", "0,".repeat(MAX_JSON_VALUES));
        assert!(parse(&turned).is_err());
    }
}
