//! Every lighter variant of the lit shader against the full one, on the same device.
use super::*;
use crate::pbr_variants::BUILT;
use tria_geometry::{MeshData, compute_tangents};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    CsmSettings, DirectionalLight, Draw, EnvironmentLighting, Fog, HemisphereLight, IblData,
    InstanceBatch, InstanceSet, Material, PointLight, ShadingModel, Texture,
};
use tria_scene::{Node, NodeId, Scene, Transform};

const SIZE: u32 = 72;

fn node() -> NodeId {
    Scene::new().add_root(Node::new("shape")).unwrap()
}

fn with_tangents(mesh: MeshData) -> MeshData {
    let tangents = compute_tangents(&mesh);
    let tangents = tangents.iter().map(|t| [t.x, t.y, t.z, t.w]).collect();
    mesh.with_tangents(tangents).unwrap()
}

fn map(seed: u32) -> Option<Arc<Texture>> {
    let texels = (0..8 * 8_u32).flat_map(|i| {
        let v = (i * 37 + seed * 91) % 251;
        [
            v as u8,
            (v * 3 % 200 + 40) as u8,
            255 - (v / 3) as u8,
            (v + 4) as u8,
        ]
    });
    Some(Arc::new(Texture::new(8, 8, texels.collect()).unwrap()))
}

fn materials() -> Vec<(&'static str, Material)> {
    let base = Material {
        base_color: [0.8, 0.45, 0.2, 1.0],
        metallic: 0.3,
        roughness: 0.4,
        ..Material::default()
    };
    let with = |change: fn(&mut Material)| {
        let mut material = base.clone();
        change(&mut material);
        material
    };
    vec![
        ("plain", base.clone()),
        ("double sided", with(|m| m.double_sided = true)),
        ("base map", with(|m| m.texture = map(1))),
        ("normal map", with(|m| m.normal_texture = map(2))),
        (
            "surface maps",
            with(|m| {
                m.metallic_roughness_texture = map(3);
                m.occlusion_texture = map(4);
                m.metallic = 1.0;
                m.roughness = 1.0;
            }),
        ),
        (
            "emissive map",
            with(|m| {
                m.emissive_texture = map(5);
                m.emissive = [0.5, 0.2, 0.9];
            }),
        ),
        (
            "mask",
            with(|m| {
                m.texture = map(1);
                m.alpha_cutoff = Some(0.5);
            }),
        ),
        (
            "all maps",
            with(|m| {
                m.texture = map(1);
                m.normal_texture = map(2);
                m.metallic_roughness_texture = map(3);
                m.occlusion_texture = map(4);
                m.emissive_texture = map(5);
                m.emissive = [0.3; 3];
            }),
        ),
        (
            "unlit map",
            with(|m| {
                m.unlit = true;
                m.texture = map(6);
            }),
        ),
        ("clearcoat", with(|m| m.clearcoat = 0.8)),
        (
            "sheen",
            with(|m| {
                m.sheen_color = [0.4, 0.1, 0.6];
                m.sheen_roughness = 0.3;
            }),
        ),
        ("iridescence", with(|m| m.iridescence = 0.7)),
        ("anisotropy", with(|m| m.anisotropy = 0.6)),
        ("glass index", with(|m| m.ior = 1.9)),
        ("specular", with(|m| m.specular_color = [0.2, 0.9, 0.4])),
        (
            "physical",
            with(|m| m.shading_model = ShadingModel::Physical),
        ),
        (
            "toon",
            with(|m| m.shading_model = ShadingModel::Toon { steps: 3 }),
        ),
        ("normals", with(|m| m.shading_model = ShadingModel::Normal)),
        ("blend", with(|m| m.base_color[3] = 0.5)),
        ("transmission", with(|m| m.transmission = 0.6)),
    ]
}

fn frame() -> Frame {
    let eye = Vec3::new(0.4, 0.9, 3.1);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.9, 1.0, 0.1, 20.0).unwrap();
    Frame::new_with_camera(view, projection, eye)
}

