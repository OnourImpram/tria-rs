//! Pure-Rust, zero-`unsafe` 3D extruded typography geometry built on Google Fonts `skrifa`.
//!
//! Converts TrueType (`glyf`) and OpenType (`CFF`/`CFF2`) font outlines into watertight
//! 3D [`tria_geometry::MeshData`] with outer/hole nesting classification, hole-bridging
//! ear-clipping triangulation, front/back caps, outward-normal side walls, and optional bevels.

use std::fmt;

mod web;
pub use web::{WebTextError, extrude_web_text};

use skrifa::{
    FontRef, MetadataProvider,
    instance::{LocationRef, Size},
    outline::{DrawError, DrawSettings, OutlinePen},
};
use tria_geometry::{MeshData, Vertex};
use tria_math::Vec3;

/// Configuration parameters for [`extrude_text`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TextOptions {
    /// Em-square font height in world units (`> 0.0`, default `1.0`).
    pub size: f32,
    /// Total extrusion thickness along the Z axis (`>= 0.0`, default `0.2`).
    pub depth: f32,
    /// Tessellation segments per quadratic or cubic Bezier curve (`1..=64`, default `6`).
    pub curve_segments: u32,
    /// Optional chamfer bevel inset along Z and XY (`>= 0.0`, default `0.0`).
    pub bevel_size: f32,
    /// Number of bevel rings when `bevel_size > 0.0` (`0..=8`, default `0`).
    pub bevel_segments: u32,
    /// Line-height multiplier for multi-line strings separated by `\n` (`> 0.0`, default `1.25`).
    pub line_height: f32,
    /// Additional horizontal advance added after each glyph in world units (default `0.0`).
    pub letter_spacing: f32,
}

impl Default for TextOptions {
    fn default() -> Self {
        Self {
            size: 1.0,
            depth: 0.2,
            curve_segments: 6,
            bevel_size: 0.0,
            bevel_segments: 0,
            line_height: 1.25,
            letter_spacing: 0.0,
        }
    }
}

/// Errors produced when parsing a font or extruding 3D typography geometry.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum TextError {
    /// Font binary could not be parsed by `skrifa`.
    InvalidFont(String),
    /// One or more [`TextOptions`] fields were non-finite or out of range.
    InvalidOptions(&'static str),
    /// Input text contained no visible glyph geometry.
    EmptyGeometry,
    /// The outlines have more points than one mesh can hold.
    TooLong,
    /// One shape of this character has more points than can be triangulated in a sensible time.
    GlyphTooComplex(char),
    /// Constructed mesh failed [`tria_geometry::MeshData`] invariants.
    Geometry(String),
}

/// Points in all outlines together. Caps, walls and bevels use several vertices for each.
const MAX_OUTLINE_POINTS: usize = 1 << 19;

/// Points of one outer contour and its holes. Ear clipping takes quadratic time.
const MAX_SHAPE_POINTS: usize = 1 << 15;

impl fmt::Display for TextError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidFont(msg) => write!(f, "invalid font: {msg}"),
            Self::InvalidOptions(msg) => write!(f, "invalid text options: {msg}"),
            Self::EmptyGeometry => f.write_str("text produced no visible glyph geometry"),
            Self::TooLong => write!(
                f,
                "text outlines need more than {MAX_OUTLINE_POINTS} points: split the text or \
                 lower curve_segments"
            ),
            Self::GlyphTooComplex(glyph) => write!(
                f,
                "one shape of the glyph {glyph:?} has more than {MAX_SHAPE_POINTS} points: lower \
                 curve_segments or use a font with a simpler outline"
            ),
            Self::Geometry(msg) => write!(f, "text mesh error: {msg}"),
        }
    }
}

impl std::error::Error for TextError {}

