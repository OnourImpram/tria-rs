//! Test-first off-axis HDR panorama on exact native perspective subviews.
//! The full image/crop oracle is same-backend, not a CPU/GPU parity assertion.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, EnvironmentBackground, EnvironmentMap, Frame, Material, NativeRenderProfile,
    ScreenRefractionSettings, ToneMapMode,
};
use tria_scene::{Node, Scene};

const FULL: [u32; 2] = [64, 64];
const TILE: [u32; 2] = [32, 32];
const QUARTERS: [(&str, [u32; 2]); 4] = [
    ("nw", [0, 0]),
    ("ne", [32, 0]),
    ("sw", [0, 32]),
    ("se", [32, 32]),
];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const MAGENTA: [u8; 4] = [255, 0, 255, 255];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Sky {
    Absent,
    Applied,
    Camera,
    Intensity,
    Source,
    Post,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Glass {
    Absent,
    Camera,
}

#[derive(Debug, Eq, PartialEq)]
struct Picture {
    rgba: Vec<u8>,
    depth: Option<Vec<u32>>,
    stats: Option<[u64; 4]>,
}

#[derive(Debug, Eq, PartialEq)]
struct Captured {
    picture: Picture,
    sky: Sky,
    glass: Glass,
}

trait Backend {
    fn mode(&self) -> &'static str;
    fn capture(
        &mut self,
        frame: &Frame,
        size: [u32; 2],
        profile: NativeRenderProfile<'_>,
    ) -> Captured;
    fn reset_cache(&mut self);
}

fn camera(eye: Vec3, forward: Vec3, up: Vec3) -> CameraView {
    PerspectiveCamera::new(
        eye,
        eye + forward,
        up,
        std::f32::consts::FRAC_PI_2,
        1.,
        1.,
        3.,
    )
    .unwrap()
    .snapshot()
    .unwrap()
}

fn frame(view: CameraView) -> Frame {
    let mut frame =
        Frame::new_with_camera(view.view_matrix(), view.projection_matrix(), view.eye());
    tune_frame(&mut frame);
    frame
}

fn tune_frame(frame: &mut Frame) {
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
}

fn profile(map: &EnvironmentMap, intensity: f32) -> NativeRenderProfile<'_> {
    NativeRenderProfile {
        environment_background: Some(EnvironmentBackground {
            source: map,
            intensity,
        }),
        ..Default::default()
    }
}

fn source(width: u32, height: u32, rgb: impl Fn(u32, u32) -> [f32; 3]) -> EnvironmentMap {
    let mut data = Vec::new();
    for y in 0..height {
        for x in 0..width {
            data.extend(rgb(x, y));
        }
    }
    EnvironmentMap::EquirectangularHdr {
        width,
        height,
        data: data.into(),
    }
}

fn palette() -> EnvironmentMap {
    // Independent quadrant probes around -Z: x<12 lies to its left, y<4
    // above the horizon. Source texels are 0 or 1 exactly (also in HDR16).
    source(16, 8, |x, y| match (x < 12, y < 4) {
        (true, true) => [1., 0., 0.],
        (false, true) => [0., 1., 0.],
        (true, false) => [0., 0., 1.],
        (false, false) => [1., 1., 0.],
    })
}

fn pole_palette(uniform_pole: bool) -> EnvironmentMap {
    // u=0 samples the two seam texels. Nonuniform poles distinguish
    // accidental positive/negative longitude rather than hiding it.
    // Full4 separately uses uniform pole rows to avoid claiming a particular
    // multisampled fragment location at the singular ray.
    source(8, 4, |x, y| {
        if uniform_pole {
            return if y < 2 { [1., 0., 0.] } else { [1., 0., 1.] };
        }
        if x == 0 || x == 7 {
            if y == 0 {
                [1., 0., 0.]
            } else if y == 3 {
                [1., 0., 1.]
            } else {
                [0., 0., 1.]
            }
        } else {
            [0., 1., 0.]
        }
    })
}

fn sheet() -> MeshData {
    MeshData::from_vertices(
        [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]]
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, -2.),
                normal: Vec3::Z,
                uv: [0.; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap()
}

