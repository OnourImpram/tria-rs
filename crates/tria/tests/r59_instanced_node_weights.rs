//! Independent self-authored shared node-wide EXT morph rest override fixture.
//! No external model bytes and no individual instance weight attributes.
#![cfg(feature = "assets")]

use std::borrow::Cow;
use tria::{
    assets::{self, Asset, AssetError, Limits},
    export::GlbExport,
    prelude::*,
};

const EXT: &str = "EXT_mesh_gpu_instancing";
const DEFAULT: [f32; 2] = [0.25, 0.25];
const A: [f32; 2] = [0.75, -0.5];
const B: [f32; 2] = [0., 0.];
const PEER: [f32; 2] = [0.5, 1.];
const GROUPS: [usize; 6] = [5, 6, 7, 8, 2, 3];
const XS: [f32; 6] = [-0.78125, -0.46875, -0.15625, 0.15625, 0.46875, 0.78125];
const POS: [[f32; 3]; 3] = [[-0.5, 0., 0.], [0.5, 0., 0.], [0., 1., 0.]];
const COLOR: [f32; 4] = [0.25, 0.5, 0.75, 1.];
const SIZE: [u32; 2] = [193, 121];

#[derive(Default)]
struct Wire {
    bin: Vec<u8>,
    views: Vec<String>,
    accessors: Vec<String>,
}
impl Wire {
    fn data(
        &mut self,
        data: &[u8],
        component: u32,
        count: usize,
        shape: &str,
        bounds: &str,
    ) -> usize {
        assert_eq!(self.bin.len() % 4, 0);
        let id = self.views.len();
        assert_eq!(id, self.accessors.len());
        self.views.push(format!(
            r#"{{"buffer":0,"byteOffset":{},"byteLength":{}}}"#,
            self.bin.len(),
            data.len()
        ));
        self.bin.extend(data);
        self.accessors.push(format!(
            r#"{{"bufferView":{id},"componentType":{component},"count":{count},"type":"{shape}"{bounds}}}"#
        ));
        id
    }
    fn floats<const N: usize>(&mut self, data: &[[f32; N]], shape: &str, bounds: &str) -> usize {
        let bytes: Vec<_> = data
            .iter()
            .flatten()
            .flat_map(|x| x.to_le_bytes())
            .collect();
        self.data(&bytes, 5126, data.len(), shape, bounds)
    }
}

