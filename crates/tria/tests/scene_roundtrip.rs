//! What a stage holds survives the way through a scene file, or is reported as left out.
use std::sync::Arc;

use tria::prelude::*;
use tria::render::{DirectionalLight, EnvironmentLighting, HemisphereLight};
use tria::serialize::{MAX_JSON_BYTES, PRIMITIVES, primitive_mesh};

/// Small deterministic generator, so that a failing seed can be run again.
struct Random(u64);

impl Random {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn below(&mut self, n: usize) -> usize {
        (self.next() >> 32) as usize % n
    }
    fn chance(&mut self, one_in: usize) -> bool {
        self.below(one_in) == 0
    }
    fn range(&mut self, low: f32, high: f32) -> f32 {
        low + (high - low) * ((self.next() >> 40) as f32 / (1 << 24) as f32)
    }
    fn rgb(&mut self) -> [f32; 3] {
        std::array::from_fn(|_| self.range(0.0, 1.0))
    }
    fn vec3(&mut self, size: f32) -> Vec3 {
        Vec3::new(
            self.range(-size, size),
            self.range(-size, size),
            self.range(-size, size),
        )
    }
}

fn camera() -> PerspectiveCamera {
    let eye = Vec3::new(2.0, 3.0, 9.0);
    PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 0.9, 4.0 / 3.0, 0.1, 100.0).unwrap()
}

fn random_mesh(r: &mut Random) -> MeshData {
    if r.chance(3) {
        return primitive_mesh(PRIMITIVES[r.below(PRIMITIVES.len())]).unwrap();
    }
    let count = 3 + r.below(12);
    let vertices: Vec<Vertex> = (0..count)
        .map(|_| Vertex {
            position: r.vec3(1.5),
            normal: r.vec3(1.0).try_normalize().unwrap_or(Vec3::Y),
            uv: [r.range(0.0, 1.0), r.range(-2.0, 2.0)],
        })
        .collect();
    let corners = [3, 3, 3, 2, 1][r.below(5)];
    let indices = (0..corners * (1 + r.below(9)))
        .map(|_| r.below(count) as u32)
        .collect();
    let mut mesh = match corners {
        3 => MeshData::from_vertices(vertices, indices),
        2 => MeshData::from_lines(vertices, indices),
        _ => MeshData::from_points(vertices, indices),
    }
    .unwrap();
    if r.chance(2) {
        let colors = (0..count).map(|_| {
            let [red, green, blue] = r.rgb();
            [red, green, blue, 1.0]
        });
        mesh.set_colors(Some(colors.collect())).unwrap();
    }
    if r.chance(3) {
        let uvs = (0..count).map(|_| [r.range(0.0, 1.0), 0.5]).collect();
        mesh.set_uv1(Some(uvs)).unwrap();
    }
    if r.chance(3) {
        let tangents = (0..count).map(|_| [1.0, r.range(-1.0, 1.0), 0.0, -1.0]);
        mesh.set_tangents(Some(tangents.collect())).unwrap();
    }
    mesh
}

fn random_material(r: &mut Random) -> Material {
    let [red, green, blue] = r.rgb();
    Material {
        base_color: [red, green, blue, if r.chance(4) { 0.5 } else { 1.0 }],
        metallic: r.range(0.0, 1.0),
        roughness: r.range(0.0, 1.0),
        emissive: if r.chance(4) { r.rgb() } else { [0.0; 3] },
        unlit: r.chance(8),
        clearcoat: r.range(0.0, 1.0),
        sheen_color: r.rgb(),
        ior: r.range(1.0, 2.0),
        double_sided: r.chance(2),
        shading_model: [
            ShadingModel::Standard,
            ShadingModel::Physical,
            ShadingModel::Unlit,
            ShadingModel::Toon {
                steps: 1 + r.below(255) as u8,
            },
            ShadingModel::Matcap,
            ShadingModel::Normal,
            ShadingModel::Depth,
        ][r.below(7)],
        specular: if r.chance(2) { r.range(0.0, 1.0) } else { 1.0 },
        specular_color: if r.chance(2) { r.rgb() } else { [1.0; 3] },
        anisotropy: if r.chance(2) { r.range(0.0, 1.0) } else { 0.0 },
        anisotropy_rotation: r.range(-3.0, 3.0),
        line: r.chance(2).then(|| LineStyle {
            width: r.range(0.01, 3.0),
            units: [SizeUnit::Pixels, SizeUnit::World][r.below(2)],
            dash: if r.chance(2) { r.range(0.01, 0.5) } else { 0.0 },
            gap: r.range(0.0, 0.5),
            dash_offset: r.range(-3.0, 3.0),
        }),
        point: r.chance(2).then(|| PointStyle {
            size: [r.range(0.01, 3.0), r.range(0.01, 3.0)],
            units: [SizeUnit::Pixels, SizeUnit::World][r.below(2)],
            rotation: r.range(-3.0, 3.0),
            anchor: [r.range(-1.0, 2.0), r.range(0.0, 1.0)],
        }),
        ..Default::default()
    }
}