fn foreground(frame: &mut Frame, glass: bool) {
    let node = Scene::new().add_root(Node::new("R61 foreground")).unwrap();
    let material = if glass {
        Material {
            base_color: [1.; 4],
            roughness: 0.045,
            transmission: 1.,
            metallic: 0.,
            ..Default::default()
        }
    } else {
        Material {
            base_color: [1., 0., 1., 1.],
            unlit: true,
            ..Default::default()
        }
    };
    frame
        .draws
        .push(Draw::new(node, Arc::new(sheet()), Arc::new(material), Mat4::IDENTITY).unwrap());
}

fn pixel(rgba: &[u8], size: [u32; 2], p: [u32; 2]) -> [u8; 4] {
    let i = 4 * (p[1] * size[0] + p[0]) as usize;
    rgba[i..i + 4].try_into().unwrap()
}

fn crop<T: Copy>(
    data: &[T],
    stride: usize,
    full: [u32; 2],
    offset: [u32; 2],
    size: [u32; 2],
) -> Vec<T> {
    assert_eq!(data.len(), full[0] as usize * full[1] as usize * stride);
    let mut out = Vec::new();
    for y in offset[1]..offset[1] + size[1] {
        let start = (y * full[0] + offset[0]) as usize * stride;
        out.extend_from_slice(&data[start..start + size[0] as usize * stride]);
    }
    out
}

