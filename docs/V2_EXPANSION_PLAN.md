> Plan (in Turkish) written for version 1.0.0 on 21 December 2026. Parts of it are built, others are not. The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Tria.rs v2.0 Ek Geliştirme Planı (3 Modelli AutoFusion Sentezi)

> [!IMPORTANT]
> Bu belge **yalnızca plan** çıktısıdır. `tria-rs` deposunda (`cf91f5d`, v1.0.0) hiçbir Rust, WGSL, JS, HTML veya Cargo dosyası değiştirilmemiştir. Plan, üç modelli kör karşıt inceleme (**Claude Opus 5.5**, **GPT Astra**, **Gemini Carbon High**) ve ardından canlı kod tabanı doğrulaması (*grounding*) ile yeniden yapılandırılmıştır.

---

## 1. Özet ve Kapsam Sınırı

- **Taban sürüm:** Tria.rs v1.0.0 (`cf91f5d`), [tria-rs](..) (243 kaynak dosyalı dondurulmuş snapshot, `2.18 MiB`, `snapshot_hash`: `bc58e3982b100ee8c0f92aff4356f36d3b27a9151aef1098cc41c5d615ce8fb9`).
- **Dondurulmuş taslak (`V2_EXPANSION_DRAFT.md`):** SHA-256 `be177ef8f0aca286a6a076526109303fc82c990bb9041aab75c8a3c2b7905488`.
- **Hedeflenen 3 sütun:**
  1. **Pillar 1:** Tarayıcıda her yerde GPU (`WebGL2` / `wgpu-gles` fallback ve mobil katman).
  2. **Pillar 2:** Birleşik Compute/Material/PostFX düğüm grafiği, ileri geçişler (PMREM, Hi-Z SSR, Volumetric Froxels, TAA) ve etkileşimli `TransformControls` / Undo-Redo / Görsel Düğüm Editörü.
  3. **Pillar 3:** Çapraz platform CI (Windows, macOS Metal, Linux, Firefox/Safari), eksik formatlar (`EXR`, `tria-text`, `EXT_texture_avif`, `ktx2` geçiş), sayısal/WASM hijyeni (`CatmullRom` tension `615/615`) ve gerçek oyun stres testi (`apps/showcase-game/`).
- **Denetim hükmü:** Toplam **57 ham bulgu** (Opus: 25, Astra: 18, Carbon: 14) sonucunda taslağın mevcut haliyle **6 somut mimari engelleyici** ve ciddi dalga-sıralama/kapsam tuzakları taşıdığı doğrulandı. İcra öncesinde plan 4 dalgalı (`Wave 0 -> Wave A -> Wave B -> Wave C`) yeni bir yapıya kavuşturuldu.

---

## 2. AutoFusion Kimlik ve Taşıma Kanıt Tablosu

> [!NOTE]
> Otomatik AutoFusion CLI eşleştiricisi Run 2'de `consensus: []`, `contradictions: []` ve `unique_insights: 43` üretti (Türkçe/İngilizce ifade farkları ve ortak `stance_key` olmaması nedeniyle). Aşağıdaki uzlaşı ve çelişki sentezi elle derlenmiş ve her kritik madde doğrudan canlı kaynak kod üzerinde doğrulanmıştır. Ayrıca CLI yerleşik *grounding* kayıt defteri yalnızca Python profili içerdiğinden Rust/WGSL plan iddiaları için `confirmed_by_exec: 0`, `confirmed_by_proof: 0` kalmış; `arbiter: escalate-human` kuralı gereği Run 2 makbuzu dürüst biçimde `escalated / blocked / fused: false` durumunda tutulmuştur.

