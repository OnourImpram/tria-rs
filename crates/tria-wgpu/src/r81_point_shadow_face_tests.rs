//! Actual native point-shadow batch submission and complete image witness.
//! Observer is invoked only after the real indexed shadow draw call.
use super::*;
use std::{cell::RefCell, path::Path};
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CsmSettings, Draw, LightShadow, Material, NodeShadows, PointLight, SpotLight, Sun, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 128;
const RES: u32 = 1024;
const AXES: [Vec3; 6] = [
    Vec3::X,
    Vec3::new(-1.0, 0.0, 0.0),
    Vec3::Y,
    Vec3::new(0.0, -1.0, 0.0),
    Vec3::Z,
    Vec3::new(0.0, 0.0, -1.0),
];
const ALL_FACES: u32 = 63;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Call {
    layer: u32,
    start: u32,
    end: u32,
    indices: u32,
    first_instance: u32,
}
thread_local! {
    static ACTIVE: RefCell<Option<Vec<Call>>> = const { RefCell::new(None) };
}

// Call after either actual pass.draw_indexed route. start/end are the
// original packed record range, including in the sliced draw-id fallback.
pub(super) fn submitted(
    layer: u32,
    range: &std::ops::Range<u32>,
    indices: u32,
    first_instance: bool,
) {
    ACTIVE.with(|slot| {
        if let Some(trace) = slot.borrow_mut().as_mut() {
            trace.push(Call {
                layer,
                start: range.start,
                end: range.end,
                indices,
                first_instance: u32::from(first_instance),
            });
        }
    });
}

fn begin() {
    ACTIVE.with(|slot| assert!(slot.borrow_mut().replace(Vec::new()).is_none()));
}

fn end() -> Vec<Call> {
    ACTIVE.with(|slot| slot.borrow_mut().take().unwrap())
}

fn basis(forward: Vec3) -> (Vec3, Vec3) {
    let up = if forward.y.abs() > 0.98 {
        Vec3::Z
    } else {
        Vec3::Y
    };
    let right = forward.cross(up).try_normalize().unwrap();
    (right, right.cross(forward))
}

fn receiver_model(forward: Vec3, target: Vec3) -> Mat4 {
    let (u, v) = basis(forward);
    let n = -forward;
    Mat4::from_cols([
        u.x, u.y, u.z, 0.0, v.x, v.y, v.z, 0.0, n.x, n.y, n.z, 0.0, target.x, target.y, target.z,
        1.0,
    ])
}

fn node(scene: &mut Scene) -> tria_scene::NodeId {
    scene.add_root(Node::new("R81 authored instance")).unwrap()
}

fn material() -> Arc<Material> {
    Arc::new(Material {
        base_color: [0.65, 0.65, 0.65, 1.0],
        roughness: 1.0,
        ..Default::default()
    })
}

fn receive_frame(
    scene: &mut Scene,
    forward: Vec3,
    eye_distance: f32,
    receiver_distance: f32,
) -> Frame {
    let eye = forward * eye_distance;
    let target = forward * receiver_distance;
    let (_, up) = basis(forward);
    let view = Mat4::look_at_rh(eye, target, up).unwrap();
    let projection = Mat4::orthographic_rh_zo(-2.0, 2.0, -2.0, 2.0, 0.125, 12.0).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.0; 3];
    f.sun.color = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.0;
    f.layer_mask = 1;
    f.lights.points.push(PointLight {
        position: Vec3::ZERO,
        color: [1.0; 3],
        intensity: 120.0,
        range: 12.0,
    });
    f.lights.point_shadows.push(LightShadow {
        near: 0.125,
        ..Default::default()
    });
    f.draws.push(
        Draw::new(
            node(scene),
            Arc::new(MeshData::plane(4.0, 4.0).unwrap()),
            material(),
            receiver_model(forward, target),
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: true,
        })
        .with_layer_mask(1),
    );
    f
}

fn box_mesh(side: f32) -> Arc<MeshData> {
    Arc::new(MeshData::cuboid(side, side, side).unwrap())
}

