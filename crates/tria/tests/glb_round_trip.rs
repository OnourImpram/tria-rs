//! Whatever the GLB export returns has to open again with our own importer and mean the same.
#![cfg(feature = "assets")]

use std::{
    f32::consts::{FRAC_PI_2, FRAC_PI_4},
    sync::Arc,
};

use tria::{
    animation::{Clip, Interpolation, Skin, Track},
    export::{ExportError, GlbExport},
    geometry::{MeshError, MorphTarget, Topology, Vertex},
    prelude::*,
    render::{DirectionalLight, LightingRig, PointLight, SpotLight, TextureTransform},
};

/// Xorshift, so every run builds the same stages.
struct Random(u64);

impl Random {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }

    fn below(&mut self, n: usize) -> usize {
        (self.next() >> 20) as usize % n
    }

    fn chance(&mut self, one_in: usize) -> bool {
        self.below(one_in) == 0
    }

    fn unit(&mut self) -> f32 {
        (self.next() >> 40) as f32 / (1_u32 << 24) as f32
    }

    fn between(&mut self, low: f32, high: f32) -> f32 {
        low + (high - low) * self.unit()
    }

    fn pick(&mut self, values: &[f32]) -> f32 {
        values[self.below(values.len())]
    }

    fn vector(&mut self, reach: f32) -> Vec3 {
        let mut part = || self.between(-reach, reach);
        Vec3::new(part(), part(), part())
    }

    /// Any size a normal or direction may come in, up to where its length overflows.
    fn direction(&mut self) -> Vec3 {
        let size = self.pick(&[1.0, 1.0, 1.0, 0.3, 7.0, 1e-30, 1e25, 3e38]);
        self.vector(1.0).try_normalize().unwrap_or(Vec3::X) * size
    }

    fn color(&mut self) -> [f32; 3] {
        [(); 3].map(|()| self.unit())
    }
}

/// Numbers that some field, somewhere, cannot hold.
const HOSTILE: [f32; 12] = [
    f32::NAN,
    f32::INFINITY,
    f32::NEG_INFINITY,
    -1.0,
    -0.0,
    0.0,
    1e-45,
    1.000_000_1,
    FRAC_PI_2,
    3.0,
    f32::MAX,
    f32::MIN,
];

fn uv_transform(r: &mut Random) -> TextureTransform {
    if r.chance(2) {
        return TextureTransform::default();
    }
    TextureTransform {
        offset: [r.between(-2.0, 2.0), r.between(-2.0, 2.0)],
        scale: [r.between(-3.0, 3.0), r.between(0.0, 3.0)],
        rotation: r.between(-7.0, 7.0),
    }
}

fn material(r: &mut Random) -> Material {
    let [red, green, blue] = r.color();
    let mut texture = || {
        let pixels = (0..24).map(|_| r.next() as u8).collect();
        let modes = [
            AddressMode::Repeat,
            AddressMode::MirrorRepeat,
            AddressMode::ClampToEdge,
        ];
        let (u, v) = (modes[r.below(3)], modes[r.below(3)]);
        let texture = Texture::new(3, 2, pixels).unwrap();
        r.chance(3).then(|| texture.with_address_modes(u, v).into())
    };
    let maps = [(); 5].map(|()| texture());
    let [base, normal, metal, occlusion, glow] = maps;
    Material {
        base_color: [red, green, blue, r.pick(&[1.0, 1.0, 0.5, 0.0])],
        metallic: r.pick(&[0.0, 1.0, 0.4]),
        roughness: r.unit(),
        emissive: [r.pick(&[0.0, 0.5, 40.0]), 0.0, r.pick(&[0.0, 1e-20, 1.0])],
        emissive_strength: r.pick(&[1.0, 0.0, 12.5, 1e30]),
        unlit: r.chance(5),
        texture: base,
        normal_texture: normal,
        normal_scale: r.pick(&[1.0, 0.0, 2.5]),
        metallic_roughness_texture: metal,
        occlusion_texture: occlusion,
        occlusion_strength: r.unit(),
        emissive_texture: glow,
        base_color_uv: uv_transform(r),
        normal_uv: uv_transform(r),
        metallic_roughness_uv: uv_transform(r),
        occlusion_uv: uv_transform(r),
        emissive_uv: uv_transform(r),
        alpha_cutoff: r.chance(4).then(|| r.unit()),
        blend: r.chance(4),
        clearcoat: r.pick(&[0.0, 1.0, 0.3]),
        clearcoat_roughness: r.unit(),
        sheen_color: r.color(),
        sheen_roughness: r.unit(),
        iridescence: r.pick(&[0.0, 0.7]),
        iridescence_ior: r.between(1.0, 3.0),
        iridescence_thickness: r.pick(&[0.0, 50.0, 900.0]),
        ior: r.pick(&[1.5, 1.0, 2.4, 1e10]),
        specular: r.pick(&[1.0, 0.0, 0.3]),
        specular_color: [r.pick(&[1.0, 0.0, 7.5]), 1.0, r.pick(&[1.0, 0.2])],
        anisotropy: r.pick(&[0.0, 1.0, 0.6]),
        anisotropy_rotation: r.between(-7.0, 7.0),
        transmission: r.pick(&[0.0, 0.0, 0.8]),
        double_sided: r.chance(2),
        ..Default::default()
    }
}

