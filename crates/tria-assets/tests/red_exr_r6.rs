//! R6 EXR layered image audit. Synthetic images, at most sixteen pixels per layer.
use exr::prelude::*;
use tria_assets::{AssetError, Limits, decode_exr};

fn multipart(depth: usize, rgb: usize) -> Vec<u8> {
    let layer1 = Layer::new(
        (depth, depth),
        LayerAttributes::named("depth"),
        Encoding::FAST_LOSSLESS,
        SpecificChannels::build()
            .with_channel::<f32>("Z")
            .with_pixel_fn(|_| (9f32,)),
    );
    let layer2 = Layer::new(
        (rgb, rgb),
        LayerAttributes::named("beauty"),
        Encoding::FAST_LOSSLESS,
        SpecificChannels::rgb(|pos: Vec2<usize>| {
            let r = (pos.y() * rgb + pos.x()) as f32 + 1.0;
            (r, r * 2.0, r * 3.0)
        }),
    );
    let attributes = ImageAttributes::new(IntegerBounds::from_dimensions((
        depth.max(rgb),
        depth.max(rgb),
    )));
    let image = Image::empty(attributes)
        .with_layer(layer1)
        .with_layer(layer2);
    let mut bytes = std::io::Cursor::new(Vec::new());
    image.write().to_buffered(&mut bytes).unwrap();
    bytes.into_inner()
}

#[test]
fn exr_dimensions_and_pixels_match_first_rgb_layer() {
    let bytes = multipart(2, 4);
    // Independent native EXR reader chooses the second part.
    let oracle = exr::prelude::read()
        .no_deep_data()
        .largest_resolution_level()
        .rgba_channels(
            |res, _| vec![[0.0f32; 3]; res.width() * res.height()],
            |buf, pos, (r, g, b, _a): (f32, f32, f32, f32)| {
                // Use Tria's expected geometry, not Tria's implementation.
                buf[pos.y() * 4 + pos.x()] = [r, g, b];
            },
        )
        .first_valid_layer()
        .all_attributes()
        .from_buffered(std::io::Cursor::new(&bytes))
        .unwrap();
    assert_eq!(oracle.layer_data.size, Vec2(4, 4));
    assert_eq!(oracle.layer_data.channel_data.pixels[15], [16., 32., 48.]);
    let image = decode_exr(&bytes, Limits::default()).unwrap();
    eprintln!(
        "EXR result: {}x{}, {} pixels; oracle 4x4/16, encoded {} bytes",
        image.width,
        image.height,
        image.data.len() / 3,
        bytes.len()
    );
    assert_eq!((image.width, image.height), (4, 4));
    assert_eq!(
        &image.data,
        oracle.layer_data.channel_data.pixels.as_flattened()
    );
}

#[test]
fn exr_limits_apply_to_selected_rgb_layer_not_metadata_part() {
    let mut bypasses = 0;
    for limits in [
        Limits {
            max_image_dimension: 2,
            ..Limits::default()
        },
        Limits {
            max_image_pixels: 4,
            ..Limits::default()
        },
    ] {
        let actual = decode_exr(&multipart(2, 4), limits);
        if let Ok(image) = &actual {
            eprintln!(
                "selected 4x4 RGB layer accepted under dimension={} pixels={} via first 2x2 depth part as {}x{}",
                limits.max_image_dimension, limits.max_image_pixels, image.width, image.height
            );
        }
        bypasses += usize::from(!matches!(actual, Err(AssetError::Limit(_))));
    }
    assert_eq!(
        bypasses, 0,
        "limits must reject the selected RGB layer, not silently crop it"
    );
}

#[test]
fn exr_smaller_rgb_layer_without_tight_limits_is_not_lost() {
    let result = decode_exr(&multipart(4, 2), Limits::default());
    eprintln!("4x4 depth + 2x2 RGB under default limits: {result:?}");
    let image = result.unwrap();
    assert_eq!((image.width, image.height), (2, 2));
    assert_eq!(&image.data[9..12], &[4., 8., 12.]);
}

