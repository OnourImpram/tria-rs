//! Deliberately narrow, separately bounded typography path for the Web bridge.
//! Legacy native extrusion retains its original options and behavior.
use super::*;

const SOURCE_BYTES: usize = 8 * 1024 * 1024;
const OUTPUT_BYTES: usize = 16 * 1024 * 1024;
const TEXT_SCALARS: usize = 1024;
const SOURCE_GLYPH_POINTS: usize = 1024;
const GLYPH_ATTEMPTS: usize = 2048;
const TOTAL_ATTEMPTS: usize = 16384;
const MERGED_POINTS: usize = 1024;
const CONTOURS: usize = 128;
const WORK: usize = 8 * 1024 * 1024;
const SIZE_MIN: f64 = 0.01;
const SIZE_MAX: f64 = 100.0;

/// An admission or geometry failure in the deliberately limited Web text profile.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct WebTextError(&'static str);

impl fmt::Display for WebTextError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.0)
    }
}
impl std::error::Error for WebTextError {}
type WebResult<T> = Result<T, WebTextError>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Phase {
    Input,
    Flatten,
    Classify,
    Bridge,
    Ear,
    Output,
}
impl Phase {
    const fn reason(self) -> &'static str {
        match self {
            Self::Input => "text input work limit exceeded",
            Self::Flatten => "text flatten work limit exceeded",
            Self::Classify => "text classification work limit exceeded",
            Self::Bridge => "text hole bridge work limit exceeded",
            Self::Ear => "text ear clipping work limit exceeded",
            Self::Output => "text output work limit exceeded",
        }
    }
}

#[derive(Debug)]
struct Budget {
    left: usize,
    units: [usize; 6],
    pairs: usize,
    containment_edges: usize,
    attempted: usize,
}
impl Budget {
    const fn new(limit: usize) -> Self {
        Self {
            left: limit,
            units: [0; 6],
            pairs: 0,
            containment_edges: 0,
            attempted: 0,
        }
    }

    fn charge(&mut self, phase: Phase, units: usize) -> WebResult<()> {
        self.left = self
            .left
            .checked_sub(units)
            .ok_or(WebTextError(phase.reason()))?;
        self.units[phase as usize] += units;
        Ok(())
    }
}

fn be16(bytes: &[u8], offset: usize) -> WebResult<u16> {
    bytes
        .get(
            offset
                ..offset
                    .checked_add(2)
                    .ok_or(WebTextError("invalid font range"))?,
        )
        .and_then(|s| s.try_into().ok())
        .map(u16::from_be_bytes)
        .ok_or(WebTextError("invalid font table range"))
}
fn be32(bytes: &[u8], offset: usize) -> WebResult<u32> {
    bytes
        .get(
            offset
                ..offset
                    .checked_add(4)
                    .ok_or(WebTextError("invalid font range"))?,
        )
        .and_then(|s| s.try_into().ok())
        .map(u32::from_be_bytes)
        .ok_or(WebTextError("invalid font table range"))
}

