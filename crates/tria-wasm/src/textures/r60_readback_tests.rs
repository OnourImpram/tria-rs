use super::*;
use tria::render::{CompressedFormat, CompressedMip};

const HEADER: usize = 28;
const CAP: u32 = 64 * 1024 * 1024;
const PIXELS: [u8; 16] = [
    17, 83, 193, 19, 71, 39, 113, 87, 207, 43, 99, 161, 5, 149, 223, 239,
];
const NEW: [u8; 8] = [255, 255, 0, 255, 0, 255, 255, 255];

// Exactly one raw target admission in the test-only baseline. The old
// implementation must fail to compile here with E0599, not in setup.
fn read(engine: &TriaEngine, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
    engine.texture_pixel_snapshot(id, max_bytes)
}

fn packet(engine: &TriaEngine, id: u32, max_bytes: u32, words: [u32; 7], rgba: &[u8]) -> Vec<u8> {
    let bytes = read(engine, id, max_bytes).unwrap();
    assert_eq!(bytes.len(), HEADER + rgba.len());
    let (encoded, tail) = bytes[..HEADER].as_chunks::<4>();
    assert!(tail.is_empty());
    let actual: Vec<u32> = encoded.iter().copied().map(u32::from_le_bytes).collect();
    assert_eq!(actual, words);
    assert_eq!(&bytes[HEADER..], rgba);
    bytes
}

#[test]
fn r60_decoded_texture_packet_is_exact_bounded_and_owned() {
    let mut engine = TriaEngine::new(16, 16).unwrap();
    let id = engine
        .create_texture_with_filter(
            2,
            2,
            PIXELS.to_vec(),
            "linear",
            "mirror",
            "clamp",
            "nearest",
        )
        .unwrap();
    let original = Arc::clone(engine.textures.get(id).unwrap());
    assert_eq!(engine.texture_size(id).unwrap(), [2, 2]);
    assert_eq!(original.rgba(), PIXELS);
    assert_eq!(original.color_space(), ColorSpace::Linear);
    assert_eq!(
        original.address_modes(),
        [AddressMode::MirrorRepeat, AddressMode::ClampToEdge]
    );
    assert_eq!(original.filter(), TextureFilter::Nearest);
    let scene = engine.export_scene_json().unwrap();
    let telemetry = engine.telemetry_json();
    let count = engine.textures.len();

    // Header: width, height, color, wrap U, wrap V, filter, explicit linear level zero.
    let expected = [2, 2, 1, 1, 2, 1, 0];
    for max in [0, 15, CAP + 1, u32::MAX] {
        let error = read(&engine, id, max).unwrap_err();
        assert!(error.0.contains("maxBytes"));
    }
    let mut first = packet(&engine, id, 16, expected, &PIXELS);
    let second = packet(&engine, id, CAP, expected, &PIXELS);
    first[HEADER..].fill(0);
    assert_eq!(&second[HEADER..], PIXELS);
    packet(&engine, id, 16, expected, &PIXELS);
    assert_eq!(engine.export_scene_json().unwrap(), scene);
    assert_eq!(engine.telemetry_json(), telemetry);
    assert_eq!(engine.textures.len(), count);
    assert!(Arc::ptr_eq(&original, engine.textures.get(id).unwrap()));

    // Update the source resource after both packets were returned.
    engine.update_texture(id, 1, 2, NEW.to_vec()).unwrap();
    let replacement = engine.textures.get(id).unwrap();
    assert!(!Arc::ptr_eq(&original, replacement));
    packet(&engine, id, 8, [1, 2, 1, 1, 2, 1, 0], &NEW);
    assert_eq!(&second[HEADER..], PIXELS);
    assert_eq!(original.rgba(), PIXELS);
    let next = engine
        .create_texture(1, 2, NEW.to_vec(), "srgb", "repeat", "repeat")
        .unwrap();
    assert_eq!(
        next,
        id + 1,
        "reading and rejecting did not consume resource IDs"
    );
    engine.remove_texture(id).unwrap();
    assert!(read(&engine, id, CAP).unwrap_err().0.contains("textureId"));
    assert_eq!(&second[HEADER..], PIXELS);
    packet(&engine, next, 8, [1, 2, 0, 0, 0, 0, 0], &NEW);
    println!(
        "R60_RAW_TEXTURE_SNAPSHOT owned=true top_first=true budget=true stale=true identity=true"
    );
}

