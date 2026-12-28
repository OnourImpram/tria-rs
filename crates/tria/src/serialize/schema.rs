//! One table of scene fields drives default filling, input checks and the JSON Schema.
//!
//! A new field of a light, material or other object needs its name in `fields.rs`, a row in
//! [`FIELDS`], and its default in `sample.json`. Types and defaults come from the sample. A
//! field that may be null also goes into [`when_missing`].
use std::{collections::HashMap, fmt::Write as _, sync::OnceLock};

use super::{PRIMITIVES, SceneDocument, SerializeError};
use crate::json::{JsonValue, parse, write_json_str};

/// `(path, meaning, minimum, maximum)`. List items use `[]`.
type Row = (&'static str, &'static str, Option<f64>, Option<f64>);

const UNIT: (Option<f64>, Option<f64>) = (Some(0.0), Some(1.0));
// IOR has a disjoint range: the legacy zero sentinel or a number >= 1.
const IOR: &str = "materials[].ior";

const fn row(path: &'static str, text: &'static str) -> Row {
    (path, text, None, None)
}
const fn unit(path: &'static str, text: &'static str) -> Row {
    (path, text, UNIT.0, UNIT.1)
}
const fn min(path: &'static str, text: &'static str, low: f64) -> Row {
    (path, text, Some(low), None)
}

/// Meaning of the `file` of every texture.
const FILE: &str =
    "PNG, JPEG, WebP or TGA image, as a path relative to the folder of the scene file";

