//! Self-authored glTF normal-map UV domain and tangent-frame witnesses.
//! Constant normal texels isolate derivatives from sampling; authored tangents
//! separately isolate sampling and sign. Same-backend reference, not MikkTSpace
//! or a comparison with another renderer.
#![cfg(feature = "assets")]

use std::sync::Arc;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits},
    export::GlbExport,
    prelude::*,
    render::TextureTransform,
};

const SIZE: [u32; 2] = [81, 63];
const POS: [[f32; 3]; 4] = [
    [-0.75, -0.75, 0.25],
    [0.75, -0.75, 0.25],
    [0.75, 0.75, 0.25],
    [-0.75, 0.75, 0.25],
];
const IDX: [u16; 6] = [0, 1, 2, 0, 2, 3];
const MAIN: [[f32; 2]; 4] = [[0., 0.], [1., 0.], [1., 1.], [0., 1.]];
const BUMP: [u8; 4] = [230, 128, 205, 255];
const PATTERN: [u8; 8] = [230, 204, 205, 255, 48, 75, 220, 255];
const BASE: [u8; 4] = [255; 4];
const URIS: [&str; 3] = ["geometry.bin", "base.png", "normal.png"];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Layout {
    Rotated,
    Reflected,
    Same,
    Equal,
    Missing,
    Third,
}

#[derive(Clone, Copy, Debug)]
struct Fixture {
    primary: usize,
    layout: Layout,
    transform: bool,
    tangent: Option<f32>,
    scale: f32,
    line: bool,
    base: bool,
    ao: Option<bool>,
    pattern: bool,
}

