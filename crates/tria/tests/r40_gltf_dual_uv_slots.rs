//! Two authored glTF UV sets, with an independently baked CPU reference.
//! The previous single-coordinate rendering policy was documented; this is
//! a test-first compatibility target, not an assertion of a past regression.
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
const BASE: [u8; 8] = [255, 0, 0, 255, 0, 0, 255, 255];
const AO: [u8; 8] = [255, 0, 0, 255, 0, 0, 0, 255];
const EMISSION: [u8; 8] = [0, 255, 0, 255, 255, 255, 0, 255];
const GLOW: [f32; 3] = [0.25; 3];
const URIS: [&str; 4] = ["mesh.bin", "base.png", "ao.png", "emissive.png"];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Layout {
    Opposite,
    SameSet,
    EqualSets,
    Missing,
    Third,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Maps {
    None,
    Ao,
    Emissive,
    Both,
    NormalMr,
    SharedMrAo,
}

impl Maps {
    fn ao(self) -> bool {
        matches!(self, Self::Ao | Self::Both | Self::SharedMrAo)
    }

    fn emissive(self) -> bool {
        matches!(self, Self::Emissive | Self::Both)
    }
}

// The reference and target share these exact authored geometry bytes, not a
// downloaded model. All accessors are FLOAT except the U16 triangle indices.
// Layout: 96 POSITION, 96 NORMAL, 64 UV0, 64 UV1, 24 indices = 344 bytes.
#[derive(Clone)]
struct Fixture {
    primary: usize,
    secondary: usize,
    layout: Layout,
    maps: Maps,
    uv: [[[f32; 2]; 8]; 2],
    rgba: [[u8; 8]; 3],
    instances: bool,
    transforms: bool,
}

const JSON_TEMPLATE: &str = r#"{"asset":{"version":"2.0"}@EXTENSIONS@,
"buffers":[@BUFFER@],
"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":96,"target":34962},
{"buffer":0,"byteOffset":96,"byteLength":96,"target":34962},
{"buffer":0,"byteOffset":192,"byteLength":64,"target":34962},
{"buffer":0,"byteOffset":256,"byteLength":64,"target":34962},
{"buffer":0,"byteOffset":320,"byteLength":24,"target":34963}@IMAGE_VIEWS@],
"accessors":[{"bufferView":0,"componentType":5126,"count":8,"type":"VEC3","min":[-0.875,-0.625,0.25],"max":[0.875,0.625,0.25]},
{"bufferView":1,"componentType":5126,"count":8,"type":"VEC3"},
{"bufferView":2,"componentType":5126,"count":8,"type":"VEC2"},
{"bufferView":3,"componentType":5126,"count":8,"type":"VEC2"},
{"bufferView":4,"componentType":5123,"count":12,"type":"SCALAR"}],
"images":@IMAGES@,
"samplers":[{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33071}],
"textures":[{"source":0,"sampler":0},{"source":1,"sampler":0},{"source":2,"sampler":0}],
"materials":[@MATERIAL@],
"meshes":[{"primitives":[{"attributes":@ATTRIBUTES@,"indices":4,"material":0}]}],
"nodes":[{"mesh":0,"name":"TwoQuads"}@PEER@],
"scenes":[{"nodes":[@ROOTS@]}],"scene":0}"#;

impl Fixture {
    fn new(primary: usize, layout: Layout, maps: Maps) -> Self {
        assert!(primary < 2);
        let first = std::array::from_fn(|i| if i < 4 { [0.25, 0.5] } else { [0.75, 0.5] });
        let other = std::array::from_fn(|i| if i < 4 { [0.75, 0.5] } else { [0.25, 0.5] });
        let mut uv = [first, first];
        if layout != Layout::EqualSets {
            uv[1 - primary] = other;
        }
        let secondary = match layout {
            Layout::SameSet => primary,
            Layout::Third => {
                assert_eq!(primary, 0);
                2
            }
            Layout::Missing => {
                assert_eq!(primary, 0);
                1
            }
            _ => 1 - primary,
        };
        Self {
            primary,
            secondary,
            layout,
            maps,
            uv,
            rgba: [BASE, AO, EMISSION],
            instances: false,
            transforms: false,
        }
    }

    fn geometry(&self) -> Vec<u8> {
        let mut out = Vec::new();
        out.extend(POS.into_iter().flatten().flat_map(f32::to_le_bytes));
        out.extend(
            [[0.0_f32, 0.0, 1.0]; 8]
                .into_iter()
                .flatten()
                .flat_map(f32::to_le_bytes),
        );
        for uv in self.uv {
            out.extend(uv.into_iter().flatten().flat_map(f32::to_le_bytes));
        }
        out.extend(INDICES.into_iter().flat_map(u16::to_le_bytes));
        assert_eq!(out.len(), 344);
        out
    }

