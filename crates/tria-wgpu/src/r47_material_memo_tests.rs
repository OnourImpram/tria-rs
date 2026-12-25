//! Test-first operation and exact same-backend controls for opaque row preparation.
use super::*;
use crate::{Options, RenderTier, Renderer};
use tria_geometry::{MeshData, Vertex};
use tria_render::{Handle, NodeShadows, Stage, Texture};
use tria_scene::{Node, NodeId, Scene};

const W: u32 = 320;
const H: u32 = 240;
const PALETTE: [[f32; 4]; 4] = [
    [0.12, 0.42, 0.92, 1.0],
    [0.92, 0.34, 0.12, 1.0],
    [0.12, 0.7, 0.48, 1.0],
    [0.78, 0.68, 0.95, 1.0],
];

fn measure<T>(disable: bool, f: impl FnOnce() -> T) -> (T, (usize, usize)) {
    // Restore even if an assertion panics, so another test cannot inherit
    // the comparison mode. Thread local isolation keeps parallel tests valid.
    struct Restore(bool);
    impl Drop for Restore {
        fn drop(&mut self) {
            R47_DISABLE_OPAQUE_MEMO.set(self.0);
        }
    }
    let _restore = Restore(R47_DISABLE_OPAQUE_MEMO.replace(disable));
    R47_MATERIAL_WORK.set((0, 0));
    let value = f();
    (value, R47_MATERIAL_WORK.get())
}

fn material(base_color: [f32; 4]) -> Material {
    Material {
        unlit: true,
        base_color,
        ..Default::default()
    }
}

struct Hierarchy {
    stage: Stage,
    parents: Vec<(NodeId, u32, u32)>,
    palette: [Handle<Material>; 4],
    side: u32,
}

impl Hierarchy {
    fn new(side: u32) -> Self {
        assert!(side == 16 || side == 32);
        let mut stage = Stage::new(Scene::new());
        stage.post_process.tone_map = ToneMapMode::Linear;
        let glyph = MeshData::from_vertices(
            [
                [-0.5, -0.5],
                [-0.1, -0.5],
                [-0.1, 0.5],
                [-0.5, 0.5],
                [-0.1, -0.5],
                [0.5, -0.5],
                [0.5, -0.1],
                [-0.1, -0.1],
            ]
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, 0.0),
                normal: Vec3::Z,
                uv: [0.0; 2],
            })
            .to_vec(),
            vec![0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7],
        )
        .unwrap();
        let mesh = stage.meshes.insert(glyph);
        let palette = PALETTE.map(|color| stage.materials.insert(material(color)));
        let cell = 2.0 / side as f32;
        let mut parents = Vec::new();
        for gy in 0..side / 4 {
            for gx in 0..side / 4 {
                let parent = stage
                    .scene
                    .add_root(Node::new(format!("group-{gx}-{gy}")))
                    .unwrap();
                parents.push((parent, gx, gy));
                for ly in 0..4 {
                    for lx in 0..4 {
                        let mut leaf = Node::new(format!("glyph-{gx}-{gy}-{lx}-{ly}"));
                        leaf.transform_mut().set_translation(Vec3::new(
                            (lx as f32 - 1.5) * cell,
                            (1.5 - ly as f32) * cell,
                            0.0,
                        ));
                        leaf.transform_mut().set_scale(Vec3::ONE * (0.8 * cell));
                        let node = stage.scene.add_child(parent, leaf).unwrap();
                        let color = ((gx + 2 * gy + ly + 2 * lx) % 4) as usize;
                        stage.attach(node, mesh, palette[color]).unwrap();
                        stage
                            .set_node_shadows(
                                node,
                                NodeShadows {
                                    cast: false,
                                    receive: true,
                                },
                            )
                            .unwrap();
                    }
                }
            }
        }
        assert_eq!(parents.len(), (side * side / 16) as usize);
        Self {
            stage,
            parents,
            palette,
            side,
        }
    }

    fn frame(&mut self, phase: u32) -> Frame {
        let cell = 2.0 / self.side as f32;
        let sq = std::f32::consts::FRAC_1_SQRT_2;
        // Same authored quarter-turn and parent offsets as the R45 dynamic
        // workload. No world-matrix assignment directly to the leaves.
        let rotations = [
            Quat::IDENTITY,
            Quat::new(sq, 0.0, 0.0, sq),
            Quat::new(0.0, 0.0, 0.0, 1.0),
            Quat::new(-sq, 0.0, 0.0, sq),
        ];
        let shift = if phase.is_multiple_of(2) { -1.0 } else { 1.0 } * cell / 16.0;
        for &(id, gx, gy) in &self.parents {
            let mut node = self.stage.scene.node_mut(id).unwrap();
            let t = node.transform_mut();
            t.set_translation(Vec3::new(
                -1.0 + (gx as f32 + 0.5) * 4.0 * cell + shift,
                1.0 - (gy as f32 + 0.5) * 4.0 * cell,
                0.0,
            ));
            t.set_rotation(rotations[((phase + gx + 2 * gy) % 4) as usize]);
        }
        let eye = Vec3::Z * 3.0;
        let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
        let projection =
            Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_3, W as f32 / H as f32, 0.1, 10.0)
                .unwrap();
        let mut frame = self
            .stage
            .extract_with_camera(view, projection, eye, true)
            .unwrap();
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        assert_eq!(frame.draws.len(), (self.side * self.side) as usize);
        assert!(frame.shadow_casters.is_empty());
        frame
    }
}