impl Fixture {
    fn new(primary: usize) -> Self {
        Self {
            primary,
            layout: Layout::Rotated,
            transform: false,
            tangent: None,
            scale: 1.,
            line: false,
            base: true,
            ao: None,
            pattern: false,
        }
    }
    fn primary_coords(self) -> [[f32; 2]; 4] {
        if self.pattern { [[0.25, 0.5]; 4] } else { MAIN }
    }
    fn alternate_coords(self) -> [[f32; 2]; 4] {
        if self.layout == Layout::Equal {
            return self.primary_coords();
        }
        if self.pattern {
            return [[0.75, 0.5]; 4];
        }
        if self.layout == Layout::Reflected {
            MAIN.map(|[u, v]| [1. - u, v])
        } else {
            MAIN.map(|[u, v]| [v, 1. - u])
        }
    }
    fn uv(self) -> [[[f32; 2]; 4]; 2] {
        if self.primary == 0 {
            [self.primary_coords(), self.alternate_coords()]
        } else {
            [self.alternate_coords(), self.primary_coords()]
        }
    }
    fn selected(self) -> usize {
        match self.layout {
            Layout::Same => self.primary,
            Layout::Third => 2,
            _ => 1 - self.primary,
        }
    }
    fn map(self) -> &'static [u8] {
        if self.pattern { &PATTERN } else { &BUMP }
    }
    fn xform(self) -> TextureTransform {
        if self.transform {
            TextureTransform {
                offset: [0.125, 0.25],
                scale: [2., 0.5],
                rotation: std::f32::consts::FRAC_PI_2,
            }
        } else {
            TextureTransform::default()
        }
    }
    fn geometry(self) -> Vec<u8> {
        let mut b = Vec::new();
        b.extend(POS.into_iter().flatten().flat_map(f32::to_le_bytes));
        b.extend(
            [[0_f32, 0., 1.]; 4]
                .into_iter()
                .flatten()
                .flat_map(f32::to_le_bytes),
        );
        for uv in self.uv() {
            b.extend(uv.into_iter().flatten().flat_map(f32::to_le_bytes));
        }
        b.extend(IDX.into_iter().flat_map(u16::to_le_bytes));
        b.extend(
            [[1_f32, 0., 0., self.tangent.unwrap_or(1.)]; 4]
                .into_iter()
                .flatten()
                .flat_map(f32::to_le_bytes),
        );
        assert_eq!(b.len(), 236);
        b
    }
    fn document(self) -> String {
        let uv = match self.layout {
            Layout::Missing => r#""TEXCOORD_0":2"#,
            Layout::Third => r#""TEXCOORD_0":2,"TEXCOORD_1":3,"TEXCOORD_2":3"#,
            _ => r#""TEXCOORD_0":2,"TEXCOORD_1":3"#,
        };
        let tangent = if self.tangent.is_some() {
            r#","TANGENT":5"#
        } else {
            ""
        };
        let ext = if self.transform {
            r#","extensionsUsed":["KHR_texture_transform"]"#
        } else {
            ""
        };
        let normal = if self.transform {
            format!(
                r#"{{"index":1,"texCoord":{},"scale":{},"extensions":{{"KHR_texture_transform":{{"texCoord":{},"offset":[0.125,0.25],"scale":[2,0.5],"rotation":{:?}}}}}}}"#,
                self.primary,
                self.scale,
                self.selected(),
                std::f32::consts::FRAC_PI_2
            )
        } else {
            format!(
                r#"{{"index":1,"texCoord":{},"scale":{}}}"#,
                self.selected(),
                self.scale
            )
        };
        let base = if self.base {
            format!(
                r#","baseColorTexture":{{"index":0,"texCoord":{}}}"#,
                self.primary
            )
        } else {
            String::new()
        };
        let ao = self.ao.map_or_else(String::new, |alternate| {
            format!(
                r#","occlusionTexture":{{"index":1,"texCoord":{}}}"#,
                if alternate {
                    self.selected()
                } else {
                    self.primary
                }
            )
        });
        format!(
            r#"{{"asset":{{"version":"2.0"}}{ext},"buffers":[{{"uri":"geometry.bin","byteLength":236}}],
            "bufferViews":[{{"buffer":0,"byteLength":48}},{{"buffer":0,"byteOffset":48,"byteLength":48}},
            {{"buffer":0,"byteOffset":96,"byteLength":32}},{{"buffer":0,"byteOffset":128,"byteLength":32}},
            {{"buffer":0,"byteOffset":160,"byteLength":12}},{{"buffer":0,"byteOffset":172,"byteLength":64}}],
            "accessors":[{{"bufferView":0,"componentType":5126,"count":4,"type":"VEC3","min":[-0.75,-0.75,0.25],"max":[0.75,0.75,0.25]}},
            {{"bufferView":1,"componentType":5126,"count":4,"type":"VEC3"}},{{"bufferView":2,"componentType":5126,"count":4,"type":"VEC2"}},
            {{"bufferView":3,"componentType":5126,"count":4,"type":"VEC2"}},{{"bufferView":4,"componentType":5123,"count":6,"type":"SCALAR"}},
            {{"bufferView":5,"componentType":5126,"count":4,"type":"VEC4"}}],
            "images":[{{"uri":"base.png"}},{{"uri":"normal.png"}}],
            "samplers":[{{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33071}}],
            "textures":[{{"source":0,"sampler":0}},{{"source":1,"sampler":0}}],
            "materials":[{{"name":"NormalDomain","pbrMetallicRoughness":{{"metallicFactor":0.1,"roughnessFactor":0.7{base}}},"normalTexture":{normal}{ao}}}],
            "meshes":[{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1,{uv}{tangent}}},"indices":4,"material":0,"mode":{mode}}}]}}],
            "nodes":[{{"mesh":0,"name":"NormalQuad"}}],"scenes":[{{"nodes":[0]}}],"scene":0}}"#,
            mode = if self.line { 1 } else { 4 }
        )
    }
    fn resources(self) -> [Vec<u8>; 3] {
        [
            self.geometry(),
            tria::render::encode_png(1, 1, &BASE).unwrap(),
            tria::render::encode_png((self.map().len() / 4) as u32, 1, self.map()).unwrap(),
        ]
    }
    fn source(self) -> Asset {
        let res = self.resources();
        assets::load_gltf_with_sampler_filters(
            self.document().as_bytes(),
            Limits::default(),
            |uri| {
                URIS.iter()
                    .position(|u| *u == uri)
                    .map(|i| res[i].as_slice().into())
            },
        )
        .unwrap()
        .asset()
        .clone()
    }
    fn import(self, budget: usize) -> Result<Imported, ImportError> {
        let res = self.resources();
        Imported::gltf_with_limits(&self.document(), Limits::default(), budget, |uri| {
            URIS.iter().position(|u| *u == uri).map(|i| res[i].clone())
        })
    }
}

