//! Single-source WGSL shader composition for Tier 0 (full WebGPU SSBO) and
//! Tier 1 (WebGL2 / GLES 3.00 `Rgba32Float` 2D-wrapped `textureLoad` data textures).
//!
//! Both tiers share the exact same canonical BRDF, CSM, IBL, skinning, morphing,
//! and post-processing shader bodies from `shaders/*.wgsl` with zero duplicated math.
use std::borrow::Cow;

use crate::{
    gpu_types_v4::POST_V4_WGSL,
    gpu_types_v5::{CLUSTERED_PBR_V5_WGSL, CSM_SHADOW_V5_WGSL},
};

/// Maximum texel width of 2D-wrapped `Rgba32Float` data textures on Tier 1 (`WebGl2Downlevel`).
/// Guaranteed within WebGL2's minimum `MAX_TEXTURE_SIZE = 2048` limit.
pub(crate) const DATA_TEX_WIDTH: u32 = 2048;

/// Hardware capability tier selected for a graphics adapter.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub enum RenderTier {
    /// Full WebGPU / Vulkan / DX12 / Metal tier with read-only storage buffers (SSBOs),
    /// Clustered Forward+, depth-load SSAO, and optional 4x MSAA.
    WebGpuFull,
    /// WebGL2 / GLES 3.00 downlevel tier (`max_storage_buffers_per_shader_stage == 0`),
    /// backed by 2D-wrapped `Rgba32Float` `textureLoad` data textures (`<= 12` fragment
    /// textures, `<= 5` vertex textures, `<= 3` UBOs/stage, `0` storage buffers).
    WebGl2Downlevel,
}

/// Whether text between `if (` and `)` is always or never true, given some of the names in it.
fn verdict(condition: &str, known: &[(&str, bool)]) -> Option<bool> {
    // The parts between `operator` outside of parentheses.
    let split = |operator: &str| {
        let (mut parts, mut depth, mut from) = (Vec::new(), 0, 0);
        for (at, byte) in condition.bytes().enumerate() {
            depth += i32::from(byte == b'(') - i32::from(byte == b')');
            if depth == 0 && condition[at..].starts_with(operator) {
                parts.push(&condition[from..at]);
                from = at + operator.len();
            }
        }
        parts.push(&condition[from..]);
        parts
    };
    for (operator, decides) in [("||", true), ("&&", false)] {
        let parts = split(operator);
        if parts.len() > 1 {
            let calls = |part: &str| {
                let before = part.match_indices('(').map(|(at, _)| &part[..at]);
                before.into_iter().any(|text| {
                    text.trim_end()
                        .ends_with(|c: char| c.is_ascii_alphanumeric() || c == '_')
                })
            };
            // What a function on the left does would be lost with it.
            let first = parts
                .iter()
                .position(|part| verdict(part, known) == Some(decides));
            if first.is_some_and(|at| parts[..at].iter().any(|part| calls(part))) {
                return None;
            }
            let parts: Vec<_> = parts.iter().map(|part| verdict(part, known)).collect();
            return if first.is_some() {
                Some(decides)
            } else {
                (!parts.contains(&None)).then_some(!decides)
            };
        }
    }
    let condition = condition.trim();
    if let Some(rest) = condition.strip_prefix('!') {
        return verdict(rest, known).map(|v| !v);
    }
    if condition.starts_with('(') && block_end(condition, b"()") == condition.len() {
        return verdict(&condition[1..condition.len() - 1], known);
    }
    known
        .iter()
        .find(|(name, _)| *name == condition)
        .map(|k| k.1)
}

/// Where the block ends that `text` opens with its first byte.
fn block_end(text: &str, [open, close]: &[u8; 2]) -> usize {
    let mut depth = 0;
    for (at, byte) in text.bytes().enumerate() {
        depth += i32::from(byte == *open) - i32::from(byte == *close);
        if depth == 0 {
            return at + 1;
        }
    }
    text.len()
}