struct FontGate<'a> {
    glyf: &'a [u8],
    loca: &'a [u8],
    glyphs: usize,
    units_per_em: u16,
    long_loca: bool,
}
impl<'a> FontGate<'a> {
    fn parse(bytes: &'a [u8], work: &mut Budget) -> WebResult<Self> {
        if bytes.get(..4) != Some(&[0, 1, 0, 0]) {
            return Err(WebTextError(
                "invalid font: standalone conventional TrueType glyf required",
            ));
        }
        let count = usize::from(be16(bytes, 4)?);
        if count == 0 || count > 128 {
            return Err(WebTextError("invalid font table count limit"));
        }
        let dir_end = 12 + 16 * count;
        if dir_end > bytes.len() {
            return Err(WebTextError("invalid font directory"));
        }
        let (mut glyf, mut loca, mut head, mut maxp, mut cmap, mut hhea, mut hmtx) =
            (None, None, None, None, None, None, None);
        for i in 0..count {
            work.charge(Phase::Input, 1)?;
            let at = 12 + 16 * i;
            let tag = &bytes[at..at + 4];
            let off = be32(bytes, at + 8)? as usize;
            let len = be32(bytes, at + 12)? as usize;
            let end = off
                .checked_add(len)
                .ok_or(WebTextError("invalid font table size"))?;
            let table = bytes
                .get(off..end)
                .ok_or(WebTextError("invalid font table range"))?;
            if len > 0 && off < dir_end {
                return Err(WebTextError("invalid font table overlaps directory"));
            }
            let slot = match tag {
                b"glyf" => &mut glyf,
                b"loca" => &mut loca,
                b"head" => &mut head,
                b"maxp" => &mut maxp,
                b"cmap" => &mut cmap,
                b"hhea" => &mut hhea,
                b"hmtx" => &mut hmtx,
                b"CFF " | b"CFF2" | b"fvar" | b"gvar" | b"avar" | b"HVAR" | b"VVAR" | b"MVAR"
                | b"cvar" => {
                    return Err(WebTextError(
                        "invalid font: variable or CFF outlines unsupported",
                    ));
                }
                _ => continue,
            };
            if slot.replace(table).is_some() {
                return Err(WebTextError("invalid font duplicate required table"));
            }
        }
        let glyf = glyf.ok_or(WebTextError("invalid font: missing glyf"))?;
        let loca = loca.ok_or(WebTextError("invalid font: missing loca"))?;
        let head = head.ok_or(WebTextError("invalid font: missing head"))?;
        let maxp = maxp.ok_or(WebTextError("invalid font: missing maxp"))?;
        let cmap = cmap.ok_or(WebTextError("invalid font: missing cmap"))?;
        let hhea = hhea.ok_or(WebTextError("invalid font: missing hhea"))?;
        let hmtx = hmtx.ok_or(WebTextError("invalid font: missing hmtx"))?;
        if head.len() < 54
            || !(16..=16384).contains(&be16(head, 18)?)
            || maxp.len() < 32
            || be32(maxp, 0)? != 0x0001_0000
            || hhea.len() < 36
        {
            return Err(WebTextError("invalid font metrics or maxp"));
        }
        // Conservative declaration limits also constrain what the outline
        // library may believe about global scratch maxima; actual selected
        // source-point/contour counts are independently validated below.
        if usize::from(be16(maxp, 6)?) > SOURCE_GLYPH_POINTS
            || usize::from(be16(maxp, 8)?) > CONTOURS
            || be16(maxp, 10)? > 4096
            || be16(maxp, 12)? > 512
        {
            return Err(WebTextError(
                "font declared glyph complexity limit exceeded",
            ));
        }
        if cmap.len() > 64 * 1024 || be16(cmap, 2)? > 16 {
            return Err(WebTextError("font cmap size limit exceeded"));
        }
        let long_loca = match be16(head, 50)? {
            0 => false,
            1 => true,
            _ => return Err(WebTextError("invalid font loca format")),
        };
        let glyphs = usize::from(be16(maxp, 4)?);
        let metrics = usize::from(be16(hhea, 34)?);
        if metrics == 0 || metrics > glyphs || hmtx.len() < 4 * metrics + 2 * (glyphs - metrics) {
            return Err(WebTextError("invalid font horizontal metrics size"));
        }
        let stride = if long_loca { 4 } else { 2 };
        if glyphs == 0 || loca.len() < (glyphs + 1) * stride {
            return Err(WebTextError("invalid font loca length"));
        }
        Ok(Self {
            glyf,
            loca,
            glyphs,
            units_per_em: be16(head, 18)?,
            long_loca,
        })
    }

    fn offset(&self, glyph: usize) -> WebResult<usize> {
        if self.long_loca {
            Ok(be32(self.loca, glyph * 4)? as usize)
        } else {
            Ok(usize::from(be16(self.loca, glyph * 2)?) * 2)
        }
    }