fn prepare(frame: &Frame, full: bool, disable: bool) -> (Prepared, (usize, usize)) {
    measure(disable, || {
        Prepared::new(frame, 0, W, H, true, full, false).unwrap()
    })
}

fn batch_exact(a: &[Batch], b: &[Batch]) {
    assert_eq!(a.len(), b.len());
    for (x, y) in a.iter().zip(b) {
        assert_eq!(x.key, y.key);
        assert_eq!(x.range, y.range);
        assert_eq!(x.transparent, y.transparent);
        assert_eq!(x.flat, y.flat);
        assert_eq!(x.untextured_unlit_opaque, y.untextured_unlit_opaque);
        assert_eq!(x.static_unlit_opaque, y.static_unlit_opaque);
    }
}

fn prepared_exact(a: &Prepared, b: &Prepared) {
    assert_eq!(
        bytemuck::cast_slice::<DrawRecordV5, u8>(&a.draw_records),
        bytemuck::cast_slice::<DrawRecordV5, u8>(&b.draw_records)
    );
    assert_eq!(
        bytemuck::cast_slice::<PhysicalMaterialUniformV5, u8>(&a.materials),
        bytemuck::cast_slice::<PhysicalMaterialUniformV5, u8>(&b.materials)
    );
    for (x, y) in [
        (&a.batches, &b.batches),
        (&a.line_batches, &b.line_batches),
        (&a.point_batches, &b.point_batches),
        (&a.flat_batches, &b.flat_batches),
        (&a.caster_batches, &b.caster_batches),
        (&a.selected_batches, &b.selected_batches),
    ] {
        batch_exact(x, y);
    }
    assert_eq!(a.stats, b.stats);
    assert_eq!(a.skin_matrices, b.skin_matrices);
    assert_eq!(a.morph_weights, b.morph_weights);
}

fn exact_hierarchy(frame: &Frame, data: &Prepared) {
    let n = frame.draws.len();
    assert_eq!(data.materials.len(), 4);
    assert_eq!(data.stats.instances, n as u32);
    assert_eq!(data.stats.triangles, n as u64 * 4);
    assert_eq!(data.batches.len(), 1);
    let batch = &data.batches[0];
    assert_eq!(batch.range, 0..n as u32);
    assert!(batch.untextured_unlit_opaque && batch.static_unlit_opaque);
    assert!(!batch.transparent && !batch.flat);
    assert_eq!(batch.key, BatchKey::from_draw(&frame.draws[0]));
    assert_eq!(data.draw_records.len(), n);
    let mut seen = Vec::<[u8; 240]>::new();
    let mut sources = std::collections::HashSet::new();
    for (draw, rec) in frame.draws.iter().zip(&data.draw_records) {
        assert_eq!(BatchKey::from_draw(draw), batch.key);
        assert_eq!(rec.model, mat4_cols(draw.model));
        assert_eq!(rec.normal, mat4_cols(draw.normal));
        assert_eq!(rec.meta[1..], [0, 0, 0]);
        assert_eq!(rec.morph_meta, [0, 8, 0, 0]);
        sources.insert(Arc::as_ptr(&draw.material));
        let packed = pack_material(&draw.material);
        let bytes: [u8; 240] = bytemuck::bytes_of(&packed).try_into().unwrap();
        let expected = seen.iter().position(|x| x == &bytes).unwrap_or_else(|| {
            seen.push(bytes);
            seen.len() - 1
        });
        assert_eq!(rec.meta[0] as usize, expected);
        assert_eq!(bytemuck::bytes_of(&data.materials[expected]), bytes);
    }
    assert_eq!(sources.len(), 4);
    assert_eq!(seen.len(), 4);
}

