//! Compile-red against legacy; desired opt-in must retain existing texture APIs.
#[path = "r62_nearest_mip_support/mod.rs"]
mod support;
use tria_render::{ColorSpace, CompressedFormat, CompressedMip, Texture, TextureFilter};

fn policy(texture: Texture, value: bool) -> Texture {
    texture.with_cpu_nearest_mip_sampling(value)
}

fn enabled(texture: &Texture) -> bool {
    texture.cpu_nearest_mip_sampling()
}

#[test]
fn r62_desired_cpu_nearest_mip_policy() {
    let base = Texture::new(
        8,
        1,
        [0, 255, 0, 0, 255, 255, 0, 255]
            .into_iter()
            .flat_map(|v| [v, v, v, 255])
            .collect(),
    )
    .unwrap()
    .with_color_space(ColorSpace::Linear)
    .with_filter(TextureFilter::Nearest);
    assert!(!enabled(&base));
    assert!(!enabled(&base.clone().with_mipmaps()));
    let requested = policy(base.clone(), true);
    assert!(enabled(&requested));
    assert_eq!(requested.mip_levels(), 4);
    assert!(!requested.cpu_mip_sampling());
    let disabled = policy(requested.clone(), false);
    assert!(!enabled(&disabled));
    assert_eq!(disabled.mip_levels(), 4);
    let linear = policy(base.clone().with_filter(TextureFilter::Linear), true);
    assert!(!enabled(&linear));
    let one = policy(
        Texture::new(1, 1, vec![1, 2, 3, 128])
            .unwrap()
            .with_filter(TextureFilter::Nearest),
        true,
    );
    assert!(!enabled(&one));
    assert_eq!(one.mip_levels(), 1);
    let compressed = policy(
        Texture::from_compressed(
            4,
            4,
            CompressedFormat::Bc7RgbaUnorm,
            vec![CompressedMip {
                width: 4,
                height: 4,
                data: vec![0; 16],
            }],
        )
        .unwrap()
        .with_filter(TextureFilter::Nearest),
        true,
    );
    assert!(!enabled(&compressed));
    assert_eq!(compressed.sample([0.4, -0.2]), [1.; 4]);
    for uv in [[-0.17, 0.37], [0.23, 0.3], [1.49, -0.1]] {
        for lod in [-1., 0., 0.75, 2.75, 99., f32::NAN] {
            assert_eq!(requested.sample(uv), base.sample(uv));
            assert_eq!(requested.sample_lod(uv, lod), base.sample(uv));
            assert_eq!(disabled.sample_lod(uv, lod), base.sample(uv));
        }
    }
    println!(
        "R62_NEAREST_API default=0 stored=0 enabled=1 disabled=0 linear=0 one=0 compressed=0 direct=exact mip_count=4"
    );
    support::verify_toggle("desired", policy, true);
    support::exercise(
        "desired",
        |texture| {
            let tex = policy(texture, true);
            assert!(enabled(&tex));
            tex
        },
        true,
    );
}
