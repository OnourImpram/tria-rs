//! Deferred image decoding, dimensions, and resource accounting.
use image::{DynamicImage, ImageFormat, Rgb, RgbImage};
use serde_json::json;
use std::io::Cursor;
use tria_assets::{AssetError, Limits, load_gltf_with};

fn encoded(format: ImageFormat) -> Vec<u8> {
    let mut bytes = Cursor::new(Vec::new());
    let image = RgbImage::from_fn(4, 3, |x, y| Rgb([x as u8 * 60, y as u8 * 50, 128]));
    DynamicImage::ImageRgb8(image)
        .write_to(&mut bytes, format)
        .unwrap();
    bytes.into_inner()
}

#[test]
fn explicit_png_jpeg_and_webp_decoding_preserves_row_order() {
    for format in [ImageFormat::Png, ImageFormat::Jpeg, ImageFormat::WebP] {
        let data = encoded(format);
        let mut doc = json!({"asset":{"version":"2.0"},"images":[{"uri":"picture"}],"textures":[{"source":0}]});
        if format == ImageFormat::WebP {
            doc["extensionsRequired"] = json!(["EXT_texture_webp"]);
            doc["textures"][0] = json!({"extensions":{"EXT_texture_webp":{"source":0}}});
        }
        let a = load_gltf_with(doc.to_string().as_bytes(), Default::default(), |_| {
            Some(&data)
        })
        .unwrap();
        let image = a.decode_texture(0).unwrap();
        assert_eq!((image.width, image.height), (4, 3));
        assert_eq!(image.pixels.len(), 48);
        assert!(image.pixels.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
        if format != ImageFormat::Jpeg {
            assert_eq!(&image.pixels[..4], &[0, 0, 128, 255]);
            assert_eq!(&image.pixels[44..], &[180, 100, 128, 255]);
        }
        for limits in [
            Limits {
                max_image_dimension: 3,
                ..Default::default()
            },
            Limits {
                max_image_pixels: 11,
                ..Default::default()
            },
            Limits {
                max_buffer_bytes: 1,
                ..Default::default()
            },
        ] {
            assert!(matches!(
                a.decode_texture_with_limits(0, limits),
                Err(AssetError::Limit(_))
            ));
        }
        assert!(a.decode_texture(1).is_err());
    }
}

#[test]
fn repeated_image_copies_debit_the_aggregate_limit() {
    let encoded = encoded(ImageFormat::Png);
    let doc = br#"{"asset":{"version":"2.0"},"images":[{"uri":"a"},{"uri":"a"}]}"#;
    let limits = Limits {
        max_buffer_bytes: encoded.len(),
        ..Default::default()
    };
    assert!(matches!(
        load_gltf_with(doc, limits, |_| Some(&encoded)),
        Err(AssetError::Limit(_))
    ));
}

#[test]
fn geometry_loading_does_not_force_texture_decoding() {
    let doc = br#"{"asset":{"version":"2.0"},"images":[{"uri":"a"}],"textures":[{"source":0}]}"#;
    let asset = load_gltf_with(doc, Limits::default(), |_| Some(b"undecodable")).unwrap();
    assert!(matches!(
        asset.decode_texture(0),
        Err(AssetError::Unsupported(_))
    ));
}
