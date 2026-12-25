//! R45 test-first compatibility boundary. Self-authored core glTF packed MR
//! data and independent same-backend references. No external model or runtime
//! comparison with another renderer.
#![cfg(feature = "assets")]

use std::sync::Arc;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, GltfTextureFilter, Limits},
    export::GlbExport,
    prelude::*,
};

const SIZE: [u32; 2] = [81, 63];
const POS: [[f32; 3]; 8] = [
    [-0.875, -0.625, 0.25],
    [-0.125, -0.625, 0.25],
    [-0.125, 0.625, 0.25],
    [-0.875, 0.625, 0.25],
    [0.125, -0.625, 0.25],
    [0.875, -0.625, 0.25],
    [0.875, 0.625, 0.25],
    [0.125, 0.625, 0.25],
];
const INDICES: [u16; 12] = [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7];
const BASE: [u8; 8] = [230, 80, 70, 255, 70, 180, 230, 255];
// Red is available to AO; green/blue are independent linear MR data.
const ORM: [u8; 8] = [64, 64, 0, 255, 192, 204, 255, 255];
const NORMAL: [u8; 8] = [128, 128, 255, 255, 128, 128, 255, 255];
const FACTOR: [f32; 4] = [0.8, 0.9, 1.0, 1.0];
const METAL: f32 = 0.75;
const ROUGH: f32 = 0.8;
const URIS: [&str; 4] = ["geometry.bin", "base.png", "orm.png", "normal.png"];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Layout {
    Opposite,
    Same,
    Equal,
    Missing,
    Third,
}

#[derive(Clone, Copy)]
struct Fixture {
    primary: usize,
    layout: Layout,
    transformed: bool,
    ao: Option<bool>, // use complementary coordinates if true
    normal: bool,
    line: bool,
    peer: bool,
}

impl Fixture {
    fn alternate(primary: usize) -> Self {
        Self {
            primary,
            layout: Layout::Opposite,
            transformed: false,
            ao: None,
            normal: false,
            line: false,
            peer: false,
        }
    }

    fn uv(self) -> [[[f32; 2]; 8]; 2] {
        let primary = std::array::from_fn(|i| if i < 4 { [0.25; 2] } else { [0.75; 2] });
        let other = if self.layout == Layout::Equal {
            primary
        } else {
            std::array::from_fn(|i| if i < 4 { [0.75; 2] } else { [0.25; 2] })
        };
        if self.primary == 0 {
            [primary, other]
        } else {
            [other, primary]
        }
    }

    fn secondary(self) -> usize {
        match self.layout {
            Layout::Same => self.primary,
            Layout::Third => 2,
            _ => 1 - self.primary,
        }
    }

    fn geometry(self) -> Vec<u8> {
        let mut wire = Vec::new();
        wire.extend(POS.into_iter().flatten().flat_map(f32::to_le_bytes));
        wire.extend(
            [[0_f32, 0., 1.]; 8]
                .into_iter()
                .flatten()
                .flat_map(f32::to_le_bytes),
        );
        for uv in self.uv() {
            wire.extend(uv.into_iter().flatten().flat_map(f32::to_le_bytes));
        }
        wire.extend(INDICES.into_iter().flat_map(u16::to_le_bytes));
        // A real authored tangent stream remains present for the unsupported
        // alternate-normal control, rather than relying on missing tangents.
        wire.extend(
            [[1_f32, 0., 0., 1.]; 8]
                .into_iter()
                .flatten()
                .flat_map(f32::to_le_bytes),
        );
        assert_eq!(wire.len(), 472);
        wire
    }

    fn images(self) -> [Vec<u8>; 3] {
        [BASE, ORM, NORMAL].map(|p| tria::render::encode_png(2, 1, &p).unwrap())
    }