struct Fixture {
    wire: Wire,
    rest: String,
}
impl Fixture {
    fn new(overrides: bool, ordinary: bool, animated: bool, skin: bool) -> Self {
        assert!(!(ordinary && skin));
        let mut wire = Wire::default();
        let p = wire.floats(&POS, "VEC3", r#","min":[-0.5,0,0],"max":[0.5,1,0]"#);
        let n = wire.floats(&[[0., 0., 1.]; 3], "VEC3", "");
        let lift = wire.floats(
            &[[0., 0., 0.], [0., 0., 0.], [0., 0.5, 0.]],
            "VEC3",
            r#","min":[0,0,0],"max":[0,0.5,0]"#,
        );
        let skew = wire.floats(
            &[[0., 0., 0.], [0., 0., 0.], [0.25, 0., 0.]],
            "VEC3",
            r#","min":[0,0,0],"max":[0.25,0,0]"#,
        );
        let translations =
            (!ordinary).then(|| wire.floats(&[[0., 0., 0.], [1.25, 0., 0.]], "VEC3", ""));
        let mut skin_attrs = String::new();
        if skin {
            let joints = wire.data(&[0; 12], 5121, 3, "VEC4", "");
            let weights = wire.floats(&[[1., 0., 0., 0.]; 3], "VEC4", "");
            skin_attrs = format!(r#","JOINTS_0":{joints},"WEIGHTS_0":{weights}"#);
        }
        let animation = if animated {
            assert!(!ordinary && !skin);
            let times = wire.floats(&[[0.], [1.]], "SCALAR", r#","min":[0],"max":[1]"#);
            let weights = wire.floats(&[[0.25], [0.], [1.], [1.]], "SCALAR", "");
            let peer_trs = wire.floats(&[[XS[4], -0.375, 0.25], [XS[4], -0.125, 0.25]], "VEC3", "");
            format!(
                r#","animations":[{{"name":"Group A shared weights","samplers":[{{"input":{times},"output":{weights},"interpolation":"LINEAR"}}],"channels":[{{"sampler":0,"target":{{"node":0,"path":"weights"}}}}]}},{{"name":"Independent peer translation","samplers":[{{"input":{times},"output":{peer_trs},"interpolation":"LINEAR"}}],"channels":[{{"sampler":0,"target":{{"node":2,"path":"translation"}}}}]}}]"#
            )
        } else {
            String::new()
        };
        let mut nodes = Vec::new();
        let mut roots;
        if ordinary {
            for (i, x) in XS.into_iter().enumerate() {
                let weight = match i {
                    0 | 1 if overrides => r#","weights":[0.75,-0.5]"#,
                    2 | 3 if overrides => r#","weights":[0,0]"#,
                    4 => r#","weights":[0.5,1]"#,
                    _ => "",
                };
                nodes.push(format!(r#"{{"name":"ordinary {i}","mesh":0,"translation":[{x},-0.375,0.25],"scale":[0.25,0.25,0.25]{weight}}}"#));
            }
            roots = "0,1,2,3,4,5".to_owned();
        } else {
            let t = translations.unwrap();
            let group = |name: &str, x: f32, weight: &str, child: &str, sk: &str| {
                format!(
                    r#"{{"name":"{name}","mesh":0,"translation":[{x},-0.375,0.25],"scale":[0.25,0.25,0.25]{child}{weight}{sk},"extensions":{{"{EXT}":{{"attributes":{{"TRANSLATION":{t}}}}}}}}}"#
                )
            };
            nodes.push(group(
                "A",
                XS[0],
                if overrides {
                    r#","weights":[0.75,-0.5]"#
                } else {
                    ""
                },
                r#","children":[4]"#,
                if skin { r#","skin":0"# } else { "" },
            ));
            nodes.push(group(
                "B",
                XS[2],
                if overrides { r#","weights":[0,0]"# } else { "" },
                "",
                "",
            ));
            nodes.push(format!(r#"{{"name":"peer explicit","mesh":0,"translation":[{},-0.375,0.25],"scale":[0.25,0.25,0.25],"weights":[0.5,1]}}"#, XS[4]));
            nodes.push(format!(r#"{{"name":"peer default","mesh":0,"translation":[{},-0.375,0.25],"scale":[0.25,0.25,0.25]}}"#, XS[5]));
            nodes.push(r#"{"name":"authored empty child","translation":[0,0.5,0]}"#.to_owned());
            roots = "0,1,2,3".to_owned();
            if skin {
                nodes.push(r#"{"name":"one joint"}"#.to_owned());
                roots.push_str(",5");
            }
        }
        let skin_def = if skin {
            r#","skins":[{"joints":[5],"skeleton":5}]"#
        } else {
            ""
        };
        let extensions = if ordinary {
            r#""extensionsUsed":["KHR_materials_unlit"]"#.to_owned()
        } else {
            format!(
                r#""extensionsUsed":["KHR_materials_unlit","{EXT}"],"extensionsRequired":["{EXT}"]"#
            )
        };
        let rest = format!(
            r#"{extensions},"bufferViews":[{}],"accessors":[{}],"materials":[{{"pbrMetallicRoughness":{{"baseColorFactor":[0.25,0.5,0.75,1],"metallicFactor":0,"roughnessFactor":1}},"extensions":{{"KHR_materials_unlit":{{}}}}}}],"meshes":[{{"name":"shared two shapes","weights":[0.25,0.25],"extras":{{"targetNames":["lift","skew"]}},"primitives":[{{"attributes":{{"POSITION":{p},"NORMAL":{n}{skin_attrs}}},"material":0,"targets":[{{"POSITION":{lift}}},{{"POSITION":{skew}}}]}}]}}],"nodes":[{}],"scenes":[{{"nodes":[{roots}]}}],"scene":0{skin_def}{animation}"#,
            wire.views.join(","),
            wire.accessors.join(","),
            nodes.join(",")
        );
        Self { wire, rest }
    }
    fn json(&self, external: bool) -> String {
        let uri = if external {
            r#","uri":"weights.bin""#
        } else {
            ""
        };
        format!(
            r#"{{"asset":{{"version":"2.0"}},"buffers":[{{"byteLength":{}{uri}}}],{}}}"#,
            self.wire.bin.len(),
            self.rest
        )
    }
    fn glb(&self) -> Vec<u8> {
        let mut json = self.json(false).into_bytes();
        while !json.len().is_multiple_of(4) {
            json.push(b' ');
        }
        let mut bin = self.wire.bin.clone();
        while !bin.len().is_multiple_of(4) {
            bin.push(0);
        }
        let mut out = b"glTF".to_vec();
        out.extend(2u32.to_le_bytes());
        out.extend(
            u32::try_from(12 + 8 + json.len() + 8 + bin.len())
                .unwrap()
                .to_le_bytes(),
        );
        out.extend(u32::try_from(json.len()).unwrap().to_le_bytes());
        out.extend(b"JSON");
        out.extend(json);
        out.extend(u32::try_from(bin.len()).unwrap().to_le_bytes());
        out.extend(b"BIN\0");
        out.extend(bin);
        out
    }
    fn legacy(&self, limits: Limits) -> Result<Asset, AssetError> {
        let json = self.json(true);
        let mut calls = 0;
        let result = assets::load_gltf_from(json.as_bytes(), limits, |uri| {
            assert_eq!(uri, "weights.bin");
            calls += 1;
            Some(Cow::Borrowed(self.wire.bin.as_slice()))
        });
        // Tight encoded-byte admission can fail before the resolver.
        if limits.max_buffer_bytes >= self.wire.bin.len() {
            assert_eq!(calls, 1);
        } else {
            assert_eq!(calls, 0);
        }
        result
    }
    fn parsed(&self, limits: Limits) -> Result<assets::ParsedGltf, AssetError> {
        assets::load_gltf_with_sampler_filters(&self.glb(), limits, |_| {
            panic!("embedded GLB must not resolve a sidecar")
        })
    }
}

fn vertex_tip(weights: [f32; 2]) -> Vec3 {
    Vec3::new(0.25 * weights[1], 1. + 0.5 * weights[0], 0.)
}
fn rest_weights(overrides: bool) -> [[f32; 2]; 6] {
    let (a, b) = if overrides {
        (A, B)
    } else {
        (DEFAULT, DEFAULT)
    };
    [a, a, b, b, PEER, DEFAULT]
}
fn reference(weights: [[f32; 2]; 6], peer_y: f32) -> Stage {
    let mut stage = Stage::default();
    let mat = stage.materials.insert(Material {
        base_color: COLOR,
        metallic: 0.,
        roughness: 1.,
        unlit: true,
        shading_model: ShadingModel::Unlit,
        ..Default::default()
    });
    for (i, (x, w)) in XS.into_iter().zip(weights).enumerate() {
        let verts = [
            Vec3::from_array(POS[0]),
            Vec3::from_array(POS[1]),
            vertex_tip(w),
        ]
        .into_iter()
        .map(|position| Vertex {
            position,
            normal: Vec3::Z,
            uv: [0., 0.],
        })
        .collect();
        let mesh = stage
            .meshes
            .insert(MeshData::from_vertices(verts, vec![0, 1, 2]).unwrap());
        let mut node = Node::new(format!("reference {i}"));
        *node.transform_mut() = Transform::new(
            Vec3::new(x, if i == 4 { peer_y } else { -0.375 }, 0.25),
            Quat::IDENTITY,
            Vec3::new(0.25, 0.25, 0.25),
        );
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, mesh, mat).unwrap();
    }
    stage
}
fn frame(stage: &Stage) -> Frame {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}
fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&frame(stage), 1).unwrap();
    fb
}
fn picks(stage: &Stage, peer_y: f32) {
    let f = frame(stage);
    for (i, x) in XS.into_iter().enumerate() {
        let y = if i == 4 { peer_y } else { -0.375 } + 0.03125;
        let pick = f
            .pick(Ray::new(Vec3::new(x, y, 2.), -Vec3::Z).unwrap())
            .expect("six independent triangle centers");
        assert!((pick.position - Vec3::new(x, y, 0.25)).length() < 1e-6);
        assert_eq!(pick.triangle, 0);
    }
}
fn exact(stage: &Stage, reference: &Stage, peer_y: f32, label: &str) {
    let a = render(stage);
    let e = render(reference);
    let coverage = e.depth().iter().filter(|&&d| d < 1.).count();
    let color_diff = a
        .pixels()
        .iter()
        .zip(e.pixels())
        .filter(|(a, b)| a != b)
        .count();
    let depth_diff = a
        .depth()
        .iter()
        .zip(e.depth())
        .filter(|(a, b)| a != b)
        .count();
    println!(
        "R59 shared {label} coverage={coverage} color_diff={color_diff} depth_diff={depth_diff}"
    );
    assert!(coverage > 500);
    assert!(
        e.pixels()
            .iter()
            .any(|p| p[2] > p[1] && p[1] > p[0] && p[0] > 0 && p[3] == 255)
    );
    picks(reference, peer_y);
    assert_eq!((color_diff, depth_diff), (0, 0));
    picks(stage, peer_y);
}
fn roundtrip(stage: &Stage, expected: &Stage, label: &str) {
    let glb = GlbExport::new(stage).to_bytes().unwrap();
    let n = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    assert!(!std::str::from_utf8(&glb[20..20 + n]).unwrap().contains(EXT));
    let back = Imported::glb(&glb).unwrap();
    exact(&back.stage, expected, -0.375, label);
}
fn graph(a: &Asset, overrides: bool) {
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].weights, DEFAULT);
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.mesh.vertices().len(), 3);
    assert_eq!(p.mesh.indices(), [0, 1, 2]);
    assert_eq!(p.morph_targets.len(), 2);
    assert_eq!(p.mesh.morph_targets()[0].name.as_deref(), Some("lift"));
    assert_eq!(p.mesh.morph_targets()[1].name.as_deref(), Some("skew"));
    assert_eq!(a.nodes.len(), 9);
    assert_eq!(a.nodes[0].children, [4, 5, 6]);
    assert_eq!(a.nodes[1].children, [7, 8]);
    for i in [0, 1] {
        assert_eq!(a.nodes[i].mesh, None);
        assert!(a.nodes[i].weights.is_none());
    }
    for i in GROUPS {
        assert_eq!(a.nodes[i].mesh, Some(0));
    }
    for i in [5, 6] {
        assert_eq!(
            a.nodes[i].weights.as_deref(),
            overrides.then_some(A.as_slice())
        );
    }
    for i in [7, 8] {
        assert_eq!(
            a.nodes[i].weights.as_deref(),
            overrides.then_some(B.as_slice())
        );
    }
    assert_eq!(a.nodes[2].weights.as_deref(), Some(PEER.as_slice()));
    assert!(a.nodes[3].weights.is_none());
    assert!(a.nodes[4].mesh.is_none());
    println!(
        "R59 shared graph nodes=9 original_mesh=1 parent_children=[4,5,6]/[7,8] overrides={overrides}"
    );
}
fn tips(model: &Imported, ids: [usize; 6], weights: [[f32; 2]; 6]) {
    for (id, w) in ids.into_iter().zip(weights) {
        let node = model.nodes[id].unwrap();
        let binding = &model.stage.node_bindings(node)[0];
        let mesh = model.stage.meshes.get(binding.mesh).unwrap();
        assert_eq!(mesh.vertices()[2].position, vertex_tip(w));
    }
}

#[test]
fn r59_prior_baked_geometry_is_nonvacuous_and_flattens() {
    let desired = reference(rest_weights(true), -0.375);
    let old = reference(rest_weights(false), -0.375);
    let differences = render(&desired)
        .pixels()
        .iter()
        .zip(render(&old).pixels())
        .filter(|(a, b)| a != b)
        .count();
    println!("R59 prior independent desired_vs_default pixel differences={differences}");
    assert!(differences > 20);
    roundtrip(&desired, &desired, "baked reference GLB");
}
#[test]
fn r59_prior_ordinary_nodes_accept_same_override_values() {
    let f = Fixture::new(true, true, false, false);
    let a = f.legacy(Limits::default()).unwrap();
    assert_eq!(a.meshes.len(), 1);
    let model = Imported::from_asset(&a).unwrap();
    tips(&model, [0, 1, 2, 3, 4, 5], rest_weights(true));
    exact(
        &model.stage,
        &reference(rest_weights(true), -0.375),
        -0.375,
        "ordinary node overrides",
    );
}
#[test]
fn r59_prior_instancing_without_overrides_retains_rest_and_exact_budget() {
    let f = Fixture::new(false, false, false, false);
    let limits = Limits {
        max_samples: 6,
        max_vertices: 3,
        max_indices: 3,
        ..Limits::default()
    };
    let a = f.legacy(limits).unwrap();
    graph(&a, false);
    assert_eq!(
        f.legacy(Limits {
            max_samples: 5,
            ..limits
        })
        .unwrap_err(),
        AssetError::Limit("morph samples")
    );
    let parsed = f.parsed(limits).unwrap();
    graph(parsed.asset(), false);
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    tips(&model, GROUPS, rest_weights(false));
    exact(
        &model.stage,
        &reference(rest_weights(false), -0.375),
        -0.375,
        "instance defaults",
    );
}
fn animation(overrides: bool) {
    let f = Fixture::new(overrides, false, true, false);
    let a = f
        .legacy(Limits::default())
        .unwrap_or_else(|e| panic!("R59 desired shared animation load: {e:?}"));
    graph(&a, overrides);
    let rest = rest_weights(overrides);
    let active = [
        [0.625, 0.5],
        [0.625, 0.5],
        rest[2],
        rest[3],
        rest[4],
        rest[5],
    ];
    assert_eq!(a.animations.len(), 2);
    let mut channel = a.animations[0].morph_channels();
    let source = channel.next().unwrap();
    assert_eq!((source.node, source.target_count), (0, 2));
    assert_eq!(source.times, [0., 1.]);
    assert_eq!(source.values, [0.25, 0., 1., 1.]);
    assert!(channel.next().is_none());
    for i in [0, 5, 6] {
        assert_eq!(
            a.animations[0].weights(i, 0.5).unwrap(),
            Some(vec![0.625, 0.5])
        );
    }
    for i in [1, 2, 3, 4, 7, 8] {
        assert_eq!(a.animations[0].weights(i, 0.5).unwrap(), None);
    }
    let mut model = Imported::from_asset(&a).unwrap();
    tips(&model, GROUPS, rest);
    model
        .motion
        .sample(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    tips(&model, GROUPS, active);
    exact(
        &model.stage,
        &reference(active, -0.375),
        -0.375,
        "shared authored animation",
    );
    model
        .motion
        .sample(&mut model.stage, 1, 1., Playback::Once)
        .unwrap();
    tips(&model, GROUPS, rest);
    exact(
        &model.stage,
        &reference(rest, -0.125),
        -0.125,
        "clip switch rest fallback",
    );
    for (clip, t, expected) in [(0, 0.5, active), (1, 1., rest)] {
        model
            .motion
            .sample_gpu(&mut model.stage, clip, t, Playback::Once)
            .unwrap();
        for (id, w) in GROUPS.into_iter().zip(expected) {
            assert_eq!(
                model.stage.node_morph_weights(model.nodes[id].unwrap()),
                Some(w.as_slice())
            );
        }
    }
    model
        .motion
        .sample(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    tips(&model, GROUPS, active);
    exact(
        &model.stage,
        &reference(active, -0.375),
        -0.375,
        "GPU mode to baked CPU",
    );
    model.motion.refresh(&mut model.stage).unwrap();
    tips(&model, GROUPS, rest);
    println!(
        "R59 shared retained source channel one and GPU mode weight vectors exact overrides={overrides}"
    );
}
#[test]
fn r59_prior_shared_animation_aliases_and_default_rest() {
    animation(false);
}

#[test]
fn r59_prior_malformed_weight_count_and_skin_rejected() {
    let f = Fixture::new(true, false, false, false);
    let valid = f.json(true);
    let field = r#""weights":[0.75,-0.5]"#;
    for value in ["[0.75]", "[0.75,-0.5,1]", "[]"] {
        let json = valid.replacen(field, &format!(r#""weights":{value}"#), 1);
        assert_ne!(json, valid);
        let err = assets::load_gltf_from(json.as_bytes(), Limits::default(), |uri| {
            assert_eq!(uri, "weights.bin");
            Some(Cow::Borrowed(f.wire.bin.as_slice()))
        })
        .unwrap_err();
        assert_eq!(err, AssetError::Invalid("node morph weight count or value"));
    }
    let overflow = valid.replacen(field, r#""weights":[1e999,-0.5]"#, 1);
    let err = assets::load_gltf_from(overflow.as_bytes(), Limits::default(), |_| {
        panic!("out-of-range JSON must reject before resolver")
    })
    .unwrap_err();
    assert!(matches!(err,AssetError::Decode(ref reason) if reason.contains("number out of range")));
    let skin = Fixture::new(false, false, false, true);
    let err = skin.legacy(Limits::default()).unwrap_err();
    assert!(
        matches!(err,AssetError::Unsupported(ref reason) if reason=="per-instance skin or morph weights" || reason=="per-instance skin")
    );
    println!("R59 prior malformed array lengths and valid skin+EXT unsupported");
}
#[test]
fn r59_desired_shared_override_legacy_json_graph() {
    let f = Fixture::new(true, false, false, false);
    let a = f
        .legacy(Limits::default())
        .unwrap_or_else(|e| panic!("R59 desired legacy JSON admission: {e:?}"));
    graph(&a, true);
}
#[test]
fn r59_desired_shared_override_filter_aware_glb_render_and_roundtrip() {
    let f = Fixture::new(true, false, false, false);
    let parsed = f
        .parsed(Limits::default())
        .unwrap_or_else(|e| panic!("R59 desired filter-aware GLB admission: {e:?}"));
    graph(parsed.asset(), true);
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    tips(&model, GROUPS, rest_weights(true));
    let expected = reference(rest_weights(true), -0.375);
    exact(&model.stage, &expected, -0.375, "shared explicit rest");
    roundtrip(
        &model.stage,
        &expected,
        "flattened shared explicit rest GLB",
    );
}
#[test]
fn r59_desired_shared_override_clip_switch_rest_and_gpu_weights() {
    animation(true);
}

#[test]
fn r59_desired_shared_override_budget_charges_generated_values() {
    let f = Fixture::new(true, false, false, false);
    // Two targets * three vertices + four children * two override values.
    let limits = Limits {
        max_samples: 14,
        max_vertices: 3,
        max_indices: 3,
        max_buffer_bytes: f.wire.bin.len(),
        ..Limits::default()
    };
    let a = f
        .legacy(limits)
        .unwrap_or_else(|e| panic!("R59 desired exact sample budget admission: {e:?}"));
    graph(&a, true);
    assert_eq!(
        f.legacy(Limits {
            max_samples: 13,
            ..limits
        })
        .unwrap_err(),
        AssetError::Limit("instance morph weight samples")
    );
    assert_eq!(
        f.legacy(Limits {
            max_buffer_bytes: f.wire.bin.len() - 1,
            ..limits
        })
        .unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    println!(
        "R59 shared exact sample budget 14 and rejecting 13; encoded bytes {}",
        f.wire.bin.len()
    );
}