    fn images(&self) -> [Vec<u8>; 3] {
        self.rgba
            .map(|rgba| tria::render::encode_png(2, 1, &rgba).unwrap())
    }

    fn material_json(&self) -> String {
        let primary = self.primary;
        let secondary = self.secondary;
        let metallic = if self.maps == Maps::NormalMr {
            "0.5"
        } else {
            "0"
        };
        let mut pbr = format!(
            r#"{{"metallicFactor":{metallic},"roughnessFactor":1,"baseColorTexture":{{"index":0,"texCoord":{primary}}}"#
        );
        if matches!(self.maps, Maps::NormalMr | Maps::SharedMrAo) {
            let coord = if self.maps == Maps::NormalMr {
                secondary
            } else {
                primary
            };
            pbr.push_str(&format!(
                r#","metallicRoughnessTexture":{{"index":1,"texCoord":{coord}}}"#
            ));
        }
        pbr.push('}');
        let mut material = format!(r#"{{"name":"Dual","pbrMetallicRoughness":{pbr}"#);
        if self.maps.ao() {
            let extension = if self.transforms {
                r#","extensions":{"KHR_texture_transform":{"offset":[1,0],"scale":[-1,1]}}"#
            } else {
                ""
            };
            material.push_str(&format!(
                r#","occlusionTexture":{{"index":1,"texCoord":{secondary}{extension}}}"#
            ));
        }
        if self.maps.emissive() {
            let extension = if self.transforms {
                r#","extensions":{"KHR_texture_transform":{"offset":[0.125,0],"scale":[0.75,1]}}"#
            } else {
                ""
            };
            material.push_str(&format!(
                r#","emissiveFactor":[0.25,0.25,0.25],"emissiveTexture":{{"index":2,"texCoord":{secondary}{extension}}}"#
            ));
        }
        if self.maps == Maps::NormalMr {
            material.push_str(&format!(
                r#","normalTexture":{{"index":1,"texCoord":{secondary}}}"#
            ));
        }
        material.push('}');
        material
    }

    fn document(&self, buffer: &str, image_views: &str, images: &str) -> String {
        let attributes = match self.layout {
            Layout::Missing => r#"{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2}"#,
            Layout::Third => {
                r#"{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TEXCOORD_1":3,"TEXCOORD_2":3}"#
            }
            _ => r#"{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TEXCOORD_1":3}"#,
        };
        JSON_TEMPLATE
            .replace(
                "@EXTENSIONS@",
                if self.transforms {
                    r#","extensionsUsed":["KHR_texture_transform"]"#
                } else {
                    ""
                },
            )
            .replace("@BUFFER@", buffer)
            .replace("@IMAGE_VIEWS@", image_views)
            .replace("@IMAGES@", images)
            .replace("@MATERIAL@", &self.material_json())
            .replace("@ATTRIBUTES@", attributes)
            .replace(
                "@PEER@",
                if self.instances {
                    r#",{"mesh":0,"name":"Peer","translation":[100,0,0]}"#
                } else {
                    ""
                },
            )
            .replace("@ROOTS@", if self.instances { "0,1" } else { "0" })
    }

    fn json(&self) -> String {
        self.document(
            r#"{"uri":"mesh.bin","byteLength":344}"#,
            "",
            r#"[{"uri":"base.png"},{"uri":"ao.png"},{"uri":"emissive.png"}]"#,
        )
    }

    fn resources(&self) -> [Vec<u8>; 4] {
        let [base, ao, emission] = self.images();
        [self.geometry(), base, ao, emission]
    }

    fn source(&self) -> Asset {
        let json = self.json();
        let resources = self.resources();
        let mut calls = Vec::new();
        let parsed =
            assets::load_gltf_with_sampler_filters(json.as_bytes(), Limits::default(), |uri| {
                calls.push(uri.to_owned());
                URIS.iter()
                    .position(|&name| name == uri)
                    .map(|i| resources[i].as_slice().into())
            })
            .expect("valid self-authored source asset");
        assert_eq!(calls, URIS);
        assert_eq!(parsed.texture_filters(), &[GltfTextureFilter::Nearest; 3]);
        parsed.asset().clone()
    }

    fn import(&self, budget: usize) -> Result<Imported, ImportError> {
        let json = self.json();
        let resources = self.resources();
        let mut calls = Vec::new();
        let result = Imported::gltf_with_limits(&json, Limits::default(), budget, |uri| {
            calls.push(uri.to_owned());
            URIS.iter()
                .position(|&name| name == uri)
                .map(|i| resources[i].clone())
        });
        assert_eq!(calls, URIS);
        result
    }

    fn glb(&self) -> Vec<u8> {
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
        let mut json = self
            .document(
                &format!(r#"{{"byteLength":{}}}"#, bin.len()),
                &views,
                r#"[{"bufferView":5,"mimeType":"image/png"},{"bufferView":6,"mimeType":"image/png"},{"bufferView":7,"mimeType":"image/png"}]"#,
            )
            .into_bytes();
        json.resize(json.len().next_multiple_of(4), b' ');
        let mut out = b"glTF".to_vec();
        out.extend(2_u32.to_le_bytes());
        out.extend(((28 + json.len() + bin.len()) as u32).to_le_bytes());
        out.extend((json.len() as u32).to_le_bytes());
        out.extend(b"JSON");
        out.extend(json);
        out.extend((bin.len() as u32).to_le_bytes());
        out.extend(b"BIN\0");
        out.extend(bin);
        out
    }

    fn assert_source_geometry(&self, asset: &Asset) {
        assert_eq!(asset.meshes.len(), 1);
        let p = &asset.meshes[0].primitives[0];
        assert_eq!(p.mesh.vertices().len(), 8);
        assert_eq!(p.mesh.triangle_count(), 4);
        assert_eq!(p.mesh.indices(), &INDICES.map(u32::from));
        for (i, vertex) in p.mesh.vertices().iter().enumerate() {
            assert_eq!(vertex.position.to_array(), POS[i]);
            assert_eq!(vertex.normal, Vec3::Z);
            assert_eq!(vertex.uv, self.uv[self.primary][i]);
        }
        assert_eq!(p.uv_sets.get(&0).unwrap().as_slice(), self.uv[0].as_slice());
        assert_eq!(p.uv_sets.get(&1).unwrap().as_slice(), self.uv[1].as_slice());
        assert_eq!(p.mesh.uv1(), Some(self.uv[1].as_slice()));
        assert_eq!(
            p.mesh.source_uv0(),
            (self.primary == 1).then_some(self.uv[0].as_slice())
        );
    }
}

fn source_material(asset: &Asset) -> &assets::Material {
    let part = &asset.meshes[0].primitives[0];
    &asset.materials[part.material.unwrap()]
}

fn binding(model: &Imported) -> (&MeshData, &Material) {
    let node = model.nodes[0].unwrap();
    assert_eq!(model.stage.scene.node(node).unwrap().name(), "TwoQuads");
    let bindings = model.stage.node_bindings(node);
    assert_eq!(bindings.len(), 1);
    let b = bindings[0];
    (
        model.stage.meshes.get(b.mesh).unwrap(),
        model.stage.materials.get(b.material).unwrap(),
    )
}

fn assert_bound_geometry(fixture: &Fixture, model: &Imported) {
    let (mesh, m) = binding(model);
    assert_eq!(mesh.vertices().len(), 8);
    assert_eq!(mesh.indices(), &INDICES.map(u32::from));
    for (i, v) in mesh.vertices().iter().enumerate() {
        assert_eq!(v.position.to_array(), POS[i]);
        assert_eq!(v.normal, Vec3::Z);
        assert_eq!(v.uv, fixture.uv[fixture.primary][i]);
    }
    assert_eq!(mesh.uv1(), Some(fixture.uv[1].as_slice()));
    assert_eq!(
        mesh.source_uv0(),
        (fixture.primary == 1).then_some(fixture.uv[0].as_slice())
    );
    let t = m.texture.as_ref().unwrap();
    assert_eq!(t.rgba(), fixture.rgba[0].as_slice());
    assert_eq!(t.filter(), TextureFilter::Nearest);
    assert_eq!(t.address_modes(), [AddressMode::ClampToEdge; 2]);
    assert_eq!(t.color_space(), ColorSpace::Srgb);
    assert!(!m.transparent() && !m.unlit && m.alpha_cutoff.is_none());
}

fn old_warnings(primary: usize, secondary: usize, slots: &[&str]) -> Vec<String> {
    slots.iter().map(|slot| format!(
        "material 0 (\"Dual\"), variant first used on mesh 0 primitive 0: the {slot} texture is ignored; its UV set {secondary} cannot be read as set {primary}"
    )).collect()
}

fn material_maps(material: &Material) -> [bool; 3] {
    [
        material.texture.is_some(),
        material.occlusion_texture.is_some(),
        material.emissive_texture.is_some(),
    ]
}

fn source_maps(material: &assets::Material) -> [bool; 3] {
    [
        material.base_color_texture.is_some(),
        material.occlusion_texture.is_some(),
        material.emissive_texture.is_some(),
    ]
}

fn configure(stage: &Stage, vp: Mat4) -> Frame {
    let mut frame = stage.extract(vp, Vec3::Z * 2.0, false).unwrap();
    frame.clear = [0.0; 4];
    frame.ambient = [0.25; 3];
    frame.sun.direction = Vec3::Z;
    frame.sun.color = [0.0; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn render(stage: &Stage, vp: Mat4) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(&configure(stage, vp), 1).unwrap();
    image
}

fn sample_indices() -> [usize; 2] {
    let row = (SIZE[1] / 2 * SIZE[0]) as usize;
    [row + 20, row + 60]
}

fn centers(image: &SoftwareFramebuffer) -> [[u8; 4]; 2] {
    sample_indices().map(|i| {
        assert!(image.depth()[i] < 1.0);
        let pixel = image.pixels()[i];
        assert_eq!(pixel[3], 255);
        pixel
    })
}

fn count_pixels(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(x, y)| x != y)
        .count()
}

fn coverage(image: &SoftwareFramebuffer) -> usize {
    image.depth().iter().filter(|&&z| z < 1.0).count()
}

fn texel(rgba: [u8; 8], column: usize) -> Vec<u8> {
    rgba[4 * column..4 * column + 4].to_vec()
}

fn texture(width: u32, rgba: Vec<u8>, space: ColorSpace) -> Arc<Texture> {
    Arc::new(
        Texture::new(width, 1, rgba)
            .unwrap()
            .with_color_space(space)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
    )
}

// Independent reference: split the two disjoint quads with identical primary
// vertices. Bake the analytically selected secondary texel into one 1x1 image
// per approved slot and quad. One-set sampling works before/after the change;
// no test references a future UV-selection API.
fn baked(fixture: &Fixture, keep_maps: bool) -> Stage {
    assert!(fixture.secondary < 2);
    let mut stage = Stage::default();
    let base = texture(2, fixture.rgba[0].to_vec(), ColorSpace::Srgb);
    for quad in 0..2 {
        let start = quad * 4;
        let vertices = (start..start + 4)
            .map(|i| Vertex {
                position: Vec3::from_array(POS[i]),
                normal: Vec3::Z,
                uv: fixture.uv[fixture.primary][i],
            })
            .collect();
        let mesh = MeshData::from_vertices_with_topology(
            vertices,
            vec![0, 1, 2, 0, 2, 3],
            Topology::TriangleList,
        )
        .unwrap();
        let u = fixture.uv[fixture.secondary][start][0];
        let ao_u = if fixture.transforms { 1.0 - u } else { u };
        let emissive_u = if fixture.transforms {
            0.125 + 0.75 * u
        } else {
            u
        };
        let ao_column = usize::from(ao_u > 0.5);
        let emissive_column = usize::from(emissive_u > 0.5);
        let material = Material {
            texture: Some(base.clone()),
            metallic: 0.0,
            roughness: 1.0,
            emissive: if keep_maps && fixture.maps.emissive() {
                GLOW
            } else {
                [0.0; 3]
            },
            occlusion_texture: (keep_maps && fixture.maps.ao())
                .then(|| texture(1, texel(fixture.rgba[1], ao_column), ColorSpace::Linear)),
            emissive_texture: (keep_maps && fixture.maps.emissive())
                .then(|| texture(1, texel(fixture.rgba[2], emissive_column), ColorSpace::Srgb)),
            ..Material::default()
        };
        let mesh = stage.meshes.insert(mesh);
        let material = stage.materials.insert(material);
        let node = stage.scene.add_root(Node::new("BakedQuad")).unwrap();
        stage.attach(node, mesh, material).unwrap();
    }
    stage
}

fn source_slot_coords(material: &assets::Material) -> [i32; 3] {
    [
        material
            .base_color_texture
            .map_or(-1, |_| material.uv.base_color.set as i32),
        material
            .occlusion_texture
            .map_or(-1, |_| material.uv.occlusion.set as i32),
        material
            .emissive_texture
            .map_or(-1, |_| material.uv.emissive.set as i32),
    ]
}

#[test]
fn r40_dual_uv_source_json_and_glb_keep_both_uvs_and_maps() {
    for primary in [0, 1] {
        let fixture = Fixture::new(primary, Layout::Opposite, Maps::Both);
        let json = fixture.source();
        let wire = fixture.glb();
        let parsed = assets::load_gltf_with_sampler_filters(&wire, Limits::default(), |uri| {
            panic!("standalone fixture GLB unexpectedly resolved {uri}")
        })
        .unwrap();
        assert_eq!(parsed.texture_filters(), &[GltfTextureFilter::Nearest; 3]);
        for asset in [&json, parsed.asset()] {
            fixture.assert_source_geometry(asset);
            assert!(asset.warnings.is_empty());
            assert_eq!(asset.textures.len(), 3);
            let material = source_material(asset);
            assert_eq!(material.base_color_texture, Some(0));
            assert_eq!(material.occlusion_texture, Some(1));
            assert_eq!(material.emissive_texture, Some(2));
            assert_eq!(material.emissive, GLOW);
            assert_eq!(
                source_slot_coords(material),
                [primary as i32, (1 - primary) as i32, (1 - primary) as i32]
            );
            for (i, rgba) in fixture.rgba.iter().enumerate() {
                let px = asset.decode_texture(i).unwrap();
                assert_eq!((px.width, px.height), (2, 1));
                assert_eq!(px.pixels.as_slice(), rgba.as_slice());
            }
        }
    }
}

#[test]
fn r40_dual_uv_independent_baked_cpu_reference_has_visible_slot_effects() {
    let mut results = Vec::new();
    for maps in [Maps::None, Maps::Ao, Maps::Emissive, Maps::Both] {
        let fixture = Fixture::new(0, Layout::Opposite, maps);
        let image = render(&baked(&fixture, true), Mat4::IDENTITY);
        assert!(coverage(&image) > 500);
        results.push(centers(&image));
    }
    let [plain, ao, emission, both]: [[[u8; 4]; 2]; 4] = results.try_into().unwrap();
    assert_eq!(plain[0][1..3], [0, 0]);
    assert_eq!(plain[1][0..2], [0, 0]);
    assert!(plain[0][0] > 0 && plain[1][2] > 0);
    assert_eq!(ao[0], [0, 0, 0, 255]);
    assert_eq!(ao[1], plain[1]);
    assert!(emission[0][0] > plain[0][0] && emission[0][1] > 0);
    assert_eq!(emission[1][2], plain[1][2]);
    assert!(emission[1][1] > 0);
    assert!(both[0][0] < emission[0][0] && both[0][1] == emission[0][1]);
    assert_eq!(both[1], emission[1]);
}

#[test]
fn r40_dual_uv_same_set_and_equal_array_controls_remain_correct() {
    for primary in [0, 1] {
        for layout in [Layout::SameSet, Layout::EqualSets] {
            let fixture = Fixture::new(primary, layout, Maps::Both);
            let model = fixture.import(24).unwrap();
            assert_bound_geometry(&fixture, &model);
            assert_eq!(material_maps(binding(&model).1), [true; 3]);
            assert!(model.warnings.is_empty());
            let actual = render(&model.stage, Mat4::IDENTITY);
            let expected = render(&baked(&fixture, true), Mat4::IDENTITY);
            assert_eq!(actual.depth(), expected.depth());
            assert_eq!(actual.pixels(), expected.pixels());
            assert!(coverage(&actual) > 500);
        }
    }
}

#[test]
fn r40_dual_uv_missing_third_set_and_public_asset_mismatch_keep_fallback() {
    for layout in [Layout::Missing, Layout::Third] {
        let fixture = Fixture::new(0, layout, Maps::Both);
        let model = fixture.import(24).unwrap();
        assert_eq!(material_maps(binding(&model).1), [true, false, false]);
        assert_eq!(binding(&model).1.emissive, [0.0; 3]);
        assert_eq!(
            model.warnings,
            old_warnings(0, fixture.secondary, &["occlusion", "emissive"])
        );
    }
    let fixture = Fixture::new(0, Layout::Opposite, Maps::Both);
    let mut asset = fixture.source();
    asset.meshes[0].primitives[0]
        .mesh
        .set_uv1(Some(vec![[0.125, 0.5]; 8]))
        .unwrap();
    // A public Asset can be constructed or edited independently. The renderer
    // must not admit an alternate stream merely because its UV metadata exists.
    let model = Imported::from_asset(&asset).unwrap();
    assert_eq!(material_maps(binding(&model).1), [true, false, false]);
    assert_eq!(
        model.warnings,
        old_warnings(0, 1, &["occlusion", "emissive"])
    );
}

#[test]
fn r40_dual_uv_secondary_normal_stays_unsupported_after_mr_admission() {
    for primary in [0, 1] {
        let fixture = Fixture::new(primary, Layout::Opposite, Maps::NormalMr);
        let source = fixture.source();
        let material = source_material(&source);
        assert_eq!(material.normal_texture, Some(1));
        assert_eq!(material.metallic_roughness_texture, Some(1));
        let model = fixture.import(24).unwrap();
        assert_bound_geometry(&fixture, &model);
        let m = binding(&model).1;
        // R40 originally dropped both maps. R45 admits the packed G/B data
        // on the validated complementary stream; the separately measured
        // R45 native and GPU witnesses retain the old MR-drop baseline.
        // The normal map remains unsupported: its tangent-space basis must
        // not silently change when a data-map selector is enabled.
        assert!(m.normal_texture.is_none());
        let mr = m.metallic_roughness_texture.as_ref().unwrap();
        assert!(mr.uses_secondary_uv());
        assert_eq!(mr.color_space(), ColorSpace::Linear);
        assert_eq!(mr.rgba(), fixture.rgba[1].as_slice());
        assert_eq!(m.metallic, 0.5);
        assert_eq!(
            model.warnings,
            old_warnings(primary, 1 - primary, &["normal"])
        );
    }
}

#[test]
fn r40_dual_uv_same_view_budget_and_shared_instance_control() {
    let mut fixture = Fixture::new(0, Layout::SameSet, Maps::SharedMrAo);
    fixture.instances = true;
    let model = fixture.import(16).unwrap();
    let m = binding(&model).1;
    assert!(Arc::ptr_eq(
        m.metallic_roughness_texture.as_ref().unwrap(),
        m.occlusion_texture.as_ref().unwrap(),
    ));
    assert_eq!(model.stage.textures.len(), 2);
    assert_eq!(model.stage.materials.len(), 1);
    let a = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    let b = model.stage.node_bindings(model.nodes[1].unwrap())[0];
    assert_eq!((a.mesh, a.material), (b.mesh, b.material));
    assert!(model.warnings.is_empty());
    assert!(matches!(
        fixture.import(15),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
}

fn desired_retention(primary: usize) {
    let fixture = Fixture::new(primary, Layout::Opposite, Maps::Both);
    let model = fixture.import(24).unwrap();
    assert_bound_geometry(&fixture, &model);
    let m = binding(&model).1;
    let maps = material_maps(m);
    let old = model.warnings == old_warnings(primary, 1 - primary, &["occlusion", "emissive"]);
    println!(
        "R40_DUAL_UV/retain-base{primary}: maps={maps:?}; emission={:?}; old_warnings={old}; views={}",
        m.emissive,
        model.stage.textures.len(),
    );
    assert_eq!(maps, [true; 3]);
    assert_eq!(m.emissive, GLOW);
    assert!(model.warnings.is_empty());
    assert_eq!(model.stage.textures.len(), 3);
    for (slot, i, space) in [
        (m.occlusion_texture.as_ref().unwrap(), 1, ColorSpace::Linear),
        (m.emissive_texture.as_ref().unwrap(), 2, ColorSpace::Srgb),
    ] {
        assert_eq!(slot.rgba(), fixture.rgba[i].as_slice());
        assert_eq!(slot.filter(), TextureFilter::Nearest);
        assert_eq!(slot.color_space(), space);
        assert_eq!(slot.address_modes(), [AddressMode::ClampToEdge; 2]);
    }
}

#[test]
fn r40_dual_uv_desired_retain_base0_opposite_slots() {
    desired_retention(0);
}

#[test]
fn r40_dual_uv_desired_retain_base1_opposite_slots() {
    desired_retention(1);
}

fn desired_cpu(primary: usize) {
    let mut old_equal = [false; 3];
    let mut baked_equal = [false; 3];
    let mut differing = [0; 3];
    let mut center_diff = [false; 3];
    let mut covered = [0; 3];
    let mut actual_centers = [[[0; 4]; 2]; 3];
    let mut reference_centers = [[[0; 4]; 2]; 3];
    for (i, maps) in [Maps::Ao, Maps::Emissive, Maps::Both]
        .into_iter()
        .enumerate()
    {
        let fixture = Fixture::new(primary, Layout::Opposite, maps);
        let model = fixture.import(24).unwrap();
        assert_bound_geometry(&fixture, &model);
        let frame = configure(&model.stage, Mat4::IDENTITY);
        for x in [-0.5, 0.5] {
            let ray = Ray::new(Vec3::new(x, 0.0, 2.0), -Vec3::Z).unwrap();
            let hit = frame.pick(ray).unwrap();
            assert_eq!(hit.node, model.nodes[0].unwrap());
            let want = if x < 0.0 { [0.25, 0.5] } else { [0.75, 0.5] };
            assert!(
                hit.uv
                    .into_iter()
                    .zip(want)
                    .all(|(a, b)| (a - b).abs() < 1e-6)
            );
        }
        let actual = render(&model.stage, Mat4::IDENTITY);
        let old = render(&baked(&fixture, false), Mat4::IDENTITY);
        let desired = render(&baked(&fixture, true), Mat4::IDENTITY);
        assert_eq!(actual.depth(), desired.depth());
        assert_eq!(old.depth(), desired.depth());
        covered[i] = coverage(&actual);
        assert!(covered[i] > 500);
        assert_ne!(
            centers(&old),
            centers(&desired),
            "independent nontrivial slot reference"
        );
        old_equal[i] = actual.pixels() == old.pixels();
        differing[i] = count_pixels(&actual, &desired);
        baked_equal[i] = differing[i] == 0;
        actual_centers[i] = centers(&actual);
        reference_centers[i] = centers(&desired);
        center_diff[i] = actual_centers[i] != reference_centers[i];
    }
    println!(
        "R40_DUAL_UV/cpu-base{primary}: old_equal={old_equal:?}; baked_equal={baked_equal:?}; differing={differing:?}; center_diff={center_diff:?}; coverage={covered:?}; actual_centers={actual_centers:?}; reference_centers={reference_centers:?}"
    );
    assert_eq!(baked_equal, [true; 3]);
    assert_eq!(center_diff, [false; 3]);
}

#[test]
fn r40_dual_uv_desired_cpu_base0_matches_baked_slot_reference() {
    desired_cpu(0);
}

#[test]
fn r40_dual_uv_desired_cpu_base1_matches_baked_slot_reference() {
    desired_cpu(1);
}

fn assert_transforms(material: &assets::Material) {
    assert_eq!(material.uv.occlusion.offset, [1.0, 0.0]);
    assert_eq!(material.uv.occlusion.scale, [-1.0, 1.0]);
    assert_eq!(material.uv.emissive.offset, [0.125, 0.0]);
    assert_eq!(material.uv.emissive.scale, [0.75, 1.0]);
    assert_eq!(material.uv.occlusion.rotation, 0.0);
    assert_eq!(material.uv.emissive.rotation, 0.0);
}

fn desired_roundtrip(primary: usize) {
    let mut fixture = Fixture::new(primary, Layout::Opposite, Maps::Both);
    fixture.transforms = true;
    let original = fixture.glb();
    let source =
        assets::load_gltf_with_sampler_filters(&original, Limits::default(), |_| None).unwrap();
    fixture.assert_source_geometry(source.asset());
    assert!(source.asset().warnings.is_empty());
    let authored = source_material(source.asset());
    assert_eq!(source_maps(authored), [true; 3]);
    assert_eq!(
        source_slot_coords(authored),
        [primary as i32, (1 - primary) as i32, (1 - primary) as i32]
    );
    assert_transforms(authored);
    let model = Imported::glb(&original).unwrap();
    assert_bound_geometry(&fixture, &model);
    let wire = GlbExport::new(&model.stage).to_bytes().unwrap();
    let parsed = assets::load_gltf_with_sampler_filters(&wire, Limits::default(), |uri| {
        panic!("export unexpectedly refers to {uri}")
    })
    .unwrap();
    let asset = parsed.asset();
    fixture.assert_source_geometry(asset);
    let m = source_material(asset);
    let maps = source_maps(m);
    let coords = source_slot_coords(m);
    println!(
        "R40_DUAL_UV/glb-base{primary}: maps={maps:?}; coords={coords:?}; emission={:?}",
        m.emissive,
    );
    assert_eq!(maps, [true; 3]);
    assert_eq!(
        coords,
        [primary as i32, (1 - primary) as i32, (1 - primary) as i32]
    );
    assert_eq!(m.emissive, GLOW);
    assert_transforms(m);
    for (slot, i) in [
        (m.base_color_texture.unwrap(), 0),
        (m.occlusion_texture.unwrap(), 1),
        (m.emissive_texture.unwrap(), 2),
    ] {
        let data = asset.decode_texture(slot).unwrap();
        assert_eq!((data.width, data.height), (2, 1));
        assert_eq!(data.pixels.as_slice(), fixture.rgba[i].as_slice());
        assert_eq!(parsed.texture_filters()[slot], GltfTextureFilter::Nearest);
    }
    let back = Imported::glb(&wire).unwrap();
    let expected = render(&baked(&fixture, true), Mat4::IDENTITY);
    let actual = render(&back.stage, Mat4::IDENTITY);
    assert_eq!(actual.depth(), expected.depth());
    assert_eq!(actual.pixels(), expected.pixels());
}

#[test]
fn r40_dual_uv_desired_glb_base0_roundtrip_keeps_slot_coordinate_ids() {
    desired_roundtrip(0);
}

#[test]
fn r40_dual_uv_desired_glb_base1_roundtrip_keeps_slot_coordinate_ids() {
    desired_roundtrip(1);
}

#[test]
fn r40_dual_uv_desired_alternate_view_shares_bytes_not_identity_or_budget() {
    let mut fixture = Fixture::new(0, Layout::Opposite, Maps::SharedMrAo);
    fixture.instances = true;
    let model = fixture.import(24).unwrap();
    assert_bound_geometry(&fixture, &model);
    let m = binding(&model).1;
    let mr = m.metallic_roughness_texture.as_ref().unwrap();
    let ao = m.occlusion_texture.as_ref();
    let shared_bytes = ao.is_some_and(|a| std::ptr::eq(mr.rgba(), a.rgba()));
    let distinct_views = ao.is_some_and(|a| !Arc::ptr_eq(mr, a));
    let tight_admitted = match fixture.import(23) {
        Ok(_) => true,
        Err(ImportError::Asset(AssetError::Limit("decoded stage textures"))) => false,
        Err(other) => panic!("unexpected stage budget result: {other}"),
    };
    let a = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    let b = model.stage.node_bindings(model.nodes[1].unwrap())[0];
    assert_eq!((a.mesh, a.material), (b.mesh, b.material));
    assert_eq!(model.stage.materials.len(), 1);
    println!(
        "R40_DUAL_UV/view-budget: ao_present={}; shared_bytes={shared_bytes}; distinct_views={distinct_views}; tight_admitted={tight_admitted}; views={}; old_warnings={}",
        ao.is_some(),
        model.stage.textures.len(),
        model.warnings == old_warnings(0, 1, &["occlusion"]),
    );
    assert!(ao.is_some() && shared_bytes && distinct_views);
    assert!(!tight_admitted);
    assert_eq!(model.stage.textures.len(), 3);
    assert!(model.warnings.is_empty());
}

#[test]
fn r40_dual_uv_desired_perspective_clipped_alternate_matches_single_uv_reference() {
    let mut fixture = Fixture::new(0, Layout::Opposite, Maps::Both);
    fixture.rgba[0] = [255; 8];
    fixture.transforms = true;
    fixture.uv[1] = [
        [0.125, 0.5],
        [0.875, 0.5],
        [0.875, 0.5],
        [0.125, 0.5],
        [0.875, 0.5],
        [0.125, 0.5],
        [0.125, 0.5],
        [0.875, 0.5],
    ];
    let mut reference = fixture.clone();
    reference.primary = 1;
    reference.secondary = 1;
    reference.layout = Layout::SameSet;
    let mut legacy = fixture.clone();
    legacy.maps = Maps::None;
    // Valid invertible homogeneous projection: w = 1 + 0.5*x. The
    // left edge of the left quad crosses x=-w; the other corners are inside.
    // This tests real clipping and unequal perspective weights, not just
    // constant UV sampling. A white base map isolates the alternate slots.
    let vp = Mat4::from_cols([
        1.0, 0.0, 0.0, 0.5, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
    ]);
    let model = fixture.import(24).unwrap();
    let desired_model = reference.import(24).unwrap();
    let old_model = legacy.import(24).unwrap();
    assert!(desired_model.warnings.is_empty() && old_model.warnings.is_empty());
    let actual = render(&model.stage, vp);
    let desired = render(&desired_model.stage, vp);
    let old = render(&old_model.stage, vp);
    assert_eq!(actual.depth(), desired.depth());
    assert_eq!(old.depth(), desired.depth());
    let covered = coverage(&actual);
    assert!(covered > 500);
    let reference_effect = count_pixels(&desired, &old);
    assert!(reference_effect > 10);
    let differing = count_pixels(&actual, &desired);
    let old_equal = actual.pixels() == old.pixels();
    println!(
        "R40_DUAL_UV/perspective: old_equal={old_equal}; differing={differing}; reference_effect={reference_effect}; coverage={covered}"
    );
    assert_eq!(differing, 0);
}
