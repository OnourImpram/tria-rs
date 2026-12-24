//! Deterministic, small cross-feature corruption/limit soak. No large allocations.
use serde_json::{Value, json};
use tria_assets::{Asset, AssetError, Limits, load_gltf_with};
use tria_math::Mat4;

const RIBBON: &[u8] = include_bytes!("../fixtures/ribbon.glb");
#[cfg(feature = "draco")]
const MIXED: &[u8] = include_bytes!("../fixtures/draco_mixed_uv_color.glb");

fn limits() -> Limits {
    Limits {
        max_file_bytes: 8192,
        max_buffer_bytes: 16384,
        max_vertices: 128,
        max_indices: 256,
        max_samples: 256,
        max_entries: 4096,
        max_image_dimension: 16,
        max_image_pixels: 256,
        ..Default::default()
    }
}

fn unpack(source: &[u8]) -> (Value, Vec<u8>) {
    let len = u32::from_le_bytes(source[12..16].try_into().unwrap()) as usize;
    let doc: Value = serde_json::from_slice(&source[20..20 + len]).unwrap();
    let n = doc["buffers"][0]["byteLength"].as_u64().unwrap() as usize;
    (doc, source[28 + len..28 + len + n].to_vec())
}

fn pack(mut doc: Value, mut data: Vec<u8>) -> Vec<u8> {
    doc["buffers"][0]["byteLength"] = json!(data.len());
    let mut text = serde_json::to_vec(&doc).unwrap();
    text.resize(text.len().next_multiple_of(4), b' ');
    data.resize(data.len().next_multiple_of(4), 0);
    let mut out = b"glTF".to_vec();
    for value in [
        2_u32,
        (28 + text.len() + data.len()) as u32,
        text.len() as u32,
    ] {
        out.extend(value.to_le_bytes());
    }
    out.extend(b"JSON");
    out.extend(text);
    out.extend((data.len() as u32).to_le_bytes());
    out.extend(b"BIN\0");
    out.extend(data);
    out
}

fn longer_ribbon() -> Vec<u8> {
    let (mut doc, mut data) = unpack(RIBBON);
    let at = doc["skins"][0]["inverseBindMatrices"].as_u64().unwrap() as usize;
    let view = doc["accessors"][at]["bufferView"].as_u64().unwrap() as usize;
    let offset = doc["bufferViews"][view]["byteOffset"].as_u64().unwrap() as usize;
    let length = doc["bufferViews"][view]["byteLength"].as_u64().unwrap() as usize;
    let mut bind = data[offset..offset + length].to_vec();
    bind.extend(Mat4::IDENTITY.elements.iter().flat_map(|f| f.to_le_bytes()));
    doc["accessors"][at]["count"] = json!(3);
    doc["bufferViews"][view]["byteOffset"] = json!(data.len());
    doc["bufferViews"][view]["byteLength"] = json!(bind.len());
    data.extend(bind);
    pack(doc, data)
}

fn load(bytes: &[u8], budget: Limits) -> Result<Asset, AssetError> {
    load_gltf_with(bytes, budget, |_| None)
}