/// Every field of the document. A test compares this list with what `to_json` writes.
const FIELDS: &[Row] = &[
    row("version", "Format version, 1.0.0"),
    row(
        "camera",
        "Perspective camera in a right-handed world with +Y up",
    ),
    row("camera.eye", "Camera position"),
    row("camera.target", "Point the camera looks at"),
    row(
        "camera.up",
        "Up direction, not parallel to the view direction",
    ),
    row(
        "camera.fov_y",
        "Vertical field of view in radians, between 0 and PI",
    ),
    min("camera.aspect", "Image width divided by height", 0.0),
    min("camera.near", "Nearest visible distance, above 0", 0.0),
    min("camera.far", "Farthest visible distance, above near", 0.0),
    unit("clear", "Background as linear RGBA"),
    min(
        "ambient",
        "Even light from all directions as linear RGB. sky replaces it",
        0.0,
    ),
    row("time", "Scene time in seconds"),
    row("sun", "Directional light, null for none"),
    row("sun.direction", "Direction from surfaces towards the sun"),
    min("sun.color", "Linear RGB radiance", 0.0),
    row(
        "directionals",
        "More lights that shine from one direction everywhere, without shadows",
    ),
    row(
        "directionals[].direction",
        "Direction from surfaces towards the light",
    ),
    min("directionals[].color", "Linear RGB", 0.0),
    min("directionals[].intensity", "Brightness multiplier", 0.0),
    row("points", "Point lights"),
    row("points[].position", "World position"),
    min("points[].color", "Linear RGB", 0.0),
    min("points[].intensity", "Brightness multiplier", 0.0),
    min("points[].range", "Distance where the light ends", 0.0),
    row(
        "points[].cast_shadow",
        "Shadow of this light, {} with defaults or null for none. At most 2 points can have one",
    ),
    min(
        "points[].cast_shadow.near",
        "Distance from the light where shadows start, above 0",
        0.0,
    ),
    min(
        "points[].cast_shadow.bias",
        "Offset towards the light against stripes, in world units",
        0.0,
    ),
    row("spots", "Spot lights"),
    row("spots[].position", "World position"),
    row("spots[].direction", "Direction the light travels"),
    min("spots[].color", "Linear RGB", 0.0),
    min("spots[].intensity", "Brightness multiplier", 0.0),
    min("spots[].range", "Distance where the light ends", 0.0),
    min(
        "spots[].inner_angle",
        "Half angle of full brightness in radians",
        0.0,
    ),
    min(
        "spots[].outer_angle",
        "Half angle where the light ends, in radians",
        0.0,
    ),
    row(
        "spots[].cast_shadow",
        "Shadow of this light, {} with defaults or null for none. At most 4 spots can have one",
    ),
    min(
        "spots[].cast_shadow.near",
        "Distance from the light where shadows start, above 0",
        0.0,
    ),
    min(
        "spots[].cast_shadow.bias",
        "Offset towards the light against stripes, in world units",
        0.0,
    ),
    row(
        "rects",
        "Rectangles that shine from their front, without shadows",
    ),
    row("rects[].position", "World position of the center"),
    row(
        "rects[].rotation",
        "Quaternion as x, y, z, w. Unturned it shines along -Z, [-0.7071068, 0, 0, 0.7071068] \
         turns it down",
    ),
    min("rects[].width", "Size along local X, above 0", 0.0),
    min("rects[].height", "Size along local Y, above 0", 0.0),
    min("rects[].color", "Linear RGB", 0.0),
    min(
        "rects[].intensity",
        "Emitted radiance. A larger rectangle gives more light",
        0.0,
    ),
    row(
        "hemisphere",
        "Fill light from sky and ground, null for none",
    ),
    min("hemisphere.sky_color", "Linear RGB from above", 0.0),
    min("hemisphere.ground_color", "Linear RGB from below", 0.0),
    min("hemisphere.intensity", "Brightness multiplier", 0.0),
    row(
        "environment",
        "Ambient light from all directions, null for none. sky replaces it",
    ),
    row(
        "environment.sh_coefficients",
        "RGB of the spherical harmonics L00, L1-1, L10, L11, L2-2 to L22 in one list",
    ),
    min("environment.intensity", "Brightness multiplier", 0.0),
    row(
        "sky",
        "Procedural sky for reflections and ambient light, null for none",
    ),
    min("sky.zenith", "Linear RGB straight up", 0.0),
    min("sky.horizon", "Linear RGB at the horizon", 0.0),
    min("sky.ground", "Linear RGB straight down", 0.0),
    min("sky.intensity", "Brightness of reflections", 0.0),
    row("sky.sh9", "Ambient light of the sky"),
    row(
        "sky.sh9.sh_coefficients",
        "Spherical harmonics as in environment",
    ),
    min("sky.sh9.intensity", "Brightness of the ambient light", 0.0),
    row("fog", "Distance fog"),
    row("fog.mode", "none, linear, exp or exp2"),
    min("fog.color", "Linear RGB", 0.0),
    min("fog.near", "Start distance for linear", 0.0),
    min("fog.far", "End distance for linear", 0.0),
    min("fog.density", "Density for exp and exp2", 0.0),
    row("post_process", "Image effects"),
    row("post_process.bloom_enabled", "Glow around bright pixels"),
    min(
        "post_process.bloom_threshold",
        "Luminance where glow starts",
        0.0,
    ),
    min("post_process.bloom_intensity", "Glow strength", 0.0),
    row("post_process.ssao_enabled", "Ambient occlusion in creases"),
    min("post_process.ssao_radius", "Occlusion radius, above 0", 0.0),
    min(
        "post_process.ssao_bias",
        "Depth offset against self-occlusion",
        0.0,
    ),
    min("post_process.ssao_intensity", "Occlusion strength", 0.0),
    min(
        "post_process.exposure",
        "Brightness before tone mapping, above 0",
        0.0,
    ),
    unit("post_process.vignette", "Corner darkening"),
    unit(
        "post_process.chromatic_aberration",
        "Color fringing towards the edges",
    ),
    row(
        "post_process.tone_map",
        "How bright light fits the image. neutral keeps base colors, reinhard is the default",
    ),
    row("post_process.fxaa_enabled", "Edge smoothing"),
    row("post_process.taa_enabled", "Temporal smoothing, GPU only"),
    (
        "post_process.taa_blend",
        "History weight",
        Some(0.0),
        Some(0.95),
    ),
    row(
        "post_process.ssr_enabled",
        "Screen-space reflections, GPU only",
    ),
    unit("post_process.ssr_intensity", "Reflection strength"),
    min(
        "post_process.ssr_max_distance",
        "Longest reflected ray, above 0",
        0.0,
    ),
    row(
        "post_process.volumetric_fog_enabled",
        "Light shafts, GPU only",
    ),
    min(
        "post_process.volumetric_fog_density",
        "Scattering per unit",
        0.0,
    ),
    (
        "post_process.volumetric_fog_anisotropy",
        "Forward scattering",
        Some(-0.95),
        Some(0.95),
    ),
    row("post_process.dof_enabled", "Depth of field"),
    min(
        "post_process.dof_focus_distance",
        "Distance of the sharp plane along the view, above 0",
        0.0,
    ),
    min(
        "post_process.dof_aperture",
        "Blur radius of a point far away, as a share of the image height",
        0.0,
    ),
    (
        "post_process.dof_max_blur",
        "Largest blur radius, as a share of the image height",
        Some(0.0),
        Some(0.1),
    ),
    row(
        "post_process.motion_blur_enabled",
        "Blur along the movement of the camera",
    ),
    unit(
        "post_process.motion_blur_shutter",
        "Share of the frame time that the shutter is open",
    ),
    unit("post_process.film_grain", "Strength of the film grain"),
    (
        "post_process.outline_width",
        "Outline of selected nodes in pixels",
        Some(0.0),
        Some(16.0),
    ),
    unit("post_process.outline_color", "Outline color, RGBA"),
    unit(
        "post_process.outline_hidden_color",
        "Outline color of parts behind other objects, RGBA, alpha 0 for none",
    ),
    row("csm", "Cascaded sun shadows, null for none"),
    (
        "csm.cascade_count",
        "Shadow maps along the view",
        Some(1.0),
        Some(4.0),
    ),
    unit("csm.lambda", "0 splits evenly, 1 logarithmically"),
    min("csm.resolution", "Texels per map side", 16.0),
    min(
        "csm.max_distance",
        "Shadow distance from the camera, above 0",
        0.0,
    ),
    min("csm.depth_bias", "Depth offset against speckles", 0.0),
    min(
        "csm.normal_bias",
        "Offset along the normal in world units",
        0.0,
    ),
    min(
        "sun_softness",
        "Width of the sun at a distance of one. Shadow edges get wider away from what casts them, 0 \
         for sharp ones",
        0.0,
    ),
    row("materials", "Surfaces that nodes refer to by index"),
    unit(
        "materials[].base_color",
        "Linear RGBA. Alpha below 1 is transparent",
    ),
    unit(
        "materials[].metallic",
        "0 for plastic or stone, 1 for metal",
    ),
    unit("materials[].roughness", "0 is a mirror, 1 is chalk"),
    min("materials[].emissive", "Linear RGB the surface emits", 0.0),
    row("materials[].unlit", "Show the color without lighting"),
    min(
        "materials[].alpha_cutoff",
        "Hide pixels below this alpha, above 1 hides all, null for off",
        0.0,
    ),
    row("materials[].blend", "Blend by alpha even when it is 1"),
    row(
        "materials[].blending",
        "How it mixes with what is behind it. add adds its light, for glows and flames. multiply \
         filters what is behind it, for stains and tinted foil",
    ),
    row(
        "materials[].normal_scale",
        "Signed normal map XY scale, negative reverses XY",
    ),
    unit("materials[].occlusion_strength", "Occlusion map strength"),
    min(
        "materials[].emissive_strength",
        "Multiplier for emissive",
        0.0,
    ),
    unit("materials[].clearcoat", "Lacquer layer strength"),
    unit("materials[].clearcoat_roughness", "Lacquer layer roughness"),
    unit("materials[].sheen_color", "Fabric rim color"),
    unit("materials[].sheen_roughness", "Fabric rim roughness"),
    unit("materials[].iridescence", "Thin film strength"),
    min(
        "materials[].iridescence_ior",
        "Thin film refractive index",
        1.0,
    ),
    min(
        "materials[].iridescence_thickness",
        "Thin film thickness in nanometers",
        0.0,
    ),
    row(
        IOR,
        "Refractive index, 0 for legacy specular-glossiness mode, 1 or more otherwise",
    ),
    unit(
        "materials[].transmission",
        "Share of light that passes through",
    ),
    min(
        "materials[].thickness",
        "Depth of the glass below the surface",
        0.0,
    ),
    unit(
        "materials[].attenuation_color",
        "Color of white light after attenuation_distance in the glass",
    ),
    min(
        "materials[].attenuation_distance",
        "Way through the glass to that color, 0 for clear glass",
        0.0,
    ),
    row("materials[].double_sided", "Draw back faces too"),
    row(
        "materials[].physical",
        "Energy-preserving diffuse shading for rough surfaces",
    ),
    row(
        "materials[].shading",
        "Lighting model. toon has flat bands, matcap takes light from matcap_texture, normal and \
         depth show those values. unlit and physical do the same as the fields of that name",
    ),
    (
        "materials[].toon_steps",
        "Bright bands of toon shading",
        Some(1.0),
        Some(255.0),
    ),
    unit(
        "materials[].specular",
        "Strength of the reflection on non-metals",
    ),
    min(
        "materials[].specular_color",
        "Linear RGB tint of the reflection on non-metals",
        0.0,
    ),
    unit(
        "materials[].anisotropy",
        "Stretch of the highlight along the tangent, as on brushed metal",
    ),
    row(
        "materials[].anisotropy_rotation",
        "Turn of that stretch in radians, counter-clockwise from the tangent",
    ),
    row(
        "materials[].line",
        "Width and dashes for a mesh of lines, null for one pixel. Such a line ignores lights, \
         fog and shadows",
    ),
    min(
        "materials[].line.width",
        "Width across the line, above 0",
        0.0,
    ),
    row(
        "materials[].line.units",
        "What width counts, pixels at any distance or world units",
    ),
    min(
        "materials[].line.dash",
        "Length of a dash in world units, 0 for a solid line",
        0.0,
    ),
    min(
        "materials[].line.gap",
        "Length of the gap after each dash in world units",
        0.0,
    ),
    row(
        "materials[].line.dash_offset",
        "World units by which the pattern has moved on",
    ),
    row(
        "materials[].point",
        "Makes primitive point a sprite, and gives the points of a mesh a size. Each shows \
         base_color_texture and faces the camera. null for one pixel",
    ),
    min("materials[].point.size", "Width and height, above 0", 0.0),
    row(
        "materials[].point.units",
        "What size counts, pixels at any distance or world units",
    ),
    row(
        "materials[].point.rotation",
        "Counter-clockwise turn on the screen in radians",
    ),
    row(
        "materials[].point.anchor",
        "Place in the image that lies on the point. [0.5, 1] is the middle of the lower edge",
    ),
    row(
        "materials[].base_color_texture",
        "Image that multiplies base_color, null for none",
    ),
    row("materials[].base_color_texture.file", FILE),
    row(
        "materials[].base_color_texture.offset",
        "Moves the image, in image sizes",
    ),
    row(
        "materials[].base_color_texture.scale",
        "Repeats of the image along u and v",
    ),
    row(
        "materials[].base_color_texture.rotation",
        "Turns the image, in radians",
    ),
    row(
        "materials[].normal_texture",
        "Normal map with +Y up, null for none",
    ),
    row("materials[].normal_texture.file", FILE),
    row(
        "materials[].normal_texture.offset",
        "Moves the image, in image sizes",
    ),
    row(
        "materials[].normal_texture.scale",
        "Repeats of the image along u and v",
    ),
    row(
        "materials[].normal_texture.rotation",
        "Turns the image, in radians",
    ),
    row(
        "materials[].metallic_roughness_texture",
        "Image with roughness in green and metallic in blue, null for none",
    ),
    row("materials[].metallic_roughness_texture.file", FILE),
    row(
        "materials[].metallic_roughness_texture.offset",
        "Moves the image, in image sizes",
    ),
    row(
        "materials[].metallic_roughness_texture.scale",
        "Repeats of the image along u and v",
    ),
    row(
        "materials[].metallic_roughness_texture.rotation",
        "Turns the image, in radians",
    ),
    row(
        "materials[].occlusion_texture",
        "Image with ambient occlusion in red, null for none",
    ),
    row("materials[].occlusion_texture.file", FILE),
    row(
        "materials[].occlusion_texture.offset",
        "Moves the image, in image sizes",
    ),
    row(
        "materials[].occlusion_texture.scale",
        "Repeats of the image along u and v",
    ),
    row(
        "materials[].occlusion_texture.rotation",
        "Turns the image, in radians",
    ),
    row(
        "materials[].emissive_texture",
        "Image that multiplies emissive, null for none",
    ),
    row("materials[].emissive_texture.file", FILE),
    row(
        "materials[].emissive_texture.offset",
        "Moves the image, in image sizes",
    ),
    row(
        "materials[].emissive_texture.scale",
        "Repeats of the image along u and v",
    ),
    row(
        "materials[].emissive_texture.rotation",
        "Turns the image, in radians",
    ),
    row(
        "materials[].matcap_texture",
        "Image of a lit sphere for matcap shading, null for a gray ramp",
    ),
    row("materials[].matcap_texture.file", FILE),
    row("meshes", "Geometry that nodes refer to by index"),
    row("meshes[].topology", "What the indices form"),
    row("meshes[].positions", "x, y, z of each vertex in one list"),
    min(
        "meshes[].indices",
        "Vertex numbers, 3 per triangle, 2 per line. Without them vertices are used in order",
        0.0,
    ),
    row(
        "meshes[].normals",
        "x, y, z per vertex. Computed for triangles when left out",
    ),
    row("meshes[].uvs", "u, v per vertex, origin at the top left"),
    row("meshes[].uvs1", "Second u, v per vertex"),
    row("meshes[].colors", "Linear RGBA per vertex"),
    row(
        "meshes[].tangents",
        "x, y, z and handedness 1 or -1 per vertex",
    ),
    row("nodes", "Objects. A parent comes before its children"),
    row(
        "nodes[].name",
        "Label for people and reports. Left out, it is node and the index, such as node 3",
    ),
    min(
        "nodes[].parent",
        "Index of the parent node, null for a root",
        0.0,
    ),
    row(
        "nodes[].visible",
        "Hides the node and its children when false",
    ),
    row("nodes[].translation", "Position relative to the parent"),
    row(
        "nodes[].rotation",
        "Quaternion as x, y, z, w. [-0.7071068, 0, 0, 0.7071068] lays a plane flat",
    ),
    row("nodes[].scale", "Size per axis, never 0"),
    min(
        "nodes[].material",
        "Index into materials, null for the default",
        0.0,
    ),
    row(
        "nodes[].primitive",
        "Built-in shape about 1 unit in size, null for a group. plane is 2 by 2 and faces +Z, point \
         takes its size from the material",
    ),
    min(
        "nodes[].mesh",
        "Index into meshes, instead of primitive",
        0.0,
    ),
    row(
        "nodes[].cast_shadow",
        "Whether the mesh of this node darkens others. Its children have their own setting",
    ),
    row(
        "nodes[].receive_shadow",
        "Whether shadows darken the mesh of this node",
    ),
];

