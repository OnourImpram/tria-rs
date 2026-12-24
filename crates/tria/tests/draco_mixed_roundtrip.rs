//! Real Draco+core streams survive the facade and decompressed GLB authoring.
#![cfg(feature = "assets")]

use tria::{Imported, assets::load_glb, export::GlbExport};

#[test]
fn mixed_draco_texture_transform_and_color_survive_glb_roundtrip() {
    let bytes = include_bytes!("../../tria-assets/fixtures/draco_mixed_uv_color.glb");
    let source = load_glb(bytes).unwrap();
    let stage = Imported::glb(bytes).unwrap().stage;
    let result = GlbExport::new(&stage).to_bytes().unwrap();
    let back = load_glb(&result).unwrap();
    let a = &source.meshes[0].primitives[0];
    let b = &back.meshes[0].primitives[0];
    assert_eq!(a.mesh.indices(), b.mesh.indices());
    assert_eq!(a.mesh.vertices(), b.mesh.vertices());
    assert_eq!(a.mesh.colors(), b.mesh.colors());
    assert_eq!(b.mesh.colors().unwrap(), &[[1., 0.125, 0.25, 1.]; 3]);
    let m0 = &source.materials[a.material.unwrap()];
    let m1 = &back.materials[b.material.unwrap()];
    assert_eq!(m0.uv.base_color, m1.uv.base_color);
    assert_eq!(m1.uv.base_color.offset, [0.125, 0.0]);
    let image0 = source
        .decode_texture(m0.base_color_texture.unwrap())
        .unwrap();
    let image1 = back.decode_texture(m1.base_color_texture.unwrap()).unwrap();
    assert_eq!(
        (image0.width, image0.height, image0.pixels),
        (image1.width, image1.height, image1.pixels)
    );
}