#[test]
fn r47_material_memo_hierarchy_exact_work_and_records() {
    let (mut rows, mut red) = (0, 0);
    for side in [16, 32] {
        let mut hierarchy = Hierarchy::new(side);
        let mut previous = None;
        for phase in 0..4 {
            let frame = hierarchy.frame(phase);
            let n = frame.draws.len();
            let current = frame.draws.iter().map(|d| d.model).collect::<Vec<_>>();
            assert_ne!(previous.as_ref(), Some(&current), "moving parents");
            previous = Some(current);
            for full in [true, false] {
                let (actual, work) = prepare(&frame, full, false);
                let (reference, old) = prepare(&frame, full, true);
                assert_eq!(old, (n, n));
                prepared_exact(&actual, &reference);
                exact_hierarchy(&frame, &actual);
                // All exact content and order controls precede the targeted
                // work-count assertion; baseline must execute every phase.
                red += usize::from(work != (4, 4));
                rows += 1;
                println!(
                    "R47_MATERIAL_HIERARCHY side={side} phase={phase} full={full} instances={n} packs={} hashes={} reference={}/{} exact=true",
                    work.0, work.1, old.0, old.1
                );
            }
        }
    }
    assert_eq!(rows, 16);
    assert_eq!(
        red, 0,
        "repeated immutable opaque materials must pack/hash once per exact use and frame"
    );
}

fn mixed(frame: &Frame) -> Frame {
    let mut frame = frame.clone();
    let a = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
    let b = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
    let m = material([0.0, 0.6, 0.2, 1.0]);
    let mats = [
        Arc::new(m.clone()),
        Arc::new(m.clone()),
        Arc::new(material([-0.0, 0.6, 0.2, 1.0])),
        Arc::new(Material {
            alpha_cutoff: Some(0.0),
            ..m.clone()
        }),
        Arc::new(Material {
            texture: Some(a.clone()),
            ..m.clone()
        }),
        Arc::new(Material {
            texture: Some(b),
            ..m.clone()
        }),
        Arc::new(Material {
            texture: Some(a),
            alpha_cutoff: Some(0.5),
            ..m.clone()
        }),
        Arc::new(Material {
            blend: true,
            base_color: [0.9, 0.2, 0.1, 0.5],
            ..m
        }),
    ];
    for (i, draw) in frame.draws.iter_mut().enumerate() {
        draw.material = mats[i % mats.len()].clone();
        draw.shadows.receive = (i / mats.len()).is_multiple_of(2);
        draw.selected = i.is_multiple_of(17);
    }
    frame
}

#[test]
fn r47_material_memo_distinct_mixed_and_snapshot_controls() {
    let mut hierarchy = Hierarchy::new(16);
    let original = hierarchy.frame(0);
    let mut distinct = original.clone();
    for d in &mut distinct.draws {
        d.material = Arc::new((*d.material).clone());
    }
    let mut unique = distinct.clone();
    for (i, d) in unique.draws.iter_mut().enumerate() {
        d.material = Arc::new(material([i as f32 / 255.0, 0.25, 0.75, 1.0]));
    }
    let mixed = mixed(&original);
    let mut reversed = mixed.clone();
    reversed.draws.reverse();
    let mut tiny = original.clone();
    tiny.draws.truncate(1);
    hierarchy
        .stage
        .materials
        .replace(hierarchy.palette[0], material([0.3, 0.9, 0.1, 1.0]))
        .unwrap();
    let changed = hierarchy.frame(1);
    for full in [true, false] {
        for (label, frame, count) in [
            ("distinct_equal", &distinct, Some(4)),
            ("distinct_unique", &unique, Some(256)),
            ("mixed", &mixed, None),
            ("reversed", &reversed, None),
            ("tiny", &tiny, Some(1)),
            ("changed", &changed, Some(4)),
            ("old_snapshot", &original, Some(4)),
        ] {
            let (actual, work) = prepare(frame, full, false);
            let (reference, old) = prepare(frame, full, true);
            prepared_exact(&actual, &reference);
            if let Some(count) = count {
                assert_eq!(actual.materials.len(), count);
            }
            if matches!(label, "distinct_equal" | "distinct_unique" | "tiny") {
                assert_eq!(work, old);
            }
            if matches!(label, "mixed" | "reversed") {
                assert!(!actual.selected_batches.is_empty());
                assert!(actual.batches.iter().any(|b| b.transparent));
                assert!(actual.materials.iter().any(|m| m.flags[0] & 512 != 0));
                assert!(
                    actual
                        .materials
                        .iter()
                        .any(|m| m.base_color[0].to_bits() == (-0.0f32).to_bits())
                );
                assert!(actual.batches.iter().any(|b| b.key.textures[0] != 0));
            }
            if label == "changed" {
                assert!(
                    actual
                        .materials
                        .iter()
                        .any(|m| m.base_color == [0.3, 0.9, 0.1, 1.0])
                );
                assert!(!actual.materials.iter().any(|m| m.base_color == PALETTE[0]));
            }
            if label == "old_snapshot" {
                assert!(actual.materials.iter().any(|m| m.base_color == PALETTE[0]));
                assert!(
                    !actual
                        .materials
                        .iter()
                        .any(|m| m.base_color == [0.3, 0.9, 0.1, 1.0])
                );
            }
            println!(
                "R47_MATERIAL_CONTROL {label} full={full} rows={} work={}/{} reference={}/{} exact=true",
                actual.materials.len(),
                work.0,
                work.1,
                old.0,
                old.1
            );
        }
    }
}

