//! Small encoder-generated KTX2 controls: validate before image allocation.
#![cfg(feature = "ktx2")]

use ktx::{
    Texture2, TextureCreateInfo, TextureCreateStorage, VkFormat,
    encode_params::{
        BasisParams, KTX_BASIS_CODEC_UASTC_LDR_4X4, KTX_BASIS_PARAMS_SIZE,
        KTX_PACK_UASTC_LEVEL_FASTEST,
    },
};
use tria_assets::{
    AssetError, Ktx2CompressedTarget, Limits, decode_image, decode_ktx2, decode_ktx2_compressed,
};

#[derive(Clone, Copy, Debug)]
enum Encoding {
    Raw,
    Zlib,
    Zstd,
    Etc1s,
    Uastc,
    UastcZstd,
}

fn fixture(width: u32, height: u32, levels: u32, encoding: Encoding) -> Vec<u8> {
    let info = TextureCreateInfo {
        vk_format: VkFormat::R8G8B8A8_UNORM,
        base_width: width,
        base_height: height,
        base_depth: 1,
        num_dimensions: 2,
        num_levels: levels,
        num_layers: 1,
        num_faces: 1,
        ..Default::default()
    };
    let mut tex = Texture2::create(&info, TextureCreateStorage::AllocStorage).unwrap();
    for level in 0..levels {
        let w = (width >> level).max(1);
        let h = (height >> level).max(1);
        // Different constant colors at every level, never arbitrary external data.
        let pixels = [15 + level as u8, 40, 80, 255].repeat((w * h) as usize);
        tex.set_image_from_memory(level, 0, 0, &pixels).unwrap();
    }
    match encoding {
        Encoding::Raw => (),
        Encoding::Zlib => tex.deflate_zlib(9).unwrap(),
        Encoding::Zstd => tex.deflate_zstd(3).unwrap(),
        Encoding::Etc1s => tex.compress_basis(128).unwrap(),
        Encoding::Uastc | Encoding::UastcZstd => {
            tex.compress_basis_ex(&BasisParams {
                struct_size: KTX_BASIS_PARAMS_SIZE,
                codec: KTX_BASIS_CODEC_UASTC_LDR_4X4,
                thread_count: 1,
                uastc_flags: KTX_PACK_UASTC_LEVEL_FASTEST,
                ..Default::default()
            })
            .unwrap();
            if matches!(encoding, Encoding::UastcZstd) {
                tex.deflate_zstd(3).unwrap();
            }
        }
    }
    tex.write_to_memory().unwrap()
}

fn cap(width: u32, height: u32, bytes: usize) -> Limits {
    Limits {
        max_image_dimension: width.max(height),
        max_image_pixels: (width * height) as usize,
        max_buffer_bytes: bytes,
        ..Default::default()
    }
}

fn level_length(bytes: &mut [u8], level: usize, len: u64) {
    let start = 80 + level * 24 + 16;
    bytes[start..start + 8].copy_from_slice(&len.to_le_bytes());
}

fn dfd_offset(bytes: &[u8]) -> usize {
    u32::from_le_bytes(bytes[48..52].try_into().unwrap()) as usize
}

fn set32(bytes: &mut [u8], offset: usize, v: u32) {
    bytes[offset..offset + 4].copy_from_slice(&v.to_le_bytes());
}

#[test]
fn raw_zstd_and_zlib_keep_exact_rgba_and_mip_tail() {
    for encoding in [Encoding::Raw, Encoding::Zlib, Encoding::Zstd] {
        // NPOT levels: 3x5, 1x2, 1x1. Base pixel limit is deliberately exact,
        // not retroactively applied to the sum of valid mip levels.
        let bytes = fixture(3, 5, 3, encoding);
        let limits = cap(3, 5, bytes.len());
        let image = decode_ktx2(&bytes, limits).unwrap_or_else(|e| panic!("{encoding:?}: {e}"));
        assert_eq!((image.width, image.height), (3, 5));
        assert_eq!(image.pixels, [15, 40, 80, 255].repeat(15));
        assert_eq!(decode_image(&bytes, limits).unwrap().pixels, image.pixels);
        for limits in [
            Limits {
                max_image_dimension: 4,
                ..limits
            },
            Limits {
                max_image_pixels: 14,
                ..limits
            },
            Limits {
                max_buffer_bytes: bytes.len() - 1,
                ..limits
            },
        ] {
            assert!(matches!(
                decode_ktx2(&bytes, limits),
                Err(AssetError::Limit(_))
            ));
        }
    }
}

#[test]
fn zero_level_count_for_uncompressed_source_keeps_single_stored_level() {
    for encoding in [Encoding::Raw, Encoding::Zlib, Encoding::Zstd] {
        let mut bytes = fixture(2, 2, 1, encoding);
        let limits = cap(2, 2, bytes.len());
        let original = decode_ktx2(&bytes, limits).unwrap();
        set32(&mut bytes, 40, 0);
        let actual = decode_ktx2(&bytes, limits).unwrap();
        assert_eq!(actual.pixels, original.pixels);
    }
}

#[test]
fn forged_inflated_lengths_are_rejected_before_rgba_or_gpu_load() {
    for encoding in [Encoding::Zlib, Encoding::Zstd] {
        let mut bytes = fixture(2, 2, 2, encoding);
        let limits = cap(2, 2, bytes.len());
        assert!(decode_ktx2(&bytes, limits).is_ok());
        // Keep CI mutations small (4 KiB claimed) even on a broken decoder.
        // The separate address-capped probe measured 32/256 MiB declarations.
        for level in [0, 1] {
            let mut claim = bytes.clone();
            level_length(&mut claim, level, 4096);
            for err in [
                decode_ktx2(&claim, limits).unwrap_err(),
                decode_image(&claim, limits).unwrap_err(),
                decode_ktx2_compressed(&claim, Ktx2CompressedTarget::Bc7Rgba, limits).unwrap_err(),
            ] {
                assert_eq!(err, AssetError::Limit("KTX2 decoded level bytes"));
            }
        }
        level_length(&mut bytes, 0, 15);
        assert!(matches!(
            decode_ktx2(&bytes, limits),
            Err(AssetError::Invalid("KTX2 level byte length"))
        ));
    }
}