// The original random generator deliberately draws all material combinations.
// The glTF unlit extension excludes the physical extensions, and the writer's
// documented R100 boundary denies active transmission and flat emission that
// would require emissive-strength. Keep this test-side oracle independent of
// the writer, and never consume an extra random number to make a draw legal.
fn unlit_wire_conflict(m: &Material, topology: Topology) -> Option<&'static str> {
    // This fixture authors the legacy unlit flag; the shading model is Standard.
    assert_eq!(m.unlit, m.is_unlit());
    if !m.unlit {
        return None;
    }
    if m.transmission > 0.0 {
        return Some("transmission");
    }
    let [red, green, blue] = m.emissive;
    let bound = red.max(green).max(blue).max(1.0);
    let needs_strength =
        (red > 0.0 || green > 0.0 || blue > 0.0) && m.emissive_strength * bound != 1.0;
    if matches!(topology, Topology::LineList | Topology::PointList) && needs_strength {
        return Some("emissive_strength");
    }
    None
}

fn unlit_wire_projection(m: &Material) -> Material {
    assert!(m.unlit);
    let [red, green, blue] = m.emissive;
    let bound = red.max(green).max(blue).max(1.0);
    let d = Material::default();
    Material {
        // glTF core fallback factors remain; incompatible dormant extension
        // parameters are absent from the file, not changed in the live input.
        emissive: [red / bound, green / bound, blue / bound],
        emissive_strength: 1.0,
        clearcoat: d.clearcoat,
        clearcoat_roughness: d.clearcoat_roughness,
        sheen_color: d.sheen_color,
        sheen_roughness: d.sheen_roughness,
        iridescence: d.iridescence,
        iridescence_ior: d.iridescence_ior,
        iridescence_thickness: d.iridescence_thickness,
        ior: d.ior,
        specular: d.specular,
        specular_color: d.specular_color,
        anisotropy: d.anisotropy,
        anisotropy_rotation: d.anisotropy_rotation,
        transmission: d.transmission,
        ..m.clone()
    }
}

fn valid_wire_material(mut m: Material, topology: Topology) -> Material {
    if unlit_wire_conflict(&m, topology).is_some() {
        // Retain active physical values on a physical material, rather than
        // silently dropping them or skipping this seed.
        m.unlit = false;
        m
    } else if m.unlit {
        unlit_wire_projection(&m)
    } else {
        m
    }
}

#[derive(Clone, Copy)]
enum MaterialDomain {
    ValidWire,
    OriginalMix,
}

fn mesh(r: &mut Random) -> MeshData {
    let topology = [
        Topology::TriangleList,
        Topology::TriangleList,
        Topology::LineList,
        Topology::PointList,
    ][r.below(4)];
    let count = 3 + r.below(20);
    // Edges beyond 1e19 make a normal computed in f32 overflow.
    let size = r.pick(&[1.0, 1.0, 100.0, 1e-20, 1e25, 1e30]);
    let normals = r.below(4);
    let vertices: Vec<Vertex> = (0..count)
        .map(|_| Vertex {
            position: r.vector(1.0) * size,
            normal: match normals {
                0 => Vec3::ZERO,
                1 if r.chance(3) => Vec3::ZERO,
                2 => r.vector(1.0).try_normalize().unwrap_or(Vec3::Y),
                _ => r.direction(),
            },
            uv: [r.between(-4.0, 4.0), r.unit()],
        })
        .collect();
    let per = [3, 2, 1][match topology {
        Topology::TriangleList => 0,
        Topology::LineList => 1,
        Topology::PointList => 2,
    }];
    let indices = (0..per * (1 + r.below(12)))
        .map(|_| r.below(count) as u32)
        .collect();
    let mut mesh = MeshData::from_vertices_with_topology(vertices, indices, topology).unwrap();
    if r.chance(2) {
        let colors = (0..count).map(|_| [r.unit(), r.unit(), 1.0, r.unit()]);
        mesh.set_colors(Some(colors.collect())).unwrap();
    }
    if r.chance(2) {
        let uv1 = (0..count).map(|_| [r.unit(), r.unit()]);
        mesh.set_uv1(Some(uv1.collect())).unwrap();
    }
    if r.chance(2) {
        let tangents = (0..count).map(|_| {
            let t = r.direction();
            [t.x, t.y, t.z, r.pick(&[1.0, -1.0, 0.0, 5.0])]
        });
        mesh.set_tangents(Some(tangents.collect())).unwrap();
    }
    mesh
}

fn deltas(r: &mut Random, count: usize) -> Vec<[f32; 3]> {
    if r.chance(3) {
        return Vec::new();
    }
    (0..count).map(|_| r.vector(0.5).to_array()).collect()
}

struct Case {
    stage: Stage,
    skins: Vec<(NodeId, Skin)>,
    clips: Vec<Clip>,
}

impl Case {
    fn export(&self) -> Result<Vec<u8>, ExportError> {
        let mut export = GlbExport::new(&self.stage);
        for (node, skin) in &self.skins {
            export = export.skin(*node, skin);
        }
        for clip in &self.clips {
            export = export.clip(clip);
        }
        export.to_bytes()
    }
}