/// `source` with switches set for good. Of a branch that only depends on them one side is left.
///
/// A compiler does that too, but OpenGL gets the text of every function that is still named
/// somewhere, and the lit shader is long.
pub(crate) fn switched(source: &str, known: &[(&str, bool)]) -> String {
    let mut text = without_comments(source);
    for (name, value) in known {
        for unset in [true, false] {
            let word = format!("override {name}: bool = {unset};");
            text = text.replace(&word, &format!("const {name}: bool = {value};"));
        }
    }
    let (mut out, mut rest) = (String::with_capacity(text.len()), text.as_str());
    while let Some(at) = rest.find("if (") {
        let whole = !rest[..at].ends_with(|c: char| c.is_ascii_alphanumeric() || c == '_');
        let condition = &rest[at + 3..];
        let condition = &condition[..block_end(condition, b"()")];
        let block = &rest[at + 3 + condition.len()..];
        let start = block.len() - block.trim_start().len();
        let other = rest[..at].trim_end().ends_with("else");
        let sure = (whole && !other && block[start..].starts_with('{'))
            .then(|| verdict(condition, known))
            .flatten();
        let Some(sure) = sure else {
            out.push_str(&rest[..at + 4]);
            rest = &rest[at + 4..];
            continue;
        };
        out.push_str(&rest[..at]);
        let block = &block[start..];
        let (block, mut after) = block.split_at(block_end(block, b"{}"));
        let mut left = if sure { block } else { "" };
        while let Some(next) = after.trim_start().strip_prefix("else") {
            let next = next.trim_start();
            if !sure && next.starts_with("if (") {
                after = next;
                break;
            }
            let open = next.find('{').unwrap_or(0);
            let end = open + block_end(&next[open..], b"{}");
            if !sure {
                left = &next[open..end];
            }
            after = &next[end..];
        }
        let left = switched(left, known);
        let last = left.trim_end().strip_suffix('}').map(str::trim_end);
        let last = last.and_then(|left| left.strip_suffix(';')?.rsplit([';', '{', '}']).next());
        out.push_str(&left);
        if sure && last.is_some_and(|line| line.trim_start().starts_with("return")) {
            // Nothing below it in the same block is reached.
            let mut depth = 0;
            let end = after.bytes().position(|byte| {
                depth += i32::from(byte == b'{') - i32::from(byte == b'}');
                depth < 0
            });
            after = &after[end.unwrap_or(after.len())..];
        }
        rest = after;
    }
    out + rest
}

/// The vertex and the fragment half of a pipeline without what the first hands over and the second
/// does not read. A dense mesh spends more on that than on its place.
pub(crate) fn without_unread([vertex, fragment]: [String; 2]) -> [String; 2] {
    const HANDED: &str = "struct VertexOut {";
    let Some(at) = vertex.find(HANDED) else {
        return [vertex, fragment];
    };
    let whole = fragment.contains(HANDED);
    let body = at + HANDED.len() - 1;
    let fields = &vertex[body..body + block_end(&vertex[body..], b"{}")];
    let unread: Vec<(String, String)> = (fields.lines())
        .filter(|line| line.contains("@location("))
        .filter_map(|line| {
            let name = line.rsplit_once(':')?.0.rsplit([' ', ')']).next()?;
            let read = format!("p.{name}");
            let mut found = fragment
                .match_indices(&read)
                .map(|(at, _)| &fragment[at + read.len()..]);
            let part = |c: char| c.is_ascii_alphanumeric() || c == '_';
            let read = if whole {
                found.any(|after| !after.starts_with(part))
            } else {
                // It names what it takes one by one.
                fragment.contains(line.trim().trim_end_matches(','))
            };
            (!read).then(|| (line.to_owned(), format!("out.{name} = ")))
        })
        .collect();
    [vertex, fragment].map(|text| {
        let line = |line: &&str| {
            !unread.iter().any(|(declared, given)| {
                line == declared || line.trim_start().starts_with(given.as_str())
            })
        };
        text.lines()
            .filter(line)
            .flat_map(|line| [line, "\n"])
            .collect()
    })
}

fn without_comments(source: &str) -> String {
    let mut plain = String::with_capacity(source.len());
    for line in source.lines() {
        let line = line.split("//").next().unwrap_or_default().trim_end();
        if !line.is_empty() {
            plain.push_str(line);
            plain.push('\n');
        }
    }
    plain
}