    fn material(self) -> String {
        let mr = if self.transformed {
            // The ordinary fallback names the primary set; the extension
            // explicitly overrides it. T*R*S is discriminating at both quads.
            format!(
                r#"{{"index":1,"texCoord":{},"extensions":{{"KHR_texture_transform":{{"texCoord":{},"offset":[1,0],"scale":[0.5,1],"rotation":{:?}}}}}}}"#,
                self.primary,
                self.secondary(),
                std::f32::consts::FRAC_PI_2
            )
        } else {
            format!(r#"{{"index":1,"texCoord":{}}}"#, self.secondary())
        };
        let mut text = format!(
            r#"{{"name":"PackedMR","pbrMetallicRoughness":{{"baseColorFactor":{FACTOR:?},"baseColorTexture":{{"index":0,"texCoord":{}}},"metallicFactor":{METAL},"roughnessFactor":{ROUGH},"metallicRoughnessTexture":{mr}}}"#,
            self.primary
        );
        if let Some(alternate) = self.ao {
            let set = if alternate {
                1 - self.primary
            } else {
                self.primary
            };
            text.push_str(&format!(
                r#","occlusionTexture":{{"index":1,"texCoord":{set},"strength":0.5}}"#
            ));
        }
        if self.normal {
            text.push_str(&format!(
                r#","normalTexture":{{"index":2,"texCoord":{}}}"#,
                1 - self.primary
            ));
        }
        text.push('}');
        text
    }

    fn document(self, buffer: &str, image_views: &str, images: &str) -> String {
        let attrs = match self.layout {
            Layout::Missing => r#"{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TANGENT":5}"#,
            Layout::Third => {
                r#"{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TEXCOORD_1":3,"TEXCOORD_2":3,"TANGENT":5}"#
            }
            _ => r#"{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TEXCOORD_1":3,"TANGENT":5}"#,
        };
        let ext = if self.transformed {
            r#","extensionsUsed":["KHR_texture_transform"]"#
        } else {
            ""
        };
        let peer = if self.peer {
            r#",{"mesh":0,"name":"Peer","translation":[100,0,0]}"#
        } else {
            ""
        };
        let roots = if self.peer { "0,1" } else { "0" };
        let mode = if self.line { 1 } else { 4 };
        let material = self.material();
        format!(
            r#"{{"asset":{{"version":"2.0"}}{ext},"buffers":[{buffer}],
          "bufferViews":[{{"buffer":0,"byteLength":96}},{{"buffer":0,"byteOffset":96,"byteLength":96}},
            {{"buffer":0,"byteOffset":192,"byteLength":64}},{{"buffer":0,"byteOffset":256,"byteLength":64}},
            {{"buffer":0,"byteOffset":320,"byteLength":24}},{{"buffer":0,"byteOffset":344,"byteLength":128}}{image_views}],
          "accessors":[{{"bufferView":0,"componentType":5126,"count":8,"type":"VEC3","min":[-0.875,-0.625,0.25],"max":[0.875,0.625,0.25]}},
            {{"bufferView":1,"componentType":5126,"count":8,"type":"VEC3"}},
            {{"bufferView":2,"componentType":5126,"count":8,"type":"VEC2"}},
            {{"bufferView":3,"componentType":5126,"count":8,"type":"VEC2"}},
            {{"bufferView":4,"componentType":5123,"count":12,"type":"SCALAR"}},
            {{"bufferView":5,"componentType":5126,"count":8,"type":"VEC4"}}],
          "images":{images},"samplers":[{{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33071}}],
          "textures":[{{"source":0,"sampler":0}},{{"source":1,"sampler":0}},{{"source":2,"sampler":0}}],
          "materials":[{material}],"meshes":[{{"primitives":[{{"attributes":{attrs},"indices":4,"material":0,"mode":{mode}}}]}}],
          "nodes":[{{"mesh":0,"name":"TwoQuads"}}{peer}],"scenes":[{{"nodes":[{roots}]}}],"scene":0}}"#
        )
    }

    fn json(self) -> String {
        self.document(
            r#"{"uri":"geometry.bin","byteLength":472}"#,
            "",
            r#"[{"uri":"base.png"},{"uri":"orm.png"},{"uri":"normal.png"}]"#,
        )
    }

    fn resources(self) -> [Vec<u8>; 4] {
        let [a, b, c] = self.images();
        [self.geometry(), a, b, c]
    }

    fn source(self) -> Asset {
        let doc = self.json();
        let resources = self.resources();
        let mut calls = Vec::new();
        let parsed =
            assets::load_gltf_with_sampler_filters(doc.as_bytes(), Limits::default(), |uri| {
                calls.push(uri.to_owned());
                URIS.iter()
                    .position(|u| *u == uri)
                    .map(|i| resources[i].as_slice().into())
            })
            .unwrap();
        assert_eq!(calls, URIS);
        assert_eq!(parsed.texture_filters(), &[GltfTextureFilter::Nearest; 3]);
        parsed.asset().clone()
    }

    fn import(self, budget: usize) -> Result<Imported, ImportError> {
        let doc = self.json();
        let resources = self.resources();
        let mut calls = Vec::new();
        let result = Imported::gltf_with_limits(&doc, Limits::default(), budget, |uri| {
            calls.push(uri.to_owned());
            URIS.iter()
                .position(|u| *u == uri)
                .map(|i| resources[i].clone())
        });
        assert_eq!(calls, URIS);
        result
    }

    fn glb(self) -> Vec<u8> {
        let mut bin = self.geometry();
        let mut views = String::new();
        for png in self.images() {
            bin.resize(bin.len().next_multiple_of(4), 0);
            views.push_str(&format!(
                r#",{{"buffer":0,"byteOffset":{},"byteLength":{}}}"#,
                bin.len(),
                png.len()
            ));
            bin.extend(png);
        }
        bin.resize(bin.len().next_multiple_of(4), 0);
        let mut json = self.document(&format!(r#"{{"byteLength":{}}}"#,bin.len()), &views,
            r#"[{"bufferView":6,"mimeType":"image/png"},{"bufferView":7,"mimeType":"image/png"},{"bufferView":8,"mimeType":"image/png"}]"#).into_bytes();
        json.resize(json.len().next_multiple_of(4), b' ');
        let mut bytes = b"glTF".to_vec();
        bytes.extend(2_u32.to_le_bytes());
        bytes.extend(((28 + json.len() + bin.len()) as u32).to_le_bytes());
        bytes.extend((json.len() as u32).to_le_bytes());
        bytes.extend(b"JSON");
        bytes.extend(json);
        bytes.extend((bin.len() as u32).to_le_bytes());
        bytes.extend(b"BIN\0");
        bytes.extend(bin);
        bytes
    }
}

fn source_material(asset: &Asset) -> &assets::Material {
    &asset.materials[asset.meshes[0].primitives[0].material.unwrap()]
}

fn material(model: &Imported) -> &Material {
    let b = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    model.stage.materials.get(b.material).unwrap()
}

fn geometry(model: &Imported) -> &MeshData {
    let b = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    model.stage.meshes.get(b.mesh).unwrap()
}

fn warning(primary: usize, other: usize, slot: &str) -> String {
    format!(
        "material 0 (\"PackedMR\"), variant first used on mesh 0 primitive 0: the {slot} texture is ignored; its UV set {other} cannot be read as set {primary}"
    )
}

fn assert_geometry(f: Fixture, mesh: &MeshData) {
    assert_eq!(mesh.indices(), &INDICES.map(u32::from));
    assert_eq!(mesh.triangle_count(), 4);
    let uv = f.uv();
    for (i, v) in mesh.vertices().iter().enumerate() {
        assert_eq!(v.position.to_array(), POS[i]);
        assert_eq!(v.normal, Vec3::Z);
        assert_eq!(v.uv, uv[f.primary][i]);
    }
    assert_eq!(mesh.uv1(), Some(uv[1].as_slice()));
    assert_eq!(
        mesh.source_uv0(),
        (f.primary == 1).then_some(uv[0].as_slice())
    );
    assert_eq!(mesh.tangents(), Some([[1_f32, 0., 0., 1.]; 8].as_slice()));
}

fn render(stage: &Stage, vp: Mat4) -> SoftwareFramebuffer {
    let mut frame = stage.extract(vp, Vec3::Z * 2., false).unwrap();
    frame.clear = [0.; 4];
    frame.ambient = [0.18; 3];
    frame.sun.direction = Vec3::new(0.2, 0.15, 1.).try_normalize().unwrap();
    frame.sun.color = [0.8; 3];
    frame.lights.sun = Some(frame.sun);
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(&frame, 1).unwrap();
    image
}

fn differences(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth(), "geometry coverage must be identical");
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}
fn coverage(image: &SoftwareFramebuffer) -> usize {
    image.depth().iter().filter(|d| **d < 1.).count()
}
fn centers(image: &SoftwareFramebuffer) -> [[u8; 4]; 2] {
    let row = (SIZE[1] / 2 * SIZE[0]) as usize;
    [row + 20, row + 60].map(|i| {
        assert!(image.depth()[i] < 1.);
        assert_eq!(image.pixels()[i][3], 255);
        image.pixels()[i]
    })
}