fn caster(scene: &mut Scene, mesh: Arc<MeshData>, mat: Arc<Material>, center: Vec3) -> Draw {
    Draw::new(node(scene), mesh, mat, Mat4::from_translation(center))
        .unwrap()
        .with_shadows(NodeShadows {
            cast: true,
            receive: false,
        })
        .with_layer_mask(1)
}

fn clear_shadows(f: &Frame) -> Frame {
    let mut clear = f.clone();
    clear.csm = None;
    clear.lights.point_shadows.clear();
    clear.lights.spot_shadows.clear();
    clear
}

// Each arc is a distinct immutable mesh key. Four instances share each
// key. For every face 32 boxes are all between 3.875 and 4.125 along its
// axis, with transverse extrema <=1.0. Thus every other face has a
// common strict excluding side plane (even including padded projection).
fn primary(scene: &mut Scene, f: &mut Frame) {
    let mat = material();
    for axis in AXES {
        let (u, v) = basis(axis);
        for j in 0..8 {
            let mesh = box_mesh(0.25);
            for k in 0..4 {
                let center =
                    axis * 4.0 + u * ((j as f32 - 3.5) / 4.0) + v * ((k as f32 - 1.5) / 2.0);
                f.shadow_casters
                    .push(caster(scene, mesh.clone(), mat.clone(), center));
            }
        }
    }
}

#[derive(Clone, Copy)]
struct Group {
    start: u32,
    count: u32,
    faces: u32,
}
fn expected_calls(groups: &[Group], layers: u32, first_instance: bool, legacy: bool) -> Vec<Call> {
    let mut rows = Vec::new();
    for layer in 0..layers {
        for g in groups {
            if legacy || g.faces & (1 << layer) != 0 {
                rows.push(Call {
                    layer,
                    start: g.start,
                    end: g.start + g.count,
                    indices: 36,
                    first_instance: u32::from(first_instance),
                });
            }
        }
    }
    rows
}

fn assert_shadow_positive(open: &[u8], blocked: &[u8]) {
    let darkened = open
        .as_chunks::<4>()
        .0
        .iter()
        .zip(blocked.as_chunks::<4>().0)
        .filter(|(a, b)| (0..3).any(|k| a[k].saturating_sub(b[k]) >= 8))
        .count();
    assert!(
        darkened >= 16,
        "real native shadow sensitivity, darkened={darkened}"
    );
}

fn save(path: &Path, mode: &str, name: &str, rgba: &[u8], calls: &[Call]) {
    std::fs::write(path.join(format!("{mode}-{name}.rgba")), rgba).unwrap();
    let mut raw = Vec::with_capacity(calls.len() * 20);
    for call in calls {
        for value in [
            call.layer,
            call.start,
            call.end,
            call.indices,
            call.first_instance,
        ] {
            raw.extend_from_slice(&value.to_le_bytes());
        }
    }
    std::fs::write(path.join(format!("{mode}-{name}.calls")), raw).unwrap();
}