/// Generate the same geometry, transforms, attachments, lights, clips, and random
/// material draws in both domains. ValidWire prepares representable materials.
fn case(r: &mut Random, domain: MaterialDomain) -> Case {
    let mut stage = Stage::default();
    // A skin at rest multiplies matrices that cancel out, which needs moderate numbers.
    let calm = r.chance(3);
    let mut nodes = Vec::new();
    for i in 0..1 + r.below(8) {
        let mut node = Node::new(format!("node \"{i}\" ü"));
        let t = node.transform_mut();
        t.set_translation(r.vector(1.0) * if calm { 1.0 } else { r.pick(&[0.0, 1.0, 1e6]) });
        let [w, x, y, z] = [(); 4].map(|()| r.between(-1.0, 1.0));
        // Any length turns the same way, and the renderers accept them all.
        let length = r.pick(&[1.0, 0.2, 1.05, 40.0, 1e-25, 1e30]);
        t.set_rotation(Quat::new(w * length, x * length, y * length, z * length));
        t.set_scale(Vec3::new(
            r.pick(&[1.0, 2.0, -1.0, if calm { 1.0 } else { 0.01 }]),
            r.pick(&[1.0, 0.5, if calm { 1.0 } else { 1e3 }]),
            1.0,
        ));
        let parent = (!nodes.is_empty() && r.chance(2)).then(|| nodes[r.below(nodes.len())]);
        nodes.push(match parent {
            Some(parent) => stage.scene.add_child(parent, node).unwrap(),
            None => stage.scene.add_root(node).unwrap(),
        });
    }
    let mut skins = Vec::new();
    for &node in &nodes {
        let targets = if r.chance(3) { 1 + r.below(3) } else { 0 };
        let skinned = calm && r.chance(2);
        for _ in 0..r.below(3) {
            let mut shape = mesh(r);
            if skinned {
                shape = MeshData::uv_sphere(1.0, 5, 4).unwrap();
            }
            let count = shape.vertices().len();
            let morphs = (0..targets).map(|_| MorphTarget {
                name: None,
                position_deltas: deltas(r, count),
                normal_deltas: deltas(r, count),
                tangent_deltas: deltas(r, count),
            });
            // Offsets next to normals of 1e-30 overflow, which is not legal.
            let tiny = |v: &Vertex| v.normal != Vec3::ZERO && v.normal.length() < 1e-20;
            if !shape.vertices().iter().any(tiny) {
                shape.set_morph_targets(morphs.collect()).unwrap();
            } else if targets > 0 {
                continue;
            }
            if skinned || r.chance(4) {
                let joints = (0..count).map(|_| [(); 4].map(|()| r.below(nodes.len()) as u16));
                let joints = joints.collect();
                let weights = (0..count).map(|_| [r.between(0.1, 9.0), r.unit(), 0.0, r.unit()]);
                shape = shape.with_skinning(joints, weights.collect()).unwrap();
            }
            let topology = shape.topology();
            let mesh = stage.meshes.insert(shape);
            let drawn = material(r);
            let drawn = match domain {
                MaterialDomain::ValidWire => valid_wire_material(drawn, topology),
                MaterialDomain::OriginalMix => drawn,
            };
            let material = stage.materials.insert(drawn);
            stage.attach(node, mesh, material).unwrap();
        }
        if targets > 0 {
            // Fewer weights than targets, or more, is fine.
            let weights = (0..r.below(5)).map(|_| r.between(-1.0, 2.0)).collect();
            stage.set_node_morph_weights(node, weights);
        }
        if skinned && let Ok(skin) = Skin::bind(&stage.scene, node, nodes.clone()) {
            skins.push((node, skin));
        }
    }
    if r.chance(2) {
        stage.lights.sun = Some(Sun {
            direction: r.direction(),
            color: [r.between(0.0, 9.0), 0.0, r.pick(&[0.0, 1e30])],
        });
    }
    for _ in 0..r.below(3) {
        stage.lights.directionals.push(DirectionalLight {
            direction: r.direction(),
            color: r.color(),
            intensity: r.pick(&[0.0, 1.0, 5e4]),
        });
    }
    for _ in 0..r.below(3) {
        stage.lights.points.push(PointLight {
            position: r.vector(50.0),
            color: [r.pick(&[0.0, 3.0]), 0.0, r.pick(&[0.0, 0.2])],
            intensity: r.pick(&[0.0, 1.0, 5e4, 1e37]),
            range: r.pick(&[1e-40, 0.5, 100.0, f32::MAX]),
        });
    }
    for _ in 0..r.below(3) {
        stage.lights.spots.push(SpotLight {
            position: r.vector(50.0),
            direction: r.direction(),
            color: r.color(),
            intensity: r.pick(&[0.0, 1.0, 5e4]),
            range: r.pick(&[0.5, 100.0]),
            inner_angle: r.pick(&[0.0, 0.2, FRAC_PI_4, FRAC_PI_2, 3.0]),
            outer_angle: r.pick(&[1e-45, 0.2, FRAC_PI_4, FRAC_PI_2]),
        });
    }
    let mut clips = Vec::new();
    if r.chance(3) {
        let target = nodes[r.below(nodes.len())];
        let keys = 1 + r.below(3);
        let times: Vec<f32> = (0..keys).map(|k| k as f32 * 0.5).collect();
        let turns = (0..3 * keys).map(|_| Quat::new(5.0, r.unit(), r.unit(), 0.0));
        let turns = turns.collect();
        let spline = Interpolation::CubicSpline;
        let turn = Track::rotation(target, times.clone(), turns, spline).unwrap();
        let moves = (0..keys).map(|_| r.vector(1e6)).collect();
        let slide = Track::translation(target, times, moves, Interpolation::Linear).unwrap();
        clips.push(Clip::new("clip", vec![turn, slide]).unwrap());
    }
    Case {
        stage,
        skins,
        clips,
    }
}

fn near(a: f32, b: f32) -> bool {
    a == b || (a - b).abs() <= 2e-5 * a.abs().max(b.abs()).max(1e-3)
}