/// A document with one entry in every list and every optional object present.
const SAMPLE: &str = include_str!("sample.json");

fn template() -> &'static JsonValue {
    static TEMPLATE: OnceLock<JsonValue> = OnceLock::new();
    TEMPLATE.get_or_init(|| parse(SAMPLE).expect("the built-in scene sample is valid JSON"))
}

/// Optional values the sample shows filled in, with what they are when left out.
fn when_missing(path: &str, sample: &JsonValue) -> JsonValue {
    match path {
        "csm"
        | "materials[].alpha_cutoff"
        | "materials[].line"
        | "materials[].point"
        | "nodes[].parent"
        | "nodes[].material"
        | "nodes[].primitive"
        | "nodes[].mesh"
        | "points[].cast_shadow"
        | "spots[].cast_shadow"
        | "sky" => JsonValue::Null,
        _ if path.starts_with("materials[]") && path.ends_with("_texture") => JsonValue::Null,
        "directionals" | "points" | "spots" | "rects" | "materials" | "meshes" => {
            JsonValue::Array(Vec::new())
        }
        _ if numbers_per_vertex(path).is_some() => JsonValue::Null,
        _ => sample.clone(),
    }
}

/// Lists as long as the mesh, with how many numbers belong together.
fn numbers_per_vertex(path: &str) -> Option<usize> {
    match path.strip_prefix("meshes[].")? {
        "indices" => Some(1),
        "uvs" | "uvs1" => Some(2),
        "positions" | "normals" => Some(3),
        "colors" | "tangents" => Some(4),
        _ => None,
    }
}