struct Witness<'a> {
    gpu: &'a mut Renderer,
    mode: &'a str,
    legacy: bool,
    unresolved: u32,
    output: Option<&'a Path>,
    rows: u32,
}
impl Witness<'_> {
    fn capture(
        &mut self,
        name: &str,
        f: &Frame,
        layers: u32,
        res: u32,
        groups: &[Group],
        visible: u32,
    ) -> Vec<u8> {
        f.validate().unwrap();
        begin();
        let im = self.gpu.render_to_rgba(f, SIZE, SIZE).unwrap();
        let trace = end();
        self.gpu.check_errors().unwrap();
        let pool = self.gpu.pool.as_ref().unwrap();
        let plan = &pool.plan;
        assert_eq!(plan.key.shadow_layers, layers);
        assert_eq!(plan.key.shadows_enabled, layers != 0);
        assert_eq!(plan.pass_csm.is_some(), layers != 0);
        assert_eq!(self.gpu.r51_shadow_passes, layers);
        // The existing physical array has at least four layers and avoids
        // exact multiples of six (GL cube-map reinterpretation). Actual
        // shadow passes and indexed submissions still count only used layers.
        let expected_allocation = match layers {
            0 => 0,
            1 => 4,
            6 => 7,
            8 => 8,
            _ => panic!("unexpected R81 authored shadow layer count"),
        };
        let allocation = plan.res_shadow_array.map_or(0, |id| {
            let slot = pool.slot(id);
            assert_eq!(slot.desc.format, TextureFormat::Depth32Float);
            assert_eq!(slot._texture.width(), res);
            assert_eq!(slot._texture.height(), res);
            assert_eq!(slot._texture.sample_count(), 1);
            assert_eq!(slot.desc.array_layers, expected_allocation);
            slot._texture.depth_or_array_layers()
        });
        assert_eq!(allocation, expected_allocation);
        if layers != 0 {
            assert_eq!(plan.key.shadow_res, res);
        }
        let old = expected_calls(groups, layers, self.gpu.supports_first_instance, true);
        let desired = expected_calls(groups, layers, self.gpu.supports_first_instance, false);
        assert_eq!(
            &trace,
            if self.legacy { &old } else { &desired },
            "{name}: exact actual per-layer submissions"
        );
        let intended = old != desired;
        if intended && self.legacy {
            self.unresolved += 1;
        }
        assert_eq!(im.stats.instances, visible);
        assert_eq!(im.stats.color_draws, visible);
        assert_eq!(im.stats.triangles, 2 + u64::from(visible - 1) * 12);
        assert_eq!(im.stats.shadow_draws, trace.len() as u32);
        assert_eq!(im.rgba.len(), (SIZE * SIZE * 4) as usize);
        let pixels = im.rgba.as_chunks::<4>().0;
        assert!(pixels.iter().all(|p| p[3] == 255));
        let lit = pixels
            .iter()
            .filter(|p| p[0] >= 32 || p[1] >= 32 || p[2] >= 32)
            .count();
        // Origin-touching caster can darken the entire plane; all other
        // cases retain a substantial ordinary receiver.
        if name != "origin" {
            assert!(lit >= 256, "{name}: real lit receiver");
        }
        if let Some(path) = self.output {
            save(path, self.mode, name, &im.rgba, &trace);
        }
        let records: u32 = trace.iter().map(|c| c.end - c.start).sum();
        let indexed: u32 = trace.iter().map(|c| c.indices * (c.end - c.start)).sum();
        println!(
            "R81_SHADOW_ROW mode={} role={name} layers={layers} extent={res} allocation={allocation} passes={} draws={} records={records} indices={indexed} color={} triangles={} visible={} first_instance={} intended={} lit={lit}",
            self.mode,
            self.gpu.r51_shadow_passes,
            trace.len(),
            im.stats.color_draws,
            im.stats.triangles,
            im.stats.instances,
            u32::from(self.gpu.supports_first_instance),
            u32::from(intended)
        );
        self.rows += 1;
        im.rgba
    }
    fn pair(
        &mut self,
        name: &str,
        f: &Frame,
        layers: u32,
        res: u32,
        groups: &[Group],
        visible: u32,
    ) {
        let open = self.capture(
            &format!("{name}-open"),
            &clear_shadows(f),
            0,
            0,
            &[],
            visible,
        );
        let blocked = self.capture(name, f, layers, res, groups, visible);
        assert_shadow_positive(&open, &blocked);
    }
}

fn one(faces: u32, count: u32) -> [Group; 1] {
    [Group {
        start: 1,
        count,
        faces,
    }]
}