fn material(model: &Imported) -> &Material {
    let b = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    model.stage.materials.get(b.material).unwrap()
}
fn geometry(model: &Imported) -> &MeshData {
    let b = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    model.stage.meshes.get(b.mesh).unwrap()
}
fn warning(primary: usize, other: usize) -> String {
    format!(
        "material 0 (\"NormalDomain\"), variant first used on mesh 0 primitive 0: the normal texture is ignored; its UV set {other} cannot be read as set {primary}"
    )
}

fn tex(data: &[u8], color: ColorSpace, secondary: bool) -> Arc<Texture> {
    Arc::new(
        Texture::new((data.len() / 4) as u32, 1, data.to_vec())
            .unwrap()
            .with_color_space(color)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
            .with_secondary_uv(secondary),
    )
}

fn mesh(coords: [[f32; 2]; 4], tangent: Option<f32>, topology: Topology) -> MeshData {
    let v = POS
        .into_iter()
        .zip(coords)
        .map(|(pos, uv)| Vertex {
            position: Vec3::from_array(pos),
            normal: Vec3::Z,
            uv,
        })
        .collect();
    let mut m = MeshData::from_vertices_with_topology(
        v,
        if topology == Topology::TriangleList {
            IDX.map(u32::from).to_vec()
        } else {
            vec![0, 1]
        },
        topology,
    )
    .unwrap();
    if let Some(sign) = tangent {
        m.set_tangents(Some(vec![[1., 0., 0., sign]; 4])).unwrap();
    }
    m
}
fn attach(mesh: MeshData, material: Material) -> Stage {
    let mut s = Stage::default();
    let g = s.meshes.insert(mesh);
    let m = s.materials.insert(material);
    let n = s.scene.add_root(Node::new("Quad")).unwrap();
    s.attach(n, g, m).unwrap();
    s
}
fn direct_material(f: Fixture, map: bool, selector: bool, diagnostic: bool) -> Material {
    Material {
        texture: f.base.then(|| tex(&BASE, ColorSpace::Srgb, false)),
        normal_texture: map.then(|| tex(f.map(), ColorSpace::Linear, selector)),
        normal_uv: f.xform(),
        normal_scale: f.scale,
        metallic: 0.1,
        roughness: 0.7,
        shading_model: if diagnostic {
            ShadingModel::Normal
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    }
}
fn reference(f: Fixture, alternate: bool, keep: bool, diagnostic: bool) -> Stage {
    let coords = if alternate {
        f.alternate_coords()
    } else {
        f.primary_coords()
    };
    // No secondary stream or selector. Constant base is invariant to changing
    // the raw primary coordinates, so only the normal's authored domain differs.
    attach(
        mesh(coords, f.tangent, Topology::TriangleList),
        direct_material(f, keep, false, diagnostic),
    )
}
fn direct(f: Fixture, selector: bool, diagnostic: bool) -> Stage {
    let mut m = mesh(f.primary_coords(), f.tangent, Topology::TriangleList);
    if f.primary == 1 {
        m.set_uv1(Some(f.primary_coords().to_vec())).unwrap();
        m.set_source_uv0(Some(f.alternate_coords().to_vec()))
            .unwrap();
    } else {
        m.set_uv1(Some(f.alternate_coords().to_vec())).unwrap();
    }
    attach(m, direct_material(f, true, selector, diagnostic))
}
fn diagnostic(model: &mut Imported) {
    let b = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    let mut m = material(model).clone();
    m.shading_model = ShadingModel::Normal;
    model.stage.materials.replace(b.material, m).unwrap();
}
fn render(stage: &Stage, vp: Mat4) -> SoftwareFramebuffer {
    let mut frame = stage.extract(vp, Vec3::Z * 2., false).unwrap();
    frame.clear = [0.; 4];
    frame.ambient = [0.18; 3];
    frame.sun.direction = Vec3::new(0.65, 0.15, 1.).try_normalize().unwrap();
    frame.sun.color = [0.8; 3];
    frame.lights.sun = Some(frame.sun);
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    let mut im = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    im.render_with_workers(&frame, 1).unwrap();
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
fn coverage(im: &SoftwareFramebuffer) -> usize {
    im.depth().iter().filter(|d| **d < 1.).count()
}
fn center(im: &SoftwareFramebuffer) -> [u8; 4] {
    let i = (SIZE[1] / 2 * SIZE[0] + SIZE[0] / 2) as usize;
    assert!(im.depth()[i] < 1.);
    im.pixels()[i]
}
fn assert_normal_ref(f: Fixture) -> bool {
    let p = render(&reference(f, false, true, true), Mat4::IDENTITY);
    let want = render(&reference(f, true, true, true), Mat4::IDENTITY);
    let old = render(&reference(f, false, false, true), Mat4::IDENTITY);
    let effect = diff(&p, &want);
    assert!(coverage(&want) > 1000 && effect > 1000 && diff(&old, &want) > 1000);
    let cp = center(&p);
    let cw = center(&want);
    if !f.transform && !f.pattern && f.scale == 1. {
        assert!(cp[0] > cp[1] + 50, "analytic ordinary U tangent");
        if f.layout == Layout::Reflected {
            assert!(cw[0] < 90 && cw[1] > 100, "analytic reflected U tangent");
        } else {
            assert!(cw[1] > cw[0] + 50, "analytic rotated U tangent");
        }
    }
    if f.transform && !f.pattern {
        let untransformed = render(
            &reference(
                Fixture {
                    transform: false,
                    ..f
                },
                true,
                true,
                true,
            ),
            Mat4::IDENTITY,
        );
        assert!(
            diff(&want, &untransformed) > 1000,
            "transformed derivatives have real effect"
        );
    }
    let mut model = f.import(64).unwrap();
    let before = material(&model);
    let retained = before.normal_texture.as_ref().is_some_and(|t| {
        t.uses_secondary_uv()
            && t.color_space() == ColorSpace::Linear
            && t.rgba() == f.map()
            && t.filter() == TextureFilter::Nearest
    });
    let warnings = model.warnings == [warning(f.primary, 1 - f.primary)];
    assert_eq!(before.normal_scale, f.scale);
    assert_eq!(before.normal_uv, f.xform());
    let signed = geometry(&model).tangents().map(|t| t[0][3]);
    assert_eq!(signed, f.tangent);
    diagnostic(&mut model);
    let actual = render(&model.stage, Mat4::IDENTITY);
    let difference = diff(&actual, &want);
    let old_equal = diff(&actual, &old) == 0;
    println!(
        "R46_NORM/import primary={} layout={:?} transformed={} tangent={:?} scale={} retained={retained} old_warning={warnings} old_equal={old_equal} desired_diff={difference} effect={effect} coverage={} primary_center={cp:?} wanted_center={cw:?}",
        f.primary,
        f.layout,
        f.transform,
        f.tangent,
        f.scale,
        coverage(&actual)
    );
    retained && difference == 0 && !old_equal && model.warnings.is_empty()
}

#[test]
fn r46_normal_primary_equal_and_no_base_controls() {
    for f in [
        Fixture {
            layout: Layout::Same,
            ..Fixture::new(0)
        },
        Fixture {
            layout: Layout::Same,
            ..Fixture::new(1)
        },
        Fixture {
            layout: Layout::Equal,
            ..Fixture::new(0)
        },
        Fixture {
            layout: Layout::Equal,
            ..Fixture::new(1)
        },
        Fixture {
            base: false,
            ..Fixture::new(0)
        },
        Fixture {
            base: false,
            ..Fixture::new(1)
        },
    ] {
        let mut m = f.import(64).unwrap();
        assert!(m.warnings.is_empty());
        assert!(
            material(&m)
                .normal_texture
                .as_ref()
                .is_some_and(|t| !t.uses_secondary_uv())
        );
        diagnostic(&mut m);
        let actual = render(&m.stage, Mat4::IDENTITY);
        let want = render(&reference(f, !f.base, true, true), Mat4::IDENTITY);
        assert_eq!(diff(&actual, &want), 0);
        assert!(coverage(&actual) > 1000);
    }
    println!("R46_NORM/positive ordinary=6");
}
#[test]
fn r46_normal_unsupported_and_mismatched_remain_dropped() {
    for f in [
        Fixture {
            layout: Layout::Missing,
            ..Fixture::new(0)
        },
        Fixture {
            layout: Layout::Third,
            ..Fixture::new(0)
        },
        Fixture {
            line: true,
            ..Fixture::new(0)
        },
    ] {
        let m = f.import(64).unwrap();
        assert!(material(&m).normal_texture.is_none());
        assert_eq!(m.warnings, [warning(0, f.selected())]);
    }
    let f = Fixture::new(0);
    let mut a = f.source();
    a.meshes[0].primitives[0].uv_sets.get_mut(&1).unwrap()[0] = [0.375, 0.375];
    let m = Imported::from_asset(&a).unwrap();
    assert!(material(&m).normal_texture.is_none());
    assert_eq!(m.warnings, [warning(0, 1)]);
    println!("R46_NORM/positive unsupported=4");
}
#[test]
fn r46_normal_desired_rotated_both_primary_conventions() {
    assert_eq!(
        [0, 1].map(|p| assert_normal_ref(Fixture::new(p))),
        [true; 2],
        "R46 desired alternate derivative basis"
    );
}
#[test]
fn r46_normal_desired_reflected_basis_and_transformed_override() {
    let f = [
        Fixture {
            layout: Layout::Reflected,
            ..Fixture::new(0)
        },
        Fixture {
            layout: Layout::Reflected,
            ..Fixture::new(1)
        },
        Fixture {
            transform: true,
            ..Fixture::new(0)
        },
        Fixture {
            transform: true,
            ..Fixture::new(1)
        },
    ];
    assert_eq!(
        f.map(assert_normal_ref),
        [true; 4],
        "R46 desired signed transformed derivative basis"
    );
}
#[test]
fn r46_normal_desired_authored_signed_tangent_sample_not_basis() {
    let mut ok = true;
    for sign in [1., -1.] {
        for scale in [1., -1.] {
            let f = Fixture {
                tangent: Some(sign),
                scale,
                pattern: true,
                ..Fixture::new(0)
            };
            // Uniform UV is intentional here: explicit tangent supplies TBN.
            ok &= assert_normal_ref(f);
            let want = render(&reference(f, true, true, true), Mat4::IDENTITY);
            let opposite = render(
                &reference(
                    Fixture {
                        tangent: Some(-sign),
                        ..f
                    },
                    true,
                    true,
                    true,
                ),
                Mat4::IDENTITY,
            );
            assert!(diff(&want, &opposite) > 1000);
        }
    }
    assert!(ok, "R46 desired authored signed tangent");
}
#[test]
fn r46_normal_zero_scale_and_authored_constant_basis_controls() {
    for sign in [1., -1.] {
        let f = Fixture {
            tangent: Some(sign),
            ..Fixture::new(0)
        };
        let p = render(&reference(f, false, true, true), Mat4::IDENTITY);
        let a = render(&reference(f, true, true, true), Mat4::IDENTITY);
        assert_eq!(diff(&p, &a), 0);
        let z = Fixture {
            scale: 0.,
            pattern: true,
            ..f
        };
        let actual = render(&direct(z, true, true), Mat4::IDENTITY);
        let flat = render(&reference(z, false, false, true), Mat4::IDENTITY);
        assert_eq!(diff(&actual, &flat), 0);
    }
    println!("R46_NORM/positive authored_constant_zero=4");
}
#[test]
fn r46_normal_desired_direct_clipped_and_standard_pbr() {
    let vp = Mat4::from_cols([
        1., 0., 0., 0.9, 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
    ]);
    let mut ok = true;
    for (v, diagnostic) in [(vp, true), (Mat4::IDENTITY, false)] {
        let f = Fixture {
            transform: true,
            ..Fixture::new(0)
        };
        let p = render(&reference(f, false, true, diagnostic), v);
        let want = render(&reference(f, true, true, diagnostic), v);
        let e = diff(&p, &want);
        assert!(e > 500 && coverage(&want) > 1000);
        let actual = render(&direct(f, true, diagnostic), v);
        let d = diff(&actual, &want);
        let old = diff(&actual, &p) == 0;
        println!(
            "R46_NORM/direct diagnostic={diagnostic} old_equal={old} desired_diff={d} effect={e} coverage={}",
            coverage(&actual)
        );
        ok &= d == 0 && !old;
    }
    assert!(ok, "R46 desired direct clipped and PBR");
}
#[test]
fn r46_normal_desired_export_reimport_and_canonical_selector() {
    let mut ok = true;
    for primary in [0, 1] {
        let f = Fixture {
            transform: true,
            tangent: Some(-1.),
            scale: -0.75,
            ..Fixture::new(primary)
        };
        let model = f.import(64).unwrap();
        let bytes = GlbExport::new(&model.stage).to_bytes().unwrap();
        let source = assets::load_glb(&bytes).unwrap();
        let p = &source.meshes[0].primitives[0];
        let m = &source.materials[p.material.unwrap()];
        let index = m.normal_texture;
        let texcoord = m.uv.normal.set;
        let good = index.is_some_and(|i| source.decode_texture(i).unwrap().pixels == f.map())
            && texcoord == 1 - primary
            && m.normal_scale == f.scale
            && m.uv.normal.offset == f.xform().offset
            && m.uv.normal.scale == f.xform().scale
            && m.uv.normal.rotation == f.xform().rotation;
        assert_eq!(p.uv_sets[&0], f.uv()[0]);
        assert_eq!(p.uv_sets[&1], f.uv()[1]);
        assert_eq!(p.mesh.tangents().unwrap()[0][3], -1.);
        let back = Imported::glb(&bytes).unwrap();
        let a = render(&model.stage, Mat4::IDENTITY);
        let b = render(&back.stage, Mat4::IDENTITY);
        let d = diff(&a, &b);
        let wanted = render(&reference(f, true, true, false), Mat4::IDENTITY);
        let want_diff = diff(&b, &wanted);
        println!(
            "R46_NORM/export primary={primary} map={index:?} texcoord={texcoord} retained={good} roundtrip_diff={d} desired_diff={want_diff}"
        );
        ok &= good && d == 0 && want_diff == 0;
    }
    assert!(ok, "R46 desired GLB normal selector");
}
#[test]
fn r46_normal_desired_view_alias_and_split_budget() {
    let f = Fixture {
        ao: Some(true),
        ..Fixture::new(0)
    };
    let same = f.import(8).unwrap();
    let m = material(&same);
    let alias = m
        .normal_texture
        .as_ref()
        .zip(m.occlusion_texture.as_ref())
        .is_some_and(|(a, b)| Arc::ptr_eq(a, b) && a.uses_secondary_uv());
    assert_eq!(same.stage.textures.len(), 2);
    assert!(matches!(
        f.import(7),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    let split = Fixture {
        ao: Some(false),
        ..f
    };
    let m = split.import(12).unwrap();
    let mat = material(&m);
    let shares = mat
        .normal_texture
        .as_ref()
        .zip(mat.occlusion_texture.as_ref())
        .is_some_and(|(a, b)| {
            !Arc::ptr_eq(a, b)
                && std::ptr::eq(a.rgba().as_ptr(), b.rgba().as_ptr())
                && a.uses_secondary_uv()
                && !b.uses_secondary_uv()
        });
    let reject = matches!(
        split.import(11),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    );
    println!(
        "R46_NORM/budget alias={alias} split={shares} rejected11={reject} views={}",
        m.stage.textures.len()
    );
    assert!(
        alias && shares && reject && m.stage.textures.len() == 3,
        "R46 desired normal view budgets"
    );
}
#[test]
fn r46_normal_desired_direct_secondary_validation() {
    let f = Fixture::new(0);
    let mut rejected = 0;
    for topology in [Topology::TriangleList, Topology::LineList] {
        let m = mesh(MAIN, None, topology);
        let material = direct_material(f, true, true, true);
        let typed = material.validate_secondary_uv(&m).is_err();
        let s = attach(m, material);
        let extract = s.extract(Mat4::IDENTITY, Vec3::Z * 2., false).is_err();
        println!("R46_NORM/validate {topology:?} typed={typed} extract={extract}");
        rejected += usize::from(typed && extract);
    }
    assert_eq!(rejected, 2, "R46 desired exact secondary validation");
}

fn mip_stage(primary: usize, alternate: bool, reference: bool, mip: bool) -> Stage {
    let fixed = [[0.0625, 0.0625]; 4];
    let varying = MAIN.map(|[u, v]| [u * 64., v * 64.]);
    // Authored tangent isolates normal-map minification: no alternate derivative
    // basis effect is needed to distinguish level zero from the averaged map.
    let mut geometry = mesh(
        if reference { varying } else { fixed },
        Some(1.),
        Topology::TriangleList,
    );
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
                [230, 128, 205, 255]
            } else {
                [55, 128, 205, 255]
            }
        })
        .collect();
    let normal = Arc::new(
        Texture::new(8, 8, rgba)
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Linear)
            .with_address_modes(AddressMode::Repeat, AddressMode::Repeat)
            .with_cpu_mip_sampling(mip)
            .with_secondary_uv(alternate && !reference),
    );
    attach(
        geometry,
        Material {
            normal_texture: Some(normal),
            shading_model: ShadingModel::Normal,
            ..Default::default()
        },
    )
}

#[test]
fn r46_normal_desired_secondary_mip_gradient_before_clipping() {
    let vp = Mat4::from_cols([
        1., 0., 0., 0.9, 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
    ]);
    let wanted = render(&mip_stage(0, false, true, true), vp);
    let no_mips = render(&mip_stage(0, false, true, false), vp);
    let ordinary = render(&mip_stage(0, false, false, true), vp);
    let e = diff(&wanted, &ordinary);
    let mip_effect = diff(&wanted, &no_mips);
    assert!(e > 1000 && mip_effect > 1000 && coverage(&wanted) > 1000);
    let mut ok = true;
    for primary in [0, 1] {
        let a = render(&mip_stage(primary, true, false, true), vp);
        let d = diff(&a, &wanted);
        let old = diff(&a, &ordinary) == 0;
        println!(
            "R46_NORM/mip primary={primary} desired_diff={d} old_equal={old} effect={e} mip_effect={mip_effect} coverage={}",
            coverage(&a)
        );
        ok &= d == 0 && !old;
    }
    assert!(ok, "R46 desired secondary clipped mip gradient");
}