/// Numbers without a fraction.
const WHOLE: [&str; 7] = [
    "csm.cascade_count",
    "csm.resolution",
    "materials[].toon_steps",
    "meshes[].indices",
    "nodes[].parent",
    "nodes[].material",
    "nodes[].mesh",
];

/// Fields without a default. Their object may still be left out.
fn required(path: &str) -> bool {
    matches!(path, "nodes" | "meshes[].positions") || path.ends_with("_texture.file")
}

/// Left out, it is `node` and the position in the list, so that every node has its own name.
const NAME: &str = "nodes[].name";

/// The accepted texts of a field that does not take any text.
fn words(path: &str) -> Option<&'static [&'static str]> {
    Some(match path {
        "fog.mode" => &["none", "linear", "exp", "exp2"],
        "post_process.tone_map" => &["aces", "agx", "reinhard", "linear", "cineon", "neutral"],
        "materials[].shading" => &[
            "standard", "physical", "unlit", "toon", "matcap", "normal", "depth",
        ],
        "materials[].blending" => &["normal", "add", "multiply"],
        "materials[].line.units" | "materials[].point.units" => &["pixels", "world"],
        "meshes[].topology" => &["triangles", "lines", "points"],
        "nodes[].primitive" => &PRIMITIVES,
        _ => return None,
    })
}

fn nullable(path: &str) -> bool {
    matches!(path, "sun" | "hemisphere" | "environment")
        || !required(path) && matches!(when_missing(path, &JsonValue::Bool(true)), JsonValue::Null)
}

fn kind(value: &JsonValue) -> &'static str {
    match value {
        JsonValue::Null => "null",
        JsonValue::Bool(_) => "true or false",
        JsonValue::Number(_) => "a number",
        JsonValue::String(_) => "a string",
        JsonValue::Numbers(_) | JsonValue::Array(_) => "a list",
        JsonValue::Object(_) => "an object",
    }
}

/// Rejects numbers that an index or a 32-bit float cannot hold. `path` is built on failure.
fn check_number(n: f64, field: &str, path: impl Fn() -> String) -> Result<(), SerializeError> {
    // Validate the disjoint IOR domain before f32 rounding can turn a
    // tiny nonzero declaration into the special zero value.
    if field == IOR && n != 0.0 && n < 1.0 {
        return Err(SerializeError::Schema(format!(
            "`{}` is {n:?}, expected 0 or a finite number that is 1 or more",
            path()
        )));
    }
    let expected = if WHOLE.contains(&field) {
        if n >= 0.0 && n <= f64::from(u32::MAX) && n.fract() == 0.0 {
            return Ok(());
        }
        "a whole number from 0"
    } else {
        if (n as f32).is_finite() {
            return Ok(());
        }
        "a number that fits a 32-bit float"
    };
    Err(SerializeError::Schema(format!(
        "`{}` is {n:?}, expected {expected}",
        path()
    )))
}