fn all_near<const N: usize>(a: [f32; N], b: [f32; N], what: &str) {
    assert!(
        a.iter().zip(b).all(|(a, b)| near(*a, b)),
        "{what}: {a:?} became {b:?}"
    );
}

fn same_way(a: Vec3, b: Vec3, limit: f32, what: &str) {
    let (a, b) = (a.try_normalize().unwrap(), b.try_normalize().unwrap());
    assert!((a - b).length() < limit, "{what}: {a:?} became {b:?}");
}

fn compare(case: &Case, back: &Imported, unlit_wire: bool) {
    let (stage, copy) = (&case.stage, &back.stage);
    let mut order = Vec::new();
    let world = stage.scene.world_nodes().unwrap();
    order.extend(world.iter().map(|n| n.id));
    for (id, twin) in order.iter().zip(&back.nodes) {
        let twin = twin.unwrap();
        let (node, new) = (
            stage.scene.node(*id).unwrap(),
            copy.scene.node(twin).unwrap(),
        );
        assert_eq!(node.name(), new.name());
        let (t, u) = (node.transform(), new.transform());
        assert_eq!(t.translation(), u.translation());
        assert_eq!(t.scale(), u.scale());
        let (p, q) = (t.rotation().try_normalize().unwrap(), u.rotation());
        assert!(p.dot(q) > 1.0 - 1e-5, "{p:?} became {q:?}");

        let (old, new) = (stage.node_bindings(*id), copy.node_bindings(twin));
        assert_eq!(old.len(), new.len());
        let weights = stage.node_morph_weights(*id).unwrap_or(&[]);
        let skinned = case.skins.iter().any(|(node, _)| node == id);
        for (old, new) in old.iter().zip(new) {
            let before = stage.materials.get(old.material).unwrap();
            let after = copy.materials.get(new.material).unwrap();
            if unlit_wire && before.unlit {
                // Only the original mixed-domain test expects the documented
                // dormant extension projection. All other comparisons stay strict.
                same_material(&unlit_wire_projection(before), after);
            } else {
                same_material(before, after);
            }
            same_mesh(
                stage.meshes.get(old.mesh).unwrap(),
                copy.meshes.get(new.mesh).unwrap(),
                weights,
                skinned,
            );
        }
    }
    let (rig, new) = (&stage.lights, &copy.lights);
    // The first directional light of a file is the sun.
    let all = |rig: &LightingRig, sun: Option<Sun>| {
        let more = rig.directionals.iter().map(|l| (l.direction, l.radiance()));
        sun.map(|s| (s.direction, s.color))
            .into_iter()
            .chain(more)
            .collect::<Vec<_>>()
    };
    let old = all(rig, rig.sun);
    let new_sun = new.sun.filter(|_| !old.is_empty());
    let copies = all(new, new_sun);
    assert_eq!(old.len(), copies.len());
    for ((direction, color), (new_direction, new_color)) in old.into_iter().zip(copies) {
        same_way(direction, new_direction, 3e-3, "directional light");
        all_near(color, new_color, "directional color");
    }
    assert_eq!(rig.points.len(), new.points.len());
    for (a, b) in rig.points.iter().zip(&new.points) {
        all_near(a.position.to_array(), b.position.to_array(), "point");
        let shine = |l: &PointLight| l.color.map(|c| c * l.intensity);
        all_near(shine(a), shine(b), "point color");
        assert_eq!(a.range, b.range);
    }
    assert_eq!(rig.spots.len(), new.spots.len());
    for (a, b) in rig.spots.iter().zip(&new.spots) {
        all_near(a.position.to_array(), b.position.to_array(), "spot");
        same_way(a.direction, b.direction, 3e-3, "spot");
        let shine = |l: &SpotLight| l.color.map(|c| c * l.intensity);
        all_near(shine(a), shine(b), "spot color");
        assert!(b.inner_angle < b.outer_angle && f64::from(b.outer_angle) <= FRAC_PI_2_F64);
        assert!(near(a.outer_angle, b.outer_angle));
        assert!(near(a.inner_angle.min(a.outer_angle), b.inner_angle));
        assert_eq!(a.range, b.range);
    }
    assert_eq!(back.motion.clips().count(), case.clips.len());
}

const FRAC_PI_2_F64: f64 = std::f64::consts::FRAC_PI_2;

fn same_mesh(a: &MeshData, b: &MeshData, weights: &[f32], skinned: bool) {
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.indices().len(), b.indices().len());
    let bounds = a.bounds().unwrap();
    let size = bounds.min().length().max(bounds.max().length()).max(1.0);
    let has_normals = a.vertices().iter().any(|v| v.normal != Vec3::ZERO);
    // Without normals an importer splits the vertices, so compare corner by corner.
    for (&i, &j) in a.indices().iter().zip(b.indices()) {
        let (i, j) = (i as usize, j as usize);
        let (v, w) = (a.vertices()[i], b.vertices()[j]);
        let mut position = v.position;
        for (weight, target) in weights.iter().zip(a.morph_targets()) {
            if let Some([x, y, z]) = target.position_deltas.get(i) {
                position += Vec3::new(*x, *y, *z) * *weight;
            }
        }
        // A rest pose is the product of two matrices that only nearly cancel out.
        let slack = if skinned { 1e-2 } else { 1e-5 } * size;
        let off = (position - w.position).to_array();
        assert!(
            off.iter().all(|d| d.abs() <= slack),
            "{position:?} became {:?}",
            w.position
        );
        if has_normals && v.normal != Vec3::ZERO && weights.is_empty() && !skinned {
            same_way(v.normal, w.normal, 1e-4, "normal");
        }
        assert_eq!(v.uv, w.uv);
        if !skinned {
            assert_eq!(a.uv1().map(|s| s[i]), b.uv1().map(|s| s[j]));
            assert_eq!(a.colors().map(|s| s[i]), b.colors().map(|s| s[j]));
        }
    }
}