/// Extrudes `text` using the OpenType/TrueType font bytes into a 3D [`MeshData`].
///
/// Front cap sits at `z = +depth / 2`, back cap at `z = -depth / 2`. Glyph outlines are
/// classified by point-in-polygon nesting depth so both TrueType (CW outer) and CFF
/// (CCW outer) contours produce consistent outward normals and preserved holes (e.g. `'O'`).
pub fn extrude_text(
    font_bytes: &[u8],
    text: &str,
    opts: TextOptions,
) -> Result<MeshData, TextError> {
    if !opts.size.is_finite() || opts.size <= 0.0 {
        return Err(TextError::InvalidOptions("size must be finite and > 0"));
    }
    if !opts.depth.is_finite() || opts.depth < 0.0 {
        return Err(TextError::InvalidOptions("depth must be finite and >= 0"));
    }
    if opts.curve_segments == 0 || opts.curve_segments > 64 {
        return Err(TextError::InvalidOptions(
            "curve_segments must be in 1..=64",
        ));
    }
    if !opts.bevel_size.is_finite() || opts.bevel_size < 0.0 {
        return Err(TextError::InvalidOptions(
            "bevel_size must be finite and >= 0",
        ));
    }
    if opts.bevel_segments > 8 {
        return Err(TextError::InvalidOptions("bevel_segments must be <= 8"));
    }
    if !opts.line_height.is_finite() || opts.line_height <= 0.0 {
        return Err(TextError::InvalidOptions(
            "line_height must be finite and > 0",
        ));
    }
    if !opts.letter_spacing.is_finite() {
        return Err(TextError::InvalidOptions("letter_spacing must be finite"));
    }

    let font = FontRef::new(font_bytes).map_err(|e| TextError::InvalidFont(e.to_string()))?;
    let charmap = font.charmap();
    let size = Size::new(opts.size);
    let loc = LocationRef::default();
    let font_metrics = font.metrics(size, loc);
    let glyph_metrics = font.glyph_metrics(size, loc);
    let outlines = font.outline_glyphs();

    let line_step = (font_metrics.ascent - font_metrics.descent + font_metrics.leading)
        .max(opts.size)
        * opts.line_height;

    // Holes belong to the glyph around them, so each glyph is sorted out by itself.
    let mut groups: Vec<ContourGroup> = Vec::new();
    let mut points = 0;
    let mut pen_x = 0.0_f32;
    let mut pen_y = 0.0_f32;

    for ch in text.chars() {
        if ch == '\n' {
            pen_x = 0.0;
            pen_y -= line_step;
            continue;
        }
        if ch == '\r' {
            continue;
        }
        let gid = charmap.map(ch).unwrap_or_default();
        let advance = glyph_metrics.advance_width(gid).unwrap_or(opts.size * 0.5);
        if let Some(outline) = outlines.get(gid) {
            let mut pen = FlattenPen {
                segments: opts.curve_segments,
                offset: [pen_x, pen_y],
                current: Vec::new(),
                contours: Vec::new(),
                cursor: [0.0, 0.0],
            };
            let drawn = outline.draw(DrawSettings::unhinted(size, loc), &mut pen);
            if matches!(drawn, Err(DrawError::TooManyPoints(_))) {
                return Err(TextError::GlyphTooComplex(ch));
            }
            pen.finish_contour();
            let solid = |c: &Contour| c.len() >= 3 && polygon_signed_area(c).abs() > 1e-8;
            pen.contours.retain(solid);
            if pen.contours.iter().any(|c| c.len() > MAX_SHAPE_POINTS) {
                return Err(TextError::GlyphTooComplex(ch));
            }
            points += pen.contours.iter().map(Vec::len).sum::<usize>();
            if points > MAX_OUTLINE_POINTS {
                return Err(TextError::TooLong);
            }
            let shapes = classify_outer_and_holes(pen.contours);
            let size = |(outer, holes): &ContourGroup| {
                outer.len() + holes.iter().map(Vec::len).sum::<usize>()
            };
            if shapes.iter().any(|shape| size(shape) > MAX_SHAPE_POINTS) {
                return Err(TextError::GlyphTooComplex(ch));
            }
            groups.extend(shapes);
        }
        pen_x += advance + opts.letter_spacing;
    }

    if groups.is_empty() {
        return Err(TextError::EmptyGeometry);
    }

    // Compute overall 2D bounds for clean UV normalization
    let mut min_xy = [f32::INFINITY; 2];
    let mut max_xy = [f32::NEG_INFINITY; 2];
    for (outer, _) in &groups {
        for p in outer {
            min_xy[0] = min_xy[0].min(p[0]);
            min_xy[1] = min_xy[1].min(p[1]);
            max_xy[0] = max_xy[0].max(p[0]);
            max_xy[1] = max_xy[1].max(p[1]);
        }
    }
    let span_x = (max_xy[0] - min_xy[0]).max(1e-5);
    let span_y = (max_xy[1] - min_xy[1]).max(1e-5);

    let mut vertices = Vec::<Vertex>::new();
    let mut indices = Vec::<u32>::new();
    let half_z = opts.depth * 0.5;
    let bevel_steps = if opts.bevel_size > 1e-5 && opts.bevel_segments > 0 {
        opts.bevel_segments
    } else {
        0
    };
    let bevel_z = if bevel_steps > 0 {
        opts.bevel_size.min(half_z.max(opts.bevel_size))
    } else {
        0.0
    };

    for (outer, holes) in &groups {
        let merged = bridge_holes(outer, holes);
        let tris = ear_clip_triangulate(&merged);

        // Front cap (+Z)
        let front_z = half_z + bevel_z;
        let front_base = vertices.len() as u32;
        for &p in &merged {
            vertices.push(Vertex {
                position: Vec3::new(p[0], p[1], front_z),
                normal: Vec3::Z,
                uv: [(p[0] - min_xy[0]) / span_x, (p[1] - min_xy[1]) / span_y],
            });
        }
        for [a, b, c] in &tris {
            indices.extend_from_slice(&[front_base + *a, front_base + *b, front_base + *c]);
        }

        // Back cap (-Z, reversed winding)
        if opts.depth > 1e-6 || bevel_steps > 0 {
            let back_z = -(half_z + bevel_z);
            let back_base = vertices.len() as u32;
            for &p in &merged {
                vertices.push(Vertex {
                    position: Vec3::new(p[0], p[1], back_z),
                    normal: -Vec3::Z,
                    uv: [(p[0] - min_xy[0]) / span_x, (p[1] - min_xy[1]) / span_y],
                });
            }
            for [a, b, c] in &tris {
                indices.extend_from_slice(&[back_base + *a, back_base + *c, back_base + *b]);
            }

            // Side walls for outer (CCW) and holes (CW)
            for contour in std::iter::once(outer).chain(holes.iter()) {
                extrude_contour_wall(
                    contour,
                    back_z,
                    front_z,
                    opts.bevel_size,
                    bevel_steps,
                    min_xy,
                    [span_x, span_y],
                    &mut vertices,
                    &mut indices,
                );
            }
        }
    }

    if indices.is_empty() {
        return Err(TextError::EmptyGeometry);
    }

    MeshData::from_vertices(vertices, indices).map_err(|e| TextError::Geometry(format!("{e:?}")))
}