/// Fills omitted fields and rejects unknown names and wrong types with their full path.
pub(super) fn complete(mut root: JsonValue) -> Result<JsonValue, SerializeError> {
    if !root.as_object("scene")?.contains_key("nodes") {
        return Err(SerializeError::Schema(
            "missing field `nodes`, the list of objects in the scene".into(),
        ));
    }
    merge(&mut root, template(), "", "")?;
    Ok(root)
}

/// `path` is what the caller wrote, `field` the same with `[]` for list positions.
fn merge(
    value: &mut JsonValue,
    sample: &JsonValue,
    path: &str,
    field: &str,
) -> Result<(), SerializeError> {
    if nullable(field) && matches!(value, JsonValue::Null) {
        return Ok(());
    }
    let mismatch = |found: &JsonValue, expected: &str| {
        Err(SerializeError::Schema(format!(
            "`{path}` is {}, expected {expected}",
            kind(found)
        )))
    };
    match (value, sample) {
        (JsonValue::Object(map), JsonValue::Object(known)) => {
            let join = |at: &str, key: &str| {
                if at.is_empty() {
                    key.to_owned()
                } else {
                    format!("{at}.{key}")
                }
            };
            // The smallest name, so the message does not depend on hash order.
            if let Some(unknown) = map.keys().filter(|k| !known.contains_key(*k)).min() {
                let mut message = format!("unknown field `{}`", join(path, unknown));
                if let Some(near) = nearest(unknown, known) {
                    let _ = write!(message, ", did you mean `{near}`?");
                }
                return Err(SerializeError::Schema(message));
            }
            let mut names: Vec<_> = known.keys().collect();
            names.sort();
            for key in names {
                let field = join(field, key);
                match map.get_mut(key) {
                    Some(child) => merge(child, &known[key], &join(path, key), &field)?,
                    None if required(&field) => {
                        return Err(SerializeError::Schema(format!(
                            "missing field `{}`",
                            join(path, key)
                        )));
                    }
                    None if field == NAME => {
                        let index = path.trim_matches(|c: char| !c.is_ascii_digit());
                        map.insert(key.clone(), JsonValue::String(format!("node {index}")));
                    }
                    None => {
                        map.insert(key.clone(), when_missing(&field, &known[key]));
                    }
                }
            }
            Ok(())
        }
        (JsonValue::Numbers(items), JsonValue::Numbers(known)) => {
            match numbers_per_vertex(field) {
                Some(n) if !items.len().is_multiple_of(n) => {
                    return Err(SerializeError::Schema(format!(
                        "`{path}` has {} numbers, expected {n} per vertex",
                        items.len()
                    )));
                }
                None if items.len() != known.len() => return wrong_length(path, known),
                _ => {}
            }
            for (i, n) in items.iter().enumerate() {
                check_number(*n, field, || format!("{path}[{i}]"))?;
            }
            Ok(())
        }
        (JsonValue::Array(items), JsonValue::Numbers(known)) => {
            if numbers_per_vertex(field).is_none() {
                return wrong_length(path, known);
            }
            let other = |v: &JsonValue| !matches!(v, JsonValue::Number(_));
            match items.iter().position(other) {
                Some(i) => Err(SerializeError::Schema(format!(
                    "`{path}[{i}]` is {}, expected a number",
                    kind(&items[i])
                ))),
                None => Ok(()),
            }
        }
        (JsonValue::Numbers(_), JsonValue::Array(_)) => Err(SerializeError::Schema(format!(
            "`{path}[0]` is a number, expected an object"
        ))),
        (JsonValue::Array(items), JsonValue::Array(known)) => {
            for (i, item) in items.iter_mut().enumerate() {
                merge(
                    item,
                    &known[0],
                    &format!("{path}[{i}]"),
                    &format!("{field}[]"),
                )?;
            }
            Ok(())
        }
        (JsonValue::Number(n), JsonValue::Number(_)) => check_number(*n, field, || path.to_owned()),
        (JsonValue::String(text), JsonValue::String(_)) => match words(field) {
            Some(words) if !words.contains(&text.as_str()) => Err(SerializeError::Schema(format!(
                "`{path}` is `{text}`, expected one of {}",
                words.join(", ")
            ))),
            _ => Ok(()),
        },
        (JsonValue::Bool(_), JsonValue::Bool(_)) => Ok(()),
        (found, expected) => mismatch(found, kind(expected)),
    }
}

fn wrong_length(path: &str, known: &[f64]) -> Result<(), SerializeError> {
    Err(SerializeError::Schema(format!(
        "`{path}` needs a list of {} numbers",
        known.len()
    )))
}

/// Closest known name within two edits.
fn nearest<'a>(word: &str, known: &'a HashMap<String, JsonValue>) -> Option<&'a str> {
    known
        .keys()
        .map(|name| (edits(word, name), name.as_str()))
        .filter(|(distance, _)| *distance <= 2)
        .min()
        .map(|(_, name)| name)
}

fn edits(a: &str, b: &str) -> usize {
    let mut line: Vec<usize> = (0..=b.len()).collect();
    for (i, x) in a.bytes().enumerate() {
        let mut diagonal = line[0];
        line[0] = i + 1;
        for (j, y) in b.bytes().enumerate() {
            let replace = diagonal + usize::from(x != y);
            diagonal = line[j + 1];
            line[j + 1] = replace.min(line[j] + 1).min(diagonal + 1);
        }
    }
    line[b.len()]
}

