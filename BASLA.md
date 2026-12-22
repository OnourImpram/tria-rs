# Tria.rs · Başlangıç Kılavuzu

**1.0.0** · Saf Rust 3B motoru ve WebGPU / WebGL2 / CPU görüntüleyici · [Canlı Studio Demosu](https://onourimpram.github.io/tria-rs/) ([WebGL2 Tier 1](https://onourimpram.github.io/tria-rs/#webgl2) · [CPU/WASM Tier 2](https://onourimpram.github.io/tria-rs/#cpu)) · [English README](README.md)

Tria.rs, birinci taraf tüm 21 paketinde sıfır `unsafe` (`forbid(unsafe_code)`) kullanan, sahne düzenleme katmanını değişmez `Frame` anlık görüntülerinden ayıran 19 crate'lik bir 3B motordur. Aynı sahne yerel GPU'larda (Vulkan, DX12, Metal), tarayıcıda **WebGPU** (Tier 0: Hi-Z SSR, 3B hacimsel froxel sis, TAA, donanımsal BC7/ETC2/ASTC) ve **WebGL2 / GLES 3.00** (Tier 1) üzerinde, ayrıca yerleşik deterministik **CPU/WASM** referans rasterizer'ında (Tier 2) çalışır.

![Tria Studio çevrimdışı 10 sahneli Rust/WASM uygulaması](docs/evidence/images/studio.png)

## Tarayıcıda Hemen Deneyin

1. Doğrudan [https://onourimpram.github.io/tria-rs/](https://onourimpram.github.io/tria-rs/) adresinden canlı Studio demosunu açın (veya `python3 scripts/studio.py` komutuyla tek dosyalık çevrimdışı **dist/Tria-Studio.html** paketini yerel olarak üretin; `2.79 MiB`, `8.0 MiB` bütçe kapılı).
2. Dosyayı Chrome, Edge, Firefox veya Safari'de açın. Studio donanım yeteneğine göre otomatik olarak **WebGPU -> WebGL2 -> CPU/WASM** kademesinde başlar.
3. Tier 1 WebGL2 / GLES 3.00 boru hattını doğrudan sınamak için adresin sonuna `#webgl2`, saf CPU/WASM referans yolunu açmak için `#cpu` ekleyin.
4. `1` ile `0` tuşları arasında 10 yerleşik sahneyi gezin (glTF PBR Galerisi, Fiziksel PBR Matrisi, 4 Kademeli CSM Gölgeler, 64 Işıklı Clustered Forward+, GPU Skinning/Morph/IK, 6-DOF Fizik, 3B Gaussian Splatting, Canlı Shader Grafiği, Deterministik Parçacıklar ve SDF/QEM LOD Arazi).

| Kontrol | İşlev |
|---|---|
| Sürükleme veya yön tuşları | Kamerayı nesne çevresinde döndürür |
| Fare tekerleği, iki parmak veya `+` / `-` | Yaklaştırır veya uzaklaştırır |
| Tıklama | 3B sahne nesnesini ışın izleme ile seçer |
| `G` / `E` / `S` ve `X` | Seçili nesne için Taşı / Döndür / Ölçekle gizmosunu ve Dünya/Yerel eksenini açar |
| `Ctrl+Z` / `Ctrl+Y` / `Delete` | Yetkili `Stage` üzerinde geri al, yinele ve kurtarılabilir silme |
| Boşluk | Oynatır veya duraklatır |
| `R` | Kamerayı, zamanı, ışığı ve hızı sıfırlar |
| Dosya bırakma | Yerel `.glb`, `.gltf`, `.obj`, 3DGS `.ply`, `.hdr`/`.exr` IBL veya `.ttf`/`.otf` 3B metin yükler |
| Ses ve Shader Düğüm Editörü | Üst çubuktan 3B uzamsal WebAudio (`AudioWorklet`) açılır; Sahne 08'de güvenli SVG düğüm editörü canlı WGSL derler |

## Rust ile Çalışın ve Doğrulayın

Derleme için Rust 1.88+ ve Cargo gerekir. Tüm 5 çalışma alanını ve doğrulama kapılarını yerel olarak çalıştırmak için:

```sh
# Tüm çalışma alanları (format, clippy -D warnings, birim/entegrasyon ve GPU parite testleri)
python3 scripts/check.py --group all --adapter
python3 scripts/wiring_gate.py
python3 scripts/consumer.py

# Oynanabilir 3B Marble Obstacle Course dikey kesiti (10 dk / 36.000 kare 60 FPS soak + PPM çıktı)
cargo run --locked --release --manifest-path apps/showcase-game/Cargo.toml -- --soak-seconds 600 --out marble.ppm

# Yerel pencere görüntüleyici ve CPU/GPU parite yakalama
cargo run --locked --manifest-path crates/tria-wgpu/Cargo.toml --features window --example viewer
cargo run --locked --release --manifest-path apps/studio/Cargo.toml --example capture -- captures
```

Kapsam, ölçüm protokolü ve Three.js karşılaştırma verileri için [README.md](README.md), [docs/THREEJS_V1_BENCHMARK_REPORT.md](docs/THREEJS_V1_BENCHMARK_REPORT.md) ve [docs/V2_EXPANSION_PLAN.md](docs/V2_EXPANSION_PLAN.md) belgelerine bakın.