/// `source` without what the shaders called `entries` do not use, and without comments. A browser
/// reads, checks and translates each module when it starts, and most of them have more in them
/// than one pipeline asks for.
pub(crate) fn only_for(source: &str, entries: &[&str]) -> String {
    fn words(text: &str) -> impl Iterator<Item = &str> {
        text.split(|c: char| !c.is_ascii_alphanumeric() && c != '_')
            .filter(|word| word.starts_with(|c: char| c.is_ascii_alphabetic() || c == '_'))
    }
    let plain = without_comments(source);
    // Everything up to a semicolon or a closing brace that is inside of nothing else.
    let (mut items, mut depth, mut from) = (Vec::new(), 0_i32, 0);
    for (at, byte) in plain.bytes().enumerate() {
        depth += i32::from(byte == b'{') - i32::from(byte == b'}');
        if depth == 0 && matches!(byte, b';' | b'}') {
            items.push(plain[from..=at].trim());
            from = at + 1;
        }
    }
    let name = |item: &str| {
        let declared = ["fn", "struct", "var", "const", "override", "alias"];
        let after = words(item)
            .skip_while(|word| !declared.contains(word))
            .skip(1);
        // `var<uniform> name` and `var<storage, read> name`.
        let mut after = after
            .skip_while(|w| ["uniform", "storage", "read", "read_write", "private"].contains(w));
        after.next().map(str::to_owned)
    };
    let names: Vec<_> = items.iter().map(|item| name(item)).collect();
    let mut used: Vec<bool> = names.iter().map(Option::is_none).collect();
    let mut open: Vec<&str> = entries.to_vec();
    while let Some(word) = open.pop() {
        for (i, name) in names.iter().enumerate() {
            if !used[i] && name.as_deref() == Some(word) {
                used[i] = true;
                open.extend(words(items[i]));
            }
        }
    }
    let kept = items.iter().zip(&used).filter(|(_, used)| **used);
    kept.fold(String::new(), |out, (item, _)| out + item + "\n")
}

const BINDINGS_BEGIN: &str = "// === TRIA_BINDINGS_BEGIN ===";
const BINDINGS_END: &str = "// === TRIA_BINDINGS_END ===";
const MSAA_BINDINGS_BEGIN: &str = "// === TRIA_MSAA_BINDINGS_BEGIN ===";
const MSAA_BINDINGS_END: &str = "// === TRIA_MSAA_BINDINGS_END ===";
const MSAA_BEGIN: &str = "// === TRIA_MSAA_BEGIN ===";
const MSAA_END: &str = "// === TRIA_MSAA_END ===";

const TIER1_COMMON_HELPERS: &str = r#"
fn tria_texel_coord(idx: u32) -> vec2<i32> {
    return vec2<i32>(i32(idx & 2047u), i32(idx >> 11u));
}

fn tria_lane_f32(v: vec4<f32>, lane: u32) -> f32 {
    if (lane == 0u) {
        return v.x;
    }
    if (lane == 1u) {
        return v.y;
    }
    if (lane == 2u) {
        return v.z;
    }
    return v.w;
}
"#;

const TIER1_PBR_BINDINGS: &str = r#"
@group(0) @binding(0) var<uniform> u_globals: Globals;
@group(0) @binding(1) var<uniform> u_csm: CsmUniform;
@group(0) @binding(2) var t_shadow: texture_depth_2d_array;
@group(0) @binding(3) var s_shadow: sampler_comparison;
@group(0) @binding(4) var<uniform> u_ibl: IblUniform;
@group(0) @binding(5) var t_env: texture_cube<f32>;
@group(0) @binding(6) var t_brdf_lut: texture_2d<f32>;
@group(0) @binding(7) var s_ibl: sampler;
@group(0) @binding(8) var t_lights: texture_2d<f32>;
@group(0) @binding(9) var t_cluster_cells: texture_2d<f32>;
@group(0) @binding(10) var t_cluster_indices: texture_2d<f32>;

@group(1) @binding(0) var t_draw_records: texture_2d<f32>;
@group(1) @binding(1) var t_materials: texture_2d<f32>;
@group(1) @binding(2) var t_skin_matrices: texture_2d<f32>;
@group(1) @binding(3) var t_morph_weights: texture_2d<f32>;