/// One light setup and what it does to a frame.
type Lights = (&'static str, fn(&mut Frame));

const LIGHTS: [Lights; 10] = [
    ("sun", |_| {}),
    ("sun shadow", |f| f.csm = Some(CsmSettings::default())),
    ("environment", |f| {
        f.environment = Some(IblData::procedural_studio(1.0))
    }),
    ("lamps", |f| {
        f.lights.points = vec![PointLight {
            position: Vec3::new(1.0, 1.5, 1.5),
            color: [1.0, 0.7, 0.3],
            intensity: 6.0,
            range: 9.0,
        }];
        f.lights.directionals = vec![DirectionalLight {
            direction: Vec3::new(-1.0, 0.2, 0.5),
            ..Default::default()
        }];
    }),
    ("fog", |f| {
        f.lights.fog = Fog::Linear {
            color: [0.5, 0.6, 0.7],
            near: 1.0,
            far: 6.0,
        };
    }),
    ("one shadow map", |f| {
        f.csm = Some(CsmSettings {
            cascade_count: 1,
            ..CsmSettings::default()
        });
    }),
    ("sky and ground", |f| {
        f.lights.hemisphere = Some(HemisphereLight {
            sky_color: [0.3, 0.5, 0.9],
            ground_color: [0.4, 0.3, 0.1],
            intensity: 0.8,
        });
    }),
    ("probe", |f| {
        f.lights.environment = Some(EnvironmentLighting::studio(3.0));
    }),
    ("probe without a sun", |f| {
        f.lights.environment = Some(EnvironmentLighting::studio(3.0));
        f.lights.sun = None;
    }),
    ("parallel camera", |f| {
        let eye = Vec3::new(0.4, 0.9, 3.1);
        let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
        let projection = Mat4::orthographic_rh_zo(-1.6, 1.6, -1.6, 1.6, 0.1, 20.0).unwrap();
        *f = Frame::new_with_camera(view, projection, eye);
    }),
];

fn compare(gpu: &mut Renderer, frame: &Frame, what: &str) {
    gpu.force_full_lit = true;
    let full = gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba;
    gpu.force_full_lit = false;
    let light = gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba;
    let largest = full.iter().zip(&light).map(|(a, b)| a.abs_diff(*b)).max();
    let differ = full.iter().zip(&light).filter(|(a, b)| a != b).count();
    assert!(
        largest.unwrap() <= 1 && differ * 100 <= full.len(),
        "{what}: {differ} of {} values differ by up to {largest:?}",
        full.len()
    );
    let lit = light.as_chunks::<4>().0.iter();
    assert!(
        lit.filter(|p| p[..3].iter().any(|v| *v > 40)).count() > 200,
        "{what}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn lighter_variants_draw_the_same_picture() {
    let meshes = [
        MeshData::uv_sphere(0.9, 24, 16).unwrap(),
        with_tangents(MeshData::cuboid(1.2, 1.2, 1.2).unwrap()),
    ]
    .map(Arc::new);
    for (force_tier1, sample_count) in [(false, 1), (false, 4), (true, 1)] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for (lights, change) in LIGHTS {
            for (name, material) in materials() {
                let material = Arc::new(material);
                let mut frame = frame();
                change(&mut frame);
                for (i, mesh) in meshes.iter().enumerate() {
                    let place = Vec3::new(i as f32 * 1.6 - 0.8, 0.0, 0.0);
                    let model = Mat4::from_translation(place)
                        .mul_mat4(Mat4::from_scale(Vec3::new(1.0, 0.8, 1.1)));
                    let draw = Draw::new(node(), mesh.clone(), material.clone(), model);
                    frame.draws.push(draw.unwrap());
                }
                let what = format!("{lights}, {name}, tier 1 {force_tier1}, {sample_count}x");
                compare(&mut gpu, &frame, &what);
            }
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_batch_of_unlike_materials_gets_every_part_that_one_of_them_needs() {
    let mesh = Arc::new(MeshData::uv_sphere(0.45, 20, 12).unwrap());
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let mut frame = frame();
        // All without a texture, so they share one draw call.
        let alike = materials().into_iter().filter(|(_, m)| {
            !m.transparent()
                && m.texture.is_none()
                && m.normal_texture.is_none()
                && m.metallic_roughness_texture.is_none()
                && m.emissive_texture.is_none()
        });
        let mut alike: Vec<_> = alike.map(|(_, m)| m).collect();
        alike.push(Material {
            unlit: true,
            ..Material::default()
        });
        let count = alike.len();
        for (i, material) in alike.into_iter().enumerate() {
            let place = Vec3::new((i % 4) as f32 * 0.8 - 1.2, (i / 4) as f32 * 0.8 - 0.9, 0.0);
            let model = Mat4::from_translation(place);
            let draw = Draw::new(node(), mesh.clone(), Arc::new(material), model).unwrap();
            frame.draws.push(draw);
        }
        compare(&mut gpu, &frame, "mixed batch");
        let stats = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().stats;
        assert_eq!((stats.instances, stats.color_draws), (count as u32, 2));
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn copies_draw_like_a_draw_for_each_in_one_call() {
    let mesh = Arc::new(MeshData::cuboid(0.5, 0.5, 0.5).unwrap());
    let packed: Vec<f32> = (0..40)
        .flat_map(|i| {
            let f = i as f32;
            let place = [
                (f * 0.7).sin() * 1.3,
                (f * 1.3).cos() * 1.1,
                (f * 0.4).sin(),
            ];
            let turn = [(f * 0.3).sin(), 0.4, 0.2, (f * 0.3).cos()];
            let size = [0.5 + 0.02 * f, 0.7, 0.4];
            place.into_iter().chain(turn).chain(size)
        })
        .collect();
    let colors: Vec<_> = (0..40)
        .map(|i| [(i % 4) as f32 / 3.0, 0.6, (i % 7) as f32 / 6.0])
        .collect();
    let turned = Mat4::from_translation(Vec3::new(0.1, 0.0, -0.2))
        .mul_mat4(Mat4::from_scale(Vec3::new(1.2, 0.9, 1.0)));
    for (force_tier1, tint, model) in [
        (false, false, Mat4::IDENTITY),
        (false, true, turned),
        (true, false, turned),
        (true, true, Mat4::IDENTITY),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let mut set = InstanceSet::from_transforms(&packed).unwrap();
        if tint {
            set.set_colors(Some(&colors)).unwrap();
        }
        let material = Arc::new(Material::default());
        let mut batched = frame();
        batched.csm = Some(CsmSettings::default());
        batched.instance_batches.push(InstanceBatch::new(
            Draw::new(node(), mesh.clone(), material, model).unwrap(),
            Arc::new(set),
        ));
        let mut single = batched.clone();
        single.expand_instances().unwrap();
        assert_eq!((single.draws.len(), single.instance_batches.len()), (40, 0));

        let one = gpu.render_to_rgba(&batched, SIZE, SIZE).unwrap();
        let many = gpu.render_to_rgba(&single, SIZE, SIZE).unwrap();
        assert_eq!((one.stats.instances, many.stats.instances), (40, 40));
        assert_eq!(one.stats.triangles, many.stats.triangles);
        assert_eq!(one.stats.color_draws, 1);
        let differ = one.rgba.iter().zip(&many.rgba);
        let differ = differ.filter(|(a, b)| a.abs_diff(**b) > 2).count();
        assert!(
            differ <= 12,
            "tier 1 {force_tier1}, tint {tint}: {differ} values differ"
        );
        compare(&mut gpu, &batched, "copies");
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn pipelines_wait_for_the_scene_that_needs_them() {
    let mut gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
    assert!(gpu.pipelines.lit.built().is_empty());
    assert!(!gpu.pipelines.splats.is_built() && !gpu.pipelines.bloom_up.is_built());
    let mesh = Arc::new(MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
    let mut frame = frame();
    let draw = Draw::new(node(), mesh, Arc::new(Material::default()), Mat4::IDENTITY).unwrap();
    frame.draws.push(draw);
    gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
    gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
    let built = gpu.pipelines.lit.built();
    assert_eq!(built.len(), 1);
    assert_eq!(built[0].1, Parts::LIT.with(Parts::SUN));
    assert!(!gpu.pipelines.splats.is_built() && !gpu.pipelines.pbr_lines.full.is_built());
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_changed_copy_shows_like_in_a_renderer_that_never_saw_the_old_one() {
    let mesh = Arc::new(MeshData::cuboid(0.1, 0.1, 0.1).unwrap());
    for force_tier1 in [false, true] {
        let open = || {
            pollster::block_on(Renderer::headless(Options {
                sample_count: 1,
                force_tier1,
                ..Default::default()
            }))
            .unwrap()
        };
        let mut kept = open();
        // On WebGL2 a row of the table holds 204.8 copies, so these reach over several.
        let mut places: Vec<[f32; 10]> = (0..700)
            .map(|i| {
                let (x, y) = ((i % 30) as f32, (i / 30) as f32);
                let place = [x * 0.1 - 1.5, y * 0.1 - 1.1];
                [place[0], place[1], 0.0, 0.0, 0.0, 0.0, 1.0, 0.8, 0.8, 0.8]
            })
            .collect();
        type Change = fn(&mut Vec<[f32; 10]>);
        let steps: [(&str, Change); 7] = [
            ("first", |_| {}),
            ("the same", |_| {}),
            ("one in the middle", |p| p[430][2] = 1.0),
            ("the first and the last", |p| {
                p[0][2] = 1.0;
                p[699][2] = 1.0;
            }),
            ("fewer", |p| p.truncate(333)),
            ("one more", |p| {
                p.push([1.2, 1.1, 0.5, 0.0, 0.0, 0.0, 1.0, 2.0, 2.0, 2.0])
            }),
            ("many more", |p| {
                let more: Vec<_> = p
                    .iter()
                    .map(|v| {
                        let mut v = *v;
                        v[1] = -v[1];
                        v[2] += 0.3;
                        v
                    })
                    .collect();
                (0..4).for_each(|_| p.extend(&more));
            }),
        ];
        for (name, change) in steps {
            change(&mut places);
            let mut frame = frame();
            frame.instance_batches.push(InstanceBatch::new(
                Draw::new(node(), mesh.clone(), Arc::default(), Mat4::IDENTITY).unwrap(),
                Arc::new(InstanceSet::from_transforms(&places.concat()).unwrap()),
            ));
            let after = kept.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
            let fresh = open().render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
            assert!(after == fresh, "{name}, tier 1 {force_tier1}");
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn still_lines_and_points_draw_the_same_with_the_short_pipeline() {
    let vertex = |i: u32| {
        let turn = i as f32 * 2.399_963;
        let r = (i as f32 / 900.0).sqrt() * 1.3;
        [r * turn.cos(), r * turn.sin(), (i % 7) as f32 * 0.1 - 0.3]
    };
    let mesh = |topology, alpha: fn(u32) -> f32| {
        let positions = (0..900).map(vertex).map(Vec3::from_array);
        let vertices = positions.map(|position| tria_geometry::Vertex {
            position,
            normal: Vec3::Z,
            uv: [0.25, 0.5],
        });
        let colors = (0..900).map(|i| [(i % 5) as f32 * 0.25, 0.8, (i % 3) as f32 * 0.4, alpha(i)]);
        let mesh =
            MeshData::from_vertices_with_topology(vertices.collect(), (0..900).collect(), topology);
        Arc::new(mesh.unwrap().with_colors(colors.collect()).unwrap())
    };
    let varying: fn(u32) -> f32 = |i| (i % 4) as f32 * 0.33;
    let base = Material {
        base_color: [0.9, 0.7, 0.8, 0.9],
        emissive: [0.05, 0.1, 0.0],
        unlit: true,
        ..Material::default()
    };
    let masked = Material {
        alpha_cutoff: Some(0.5),
        ..base.clone()
    };
    let opaque = Material {
        base_color: [0.9, 0.7, 0.8, 1.0],
        ..base.clone()
    };
    for (force_tier1, sample_count) in [(false, 1), (false, 4), (true, 1)] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for topology in [
            tria_geometry::Topology::PointList,
            tria_geometry::Topology::LineList,
        ] {
            for (name, material, alpha) in [
                ("opaque", &opaque, (|_| 1.0) as fn(u32) -> f32),
                ("blended", &base, varying),
                ("masked", &masked, varying),
            ] {
                let mut frame = frame();
                let model = Mat4::from_scale(Vec3::new(1.0, 0.8, 1.1));
                let mesh = mesh(topology, alpha);
                let draw = Draw::new(node(), mesh, Arc::new(material.clone()), model);
                frame.draws.push(draw.unwrap());
                let what = format!("{topology:?} {name}, tier 1 {force_tier1}, {sample_count}x");
                compare(&mut gpu, &frame, &what);
            }
        }
        let pipes = &gpu.pipelines;
        assert!(pipes.pbr_points.still.is_built() && pipes.pbr_lines.still.is_built());
        assert!(pipes.pbr_points_transparent.still.is_built());
        assert!(pipes.pbr_lines_transparent.still.is_built());
    }
}

/// A mesh that brings every stream with neutral values draws like one that brings none, whatever
/// it consists of, and whichever of the streams the pipeline of its material takes.
#[test]
#[ignore = "requires WebGPU adapter"]
fn streams_that_say_nothing_change_no_picture() {
    use tria_geometry::{MorphTarget, Topology};
    let ball = MeshData::uv_sphere(0.9, 24, 12).unwrap();
    let count = ball.vertices().len();
    let shape = |topology, every: bool, morph: bool| {
        let (vertices, indices) = (ball.vertices().to_vec(), ball.indices().to_vec());
        let uvs = vertices.iter().map(|vertex| vertex.uv).collect();
        let mut mesh = MeshData::from_vertices_with_topology(vertices, indices, topology).unwrap();
        if every {
            mesh = (mesh.with_colors(vec![[1.0; 4]; count]).unwrap())
                .with_uv1(uvs)
                .unwrap()
                .with_skinning(vec![[3; 4]; count], vec![[1.0, 0.0, 0.0, 0.0]; count])
                .unwrap()
                .with_tangents(vec![[1.0, 0.0, 0.0, 1.0]; count])
                .unwrap();
        }
        if morph {
            let target = MorphTarget {
                name: None,
                position_deltas: (0..count)
                    .map(|i| [0.0, 0.0, (i % 5) as f32 * 0.1])
                    .collect(),
                normal_deltas: Vec::new(),
                tangent_deltas: Vec::new(),
            };
            mesh = mesh.with_morph_targets(vec![target]).unwrap();
        }
        Arc::new(mesh)
    };
    let plain = Material::default();
    let kinds = [
        ("lit", plain.clone()),
        (
            "blended",
            Material {
                base_color: [0.9, 0.6, 0.7, 0.6],
                ..plain.clone()
            },
        ),
        (
            "unlit",
            Material {
                unlit: true,
                ..plain.clone()
            },
        ),
        (
            "masked",
            Material {
                texture: map(3),
                alpha_cutoff: Some(0.4),
                ..plain.clone()
            },
        ),
        (
            "mapped",
            Material {
                texture: map(1),
                metallic_roughness_texture: map(2),
                emissive_texture: map(4),
                emissive: [0.4; 3],
                ..plain
            },
        ),
    ];
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for topology in [
            Topology::TriangleList,
            Topology::LineList,
            Topology::PointList,
        ] {
            for (name, material) in &kinds {
                for morph in [false, true] {
                    let mut draw = |every| {
                        let mut frame = frame();
                        frame.csm = Some(CsmSettings::default());
                        let mesh = shape(topology, every, morph);
                        let mut draw =
                            Draw::new(node(), mesh, Arc::new(material.clone()), Mat4::IDENTITY)
                                .unwrap();
                        if morph {
                            draw = draw.with_morph_weights(vec![0.7]);
                        }
                        draw.selected = topology == Topology::TriangleList;
                        frame.draws.push(draw);
                        gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba
                    };
                    let what = format!("{topology:?} {name} morph {morph} tier 1 {force_tier1}");
                    let (none, all) = (draw(false), draw(true));
                    assert!(none.chunks(4).any(|p| p[..3] != none[..3]), "{what}");
                    assert!(none == all, "{what}");
                }
            }
        }
    }
}

/// `n` small spheres on a grid, at another depth for every `turn`.
fn grid(n: usize, turn: f32) -> Vec<f32> {
    let wide = (n as f32).sqrt().ceil() as usize;
    let step = 2.6 / wide as f32;
    (0..n)
        .flat_map(|i| {
            let (x, y) = ((i % wide) as f32, (i / wide) as f32);
            let z = (i as f32 * 0.7 + turn).sin() * 0.3;
            let at = [
                x * step - 1.3,
                y * step - 1.3,
                z,
                0.0,
                turn.sin(),
                0.0,
                turn.cos(),
            ];
            at.into_iter().chain([step * 0.4, step * 0.3, step * 0.4])
        })
        .collect()
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn large_sets_stay_on_the_gpu_and_look_like_a_draw_each() {
    let mesh = Arc::new(MeshData::uv_sphere(1.0, 6, 4).unwrap());
    let paint = |color: [f32; 3]| {
        Arc::new(Material {
            base_color: [color[0], color[1], color[2], 1.0],
            ..Material::default()
        })
    };
    let batch = |set: &Arc<InstanceSet>, color, at: f32| {
        InstanceBatch::new(
            Draw::new(
                node(),
                mesh.clone(),
                paint(color),
                Mat4::from_translation(Vec3::new(at, 0.0, -at)),
            )
            .unwrap(),
            set.clone(),
        )
    };
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let set = |n, turn| Arc::new(InstanceSet::from_transforms(&grid(n, turn)).unwrap());
        let mut check = |sets: &[(&Arc<InstanceSet>, f32)], singles: usize, what: &str| {
            let mut frame = frame();
            frame.csm = Some(CsmSettings::default());
            for i in 0..singles {
                let at = Vec3::new(i as f32 * 0.002 - 1.0, 1.2, 0.0);
                let model = Mat4::from_translation(at)
                    .mul_mat4(Mat4::from_scale(Vec3::new(0.05, 0.05, 0.05)));
                let draw = Draw::new(node(), mesh.clone(), paint([0.1, 0.9, 0.3]), model);
                frame.draws.push(draw.unwrap());
            }
            for (i, (set, at)) in sets.iter().enumerate() {
                let color = [[0.9, 0.3, 0.2], [0.2, 0.4, 0.9]][i % 2];
                frame.instance_batches.push(batch(set, color, *at));
            }
            let before = gpu.cache.resident_rows.sent;
            let resident = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
            let sent = gpu.cache.resident_rows.sent - before;
            // The same as ordinary draws, by a renderer that has seen nothing before.
            frame.expand_instances().unwrap();
            let mut fresh = pollster::block_on(Renderer::headless(Options {
                sample_count: 1,
                force_tier1,
                ..Default::default()
            }))
            .unwrap();
            let single = fresh.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
            let differ = resident.iter().zip(&single);
            let differ = differ.filter(|(a, b)| a.abs_diff(**b) > 1).count();
            assert!(
                differ * 200 <= single.len(),
                "{what}, tier 1 {force_tier1}: {differ} differ"
            );
            sent
        };
        let (a, b) = (set(700, 0.2), set(400, 1.0));
        assert_eq!(check(&[(&a, 0.0), (&b, 0.3)], 3, "first"), 2);
        assert_eq!(check(&[(&a, 0.0), (&b, 0.3)], 3, "again"), 0);
        assert_eq!(check(&[(&a, 0.0), (&b, 0.3)], 40, "more draws before"), 0);
        assert_eq!(check(&[(&a, 0.0), (&b, 0.4)], 40, "one node moved"), 1);
        assert_eq!(check(&[(&b, 0.4), (&a, 0.0)], 3, "one before"), 1);
        assert_eq!(check(&[(&b, 0.4)], 1300, "draws where a set was"), 1);
        assert_eq!(check(&[(&b, 0.4)], 3, "back in front"), 1);
        let mut c = (*b).clone();
        c.set_colors(Some(&vec![[1.0, 0.5, 0.2]; 400])).unwrap();
        // Colors go by themselves.
        assert_eq!(check(&[(&Arc::new(c), 0.4)], 3, "colored"), 0);
        let moved = set(400, 1.4);
        assert_eq!(check(&[(&moved, 0.4)], 3, "moved copies"), 1);
        assert_eq!(check(&[(&set(3000, 0.0), 0.0)], 0, "a larger table"), 1);
        assert_eq!(check(&[(&set(100, 0.0), 0.0)], 0, "a small set"), 0);
    }
}

/// Copies of a large set come without a normal matrix. Their shading is that of a draw with one,
/// however they are stretched, sheared or small, also with a cutoff and where some are nothing.
#[test]
#[ignore = "requires WebGPU adapter"]
fn copies_without_a_normal_matrix_are_shaded_like_draws_with_one() {
    let mesh = Arc::new(MeshData::uv_sphere(1.0, 16, 10).unwrap());
    let shear = |i: usize| {
        let v = |k: usize| ((i * 7 + k * 13) as f32 * 0.37).sin();
        let mut m = Mat4::IDENTITY.elements;
        for (k, at) in [0, 1, 2, 4, 5, 6, 8, 9, 10].into_iter().enumerate() {
            m[at] = m[at] * 1.6 + 0.5 * v(k);
        }
        m
    };
    let (wide, count) = (17, 289);
    for (what, inner, outer) in [
        ("as large as the room", 1.0, 1.0),
        ("tiny in a huge node", 1e-9, 1e9),
        ("huge in a tiny node", 1e9, 1e-9),
    ] {
        let mut places = Vec::new();
        for i in 0..count {
            let mut m = shear(i);
            let (x, y) = ((i % wide) as f32 / 8.0 - 1.0, (i / wide) as f32 / 8.0 - 1.0);
            // Some stretched to a needle, some a disk, and every seventh is not there.
            let stretch = [[1.0, 1.0, 1.0], [1.0, 0.02, 1.0], [0.05, 1.0, 0.05]][i % 3];
            let there = if i % 7 == 6 { 0.0 } else { 0.05 * inner };
            for (column, stretch) in stretch.into_iter().enumerate() {
                for row in 0..3 {
                    m[4 * column + row] *= stretch * there;
                }
            }
            m[12..15].copy_from_slice(&[x * inner, y * inner, 0.0]);
            places.extend(m);
        }
        let mut set = InstanceSet::from_matrices(&places).unwrap();
        for (cutoff, colored) in [(None, false), (Some(0.5), true)] {
            if colored {
                let color = |i| [1.0, 0.3 + 0.7 * (i as f32 / count as f32), 0.4];
                let colors: Vec<_> = (0..count).map(color).collect();
                set.set_colors(Some(&colors)).unwrap();
            }
            let material = Arc::new(Material {
                roughness: 0.3,
                metallic: 0.4,
                alpha_cutoff: cutoff,
                ..Material::default()
            });
            let node_at = Mat4::from_scale(Vec3::new(outer, outer, outer));
            let draw = Draw::new(node(), mesh.clone(), material, node_at).unwrap();
            for force_tier1 in [false, true] {
                let picture = |separate: bool| {
                    let mut frame = frame();
                    frame.csm = Some(CsmSettings::default());
                    let batch = InstanceBatch::new(draw.clone(), Arc::new(set.clone()));
                    frame.instance_batches.push(batch);
                    if separate {
                        frame.expand_instances().unwrap();
                    }
                    let options = Options {
                        sample_count: 1,
                        force_tier1,
                        ..Default::default()
                    };
                    let mut gpu = pollster::block_on(Renderer::headless(options)).unwrap();
                    let picture = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
                    assert_eq!(gpu.cache.resident_rows.sent, u32::from(!separate));
                    picture
                };
                let (copies, draws) = (picture(false), picture(true));
                assert!(draws.iter().filter(|v| **v > 40).count() > 1000, "{what}");
                let differ = copies.iter().zip(&draws);
                let differ = differ.filter(|(a, b)| a.abs_diff(**b) > 1).count();
                assert!(
                    differ * 500 <= draws.len(),
                    "{what}, cutoff {cutoff:?}, tier 1 {force_tier1}: {differ} differ"
                );
            }
        }
    }
}

/// Axes whose sizes are far apart: no product of small ones may end as zero, and the picture is
/// that of a draw with the inverse transpose that the program worked out.
#[test]
#[ignore = "requires WebGPU adapter"]
fn copies_with_axes_of_very_different_sizes_keep_their_normals() {
    let huge = 2.0_f32.powi(55);
    let mut shaded = 0;
    for [x, y, z] in [
        [huge, 1.0 / huge, 1.0],
        [1.0 / huge, 1.0, huge],
        [1.0 / huge, 1.0 / huge, 1.0],
        [2.0_f32.powi(-40), 2.0_f32.powi(-40), 2.0_f32.powi(-3)],
        [2.0_f32.powi(-59), 2.0_f32.powi(30), 0.25],
        [2.0_f32.powi(20), 2.0_f32.powi(-50), 2.0_f32.powi(-50)],
    ] {
        // A ball that is round after the scale, with the normals that belong to it.
        let round = MeshData::uv_sphere(0.8, 24, 16).unwrap();
        let mut vertices = round.vertices().to_vec();
        for vertex in &mut vertices {
            let (at, n) = (vertex.position, vertex.normal);
            vertex.position = Vec3::new(at.x / x, at.y / y, at.z / z);
            let normal = [n.x * x, n.y * y, n.z * z];
            let largest = normal.iter().fold(0.0_f32, |most, v| most.max(v.abs()));
            let [nx, ny, nz] = normal.map(|v| v / largest);
            vertex.normal = Vec3::new(nx, ny, nz);
        }
        let mesh = MeshData::from_vertices(vertices, round.indices().to_vec()).unwrap();
        let material = Arc::new(Material {
            roughness: 0.6,
            ..Material::default()
        });
        let turn = Quat::from_axis_angle(Vec3::new(1.0, 2.0, 0.0), 0.7).unwrap();
        let place = Transform::new(Vec3::ZERO, turn, Vec3::new(x, y, z));
        // Few copies would be drawn one by one.
        let places = place.matrix().unwrap().elements.repeat(300);
        let set = InstanceSet::from_matrices(&places).unwrap();
        let draw = Draw::new(node(), Arc::new(mesh), material, Mat4::IDENTITY).unwrap();
        let picture = |separate: bool| {
            let mut frame = frame();
            let batch = InstanceBatch::new(draw.clone(), Arc::new(set.clone()));
            frame.instance_batches.push(batch);
            if separate {
                frame.expand_instances().unwrap();
            }
            let options = Options {
                sample_count: 1,
                ..Default::default()
            };
            let mut gpu = pollster::block_on(Renderer::headless(options)).unwrap();
            let picture = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
            assert_eq!(gpu.cache.resident_rows.sent, u32::from(!separate));
            picture
        };
        let (copies, draws) = (picture(false), picture(true));
        let differ = copies.iter().zip(&draws);
        let differ = differ.filter(|(a, b)| a.abs_diff(**b) > 1).count();
        assert!(differ * 500 <= draws.len(), "{x} {y} {z}: {differ} differ");
        // The corner has none of the ball. Alpha is the same everywhere.
        let pixels = draws.as_chunks::<4>().0;
        let ball = pixels.iter().filter(|p| p[..3] != pixels[0][..3]).count();
        shaded += usize::from(ball > 500);
    }
    assert!(shaded >= 5, "{shaded} pictures show the ball");
}

/// Axes as close to one line as copies in one draw may have them. What is left of the volume is
/// enough for the normals that the program works out for a draw.
#[test]
#[ignore = "requires WebGPU adapter"]
fn copies_with_axes_close_to_one_line_keep_their_normals() {
    let d = 1.0_f32 / 31.0;
    // A ball that is round after the matrix, with the normals that belong to it.
    let round = MeshData::uv_sphere(0.8, 24, 16).unwrap();
    let mut vertices = round.vertices().to_vec();
    for vertex in &mut vertices {
        let (at, n) = (vertex.position, vertex.normal);
        let (y, z) = ((at.x - at.z) / d, (at.y - at.z) / d);
        vertex.position = Vec3::new(at.z - y - z, y, z);
        let all = n.x + n.y + n.z;
        let normal = Vec3::new(all, all + d * n.x, all + d * n.y);
        vertex.normal = normal.try_normalize().unwrap();
    }
    let mesh = Arc::new(MeshData::from_vertices(vertices, round.indices().to_vec()).unwrap());
    let place = [
        [1.0, 1.0, 1.0, 0.0],
        [1.0 + d, 1.0, 1.0, 0.0],
        [1.0, 1.0 + d, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ];
    let set = InstanceSet::from_matrices(&place.as_flattened().repeat(300)).unwrap();
    let material = Arc::new(Material {
        roughness: 0.6,
        ..Material::default()
    });
    let draw = Draw::new(node(), mesh, material, Mat4::IDENTITY).unwrap();
    for force_tier1 in [false, true] {
        let picture = |separate: bool| {
            let mut frame = frame();
            let batch = InstanceBatch::new(draw.clone(), Arc::new(set.clone()));
            frame.instance_batches.push(batch);
            if separate {
                frame.expand_instances().unwrap();
            }
            let options = Options {
                sample_count: 1,
                force_tier1,
                ..Default::default()
            };
            let mut gpu = pollster::block_on(Renderer::headless(options)).unwrap();
            let picture = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
            assert_eq!(gpu.cache.resident_rows.sent, u32::from(!separate));
            picture
        };
        let (copies, draws) = (picture(false), picture(true));
        let pixels = draws.as_chunks::<4>().0;
        let ball = pixels.iter().filter(|p| p[..3] != pixels[0][..3]).count();
        let differ = copies.iter().zip(&draws);
        let differ = differ.filter(|(a, b)| a.abs_diff(**b) > 2).count();
        assert!(
            ball > 500 && differ * 200 <= ball,
            "{differ} differ, {ball} of the ball"
        );
    }
}

/// Hundreds of nodes that stand still turn into copies after a few frames. A renderer that sees
/// this happen draws the same picture as one that gets a draw for each, with every light and
/// shadow, while the camera turns and after an edit, and sends the rows of the copies once.
#[test]
#[ignore = "requires WebGPU adapter"]
fn nodes_that_stand_still_change_no_picture_when_they_become_copies() {
    let mut stage = tria_render::Stage::default();
    stage.lights = frame().lights;
    stage.lights.sun = Some(frame().sun);
    stage.csm = Some(CsmSettings::default());
    let mesh = stage.meshes.insert(MeshData::uv_sphere(1.0, 8, 6).unwrap());
    let kinds = materials();
    let kinds = kinds.iter().filter(|(name, _)| {
        matches!(
            *name,
            "plain" | "double sided" | "surface maps" | "unlit map" | "clearcoat" | "mask"
        )
    });
    let kinds: Vec<_> = kinds
        .map(|(_, m)| stage.materials.insert(m.clone()))
        .collect();
    assert_eq!(kinds.len(), 6);
    let mut nodes = Vec::new();
    for i in 0..1800_usize {
        let place = [i % 45, i / 45].map(|v| v as f32);
        let mut node = Node::new("ball");
        *node.transform_mut() = tria_scene::Transform::new(
            Vec3::new(
                place[0] * 0.3 - 6.6,
                (i % 11) as f32 * 0.02,
                place[1] * 0.3 - 6.0,
            ),
            tria_math::Quat::from_axis_angle(Vec3::X, i as f32).unwrap(),
            Vec3::new(0.1, 0.13, 0.08),
        );
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, mesh, kinds[i % 6]).unwrap();
        nodes.push(node);
    }
    let view = |turn: f32| {
        let eye = Vec3::new(5.0 * turn.sin(), 2.5, 5.0 * turn.cos());
        let look = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
        let projection = Mat4::perspective_rh_zo(0.7, 1.0, 0.1, 60.0).unwrap();
        (look, projection, eye)
    };
    for force_tier1 in [false, true] {
        let new = || {
            pollster::block_on(Renderer::headless(Options {
                sample_count: 1,
                force_tier1,
                ..Default::default()
            }))
            .unwrap()
        };
        let (mut kept, mut single) = (new(), new());
        let (mut copied, mut sent) = (0, Vec::new());
        for step in 0..34 {
            if step == 20 {
                let mut node = stage.scene.node_mut(nodes[900]).unwrap();
                node.transform_mut()
                    .set_translation(Vec3::new(0.0, 0.8, 0.0));
            }
            // Two that never rest do not keep the others from it.
            for k in [7, 1206] {
                let mut node = stage.scene.node_mut(nodes[k]).unwrap();
                node.transform_mut().set_translation(Vec3::new(
                    k as f32 * 0.001,
                    0.6,
                    step as f32 * 0.03,
                ));
            }
            let (look, projection, eye) = view(step as f32 * 0.21);
            let batched = stage
                .extract_instanced(look, projection, eye, true)
                .unwrap();
            let singles = stage
                .extract_with_camera(look, projection, eye, true)
                .unwrap();
            let copies = !batched.instance_batches.is_empty();
            copied += usize::from(copies);
            let a = kept.render_to_rgba(&batched, SIZE, SIZE).unwrap().rgba;
            let b = single.render_to_rgba(&singles, SIZE, SIZE).unwrap().rgba;
            let differ = a.iter().zip(&b).filter(|(a, b)| a != b).count();
            // Two balls that touch can have one depth in a pixel, where the order decides.
            assert!(
                differ <= 8,
                "tier 1 {force_tier1}, step {step}, {copies}: {differ} differ"
            );
            sent.push(kept.cache.resident_rows.sent);
        }
        // Five kinds, the one with a cutoff stays as it is, and one of them after the edit.
        assert!((16..=26).contains(&copied), "{copied} frames had copies");
        assert_eq!(sent.last(), Some(&6), "{sent:?}");
        stage
            .scene
            .node_mut(nodes[900])
            .unwrap()
            .transform_mut()
            .set_translation(Vec3::ZERO);
        // The other half of the nodes for a second view, by the same renderer. All rows stay.
        for node in &nodes[..900] {
            stage.set_node_layer_mask(*node, 1);
        }
        for node in &nodes[900..] {
            stage.set_node_layer_mask(*node, 2);
        }
        let (look, projection, eye) = view(0.4);
        for step in 0..24 {
            stage.layer_mask = [1, 2][step % 2];
            let batched = stage
                .extract_instanced(look, projection, eye, true)
                .unwrap();
            let singles = stage
                .extract_with_camera(look, projection, eye, true)
                .unwrap();
            let before = kept.cache.resident_rows.sent;
            let a = kept.render_to_rgba(&batched, SIZE, SIZE).unwrap();
            let b = single.render_to_rgba(&singles, SIZE, SIZE).unwrap();
            let differ = a.rgba.iter().zip(&b.rgba).filter(|(a, b)| a != b).count();
            assert!(differ <= 8, "tier 1 {force_tier1}, layers {step}: {differ}");
            let sent = kept.cache.resident_rows.sent - before;
            assert_eq!(sent, if step == 8 { 10 } else { 0 }, "layers {step}");
            // The shadow maps count what they draw, copies too.
            assert!(a.stats.shadow_draws > 0, "layers {step}");
        }
        stage.layer_mask = u32::MAX;
        // Edits that no group outlives, so that the next renderer begins with none.
        for node in &nodes {
            stage.set_node_layer_mask(*node, u32::MAX);
        }
    }
}

/// Nodes that turn into copies keep the pipelines they had. A new one would be compiled in the
/// middle of a running program, where a browser answers with a frame that takes far too long.
#[test]
#[ignore = "requires WebGPU adapter"]
fn nodes_that_stand_still_need_no_new_pipeline() {
    let mut kinds = materials();
    let unlit = Material {
        unlit: true,
        base_color: [0.9, 0.4, 0.1, 1.0],
        ..Material::default()
    };
    let both = Material {
        double_sided: true,
        ..unlit.clone()
    };
    kinds.extend([("unlit", unlit), ("unlit from both sides", both)]);
    let (mut turned, mut changed) = (0, Vec::new());
    for (name, material) in kinds {
        for force_tier1 in [false, true] {
            let mut stage = tria_render::Stage::default();
            stage.lights = frame().lights;
            stage.lights.sun = Some(frame().sun);
            stage.csm = Some(CsmSettings::default());
            let mesh = stage.meshes.insert(MeshData::uv_sphere(0.1, 8, 6).unwrap());
            let paint = stage.materials.insert(material.clone());
            for i in 0..400_usize {
                let [x, y] = [i % 20, i / 20].map(|v| v as f32 * 0.25 - 2.4);
                let mut node = Node::new("ball");
                *node.transform_mut() = tria_scene::Transform::new(
                    Vec3::new(x, y, 0.0),
                    tria_math::Quat::IDENTITY,
                    Vec3::ONE,
                );
                let node = stage.scene.add_root(node).unwrap();
                stage.attach(node, mesh, paint).unwrap();
            }
            let mut gpu = pollster::block_on(Renderer::headless(Options {
                sample_count: 1,
                force_tier1,
                ..Default::default()
            }))
            .unwrap();
            let eye = Vec3::new(0.0, 0.0, 7.0);
            let look = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
            let projection = Mat4::perspective_rh_zo(0.7, 1.0, 0.1, 60.0).unwrap();
            let mut show = || {
                let frame = stage
                    .extract_instanced(look, projection, eye, true)
                    .unwrap();
                let rgba = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
                (!frame.instance_batches.is_empty(), rgba)
            };
            let first = show();
            assert!(!first.0);
            let built = BUILT.get();
            let last = (0..12).map(|_| show()).last().unwrap();
            assert!(first.1 == last.1, "{name}: the picture changed");
            turned += usize::from(last.0);
            if BUILT.get() != built {
                changed.push((name, force_tier1, BUILT.get() - built));
            }
        }
    }
    assert!(turned >= 12, "only {turned} turned into copies");
    assert_eq!(changed, [], "compiled when the nodes turned into copies");
}

/// While only the camera turns, the rows of copies stay where they are, however many other draws
/// come into view, and copies behind the camera ask for no mesh and no texture.
#[test]
#[ignore = "requires WebGPU adapter"]
fn a_turn_of_the_camera_sends_no_rows_of_still_nodes() {
    let mut stage = tria_render::Stage::default();
    let mesh = stage
        .meshes
        .insert(MeshData::cuboid(0.05, 0.05, 0.05).unwrap());
    let paint = |material| stage.materials.insert(material);
    let [still, single, behind] = [
        Material::default(),
        Material {
            alpha_cutoff: Some(0.5),
            ..Material::default()
        },
        Material {
            texture: map(3),
            ..Material::default()
        },
    ]
    .map(paint);
    let far = stage
        .meshes
        .insert(MeshData::cuboid(0.02, 0.02, 0.02).unwrap());
    for i in 0..3300_usize {
        let [x, y] = [i % 60, i / 60].map(|v| v as f32 * 0.1 - 2.7);
        let (mesh, paint, z) = match i {
            3000.. => (far, behind, 50.0),
            _ if i % 2 == 0 => (mesh, still, 0.0),
            _ => (mesh, single, 0.0),
        };
        let mut node = Node::new("box");
        node.transform_mut().set_translation(Vec3::new(x, y, z));
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, mesh, paint).unwrap();
    }
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let mut singles = Vec::new();
        for step in 0..40 {
            let look = Vec3::new((step as f32 * 0.3).sin() * 5.0, 0.0, 0.0);
            let eye = Vec3::new(0.0, 0.0, 6.0);
            let view = Mat4::look_at_rh(eye, look, Vec3::Y).unwrap();
            let projection = Mat4::perspective_rh_zo(0.9, 1.0, 0.1, 100.0).unwrap();
            let frame = stage
                .extract_instanced(view, projection, eye, true)
                .unwrap();
            let stats = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().stats;
            assert_eq!((stats.resident_meshes, stats.resident_textures), (1, 0));
            if !frame.instance_batches.is_empty() {
                singles.push(frame.draws.len());
            }
        }
        let (few, many) = (singles.iter().min().unwrap(), singles.iter().max().unwrap());
        assert!(*few < 1024 && *many > 1024, "{few} to {many}");
        // The two groups, of which one is never seen.
        assert_eq!(gpu.cache.resident_rows.sent, 2);
    }
}

/// More vertices than one part of an upload holds, some shared by points and by triangles of a
/// custom kind of use: the same mesh drawn as raw points in one frame and selected in the next.
#[test]
#[ignore = "requires WebGPU adapter"]
fn a_large_cloud_draws_like_its_pieces_and_keeps_its_full_vertices_for_other_uses() {
    let cloud = |range: std::ops::Range<u32>| {
        let vertices = range.clone().map(|i| tria_geometry::Vertex {
            position: Vec3::new(
                (i % 125) as f32 / 50.0 - 1.24,
                (i / 125) as f32 / 40.0 - 1.0,
                0.0,
            ),
            normal: Vec3::Z,
            uv: [0.0; 2],
        });
        let colors = range.clone().map(|i| {
            let part = |k: u32| (i.wrapping_mul(2_654_435_761) >> k & 255) as f32 / 255.0;
            [part(24), part(16), part(8), 1.0]
        });
        let count = range.len() as u32;
        let mesh = MeshData::from_points(vertices.collect(), (0..count).collect()).unwrap();
        Arc::new(mesh.with_colors(colors.collect()).unwrap())
    };
    let material = Arc::new(Material {
        unlit: true,
        ..Material::default()
    });
    let draws = |ranges: &[std::ops::Range<u32>]| {
        let mut frame = frame();
        frame.draws = (ranges.iter())
            .map(|range| {
                Draw::new(
                    node(),
                    cloud(range.clone()),
                    material.clone(),
                    Mat4::IDENTITY,
                )
                .unwrap()
            })
            .collect();
        frame
    };
    let mut gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
    let whole = draws(std::slice::from_ref(&(0..10_000)));
    let pieces = draws(&[0..3_000, 3_000..6_000, 6_000..9_000, 9_000..10_000]);
    let expected = gpu.render_to_rgba(&pieces, SIZE, SIZE).unwrap();
    let image = gpu.render_to_rgba(&whole, SIZE, SIZE).unwrap();
    let covered = |rgba: &[u8]| rgba.chunks(4).filter(|p| p[0] != rgba[0]).count();
    assert!(covered(&image.rgba) > 500, "the cloud is in the picture");
    assert_eq!(image.rgba, expected.rgba);

    let key = Arc::as_ptr(&whole.draws[0].mesh) as usize;
    assert_eq!(gpu.cache.mesh(key).still_points().size(), 280_000);
    assert!(!gpu.cache.mesh(key).has_full_vertices());
    // The full pipeline of the tests needs the other vertices of the resident mesh.
    gpu.force_full_lit = true;
    let full = gpu.render_to_rgba(&whole, SIZE, SIZE).unwrap();
    assert_eq!(gpu.cache.mesh(key).vertices().size(), 480_000);
    assert_eq!(image.rgba, full.rgba);
}

/// Two renderers get the same long mix of frames, faults, new sizes and emptied caches. One leaves
/// out the small writes whose numbers did not change, the other makes them all.
#[test]
#[ignore = "requires WebGPU adapter"]
fn writes_that_are_left_out_change_no_picture() {
    let mesh = Arc::new(with_tangents(MeshData::cuboid(1.2, 1.2, 1.2).unwrap()));
    let materials: Vec<_> = (materials().into_iter().map(|m| Arc::new(m.1))).collect();
    for force_tier1 in [false, true] {
        let mut pair = [false, true].map(|always| {
            let options = Options {
                force_tier1,
                ..Default::default()
            };
            let mut gpu = pollster::block_on(Renderer::headless(options)).unwrap();
            gpu.cache.sent.always = always;
            gpu
        });
        let mut seed = 7_u32;
        let mut any = |n: usize| {
            seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            (seed >> 12) as usize % n
        };
        let mut picked = (0, 0, 1, 0);
        let mut settled = false;
        let mut pictures = std::collections::HashSet::new();
        let mut still = 0;
        for step in 0..160 {
            // Mostly one thing changes, often nothing does.
            let before = picked;
            match any(6) {
                0 => picked.0 = any(LIGHTS.len()),
                1 => picked.1 = any(materials.len()),
                2 => picked.2 = 1 + any(5),
                3 => picked.3 = any(4),
                _ => {}
            }
            let mut frame = frame();
            LIGHTS[picked.0].1(&mut frame);
            frame.post_process.exposure = 1.0 + picked.3 as f32 * 0.25;
            for i in 0..picked.2 {
                let model = Mat4::from_translation(Vec3::new(i as f32 * 0.7 - 1.0, 0.0, 0.0));
                let material = materials[(picked.1 + i) % materials.len()].clone();
                let draw = Draw::new(node(), mesh.clone(), material, model);
                frame.draws.push(draw.unwrap());
            }
            let event = any(12);
            let side = if any(10) == 0 { SIZE + 8 } else { SIZE };
            let mut writes = [0; 2];
            let [some, all] = [0, 1].map(|i| {
                let gpu = &mut pair[i];
                match event {
                    0 => gpu.faults.lock().unwrap().temporal_backend_fault = true,
                    1 => gpu.cache.clear(),
                    _ => {}
                }
                let before = gpu.cache.sent.writes;
                let rgba = gpu.render_to_rgba(&frame, side, side).unwrap().rgba;
                writes[i] = gpu.cache.sent.writes - before;
                rgba
            });
            assert!(some == all, "step {step}: {picked:?}, event {event}");
            assert!(writes[1] >= 4, "all of them are {}", writes[1]);
            // The frame before must have been of the same size and without an accident too.
            if settled && before == picked && event > 1 && side == SIZE {
                still += 1;
                assert!(writes[0] <= 1, "step {step} wrote {} times", writes[0]);
            }
            settled = event > 1 && side == SIZE;
            pictures.insert(some);
        }
        assert!(
            pictures.len() > 40 && still > 20,
            "{} {still}",
            pictures.len()
        );
    }
}

/// Pictures under an environment stay right through changes and after a fault that lost its maps.
#[test]
#[ignore = "requires WebGPU adapter"]
fn the_maps_of_an_environment_come_back_after_a_fault() {
    let mesh = Arc::new(with_tangents(MeshData::uv_sphere(0.8, 24, 16).unwrap()));
    let material = Arc::new(Material {
        base_color: [0.9, 0.6, 0.3, 1.0],
        metallic: 0.8,
        roughness: 0.35,
        ..Material::default()
    });
    let picture = |light: Option<f32>| {
        let mut frame = frame();
        frame.environment = light.map(IblData::procedural_studio);
        let draw = Draw::new(node(), mesh.clone(), material.clone(), Mat4::IDENTITY);
        frame.draws.push(draw.unwrap());
        frame
    };
    for force_tier1 in [false, true] {
        let make = || {
            let options = Options {
                force_tier1,
                ..Options::default()
            };
            pollster::block_on(Renderer::headless(options)).unwrap()
        };
        let draw = |gpu: &mut Renderer, light| {
            gpu.render_to_rgba(&picture(light), SIZE, SIZE)
                .unwrap()
                .rgba
        };
        let expected = [None, Some(1.0), Some(2.5)].map(|light| (light, draw(&mut make(), light)));
        assert!(expected[1].1 != expected[2].1 && expected[0].1 != expected[1].1);
        let mut gpu = make();
        for which in [0, 1, 1, 2, 0, 1] {
            let (light, right) = &expected[which];
            assert!(draw(&mut gpu, *light) == *right, "{force_tier1} {which}");
        }
        // Once the first frame that needs them fails, and once a later one.
        for mut gpu in [make(), gpu] {
            draw(&mut gpu, expected[1].0);
            gpu.ibl.blank(&gpu.queue);
            gpu.faults.lock().unwrap().temporal_backend_fault = true;
            assert!(gpu.check_errors().is_ok());
            assert!(
                draw(&mut gpu, expected[1].0) == expected[1].1,
                "{force_tier1}"
            );
        }
    }
}

/// Two axes of a matrix can be so close that their cross product is a few bits. Copies draw it as
/// single nodes do, whose normals the program works out.
#[test]
#[ignore = "requires WebGPU adapter"]
fn copies_that_are_nearly_flat_keep_the_normals_of_nodes() {
    let small = |v: f32| v * 2.0_f32.powi(-13);
    for (name, [x, y, z]) in [
        (
            "turned",
            [[0.6, 0.8, 0.0], [-0.8, 0.6, 0.0], [0.0, 0.0, 1.0]],
        ),
        (
            "sheared",
            [[1.0, 0.0, 0.0], [0.7, 0.4, 0.0], [0.2, 0.1, 0.9]],
        ),
        (
            "mirrored",
            [[-1.0, 0.1, 0.0], [0.3, 0.8, 0.0], [0.0, 0.2, 0.7]],
        ),
        (
            "one of 23 million",
            [
                [4772.0, 4771.0, 0.0],
                [4771.0, 4770.0, 0.0],
                [0.0, 0.0, 1.0],
            ],
        ),
        // The determinant of the whole numbers is -4, of 23 million.
        (
            "a few bits",
            [
                [small(4772.0), small(4770.0), 0.0],
                [small(4770.0), small(4768.0), 0.0],
                [0.0, 0.0, 1.0],
            ],
        ),
    ] {
        let row = [x, y, z, [0.0; 3]].map(|v| [v[0], v[1], v[2], 0.0]);
        let mut place = row.concat();
        place[15] = 1.0;
        let mut set = InstanceSet::default();
        set.set_matrices(&place.repeat(300)).unwrap();
        // Its sides are still seen where the whole is flat.
        let mesh = MeshData::cuboid(1.2, 1.2, 1.2).unwrap();
        let material = Arc::new(Material {
            roughness: 0.6,
            double_sided: true,
            ..Material::default()
        });
        let draw = Draw::new(node(), Arc::new(mesh), material, Mat4::IDENTITY).unwrap();
        for force_tier1 in [false, true] {
            let picture = |separate: bool| {
                let mut frame = frame();
                let batch = InstanceBatch::new(draw.clone(), Arc::new(set.clone()));
                frame.instance_batches.push(batch);
                if separate {
                    frame.expand_instances().unwrap();
                }
                let options = Options {
                    sample_count: 1,
                    force_tier1,
                    ..Default::default()
                };
                let mut gpu = pollster::block_on(Renderer::headless(options)).unwrap();
                gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba
            };
            let (copies, draws) = (picture(false), picture(true));
            let differ = copies.iter().zip(&draws);
            let differ = differ.filter(|(a, b)| a.abs_diff(**b) > 1).count();
            let pixels = draws.as_chunks::<4>().0;
            let ball = pixels.iter().filter(|p| p[..3] != pixels[0][..3]).count();
            assert!(ball > 100, "{name}: the box covers {ball}");
            assert_eq!(differ, 0, "{name}, tier 1 {force_tier1}");
        }
    }
}

/// A scene that needs no other pass is drawn to the target itself, and looks as it does by way of
/// the picture in between.
#[test]
#[ignore = "requires WebGPU adapter"]
fn a_finished_scene_is_drawn_to_the_target_itself() {
    use tria_geometry::Topology;
    use tria_render::ToneMapMode;
    let ball = Arc::new(MeshData::uv_sphere(0.55, 24, 16).unwrap());
    let raw = |topology| {
        let (vertices, indices) = (ball.vertices().to_vec(), ball.indices().to_vec());
        Arc::new(MeshData::from_vertices_with_topology(vertices, indices, topology).unwrap())
    };
    let unlit = |color| Material {
        base_color: color,
        unlit: true,
        ..Material::default()
    };
    let (glass, solid) = materials().into_iter().partition(|(_, m)| m.transparent());
    let scenes = [
        ("lit", ball.clone(), solid),
        ("glass", ball.clone(), glass),
        (
            "unlit",
            ball.clone(),
            vec![("", unlit([0.9, 0.4, 0.1, 1.0]))],
        ),
        (
            "lines",
            raw(Topology::LineList),
            vec![("", unlit([0.2, 0.9, 0.4, 1.0]))],
        ),
        (
            "points",
            raw(Topology::PointList),
            vec![("", unlit([0.3, 0.6, 1.0, 1.0]))],
        ),
        ("nothing", ball, Vec::new()),
    ];
    let mut direct = 0;
    for sample_count in [1, 4] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count,
            ..Default::default()
        }))
        .unwrap();
        for tone_map in [
            ToneMapMode::Reinhard,
            ToneMapMode::Linear,
            ToneMapMode::Aces,
        ] {
            for (lights, change) in &LIGHTS[..3] {
                for (kind, mesh, materials) in &scenes {
                    let mut frame = frame();
                    change(&mut frame);
                    // Nothing brighter than the target can hold, which only the edges would show.
                    frame.sun.color = [0.5; 3];
                    frame.clear = [0.1, 0.02, 0.3, 1.0];
                    frame.post_process.tone_map = tone_map;
                    for (i, (_, material)) in materials.iter().enumerate() {
                        let place =
                            Vec3::new((i % 5) as f32 * 0.6 - 1.2, (i / 5) as f32 * 0.6 - 1.2, 0.0);
                        let model = Mat4::from_translation(place)
                            .mul_mat4(Mat4::from_scale(Vec3::new(0.6, 0.5, 0.6)));
                        let material = Arc::new(material.clone());
                        frame
                            .draws
                            .push(Draw::new(node(), mesh.clone(), material, model).unwrap());
                    }
                    let mut draw = |directly| {
                        gpu.views_are_windows = directly;
                        gpu.frames_by_picture = 0;
                        gpu.drew_to_target = true;
                        let picture = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
                        (picture, gpu.pool.as_ref().unwrap().plan.key.shown.is_some())
                    };
                    let what = format!("{lights}, {kind}, {tone_map:?}, {sample_count}x");
                    let ((other, no), (own, yes)) = (draw(false), draw(true));
                    let glass = materials.iter().any(|(_, m)| m.transparent());
                    let wanted = !glass && tone_map != ToneMapMode::Aces;
                    assert_eq!((no, yes), (false, wanted), "{what}");
                    let colors = |p: &[u8]| -> Vec<u8> {
                        p.as_chunks::<4>()
                            .0
                            .iter()
                            .flat_map(|p| [p[0], p[1], p[2]])
                            .collect()
                    };
                    let (a, b) = (colors(&other), colors(&own));
                    let largest = a.iter().zip(&b).map(|(a, b)| a.abs_diff(*b)).max().unwrap();
                    let differ = a.iter().zip(&b).filter(|(a, b)| a != b).count();
                    println!("NEAR {what}: {differ} of {} by up to {largest}", a.len());
                    assert!(largest <= 1, "{what}: {largest}");
                    if yes {
                        direct += 1;
                        assert!(own.iter().skip(3).step_by(4).all(|a| *a == 255), "{what}");
                    } else {
                        assert!(own == other, "{what}");
                    }
                }
            }
        }
    }
    assert_eq!(direct, 60);
}

/// What is brighter than white ends as white in each sample of the target itself, and the picture in
/// between keeps how much brighter it was until the samples are one. So the edges of such a thing
/// are smooth on the direct way, like those of any canvas, and wider on the other. Nothing else
/// may differ, and with one sample nothing at all.
#[test]
#[ignore = "requires WebGPU adapter"]
fn only_the_edges_of_what_is_brighter_than_white_tell_the_two_ways_apart() {
    for sample_count in [1, 4] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count,
            ..Options::default()
        }))
        .unwrap();
        let mut frame = frame();
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        frame.ambient = [0.0; 3];
        frame.sun.color = [0.0; 3];
        frame.post_process.tone_map = tria_render::ToneMapMode::Linear;
        let bright = Arc::new(Material {
            emissive: [4.0; 3],
            ..Material::default()
        });
        let ball = Arc::new(MeshData::uv_sphere(0.9, 24, 16).unwrap());
        frame
            .draws
            .push(Draw::new(node(), ball, bright, Mat4::IDENTITY).unwrap());
        let mut draw = |directly| {
            gpu.views_are_windows = directly;
            gpu.frames_by_picture = 0;
            gpu.drew_to_target = true;
            let picture = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
            assert_eq!(
                gpu.pool.as_ref().unwrap().plan.key.shown.is_some(),
                directly
            );
            picture
        };
        let (other, own) = (draw(false), draw(true));
        let mut edges = 0;
        for (a, b) in other.as_chunks::<4>().0.iter().zip(own.as_chunks::<4>().0) {
            if a != b {
                // One of four samples: a quarter of white here, all of it there.
                let share = [137_u8, 188, 225].iter().any(|v| v.abs_diff(b[0]) <= 2);
                assert!(a[0] == 255 && share, "{a:?} {b:?}");
                edges += 1;
            }
        }
        assert_eq!(edges > 50, sample_count == 4, "{edges}");
    }
}