fn texture(data: &[u8], space: ColorSpace, alternate: bool) -> Arc<Texture> {
    Arc::new(
        Texture::new((data.len() / 4) as u32, 1, data.to_vec())
            .unwrap()
            .with_color_space(space)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
            .with_secondary_uv(alternate),
    )
}

fn mesh(uv: &[[f32; 2]], start: usize, end: usize) -> MeshData {
    let vertices = (start..end)
        .map(|i| Vertex {
            position: Vec3::from_array(POS[i]),
            normal: Vec3::Z,
            uv: uv[i],
        })
        .collect();
    let indices = if end - start == 8 {
        INDICES.map(u32::from).to_vec()
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    let mut mesh =
        MeshData::from_vertices_with_topology(vertices, indices, Topology::TriangleList).unwrap();
    mesh.set_tangents(Some(vec![[1., 0., 0., 1.]; end - start]))
        .unwrap();
    mesh
}

fn attach(stage: &mut Stage, mesh: MeshData, material: Material) {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let id = stage.scene.add_root(Node::new("Reference quad")).unwrap();
    stage.attach(id, mesh, material).unwrap();
}

fn texel(column: usize) -> &'static [u8] {
    &ORM[4 * column..4 * column + 4]
}

// Independent analytic selection. No renderer UV transform or alternate
// selector is used by the reference; the 2x1 sample is well away from edges.
fn column(uv: [f32; 2], transformed: bool) -> usize {
    let [u, v] = uv.map(f64::from);
    let x = if transformed {
        let (s, c) = std::f64::consts::FRAC_PI_2.sin_cos();
        1. + 0.5 * u * c - v * s
    } else {
        u
    };
    assert!((x - 0.5).abs() > 0.2);
    usize::from(x > 0.5)
}