fn expected_byte(x: f32) -> u8 {
    let x = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1.0 / 2.4) - 0.055
    };
    (x * 255.0).round() as u8
}

fn image_control(rgba: &[u8]) {
    assert_eq!(rgba.len(), (W * H * 4) as usize);
    assert_eq!(rgba[..4], [0, 0, 0, 255]);
    assert!(rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
    for color in PALETTE {
        let expected = [
            expected_byte(color[0]),
            expected_byte(color[1]),
            expected_byte(color[2]),
        ];
        assert!(
            rgba.as_chunks::<4>()
                .0
                .iter()
                .filter(|p| p[..3].iter().zip(expected).all(|(a, b)| a.abs_diff(b) <= 2))
                .count()
                > 24,
            "missing authored color {color:?}"
        );
    }
}

#[test]
#[ignore = "actual software Vulkan adapter required; use explicit Vulkan ICD in native gate"]
fn r47_material_memo_same_device_dynamic_images() {
    for (force_tier1, samples, tier) in [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .expect("actual software Vulkan adapter");
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        println!(
            "R47_MATERIAL_ADAPTER {tier:?} samples={samples} {:?}",
            gpu.adapter_info()
        );
        let mut hierarchy = Hierarchy::new(32);
        let mut previous = None;
        for phase in 0..4 {
            let frame = hierarchy.frame(phase);
            let (reference, old) = measure(true, || gpu.render_to_rgba(&frame, W, H).unwrap());
            let (actual, work) = measure(false, || gpu.render_to_rgba(&frame, W, H).unwrap());
            let (repeat, steady) = measure(false, || gpu.render_to_rgba(&frame, W, H).unwrap());
            image_control(&reference.rgba);
            assert_eq!(actual.rgba, reference.rgba);
            assert_eq!(repeat.rgba, actual.rgba);
            assert_eq!(actual.stats, repeat.stats);
            assert_eq!(actual.stats.instances, 1024);
            assert_eq!(actual.stats.triangles, 4096);
            assert_eq!(actual.stats.color_draws, 1);
            assert_eq!(actual.stats.shadow_draws, 0);
            assert_eq!(
                (actual.stats.resident_meshes, actual.stats.resident_textures),
                (1, 0)
            );
            assert_eq!(actual.stats.mesh_uploads + actual.stats.texture_uploads, 0);
            assert_eq!(old, (1024, 1024));
            assert_eq!(work, steady);
            assert_eq!(work, (4, 4));
            assert_ne!(previous.as_ref(), Some(&actual.rgba));
            previous = Some(actual.rgba);
            gpu.check_errors().unwrap();
            println!(
                "R47_MATERIAL_GPU {tier:?} samples={samples} phase={phase} work={}/{} reference={}/{} exact_rgba=true draws=1 instances=1024",
                work.0, work.1, old.0, old.1
            );
        }
        let mixed = mixed(&hierarchy.frame(0));
        let reference = measure(true, || gpu.render_to_rgba(&mixed, W, H).unwrap()).0;
        let actual = measure(false, || gpu.render_to_rgba(&mixed, W, H).unwrap()).0;
        assert_eq!(actual.rgba, reference.rgba);
        assert!(
            actual
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|p| p[..3] != [0, 0, 0])
                .count()
                > 24
        );
        assert!(actual.stats.color_draws > 1);
        assert!(actual.stats.resident_textures >= 2);
        gpu.check_errors().unwrap();
        println!(
            "R47_MATERIAL_GPU_MIXED {tier:?} samples={samples} exact_rgba=true draws={}",
            actual.stats.color_draws
        );
    }
}

