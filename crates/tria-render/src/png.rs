//! PNG encoder without dependencies: adaptive row filters, LZ77 and fixed Huffman codes.

/// Encodes tightly packed 8-bit RGBA pixels as a PNG file.
///
/// The output is deterministic, so equal images give equal files. Returns `None`
/// unless both sides are above zero and `rgba` holds `width * height * 4` bytes.
///
/// ```
/// let png = tria_render::encode_png(2, 1, &[255, 0, 0, 255, 0, 0, 255, 255]).unwrap();
/// assert_eq!(&png[1..4], b"PNG");
/// ```
#[must_use]
pub fn encode_png(width: u32, height: u32, rgba: &[u8]) -> Option<Vec<u8>> {
    let stride = (width as usize).checked_mul(4)?;
    if stride == 0 || height == 0 || rgba.len() != stride.checked_mul(height as usize)? {
        return None;
    }
    let filtered = filter(rgba, stride);
    let mut zlib = vec![0x78, 0x01];
    deflate(&filtered, &mut zlib);
    zlib.extend_from_slice(&adler32(&filtered).to_be_bytes());

    let mut header = Vec::with_capacity(13);
    header.extend_from_slice(&width.to_be_bytes());
    header.extend_from_slice(&height.to_be_bytes());
    // Eight bits per channel, RGBA, default compression and filtering, no interlace.
    header.extend_from_slice(&[8, 6, 0, 0, 0]);

    let mut out = b"\x89PNG\r\n\x1a\n".to_vec();
    chunk(&mut out, *b"IHDR", &header);
    chunk(&mut out, *b"IDAT", &zlib);
    chunk(&mut out, *b"IEND", &[]);
    Some(out)
}

// Picks the left or upper neighbour per row, whichever leaves smaller differences.
fn filter(rgba: &[u8], stride: usize) -> Vec<u8> {
    let mut out = Vec::with_capacity(rgba.len() + rgba.len() / stride);
    let zero = vec![0; stride];
    let mut above: &[u8] = &zero;
    for row in rgba.chunks_exact(stride) {
        let left = |i: usize| if i < 4 { 0 } else { row[i - 4] };
        let cost = |delta: u8| u64::from(delta.min(delta.wrapping_neg()));
        let (mut sub, mut up) = (0, 0);
        for (i, v) in row.iter().enumerate() {
            sub += cost(v.wrapping_sub(left(i)));
            up += cost(v.wrapping_sub(above[i]));
        }
        if sub <= up {
            out.push(1);
            out.extend(row.iter().enumerate().map(|(i, v)| v.wrapping_sub(left(i))));
        } else {
            out.push(2);
            out.extend(row.iter().zip(above).map(|(v, a)| v.wrapping_sub(*a)));
        }
        above = row;
    }
    out
}

struct Bits<'a> {
    out: &'a mut Vec<u8>,
    hold: u32,
    count: u32,
}

impl Bits<'_> {
    fn put(&mut self, value: u32, bits: u32) {
        self.hold |= value << self.count;
        self.count += bits;
        while self.count >= 8 {
            self.out.push(self.hold as u8);
            self.hold >>= 8;
            self.count -= 8;
        }
    }

    // Huffman codes are sent from their most significant bit.
    fn code(&mut self, code: u32, bits: u32) {
        self.put(code.reverse_bits() >> (32 - bits), bits);
    }

    fn symbol(&mut self, symbol: u32) {
        match symbol {
            0..=143 => self.code(0x30 + symbol, 8),
            144..=255 => self.code(0x190 + symbol - 144, 9),
            256..=279 => self.code(symbol - 256, 7),
            _ => self.code(0xC0 + symbol - 280, 8),
        }
    }

    fn copy(&mut self, length: usize, distance: usize) {
        if length == 258 {
            self.symbol(285);
        } else {
            let (index, extra, bits) = bucket(length as u32 - 3, 2);
            self.symbol(257 + index);
            self.put(extra, bits);
        }
        let (index, extra, bits) = bucket(distance as u32 - 1, 1);
        self.code(index, 5);
        self.put(extra, bits);
    }
}

// DEFLATE groups lengths and distances by power of two, split `2^split` ways each.
fn bucket(value: u32, split: u32) -> (u32, u32, u32) {
    if value < 2 << split {
        return (value, 0, 0);
    }
    let bits = 31 - value.leading_zeros() - split;
    let index = ((bits + 1) << split) + ((value >> bits) & ((1 << split) - 1));
    (index, value & ((1 << bits) - 1), bits)
}