struct FlattenPen {
    segments: u32,
    offset: [f32; 2],
    current: Vec<[f32; 2]>,
    contours: Vec<Vec<[f32; 2]>>,
    cursor: [f32; 2],
}

impl FlattenPen {
    fn push_point(&mut self, p: [f32; 2]) {
        if let Some(&last) = self.current.last() {
            let dx = p[0] - last[0];
            let dy = p[1] - last[1];
            if dx * dx + dy * dy < 1e-10 {
                return;
            }
        }
        self.current.push(p);
    }

    fn finish_contour(&mut self) {
        if self.current.len() >= 2 {
            let first = self.current[0];
            let last = *self.current.last().unwrap();
            let dx = first[0] - last[0];
            let dy = first[1] - last[1];
            if dx * dx + dy * dy < 1e-10 {
                self.current.pop();
            }
        }
        if self.current.len() >= 3 {
            self.contours.push(std::mem::take(&mut self.current));
        } else {
            self.current.clear();
        }
    }
}

impl OutlinePen for FlattenPen {
    fn move_to(&mut self, x: f32, y: f32) {
        self.finish_contour();
        let p = [x + self.offset[0], y + self.offset[1]];
        self.cursor = p;
        self.push_point(p);
    }

    fn line_to(&mut self, x: f32, y: f32) {
        let p = [x + self.offset[0], y + self.offset[1]];
        self.cursor = p;
        self.push_point(p);
    }

    fn quad_to(&mut self, cx0: f32, cy0: f32, x: f32, y: f32) {
        let p0 = self.cursor;
        let p1 = [cx0 + self.offset[0], cy0 + self.offset[1]];
        let p2 = [x + self.offset[0], y + self.offset[1]];
        let n = self.segments;
        for i in 1..=n {
            let t = i as f32 / n as f32;
            let u = 1.0 - t;
            let px = u * u * p0[0] + 2.0 * u * t * p1[0] + t * t * p2[0];
            let py = u * u * p0[1] + 2.0 * u * t * p1[1] + t * t * p2[1];
            self.push_point([px, py]);
        }
        self.cursor = p2;
    }

    fn curve_to(&mut self, cx0: f32, cy0: f32, cx1: f32, cy1: f32, x: f32, y: f32) {
        let p0 = self.cursor;
        let p1 = [cx0 + self.offset[0], cy0 + self.offset[1]];
        let p2 = [cx1 + self.offset[0], cy1 + self.offset[1]];
        let p3 = [x + self.offset[0], y + self.offset[1]];
        let n = self.segments;
        for i in 1..=n {
            let t = i as f32 / n as f32;
            let u = 1.0 - t;
            let u2 = u * u;
            let t2 = t * t;
            let px = u2 * u * p0[0] + 3.0 * u2 * t * p1[0] + 3.0 * u * t2 * p2[0] + t2 * t * p3[0];
            let py = u2 * u * p0[1] + 3.0 * u2 * t * p1[1] + 3.0 * u * t2 * p2[1] + t2 * t * p3[1];
            self.push_point([px, py]);
        }
        self.cursor = p3;
    }

    fn close(&mut self) {
        self.finish_contour();
    }
}

fn polygon_signed_area(pts: &[[f32; 2]]) -> f32 {
    let n = pts.len();
    if n < 3 {
        return 0.0;
    }
    let mut sum = 0.0_f32;
    for i in 0..n {
        let a = pts[i];
        let b = pts[(i + 1) % n];
        sum += a[0] * b[1] - b[0] * a[1];
    }
    sum * 0.5
}

fn point_in_polygon(p: [f32; 2], poly: &[[f32; 2]]) -> bool {
    let n = poly.len();
    let mut inside = false;
    let mut j = n.saturating_sub(1);
    for i in 0..n {
        let a = poly[i];
        let b = poly[j];
        let intersects = ((a[1] > p[1]) != (b[1] > p[1]))
            && (p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1] + 1e-18) + a[0]);
        if intersects {
            inside = !inside;
        }
        j = i;
    }
    inside
}

type Contour = Vec<[f32; 2]>;
type ContourGroup = (Contour, Vec<Contour>);