fn hash(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf29ce484222325u64, |h, &b| {
        (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}

fn record(mode: &str, name: &str, rgba: &[u8], depth: Option<&[u32]>) {
    if let Some(dir) = std::env::var_os("TRIA_R61_HDR_SUBVIEW_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join(format!("{mode}-{name}.rgba")), rgba).unwrap();
        if let Some(depth) = depth {
            let bytes: Vec<u8> = depth.iter().flat_map(|v| v.to_le_bytes()).collect();
            std::fs::write(dir.join(format!("{mode}-{name}.depth-f32le")), bytes).unwrap();
        }
    }
}

fn record_picture(mode: &str, name: &str, picture: &Picture) {
    record(mode, name, &picture.rgba, picture.depth.as_deref());
}

fn assert_transfer(actual: [u8; 4], ideal: [u8; 4]) {
    for (a, e) in actual.into_iter().zip(ideal) {
        if e == 0 || e == 255 {
            assert_eq!(a, e);
        } else {
            // Diagnostic only: the full/crop byte oracle remains exact.
            assert!(a.abs_diff(e) <= 1);
        }
    }
}

fn transfer(rgb: [f64; 3], exposure: f64) -> [u8; 4] {
    let mut out = [255; 4];
    for (byte, value) in out.iter_mut().zip(rgb) {
        let x = (value * exposure).clamp(0., 1.);
        let y = if x <= 0.0031308 {
            12.92 * x
        } else {
            1.055 * x.powf(1. / 2.4) - 0.055
        };
        *byte = (255. * y).round() as u8;
    }
    out
}

// Independent direction and source bilinear address in f64. The fixture
// intentionally validates broad constant color plateaus at the four full
// quadrant probes; old product sampling is not the source of that oracle.
fn analytic_probe(view: CameraView, map: &EnvironmentMap, p: [u32; 2]) -> [f64; 3] {
    let v = view.view_matrix().elements.map(f64::from);
    let m = view.projection_matrix().elements.map(f64::from);
    let [nx, ny] = [
        2. * (f64::from(p[0]) + 0.5) / f64::from(FULL[0]) - 1.,
        1. - 2. * (f64::from(p[1]) + 0.5) / f64::from(FULL[1]),
    ];
    assert_eq!([m[8], m[9]], [0.; 2]);
    let d = [0, 4, 8].map(|i| v[i] * nx / m[0] + v[i + 1] * ny / m[5] - v[i + 2]);
    let len = d.iter().map(|q| q * q).sum::<f64>().sqrt();
    let [x, y, z] = d.map(|q| q / len);
    let EnvironmentMap::EquirectangularHdr {
        width,
        height,
        data,
    } = map
    else {
        unreachable!()
    };
    let u = (z.atan2(x) / (2. * std::f64::consts::PI)).rem_euclid(1.);
    let v = y.clamp(-1., 1.).acos() / std::f64::consts::PI;
    let sx = u * f64::from(*width) - 0.5;
    let sy = v * f64::from(*height) - 0.5;
    let x0 = sx.floor() as i32;
    let y0 = sy.floor() as i32;
    let at = |dx: i32, dy: i32, k: usize| {
        let x = (x0 + dx).rem_euclid(*width as i32) as usize;
        let y = (y0 + dy).clamp(0, *height as i32 - 1) as usize;
        f64::from(data[3 * (y * *width as usize + x) + k])
    };
    let fx = sx - sx.floor();
    let fy = sy - sy.floor();
    std::array::from_fn(|k| {
        (at(0, 0, k) * (1. - fx) + at(1, 0, k) * fx) * (1. - fy)
            + (at(0, 1, k) * (1. - fx) + at(1, 1, k) * fx) * fy
    })
}

fn assert_tile_projection(base: CameraView, tile: CameraView, offset: [u32; 2]) {
    let a = base.projection_matrix().elements;
    let b = tile.projection_matrix().elements;
    assert_eq!(tile.view_matrix(), base.view_matrix());
    assert_eq!(tile.eye(), base.eye());
    assert_eq!([a[0], a[5]], [1.; 2], "represented dyadic projection");
    assert_eq!([b[0], b[5]], [2.; 2]);
    let expected = if offset == [16, 16] {
        [0., 0.]
    } else {
        [
            if offset[0] == 0 { -1. } else { 1. },
            if offset[1] == 0 { 1. } else { -1. },
        ]
    };
    assert_eq!([b[8], b[9]], expected);
    for i in [2, 3, 6, 7, 10, 11, 14, 15] {
        assert_eq!(b[i], a[i]);
    }
}

fn assert_foreground(frame: &Frame, full: &Picture) {
    assert_eq!(
        full.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|&&p| p == MAGENTA)
            .count(),
        256
    );
    if let Some(depth) = &full.depth {
        for y in 0..64 {
            for x in 0..64 {
                let inside = (24..40).contains(&x) && (24..40).contains(&y);
                let expected: f32 = if inside { 0.75 } else { 1. };
                assert_eq!(depth[y * 64 + x], expected.to_bits());
            }
        }
    }
    let hit = frame.pick_pixel([29, 29], FULL).unwrap().unwrap();
    assert_eq!(hit.draw, 0);
    assert_eq!(hit.depth, 0.75);
    assert!(frame.pick_pixel([10, 10], FULL).unwrap().is_none());
}

fn scenario<B: Backend>(
    backend: &mut B,
    name: &str,
    rolled: bool,
    sheet_visible: bool,
    exposure: f32,
) -> usize {
    let mode = backend.mode();
    let view = if rolled {
        camera(Vec3::new(8., -4., 16.), -Vec3::Z, Vec3::X)
    } else {
        camera(Vec3::ZERO, -Vec3::Z, Vec3::Y)
    };
    let map = palette();
    let mut full_frame = frame(view);
    full_frame.post_process.exposure = exposure;
    if sheet_visible {
        foreground(&mut full_frame, false);
    }
    let full = backend.capture(&full_frame, FULL, profile(&map, 1.));
    let legacy_full = backend.capture(&full_frame, FULL, Default::default());
    assert_eq!(full.sky, Sky::Applied);
    assert_eq!(legacy_full.sky, Sky::Absent);
    assert_eq!(full.glass, Glass::Absent);
    assert_eq!(full.picture.depth, legacy_full.picture.depth);
    assert_eq!(full.picture.stats, legacy_full.picture.stats);
    assert_ne!(full.picture.rgba, legacy_full.picture.rgba);
    assert!(
        full.picture
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .all(|p| p[3] == 255)
    );
    let expected = if rolled {
        [[0., 1., 0.], [1., 1., 0.], [1., 0., 0.], [0., 0., 1.]]
    } else {
        [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.], [1., 1., 0.]]
    };
    for ((_, xy), color) in QUARTERS.into_iter().zip(expected) {
        let p = [xy[0] + 16, xy[1] + 16];
        let analytic = analytic_probe(view, &map, p);
        assert!(
            analytic
                .iter()
                .zip(color)
                .all(|(&a, b)| (a - b).abs() < 1e-12)
        );
        assert_transfer(
            pixel(&full.picture.rgba, FULL, p),
            transfer(color, f64::from(exposure)),
        );
    }
    if sheet_visible {
        assert_foreground(&full_frame, &full.picture);
    } else if let Some(depth) = &full.picture.depth {
        assert!(depth.iter().all(|d| *d == 1.0f32.to_bits()));
    }
    record_picture(mode, &format!("{name}-full-target"), &full.picture);
    record_picture(mode, &format!("{name}-full-legacy"), &legacy_full.picture);
    println!(
        "R61_HDR_FULL mode={mode} scenario={name} status={:?} target={:016x} legacy={:016x} probes=4 depth_stats=1",
        full.sky,
        hash(&full.picture.rgba),
        hash(&legacy_full.picture.rgba)
    );

    let mut gaps = 0;
    for (label, offset) in [("center", [16, 16])].into_iter().chain(QUARTERS) {
        let tile = view.sub_view(FULL, offset, TILE).unwrap();
        assert_tile_projection(view, tile, offset);
        let mut tile_frame = frame(tile);
        tile_frame.post_process.exposure = exposure;
        tile_frame.draws.clone_from(&full_frame.draws);
        let reference = Picture {
            rgba: crop(&full.picture.rgba, 4, FULL, offset, TILE),
            depth: full
                .picture
                .depth
                .as_ref()
                .map(|d| crop(d, 1, FULL, offset, TILE)),
            stats: full.picture.stats,
        };
        let old = backend.capture(&tile_frame, TILE, Default::default());
        let target = backend.capture(&tile_frame, TILE, profile(&map, 1.));
        assert_eq!(old.sky, Sky::Absent);
        assert_eq!(target.glass, Glass::Absent);
        assert_eq!(target.picture.depth, reference.depth);
        assert_eq!(old.picture.depth, reference.depth);
        assert_eq!(target.picture.stats, old.picture.stats);
        assert_eq!(old.picture.stats, reference.stats);
        assert_ne!(reference.rgba, old.picture.rgba);
        if sheet_visible {
            // Tile-local picked geometry has the same original draw identity
            // as the corresponding global pixel. This is separate from sky.
            for p in [[0, 0], [15, 15], [31, 31], [29, 29]] {
                let global = [offset[0] + p[0], offset[1] + p[1]];
                let hit = tile_frame.pick_pixel(p, TILE).unwrap();
                let full_hit = full_frame.pick_pixel(global, FULL).unwrap();
                assert_eq!(
                    hit.map(|h| (h.draw, h.depth)),
                    full_hit.map(|h| (h.draw, h.depth))
                );
            }
        }
        let applied = target.sky == Sky::Applied && target.picture.rgba == reference.rgba;
        let missing = target.sky == Sky::Camera && target.picture.rgba == old.picture.rgba;
        if label == "center" {
            assert!(applied, "centered crop retained old supported profile");
        } else {
            assert!(
                applied || missing,
                "unexpected target {name}/{label}: {:?}",
                target.sky
            );
            gaps += usize::from(missing);
        }
        let class = if applied { "exact" } else { "gap" };
        record_picture(mode, &format!("{name}-{label}-target"), &target.picture);
        record_picture(mode, &format!("{name}-{label}-reference"), &reference);
        record_picture(mode, &format!("{name}-{label}-legacy"), &old.picture);
        println!(
            "R61_HDR_TILE mode={mode} scenario={name} tile={label} status={:?} class={class} target={:016x} reference={:016x} legacy={:016x} depth_stats=1",
            target.sky,
            hash(&target.picture.rgba),
            hash(&reference.rgba),
            hash(&old.picture.rgba)
        );
    }
    gaps
}