fn random_stage(r: &mut Random) -> Stage {
    let mut stage = Stage::default();
    let meshes: Vec<_> = (0..5)
        .map(|_| stage.meshes.insert(random_mesh(r)))
        .collect();
    let materials: Vec<_> = (0..4)
        .map(|_| stage.materials.insert(random_material(r)))
        .collect();
    let mut ids: Vec<NodeId> = Vec::new();
    for i in 0..4 + r.below(12) {
        let mut node = Node::new(format!("node \"{i}\" \u{1f41d}"));
        node.set_visible(!r.chance(6));
        let turn = Quat::from_axis_angle(r.vec3(1.0) + Vec3::Y * 2.0, r.range(-3.0, 3.0)).unwrap();
        let scale = Vec3::new(r.range(0.4, 1.5), r.range(0.4, 1.5), r.range(-1.5, -0.4));
        *node.transform_mut() = Transform::new(r.vec3(2.5), turn, scale);
        let id = if ids.is_empty() || r.chance(2) {
            stage.scene.add_root(node)
        } else {
            stage.scene.add_child(ids[r.below(ids.len())], node)
        }
        .unwrap();
        ids.push(id);
        for _ in 0..r.below(4) {
            let (mesh, material) = (meshes[r.below(5)], materials[r.below(4)]);
            stage.attach(id, mesh, material).unwrap();
        }
        let shadows = NodeShadows {
            cast: !r.chance(3),
            receive: !r.chance(3),
        };
        stage.set_node_shadows(id, shadows).unwrap();
    }
    stage.time = r.range(0.0, 10.0);
    stage.lights.sun = (!r.chance(3)).then(|| Sun {
        direction: Vec3::new(r.range(-1.0, 1.0), 1.0, r.range(-1.0, 1.0)),
        color: r.rgb(),
    });
    for _ in 0..r.below(3) {
        stage.lights.points.push(PointLight {
            position: r.vec3(4.0),
            color: r.rgb(),
            intensity: r.range(0.0, 20.0),
            range: r.range(1.0, 20.0),
        });
    }
    for _ in 0..r.below(3) {
        stage.lights.spots.push(SpotLight {
            position: Vec3::Y * 6.0,
            direction: Vec3::new(r.range(-0.5, 0.5), -1.0, 0.0),
            color: r.rgb(),
            intensity: 30.0,
            range: 20.0,
            inner_angle: 0.2,
            outer_angle: r.range(0.3, 0.9),
        });
    }
    for _ in 0..r.below(3) {
        stage.lights.directionals.push(DirectionalLight {
            direction: r.vec3(1.0) + Vec3::Y * 2.0,
            color: r.rgb(),
            intensity: r.range(0.0, 2.0),
        });
    }
    for _ in 0..r.below(3) {
        stage.lights.rects.push(RectAreaLight {
            position: r.vec3(4.0),
            orientation: Quat::from_axis_angle(r.vec3(1.0) + Vec3::Y * 2.0, 1.0).unwrap(),
            width: r.range(0.1, 3.0),
            height: r.range(0.1, 3.0),
            color: r.rgb(),
            intensity: r.range(0.0, 5.0),
        });
    }
    // In any order, and a second entry for the same light does nothing.
    let mut shadows = |lights: usize| {
        let count = if lights > 0 { r.below(3) } else { 0 };
        let shadow = |_| LightShadow {
            light: r.below(lights),
            near: r.range(0.05, 0.5),
            bias: r.range(0.0, 0.05),
        };
        (0..count).map(shadow).collect::<Vec<_>>()
    };
    stage.lights.spot_shadows = shadows(stage.lights.spots.len());
    stage.lights.point_shadows = shadows(stage.lights.points.len());
    stage.lights.hemisphere = match r.below(3) {
        0 => None,
        1 => stage.lights.hemisphere,
        _ => Some(HemisphereLight {
            sky_color: r.rgb(),
            ground_color: r.rgb(),
            intensity: r.range(0.0, 1.0),
        }),
    };
    stage.lights.environment = match r.below(3) {
        0 => None,
        1 => stage.lights.environment,
        _ => Some(EnvironmentLighting {
            sh_coefficients: std::array::from_fn(|_| r.rgb()),
            intensity: r.range(0.0, 0.5),
        }),
    };
    stage.environment = r.chance(3).then(|| {
        let mut sky = IblData::procedural_studio(r.range(0.1, 1.0));
        sky.map = EnvironmentMap::ProceduralSky {
            zenith: r.rgb(),
            horizon: r.rgb(),
            ground: r.rgb(),
        };
        sky.sh9.intensity = r.range(0.0, 1.0);
        sky
    });
    let color = r.rgb();
    stage.lights.fog = match r.below(4) {
        0 => Fog::None,
        1 => Fog::Linear {
            color,
            near: 2.0,
            far: r.range(8.0, 30.0),
        },
        2 => Fog::Exp {
            color,
            density: r.range(0.0, 0.1),
        },
        _ => Fog::Exp2 {
            color,
            density: r.range(0.0, 0.1),
        },
    };
    stage.csm = r.chance(2).then(|| CsmSettings {
        resolution: 64 + r.below(200) as u32,
        ..Default::default()
    });
    if r.chance(3) {
        stage.post_process = PostProcessConfig::cinematic();
        stage.post_process.tone_map =
            [ToneMapMode::Aces, ToneMapMode::Cineon, ToneMapMode::Neutral][r.below(3)];
        stage.post_process.exposure = r.range(0.5, 2.0);
    }
    stage
}