/// Classifies arbitrary closed contours into `(outer_ccw, Vec<hole_cw>)` pairs using
/// geometric containment depth (independent of TrueType CW vs CFF CCW winding conventions).
fn classify_outer_and_holes(contours: Vec<Contour>) -> Vec<ContourGroup> {
    let n = contours.len();
    let areas: Vec<f32> = contours
        .iter()
        .map(|c| polygon_signed_area(c).abs())
        .collect();

    // For each contour, find all strictly larger contours containing its first vertex
    let mut parents: Vec<Option<usize>> = vec![None; n];
    let mut depths: Vec<usize> = vec![0; n];
    for i in 0..n {
        let probe = contours[i][0];
        let mut containing = Vec::new();
        for j in 0..n {
            if i != j && areas[j] > areas[i] && point_in_polygon(probe, &contours[j]) {
                containing.push(j);
            }
        }
        depths[i] = containing.len();
        // Immediate parent is the smallest-area containing contour
        parents[i] = containing
            .into_iter()
            .min_by(|&a, &b| areas[a].total_cmp(&areas[b]));
    }

    let mut outer_map: Vec<Option<usize>> = vec![None; n];
    let mut groups: Vec<ContourGroup> = Vec::new();
    for i in 0..n {
        if depths[i].is_multiple_of(2) {
            let mut outer = contours[i].clone();
            if polygon_signed_area(&outer) < 0.0 {
                outer.reverse();
            }
            outer_map[i] = Some(groups.len());
            groups.push((outer, Vec::new()));
        }
    }
    for i in 0..n {
        if !depths[i].is_multiple_of(2) {
            let mut hole = contours[i].clone();
            if polygon_signed_area(&hole) > 0.0 {
                hole.reverse();
            }
            if let Some(parent_idx) = parents[i]
                && let Some(group_idx) = outer_map[parent_idx]
            {
                groups[group_idx].1.push(hole);
            }
        }
    }
    groups
}

/// Bridges CW holes into a CCW outer polygon using Eberly's mutually-visible horizontal ray bridge.
fn bridge_holes(outer: &[[f32; 2]], holes: &[Contour]) -> Contour {
    let mut poly = outer.to_vec();
    if holes.is_empty() {
        return poly;
    }

    // Process holes in descending order of their rightmost vertex X
    let mut hole_order: Vec<(f32, usize, usize)> = holes
        .iter()
        .enumerate()
        .map(|(hi, h)| {
            let (rm_idx, rm_p) = h
                .iter()
                .enumerate()
                .max_by(|(_, a), (_, b)| a[0].total_cmp(&b[0]))
                .unwrap();
            (rm_p[0], hi, rm_idx)
        })
        .collect();
    hole_order.sort_by(|a, b| b.0.total_cmp(&a.0));

    for (_, hi, rm_idx) in hole_order {
        let hole = &holes[hi];
        let m = hole[rm_idx];
        let bridge_idx = find_visible_outer_vertex(&poly, m);

        let mut merged = Vec::with_capacity(poly.len() + hole.len() + 2);
        merged.extend_from_slice(&poly[..=bridge_idx]);
        for k in 0..hole.len() {
            merged.push(hole[(rm_idx + k) % hole.len()]);
        }
        merged.push(hole[rm_idx]);
        merged.push(poly[bridge_idx]);
        merged.extend_from_slice(&poly[bridge_idx + 1..]);
        poly = merged;
    }

    poly
}

fn find_visible_outer_vertex(poly: &[[f32; 2]], m: [f32; 2]) -> usize {
    let n = poly.len();
    let mut best_x = f32::INFINITY;
    let mut best_edge_start = 0usize;
    let mut hit_point = poly[0];
    let mut found_ray = false;

    for i in 0..n {
        let a = poly[i];
        let b = poly[(i + 1) % n];
        // Consider edges crossing horizontal ray y = m.y to the right of m.x
        let y_min = a[1].min(b[1]);
        let y_max = a[1].max(b[1]);
        if m[1] >= y_min && m[1] <= y_max && (b[1] - a[1]).abs() > 1e-10 {
            let t = (m[1] - a[1]) / (b[1] - a[1]);
            let ix = a[0] + t * (b[0] - a[0]);
            if ix >= m[0] - 1e-6 && ix < best_x {
                best_x = ix;
                best_edge_start = i;
                hit_point = [ix, m[1]];
                found_ray = true;
            }
        }
    }

    if !found_ray {
        // Fallback: nearest vertex to the right (or globally nearest)
        return (0..n)
            .min_by(|&a, &b| {
                let da = dist_sq(poly[a], m);
                let db = dist_sq(poly[b], m);
                da.total_cmp(&db)
            })
            .unwrap_or(0);
    }

    let a_idx = best_edge_start;
    let b_idx = (best_edge_start + 1) % n;
    let mut p_idx = if poly[a_idx][0] >= poly[b_idx][0] {
        a_idx
    } else {
        b_idx
    };

    // Check if any reflex vertex lies strictly inside triangle (m, hit_point, poly[p_idx])
    let mut best_angle = f32::INFINITY;
    let mut best_dist = f32::INFINITY;
    let mut reflex_candidate = None;
    let p = poly[p_idx];
    for i in 0..n {
        if i == p_idx {
            continue;
        }
        let v = poly[i];
        if point_in_triangle_2d(v, m, hit_point, p) {
            let prev = poly[(i + n - 1) % n];
            let next = poly[(i + 1) % n];
            if cross2(prev, v, next) < 0.0 {
                let dx = v[0] - m[0];
                let dy = (v[1] - m[1]).abs();
                let ang = dy.atan2(dx.max(1e-8));
                let d2 = dist_sq(v, m);
                if ang < best_angle - 1e-6 || ((ang - best_angle).abs() <= 1e-6 && d2 < best_dist) {
                    best_angle = ang;
                    best_dist = d2;
                    reflex_candidate = Some(i);
                }
            }
        }
    }
    if let Some(rc) = reflex_candidate {
        p_idx = rc;
    }
    p_idx
}

