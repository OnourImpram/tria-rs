//! Positive native controls for bounded stored texture reads.
use super::*;
use tria::render::{CompressedFormat, CompressedMip};

const CAP: u32 = 64 * 1024 * 1024;
const HEADER: usize = 44;

fn packet(words: [u32; 11], rgba: &[u8]) -> Vec<u8> {
    words
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .chain(rgba.iter().copied())
        .collect()
}

#[test]
fn r103_selected_last_texel_of_large_legal_atlas() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let (width, height) = (4097u32, 4096u32);
    let payload = width as usize * height as usize * 4;
    assert_eq!(payload, 67_125_248);
    let mut rgba = vec![0; payload];
    rgba[payload - 4..].copy_from_slice(&[17, 29, 41, 53]);
    let texture = Texture::new(width, height, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_address_modes(AddressMode::Repeat, AddressMode::ClampToEdge)
        .with_linear_level_zero(true);
    let id = e.textures.insert(Arc::new(texture));
    let held = Arc::clone(e.textures.get(id).unwrap());
    let meta = e.texture_metadata_snapshot(id).unwrap();
    assert_eq!(&meta[..7], &[width, height, 1, 0, 2, 0, 1]);
    assert!(held.linear_level_zero());
    assert!(e.texture_pixel_snapshot(id, CAP).is_err());
    assert!(e.texture_pixel_snapshot(id, 4).is_err());
    assert!(
        e.texture_pixel_region(id, 0, 0, width, height, CAP)
            .is_err()
    );
    let expected = packet(
        [width, height, width - 1, height - 1, 1, 1, 1, 0, 2, 0, 1],
        &[17, 29, 41, 53],
    );
    let mut first = e
        .texture_pixel_region(id, width - 1, height - 1, 1, 1, 4)
        .unwrap();
    assert_eq!(first, expected);
    assert_eq!(first.len(), HEADER + 4);
    first[HEADER..].fill(0);
    assert_eq!(
        e.texture_pixel_region(id, width - 1, height - 1, 1, 1, 4)
            .unwrap(),
        expected
    );
    assert!(
        e.texture_pixel_region(id, width - 1, height - 1, 1, 1, 3)
            .is_err()
    );
    assert_eq!(e.texture_metadata_snapshot(id).unwrap(), meta);
    assert!(Arc::ptr_eq(&held, e.textures.get(id).unwrap()));
    assert_eq!(&held.rgba()[payload - 4..], &[17, 29, 41, 53]);
    e.remove_texture(id).unwrap();
    assert!(e.texture_pixel_region(id, 0, 0, 1, 1, 4).is_err());
    assert_eq!(&expected[HEADER..], &[17, 29, 41, 53]);
    println!(
        "R103_TEXTURE_READ_REGION_NATIVE_LARGE selected=4 packet=48 atlas=67125248 full_denied=true linear_level_zero=true owned=true"
    );
}

#[test]
fn r103_selected_rows_preserve_original_alpha_and_sampler() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let rgba = [
        1, 2, 3, 4, 11, 12, 13, 0, 21, 22, 23, 31, 31, 32, 33, 63, 41, 42, 43, 127, 51, 52, 53, 0,
        61, 62, 63, 85, 71, 72, 73, 171, 81, 82, 83, 255, 91, 92, 93, 17, 101, 102, 103, 33, 111,
        112, 113, 49,
    ];
    let id = e
        .create_texture_with_filter(4, 3, rgba.to_vec(), "srgb", "mirror", "clamp", "nearest")
        .unwrap();
    let peer = e.clone_texture(id).unwrap();
    let old = Arc::clone(e.textures.get(id).unwrap());
    let expected = packet(
        [4, 3, 1, 1, 2, 2, 0, 1, 2, 1, 0],
        &[
            51, 52, 53, 0, 61, 62, 63, 85, 91, 92, 93, 17, 101, 102, 103, 33,
        ],
    );
    let actual = e.texture_pixel_region(id, 1, 1, 2, 2, 16).unwrap();
    assert_eq!(actual, expected);
    assert_eq!(actual.len(), HEADER + 16);
    assert_eq!(
        e.texture_pixel_region(id, 0, 0, 4, 3, 48).unwrap(),
        packet([4, 3, 0, 0, 4, 3, 0, 1, 2, 1, 0], &rgba)
    );
    for (x, y, w, h, cap) in [
        (1, 1, 2, 2, 15),
        (1, 1, 2, 2, 0),
        (1, 1, 2, 2, CAP + 1),
        (1, 1, 0, 2, 16),
        (1, 1, 2, 0, 16),
        (3, 2, 2, 1, 8),
        (3, 2, 1, 2, 8),
        (u32::MAX, 0, 2, 1, 8),
        (0, u32::MAX, 1, 2, 8),
        (0, 0, u32::MAX, u32::MAX, CAP),
    ] {
        assert!(e.texture_pixel_region(id, x, y, w, h, cap).is_err());
    }
    assert!(Arc::ptr_eq(&old, e.textures.get(id).unwrap()));
    assert_eq!(
        e.texture_pixel_region(peer, 1, 1, 2, 2, 16).unwrap(),
        expected
    );
    e.update_texture(id, 1, 1, vec![9, 8, 7, 0]).unwrap();
    assert_eq!(&actual[HEADER..], &expected[HEADER..]);
    assert_eq!(
        &e.texture_pixel_region(id, 0, 0, 1, 1, 4).unwrap()[HEADER..],
        &[9, 8, 7, 0]
    );
    assert_eq!(
        e.texture_pixel_region(peer, 1, 1, 2, 2, 16).unwrap(),
        expected
    );
    println!(
        "R103_TEXTURE_READ_REGION_NATIVE_ROWS top_first=true alpha0_rgb=true exact_caps=true overflow_denied=true clone_unchanged=true owned=true"
    );
}

#[test]
fn r103_decoded_mips_admitted_and_compressed_placeholder_denied() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let pyramid = Texture::new(3, 5, [7, 11, 19, 37].repeat(15))
        .unwrap()
        .with_filter(TextureFilter::Nearest)
        .with_mipmaps();
    assert_eq!(pyramid.mip_levels(), 3);
    let id = e.textures.insert(Arc::new(pyramid));
    let held = Arc::clone(e.textures.get(id).unwrap());
    assert_eq!(
        e.texture_pixel_region(id, 1, 3, 2, 2, 16).unwrap(),
        packet(
            [3, 5, 1, 3, 2, 2, 0, 0, 0, 1, 0],
            &[7, 11, 19, 37].repeat(4)
        )
    );
    assert!(Arc::ptr_eq(&held, e.textures.get(id).unwrap()));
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
    assert_eq!(compressed.rgba(), [255; 4]);
    let cid = e.textures.insert(Arc::new(compressed));
    let held_compressed = Arc::clone(e.textures.get(cid).unwrap());
    let err = e.texture_pixel_region(cid, 0, 0, 1, 1, 4).unwrap_err();
    assert!(err.0.contains("compressed"));
    assert!(Arc::ptr_eq(&held_compressed, e.textures.get(cid).unwrap()));
    assert_eq!(
        held_compressed.compressed_data().unwrap().1[0].data,
        [0; 16]
    );
    println!(
        "R103_TEXTURE_READ_REGION_NATIVE_STORAGE decoded_mips=3 level_zero=true compressed_placeholder_denied=true unchanged=true"
    );
}