fn render(stage: &Stage, camera: PerspectiveCamera, clear: [f32; 4]) -> SoftwareFramebuffer {
    let mut frame = stage
        .frame(camera.view_projection_matrix().unwrap(), camera.eye())
        .unwrap();
    frame.clear = clear;
    let mut image = SoftwareFramebuffer::new(80, 60).unwrap();
    image.render(&frame).unwrap();
    image
}

#[test]
fn random_stages_come_back_with_the_same_image() {
    let mut drawn = 0;
    for seed in 1..=150_u64 {
        let mut r = Random(seed.wrapping_mul(0x9e37_79b9_7f4a_7c15));
        let stage = random_stage(&mut r);
        let (mut document, left_out) =
            SceneDocument::from_stage_with_left_out(&stage, camera()).unwrap();
        assert_eq!(left_out, [], "seed {seed}");
        document.clear = [r.range(0.0, 1.0), r.range(0.0, 1.0), 0.25, 1.0];

        let json = document.to_json().unwrap();
        let read = SceneDocument::from_json(&json).unwrap();
        assert_eq!(read, document, "seed {seed}");
        let (loaded, view) = read.into_stage().unwrap();

        let before = render(&stage, camera(), document.clear);
        let after = render(&loaded, view, read.clear);
        let diff = before.compare(&after, 0).unwrap();
        assert_eq!(diff.changed_pixels, 0, "seed {seed}: {diff:?}");
        let mut empty = Stage::default();
        empty.post_process = stage.post_process;
        let background = render(&empty, camera(), document.clear);
        drawn += usize::from(before.compare(&background, 0).unwrap().changed_pixels > 50);

        let mut again = SceneDocument::from_stage(&loaded, view).unwrap();
        again.clear = read.clear;
        assert_eq!(again, document, "seed {seed}");
        assert_eq!(again.to_json().unwrap(), json, "seed {seed}");
    }
    assert!(drawn > 120, "only {drawn} scenes show anything");
}

fn attach(stage: &mut Stage, name: &str, mesh: MeshData, material: Material) -> NodeId {
    let node = stage.scene.add_root(Node::new(name)).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    stage.attach(node, mesh, material).unwrap();
    node
}