fn fallback<B: Backend>(
    backend: &mut B,
    name: &str,
    frame: &Frame,
    request: NativeRenderProfile<'_>,
    expected: Sky,
) {
    let mode = backend.mode();
    let old = backend.capture(frame, TILE, Default::default());
    let target = backend.capture(frame, TILE, request);
    assert_eq!(old.sky, Sky::Absent);
    assert_eq!(target.sky, expected);
    assert_eq!(target.glass, Glass::Absent);
    assert_eq!(target.picture, old.picture);
    record_picture(mode, &format!("fallback-{name}-target"), &target.picture);
    record_picture(mode, &format!("fallback-{name}-legacy"), &old.picture);
    println!(
        "R61_HDR_FALLBACK mode={mode} name={name} status={expected:?} target={:016x} legacy={:016x} exact=1",
        hash(&target.picture.rgba),
        hash(&old.picture.rgba)
    );
}

fn fallbacks<B: Backend>(backend: &mut B) {
    let view = camera(Vec3::ZERO, -Vec3::Z, Vec3::Y);
    let tile = view.sub_view(FULL, [0, 0], TILE).unwrap();
    let base = frame(view);
    let offaxis = frame(tile);
    let map = palette();
    let mut jitter = offaxis.clone();
    jitter.apply_subpixel_jitter([0.01, 0.]).unwrap();
    let mut combined = Frame::new(tile.view_projection_matrix(), tile.eye());
    tune_frame(&mut combined);
    let mut skew = tile.projection_matrix();
    skew.elements[4] = 0.125;
    let mut skew = Frame::new_with_camera(tile.view_matrix(), skew, tile.eye());
    tune_frame(&mut skew);
    let mut wrong_eye = offaxis.clone();
    wrong_eye.eye = Vec3::X;
    let mut ortho = Frame::new_with_camera(
        Mat4::IDENTITY,
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 3.).unwrap(),
        Vec3::ZERO,
    );
    tune_frame(&mut ortho);
    let mut post = base.clone();
    post.post_process.bloom_enabled = true;
    let malformed = EnvironmentMap::EquirectangularHdr {
        width: 0,
        height: 1,
        data: Vec::new().into(),
    };
    for (name, f) in [
        ("jitter", &jitter),
        ("combined", &combined),
        ("skew", &skew),
        ("wrong-eye", &wrong_eye),
        ("orthographic", &ortho),
    ] {
        fallback(backend, name, f, profile(&map, 1.), Sky::Camera);
    }
    fallback(
        backend,
        "intensity",
        &offaxis,
        profile(&map, f32::NAN),
        Sky::Intensity,
    );
    fallback(
        backend,
        "source",
        &base,
        profile(&malformed, 1.),
        Sky::Source,
    );
    fallback(backend, "post", &post, profile(&map, 1.), Sky::Post);
}