fn same_material(a: &Material, b: &Material) {
    assert_eq!(a.transparent(), b.transparent());
    assert_eq!(a.is_unlit(), b.is_unlit());
    assert_eq!(a.double_sided, b.double_sided);
    assert_eq!(a.alpha_cutoff.is_some(), b.alpha_cutoff.is_some());
    all_near(a.base_color, b.base_color, "base color");
    let glow = |m: &Material| m.emissive.map(|c| c * m.emissive_strength);
    all_near(glow(a), glow(b), "emissive");
    all_near(a.sheen_color, b.sheen_color, "sheen");
    all_near(a.specular_color, b.specular_color, "specular color");
    let on = |strength: f32, value: f32| if strength > 0.0 { value } else { 0.0 };
    let factors = |m: &Material| {
        [
            m.metallic,
            m.roughness,
            m.clearcoat,
            on(m.clearcoat, m.clearcoat_roughness),
            on(m.sheen_color[0], m.sheen_roughness),
            m.iridescence,
            on(m.iridescence, m.iridescence_ior),
            on(m.iridescence, m.iridescence_thickness),
            m.ior,
            m.specular,
            m.anisotropy,
            on(m.anisotropy, m.anisotropy_rotation),
            m.transmission,
            m.alpha_cutoff.unwrap_or(0.0),
        ]
    };
    all_near(factors(a), factors(b), "factors");
    for (a, b, uv, new) in [
        (&a.texture, &b.texture, a.base_color_uv, b.base_color_uv),
        (
            &a.normal_texture,
            &b.normal_texture,
            a.normal_uv,
            b.normal_uv,
        ),
        (
            &a.occlusion_texture,
            &b.occlusion_texture,
            a.occlusion_uv,
            b.occlusion_uv,
        ),
        (
            &a.emissive_texture,
            &b.emissive_texture,
            a.emissive_uv,
            b.emissive_uv,
        ),
    ] {
        assert_eq!(a.is_some(), b.is_some());
        if let (Some(a), Some(b)) = (a, b) {
            assert_eq!((a.width(), a.height()), (b.width(), b.height()));
            assert_eq!(a.address_modes(), b.address_modes());
            assert_eq!(uv, new);
            // The slots of glTF have a color space each, so the bytes may have to change.
            let color = |t: &Texture| -> Vec<f32> {
                let srgb = t.color_space() == ColorSpace::Srgb;
                let pixels = t.rgba().iter().enumerate().filter(|(i, _)| i % 4 != 3);
                let value = |(_, v): (usize, &u8)| f32::from(*v) / 255.0;
                let light = |v: f32| {
                    if srgb {
                        Color::from_srgb(v, v, v, 1.0).r
                    } else {
                        v
                    }
                };
                pixels.map(value).map(light).collect()
            };
            let off = color(a)
                .into_iter()
                .zip(color(b))
                .map(|(a, b)| (a - b).abs());
            assert!(off.fold(0.0, f32::max) < 0.005);
            if a.color_space() == b.color_space() {
                assert_eq!(color(a), color(b));
            }
        }
    }
}

#[test]
fn varied_stages_come_back_the_same() {
    let (mut skins, mut clips, mut lights, mut meshes) = (0, 0, 0, 0);
    for seed in 1..=600 {
        let case = case(
            &mut Random(0x9e37_79b9_7f4a_7c15_u64.wrapping_mul(seed) | 1),
            MaterialDomain::ValidWire,
        );
        let bytes = case.export().unwrap_or_else(|e| panic!("seed {seed}: {e}"));
        let back = Imported::glb(&bytes).unwrap_or_else(|e| panic!("seed {seed}: {e}"));
        println!("seed {seed}");
        compare(&case, &back, false);
        skins += case.skins.len();
        clips += case.clips.len();
        lights += case.stage.lights.points.len() + case.stage.lights.spots.len();
        meshes += case.stage.meshes.len();
    }
    // The stages are only a proof when they hold something.
    assert!(skins > 100 && clips > 100 && lights > 500 && meshes > 1000);
}