| Çalıştırma / Katılımcı | Taşıma Katmanı | `configured_model` | `observed_model` | `identity_evidence` | Durum / Süre / Token | Bulgular | Kanıt Hash'i |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **CLI Run 1** (Denetim izi, `run-20261221T185753-e7b3866e0a`) | `autofusion` CLI | `opus-astra` paneli | `null` | `unavailable` (Opus) / `configured-route` (Astra) | `degraded`, `fused: false`, `610s` (Opus timeout; Astra `49s` abstention) | 0 (boş `artifact_contents`) | `receipt_hash`: `53a0560c0546bee96acf3b87711d77b3f13eeefee549f9246454dc38ca6eb334` · `packet_hash`: `24625d48859dbcf732e1c6358275c714520bff0554ad6e6a736669fab9c746fe` |
| **CLI Run 2** (Ana çapraz model inceleme, `run-20261221T190856-df37de4b7d`) | `autofusion` CLI (`61,876 B` inline paket) | `opus-astra` paneli | Aşağıda satır bazında | `cross_model: true`, `compound: true`, `context_complete: false` | `escalated` / `blocked`, `fused: false`, `526s` | `34 major`, `9 minor`, `0 blocker`, `34 deadlocks` | `receipt_hash`: `53f4151aab98053a39596282045bd56efc2ff0b913a154479d31bc714ca67f86` · `analysis_hash`: `dcdd4c7a65f5d604a7b256d71e7469c717df7b745d7adcdb9bea469786250cff` · `packet_hash`: `11e87de4d223ddf2fe7668926ec9a49ac2790337dcc2796c20ff6b13b4c539be` · `prev`: `53a0560c...` |
| `claude-opus` (Run 2 içi) | `claude-exec` | `claude-opus-5-5` (`xhigh`) | `claude-opus-5-5` | `provider-response` | `completed`, `516,258 ms`, `12` in / `56,591` out, `compound: false` | 25 (`19 major`, `6 minor`) | `output_hash`: `4f7f3dc9d30b22baf282b30148aa0c2aafdc43a8513256bd7151e133f43dd899` |
| `astra-ultra` (Run 2 içi) | `codex-exec` | `gpt-6-astra` (`ultra`) | `null` | `configured-route` (`worker_visibility: opaque`) | `completed`, `330,432 ms`, `69,364` in / `14,524` out, `compound: true` | 18 (`15 major`, `3 minor`) | `output_hash`: `ed39a8391d16cc2e9cd4fa567b94f345bcf20972c119d219cd5874b15b93e60e` |
| **Gemini Carbon (High)** (CLI dışı) | Antigravity `invoke_subagent` (`research`, ID `5de97383-a333-4e7d-a716-844fab2d13f7`) | `Gemini Carbon (High)` | Yerel subagent çağrısı (CLI makbuzunda yok) | Antigravity subagent + JSON şema doğrulaması (`CARBON_SCHEMA_VALID=True`) | `completed`, `recommendation: revise` | 14 (`7 blocker`, `6 major`, `1 minor`) | `carbon_review.json` SHA-256: `ad728a1e0f1d33aa073558255d79a1ff8ca17f72caff5b5d0ef77ae852ea6891` |

- **Önemli kimlik şeffaflığı notları:**
  - Kullanıcı talebinde "gpt astra 6.3" geçmektedir; AutoFusion'daki yapılandırılmış Codex tutamacı `gpt-6-astra` hattına yönlendirmiştir ve sağlayıcı yanıtı (`observed_model`) `null` döndüğünden çalışma `configured-route` ve `compound/opaque` olarak kaydedilmiştir.
  - `autofusion doctor` çıktısında `gemini-carbon` (`gemini-4-carbon-high`) Windows ve WSL üzerinde `agy` ikilisi bulunamadığı için `missing` görünmüştür. Bu nedenle Gemini Carbon incelemesi Antigravity yerel subagent olarak çalıştırılmış ve `reviewer-output.schema.json` şemasına karşı doğrulanmıştır; **Run 2 CLI makbuz hash'inin içinde değildir.**

---

## 3. Çapraz Model Uzlaşısı (Örtüşme, Kanıt Değil) ve Kod Tabanı Grounding Tablosu

Aşağıdaki her madde üç modelin raporlarında kesişse dahi yalnızca örtüşmeye güvenilmemiş, `tria-rs` dosyalarında satır düzeyinde doğrulanmıştır.