// Exact component/byte signature, not an approximate visual hash.
fn signature(bytes: &[u8]) -> Result<Vec<u32>, AssetError> {
    let a = load(bytes, limits())?;
    let mut signature = vec![
        a.meshes.len() as u32,
        a.materials.len() as u32,
        a.textures.len() as u32,
        a.skins.len() as u32,
        a.animations.len() as u32,
    ];
    for mesh in &a.meshes {
        let mut weights = mesh.weights.iter().map(|x| x.to_bits()).collect::<Vec<_>>();
        signature.append(&mut weights);
        for p in &mesh.primitives {
            let v = p.mesh.vertices();
            assert!(v.len() <= limits().max_vertices);
            assert!(p.mesh.indices().iter().all(|i| (*i as usize) < v.len()));
            signature.push(v.len() as u32);
            signature.extend(p.mesh.indices());
            for vertex in v {
                for value in vertex
                    .position
                    .to_array()
                    .into_iter()
                    .chain(vertex.normal.to_array())
                    .chain(vertex.uv)
                {
                    assert!(value.is_finite());
                    signature.push(value.to_bits());
                }
            }
            if let Some(joints) = p.mesh.joints() {
                signature.extend(joints.iter().flatten().map(|&x| u32::from(x)));
            }
            if let Some(weights) = p.mesh.weights() {
                signature.extend(weights.iter().flatten().map(|x| x.to_bits()));
            }
            if let Some(colors) = p.mesh.colors() {
                signature.extend(colors.iter().flatten().map(|x| x.to_bits()));
            }
            for (index, values) in &p.uv_sets {
                assert_eq!(values.len(), v.len());
                signature.push(*index as u32);
                signature.extend(values.iter().flatten().map(|x| x.to_bits()));
            }
            for morph in p.mesh.morph_targets() {
                signature.extend(morph.position_deltas.iter().flatten().map(|x| x.to_bits()));
                signature.extend(morph.normal_deltas.iter().flatten().map(|x| x.to_bits()));
            }
        }
    }
    for material in &a.materials {
        signature.extend(
            material
                .base_color
                .into_iter()
                .chain(material.emissive)
                .chain([
                    material.metallic,
                    material.roughness,
                    material.normal_scale,
                    material.occlusion_strength,
                ])
                .map(f32::to_bits),
        );
        for uv in [
            material.uv.base_color,
            material.uv.normal,
            material.uv.metallic_roughness,
            material.uv.occlusion,
            material.uv.emissive,
        ] {
            signature.push(uv.set as u32);
            signature.extend(
                uv.offset
                    .into_iter()
                    .chain(uv.scale)
                    .chain([uv.rotation])
                    .map(f32::to_bits),
            );
        }
    }
    for s in &a.skins {
        assert_eq!(s.joints.len(), s.inverse_bind_matrices.len());
        for (j, m) in s.joints.iter().zip(&s.inverse_bind_matrices) {
            signature.push(*j as u32);
            signature.extend(m.elements.iter().map(|x| x.to_bits()));
        }
    }
    for i in 0..a.textures.len() {
        let d = a.decode_texture_with_limits(i, limits())?;
        assert!(
            d.width <= limits().max_image_dimension && d.height <= limits().max_image_dimension
        );
        assert_eq!(d.pixels.len(), d.width as usize * d.height as usize * 4);
        signature.extend([d.width, d.height]);
        signature.extend(d.pixels.into_iter().map(u32::from));
    }
    let instance = a.instantiate()?;
    for anim in &a.animations {
        signature.push(anim.duration.to_bits());
        for ch in anim.morph_channels() {
            signature.extend([ch.node as u32, ch.target_count as u32]);
            signature.extend(ch.times.iter().chain(ch.values).map(|x| x.to_bits()));
        }
        if let Some(clip) = anim.clip(&instance)? {
            for track in clip.tracks() {
                signature.extend(track.times().iter().map(|x| x.to_bits()));
                signature.extend(track.values().iter().flatten().map(|x| x.to_bits()));
            }
        }
    }
    Ok(signature)
}

#[test]
fn glb_progressive_truncation_and_deterministic_single_bit_soak() {
    let longer = longer_ribbon();
    let sources: Vec<(&str, &[u8])> = {
        #[cfg(feature = "draco")]
        {
            vec![
                ("ribbon", RIBBON),
                ("longer-ribbon", longer.as_slice()),
                ("draco-core", MIXED),
            ]
        }
        #[cfg(not(feature = "draco"))]
        {
            vec![("ribbon", RIBBON), ("longer-ribbon", longer.as_slice())]
        }
    };
    for (name, source) in sources {
        let stable = signature(source).unwrap();
        let mut truncations = 0;
        for n in (0..source.len())
            .step_by(11)
            .chain(std::iter::once(source.len() - 1))
        {
            assert!(signature(&source[..n]).is_err(), "{name} prefix {n}");
            truncations += 1;
        }
        // Fixed xorshift seed: exercise JSON/header/BIN, including the real
        // compressed Draco payload. Parser and draco-core limits are tight.
        let (mut accepted, mut rejected) = (0, 0);
        let mut random = 0x27e4_5af1_u32;
        for trial in 0..96 {
            random ^= random << 13;
            random ^= random >> 17;
            random ^= random << 5;
            let index = random as usize % source.len();
            let mut changed = source.to_vec();
            changed[index] ^= 1u8 << (trial % 8);
            match signature(&changed) {
                Ok(_) => accepted += 1,
                Err(_) => rejected += 1,
            }
            // Failed or accepted mutations may not change the trusted input.
            assert_eq!(signature(source).unwrap(), stable);
        }
        eprintln!(
            "R13 {name}: {truncations} prefixes rejected; bit mutations {accepted} accepted-with-invariants / {rejected} rejected"
        );
        assert_eq!(accepted + rejected, 96);
        assert!(rejected > 0);
    }
}

