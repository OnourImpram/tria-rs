//! Synthetic KTX2 allocation-limit probe; never allocates the oversized claim in generation.
use ktx::{Texture2, TextureCreateInfo, TextureCreateStorage, VkFormat};
use tria_assets::{Ktx2CompressedTarget, Limits, decode_ktx2, decode_ktx2_compressed};
fn fixture(directory: &std::path::Path, name: &str, side: u32, scheme: &str) {
    let info = TextureCreateInfo {
        vk_format: VkFormat::R8G8B8A8_UNORM,
        base_width: side,
        base_height: side,
        base_depth: 1,
        num_dimensions: 2,
        num_levels: 1,
        num_layers: 1,
        num_faces: 1,
        ..Default::default()
    };
    let mut tex = Texture2::create(&info, TextureCreateStorage::AllocStorage).unwrap();
    let pixels = [15, 40, 80, 255].repeat((side * side) as usize);
    tex.set_image_from_memory(0, 0, 0, &pixels).unwrap();
    match scheme {
        "zlib" => tex.deflate_zlib(9).unwrap(),
        "zstd" => tex.deflate_zstd(3).unwrap(),
        "basis" => tex.compress_basis(128).unwrap(),
        "uastc" | "uastc-zstd" => {
            use ktx::encode_params::*;
            tex.compress_basis_ex(&BasisParams {
                struct_size: KTX_BASIS_PARAMS_SIZE,
                codec: KTX_BASIS_CODEC_UASTC_LDR_4X4,
                thread_count: 1,
                uastc_flags: KTX_PACK_UASTC_LEVEL_FASTEST,
                ..Default::default()
            })
            .unwrap();
            if scheme == "uastc-zstd" {
                tex.deflate_zstd(3).unwrap();
            }
        }
        _ => (),
    }
    let b = tex.write_to_memory().unwrap();
    println!(
        "GENERATED {name} bytes={} dimensions={side}x{side} scheme={scheme}",
        b.len()
    );
    std::fs::write(directory.join(name), b).unwrap();
}
fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args[0] == "generate" {
        let directory = std::path::Path::new(&args[1]);
        std::fs::create_dir_all(directory).unwrap();
        fixture(directory, "tiny-none.ktx2", 2, "none");
        fixture(directory, "tiny-zlib.ktx2", 2, "zlib");
        fixture(directory, "tiny-zstd.ktx2", 2, "zstd");
        fixture(directory, "large-zlib.ktx2", 1024, "zlib");
        fixture(directory, "basis.ktx2", 8, "basis");
        fixture(directory, "uastc.ktx2", 8, "uastc");
        fixture(directory, "uastc-zstd.ktx2", 8, "uastc-zstd");
        return;
    }
    let bytes = std::fs::read(&args[0]).unwrap();
    let cap = args.get(2).and_then(|v| v.parse::<u32>().ok()).unwrap_or(2);
    let limits = Limits {
        max_image_dimension: cap,
        max_image_pixels: (cap * cap) as usize,
        max_buffer_bytes: 1024 * 1024,
        ..Limits::default()
    };
    if args[1] == "gpu" {
        let res = decode_ktx2_compressed(&bytes, Ktx2CompressedTarget::Bc7Rgba, limits);
        println!(
            "RESULT {:?}",
            res.map(|r| (r.width, r.height, r.mips.len()))
        );
    } else {
        let res = decode_ktx2(&bytes, limits);
        println!("RESULT {:?}", res.map(|r| (r.width, r.height, r.pixels)));
    }
    if let Ok(s) = std::fs::read_to_string("/proc/self/status") {
        for l in s
            .lines()
            .filter(|l| l.starts_with("VmPeak:") || l.starts_with("VmHWM:"))
        {
            println!("{l}");
        }
    }
}
