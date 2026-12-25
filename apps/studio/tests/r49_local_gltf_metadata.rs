//! Public native Studio local-file metadata adoption. Independent synthetic
//! glTF/GLB fixtures; no external assets and no browser/physical GPU claim.
use std::sync::Arc;
use tria::prelude::*;
use tria_studio::{Exhibit, SCENE_COUNT};

const SIZE: [u32; 2] = [157, 113];
const POS: [[f32; 3]; 3] = [[-0.21, -0.25, 0.25], [0.21, -0.25, 0.25], [0., 0.25, 0.25]];
const BASE: [f32; 4] = [0.75, 0.5, 0.875, 1.];
const XS: [f32; 3] = [-0.65, 0., 0.65];
const COLORS: [[f32; 3]; 3] = [[1., 0., 0.], [0., 1., 0.], [1.; 3]];
const IMG: [u8; 16] = [
    255, 0, 0, 255, 0, 0, 255, 255, 255, 0, 0, 255, 0, 0, 255, 255,
];
const UV: [f32; 2] = [0.4, 0.25];

#[derive(Clone, Copy, Debug)]
enum Encoding {
    Json,
    Glb,
}
const ENCODINGS: [Encoding; 2] = [Encoding::Json, Encoding::Glb];

// Local tiny base64 builder to generate independent embedded glTF test input
// without adding any package dependency or reading a fixture from disk.
fn base64(bytes: &[u8]) -> String {
    const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(bytes.len().div_ceil(3) * 4);
    for c in bytes.chunks(3) {
        let a = u32::from(c[0]);
        let b = u32::from(c.get(1).copied().unwrap_or(0));
        let d = u32::from(c.get(2).copied().unwrap_or(0));
        let n = (a << 16) | (b << 8) | d;
        for shift in [18, 12, 6, 0] {
            let pad = (shift == 6 && c.len() < 2) || (shift == 0 && c.len() < 3);
            out.push(if pad {
                '='
            } else {
                ALPHABET[((n >> shift) & 63) as usize] as char
            });
        }
    }
    out
}
fn document(body: &str, wire: &[u8], encoding: Encoding) -> Vec<u8> {
    let uri = match encoding {
        Encoding::Json => format!(
            ",\"uri\":\"data:application/octet-stream;base64,{}\"",
            base64(wire)
        ),
        Encoding::Glb => String::new(),
    };
    let mut text = format!(
        "{{\"asset\":{{\"version\":\"2.0\"}},\"buffers\":[{{\"byteLength\":{}{uri}}}],{body}}}",
        wire.len()
    )
    .into_bytes();
    if matches!(encoding, Encoding::Json) {
        return text;
    }
    text.resize(text.len().next_multiple_of(4), b' ');
    let mut bin = wire.to_vec();
    bin.resize(bin.len().next_multiple_of(4), 0);
    let total = 12 + 8 + text.len() + 8 + bin.len();
    let mut glb = b"glTF".to_vec();
    glb.extend(2_u32.to_le_bytes());
    glb.extend((total as u32).to_le_bytes());
    glb.extend((text.len() as u32).to_le_bytes());
    glb.extend(b"JSON");
    glb.extend(text);
    glb.extend((bin.len() as u32).to_le_bytes());
    glb.extend(b"BIN\0");
    glb.extend(bin);
    assert_eq!(glb.len(), total);
    glb
}
fn floats(wire: &mut Vec<u8>, rows: impl IntoIterator<Item = f32>) {
    wire.extend(rows.into_iter().flat_map(f32::to_le_bytes));
}
fn vertices(wire: &mut Vec<u8>) {
    floats(wire, POS.into_iter().flatten());
    floats(wire, [[0., 0., 1.]; 3].into_iter().flatten());
}
fn material(c: [f32; 4]) -> String {
    format!(
        "{{\"pbrMetallicRoughness\":{{\"baseColorFactor\":{c:?}}},\"extensions\":{{\"KHR_materials_unlit\":{{}}}}}}"
    )
}
fn primitive(mat: usize, uv: bool) -> String {
    let uv = if uv { ",\"TEXCOORD_0\":2" } else { "" };
    format!(
        "{{\"primitives\":[{{\"attributes\":{{\"POSITION\":0,\"NORMAL\":1{uv}}},\"material\":{mat}}}]}}"
    )
}
fn tint(c: [f32; 3]) -> [f32; 4] {
    [BASE[0] * c[0], BASE[1] * c[1], BASE[2] * c[2], BASE[3]]
}
#[derive(Clone, Copy)]
enum ColorFixture {
    Instanced,
    Baked,
    White,
}
fn color_file(kind: ColorFixture, encoding: Encoding) -> Vec<u8> {
    let mut wire = Vec::new();
    vertices(&mut wire);
    floats(&mut wire, XS.into_iter().flat_map(|x| [x, -0.28, 0.]));
    floats(&mut wire, COLORS.into_iter().flatten());
    assert_eq!(wire.len(), 144);
    let (extensions, materials, meshes, nodes, roots) = if matches!(kind, ColorFixture::Instanced) {
        (
            "\"extensionsUsed\":[\"EXT_mesh_gpu_instancing\",\"KHR_materials_unlit\"],\"extensionsRequired\":[\"EXT_mesh_gpu_instancing\"]".to_owned(),
            material(BASE),
            primitive(0,false),
            r#"{"name":"group","mesh":0,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"TRANSLATION":2,"_COLOR_0":3}}}},{"name":"peer","mesh":0,"translation":[0,0.5,0]}"#.to_owned(),
            "[0,1]",
        )
    } else {
        let colors = if matches!(kind, ColorFixture::Baked) {
            COLORS
        } else {
            [[1.; 3]; 3]
        };
        let mats = colors.map(|c| material(tint(c))).join(",");
        let meshes = [0, 1, 2].map(|i| primitive(i, false)).join(",");
        let mut nodes = (0..3)
            .map(|i| {
                format!(
                    "{{\"name\":\"instance {i}\",\"mesh\":{i},\"translation\":[{},-0.28,0]}}",
                    XS[i]
                )
            })
            .collect::<Vec<_>>();
        nodes.push(r#"{"name":"peer","mesh":2,"translation":[0,0.5,0]}"#.to_owned());
        (
            "\"extensionsUsed\":[\"KHR_materials_unlit\"]".into(),
            mats,
            meshes,
            nodes.join(","),
            "[0,1,2,3]",
        )
    };
    let body = format!(
        r#"{extensions},"bufferViews":[{{"buffer":0,"byteLength":36}},{{"buffer":0,"byteOffset":36,"byteLength":36}},{{"buffer":0,"byteOffset":72,"byteLength":36}},{{"buffer":0,"byteOffset":108,"byteLength":36}}],
 "accessors":[{{"bufferView":0,"componentType":5126,"type":"VEC3","count":3,"min":[-0.21,-0.25,0.25],"max":[0.21,0.25,0.25]}},{{"bufferView":1,"componentType":5126,"type":"VEC3","count":3}},{{"bufferView":2,"componentType":5126,"type":"VEC3","count":3}},{{"bufferView":3,"componentType":5126,"type":"VEC3","count":3}}],
 "materials":[{materials}],"meshes":[{meshes}],"nodes":[{nodes}],"scenes":[{{"nodes":{roots}}}],"scene":0"#
    );
    document(&body, &wire, encoding)
}
#[derive(Clone, Copy)]
enum FilterFixture {
    Explicit,
    Default,
    Baked,
}
fn filter_file(kind: FilterFixture, encoding: Encoding) -> Vec<u8> {
    let mut wire = Vec::new();
    vertices(&mut wire);
    floats(&mut wire, [UV; 3].into_iter().flatten());
    assert_eq!(wire.len(), 96);
    let png = tria::render::encode_png(2, 2, &IMG).unwrap();
    wire.extend(&png);
    let mag = if matches!(kind, FilterFixture::Explicit) {
        9728
    } else {
        9729
    };
    let min0 = if matches!(kind, FilterFixture::Explicit) {
        9728
    } else {
        9987
    };
    let min1 = if matches!(kind, FilterFixture::Explicit) {
        9729
    } else {
        9987
    };
    let mats = if matches!(kind, FilterFixture::Baked) {
        [material([1., 0., 0., 1.]), material([0.7, 0., 0.3, 1.])].join(",")
    } else {
        [0,1].map(|i|format!("{{\"pbrMetallicRoughness\":{{\"baseColorTexture\":{{\"index\":{i}}}}},\"extensions\":{{\"KHR_materials_unlit\":{{}}}}}}")).join(",")
    };
    let meshes = [primitive(0, true), primitive(1, true)].join(",");
    let body = format!(
        r#""extensionsUsed":["KHR_materials_unlit"],
 "bufferViews":[{{"buffer":0,"byteLength":36}},{{"buffer":0,"byteOffset":36,"byteLength":36}},{{"buffer":0,"byteOffset":72,"byteLength":24}},{{"buffer":0,"byteOffset":96,"byteLength":{png_len}}}],
 "accessors":[{{"bufferView":0,"componentType":5126,"type":"VEC3","count":3,"min":[-0.21,-0.25,0.25],"max":[0.21,0.25,0.25]}},{{"bufferView":1,"componentType":5126,"type":"VEC3","count":3}},{{"bufferView":2,"componentType":5126,"type":"VEC2","count":3}}],
 "images":[{{"bufferView":3,"mimeType":"image/png"}}],"samplers":[{{"magFilter":{mag},"minFilter":{min0}}},{{"magFilter":9729,"minFilter":{min1}}}],"textures":[{{"sampler":0,"source":0}},{{"sampler":1,"source":0}}],
 "materials":[{mats}],"meshes":[{meshes}],"nodes":[{{"name":"nearest","mesh":0,"translation":[-0.38,0,0]}},{{"name":"linear","mesh":1,"translation":[0.38,0,0]}}],"scenes":[{{"nodes":[0,1]}}],"scene":0"#,
        png_len = png.len()
    );
    document(&body, &wire, encoding)
}

fn node(stage: &Stage, name: &str) -> NodeId {
    let found = stage
        .scene
        .world_nodes()
        .unwrap()
        .into_iter()
        .filter(|n| stage.scene.node(n.id).unwrap().name() == name)
        .collect::<Vec<_>>();
    assert_eq!(found.len(), 1, "{name}");
    found[0].id
}
fn mat<'a>(stage: &'a Stage, name: &str) -> &'a Material {
    let b = stage.node_bindings(node(stage, name));
    assert_eq!(b.len(), 1);
    stage.materials.get(b[0].material).unwrap()
}
fn capture(ex: &mut Exhibit) -> SoftwareFramebuffer {
    ex.set_post_process(PostProcessConfig {
        tone_map: ToneMapMode::Linear,
        ..Default::default()
    })
    .unwrap();
    let (frame, _) = ex
        .frame_sized(SIZE[0], SIZE[1], 0., 0., 0., 0.65, 0.)
        .unwrap();
    let mut im = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    im.render_with_workers(&frame, 1).unwrap();
    assert!(im.depth().iter().filter(|&&d| d < 1.).count() > 80);
    im
}
fn diff(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}
fn near(a: [f32; 4], b: [f32; 4]) -> bool {
    a.into_iter().zip(b).all(|(a, b)| (a - b).abs() < 1e-6)
}