#[test]
fn structured_gltf_and_glb_count_span_and_budget_failures_keep_native_signature() {
    let source = longer_ribbon();
    let stable = signature(&source).unwrap();
    let (doc, bin) = unpack(&source);
    for (path, value) in [
        ("/accessors/6/count", json!(1)),
        ("/accessors/6/count", json!(257)),
        ("/accessors/6/type", json!("VEC4")),
        ("/bufferViews/6/byteLength", json!(129)),
        ("/bufferViews/6/byteOffset", json!(999999)),
        ("/skins/0/joints", json!([2, 2])),
    ] {
        let mut changed = doc.clone();
        *changed.pointer_mut(path).unwrap() = value;
        // Exercise both standalone GLB and explicit external glTF resolution.
        assert!(
            signature(&pack(changed.clone(), bin.clone())).is_err(),
            "{path}"
        );
        changed["buffers"][0]["uri"] = json!("synthetic.bin");
        assert!(
            load_gltf_with(changed.to_string().as_bytes(), limits(), |uri| (uri
                == "synthetic.bin")
                .then_some(bin.as_slice()))
            .is_err(),
            "{path}"
        );
        assert_eq!(signature(&source).unwrap(), stable);
    }
    for budget in [
        Limits {
            max_file_bytes: source.len() - 1,
            ..limits()
        },
        Limits {
            max_buffer_bytes: 1,
            ..limits()
        },
        Limits {
            max_vertices: 5,
            ..limits()
        },
        Limits {
            max_indices: 11,
            ..limits()
        },
        Limits {
            max_samples: 16,
            ..limits()
        },
        Limits {
            max_entries: 1,
            ..limits()
        },
    ] {
        assert!(matches!(load(&source, budget), Err(AssetError::Limit(_))));
        assert_eq!(signature(&source).unwrap(), stable);
    }
    assert_eq!(signature(RIBBON).unwrap(), stable);
    let original = load(RIBBON, limits()).unwrap();
    let extended = load(&source, limits()).unwrap();
    for time in [0., 0.5, 1.] {
        let pose = |asset: &Asset| {
            let mut instance = asset.instantiate().unwrap();
            let anim = &asset.animations[0];
            anim.clip(&instance)
                .unwrap()
                .unwrap()
                .apply(&mut instance.scene, time, tria_animation::Playback::Once)
                .unwrap();
            let skin = asset.skins[0].bind(&instance).unwrap();
            let p = &asset.meshes[0].primitives[0];
            let mesh = p.morphed(&anim.weights(1, time).unwrap().unwrap()).unwrap();
            skin.deform(
                &instance.scene,
                instance.nodes[1].unwrap(),
                &mesh,
                p.influences.as_ref().unwrap(),
            )
            .unwrap()
            .vertices()
            .to_vec()
        };
        assert_eq!(pose(&original), pose(&extended));
    }
}

#[cfg(feature = "ktx2")]
mod ktx_soak {
    use super::*;
    use ktx::{Texture2, TextureCreateInfo, TextureCreateStorage, VkFormat};
    use tria_assets::{Ktx2CompressedTarget, decode_ktx2, decode_ktx2_compressed};

