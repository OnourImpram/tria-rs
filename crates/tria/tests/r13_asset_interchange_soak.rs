//! Cross-feature Draco/core/Basis -> PNG GLB exact roundtrip and failure isolation.
#![cfg(feature = "assets")]

use tria::{
    ImportError, Imported,
    assets::{AssetError, Limits, decode_image, load_glb},
    export::GlbExport,
};

const SOURCE: &[u8] = include_bytes!("../../tria-assets/fixtures/r13_basis_mixed.glb");

#[test]
fn draco_core_basis_or_png_fallback_and_tight_limits_preserve_exact_return() {
    let limits = Limits {
        max_file_bytes: 8192,
        max_buffer_bytes: 16384,
        max_vertices: 128,
        max_indices: 256,
        max_entries: 4096,
        max_samples: 256,
        max_image_dimension: 8,
        max_image_pixels: 64,
        ..Limits::default()
    };
    let magic = SOURCE
        .windows(12)
        .position(|b| b == b"\xabKTX 20\xbb\r\n\x1a\n")
        .unwrap();
    let has_basis = decode_image(&SOURCE[magic..], limits).is_ok();
    let source = load_glb(SOURCE).unwrap();
    assert_eq!(source.textures[0].image, usize::from(has_basis));
    let a = source.decode_texture_with_limits(0, limits).unwrap();
    assert_eq!(
        (a.width, a.height, a.pixels.as_slice()),
        (8, 8, [14, 39, 80, 255].repeat(64).as_slice())
    );

    let object = Imported::glb_with_limits(SOURCE, limits, 256).unwrap();
    let original = GlbExport::new(&object.stage).to_bytes().unwrap();
    let back = load_glb(&original).unwrap();
    let p = &source.meshes[0].primitives[0];
    let q = &back.meshes[0].primitives[0];
    assert_eq!(p.mesh.indices(), q.mesh.indices());
    assert_eq!(p.mesh.vertices(), q.mesh.vertices());
    assert_eq!(p.mesh.colors(), q.mesh.colors());
    assert_eq!(
        source.materials[p.material.unwrap()].uv.base_color,
        back.materials[q.material.unwrap()].uv.base_color
    );
    let image = back.decode_texture(0).unwrap();
    assert_eq!(
        (image.width, image.height, image.pixels),
        (a.width, a.height, a.pixels)
    );

    for (budget, stage_bytes) in [
        (
            Limits {
                max_image_dimension: 7,
                ..limits
            },
            256,
        ),
        (
            Limits {
                max_image_pixels: 63,
                ..limits
            },
            256,
        ),
        (limits, 255),
    ] {
        assert!(matches!(
            Imported::glb_with_limits(SOURCE, budget, stage_bytes),
            Err(ImportError::Asset(AssetError::Limit(_)))
        ));
        assert_eq!(GlbExport::new(&object.stage).to_bytes().unwrap(), original);
    }
    let mut corrupt = SOURCE.to_vec();
    corrupt[magic + 96..magic + 104].copy_from_slice(&4096u64.to_le_bytes());
    let result = Imported::glb_with_limits(&corrupt, limits, 256);
    if has_basis {
        assert!(matches!(
            result,
            Err(ImportError::Asset(AssetError::Invalid(
                "KTX2 BasisLZ uncompressed byte length"
            )))
        ));
    } else {
        // With no KTX decoder, the unused malformed extension image must
        // not intercept the valid core PNG fallback.
        let fallback = result.unwrap();
        assert_eq!(
            GlbExport::new(&fallback.stage).to_bytes().unwrap(),
            original
        );
    }
    assert_eq!(GlbExport::new(&object.stage).to_bytes().unwrap(), original);
    let reopened = Imported::glb_with_limits(SOURCE, limits, 256).unwrap();
    assert_eq!(
        GlbExport::new(&reopened.stage).to_bytes().unwrap(),
        original
    );
    eprintln!(
        "R13 facade path={} source={} returned={} exact repeated GLB",
        if has_basis { "BasisLZ" } else { "PNG fallback" },
        SOURCE.len(),
        original.len()
    );
}