@group(2) @binding(0) var t_base_color: texture_2d<f32>;
@group(2) @binding(1) var s_base_color: sampler;
@group(2) @binding(2) var t_normal: texture_2d<f32>;
@group(2) @binding(3) var s_normal: sampler;
@group(2) @binding(4) var t_mr: texture_2d<f32>;
@group(2) @binding(5) var s_mr: sampler;
@group(2) @binding(6) var t_occlusion: texture_2d<f32>;
@group(2) @binding(7) var s_occlusion: sampler;
@group(2) @binding(8) var t_emissive: texture_2d<f32>;
@group(2) @binding(9) var s_emissive: sampler;

@group(3) @binding(0) var t_morph_deltas: texture_2d<f32>;

fn draw_vector(at: u32) -> vec4<f32> {
    return textureLoad(t_draw_records, tria_texel_coord(at), 0);
}
fn fetch_draw_record(idx: u32) -> DrawRecord {
    let copies = first_copy();
    if (idx >= copies) {
        return copy_record(copies, idx);
    }
    let b = idx * 10u;
    return DrawRecord(
        mat4x4<f32>(draw_vector(b), draw_vector(b + 1u), draw_vector(b + 2u), draw_vector(b + 3u)),
        mat4x4<f32>(draw_vector(b + 4u), draw_vector(b + 5u), draw_vector(b + 6u), draw_vector(b + 7u)),
        vec4<u32>(draw_vector(b + 8u) + vec4<f32>(0.5)),
        vec4<u32>(draw_vector(b + 9u) + vec4<f32>(0.5)),
    );
}

fn fetch_static_draw_record(idx: u32) -> StaticDrawRecord {
    let copies = first_copy();
    if (idx >= copies) {
        let head = copy_head(copies, idx);
        return StaticDrawRecord(copy_model(head, copies, idx), u32(head.z) >> 1u);
    }
    let b = idx * 10u;
    return StaticDrawRecord(
        mat4x4<f32>(draw_vector(b), draw_vector(b + 1u), draw_vector(b + 2u), draw_vector(b + 3u)),
        u32(draw_vector(b + 8u).x + 0.5),
    );
}

fn fetch_material_base_color(idx: u32) -> vec4<f32> {
    return textureLoad(t_materials, tria_texel_coord(idx * 15u), 0);
}

fn fetch_primitive_material(idx: u32) -> PrimitiveMaterial {
    let b = idx * 15u;
    return PrimitiveMaterial(
        textureLoad(t_materials, tria_texel_coord(b), 0),
        textureLoad(t_materials, tria_texel_coord(b + 1u), 0),
        u32(textureLoad(t_materials, tria_texel_coord(b + 6u), 0).w + 0.5),
    );
}

fn fetch_material(idx: u32) -> PhysicalMaterial {
    let b = idx * 15u;
    let base_color = textureLoad(t_materials, tria_texel_coord(b + 0u), 0);
    let emissive_cutoff = textureLoad(t_materials, tria_texel_coord(b + 1u), 0);
    let pbr_params = textureLoad(t_materials, tria_texel_coord(b + 2u), 0);
    let clearcoat_ior_trans = textureLoad(t_materials, tria_texel_coord(b + 3u), 0);
    let sheen_color_rough = textureLoad(t_materials, tria_texel_coord(b + 4u), 0);
    let iridescence_params = textureLoad(t_materials, tria_texel_coord(b + 5u), 0);
    let flags_f = textureLoad(t_materials, tria_texel_coord(b + 6u), 0);
    let uv_base = textureLoad(t_materials, tria_texel_coord(b + 7u), 0);
    let uv_normal = textureLoad(t_materials, tria_texel_coord(b + 8u), 0);
    let uv_mr = textureLoad(t_materials, tria_texel_coord(b + 9u), 0);
    let uv_ao = textureLoad(t_materials, tria_texel_coord(b + 10u), 0);
    let uv_emissive = textureLoad(t_materials, tria_texel_coord(b + 11u), 0);
    let uv_rot0 = textureLoad(t_materials, tria_texel_coord(b + 12u), 0);
    let uv_rot1 = textureLoad(t_materials, tria_texel_coord(b + 13u), 0);
    let anisotropy = textureLoad(t_materials, tria_texel_coord(b + 14u), 0);
    return PhysicalMaterial(
        base_color,
        emissive_cutoff,
        pbr_params,
        clearcoat_ior_trans,
        sheen_color_rough,
        iridescence_params,
        vec4<u32>(flags_f + vec4<f32>(0.5)),
        uv_base,
        uv_normal,
        uv_mr,
        uv_ao,
        uv_emissive,
        uv_rot0,
        uv_rot1,
        anisotropy,
    );
}