// The old importer drops a distinct MR texture and resets metallic to zero;
// the reference independently chooses the correct G/B from each selected
// coordinate set and uses a one-texel ordinary linear MR map (no flag).
fn baked(f: Fixture, keep_mr: bool) -> Stage {
    let mut stage = Stage::default();
    let uv = f.uv();
    let base = texture(&BASE, ColorSpace::Srgb, false);
    for start in [0, 4] {
        let mr = if keep_mr {
            Some(texture(
                texel(column(uv[f.secondary()][start], f.transformed)),
                ColorSpace::Linear,
                false,
            ))
        } else {
            None
        };
        let ao = f.ao.map(|alt| {
            let set = if alt { 1 - f.primary } else { f.primary };
            texture(
                texel(column(uv[set][start], false)),
                ColorSpace::Linear,
                false,
            )
        });
        let mat = Material {
            base_color: FACTOR,
            texture: Some(base.clone()),
            metallic: if keep_mr { METAL } else { 0. },
            roughness: ROUGH,
            metallic_roughness_texture: mr,
            occlusion_texture: ao,
            occlusion_strength: 0.5,
            ..Material::default()
        };
        attach(&mut stage, mesh(&uv[f.primary], start, start + 4), mat);
    }
    stage
}

#[test]
fn r45_mr_source_json_and_glb_keep_authored_factors_and_override() {
    for primary in [0, 1] {
        for transformed in [false, true] {
            let f = Fixture {
                transformed,
                ..Fixture::alternate(primary)
            };
            let glb = f.glb();
            let parsed = assets::load_gltf_with_sampler_filters(&glb, Limits::default(), |uri| {
                panic!("standalone GLB unexpectedly resolved {uri}")
            })
            .unwrap();
            assert_eq!(parsed.texture_filters(), &[GltfTextureFilter::Nearest; 3]);
            let sources = [f.source(), parsed.asset().clone()];
            for asset in sources {
                assert!(asset.warnings.is_empty());
                let p = &asset.meshes[0].primitives[0];
                assert_geometry(f, &p.mesh);
                assert_eq!(p.uv_sets.get(&0).unwrap(), &f.uv()[0]);
                assert_eq!(p.uv_sets.get(&1).unwrap(), &f.uv()[1]);
                let m = source_material(&asset);
                assert_eq!(m.base_color, FACTOR);
                assert_eq!([m.metallic, m.roughness], [METAL, ROUGH]);
                assert_eq!(m.base_color_texture, Some(0));
                assert_eq!(m.metallic_roughness_texture, Some(1));
                assert_eq!(m.uv.base_color.set, primary);
                assert_eq!(m.uv.metallic_roughness.set, 1 - primary);
                if transformed {
                    assert_eq!(m.uv.metallic_roughness.offset, [1., 0.]);
                    assert_eq!(m.uv.metallic_roughness.scale, [0.5, 1.]);
                    assert_eq!(
                        m.uv.metallic_roughness.rotation,
                        std::f32::consts::FRAC_PI_2
                    );
                }
                let px = asset.decode_texture(1).unwrap();
                assert_eq!([px.width, px.height], [2, 1]);
                assert_eq!(px.pixels, ORM);
            }
        }
    }
}

