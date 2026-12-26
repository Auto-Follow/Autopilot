# Sonuç: kod incelemesi ve uyum denetimi

## Kod incelemesi

15.12'deki incelemelerden sonra değişen her şey okundu (Autopilot `87b25fcd27`, Vision `1c1e75e` tabanından bu yana).

| # | Önem | Bulgu | Ne yapıldı |
|---|---|---|---|
| K1 | KÜÇÜK | `kutu_paylas.py`: insan bir kez saklandıktan sonra sim yeniden açılınca, yeni simde aynı saniyede kendiliğinden yeniden saklanıyordu. Ölçümü sessizce bozardı. | Düzeltildi (`a06e400f4d`), testi var |
| K2 | KÜÇÜK | `takip_olcumu.py`, `mod_acma.py`, `yeniden_bulma.py`: durdurma isteği iki kez gelince kapanış yarıda kesiliyor, PX4 ve Gazebo açık kalabiliyordu. | Düzeltildi (`85fb27ec29`), testi var |
| K3 | KÜÇÜK | Ad temizliği sekiz yorum satırını bozmuş (Vision). Davranışa etkisi yok. | Düzeltildi (Vision `491e631`) |
| K4 | KÜÇÜK | `mod_acma.py`: mod hiç açılmazsa neden yerine Python hata dökümü yazılıyor. Koşu yine sayılmıyor. | Not |
| K5 | KÜÇÜK | Ölçüm betiklerinde Ctrl+C tam yeni koşu açılırken gelirse o koşu açılmış olabilir. Çok nadir. | Not |

Vision zincirinde ve arayüzde davranış hatası bulunmadı.

## Uyum denetimi

Düzenek: `Follow/3_m06_Simulasyon/Deneme/2026-12-25-uyum-denetimi/betikler/`.

Bu bilgisayarda iki ekran kartı var. Düzeneğin 45 numaralı simleri işlemcinin içindeki zayıf kartta çizdi; tek başına koşarken bile RTF 0,72 çıktı. Terminalden açılan sim `~/.bashrc`'deki `DRI_PRIME=1` ile güçlü kartta çizer. U7 ve U8 güçlü kartta koştu.

### U1 açılış sırası

QGC'nin yerinde onun gibi davranan bir betik var (gerçek QGC denenmedi).

| Sıra | Sonuç |
|---|---|
| QGC, arayüz, sim ("Simi aç") | Geçti: kalkış, Follow Target, iniş |
| sim, QGC, yardımcılar, arayüz (hepsi terminalden) | Geçti |
| sim, arayüz, yardımcılar, QGC | Geçti |
| arayüz, QGC, sim, yardımcılar | Geçti |

### U2 bütün akış (tek oturumda)

Simi aç, kalkış, Follow Target, kayıt, rota, kaydı durdur; zincir (v02_onnx), active mode, AUTO FOLLOW, ikinci kayıt, iniş, özet, kaydın oynatılması, Simi kapat. Hepsi geçti, Olaylar'da hata satırı yok. RTF 0,5 dolayındaydı: aynı anda ikinci bir sim koşuyordu ve düzenek zayıf ekran kartında çiziyordu (aşağıda). Bu koşudan takip başarısı okunmaz.

### U3 ani ölüm (`kill -9`)

| Ölen | Sonuç |
|---|---|
| Ground truth, konum, köprü betikleri | Uçuş sürdü, Olaylar "durdu" dedi, yeniden başlatılınca bağlandı |
| QGC | Uçuş ve kayıt sürdü, Durum nedenini yazdı, açılınca bağlandı |
| Zincir (AUTO FOLLOW sırasında) | Dron 2,6 sn'de Hold'a geçti; zincir yeniden açılıp active oldu |
| Kayıt | **Hata, B1** (düzeltildi): Durum "kayıt yok" diyor, yeni kayıt başlıyor. Ölen denemenin dosyaları yerinde kalıyor |
| Arayüz (AUTO FOLLOW ve kayıt sürerken) | Uçuş, zincir ve kayıt sürdü. Yeniden açılan arayüz hepsini buldu, kaydı durdurdu, indirdi, simi kapattı |
| Gazebo | **Hata, B4** (düzeltildi): Durum "Gazebo aniden kapandı" diyor ve Simi kapat'ı veriyor; donmuş sim 28 sn'de kapandı, yeniden açıldı |
| PX4 | Gazebo, yardımcılar, zincir ve kayıt 8 sn içinde kendiliğinden kapandı; sim yeniden açıldı |

### U4 üç kez aç, uç, kaydet, kapat (arayüz hiç kapanmadan)

Üç tur da geçti. Her kapanıştan sonra yalnız QGC'nin yerindeki betik ve arayüz açık kaldı; portlar ve arayüzün açık dosya sayısı (42) ilk hâline döndü.

### U5 aynı programın ikinci kopyası (birincisi çalışırken)

| İkinci kopya | Sonuç |
|---|---|
| Arayüz, köprü, `sim_konum_paylas`, sim | Açılmadı, birincisi etkilenmedi. İlk üçü nedenini yazıyor |
| `sim_kutu_paylas` | Yan yana çalıştı, uçuş ve arayüz etkilenmedi |
| Vision zinciri (gölge) | Yan yana çalıştı, bkz. B8 |
| `sim_kayit` | Yan yana çalıştı, bkz. B7 |

### U6 portu başka program tutuyor