fn fetch_plain_material(idx: u32) -> PhysicalMaterial {
    let b = idx * 15u;
    var m = plain_material();
    m.base_color = textureLoad(t_materials, tria_texel_coord(b + 0u), 0);
    m.emissive_cutoff = textureLoad(t_materials, tria_texel_coord(b + 1u), 0);
    m.pbr_params = textureLoad(t_materials, tria_texel_coord(b + 2u), 0);
    m.flags = vec4<u32>(textureLoad(t_materials, tria_texel_coord(b + 6u), 0) + vec4<f32>(0.5));
    if (tria_base_map) { m.uv_base = textureLoad(t_materials, tria_texel_coord(b + 7u), 0); }
    if (tria_normal_map) { m.uv_normal = textureLoad(t_materials, tria_texel_coord(b + 8u), 0); }
    if (tria_surface_maps) {
        m.uv_mr = textureLoad(t_materials, tria_texel_coord(b + 9u), 0);
        m.uv_ao = textureLoad(t_materials, tria_texel_coord(b + 10u), 0);
    }
    if (tria_emissive_map) {
        m.uv_emissive = textureLoad(t_materials, tria_texel_coord(b + 11u), 0);
        m.uv_rot1.x = textureLoad(t_materials, tria_texel_coord(b + 13u), 0).x;
    }
    if (tria_base_map || tria_normal_map || tria_surface_maps) {
        m.uv_rot0 = textureLoad(t_materials, tria_texel_coord(b + 12u), 0);
    }
    if (tria_mask) { m.anisotropy.w = textureLoad(t_materials, tria_texel_coord(b + 14u), 0).w; }
    return m;
}

fn fetch_skin_matrix(idx: u32) -> mat4x4<f32> {
    let b = idx * 4u;
    return mat4x4<f32>(
        textureLoad(t_skin_matrices, tria_texel_coord(b + 0u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 1u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 2u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 3u), 0),
    );
}

fn fetch_morph_weight(idx: u32) -> f32 {
    let texel = textureLoad(t_morph_weights, tria_texel_coord(idx >> 2u), 0);
    return tria_lane_f32(texel, idx & 3u);
}

fn fetch_morph_delta(idx: u32) -> vec4<f32> {
    return textureLoad(t_morph_deltas, tria_texel_coord(idx), 0);
}

fn fetch_light(idx: u32) -> GpuLight {
    let b = idx * 4u;
    return GpuLight(
        textureLoad(t_lights, tria_texel_coord(b + 0u), 0),
        textureLoad(t_lights, tria_texel_coord(b + 1u), 0),
        textureLoad(t_lights, tria_texel_coord(b + 2u), 0),
        textureLoad(t_lights, tria_texel_coord(b + 3u), 0),
    );
}

fn fetch_cluster_cell(idx: u32) -> vec2<u32> {
    let texel = textureLoad(t_cluster_cells, tria_texel_coord(idx >> 1u), 0);
    if ((idx & 1u) == 0u) {
        return vec2<u32>(texel.xy + vec2<f32>(0.5));
    }
    return vec2<u32>(texel.zw + vec2<f32>(0.5));
}

fn fetch_cluster_query_row(cells: u32, row: u32) -> vec4<f32> {
    // Two packed integer cells per texel; the three trailing stable clip
    // rows are raw f32 data and must not pass through integer conversion.
    return textureLoad(t_cluster_cells, tria_texel_coord(((cells + 1u) >> 1u) + row), 0);
}