#[test]
fn r49_studio_prior_baked_oracles_and_default_samplers() {
    for encoding in ENCODINGS {
        let mut bake = Exhibit::load(&color_file(ColorFixture::Baked, encoding)).unwrap();
        let mut white = Exhibit::load(&color_file(ColorFixture::White, encoding)).unwrap();
        assert_eq!(bake.mode(), SCENE_COUNT);
        let effect = diff(&capture(&mut bake), &capture(&mut white));
        assert!(effect > 50);
        let mut ordinary = Exhibit::load(&filter_file(FilterFixture::Default, encoding)).unwrap();
        let a = mat(ordinary.stage(), "nearest").texture.as_ref().unwrap();
        let b = mat(ordinary.stage(), "linear").texture.as_ref().unwrap();
        assert_eq!(a.filter(), TextureFilter::Linear);
        assert!(!a.linear_level_zero());
        assert!(Arc::ptr_eq(a, b) && near(a.sample(UV), [0.7, 0., 0.3, 1.]));
        let mut wanted = Exhibit::load(&filter_file(FilterFixture::Baked, encoding)).unwrap();
        let filter_effect = diff(&capture(&mut ordinary), &capture(&mut wanted));
        assert!(filter_effect > 30);
        println!(
            "R49_STUDIO/positive {encoding:?} baked_effect={effect} filter_effect={filter_effect}"
        );
    }
}
#[test]
fn r49_studio_desired_instance_rgb_local_file() {
    let mut ok = true;
    for encoding in ENCODINGS {
        let mut actual = Exhibit::load(&color_file(ColorFixture::Instanced, encoding)).unwrap();
        let mut desired = Exhibit::load(&color_file(ColorFixture::Baked, encoding)).unwrap();
        let mut old = Exhibit::load(&color_file(ColorFixture::White, encoding)).unwrap();
        let a = capture(&mut actual);
        let b = capture(&mut desired);
        let c = capture(&mut old);
        let effect = diff(&b, &c);
        assert!(effect > 50);
        let mismatch = diff(&a, &b);
        let old_equal = diff(&a, &c) == 0;
        let s = actual.stage();
        let names = ["instance 0", "instance 1", "instance 2", "peer"];
        let colors = names.map(|name| mat(s, name).base_color);
        let expected = [tint(COLORS[0]), tint(COLORS[1]), BASE, BASE];
        let geometry = names.map(|name| s.node_bindings(node(s, name))[0].mesh);
        assert_eq!(geometry, [geometry[0]; 4]);
        let ignored = actual
            .warnings
            .iter()
            .any(|w| w.contains("custom instance attributes ignored"));
        println!(
            "R49_STUDIO/color {encoding:?} effect={effect} mismatch={mismatch} old_equal={old_equal} factors_exact={} variants={} ignored={ignored}",
            colors == expected,
            s.materials.len()
        );
        ok &=
            colors == expected && s.materials.len() == 3 && mismatch == 0 && !old_equal && !ignored;
    }
    assert!(
        ok,
        "R49 desired Studio local file retains instance RGB metadata"
    );
}
#[test]
fn r49_studio_desired_explicit_sampler_local_file() {
    let mut ok = true;
    for encoding in ENCODINGS {
        let mut actual = Exhibit::load(&filter_file(FilterFixture::Explicit, encoding)).unwrap();
        let mut desired = Exhibit::load(&filter_file(FilterFixture::Baked, encoding)).unwrap();
        let mut old = Exhibit::load(&filter_file(FilterFixture::Default, encoding)).unwrap();
        let d = diff(&capture(&mut actual), &capture(&mut desired));
        let old_equal = diff(&capture(&mut actual), &capture(&mut old)) == 0;
        let a = mat(actual.stage(), "nearest").texture.as_ref().unwrap();
        let b = mat(actual.stage(), "linear").texture.as_ref().unwrap();
        let policies = a.filter() == TextureFilter::Nearest
            && !a.linear_level_zero()
            && b.filter() == TextureFilter::Linear
            && b.linear_level_zero();
        let split = !Arc::ptr_eq(a, b) && std::ptr::eq(a.rgba(), b.rgba());
        let samples =
            near(a.sample(UV), [1., 0., 0., 1.]) && near(b.sample(UV), [0.7, 0., 0.3, 1.]);
        let warnings = actual
            .warnings
            .iter()
            .filter(|w| w.contains("non-default sampler filter"))
            .count();
        println!(
            "R49_STUDIO/filter {encoding:?} desired_diff={d} old_equal={old_equal} policies={policies} split={split} exact_samples={samples} warnings={warnings}"
        );
        ok &= d == 0 && !old_equal && policies && split && samples && warnings == 0;
    }
    assert!(
        ok,
        "R49 desired Studio local file retains explicit nearest and level-zero linear sampler metadata"
    );
}