    // Admit only simple, bounded glyph records. This rejects selected composite
    // glyphs before the outline library can expand component recursion.
    fn glyph(&self, glyph: usize, work: &mut Budget) -> WebResult<()> {
        if glyph >= self.glyphs {
            return Err(WebTextError("invalid font glyph ID"));
        }
        let (start, end) = (self.offset(glyph)?, self.offset(glyph + 1)?);
        let record = self
            .glyf
            .get(start..end)
            .ok_or(WebTextError("invalid font glyf range"))?;
        if record.is_empty() {
            return Ok(());
        }
        if record.len() > 16 * 1024 {
            return Err(WebTextError("font glyph byte limit exceeded"));
        }
        let n = usize::from(be16(record, 0)?);
        if n > CONTOURS {
            return Err(WebTextError(
                "font glyph contour limit exceeded or composite glyph unsupported",
            ));
        }
        if n == 0 {
            return Ok(());
        }
        let mut previous = None;
        for i in 0..n {
            work.charge(Phase::Input, 1)?;
            let end = usize::from(be16(record, 10 + 2 * i)?);
            if previous.is_some_and(|p| end <= p) || end >= SOURCE_GLYPH_POINTS {
                return Err(WebTextError(
                    "font glyph source point limit exceeded or invalid contour",
                ));
            }
            previous = Some(end);
        }
        let points = previous.unwrap_or_default() + 1;
        // Validate repeated TrueType flags and coordinate lengths before drawing.
        let mut at = 10 + 2 * n;
        let instructions = usize::from(be16(record, at)?);
        if instructions > 4096 {
            return Err(WebTextError("font glyph instruction size limit exceeded"));
        }
        at += 2 + instructions;
        let (mut seen, mut x_bytes, mut y_bytes) = (0, 0, 0);
        while seen < points {
            work.charge(Phase::Input, 1)?;
            let flag = *record
                .get(at)
                .ok_or(WebTextError("invalid font glyph flags"))?;
            at += 1;
            let repeats = if flag & 8 != 0 {
                let r = usize::from(
                    *record
                        .get(at)
                        .ok_or(WebTextError("invalid font glyph flag repeat"))?,
                );
                at += 1;
                r + 1
            } else {
                1
            };
            seen += repeats;
            if seen > points {
                return Err(WebTextError("invalid font glyph flag point count"));
            }
            let width = |short, same| {
                if flag & short != 0 {
                    1
                } else if flag & same != 0 {
                    0
                } else {
                    2
                }
            };
            x_bytes += repeats * width(2, 16);
            y_bytes += repeats * width(4, 32);
        }
        if at + x_bytes + y_bytes > record.len() {
            return Err(WebTextError("invalid font glyph coordinates"));
        }
        Ok(())
    }
}

struct BoundedPen<'a> {
    pen: FlattenPen,
    scale: f32,
    budget: &'a mut Budget,
    glyph_attempts: usize,
    contour_attempts: usize,
    error: Option<WebTextError>,
}
impl BoundedPen<'_> {
    fn placed_point(&self, x: f32, y: f32) -> [f32; 2] {
        [
            x * self.scale + self.pen.offset[0],
            y * self.scale + self.pen.offset[1],
        ]
    }

    fn charge(&mut self) -> bool {
        if self.error.is_some() {
            return false;
        }
        if let Err(error) = self.budget.charge(Phase::Flatten, 1) {
            self.error = Some(error);
            return false;
        }
        true
    }
    fn point(&mut self, p: [f32; 2]) -> bool {
        if self.error.is_some() {
            return false;
        }
        if self.glyph_attempts >= GLYPH_ATTEMPTS || self.budget.attempted >= TOTAL_ATTEMPTS {
            self.error = Some(WebTextError("text flattened point limit exceeded"));
            return false;
        }
        if !self.charge() {
            return false;
        }
        self.glyph_attempts += 1;
        self.budget.attempted += 1;
        if !p.iter().all(|x| x.is_finite()) {
            self.error = Some(WebTextError("invalid font nonfinite outline point"));
            return false;
        }
        self.pen.push_point(p);
        true
    }
    fn finish(&mut self) {
        if self.charge() {
            self.pen.finish_contour();
        }
    }
}
impl OutlinePen for BoundedPen<'_> {
    fn move_to(&mut self, x: f32, y: f32) {
        if self.error.is_some() {
            return;
        }
        if self.contour_attempts >= CONTOURS {
            self.error = Some(WebTextError("font glyph contour limit exceeded"));
            return;
        }
        if !self.charge() {
            return;
        }
        self.contour_attempts += 1;
        self.finish();
        let p = self.placed_point(x, y);
        self.pen.cursor = p;
        self.point(p);
    }
    fn line_to(&mut self, x: f32, y: f32) {
        if self.error.is_some() {
            return;
        }
        let p = self.placed_point(x, y);
        self.pen.cursor = p;
        self.point(p);
    }
    fn quad_to(&mut self, cx: f32, cy: f32, x: f32, y: f32) {
        let p0 = self.pen.cursor;
        let p1 = self.placed_point(cx, cy);
        let p2 = self.placed_point(x, y);
        for i in 1..=6 {
            if !self.charge() {
                return;
            }
            let t = i as f32 / 6.0;
            let u = 1.0 - t;
            if !self.point([
                u * u * p0[0] + 2.0 * u * t * p1[0] + t * t * p2[0],
                u * u * p0[1] + 2.0 * u * t * p1[1] + t * t * p2[1],
            ]) {
                return;
            }
        }
        self.pen.cursor = p2;
    }
    fn curve_to(&mut self, _: f32, _: f32, _: f32, _: f32, _: f32, _: f32) {
        if self.error.is_none() {
            self.error = Some(WebTextError(
                "font cubic outline unsupported in Web glyf profile",
            ));
        }
    }
    fn close(&mut self) {
        self.finish();
    }
}