#[test]
fn r47_material_memo_bounded_collision_and_distinct_trial() {
    let mut hierarchy = Hierarchy::new(16);
    let mut frame = hierarchy.frame(0);
    for (i, d) in frame.draws.iter_mut().enumerate() {
        d.material = Arc::new(material([i as f32 / 255.0, 0.2, 0.3, 1.0]));
    }
    let mut buckets: [Vec<&Draw>; OPAQUE_MEMO_SLOTS] = std::array::from_fn(|_| Vec::new());
    for draw in &frame.draws {
        let key = OpaqueMaterialKey {
            source: Arc::as_ptr(&draw.material),
            receive: draw.shadows.receive,
            textures: [0; 5],
        };
        buckets[key.bucket()].push(draw);
    }
    let collided = &buckets.iter().max_by_key(|b| b.len()).unwrap()[..OPAQUE_MEMO_PROBES + 1];
    let mut memo = OpaqueMaterialMemo::new(frame.draws.len());
    let mut rows = MaterialRows::default();
    // Every collision candidate has a distinct authored base factor, so
    // the independently packed first-seen rows must be 0..5, in this order.
    let reference = collided
        .iter()
        .map(|draw| pack_draw_material(draw))
        .collect::<Vec<_>>();
    let (_, work) = measure(false, || {
        for _ in 0..32 {
            for (expected, draw) in collided.iter().enumerate() {
                let got = memo.row(draw, [0; 5], &mut rows, || pack_draw_material(draw));
                assert_eq!(got as usize, expected);
                assert_eq!(
                    bytemuck::bytes_of(&rows.rows[got as usize]),
                    bytemuck::bytes_of(&reference[expected])
                );
            }
        }
    });
    assert_eq!(work, (36, 36));
    assert_eq!(memo.slots.iter().flatten().count(), OPAQUE_MEMO_PROBES);
    assert!(memo.enabled && memo.saw_reuse);
    assert_eq!(rows.rows.len(), OPAQUE_MEMO_PROBES + 1);
    assert_eq!(
        bytemuck::cast_slice::<_, u8>(&rows.rows),
        bytemuck::cast_slice::<_, u8>(&reference)
    );

    let mut memo = OpaqueMaterialMemo::new(frame.draws.len());
    let mut rows = MaterialRows::default();
    let (_, work) = measure(false, || {
        for d in &frame.draws[..OPAQUE_MEMO_TRIAL] {
            let _ = memo.row(d, [0; 5], &mut rows, || pack_draw_material(d));
        }
        assert!(!memo.enabled && !memo.saw_reuse);
        let original = memo.row(&frame.draws[0], [0; 5], &mut rows, || {
            pack_draw_material(&frame.draws[0])
        });
        assert_eq!(original, 0);
    });
    assert_eq!(work, (OPAQUE_MEMO_TRIAL + 1, OPAQUE_MEMO_TRIAL + 1));
    assert_eq!(rows.rows.len(), OPAQUE_MEMO_TRIAL);

    // Same source with different receive-shadow and actual binding identity
    // can never return a cached row for the other use, even if numerical
    // factors happen to be identical. Texture identity is a full-key check.
    let mut row_draw = frame.draws[0].clone();
    let a = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
    let b = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
    let ta = [Arc::as_ptr(&a) as usize, 0, 0, 0, 0];
    let tb = [Arc::as_ptr(&b) as usize, 0, 0, 0, 0];
    let mut memo = OpaqueMaterialMemo::new(64);
    let mut rows = MaterialRows::default();
    let first = memo.row(&row_draw, ta, &mut rows, || pack_draw_material(&row_draw));
    let bound = memo.row(&row_draw, tb, &mut rows, || pack_draw_material(&row_draw));
    row_draw.shadows.receive = false;
    let receive = memo.row(&row_draw, ta, &mut rows, || pack_draw_material(&row_draw));
    assert_eq!([first, bound, receive], [0, 1, 2]);
    assert_eq!(
        bytemuck::bytes_of(&rows.rows[0]),
        bytemuck::bytes_of(&rows.rows[1])
    );
    assert_eq!(rows.rows[2].flags[0], rows.rows[0].flags[0] | 512);
    row_draw.shadows.receive = true;
    let repeated = memo.row(&row_draw, ta, &mut rows, || pack_draw_material(&row_draw));
    assert_eq!(repeated, first);
    println!(
        "R47_MATERIAL_BOUND collision_packs=36 collision_rows=5 slots={} probes={} distinct_disable={} texture_receive_exact=true",
        OPAQUE_MEMO_SLOTS, OPAQUE_MEMO_PROBES, OPAQUE_MEMO_TRIAL
    );
}