fn cases(w: &mut Witness<'_>) {
    let mut scene = Scene::new();
    let groups: Vec<_> = (0..48)
        .map(|g| Group {
            start: 1 + g * 4,
            count: 4,
            faces: 1 << (g / 8),
        })
        .collect();
    // Same resident caster arcs in all six receiver views.
    let mut primary_frame = receive_frame(&mut scene, Vec3::X, 5.0, 6.0);
    primary(&mut scene, &mut primary_frame);
    for (face, axis) in AXES.into_iter().enumerate() {
        let mut f = receive_frame(&mut scene, axis, 5.0, 6.0);
        f.shadow_casters.clone_from(&primary_frame.shadow_casters);
        w.pair(&format!("axis-{face}"), &f, 6, RES, &groups, 1);
    }

    // Reuse the same live mesh/node across an actual moved caster frame:
    // first +X cannot affect the +Z receiver; then +Z must cast on it.
    let mut warm = receive_frame(&mut scene, Vec3::Z, 5.0, 6.0);
    warm.shadow_casters
        .push(caster(&mut scene, box_mesh(0.5), material(), Vec3::X * 4.0));
    let open = w.capture("warm-open", &clear_shadows(&warm), 0, 0, &[], 1);
    let before = w.capture("warm-start", &warm, 6, RES, &one(1, 1), 1);
    assert_eq!(before, open);
    warm.shadow_casters[0]
        .set_model(Mat4::from_translation(Vec3::Z * 4.0))
        .unwrap();
    let moved = w.capture("warm-moved", &warm, 6, RES, &one(16, 1), 1);
    assert_shadow_positive(&open, &moved);

    // Padded adjacent-face seam: +X and +Z really see the same box.
    let diagonal = Vec3::new(1.0, 0.0, 1.0).try_normalize().unwrap();
    let mut seam = receive_frame(&mut scene, diagonal, 7.0, 8.0);
    seam.shadow_casters.push(caster(
        &mut scene,
        box_mesh(0.5),
        material(),
        Vec3::new(4.0, 0.0, 4.0),
    ));
    w.pair("seam", &seam, 6, RES, &one(17, 1), 1);

    // One immutable group spanning all six sides: never split the batch.
    let mut broad = receive_frame(&mut scene, Vec3::Z, 5.0, 6.0);
    let mesh = box_mesh(0.5);
    let mat = material();
    for axis in AXES {
        broad
            .shadow_casters
            .push(caster(&mut scene, mesh.clone(), mat.clone(), axis * 4.0));
    }
    w.pair("broad", &broad, 6, RES, &one(ALL_FACES, 6), 1);

    // Both rest boxes lie on +X. One instance in the *same* packed
    // original group is morphed into +Z. Rest-only bounds are unsafe.
    let mut posed = receive_frame(&mut scene, Vec3::Z, 5.0, 6.0);
    let base = MeshData::cuboid(0.5, 0.5, 0.5).unwrap();
    let n = base.vertices().len();
    let mesh = Arc::new(
        base.with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[-4.0, 0.0, 4.0]; n],
            ..Default::default()
        }])
        .unwrap(),
    );
    let mat = material();
    posed
        .shadow_casters
        .push(caster(&mut scene, mesh.clone(), mat.clone(), Vec3::X * 4.0));
    posed
        .shadow_casters
        .push(caster(&mut scene, mesh, mat, Vec3::X * 4.0).with_morph_weights(vec![1.0]));
    w.pair("posed", &posed, 6, RES, &one(ALL_FACES, 2), 1);

    // Near-zero W and origin intersection: no common strict side plane.
    let mut origin = receive_frame(&mut scene, Vec3::Z, 5.0, 6.0);
    origin
        .shadow_casters
        .push(caster(&mut scene, box_mesh(0.25), material(), Vec3::ZERO));
    let _ = w.capture("origin", &origin, 6, RES, &one(ALL_FACES, 1), 1);

    // Ordinary visible and hidden groups share the existing ordered
    // shadow pass, but are never regrouped or dropped from color.
    let mut visible = receive_frame(&mut scene, Vec3::Z, 3.0, 6.0);
    let mesh = box_mesh(0.5);
    visible
        .draws
        .push(caster(&mut scene, mesh.clone(), material(), Vec3::Z * 4.0));
    visible
        .shadow_casters
        .push(caster(&mut scene, mesh, material(), -Vec3::X * 4.0));
    w.pair(
        "visible",
        &visible,
        6,
        RES,
        &[
            Group {
                start: 1,
                count: 1,
                faces: 16,
            },
            Group {
                start: 2,
                count: 1,
                faces: 2,
            },
        ],
        2,
    );

    // Nonpoint shadow paths remain literally all submitted. Mixed active
    // directional + spot + point layers deliberately keep old chronology.
    let mut spot = receive_frame(&mut scene, Vec3::Z, 5.0, 6.0);
    spot.shadow_casters
        .push(caster(&mut scene, box_mesh(0.5), material(), Vec3::Z * 4.0));
    spot.lights.points.clear();
    spot.lights.point_shadows.clear();
    spot.lights.spots.push(SpotLight {
        position: Vec3::ZERO,
        direction: Vec3::Z,
        color: [1.0; 3],
        intensity: 120.0,
        range: 12.0,
        inner_angle: 0.5,
        outer_angle: 0.7,
    });
    spot.lights.spot_shadows.push(LightShadow {
        near: 0.125,
        ..Default::default()
    });
    w.pair("spot", &spot, 1, RES, &one(1, 1), 1);
    let mut directional = spot.clone();
    directional.lights.spots.clear();
    directional.lights.spot_shadows.clear();
    directional.sun = Sun {
        direction: -Vec3::Z,
        color: [1.0; 3],
    };
    directional.lights.sun = Some(directional.sun);
    directional.csm = Some(CsmSettings {
        resolution: 128,
        max_distance: 12.0,
        ..Default::default()
    });
    w.pair("directional", &directional, 1, 128, &one(1, 1), 1);
    let mut mixed = directional.clone();
    mixed.lights.spots.clone_from(&spot.lights.spots);
    mixed
        .lights
        .spot_shadows
        .clone_from(&spot.lights.spot_shadows);
    mixed.lights.points.push(PointLight {
        position: Vec3::ZERO,
        color: [1.0; 3],
        intensity: 120.0,
        range: 12.0,
    });
    mixed.lights.point_shadows.push(LightShadow {
        near: 0.125,
        ..Default::default()
    });
    w.pair("mixed", &mixed, 8, 128, &one(255, 1), 1);

    // R51 empty and rejected casters: no map/pass even when authored.
    let mut empty = receive_frame(&mut scene, Vec3::Z, 5.0, 6.0);
    let empty_image = w.capture("empty", &empty, 0, 0, &[], 1);
    assert_eq!(empty_image, open);
    empty
        .shadow_casters
        .push(caster(&mut scene, box_mesh(0.5), material(), Vec3::Z * 4.0).with_layer_mask(2));
    empty.shadow_casters.push(caster(
        &mut scene,
        box_mesh(0.5),
        Arc::new(Material {
            base_color: [1.0, 1.0, 1.0, 0.0],
            alpha_cutoff: Some(2.0),
            ..Default::default()
        }),
        Vec3::Z * 4.0,
    ));
    let rejected = w.capture("filtered", &empty, 0, 0, &[], 1);
    assert_eq!(rejected, empty_image);
}