fn dist_sq(a: [f32; 2], b: [f32; 2]) -> f32 {
    let dx = a[0] - b[0];
    let dy = a[1] - b[1];
    dx * dx + dy * dy
}

fn cross2(a: [f32; 2], b: [f32; 2], c: [f32; 2]) -> f32 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

fn point_in_triangle_2d(p: [f32; 2], a: [f32; 2], b: [f32; 2], c: [f32; 2]) -> bool {
    let d1 = cross2(a, b, p);
    let d2 = cross2(b, c, p);
    let d3 = cross2(c, a, p);
    let has_neg = d1 < -1e-7 || d2 < -1e-7 || d3 < -1e-7;
    let has_pos = d1 > 1e-7 || d2 > 1e-7 || d3 > 1e-7;
    !(has_neg && has_pos)
}

/// Ear-clipping triangulation of a CCW simple (or hole-bridged) 2D polygon.
fn ear_clip_triangulate(pts: &[[f32; 2]]) -> Vec<[u32; 3]> {
    let n = pts.len();
    if n < 3 {
        return Vec::new();
    }
    let mut ring: Vec<usize> = (0..n).collect();
    let mut tris = Vec::with_capacity(n.saturating_sub(2));
    let mut guard = n * n + 8;

    while ring.len() > 3 && guard > 0 {
        guard -= 1;
        let m = ring.len();
        let mut clipped = false;
        for i in 0..m {
            let prev = ring[(i + m - 1) % m];
            let curr = ring[i];
            let next = ring[(i + 1) % m];
            let a = pts[prev];
            let b = pts[curr];
            let c = pts[next];
            if cross2(a, b, c) <= 1e-9 {
                continue;
            }
            let mut contains_other = false;
            for &other in &ring {
                if other == prev || other == curr || other == next {
                    continue;
                }
                let p = pts[other];
                if dist_sq(p, a) < 1e-10 || dist_sq(p, b) < 1e-10 || dist_sq(p, c) < 1e-10 {
                    continue;
                }
                if point_in_triangle_2d(p, a, b, c) {
                    contains_other = true;
                    break;
                }
            }
            if !contains_other {
                tris.push([prev as u32, curr as u32, next as u32]);
                ring.remove(i);
                clipped = true;
                break;
            }
        }
        if !clipped {
            // Relaxed pass for collinear/degenerate bridged edges
            for i in 0..m {
                let prev = ring[(i + m - 1) % m];
                let curr = ring[i];
                let next = ring[(i + 1) % m];
                if cross2(pts[prev], pts[curr], pts[next]) >= -1e-7 {
                    if cross2(pts[prev], pts[curr], pts[next]) > 1e-9 {
                        tris.push([prev as u32, curr as u32, next as u32]);
                    }
                    ring.remove(i);
                    clipped = true;
                    break;
                }
            }
            if !clipped {
                break;
            }
        }
    }

    if ring.len() == 3 && cross2(pts[ring[0]], pts[ring[1]], pts[ring[2]]).abs() > 1e-9 {
        let (a, b, c) = if cross2(pts[ring[0]], pts[ring[1]], pts[ring[2]]) >= 0.0 {
            (ring[0], ring[1], ring[2])
        } else {
            (ring[0], ring[2], ring[1])
        };
        tris.push([a as u32, b as u32, c as u32]);
    }
    tris
}