fn fetch_cluster_index(idx: u32) -> u32 {
    let texel = textureLoad(t_cluster_indices, tria_texel_coord(idx >> 2u), 0);
    return u32(tria_lane_f32(texel, idx & 3u) + 0.5);
}
"#;

const TIER1_CSM_BINDINGS: &str = r#"
@group(0) @binding(0) var<uniform> u_csm: CsmUniform;
@group(0) @binding(1) var<uniform> u_cascade: vec4<u32>;
@group(0) @binding(2) var t_draw_records: texture_2d<f32>;
@group(0) @binding(3) var t_materials: texture_2d<f32>;
@group(0) @binding(4) var t_skin_matrices: texture_2d<f32>;
@group(0) @binding(5) var t_morph_weights: texture_2d<f32>;

@group(1) @binding(0) var t_morph_deltas: texture_2d<f32>;

@group(2) @binding(0) var t_base_color: texture_2d<f32>;
@group(2) @binding(1) var s_base_color: sampler;

fn draw_vector(at: u32) -> vec4<f32> {
    return textureLoad(t_draw_records, tria_texel_coord(at), 0);
}
fn fetch_draw_record(idx: u32) -> DrawRecord {
    let copies = first_copy();
    if (idx >= copies) {
        return copy_record(copies, idx);
    }
    let b = idx * 10u;
    return DrawRecord(
        mat4x4<f32>(draw_vector(b), draw_vector(b + 1u), draw_vector(b + 2u), draw_vector(b + 3u)),
        mat4x4<f32>(draw_vector(b + 4u), draw_vector(b + 5u), draw_vector(b + 6u), draw_vector(b + 7u)),
        vec4<u32>(draw_vector(b + 8u) + vec4<f32>(0.5)),
        vec4<u32>(draw_vector(b + 9u) + vec4<f32>(0.5)),
    );
}

fn fetch_material(idx: u32) -> PhysicalMaterial {
    let b = idx * 15u;
    let base_color = textureLoad(t_materials, tria_texel_coord(b + 0u), 0);
    let emissive_cutoff = textureLoad(t_materials, tria_texel_coord(b + 1u), 0);
    let pbr_params = textureLoad(t_materials, tria_texel_coord(b + 2u), 0);
    let clearcoat_ior_trans = textureLoad(t_materials, tria_texel_coord(b + 3u), 0);
    let sheen_color_rough = textureLoad(t_materials, tria_texel_coord(b + 4u), 0);
    let iridescence_params = textureLoad(t_materials, tria_texel_coord(b + 5u), 0);
    let flags_f = textureLoad(t_materials, tria_texel_coord(b + 6u), 0);
    let uv_base = textureLoad(t_materials, tria_texel_coord(b + 7u), 0);
    let uv_normal = textureLoad(t_materials, tria_texel_coord(b + 8u), 0);
    let uv_mr = textureLoad(t_materials, tria_texel_coord(b + 9u), 0);
    let uv_ao = textureLoad(t_materials, tria_texel_coord(b + 10u), 0);
    let uv_emissive = textureLoad(t_materials, tria_texel_coord(b + 11u), 0);
    let uv_rot0 = textureLoad(t_materials, tria_texel_coord(b + 12u), 0);
    let uv_rot1 = textureLoad(t_materials, tria_texel_coord(b + 13u), 0);
    let anisotropy = textureLoad(t_materials, tria_texel_coord(b + 14u), 0);
    return PhysicalMaterial(
        base_color,
        emissive_cutoff,
        pbr_params,
        clearcoat_ior_trans,
        sheen_color_rough,
        iridescence_params,
        vec4<u32>(flags_f + vec4<f32>(0.5)),
        uv_base,
        uv_normal,
        uv_mr,
        uv_ao,
        uv_emissive,
        uv_rot0,
        uv_rot1,
        anisotropy,
    );
}

fn fetch_skin_matrix(idx: u32) -> mat4x4<f32> {
    let b = idx * 4u;
    return mat4x4<f32>(
        textureLoad(t_skin_matrices, tria_texel_coord(b + 0u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 1u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 2u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 3u), 0),
    );
}