#[test]
fn selected_exr_part_obeys_exact_limits_regardless_of_other_part_size() {
    let bytes = multipart(4, 2);
    let exact = Limits {
        max_image_dimension: 2,
        max_image_pixels: 4,
        max_buffer_bytes: bytes.len(),
        ..Limits::default()
    };
    let image = decode_exr(&bytes, exact).unwrap();
    assert_eq!((image.width, image.height, image.data.len()), (2, 2, 12));
    assert!(matches!(
        decode_exr(
            &bytes,
            Limits {
                max_buffer_bytes: bytes.len() - 1,
                ..exact
            }
        ),
        Err(AssetError::Limit("encoded EXR bytes"))
    ));
    let bytes = multipart(2, 4);
    let exact = Limits {
        max_image_dimension: 4,
        max_image_pixels: 16,
        ..Limits::default()
    };
    assert_eq!(decode_exr(&bytes, exact).unwrap().data.len(), 48);
}

#[test]
fn exr_two_rgb_parts_use_first_color_layer() {
    let first = Layer::new(
        (2, 2),
        LayerAttributes::named("first"),
        Encoding::FAST_LOSSLESS,
        SpecificChannels::rgb(|_| (1f32, 2f32, 3f32)),
    );
    let second = Layer::new(
        (4, 4),
        LayerAttributes::named("second"),
        Encoding::FAST_LOSSLESS,
        SpecificChannels::rgba(|_| (10f32, 20f32, 30f32, 0.5f32)),
    );
    let canvas = ImageAttributes::new(IntegerBounds::from_dimensions((4, 4)));
    let image = Image::empty(canvas).with_layer(first).with_layer(second);
    let mut bytes = std::io::Cursor::new(Vec::new());
    image.write().to_buffered(&mut bytes).unwrap();
    let bytes = bytes.into_inner();
    let exact = Limits {
        max_image_dimension: 2,
        max_image_pixels: 4,
        ..Limits::default()
    };
    let decoded = decode_exr(&bytes, exact).unwrap();
    assert_eq!(
        (decoded.width, decoded.height, decoded.data),
        (2, 2, [1., 2., 3.].repeat(4))
    );
}

#[test]
fn exr_missing_rgb_and_truncated_data_fail_cleanly() {
    let layer = Layer::new(
        (2, 2),
        LayerAttributes::named("depth only"),
        Encoding::FAST_LOSSLESS,
        SpecificChannels::build()
            .with_channel::<f32>("Z")
            .with_pixel_fn(|_| (1f32,)),
    );
    let mut bytes = std::io::Cursor::new(Vec::new());
    Image::from_layer(layer)
        .write()
        .to_buffered(&mut bytes)
        .unwrap();
    assert!(matches!(
        decode_exr(&bytes.into_inner(), Limits::default()),
        Err(AssetError::Decode(_))
    ));
    let bytes = multipart(2, 4);
    for end in [0, 4, bytes.len() / 2, bytes.len() - 1] {
        assert!(
            decode_exr(&bytes[..end], Limits::default()).is_err(),
            "truncated at {end}"
        );
    }
}

#[test]
fn exr_impossible_offset_table_is_rejected_before_pixel_decode() {
    let mut bytes = multipart(2, 4);
    let marker = b"dataWindow\0box2i\0";
    let attr = bytes
        .windows(marker.len())
        .position(|b| b == marker)
        .unwrap()
        + marker.len();
    assert_eq!(&bytes[attr..attr + 4], &16_i32.to_le_bytes());
    // Enlarge just the first non-color part's data-window height. No chunks or
    // offset entries have been added. The total declared table cannot fit.
    bytes[attr + 4 + 12..attr + 4 + 16].copy_from_slice(&65535_i32.to_le_bytes());
    assert!(matches!(
        decode_exr(&bytes, Limits::default()),
        Err(AssetError::Invalid("EXR chunk offset table exceeds input"))
    ));
}