fn deflate(data: &[u8], out: &mut Vec<u8>) {
    const HASH_BITS: u32 = 15;
    let mut bits = Bits {
        out,
        hold: 0,
        count: 0,
    };
    // One final block with the fixed Huffman tables.
    bits.put(0b011, 3);
    let mut recent = vec![usize::MAX; 1 << HASH_BITS];
    let mut at = 0;
    while at < data.len() {
        let mut length = 0;
        let mut from = 0;
        if let Some(&[a, b, c, d]) = data[at..].first_chunk::<4>() {
            let key = u32::from_le_bytes([a, b, c, d]).wrapping_mul(0x9E37_79B1);
            let slot = &mut recent[(key >> (32 - HASH_BITS)) as usize];
            from = std::mem::replace(slot, at);
            if from != usize::MAX && at - from <= 32_768 {
                let limit = (data.len() - at).min(258);
                length = (0..limit)
                    .take_while(|i| data[from + i] == data[at + i])
                    .count();
            }
        }
        if length >= 4 {
            bits.copy(length, at - from);
            at += length;
        } else {
            bits.symbol(u32::from(data[at]));
            at += 1;
        }
    }
    bits.symbol(256);
    if bits.count > 0 {
        bits.put(0, 8 - bits.count);
    }
}

fn adler32(data: &[u8]) -> u32 {
    let (mut a, mut b) = (1_u32, 0_u32);
    for run in data.chunks(5552) {
        for byte in run {
            a += u32::from(*byte);
            b += a;
        }
        a %= 65_521;
        b %= 65_521;
    }
    (b << 16) | a
}

fn chunk(out: &mut Vec<u8>, kind: [u8; 4], data: &[u8]) {
    out.extend_from_slice(&(data.len() as u32).to_be_bytes());
    let start = out.len();
    out.extend_from_slice(&kind);
    out.extend_from_slice(data);
    let crc = crc32(&out[start..]);
    out.extend_from_slice(&crc.to_be_bytes());
}

fn crc32(data: &[u8]) -> u32 {
    static TABLE: std::sync::OnceLock<[u32; 256]> = std::sync::OnceLock::new();
    let table = TABLE.get_or_init(|| {
        std::array::from_fn(|i| {
            (0..8).fold(i as u32, |c, _| {
                if c & 1 == 1 {
                    0xEDB8_8320 ^ (c >> 1)
                } else {
                    c >> 1
                }
            })
        })
    });
    !data.iter().fold(u32::MAX, |crc, byte| {
        table[((crc ^ u32::from(*byte)) & 0xFF) as usize] ^ (crc >> 8)
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Decoder for the subset above, written from RFC 1951 and independent of the encoder.
    fn inflate(data: &[u8]) -> Vec<u8> {
        let mut at = 0;
        let mut take = |bits: u32| {
            (0..bits).fold(0_u32, |v, i| {
                let bit = u32::from(data[at / 8] >> (at % 8) & 1);
                at += 1;
                v | bit << i
            })
        };
        assert_eq!(take(3), 0b011);
        let mut out: Vec<u8> = Vec::new();
        loop {
            let mut code = 0;
            let mut bits = 0;
            let symbol = loop {
                code = code << 1 | take(1);
                bits += 1;
                match (bits, code) {
                    (7, 0..=0x17) => break 256 + code,
                    (8, 0x30..=0xBF) => break code - 0x30,
                    (8, 0xC0..=0xC7) => break code - 0xC0 + 280,
                    (9, 0x190..=0x1FF) => break code - 0x190 + 144,
                    (10.., _) => panic!("bad code"),
                    _ => {}
                }
            };
            match symbol {
                0..=255 => out.push(symbol as u8),
                256 => return out,
                _ => {
                    let base = [
                        3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59,
                        67, 83, 99, 115, 131, 163, 195, 227, 258,
                    ][symbol as usize - 257];
                    let extra = match symbol {
                        257..=264 | 285 => 0,
                        _ => (symbol - 261) / 4,
                    };
                    let length = base + take(extra);
                    let d = (0..5).fold(0, |v, _| v << 1 | take(1));
                    let extra = if d < 4 { 0 } else { d / 2 - 1 };
                    let base = if d < 4 {
                        d + 1
                    } else {
                        ((2 + d % 2) << extra) + 1
                    };
                    let from = out.len() - (base + take(extra)) as usize;
                    for i in 0..length as usize {
                        out.push(out[from + i]);
                    }
                }
            }
        }
    }

    #[test]
    fn deflate_round_trips_flat_noisy_and_repeating_data() {
        let mut state = 1_u32;
        let mut noise = || {
            state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            (state >> 24) as u8
        };
        let mut long = vec![7; 70_000];
        long.extend((0..40_000).map(|_| noise()));
        long.extend((0..90_000).map(|i| (i % 251) as u8));
        for data in [vec![], vec![1], vec![0; 3], (0..=255).collect(), long] {
            let mut packed = Vec::new();
            deflate(&data, &mut packed);
            assert!(inflate(&packed) == data, "{} bytes", data.len());
        }
    }

    #[test]
    fn flat_images_shrink_and_bad_sizes_are_refused() {
        let png = encode_png(256, 256, &[90; 256 * 256 * 4]).unwrap();
        assert!(png.len() < 4096, "{}", png.len());
        assert!(encode_png(0, 1, &[]).is_none());
        assert!(encode_png(2, 2, &[0; 15]).is_none());
        assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
        assert_eq!(adler32(b"Wikipedia"), 0x11E6_0398);
    }
}