#[allow(clippy::too_many_arguments)]
fn extrude_contour_wall(
    contour: &[[f32; 2]],
    z_back: f32,
    z_front: f32,
    bevel_size: f32,
    bevel_steps: u32,
    min_xy: [f32; 2],
    span_xy: [f32; 2],
    vertices: &mut Vec<Vertex>,
    indices: &mut Vec<u32>,
) {
    let n = contour.len();
    if n < 2 {
        return;
    }
    let z_span = (z_front - z_back).max(1e-5);
    // Build Z profile rings from back to front (flat side wall + optional chamfer bevels)
    let mut rings: Vec<(f32, f32)> = Vec::new();
    if bevel_steps == 0 || bevel_size <= 1e-5 {
        rings.push((z_back, 0.0));
        rings.push((z_front, 0.0));
    } else {
        let bz = bevel_size.min(z_span * 0.45);
        for s in 0..=bevel_steps {
            let t = s as f32 / bevel_steps as f32;
            let ang = t * std::f32::consts::FRAC_PI_2;
            rings.push((z_back + bz * (1.0 - ang.cos()), bz * ang.sin()));
        }
        for s in 0..=bevel_steps {
            let t = s as f32 / bevel_steps as f32;
            let ang = t * std::f32::consts::FRAC_PI_2;
            rings.push((z_front - bz + bz * ang.sin(), bz * ang.cos()));
        }
    }

    for i in 0..n {
        let p0 = contour[i];
        let p1 = contour[(i + 1) % n];
        let dx = p1[0] - p0[0];
        let dy = p1[1] - p0[1];
        let len = (dx * dx + dy * dy).sqrt();
        if len < 1e-7 {
            continue;
        }
        // Outward normal for CCW outer (and inward-facing wall normal for CW hole)
        let nx = dy / len;
        let ny = -dx / len;
        let u0 = (p0[0] - min_xy[0]) / span_xy[0];
        let u1 = (p1[0] - min_xy[0]) / span_xy[0];

        for pair in rings.windows(2) {
            let (za, oa) = pair[0];
            let (zb, ob) = pair[1];
            let a0 = Vec3::new(p0[0] + nx * oa, p0[1] + ny * oa, za);
            let a1 = Vec3::new(p1[0] + nx * oa, p1[1] + ny * oa, za);
            let b0 = Vec3::new(p0[0] + nx * ob, p0[1] + ny * ob, zb);
            let b1 = Vec3::new(p1[0] + nx * ob, p1[1] + ny * ob, zb);

            let e1 = a1 - a0;
            let e2 = b0 - a0;
            let nrm = e1
                .cross(e2)
                .try_normalize()
                .unwrap_or(Vec3::new(nx, ny, 0.0));
            let va = (za - z_back) / z_span;
            let vb = (zb - z_back) / z_span;
            let base = vertices.len() as u32;
            vertices.push(Vertex {
                position: a0,
                normal: nrm,
                uv: [u0, va],
            });
            vertices.push(Vertex {
                position: a1,
                normal: nrm,
                uv: [u1, va],
            });
            vertices.push(Vertex {
                position: b1,
                normal: nrm,
                uv: [u1, vb],
            });
            vertices.push(Vertex {
                position: b0,
                normal: nrm,
                uv: [u0, vb],
            });
            indices.extend_from_slice(&[base, base + 1, base + 2, base, base + 2, base + 3]);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Constructs a minimal, spec-compliant TrueType (`.ttf`) font binary in memory containing
    /// `.notdef`, `'I'` (single rectangular outer contour), and `'O'` (outer square + inner hole).
    fn build_minimal_ttf_with_i_and_o() -> Vec<u8> {
        build_minimal_ttf(&[(100, 0), (100, 700), (300, 700), (300, 0)])
    }

    /// The same font with another outline for `'I'`.
    pub(super) fn build_minimal_ttf(i_contour: &[(i16, i16)]) -> Vec<u8> {
        let upem: u16 = 1000;
        // Helper to encode a simple TrueType glyph (`glyf` record) from closed integer contours
        let encode_simple_glyph = |contours: &[&[(i16, i16)]]| -> Vec<u8> {
            let mut g = Vec::<u8>::new();
            let mut xmin = i16::MAX;
            let mut ymin = i16::MAX;
            let mut xmax = i16::MIN;
            let mut ymax = i16::MIN;
            let mut end_pts = Vec::<u16>::new();
            let mut pts = Vec::<(i16, i16)>::new();
            for c in contours {
                for &(x, y) in *c {
                    xmin = xmin.min(x);
                    ymin = ymin.min(y);
                    xmax = xmax.max(x);
                    ymax = ymax.max(y);
                    pts.push((x, y));
                }
                end_pts.push((pts.len() - 1) as u16);
            }
            g.extend_from_slice(&(contours.len() as i16).to_be_bytes());
            g.extend_from_slice(&xmin.to_be_bytes());
            g.extend_from_slice(&ymin.to_be_bytes());
            g.extend_from_slice(&xmax.to_be_bytes());
            g.extend_from_slice(&ymax.to_be_bytes());
            for ep in end_pts {
                g.extend_from_slice(&ep.to_be_bytes());
            }
            g.extend_from_slice(&0u16.to_be_bytes()); // instructionLength = 0
            // All points on-curve, 16-bit signed delta X and Y (flag = 0x01)
            g.extend(std::iter::repeat_n(0x01, pts.len()));
            let mut prev_x = 0i16;
            for &(x, _) in &pts {
                g.extend_from_slice(&(x - prev_x).to_be_bytes());
                prev_x = x;
            }
            let mut prev_y = 0i16;
            for &(_, y) in &pts {
                g.extend_from_slice(&(y - prev_y).to_be_bytes());
                prev_y = y;
            }
            while !g.len().is_multiple_of(4) {
                g.push(0);
            }
            g
        };

        // Glyph 0: .notdef (empty), Glyph 1: 'I', Glyph 2: 'O' (CW outer + CCW inner hole)
        let g0: Vec<u8> = Vec::new();
        let g_i = encode_simple_glyph(&[i_contour]);
        let g_o = encode_simple_glyph(&[
            &[(50, 0), (50, 700), (650, 700), (650, 0)],
            &[(200, 150), (500, 150), (500, 550), (200, 550)],
        ]);

        let mut glyf = Vec::<u8>::new();
        let off0 = glyf.len() as u32;
        glyf.extend_from_slice(&g0);
        let off1 = glyf.len() as u32;
        glyf.extend_from_slice(&g_i);
        let off2 = glyf.len() as u32;
        glyf.extend_from_slice(&g_o);
        let off3 = glyf.len() as u32;

        // loca (format 1 = u32 offsets)
        let mut loca = Vec::<u8>::new();
        for o in [off0, off1, off2, off3] {
            loca.extend_from_slice(&o.to_be_bytes());
        }

        // head (54 bytes)
        let mut head = vec![0u8; 54];
        head[0..4].copy_from_slice(&0x0001_0000u32.to_be_bytes()); // major.minor
        head[12..16].copy_from_slice(&0x5F0F_3CF5u32.to_be_bytes()); // magicNumber
        head[18..20].copy_from_slice(&upem.to_be_bytes()); // unitsPerEm
        head[36..38].copy_from_slice(&0i16.to_be_bytes()); // xMin
        head[38..40].copy_from_slice(&0i16.to_be_bytes()); // yMin
        head[40..42].copy_from_slice(&700i16.to_be_bytes()); // xMax
        head[42..44].copy_from_slice(&700i16.to_be_bytes()); // yMax
        head[50..52].copy_from_slice(&1i16.to_be_bytes()); // indexToLocFormat = 1 (long)

        // hhea (36 bytes)
        let mut hhea = vec![0u8; 36];
        hhea[0..4].copy_from_slice(&0x0001_0000u32.to_be_bytes());
        hhea[4..6].copy_from_slice(&800i16.to_be_bytes()); // ascender
        hhea[6..8].copy_from_slice(&(-200i16).to_be_bytes()); // descender
        hhea[34..36].copy_from_slice(&3u16.to_be_bytes()); // numberOfHMetrics = 3

        // maxp (version 1.0, 32 bytes)
        let mut maxp = vec![0u8; 32];
        maxp[0..4].copy_from_slice(&0x0001_0000u32.to_be_bytes());
        maxp[4..6].copy_from_slice(&3u16.to_be_bytes()); // numGlyphs = 3
        maxp[6..8].copy_from_slice(&16u16.to_be_bytes()); // maxPoints
        maxp[8..10].copy_from_slice(&4u16.to_be_bytes()); // maxContours

        // hmtx (3 * 4 bytes: advanceWidth, lsb)
        let mut hmtx = Vec::<u8>::new();
        for (adv, lsb) in [(500u16, 0i16), (400, 100), (700, 50)] {
            hmtx.extend_from_slice(&adv.to_be_bytes());
            hmtx.extend_from_slice(&lsb.to_be_bytes());
        }

        // cmap (format 4 mapping 'I' (0x49) -> 1, 'O' (0x4F) -> 2)
        let mut sub4 = Vec::<u8>::new();
        let seg_count = 3u16; // 'I', 'O', sentinel 0xFFFF
        sub4.extend_from_slice(&4u16.to_be_bytes()); // format
        let len_pos = sub4.len();
        sub4.extend_from_slice(&0u16.to_be_bytes()); // length placeholder
        sub4.extend_from_slice(&0u16.to_be_bytes()); // language
        sub4.extend_from_slice(&(seg_count * 2).to_be_bytes());
        sub4.extend_from_slice(&4u16.to_be_bytes()); // searchRange
        sub4.extend_from_slice(&1u16.to_be_bytes()); // entrySelector
        sub4.extend_from_slice(&2u16.to_be_bytes()); // rangeShift
        for end_code in [0x0049u16, 0x004F, 0xFFFF] {
            sub4.extend_from_slice(&end_code.to_be_bytes());
        }
        sub4.extend_from_slice(&0u16.to_be_bytes()); // reservedPad
        for start_code in [0x0049u16, 0x004F, 0xFFFF] {
            sub4.extend_from_slice(&start_code.to_be_bytes());
        }
        for delta in [(1i32 - 0x49) as i16, (2i32 - 0x4F) as i16, 1i16] {
            sub4.extend_from_slice(&delta.to_be_bytes());
        }
        for _ in 0..seg_count {
            sub4.extend_from_slice(&0u16.to_be_bytes()); // idRangeOffset = 0
        }
        let sub4_len = sub4.len() as u16;
        sub4[len_pos..len_pos + 2].copy_from_slice(&sub4_len.to_be_bytes());

        let mut cmap = Vec::<u8>::new();
        cmap.extend_from_slice(&0u16.to_be_bytes()); // version
        cmap.extend_from_slice(&1u16.to_be_bytes()); // numTables
        cmap.extend_from_slice(&3u16.to_be_bytes()); // platformID Windows
        cmap.extend_from_slice(&1u16.to_be_bytes()); // encodingID Unicode BMP
        cmap.extend_from_slice(&12u32.to_be_bytes()); // subtable offset
        cmap.extend_from_slice(&sub4);

        let mut tables: Vec<(&[u8; 4], Vec<u8>)> = vec![
            (b"cmap", cmap),
            (b"glyf", glyf),
            (b"head", head),
            (b"hhea", hhea),
            (b"hmtx", hmtx),
            (b"loca", loca),
            (b"maxp", maxp),
        ];
        tables.sort_by_key(|(tag, _)| *tag);

        let num_tables = tables.len() as u16;
        let mut out = Vec::<u8>::new();
        out.extend_from_slice(&0x0001_0000u32.to_be_bytes()); // sfntVersion
        out.extend_from_slice(&num_tables.to_be_bytes());
        out.extend_from_slice(&64u16.to_be_bytes());
        out.extend_from_slice(&2u16.to_be_bytes());
        out.extend_from_slice(&48u16.to_be_bytes());

        let dir_start = out.len();
        out.resize(dir_start + tables.len() * 16, 0);

        for (i, (tag, data)) in tables.into_iter().enumerate() {
            let offset = out.len() as u32;
            let len = data.len() as u32;
            out.extend_from_slice(&data);
            while !out.len().is_multiple_of(4) {
                out.push(0);
            }
            let checksum = data.chunks(4).fold(0u32, |acc, c| {
                let mut buf = [0u8; 4];
                buf[..c.len()].copy_from_slice(c);
                acc.wrapping_add(u32::from_be_bytes(buf))
            });
            let entry = dir_start + i * 16;
            out[entry..entry + 4].copy_from_slice(tag);
            out[entry + 4..entry + 8].copy_from_slice(&checksum.to_be_bytes());
            out[entry + 8..entry + 12].copy_from_slice(&offset.to_be_bytes());
            out[entry + 12..entry + 16].copy_from_slice(&len.to_be_bytes());
        }
        out
    }

    #[test]
    fn extrude_text_handles_holes_bevels_and_multiline_via_skrifa() {
        let ttf = build_minimal_ttf_with_i_and_o();
        let mesh = extrude_text(
            &ttf,
            "IO\nO",
            TextOptions {
                size: 2.0,
                depth: 0.4,
                curve_segments: 4,
                bevel_size: 0.04,
                bevel_segments: 2,
                ..Default::default()
            },
        )
        .expect("skrifa 3D extrusion must succeed");

        assert!(mesh.triangle_count() >= 40);
        for v in mesh.vertices() {
            assert!(v.position.is_finite());
            assert!((v.normal.length() - 1.0).abs() < 1e-3);
        }
        let bounds = mesh.bounds().expect("non-empty bounds");
        let z_thickness = bounds.max().z - bounds.min().z;
        // depth 0.4 + 2 * bevel_size 0.04 = 0.48
        assert!((z_thickness - 0.48).abs() < 1e-3);

        // Verify 'O' preserves its inner hole: no front-cap triangle centroid inside (0.5, 0.5) of 'O'
        let mesh_o = extrude_text(
            &ttf,
            "O",
            TextOptions {
                size: 1.0,
                depth: 0.2,
                ..Default::default()
            },
        )
        .unwrap();
        let verts = mesh_o.vertices();
        for tri in mesh_o.indices().as_chunks::<3>().0 {
            let a = verts[tri[0] as usize];
            let b = verts[tri[1] as usize];
            let c = verts[tri[2] as usize];
            // Check front cap (+Z) triangles only
            if a.normal.z > 0.9 {
                let cx = (a.position.x + b.position.x + c.position.x) / 3.0;
                let cy = (a.position.y + b.position.y + c.position.y) / 3.0;
                // Hole spans x in [0.20, 0.50], y in [0.15, 0.55] at size=1.0
                let strictly_inside_hole =
                    (0.25..=0.45).contains(&cx) && (0.20..=0.50).contains(&cy);
                assert!(
                    !strictly_inside_hole,
                    "front-cap triangle centroid ({cx:.3}, {cy:.3}) filled the hole of 'O'!"
                );
            }
        }
    }

    #[test]
    fn a_glyph_with_too_many_points_is_named() {
        // A comb: 49,997 points along the top and three at the bottom, all on one contour.
        let teeth = (0..49_997_i32).map(|x| ((x - 25_000) as i16, 100 + (x % 2) as i16 * 100));
        let comb: Vec<_> = teeth.chain([(25_000, 0), (0, 0), (-25_000, 0)]).collect();
        let ttf = build_minimal_ttf(&comb);
        let error = extrude_text(&ttf, "OI", TextOptions::default()).unwrap_err();
        assert_eq!(error, TextError::GlyphTooComplex('I'));
        assert_eq!(
            error.to_string(),
            "one shape of the glyph 'I' has more than 32768 points: lower curve_segments or use \
             a font with a simpler outline"
        );
        assert!(extrude_text(&ttf, "O", TextOptions::default()).is_ok());
    }

    #[test]
    fn extrude_text_rejects_invalid_font_and_options() {
        assert!(matches!(
            extrude_text(b"not a font", "A", TextOptions::default()),
            Err(TextError::InvalidFont(_))
        ));
        let ttf = build_minimal_ttf_with_i_and_o();
        assert!(matches!(
            extrude_text(
                &ttf,
                "I",
                TextOptions {
                    size: 0.0,
                    ..Default::default()
                }
            ),
            Err(TextError::InvalidOptions(_))
        ));
    }
}