// Separately run every original seed, with material bytes and RNG untouched.
// Expected denials are derived from the original draws, before export. The
// generated stage has visible nodes/nonempty meshes; its preorder is stable.
// Accepted mixed scenes still compare every old geometric, transform, light,
// clip, texture and material assertion against the legal unlit wire defaults.
#[test]
fn original_mixed_material_stages_have_explicit_unlit_wire_boundaries() {
    let (mut transmission, mut emissive, mut accepted) = (0, 0, 0);
    let (mut accepted_unlit, mut accepted_physical) = (0, 0);
    for seed in 1..=600 {
        let start = 0x9e37_79b9_7f4a_7c15_u64.wrapping_mul(seed) | 1;
        let mut raw_rng = Random(start);
        let raw = case(&mut raw_rng, MaterialDomain::OriginalMix);
        let mut legal_rng = Random(start);
        let _legal = case(&mut legal_rng, MaterialDomain::ValidWire);
        assert_eq!(raw_rng.0, legal_rng.0, "seed {seed}: RNG changed");
        let stage = &raw.stage;
        let mut expected = None;
        let (mut unlit, mut physical) = (0, 0);
        for item in stage.scene.world_nodes().unwrap() {
            for binding in stage.node_bindings(item.id) {
                let m = stage.materials.get(binding.material).unwrap();
                let mesh = stage.meshes.get(binding.mesh).unwrap();
                assert!(!mesh.indices().is_empty());
                if m.unlit {
                    unlit += 1;
                } else {
                    physical += 1;
                }
                if let Some(field) = unlit_wire_conflict(m, mesh.topology())
                    && expected.is_none()
                {
                    let node = stage.scene.node(item.id).unwrap().name().to_owned();
                    expected = Some((node, field));
                }
            }
        }
        match expected {
            Some((node, field)) => {
                let reason = match field {
                    "transmission" => {
                        transmission += 1;
                        "cannot be represented together with KHR_materials_unlit"
                    }
                    "emissive_strength" => {
                        emissive += 1;
                        "cannot preserve a line or point's emissive contribution with KHR_materials_unlit"
                    }
                    _ => panic!("seed {seed}: unexpected oracle field {field}"),
                };
                assert_eq!(
                    raw.export().err(),
                    Some(ExportError::Invalid {
                        node,
                        field,
                        reason: reason.to_owned(),
                    }),
                    "seed {seed}: expected typed material denial",
                );
            }
            None => {
                let bytes = raw.export().unwrap_or_else(|e| panic!("seed {seed}: {e}"));
                let back = Imported::glb(&bytes).unwrap_or_else(|e| panic!("seed {seed}: {e}"));
                compare(&raw, &back, true);
                accepted += 1;
                accepted_unlit += unlit;
                accepted_physical += physical;
            }
        }
    }
    assert_eq!(transmission + emissive + accepted, 600);
    assert!(transmission > 0 && emissive > 0 && accepted_unlit > 0 && accepted_physical > 0);
    println!(
        "original material seeds: transmission {transmission}, emissive {emissive}, accepted {accepted} (unlit {accepted_unlit}, physical {accepted_physical})"
    );
}

/// One field of a valid stage gets a value it may not be able to hold.
fn spoil(case: &mut Case, r: &mut Random) -> Result<(), MeshError> {
    let bad = r.pick(&HOSTILE);
    let stage = &mut case.stage;
    let roots = stage.scene.roots().to_vec();
    let node = roots[r.below(roots.len())];
    let point = PointLight {
        position: Vec3::ZERO,
        color: [1.0; 3],
        intensity: 1.0,
        range: 1.0,
    };
    let spot = SpotLight {
        position: Vec3::ZERO,
        direction: Vec3::X,
        color: [1.0; 3],
        intensity: 1.0,
        range: 1.0,
        inner_angle: 0.1,
        outer_angle: 0.2,
    };
    let rig = &mut stage.lights;
    let mut plain = Material::default();
    let mut shape = MeshData::uv_sphere(1.0, 5, 4).unwrap();
    let count = shape.vertices().len();
    match r.below(16) {
        0 => rig.points.push(PointLight {
            range: bad,
            ..point
        }),
        1 => rig.points.push(PointLight {
            intensity: bad,
            color: [r.pick(&HOSTILE); 3],
            ..point
        }),
        2 => rig.spots.push(SpotLight {
            inner_angle: bad,
            outer_angle: r.pick(&HOSTILE),
            ..spot
        }),
        3 => rig.spots.push(SpotLight {
            direction: Vec3::new(bad, 0.0, r.pick(&HOSTILE)),
            range: r.pick(&HOSTILE),
            ..spot
        }),
        4 => {
            rig.sun = Some(Sun {
                direction: Vec3::Y * bad,
                color: [1.0, bad, 1.0],
            })
        }
        5 => rig.points.push(PointLight {
            position: Vec3::X * bad,
            ..point
        }),
        n @ 6..=8 => {
            let mut node = stage.scene.node_mut(node).unwrap();
            let t = node.transform_mut();
            match n {
                6 => t.set_translation(Vec3::Y * bad),
                7 => t.set_scale(Vec3::new(1.0, bad, r.pick(&HOSTILE))),
                _ => t.set_rotation(Quat::new(bad, 0.0, r.pick(&HOSTILE), 0.0)),
            }
        }
        n => {
            match n {
                9 => {
                    plain.roughness = bad.clamp(0.0, 1.0);
                    plain.specular_color = [r.pick(&HOSTILE).abs(); 3];
                    plain.anisotropy = 0.5;
                    plain.anisotropy_rotation = bad;
                }
                10 => {
                    plain.emissive = [bad; 3];
                    plain.emissive_strength = r.pick(&HOSTILE);
                }
                11 => {
                    plain.base_color_uv.scale = [bad; 2];
                    plain.texture = Some(Texture::new(1, 1, vec![9; 4]).unwrap().into());
                }
                12 if bad.is_finite() => shape.set_colors(Some(vec![[bad; 4]; count])).unwrap(),
                13 if bad.is_finite() => {
                    let targets = vec![MorphTarget {
                        position_deltas: vec![[bad; 3]; count],
                        normal_deltas: vec![[bad; 3]; count],
                        ..Default::default()
                    }];
                    shape.set_morph_targets(targets).unwrap();
                    stage.set_node_morph_weights(node, vec![r.pick(&HOSTILE)]);
                }
                14 if bad.is_finite() => {
                    let attempted = shape.with_skinning(
                        vec![[7, 0, 0, 7]; count],
                        vec![[bad, 0.0, 0.0, bad]; count],
                    );
                    if bad < 0.0 || !(bad + bad).is_finite() {
                        // The geometry API now rejects these invalid totals
                        // before export. Count only the expected named error;
                        // other errors or unexpected acceptance still fail.
                        assert_eq!(attempted.unwrap_err(), MeshError::InvalidSkinWeights);
                        return Err(MeshError::InvalidSkinWeights);
                    }
                    shape = attempted.expect("valid nonnegative finite weight total");
                }
                _ => {}
            }
            let mesh = stage.meshes.insert(shape);
            let material = stage.materials.insert(plain);
            stage.attach(node, mesh, material).unwrap();
            if n >= 14 {
                // Case 15 binds a skin to meshes that may lack joints and weights.
                if let Ok(skin) = Skin::bind(&stage.scene, node, roots) {
                    case.skins.retain(|(id, _)| *id != node);
                    case.skins.push((node, skin));
                }
            }
        }
    }
    Ok(())
}