| Alan / Bulgu | Modeller | Doğrulanan Kaynak Konumu | Grounding Hükmü |
| :--- | :--- | :--- | :--- |
| Canvas `webgpu` bağlam zehirlenmesi, `navigator.gpu` engeli, sabit `4x MSAA` ve saf CPU `tria-wasm` sınırı | Opus `f0102`, Astra `f0203`, Carbon #1 | [presenter.rs](../crates/tria-wgpu/src/presenter.rs#L33-L43), [index.html](../apps/studio/index.html#L966), [browser.rs](../apps/studio/src/browser.rs#L296-L308), [tria-wasm/Cargo.toml](../crates/tria-wasm/Cargo.toml#L10-L24) | **DOĞRULANDI**: `get_context("webgpu")` `request_adapter` öncesinde çağrılıyor; `navigator.gpu` yoksa GPU hiç denenmiyor. |
| `wgpu 24.0.5` WebGL2 downlevel tuzakları (`Limits::default()`, `first_instance`, 16 KiB UBO / 8 SSBO / 64 ışık, `Rgba16Float` `BlendState`) | Opus `f0101`, `f0104`, Astra `f0201`, Carbon #2, #3 | [gpu.rs](../crates/tria-wgpu/src/gpu.rs#L251), [gpu.rs](../crates/tria-wgpu/src/gpu.rs#L689), [clustered_pbr_v5.wgsl](../crates/tria-wgpu/shaders/clustered_pbr_v5.wgsl#L66-L94), [pipeline.rs](../crates/tria-wgpu/src/pipeline.rs#L20) | **DOĞRULANDI**: Tam 8 storage binding, `draw_indexed` içinde sıfır olmayan `batch.range`, `Limits::default()` ve sabit `HDR_FORMAT = Rgba16Float` mevcut. |
| Vertex stride kör noktası kontrolü (`<= 255 B` WebGL2 downlevel sınırı) | Opus kör nokta #1 | [cache.rs](../crates/tria-wgpu/src/cache.rs#L26-L35), [scene.rs](../crates/tria-wgpu/src/scene.rs#L69-L110) | **DOĞRULANDI GÜVENLİ**: `GpuVertex = 96 B`, `CustomInstance = 112 B`, `SplatInstanceGpu = 48 B`, `ParticleInstanceGpu = 32 B`, `DebugLineVertexGpu = 28 B` (tümü `<= 255 B`). |
| `tria_shader::backend::glsl_es300` ve elle yazılan `*_gl2.wgsl` kopyaları yanlış katman | Opus `f0103`, `f0108`, `f0112`, Astra `f0207`, Carbon #5 | [tria-wgpu/Cargo.toml](../crates/tria-wgpu/Cargo.toml#L34-L47), [pipeline.rs](../crates/tria-wgpu/src/pipeline.rs#L424-L447) | **DOĞRULANDI**: `wgpu` GL backend WGSL alıp içeride `naga` ile düşürür; dev-dep `naga` şu an yalnızca `wgsl-in` özelliğine sahip (`glsl-out` eksik). |
| `pbr_layout` 4 bind group tavanının tamamını kullanıyor | Carbon #6 | [pipeline.rs](../crates/tria-wgpu/src/pipeline.rs#L501-L510) | **DOĞRULANDI**: `@group(0..3)` dolu; `morph_layout` katlanmadan veya `CustomParams` `@group(2)` içine gömülmeden `MaterialSurface` kancası sığmaz. |
| `TransientPool` sessiz format aliasing hatası + `D3`/`mip`/`STORAGE_BINDING` ve geçmiş eksikliği | Opus `f0110`, `f0111`, Astra `f0205`, `f0206`, Carbon #7 | [transient.rs](../crates/tria-wgpu/src/transient.rs#L9-L50), [transient.rs](../crates/tria-wgpu/src/transient.rs#L101-L104), [frame.rs](../crates/tria-render/src/frame.rs#L998-L1136) | **DOĞRULANDI**: `format_tag` bilinmeyen tüm formatları `99` yapıyor ve `class_map.insert(cid, desc)` üzerine yazıyor; `Frame`/`Draw` üzerinde `prev_model`, `prev_view_projection`, `unjittered_projection`, `jitter_offset` yok. |
| Yazılım WebGL2 FPS kapısı dengesizliği ve context-loss kalıcı kilidi | Opus `f0106`, `f0109`, Astra `f0203`, `f0204`, Carbon #4 | [index.html](../apps/studio/index.html#L644-L648), [index.html](../apps/studio/index.html#L689), [index.html](../apps/studio/index.html#L701-L706), [gpu.rs](../crates/tria-wgpu/src/gpu.rs#L275-L364) | **DOĞRULANDI**: `maxDim = hw ? 1920 : 720` (3.57x piksel farkı); çizim hatasında `useCpuOnly()` GPU seçeneğini kalıcı devre dışı bırakıyor; `wasm32`'de `set_device_lost_callback` kapalı. |
| `TransformControls` shear/teğet ışın/poz sahipliği ve Undo-Redo monoton `NodeId` çelişkisi | Opus `f0114`, `f0115`, Astra `f0209`, `f0210`, Carbon #9, #10 | [0006-scene-identities-and-pose-ownership.md](../docs/decisions/0006-scene-identities-and-pose-ownership.md#L7-L21), [scene.rs](../crates/tria-scene/src/scene.rs#L79-L188), [frame.rs](../crates/tria-render/src/frame.rs#L1366-L1408) | **DOĞRULANDI**: `AtomicU64` kimlik ve `remove_subtree` silme modeli `DeleteNode` geri almayı bozar; `Stage::bindings` özel (private). |
| `CatmullRomType::Standard { tension: f32 }` derlenmez | Opus `f0117`, Astra `f0217`, Carbon #13 | [curve.rs](../crates/tria-math/src/curve.rs#L6-L23), [curve.rs](../crates/tria-math/src/curve.rs#L141-L162) | **DOĞRULANDI**: `CatmullRomType` üzerinde `Eq, Copy` derive var; `tension` alanı + Cardinal Hermite dalı gerekir. |
| WASM scratch view durumu ve `index.ts` çift kopya | Opus `f0119`, Astra `f0216`, Carbon #13 | [bench_runner.mjs](../packages/tria-web/bench_runner.mjs#L41-L90), [index.ts](../packages/tria-web/src/index.ts#L71-L103), [index.ts](../packages/tria-web/src/index.ts#L439-L441), [bench.rs](../crates/tria-wasm/src/bench.rs#L408-L444) | **DOĞRULANDI**: `bench_runner.mjs` zaten `refreshViewsIfGrown()` + scratch view kullanıyor; `index.ts` hâlâ tahsisli çağrılar ve çift `Uint8ClampedArray` kopyası yapıyor; `BENCH_STATE` sıfırlanmıyor. |
| Çoklu workspace betik boşluğu ve danışma kayıtları | Opus `f0122`, `f0123`, Astra `f0212`, Carbon #11 | [check.py](../scripts/check.py#L37), [check_advisories.py](../scripts/check_advisories.py#L26), [package.py](../scripts/package.py#L13-L26), [advisories.json](../docs/evidence/advisories.json#L7-L35), [ci.yml](../.github/workflows/ci.yml#L9-L57) | **DOĞRULANDI**: 4 `Cargo.lock` mevcut, betikler `crates/tria-wasm` ve `packages/` dizinini atlıyor. `paste 1.0.15` (`tria-wgpu` + `studio`), `ttf-parser 0.25.1` (`tria-wgpu`, `winit` üzerinden) kilit dosyalarında doğrulandı; `arrayref 0.3.9` zaten dışlanmış. |
| `apps/showcase-game/` eksik alt sistemleri ve Tier1 volumetric çelişkisi | Opus `f0124`, Astra `f0218`, Carbon #14 | [ci.yml](../.github/workflows/ci.yml#L24-L57) + Carbon taraması (`tria-audio`, `tria-physics`, `tria/src/app.rs`) | **DOĞRULANDI** (ses çıkışı, `GameLoop`/`InputState`, kinematik hız/tetikleyici eksik; Tier1'de froxel compute yok). |