fn pole<B: Backend>(backend: &mut B, north: bool) -> usize {
    let mode = backend.mode();
    let name = if north { "north" } else { "south" };
    let d = if north { Vec3::Y } else { -Vec3::Y };
    let view = camera(Vec3::ZERO, d, Vec3::Z);
    let map = pole_palette(mode == "full4");
    let full_size = [3, 3];
    let size = [2, 1];
    let tile = view.sub_view(full_size, [0, 1], size).unwrap();
    let p = tile.projection_matrix().elements;
    assert_eq!([p[0], p[5], p[8], p[9]], [1.5, 3., -0.5, 0.]);
    // Full center and tile pixel (1,0) are the same exact represented pole.
    // The other pixel is not a byte-equality claim: 1/3 is not dyadic.
    let full = backend.capture(&frame(view), full_size, profile(&map, 1.));
    assert_eq!(full.sky, Sky::Applied);
    let expected = if north { [255, 0, 0, 255] } else { MAGENTA };
    assert_eq!(pixel(&full.picture.rgba, full_size, [1, 1]), expected);
    let old = backend.capture(&frame(tile), size, Default::default());
    let target = backend.capture(&frame(tile), size, profile(&map, 1.));
    assert_eq!(target.picture.stats, old.picture.stats);
    assert_eq!(target.picture.depth, old.picture.depth);
    assert_eq!(pixel(&old.picture.rgba, size, [1, 0]), BLACK);
    let actual = pixel(&target.picture.rgba, size, [1, 0]);
    let applied = target.sky == Sky::Applied && actual == expected;
    let missing = target.sky == Sky::Camera && target.picture == old.picture;
    assert!(applied || missing);
    let class = if applied { "exact" } else { "gap" };
    record_picture(mode, &format!("pole-{name}-full"), &full.picture);
    record_picture(mode, &format!("pole-{name}-target"), &target.picture);
    record_picture(mode, &format!("pole-{name}-legacy"), &old.picture);
    println!(
        "R61_HDR_POLE mode={mode} name={name} status={:?} class={class} target={:016x} full={:016x} legacy={:016x}",
        target.sky,
        hash(&target.picture.rgba),
        hash(&full.picture.rgba),
        hash(&old.picture.rgba)
    );
    usize::from(missing)
}