#[test]
fn a_saved_stage_keeps_its_meshes() {
    let mut stage = Stage::default();
    let own = MeshData::cuboid(1.0, 2.0, 3.0).unwrap();
    attach(&mut stage, "own", own.clone(), Material::default());
    let sphere = primitive_mesh("sphere").unwrap();
    let ball = attach(&mut stage, "ball", sphere, Material::default());
    // The same allocation on a second node, one of them hidden.
    let shared = stage.node_bindings(stage.scene.roots()[0])[0];
    let twin = stage.scene.add_root(Node::new("twin")).unwrap();
    stage.attach(twin, shared.mesh, shared.material).unwrap();
    stage.scene.node_mut(twin).unwrap().set_visible(false);
    stage.attach(ball, shared.mesh, shared.material).unwrap();

    let document = SceneDocument::from_stage(&stage, camera()).unwrap();
    assert_eq!(document.meshes, [Arc::new(own)]);
    let parts: Vec<_> = document
        .nodes
        .iter()
        .map(|n| (&*n.name, n.parent, n.primitive.as_deref(), n.mesh))
        .collect();
    assert_eq!(
        parts,
        [
            ("own", None, None, Some(0)),
            ("ball", None, Some("sphere"), None),
            ("ball (2)", Some(1), None, Some(0)),
            ("twin", None, None, Some(0)),
        ]
    );
    assert_eq!(document.materials.len(), 2);
    let json = document.to_json().unwrap();
    let (loaded, _) = SceneDocument::from_json(&json)
        .unwrap()
        .into_stage()
        .unwrap();
    assert_eq!((loaded.meshes.len(), loaded.materials.len()), (2, 2));
    let twin = loaded.scene.roots()[2];
    assert_eq!(loaded.node_bindings(twin).len(), 1);
}

#[test]
fn equal_nodes_share_one_mesh_and_one_material() {
    let count = 10_000;
    let node = |i: usize| {
        let shape = ["box", "sphere"][i % 2];
        format!(r#"{{"primitive":"{shape}","translation":[{i},0,0]}}"#)
    };
    let nodes: Vec<String> = (0..count).map(node).collect();
    let scene = format!(r#"{{"nodes":[{}]}}"#, nodes.join(","));
    let (stage, camera) = SceneDocument::from_json(&scene)
        .unwrap()
        .into_stage()
        .unwrap();
    assert_eq!((stage.meshes.len(), stage.materials.len()), (2, 1));

    // Renderers draw all nodes with the same mesh and material as one batch of instances.
    let view_projection = camera.view_projection_matrix().unwrap();
    let frame = stage.extract(view_projection, camera.eye(), false).unwrap();
    assert_eq!(frame.draws.len(), count);
    let mut pairs: Vec<_> = frame
        .draws
        .iter()
        .map(|d| (Arc::as_ptr(&d.mesh), Arc::as_ptr(&d.material)))
        .collect();
    pairs.sort_unstable();
    pairs.dedup();
    assert_eq!(pairs.len(), 2);
    assert_eq!(frame.picker().unwrap().mesh_count(), 2);
}

#[test]
fn what_does_not_fit_is_reported() {
    let mut stage = Stage::default();
    let plain = attach(
        &mut stage,
        "plain",
        MeshData::cuboid(1.0, 1.0, 1.0).unwrap(),
        Material::default(),
    );
    assert_eq!(left_out(&stage), "");

    let image = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
    let textured = Material {
        normal_texture: Some(image),
        ..Default::default()
    };
    let quad = MeshData::plane(2.0, 2.0).unwrap();
    let skinned = quad
        .clone()
        .with_skinning(vec![[0; 4]; 4], vec![[1.0, 0.0, 0.0, 0.0]; 4])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.0, 1.0, 0.0]; 4],
            ..Default::default()
        }])
        .unwrap();
    let posed = attach(&mut stage, "posed", skinned, textured);
    let mut bindings = stage.node_bindings(posed).to_vec();
    bindings[0].skin_index = Some(0);
    stage.restore_node_bindings(posed, bindings).unwrap();
    stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));

    let shader = stage.register_shader(CustomShaderSource::new(
        "mine",
        "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
    ));
    let custom = Material {
        shading_model: ShadingModel::CustomShader(shader),
        ..Default::default()
    };
    attach(&mut stage, "custom", quad.clone(), custom);
    let matcap = Material {
        matcap_texture: Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap())),
        ..Default::default()
    };
    attach(&mut stage, "matcap", quad, matcap);
    stage.set_node_layer_mask(plain, 1);
    stage.layer_mask = 1;
    let hdr = vec![0.5; 4 * 2 * 3];
    stage.environment = Some(IblData::from_equirectangular_hdr(4, 2, hdr, 1.0).unwrap());
    stage.debug_lines.push(DebugLineBatch::default());

    assert_eq!(
        left_out(&stage),
        "layers nodes[0], textures materials[1], skinning nodes[1], morph_targets nodes[1], \
         shading_model materials[2], textures materials[3], environment_image stage, debug_lines stage, layers stage"
    );
    // The rest pose equals a built-in shape once the skin is gone.
    let document = SceneDocument::from_stage(&stage, camera()).unwrap();
    assert_eq!(document.nodes[1].primitive.as_deref(), Some("plane"));
    assert!(document.meshes.is_empty() && document.sky.is_none());
}