    fn ktx_fixture(kind: &str) -> Vec<u8> {
        let mut t = Texture2::create(
            &TextureCreateInfo {
                vk_format: VkFormat::R8G8B8A8_UNORM,
                base_width: 8,
                base_height: 8,
                base_depth: 1,
                num_dimensions: 2,
                num_levels: 1,
                num_layers: 1,
                num_faces: 1,
                ..Default::default()
            },
            TextureCreateStorage::AllocStorage,
        )
        .unwrap();
        t.set_image_from_memory(0, 0, 0, &[15, 40, 80, 255].repeat(64))
            .unwrap();
        match kind {
            "raw" => (),
            "zlib" => t.deflate_zlib(9).unwrap(),
            "zstd" => t.deflate_zstd(3).unwrap(),
            "basis" => t.compress_basis(128).unwrap(),
            "uastc-zstd" => {
                use ktx::encode_params::*;
                t.compress_basis_ex(&BasisParams {
                    struct_size: KTX_BASIS_PARAMS_SIZE,
                    codec: KTX_BASIS_CODEC_UASTC_LDR_4X4,
                    thread_count: 1,
                    uastc_flags: KTX_PACK_UASTC_LEVEL_FASTEST,
                    ..Default::default()
                })
                .unwrap();
                t.deflate_zstd(3).unwrap();
            }
            _ => unreachable!(),
        }
        t.write_to_memory().unwrap()
    }

    fn normalized(bytes: &[u8]) -> Result<Vec<u8>, AssetError> {
        let image = decode_ktx2(bytes, limits())?;
        assert!(
            image.width <= limits().max_image_dimension
                && image.height <= limits().max_image_dimension
        );
        assert_eq!(
            image.pixels.len(),
            image.width as usize * image.height as usize * 4
        );
        let mut signature = image.width.to_le_bytes().to_vec();
        signature.extend(image.height.to_le_bytes());
        signature.extend(image.pixels);
        Ok(signature)
    }

    #[test]
    fn ktx_structural_and_payload_soak_preserves_valid_control() {
        for name in ["raw", "zlib", "zstd", "basis", "uastc-zstd"] {
            let basis = matches!(name, "basis" | "uastc-zstd");
            let source = ktx_fixture(name);
            let stable = normalized(&source).unwrap();
            let gpu = basis.then(|| {
                decode_ktx2_compressed(&source, Ktx2CompressedTarget::Bc7Rgba, limits()).unwrap()
            });
            let mut prefixes = 0;
            for n in (0..source.len())
                .step_by(7)
                .chain(std::iter::once(source.len() - 1))
            {
                assert!(normalized(&source[..n]).is_err(), "{name} prefix {n}");
                prefixes += 1;
            }
            let mut accepted = 0;
            let mut rejected = 0;
            // Structural fields only for Basis or Zstandard (avoid fuzzing
            // entropy codebooks or Zstd windows without a process cap).
            // Raw and ZLIB also use bounded payload mutations.
            let extent = if basis || name == "zstd" {
                104
            } else {
                source.len()
            };
            for i in (0..extent).step_by(3) {
                let mut changed = source.clone();
                changed[i] ^= 1 << (i % 8);
                match normalized(&changed) {
                    Ok(_) => accepted += 1,
                    Err(_) => rejected += 1,
                }
                assert_eq!(normalized(&source).unwrap(), stable);
            }
            for budget in [
                Limits {
                    max_image_dimension: 7,
                    ..limits()
                },
                Limits {
                    max_image_pixels: 63,
                    ..limits()
                },
                Limits {
                    max_buffer_bytes: source.len() - 1,
                    ..limits()
                },
            ] {
                assert!(matches!(
                    decode_ktx2(&source, budget),
                    Err(AssetError::Limit(_))
                ));
            }
            if let Some(gpu) = gpu {
                assert_eq!(
                    decode_ktx2_compressed(&source, Ktx2CompressedTarget::Bc7Rgba, limits())
                        .unwrap(),
                    gpu
                );
            }
            eprintln!(
                "R13 KTX {name}: {prefixes} prefixes rejected; bit mutations {accepted} accepted-with-invariants / {rejected} rejected"
            );
            assert!(rejected > 0);
        }
    }
}