impl SceneDocument {
    /// JSON Schema (draft 2020-12) of the scene format, with a meaning, default and range
    /// for every field. Tools and language models can write a valid scene from it alone.
    #[must_use]
    pub fn json_schema() -> String {
        let mut out = String::from(
            "{\"$schema\":\"https://json-schema.org/draft/2020-12/schema\",\
             \"title\":\"Tria.rs scene\",",
        );
        schema_of(&mut out, template(), "");
        out.push('}');
        out
    }
}

fn schema_of(out: &mut String, sample: &JsonValue, field: &str) {
    let row = FIELDS.iter().find(|r| r.0 == field);
    if let Some((_, text, ..)) = row {
        out.push_str("\"description\":");
        write_json_str(out, text);
        out.push(',');
    }
    let kind = |name: &str| {
        if nullable(field) {
            format!("\"type\":[\"{name}\",\"null\"]")
        } else {
            format!("\"type\":\"{name}\"")
        }
    };
    let limits = |out: &mut String| {
        if field == IOR {
            out.push_str(",\"oneOf\":[{\"const\":0},{\"minimum\":1}]");
            return;
        }
        let (low, high) = row.map_or((None, None), |r| (r.2, r.3));
        for (name, limit) in [("minimum", low), ("maximum", high)] {
            if let Some(limit) = limit {
                let _ = write!(out, ",\"{name}\":{limit}");
            }
        }
    };
    let options = |out: &mut String, words: &[&str]| {
        out.push_str(",\"enum\":[");
        for (i, word) in words.iter().enumerate() {
            let _ = write!(out, "{}\"{word}\"", if i > 0 { "," } else { "" });
        }
        out.push_str(if nullable(field) { ",null]" } else { "]" });
    };
    let number = if WHOLE.contains(&field) {
        "integer"
    } else {
        "number"
    };
    match sample {
        JsonValue::Object(map) => {
            out.push_str(&kind("object"));
            out.push_str(",\"additionalProperties\":false,");
            let join = |key: &str| {
                if field.is_empty() {
                    key.to_owned()
                } else {
                    format!("{field}.{key}")
                }
            };
            let mut names: Vec<_> = map.keys().collect();
            names.sort();
            // No object has more than one.
            if let Some(key) = names.iter().find(|key| required(&join(key))) {
                let _ = write!(out, "\"required\":[\"{key}\"],");
            }
            out.push_str("\"properties\":{");
            for (i, key) in names.into_iter().enumerate() {
                if i > 0 {
                    out.push(',');
                }
                write_json_str(out, key);
                out.push_str(":{");
                schema_of(out, &map[key], &join(key));
                out.push('}');
            }
            out.push('}');
        }
        JsonValue::Numbers(items) => {
            let n = items.len();
            let any_length = numbers_per_vertex(field).is_some();
            out.push_str(&kind("array"));
            if !any_length {
                let _ = write!(out, ",\"minItems\":{n},\"maxItems\":{n}");
            }
            let _ = write!(out, ",\"items\":{{\"type\":\"{number}\"");
            limits(out);
            out.push('}');
            if !any_length {
                write_default(out, sample, field);
            }
        }
        JsonValue::Array(items) => {
            out.push_str(&kind("array"));
            out.push_str(",\"items\":{");
            schema_of(out, &items[0], &format!("{field}[]"));
            out.push('}');
        }
        JsonValue::Number(_) => {
            out.push_str(&kind(number));
            limits(out);
            write_default(out, sample, field);
        }
        JsonValue::String(_) => {
            out.push_str(&kind("string"));
            if let Some(words) = words(field) {
                options(out, words);
            }
            if !required(field) && field != NAME {
                write_default(out, sample, field);
            }
        }
        JsonValue::Bool(_) => {
            out.push_str(&kind("boolean"));
            write_default(out, sample, field);
        }
        JsonValue::Null => out.push_str("\"type\":\"null\""),
    }
}

fn write_default(out: &mut String, sample: &JsonValue, field: &str) {
    out.push_str(",\"default\":");
    write_value(out, &when_missing(field, sample));
}

fn write_value(out: &mut String, value: &JsonValue) {
    match value {
        JsonValue::Null => out.push_str("null"),
        JsonValue::Bool(v) => {
            let _ = write!(out, "{v}");
        }
        JsonValue::Number(v) => {
            let _ = write!(out, "{v}");
        }
        JsonValue::String(v) => write_json_str(out, v),
        JsonValue::Numbers(items) => {
            out.push('[');
            for (i, item) in items.iter().enumerate() {
                let _ = write!(out, "{}{item}", if i > 0 { "," } else { "" });
            }
            out.push(']');
        }
        // Defaults of other lists and objects are empty.
        JsonValue::Array(_) => out.push_str("[]"),
        JsonValue::Object(_) => out.push_str("{}"),
    }
}

#[cfg(test)]
mod tests {
    use tria_render::Blending;

    use super::*;
    use crate::serialize::{
        SerializedCamera, SerializedMatcap, SerializedMaterial, SerializedNode, SerializedShading,
        SerializedSky, SerializedSun, SerializedTexture,
    };
    use tria_geometry::MeshData;
    use tria_math::Vec3;
    use tria_render::{
        CsmSettings, DirectionalLight, Fog, IblData, LightShadow, LightingRig, LineStyle, Material,
        PointLight, PointStyle, PostProcessConfig, RectAreaLight, SpotLight, Sun,
    };

    fn paths(value: &JsonValue, at: &str, out: &mut Vec<String>) {
        match value {
            JsonValue::Object(map) => {
                for (key, child) in map {
                    let path = if at.is_empty() {
                        key.clone()
                    } else {
                        format!("{at}.{key}")
                    };
                    out.push(path.clone());
                    paths(child, &path, out);
                }
            }
            JsonValue::Array(items) => {
                paths(&items[0], &format!("{at}[]"), out);
            }
            _ => {}
        }
    }