fn left_out(stage: &Stage) -> String {
    let (_, all) = SceneDocument::from_stage_with_left_out(stage, camera()).unwrap();
    let all: Vec<_> = all
        .iter()
        .map(|l| format!("{} {}", l.code, l.path))
        .collect();
    all.join(", ")
}

#[test]
fn hand_written_meshes_need_only_positions() {
    let scene = r#"{"nodes":[{"mesh":0},{"mesh":1},{"mesh":2}],"meshes":[
        {"positions":[0,0,0, 1,0,0, 0,1,0]},
        {"topology":"lines","positions":[0,0,0, 1,0,0],"indices":[1,0],"colors":[1,0,0,1, 0,1,0,1]},
        {"positions":[]}]}"#;
    let document = SceneDocument::from_json(scene).unwrap();
    let [triangle, line, empty] = &document.meshes[..] else {
        panic!("{} meshes", document.meshes.len());
    };
    assert_eq!(triangle.indices(), [0, 1, 2]);
    assert!(triangle.vertices().iter().all(|v| v.normal == Vec3::Z));
    assert_eq!(
        (line.topology(), line.indices()),
        (Topology::LineList, &[1, 0][..])
    );
    assert_eq!(line.colors().unwrap()[1], [0.0, 1.0, 0.0, 1.0]);
    assert!(empty.vertices().is_empty());
    let json = document.to_json().unwrap();
    assert_eq!(SceneDocument::from_json(&json).unwrap(), document);
    document.into_stage().unwrap();
}

