//! Frozen desired R99 native API test. Not compiled on the old product.
use super::r99_textured_gltf_trio_tests as f99;
use super::*;

#[test]
fn r99_native_textured_trio_desired_complete_scope() {
    let f = f99::fixtures();
    let out = f99::output();
    let mut embedded = Exhibit::load(f.embedded.as_bytes()).unwrap();
    let reference = f99::shot(&mut embedded, &out, "desired-reference", true);
    let mut trio = Exhibit::load_gltf_trio(
        f.trio.as_bytes(),
        f99::BIN_NAME,
        &f.bin,
        f99::PNG_NAME,
        &f.png,
    )
    .unwrap();
    let loaded = f99::shot(&mut trio, &out, "desired-trio", true);
    f99::twins(&reference, &loaded);
    let mut retained = f99::anchor(&f);
    let before = f99::shot(&mut retained, &out, "desired-before", false);
    let mut rows = Vec::new();
    let mut deny = |name: &str, doc: &str, bn: &str, bin: &[u8], pn: &str, png: &[u8]| {
        let message = Exhibit::load_gltf_trio(doc.as_bytes(), bn, bin, pn, png)
            .err()
            .unwrap_or_else(|| panic!("accepted {name}"))
            .to_string();
        assert!(
            !message.is_empty() && message.len() < 4096,
            "{name}: {message}"
        );
        println!("R99_TRIO_NATIVE_DENIAL {name}");
        rows.push(format!(
            r#"{{"name":"{}","message":"{}"}}"#,
            name,
            escape_json(&message)
        ));
    };
    let b = f99::BIN_NAME;
    let p = f99::PNG_NAME;
    let d = f.trio.as_str();
    deny("missing-png", d, b, &f.bin, "", &[]);
    deny("wrong-png", d, b, &f.bin, "wrong.png", &f.png);
    deny("case-png", d, b, &f.bin, "r99texture.png", &f.png);
    deny("wrong-bin", d, "wrong.bin", &f.bin, p, &f.png);
    deny("case-bin", d, "r99geometry.bin", &f.bin, p, &f.png);
    deny("short-bin", d, b, &f.bin[..407], p, &f.png);
    deny("bad-png-magic", d, b, &f.bin, p, b"not a PNG");
    deny("magic-valid-truncated", d, b, &f.bin, p, &f.png[..16]);
    let unused = d.replace(r#","baseColorTexture":{"index":0}"#, "");
    assert_ne!(unused, d);
    deny(
        "unused-magic-valid-truncated",
        &unused,
        b,
        &f.bin,
        p,
        &f.png[..16],
    );
    for (label, name) in [
        ("relative-path", "textures/R99Texture.png"),
        ("percent-path", "textures%2FR99Texture.png"),
        ("url", "https://example.invalid/R99Texture.png"),
    ] {
        let altered = d.replace(p, name);
        assert_ne!(altered, d);
        deny(label, &altered, b, &f.bin, name, &f.png);
    }
    let mime = d.replace(r#""mimeType":"image/png""#, r#""mimeType":"image/jpeg""#);
    assert_ne!(mime, d);
    deny("mime-conflict", &mime, b, &f.bin, p, &f.png);
    let duplicated_image=d.replace(r#""images":[{"uri":"R99Texture.png","mimeType":"image/png"}]"#,r#""images":[{"uri":"R99Texture.png","mimeType":"image/png"},{"uri":"R99Texture.png","mimeType":"image/png"}]"#);
    assert_ne!(duplicated_image, d);
    deny(
        "duplicate-image-declaration",
        &duplicated_image,
        b,
        &f.bin,
        p,
        &f.png,
    );
    let duplicated_buffer=d.replace(r#""buffers":[{"byteLength":408,"uri":"R99Geometry.bin"}]"#,r#""buffers":[{"byteLength":408,"uri":"R99Geometry.bin"},{"byteLength":408,"uri":"R99Geometry.bin"}]"#);
    assert_ne!(duplicated_buffer, d);
    deny(
        "duplicate-buffer-declaration",
        &duplicated_buffer,
        b,
        &f.bin,
        p,
        &f.png,
    );
    let extra = duplicated_image.replacen(
        r#"{"uri":"R99Texture.png","mimeType":"image/png"}"#,
        r#"{"uri":"R99Other.png","mimeType":"image/png"}"#,
        1,
    );
    assert_ne!(extra, d);
    deny("extra-external-image", &extra, b, &f.bin, p, &f.png);
    let alias = d.replace(r#""uri":"R99Texture.png""#, r#""uri":"R99Geometry.bin""#);
    assert_ne!(alias, d);
    deny("cross-role-alias", &alias, b, &f.bin, p, &f.png);
    deny("role-swapped", d, p, &f.png, b, &f.bin);
    let alternate = d.replace(
        r#""textures":[{"sampler":0,"source":0}]"#,
        r#""textures":[{"sampler":0,"source":0,"extensions":{"EXT_texture_webp":{"source":0}}}]"#,
    );
    assert_ne!(alternate, d);
    deny("alternate-image-source", &alternate, b, &f.bin, p, &f.png);
    deny("malformed-json", "{", b, &f.bin, p, &f.png);
    let large = vec![0_u8; 64 * 1024 * 1024];
    deny("combined-cap", d, b, &large, p, &f.png);
    drop(large);
    assert_eq!(rows.len(), 21);
    let after = f99::shot(&mut retained, &out, "desired-after", false);
    assert_eq!(before, after);
    assert!(!retained.can_undo() && retained.can_redo() && retained.selected_raw_id() == before.id);
    f99::save(
        &out,
        "desired-denials.json",
        format!("[{}]\n", rows.join(",")).as_bytes(),
    );
    println!("R99_TRIO_NATIVE_DESIRED positive=1 embedded=1 denied=21 retained_anchor=1");
}
