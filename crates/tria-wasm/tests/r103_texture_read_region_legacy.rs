//! R103 existing raw native control; deliberately does not call the absent ABI.
use tria_wasm::TriaEngine;

#[test]
fn r103_existing_whole_snapshot_cannot_inspect_large_legal_atlas() {
    const CAP: u32 = 64 * 1024 * 1024;
    let mut e = TriaEngine::new(16, 16).unwrap();
    let small: Vec<u8> = (0..48).collect();
    let tiny = e
        .create_texture_with_filter(4, 3, small.clone(), "srgb", "mirror", "clamp", "nearest")
        .unwrap();
    let whole = e.texture_pixel_snapshot(tiny, 48).unwrap();
    assert_eq!(&whole[28..], small.as_slice());
    assert_eq!(whole.len(), 76);
    assert!(e.texture_pixel_snapshot(tiny, 16).is_err());
    assert_eq!(&whole[48..56], &[20, 21, 22, 23, 24, 25, 26, 27]);
    assert_eq!(&whole[64..72], &[36, 37, 38, 39, 40, 41, 42, 43]);

    // Legal decoded atlas with 4,096 more pixels than the full read API admits.
    let (width, height) = (4097_u32, 4096_u32);
    let payload = (width as usize) * (height as usize) * 4;
    assert_eq!(payload, 67_125_248);
    let mut rgba = vec![0_u8; payload];
    rgba[payload - 4..].copy_from_slice(&[17, 29, 41, 53]);
    let large = e
        .create_texture_with_filter(width, height, rgba, "linear", "repeat", "clamp", "nearest")
        .unwrap();
    assert_eq!(e.texture_size(large).unwrap(), [width, height]);
    let info = e.texture_metadata_snapshot(large).unwrap();
    assert_eq!(&info[..2], &[width, height]);
    assert!(e.texture_pixel_snapshot(large, CAP).is_err());
    assert!(e.texture_pixel_snapshot(large, CAP + 1).is_err());
    assert!(e.texture_pixel_snapshot(large, 4).is_err());
    assert_eq!(e.texture_metadata_snapshot(large).unwrap(), info);
    println!(
        "R103_TEXTURE_READ_REGION_NATIVE_LEGACY legal_atlas=4097x4096 rgba=67125248 whole_cap=67108864 tiny_caps=true no_absent_symbol=true"
    );
}