#[test]
#[ignore = "actual software Vulkan adapter required; use explicit Vulkan ICD in native gate"]
fn r47_material_memo_same_device_depth_ties_and_coverage() {
    // Visible opaque draws with different authored material rows, strict
    // nearer-wins and equal-depth first-wins at the center. Source order is
    // deliberate and is not changed by material allocation identity.
    let mut scene = Scene::new();
    let mesh = Arc::new(MeshData::plane(0.18, 0.18).unwrap());
    let red = Arc::new(material([1.0, 0.0, 0.0, 1.0]));
    let green = Arc::new(material([0.0, 1.0, 0.0, 1.0]));
    let blue = Arc::new(material([0.0, 0.0, 1.0, 1.0]));
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    let mut push = |x, y, z, mat: &Arc<Material>| {
        let node = scene.add_root(Node::new("memo depth")).unwrap();
        frame.draws.push(
            Draw::new(
                node,
                mesh.clone(),
                mat.clone(),
                Mat4::from_translation(Vec3::new(x, y, z)),
            )
            .unwrap(),
        );
    };
    for y in 0u32..8 {
        for x in 0u32..8 {
            if (3..=4).contains(&x) && (3..=4).contains(&y) {
                continue;
            }
            push(
                -0.8 + x as f32 * (1.6 / 7.0),
                -0.8 + y as f32 * (1.6 / 7.0),
                0.4,
                if (x + y).is_multiple_of(2) {
                    &red
                } else {
                    &blue
                },
            );
        }
    }
    push(0.0, 0.0, 0.8, &blue);
    push(0.0, 0.0, 0.2, &red);
    push(0.0, 0.0, 0.2, &green);
    let mut reversed = frame.clone();
    let n = reversed.draws.len();
    reversed.draws.swap(n - 2, n - 1);
    for (force_tier1, samples, tier) in [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .expect("actual software Vulkan adapter");
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        assert_eq!(gpu.sample_count(), samples);
        for (label, f, expected) in [
            ("red_first", &frame, [255, 0, 0, 255]),
            ("green_first", &reversed, [0, 255, 0, 255]),
        ] {
            let (reference, old) = measure(true, || gpu.render_to_rgba(f, W, H).unwrap());
            let (actual, work) = measure(false, || gpu.render_to_rgba(f, W, H).unwrap());
            assert_eq!(old, (n, n));
            assert_eq!(work, (3, 3));
            assert_eq!(actual.rgba, reference.rgba);
            assert_eq!(actual.stats.color_draws, 1);
            assert_eq!(actual.stats.instances, n as u32);
            let center = ((H / 2 * W + W / 2) * 4) as usize;
            assert_eq!(actual.rgba[center..center + 4], expected);
            assert_eq!(actual.rgba[..4], [0, 0, 0, 255]);
            gpu.check_errors().unwrap();
            println!(
                "R47_MATERIAL_DEPTH {tier:?} samples={samples} order={label} work=3/3 reference={n}/{n} exact_rgba=true center={expected:?}"
            );
        }
    }
}

// R53 measures the actual peak retained items in the existing opaque group
// vectors, not allocator RSS or the final GPU record-buffer allocation.
// Reuse this fixture's R47 hierarchy and independently packed record controls.
fn r53_storage(frame: &Frame) -> (usize, usize, usize) {
    let (size, count, capacity) = R53_OPAQUE_STORAGE.get();
    let expected = frame
        .draws
        .iter()
        .filter(|d| {
            d.layer_mask & frame.layer_mask != 0
                && !d.mesh.indices().is_empty()
                && !d.material.fully_masked()
                && d.mesh.topology() == Topology::TriangleList
                && !d.material.transparent()
        })
        .count();
    assert_eq!(count, expected);
    assert!(capacity >= count);
    (size, count, capacity)
}

fn r53_write(name: &str, data: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R53_DEFERRED_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join(name), data).unwrap();
    }
}

fn r53_prepared_bytes(p: &Prepared) -> Vec<u8> {
    let mut raw = Vec::<u8>::new();
    let mut field = |bytes: &[u8]| {
        raw.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
        raw.extend_from_slice(bytes);
    };
    for bytes in [
        bytemuck::cast_slice(&p.draw_records),
        bytemuck::cast_slice(&p.materials),
        bytemuck::cast_slice(&p.skin_matrices),
        bytemuck::cast_slice(&p.morph_weights),
        bytemuck::cast_slice(&p.flat_vertices),
        bytemuck::cast_slice(&p.lights),
        bytemuck::cast_slice(&p.cluster_cells),
        bytemuck::cast_slice(&p.cluster_indices),
        bytemuck::bytes_of(&p.globals),
        bytemuck::bytes_of(&p.csm),
    ] {
        field(bytes);
    }
    // Pointer addresses differ by process, but canonical first-seen identities
    // and every original group/range/eligibility bit must agree.
    let mut meshes = HashMap::<usize, usize>::new();
    let mut textures = HashMap::<usize, usize>::new();
    let mut batch_desc = String::new();
    for (lane, batches) in [
        ("opaque_blend", &p.batches),
        ("lines", &p.line_batches),
        ("points", &p.point_batches),
        ("flat", &p.flat_batches),
        ("caster", &p.caster_batches),
        ("selected", &p.selected_batches),
    ] {
        use std::fmt::Write as _;
        writeln!(&mut batch_desc, "{lane} {}", batches.len()).unwrap();
        for b in batches {
            let next = meshes.len() + 1;
            let mesh = *meshes.entry(b.key.mesh).or_insert(next);
            let tex = b.key.textures.map(|key| {
                let next = textures.len() + 1;
                if key == 0 {
                    0
                } else {
                    *textures.entry(key).or_insert(next)
                }
            });
            writeln!(
                &mut batch_desc,
                "{mesh} {tex:?} {:?} {} {} {:?} {} {} {} {}",
                b.key.topology,
                b.key.double_sided,
                b.key.casts,
                b.range,
                b.transparent,
                b.flat,
                b.untextured_unlit_opaque,
                b.static_unlit_opaque
            )
            .unwrap();
        }
    }
    field(batch_desc.as_bytes());
    field(format!("{:?}", p.stats).as_bytes());
    raw
}