/// The two ways to the target have textures of their own, so a scene does not go to and fro.
#[test]
#[ignore = "requires WebGPU adapter"]
fn glass_that_comes_and_goes_does_not_change_the_way_to_the_target_each_time() {
    let mut gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
    gpu.views_are_windows = true;
    let ball = Arc::new(MeshData::uv_sphere(0.9, 12, 8).unwrap());
    let shown = |gpu: &mut Renderer, alpha: f32| {
        let mut frame = frame();
        frame.post_process.tone_map = tria_render::ToneMapMode::Linear;
        let material = Material {
            base_color: [0.5, 0.5, 0.5, alpha],
            ..Material::default()
        };
        let draw = Draw::new(node(), ball.clone(), Arc::new(material), Mat4::IDENTITY);
        frame.draws.push(draw.unwrap());
        gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        gpu.pool.as_ref().unwrap().plan.key.shown.is_some()
    };
    assert!(shown(&mut gpu, 1.0));
    assert!(!shown(&mut gpu, 0.5));
    let later = (1..).find(|_| shown(&mut gpu, 1.0)).unwrap();
    assert_eq!(later, STAY_BY_PICTURE as usize);
    assert!(shown(&mut gpu, 1.0) && !shown(&mut gpu, 0.5) && !shown(&mut gpu, 1.0));

    // Nor are the pipelines for the other way made in the middle of a scene that began without.
    gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
    gpu.views_are_windows = true;
    for alpha in std::iter::once(0.5).chain(std::iter::repeat_n(1.0, 200)) {
        assert!(!shown(&mut gpu, alpha));
    }
}

/// What is read back keeps the opacity of the ground, and so does a window that asks for less.
#[test]
#[ignore = "requires WebGPU adapter"]
fn only_a_solid_ground_is_drawn_to_the_target_itself() {
    let mut gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
    let mut corner = |windows, alpha| {
        gpu.views_are_windows = windows;
        gpu.frames_by_picture = 0;
        gpu.drew_to_target = true;
        let mut frame = frame();
        frame.clear = [0.2, 0.4, 0.1, alpha];
        let picture = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
        let shown = gpu.pool.as_ref().unwrap().plan.key.shown.is_some();
        // The picture in between rounds to half floats.
        let near = [124_u8, 170, 89].iter().zip(&picture);
        assert!(near.into_iter().all(|(a, b)| a.abs_diff(*b) <= 1));
        (shown, picture[3])
    };
    assert_eq!(corner(true, 1.0), (true, 255));
    assert_eq!(corner(false, 1.0), (false, 255));
    assert_eq!(corner(true, 0.0), (false, 0));
}
