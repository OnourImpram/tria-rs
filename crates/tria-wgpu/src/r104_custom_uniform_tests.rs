//! R104 proposed test-only actual native custom uniform slot witness.
use super::{Options, RenderTier, Renderer};
use std::{cell::RefCell, collections::HashMap, path::PathBuf, sync::Arc};
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    CustomShaderSource, Draw, Fog, Frame, Material, ShaderHandle, ShadingModel, Store, ToneMapMode,
};
use tria_scene::{Node, Scene};
use wgpu::{Backend, DeviceType, TextureFormat};

const SIZE: u32 = 256;
const STRIDE: usize = 256;
const WGSL: &str = r#"
struct CustomParams { params: array<vec4<f32>, 4>, };
@group(1) @binding(0) var<uniform> u_params: CustomParams;
@fragment fn fs_main() -> @location(0) vec4<f32> { return u_params.params[0]; }
"#;
#[derive(Default)]
struct Capture {
    uploads: Vec<(u64, Vec<u8>)>,
    draws: Vec<(bool, u32, u32, u32)>,
}
thread_local! { static CAPTURE: RefCell<Option<Capture>> = const { RefCell::new(None) }; }
pub(crate) fn record_upload(capacity: u64, bytes: &[u8]) {
    CAPTURE.with_borrow_mut(|c| {
        if let Some(c) = c {
            c.uploads.push((capacity, bytes.to_vec()));
        }
    });
}
pub(crate) fn record_draw(transparent: bool, instance: u32, offset: u32, indices: u32) {
    CAPTURE.with_borrow_mut(|c| {
        if let Some(c) = c {
            c.draws.push((transparent, instance, offset, indices));
        }
    });
}
fn start() {
    CAPTURE.with_borrow_mut(|c| {
        assert!(c.is_none());
        *c = Some(Capture::default());
    });
}
fn take() -> Capture {
    CAPTURE.with_borrow_mut(|c| c.take().unwrap())
}
fn raw(name: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R104_CUSTOM_RAW") {
        let p = PathBuf::from(dir);
        std::fs::create_dir_all(&p).unwrap();
        std::fs::write(p.join(name), bytes).unwrap();
    }
}
fn params(label: usize, variant: bool) -> [f32; 16] {
    let mut p = [0.; 16];
    // Pure authored probe colors, plus exact non-rendering uniform lanes.
    p[label % 3] = 1.;
    p[3] = 1.;
    for (i, v) in p.iter_mut().enumerate().skip(4) {
        *v = (i as f32 + label as f32) / 64.;
    }
    if variant && label == 0 {
        p[0] = 0.;
        p[2] = 1.;
        p[15] = -0.;
    }
    p
}
fn packet(p: [f32; 16]) -> Vec<u8> {
    let mut row = vec![0; STRIDE];
    for (dst, v) in row[..64].as_chunks_mut::<4>().0.iter_mut().zip(p) {
        *dst = v.to_ne_bytes();
    }
    row
}
#[derive(Clone, Copy, Debug)]
struct Tile {
    label: usize,
    cell: usize,
    blend: bool,
    masked: bool,
}
fn tiles(n: usize, unique: bool) -> Vec<Tile> {
    (0..n)
        .map(|i| Tile {
            label: if unique { i } else { i % 2 },
            cell: i,
            blend: i % 4 >= 2,
            masked: false,
        })
        .collect()
}
fn frame(tiles: &[Tile], variant: bool, unique_handles: bool) -> Frame {
    let eye = Vec3::Z * 4.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 0.1, 20.).unwrap();
    let mut f = Frame::new_with_camera(view, proj, eye);
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.lights.fog = Fog::None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.layer_mask = 1;
    let mesh = Arc::new(MeshData::plane(0.045, 0.045).unwrap());
    let mut scene = Scene::new();
    let mut store = Store::default();
    let mut handles = HashMap::<usize, ShaderHandle>::new();
    for t in tiles {
        let handle = if !unique_handles && handles.contains_key(&t.label) {
            handles[&t.label]
        } else {
            let source = CustomShaderSource::new("authored slot", WGSL)
                .with_uniform_params(params(t.label, variant));
            let handle = store.insert(source.clone());
            f.custom_shaders.insert(handle, Arc::new(source));
            handles.insert(t.label, handle);
            handle
        };
        let material = Arc::new(Material {
            shading_model: ShadingModel::CustomShader(handle),
            double_sided: true,
            blend: t.blend,
            ..Default::default()
        });
        let x = -1. + (t.cell % 32) as f32 / 16. + 1. / 32.;
        let y = 1. - (t.cell / 32) as f32 / 16. - 1. / 32.;
        let mut draw = Draw::new(
            scene.add_root(Node::new("authored slot")).unwrap(),
            mesh.clone(),
            material,
            Mat4::from_translation(Vec3::new(x, y, 0.)),
        )
        .unwrap();
        draw.layer_mask = if t.masked { 2 } else { 1 };
        f.draws.push(draw);
    }
    f.validate().unwrap();
    f
}
fn renderer(tier1: bool, samples: u32) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: tier1,
        sample_count: samples,
        ..Default::default()
    }))
    .unwrap();
    assert_eq!(r.adapter_info().backend, Backend::Vulkan);
    assert_eq!(r.adapter_info().device_type, DeviceType::Cpu);
    assert_eq!(r.hdr_format(), TextureFormat::Rgba16Float);
    assert_eq!(r.sample_count(), samples);
    assert_eq!(
        r.tier(),
        if tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    r
}
type ExpectedCapture = (Vec<u8>, Vec<(bool, u32, u32, u32)>);
fn expected(tiles: &[Tile], variant: bool, dedup: bool) -> ExpectedCapture {
    let mut map = HashMap::new();
    let mut bytes = Vec::new();
    let mut draws = Vec::new();
    for (i, t) in tiles.iter().filter(|t| !t.masked).enumerate() {
        let index = if dedup && map.contains_key(&t.label) {
            map[&t.label]
        } else {
            let index = bytes.len() / STRIDE;
            bytes.extend(packet(params(t.label, variant)));
            map.insert(t.label, index);
            index
        };
        draws.push((t.blend, i as u32, (index * STRIDE) as u32, 6));
    }
    draws.sort_by_key(|t| t.0); // stable opaque then transparent native encoding.
    (bytes, draws)
}
fn check_capture(c: &Capture, want: &ExpectedCapture) {
    if want.0.is_empty() {
        assert!(c.uploads.is_empty());
    } else {
        assert_eq!(c.uploads.len(), 1);
        assert_eq!(c.uploads[0].1, want.0);
        assert!(c.uploads[0].0 >= want.0.len() as u64);
    }
    assert_eq!(c.draws, want.1);
}
fn dump_capture(name: &str, c: &Capture) {
    if let Some((cap, bytes)) = c.uploads.first() {
        raw(&format!("{name}.uniform"), bytes);
        println!(
            "R104_UPLOAD case={name} count={} capacity={cap} bytes={}",
            c.uploads.len(),
            bytes.len()
        );
    } else {
        println!("R104_UPLOAD case={name} count=0 capacity=0 bytes=0");
    }
    let mut rows = Vec::new();
    for (blend, i, off, n) in &c.draws {
        for v in [u32::from(*blend), *i, *off, *n] {
            rows.extend(v.to_le_bytes());
        }
    }
    raw(&format!("{name}.draw"), &rows);
}
fn checked_case(
    r: &mut Renderer,
    cold: &mut Renderer,
    mode: &str,
    name: &str,
    tiles: &[Tile],
    variant: bool,
    old: bool,
) -> usize {
    let f = frame(tiles, variant, false);
    let rf = frame(tiles, variant, true); // independent one handle per occurrence control, same authored values.
    start();
    let a = r.render_to_rgba(&f, SIZE, SIZE).unwrap();
    let ca = take();
    r.check_errors().unwrap();
    cold.clear_cache();
    start();
    let b = cold.render_to_rgba(&rf, SIZE, SIZE).unwrap();
    let cb = take();
    cold.check_errors().unwrap();
    let legacy = expected(tiles, variant, false);
    let desired = expected(tiles, variant, true);
    check_capture(&cb, &legacy);
    check_capture(&ca, if old { &legacy } else { &desired });
    assert_eq!(a.rgba, b.rgba);
    let n = tiles.iter().filter(|t| !t.masked).count();
    for s in [&a.stats, &b.stats] {
        assert_eq!(s.instances, n as u32);
        assert_eq!(s.triangles, 2 * n as u64);
        assert_eq!(s.color_draws, n as u32);
    }
    assert_eq!(a.rgba.len(), SIZE as usize * SIZE as usize * 4);
    for t in tiles {
        let x = (t.cell % 32) * 8 + 4;
        let y = (t.cell / 32) * 8 + 4;
        let off = (y * SIZE as usize + x) * 4;
        let p = params(t.label, variant);
        let want = if t.masked {
            [0, 0, 0, 255]
        } else {
            [
                if p[0] == 1. { 255 } else { 0 },
                if p[1] == 1. { 255 } else { 0 },
                if p[2] == 1. { 255 } else { 0 },
                255,
            ]
        };
        assert_eq!(a.rgba[off..off + 4], want);
    }
    let red = usize::from(legacy != desired);
    let case = format!("{mode}-{name}");
    dump_capture(&format!("{case}-candidate"), &ca);
    dump_capture(&format!("{case}-reference"), &cb);
    raw(&format!("{case}-candidate.rgba"), &a.rgba);
    raw(&format!("{case}-reference.rgba"), &b.rgba);
    println!(
        "R104_CASE case={case} visible={n} legacy_bytes={} desired_bytes={} old={old} target={red} exact=true",
        legacy.0.len(),
        desired.0.len()
    );
    red
}
#[test]
#[ignore = "requires genuine native software Vulkan custom uniform queue and draw evidence"]
fn r104_actual_custom_uniform_slots() {
    let old = std::env::var_os("TRIA_R104_EXPECT_OLD_RED").is_some();
    for (mode, tier1, samples) in [("full1", false, 1), ("full4", false, 4), ("tier1", true, 1)] {
        let mut r = renderer(tier1, samples);
        let mut cold = renderer(tier1, samples);
        println!("R104_ADAPTER mode={mode} {:?}", r.adapter_info());
        let mut reds = 0;
        let pair = tiles(1024, false);
        reds += checked_case(&mut r, &mut cold, mode, "single", &pair[..1], false, old);
        reds += checked_case(&mut r, &mut cold, mode, "alternating", &pair, false, old);
        reds += checked_case(&mut r, &mut cold, mode, "warm", &pair, false, old);
        reds += checked_case(&mut r, &mut cold, mode, "edited", &pair, true, old);
        let mut rev = pair.clone();
        rev.reverse();
        reds += checked_case(&mut r, &mut cold, mode, "reversed", &rev, true, old);
        let mut masked = pair.clone();
        for t in &mut masked {
            t.masked = t.label == 0;
        }
        reds += checked_case(&mut r, &mut cold, mode, "masked", &masked, false, old);
        reds += checked_case(
            &mut r,
            &mut cold,
            mode,
            "distinct",
            &tiles(16, true),
            false,
            old,
        );
        reds += checked_case(&mut r, &mut cold, mode, "empty", &[], false, old);
        let mut rejected = frame(&pair[..1], false, false);
        rejected.custom_shaders.clear();
        start();
        assert!(r.render_to_rgba(&rejected, SIZE, SIZE).is_err());
        let c = take();
        assert!(c.uploads.is_empty() && c.draws.is_empty());
        println!("R104_PREFLIGHT mode={mode} rejected=true upload=0 draw=0");
        r.clear_cache();
        reds += checked_case(&mut r, &mut cold, mode, "clear-recovery", &pair, false, old);
        assert_eq!(reds, 6);
        println!("R104_MODE mode={mode} target_cases={reds} old={old} healthy=4");
    }
}