fn optical<B: Backend>(backend: &mut B) -> usize {
    let mode = backend.mode();
    let view = camera(Vec3::ZERO, -Vec3::Z, Vec3::Y);
    let map = palette();
    let full = backend.capture(&frame(view), FULL, profile(&map, 1.));
    assert_eq!(full.sky, Sky::Applied);
    let tile = view.sub_view(FULL, [0, 0], TILE).unwrap();
    let mut f = frame(tile);
    foreground(&mut f, true);
    let old = backend.capture(&f, TILE, Default::default());
    let sky_only = backend.capture(&f, TILE, profile(&map, 1.));
    let mut both = profile(&map, 1.);
    both.screen_refraction = Some(ScreenRefractionSettings { ray_length: 1. });
    let target = backend.capture(&f, TILE, both);
    // The old independent R55 camera restriction is deliberately unchanged,
    // including Full4 (common camera admission precedes GPU sample admission).
    assert_eq!(target.glass, Glass::Camera);
    assert_eq!(sky_only.glass, Glass::Absent);
    assert_eq!(target.sky, sky_only.sky);
    assert_eq!(target.picture, sky_only.picture);
    assert_eq!(target.picture.depth, old.picture.depth);
    assert_eq!(target.picture.stats, old.picture.stats);
    let expected = pixel(&full.picture.rgba, FULL, [16, 16]);
    assert_eq!(expected, [255, 0, 0, 255]);
    let actual = pixel(&target.picture.rgba, TILE, [16, 16]);
    let applied = target.sky == Sky::Applied && actual == expected;
    let missing = target.sky == Sky::Camera && target.picture == old.picture;
    assert!(applied || missing);
    let class = if applied { "exact" } else { "gap" };
    record_picture(mode, "optical-full", &full.picture);
    record_picture(mode, "optical-target", &target.picture);
    record_picture(mode, "optical-sky-only", &sky_only.picture);
    record_picture(mode, "optical-legacy", &old.picture);
    println!(
        "R61_HDR_OPTICAL mode={mode} status={:?} class={class} glass={:?} target={:016x} sky_only={:016x} legacy={:016x} full={:016x}",
        target.sky,
        target.glass,
        hash(&target.picture.rgba),
        hash(&sky_only.picture.rgba),
        hash(&old.picture.rgba),
        hash(&full.picture.rgba)
    );
    usize::from(missing)
}

fn run<B: Backend>(backend: &mut B) -> usize {
    let mut gaps = 0;
    for (name, rolled, sheet_visible, exposure) in [
        ("identity", false, false, 1.),
        ("translated-roll", true, false, 1.),
        ("foreground", false, true, 1.),
        ("exposure", false, false, 0.5),
    ] {
        gaps += scenario(backend, name, rolled, sheet_visible, exposure);
    }
    fallbacks(backend);
    gaps += pole(backend, true);
    gaps += pole(backend, false);
    gaps += optical(backend);
    backend.reset_cache();
    // A fresh explicit request after retirement still matches an
    // independently rendered symmetric full image at the same tile.
    let view = camera(Vec3::ZERO, -Vec3::Z, Vec3::Y);
    let map = palette();
    let full = backend.capture(&frame(view), FULL, profile(&map, 1.));
    assert_eq!(full.sky, Sky::Applied);
    let tile = view.sub_view(FULL, [0, 0], TILE).unwrap();
    let target = backend.capture(&frame(tile), TILE, profile(&map, 1.));
    let old = backend.capture(&frame(tile), TILE, Default::default());
    let reference = crop(&full.picture.rgba, 4, FULL, [0, 0], TILE);
    let applied = target.sky == Sky::Applied && target.picture.rgba == reference;
    let missing = target.sky == Sky::Camera && target.picture == old.picture;
    assert!(applied || missing);
    assert_eq!(target.picture.depth, old.picture.depth);
    assert_eq!(target.picture.stats, old.picture.stats);
    assert_ne!(reference, old.picture.rgba);
    record_picture(backend.mode(), "cache-full", &full.picture);
    record_picture(backend.mode(), "cache-target", &target.picture);
    record_picture(backend.mode(), "cache-legacy", &old.picture);
    println!(
        "R61_HDR_CACHE mode={} status={:?} class={} target={:016x} full={:016x} legacy={:016x}",
        backend.mode(),
        target.sky,
        if applied { "exact" } else { "gap" },
        hash(&target.picture.rgba),
        hash(&full.picture.rgba),
        hash(&old.picture.rgba)
    );
    gaps += usize::from(missing);
    println!(
        "R61_HDR_TERMINAL mode={} desired=20 gaps={gaps} controls=16",
        backend.mode()
    );
    gaps
}