#[test]
fn a_bad_value_is_either_named_or_written_in_a_valid_form() {
    let (mut named, mut written, mut rejected_at_ingestion) = (0, 0, 0);
    for seed in 1..=3000 {
        let mut r = Random(0x9e37_79b9_7f4a_7c15_u64.wrapping_mul(seed) | 1);
        let mut case = case(&mut r, MaterialDomain::ValidWire);
        if let Err(error) = spoil(&mut case, &mut r) {
            assert_eq!(error, MeshError::InvalidSkinWeights);
            assert!(error.to_string().contains("skin weights"));
            rejected_at_ingestion += 1;
            continue;
        }
        match case.export() {
            Ok(bytes) => {
                Imported::glb(&bytes).unwrap_or_else(|e| panic!("seed {seed}: {e}"));
                written += 1;
            }
            Err(ExportError::Invalid {
                node,
                field,
                reason,
            }) => {
                assert!(!node.is_empty() && !field.is_empty() && !reason.is_empty());
                named += 1;
            }
            Err(other) => panic!("seed {seed}: {other}"),
        }
    }
    assert!(
        named > 500 && written > 500 && rejected_at_ingestion > 0,
        "export rejected {named}, written {written}, ingestion rejected {rejected_at_ingestion}"
    );
    println!(
        "hostile GLB seeds: export rejected {named}, valid write/read {written}, named ingestion rejection {rejected_at_ingestion}"
    );
}

fn with_light(edit: impl FnOnce(&mut Stage)) -> Result<Imported, ExportError> {
    let mut stage = Stage::default();
    edit(&mut stage);
    let bytes = GlbExport::new(&stage).to_bytes()?;
    Ok(Imported::glb(&bytes).unwrap_or_else(|e| panic!("own file rejected: {e}")))
}

const SPOT: SpotLight = SpotLight {
    position: Vec3::ZERO,
    direction: Vec3::X,
    color: [1.0; 3],
    intensity: 2.0,
    range: 5.0,
    inner_angle: 0.5,
    outer_angle: 0.5,
};

#[test]
fn light_errors_name_the_light_the_field_and_the_limit() {
    for (light, text) in [
        (
            SpotLight { range: 0.0, ..SPOT },
            "cannot export `lights.spots[0]`: `range` is 0, expected a finite number above 0",
        ),
        (
            SpotLight {
                intensity: -1.0,
                ..SPOT
            },
            "cannot export `lights.spots[0]`: `intensity` is -1, expected a finite number that \
             is 0 or more",
        ),
        (
            SpotLight {
                outer_angle: 2.0,
                ..SPOT
            },
            "cannot export `lights.spots[0]`: `outer_angle` is 2, expected an angle above 0 and \
             at most half of pi",
        ),
        (
            SpotLight {
                direction: Vec3::ZERO,
                ..SPOT
            },
            "cannot export `lights.spots[0]`: `direction` must be a finite vector that is not zero",
        ),
    ] {
        let error = with_light(|s| s.lights.spots.push(light)).err().unwrap();
        assert_eq!(error.to_string(), text);
    }
}

#[test]
fn a_hard_spot_edge_and_a_right_angle_stay_within_the_rules() {
    let light = SpotLight {
        inner_angle: FRAC_PI_2,
        outer_angle: FRAC_PI_2,
        ..SPOT
    };
    let back = with_light(|s| s.lights.spots.push(light)).unwrap();
    let new = back.stage.lights.spots[0];
    // The limit is half of pi itself, which lies below the f32 constant.
    assert!(new.inner_angle < new.outer_angle);
    assert!(f64::from(new.outer_angle) <= FRAC_PI_2_F64);
}

#[test]
fn a_node_that_cannot_be_placed_is_named() {
    let mut stage = Stage::default();
    let mut node = Node::new("crate");
    node.transform_mut()
        .set_rotation(Quat::new(0.0, 0.0, 0.0, 0.0));
    stage.scene.add_root(node).unwrap();
    let error = GlbExport::new(&stage).to_bytes().unwrap_err();
    assert_eq!(
        error.to_string(),
        "cannot export `crate`: `rotation` must be a finite quaternion that is not zero"
    );
}

