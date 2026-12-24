//! The compressed Texture contract validates logical mip dimensions and
//! keeps the encoding metadata and hardware block-format tag in agreement.
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat as Format, CompressedMip, FrameError, Texture,
    TextureFilter,
};

const PAIRS: [(Format, Format); 3] = [
    (Format::Bc7RgbaUnorm, Format::Bc7RgbaUnormSrgb),
    (Format::Etc2Rgba8Unorm, Format::Etc2Rgba8UnormSrgb),
    (Format::Astc4x4RgbaUnorm, Format::Astc4x4RgbaUnormSrgb),
];

fn chain(format: Format, mut w: u32, mut h: u32) -> Vec<CompressedMip> {
    let mut mips = Vec::new();
    loop {
        let len = format.expected_bytes(w, h).unwrap();
        mips.push(CompressedMip {
            width: w,
            height: h,
            data: vec![mips.len() as u8 + 1; len],
        });
        if w == 1 && h == 1 {
            break;
        }
        w = (w / 2).max(1);
        h = (h / 2).max(1);
    }
    mips
}

#[test]
fn valid_partial_full_npot_and_terminal_subblock_mips_are_preserved() {
    for format in PAIRS.into_iter().flat_map(|(a, b)| [a, b]) {
        for (w, h) in [(4, 4), (12, 20), (4, 16), (4, 12), (20, 4)] {
            let mips = chain(format, w, h);
            let levels = (32 - w.max(h).leading_zeros()) as usize;
            assert_eq!(mips.len(), levels);
            assert_eq!(
                [mips.last().unwrap().width, mips.last().unwrap().height],
                [1, 1]
            );
            assert_eq!(mips.last().unwrap().data.len(), 16);
            for count in [1, levels - 1, levels] {
                let tex = Texture::from_compressed(w, h, format, mips[..count].to_vec()).unwrap();
                assert_eq!(tex.mip_levels(), count as u32);
                assert_eq!(tex.max_mip_levels(), levels as u32);
                assert_eq!(tex.compressed_data(), Some((format, &mips[..count])));
            }
            // Existing base-level and malformed-block constraints are unchanged.
            assert!(matches!(
                Texture::from_compressed(w, h, format, Vec::new()),
                Err(FrameError::InvalidTexture)
            ));
            let mut malformed = mips.clone();
            malformed[levels - 1].data.pop();
            assert!(matches!(
                Texture::from_compressed(w, h, format, malformed),
                Err(FrameError::InvalidTexture)
            ));
        }
        // The pinned backend requires base-level block alignment. Sub-block
        // logical dimensions are valid only inside a chain.
        for (w, h) in [(1, 1), (3, 4), (4, 3), (3, 5)] {
            assert!(matches!(
                Texture::from_compressed(w, h, format, chain(format, w, h)),
                Err(FrameError::InvalidTexture)
            ));
        }
    }
    // The core resource is backend-independent. Keep the theoretical extent
    // count, rather than importing an arbitrary adapter texture limit.
    let format = Format::Bc7RgbaUnorm;
    let large = Texture::from_compressed(65_536, 4, format, chain(format, 65_536, 4)).unwrap();
    assert_eq!(large.mip_levels(), 17);
    assert_eq!(large.max_mip_levels(), 17);
}

#[test]
fn repeated_terminal_mips_are_rejected_before_gpu_upload() {
    let mut unexpected = Vec::new();
    for format in PAIRS.into_iter().flat_map(|(a, b)| [a, b]) {
        for (w, h) in [(4, 4), (12, 20), (4, 16), (4, 12)] {
            let mut mips = chain(format, w, h);
            let theoretical = mips.len();
            mips.push(mips.last().unwrap().clone());
            let invalid = Texture::from_compressed(w, h, format, mips);
            if let Ok(texture) = invalid {
                println!(
                    "{format:?} {w}x{h} accepted {} levels, max={theoretical}",
                    texture.mip_levels()
                );
                unexpected.push((format, w, h));
            } else {
                assert_eq!(invalid.unwrap_err(), FrameError::InvalidTexture);
            }
        }
    }
    assert!(
        unexpected.is_empty(),
        "invalid descriptor mip count accepted: {unexpected:?}"
    );
}

#[test]
fn reinterpreting_each_paired_format_preserves_blocks_and_sampling_metadata() {
    let mut wrong = Vec::new();
    for (linear, srgb) in PAIRS {
        for (from, to, color) in [
            (linear, srgb, ColorSpace::Srgb),
            (srgb, linear, ColorSpace::Linear),
        ] {
            let mips = chain(from, 12, 20);
            let texture = Texture::from_compressed(12, 20, from, mips.clone())
                .unwrap()
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(AddressMode::ClampToEdge, AddressMode::MirrorRepeat);
            let before_ptrs: Vec<_> = texture
                .compressed_data()
                .unwrap()
                .1
                .iter()
                .map(|m| m.data.as_ptr())
                .collect();
            let texture = texture.with_color_space(color);
            let (actual, actual_mips) = texture.compressed_data().unwrap();
            let after_ptrs: Vec<_> = actual_mips.iter().map(|m| m.data.as_ptr()).collect();
            assert_eq!(texture.color_space(), color);
            assert_eq!(texture.filter(), TextureFilter::Nearest);
            assert_eq!(
                texture.address_modes(),
                [AddressMode::ClampToEdge, AddressMode::MirrorRepeat]
            );
            assert_eq!(actual_mips, &mips);
            assert_eq!(
                before_ptrs, after_ptrs,
                "reinterpretation must not copy block payload"
            );
            println!("{from:?} => {color:?}, tag={actual:?}, required={to:?}");
            if actual != to {
                wrong.push((from, actual, to));
            }
            let original = if from.is_srgb() {
                ColorSpace::Srgb
            } else {
                ColorSpace::Linear
            };
            let back = texture.with_color_space(original);
            assert_eq!(back.compressed_data(), Some((from, mips.as_slice())));
        }
    }
    assert!(
        wrong.is_empty(),
        "metadata diverged from actual GPU-format tag: {wrong:?}"
    );
}