    fn sorted_paths(value: &JsonValue) -> Vec<String> {
        let mut out = Vec::new();
        paths(value, "", &mut out);
        out.sort();
        out
    }

    /// The document whose values are the engine defaults.
    fn defaults(fog: Fog) -> SceneDocument {
        SceneDocument {
            version: "1.0.0".into(),
            camera: SerializedCamera {
                eye: [0.0, 2.0, 6.0],
                target: [0.0; 3],
                up: [0.0, 1.0, 0.0],
                fov_y: 0.9,
                aspect: 1.777_777_8,
                near: 0.1,
                far: 200.0,
            },
            clear: crate::app::AppConfig::default().clear_color,
            ambient: crate::serialize::default_ambient(),
            time: 0.0,
            sun: Some(SerializedSun::from(Sun::default())),
            directionals: vec![DirectionalLight::default()],
            points: vec![PointLight {
                position: Vec3::ZERO,
                color: [1.0; 3],
                intensity: 1.0,
                range: 10.0,
            }],
            spots: vec![SpotLight {
                position: Vec3::ZERO,
                direction: Vec3::Y * -1.0,
                color: [1.0; 3],
                intensity: 1.0,
                range: 10.0,
                inner_angle: 0.3,
                outer_angle: 0.5,
            }],
            rects: vec![RectAreaLight::default()],
            spot_shadows: vec![LightShadow::default()],
            point_shadows: vec![LightShadow::default()],
            hemisphere: LightingRig::default().hemisphere,
            environment: LightingRig::default().environment,
            sky: SerializedSky::new(&IblData::procedural_studio(1.0)),
            fog,
            post_process: PostProcessConfig::default(),
            csm: Some(CsmSettings::default()),
            sun_softness: 0.0,
            materials: vec![SerializedMaterial {
                alpha_cutoff: Some(0.5),
                line: Some(LineStyle::default()),
                point: Some(PointStyle::default()),
                base_color_texture: Some(SerializedTexture::new("image.png")),
                normal_texture: Some(SerializedTexture::new("image.png")),
                metallic_roughness_texture: Some(SerializedTexture::new("image.png")),
                occlusion_texture: Some(SerializedTexture::new("image.png")),
                emissive_texture: Some(SerializedTexture::new("image.png")),
                matcap_texture: Some(SerializedMatcap {
                    file: "image.png".into(),
                }),
                ..SerializedMaterial::from(&Material::default())
            }],
            meshes: vec![triangle().into()],
            nodes: vec![SerializedNode {
                name: "node".into(),
                parent: Some(0),
                visible: true,
                translation: [0.0; 3],
                rotation: [0.0, 0.0, 0.0, 1.0],
                scale: [1.0; 3],
                material: Some(0),
                primitive: Some("box".into()),
                mesh: Some(0),
                cast_shadow: true,
                receive_shadow: true,
            }],
        }
    }

    /// The mesh of the sample, with every stream.
    fn triangle() -> MeshData {
        let positions = vec![Vec3::ZERO, Vec3::X, Vec3::Y];
        let mut vertices = MeshData::from_positions(positions, vec![0, 1, 2])
            .unwrap()
            .vertices()
            .to_vec();
        vertices[1].uv = [1.0, 0.0];
        vertices[2].uv = [0.0, 1.0];
        MeshData::from_vertices(vertices, vec![0, 1, 2])
            .unwrap()
            .with_uv1(vec![[0.0; 2], [1.0, 0.0], [0.0, 1.0]])
            .unwrap()
            .with_colors(vec![[1.0; 4]; 3])
            .unwrap()
            .with_tangents(vec![[1.0, 0.0, 0.0, 1.0]; 3])
            .unwrap()
    }

    #[test]
    fn table_sample_and_writer_agree_on_every_field() {
        let mut table: Vec<String> = FIELDS.iter().map(|r| r.0.to_owned()).collect();
        table.sort();
        assert_eq!(table, sorted_paths(template()));

        // The writer omits fog fields that a mode does not use, so join the modes.
        let mut written = Vec::new();
        let color = [0.5; 3];
        for fog in [
            Fog::None,
            Fog::Exp {
                color,
                density: 0.02,
            },
            Fog::Linear {
                color,
                near: 10.0,
                far: 100.0,
            },
        ] {
            let json = parse(&defaults(fog).to_json().unwrap()).unwrap();
            written.extend(sorted_paths(&json));
            // Every value the writer emits equals the sample, so the sample cannot drift
            // from the engine defaults.
            let mut filled = json.clone();
            merge(&mut filled, template(), "", "").unwrap();
            let (JsonValue::Object(a), JsonValue::Object(b)) = (&filled, template()) else {
                unreachable!()
            };
            for (key, value) in b.iter().filter(|(key, _)| *key != "fog") {
                assert_eq!(&a[key], value, "{key}");
            }
        }
        // These are written only when they differ from the default.
        let mut rare = defaults(Fog::None);
        rare.ambient = [0.5; 3];
        rare.hemisphere.as_mut().unwrap().intensity = 2.0;
        rare.environment.as_mut().unwrap().intensity = 2.0;
        rare.materials[0].physical = true;
        rare.sun_softness = 0.05;
        rare.post_process = PostProcessConfig {
            dof_enabled: true,
            dof_focus_distance: 5.0,
            dof_aperture: 0.03,
            dof_max_blur: 0.05,
            motion_blur_enabled: true,
            motion_blur_shutter: 0.25,
            film_grain: 0.5,
            outline_width: 3.0,
            outline_color: [0.5; 4],
            outline_hidden_color: [0.5; 4],
            ..Default::default()
        };
        let turned = |file: &str| SerializedTexture {
            offset: [0.5; 2],
            scale: [2.0; 2],
            rotation: 1.0,
            ..SerializedTexture::new(file)
        };
        rare.materials.push(SerializedMaterial {
            physical: false,
            shading: SerializedShading::Toon,
            toon_steps: 4,
            specular: 0.5,
            specular_color: [0.5; 3],
            anisotropy: 0.5,
            anisotropy_rotation: 0.5,
            blending: Blending::Add,
            thickness: 0.5,
            attenuation_color: [0.5, 1.0, 1.0],
            attenuation_distance: 2.0,
            base_color_texture: Some(turned("a.png")),
            normal_texture: Some(turned("a.png")),
            metallic_roughness_texture: Some(turned("a.png")),
            occlusion_texture: Some(turned("a.png")),
            emissive_texture: Some(turned("a.png")),
            ..rare.materials[0].clone()
        });
        rare.nodes.push(SerializedNode {
            cast_shadow: false,
            receive_shadow: false,
            ..rare.nodes[0].clone()
        });
        let points = MeshData::from_points(triangle().vertices().to_vec(), vec![0]).unwrap();
        rare.meshes.push(points.into());
        let json = parse(&rare.to_json().unwrap()).unwrap();
        written.extend(sorted_paths(&json));
        for list in ["meshes", "materials", "nodes"] {
            if let JsonValue::Array(items) = &json.as_object("").unwrap()[list] {
                let paths = sorted_paths(&items[1]);
                written.extend(paths.iter().map(|p| format!("{list}[].{p}")));
            }
        }
        written.sort();
        written.dedup();
        assert_eq!(written, table);
    }