fn classify(contours: Vec<Contour>, work: &mut Budget) -> WebResult<Vec<ContourGroup>> {
    let n = contours.len();
    work.charge(Phase::Classify, 3 * n)?;
    let mut areas = Vec::with_capacity(n);
    for c in &contours {
        work.charge(Phase::Classify, c.len())?;
        areas.push(polygon_signed_area(c));
    }
    let mut depths = vec![0usize; n];
    let mut parents = vec![None; n];
    for i in 0..n {
        for j in 0..n {
            work.charge(Phase::Classify, 1)?;
            work.pairs += 1;
            if i == j || areas[j].abs() <= areas[i].abs() {
                continue;
            }
            work.charge(Phase::Classify, contours[j].len())?;
            work.containment_edges += contours[j].len();
            if point_in_polygon(contours[i][0], &contours[j]) {
                depths[i] += 1;
                if parents[i].is_none_or(|p: usize| areas[j].abs() < areas[p].abs()) {
                    parents[i] = Some(j);
                }
            }
        }
    }
    work.charge(Phase::Classify, n)?;
    let mut map = vec![None; n];
    let mut groups = Vec::new();
    for i in 0..n {
        work.charge(Phase::Classify, 1)?;
        if depths[i].is_multiple_of(2) {
            work.charge(Phase::Classify, 2 * contours[i].len())?;
            let mut c = contours[i].clone();
            if areas[i] < 0.0 {
                c.reverse();
            }
            map[i] = Some(groups.len());
            groups.push((c, Vec::new()));
        }
    }
    for i in 0..n {
        work.charge(Phase::Classify, 1)?;
        if !depths[i].is_multiple_of(2) {
            let target = parents[i]
                .and_then(|p| map[p])
                .ok_or(WebTextError("text invalid hole nesting"))?;
            work.charge(Phase::Classify, 2 * contours[i].len())?;
            let mut c = contours[i].clone();
            if areas[i] > 0.0 {
                c.reverse();
            }
            groups[target].1.push(c);
        }
    }
    Ok(groups)
}

fn bridge(outer: &Contour, holes: &[Contour], work: &mut Budget) -> WebResult<Contour> {
    // Check total merged length before even the first copy. Sort admitted
    // holes with a precharged quadratic upper bound, independent of std sorting internals.
    work.charge(Phase::Bridge, holes.len())?;
    let merged_len = holes
        .iter()
        .try_fold(outer.len(), |n, h| n.checked_add(h.len() + 2))
        .ok_or(WebTextError("text merged polygon limit exceeded"))?;
    if merged_len > MERGED_POINTS {
        return Err(WebTextError("text merged polygon limit exceeded"));
    }
    work.charge(Phase::Bridge, outer.len())?;
    let mut poly = outer.clone();
    work.charge(Phase::Bridge, holes.len() * holes.len() + holes.len())?;
    let mut order = Vec::with_capacity(holes.len());
    for (i, h) in holes.iter().enumerate() {
        work.charge(Phase::Bridge, h.len())?;
        let (idx, p) = h
            .iter()
            .enumerate()
            .max_by(|(_, a), (_, b)| a[0].total_cmp(&b[0]))
            .ok_or(WebTextError("text empty hole"))?;
        order.push((p[0], i, idx));
    }
    order.sort_by(|a, b| b.0.total_cmp(&a.0));
    for (_, i, ri) in order {
        let hole = &holes[i];
        // Existing bridge finder has one ray scan then at most one nearest/
        // reflex scan, each a constant bounded amount of predicate work.
        work.charge(Phase::Bridge, 8 * poly.len())?;
        let bi = find_visible_outer_vertex(&poly, hole[ri]);
        let len = poly.len() + hole.len() + 2;
        work.charge(Phase::Bridge, len)?;
        let mut m = Vec::with_capacity(len);
        m.extend_from_slice(&poly[..=bi]);
        for k in 0..hole.len() {
            m.push(hole[(ri + k) % hole.len()]);
        }
        m.push(hole[ri]);
        m.push(poly[bi]);
        m.extend_from_slice(&poly[bi + 1..]);
        poly = m;
    }
    Ok(poly)
}

