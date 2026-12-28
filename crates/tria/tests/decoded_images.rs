//! Images that were decoded before the import give the same stage as those decoded in it.
#![cfg(feature = "assets")]
use tria::assets::{Image, Limits, RgbaImage, decode_image, load_gltf_with_sampler_filters};
use tria::{ImportError, Imported};

const GALLERY: &[u8] = include_bytes!("../../tria-assets/fixtures/gallery.glb");

fn textures(imported: &Imported) -> Vec<(u32, u32, Vec<u8>)> {
    let materials = imported.stage.scene.world_nodes().unwrap();
    let mut found = Vec::new();
    for node in materials {
        for part in imported.stage.node_bindings(node.id) {
            let material = imported.stage.materials.get(part.material).unwrap();
            let slots = [
                &material.texture,
                &material.normal_texture,
                &material.metallic_roughness_texture,
                &material.emissive_texture,
            ];
            for texture in slots.into_iter().flatten() {
                found.push((texture.width(), texture.height(), texture.rgba().to_vec()));
            }
        }
    }
    found
}

#[test]
fn images_decoded_before_the_import_are_used_as_they_are() {
    let parsed = load_gltf_with_sampler_filters(GALLERY, Limits::default(), |_| None).unwrap();
    let plain = textures(&Imported::from_parsed_gltf(&parsed).unwrap());
    assert!(!plain.is_empty());
    let decode = |change: fn(&mut RgbaImage)| {
        let images = parsed.asset().images.iter().enumerate();
        let images = images.filter_map(|(index, image)| {
            let Image::Encoded(bytes) = image else {
                return None;
            };
            let mut image = decode_image(bytes, Limits::default()).ok()?;
            change(&mut image);
            Some((index, image))
        });
        Imported::from_parsed_gltf_with_images(&parsed, images)
    };
    assert_eq!(textures(&decode(|_| {}).unwrap()), plain);
    // They come from the caller, and not from the file once more.
    let white = textures(&decode(|image| image.pixels.fill(255)).unwrap());
    assert!(
        white
            .iter()
            .all(|(_, _, rgba)| rgba.iter().all(|v| *v == 255))
    );
    assert_ne!(white, plain);
    // Not as many bytes as the size asks for.
    assert!(decode(|image| image.pixels.truncate(3)).is_err());
    let huge = decode(|image| (image.width, image.height) = (1 << 20, 1));
    assert!(matches!(huge, Err(ImportError::Asset(_))));
}

#[test]
fn an_image_that_the_file_does_not_have_is_an_error() {
    let parsed = load_gltf_with_sampler_filters(GALLERY, Limits::default(), |_| None).unwrap();
    let image = RgbaImage {
        width: 1,
        height: 1,
        pixels: vec![0; 4],
    };
    let index = parsed.asset().images.len();
    assert!(Imported::from_parsed_gltf_with_images(&parsed, [(index, image)]).is_err());
}