    #[test]
    fn schema_is_valid_json_and_states_defaults_and_ranges() {
        let schema = parse(&SceneDocument::json_schema()).unwrap();
        let get = |value: &JsonValue, keys: &[&str]| {
            keys.iter().fold(value.clone(), |v, k| {
                v.as_object(k).unwrap().get(*k).unwrap().clone()
            })
        };
        let roughness = get(
            &schema,
            &[
                "properties",
                "materials",
                "items",
                "properties",
                "roughness",
            ],
        );
        assert_eq!(get(&roughness, &["maximum"]), JsonValue::Number(1.0));
        assert_eq!(get(&roughness, &["default"]), JsonValue::Number(0.55));
        let cutoff = get(
            &schema,
            &[
                "properties",
                "materials",
                "items",
                "properties",
                "alpha_cutoff",
            ],
        );
        assert_eq!(get(&cutoff, &["minimum"]), JsonValue::Number(0.0));
        assert_eq!(get(&cutoff, &["default"]), JsonValue::Null);
        assert!(
            !cutoff
                .as_object("alpha_cutoff")
                .unwrap()
                .contains_key("maximum")
        );
        let normal_scale = get(
            &schema,
            &[
                "properties",
                "materials",
                "items",
                "properties",
                "normal_scale",
            ],
        );
        assert_eq!(get(&normal_scale, &["default"]), JsonValue::Number(1.0));
        let normal_scale = normal_scale.as_object("normal_scale").unwrap();
        assert!(!normal_scale.contains_key("minimum"));
        assert!(!normal_scale.contains_key("maximum"));
        let ior = get(
            &schema,
            &["properties", "materials", "items", "properties", "ior"],
        );
        assert_eq!(get(&ior, &["default"]), JsonValue::Number(1.5));
        let JsonValue::Array(ranges) = get(&ior, &["oneOf"]) else {
            panic!("IOR schema must express the disjoint range");
        };
        assert_eq!(ranges.len(), 2);
        assert_eq!(get(&ranges[0], &["const"]), JsonValue::Number(0.0));
        assert_eq!(get(&ranges[1], &["minimum"]), JsonValue::Number(1.0));
        assert!(!ior.as_object("ior").unwrap().contains_key("minimum"));
    }

    #[test]
    fn omitted_fields_equal_engine_defaults() {
        let short = SceneDocument::from_json(
            r#"{"materials":[{}],"nodes":[{"primitive":"box","material":0}]}"#,
        )
        .unwrap();
        let material = short.materials[0].to_material().unwrap();
        assert_eq!(
            SerializedMaterial::from(&material),
            SerializedMaterial::from(&Material::default())
        );
        assert_eq!(short.csm, None);
        assert_eq!(short.post_process, PostProcessConfig::default());
        assert_eq!(short.nodes[0].scale, [1.0; 3]);
        assert_eq!(short.nodes[0].name, "node 0");
        // Writing and reading again is a fixed point.
        let json = short.to_json().unwrap();
        assert_eq!(SceneDocument::from_json(&json).unwrap(), short);
    }

    #[test]
    fn mistakes_are_located() {
        for (scene, message) in [
            (
                r#"{"nodes":[{"parent":0.5}]}"#,
                "`nodes[0].parent` is 0.5, expected a whole number from 0",
            ),
            (
                r#"{"nodes":[{},{"scale":[1,1e300,1]}]}"#,
                "`nodes[1].scale[1]` is 1e300, expected a number that fits a 32-bit float",
            ),
            (
                r#"{"nodes":[7]}"#,
                "`nodes[0]` is a number, expected an object",
            ),
            ("{}", "missing field `nodes`"),
            (r#"{"node":[],"nodes":[]}"#, "did you mean `nodes`?"),
            (
                r#"{"nodes":[{},{"scale":2}]}"#,
                "`nodes[1].scale` is a number, expected a list",
            ),
            (
                r#"{"nodes":[{"translation":[1,2]}]}"#,
                "`nodes[0].translation` needs a list of 3 numbers",
            ),
            (
                r#"{"nodes":[],"sun":3}"#,
                "`sun` is a number, expected an object",
            ),
        ] {
            let error = SceneDocument::from_json(scene).unwrap_err().to_string();
            assert!(error.contains(message), "{scene}: {error}");
        }
        assert!(
            SceneDocument::from_json(r#"{"nodes":[],"sun":null}"#)
                .unwrap()
                .sun
                .is_none()
        );
    }
}
