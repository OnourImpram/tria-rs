//! Original RGBE bytes and independent native floating-point IBL references.
use super::*;
use tria::render::{EnvironmentMap, IblData};

const A: [u8; 4] = [192, 32, 16, 129];
const B: [u8; 4] = [16, 192, 32, 129];
const L: [u8; 4] = [128, 32, 16, 129];
const W: u32 = 16;
const H: u32 = 8;

fn rgbe(pixels: &[[u8; 4]], width: u32, height: u32, orientation: &str) -> Vec<u8> {
    let mut bytes = format!("#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n{orientation}\n").into_bytes();
    assert_eq!(pixels.len(), (width * height) as usize);
    bytes.extend(pixels.iter().flatten().copied());
    bytes
}

fn flat(color: [u8; 4]) -> Vec<u8> {
    rgbe(&vec![color; (W * H) as usize], W, H, "-Y 8 +X 16")
}

fn linear(color: [u8; 4]) -> Vec<f32> {
    let scale = 2.0_f32.powi(i32::from(color[3]) - 136);
    (0..W * H)
        .flat_map(|_| color[..3].iter().map(move |&v| f32::from(v) * scale))
        .collect()
}

fn engine() -> (TriaEngine, [u32; 3]) {
    let mut e = TriaEngine::new(65, 65).unwrap();
    e.set_camera(0., 0., 4., 0., 0., 0., 0.9, 0.1, 100.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e.clear_sun();
    e.clear_hemisphere();
    e.set_ambient(0., 0., 0.).unwrap();
    e.clear_ibl();
    let geometry = e
        .create_geometry(
            vec![
                -0.36, -0.36, 0., 0.36, -0.36, 0., 0.36, 0.36, 0., -0.36, 0.36, 0.,
            ],
            Some(vec![0, 1, 2, 0, 2, 3]),
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let dielectric = e
        .set_material(
            None,
            "baseColor,metallic,roughness",
            &[1., 1., 1., 1., 0., 0.8],
        )
        .unwrap();
    let metal = e
        .set_material(
            None,
            "baseColor,metallic,roughness",
            &[1., 1., 1., 1., 1., 0.2],
        )
        .unwrap();
    let unlit = e
        .set_material(None, "unlit,baseColor", &[1., 0., 1., 0., 1.])
        .unwrap();
    let mut add = |name, material, x, y, s| {
        let trs = [x, y, 0., 0., 0., 0., 1., s, s, s];
        e.add_node(name, None, Some(geometry), Some(material), &trs, true)
            .unwrap()
    };
    let nodes = [
        add("dielectric", dielectric, -0.65, 0., 1.),
        add("metal", metal, 0.65, 0., 1.),
        add("unlit", unlit, 0., 0.9, 0.55),
    ];
    (e, nodes)
}

fn rgba(e: &mut TriaEngine, nodes: [u32; 3]) -> Vec<u8> {
    let pixels = e.render_cpu().unwrap();
    assert_eq!(pixels.len(), 65 * 65 * 4);
    for ((x, y), node) in [(22, 32), (43, 32), (32, 18)].into_iter().zip(nodes) {
        assert_eq!(e.pick_pixel(x, y).unwrap()[0], f64::from(node));
    }
    assert_eq!(at(&pixels, 32, 18), [0, 255, 0, 255]);
    assert_eq!(at(&pixels, 32, 32), [0, 0, 0, 255]);
    pixels
}
fn at(pixels: &[u8], x: usize, y: usize) -> [u8; 4] {
    pixels[(y * 65 + x) * 4..(y * 65 + x + 1) * 4]
        .try_into()
        .unwrap()
}

#[test]
fn r54_hdr_environment_exact_encoded_and_native_reference() {
    let (mut e, nodes) = engine();
    let dark = rgba(&mut e, nodes);
    e.enable_studio_ibl(0.25).unwrap();
    let studio = rgba(&mut e, nodes);
    assert_ne!(studio, dark);
    e.clear_ibl();
    assert_eq!(rgba(&mut e, nodes), dark);
    let prior = e.telemetry_json();
    e.set_hdr_environment(&flat(A), 0.25).unwrap();
    assert_eq!(
        e.telemetry_json(),
        prior,
        "setting environment must not draw"
    );
    let ibl = e.stage.environment.as_ref().unwrap();
    assert_eq!(ibl.map.sample(Vec3::X), [1.5, 0.25, 0.125]);
    let reference = IblData::from_equirectangular_hdr(W, H, linear(A), 0.25).unwrap();
    assert_eq!(ibl.sh9, reference.sh9);
    let encoded = rgba(&mut e, nodes);
    for x in [22, 43] {
        let [r, g, b, a] = at(&encoded, x, 32);
        assert!(r > g && g > b && a == 255, "{r} {g} {b} {a}");
    }
    e.stage.environment = Some(reference);
    assert_eq!(rgba(&mut e, nodes), encoded);
    e.set_hdr_environment_pixels(W, H, linear(A), 0.25).unwrap();
    assert_eq!(rgba(&mut e, nodes), encoded);
    e.set_hdr_environment(&flat(L), 0.25).unwrap();
    let clipped = rgba(&mut e, nodes);
    assert!(
        at(&encoded, 22, 32)[0] < 250
            && i16::from(at(&encoded, 22, 32)[0]) - i16::from(at(&clipped, 22, 32)[0]) >= 8
    );
    e.set_hdr_environment(&flat(B), 0.25).unwrap();
    let swapped = rgba(&mut e, nodes);
    assert_ne!(swapped, encoded);
    for x in [22, 43] {
        let [r, g, b, a] = at(&swapped, x, 32);
        assert!(g > b && b > r && a == 255);
    }
    println!(
        "R54_HDR_NATIVE A={:?}/{:?} clipped={:?}/{:?} B={:?}/{:?} dark={:?}/{:?} studio={:?}/{:?}",
        at(&encoded, 22, 32),
        at(&encoded, 43, 32),
        at(&clipped, 22, 32),
        at(&clipped, 43, 32),
        at(&swapped, 22, 32),
        at(&swapped, 43, 32),
        at(&dark, 22, 32),
        at(&dark, 43, 32),
        at(&studio, 22, 32),
        at(&studio, 43, 32),
    );
    e.set_hdr_environment_pixels(W, H, linear(A), 0.25).unwrap();
    assert_eq!(rgba(&mut e, nodes), encoded);
    e.clear_ibl();
    assert_eq!(rgba(&mut e, nodes), dark);
    e.enable_studio_ibl(0.25).unwrap();
    assert_eq!(rgba(&mut e, nodes), studio);
}

#[test]
fn r54_hdr_environment_orientation_and_invalid_atomic() {
    let (mut e, nodes) = engine();
    // Independently authored canonical rows: deliberately not a uniform image.
    let colors = [A, B, L, [32, 16, 192, 129], B, L, A, [16, 64, 128, 129]];
    let pixels: Vec<f32> = colors
        .iter()
        .flat_map(|c| {
            let s = 2.0_f32.powi(i32::from(c[3]) - 136);
            c[..3].iter().map(move |&x| f32::from(x) * s)
        })
        .collect();
    let canon = rgbe(&colors, 4, 2, "-Y 2 +X 4");
    let reversed = rgbe(
        &colors.into_iter().rev().collect::<Vec<_>>(),
        4,
        2,
        "+Y 2 -X 4",
    );
    e.set_hdr_environment(&canon, 0.25).unwrap();
    let first = rgba(&mut e, nodes);
    e.set_hdr_environment(&reversed, 0.25).unwrap();
    assert_eq!(rgba(&mut e, nodes), first);
    e.set_hdr_environment_pixels(4, 2, pixels, 0.25).unwrap();
    assert_eq!(rgba(&mut e, nodes), first);
    let before = e.stage.environment.clone().unwrap();
    let before_rev = match &before.map {
        EnvironmentMap::EquirectangularHdr { data, .. } => data.revision(),
        _ => panic!("HDR expected"),
    };
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let too_large = b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 4096 +X 4096\n";
    for bad in [b"not hdr".as_slice(), &canon[..canon.len() - 1], too_large] {
        assert!(e.set_hdr_environment(bad, 0.25).is_err());
    }
    for (w, h, data, intensity) in [
        (0, 1, vec![], 0.25),
        (4096, 4096, vec![0.; 3], 0.25),
        (u32::MAX, 2, vec![0.; 6], 0.25),
        (1, 1, vec![0.; 2], 0.25),
        (1, 1, vec![f32::NAN, 0., 0.], 0.25),
        (1, 1, vec![-1., 0., 0.], 0.25),
        (1, 1, vec![65505., 0., 0.], 0.25),
        (1, 1, vec![f32::INFINITY, 0., 0.], 0.25),
        (1, 1, vec![2., 0., 0.], f32::MAX),
        (1, 1, vec![0.; 3], -1.),
        (1, 1, vec![0.; 3], f32::NAN),
    ] {
        assert!(e.set_hdr_environment_pixels(w, h, data, intensity).is_err());
    }
    let after = e.stage.environment.as_ref().unwrap();
    let after_rev = match &after.map {
        EnvironmentMap::EquirectangularHdr { data, .. } => data.revision(),
        _ => panic!("HDR expected"),
    };
    assert_eq!(before_rev, after_rev);
    assert_eq!(after, &before);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(rgba(&mut e, nodes), first);
}

#[test]
fn r54_hdr_environment_scene_replacement_and_zero_intensity() {
    let (mut e, nodes) = engine();
    let blank = e.export_scene_json().unwrap();
    let dark = rgba(&mut e, nodes);
    e.set_hdr_environment(&flat(A), 0.).unwrap();
    assert_eq!(rgba(&mut e, nodes), dark);
    e.set_hdr_environment(&flat(A), 0.25).unwrap();
    let lit = rgba(&mut e, nodes);
    assert_ne!(lit, dark);
    assert!(e.import_scene_json("not json").is_err());
    assert_eq!(rgba(&mut e, nodes), lit);
    // Structural JSON intentionally omits HDR. Its successful scene replacement
    // cannot resurrect the old environment.
    assert_eq!(e.export_scene_json().unwrap(), blank);
    e.import_scene_json(&blank).unwrap();
    assert!(e.stage.environment.is_none());
    assert_eq!(e.render_cpu().unwrap(), dark);
}