#[test]
fn r60_readback_reports_explicit_linear_level_zero_without_mutating_sampling_view() {
    let mut engine = TriaEngine::new(16, 16).unwrap();
    let imported = Texture::new(2, 2, PIXELS.to_vec())
        .unwrap()
        .with_address_modes(AddressMode::Repeat, AddressMode::MirrorRepeat)
        .with_linear_level_zero(true)
        .with_secondary_uv(true);
    let id = engine.textures.insert(Arc::new(imported.clone()));
    let peer = engine
        .textures
        .insert(Arc::new(imported.with_filter(TextureFilter::Linear)));
    let held = Arc::clone(engine.textures.get(id).unwrap());
    let other = Arc::clone(engine.textures.get(peer).unwrap());
    packet(&engine, id, CAP, [2, 2, 0, 0, 1, 0, 1], &PIXELS);
    packet(&engine, peer, CAP, [2, 2, 0, 0, 1, 0, 0], &PIXELS);
    assert!(Arc::ptr_eq(&held, engine.textures.get(id).unwrap()));

    engine
        .set_texture_sampling(id, Some("clamp".into()), None, None)
        .unwrap();
    packet(&engine, id, 16, [2, 2, 0, 2, 1, 0, 1], &PIXELS);
    assert!(engine.textures.get(id).unwrap().uses_secondary_uv());
    engine.update_texture(id, 1, 2, NEW.to_vec()).unwrap();
    packet(&engine, id, 8, [1, 2, 0, 2, 1, 0, 1], &NEW);
    assert!(engine.textures.get(id).unwrap().uses_secondary_uv());
    engine
        .set_texture_sampling(id, None, None, Some("linear".into()))
        .unwrap();
    packet(&engine, id, 8, [1, 2, 0, 2, 1, 0, 0], &NEW);
    assert!(engine.textures.get(id).unwrap().uses_secondary_uv());
    packet(&engine, peer, 16, [2, 2, 0, 0, 1, 0, 0], &PIXELS);
    assert!(Arc::ptr_eq(&other, engine.textures.get(peer).unwrap()));
    assert!(held.linear_level_zero());
    assert_eq!(held.rgba(), PIXELS);
    println!(
        "R60_RAW_TEXTURE_SAMPLER explicit_level_zero=true wrap_preserved=true update_preserved=true explicit_linear_clears=true peer_unchanged=true"
    );
}

#[test]
fn r60_compressed_placeholder_cannot_be_returned_as_decoded_rgba() {
    let mut engine = TriaEngine::new(16, 16).unwrap();
    let compressed = Texture::from_compressed(
        4,
        4,
        CompressedFormat::Bc7RgbaUnorm,
        vec![CompressedMip {
            width: 4,
            height: 4,
            data: vec![0; 16],
        }],
    )
    .unwrap();
    assert!(compressed.compressed_data().is_some());
    assert_eq!(compressed.rgba(), [255; 4]);
    let id = engine.textures.insert(Arc::new(compressed));
    let initial = Arc::clone(engine.textures.get(id).unwrap());
    let count = engine.textures.len();
    assert_eq!(engine.texture_size(id).unwrap(), [4, 4]);
    let error = read(&engine, id, CAP).unwrap_err();
    assert!(error.0.contains("compressed"));
    assert_eq!(engine.textures.len(), count);
    assert!(Arc::ptr_eq(&initial, engine.textures.get(id).unwrap()));
    assert_eq!(initial.compressed_data().unwrap().1[0].data, [0; 16]);

    let healthy = engine
        .create_texture(2, 2, PIXELS.to_vec(), "srgb", "repeat", "repeat")
        .unwrap();
    assert_eq!(healthy, id + 1);
    packet(&engine, healthy, 16, [2, 2, 0, 0, 0, 0, 0], &PIXELS);
    println!("R60_RAW_COMPRESSED rejected_placeholder=true owner_healthy=true unchanged=true");
}