---

## 4. Korunan Çapraz Model Çelişkileri (Zorla Uzlaştırılmadı)

Modeller arasındaki dört gerçek teknik ayrışma yapay bir uzlaşıyla örtülmemiş, her biri ampirik veya politik bir çözüm kapısına bağlanmıştır.

| # | Çelişki Konusu | Görüş A | Görüş B | Çözüm Kapısı (Karar Mekanizması) |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **CSM gölge temsili (`D2Array` vs `2x2` Atlas)** | **Carbon #3:** `texture_depth_2d_array` + `textureSampleCompareLevel` GLSL ES 3.00'da desteklenmez; `2x2 texture_depth_2d` atlas ve half-texel inset clamp zorunlu. | **Opus `f0105` + Astra `f0202`:** GLSL ES 3.00 `sampler2DArrayShadow` içerir; `2x2` atlas sınır sızıntısı yaratır ve downlevel `2048` limitinde kaskad başına `1024` tavanına çarpar. | **Wave 0.1 ampirik testi:** `naga 24` (`glsl-out`, `is_webgl = true`) + Chromium ANGLE WebGL2 gerçek derleme/çizim testi sonucuna göre karar verilir; erken yeniden yazım yapılmaz. |
| **2** | **Tier1 MSAA desteği (`1x` vs renderbuffer MSAA)** | **Carbon #1, #3:** Tier1WebGl2 `sample_count = 1` olarak kilitlenmeli. | **Opus `f0105` + Astra `f0204`:** WebGL2 renk renderbuffer'larda MSAA destekler; tek engel [post_v4.wgsl](../crates/tria-wgpu/shaders/post_v4.wgsl#L35) içindeki `texture_depth_multisampled_2d` kaynağıdır. | **Wave 0.1 testi + eşlenmiş parite profili:** MSAA renk renderbuffer + `1x` depth yolu sınanır; görsel parite kıyaslamaları daima eşlenmiş `1x vs 1x` profillerinde yapılır. |
| **3** | **`particle_step_100k` için `\|v\| < 1e-20` flush** | **Carbon #13:** `\|v\| < 1e-20 -> 0.0` flush hem `step_particles_100k` hem `ParticleSystem::step` içine deterministik eklenmeli. | **Opus `f0118` + Astra `f0215`:** `1e-20` binary32 subnormal eşiği değildir (`~1.18e-38`); bu bir fiziksel uyku eşiğidir. Yalnızca Rust/WASM'a uygulanırsa V8 kıyasını bozar. | **Wave 0.4 kuralı:** Önce deneme başına `BENCH_STATE` sıfırlanır ve gerçek operand izi ölçülür; bir flush/sleep eşiği eklenecekse **hem JS referansına hem Rust/WASM'a birebir** uygulanır. |
| **4** | **Bağımlılık `unsafe` politikası** | Taslak beklentisi: "%100 geçişli (transitive) `forbid(unsafe_code)` uyumu" (`ktx-rs` 36 satır nedeniyle dışarıda). | **Opus `f0120` + Astra `f0213`:** `wgpu`, `bytemuck`, `image`, `wasm-bindgen`, `exr` geçişli bağımlılıkları zaten `unsafe` içerir; bu kural tutarsız ve ulaşılamaz. | **Operatör kararı #3:** Birinci taraf `tria-*` çekirdek crate'lerinde %100 `forbid(unsafe_code)` korunur; opsiyonel OS ses adaptörü ayrı crate'te tutulur; üçüncü taraf bağımlılıklar tüm lockfile'larda RustSec ve kaynak denetimine bağlanır (`rav1d` ve `ttf-parser` elenir). |