fn ears(pts: &Contour, work: &mut Budget) -> WebResult<Vec<[u32; 3]>> {
    let n = pts.len();
    if !(3..=MERGED_POINTS).contains(&n) {
        return Err(WebTextError("text merged polygon limit exceeded"));
    }
    work.charge(Phase::Ear, 2 * n)?;
    let mut ring: Vec<usize> = (0..n).collect();
    let mut tris = Vec::with_capacity(n - 2);
    while ring.len() > 3 {
        work.charge(Phase::Ear, 1)?;
        let m = ring.len();
        let mut clipped = false;
        for i in 0..m {
            work.charge(Phase::Ear, 1)?;
            let (p, q, r) = (ring[(i + m - 1) % m], ring[i], ring[(i + 1) % m]);
            let (a, b, c) = (pts[p], pts[q], pts[r]);
            if cross2(a, b, c) <= 1e-9 {
                continue;
            }
            let mut contains = false;
            for &other in &ring {
                work.charge(Phase::Ear, 1)?;
                if other == p || other == q || other == r {
                    continue;
                }
                let v = pts[other];
                work.charge(Phase::Ear, 3)?;
                if dist_sq(v, a) < 1e-10 || dist_sq(v, b) < 1e-10 || dist_sq(v, c) < 1e-10 {
                    continue;
                }
                work.charge(Phase::Ear, 3)?;
                if point_in_triangle_2d(v, a, b, c) {
                    contains = true;
                    break;
                }
            }
            if !contains {
                work.charge(Phase::Ear, m - i)?;
                tris.push([p as u32, q as u32, r as u32]);
                ring.remove(i);
                clipped = true;
                break;
            }
        }
        if !clipped {
            // Only collinear/degenerate cases may be dropped; never accept
            // partial triangulation or an arbitrary concave relaxation.
            for i in 0..m {
                work.charge(Phase::Ear, 1)?;
                let (p, q, r) = (ring[(i + m - 1) % m], ring[i], ring[(i + 1) % m]);
                if cross2(pts[p], pts[q], pts[r]).abs() <= 1e-9 {
                    work.charge(Phase::Ear, m - i)?;
                    ring.remove(i);
                    clipped = true;
                    break;
                }
            }
        }
        if !clipped {
            return Err(WebTextError("text polygon triangulation failed"));
        }
    }
    work.charge(Phase::Ear, 1)?;
    let (a, b, c) = (ring[0], ring[1], ring[2]);
    if cross2(pts[a], pts[b], pts[c]) > 1e-9 {
        tris.push([a as u32, b as u32, c as u32]);
    } else {
        return Err(WebTextError("text polygon triangulation degenerate finish"));
    }
    Ok(tris)
}

struct Prepared {
    outer: Contour,
    holes: Vec<Contour>,
    merged: Contour,
    tris: Vec<[u32; 3]>,
}

/// Extrude caller-owned standalone conventional TrueType simple glyphs in a
/// deliberately limited Web profile. Numeric arguments are checked before
/// narrowing: size 0.01..=100, depth 0..=size, bevel fields must be zero.
/// Source 8 MiB, text 1024 Unicode scalars, mesh payload <=16 MiB.
/// The internal work meter covers engine-controlled operations, not execution
/// time or the outline dependency's internal parser operations.
pub fn extrude_web_text(
    font: &[u8],
    text: &str,
    options: &[f64],
    max_bytes: f64,
) -> WebResult<MeshData> {
    bounded(font, text, options, max_bytes, &mut Budget::new(WORK))
}