#[test]
fn a_mesh_without_normals_opens_at_any_size() {
    let mut stage = Stage::default();
    let node = stage.scene.add_root(Node::new("huge")).unwrap();
    let corner = |x, y| Vertex {
        position: Vec3::new(x, y, 0.0),
        normal: Vec3::ZERO,
        uv: [0.0; 2],
    };
    let corners = vec![corner(0.0, 0.0), corner(1e30, 0.0), corner(0.0, 1e30)];
    let mesh = MeshData::from_vertices(corners, vec![0, 1, 2]).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material::default());
    stage.attach(node, mesh, material).unwrap();
    let back = Imported::glb(&GlbExport::new(&stage).to_bytes().unwrap()).unwrap();
    let binding = back.stage.node_bindings(back.nodes[0].unwrap())[0];
    let mesh = back.stage.meshes.get(binding.mesh).unwrap();
    assert!(mesh.vertices().iter().all(|v| v.normal == Vec3::Z));
}

#[test]
fn joints_of_a_skin_share_a_root() {
    let mut stage = Stage::default();
    let ids = ["body", "left", "right"].map(|n| stage.scene.add_root(Node::new(n)).unwrap());
    let mesh = MeshData::plane(1.0, 1.0).unwrap();
    let count = mesh.vertices().len();
    let weights = vec![[1.0, 1.0, 2.0, 0.0]; count];
    let mesh = mesh
        .with_skinning(vec![[1, 0, 1, 9]; count], weights)
        .unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material::default());
    stage.attach(ids[0], mesh, material).unwrap();
    let skin = Skin::bind(&stage.scene, ids[0], ids[1..].to_vec()).unwrap();
    let bytes = GlbExport::new(&stage)
        .skin(ids[0], &skin)
        .to_bytes()
        .unwrap();
    let asset = tria::assets::load_glb(&bytes).unwrap();
    assert_eq!(asset.scenes[0].roots.len(), 1);
    // A joint counts once per vertex, its weights add up, and unused slots hold 0.
    let influence = asset.meshes[0].primitives[0].influences.as_ref().unwrap()[0];
    assert_eq!(influence.joints, [1, 0, 0, 0]);
    assert_eq!(influence.weights, [0.75, 0.25, 0.0, 0.0]);
    Imported::glb(&bytes).unwrap();
}

/// A plane that fills the image, in the colors of `material`.
fn picture(stage: &Stage) -> Vec<[u8; 4]> {
    let camera = PerspectiveCamera::new(Vec3::Z * 2.5, Vec3::ZERO, Vec3::Y, 0.8, 1.0, 0.1, 50.0);
    let camera = camera.unwrap();
    let vp = camera.view_projection_matrix().unwrap();
    let mut image = SoftwareFramebuffer::new(64, 64).unwrap();
    image
        .render(&stage.frame(vp, camera.eye()).unwrap())
        .unwrap();
    image.pixels().to_vec()
}

fn painted(material: Material) -> Stage {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(MeshData::plane(2.0, 2.0).unwrap());
    let material = stage.materials.insert(material);
    let node = stage.scene.add_root(Node::new("wall")).unwrap();
    stage.attach(node, mesh, material).unwrap();
    stage
}

/// Largest difference of a channel after export and import.
fn change(stage: &Stage) -> u8 {
    let bytes = GlbExport::new(stage).to_bytes().unwrap();
    let mut back = Imported::glb(&bytes).unwrap().stage;
    back.lights = stage.lights.clone();
    let (before, after) = (picture(stage), picture(&back));
    let pairs = before.as_flattened().iter().zip(after.as_flattened());
    pairs.map(|(a, b)| a.abs_diff(*b)).max().unwrap()
}

#[test]
fn a_texture_transform_moves_its_own_map_and_no_other() {
    let turned = TextureTransform {
        offset: [0.25, 0.1],
        scale: [3.0, 2.0],
        rotation: 0.4,
    };
    let texels = (0..64).map(|i: u32| {
        if i % 4 == 3 {
            255
        } else {
            (i * 37 % 200 + 30) as u8
        }
    });
    let color = Arc::new(Texture::new(4, 4, texels.collect()).unwrap());
    let plain = Texture::new(4, 4, color.rgba().to_vec()).unwrap();
    let data = Arc::new(plain.with_color_space(ColorSpace::Linear));
    for slot in 0..6 {
        let uv = |own: usize| {
            if slot == own || slot == 5 {
                turned
            } else {
                Default::default()
            }
        };
        let stage = painted(Material {
            texture: Some(color.clone()),
            base_color_uv: uv(0),
            normal_texture: Some(data.clone()),
            normal_uv: uv(1),
            metallic: 1.0,
            metallic_roughness_texture: Some(data.clone()),
            metallic_roughness_uv: uv(2),
            occlusion_texture: Some(data.clone()),
            occlusion_uv: uv(3),
            emissive: [0.5; 3],
            emissive_texture: Some(color.clone()),
            emissive_uv: uv(4),
            ..Default::default()
        });
        assert!(change(&stage) <= 1, "slot {slot}: {}", change(&stage));
    }
}

#[test]
fn images_are_written_in_the_color_space_of_their_slot() {
    let gray = |space| {
        let texture = Texture::new(1, 1, vec![128, 128, 128, 255]).unwrap();
        Some(Arc::new(texture.with_color_space(space)))
    };
    let color = painted(Material {
        texture: gray(ColorSpace::Linear),
        unlit: true,
        ..Default::default()
    });
    assert_eq!(picture(&color)[2080][0], 188);
    assert!(change(&color) <= 1, "{}", change(&color));
    // One image can serve two slots that read it in different ways.
    let shared = gray(ColorSpace::Srgb);
    let both = painted(Material {
        texture: shared.clone(),
        metallic: 1.0,
        metallic_roughness_texture: shared,
        ..Default::default()
    });
    assert!(change(&both) <= 1, "{}", change(&both));
}
