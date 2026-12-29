# Auto-Follow · PX4 v1.17.0 (Tez)

Holybro X500 V2 + Pixhawk 6C + Raspberry Pi 5 ile auto-follow lisans tezi için PX4 çalışma kopyası.

> **Bu repo PX4 v1.17.0'da kalıcı olarak kilitlidir.** v1.17.x, v1.18 veya upstream `main`'e geçilmeyecek.

## Kurallar
- Bu repo PX4'ün fork'u **değildir**; upstream remote yoktur. `git pull` ile PX4'ten güncelleme **çekme**.
- **Asla** `git submodule update --remote` çalıştırma. Doğru komut: `git submodule update --init --recursive`.
- `main`'e doğrudan push yok; her değişiklik PR ile, en az bir ekip üyesinin onayıyla girer.
- CI kırmızıysa PR birleştirilmez: `verify-pin` (sürüm kilidi), `derleme-sitl` ve `derleme-fmu-v6c` (kod iki hedefte de derlenmeli; ~20-30 dk).
- Değişikliğe izin verilen PX4 yolları: `tez/pin/allowed-paths.txt`. Yeni yol eklemek ekipçe konuşulur.
- **`v` ile başlayan tag açma** (ör. `v1.0`): PX4 firmware sürümünü `v*` tag'lerinden okur; yanlış tag derlemeyi bozar veya firmware'i yanlış sürümle etiketler. Kendi tag'lerin `tez-*` ile başlar (ör. `tez-ucus-testi-1`). GitHub'da `v*` tag oluşturma engellidir.

## Kilidi yerelde kontrol etmek
```bash
tez/pin/verify_pin.sh --worktree
```

## Yeni ekip üyesi: kurulum sırası (Ubuntu 24.04)

**Klasör yapısı (herkeste aynı olmalı):**
```
~/Desktop/Projects/Auto-Follow/   ← çatı repo (Auto-Follow/Auto-Follow): ürün planı, ortak spec'ler, Agent OS
├── Autopilot/     ← bu repo (PX4)
├── Vision/        ← Pi / görüntü işleme reposu
└── .venv-tez/     ← laptop log analizi Python ortamı (repoya girmez)
```

```bash
# 1) Klonla: çatı repo + Autopilot (submodule'lerle) + Vision + Agent OS
mkdir -p ~/Desktop/Projects && cd ~/Desktop/Projects
sudo apt install -y git
git clone https://github.com/Auto-Follow/Auto-Follow.git
cd Auto-Follow && ./kurulum.sh
cd Autopilot

# 2) PX4 bağımlılıkları + Gazebo Harmonic (15-30 dk)
bash Tools/setup/ubuntu.sh
mv Tools/setup/xtensa-esp-elf-*.tar.xz ~/Downloads/ 2>/dev/null   # script'in repoda bıraktığı 112 MB arşiv (commit'leme)

# 3) Kilidi ve derlemeyi doğrula
tez/pin/verify_pin.sh --worktree
make px4_sitl && make px4_fmu-v6c_default
```
4) **Oturumu kapatıp aç** (Pixhawk USB seri port izni — `dialout` grubu).
5) `tez/env/VERSIONS.md`'deki adımlar: Gazebo paketlerini dondurma, QGroundControl 5.1.4, geliştirme araçları, VS Code eklentileri, (iki ekran kartlı laptopta) NVIDIA ya da AMD ayarı, analiz Python ortamı. Python paketlerini sabit sürümlerine getirmek için bir kez: `pip install --user --break-system-packages -r tez/env/requirements-lock.txt` (atlanırsa daha yeni sürümler kalır; `sim_kur --denetle` uyarır).
6) Agent OS: 1. adımdaki `kurulum.sh` ile kuruldu (çatı repo).
7) Vision reposu: `../Vision/README.md`