fn fetch_morph_weight(idx: u32) -> f32 {
    let texel = textureLoad(t_morph_weights, tria_texel_coord(idx >> 2u), 0);
    return tria_lane_f32(texel, idx & 3u);
}

fn fetch_morph_delta(idx: u32) -> vec4<f32> {
    return textureLoad(t_morph_deltas, tria_texel_coord(idx), 0);
}
"#;

fn replace_marker_block(src: &str, begin: &str, end: &str, replacement: &str) -> String {
    let start = src
        .find(begin)
        .expect("missing shader composer begin marker");
    let end_idx = src.find(end).expect("missing shader composer end marker") + end.len();
    assert!(start < end_idx, "invalid shader composer marker order");
    let mut out = String::with_capacity(src.len() + replacement.len());
    out.push_str(&src[..start]);
    out.push_str(replacement);
    out.push_str(&src[end_idx..]);
    out
}

/// Compose the unified Clustered Forward+ PBR WGSL module for the active [`RenderTier`].
#[must_use]
pub fn compose_pbr_wgsl(tier: RenderTier) -> Cow<'static, str> {
    match tier {
        RenderTier::WebGpuFull => Cow::Borrowed(CLUSTERED_PBR_V5_WGSL),
        RenderTier::WebGl2Downlevel => {
            let block = format!("{TIER1_COMMON_HELPERS}\n{TIER1_PBR_BINDINGS}");
            Cow::Owned(replace_marker_block(
                CLUSTERED_PBR_V5_WGSL,
                BINDINGS_BEGIN,
                BINDINGS_END,
                &block,
            ))
        }
    }
}

/// Compose the 4-cascade CSM depth WGSL module for the active [`RenderTier`].
#[must_use]
pub fn compose_csm_wgsl(tier: RenderTier) -> Cow<'static, str> {
    match tier {
        RenderTier::WebGpuFull => Cow::Borrowed(CSM_SHADOW_V5_WGSL),
        RenderTier::WebGl2Downlevel => {
            let block = format!("{TIER1_COMMON_HELPERS}\n{TIER1_CSM_BINDINGS}");
            Cow::Owned(replace_marker_block(
                CSM_SHADOW_V5_WGSL,
                BINDINGS_BEGIN,
                BINDINGS_END,
                &block,
            ))
        }
    }
}