use tria::prelude::{CameraView, PerspectiveCamera};
use tria_render::{EnvironmentBackgroundFallback, ScreenRefractionFallback};
use tria_wgpu::{
    GpuEnvironmentBackgroundFallback as Fallback, GpuEnvironmentBackgroundStatus as Status,
    GpuNativeRenderProfileStatus, GpuScreenRefractionFallback, GpuScreenRefractionStatus, Options,
    RenderTier, Renderer,
};

struct Gpu {
    renderer: Renderer,
    mode: &'static str,
}

impl Gpu {
    fn new(samples: u32) -> Self {
        let renderer = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            sample_count: samples,
            ..Default::default()
        }))
        .expect("actual software Vulkan adapter");
        let info = renderer.adapter_info();
        assert_eq!(info.backend, wgpu::Backend::Vulkan);
        assert_eq!(info.device_type, wgpu::DeviceType::Cpu);
        assert_eq!(renderer.tier(), RenderTier::WebGpuFull);
        assert_eq!(renderer.sample_count(), samples);
        assert_eq!(renderer.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let mode = if samples == 1 { "full1" } else { "full4" };
        println!(
            "R61_HDR_ADAPTER mode={mode} tier={:?} samples={samples} {info:?}",
            renderer.tier()
        );
        Self { renderer, mode }
    }
}

impl Backend for Gpu {
    fn mode(&self) -> &'static str {
        self.mode
    }

    fn capture(
        &mut self,
        frame: &Frame,
        size: [u32; 2],
        profile: NativeRenderProfile<'_>,
    ) -> Captured {
        let (image, status) = if profile == NativeRenderProfile::default() {
            (
                self.renderer
                    .render_to_rgba(frame, size[0], size[1])
                    .unwrap(),
                GpuNativeRenderProfileStatus::default(),
            )
        } else {
            self.renderer
                .render_to_rgba_with_profile(frame, size[0], size[1], profile)
                .unwrap()
        };
        assert_eq!([image.width, image.height], size);
        let sky = match status.environment_background {
            None => Sky::Absent,
            Some(Status::Applied { texture_bytes }) => {
                let EnvironmentMap::EquirectangularHdr { width, height, .. } =
                    profile.environment_background.unwrap().source
                else {
                    unreachable!()
                };
                assert_eq!(texture_bytes, *width as usize * *height as usize * 8);
                Sky::Applied
            }
            Some(Status::LegacyFallback(Fallback::Profile(
                EnvironmentBackgroundFallback::UnsupportedCamera,
            ))) => Sky::Camera,
            Some(Status::LegacyFallback(Fallback::Profile(
                EnvironmentBackgroundFallback::InvalidIntensity,
            ))) => Sky::Intensity,
            Some(Status::LegacyFallback(Fallback::Profile(
                EnvironmentBackgroundFallback::UnsupportedSource,
            ))) => Sky::Source,
            Some(Status::LegacyFallback(Fallback::Profile(
                EnvironmentBackgroundFallback::UnsupportedPost,
            ))) => Sky::Post,
            unexpected => panic!("unexpected GPU background status: {unexpected:?}"),
        };
        let glass = match status.screen_refraction {
            None => Glass::Absent,
            Some(GpuScreenRefractionStatus::LegacyFallback(
                GpuScreenRefractionFallback::Profile(ScreenRefractionFallback::UnsupportedCamera),
            )) => Glass::Camera,
            unexpected => panic!("unexpected GPU optical status: {unexpected:?}"),
        };
        Captured {
            picture: Picture {
                rgba: image.rgba,
                depth: None,
                stats: Some([
                    u64::from(image.stats.color_draws),
                    u64::from(image.stats.instances),
                    image.stats.triangles,
                    u64::from(image.stats.shadow_draws),
                ]),
            },
            sky,
            glass,
        }
    }

    fn reset_cache(&mut self) {
        self.renderer.clear_cache();
    }
}

#[test]
#[ignore = "requires actual native Full1 and Full4 software Vulkan adapters"]
fn r61_gpu_hdr_offaxis_subviews() {
    let mut gaps = 0;
    for samples in [1, 4] {
        gaps += run(&mut Gpu::new(samples));
    }
    assert_eq!(gaps, 0, "R61 guarded off-axis native GPU panorama gap");
}