fn r53_mixed_pose_caster(frame: &Frame) -> Frame {
    use tria_geometry::MorphTarget;
    use tria_render::{CsmSettings, SkinPalette};
    let mut f = mixed(frame);
    let geom = f.draws[0].mesh.as_ref().clone();
    let n = geom.vertices().len();
    let posed = Arc::new(
        geom.with_skinning(vec![[0; 4]; n], vec![[1.0, 0.0, 0.0, 0.0]; n])
            .unwrap()
            .with_morph_targets(vec![
                MorphTarget {
                    position_deltas: vec![[0.125, 0.0, 0.0]; n],
                    ..Default::default()
                },
                MorphTarget {
                    position_deltas: vec![[0.0, 0.125, 0.0]; n],
                    ..Default::default()
                },
            ])
            .unwrap(),
    );
    f.skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY; 2]));
    f.skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_translation(Vec3::new(
            0.125, 0.0, 0.0,
        ))]));
    for (i, weights) in [vec![0.25, 0.5], vec![0.75, 0.125]].into_iter().enumerate() {
        f.draws[i].mesh = posed.clone();
        f.draws[i].skin_index = Some(1);
        f.draws[i].morph_weights = weights;
        f.draws[i].selected = true;
    }
    f.draws[2].mesh = posed;
    f.draws[3].material = Arc::new(Material {
        alpha_cutoff: Some(2.0),
        ..(*f.draws[3].material).clone()
    });
    f.layer_mask = 1;
    f.draws[4].layer_mask = 2;
    f.draws[5].shadows.cast = true;
    let mut caster = f.draws.pop().unwrap();
    caster.material = Arc::new(material([0.5, 0.5, 0.5, 1.0]));
    caster.model = Mat4::from_translation(Vec3::new(9.0, 0.0, 0.0));
    caster.normal = caster.model.inverse_transpose_affine().unwrap();
    caster.prev_model = caster.model;
    caster.shadows.cast = true;
    f.shadow_casters.push(caster);
    f.csm = Some(CsmSettings {
        resolution: 128,
        ..Default::default()
    });
    f
}

#[test]
fn r53_deferred_opaque_records_exact_storage() {
    let mut red = 0;
    let mut rows = 0;
    let mut total_live = 0;
    let mut total_reserved = 0;
    let mut check = |name: &str, frame: &Frame, full: bool, ordinary: bool| {
        let (actual, _) = prepare(frame, full, false);
        let (size, count, capacity) = r53_storage(frame);
        let (reference, _) = prepare(frame, full, true);
        prepared_exact(&actual, &reference);
        if ordinary {
            exact_hierarchy(frame, &actual);
        }
        let raw = r53_prepared_bytes(&actual);
        assert_eq!(raw, r53_prepared_bytes(&reference));
        r53_write(&format!("{name}-{full}.prepared"), &raw);
        if name.starts_with("pose") {
            assert!(
                actual
                    .draw_records
                    .iter()
                    .any(|r| r.meta[1..3] == [2, 1] && r.morph_meta[0] == 2)
            );
            assert_eq!(actual.morph_weights, [0.25, 0.5, 0.75, 0.125]);
            assert!(!actual.selected_batches.is_empty());
            assert!(!actual.caster_batches.is_empty());
            assert!(actual.batches.iter().any(|b| b.transparent));
            assert!(actual.stats.shadow_draws > 0);
        }
        rows += 1;
        total_live += size * count;
        total_reserved += size * capacity;
        red += usize::from(count > 0 && size > 64);
        println!(
            "R53_DEFERRED_PREP {name} full={full} size={size} count={count} capacity={capacity} live={} reserved={} exact=true",
            size * count,
            size * capacity
        );
    };
    for side in [16, 32] {
        let mut hierarchy = Hierarchy::new(side);
        for phase in 0..4 {
            let frame = hierarchy.frame(phase);
            for full in [true, false] {
                check(&format!("hierarchy-{side}-{phase}"), &frame, full, true);
            }
        }
        if side == 16 {
            let original = hierarchy.frame(0);
            let mixed = mixed(&original);
            let mut reverse = mixed.clone();
            reverse.draws.reverse();
            let pose = r53_mixed_pose_caster(&original);
            let mut tiny = original.clone();
            tiny.draws.truncate(1);
            let mut empty = original.clone();
            empty.draws.clear();
            for full in [true, false] {
                for (name, f) in [
                    ("mixed", &mixed),
                    ("reverse", &reverse),
                    ("pose", &pose),
                    ("tiny", &tiny),
                    ("empty", &empty),
                ] {
                    check(name, f, full, false);
                }
            }
        }
    }
    assert_eq!(rows, 26);
    println!(
        "R53_DEFERRED_TOTAL rows={rows} logical={total_live} reserved={total_reserved} target_red={red}"
    );
    assert_eq!(
        red, 0,
        "temporary opaque vector should retain metadata, not full matrices"
    );
}