| Port | Sonuç |
|---|---|
| Arayüzün MAVLink portu | Durum söylüyor |
| Arayüzün zincir ve köprü portları | **Hata, B5** (düzeltildi) |
| `sim_konum_paylas` | Olaylar nedeniyle birlikte "başlatılamadı" diyor |
| Köprünün istek portu, zincirin ayar portu | Program çalışmayı sürdürüyor, nedenini günlüğüne yazıyor |
| Kaydın video portu | Kayıt sürüyor, video 0 kare; 5 sn sonra Kayıt kartında uyarı çıkıyor (koddan). Durum'da yok |

Bu denemede **B6** bulundu (düzeltildi).

### U7 uzun uçuş (34 dk), U8 yük

Follow Target ile 11 rota turu; v02_onnx zinciri active mode'da, kayıt ve üç yardımcı açık, Gazebo güçlü kartta.

| Ne | Sonuç |
|---|---|
| Çökme, kendiliğinden kapanma | Yok; bütün denetimler geçti, kapanışta geride süreç kalmadı |
| Sim hızı | Medyan 1,000. Yük yokken 85 dolayı okumanın 4'ü 0,99'un altında (en az 0,968) |
| Bellek | Arayüz, zincir, kayıt, köprü ve yardımcılar düz. Gazebo 20 dk düz kaldı (819 MB), kısa bir yavaşlamada 868, yük altında 1167 MB'ye çıkıp orada durdu: geri kalan alıcının kuyruğu, sınırı bağlantı başına ~310 MB |
| 32 dk'lık kayıt | 2,2 GB; durdurup özeti yazmak 40 sn |
| U8: 60 sn, 14 çekirdek dolu | Hiçbir şey kopmadı. RTF 0,76–0,86, algılama saniyede 12'den 2'ye indi; Durum "RTF 0,85" diye uyardı. Yük bitince 60 sn içinde eski hâline döndü |

### Bulgular

| # | Önem | Bulgu | Durum |
|---|---|---|---|
| B1 | ORTA | `sim_kayit` aniden ölürse (elektrik, bellek) `denemeler/aktif` bağı kalıyor. Arayüz bunu hep "kayıt sürüyor" sayıyor: yeni kayıt başlatılamıyor, Durdur "bulunamadı" diyor. Koda göre arayüzü yeniden açmak da çözmez; terminalden yeni `sim_kayit` bağı yeniler. | Düzeltildi (Vision `0db3ac5`), testi var |
| B2 | KÜÇÜK | Aynı durumda köprü, olaylarını ölen denemenin klasörüne yazmayı sürdürür (koddan). | Not |
| B3 | KÜÇÜK | Sim açılırken Olaylar'a boş yere "Simülasyon görünmüyor" düşebiliyordu: Gazebo dünyayı yüklerken 2 sn'den uzun susuyor. | Düzeltildi (Vision `3df48e6`), testi var |
| B4 | ORTA | Gazebo çökünce PX4 donup kalıyor. Durum "açılıyor olabilir" diyordu, ▶ kapalıydı ve Simi kapat çıkmıyordu: simi arayüzden kapatmanın yolu yoktu. | Düzeltildi (Vision `cd6380f`), testi var |
| B5 | KÜÇÜK | Zincirin (5610) ya da köprünün (5613) portu başka programdaysa arayüz susuyor, kartlar boş kalıyordu. | Düzeltildi (Vision `1ddda15`), testi var |
| B6 | ORTA | Dron yerdeyken başlatılan her kayıt sonuna kadar "PX4 ULog yazmıyor" diyordu, oysa ULog yazılıyordu: PX4 dosyayı 0,43 sn sonra açıyor, `sim_kayit` hemen soruyordu (12'de 12). | Düzeltildi (`7ac330668e`), testi var; canlıda 12'de 12 doğru |
| B7 | KÜÇÜK | Bir kayıt sürerken terminalden ikinci `sim_kayit` başlatılırsa zincirin kaydı ikincinin klasörüne geçiyor; birinci denemenin `algilama.csv` dosyası orada kesiliyor. Arayüzden ikinci kayıt başlatılamaz. | Not |
| B8 | KÜÇÜK | Terminalden ikinci bir zincir açılırsa arayüz ikisinin durumunu karıştırıyor (kare hızı 30 yerine 52 göründü). Zincir kendi terminalinde uyarıyor, arayüz söylemiyor. | Not |

## Testler (26.12)

- Sim: 1101 geçti. Bir test (`server.config`) yalnız çalışma klasöründe düşüyor, orada alt modül yok; ana kopyada geçiyor.
- Arayüz: 317 / 317. Zincir: 530 geçti, 2 atlandı. Biçim denetimleri temiz.

## Denenmedi

- Gerçek QGroundControl ile (sıra 12'de denenecek), ekrandaki pencereler, NVIDIA kart, zayıf bilgisayar.

## Kendin dene

1. Arayüzü aç: `~/Desktop/Projects/Auto-Follow/Vision/arayuz/build/auto-follow-arayuz`
2. ▶ ile simi aç. Dron yerdeyken Kayıt'ı başlat. Kayıt kartında "ULog yazmıyor" uyarısı çıkmamalı.
3. Başka bir terminalde Gazebo'yu öldür: `pkill -9 -f "gz sim"`
4. Durum kırmızı "Gazebo durdu" demeli. Oradaki Simi kapat'a bas; ~30 sn'de kapanmalı, sonra ▶ yeniden açmalı.