---

## 5. Kesilen ve v2.1'e Ertelenen İşler (Kapsam Disiplini)

- **v2.0'dan tamamen kesilenler:**
  - `tria_shader::backend::glsl_es300` özel metin üreticisi (`wgpu` WGSL alıp içeride `naga` kullanır).
  - Elle tutulan `*_gl2.wgsl` kopyaları (611 satırlık PBR matematiğinde sapma yaratır).
  - `draw_indexed_indirect` GPU culling (mevcut mesh başına buffer/bind-group düzeninde çizim çağrısı kazancı sağlamaz; `INDIRECT_FIRST_INSTANCE` her tarayıcıda yok).
  - `rav1d` (yoğun C2Rust `unsafe` ve 1 korpus dosyası için `> 1 MB` WASM şişmesi).
  - `FBX 7.x` ikili format içe aktarıcısı.
  - İkinci diffuse irradiance cubemap'i (SH9 sıfır texture birimi maliyetiyle korunur).
- **v2.1'e ertelenenler:**
  - İkili `USDC` Crate / tam `USDZ` (composition arc) desteği.
  - `MSDF` font atlas üreticisi (v2.0 `tria-text` yalnızca `TextGeometry` ekstrüzyonunu kapsar).
  - Tam etkisel (*effectful*) SSA compute IR yeniden yazımı (storage write, atomics, barrier optimizasyonu).
  - Tam kapsamlı çok düğümlü SVG düğüm editörü (`dist/Tria-Studio.html <= 8.0 MB` tavanını aşarsa v2.1'e kaydırılır).

---

## 6. Nihai 4 Dalgalı Tria.rs v2.0 Yol Haritası

> [!NOTE]
> Aşağıdaki doğrulama komutları ve performans/parite eşikleri **planlanan kabul kapılarıdır** (`NOT_RUN`). Her dalga yalnızca bir önceki dalganın kapısı yeşil geçtiğinde açılır.

### Wave 0: Temel Onarımlar, Empirik `naga`/WebGL2 Spike ve Hijyen

1. **Wave 0.1 - `wgpu` + `naga` GLSL ES 3.00 Spike (`tria-wgpu/Cargo.toml`):**
   - `naga` dev-dependency içine `glsl-out` ekle; `webgl` özelliğiyle derleme boyutunu ölç.
   - `naga::back::glsl::Writer` (`Es(300)`, `is_webgl = true`, gerçek binding map) ve headless Chromium ANGLE WebGL2 üzerinde `texture_depth_2d_array` + `textureSampleCompareLevel` ile MSAA renk renderbuffer + `1x` depth yolunu sına.
   - **Kapı:** Çelişki 1 ve 2 ampirik olarak kapanır; `wgpu = "=24.0.5"` pin'inde kalınıp kalınmayacağına (ya da tek seferlik yükseltmeye) bu aşamada karar verilir.
2. **Wave 0.2 - `TransientPool` Onarımı ve Kalıcı Kaynak Sözleşmesi (`transient.rs`, `tria-render/src/graph.rs`):**
   - `_ => 99` `format_tag` kısayolunu ve `u64` üzerine yazan `class_map.insert` desenini kaldır; `TextureClassDesc` içine `dimension`, `mip_level_count`, `usages` (`STORAGE_BINDING` dahil) ve tam yapısal eşitlik (`Eq + Hash`) ekle.
   - `Renderer` üzerinde `TransientPool` dışında çift tamponlu kalıcı (ping-pong) geçmiş dokusu API'si aç (`graph.add_resource` ile kayıtlı).
   - **Kapı:** `Rg16Float`, `R32Float` ve `Rgba32Float` aynı boyutta farklı fiziksel slotlara atanır (negatif kontrol testi dahil).
3. **Wave 0.3 - Çoklu Workspace CI ve Danışma Hijyeni (`scripts/`):**
   - `scripts/check.py`, `scripts/check_advisories.py` ve `scripts/package.py` listelerine `crates/tria-wasm` ve `packages/tria-web` (ve yeni `apps/showcase-game`) ekle.
   - `winit` varsayılan `wayland-csd-adwaita` özelliğini kapatarak `ttf-parser 0.25.1` (`RUSTSEC-2026-0192`) bağımlılığını kaldır.
   - Tüm 4 `Cargo.lock` üzerinde offline advisory kontrolü koştur.
4. **Wave 0.4 - Sayısal Parite ve WASM Wrapper Hijyeni:**
   - `CatmullRomType` enum'unu `Eq + Copy` koruyarak bırak; `CatmullRomCurve3` üzerine `tension: f32` (varsayılan `0.5`) alanı + `with_tension(f32)` + Cardinal Hermite dalı (`Uniform` için) ekle. Hedef: `615/615` diferansiyel parite.
   - `packages/tria-web/src/index.ts` içinde `refreshViewsIfGrown()` + mevcut scratch view'ları bağla, `renderToCanvas` içindeki çift `Uint8ClampedArray` kopyasını kaldır.
   - `crates/tria-wasm/src/bench.rs` içinde her deneme öncesi `BENCH_STATE` sıfırlama ekle; `particle_step_100k` hız dağılımını ölç (asimetrik flush yok).

### Wave A: Browser GPU Everywhere (`Tier1WebGl2`) ve Erken Oyun Dogfooding

1. **Wave A.1 - Tek Kaynaklı WGSL Modül Birleştirici (Single-Source Composer):**
   - Kanonik PBR/CSM/Post fonksiyonlarını koruyan bir Rust WGSL birleştiricisi kur: `Tier0` (SSBO) vs `Tier1` (en fazla `2048` genişliğinde sarılmış 2B `Rgba32Float` `textureLoad` veri dokuları, `<= 16` texture birimi, `<= 11` UBO/stage, Scene 3'ün **64+** dinamik ışığını kesintisiz taşır).
   - **Kapı:** Tüm üretilen `Tier1` shader'ları `naga` ES 3.00 (`is_webgl = true`) doğrulamasından ve stage başına limit kontrolünden geçer.
2. **Wave A.2 - `Presenter`, `Renderer` ve Yaşam Döngüsü Makinesi (`presenter.rs`, `gpu.rs`, `pipeline.rs`, `apps/studio/`):**
   - `crates/tria-wasm` saf CPU kalır. `apps/studio/index.html:966` üzerindeki `navigator.gpu` engelini kaldır; `Presenter::new` içinde `canvas.get_context("webgpu")` öncesinde WebGPU adapter varlığını yokla (veya geçişte `<canvas>` elemanını yenile).
   - `Tier1WebGl2` üzerinde `wgpu::Limits::downlevel_webgl2_defaults().using_resolution(adapter.limits())` kullan; `!DownlevelFlags::BASE_VERTEX` durumunda `draw_ids.slice(start * 4..)` bayt ofsetli çizim yap (`first_instance = 0`).
   - `Rgba16Float` için `RENDER_ATTACHMENT | BLENDABLE` bayraklarını birlikte denetle; desteklenmiyorsa (mobil) `Rgba8Unorm` satır içi (*inline*) tonemap moduna geç ve HDR bloom'u kapat.
   - Açık durum makinesi uygula: `Init -> Ready -> Lost -> Rebuilding -> Failed` (nesil etiketli asenkron işler, `webglcontextlost` + `preventDefault` + `webglcontextrestored`, kalıcı `useCpuOnly()` kilidini kaldır, `Stage` `Arc<MeshData>`/`Arc<Texture>` varlıklarını yeniden yükle).
3. **Wave A.3 - Eşlenmiş Parite Profilleri ve CI Matrisi (`.github/workflows/ci.yml`):**
   - Yazılım WebGL2 (SwiftShader) CI yalnızca doğruluk kapısıdır: `0` konsol/GL hatası, eşlenmiş `1x vs 1x` çözünürlükte half-float WebGL2 için `PSNR >= 35 dB` ve `SSIM >= 0.95` (RGBA8 mobil fallback için ayrı LDR toleransı).
   - `>= 30 FPS` ve eşlenmiş çözünürlükte `>= 4x` CPU hızlanması kapıları yalnızca donanım GPU problarında ölçülür.
   - `windows-latest`: DX12 WARP (`force_fallback_adapter: true`) + Chromium ANGLE WebGL2.
   - `macos-latest`: mevcutsa Metal doğrulama + Playwright WebKit (Linux WebKitGTK Safari değildir); fiziksel Safari/iOS cihazı yoksa dürüstçe `NOT_RUN` raporlanır. Her CI sonucu gerçek `adapter`, `backend` ve `software|hardware` etiketini yazar.
4. **Wave A.4 - Erken Dikey Kesit `apps/showcase-game/` v1 (3D Marble Obstacle Course):**
   - `tria::app::GameLoop` + `InputState` trait'i ekle (`winit` ve `requestAnimationFrame` ince adaptörleriyle).
   - `tria-physics` içine kinematik yüzey hızı ve trigger/sensor örtüşme sorgularını ekle (yalnızca `Box`/`Capsule`/`Sphere` çarpıştırıcıları; araç süspansiyonu veya Trimesh yok).
   - Native, WebGPU ve WebGL2 (`Fog::Exp2` düşürmesiyle) üzerinde erken entegrasyon geri bildirimi al.

### Wave B: Birleşik PBR Shader Kancaları, Tier0 İleri Geçişler ve Editör Çekirdeği

1. **Wave B.1 - 4 Bind Group Birleştirme ve `MaterialSurface` (`pipeline.rs`, `tria-shader`):**
   - `morph_layout` (`@group(3)`) bağlamını `@group(1)` `pbr_draw_layout` içine katla (veya 64 B `CustomParams` bloğunu `PhysicalMaterialUniformV5` / `@group(2)` içine göm) ve 4 bind group tavanını koru.
   - `tria-shader` içinde deterministik JSON graf serileştirme, port tipi doğrulaması ve sınırlı şema aç.
   - `MaterialSurface` kancalarını tam PBR/CSM/IBL/skinning döngüsüne bağla; işlemsel (transactional) değişim, eski geçerli pipeline'ı koruma ve tarayıcıda `pushErrorScope` denetimi uygula.
2. **Wave B.2 - Zamansal Sözleşme ve Küp Speküler IBL (`frame.rs`, `ibl.rs`):**
   - `Frame` içine `unjittered_projection`, `jitter_offset`, `prev_view_projection`; `Draw`/`Stage` içine `prev_model` (ve opsiyonel önceki skin paleti) ekle. Jitter, CSM gölgelerinden, culling'den, picking'den (ADR 0006) ve CPU referans rasterizer'dan kesinlikle dışlanır.
   - `ibl.rs` içinde SH9 diffuse irradiance korunur; yalnızca speküler `t_env` 6 yüzlü, CPU üretimli GGX prefilter `texture_cube<f32>` yapısına yükseltilir (hem Tier0 hem Tier1 paylaşır; analitik entegrasyon referansına karşı doğrulanır).
3. **Wave B.3 - Tek Tek Eklenen Tier0 İleri Geçişleri (`PostProcessConfig::default()` içinde kapalı):**
   - (1) **TAA:** `sample_count = 1`, `Rg16Float` velocity MRT, kalıcı ping-pong geçmiş, hareketli/deforme dizilerde (statik PNG değil) doğrulama.
   - (2) **Hi-Z Depth Pyramid + SSR:** Çok mip'li `R32Float` derinlik piramidi ve normal/roughness girdileriyle.
   - (3) **3D Volumetric Froxel Fog:** Viewport en-boy oranına duyarlı 3B ızgara ve kalıcı zamansal reprojection (Tier1'de `Fog::Exp2`).
   - (4) **Opsiyonel Compute Particles:** `create_stress_system` tavanını `100_000`'den `1_000_000`'a çıkar.
4. **Wave B.4 - Editör Çekirdeği (`TransformControls` + Tombstone Undo/Redo):**
   - `crates/tria-extras/src/gizmo.rs`: Dondurulmuş drag-start durumu, görüş açısı kilidi (`|dot(axis, view_dir)| > 0.99`, Rotate için `< 0.15` ekran teğet modu), Scale yalnızca Local Space, shear üreten `Transform::from_matrix` çağrısından kaçınan ortonormalize ebeveyn bazı, orbit yakalama öncesi analitik kapsül/halka hit-test ve animasyon/fizik poz kilidi + wake senkronu.
   - Undo/Redo: Yetkili `Stage` üzerinde çalışır (`Frame::draws` değil). `DeleteNode`/`AddNode` için soft-delete tombstone veya mantıksal ID-remap tablosu kullanılır; `Stage::node_bindings(NodeId)` açılır; `Store::replace` ile materyal güncellenir; sürükleme hareketleri tek `EditCommand` işleminde birleştirilir; geçmiş her `Exhibit` için ayrı tutulur/sıfırlanır.

### Wave C: Yalın Formatlar, Ses Köprüsü, Soak Test ve Bütçe Kapılı Görsel Editör

1. **Wave C.1 - Format Genişletme ve Paket Bütçesi (`dist/Tria-Studio.html <= 8.0 MB`):**
   - `exr`: `default-features = false` (`rayon` yok, `wasm32` güvenli, ön tahsis `Limits` koruması).
   - `tria-text`: `skrifa` + `read-fonts` (asla `ttf-parser` değil), TrueType ve CFF eğrileri, even-odd/non-zero delik eşleme, yalnızca `TextGeometry` ekstrüzyonu.
   - `EXT_texture_avif` (Web): `load_gltf_with` öncesinde nesil etiketli asenkron JS ön-çözme köprüsü (`createImageBitmap`, `colorSpaceConversion: 'none'`, `premultiplyAlpha: 'none'`).
   - `ktx2` (opt-in): `Texture` içinde `BC7`/`ETC2`/`ASTC` GPU sıkıştırılmış doku doğrudan geçişi (uncompressed RGBA8 şişmesi olmadan).
   - Paketleme sert kapısı: `dist/Tria-Studio.html <= 8.0 MB` (baz v1.0.0: `6.02 MB`, Base64 ~%33 artış payı hesaba katılarak).
2. **Wave C.2 - Ses Köprüsü ve 10 Dakikalık Soak Test:**
   - `tria-audio::mix_stereo_f32` çıktısını tarayıcıda WebAudio/`AudioWorklet` köprüsüne, native tarafta ise çekirdek `forbid(unsafe_code)` crate'leri dışındaki opsiyonel OS ses adaptör crate'ine bağla.
   - `apps/showcase-game/` 10 dakikalık `60 FPS` donanım soak testi (sabit bellek, `0` panic).
3. **Wave C.3 - Bütçe Kapılı Sınırlı Görsel Düğüm Editörü (`apps/studio/node_editor.js`):**
   - Yalnızca `dist/Tria-Studio.html <= 8.0 MB` bütçesi korunuyorsa eklenir; ~15 düğüm tipiyle sınırlıdır, `innerHTML` kesinlikle yasaktır (`createElementNS` + `textContent`, glTF adlarından kaynaklı XSS'e karşı), Wave B Undo/Redo işlem yığınını paylaşır. Bütçe aşılırsa v2.1'e ertelenir.

---

## 7. Kör Noktalar ve Operatör Onayı Gereken 5 Karar

### Bilinen Kör Noktalar (Dürüst Kayıt)
- Bu oturumda canlı `cargo build`, `naga` GLSL ES 3.00 derleme denemesi, tarayıcı WebGL2 sürücü probu ve GPU parite/FPS ölçümü çalıştırılmamıştır (`NOT_RUN`).
- GitHub-hosted `macos-latest` arm64 runner'daki Metal yetenek seti ve fiziksel Safari/iOS cihaz testi henüz doğrulanmamıştır.
- `astra-ultra` Run 2 çağrısı `compound: true` ve `worker_visibility: opaque` olduğundan alt işçi sayısı ve sağlayıcı içi `observed_model` bağımsız olarak gözlemlenememiştir.
- `tria-assets` ve `tria-audio` gibi alt dosya gövdelerinin tamamı her iki CLI incelemesinde de parçalı özetlerle görülmüştür; Wave A/C öncesi ilgili crate tam okunacaktır.

### Wave 0 Öncesi Operatör Onayı Gereken 5 Karar

1. **`wgpu` sürüm politikası (Boundary #3):** `wgpu = "=24.0.5"` pin'i Wave 0.1 `naga`/WebGL2 spike sonucu uyumsuz çıkarsa doğrudan güncel tek bir sürüme yükseltme yetkisi verilsin mi?
2. **Kapsam kesintileri ve v2.1 ertelemeleri:** `glsl_es300`, `*_gl2.wgsl`, `draw_indexed_indirect`, `rav1d`, `FBX 7.x` ve ikinci diffuse cubemap'in kesilmesi; `USDC`, `MSDF`, tam SSA compute IR ve bütçe aşımında SVG düğüm editörünün v2.1'e ertelenmesi onaylanıyor mu?
3. **İki katmanlı `unsafe` politikası:** Birinci taraf `tria-*` çekirdek crate'lerinde %100 `forbid(unsafe_code)`, opsiyonel native OS ses adaptörünün ayrı crate'te tutulması ve üçüncü taraf bağımlılıkların tüm 4 `Cargo.lock` üzerinde RustSec ile denetlenmesi kabul ediliyor mu?
4. **Fiziksel Metal / Safari / iOS CI politikası:** Harici fiziksel cihaz matrisi sağlanmadığı sürece Safari/iOS performans ve görsel kapılarının dürüstçe `NOT_RUN` bırakılması onaylanıyor mu?
5. **Wave 0 icra başlangıcı:** Yukarıdaki kararlarla birlikte `tria-rs` içinde **Wave 0** (`0.1 -> 0.4`) kod değişikliklerine başlanması onaylanıyor mu?