#[test]
fn real_basis_and_uastc_mip_chains_transcode_to_all_supported_targets() {
    for encoding in [Encoding::Etc1s, Encoding::Uastc, Encoding::UastcZstd] {
        let bytes = fixture(8, 8, 4, encoding);
        let limits = cap(8, 8, bytes.len());
        let rgba = decode_ktx2(&bytes, limits).unwrap_or_else(|e| panic!("{encoding:?}: {e}"));
        assert_eq!((rgba.width, rgba.height, rgba.pixels.len()), (8, 8, 256));
        for pixel in rgba.pixels.as_chunks::<4>().0 {
            for (a, b) in pixel.iter().zip([15_u8, 40, 80, 255]) {
                assert!(a.abs_diff(b) <= 3, "{encoding:?}: {pixel:?}");
            }
        }
        for target in [
            Ktx2CompressedTarget::Bc7Rgba,
            Ktx2CompressedTarget::Etc2Rgba,
            Ktx2CompressedTarget::Astc4x4Rgba,
        ] {
            let compressed = decode_ktx2_compressed(&bytes, target, limits)
                .unwrap_or_else(|e| panic!("{encoding:?} {target:?}: {e}"));
            assert_eq!(
                (compressed.width, compressed.height, compressed.target),
                (8, 8, target)
            );
            assert_eq!(
                compressed
                    .mips
                    .iter()
                    .map(|(w, h, b)| (*w, *h, b.len()))
                    .collect::<Vec<_>>(),
                vec![(8, 8, 64), (4, 4, 16), (2, 2, 16), (1, 1, 16)]
            );
        }
        let mut claim = bytes.clone();
        level_length(&mut claim, 2, 4096);
        let expected = if matches!(encoding, Encoding::Etc1s) {
            AssetError::Invalid("KTX2 BasisLZ uncompressed byte length")
        } else {
            AssetError::Limit("KTX2 decoded level bytes")
        };
        assert_eq!(decode_ktx2(&claim, limits).unwrap_err(), expected);
        assert_eq!(
            decode_ktx2_compressed(&claim, Ktx2CompressedTarget::Bc7Rgba, limits).unwrap_err(),
            expected
        );
    }
}

#[test]
fn legacy_supercompressed_zero_dfd_planes_are_still_supported() {
    for encoding in [
        Encoding::Zlib,
        Encoding::Zstd,
        Encoding::Etc1s,
        Encoding::UastcZstd,
    ] {
        let mut bytes = fixture(8, 8, 1, encoding);
        let limits = cap(8, 8, bytes.len());
        let expected = decode_ktx2(&bytes, limits).unwrap();
        let off = dfd_offset(&bytes);
        bytes[off + 20..off + 28].fill(0);
        let got = decode_ktx2(&bytes, limits).unwrap_or_else(|e| panic!("{encoding:?}: {e}"));
        assert_eq!(got.pixels, expected.pixels);
    }
}

#[test]
fn malformed_header_table_and_metadata_fail_closed() {
    let original = fixture(4, 4, 2, Encoding::Zlib);
    let limits = cap(4, 4, original.len());
    for offset in [12, 79, 80, 103, 127] {
        assert!(decode_ktx2(&original[..offset], limits).is_err());
    }
    for (offset, value) in [
        (20, 0),        // zero width
        (40, 32),       // impossible mip count
        (48, 0),        // missing DFD
        (52, u32::MAX), // claimed DFD outside file
        (56, 1),        // KVD overlaps header
        (12, 0),        // unrecognized declared color format
        (32, 2),        // two array layers are not an output image plane
        (36, 6),        // cube faces not budgeted by a single-plane API
    ] {
        let mut bytes = original.clone();
        set32(&mut bytes, offset, value);
        assert!(decode_ktx2(&bytes, limits).is_err(), "{offset}={value}");
    }
    let mut overlapping = original.clone();
    let first = overlapping[80..88].to_vec();
    overlapping[104..112].copy_from_slice(&first);
    assert!(matches!(
        decode_ktx2(&overlapping, limits),
        Err(AssetError::Invalid(
            "KTX2 level outside input or overlapping"
        ))
    ));
    let mut corrupted = original.clone();
    let off = dfd_offset(&corrupted);
    corrupted[off + 20] = 255; // inconsistent block size / post-inflation alignment
    assert!(decode_ktx2(&corrupted, limits).is_err());
    let mut span = original.clone();
    span[80..88].copy_from_slice(&u64::MAX.to_le_bytes());
    assert!(decode_ktx2(&span, limits).is_err());
}

#[test]
fn valid_large_source_still_rejects_tight_dimensions_and_pixels() {
    let bytes = fixture(16, 16, 1, Encoding::Zstd);
    let limits = cap(16, 16, bytes.len());
    assert!(decode_ktx2(&bytes, limits).is_ok());
    assert!(matches!(
        decode_ktx2(
            &bytes,
            Limits {
                max_image_dimension: 2,
                ..limits
            }
        ),
        Err(AssetError::Limit("KTX2 image dimensions"))
    ));
    assert!(matches!(
        decode_ktx2(
            &bytes,
            Limits {
                max_image_pixels: 4,
                ..limits
            }
        ),
        Err(AssetError::Limit("KTX2 image pixels"))
    ));
}