#[test]
#[ignore = "actual software Vulkan adapter required; use explicit Vulkan ICD in native gate"]
fn r53_deferred_opaque_same_backend_images() {
    let mut red = 0;
    let mut rows = 0;
    for (mode, (force_tier1, samples, tier)) in [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ]
    .into_iter()
    .enumerate()
    {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .expect("actual software Vulkan adapter");
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        println!(
            "R53_DEFERRED_ADAPTER mode={mode} {tier:?} samples={samples} {:?}",
            gpu.adapter_info()
        );
        let mut run = |name: &str, frame: &Frame, ordinary: bool| {
            let a = gpu.render_to_rgba(frame, W, H).unwrap();
            let (size, count, capacity) = r53_storage(frame);
            let b = gpu.render_to_rgba(frame, W, H).unwrap();
            assert_eq!(a.rgba, b.rgba);
            assert_eq!(b.rgba.len(), (W * H * 4) as usize);
            assert_eq!(b.stats.mesh_uploads + b.stats.texture_uploads, 0);
            if ordinary {
                image_control(&b.rgba);
                assert_eq!(b.stats.instances, count as u32);
                assert_eq!(b.stats.triangles, count as u64 * 4);
                assert_eq!(b.stats.color_draws, 1);
                assert_eq!(b.stats.shadow_draws, 0);
            } else {
                assert!(
                    b.rgba
                        .as_chunks::<4>()
                        .0
                        .iter()
                        .filter(|p| p[..3] != [0, 0, 0])
                        .count()
                        > 24
                );
                assert!(b.stats.color_draws > 1);
                if name == "pose" {
                    assert!(b.stats.shadow_draws > 0);
                }
            }
            r53_write(&format!("gpu-{mode}-{name}.rgba"), &b.rgba);
            r53_write(
                &format!("gpu-{mode}-{name}.stats"),
                format!("{:?}\n", b.stats).as_bytes(),
            );
            gpu.check_errors().unwrap();
            red += usize::from(count > 0 && size > 64);
            rows += 1;
            println!(
                "R53_DEFERRED_GPU mode={mode} {name} size={size} count={count} capacity={capacity} instances={} draws={} shadows={} exact=true",
                b.stats.instances, b.stats.color_draws, b.stats.shadow_draws
            );
        };
        for side in [16, 32] {
            let mut hierarchy = Hierarchy::new(side);
            for phase in 0..4 {
                let f = hierarchy.frame(phase);
                run(&format!("hierarchy-{side}-{phase}"), &f, true);
            }
            if side == 16 {
                let original = hierarchy.frame(0);
                let mixed = mixed(&original);
                let pose = r53_mixed_pose_caster(&original);
                run("mixed", &mixed, false);
                run("pose", &pose, false);
            }
        }
    }
    assert_eq!(rows, 30);
    println!("R53_DEFERRED_GPU_TOTAL rows={rows} target_red={red}");
    assert_eq!(red, 0, "temporary opaque vector retains full matrices");
}

#[test]
#[ignore = "observational native host preparation timing, not a performance threshold"]
fn r53_deferred_opaque_host_preparation_samples() {
    use std::{hint::black_box, time::Instant};
    for side in [16, 32] {
        let mut hierarchy = Hierarchy::new(side);
        let frame = hierarchy.frame(1);
        for _ in 0..4 {
            black_box(Prepared::new(black_box(&frame), 0, W, H, true, true, false).unwrap());
        }
        let mut raw = Vec::new();
        for _ in 0..15 {
            let start = Instant::now();
            for _ in 0..16 {
                black_box(Prepared::new(black_box(&frame), 0, W, H, true, true, false).unwrap());
            }
            raw.push(start.elapsed().as_nanos() / 16);
        }
        println!(
            "R53_DEFERRED_TIME side={side} 15x16 ns_per_prepare={raw:?} storage={:?}",
            R53_OPAQUE_STORAGE.get()
        );
    }
}
