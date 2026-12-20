# Adlandırma düzeni (Autopilot: sim, kayıt, komutlar)

Yol haritası maddesi 06. Vision'daki eşi: `2026-12-15-m20-adlandirma-duzeni`.

## Amaç

Simin ekranda, terminalde, kayıtta ve komutlarda kullandığı adlar tek düzene gelir. Bugün aynı şeyin birkaç adı var ("topic" / "konu", "ortanca" / "medyan"), bazı adlar kişi ya da çalışma sırasında kullanılan geçici addır ve simi ilk kez açan biri bunlardan anlam çıkaramaz.

## Kararlar

Ekip üyesi Ahmet Kazal'ın 14 ve 15 Aralık 2026 kararları. Yeni yazılan her metin ve ad da bunlara uyar.

| Konu | Karar |
|---|---|
| Uçuş terimleri | Hepsi QGroundControl'deki İngilizce adıyla: Takeoff, Land, Arm, Armed / Disarmed, Hold, Return, Altitude, Battery, heartbeat. Açıklama cümlesi Türkçe kalır. |
| Hitap | "sen": "Simi aç", "terminaldeki hatayı oku". Düğmelerde emir kökü. |
| Birimler | m/s, °/s; tek başına süre "sn" |
| İstatistik | "medyan"; 95. yüzdelik yerine açık cümle: "Ölçümlerin %95'i 24 ms'nin altında". Dar sütun başlığında "%95 sınırı", açıklaması ipucunda. |
| Gazebo ve PX4 kanalları | "topic" |
| Hazır ayar dosyaları | "preset" (dosya ve klasör adları değişmez) |
| Simülasyon / Gerçek uçuş seçicisi | "Ortam"; "mod" yalnız uçuş modu için kullanılır |
| Sekiz bloklu panel, çalışan program | "Pipeline", "Vision zinciri"; "boru" yerine "GStreamer hattı" |
| Blok kartındaki değişim satırı | "Değiştirince: …" |
| Kayıtlar sütunları | "Takip modu", "Takipten çıkış", "Yarı görünür kare %", "Kenara uzaklık" |
| AF_LOS | Bir ekranda ilk geçtiği yerde "hedef yönü (AF_LOS)", sonra AF_LOS |
| Pi'deki program | "Pi tespit programı (`insan_tespiti`)" |
| Üç boyutlu gösterge, değer bölümü | "Yönelim (3B)", "Değerler" |
| Büyük harf | Bölüm başlıkları büyük kalır; cümle içindeki büyük harfli vurgu kalkar |
| İnsanın hızı | Klavyede de rota panelindeki değerler: yürüyüş 1,4 m/s, koşu 3,5 m/s. Rota dosyalarının kendi hızları değişmez. |
| Rastgeleliğin tekrarı | Yazıda "tekrar numarası", seçenek `--seed` |
| Adsız kayıt | Klasör adının sonunda "_deneme" kalır |
| Gönderici yardımcılar | Ekranda işin adı, parantezde komut: "Konum gönderici (`sim_konum_paylas`)" |
| Kişi adları | Ekranda ve kayıtlı veride yok; kartın "Sorumlu" satırında kalır |

## Kabul ölçütleri

1. **Yazılar:** terminal iletileri, kartlar (`tez/sim/bloklar/`), `--help` metinleri, rapor ve tablo başlıkları, `TEZ_README.md` ve spec'ler kararlara uyar. Bir test, kullanılmayacak sözcükleri kullanıcıya görünen metinlerde arar; izinli istisnalar listededir. Test: `tez/sim/testler/test_gorunen_yazilar.py` (yasak liste, tek başına süre "s" deseni; istisnalar: kartın owner satırı, "Claude Code", `--tohum` seçeneği, `olaylar.txt` başlığındaki "t_sim [s]").
2. **Kayıtlı veri:** yeni kayıtlar yeni adlarla yazılır (`kurt_analizi` → `takip_analizi`; `makine` alanında bilgisayar adı yerine işlemci adı). Eski kayıtlar okunmaya devam eder. Varsayılan klasörler tireyle: `~/auto-follow-kayitlar`, `~/auto-follow-rotalar`, `~/auto-follow-bloklar`. Eski klasör varsa içindekiler görünmeye devam eder ve taşıma komutu bir kez söylenir; hiçbir dosya kendiliğinden taşınmaz.
3. **Komutlar:** `ozet` → `sim_ozet`, `karsilastir` → `sim_karsilastir`; seçenekler işini söyler (`--takip-analizi`, `--port`, `--video-portu`, `--seed`, `--hata-suresi`, `--kare-araligi`, `--px4-yoksa-dur`); ortam değişkenleri `AUTO_FOLLOW_` önekiyle (`INSAN_BOYU`, `KAMERA_BOYUTU` kalır). Ekibin ya da arayüzün kullandığı her eski ad bir etiket süresince çalışır ve yenisini söyler.
4. **İç adlar:** kod, test ve test verisi adlarında kişi adı ve geçici ad kalmaz. İnsan modelinin yürüyüş animasyonunu üreten araç `tez/sim/araclar/` altına gelir.
5. **Yorumlar:** kişi adı, çalışma sırasında kullanılan geçici adlar, kişisel klasör yolları, konuşma alıntıları çıkar; gerekçenin kendisi kalır. Davranış değişmez.

## Kapsam dışı

- PX4, MAVLink, Gazebo ve QGroundControl'ün kendi adları; AUTO FOLLOW modunun (m15) ve Pi programının (m08, m10) kodu ve adları.
- Spec klasörü adları, commit geçmişi, push edilmiş etiketler, rota adları, `duz_alan`, `x500_kamera_35`, `cmd_yon`.
- Ortak sim dalının yeni adı ve ekip kılavuzu: bir sonraki push'ta.

## Varsayımlar

- Arayüzle köprü arasındaki mesaj alanları (`yuvalar`, `metrikler`, `karar_yasi_ms`, `ortanca` …) değişmez; yalnız ekrandaki karşılığı değişir.
- İki repodaki 2. ve 3. ölçüt aynı gün birleşir; arayüz eski adı yazan bir Autopilot'la da çalışır.