// Oracle independent of texture sampling: pre-multiply the authored scalar
// material factors by the selected normalized G/B data bytes. Red and alpha
// have no effect on metallic-roughness itself.
fn baked_factors(f: Fixture) -> Stage {
    assert!(f.ao.is_none());
    let mut stage = Stage::default();
    let uv = f.uv();
    let base = texture(&BASE, ColorSpace::Srgb, false);
    for start in [0, 4] {
        let bytes = texel(column(uv[f.secondary()][start], f.transformed));
        let mat = Material {
            base_color: FACTOR,
            texture: Some(base.clone()),
            metallic: METAL * (f32::from(bytes[2]) / 255.),
            roughness: ROUGH * (f32::from(bytes[1]) / 255.),
            ..Material::default()
        };
        attach(&mut stage, mesh(&uv[f.primary], start, start + 4), mat);
    }
    stage
}

#[test]
fn r45_mr_baked_reference_has_discriminating_pixels() {
    for primary in [0, 1] {
        for transformed in [false, true] {
            let f = Fixture {
                transformed,
                ..Fixture::alternate(primary)
            };
            let want = render(&baked(f, true), Mat4::IDENTITY);
            let old = render(&baked(f, false), Mat4::IDENTITY);
            let factors = render(&baked_factors(f), Mat4::IDENTITY);
            let factor_diff = differences(&want, &factors);
            assert_eq!(factor_diff, 0, "packed linear G/B factor-only oracle");
            let effect = differences(&want, &old);
            println!(
                "R45_MR/reference primary={primary} transformed={transformed} effect={effect} factor_diff={factor_diff} coverage={} centers={:?}",
                coverage(&want),
                centers(&want)
            );
            assert!(coverage(&want) > 500 && effect > 100);
        }
    }
}

#[test]
fn r45_mr_primary_and_equal_array_aliases_remain_ordinary() {
    for primary in [0, 1] {
        for layout in [Layout::Same, Layout::Equal] {
            let f = Fixture {
                layout,
                ..Fixture::alternate(primary)
            };
            let model = f.import(16).unwrap();
            let m = material(&model);
            assert!(model.warnings.is_empty());
            assert_eq!(m.metallic, METAL);
            assert!(
                !m.metallic_roughness_texture
                    .as_ref()
                    .unwrap()
                    .uses_secondary_uv()
            );
            assert_eq!(model.stage.textures.len(), 2);
            assert!(matches!(
                f.import(15),
                Err(ImportError::Asset(AssetError::Limit(
                    "decoded stage textures"
                )))
            ));
            let actual = render(&model.stage, Mat4::IDENTITY);
            let want = render(&baked(f, true), Mat4::IDENTITY);
            assert_eq!(differences(&actual, &want), 0);
        }
    }
}

#[test]
fn r45_mr_unsupported_uv_and_mismatched_stream_remain_dropped() {
    for f in [
        Fixture {
            layout: Layout::Missing,
            ..Fixture::alternate(0)
        },
        Fixture {
            layout: Layout::Third,
            ..Fixture::alternate(0)
        },
        Fixture {
            line: true,
            ..Fixture::alternate(0)
        },
    ] {
        let model = f.import(16).unwrap();
        let m = material(&model);
        assert!(m.metallic_roughness_texture.is_none());
        assert_eq!(m.metallic, 0.);
        assert_eq!(
            model.warnings,
            [warning(0, f.secondary(), "metallic-roughness")]
        );
    }
    let f = Fixture::alternate(0);
    let mut asset = f.source();
    asset.meshes[0].primitives[0].uv_sets.get_mut(&1).unwrap()[0] = [0.375, 0.375];
    let model = Imported::from_asset(&asset).unwrap();
    assert!(material(&model).metallic_roughness_texture.is_none());
    assert_eq!(material(&model).metallic, 0.);
    assert_eq!(model.warnings, [warning(0, 1, "metallic-roughness")]);
}