/// Compose the HDR post-processing WGSL module for the active [`RenderTier`].
///
/// [`RenderTier::WebGl2Downlevel`] leaves out only the ambient occlusion entry point that
/// reads a multisampled depth texture, which GLSL ES 3.00 does not have.
#[must_use]
pub fn compose_post_wgsl(tier: RenderTier) -> Cow<'static, str> {
    match tier {
        RenderTier::WebGpuFull => Cow::Borrowed(POST_V4_WGSL),
        RenderTier::WebGl2Downlevel => {
            let without_bindings =
                replace_marker_block(POST_V4_WGSL, MSAA_BINDINGS_BEGIN, MSAA_BINDINGS_END, "");
            Cow::Owned(replace_marker_block(
                &without_bindings,
                MSAA_BEGIN,
                MSAA_END,
                "",
            ))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_shader_keeps_what_its_entries_use_and_nothing_else() {
        let source = "enable f16;\n// fn told(x) of old();\nstruct Used { a: f32, };\nstruct Idle { b: Used, };
            @group(0) @binding(0) var<uniform> u: Used; // fn idle\n@group(0) @binding(1) var<storage, read> s: array<u32>;
            override flag: bool = false;\nconst N: i32 = 3;\nvar<private> p: f32;
            fn idle() -> f32 { return p; }
            fn deep(n: i32) -> f32 { if (flag) { return u.a; } return f32(n); }
            fn near() -> f32 { return deep(N); }
            @vertex fn vs() -> @builtin(position) vec4<f32> { return vec4<f32>(near()); }
            @fragment fn fs() -> @location(0) vec4<f32> { return vec4<f32>(idle(), f32(s[0]), 0.0, 1.0); }";
        let kept = only_for(source, &["vs"]);
        for word in [
            "enable f16",
            "struct Used",
            "> u:",
            "override flag",
            "const N",
            "fn deep",
            "fn near",
            "fn vs",
        ] {
            assert!(kept.contains(word), "{word} in {kept}");
        }
        for word in ["//", "Idle", "> s:", "> p:", "fn idle", "fn fs"] {
            assert!(!kept.contains(word), "{word} in {kept}");
        }
        assert_eq!(only_for(&kept, &["vs"]), kept);
        assert!(only_for(source, &["fs"]).contains("fn idle"));
    }

    #[test]
    fn the_last_pass_without_effects_reads_a_small_part_of_its_file() {
        let whole = compose_post_wgsl(RenderTier::WebGl2Downlevel);
        let plain = only_for(&whole, &["vs_fullscreen", "fs_post_linear_plain_encode"]);
        assert!(
            plain.len() * 6 < whole.len(),
            "{} of {}",
            plain.len(),
            whole.len()
        );
        assert!(only_for(&whole, &["vs_fullscreen", "fs_main"]).contains("fn tonemap_agx"));
    }

    /// `without_comments` knows only those that end with their line.
    #[test]
    fn no_shader_has_a_comment_of_the_other_kind() {
        let folder = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("shaders");
        let mut read = 0;
        for file in std::fs::read_dir(folder).unwrap() {
            let path = file.unwrap().path();
            let text = std::fs::read_to_string(&path).unwrap();
            assert!(!text.contains("/*"), "{}", path.display());
            assert!(without_comments(&text).is_ascii(), "{}", path.display());
            read += 1;
        }
        assert!(read > 10);
    }

    #[test]
    fn a_storage_name_is_found_whatever_its_access() {
        let source = "@group(0) @binding(0) var<storage, read_write> kept: array<u32>;\n\
            @group(0) @binding(1) var<storage, read> idle: array<u32>;\n\
            @compute @workgroup_size(1) fn cs() { kept[0] = 1u; }\n";
        let left = only_for(source, &["cs"]);
        assert!(
            left.contains("kept: array") && !left.contains("idle"),
            "{left}"
        );
    }

    #[test]
    fn a_switch_that_is_set_leaves_one_side_of_a_branch() {
        let known = [("on", true), ("off", false)];
        for (condition, expected) in [
            ("on", Some(true)),
            ("!on", Some(false)),
            ("off && x > f(1u, 2u)", Some(false)),
            ("x || on", Some(true)),
            ("on && x", None),
            ("!on || (off && (x & 1u) != 0u)", Some(false)),
            ("!(off || !on)", Some(true)),
            ("(x) || (off)", None),
            // The call on the left may write something.
            ("f(1u) || on", None),
            ("f(1u) && off", None),
            ("x > f (1u) || on", None),
            ("on || f(1u)", Some(true)),
            ("(x > 1u) && off", Some(false)),
        ] {
            assert_eq!(verdict(condition, &known), expected, "{condition}");
        }
        let fold = |text: &str| {
            let folded = switched(text, &known);
            folded.split_whitespace().collect::<Vec<_>>().join(" ")
        };
        for (text, expected) in [
            ("a; if (off) { b; } c;", "a; c;"),
            ("a; if (on) { b; } c;", "a; { b; } c;"),
            ("if (off && x) { b; } else { c; } d;", "{ c; } d;"),
            (
                "if (on) { b; } else if (x) { c; } else { d; } e;",
                "{ b; } e;",
            ),
            (
                "if (off) { b; } else if (x) { c; } else { d; }",
                "if (x) { c; } else { d; }",
            ),
            (
                "if (off) { b; } else if (on) { c; } else { d; } e;",
                "{ c; } e;",
            ),
            (
                "if (x) { if (off) { b; } } else if (off) { c; }",
                "if (x) { } else if (off) { c; }",
            ),
            (
                "{ if (on) { a; return b; } c; { d; } } e;",
                "{ { a; return b; } } e;",
            ),
            (
                "if (on) { if (x) { return b; } } c;",
                "{ if (x) { return b; } } c;",
            ),
            (
                "override on: bool = true; override off: bool = true;",
                "const on: bool = true; const off: bool = false;",
            ),
        ] {
            assert_eq!(fold(text), expected, "{text}");
        }
    }
}