fn bounded(
    font: &[u8],
    text: &str,
    options: &[f64],
    max_bytes: f64,
    work: &mut Budget,
) -> WebResult<MeshData> {
    if font.len() > SOURCE_BYTES {
        return Err(WebTextError("font source byte limit exceeded"));
    }
    if text.len() > 4 * TEXT_SCALARS || text.chars().take(TEXT_SCALARS + 1).count() > TEXT_SCALARS {
        return Err(WebTextError("text scalar length limit exceeded"));
    }
    let &[size, depth, bevel, segments] = options else {
        return Err(WebTextError("invalid text options length"));
    };
    if !size.is_finite() || !(SIZE_MIN..=SIZE_MAX).contains(&size) {
        return Err(WebTextError("text size out of range"));
    }
    if !depth.is_finite() || depth < 0.0 || depth > size || (depth > 0.0 && depth < 1e-5) {
        return Err(WebTextError("text depth out of range"));
    }
    if bevel != 0.0 || segments != 0.0 {
        return Err(WebTextError("text bevel unsupported"));
    }
    if !max_bytes.is_finite()
        || max_bytes.fract() != 0.0
        || !(1.0..=OUTPUT_BYTES as f64).contains(&max_bytes)
    {
        return Err(WebTextError("text output maxBytes out of range"));
    }
    let (size, depth, max_bytes) = (size as f32, depth as f32, max_bytes as usize);
    let gate = FontGate::parse(font, work)?;
    let font = FontRef::new(font).map_err(|_| WebTextError("invalid font parse"))?;
    let loc = LocationRef::default();
    // A world-space em size is not a pixel size. Scaled TrueType outlines
    // quantize at 26.6 precision even without hinting. Read design units,
    // then scale coordinates and layout metrics explicitly in world space.
    let scale = size / f32::from(gate.units_per_em);
    let design_size = Size::unscaled();
    let charmap = font.charmap();
    let outlines = font.outline_glyphs();
    let metrics = font.metrics(design_size, loc);
    let glyph_metrics = font.glyph_metrics(design_size, loc);
    let line_step = ((metrics.ascent - metrics.descent + metrics.leading) * scale).max(size) * 1.25;
    if !line_step.is_finite() {
        return Err(WebTextError("invalid font line metrics"));
    }
    let (mut x, mut y) = (0.0f32, 0.0f32);
    let mut groups = Vec::new();
    for ch in text.chars() {
        work.charge(Phase::Input, 1)?;
        if ch == '\n' {
            x = 0.0;
            y -= line_step;
            continue;
        }
        if ch == '\r' {
            continue;
        }
        let gid = charmap
            .map(ch)
            .ok_or(WebTextError("font does not contain requested text glyph"))?;
        gate.glyph(gid.to_u32() as usize, work)?;
        let advance = glyph_metrics
            .advance_width(gid)
            .ok_or(WebTextError("invalid font glyph advance"))?
            * scale;
        if !advance.is_finite() {
            return Err(WebTextError("invalid font glyph advance"));
        }
        if let Some(outline) = outlines.get(gid) {
            let mut pen = BoundedPen {
                pen: FlattenPen {
                    segments: 6,
                    offset: [x, y],
                    current: Vec::new(),
                    contours: Vec::new(),
                    cursor: [0.0, 0.0],
                },
                scale,
                budget: work,
                glyph_attempts: 0,
                contour_attempts: 0,
                error: None,
            };
            let drawn = outline.draw(DrawSettings::unhinted(design_size, loc), &mut pen);
            pen.finish();
            if let Some(error) = pen.error {
                return Err(error);
            }
            drawn.map_err(|_| WebTextError("invalid font glyph outline draw"))?;
            let mut contours = Vec::new();
            for c in pen.pen.contours {
                work.charge(Phase::Classify, c.len())?;
                if c.len() >= 3 && polygon_signed_area(&c).abs() > 1e-8 {
                    contours.push(c);
                }
            }
            groups.extend(classify(contours, work)?);
        }
        x += advance;
        if !x.is_finite() || !y.is_finite() {
            return Err(WebTextError("text glyph placement overflow"));
        }
    }
    if groups.is_empty() {
        return Err(WebTextError("text produced no visible glyph geometry"));
    }
    let mut prepared = Vec::new();
    let (mut vc, mut ic) = (0usize, 0usize);
    let (mut min, mut max) = ([f32::INFINITY; 2], [f32::NEG_INFINITY; 2]);
    for (outer, holes) in groups {
        let merged = bridge(&outer, &holes, work)?;
        let tris = ears(&merged, work)?;
        work.charge(Phase::Output, outer.len() + 3 * tris.len() + merged.len())?;
        // Independently verify signed cap area, rejecting partial or invalid output.
        let twice_area = |a: [f32; 2], b: [f32; 2], c: [f32; 2]| {
            let (ax, ay) = (f64::from(a[0]), f64::from(a[1]));
            (f64::from(b[0]) - ax) * (f64::from(c[1]) - ay)
                - (f64::from(b[1]) - ay) * (f64::from(c[0]) - ax)
        };
        // Use a translated f64 sum to avoid cancellation across long text.
        let target: f64 = (0..merged.len())
            .map(|i| twice_area(merged[0], merged[i], merged[(i + 1) % merged.len()]) * 0.5)
            .sum();
        let actual: f64 = tris
            .iter()
            .map(|&[a, b, c]| {
                twice_area(merged[a as usize], merged[b as usize], merged[c as usize]) * 0.5
            })
            .sum();
        if !target.is_finite()
            || !actual.is_finite()
            || (target - actual).abs() > target.abs() * 1e-4 + 1e-6
        {
            return Err(WebTextError("text cap area mismatch"));
        }
        for p in &outer {
            for j in 0..2 {
                min[j] = min[j].min(p[j]);
                max[j] = max[j].max(p[j]);
            }
        }
        let layers = if depth == 0.0 { 1 } else { 2 };
        let mut edges = 0;
        if layers == 2 {
            for c in std::iter::once(&outer).chain(holes.iter()) {
                work.charge(Phase::Output, c.len())?;
                for i in 0..c.len() {
                    if dist_sq(c[i], c[(i + 1) % c.len()]).sqrt() >= 1e-7 {
                        edges += 1;
                    }
                }
            }
        }
        vc = vc
            .checked_add(merged.len() * layers + 4 * edges)
            .ok_or(WebTextError("text mesh output budget overflow"))?;
        ic = ic
            .checked_add(3 * tris.len() * layers + 6 * edges)
            .ok_or(WebTextError("text mesh output budget overflow"))?;
        let bytes = vc
            .checked_mul(std::mem::size_of::<Vertex>())
            .and_then(|v| ic.checked_mul(4).and_then(|i| v.checked_add(i)))
            .ok_or(WebTextError("text mesh output maxBytes overflow"))?;
        if bytes > max_bytes {
            return Err(WebTextError("text mesh output maxBytes limit exceeded"));
        }
        prepared.push(Prepared {
            outer,
            holes,
            merged,
            tris,
        });
    }
    // Reserve mesh buffers only after every group and exact represented payload
    // has passed all checked counts and the cumulative work budget.
    work.charge(
        Phase::Output,
        vc.checked_add(ic)
            .and_then(|n| n.checked_mul(3))
            .ok_or(WebTextError("text output work limit exceeded"))?,
    )?;
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    vertices
        .try_reserve_exact(vc)
        .map_err(|_| WebTextError("text output vertex allocation failed"))?;
    indices
        .try_reserve_exact(ic)
        .map_err(|_| WebTextError("text output index allocation failed"))?;
    let span = [(max[0] - min[0]).max(1e-5), (max[1] - min[1]).max(1e-5)];
    let half = depth * 0.5;
    for g in prepared {
        let base = vertices.len() as u32;
        for &p in &g.merged {
            vertices.push(Vertex {
                position: Vec3::new(p[0], p[1], half),
                normal: Vec3::Z,
                uv: [(p[0] - min[0]) / span[0], (p[1] - min[1]) / span[1]],
            });
        }
        for &[a, b, c] in &g.tris {
            indices.extend_from_slice(&[base + a, base + b, base + c]);
        }
        if depth > 0.0 {
            let base = vertices.len() as u32;
            for &p in &g.merged {
                vertices.push(Vertex {
                    position: Vec3::new(p[0], p[1], -half),
                    normal: -Vec3::Z,
                    uv: [(p[0] - min[0]) / span[0], (p[1] - min[1]) / span[1]],
                });
            }
            for &[a, b, c] in &g.tris {
                indices.extend_from_slice(&[base + a, base + c, base + b]);
            }
            for c in std::iter::once(&g.outer).chain(g.holes.iter()) {
                extrude_contour_wall(
                    c,
                    -half,
                    half,
                    0.0,
                    0,
                    min,
                    span,
                    &mut vertices,
                    &mut indices,
                );
            }
        }
    }
    if vertices.len() != vc || indices.len() != ic || indices.is_empty() {
        return Err(WebTextError("text mesh output count mismatch"));
    }
    MeshData::from_vertices(vertices, indices)
        .map_err(|_| WebTextError("invalid text mesh geometry"))
}

#[cfg(test)]
#[path = "web_tests.rs"]
mod tests;