#[test]
fn r45_mr_continues_with_admitted_alternate_normal_and_authored_tangents() {
    for primary in [0, 1] {
        let f = Fixture {
            normal: true,
            layout: Layout::Same,
            ..Fixture::alternate(primary)
        };
        let asset = f.source();
        assert_eq!(source_material(&asset).normal_texture, Some(2));
        assert_geometry(f, &asset.meshes[0].primitives[0].mesh);
        // R45's old-unsupported normal observation is preserved in its
        // original evidence. R46 adds that view without changing MR or tangent
        // streams; its own independent witnesses cover actual normal shading.
        let model = f.import(24).unwrap();
        assert_geometry(f, geometry(&model));
        let m = material(&model);
        let normal = m.normal_texture.as_ref().unwrap();
        assert!(normal.uses_secondary_uv());
        assert_eq!(normal.rgba(), NORMAL);
        assert_eq!(normal.color_space(), ColorSpace::Linear);
        assert!(m.metallic_roughness_texture.is_some());
        assert!(model.warnings.is_empty());
    }
}

fn desired(f: Fixture) -> bool {
    let model = f.import(16).unwrap();
    assert_geometry(f, geometry(&model));
    let m = material(&model);
    let actual = render(&model.stage, Mat4::IDENTITY);
    let want = render(&baked(f, true), Mat4::IDENTITY);
    let old = render(&baked(f, false), Mat4::IDENTITY);
    let desired_diff = differences(&actual, &want);
    let old_equal = differences(&actual, &old) == 0;
    let reference_effect = differences(&want, &old);
    assert!(coverage(&actual) > 500 && reference_effect > 100);
    let retained = m.metallic_roughness_texture.as_ref().is_some_and(|t| {
        t.uses_secondary_uv()
            && t.color_space() == ColorSpace::Linear
            && t.filter() == TextureFilter::Nearest
            && t.rgba() == ORM
    });
    let old_warning = model.warnings == [warning(f.primary, 1 - f.primary, "metallic-roughness")];
    println!(
        "R45_MR/retain primary={} transformed={} retained={retained} old_warning={old_warning} old_equal={old_equal} desired_diff={desired_diff} reference_effect={reference_effect} coverage={} metal={:?} views={}",
        f.primary,
        f.transformed,
        coverage(&actual),
        m.metallic,
        model.stage.textures.len()
    );
    retained
        && desired_diff == 0
        && !old_equal
        && model.warnings.is_empty()
        && m.metallic == METAL
        && m.roughness == ROUGH
        && model.stage.textures.len() == 2
}

#[test]
fn r45_mr_desired_alternate_base0_matches_baked_cpu() {
    assert!(
        desired(Fixture::alternate(0)),
        "R45 desired complementary MR base0"
    );
}
#[test]
fn r45_mr_desired_alternate_base1_matches_baked_cpu() {
    assert!(
        desired(Fixture::alternate(1)),
        "R45 desired complementary MR base1"
    );
}
#[test]
fn r45_mr_desired_transform_override_matches_baked_cpu() {
    let both = [0, 1].map(|primary| {
        desired(Fixture {
            transformed: true,
            ..Fixture::alternate(primary)
        })
    });
    assert_eq!(
        both, [true; 2],
        "R45 desired complementary MR transform override"
    );
}