#[test]
fn invalid_meshes_are_errors_that_name_the_field() {
    let p = r#""positions":[0,0,0, 1,0,0, 0,1,0]"#;
    for (mesh, message) in [
        ("{}".into(), "missing field `meshes[0].positions`"),
        (
            r#"{"positions":null}"#.into(),
            "`meshes[0].positions` is null",
        ),
        (
            r#"{"positions":[1,2]}"#.into(),
            "`meshes[0].positions` has 2 numbers, expected 3 per",
        ),
        (
            r#"{"positions":[0,"x",0]}"#.into(),
            "`meshes[0].positions[1]` is a string",
        ),
        (
            r#"{"positions":[0,[],0]}"#.into(),
            "`meshes[0].positions[1]` is a list",
        ),
        (
            r#"{"positions":[0,1e39,0]}"#.into(),
            "`meshes[0].positions[1]` is 1e39, expected",
        ),
        (
            format!(r#"{{{p},"indices":[0,1,3]}}"#),
            "`meshes[0].indices[2]` is 3, but the mesh has 3",
        ),
        (
            format!(r#"{{{p},"indices":[0,1,4294967296]}}"#),
            "`meshes[0].indices[2]` is 4294967296",
        ),
        (
            format!(r#"{{{p},"indices":[0,-1,2]}}"#),
            "`meshes[0].indices[1]` is -1.0, expected a whole",
        ),
        (
            format!(r#"{{{p},"indices":[0,1.5,2]}}"#),
            "`meshes[0].indices[1]` is 1.5, expected a whole",
        ),
        (
            format!(r#"{{{p},"indices":[0,1]}}"#),
            "`meshes[0].indices` has 2 entries, but triangles",
        ),
        (
            format!(r#"{{{p},"topology":"fan"}}"#),
            "`meshes[0].topology` is `fan`",
        ),
        (
            format!(r#"{{{p},"normals":[0,0,1]}}"#),
            "`meshes[0].normals` has 1 entries, but the mesh",
        ),
        (
            format!(r#"{{{p},"uvs":[]}}"#),
            "`meshes[0].uvs` has 0 entries",
        ),
        (
            format!(r#"{{{p},"uvs1":[0,0]}}"#),
            "`meshes[0].uvs1` has 1 entries",
        ),
        (
            format!(r#"{{{p},"colors":[1,1,1]}}"#),
            "`meshes[0].colors` has 3 numbers, expected 4",
        ),
        (
            format!(r#"{{{p},"tangents":[1,0,0,1]}}"#),
            "`meshes[0].tangents` has 1 entries",
        ),
        (format!(r#"{{{p},"normal":[]}}"#), "did you mean `normals`?"),
    ] {
        let scene = format!(r#"{{"meshes":[{mesh}],"nodes":[{{"mesh":0}}]}}"#);
        let error = SceneDocument::from_json(&scene).unwrap_err().to_string();
        assert!(error.contains(message), "{mesh}: {error}");
    }
    for (node, message) in [
        (
            r#"{"mesh":1}"#,
            "nodes[0].mesh is 1, but the scene has 1 meshes",
        ),
        (
            r#"{"mesh":0,"primitive":"box"}"#,
            "nodes[0] has both `primitive` and `mesh`",
        ),
    ] {
        let scene = format!(r#"{{"meshes":[{{"positions":[]}}],"nodes":[{node}]}}"#);
        let error = SceneDocument::from_json(&scene).unwrap().into_stage();
        let error = error.err().unwrap().to_string();
        assert!(error.contains(message), "{node}: {error}");
    }
}

#[test]
fn lights_are_optional_and_checked() {
    let lights = |scene: &str| {
        let (stage, _) = SceneDocument::from_json(scene)
            .unwrap()
            .into_stage()
            .unwrap();
        (
            stage.lights.hemisphere,
            stage.lights.environment,
            stage.environment,
        )
    };
    let default = Stage::default().lights;
    let short = lights(r#"{"nodes":[]}"#);
    assert_eq!(short, (default.hemisphere, default.environment, None));
    let none = lights(r#"{"nodes":[],"hemisphere":null,"environment":null}"#);
    assert_eq!(none, (None, None, None));
    let (hemisphere, _, sky) = lights(r#"{"nodes":[],"hemisphere":{"intensity":2},"sky":{}}"#);
    assert_eq!(hemisphere.unwrap().intensity, 2.0);
    assert_eq!(sky, Some(IblData::procedural_studio(1.0)));

    let dark = r#"{"nodes":[],"sky":{"zenith":[0,-1,0]}}"#;
    let error = SceneDocument::from_json(dark)
        .unwrap()
        .into_stage()
        .err()
        .unwrap();
    assert!(error.to_string().contains("environment.zenith"), "{error}");
}

#[test]
fn hand_written_lights_and_shading() {
    let scene = r#"{"nodes":[],
        "points":[{}, {"cast_shadow":{}}],
        "spots":[{"cast_shadow":{"near":0.5}}, {"cast_shadow":null}, {"cast_shadow":{"bias":0.1}}],
        "rects":[{"rotation":[1,0,0,0],"width":2}],
        "materials":[{"shading":"toon"}, {"shading":"toon","toon_steps":255}, {"shading":"matcap"},
            {"shading":"normal"}, {"shading":"depth"}, {"shading":"unlit"}, {"shading":"physical"},
            {"specular":0.5,"specular_color":[2,1,0],"anisotropy":0.7,"anisotropy_rotation":-1}]}"#;
    let document = SceneDocument::from_json(scene).unwrap();
    let json = document.to_json().unwrap();
    assert_eq!(SceneDocument::from_json(&json).unwrap(), document);

    let (stage, _) = document.into_stage().unwrap();
    let shadow = |light, near, bias| LightShadow { light, near, bias };
    assert_eq!(stage.lights.point_shadows, [shadow(1, 0.1, 0.0)]);
    let spots = [shadow(0, 0.5, 0.0), shadow(2, 0.1, 0.1)];
    assert_eq!(stage.lights.spot_shadows, spots);
    let expected = RectAreaLight {
        orientation: Quat::new(0.0, 1.0, 0.0, 0.0),
        width: 2.0,
        ..Default::default()
    };
    assert_eq!(stage.lights.rects, [expected]);

    let materials: Vec<Material> = document
        .materials
        .iter()
        .map(|m| m.to_material().unwrap())
        .collect();
    let models: Vec<_> = materials.iter().map(|m| m.shading_model).collect();
    assert_eq!(
        models,
        [
            ShadingModel::Toon { steps: 3 },
            ShadingModel::Toon { steps: 255 },
            ShadingModel::Matcap,
            ShadingModel::Normal,
            ShadingModel::Depth,
            ShadingModel::Unlit,
            ShadingModel::Physical,
            ShadingModel::Standard,
        ]
    );
    let brushed = &materials[7];
    assert_eq!(brushed.specular, 0.5);
    assert_eq!(brushed.specular_color, [2.0, 1.0, 0.0]);
    assert_eq!(
        (brushed.anisotropy, brushed.anisotropy_rotation),
        (0.7, -1.0)
    );
}

#[test]
fn wrong_lights_shading_and_files_are_located() {
    let texture = |file: &str| {
        let texture = format!(r#"{{"file":{file}}}"#);
        format!(r#""materials":[{{}},{{"normal_texture":{texture}}}]"#)
    };
    let refused = |file: &str| {
        let message = "expected a relative path inside the folder of the scene file";
        (texture(file), message)
    };
    let lamp = r#"{"cast_shadow":{}}"#;
    for (fields, message) in [
        (
            format!(r#""spots":[{}]"#, [lamp; 5].join(",")),
            "`spots[4].cast_shadow` is one too many, at most 4 spots can cast shadows",
        ),
        (
            format!(r#""points":[{{}},{lamp},{{}},{lamp},{lamp}]"#),
            "`points[4].cast_shadow` is one too many, at most 2 points can cast shadows",
        ),
        (
            r#""points":[{"cast_shadow":true}]"#.into(),
            "`points[0].cast_shadow` is true or false, expected an object",
        ),
        (
            r#""spots":[{"cast_shadow":{"nera":1}}]"#.into(),
            "unknown field `spots[0].cast_shadow.nera`, did you mean `near`?",
        ),
        (
            r#""materials":[{"shading":"tooon"}]"#.into(),
            "`materials[0].shading` is `tooon`, expected one of standard, physical, unlit, toon",
        ),
        (
            r#""materials":[{"shading":"toon","unlit":true}]"#.into(),
            "`materials[0]` has `shading` and also `unlit` or `physical`",
        ),
        (
            r#""materials":[{"toon_steps":1.5}]"#.into(),
            "`materials[0].toon_steps` is 1.5, expected a whole number",
        ),
        (
            r#""materials":[{"normal_texture":{}}]"#.into(),
            "missing field `materials[0].normal_texture.file`",
        ),
        (
            r#""materials":[{"normal_texture":"a.png"}]"#.into(),
            "`materials[0].normal_texture` is a string, expected an object",
        ),
        (
            r#""materials":[{"matcap_texture":{"file":"a.png","scale":[2,2]}}]"#.into(),
            "unknown field `materials[0].matcap_texture.scale`",
        ),
        refused(r#""/etc/logo.png""#),
        refused(r#""../logo.png""#),
        refused(r#""a/../../logo.png""#),
        refused(r#""a\\logo.png""#),
        refused(r#""C:/logo.png""#),
        refused(r#""https://example.com/logo.png""#),
        refused(r#""data:image/png;base64,AAAA""#),
        refused(r#""a//b.png""#),
        refused(r#""a\u0000.png""#),
        refused(r#""""#),
    ] {
        let scene = format!(r#"{{"nodes":[],{fields}}}"#);
        let error = SceneDocument::from_json(&scene).unwrap_err().to_string();
        assert!(error.contains(message), "{fields}: {error}");
    }
    for (steps, value) in [("0", "is 0"), ("256", "is 256")] {
        let scene =
            format!(r#"{{"nodes":[],"materials":[{{"shading":"toon","toon_steps":{steps}}}]}}"#);
        let error = SceneDocument::from_json(&scene).unwrap().into_stage();
        let error = error.err().unwrap().to_string();
        assert!(
            error.starts_with("materials[0]: ") && error.contains(value),
            "{error}"
        );
        assert!(error.ends_with("a whole number from 1 to 255"), "{error}");
    }
}

/// The document refuses exactly what the renderer refuses.
#[test]
fn as_many_shadows_as_the_renderer_takes_are_accepted() {
    let lamps = |n| [r#"{"cast_shadow":{}}"#].repeat(n).join(",");
    let scene = format!(
        r#"{{"nodes":[{{"primitive":"box"}}],"spots":[{}],"points":[{}]}}"#,
        lamps(4),
        lamps(2)
    );
    let (mut stage, camera) = SceneDocument::from_json(&scene)
        .unwrap()
        .into_stage()
        .unwrap();
    render(&stage, camera, [0.0; 4]);
    let view_projection = camera.view_projection_matrix().unwrap();
    let refused = |stage: &Stage| stage.frame(view_projection, camera.eye()).is_err();
    stage.lights.spot_shadows.push(LightShadow::default());
    assert!(refused(&stage));
    stage.lights.spot_shadows.pop();
    stage.lights.point_shadows.push(LightShadow::default());
    assert!(refused(&stage));
    stage.lights.point_shadows.pop();

    let mut document = SceneDocument::from_stage(&stage, camera).unwrap();
    document.spot_shadows[0].light = 7;
    let error = document.to_json().unwrap_err().to_string();
    assert!(
        error.contains("`spots` must name existing lights"),
        "{error}"
    );
}

#[cfg(feature = "assets")]
#[test]
fn image_files_fill_every_slot() {
    let slots = [
        "base_color_texture",
        "normal_texture",
        "metallic_roughness_texture",
        "occlusion_texture",
        "emissive_texture",
    ];
    let uv = r#""offset":[0.5,0.25],"scale":[2,3],"rotation":1"#;
    let textures: Vec<String> = slots
        .iter()
        .map(|slot| format!(r#""{slot}":{{"file":"{slot}.png",{uv}}}"#))
        .collect();
    let scene = format!(
        r#"{{"nodes":[{{"primitive":"plane","material":0}}],"materials":[
            {{{},"matcap_texture":{{"file":"img/ball one.png"}}}},
            {{"base_color_texture":{{"file":"./normal_texture.png"}},
              "normal_texture":{{"file":"normal_texture.png"}}}}]}}"#,
        textures.join(",")
    );
    let document = SceneDocument::from_json(&scene).unwrap();
    let json = document.to_json().unwrap();
    assert_eq!(SceneDocument::from_json(&json).unwrap(), document);

    // One gray level per file, by length of its name.
    let png = |file: &str| {
        let gray = file.len() as u8;
        tria::render::encode_png(1, 1, &[gray, gray, gray, 255]).unwrap()
    };
    let mut asked = Vec::new();
    let (stage, camera) = document
        .into_stage_with(|file| {
            asked.push(file.to_owned());
            Some(png(file))
        })
        .unwrap();
    // The normal map of the second material is the one of the first.
    let mut expected: Vec<String> = slots.iter().map(|slot| format!("{slot}.png")).collect();
    expected.extend(["img/ball one.png", "./normal_texture.png"].map(String::from));
    assert_eq!(asked, expected);
    assert_eq!(stage.textures.len(), 7);

    let node = stage.scene.roots()[0];
    let material = stage.materials.get(stage.node_bindings(node)[0].material);
    let m = material.unwrap();
    let transform = tria::render::TextureTransform {
        offset: [0.5, 0.25],
        scale: [2.0, 3.0],
        rotation: 1.0,
    };
    for (slot, texture, uv, encoding) in [
        (slots[0], &m.texture, m.base_color_uv, ColorSpace::Srgb),
        (slots[1], &m.normal_texture, m.normal_uv, ColorSpace::Linear),
        (
            slots[2],
            &m.metallic_roughness_texture,
            m.metallic_roughness_uv,
            ColorSpace::Linear,
        ),
        (
            slots[3],
            &m.occlusion_texture,
            m.occlusion_uv,
            ColorSpace::Linear,
        ),
        (
            slots[4],
            &m.emissive_texture,
            m.emissive_uv,
            ColorSpace::Srgb,
        ),
    ] {
        let texture = texture.as_ref().unwrap();
        assert_eq!(usize::from(texture.rgba()[0]), slot.len() + 4, "{slot}");
        assert_eq!((uv, texture.color_space()), (transform, encoding), "{slot}");
    }
    let matcap = m.matcap_texture.as_ref().unwrap();
    assert_eq!(matcap.rgba()[0], 16);
    assert_eq!(matcap.color_space(), ColorSpace::Srgb);

    let (_, left_out) = SceneDocument::from_stage_with_left_out(&stage, camera).unwrap();
    assert_eq!(left_out[0].code, "textures");

    let place = "`materials[0].base_color_texture.file` names `base_color_texture.png`, which";
    let text = |result: Result<_, SerializeError>| result.err().unwrap().to_string();
    for (error, reason) in [
        (text(document.into_stage()), "needs a reader"),
        (text(document.into_stage_with(|_| None)), "was not found"),
        (
            text(document.into_stage_with(|_| Some(vec![1; 9]))),
            "cannot be used",
        ),
    ] {
        let expected = format!("image error: {place} {reason}");
        assert!(error.starts_with(&expected), "{error}");
    }
}

/// The file was written by the version before `meshes`, `hemisphere`, `environment` and `sky`.
#[test]
fn older_files_keep_their_bytes() {
    let saved = include_str!("scene_v1.json").trim();
    let document = SceneDocument::from_json(saved).unwrap();
    assert_eq!(document.to_json().unwrap(), saved);
}

#[test]
fn a_document_that_could_not_be_read_again_is_not_written() {
    let count = MAX_JSON_BYTES / 20;
    let positions = vec![Vec3::new(0.123_456_7, 0.234_567_8, 0.345_678_9); count];
    let mut document = SceneDocument::from_json(r#"{"nodes":[]}"#).unwrap();
    document.meshes.push(Arc::new(
        MeshData::from_positions(positions, Vec::new()).unwrap(),
    ));
    let error = document.to_json().unwrap_err();
    assert!(matches!(error, SerializeError::LimitExceeded(_)), "{error}");
}
