# Tria.rs: Başlangıç

Tria.rs, güvenli Rust ile yazılmış bir 3B motordur. Yerel programlarda, tarayıcıda ve ekran kartı olmayan sunucularda çalışır. [Canlı demo](https://onourimpram.github.io/tria-rs/) · [English README](README.md)

Düğümler, ağlar, malzemeler ve ışıklarla bir `Stage` kurar, ondan bir `Frame` alırsınız. `Frame` değişmeyen bir anlık görüntüdür. CPU ve GPU görüntüleyicileri aynı `Frame`'i okur. Projenin kendi paketlerinde `unsafe` kod yasaktır.

![Tria Studio, sürüm 1.0.0](docs/evidence/images/studio.png)

## Tarayıcıda deneyin

1. [Canlı demoyu](https://onourimpram.github.io/tria-rs/) açın. İsterseniz `python3 scripts/studio.py` ile tek dosyalık `dist/Tria-Studio.html` sayfasını kendiniz üretin. Bu sayfa ağ bağlantısı istemez.
2. Demo önce WebGPU'yu, sonra WebGL2'yi, en son CPU'yu dener. Adresin sonuna `#webgl2` ya da `#cpu` ekleyerek yolu siz seçebilirsiniz.
3. `1` ile `9` ve `0` tuşları on sahne arasında geçiş yapar.

| Kontrol | İşlev |
|---|---|
| Sürükleme veya yön tuşları | Kamerayı döndürür |
| Fare tekerleği, iki parmak veya `+` / `-` | Yaklaştırır, uzaklaştırır |
| Tıklama | Nesne seçer |
| `G` / `E` / `S` ve `X` | Taşır, döndürür, ölçekler. `X` dünya ve yerel eksen arasında geçer |
| `Ctrl+Z` / `Ctrl+Y` / `Delete` | Geri alır, yineler, siler |
| Boşluk | Oynatır veya duraklatır |
| `R` | Kamerayı ve zamanı sıfırlar |
| Dosya bırakma | `.glb`, `.gltf`, `.obj`, Gaussian splat `.ply`, `.hdr`, `.exr`, `.ttf` ve `.otf` dosyalarını açar |

## Ekran kartı olmadan komut satırında

Beyan edilen en düşük Rust sürümü 1.88’dir. Denetlenen araç zincirleri ve kapsam için [bağımlılık doğrulamasına](docs/DEPENDENCY_REPRODUCIBILITY.md) bakın.

```sh
cargo run -p tria -- new > sahne.json
cargo run -p tria -- check sahne.json
cargo run -p tria -- render sahne.json sahne.png --size 1280x720
```

`check`, kameranın ne gördüğünü ve olası hataları yazar. `tria mcp` aynı araçları yapay zeka ajanlarına sunar. Ajanlar için rehber [AGENTS.md](AGENTS.md) dosyasındadır.

## Yerel pencere ve küçük oyun

```sh
cargo run --manifest-path crates/tria-wgpu/Cargo.toml --features window --example viewer
cargo run --release --manifest-path apps/showcase-game/Cargo.toml -- --out marble.ppm
```

## Doğrulama

```sh
python3 scripts/check.py --group core
python3 scripts/check.py --group all --adapter   # GPU veya yazılımsal bir sürücü ister
```

Bugün neyin çalıştığı, neyin nerede test edildiği ve three.js'te olup burada olmayanlar [README.md](README.md) içindedir. Özellik tablosu [docs/THREEJS_REFERENCE.md](docs/THREEJS_REFERENCE.md) dosyasındadır.