#[test]
#[ignore = "requires actual native full and downlevel adapter"]
fn r81_actual_point_shadow_face_batches() {
    let phase = std::env::var_os("TRIA_R81_POINT_SHADOW_PHASE");
    let legacy = match phase.as_deref() {
        None => false,
        Some(v) if v == "legacy" => true,
        Some(v) if v == "desired" => false,
        _ => panic!("invalid R81 point shadow phase"),
    };
    let output = std::env::var_os("TRIA_R81_POINT_SHADOW_EVIDENCE");
    let output = output.as_deref().map(Path::new);
    let mut unresolved = 0;
    for (mode, force_tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            force_fallback_adapter: false,
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format, TextureFormat::Rgba16Float);
        println!(
            "R81_SHADOW_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format,
            gpu.adapter_info()
        );
        let mut w = Witness {
            gpu: &mut gpu,
            mode,
            legacy,
            unresolved: 0,
            output,
            rows: 0,
        };
        cases(&mut w);
        assert_eq!(w.rows, 32);
        assert_eq!(w.unresolved, if legacy { 10 } else { 0 });
        unresolved += w.unresolved;
        println!(
            "R81_SHADOW_MODE mode={mode} targets=10 healthy=22 rows=32 unresolved={}",
            w.unresolved
        );
    }
    assert_eq!(unresolved, if legacy { 30 } else { 0 });
    println!(
        "R81_SHADOW_DONE phase={} targets=30 healthy=66 rows=96 raw=192 unresolved={unresolved}",
        if legacy { "legacy" } else { "desired" }
    );
    assert_eq!(
        unresolved, 0,
        "R81 redundant indexed point-shadow face batch submissions"
    );
}