#[test]
fn r45_mr_desired_orm_alias_and_split_selector_budgets() {
    let shared = Fixture {
        ao: Some(true),
        peer: true,
        ..Fixture::alternate(0)
    };
    let same = shared.import(16).unwrap();
    let m = material(&same);
    let same_share = m
        .metallic_roughness_texture
        .as_ref()
        .zip(m.occlusion_texture.as_ref())
        .is_some_and(|(a, b)| Arc::ptr_eq(a, b) && a.uses_secondary_uv());
    let a = same.stage.node_bindings(same.nodes[0].unwrap())[0];
    let b = same.stage.node_bindings(same.nodes[1].unwrap())[0];
    assert_eq!((a.mesh, a.material), (b.mesh, b.material));
    assert_eq!(same.stage.textures.len(), 2);
    assert!(matches!(
        shared.import(15),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    let split = Fixture {
        ao: Some(false),
        ..Fixture::alternate(0)
    };
    let distinct = split.import(24).unwrap();
    let m = material(&distinct);
    let split_share_bytes = m
        .metallic_roughness_texture
        .as_ref()
        .zip(m.occlusion_texture.as_ref())
        .is_some_and(|(a, b)| {
            !Arc::ptr_eq(a, b)
                && a.rgba().as_ptr() == b.rgba().as_ptr()
                && a.uses_secondary_uv()
                && !b.uses_secondary_uv()
        });
    let tight_admitted = split.import(23).is_ok();
    println!(
        "R45_MR/budget same_share={same_share} split_share_bytes={split_share_bytes} tight_admitted={tight_admitted} same_views={} split_views={} old_warning={}",
        same.stage.textures.len(),
        distinct.stage.textures.len(),
        distinct.warnings == [warning(0, 1, "metallic-roughness")]
    );
    assert!(
        same_share
            && split_share_bytes
            && !tight_admitted
            && distinct.stage.textures.len() == 3
            && same.warnings.is_empty()
            && distinct.warnings.is_empty(),
        "R45 desired complementary MR packed ORM budgets"
    );
    assert_eq!(
        differences(
            &render(&distinct.stage, Mat4::IDENTITY),
            &render(&baked(split, true), Mat4::IDENTITY)
        ),
        0
    );
}

#[test]
fn r45_mr_desired_glb_roundtrip_preserves_effective_slot_and_pixels() {
    let mut retained = [false; 2];
    for primary in [0, 1] {
        let f = Fixture {
            transformed: true,
            ..Fixture::alternate(primary)
        };
        let model = f.import(16).unwrap();
        assert_geometry(f, geometry(&model));
        let glb = GlbExport::new(&model.stage).to_bytes().unwrap();
        let asset = assets::load_glb(&glb).unwrap();
        let m = source_material(&asset);
        let p = &asset.meshes[0].primitives[0];
        assert_geometry(f, &p.mesh);
        assert_eq!(p.uv_sets.get(&0).unwrap(), &f.uv()[0]);
        assert_eq!(p.uv_sets.get(&1).unwrap(), &f.uv()[1]);
        assert_eq!(m.uv.base_color.set, primary);
        let reimport = Imported::glb(&glb).unwrap();
        let original = render(&model.stage, Mat4::IDENTITY);
        let actual = render(&reimport.stage, Mat4::IDENTITY);
        let want = render(&baked(f, true), Mat4::IDENTITY);
        assert_eq!(differences(&original, &actual), 0);
        let desired_diff = differences(&actual, &want);
        let encoded = m.metallic_roughness_texture;
        let exact_map = encoded.is_some_and(|idx| asset.decode_texture(idx).unwrap().pixels == ORM);
        let exact_transform = m.uv.metallic_roughness.set == 1 - primary
            && m.uv.metallic_roughness.offset == [1., 0.]
            && m.uv.metallic_roughness.scale == [0.5, 1.]
            && m.uv.metallic_roughness.rotation == std::f32::consts::FRAC_PI_2;
        println!(
            "R45_MR/roundtrip primary={primary} exported={} exact_map={exact_map} exact_transform={exact_transform} desired_diff={desired_diff} metal={:?} coverage={}",
            encoded.is_some(),
            m.metallic,
            coverage(&actual)
        );
        retained[primary] = exact_map
            && exact_transform
            && desired_diff == 0
            && m.metallic == METAL
            && m.roughness == ROUGH;
    }
    assert_eq!(
        retained, [true; 2],
        "R45 desired complementary MR GLB roundtrip"
    );
}

fn direct_stage(topology: Topology, alternate: bool, complementary: bool) -> Stage {
    let vertices = [
        Vertex {
            position: Vec3::new(-0.5, -0.5, 0.25),
            normal: Vec3::Z,
            uv: [0.25, 0.5],
        },
        Vertex {
            position: Vec3::new(0.5, -0.5, 0.25),
            normal: Vec3::Z,
            uv: [0.25, 0.5],
        },
        Vertex {
            position: Vec3::new(0., 0.5, 0.25),
            normal: Vec3::Z,
            uv: [0.25, 0.5],
        },
    ]
    .to_vec();
    let mut mesh = MeshData::from_vertices_with_topology(
        vertices,
        if topology == Topology::TriangleList {
            vec![0, 1, 2]
        } else {
            vec![0, 1]
        },
        topology,
    )
    .unwrap();
    if complementary {
        mesh.set_uv1(Some(vec![[0.75, 0.5]; 3])).unwrap();
    }
    let mut stage = Stage::default();
    attach(
        &mut stage,
        mesh,
        Material {
            metallic: METAL,
            roughness: ROUGH,
            metallic_roughness_texture: Some(texture(&ORM, ColorSpace::Linear, alternate)),
            ..Material::default()
        },
    );
    stage
}

#[test]
fn r45_mr_desired_direct_secondary_requires_triangle_complement() {
    let good = direct_stage(Topology::TriangleList, false, false);
    assert!(good.extract(Mat4::IDENTITY, Vec3::Z * 2., false).is_ok());
    let good = direct_stage(Topology::TriangleList, true, true);
    assert!(good.extract(Mat4::IDENTITY, Vec3::Z * 2., false).is_ok());
    let mut rejected = [false; 2];
    let mut explicit_rejected = [false; 2];
    for (i, (topology, have_uv)) in [(Topology::TriangleList, false), (Topology::LineList, true)]
        .into_iter()
        .enumerate()
    {
        let invalid = direct_stage(topology, true, have_uv);
        let node = invalid.scene.roots()[0];
        let binding = invalid.node_bindings(node)[0];
        let mesh = invalid.meshes.get(binding.mesh).unwrap();
        let material = invalid.materials.get(binding.material).unwrap();
        let explicit = material.validate_secondary_uv(mesh).err();
        explicit_rejected[i] = matches!(explicit,Some(FrameError::InvalidMaterial(issue)) if issue.field=="secondary_uv");
        let error = invalid.extract(Mat4::IDENTITY, Vec3::Z * 2., false).err();
        rejected[i] =
            matches!(error,Some(FrameError::InvalidMaterial(issue)) if issue.field=="secondary_uv");
    }
    println!(
        "R45_MR/direct_validation missing_rejected={} line_rejected={} explicit_missing={} explicit_line={}",
        rejected[0], rejected[1], explicit_rejected[0], explicit_rejected[1]
    );
    assert_eq!(
        (rejected, explicit_rejected),
        ([true; 2], [true; 2]),
        "R45 desired complementary MR direct validation"
    );
}

fn mip_stage(primary: usize, alternate: bool, reference: bool) -> Stage {
    let fixed = [[0.0625, 0.0625]; 8];
    let varying = [
        [0., 0.],
        [64., 0.],
        [64., 64.],
        [0., 64.],
        [0., 0.],
        [64., 0.],
        [64., 64.],
        [0., 64.],
    ];
    let mut geometry = mesh(if reference { &varying } else { &fixed }, 0, 8);
    if !reference {
        if primary == 1 {
            geometry.set_uv1(Some(fixed.to_vec())).unwrap();
            geometry.set_source_uv0(Some(varying.to_vec())).unwrap();
        } else {
            geometry.set_uv1(Some(varying.to_vec())).unwrap();
        }
    }
    let rgba = (0..64)
        .flat_map(|i| {
            if (i % 8 + i / 8) % 2 == 0 {
                [0, 32, 0, 255]
            } else {
                [0, 224, 255, 255]
            }
        })
        .collect();
    let mr = Arc::new(
        Texture::new(8, 8, rgba)
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Linear)
            .with_address_modes(AddressMode::Repeat, AddressMode::Repeat)
            .with_cpu_mip_sampling(true)
            .with_secondary_uv(alternate && !reference),
    );
    assert!(mr.cpu_mip_sampling());
    let mut stage = Stage::default();
    attach(
        &mut stage,
        geometry,
        Material {
            base_color: FACTOR,
            metallic: METAL,
            roughness: ROUGH,
            metallic_roughness_texture: Some(mr),
            ..Material::default()
        },
    );
    stage
}

#[test]
fn r45_mr_desired_clipped_secondary_cpu_mip_gradient() {
    let vp = Mat4::from_cols([
        1., 0., 0., 0.5, 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
    ]);
    let reference = render(&mip_stage(0, false, true), vp);
    let primary = render(&mip_stage(0, false, false), vp);
    let separation = differences(&reference, &primary);
    assert!(separation > 100 && coverage(&reference) > 500);
    let mut exact = [false; 2];
    for primary_set in [0, 1] {
        let target = render(&mip_stage(primary_set, true, false), vp);
        let differing = differences(&target, &reference);
        let old_equal = differences(&target, &primary) == 0;
        println!(
            "R45_MR/mips primary={primary_set} differing={differing} old_equal={old_equal} reference_effect={separation} coverage={}",
            coverage(&target)
        );
        exact[primary_set] = differing == 0 && !old_equal;
    }
    assert_eq!(
        exact, [true; 2],
        "R45 desired complementary MR secondary mip gradient"
    );
}