## Sorun giderme
| Belirti | Çözüm |
|---|---|
| Klasörü taşıdıktan/yeniden adlandırdıktan sonra `make px4_fmu-v6c_default` → `Kconfig ... not found` (eski yol) | NuttX kaynak klasörüne üretilen dosyalar eski yolu tutuyor: `(cd platforms/nuttx/NuttX/nuttx && git clean -fdX) && (cd platforms/nuttx/NuttX/apps && git clean -fdX) && rm -rf build` |
| Klasör taşındıktan sonra SITL/Gazebo eski yolu arıyor | `rm -rf build && make px4_sitl` |
| `INSAN_BOYU=... geçerli aralığın dışında` ya da `bir sayı değil` (simin terminalinde) | Boyu metre olarak 1,50 ile 2,00 arasında yaz (ör. `INSAN_BOYU=1.85`); sim bu arada 1,72 m'lik insanla açılmıştır |
| `sim_yon_paylas` / `sim_konum_paylas` / `sim_kutu_paylas`: `UYARI: Gazebo insanın boyunu söylemedi`; `sim_kayit`'te kartta `insan_boyu_kaynagi: varsayılan ...`, uyarı denemenin `terminal/gercek_degerler.txt`'sinde | İnsan eklentisi eski: `sim_kur` çalıştır, simi kapatıp yeniden aç. O ana dek 1,72 m kullanılır |
| `verify_pin` → "yerel submodule'lar kayitli commit'te degil" | `git submodule update --init --recursive` (**`--remote` DEĞİL**) |
| Ortak sim dalında `verify_pin` → "KILIT BOZULMUS", "15 PX4 dosyasi izinsiz degismis" | Beklenen sonuç: 15 dosya AUTO FOLLOW modunun (m15) dosyalarıdır, izin listesinde henüz yoklar; listeyi yalnız repo sorumlusu günceller. PX4 bozuk değildir, sim çalışır. Listede başka bir dosya varsa repo sorumlusuna sorun |
| `make px4_sitl` → `kconfiglib is not installed` | PX4 bağımlılıkları kurulmamış: `bash Tools/setup/ubuntu.sh` |
| `git status`'ta `Tools/setup/xtensa-esp-elf-*.tar.xz` | Repo dışına taşı; commit'leme (GitHub 100 MB sınırı) |
| `git status` → `modified: platforms/nuttx/NuttX/nuttx (untracked content)` | Pixhawk derlemesinin ürettiği `tools/jlink-nuttx`; zararsız, commit'e girmez, kilidi etkilemez |
| Sim, kısa komutlar ya da eklenti beklendiği gibi değil; neyin nereye kurulu olduğu belirsiz | `sim_kur --denetle` (ya da `bash ./tez/sim/kur.sh --denetle`): hiçbir şeyi değiştirmeden PX4 derlemesine, PX4'e bağlananlara, eklentilere, kısa komutların gösterdiği klasöre, `.venv-tez`'in sürümlerine ve Gazebo oturum kaydının boyuna bakar; yanlışsa ne yapılacağını komutuyla yazar |
| Kısa komutlar başka bir klasörü (ör. bir git worktree'sini ya da eski bir klonu) gösteriyor: yaptığın değişiklik simde görünmüyor ya da eski bir davranış çıkıyor | `sim_kur --denetle` bunu `uyarı ... kısa komut bir worktree'yi gösteriyor` diye söyler. Düzeltmek: `find ~/.local/bin -lname '*/tez/sim/komutlar/*' -delete` (yalnız kısa komutların bağlantılarını siler), sonra asıl klonda `bash ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/kur.sh` |
| `~/.gz/sim/log` büyüdü (`sim_kur --denetle`: `uyarı Gazebo oturum kaydı ... MB'ı geçti`) | Dünya her sim açılışında oturumu kaydeder (uçuşta ~19 MB/sim-dk); hiçbir şey silmez. Gerekmeyen eski oturum klasörlerini dosya gezgininden sil (Ctrl+H gizli klasörleri gösterir); `sim_kayit`'in denemeleri kendi kopyasını (`gazebo/state.tlog`) tutar, oturum klasörünü silmek denemeyi bozmaz |
| `sim_rota`: `HATA: <rota> rotası yürütülemez` ya da Rota kutusu sarı | Rota dosyasında okunamayan satır var (numarası ve beklenen biçim yazar): `sim_rota --denetle <rota>`. Kendi dosyanın adı depodaki bir rotanınkiyle aynıysa adını değiştir |
| `make px4_sitl gz_x500_duz_alan` ya da `gz_x500_kamera_35_duz_alan` → `unknown target` | `bash ./tez/sim/kur.sh` çalıştır |
| Açılışta `Unknown model gz_x500_kamera_35` | PX4 yeniden derlenince olur: `bash ./tez/sim/kur.sh` çalıştır |
| `commander takeoff` → `Arming denied`, `Preflight Fail: No connection to the GCS` | QGroundControl'ü aç; x500 ayarı yer istasyonu bağlantısı ister |
| `sim_px4_kopru` hep `PX4 bekleniyor` diyor | Airframe'in `.post`'u kurulu değil: `sim_kur`, sonra simi kapatıp yeniden aç. PX4'ün açılış yazılarında `mode: Minimal, data rate: 4000000 B/s on udp port 15560 remote port 24560` satırı görünmeli |
| `sim_px4_kopru`: `HATA: UDP 24560 kullanımda` | Başka bir `sim_px4_kopru` açık: onu Ctrl+C ile kapat (bağlantının tek sahibi olur) |
| `sim_px4_kopru`: `canlı ULog akışı yok: yedek yola (px4-listener) geçildi` | Köprü PX4'ten ULog akışını üst üste iki denemede alamadı: PX4 `LOGGING_START`'ı kabul etmedi (ör. `SDLOG_BACKEND`'de MAVLink yok, ya da köprünün iki komutu arasında başka bir program akışı yeniden istedi) ya da 10 sn'de veri vermedi (kaydedici çalışmıyor). Başka bir programın akışı tek başına yedek yola düşürmez: köprü her denemeye `LOGGING_STOP` ile başlar, PX4 akışı kimin istediğine bakmadan keser (`logger.cpp`), sonra köprününki başlar; o program (QGC, `Tools/mavlink_ulog_streaming.py`) akışını kaybeder. Kutular saniyede ~5 değerle sürer (`px4-listener`); köprü 40 sn'de bir yeniden dener, tutunca `canlı ULog akışı yeniden var` der |
| Gazebo çok yavaş / Intel GPU kullanıyor | `tez/env/VERSIONS.md` → NVIDIA PRIME offload bölümü |
| Sim terminali kapandı ya da çöktü, Gazebo açık kaldı (dron otopilotsuz, motorlar dönüyor); yeniden açınca PX4 `gazebo already running world` deyip eski dünyaya bağlanıyor | PX4 başlattığı Gazebo'yu yalnız Ctrl+C ile birlikte kapatır; terminal kapanınca Gazebo açık kalır. Simi hep Ctrl+C ile kapat. Kaldıysa: `pkill -INT -f "gz sim"` (bilgisayardaki bütün Gazebo'ları kapatır), sonra simi yeniden aç |
| PX4 `gazebo already running world` diyor, sonra `Waiting for Gazebo world...` ve `Timed out waiting for Gazebo world`; Gazebo penceresi açılmıyor | Gazebo'nun saat topic'ini (`/world/<dünya>/clock`) dinleyen bir program açık (ör. `gz topic -e -t /world/duz_alan/clock`): PX4 dünyayı açık sanıp Gazebo'yu başlatmıyor. O programı Ctrl+C ile durdur, simi yeniden aç. `sim_yon_paylas` saati yalnız dünya açıkken dinler; Gazebo çöktüyse (düzgün kapanmadıysa) simi yeniden açmadan önce 4 sn bekle |

## Sık kullanılan komutlar
| Amaç | Komut |
|---|---|
| Simülasyon (standart X500, Gazebo Harmonic) | `make px4_sitl gz_x500` |
| Simülasyon (tezin düz alan dünyası) | Önce `bash ./tez/sim/kur.sh` (PX4 bir kez derlendikten sonra: `make px4_sitl`; ardından her `git pull`'dan sonra bir kez, kısaca `sim_kur`), sonra `make px4_sitl gz_x500_duz_alan` |
| Simülasyon (35° aşağı bakan kameralı dron) | `make px4_sitl gz_x500_kamera_35_duz_alan` (önce `kur.sh`, üstteki satırdaki gibi) |
| İnsanın boyu (sim açılırken seçilir) | `INSAN_BOYU=1.85 make px4_sitl gz_x500_kamera_35_duz_alan`: 1,50–2,00 m (nokta ya da virgülle); yazılmazsa 1,72 m, herkeste aynı. Açık simde değişmez: Ctrl+C, sonra komutu yeni boyla yeniden yaz. `sim_yon_paylas`, `sim_konum_paylas`, `sim_kayit` ve `sim_kutu_paylas` boyu Gazebo'dan alır ve açılışta yazar; kayıtta `person_height` sütunu |
| Takeoff, Land, kapatma (simin terminalindeki `pxh>` satırında) | `commander takeoff` (9 m'ye, `MIS_TAKEOFF_ALT`), `commander land` (bulunduğu yere); simi kapatmak: Ctrl+C (Gazebo da kapanır) |
| Simülasyon kısa komutları (`kur.sh` `~/.local/bin`'e koyar; her biri `--help` ile anlatır) | Ayrı terminallerde `sim_yon_paylas` ve `sim_konum_paylas` (ikisi PX4'ü kendisi bekler). Bir başka terminalde: `sim_rota <rota> [bölüm [yüzde]]` (yüzde bölümün içinden başlatır; rota depodan, `~/auto-follow-rotalar/<ad>.txt`'deki kendi dosyandan ya da dosyanın yolundan; önce denetler), `sim_rota --denetle <rota>` (sim açmadan satır satır denetler), `sim_kalip <kalıp> [boyut]` (kare, daire, sekiz, zikzak gibi 16 hazır hareketi rota dosyası olarak yazar ve başlatır; tek başına kalıpları listeler), `sim_dur` (insanı durdurur, rotayı keser), `sim_kare`, `sim_kayit [ad]` (denemeyi kendi klasörüne kaydeder: ULog, ground truth değerleri, kamera videosu, olaylar; Ctrl+C ile durur, özeti yazar; terminal penceresi kapanırsa da kaydı düzgün bitirir, yazdıkları denemenin `terminal/sim_kayit.txt`'sinde), `sim_ozet [deneme]`, `sim_karsilastir [deneme] [deneme]` (rapor, grafikler, sim saatiyle yan yana video; çıktı `~/auto-follow-kayitlar/karsilastirmalar/<klasör1>__<klasör2>/`), `sim_kutu_paylas` (insanın kameradaki ground truth kutusunu ve kameradan insana ground truth yönünü her karede `/model/insan/kutu`'da yayınlar: Vision zincirinin ground truth kutusu ve ground truth yönü), `sim_px4_kopru` (PX4 köprüsü, aşağıda), `sim_test`, `sim_kur` (`kur.sh`), `sim_kur --denetle` (kurulum denetimi: hiçbir şeyi değiştirmez) |
| Blok kartları (açık bloklar: Takip modu, Dron, Dünya ve insan, Rota, Ground truth, Kayıt, Konum kaynağı) | `tez/sim/bloklar/<slot>.yaml`: ne yapar, ne girer ve çıkar, seçenekler, ayarlar, metrikler, kodun yeri ve sahibi (arayüz okur; Vision'ın 6 kutusunun kartları Vision'da `config/bloklar/`). PX4 parametrelerinin açıklaması ve sınırları kartta değil, derlemenin `build/px4_sitl_default/parameters.json`'unda. Kart koddan geri kalmasın diye `sim_test` denetler (takip modunun `AF_*` adları için `AUTO_FOLLOW_MODULE_YAML=<module.yaml> sim_test`) |
| Sim kutularının canlı durumu | `sim_konum_paylas`, `sim_kutu_paylas`, `sim_kayit` ve insanın eklentisi (Rota kutusu: rota, bölüm, yüzde, yürünen satırın numarası ve metni, son rota isteğinin hatası) saniyede 2 kez `/auto_follow/sim_durum` topic'ine kendi kutularının durumunu yazar (JSON: ayarlar, son değerler, son 30 sn'nin metrikleri, uyarılar; arayüz okur). Terminalde görmek: `gz topic -e -t /auto_follow/sim_durum`. Konum hatasının modeli ayarlarla: `sim_konum_paylas --hata 3 --hata-suresi 60 --guncelleme 1 --hiz-gurultusu 0.03 --seed 7` (yazılmayanlar bu varsayılanlar) |
| Kodu değiştirdim, takip bozuldu mu? | `sim_regresyon`: üç kısa ekransız uçuş (yürüyen insan, koşan insan, güvenlik: kaybolma, susan zincir, stick), yaklaşık 2,5 dakika; depodaki referansla karşılaştırır ve tek sözle söyler: AYNI, DAHA İYİ, DAHA KÖTÜ, DEĞİŞTİ ya da BOZULDU. Önce `make px4_sitl` ve `sim_kur`; açık sim, QGroundControl ve arayüz kapalı olmalı. Algılama için `sim_regresyon --preset <ad>` (gerçek model, tek uçuş). `--ayar AF_K_FF=0.5` bir PX4 ayarını yalnız o testte dener. Davranışı bilerek değiştirdiysen `sim_regresyon --referans-yaz 6`, sonra `tez/sim/regresyon_referansi.json`'u commit et. Kayıtlar `~/auto-follow-kayitlar/regresyon/son/` (her testte yenilenir), sonuçların listesi yanındaki `sonuclar.txt`. Yalnız sim için söz söyler |
| Gerçek uçuşun özeti | `ucus_ozeti <log.ulg> [<oturum>.jsonl]`: Pixhawk'ın SD kartındaki ULog'dan ve istenirse Pi'deki `insan_tespiti`'nin tespit kaydından. Uçuş, mod geçişleri ve kimin değiştirdiği, AUTO FOLLOW'un ölçüleri, kayıpların ve reddedilen mesajların nedeni, Pi'nin insanı bulduğu kareler. Ekrana yazar; ULog'un yanına `<ad>_ozet.txt` ve `<ad>_ozet.json` koyar. ULog'dan çıkan ölçüler `sim_ozet`'inkiyle aynı hesaptır; insanın gerçek yeri bilinmediği için uzaklık ve yön takip modunun kestirimidir, IoU ve yanlış alarm yoktur. İki kaydın saati, ikisinde de bulunan yön vektörlerinden eşlenir; eşlenemezse Pi'nin sayıları bütün kaydındır ve özet bunu söyler |
| PX4 köprüsü (Takip modu ve Dron kutularının içi; yalnız simde) | Simi açtıktan sonra, Takeoff'tan önce ayrı bir terminalde `sim_px4_kopru` (Ctrl+C ile durur; PX4 kapanıp yeniden açılınca yenisine bağlanır). `--px4-yoksa-dur SN` ile PX4 bir kez görüldükten sonra SN sn çalışmazsa kendisi durur; arayüz kendi başlattığı yardımcılara (`sim_px4_kopru`, `sim_kutu_paylas`, `sim_konum_paylas`) bunu `AUTO_FOLLOW_PX4_YOKSA_DUR` ortam değişkeniyle verir, arayüz sim kapanmadan önce kapansa da arkada yardımcı kalmaz. PX4'ün ULog'unu, airframe'in `.post`'unun açtığı ek MAVLink bağlantısından (`kur.sh` kurar) canlı alır: takip modunun `auto_follow_status`'u dört adımına ayrılmış, eğim, açısal hız, istenen ve ölçülen hız, son 30 sn'nin metrikleri; saniyede 10 kez UDP 5613'e (arayüz okur). Arayüzün Follow Target isteğini UDP 5612'den PX4'e iletir. Olayları terminale ve kayıt sürerken denemenin `olaylar.txt`'sine yazar. Akışın her başlangıcı PX4'ün ULog dosyasında ~1,7 sn, her durması ~0,2 sn delik bırakır: Takeoff'tan (arm etmeden) önce açılınca uçuşun ULog'una düşmez. `sim_kayit` kaydediciyi yeniden başlatınca akışı ya PX4 kendisi yeniden başlatır (kaydın ULog'u ~1,7 sn geç başlar) ya da köprü 5 sn sonra yeniden ister (delik kaydın ilk saniyelerine düşer); `sim_ozet` ULog'un içindeki delikleri nedeniyle gösterir |
| Pixhawk 6C firmware | `make px4_fmu-v6c_default` |
| Gerçek araç airframe | `SYS_AUTOSTART = 4019` (Holybro X500 V2) |

Simülatör **Gazebo Harmonic**'tir (`gz_*` hedefleri). `gazebo-classic_*` hedefleri Ubuntu 24.04'te desteklenmez, kullanma.

## Geliştirme yöntemi

Simülasyon (`tez/sim/`), yapay zekâ destekli kodlama aracı Claude Code (Anthropic) ile geliştirildi: kodun büyük kısmını, ölçüm denemelerinin çoğunu ve belge taslaklarını bu araç hazırladı. Gereksinimler, tasarım kararları, kabul ve görsel değerlendirme bu bölümün sorumlusuna (m06) aittir.

## Agent OS v2.1.1 (Claude Code ile spec odaklı geliştirme)
Repoda kurulu: `agent-os/` (standartlar, bu repoya ait spec'ler) ve `.claude/` (komutlar + alt ajanlar).
Sürüm **v2.1.1**'de sabittir; v3'e geçilmeyecek. Komutlar Claude Code'da `/agent-os:` önekiyle görünür.

| Claude Code komutu | Ne yapar |
|---|---|
| `/agent-os:shape-spec` | Bir özelliği soru-cevapla şekillendirir |
| `/agent-os:write-spec` | Şekillenen özellikten spec yazar → `agent-os/specs/` |
| `/agent-os:create-tasks` | Spec'ten görev listesi çıkarır |
| `/agent-os:implement-tasks` | Görevleri uygular |
| `/agent-os:orchestrate-tasks` | Görevleri alt ajanlara dağıtarak uygular |

**Ürün planı ve ortak spec'ler çatı repodadır** (`../agent-os/product/`, `../agent-os/specs/`).
Bu repodaki komutlar ürün planını oradan okur; `/agent-os:plan-product` burada çalışmaz.
Çatı repo yoksa spec komutları durur ve kurulumu ister. Ayrıntılar: `../README.md`, `../CLAUDE.md`.

### Ekip kuralı: yol haritası
`../agent-os/product/roadmap.md`'yi **sadece repo sorumlusu** günceller (PR merge edildikten sonra).
Doğrulama ajanı roadmap'i düzenlemez; tamamlanan maddeleri doğrulama raporunda "önerilen" olarak listeler.

### Standartlar: `auto-follow-repo` profili
Ajanlara verilen standartlar projeye özel profillerden gelir. Profiller **çatı repodadır**: `../agent-os-profilleri/`
(`auto-follow`: PX4 C++ stili, modül yazımı, uORB/parametre, hata yönetimi, SITL testleri, Gazebo Harmonic, Pi Python kodu;
`auto-follow-repo`: bu repo, ürün planını `../agent-os/product/`'tan okur).

**Standart değiştirmek:** bu repodaki `agent-os/standards/` veya `.claude/` dosyalarını değil, çatıdaki profilleri düzenle, sonra (çatı klasöründe):
```bash
kurulum/install-agent-os.sh && kurulum/agent-os-derle.sh
```
> `project-install.sh --re-install` kullanma: `agent-os/specs/` klasörünü siler.