#[test]
fn r49_studio_prior_duplicate_key_compatibility_and_dispatch() {
    let mut wire = Vec::new();
    floats(&mut wire, POS.into_iter().flatten());
    floats(&mut wire, [0., 0.5, 0.5, 1.]);
    floats(
        &mut wire,
        [[0., 0., 0.], [0.1, 0., 0.], [0.2, 0., 0.], [0.3, 0., 0.]]
            .into_iter()
            .flatten(),
    );
    let body = r#""bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":16},{"buffer":0,"byteOffset":52,"byteLength":48}],
"accessors":[{"bufferView":0,"componentType":5126,"type":"VEC3","count":3,"min":[-0.21,-0.25,0.25],"max":[0.21,0.25,0.25]},{"bufferView":1,"componentType":5126,"type":"SCALAR","count":4,"min":[0],"max":[1]},{"bufferView":2,"componentType":5126,"type":"VEC3","count":4}],
"meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}],"nodes":[{"name":"mover","mesh":0}],"scenes":[{"nodes":[0]}],
"animations":[{"name":"duplicate","samplers":[{"input":1,"output":2,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}]"#;
    let glb = document(body, &wire, Encoding::Glb);
    assert!(matches!(
        tria_assets::load_glb(&glb),
        Err(tria_assets::AssetError::Invalid("animation key times"))
    ));
    let mut ex = Exhibit::load(&glb).unwrap();
    assert!(
        ex.warnings
            .iter()
            .any(|w| w.contains("collapsed 1 duplicate"))
    );
    assert!(ex.clips_json().contains("duplicate"));
    ex.frame_sized(64, 48, 0.5, 0., 0., 1., 0.).unwrap();
    let p = ex
        .stage()
        .scene
        .world_matrix(node(ex.stage(), "mover"))
        .unwrap()
        .transform_point(Vec3::ZERO)
        .unwrap();
    assert_eq!(p, Vec3::new(0.2, 0., 0.));

    let mut obj = Exhibit::load(b"v -1 -1 0\nv 1 -1 0\nv 0 1 0\nf 1 2 3\n").unwrap();
    let (frame, cam) = obj.frame_sized(64, 48, 0., 0., 0., 0.8, 0.).unwrap();
    assert!(frame.pick(cam.ray_from_ndc(0., 0.).unwrap()).is_some());
    let ply=b"ply\nformat ascii 1.0\nelement vertex 2\nproperty float x\nproperty float y\nproperty float z\nproperty float f_dc_0\nproperty float f_dc_1\nproperty float f_dc_2\nproperty float opacity\nproperty float scale_0\nproperty float scale_1\nproperty float scale_2\nproperty float rot_0\nproperty float rot_1\nproperty float rot_2\nproperty float rot_3\nend_header\n-0.2 0 0 0.4 0.2 0.1 2 -1 -1 -1 1 0 0 0\n0.2 0 0 0.1 0.4 0.2 2 -1 -1 -1 1 0 0 0\n";
    let cloud = Exhibit::load(ply).unwrap();
    assert_eq!(cloud.telemetry().splat_count, 2);
    assert!(Exhibit::load(b"glTF").is_err());
    println!(
        "R49_STUDIO/positive duplicate_last=0.2 strict_rejected=true OBJ_pick=true PLY_count=2 malformed_GLTF=true"
    );
}
#[test]
fn r49_studio_prior_viewer_limits_before_rendering() {
    for (instances, triangles) in [(8193_usize, 1_usize), (8192, 150)] {
        let mut wire = Vec::new();
        floats(&mut wire, POS.into_iter().flatten());
        for _ in 0..triangles {
            wire.extend([0, 1, 2]);
        }
        let idx = triangles * 3;
        let body = format!(
            r#""extensionsUsed":["EXT_mesh_gpu_instancing"],"extensionsRequired":["EXT_mesh_gpu_instancing"],
"bufferViews":[{{"buffer":0,"byteLength":36}},{{"buffer":0,"byteOffset":36,"byteLength":{idx}}}],
"accessors":[{{"bufferView":0,"componentType":5126,"type":"VEC3","count":3,"min":[-0.21,-0.25,0.25],"max":[0.21,0.25,0.25]}},{{"bufferView":1,"componentType":5121,"type":"SCALAR","count":{idx}}},{{"componentType":5126,"type":"VEC3","count":{instances}}}],
"meshes":[{{"primitives":[{{"attributes":{{"POSITION":0}},"indices":1}}]}}],"nodes":[{{"mesh":0,"extensions":{{"EXT_mesh_gpu_instancing":{{"attributes":{{"TRANSLATION":2}}}}}}}}],"scenes":[{{"nodes":[0]}}]"#
        );
        let file = document(&body, &wire, Encoding::Glb);
        let err = Exhibit::load(&file)
            .err()
            .expect("viewer limit")
            .to_string();
        assert_eq!(
            err,
            "Viewer limit of 1.2M triangles or 8192 primitives exceeded"
        );
        println!(
            "R49_STUDIO/positive viewer_limit instances={instances} triangles_each={triangles} bytes={}",
            file.len()
        );
    }
}
