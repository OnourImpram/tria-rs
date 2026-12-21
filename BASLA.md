# Tria.rs · Başlangıç kılavuzu

**0.3.0-alpha.1 · 15 Aralık 2026**  
Bu sürümde sahne grafiği, materyal, animasyon, model yükleme, ışıklandırma ve nesne seçimi aynı çizim akışında çalışıyor. API geliştirme aşamasında. Kapsam ve test sınırları için [doğrulama raporuna](docs/VALIDATION_REPORT.md) bakın.

![Tria Studio ekran görüntüsü](docs/evidence/images/studio.png)

## Kurulum yapmadan deneyin

1. ZIP'i bir klasöre açın. Windows'ta uzun dosya yollarını önlemek için kısa bir ana klasör seçin.
2. **dist/Tria-Studio.html** dosyasını masaüstü Chrome veya Edge ile açın. Dosyanın içinde Rust'tan derlenmiş WebAssembly, WebGPU kodu ve örnek sahneler var. Çalıştırmak için sunucu veya internet bağlantısı gerekmez.
3. **Atlas** sahnesinde bir parçaya tıklayın. Adı sağda görünür, seçili parça renk değiştirir. Boşluğa tıklayarak seçimi kaldırın.
4. **Yüzeyler** sahnesinde ışığı döndürüp pürüzlülük ve metal oranının yansımayı nasıl etkilediğini izleyin. **Hareket** sahnesi aynı geometriden 648 örnek üretir. WebGPU seçiliyken renk çizim sayacını kontrol edin. **Şerit** sahnesinde iskelet hareketi ile şekil değişimi birleşir.
5. Çizim motorunu **CPU · Wasm** olarak değiştirerek parıltı veya siyah beyaz efektini deneyin. Kamera düğmesi görünen karenin PNG çıktısını kaydeder.

WebGPU açılamadığında Studio CPU yolunu seçer. Sorunlu bir sürücüde doğrudan CPU ile açmak için dosya adresinin sonuna `#cpu` ekleyin. CPU çiziminde gölge ve MSAA yoktur. Uzun kenar 800 piksel ile sınırlıdır. Sisteminiz hareketi azaltmayı tercih ediyorsa sahne duraklatılmış başlar.

| Kontrol | İşlev |
|---|---|
| Sürükleme veya yön tuşları | Kamerayı nesne çevresinde döndürür |
| Fare tekerleği, iki parmak veya + ve − | Yaklaştırır veya uzaklaştırır |
| Boşluk | Oynatır veya duraklatır |
| R | Kamerayı, zamanı, ışığı ve hızı sıfırlar |
| Model aç veya dosyayı bırak | Yerel GLB, kaynakları gömülü glTF ya da OBJ yükler |

Dosya sınırı 32 MiB, sahne sınırı 700.000 üçgen ve 4.096 çizilebilir parçadır. Studio tek dosya açar. Bağımsız doku veya MTL dosyaları gerektiren modeller için Rust'taki kaynak çözümleyiciyi kullanın. Yerel modelde ilk animasyon oynatılır. Bir modelin açılması bütün materyal uzantılarının işlendiğini göstermez. [Kaynak arşivde test edilen modeller](docs/ASSET_CORPUS.md) ve [özellik karşılaştırması](docs/THREEJS_REFERENCE.md) kapsamı gösterir.

## Rust ile çalışın

Derleme için Rust 1.88.0, Cargo ve hedef platformun C bağlayıcısı gerekir. Çevrimdışı paketteki `vendor` klasörü, üç Cargo kilit dosyasındaki harici bağımlılıkların kaynaklarını içerir. Derleyici, işletim sistemi paketleri ve tarayıcı bu klasörde bulunmaz. `.cargo/config.toml` Cargo'yu yerel kaynaklara yönlendirir. Komutları arşivden çıkan `tria-rs` klasöründe çalıştırın. Kaynak paketini kullanıyorsanız ilk bağımlılık indirmesi için `--offline` seçeneğini kaldırın.

```sh
python scripts/verify_bundle.py
cargo test --locked --offline --workspace
cargo run --locked --offline --release -p tria --example atlas -- atlas.ppm
cargo run --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --features window --example viewer
```

İlk komut Python 3.11 veya daha yeni sürümle arşiv içindeki SHA-256 listesini denetler. Son komut grafik sürücüsü ve ekran gerektirir. Windows ile macOS üzerinde yerel pencere çalışması bu teslimde sınanmadı.

Yeni bir Rust projesine eklemek, kendi sahnenizi oluşturmak ve Studio'yu yeniden derlemek için [README](README.md) ile başlayın.
