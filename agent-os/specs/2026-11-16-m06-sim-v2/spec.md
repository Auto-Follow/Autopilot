# Spec: m06 — Simülasyon kamerası ve hareketli insan (sim v2)

Yol haritası maddesi: **m06**. Dal: `ozellik/m06-sim-v2`. Durum: sim kuruldu ve denendi; panel ve gerçekçilik
(Aşama 3) sürüyor (23.11.2026).

Bu spec geriye dönük yazıldı: sim Adım 1–27'de parça parça kuruldu, kararlar ve ölçümler `tasks.md`'deki adım
günlüğünde. Bu belge bugünkü simi ve verilmiş kararları kısaca toplar; ayrıntı için ilgili adıma başvurur.
Kaynaklar: `planning/requirements.md` (Ahmet'in sözleri; bu spec onunla çelişirse o geçerlidir), `tasks.md`,
`panel.md`.

## Amaç

Gazebo Harmonic + PX4 SITL'de, gerçek drona benzeyen sabit kameralı bir X500 ve yalnız verilen komutlarla hareket
eden tek bir insan kurmak; böylece ekip algılama (m07–m12) ve takip (m13–m16) kodunu gerçek uçuştan önce simde,
gerçek değerlerle karşılaştırarak deneyebilsin.

## Kullanıcı hikâyeleri

- Simi kuran kişi (Ahmet) olarak, her parçasını bildiğim ve tek komutla açılan bir sim istiyorum; böylece ekip
  arkadaşlarım gibi tek tek deneme yapabileyim ve simi anlatabileyim.
- Algılama kodunu yazan kişi (Yusuf Ortatepe, m10) olarak, dronun kamerasından kare almak ve insanın gerçek yerini,
  görüntüdeki kutusunu ve gövde eksenindeki yönünü kayıttan okumak istiyorum; böylece kodumun hatasını ölçebileyim.
- Takip kodunu yazan kişi (Yusuf Kurt, m15) olarak, insanı bilinen bir rotada yürütmek ve PX4'e Pi'nin
  göndereceği biçimde hatasız bir yön mesajı almak istiyorum; böylece takip modumu görüntü işleme hazır olmadan
  deneyebileyim.

## Gereksinimler

**1. Kurulum, başlatma ve kodun düzeni**
- Sim PX4'ün kendi komutuyla, deponun kökünde açılır: `make px4_sitl gz_x500_kamera_35_duz_alan` (kamerasız:
  `gz_x500_duz_alan`). Özel başlatıcı ve kısayol yoktur (Adım 1, 8, 40). Kalkış ve iniş simin terminalindeki `pxh>`
  satırında PX4'ün kendi komutlarıyla: `commander takeoff` (`MIS_TAKEOFF_ALT` 9 m; QGC'nin Takeoff kaydırıcısı ~3 m'ye
  kaldırır) ve `commander land`. Sim Ctrl+C ile kapatılır; Ctrl+C PX4'ün başlattığı Gazebo'yu da kapatır. Terminal
  penceresi kapanırsa ya da çökerse Gazebo açık kalır (PX4'ün kendi davranışı): `pkill -INT -f "gz sim"` (Adım 40).
  Sim ayrı terminallerde açılır: birinde sim, gerekirse ayrı ayrı `sim_yon_paylas` ve `sim_konum_paylas` (ikisi
  PX4'ü kendisi bekler), bir başkasında öbür kısa komutlar. Tek pencere (tmux, Terminator, GNOME Terminal sekmeleri)
  denendi, bırakıldı; bkz. `tasks.md` Adım 31–36.
  `sim_px4_kopru`, `sim_kutu_paylas` ve `sim_konum_paylas` `--px4-yoksa-dur SN` alır (verilmezse varsayılanı
  `AUTO_FOLLOW_PX4_YOKSA_DUR` ortam değişkeni; arayüz 10 verir): betik kendi `GZ_PARTITION`'ındaki PX4'ü (köprü yalnız kendi
  `--px4` örneğini) bir kez gördükten sonra PX4 SN sn çalışmazsa Ctrl+C almış gibi durur (son satırı aynı, çıkış kodu 0).
  Seçenek yoksa eskisi gibi yeni PX4'ü bekler (köprünün "PX4 yeniden başladı" karşılaması). Bkz. `tasks.md` 08–12.12.
- Bütün sim dosyaları `tez/sim/` altındadır; alt klasör adları PX4'ünkiyle aynıdır (`worlds/`, `models/`,
  `airframes/`, `plugins/`). PX4'ün kilitli klasörlerine commit edilen dosya yoktur.
- `tez/sim/kur.sh` dünyaları, modelleri ve airframe'leri PX4'e tanıtır (PX4'ün klasörlerine kısayol koyar ve onları
  git'in `info/exclude` dosyasına yazar), eklentiyi derler ve PX4 derleme ayarını yeniler. PX4 bir kez derlendikten
  (`make px4_sitl`) sonra ve her `git pull`'dan sonra çalıştırılır. PX4 derlenmemişse hiçbir şey yapmadan `HATA` yazıp
  1 ile durur; aynı adlı gerçek PX4 dosyasına dokunmaz (`ATLANDI`); `tez/sim`'i gösteren bozuk kısayolları siler
  (Adım 26).
- Kısa komutlar (`tez/sim/komutlar/`, Adım 30, 31, 34, 36, 40): `kur.sh` onları `~/.local/bin`'e kısayol olarak
  koyar (Ubuntu'nun `~/.profile`'ı o klasörü PATH'e ekler); her terminalde, her klasörden çalışırlar ve `--help` ile
  ne yaptıklarını Türkçe söylerler. Yanlış girdide ve sim kapalıyken Türkçe hata ve 1. Yalnız standart yolu uzun olan
  işler için vardır: PX4'ün kendi kısa komutu olan işlerin (simi açmak, kalkış, iniş) kısayolu yoktur (Adım 40).
  Adları alt çizgilidir ve Türkçe harf içermez (`sim_rota takip_testi`; rota, bölüm, make hedefi ve parametre adları
  gibi); PX4'e bir değer paylaşanlar betiklerinin adını taşır (`sim_yon_paylas`, `sim_konum_paylas`). Eski adların
  (Adım 47'den önceki) takma adı yoktur; depoda geçmediklerini `tez/sim/testler/test_eski_adlar.py` denetler (Adım 47).

  | Kısa komut | Ne yapar |
  |---|---|
  | `sim_rota <rota> [bölüm]` | `rota.py` (Adım 54): rota depodan, `~/auto-follow-rotalar/<ad>.txt`'den ya da dosyanın yolundan; önce dosyayı denetler (HATA'da göndermez, uyarıları yazar), sonra simin açık olduğunu; `/model/insan/rota`'ya `"<rota> [bölüm]"` (kendi dosyası tam yoluyla). `sim_rota --denetle <rota> [--json]`: sim açmadan denetim (gereksinim 15) |
  | `sim_dur` | `/model/insan/cmd_vel`'e sıfır hız: eklenti rotayı keser, insan adımını bitirip durur (`cmd_yon`'un sıfırı rotaya dokunmaz); önce simin açık olduğunu denetler |
  | `sim_kare`, `sim_konum_paylas`, `sim_yon_paylas` | `kamera_karesi.py` (`.venv-tez` ile), `konum_paylas.py`, `yon_paylas.py` |
  | `sim_kayit [ad]` | `kayit.py`: açık simin bir denemesini `~/auto-follow-kayitlar/denemeler/<tarih>_<saat>_<ad>/` klasörüne kaydeder; Ctrl+C ile durur, özeti yazar (`.venv-tez` ile, `analiz_python.sh`) |
  | `sim_ozet [deneme]` | `ozet.py`: bir denemenin özeti (verilmezse en yenisi) |
  | `sim_karsilastir [deneme] [deneme]` | `karsilastir.py`: iki (en çok üç) denemenin raporu, grafikleri, yan yana videosu, PlotJuggler düzeni (verilmezse en yeni iki) |
  | `sim_kutu_paylas` | `kutu_paylas.py`: insanın kameradaki gerçek kutusunu her karede `/model/insan/kutu`'da yayınlar (Vision zincirinin kusursuz kutusu, m12) |
  | `sim_test` | `tez/sim/testler/calistir.sh` (pytest) |
  | `sim_kur` | `tez/sim/kur.sh` (her `git pull`'dan sonra); ilk kurulumda yoktur, `kur.sh` bir kez uzun yoluyla çalıştırılır. `sim_kur --denetle [--json]`: kurulum denetimi, hiçbir şeyi değiştirmez (gereksinim 15) |

  `kur.sh` `~/.local/bin`'de aynı adlı dosyaya ya da başka yeri gösteren kısayola dokunmaz (`ATLANDI`); bir
  `tez/sim/komutlar` klasörünü gösteren kırık kısayolları siler; derleme denetiminden sonra çalışır (derleme yokken
  yine hiçbir şey yapmaz).
- Simin davranışını değiştiren her ayar git'teki bir dosyadan gelir; kimsenin bilgisayarında farklı yerel ayar
  olmaz (Adım 9).
- Betiklerin paylaştığı adlar (dünya, dron, `insan_izle`, actor), insanın ölçüleri, topic adları ve kamera hesabı tek
  yerdedir: `tez/sim/sim_ortak.py` (Adım 27). Python kodunda tip ipuçları vardır; `ruff` ayarı `tez/sim/ruff.toml`;
  simsiz testler `tez/sim/testler/` (pytest, 286 test; `sim_test`).

**2. Dünya `duz_alan`** (`tez/sim/worlds/duz_alan.sdf`)
- PX4'ün `default.sdf`'inin kopyası; farklar: dünya adı, açık mavi gökyüzü, `zemin` modeli, `insan` actor'ü (Gazebo'nun
  hareket eden insan nesnesi) ve `insan_izle` modeli (Adım 1, 2, 3, 5, 24). Fizik 250 Hz, gerçek zaman çarpanı 1.
- `insan_izle`: görünmez, boş bir model; eklenti onu her adımda insanın yerine taşır. Gazebo penceresinde insanı
  izlemek için Entity Tree'de `insan_izle` → Follow (Gazebo menüsü actor'lerde Follow sunmaz; Adım 5).
- Dünyanın sıfır noktası PX4'ün varsayılan konumu (enlem 47.397971, boylam 8.546164); dron (0, 0)'dan kalkar ve
  başta doğuya bakar.

**3. Zemin** (`tez/sim/models/zemin/`, `tez/sim/zemin_uret.py`)
- Eski simin zemin tarifi (ağaçsız): dört CC0 fotoğraf (sık çim, açık çim, aşınmış çim, toprak) rastgele
  desenlerle karıştırılır; `takip_testi` rotasının geçtiği yerde 3,2 m genişliğinde, kenarı düzensiz toprak yol
  (Adım 24).
- Rotanın çevresindeki 120 m × 120 m: 25 parça (24 m, 2048 × 2048 piksel); dışı 48 m'de bir tekrarlanan tek resim.
  Üstünde durulan düzlem PX4'ün `ground_plane`'idir.
- Üretilen resimler depoda durur (~40 MB); kimse kendi bilgisayarında üretmez. Rota değişirse
  `python3 tez/sim/zemin_uret.py <gercek_degerler kaydı>` ile yeniden üretilir (~4 dk; NumPy ve Pillow yalnız
  üreten kişide gerekir, sürümleri `tez/env/VERSIONS.md`'de). Yol yalnız kaydın `takip_testi` satırlarından çizilir;
  modelin adı çıktı klasörünün adıdır. Adımlar ve kaynaklar `models/zemin/KAYNAK.md`'de.

**4. İnsan** (`tez/sim/models/insan/`, dünyada `<actor name="insan">`)
- Sahnede **tek bir insan**; kendi başına hareket etmez, yalnız komutları uygular (requirements.md).
- Eski simdeki insanın aynısı: Gazebo Fuel "actor" (Mingfei, CC BY 4.0), düzeltilmiş hareketler `stand_adjusted.dae`,
  `walk_adjusted.dae`, `run_adjusted.dae` (ayak kayması ve zemine gömülme giderildi). Dosyalardaki insan 1,716 m'dir; boy sim
  açılırken seçilir: `INSAN_BOYU=1.85 make px4_sitl gz_x500_kamera_35_duz_alan` (1,50–2,00 m, nokta ya da virgül;
  yazılmazsa 1,72 m, herkeste aynı; geçersiz değerde simin terminalinde Türkçe uyarı ve 1,72 m). Gazebo insanın
  yerini kalçasından bildirir; kalça ayak tabanından 1,0 m × (boy / 1,716) yukarıdadır. Kaynak ve değişiklikler
  `models/insan/KAYNAK.md`'de (Adım 3, 7, 44).

**5. `InsanHareket` eklentisi** (`tez/sim/plugins/insan_hareket/`, C++)
- İnsanı her fizik adımında komuta göre ilerletir; bacak hareketini yürünen yola bağlar (basan ayak kaymaz).
  Hareket gerçek insan gibidir: hızlanma/yavaşlama, 2,1 m/s üstü koşu (1,9 altı yürüme), hızlıyken yumuşak dönüş,
  yerinde dönüş, adımını bitirip durma; en yüksek hız 6 m/s. Sayıların hepsi `InsanHareket.cpp`'nin başında
  adlarıyla durur (Adım 4, 6, 7, 20, 21).
- NaN ya da sonsuz sayı içeren komutlar atılır ve terminale seyrek bir hata satırı yazılır (Adım 26).
- Boy (Adım 44): `Configure`'da, simin ilk adımından önce `INSAN_BOYU`'nu okur; actor'ün dört dosyasının
  (görünüş + üç hareket) `<unit meter>` satırı ölçekle çarpılmış kopyalarını `~/.cache/auto_follow/insan_boyu/
  <mm>_<iz>/` altına yazar (önce başka adla, sonra tek adımda yeniden adlandırarak; depoya dosya girmez) ve actor'ü
  kendi SDF öğesinden bu dosya adlarıyla yeniden kurar. Ölçek eklentinin üye değişkenidir; kalça hızları ve kalça
  yüksekliği onunla çarpılır (ayak kaymaz). Kopyalar yazılamazsa dosyalardaki insan (1,716 m) açılır ve söylenir.
  Açık simde boy değişmez (gz-sim 8 açık dünyadan actor silemiyor).
- Topic'ler (Gazebo'da adı olan mesaj kanalları; `<actor adı>` = `insan`):

  | Topic | Mesaj | İçerik |
  |---|---|---|
  | `/model/insan/cmd_vel` | `gz.msgs.Twist` (giriş) | `linear.x` ileri hız [m/s] (eksi 0 sayılır), `angular.z` dönüş hızı [rad/s, sola +]. Gazebo'nun standart davranışı: son komut yeni komut gelene dek geçerlidir, zaman aşımı yok (K3). Rotayı keser (Adım 6) |
  | `/model/insan/cmd_yon` | `gz.msgs.CmdVel2D` (giriş) | `velocity` [m/s], `theta` dünyada gidilecek yön [rad; 0 = doğu, sola +]. Hep yüzü yöne bakarak yürür; 0,5 s (gerçek zaman) yeni komut gelmezse ya da hız 0 ise durur. Rotayı keser (Adım 21) |
  | `/model/insan/rota` | `gz.msgs.StringMsg` (giriş) | `"<rota>"` ya da `"<rota> <bölüm>"`: rotayı baştan ya da o bölümden başlatır; rota yürürken gelirse o bölüme geçer (Adım 10). İnsan önce rotanın ya da bölümün başladığı noktaya koşar, durur, sonra başlar (K10) |
  | `/model/insan/bolum` | `gz.msgs.StringMsg` (çıkış) | `"<rota> <bölüm> %<yüzde>"`, başlangıç noktasına giderken `"<rota> <bölüm> başına gidiyor"` (K10) ya da `"rota yok"`; bölüm değişince hemen, ayrıca sim saatiyle saniyede bir (Adım 17) |
  | `/model/insan/boy` | `gz.msgs.Double` (çıkış) | insanın boyu [m]; gerçek zamanla saniyede bir, sim duraklatılmışken de (Adım 44) |

**6. Rota dosyaları** (`tez/sim/models/insan/rotalar/*.txt`)
- Satırlar (rota komutları): `git <x> <y> <hız>`, `don <derece> [<derece/sn>]` (+ sola, varsayılan 90),
  `bekle <saniye>`, `bolum <ad>`; `#` ile başlayan satır nottur. x doğu, y kuzey [m]. Ardışık `git` satırlarında insan
  durmadan kavisle döner (Adım 10). Her satırın eklentinin kurallarına uyduğunu `test_rotalar.py` denetler.
- Rota komutları sim saatine göre yürür: aynı dosya her denemede aynı yolu verir.
- Rota ya da bölüm başlatılınca insan önce onun başladığı noktaya gider (geçiş, K10): bir önceki `git` satırının
  noktası, ilk bölümde kendi ilk `git` noktası. Bu yüzden rotanın yüzdesi ve toplam süresi insanın nerede durduğuna
  bağlı değildir.
- `model_testi` (algılama için; dron 9 m'de havada dururken; ~2 dk 11 sn): `yaklas`, `capraz`, `gecisler`,
  `sinirlar` (kenarlardan kısmen ve tamamen çıkıp girme). Bölümler ve duraklar: Adım 11, 15.
- `takip_testi` (takip için; ~2 dk 43 sn, 336 m): `yerinde`, `duz`, `dur_kalk`, `donus`, `slalom`, `daire`,
  `geri`; her bölüm tek bir şeyi dener, durarak başlar ve biter (Adım 12).

**7. Kameralı dron `x500_kamera_35` ve airframe `22001_gz_x500_kamera_35`**
- requirements.md'deki değişmeyen kararlar: kamera 35° aşağı bakar, uçuş yüksekliği 9 m, dron insanın 12,9 m
  gerisinde durur. Takip uzaklığı Yusuf Kurt'un m15 tanımıyla ölçülür: hedefte izlenen nokta yerden 1,0 m
  (`AF_TGT_HGT`), açı 35° → 9 m'de (9 − 1,0) / tan 35° = 11,4 m yatay; 12,9 m görüntünün ortasının yere değdiği yerdir
  (ayaklar). requirements.md'deki not ve K6.
- PX4'ün x500'ü + sabit kamera, PX4'ün `x500_mono_cam`'i ile aynı biçimde. Gövde resmi 180° çevrildi (gerçek
  dronda kamera sarı tutucu tarafında, GPS ve uzun raylar arkada); motorlar, sensörler, kütle aynı (Adım 8).
- Kamera (Raspberry Pi Camera Module 3, standart lens): 35° aşağı, gimbal (kamerayı dengede tutan döner tutucu) yok;
  yatay görüş 66° (1.151917 rad); 2304 × 1296, 30 kare/sn; gövde merkezinin 9 cm önü, 3,5 cm altı. Kendi bildirdiği
  değerler: fx = fy = 1773.925, cx 1152, cy 648, bozulma yok (Adım 8, 16).
- Görüntü topic'i `/world/duz_alan/model/x500_kamera_35_0/link/camera_link/sensor/imager/image`, yanında
  `.../camera_info`. PX4'ün `GstCameraSystem` eklentisi aynı görüntüyü H.264 (sıkıştırılmış görüntü yayını) olarak
  UDP 5600'e (QGC) yollar.
- Airframe PX4'ün x500 ayarlarını yükler (`4001_gz_x500`, PX4'ün 4010'u gibi) ve şunları ekler:
  `MIS_TAKEOFF_ALT 9`; Follow Target için `FLW_TGT_HT 9`, `FLW_TGT_DST 11.4` (K6), `FLW_TGT_MAX_VEL 2`;
  takipte hız ve eğim sınırı `MPC_XY_VEL_MAX 5`, `MPC_TILTMAX_AIR 30` (+ `MPC_VEL_MANUAL 5`, PX4'ün uyarısı çıkmasın;
  Adım 55: iki takip modunda da yalnız bu iki sınır etkili, `MPC_ACC_HOR`/`MPC_JERK_AUTO` etkisiz);
  `GST_REGISTRY_FORK=no` (terminaldeki `Interrupted system call` / IMU zaman hatalarını giderir) (Adım 9, 18, 26, 55).

**8. Gerçek değerler kaydı ve kamera karesi**
- `tez/sim/gercek_degerler.py`: sim açıkken her konum mesajında bir satır (~50 satır/sn) CSV yazar; varsayılan
  `~/auto-follow-kayitlar/kayit_<tarih>_<saat>.csv` (kayıtlar repoya girmez). Ctrl+C ile durur, özet yazar. Kamera
  değerlerini ve kameranın yerini simden okur (`camera_info`, `pose/info`) (Adım 14, 17). `--cikti-dosyasi` var olan bir
  dosyayı silmez (hata ve 1); sim yeniden başlayınca uyarıp özet yazar ve kapanır (Adım 26).
- 38 sütun: `t` (sim saati); insan `person_x/y/z` (ayak tabanı), `person_yaw`, `person_speed`, `person_height`
  (eklentinin duyurduğu boy, Adım 44); dron `drone_x/y/z`
  (`base_link`), `drone_roll/pitch/yaw`, `drone_qw/qx/qy/qz`, `drone_speed`; `camera_x/y/z`; `ground_distance`,
  `range`, `bearing`, `elevation`; `los_x/y/z`; `center_u/v`, `box_u_min/v_min/u_max/v_max`; `visible`; `route`,
  `section`, `progress`. Anlamları betikteki sütun tablosunda (`COLUMNS`) ve Adım 14'teki tabloda. Boy bilinmeden
  satır yazılmaz; 3 sn içinde duyurulmazsa (eski eklenti) 1,72 m alınır ve uyarı yazılır. `sim_yon_paylas` ve
  `sim_konum_paylas` da boyu aynı yoldan alır (`sim_ortak.HeightListener`).
- Kameranın insandan ne gördüğünü tek işlev hesaplar: `seen_by_camera` (`tez/sim/sim_ortak.py`);
  `gercek_degerler.py` ve `yon_paylas.py` onu kullanır (Adım 22, 27).
- `tez/sim/kamera_karesi.py` (`.venv-tez` Python'u, OpenCV + NumPy): kameradan bir kare alır,
  `~/auto-follow-kayitlar/kare_<sim saati>.png` yazar (aynı ad varsa `_2`, `_3`; kaydedemezse hata ve 1). Algılama
  yapmaz; görüntünün koda ulaştığının örneğidir (Adım 16, 26).
- `tez/sim/kutu_paylas.py` (`sim_kutu_paylas`): insanın kamera karesindeki **gerçek** kutusu, hatasız bir algılayıcının
  bulacağı kutu (m12'nin "kusursuz kutu" algılayıcısı için; A1). Her kamera karesinde bir `gz.msgs.Float_V`, konu
  `/model/insan/kutu` (Adım 46):
  - `header.stamp`: karenin sim saati, karenin kendi damgası (nanosaniyesine dek); zincir kutuyu karesiyle bu
    damgayla eşler.
  - `data`: `[u_min, v_min, u_max, v_max, görünen, los_x, los_y, los_z]`: insanın kutusu [px; u soldan, v üstten],
    görüntüye kırpılmamış (kenarı aşabilir), insanın görüntüde kalan payı (0 … 1) ve ground truth yönü (kameradan
    insanın ortasına birim yön, PX4 gövde ekseninde; gereksinim 12, Adım 49). İnsanın bir parçası kameranın
    arkasındaysa boş (`[]`). Adım 49'dan önce yalnız ilk 5 değer vardı; ilk 5 değer aynı kaldı.
    Sayılar float32'dir (`Float_V`; göreli yuvarlama ≤ 6e-8). İnsan kameranın düzlemine yaklaştıkça kutu çok büyür
    (ölçümde 308474 px'e dek, görünen 0): kullanan kod kutuyu görüntüye kırpar (m12 öyle yapıyor).
  - Kutu `sim_yon_paylas`'ınkiyle aynıdır: ikisi de `seen_by_camera`'yı aynı karenin aynı konumlarıyla çağırır. Konum,
    karenin damgasından geç olmayan en yeni poz mesajınınkidir (`places_of_frame`, `sim_ortak.py`; poz 50/sn, kare
    30/sn); varış sırası değil damga belirler (Adım 46c).
  - Kareyi `camera_info`'dan öğrenir (Gazebo onu her karede, görüntüyle aynı damgayla yollar); görüntüyü (2304 ×
    1296) dinlemez: dinlemek simi yavaşlatır.
  - İnsanın boyunu eklentiden alır (`INSAN_BOYU`); boy bilinmeden kutu yayınlanmaz (bir saniyede gelir; 3 sn
    gelmezse 1,72 m alınır ve söylenir). Terminalde saniyede bir Türkçe durum satırı; Ctrl+C, `kill -INT`, `kill
    -TERM` ile durur ve kaç mesaj yayınladığını yazar.
  - `sim_yon_paylas`'ın parçası değil, ayrı betik: kutu, yönü zincirin kendisi PX4'e gönderirken (`sim_yon_paylas` kapalıyken) de
    gerekir. Seçenekleri `sim_yon_paylas`'ınkiyle aynı (`--dron`, `--insan`, `--dunya`).

**9. PX4'e paylaşan betikler**
- `tez/sim/konum_paylas.py`: insanın konumunu bir telefonun GPS'i gibi bozup `FOLLOW_TARGET` ile yollar (QGC
  çalıştıran telefonun konum paylaşmasıyla aynı); PX4'ün Follow Target modu için karşılaştırma ölçütü. 4 mesaj/sn,
  1 yeni konum/sn, yavaş kayan ~3 m hata (`--hata`, `--seed`); 0,3 m/s altında hız yollanmaz. Bağlantı
  `udpin:127.0.0.1:14030`: PX4'ün onboard payload bağlantısı (SITL'in araçtaki ek bir cihaz için açtığı ikinci
  MAVLink bağlantısı; `-i 1` ile açılan ikinci PX4'te 14031) (Adım 18, 19, 26; K1).
- `tez/sim/yon_paylas.py`: kameradan insana giden **gerçek** yönü, Pi'nin göndereceği biçimde yollar
  (hatasız bir görüntü işleme kodunun göndereceği şey). Bağlantı `udpin:127.0.0.1:14540` (ekip standardında Pi
  kodunun portu, `agent-os/standards/python/companion.md`). Her kamera karesinde bir MAVLink 2 `DEBUG_FLOAT_ARRAY`,
  adı `AF_LOS` (Adım 22):
  - `data[0..2]`: kameradan insanın ortasına birim yön, PX4 gövde ekseninde (ileri, sağ, aşağı). Kameranın eğimi
    içindedir; yön dronun gövdesine göredir: dronun eğimi değişince yön de onunla değişir (yere paralel eksene
    çevrilmez).
  - `data[3]` gecikme [ms] (Yusuf Kurt'un kodunda `INPUT_AGE`, mesajın 4. sayısı): yönün doğru olduğu andan
    gönderime geçen sim süresi; Gazebo'nun sim saatinden (`/world/<dunya>/clock`) hesaplanır (Adım 26). Kurt'un
    `auto_follow status` çıktısındaki `latency` ayrı bir değerdir: bu gecikme + mesajın PX4'e varma süresi.
  - Saate yalnız dünya açıkken (Gazebo onu yayınlarken) abone olur; dünya kapanınca bırakır, yeniden açılınca yine
    abone olur. Bu yüzden PX4'ten önce de başlatılabilir; PX4'ün Gazebo'yu açmasını engellemez (Adım 33).
  - `data[4]` sıra numarası (1, 2, 3 …), `data[5]` hedef var 1 / yok 0; kalan 52 alan 0. `time_usec` yönün doğru
    olduğu sim anıdır (PX4 kullanmaz).
  - İnsanın yarısından azı görüntüdeyse "hedef yok" ve son geçerli yön gider (hiç görülmediyse 1, 0, 0); NaN
    gönderilmez.
  - Seçenekler: `--gecikme <ms>`, `--kare-araligi <N>`, `--gorunen <oran>`; aralık dışındaki değerde hata verir (Adım 26).
- İki betik ayrı portlarda olduğu için birlikte ve herhangi bir sırayla başlatılabilir. İkisi de `kill -INT` /
  `kill -TERM` ile Ctrl+C gibi durur.

**10. Sim paneli** (yalnız tasarım; kod yok)
- Takibe özel, tek pencereden izleme ve yönetme: kamera, 12 gösterge, üstten görünüm, olaylar, rota (rota, bölüm, hız
  çarpanı), kalıplar, insanı klavyeyle yönetme (`cmd_yon`), kayıt ve özet. QGC'nin ve Gazebo penceresinin yerini
  almaz; panel kapalıyken sim aynen çalışır.
- Yerel pencere (Qt Quick, C++ + QML; Qt 5.15.13, sürümü `VERSIONS.md`'de), tarayıcı sayfası değil; asla kasmaz,
  hızı ölçülerek kanıtlanır.
- Yeni hesap getirmez; simde zaten olanı gösterir. Tasarımın tamamı, kabul ölçütleri ve yapım sırası `panel.md`'de;
  her parça ayrı konuşulup onaylanır.

**11. Deneme kaydı ve karşılaştırma** (Adım 45; tasarım belgesi Bölüm 7, karar K5)
- Klasör adları 23.12.2026'da tireli oldu; `~/auto_follow_kayitlar/denemeler` ve `~/auto_follow_rotalar` okunmaya devam
  eder, oraya yazılmaz, hiçbir dosya kendiliğinden taşınmaz (`sim_kayit` yeni klasörü açarken taşıma komutunu söyler).
- Her deneme repo dışında tek klasör: `~/auto-follow-kayitlar/denemeler/<YYYY-MM-DD>_<HH-MM-SS>_<ad>/`
  (`deneme_klasoru.py`). İçindeki adlar her denemede aynı: `deneme.yaml` (deneme kartı: commit'ler, bloklar,
  takipçinin PX4 parametreleri ve varsayılandan farklı olanlar, rota, insan boyu, kamera, Vision zincirinin modeli ve
  sha256'sı için yer), `px4.ulg`, `gercek_degerler.csv`, `kamera.mkv` + `kamera_kareler.csv`, `olaylar.txt`,
  `gazebo_kaydi.yaml` + `gazebo/state.tlog`, `terminal/`; `ozet.py` yazar: `ozet.json`, `ozet.txt`, `<ad>.csv`.
  Vision zinciri (m12) aynı klasöre `algilama.csv`, `af_los.csv`, `tarif.yaml` yazarsa okunur (sözleşme: Varsayımlar).
- `sim_kayit` (`kayit.py`): açık PX4'ü `/proc`'tan bulur (birden çoksa `--px4 <örnek>`); PX4'ün kaydedicisini
  `logger stop` + `logger start` (rc.logging'in seçenekleriyle) + `logger on` ile yeniden başlatır: ULog denemeyle
  başlar. Follow Target'ın tahmincisi (`follow_target_estimator`, `follow_target_status`) yalnız mod çalışırken
  yayındadır ve kaydedici isteğe bağlı bir konuyu yalnız açılırken varsa alır (`logged_topics.cpp:70-72, 463`): kayıt
  bu konuları 2 sn'de bir arar (`px4-listener`), görünce kaydediciyi bir kez daha yeniden başlatır; deneme o andan
  sonrası için `px4_2.ulg`'yi de alır, `sim_ozet` ikisini konu konu birleştirir. `gercek_degerler.py`'yi ve
  `kamera_kaydi.py`'yi başlatır (ayrı süreç grubu; kayıt ölürse onlar da durur), Gazebo'nun söylediklerini (rota komutu,
  bölüm, `cmd_vel`, `/model/insan/boy`) sim saatiyle `olaylar.txt`'ye yazar. Ctrl+C'de (`kill -TERM` ve terminal penceresi kapanınca da; ekrana yazamazsa yazdıklarını `terminal/sim_kayit.txt`'ye yazar ve kapanışı bitirir, Adım 53): kaydediciyi yeniden başlatır
  (ULog kapanır), ULog'u klasöre sabit bağlantıyla koyar, ULog'daki olayları (ARM, mod, komut, parametre, uyarı) ekler,
  oturumun Gazebo kaydına başvurur, kartı bitirir, `sim_ozet`'i çalıştırır. Kayıt sürerken
  `~/auto-follow-kayitlar/denemeler/aktif` o klasörü gösterir (Vision zincirinin `--kayit`'i için). Denemeler 20 GB'ı
  geçince uyarır; hiçbir şeyi kendiliğinden silmez.
- `kamera_kaydi.py`, varsayılan `--video yayin`: PX4'ün GstCameraSystem'i kamerayı QGroundControl için zaten H.264'e
  kodluyor (tam boy 2304×1296, x264 quantizer 20, RTP/UDP 5600); kayıt bu yayını yeniden kodlamadan `kamera.mkv`'ye
  alır (GStreamer: `udpsrc`, `rtph264depay`, `h264parse`, `matroskamux`; ilk anahtar kareden başlar). Bunun için
  `duz_alan.sdf` yayını loopback'in yayın adresine (`127.255.255.255`) yollar: 127.0.0.1'e giden UDP'yi yalnız son
  bağlanan soket alır (kayıt QGC'nin görüntüsünü alırdı), yayın adresine gideni kapıdaki her soket alır (sınandı).
  GstCameraSystem Gazebo'nun her karesini bir kez yollar ve kare tekrarlamaz (`videorate` drop-only, en çok 30
  kare/duvar-sn: `GstCameraSystem.cpp:260-264`); yayının kare hızı Gazebo kamerasınınki (ölçüm: 30,3 kare/sim-sn,
  RTF 0,92'de de; duvar saatinde RTF × 30,3), duvar saatinde 30 değil (Adım 53). Kayıt n. kareyi videonun n/30.
  saniyesine koyar; karenin zamanı `kamera_kareler.csv`'nin `t_sim`'idir: karenin geldiği andaki sim saati (kaydın
  saati bayatsa duvar saatiyle ileri kestirilmiş, Adım 53), görüntünün anı `t_sim` − yayın gecikmesi (Gazebo
  damgasından ortanca 60 ms geç, kartta). Videonun saniyesi bu yüzden sim saniyesi değildir: kareyi zamana koyan her
  okuyucu `t_sim`'i kullanır. Kodlama H.264 High 4:4:4 Predictive (`yuv444p`), yazılımla çözülür (~1 çekirdek:
  122 sn'lik video 47,6 sn'de, %219 çekirdekle). `--video 720p | 1080p | tam`: eski yol
  (Gazebo'nun her karesi yeniden libx264; sim yavaşlar, Adım 45m'nin ölçümleri; geç gelen kare bir öncekinin kopyasıyla
  doldurulur, `kopya` 1); `--video yok`.
- `duz_alan.sdf` Gazebo oturumunu kaydeder (LogRecord; `record_path` yok: her oturum `~/.gz/sim/log/<tarih saat>/`).
  Dron uçarken ~19 MB/sim-dk: her fizik adımında (250 Hz) değişen 9 varlık (dron gövdesi, 4 pervane ve eklemleri,
  insan), ileti başına ~1,3 KB; `<record_period>` gz-sim 8.15'te bu konuyu seyreltmedi (denendi, 27.11).
  Dünyada kendi sistemi olunca Gazebo `server.config`'in sistemlerini yüklemediği için (gz-sim 8.15
  `SimulationRunner.cc:1762-1770`) PX4 v1.17.0'ın `server.config`'indeki 13 sistem dünyaya aynen yazıldı; test
  ikisinin aynı kaldığını denetler.
- Airframe 22001: `SDLOG_MODE 0` (ULog yalnız arm–disarm arası).
- `sim_ozet` (k1 prototipinden; sayıları k1'inkiyle aynı): rota ve 7 bölüm için gerçek değerlerden ölçümler, mod
  geçişleri ve takipten düşüşün nedeni (yer istasyonunun mod komutundan hemen sonra = elle; rota bittikten sonra;
  yoksa kayıp), ULog'dan AUTO FOLLOW (`auto_follow_status`) ya da Follow Target (`follow_target_estimator`) ölçümleri,
  saat denetimi, varsa video ve Vision kayıtları. Ölçümdür; eşik m01'in işi.
- `sim_karsilastir`: Δ'lı tablo, sonuç cümleleri, yalnız farklı ayarlar, zaman ve bölüm grafikleri, tek sayfa
  `rapor.html` / `rapor.pdf` (Chrome varsa), bütün ölçümler yan yana `karsilastirma.csv`, iki tabloyu kendisi yükleyen
  PlotJuggler 3.17.2 düzeni (`-n -l plotjuggler_karsilastir.xml`), iki `kamera.mkv`'yi rotaların başından 5 s önceden
  yan yana koyan `yan_yana.mp4` + en çok ayrıştıkları an `yan_yana_kare.png`. Yan yana video sim saatindedir (Adım
  53): her çıktı karesi 1/30 sim-sn; her denemeden o anda görüntüsü (`t_sim` − yayın gecikmesi) o andan geç olmayan
  en yeni kare gösterilir (aynı `t_sim`'li karelerden sonuncusu; 720p'nin kopyaları aynı resim); iki video rotalarının
  aynı anından başlar (en çok 5 s önce, videosu daha geç başlayanınki kadar); etiketteki `t_rota` ve
  `yan_yana_kare`'nin anı aynı saatle. Çıktı `~/auto-follow-kayitlar/karsilastirmalar/<klasör1>__<klasör2>/`
  (deneme klasörlerinin adları, tarih-saatiyle: aynı adlı iki deneme çifti aynı klasöre yazmaz); karşılaştırmanın
  kendi dosyaları her koşuda yeniden yazılır ya da silinir, rapor yalnız bu koşuda üretilen video karesini gösterir.

**12. Açık bloklar: m06'nın payı** (Adım 49; karar K12, tasarım `~/Desktop/Follow/m06_Acik_Bloklar_Tasarimi.pdf`
§1.1 c, §3, §5.3, §6, §7.1)
- Tasarımın amacı: takip zincirinin her parçası ayrı, görünen bir kutu (blok); her kutunun kartında ne yaptığı, ne
  girip ne çıktığı, seçenekleri, ayarları ve sınırları, metrikleri (ground truth'a göre sayıları), kodunun yeri ve
  sahibi. Vision'ın 6 slotu m12'de (Vision `config/bloklar/`); m06'nın payı aşağıdaki iki iş. PX4 köprüsü (tasarım
  §5.6) bu adıma girmez: önce deneme kapısı (ayrı iş).
- **Ground truth yönü.** `sim_kutu_paylas`, kutunun yanında aynı karenin ground truth yönünü de yayınlar (m12 spec'i
  gereksinim 16'nın "Simin gerçek yönü" seçeneği bunu okur; ground truth preset'inin yön kaynağı):
  - `data = [u_min, v_min, u_max, v_max, görünen, los_x, los_y, los_z]` (insan kameranın önündeyken) ya da `[]`
    (bugünkü gibi). Konu, ileti türü ve damga değişmez (`/model/insan/kutu`, `gz.msgs.Float_V`, karenin damgası).
  - `los` = `seen_by_camera(...)["los"]`: kutuyla aynı karenin aynı konumlarından (`places_of_frame`), yani
    `sim_yon_paylas`'ın o kare için AF_LOS `data[0..2]`'ye koyduğu ve `gercek_degerler.csv`'nin o konum satırındaki
    `los_x/y/z` ile aynı hesap. Uzunluk 1, PX4 gövde ekseni (ileri, sağ, aşağı); insanın görünen payından bağımsız
    (insan kadrajın dışında ama önündeyken de yön var; "hedef var" kararı okuyanın).
  - Sayılar float32 (`Float_V`): yönün yuvarlama hatası < 1e-5°.
  - İlk 5 değer aynı kalır; m06'da tam 5 değer bekleyen okuyucu ya da test güncellenir. Vision zinciri "en az 5
    değer" okur (m12 spec'i gereksinim 16).
  - Terminaldeki saniyelik satır yönü de yazar (`yön 0.5° solda, 33.0° aşağıda`, `sim_yon_paylas`'ın biçimiyle).
- **Blok kataloğu (sim ve PX4 tarafı).** Kartın sabit metinleri koddan ayrı küçük YAML dosyalarında,
  `tez/sim/bloklar/<slot>.yaml`; arayüz (m20) Vision'ın kataloğuyla birlikte okur. 7 dosya:

  | `order` | slot (kimlik) | Türkçe ad | `row` | sahibi | seçenekler |
  |---|---|---|---|---|---|
  | 7 | `takip_modu` | Takip modu | `pipeline` | Yusuf Kurt (m15, m16); Follow Target ve Hold PX4'ün | `auto_follow`, `follow_target`, `hold` |
  | 8 | `dron` | Dron | `pipeline` | PX4 (kilitli) | `px4` |
  | 9 | `dunya_insan` | Dünya ve insan | `sim` | m06 | `duz_alan` |
  | 10 | `rota` | Rota | `sim` | m06 | rota dosyaları, klavye (Teleop), kendi rota dosyan |
  | 11 | `ground_truth` | Ground truth | `sim` | m06 | `acik`, `kapali` |
  | 12 | `kayit` | Kayıt | `sim` | m06 | `sim_kayit`'in video seçenekleri |
  | 13 | `konum_kaynagi` | Konum kaynağı | `konum` | m06; gerçekte QGC'li telefon | `sim_konum_paylas`, `qgc_telefon` |

  - Şema m12 spec'indeki ("Varsayımlar", "Blok kataloğu"; **H23**) anahtarların aynısıdır, üç ekle (aşağıda,
    Varsayımlar). Kurt'un modunun kartı bizim dosyamızda (`takip_modu.yaml`); onun dosyalarına satır eklenmez, kart
    metni ona okutulur (**H26**).
  - PX4 parametrelerinin açıklaması, birimi, sınırları ve varsayılanı kataloğa kopyalanmaz: derlemenin
    `parameters.json`'undan okunur (QGC'nin kullandığı bilgi; Kurt'un `AF_*`'ları da içinde); kart yalnız hangi
    parametrelerin gösterileceğini ve her birinin bir satırlık Türkçe açıklamasını yazar. Değer PX4'ten gelir.
  - Ayarlar yalnız bugün gerçekten değişebilenlerdir (`INSAN_BOYU`, `sim_konum_paylas --hata`); tasarım §6'nın önerdiği
    öbürleri (konum hatasının dolaşma süresi, güncelleme aralığı) önce kodda dışarı açılır, sonra karta girer.
- **Test** (`tez/sim/testler/test_bloklar.py`): her dosya şemaya uyar (Vision'ın kodu import edilmez, kural 7: şema
  testin içindeki küçük bir denetleyicide); karttaki adlar gerçekte var: kod yolları depoda, kısa komutlar
  `tez/sim/komutlar/`'da, PX4 parametreleri PX4 kaynağında (`module.yaml` / `PARAM_DEFINE_*`) ve derleme varsa
  `parameters.json`'da; Kurt'un `AF_*` adları onun `module.yaml`'ından (depoda yoksa `TEZ_AUTO_FOLLOW_YAML` ile
  gösterilen dosyadan; ikisi de yoksa test atlanır ve nedenini yazar). Ayarların sınırları kodla aynı (insan boyu
  `InsanBoyu.hpp`'nin 1,50–2,00'si, konum hatasının varsayılanı `konum_paylas.py`'ninki); rota seçenekleri rota
  dosyalarıyla, kayıt seçenekleri `sim_kayit --video`'nun değerleriyle aynı.

**13. SİM satırının kutuları canlı: durum mesajı** (Adım 51; tasarım §3 SİM satırı ve konum hattı, §4.2, §6
"Projedeki öbür kapalı kutular", §7.1 m06 satırı)
- Amaç: SİM satırındaki kutular (Dünya ve insan, Rota, Ground truth, Kayıt) ve konum hattındaki Konum kaynağı da açık
  kutu olur: arayüz (m20) her birinin ne yaptığını (katalog, gereksinim 12), ayarlarını, canlı durumunu ve
  metriklerini gösterir. Bugün `sim_konum_paylas`, `sim_kutu_paylas` ve `sim_kayit` yalnız terminale yazıyor. PX4
  köprüsü, Takip modu ve Dron kutuları bu adıma girmez (deneme kapısını bekliyor).
- **Yol (karar):** tek gz konusu **`/auto_follow/sim_durum`**, `gz.msgs.StringMsg`, içinde tek satır JSON. Her betik
  kendi slotunun mesajını yayınlar: saniyede 2 kez (duvar saatiyle 0,5 sn'de bir) ve kapanırken bir son mesaj
  (`status: off`). Gerekçe:
  - Arayüz gz konularını zaten okuyor (kamera, `pose/info`, `/model/insan/*`; m20 spec "Varsayımlar"); yeni port,
    yeni bağlantı yok. Bir konunun dinleyicisi çok olabilir (arayüz, `sim_kayit`, terminalde
    `gz topic -e -t /auto_follow/sim_durum`): UDP'deki gibi "son bağlanan alır" sorunu yok (zincirin 5610'u tek
    dinleyicilidir: ikinci bir dinleyici arayüzün paketlerini çalar).
  - Sim hızına etkisi yok: üç betikten saniyede 6 küçük mesaj (her biri ≤ 2 KB, test), metrikler saniyede 2 kez
    hesaplanır; dinleyen yoksa gz-transport hiçbir yere göndermez.
  - Gerçek uçuşta bu konu yok: Gazebo yok, bu betikler yalnız simde çalışır. Vision'ın UDP'si gerçek uçuşta da
    gerekiyor (Pi → yer bilgisayarı); SİM kutularınınki gerekmiyor.
  - Tek konu, slot başına ayrı konu değil: arayüz bir kez abone olur, `slot`'a göre son mesajı tutar; yeni bir SİM
    kutusu yeni konu istemez.
- **Biçim** (şema "Varsayımlar"da): Vision'ın durum mesajı sürüm 2'sindeki bir `yuvalar` öğesinin anahtarlarının
  aynısı (`slot`, `option`, `name`, `status`, `reason`, `hz`, `ms`, `input`, `output`, `ayarlar`, `metrikler`,
  `gercek`), önüne üç zarf alanı (`surum`, `program`, `t_sim`). Dört alan adı Türkçe (`yuvalar` burada yok;
  `ayarlar`, `metrikler`, `gercek`), öbürleri İngilizce (terimler 28.11). Slot kimlikleri katalogdaki gibi
  (`konum_kaynagi`, `ground_truth`, `kayit`); arayüz kartın sabit metnini katalogdan, canlı kısmını bu mesajdan alır.
- **Konum kaynağı** (`sim_konum_paylas`, `konum_paylas.py`): gizli hata modeli adlandırılmış ayarlara çıkar; eski
  `--hata` ve `--seed` aynı anlamla kalır, varsayılanlarla davranış ve aynı tohumla hata dizisi değişmez.

  | ayar (seçenek) | ne | varsayılan |
  |---|---|---|
  | `hata` (`--hata`) | paylaşılan konumun ortalama hatası [m] (eksen başına σ = hata/√2; 0 = hatasız) | 3,0 |
  | `dolasma` (`--hata-suresi`) | hatanın dolaşma süresi [s]: bu kadar sonra başka bir hata | 60 |
  | `guncelleme` (`--guncelleme`) | "telefonun" yeni konum ölçme aralığı [s] | 1,0 |
  | `hiz_gurultusu` (`--hiz-gurultusu`) | bildirilen hızın gürültüsü [m/s, konum hatasının metresi başına] | 0,03 |
  | `tohum` (`--seed`) | aynı sayı aynı hata dizisini verir; yoksa her seferinde başka | yok |

  Gönderim aralığı (0,25 sn, QGC'nin saniyede 4 mesajı) ve "durgun" hız eşiği (0,3 m/s) QGC'nin davranışıdır,
  sabit kalır. Durum mesajında: ayarlar, `input` = ground truth konumu (insanın ayakları, dünya ekseninde doğu /
  kuzey), `output` = paylaşılan konum, bildirilen hız, o anki model hatası; metrikler (son 30 sim-sn): **konum
  hatası** ortanca ve p95 (her gönderilen mesajda paylaşılan ↔ o anki ground truth konumu, yatay; PX4'ün gördüğü:
  modelin hatası + konumun en çok `guncelleme` kadar eskiliği), modelin kendi hatası (ölçme anında, ortanca),
  mesaj hızı. PX4 bulunana kadar `status: no_data`, `reason` "PX4 bekleniyor". Katalogdaki `konum_kaynagi.yaml`'ın
  ayarları ve metrikleri bunlarla aynı (test).
- **Ground truth** (`sim_kutu_paylas`): yeni ayar `gorunen_esigi` (`--gorunen`, varsayılan 0,5; `sim_yon_paylas
  --gorunen` ve Vision'ın `algilayici.gorunen_esigi`'yle aynı kural): **"hedef var" = insanın en az bu kadarı
  görüntüde**. Ayar yayınlanan kutuyu değiştirmez (kutu ve görünen pay her karede aynı gider; karar okuyanın); kartta
  ve metrikte kuralın kendisi görünsün diye. Durum: son karenin kutusu, görünen payı, yönü (`right_deg`,
  `down_deg`), uzaklığı, "hedef var" kararı; mesaj hızı; metrikler (son 30 sim-sn): mesaj/sn, mesajsız kare, boş
  mesaj payı, hedef var payı. Kare gelmiyorsa ya da insanın boyu bilinmiyorsa `no_data`.
- **Kayıt** (`sim_kayit`): durum: kayıtta mı, süre (sim ve duvar), klasör, video seçeneği, yazılan dosyalar ve MB'leri
  (`px4.ulg` (PX4'ün yazdığı ULog), `kamera.mkv`, `gercek_degerler.csv`, `olaylar.txt`; zincir kayda yazıyorsa
  `algilama.csv`, `af_los.csv`), sim hızı (son 10 sn), uyarılar (Türkçe liste; ör. "video yayını gelmiyor", "ULog
  yazılmıyor", disk). Durunca son mesaj `status: off`. `px4.ulg`'nin MB'si denemenin bütün ULog'larınındır: geç
  yeniden başlatmadan sonra yeni ULog izlenir (Adım 53).
  - **Kamera yayını** (tasarım §6, yalnız bilgi; GstCameraSystem kilitli PX4 dosyası, dokunulmaz; Adım 53):
    `output.stream` = `delay_ms` (karenin sim saatinin gecikmesi: `yayin` 60, k2'nin ölçümü, her denemede
    ölçülmez; öbürleri 0), `frames` (videonun karesi), `gazebo_frames` (aynı sürede Gazebo'nun yaptığı kare:
    `camera_info`, kare başına bir), `copies` (`yayin`: `null`: yayında kopya yok, GstCameraSystem kare
    tekrarlamaz (videorate drop-only); 720p/1080p/tam: doldurulan kopyalar); metrik `missing_frames` = Gazebo'nun
    karesi − videonun kendi karesi (sınırlarda ±1). Kodlama (H.264 High 4:4:4, `yuv444p`, yazılımla çözülür) ve
    kopya bilgisi katalogda (`kayit.yaml`); kartta `kayitlar.video`: `kodlama` (ffprobe), `kare`, `kopya_kare`
    (`yayin`: `null`) ve `kopya_notu`, `gazebo_karesi`, `eksik_kare`. `sim_ozet` aynısını söyler ("%0" demez).
- **Deneme kartı** (`deneme.yaml`) iki yeni alan:
  - `saat.yayin_gecikmesi_ms`, `saat.yayin_gecikmesi_kaynagi`: videonun karesine yazılan sim saatinin görüntünün
    gerçek anından ne kadar geç olduğu (kayıttan oynatma bunu düşer, tasarım §5.5, H28). `yayin`: 60 ms (k2'nin
    27.11 ölçümü: 412 kare, ortanca 60, %90'ı 48–68 ms; aynı yayın yolu); `720p`, `1080p`, `tam`: 0 (kare Gazebo'nun
    damgasıyla yazılır); `yok`: `null`. Her denemede yeniden ölçülmez (aşağıda "Varsayımlar").
  - `bloklar.yuvalar`: hangi slotta hangi seçenek, katalogların ve durum mesajlarının adlarıyla (slot → `option`,
    `name`, `kaynak`; varsa `ayarlar`), 13 slotun hepsi. Vision'ın 6 slotu zincirin durum mesajından (sürüm 2'nin
    `yuvalar`'ı; `sim_kayit` onu `--vision-durum` UDP portunda dinler, varsayılan 5614); hiç gelmezse altısı da
    `option: yok`. SİM ve PX4 slotları kaydın kendi bildiklerinden ve `/auto_follow/sim_durum`'dan.
  - Eski kartlar (bu alanlar yokken yazılmış) `sim_ozet`, `sim_karsilastir` ve `deneme_klasoru`'nun okuyucularıyla okunmaya
    devam eder; eski kartta yayın gecikmesi videonun seçeneğinden çıkarılır (`yayin` → 60, kaynağı "eski kart"),
    slot listesi boş (test).
- **Rota** kutusu için yeni kod yok (Adım 54'te değişti: yürünen satır Rota slotunun durum mesajında, gereksinim
  15): canlı kısım eklentinin `/model/insan/bolum`'u (`<rota> <bölüm> %<yüzde>`,
  saniyede bir; zaten var), rota satırları rota dosyalarından (`tez/sim/models/insan/rotalar/`, arayüz Autopilot
  klasörünü biliyor). Eklentiye C++ değişikliği gerekmiyor; rota kataloğunu konuda duyurmak (Ö3) ayrı iş.
  **Dünya ve insan**: insanın boyu `/model/insan/boy`'dan (zaten var).
- Testler önce yazılır (sahte sim, `sahte.py`); katalog ↔ kod uyumu `test_bloklar.py`'de.

**14. PX4 köprüsü: Takip modu ve Dron kutularının içi canlı** (Adım 52; karar K12, tasarım §4.9, §5.6, §5.7; kp'nin
deneme kapısı `~/Desktop/Follow/3_m06_Simulasyon/Deneme/px4_kopru_kapisi/rapor.md`: "B, dört koşulla")
- Amaç: pipeline'ın 7. ve 8. kutusu (Takip modu, Dron) simde canlı: Kurt'un modunun (m15) her çevrimde yazdığı
  `auto_follow_status`'un bütün alanları dört adımına ve durum makinesine ayrılmış, Follow Target'ın konuları, dronun
  eğimi, açısal hızı, istenen ve ölçülen hızı, son 30 sim-sn'nin metrikleri. Kaynak PX4'ün kendi ULog'unun MAVLink
  üstünden canlı akışıdır (yol B; `MAV_CMD_LOGGING_START`, PX4'ün `Tools/mavlink_ulog_streaming.py`'sinin yolu); Kurt'un
  koduna ve kilitli PX4 dosyalarına dokunulmaz. Gerçek uçuşta yok (telsiz ~5 KB/sn, akış ~300 KB/sn): orada tasarım
  §5.6'nın A + D'si (standart mesajlar canlı, ULog uçuştan sonra) değişmeden geçerli.
- **Bağlantı (`.post`).** `tez/sim/airframes/22001_gz_x500_kamera_35.post` tek satır:
  `mavlink start -u $((15560+px4_instance)) -r 4000000 -m minimal -o $((24560+px4_instance))`. PX4 `rcS` onu
  `px4-rc.mavlink`'ten sonra, kaydediciden önce okur (`rcS:360-372`); adında nokta olan dosyayı airframe saymaz
  (`rcS:223`). `-r 4000000`: `LOGGING_START` en az 5000 B/sn ister (`mavlink_receiver.cpp:735`); `-m minimal`: kalp
  atışı, ATTITUDE 10/sn ve birkaç yavaş mesaj; `-f` yok (bu bağlantıdan başka bağlantıya iletme yok), `-x` (FTP) yok;
  köprü kalp atışı yollamaz (yer istasyonu sayılmaz, K11). Portlar: PX4 15560 + örnek dinler, 24560 + örnek'e yollar.
  0–99 arası her örnek çiftinde ikisi de PX4'ün `px4-rc.mavlink`'teki bütün portlarından (GCS 18570, offboard 14580 /
  14540 / 14549, yük 14280 / 14030, gimbal 13030 / 13280, SIH 19450 / 19410, hepsi + örnek) ve QGC'nin 14550'sinden
  ayrı (test; Adım 56, r2'nin D7'si: eski 14560 + örnek, örnek 20 ve üstünde örnek − 20'nin offboard portuydu). Bu
  bağlantının tek sahibi köprüdür:
  PX4 bir UDP bağlantısının karşı adresini ona ilk yazana bağlar (`mavlink_receiver.cpp:3203-3216`); arayüz MAVLink
  açmaz (H27).
- **`kur.sh`** `.post`'u yalnız derlemenin airframe klasörüne bağlar (`build/px4_sitl_default/etc/init.d-posix/
  airframes/`, PX4'ün açılırken baktığı yer), PX4'ün `ROMFS/.../airframes/`'ına bağlamaz: gz köprüsünün CMake'i oradaki
  `*_gz_*` dosyalarından make hedefi üretir (`gz_bridge/CMakeLists.txt:41, 97-99`) ve `.post`'tan
  `gz_x500_kamera_35.post_duz_alan` gibi sahte hedefler çıkardı. Test.
- **Program:** `tez/sim/px4_kopru.py` (bağlantı, sıra, eşleme, mesaj, istek, olaylar) + `tez/sim/ulog_akisi.py` (saf
  standart kütüphane: MAVLink çerçeveleri, parçaların birleştirilmesi, ULog iletileri, konuların çözülmesi), kısa
  komut **`sim_px4_kopru`** (`python3`, `sim_yon_paylas` gibi: pymavlink ve Gazebo'nun Python modülleri sistemde).
  Ad: terim "PX4 köprüsü" (K13 listesinde Türkçe kalanlardan), bütün komutlarımız gibi `sim_` önekli ve alt çizgili;
  yalnız "köprü" denmedi, çünkü simde PX4'ün kendi Gazebo köprüsü (`gz_bridge`) de var.
- **Davranış: kp'nin dört koşulu.**
  1. *Sıra.* PX4'ün kalp atışı ve saati (bağlantıdaki ATTITUDE'un `time_boot_ms`'i) gelince `LOGGING_STOP`;
     `COMMAND_ACK` ACCEPTED gelene kadar beklenir (IN_PROGRESS: eski bir akışın son parçaları, onaylanır; 5 sn yanıt
     yoksa yine devam), sonra `LOGGING_START`. Her `LOGGING_DATA_ACKED`'e hemen `LOGGING_ACK`. Kapanışta
     `LOGGING_STOP` (en çok 1 sn yanıtı beklenir). Gerekçe: STOP bitmeden gelen START kaybolur ve kaydedici 2,5 sn
     takılır (kp F1: 63 sn'lik ULog'un 47 sn'si delik; düzeltilmiş sırayla G1'de 3,8 sn).
  2. *Zaman.* Akış PX4 konuşur konuşmaz istenir (kalkıştan önce; airframe'in `SDLOG_MODE 0`'ı ile dosya ULog'u ancak
     arm'da açıldığından uçuşun ULog'una delik düşmez, kp M1). Akış sürerken 5 sim-sn parça gelmezse (kaydedici yeniden
     başladı: `sim_kayit`) yeniden istenir. Bir deneme tutmazsa (START ACCEPTED değil ya da 10 sim-sn içinde veri
     parçası yok) 10, 20, 40, 40 … sim-sn beklenir. PX4'ten 3 sn (duvar) hiç mesaj gelmezse (sim duraklatıldı ya da PX4
     kapandı) deneme yapılmaz; PX4'ün saati geri giderse (PX4 yeniden açıldı) baştan, ve köprünün o PX4'ten bildiği
     her şey silinir (son değerler, 30 sn'lik pencereler, metrikler, parametreler, son istek): eski PX4'ün bir değeri
     yeni PX4'ünkü gibi gösterilmez, kutular akış gelene dek `no_data` (Adım 56, r2'nin Y1'i). PX4 konuşup saati
     (ATTITUDE) 3 sn'dir gelmiyorsa (yeniden açılan PX4 HEARTBEAT'i ilk ATTITUDE'tan önce yollar: rf'nin denemelerinde
     0,2 ve 3,8 sn) kutular `no_data`, "saati bekleniyor", ve hiçbir değer taşımaz: değerlerin hangi PX4'ün olduğunu
     saat söyler (geri giderse yeni PX4, sürerse aynısı: değerleri geri gelir; Adım 56g, 56n). Süreler PX4'ün saatiyle (SITL'de
     sim saati): yavaş ya da duraklatılmış sim yeniden istemeyi tetiklemez; kaydedicinin kendi beklemesi de bu saatle.
     Her akış başlangıcı ve durması sim saatiyle olay olarak yazılır (aşağıda). Kaydedici yeniden başlayınca PX4
     akışı kendiliğinden de yeniden başlatabiliyor: yeni kaydedici `vehicle_command`'daki son komutları (köprünün
     `LOGGING_START`'ı dahil) yeniden işliyor (28.11 denemesi; kp'nin G1'inde son komut DO_SET_MODE olduğu için
     görülmemişti). Köprü akışın ortasında başka başlangıç zamanlı bir dosya başlığı görünce ayrıştırmayı baştan kurar
     (yeni biçimler, konular, parametreler), bir şey istemez, başlangıcı olay olarak yazar.
  3. *Okuma.* Köprü UDP soketini kendisi okur; parçalar `struct` ile açılır (`ulog_akisi.frames`), öbür çerçeveler
     pymavlink'le (kp H1: işlemci %10,7 → %5,4). PX4'ün kaydedicisi bir konuyu sondaki dolgusu olmadan yazar
     (`logger.cpp:761`); çözücü son çözülen alana dek uzanan mesajı alır, eksik sonu sıfır sayar (Adım 53v; önceden
     `vehicle_attitude`, `vehicle_status` ve Follow Target'ın konuları akıştan hiç çözülmüyordu).
  4. *Geri dönüş (yol C).* Üst üste iki deneme tutmazsa `px4-listener auto_follow_status` tek mesajlık çağrıyla (`-n`
     yok: çok mesajlı biçimi headless PX4'te bir çekirdeği yiyip hiç yazmıyor, kp C1) 0,2 sn arayla (saniyede ~4,7);
     kutular `warning`, "canlı akış yok". B denemeleri 40 sn arayla sürer; tutunca C durur.
- **Follow Target'ın geç gelen konuları** (Adım 53t; ar2'nin gerçek simde bulgusu: Follow Target uçarken
  `output.follow_target` boştu). Kaydedici isteğe bağlı bir konuyu yalnız kendisi başlarken varsa alır
  (`logged_topics.cpp:70-72, 463`), akışın `LOGGING_START`'ı listeyi tazelemez (`logger.cpp:598`): tazeleyen yalnız
  `logger stop` + `logger start`. Follow Target çalışırken, tahmincisi ve durumu akışın başlığında yoksa ve kayıt
  sürmüyorsa (`denemeler/aktif` yok; kayıt sürerken bunu `sim_kayit` kendisi yapar), köprü bu konular uORB'de
  görünür görünmez kaydediciyi `sim_kayit`'ın yoluyla (`kayit.restart_if_appeared`, tek işlev) PX4'ün kendi
  seçenekleriyle bir kez yeniden başlatır (`logger on` yok: SDLOG_MODE neyse o; uçuşun dosya ULog'u iki dosya olur),
  olay yazar ("Follow Target'ın konuları geldi: kaydedici yeniden başlatıldı"). Akış sonra yine gelir (PX4 onu
  kendisi yeniden başlatır ya da 5 sn sessizlik kuralı ister); kp'nin sırası değişmez. Bir PX4 açılışında bir kez.
  `logger_topics.txt` seçilmedi: varsayılan listenin tamamını değiştirir.
- **Çözülen konular** (yalnız bunlar, örnek 0; biçimleri ULog'un kendi "F" iletilerinden, Kurt'un depo dosyasına
  bağımlılık yok): `auto_follow_status` (bütün alanları), `vehicle_attitude` (q), `vehicle_angular_velocity` (xyz),
  `vehicle_local_position` (vx, vy, vz), `trajectory_setpoint` (velocity), `vehicle_status` (nav_state,
  arming_state), `follow_target`, `follow_target_estimator`, `follow_target_status` (bütün alanları); ve kartlardaki
  PX4 parametrelerinin değerleri (ULog'un "P" iletileri: başlıkta hepsi, uçarken değişen). Bu üç konu tasarımın
  listesine eklendi: ölçülen hız (Dron kartı), açısal hız (en büyük açısal hız, g1'in hesabı), uçuş modu.
- **Takip modu kartı için eşleme** (`px4_kopru.STEPS`; Kurt'un mesajındaki adlarla, onun koduna yazmadan):

  | adım (tasarım §4.9) | `auto_follow_status` alanları |
  |---|---|
  | `check` (1 · denetle) | `los_timestamp`, `los_frd`, `los_age`, `los_seq`, `los_target`, `check_result`, `accept_count`, `reject_*_count` (8), `no_target_count`, `latency` |
  | `geometry` (2 · geometri) | `los_ned`, `depression`, `height_diff`, `range_meas`, `target_meas_ned` |
  | `filter` (3 · süzgeç) | `target_est_ned`, `target_vel_ned`, `filter_updated` |
  | `guidance` (4 · yönlendirme) | `range_est`, `range_desired`, `vel_cmd_law`, `vel_cmd`, `yaw_cmd`, `yaw_frozen`, `alt_hold_z` |
  | `state_machine` (durum makinesi) | `mode_nav_state`, `mode_active`, `state`, `time_since_valid`, `lost_time`, `hold_request_count` |

  `state` ve `check_result`'ın adları (`STATE_TAKIP`, `CHECK_AGE` …) onun mesajındaki sabitlerden. Tabloda olmayan bir
  alan `other`'a düşer (Kurt yeni alan eklerse kaybolmaz). Test, tabloyu onun `AutoFollowStatus.msg`'siyle
  karşılaştırır (depoda yoksa `TEZ_AUTO_FOLLOW_MSG` ile gösterilen dosyayla; ikisi de yoksa atlanır).
- **Arayüze mesaj** (şema "Varsayımlar"da): UDP `127.0.0.1:5613` (`--arayuz`), tek satır JSON; SİM kutularının durum
  mesajının zarfı ve slot anahtarları (gereksinim 13; dört Türkçe alan adı), bir mesaj bir slot: `takip_modu` ve `dron`,
  her biri saniyede 10. Metrikler son 30 sim-sn, saniyede 2 hesaplanır; adları katalogdaki gibi
  (`takip_modu.yaml`, `dron.yaml`; test):
  - Takip modu: `in_view_share` (takip modu açıkken insanın en az yarısı görüntüde, %; ground truth:
    `sim_kutu_paylas`'ın `/model/insan/kutu`'sundaki görünen pay; boş kutu mesajı, yani insanın bir parçası kameranın
    arkasında, "görüntüde değil" sayılır: `sim_ozet` de o kareleri sayar, 41 gerçek koşunun 4185 böyle satırında görünen
    pay hep < 0,5; Adım 56, r2'nin D4'ü), `lost_count` (TAKIP → KAYIP_BEKLE geçişi; g1'in
    "kayıp geçişi"), `lost_max_s`, `range_err_m` (TAKIP'te `range_est` − ground truth yatay uzaklığı, ortanca; ground
    truth Gazebo'nun `pose/info`'sundan, `gercek_degerler.csv`'nin `ground_distance`'ı gibi), `tilt_max_deg` (g1:
    gövdenin z ekseniyle düşey arasındaki açı), `rate_max_dps` (g1: `vehicle_angular_velocity`'nin büyüklüğü),
    `hold_count`.
  - Dron: `vel_err_median` (istenen ↔ ölçülen yatay hızın farkının büyüklüğü, ortanca), `tilt_max_deg`.
  - **PX4'ün mod listesi (Adım 62, mk 01.12).** PX4 v1.17 `AVAILABLE_MODES`'u yalnız istenince ve isteyen bağlantıya
    yollar; QGC yalnız bağlanırken ister, bu yüzden QGC'den sonra açılan arayüz listeyi almıyordu (ua'nın ENGEL 1'i). Köprü
    kendi bağlantısında PX4 konuşunca `MAV_CMD_SET_MESSAGE_INTERVAL` 435 / 1 sn (`AVAILABLE_MODES_MONITOR` bu bağlantıda;
    minimal kipte yok) ve `MAV_CMD_REQUEST_MESSAGE` 435, 0 (hepsi) gönderir; MONITOR'un `seq`'i değişince, liste 3 sn'de
    tamamlanmazsa, PX4 reddederse 30 sn sonra, seçilebilir dış modun adı boş gelirse 1 sn sonra (en çok 2 kez) yeniden ister;
    PX4 yeniden açılınca liste unutulur; PX4 susarken ve kapanırken istemez. Tam liste Dron mesajının
    `output.available_modes`'una: `{system, seq, modes: [{custom_mode, nav_state, name, standard_mode, external,
    selectable}]}` (PX4'ün sırasıyla; standart modun adı boş, PX4'ün yolladığı gibi), yokken `null`. 31 mod ≤ 8 KB.
  Ground truth gelmiyorsa (sim_kutu_paylas kapalı) ground truth'lu metrikler `null`, `gercek` false. Kartın grafiği
  için Takip modu mesajı son mesajdan beri `auto_follow_status`'un her örneğini (saniyede 50) kısa diziler olarak
  taşır: 0,06 sn'lik bir fren de görünür; arayüz son 10 sn'yi kendisi biriktirir. Pencerelere iki saat yazar (akışın
  örnek damgaları ve MAVLink'in `time_boot_ms`'i; ikincisi birkaç yüz ms önde): geri giden zaman sırasına konur,
  pencereleri yalnız PX4'ün yeniden açılması siler (Adım 56, r2'nin D3'ü; önceden akış her dönüşte pencereyi
  siliyordu).
- **İstek kanalı:** UDP `127.0.0.1:5612` (`--istek-portu`): `{"request": "mode", "mode": "follow_target"}` →
  köprünün bağlantısından `MAV_CMD_DO_SET_MODE` (1, 4, 8); cevap isteği yollayan adrese, PX4'ün `COMMAND_ACK`'inden
  sonra (3 sn'de gelmezse `no_answer`). Yalnız Follow Target: AUTO FOLLOW ve Hold `px4-commander`'la kalır (m20 spec).
- **Olaylar:** terminale ve kayıt sürüyorsa (`~/auto-follow-kayitlar/denemeler/aktif`) kaydın `olaylar.txt`'sine
  (`deneme_klasoru.add_events`: ekleme kipi, `flock`, tek satır; kaynak `kopru`): akış başladı (sim saati = PX4'ün akışa
  yazdığı başlangıç; notunda dosya ULog'undaki deliğin aralığı), kesildi, istenemedi, yol C / yol B, durduruldu, Follow
  Target isteği ve cevabı.
- **`sim_ozet`:** PX4 ULog'undaki delikleri (`vehicle_local_position`'da ≥ 0,3 sn ara) gösterir; köprünün olayına denk
  geleni "delik (köprü akışı başladı)" ya da "delik (köprü akışı durdu)", öbürleri "delik (nedeni bilinmiyor)"
  (`ozet.json` `px4.ulog_delikleri`, `ozet.txt`'de bir satır). Ölçümler değişmez.
- Testler önce (Kurt'un modülü olmadan): sahte ULog parçaları (başlık + veri, sıra boşluğu, yeniden yakalama, yeniden
  başlama, ACK zaman aşımı), sıra ve geri çekilme, yol C'ye düşme ve dönüş, eşleme, metrikler, mesaj boyutu, istek,
  olaylar, `sim_ozet`'in delikleri, `kur.sh`'ın `.post`'u.

**15. Öbür kapalı kutular: Kurulum denetimi ve Rota** (Adım 54; karar K12, tasarım §6 "Projedeki öbür kapalı
kutular" (`kur.sh` ve "İnsanın hareketi, rota" satırları), §3 SİM satırı, A4; rv'nin incelemesi O5
`~/Desktop/Follow/3_m06_Simulasyon/Deneme/inceleme_2811/rapor.md`)
- Amaç: içi görünmeyen iki şey açılır. (1) `kur.sh`'ın neyi nereye bağladığı ve kısa komutların hangi klasörü
  gösterdiği (27.11'de kısa komutlar bir worktree'yi gösteriyordu ve kimse fark etmedi); (2) Rota kutusunda yürünen
  satır ve kullanıcının kendi rota dosyası. Kamera yayını satırı (tasarım §6) Adım 53'te (ayrı dal).
- **Kurulum denetimi: `sim_kur --denetle`** (= `bash tez/sim/kur.sh --denetle`; program `tez/sim/kurulum_denetimi.py`,
  yalnız standart kütüphane, sistemin `python3`'üyle). Pipeline'da kutu değil: arayüzde Yardım → "Kurulum denetimi"
  (tasarım §6); arayüz `--json` çıktısını okur. Biçim kararı: `kur.sh`'ın bir seçeneği, ayrı bir kısa komut değil.
  Gerekçe: denetlenen şey `kur.sh`'ın kurduğudur, ikisi aynı yerde değişir; `brew doctor` / `flutter doctor` gibi
  kurulumu yapan aracın kendi denetimi alışılmış yoldur; yeni bir komut adı yok; kısa komutlar bozukken bile uzun yolu
  (`bash <depo>/tez/sim/kur.sh --denetle`) çalışır.
  - **Hiçbir şeyi değiştirmez:** dosya yazmaz, silmez, bağ kurmaz, paket kurmaz, derlemez; yalnız okur (`git`,
    `.venv-tez`'in Python'una sürüm sorusu). Ne yapılmalı satırındaki komutu kullanıcı çalıştırır.
  - Hangi depoyu denetlediğini ilk satırda söyler (yol, dal, commit; worktree ise asıl klonu da).
  - Bakar: (a) PX4 derlemesi (`build/px4_sitl_default/CMakeCache.txt`, `bin/px4`) ve dünyanın make hedefleri
    (`build.ninja`'da `gz_<model>_<dünya>`); (b) `tez/sim`'in dünya, model, airframe ve `.post` bağları BU depoyu mu
    gösteriyor (yok / kırık / başka depo / aynı adlı gerçek PX4 dosyası; `.post` PX4'ün `ROMFS` klasöründe olmamalı);
    (c) eklentiler: derlenmiş kitaplık var mı, PX4'ün eklenti klasöründeki bağ onu mu gösteriyor, kaynaktan (eklenti
    klasöründeki en yeni dosyadan) yeni mi; (d) `~/.local/bin` kısa komutları: her biri var mı, hangi depoyu
    gösteriyor; doğru yer bu deponun asıl klonudur (worktree'de çalışılırken de kısa komutlar asıl klonu gösterir);
    bir worktree'yi ya da başka bir klasörü gösteriyorsa açık uyarı + düzeltme komutu (önce o kısayolları silen bir
    satır, sonra asıl klonun `kur.sh`'ı); `~/.local/bin` PATH'te mi, aynı adlı başka bir program önde mi; (e)
    `.venv-tez` var mı ve `tez/env/analiz-requirements.txt` + `requirements-lock.txt`'teki `==` sürümleri ile
    `VERSIONS.md`'nin apt'ten gelen iki Python paketi (PyYAML 6.0.1, PyGObject 3.48.2) tutuyor mu; (f) **Gazebo oturum
    kaydı** `~/.gz/sim/log`: boyu, oturum sayısı, en eski ve en yeni oturum, bir denemeyle paylaşılan (sert bağlı)
    payı, diskte kalan yer.
  - Satırlar Türkçe: `✓` (tamam), `uyarı`, `HATA`; uyarı ve hatanın altında "ne yapılmalı" ve komut (Ahmet'e verilen
    komutların kuralıyla: tek iş, `~`, ≤ ~80 karakter). Sonda sayılar. Çıkış kodu: HATA varsa 1, yoksa 0.
  - Gazebo oturum kaydı eşikleri: 2 GB'ı geçerse uyarı (uçuşta ~19 MB/sim-dk: ~1 sa 45 dk uçuş); diskte 10 GB'tan az
    yer kalırsa uyarı. Denetim kaydı SİLMEZ, silmek kullanıcının kararıdır; uyarı neyin güvenle silinebileceğini
    söyler: `sim_kayit`'in denemeleri oturumun kaydını kendi klasörüne sert bağla aldığı için (`gazebo/state.tlog`)
    oturum klasörünü silmek denemeyi bozmaz (yer de açmaz).
  - **Kaydın yalnız `sim_kayit` sırasında açılması** (O5'in öbür yarısı) araştırılır, uygulanmaz; seçenekler ve öneri
    `tasks.md` Adım 54'te. Dünya dosyasındaki "about 3.5 MB a minute" yorumu ölçülen sayıyla düzeltilir.
- **Rota: yürünen satır canlı.** Eklenti (`InsanHareket`), SİM kutularının durum mesajına (gereksinim 13) **Rota
  slotunun mesajını** ekler: konu `/auto_follow/sim_durum`, `program` `InsanHareket`, `slot` `rota` (şema
  "Varsayımlar"da). Duvar saatiyle 0,5 sn'de bir (sim duraklatılmışken de) ve yürünen satır, bölüm ya da durum
  değişince hemen. İçinde: rota, dosyanın tam yolu, bölüm, yüzde, başına gidiyor mu, **yürünen satırın numarası ve
  metni** (dosyada yazıldığı gibi, notuyla), insanı ne yönetiyor (rota / klavye), son rota isteği ve hatası (bugün
  hata yalnız Gazebo'nun terminalinde).
  - Karar: ayrı mesaj, `/model/insan/bolum` değişmez. Gerekçe: `bolum`'u boşluğa göre bölen üç okuyucu var
    (`gercek_degerler.py`, `kayit.py`, arayüz); bir kelime eklemek onları bozardı (`kayit.py` başka bir dalda
    değişiyor). Durum konusu zaten arayüzün okuduğu, `slot`'a göre ayıran tek konu: Rota da öbür SİM kutuları gibi olur,
    arayüz yeni bir konuya abone olmaz (gereksinim 13: "yeni bir SİM kutusu yeni konu istemez"). `bolum` saniyede bir
    kalır (kayıt onu yazar).
- **Kendi rota dosyası.** Rota dosyası depodan (`tez/sim/models/insan/rotalar/`), kullanıcının klasöründen
  (**`~/auto-follow-rotalar/<ad>.txt`**, depo dışı; A4'teki `~/auto-follow-bloklar/` gibi) ya da tam yoluyla
  (`/.../<ad>.txt`, `~/...`) verilir. `sim_rota` ve eklenti aynı sırayla bulur: tam yol → o dosya; ad → önce depo,
  sonra `~/auto-follow-rotalar/`.
  - Ad çakışması kararı: **depodaki önce gelir ve kendi dosyanın adı depodaki bir rotanın adı olamaz** (`sim_rota`
    ve eklenti reddeder, nedenini söyler: "yeniden adlandır"). Gerekçe: denemeler rotayı adıyla kaydeder (`bolum`,
    `gercek_degerler.csv`'nin `route`'u, `sim_ozet`'in bölüm adları); aynı adlı başka bir dosya iki denemeyi aynı
    rotada sanıp yanlış karşılaştırırdı. Depodaki rotalar herkeste aynıdır (yerel ayar yok kuralı).
  - Rotanın adı (dosya adı, `.txt`'siz) ve yolu boşluk içermez (mesajlar boşlukla bölünür; HATA). Kendi dosyası
    eklentiye tam yoluyla gittiği için denetim yazılanı da, eklentiye gidecek tam yolu da sınar: göreli bir yol
    boşluklu bir klasörün içindeyse de HATA, "dosyayı ~/auto-follow-rotalar/ altına koyup adıyla verin" (Adım 56,
    r2'nin D2'si).
  - `bolum`'da ve kayıtta rota adıyla (dosya adı) görünür; durum mesajında tam yolu ve `option: dosya`.
- **Rota denetimi: `sim_rota --denetle <rota ya da dosya>`** (`tez/sim/rota.py`; sim gerekmez). Eklentinin okuma
  kurallarıyla satır satır okur; Türkçe, satır numaralı: **HATA** (eklenti başlatmaz ya da anlamsız): okunamayan
  satır (ne beklendiği), hız ≤ 0, dönüş hızı ≤ 0, bekleme < 0, hiç iş yok, bölüm adı tek kelime değil, nokta zeminin
  dışında (500 m × 500 m), dosya yok, ad/yol boşluklu, depodakiyle aynı adlı kendi dosyası; **uyarı**: hız 6 m/s'nin
  üstü (eklenti 6'ya kısar), nokta ayrıntılı zeminin dışında (120 m × 120 m, merkez 30, 18; dışı kaba zemin, yol
  yok), aynı adlı iki bölüm (eklenti sonuncusundan başlar), işi olmayan bölüm, rota `git` ile başlamıyor (insan
  nerede duruyorsa oradan yürür: denemeler aynı yolu yürümez). Sonda rotanın özeti: iş ve bölüm sayısı, uzunluk [m],
  beklenen süre (hızlanmasız). `--json`: arayüz için aynı bilgi ve satırların listesi (numara, metin, iş, bölüm).
  Çıkış kodu: HATA varsa 1.
  - `sim_rota <rota> [bölüm]` göndermeden önce aynı denetimi yapar: HATA'da göndermez, uyarıları yazar ve gönderir.
  - Eklenti aynı kuralla okur (C++, `RotaDosyasi.hpp`): okunamayan satırda numarası ve beklenen biçimle Gazebo'nun
    terminaline ve durum mesajına yazar. Python ve C++ okuyucusu aynı satırları kabul eder (test, ikisine aynı
    satırlar verilir).
  - **İki okuyucunun ortak kuralı** (Adım 56, r2'nin D1'i: 16 kenar satırının 10'unda ayrı karar veriyorlardı).
    (1) Dosya UTF-8'se öyle, değilse Latin-1 okunur (her bayt bir harf); baştaki UTF-8 BOM atlanır. (2) Satır yalnız
    `\n`'de biter; hemen önündeki tek `\r` (Windows satır sonu) satır sonunun parçasıdır. Yalnız `\r` (eski Mac), NEL
    (U+0085) ya da U+2028 satır bitirmez. (3) `#`'ten sonrası not (serbest yazı); önü komut kısmı. (4) Komut
    kısmında kelimeler boşluk ve sekmeyle ayrılır; başka bir kontrol karakteri (U+0000–U+001F, U+007F–U+009F) ya da
    görünmez boşluk (U+00A0, U+1680, U+2000–U+200F, U+2028–U+202F, U+205F–U+2064, U+3000, U+FEFF) varsa satır HATA,
    nedeni karakterin kodu ve adıyla ("U+00A0 bölünmez boşluk; yerine boşluk ya da sekme yazın"): PDF'ten ya da
    web'den kopyalanan ve AltGr+Boşluk'la yazılan bölünmez boşluk gözle görülmez. (5) Sayı yalnız ASCII rakamlı
    ondalık (`[+-]?(rakamlar[.rakamlar] | .rakamlar)[e[+-]rakamlar]`), sonlu; sıfır olmayan ama double'da 0'a
    yuvarlanan (1e-400) HATA. Ortak test dosyası `tez/sim/testler/rota_satirlari.json`: her durumun beklenen kararı,
    satır numarası ve nedeni; iki okuyucuya da aynı baytlar verilir.
- **Katalog** `bloklar/rota.yaml`: `dosya` seçeneği yeni yerleriyle; canlı kısmı durum mesajından (`output`'un
  alanları); metrik yok (Rota bir komut kaynağıdır, ground truth'a göre ölçülen bir şey üretmez; rotanın ne kadar iyi
  yüründüğü `sim_ozet`'in bölüm ölçümlerinde).
- Testler önce: kurulum denetimi sahte HOME ve sahte depoyla (bağlar, worktree, başka klon, eski eklenti, sürümler,
  Gazebo kaydı; gerçek HOME'a dokunmaz; denetimden önce ve sonra dosya ağacı aynı); rota denetimi (her kural, satır
  numarası, JSON); eklentinin okuyucusu ve JSON'u g++ ile (`test_insan_boyu.py`'nin yolu); `sim_rota`'nın kendi dosya,
  tam yol, çakışma; katalog ↔ kod.

## Kabul ölçütleri

Ölçülen değerler `tasks.md`'deki adımlardandır; geçerli olan en son adımdaki sayıdır.

| Ölçüt | Değer | Nerede |
|---|---|---|
| `kur.sh` sonrası sim açılır; PX4 modeli bulur (`SYS_AUTOSTART=22001`) | tuttu; `kur.sh`'sız açılmaz (`model://zemin`); derlemesiz klonda `kur.sh` `HATA` ve 1 | Adım 8, 24, 26 |
| Kameralı simde sim hızı (gerçek zamana oranı; 1,00 = gerçek zamanla aynı) ve kare hızı | 1,000 ve 30 kare/sn (zeminli de) | Adım 8, 24 |
| Kalkış yüksekliği | `MIS_TAKEOFF_ALT` 9; gövde ~9,24 m, kamera ~9,2 m | Adım 9, 15 |
| İnsanın tamamının göründüğü alan (dron düz) | dronun 6,5–28,2 m önü; 13 m'de ±9,4 m yana | Adım 15 |
| Kare koda ulaşır | `kamera_karesi.py` 2304 × 1296 RGB kare aldı; 20 alışta çökme 0 | Adım 16, 26 |
| Rotalar tekrarlanabilir | iki deneme aynı noktada biter (en çok 1 cm); `model_testi` 131,0 sn, `takip_testi` 163,4 sn | Adım 10, 12, 20, 21 |
| `model_testi` kadraj içi bölümleri | insanın tamamı her an görünür (3413 satırın hepsi) | Adım 15 |
| Doğal duruş | sert duruş yok (iki örnek arasında ≤ 0,41 m/s kayıp) | Adım 20 |
| Yön komutuyla dönüş | yürürken 90°: 1,34 sn (insanda 1,46), ters: 2,20 sn (2,22); yana kayma ≤ 0,9° | Adım 21 |
| `cmd_yon` kesilince durma | 1,2 sn | Adım 21 |
| Bozuk komut | NaN komutta insan yerinde kalır, hata satırı çıkar, rota sonra normal yürür | Adım 26 |
| Kayıt | ~50 satır/sn, 37 sütun; kare–satır zaman farkı ≤ 8 ms; kutu gerçek karede insanı sarar; 20 durdurmada hata 0, çıkış 0 | Adım 14, 17, 26 |
| Bölüm yüzdesi | gerçek süreden en çok 4,9 yüzde puanı sapma | Adım 17 |
| `AF_LOS` | 30,3 mesaj/sn; sıra numarası hep +1; uzunluk 1,000000; NaN yok; kayıtla fark ≤ 0,000005 | Adım 22 |
| `AF_LOS` gecikmesi (sim saatiyle; dron havada, `takip_testi`, 5208 mesaj) | ortanca (medyan) 8 ms, en çok 24 ms; PX4'ün aldığı değer aynı. Adım 22'deki 11 / 23 ms bilgisayarın saatiyle tahmindi | Adım 26 |
| Kusursuz kutu (`sim_kutu_paylas`) | her karede bir mesaj: 5569 karenin 5569'u (karesiz kutu 0); damga = karenin damgası; `sim_yon_paylas`'ın aynı karedeki kutusundan fark yalnız float32 yuvarlaması (göreli ≤ 6e-8; Adım 46c'den önce 15 / 1818 karede ≤ 2,45 px); kutu görüntüden ortanca 16 ms önce gelir (sonra gelen 0); insan arkadayken boş kutu (423 kare) | Adım 46 |
| `sim_kutu_paylas` açıkken sim hızı | kapalı / açık / kapalı / açık: 1,000 / 1,000 / 1,000 / 1,000 (iç içe, aynı oturumda, 30'ar sn; 1 dk yük ortalaması 0,12–0,41) | Adım 46 |
| Ground truth yönü (`sim_kutu_paylas`, 8 değer) | yalıtılmış, penceresiz sim (`takip_testi`, Follow Target, 1963 kare): 1963 mesajın hepsi 8 değerli; aynı karenin AF_LOS'uyla (hedef var, 1394 kare) fark 0 (iki float32 aynı); `gercek_degerler.csv`'nin aynı konum satırıyla en çok 4,6e-4° (CSV 5 basamak yuvarlar); uzunluk 1'den en çok 4e-8; 30,3 mesaj/sim-sn, damga arası 32–36 ms; sim hızı kapalı / açık / kapalı / açık 0,969 / 1,000 / 0,999 / 0,979 (iç içe, 30'ar sn; 1 dk yük 3,2–6,3: yavaşlama kutudan değil) | Adım 49 |
| Blok kataloğu (`tez/sim/bloklar/`, 7 dosya) | şemaya uyar; karttaki kod yolları, kısa komutlar, PX4 parametreleri, ayar sınırları, rota ve kayıt seçenekleri kodla aynı (`test_bloklar.py`, 20 test; Kurt'un `AF_*`'ları `TEZ_AUTO_FOLLOW_YAML` ile birleşik ağacın `module.yaml`'ından: 15'i kartta, `AF_ENABLE` açılış ayarı) | Adım 49 |
| SİM kutularının durum mesajı (`/auto_follow/sim_durum`) | yalıtılmış, penceresiz sim, iki koşu: `sim_konum_paylas` ve `sim_kutu_paylas` 1,99–2,01 mesaj/sn, `sim_kayit` 1,95 (51f'den önce 1,6); en büyük mesaj 719 bayt (sınır 2048); betikler kapalıyken 0 mesaj; `no_data` → `running` → `off` | Adım 51 |
| Konum hatası metriği | `hata` 3: ortanca 2,56–2,66 m (p95 3,6–4,2); modelin hatası 2,67–2,72 m, betiğin iç hatası 2,65–2,70 m; kaydın ground truth'uyla bağımsız hesap 2,51–2,64 m; varsayılan ayarlar ve aynı tohumla FOLLOW_TARGET eski betikle bayt bayt aynı | Adım 51 |
| Durum yayınlayan betikler açıkken sim hızı | A / B / A / B = 1,002 / 1,001 / 0,994 / 1,001 (iç içe, 30'ar sim-sn; 1 dk yük 3,9–7,4); ikinci koşuda 0,997 / 0,994 | Adım 51 |
| Kayıt kartında yayın gecikmesi ve slot listesi | `saat.yayin_gecikmesi_ms` 60 (kaynağıyla); `bloklar.yuvalar` 13 slot, Vision'ınkiler durumundan (sahte gönderici, 70 paket), SİM'inkiler ayarlarıyla; eski kartlar okunuyor (test) | Adım 51 |
| PX4 köprüsü: akış ve mesaj | yalıtılmış, penceresiz sim, Kurt'un modlu ikili, dört koşu: `.post` tuttu; akış arm'dan önce; `running` iken `auto_follow_status` saniyede 50 (ortanca); her slot saniyede 9,6–10,4 mesaj; Takip modu ortanca 1,8–2,2 KB (sınır 8 KB), Dron ~0,6 KB; kopan parça bir akışta 3–26, neredeyse hepsi başlıktan sonraki ilk saniyelerde | Adım 52 |
| PX4 köprüsü açıkken sim hızı (RTF) | iç içe B / A (30'ar sim-sn, havada, 7 evre): açık ortalama 0,957, kapalı 0,956; komşu çiftlerde fark ≤ 0,018; 1 dk yük 6–9 (başka ajanlar), yükün oynattığı fark 0,90–1,00 daha büyük | Adım 52 |
| Köprünün işlemcisi (bir çekirdeğin %'si; ölçüt < 10) | havada 9,1–9,8 (52f); AUTO FOLLOW'da 10,4 (yük 8–11) → Gazebo'nun konumları saniyede 10 ile (52i) 8,2 (yük 6,8); ana iş parçacığı 5,1–6,0 (kp'nin hızlı okuması 5,4) | Adım 52 |
| Dosya ULog'unda akış deliği | akış dosya açıkken başlarsa 1,65–1,70 sn, durunca 0,19–0,20 sn; arm'dan önce başlayan akışın uçuşun ULog'unda deliği yok; köprünün olayındaki aralık dosyayla ±5 ms | Adım 52 |
| Kaydedici yeniden başlayınca, köprü habersiz ölünce | PX4'ün kendisi yeniden başlattığı akışı köprü sormadan izledi (3 / 3); öbür durumda 5,1 sn sessizlikten sonra yeniden istedi; `kill -9`'dan sonra yeni köprüyle 4,7 sn'de `running` | Adım 52 |
| Dron kutusunun istenen hızı | AUTO FOLLOW'da `speed_sp` dosya ULog'unun `trajectory_setpoint`'iyle aynı (1230 mesaj, fark ortanca 0,002 m/s, %95 0,005); 1 sim-sn'den eski istek `null` | Adım 52 |
| Follow Target isteği (köprüden) | `DO_SET_MODE (1, 4, 8)`, 1–2 ms'de `accepted` (iki koşu) | Adım 52 |
| Kurulum denetimi (`sim_kur --denetle`) | sahte HOME'la `kur.sh`'tan sonra 12 ✓, 2 uyarı (kısa komutlar worktree'yi gösteriyor: 27.11'in sorunu; `.venv-tez` yok); bozulmuş bağ + silinmiş kısa komutla 2 HATA, çıkış 1; `kur.sh`'tan sonra 0 HATA; testlerde denetimden önce ve sonra dosya ağacı aynı; gerçek kurulumda 0,37 sn | Adım 54 |
| Rota slotunun mesajı (`/auto_follow/sim_durum`, `rota`) | dronsuz, penceresiz sim: 2,13 mesaj/sn (ortanca 500 ms arayla, satır değişince hemen), en büyük 1152 bayt; duraklatılmışken 1,87/sn, `t_sim` sabit; yürünen satırın metni 88 / 88 dosyadakiyle aynı, 66 mesaj çiftinde hareket satıra ters değil; `bolum` 97 / 97 eski biçimde | Adım 54 |
| Kendi rota dosyası ve rota denetimi | `~/auto-follow-rotalar/` ve tam yol; depodakiyle aynı ad reddedildi; okunamayan satır numarasıyla, gönderilmeden; eklentiye gidince Rota slotu `warning` + nedeni; eklenti ve `sim_rota` 36 satırda aynı kabul/ret | Adım 54 |
| Gazebo oturum kaydı | dronsuz ~3,4 MB/sim-dk (uçuşta ~19); LogRecord çalışan dünyaya servisle eklenebiliyor, kaldırılamıyor | Adım 45, 54 |
| `--gecikme 80` | gerçek zaman hızında da, %70 hızla giden simde de 80,0 ms; sim 5 sn duraklatılınca 300 ms'lik gecikme en çok 304 ms | Adım 26 |
| m15 ile kare alırken | gecikme yüzünden reddedilen mesaj 0 (düzeltmeden önce 89–90) | Adım 26 |
| `FOLLOW_TARGET` | PX4 `follow_target` topic'inde konum görünür | Adım 19 |
| İki paylaşan betik birlikte | PX4'ten önce ve aynı anda başlatılınca ikisi de PX4'ü buldu | Adım 26 |
| Follow Target karşılaştırma ölçütü (`takip_testi`, `duz`…`geri`, ~3 m konum hatası) | `FLW_TGT_DST 11.4`, aynı tohumla iki deneme: insanın tamamı kadrajda %67,7 / %67,6, hiç görünmüyor %23,5 / %23,3, ortanca uzaklık 11,2 m. Aynı hesapla 12 m'nin kaydı: %67,8 / %21,4 | Adım 18, 26 |
| Takipte hız ve eğim sınırları (`takip_testi`, ayar başına 2 koşu) | Follow Target 17 m'den girişte PX4 varsayılanıyla (12 m/s, 45°) en çok 10,2 m/s, 8,5 m/s², 43,6°, 152°/s; `MPC_XY_VEL_MAX 5` + `MPC_TILTMAX_AIR 30` ile 5,4 m/s, 5,4 m/s², 28,9°, 103°/s; insanın en az yarısı görüntüde %72,8 → %74,7, insana en yakın 3,5 → 4,6 m; `MPC_ACC_HOR`/`_MAX`/`MPC_JERK_AUTO` değişince uçuş aynı; AUTO FOLLOW (m15) sınırlarla aynı uçar | Adım 55 |
| Terminal temiz | `GST_REGISTRY_FORK=no` ile kesinti 0 | Adım 18 |
| İnsanın boyu (`INSAN_BOYU`) | yan kamerada (bugünkü insan 1,714) 1,50 → 1,496, 1,72 (değişkensiz) → 1,719, 1,85 → 1,843, 2,00 → 2,006 / 1,992 m; tabanlar zeminde; geçersiz değerde (`abc`, `185`) uyarı satırı ve 1,72 m | Adım 44 |
| Boy değişince ayak kayması (bugünkü insana göre fark, basan ayağın hızı) | 1,85 m'de yürürken +0,044 (kalça hızı ölçeklenmeseydi −0,098) m/s, koşarken +0,014 (ölçeklenmeseydi −0,272) m/s | Adım 44 |
| Boy ve sim hızı | dron kamerası açıkken sim hızı eski eklentiyle 1,000, yenisiyle 1,000 (uçtan uca koşuda da 1,000 / 1,000) | Adım 44 |
| `sim_yon_paylas` yeni boyu kullanır | `INSAN_BOYU=1.85` ile `İnsanın boyu 1.85 m (Gazebo'daki insan eklentisinin söylediği).`; kayıtta `person_height` 1.850, `person_z` ≈ 0 | Adım 44 |
| Gazebo penceresi yeni boyu gösterir | pencerenin açılışta aldığı dünya durumunda insanın dört dosyası ölçekli kopyalar (penceresiz denetlendi); gözle: **Ahmet'le bakılacak** | Adım 44 |
| Deneme kaydı | `sim_kayit` iki Follow Target denemesini kaydetti: ULog, gerçek değerler, kamera videosu (QGC'nin yayını, yeniden kodlanmadan), olaylar, Gazebo kaydı, kart; `sim_ozet` ve `sim_karsilastir` (rapor, PlotJuggler düzeni, yan yana video) çalıştı; k1'in iki koşusunda özet sayıları k1'inkiyle aynı (190 + 360 sayı) | Adım 45 |
| Kaydın sim hızına etkisi | kaydedicinin işlemci payı ve sim hızı (iç içe, 27.11): yayın %8, 1,003; eski 720p libx264 yolu %142, 0,938 (kayıt açıkken 0,943 / 0,916 ölçülmüştü) | Adım 45 |
| Testler ve stil | `sim_test` (`pytest tez/sim/testler`): 122 test geçer (Adım 40'ta kalkan üç komutun ve Gazebo korumasının 31 testi çıktı); `ruff check`, `ruff format --check`, `shellcheck`: temiz; değişiklikten önceki betiklerle 77 çıktının 77'si bayt bayt aynı (Adım 27) | Adım 27, 30–40 |
| Testler ve stil (güncel) | 531 test (asıl dal 130; Adım 44: +54, 46: +12, 45: +87, 48: +3, 49: +22, 50: +1, 51: +36, 52: +61, 53: +31, 54: +94; Kurt'un dosyaları (`TEZ_AUTO_FOLLOW_MSG`, `TEZ_AUTO_FOLLOW_YAML`) yokken 2'si atlanır); `ruff check`, `ruff format --check`, `shellcheck`, `test_eski_adlar.py`, `verify_pin.sh --worktree`: temiz | Adım 44–54 |
| rv'nin bulguları (Adım 53) | yan yana video sim saatiyle: iki RTF'li (0,98 / 0,92) gerçek denemede etiket hatası 1,69 → 0,06 sn; geç yeniden başlatmadan sonra Kayıt'ta ULog uyarısı yok, MB büyüyor; yayında kopya kare yok (3662 kare çözüldü), Gazebo'nun karesi = videonunki; ground truth preset'i `sim_ozet`'te 0°; kapanan terminalde kapanış tam (test); köprü Follow Target'ın geç konularında kaydediciyi bir kez yeniden başlatır (test) | Adım 53 |
| Kısa komutlar | `kur.sh` 11 komutu (Adım 48'den beri; `sim_kutu_paylas`, `sim_ozet`, `sim_karsilastir` eklendi) `~/.local/bin`'e kurar, ikinci çalıştırma aynı, yabancı dosyaya dokunmaz, kalkan `sim-ac`, `sim-baslat`, `sim-in`, `sim-kalk` ve `sim-kapat`'ın ve Adım 47'de adı değişen 8 komutun eski adlarının kırık kısayollarını siler, eski adla başka bir klonu gösterene dokunmaz (geçici `HOME`'la); simde `sim_rota` 23.11 provasında kullanıldı; `sim_dur`: **denenecek** | Adım 30, 31, 34, 36, 37, 40, 47 |
| Terminal çökünce Gazebo | Terminator çökünce PX4 kapandı, Gazebo açık kaldı, dron otopilotsuz devrilip döndü (Adım 34). Adım 34–39'da `sim-ac` bunu önlüyordu (GNOME Terminal'in sunucusu çökünce Gazebo kapandı, Adım 36). Adım 40'ta `sim-ac` kalktı: PX4'ün standart davranışı geçerli (Ctrl+C Gazebo'yu da kapatır; terminal kapanırsa Gazebo kalır, `pkill -INT -f "gz sim"`). Simi açıp kapatan arayüz bu korumayı yeniden kuracak | Adım 34, 36, 40 |
| `Waiting for Gazebo world` | nedeni: yalnız `/world/<dünya>/clock`'a abone olan süreç (sim_yon_paylas) varken PX4 dünyayı açık sanıp Gazebo'yu başlatmıyor (ayrı gz bölümünde gösterildi). Adım 33'ten beri sim_yon_paylas saate yalnız dünya açıkken abone: dünya yokken ve kapandıktan sonra PX4'ün denetimi boş (gerçek gz-transport, sahte dünya ve PX4 ile); bu yüzden `sim_yon_paylas` simden önce ya da onunla birlikte başlatılabilir; gerçek simde: **denenecek** | Adım 32, 33, 34 |
| Kilit | `tez/pin/verify_pin.sh --worktree`: KILIT SAĞLAM | Adım 21, 22, 24 |
| Panel | pencere gecikmesi < 20 ms: 11 / 19 ms (deneme programı); tuş → hareket < 100 ms: **ölçülecek**; panel açıkken sim hızı ≥ 0,99: **0,97, tutmuyor** | `panel.md` |

## Kararlaştırılan değişiklikler (uygulandı)

Ahmet'in 22.11.2026 gece verdiği kararlar ve uygulandıkları commit'ler (dal `ozellik/m06-sim-v2`). Ayrıntı
`tasks.md` Adım 26–27'de.

- **K1 — Ayrı portlar.** `konum_paylas.py` PX4'ün onboard payload bağlantısına geçti (varsayılan
  `udpin:127.0.0.1:14030`; `-i 1` ile açılan ikinci PX4'te 14031); `yon_paylas.py` 14540'ta kaldı (standartta Pi
  kodunun portu). Neden: ikisi aynı portu dinleyince aynı anda başlatılırsa biri PX4'ü bulamıyordu. `b2e804f9d7`.
- **K2 — Kayıt.** Sim yeniden başlayınca (sim saati geri gidince) `gercek_degerler.py` uyarır, özet yazar ve 0 ile
  kapanır; önce sessizce bekleyip yeni denemeyi aynı dosyaya yazıyordu. `ad7f08b882`.
- **K3 — `cmd_vel` zaman aşımı: geri alındı** (23.11.2026). Gazebo'nun Teleop paneli (gz-gui 8.4.0) `cmd_vel`'i yalnız
  bir şey olunca yolluyor (düğme sekmesinde tık başına tek mesaj; kaydırma çubuğunda yalnız oynatılınca; klavye
  sekmesinde işletim sisteminin tuş tekrarıyla, ilk tekrar ~0,5 sn sonra; kaynak `Teleop.cc`, `Teleop.qml`). 0,5 sn'lik
  zaman aşımı Teleop'u bozardı. `cmd_vel` Gazebo'nun standart davranışında kalır: son komut yeni komut gelene dek
  geçerlidir; durdurmak için Teleop'un Stop düğmesi ya da sıfır hız. Zaman aşımı yalnız `cmd_yon`'da (panelin
  klavyesi) vardır.
- **K4 — Üzerine yazmama.** `gercek_degerler.py --cikti` var olan dosyayı silmez, hata verir (`7903ee03c0`);
  `kamera_karesi.py` kare adı çakışırsa `_2`, `_3` ekler (`3e65a49c8b`).
- **K5 — `kur.sh`.** PX4 derlenmemişse hiçbir şey yapmadan hata koduyla durur (`42a173c2aa`); `tez/sim`'i gösteren
  bozuk kısayolları ve `exclude` satırlarını siler, ör. silinen `cim_zemin`'inki (`b42d58f0c2`).
- **K6 — Takip uzaklığı.** Uzaklığın ölçüsü Yusuf Kurt'unki (m15): `FLW_TGT_DST 12 → 11.4` =
  (9 − `AF_TGT_HGT` 1,0) / tan 35° (`68a6fecf2d`). requirements.md'ye Ahmet'in cümlesi bozulmadan not düşüldü;
  Follow Target yeniden ölçüldü (Kabul ölçütleri). `AF_LOS`'un noktası insanın ortası (0,86 m) kalır; Kurt'a "simde
  `AF_TGT_HGT` 0,86 birebir tutar" diye yazılacak.
- **K7 — Ortak modül.** Betiklerde tekrarlanan adlar, insanın ölçüleri, topic adları ve kamera hesabı
  `tez/sim/sim_ortak.py`'de (`25608da0c3`); kayıt satırı tek sütun tablosundan (`6ab4cd854f`).
- **K8 — Standartlar.** Tip ipuçları ve docstring (`a3439a29d7`), `tez/sim/ruff.toml` + `ruff format` /
  `ruff check` (`da3473757a`), pytest testleri (`2d72c1a994`, `d9f30095e1`, `285cb9b205`, `55bbc7df61`), bu
  `spec.md`; commit başlığının ilk satırı ≤ 72 karakter (Adım 25'ten beri).
- **K10 — Rota ve bölüm başına geçiş** (23.11.2026). Yeni bir rota ya da bölüm başlatılınca insan, rotanın ilk
  satırının hızıyla (`takip_testi`'de 1,6 m/s) yürümek yerine başladığı noktaya 3,5 m/s koşar (rotalardaki koşu
  hızı; son 3 m'yi 1,6 m/s yürür ki noktada dursun), durur, sonra rota kendi satırlarıyla başlar. Geçiş rotaya
  sayılmaz: `/model/insan/bolum` `"<rota> <bölüm> başına gidiyor"` der (yüzde yok), kayıtta `route` dolu, `section`
  ve `progress` boştur. İnsan 0,5 m'den yakınsa geçiş olmaz. Işınlama yok: dron takip ederken insanın birden yok
  olması takip kodunu yanlış sınar. Sayılar `InsanHareket.cpp`'nin başında (`kApproach...`).

Ayrıca ikinci görüşte bulunan kesin hatalar simde doğrulanıp her biri ayrı commit olarak düzeltildi (Adım 26, 28
commit). Arayüzü etkileyenler: `AF_LOS` gecikmesi ve `--gecikme` sim saatinden hesaplanır (`241d17a8fd`); NaN /
sonsuz içeren `cmd_vel` / `cmd_yon` komutları atılır (`1de1e47d1f`); `yon_paylas.py` seçenekleri aralık dışındaysa
hata verir (`fb9ac2ae21`); paylaşan betikler `kill -INT` / `-TERM` ile düzgün durur (`5eae4f0730`). Gazebo'yu
dinleyen sekiz betiğin hepsi kapanırken Python'u kapatmadan `os._exit` ile çıkar; yoksa gz-transport'un iş parçacığı
"terminate called without an active exception" ile çökebiliyordu (`sim_ortak.run_script`, Adım 59).

`sim_karsilastir` denemeleri hepsinin kaydettiği ortak kısımda karşılaştırır (Adım 60): rotanın ilk *T* saniyesi, *T* en
kısa kayıt (elle takipten çıkarılan denemede o anda biter). Sıra: takip moduna girdi mi → kopmadı mı → hepsi koptuysa
daha geç kopan → insanın en az yarısı görüntüde (%, `sim_ozet`'in ölçüm işleviyle); ilk fark karar verir, eşik yok (m01).
Karar cümlesi dayandığı kısmı ve süresini yazar; kayıt uzunlukları farklıysa rota boyu sayılarında kalın işaret yoktur,
kalın işaret yalnız kararın ayıramadığı denemeler arasında konur. `karsilastirma.txt`, terminal ve rapor aynı kararı
yazar. Raporda ayarlar ayrı bir tablodadır; programların tam yolları ve komut satırları ayrı, küçük bir listededir.
Karar yalnız karşılaştırılan kısma (rotanın `[0, T]` aralığına) bakar (Adım 60c): rota başlamadan olan bir kopuş sayılmaz;
rotadan önce takip modundan çıkıp bir daha girmeyen deneme "takip moduna girmedi" sayılır; kayıt uzunlukları en çok bir
satır (0,02 s, kaydın kendi adımı) farklıysa kısım aynı sayılır; ozet'in bilmediği bir bölümü olan rotada (`model_testi`, kendi rota dosyası;
`ozet.measured_sections`: bilinen bölümleri de ayrı ölçülmez; 07.12 kucuk_0712) ya da rota başa sarıldığı için hiçbir
bölüme girilmemişse karşılaştırma yine yazılır, kısım yalnız uzunluğuyla anlatılır.
Özet, Vision zincirinin kayıttan sonra yazdığı satırları saymaz (04.12'nin Adım 61a'sı): `algilama.csv` ve `af_los.csv`'de,
zamanı ground truth'un son satırından 0,02 s'den (bir satır) fazla sonra olan ilk satır ve ardındakiler okunmaz; sim saatinin 2 saniyeden
çok geri gittiği satır (sim yeniden açılmış) ve ardındakiler de. Dosyalar değişmez; kayıttan önceki satırlar kalır. Hiç satır
kalmazsa zincir dosyası yokmuş gibi özetlenir. Sınırlar (r13): ground truth erken kesilirse sonrası sessizce sayılmaz; gecikme ile "her N
karede bir"
birlikteyse son mesajlar sayılmayabilir; zincir kayıtta hiç satır yazmadıysa yeni simin satırları sayılır.
`sim_karsilastir` iki satırdan az kaydı olan bölümü ölçmez (Adım 61b): tabloda ve bölüm grafiğinde "–" gösterir, "en zayıf bölüm"ü yalnız ölçülen
bölümlerden seçer, rapor yazılır. Karar karşılaştırılan kısımdan verilir; kopma durumu ayırmıyorsa ve görüntü payı ölçülemiyorsa "Karar yok: insanın
görüntüdeki payı bu kısımda ölçülemedi" der, kimse kazanmaz. Sınır: kayıt eski rotanın sonunda başladıysa denemelerin farklı anları
karşılaştırılır ve uyarı yoktur; kayıttan önce eski rota durdurulur.
Vision zincirinin deneme klasörüne yazdığı `tarif.yaml`'da (çalışan ayarlar `tarif` altında, blokların dosyası ve
sha256'sı `bloklar` altında) kart preset'in adını, modeli ve güven eşiğini buradan alır; `ozet.txt` "Vision zinciri"
satırında yazar (Adım 61).

## Varsayımlar

Ortak spec'ler (m03 eksenler, m04 haberleşme, m05 ICD) yazılmadı. Aşağıdakiler bu simde kullanılan varsayımlardır,
kesinleşmiş değildir; ortak spec yazılınca bu spec ve betikler ona göre güncellenir.

- **Eksenler.** Gazebo dünyası ENU: x doğu, y kuzey, z yukarı [m]; yön 0 = doğu, sola (saat yönünün tersi) +.
  Rota dosyaları, `cmd_yon` ve kayıttaki yerler bu eksendedir. `los_x/y/z` ve `AF_LOS` `data[0..2]` PX4 gövde
  ekseni FRD'dedir (ileri, sağ, aşağı), gövdeye bağlıdır (dronun eğimi geri alınmaz). Görüntüde piksel u soldan, v
  üstten. Gazebo ↔ PX4 NED dönüşümünü PX4'ün kendi köprüsü yapar.
- **`AF_LOS` mesajı.** Biçim m15'in Pi'den beklediği biçimdir (Pi ↔ Pixhawk ICD'si yazılmadı): `DEBUG_FLOAT_ARRAY`,
  ad `AF_LOS`, `data[0..5]` yukarıdaki gibi; "hedef var" eşiği insanın %50'si; hedef yokken son geçerli yön. ICD
  başka bir mesaj, frekans ya da "hedef yok" davranışı seçerse betik değişir.
- **Kusursuz kutu konusu ve ground truth yönü.** `/model/insan/kutu`, `gz.msgs.Float_V`, `data = [u_min, v_min,
  u_max, v_max, görünen, los_x, los_y, los_z]` ya da `[]`: m12'nin önerdiği biçim (m12 spec'i, "Varsayımlar",
  "Simin gerçek yönü (m06 ↔ m12 sözleşmesi)"; gerekçe `~/Desktop/Follow/3_m06_Simulasyon/Deneme/acik_bloklar_vision/`);
  adı ve biçimi m06 belirler, Vision onu `sim` profilinde değer olarak tutar ve "en az 5 değer" okur. Yön AF_LOS'unki
  gibi insanın ortasına ve gövde eksenindedir (aşağıdaki iki madde). Kutu ayakta duran insan ölçülerinin (boy, omuz, kalça) kutusudur, insan
  ağının ya da etiketçinin çizeceği kutu değil; algılama modelinin kutusu biraz farklı olabilir (m08/m10).
- **Blok kataloğunun şeması** (gereksinim 12; **H23**: şema m20 spec'inin eki mi, çatıda m03 mü, karar bekliyor; o
  gün oraya taşınır). m12 spec'inin "Varsayımlar"ındaki şemanın anahtarları, türleri ve kuralları (`slot` dosya adıyla
  aynı, bilinmeyen anahtar hata, varsayılan en az ile en çok arasında, seçeneğin `ayarlar`'ı kartın `ayarlar`'ında)
  aynen; `order` 7–13 (Vision 1–6). Dört alan adı Türkçe (Ahmet, 28.11, Adım 50; öbürleri İngilizce): kartta ve
  seçenekte `ayarlar` (eski `settings`), kartta `metrikler` (`metrics`), metrikte `gercek` (`ground_truth`: ground
  truth'a göre mi); dördüncüsü `yuvalar` (`slots`) yalnız zincirin durum mesajında. Slot kimliği `ground_truth`
  (dosya adı) bir değerdir, alan adı değil: değişmez. m06'nın üç eki (Vision'ın okuyucusu vb'nin dalında `row` ve
  `params`'ı da tanıyor):
  - `row` (zorunlu): `pipeline` (şeritteki 7. ve 8. kutu), `sim` (SİM satırı), `konum` (konum hattı); tasarım §4.2.
  - seçenekte `params` (isteğe bağlı): PX4 parametresinin adı → bir satırlık Türkçe açıklama. Açıklama, birim, en az,
    en çok, varsayılan derlemenin `parameters.json`'undan; değer PX4'ten (tasarım §5.3: kopyalanmaz).
  - `swap` değerleri tasarım §3'ün "Değişince" sütunundan: kartta `live` | `restart` | `build` (kod değişirse PX4
    yeniden derlenir) | `sim_restart` (sim kapanıp yeniden açılır); ayarda `live` | `recipe` | `restart` |
    `sim_restart`. `only`: `sim` | `pi` (Vision'daki gibi; `pi` = gerçek uçuş).
  Arayüz iki kataloğu tek okuyucuyla okumak isterse bu üç ek m12'nin şemasına da yazılır (H23 kararıyla birlikte).
- **SİM kutularının durum mesajı, sürüm 1** (gereksinim 13; **H23** ile aynı yere taşınır: zincirin durum mesajı
  sürüm 2'si ve katalogla birlikte). Konu `/auto_follow/sim_durum`, `gz.msgs.StringMsg`, `data` tek satır JSON
  (UTF-8, ≤ 2 KB). Bir mesaj bir slot. Zarf: `surum` (1; Vision'ın zarfındaki adla), `program` (yayınlayan kısa
  komut: `sim_konum_paylas` | `sim_kutu_paylas` | `sim_kayit`), `t_sim` [s] (betiğin bildiği son sim saati ya da
  `null`). Gövde: Vision sürüm 2'deki bir `yuvalar` öğesinin bütün anahtarları, hep aynı anahtarlarla: `slot`
  (katalogdaki kimlik), `option` (katalogdaki seçenek), `name` (betiğin dosyası ya da kaydın klasörü), `status`
  (`running` | `warning` | `no_data` | `stopped` | `off`), `reason` (Türkçe ya da `null`), `hz` (son 2 sn'de
  saniyedeki çıktı, duvar saatiyle, ya da `null`), `ms` (`null`: bu betiklerde kare başına iş süresi ölçülmüyor),
  `input`, `output` (küçük özet ya da `null`), `ayarlar` (o anki değerler), `metrikler` (en az `window_s`, son 30
  sim-sn), `gercek` (bool: metrikler ground truth'a göre mi). Ek anahtar yalnız `kayit`'ta: `warnings` (Türkçe
  uyarıların listesi; `reason` ilki). Birimler: konum [m] Gazebo dünyasının ekseninde (x doğu, y kuzey), açı [°],
  hız [m/s], boyut [MB], süre [s]. Örnek (sayılar örnek):
  ```json
  {"surum": 1, "program": "sim_konum_paylas", "t_sim": 118.25, "slot": "konum_kaynagi",
   "option": "sim_konum_paylas", "name": "konum_paylas.py", "status": "running", "reason": null, "hz": 4.0,
   "ms": null, "input": {"t": 118.24, "position": [21.31, 4.02]},
   "output": {"position": [19.12, 5.77], "speed": [1.48, 0.03], "model_error_m": 2.61},
   "ayarlar": {"hata": 3.0, "dolasma": 60.0, "guncelleme": 1.0, "hiz_gurultusu": 0.03, "tohum": 7},
   "metrikler": {"window_s": 30, "messages": 120, "msg_hz": 4.0, "pos_err_median_m": 2.9,
                 "pos_err_p95_m": 4.1, "model_err_median_m": 2.6}, "gercek": true}
  ```
  `ground_truth`: `input {t, age_ms}` (karenin eşlendiği konumların yaşı), `output {box [u_min, v_min, u_max,
  v_max] | null, visible, direction [x, y, z] | null, right_deg, down_deg, range_m, target}`; metrikler `frames`,
  `msg_hz`, `frames_without_box`, `empty_share`, `target_share`. `kayit`: `output {recording, folder, video,
  duration_s, wall_s, files {<dosya adı>: MB | null}, rtf}`; metrikler `size_mb`, `duration_s`, `files_ok`. Okuyan
  (arayüz) her slotun son mesajını tutar; 2 sn mesaj gelmezse kutu "bilgi yok" (gri): betik çalışmıyor.
- **PX4 köprüsünün mesajı, sürüm 1** (gereksinim 14; **H23** ile aynı yere taşınır). UDP `127.0.0.1:5613`, bir
  datagram bir slot, tek satır JSON (UTF-8, ≤ 8 KB, Vision zincirinin durumu gibi; NaN'lar `null`). Zarf ve gövde SİM kutularının mesajıyla aynı
  anahtarlar (`surum` 1, `program` `sim_px4_kopru`, `t_sim` = PX4'ün son bilinen saati [s] (SITL'de sim saati), `slot`,
  `option`, `name` `px4_kopru.py`, `status`, `reason`, `hz`, `ms` `null`, `input`, `output`, `ayarlar`, `metrikler`,
  `gercek`). `status`: `running` (akış geliyor), `warning` (yol C, ya da Kurt'un konusu yok ya da son örneği 1 sim-sn'den
  eski: o zaman `input` ve `output.auto_follow` `null`, `reason` kaç sn'dir gelmediğini söyler; Adım 56), `no_data` (PX4 bekleniyor,
  akış başlıyor; PX4 yeniden açılınca da), `stopped` (PX4 3 sn'dir susuyor), `off` (köprü kapanıyor). `hz`: slotun ana konusunun son 2 sn'de
  saniyedeki örneği (`auto_follow_status`, `vehicle_local_position`). `option`: o anki uçuş modu kataloğun seçeneği
  olarak (`auto_follow` = nav_state Kurt'un `mode_nav_state`'i ya da 23, `follow_target` = 19, `hold` = 4; başka bir
  modda `yok`, adı `output.mode`'da). `ayarlar`: o seçeneğin kartındaki PX4 parametrelerinin ULog'daki değerleri
  (Dron'da `dron.yaml`'ınkiler). Takip modu (sayılar örnek, kısaltılmış):
  ```json
  {"surum": 1, "program": "sim_px4_kopru", "t_sim": 152.36, "slot": "takip_modu", "option": "auto_follow",
   "name": "px4_kopru.py", "status": "running", "reason": null, "hz": 50.0, "ms": null,
   "input": {"los_seq": 3381, "los_age": 16.0, "los_target": true},
   "output": {"source": "ulog_akisi", "mode": "AUTO FOLLOW", "nav_state": 23, "armed": true,
     "auto_follow": {"state_name": "STATE_TAKIP", "check_name": "CHECK_OK",
       "check": {"check_result": 0, "accept_count": 3301, "no_target_count": 52, "latency": 20.0, "...": "..."},
       "geometry": {"depression": 0.571, "height_diff": 8.37, "range_meas": 11.9, "...": "..."},
       "filter": {"target_est_ned": [41.2, 13.0], "target_vel_ned": [1.4, 0.1], "filter_updated": true},
       "guidance": {"range_est": 11.8, "range_desired": 11.9, "vel_cmd": [1.38, 0.12], "yaw_frozen": false, "...": "..."},
       "state_machine": {"mode_active": true, "state": 1, "lost_time": 0.0, "hold_request_count": 0, "...": "..."},
       "other": {}},
     "follow_target": null,
     "series": {"t": [152.28, 152.30, 152.32, 152.34, 152.36], "speed_cmd": [1.39, 1.39, 1.38, 1.38, 1.38],
                "tilt_deg": [6.1, 6.1, 6.0, 6.0, 6.0], "state": [1, 1, 1, 1, 1]},
     "last_request": null},
   "ayarlar": {"AF_VEL_MAX": 5.0, "AF_K_FF": 1.0, "AF_TRK_ANG": 35.0, "...": "..."},
   "metrikler": {"window_s": 30, "in_view_share": 96.4, "lost_count": 2, "lost_max_s": 0.18, "range_err_m": -0.31,
                 "tilt_max_deg": 14.2, "rate_max_dps": 88.0, "hold_count": 0}, "gercek": true}
  ```
  `output.follow_target` Follow Target'ın konuları akışta varken `{"target": {...}, "estimator": {...}, "status":
  {...}}` (alanlar PX4'ün adlarıyla; bir konu yalnız son örneği 1 sim-sn'den gençken: Follow Target'ın tahmincisi modla
  durur, son örneği "geçerli" kalır), hiçbiri yoksa `null` (Adım 56, r2'nin O1'i). `output.series`: son mesajdan beri gelen her `auto_follow_status`
  örneğinin sim saati, istenen yatay hızı [m/s], o anın eğimi [°] ve durumu. Dron: `input {vel_sp [m/s, NED] | null}`
  (`trajectory_setpoint`; AUTO FOLLOW'da z `null`, son istek 1 sim-sn'den eskiyse bütünü `null`), `output {source,
  mode, nav_state, armed, vel [m/s, NED], speed_sp, speed, tilt_deg, rate_dps}`, metrikler `vel_err_median`, `tilt_max_deg`. Birimler: Kurt'un alanları onun birimleriyle (açılar
  radyan, uzaklık m, gecikme ms), eksen NED; türetilenler (eğim, açısal hız) derece. Okuyan (arayüz) her slotun son
  mesajını tutar; 1 sn mesaj gelmezse "köprü çalışmıyor" (gri). Yol C'de `output.source` `px4_listener`, `ayarlar` boş,
  Follow Target'ın konuları ve `trajectory_setpoint` yok; eğim ve açısal hız bağlantının ATTITUDE'undan, ölçülen hız
  GLOBAL_POSITION_INT'ten.
- **Köprünün istek kanalı.** UDP `127.0.0.1:5612`, tek satır JSON. İstek `{"request": "mode", "mode":
  "follow_target"}`; cevap isteği yollayan adrese `{"request": "mode", "mode": "follow_target", "result": "accepted" |
  "rejected" | "no_answer" | "no_link" | "unsupported", "reason": <Türkçe> | null, "t_sim": ...}` (ACK'in sonucu:
  0 → accepted, öbürleri rejected; PX4 bağlantısı yoksa no_link). Son istek ve cevabı Takip modu mesajında
  `output.last_request`. Portlar Vision'ın 5610 (durum) / 5611 (ayar) ve `sim_kayit`'in 5614'üyle çakışmaz; m20'nin
  "öneri 5613"ü.
- **Köprünün olay satırları** (`olaylar.txt`, kaynak `kopru`; `t_sim` PX4'ün saati): `ULog akışı başladı` (not:
  `PX4'ün ULog dosyasında delik <başı>–<sonu> s (<süre> s); başlık <n> parça`), `ULog akışı kesildi` (`<s> s parça
  yok; yeniden isteniyor`), `ULog akışı istenemedi` (nedeni), `yol C: canlı akış yok` / `yol B: canlı akış yeniden
  var`, `ULog akışı durduruldu` (`LOGGING_STOP; PX4'ün ULog dosyasında ~0,2 s delik`), `istek: Follow Target`
  (cevabı). `sim_ozet` deliği notun sayılarından değil, ULog'un kendisinden ölçer; olay yalnız nedenini söyler.
- **Rota slotunun durum mesajı** (gereksinim 15; SİM kutularının durum mesajıyla aynı konu, zarf ve anahtarlar;
  **H23** ile aynı yere taşınır). `program` `InsanHareket` (Gazebo eklentisi; kısa komut değil), `t_sim` sim saati,
  `slot` `rota`. `option`: depodaki rotanın adı (`model_testi`, `takip_testi`), kendi dosyasında `dosya`, rota yokken
  insanı klavye komutu (`cmd_vel` ya da `cmd_yon`) yönettiyse `klavye`, hiçbiri değilse `yok`. `name`: rota dosyasının
  tam yolu (rota yokken `null`). `status`: `running` (rota yürünüyor ya da klavye), `warning` (son rota isteği
  reddedildi, `reason` nedeni: insanı hiçbir şey yürütmüyorsa bir sonraki isteğe ya da klavye komutuna kadar; bir rota
  ya da klavye sürüyorsa 10 sn (duvar saati), sonra kutu yine `running`; rota bitince, klavye komutunda ve başlayan
  istekte kalkar; hata her durumda `output.request`'te kalır; Adım 56, r2'nin D5'i), `no_data` (rota yok; `reason` "rota yok"). `hz` ve `ms`
  `null` (eklentinin kare başına çıktısı yok). `input {command}`: `rota` | `klavye` | `null`. `output`: `route` (ad),
  `section` (ilk bölümden önce `null`), `percent` (tam sayı; başına giderken `null`), `approach` (bool), `line` (yürünen
  satırın dosyadaki numarası, 1'den; başına giderken ve rota yokken `null`), `text` (o satır dosyada yazıldığı gibi,
  notuyla; en çok 200 karakter), `job` (`git` | `don` | `bekle`), `request {data, result: started | error, reason}`
  (son istek). `ayarlar {}`, `metrikler {"window_s": 30}`, `gercek` false. Örnek:
  ```json
  {"surum": 1, "program": "InsanHareket", "t_sim": 52.316, "slot": "rota", "option": "takip_testi",
   "name": "~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/models/insan/rotalar/takip_testi.txt",
   "status": "running", "reason": null, "hz": null, "ms": null, "input": {"command": "rota"},
   "output": {"route": "takip_testi", "section": "donus", "percent": 41, "approach": false, "line": 57,
              "text": "git   44     30    1.6      # ...", "job": "git",
              "request": {"data": "takip_testi donus", "result": "started", "reason": null}},
   "ayarlar": {}, "metrikler": {"window_s": 30}, "gercek": false}
  ```
  Okuyan (arayüz) 2 sn mesaj gelmezse "bilgi yok" (sim kapalı ya da eski eklenti). Eklenti kapanırken `off`
  yollamaz (dünya kapanıyor; Gazebo'nun mesajlaşması o an kapanabilir); arayüz bunu 2 sn kuralıyla görür.
- **Kurulum denetiminin JSON'u** (`sim_kur --denetle --json`; arayüzün Yardım → Kurulum denetimi'si okur). Tek JSON
  nesnesi: `surum` 1, `repo {path, branch, commit, worktree (bool), main}` (`main`: asıl klon; worktree değilse
  `path`), `checks` (liste; her biri `group` (`px4` | `baglar` | `eklentiler` | `kisa_komutlar` | `python` |
  `gazebo_kaydi`), `name`, `status` (`ok` | `warning` | `error`), `text` (Türkçe), `fix` (Türkçe açıklama ve komut
  satırları, ya da boş liste), `details` (sayılar, yollar)), `counts {ok, warning, error}`. Komutlar Ahmet'e verilen
  komutların kuralıyla yazılır (`~`'lu, tek iş).
- **Rota denetiminin JSON'u** (`sim_rota --denetle <rota> --json`): `surum` 1, `route`, `file`, `own` (bool: depo
  dışı), `ok` (HATA yok), `errors` ve `warnings` (her biri `{line, text}`; `line` dosyanın satırı ya da `null`),
  `sections [{name, line}]`, `jobs [{line, text, job, section, ...sayılar}]`, `length_m`, `duration_s`.
- **Yayın gecikmesi deneme başına ölçülmüyor.** Ölçmek için yayın karesini aynı anın Gazebo karesiyle eşlemek gerekir
  (k2'nin yöntemi: iki video, en benzer kare); kayıt sırasında Gazebo'nun 9 MB'lık karelerini almak simi yavaşlatır.
  Bu yüzden kart k2'nin aynı yayın yolundaki ölçümünü yazar ve kaynağını söyler (`saat.yayin_gecikmesi_kaynagi`).
  GstCameraSystem ya da kodlama ayarı değişirse yeniden ölçülür (H28).
- **Vision durumunun kayda gelmesi.** Zincirin durumu profildeki adres listesine gider (varsayılan `127.0.0.1:5610`,
  arayüz dinler). `sim_kayit` 5610'u dinlemez (UDP'de ikinci dinleyici paketleri arayüzden çalar); kendi portunu
  dinler (`--vision-durum`, varsayılan 5614). Zincirin profiline bu adres eklenince (`durum.adresler: [...5610,
  ...5614]`; Vision'ın işi, bu dalda yapılmadı) kart Vision slotlarını yazar; eklenmezse "yok".
- **Hedef noktası.** `AF_LOS` ve `range` insanın ortasına (ayak tabanından 0,86 m) göredir; m15 1,0 m kabul ediyor
  (K6).
- **Birimler.** Kayıtta m, m/s, radyan; rota dosyasında derece ve derece/sn; gecikme ms; görüntü piksel.
- **`FOLLOW_TARGET` telefonu taklit eder.** Hız ve hata modeli bir tahmindir; gerçek telefon GPS'iyle
  karşılaştırılmadı. Konum, dünyanın sıfır noktasındaki enlem/boylamdan hesaplanır; yükseklik insanın ayak
  tabanıdır.
- **Kamera montajı.** 9 cm önde, 3,5 cm altta, 35° aşağı: tahmindir, gerçek dronda ölçülecek. Lens bozulması ve
  gürültü yok (m09 kalibrasyonundan sonra eklenebilir).
- **Araç.** Kütle ve atalet standart X500'dür (gerçek kütle m21'de ölçülecek). Simde rüzgâr yok.
- **İnsan.** Boy açılışta seçilir (varsayılan 1,72 m); omuz eni 0,5 m ve kalça 1,0 m dosyalardaki 1,716 m'lik insanındır,
  başka boyda aynı oranla büyür (`sim_ortak.person_of`); kutu ve `visible` ayakta duran bu ölçülere göredir.
  `AF_TGT_HGT` 0,86 kalır (varsayılan boyun yarısı): gerçek uçuşta da insanın boyu bilinmez; başka boyda `sim_yon_paylas`
  insanın gerçek ortasına nişan alır, Kurt'un modu 0,86 m'yi varsayar (1,85 m'de 0,065 m fark).
- **Vision kayıtlarının dosya sözleşmesi** (m12 spec taslağının "Varsayımlar"ı ve gereksinim 10'u ile aynı; ortak
  spec m05 kesinleştirir): zincir `--kayit <deneme klasörü>` (ya da `~/auto-follow-kayitlar/denemeler/aktif`) ile
  başlatılırsa o klasöre yazar:
  `algilama.csv` (kare başına): `kare_no, t_kare, t_bitti, t_duvar_gelis, t_duvar_bitti, model_ms, atlanan,
  kutu_sayisi, secilen, guven, u_min, v_min, u_max, v_max, kutular, hata`;
  `af_los.csv` (karar başına): `seq, t_kare, t_gonderim, t_duvar_gonderim, los_x, los_y, los_z, yas_ms, hedef, karar,
  gonderildi, duvar_gecikme_ms, sec_ms, yon_ms, kare_no` (`kare_no` kararın karesi, `algilama.csv`'dekiyle aynı; en
  sonda, 30.11'den önceki kayıtlarda yok, onlar da okunur); `karar` ∈ {gonder, yok, bekle, eski, durdu} (durum JSON'u, UDP 5610);
  `tarif.yaml` (`ad`, `algilayici: {model, sha256, guven}`, `vision_commit`); `olaylar.txt`'ye satır ekler:
  `<t_sim>\tvision\t<olay>\t<not>` (dosyayı ekleme kipinde açar, `flock` alır, tek satır yazar).
  `t_kare`, `t_bitti`, `t_gonderim` sim saatinde [s]; `t_duvar_*` duvar saatinde; kutu tam çözünürlükte piksel.
  `sim_ozet` yalnız bulduğu sütunları kullanır: yakalama (görünen ≥ 0,5 iken seçilen kutunun gerçek kutuyla IoU'su ≥ 0,3),
  IoU, yanlış alarm, model süresi; AF_LOS'ta yön farkı (insanın tamamı görünürken), "hedef var" uyuşması, gecikme
  (`yas_ms`), hız. Kare ↔ ground truth eşleşmesi `sim_yon_paylas` ve `sim_kutu_paylas`'ınkiyle tek kural
  (`sim_ortak.place_index`, Adım 53): `t_kare`'den geç olmayan en yeni `gercek_degerler.csv` satırı, en çok 20 ms
  (bir poz aralığı) önce; yoksa kare eşlenmez (`kare_eslesen`).

## Görsel tasarım

`planning/visuals/` yok. Panelin görünüşü `panel.md`'de; çalışan tasarım örneği depoda değildir
(`~/Desktop/Follow/3_m06_Simulasyon/Arayuz_Arastirmasi/tasarim/v10/panel.html`). Sahnenin görünüşü (zemin, yol)
eski simle yan yana karşılaştırılarak seçildi (Adım 24).

## Yararlanılan hazır kod

**PX4'ün hazır simülasyonu**
- `Tools/simulation/gz/worlds/default.sdf` `duz_alan`'ın temeli; `x500` modeli ve `4001_gz_x500` airframe'i
  dronun temeli; `x500_mono_cam` / `4010` kameralı modelin biçimi. Kilitli dosyalar değiştirilmez, yanlarına
  kısayol konur.
- PX4'ün Follow Target modu kendi takip kodumuzla karşılaştırma ölçütüdür; `GstCameraSystem` H.264 yayınını verir.

**Gazebo'nun kendi araçları**
- `<actor>` ve Fuel "actor" modeli; standart mesajlar `Twist` ("cmd_vel"), `CmdVel2D`, `StringMsg`, `Clock`.
- Pencerenin Teleop (`cmd_vel` ile klavye), Topic Echo (`/model/insan/bolum`) ve Follow araçları; panel gelene
  kadar sim bunlarla yönetilir.

**Eski sim (`ozellik/m06-sim-ortami`, yalnız başvuru)**
- İnsanın düzeltilmiş hareket dosyaları oradan alındı; zeminin ve `ruff` ayarının tarifi oradan izlendi. Başka
  dosya getirilmez.

## Kapsam dışı

- İnsan algılama, modelin seçimi ve laptop'ta Hailo'suz algılama (m07, m08).
- Pikselden yöne ve gövde eksenine dönüşüm (m10), hedef seçimi ve "hedef yok" kararı (m11), Pi'den PX4'e gönderim
  (m12): `yon_paylas.py` yalnız simin gerçeğini gönderir.
- Takip kontrolü ve PX4 takip modu (m13, m15, m16).
- Ortak eksen, haberleşme ve ICD tanımları (m03, m04, m05).
- Kalabalık ya da birden çok insan; kendi başına hareket eden insan.
- Gazebo Classic; PX4'ün kilitli dosyalarında ya da `Tools/simulation/gz`'de değişiklik.
- Lens bozulması, görüntü gürültüsü, rüzgâr (gerçekçilik Açık konular'da).
- Panelin "Sonraya bırakılanlar" listesi (`panel.md`).

## Açık konular

**Gerçekçilik (Aşama 3; araştırıldı, Ahmet seçecek).** Kararlar kod yazılmadan bu spec'e yazılır.
- Çevre: güneşin yüksekliği (bugün PX4'ün 51,3°'si; tezin uçuş yeri ve mevsiminde daha alçak), gökyüzü (gz 8'de
  sis / bulut yok), yeni ortamlar. Zemin yöntemi dünya başına ~36 MB tutuyor; depo büyümesi 50 MB'ı geçecekse önce
  Ahmet'e sorulur.
- İnsan modeli: bugünkü modelin giysi renklerini değiştirmek mi, başka model mi (lisans uygunluğu; ör. Mixamo
  yasak). Araştırma raporları depoda değil.

**Panel** (`panel.md` Açık konular)
- Panel açıkken sim hızı 0,97 (hedef ≥ 0,99); görüntüyü H.264 yayınından almak denenecek.
- Panelin depodaki yeri ve adı; tuş → hareket gecikmesi gerçek panelle ölçülecek.
- Panel C++ olduğu için `seen_by_camera` hesabı (`sim_ortak.py`, Python) ona nasıl taşınacak; hesap tek yerde
  kalmalı.
- Görüntü aboneliği: penceresiz, yalıtılmış simde dizüstünün dış ekran kartı 5 sn çizim olmayınca uyuyor; yeni bir
  görüntü abonesi gelince sim ve PX4 kartın uyanmasını ~1–1,5 sn bekleyip duruyor (Adım 26). Standart simde kamera
  sürekli çizildiği için olmaz (koddan; ölçülmedi). Panel aboneliği bırakmamalı, gecikmeyi sim damgasıyla göstermeli.

**Bilinen sınırlar (Adım 26–27)**
- `InsanHareket`'in yok edilme sırası tam çözüm değil: Gazebo'nun nesnesi o an çalışan bir geri çağrıyı beklemiyor;
  sim kapanırken çok nadiren silinmiş belleğe dokunabilir.
- Kayıt yeniden başlamayı ancak dronun ve insanın yeri gelince anlıyor; dron dünyadan silinirse (PX4'süz simde dünyayı
  sıfırlamak) bir şey yazmadan bekliyor.
- Dünya sıfırlanınca `insan_izle` (0, 0)'a gidiyor (dünyada 13, 0); rota verilince düzeliyor. Dünya sıfırlanmamalı.
- `kur.sh`, gösterdiği yer `..` içeren biçimde yazılmış bozuk kısayolu silmiyor (kendi kurduklarında bu olmaz).
- Aynı anda alınan kareler aynı ada yazıyordu; Adım 28'de düzeltildi (ad çakışırsa `_2`, `_3`…).
- `cmd_vel`'de zaman aşımı yok (K3): komutu gönderen program kapanırsa insan son komutla yürümeyi sürdürür; Teleop'ta
  Stop ile ya da sıfır hızla durur.
- `konum_paylas.py` `FOLLOW_TARGET`'i 0,26 sn'de bir gönderiyordu (saniyede ~3,85); Adım 28'de düzeltildi
  (saniyede 4,0).
- Dünya dosyasındaki kalça yüksekliği ve eklentinin topic adları Python'dan okunamıyor; `test_tek_kaynak.py` onları
  `sim_ortak.py` ile karşılaştırıyor.

**Standartlarla çözülmemiş gerilimler**
- `standards/global/error-handling.md` (Python): "'hedef yok' bilgisini gönder, eski veriyi tekrar gönderme";
  `AF_LOS` hedef yokken son geçerli yönü (`data[5]` 0 ile) gönderir. m15'in beklediği biçim; ICD (m05) karara bağlar.
- `standards/simulation/gazebo.md`: tez modeli/dünyasının yeri "henüz kesinleşmedi, kullanıcıya sor"; bugün
  `tez/sim/` + `kur.sh` kısayolları (aşağıda, Hüseyin'e).
- Rota dosyalarının başlığı "2 m/s üstü koşudur" diyor; eklentide eşik iki yönlü: 2,1 m/s üstü koşu, 1,9 altı yürüme
  (bu spec kodun sayılarını yazar).

**Hüseyin'e sorulacaklar** (sim bitince)
- `VERSIONS.md`'ye bu dalda yazılan sürümlerin onayı (Qt 5.15.13, gz geliştirme paketleri, protobuf, NumPy 2.5.3,
  Pillow 10.2.0, GStreamer 1.24; Adım 25; tek pencere için yazılanlar, tmux, Terminator ve GNOME Terminal, Adım 32,
  34 ve 36'da çıktı): PR'da istenir. Çatıdaki
  `docs/02-ortak-yazilim-surumleri.md` ve `tech-stack.md` ayrı PR'da.
- Zeminin ~40 MB resminin ve insan dosyalarının depoda durması.
- `kur.sh`'ın PX4'e tanıtma yöntemi (kilitli klasörlere kısayol) ve airframe'in yeri (PX4'ün ayar klasörüne
  taşınması). `kur.sh` Adım 30'dan beri kısa komutları `~/.local/bin`'e de koyuyor: deponun dışına, herkesin ev
  klasörüne yazıyor.
- m06 şartındaki "kamera görüntüsü Vision kodu tarafından okunur" sözü (bugün kanıt `kamera_karesi.py`,
  Autopilot'ta); kamera belgesinin (PDF) depoda durup durmayacağı.
- Yol haritasında m06 "Çatı spec, Autopilot uygulama" diyor; bu spec Autopilot'ta. Ayrıca `tech-stack.md`'de
  "Simülasyon kamerası" ve "Hareketli insan hedefinin simülasyonu" hâlâ "Karar bekliyor"; merge'den sonra repo
  sorumlusu günceller.
- TEZ_README'ye dizinleyici / syslog / uçuş kaydı maddesi; Hawkeye; claude-mem / graphify.
- **H23**: blok kataloğunun ve durum mesajı sürüm 2'nin şeması nerede kesinleşir (m20 spec'inin eki mi, çatıda m03
  mü); m06'nın kataloğundaki üç ek (`row`, `params`, `swap` değerleri) o gün oraya yazılır (gereksinim 12).
  SİM kutularının durum mesajı (`/auto_follow/sim_durum`, gereksinim 13; Rota slotu ve kurulum ile rota denetiminin
  JSON'u, gereksinim 15) da aynı yere.
- Vision'ın profiline `sim_kayit`'in durum adresi (`127.0.0.1:5614`) eklensin mi (gereksinim 13; Vision'ın işi).
- **H27**: simde airframe'in `.post`'unda tek ek MAVLink bağlantısı, sahibi PX4 köprüsü (gereksinim 14);
  köprünün portları (5613 durum, 5612 istek) öneri; mesajının şeması H23 ile aynı yere.

**Yusuf Kurt'a bildirilecekler** (m15; onun kodu, bu dalda değişmez)
- **H25**: simde ULog akışıyla `auto_follow_status`'un bütün alanları saniyede 50 canlı geliyor (gereksinim 14;
  modunda değişiklik gerekmedi). Gerçek uçuşta telsizden canlı görmek isterse birkaç alanı (durum, uzaklık tahmini,
  hız isteği, kayıp sayacı) PX4'ün standart `DEBUG_VECT` / `NAMED_VALUE_FLOAT`'ıyla saniyede birkaç kez yayınlamak
  yeterli (konu akışın yalnız %2,9'u); karar ve kod onun. Takip modu kartının adım eşlemesi (`px4_kopru.STEPS`) ona
  okutulur.
- `AF_TRK_ANG 35`, `AF_VEL_MAX 5`, `AF_K_FF 1` ayarıyla iki denemenin ikisinde de `donus` → `slalom`
  geçişinde Hold: insan 3,5 m/s ile drona doğru koşunca görüntünün altından çıkıyor (uzaklık 3,6–4,6 m), 1 sn "hedef
  yok" → Hold.
- `AF_TGT_HGT`: simde insanın ortası 0,86 m (K6).
- **H26**: Takip modu kartının metni (`tez/sim/bloklar/takip_modu.yaml`: ne yapar, seçenekler, parametrelerin Türkçe
  açıklaması, metrikler) ona okutulur; onun dosyalarına satır eklenmez.
- m15'in `af_los_gonder.py`'si de 14540'ı dinliyor: `yon_paylas.py` ile aynı anda çalıştırılmamalı.
- m15 dalıyla birleşik ağaçta `verify_pin.sh --worktree` "KILIT BOZULMUS" diyor (m15'in PX4 dosyaları
  `allowed-paths.txt`'te yok); m15 PR'ı CI'da kırmızı olur.

**Diğer**
- Rotalardaki koşu hızları (3,5 m/s; `takip_testi`'de bir 6 m/s) Ahmet'e soruldu, dokunulmadı.
- Yol yalnız `takip_testi`'nde; `model_testi` ve klavyeyle yönetme için yol yok.
- İnsan hareket dosyalarını üreten araç yalnız yerel `arsiv/m06-hedef-hareketleri-yarim` dalında.
- `yon_paylas.py` kaynak sistem numarası 1 sabit (PX4 `-i 1` ile açılınca PX4 2'dir; mesaj yine kabul ediliyor).

## Blok kartlarının girdisi ve çıktısı (giris, 12–13.12)

- `tez/sim/bloklar/` içindeki 7 kartın `input` ve `output`'u Vision kartlarıyla aynı anahtarları taşır (yukarıdaki 2. madde).
- Dünya ve insan'ın kendi durum mesajı yoktur. Kartı `no_live` ile nedenini söyler.
- Takip modu'nun girdisi, Kurt'un modunun aldığı son AF_LOS'tur (`input`: `los_seq`, `los_age`, `los_target`). Çıktısı `output.auto_follow.guidance`'tır.
- `tez/sim/testler/test_blok_bicimi.py` her canlı yolu ve alanı gerçek mesajlarda arar: köprü (FakePx4'ün ULog akışı), `kutu_paylas`, `konum_paylas`, `kayit`'ın `RecordState`'i, rota eklentisi (`RotaDosyasi.hpp`). Vision içe aktarılmaz (kural 7); denetleyici `bicim_denetle`'nin kopyasıdır. Şema `test_bloklar.py`'dedir.
- **Varsayımlar:** Canlı yolların dayandığı mesaj alanları (`sim_durum`, köprü) ortak spec'e (yol haritası 3–5) bağlıdır. Ortak spec yazılınca kartlar ve test ona göre güncellenir.
- **Takip modu girdisi yalnız AF_LOS gelirken (13.12, canlı simde bulundu):** Kurt'un modu `auto_follow_status`'u her döngüde her modda yayınlar. Köprü (`px4_kopru.py`, `af_los_comes`) `los_timestamp` 0 ise ya da durum mesajından 1 sn'den (`FRESH_S`) eskiyse girdiyi null verir; kart "AF_LOS almıyor" der. Gölge kipte ve zincir durunca ok 5 "yok" der.

## İnsan modelinin kaynak notu (15.12)
- **Amaç:** İnsan modeli Gazebo Fuel'den uyarlandı (Mingfei, "actor" v1, CC BY 4.0). Atıf `KAYNAK.md`'de var, model dosyasında yazar bilgisi yok.
- **Kabul ölçütü:** `models/insan/model.config` içinde `<author>` satırı vardır; sim eskisi gibi açılır.

## Kayıt, karşılaştırma ve gönderici düzeltmeleri (15.12)
Sim kodunun bütün olarak incelenmesinde (15.12) bulunan, ekranda nedeni söylenmeden yanlış sonuç ya da veri kaybı veren kusurlar.

- **Amaç ve kabul ölçütleri:**
  1. **Rotanın başına yürüyüş rotadan sayılmaz** ("Geçiş rotaya sayılmaz" kararı). Aynı uçuşun, biri başta yürüyüşlü iki kaydı aynı sayıları verir ve `sim_karsilastir` birini kazanan seçmez. Rota süresi, yüzdeler, `t_rota` ve karttaki rota başlangıcı aynı tanımı kullanır. Kayıt sırasında rota yeniden başlatılmışsa bu söylenir ve yanıltıcı bir karar verilmez. Kendi rotaları ve eski kayıtlar okunmaya devam eder.
  2. **Özet, ham kaydın üstüne hiç yazmaz.** Denemenin adı ne olursa olsun klasördeki ham dosyalar bayt bayt aynı kalır; özet ikinci kez de çalışır.
  3. **Aynı porta ikinci gönderici bağlanmaz.** `sim_yon_paylas` ve `sim_konum_paylas`, portu başka bir program tutuyorsa nedenini ve ne yapılacağını söyleyip çıkar (Vision zincirindeki denetimle aynı davranış).
  4. Arayüzün klavyesiyle yürütme (`cmd_yon`) olaylara yazılır.
  5. Okunamayan ULog özeti düşürmez (uyarı olur, ground truth ölçümleri yazılır); eksik ham dosyada `sim_karsilastir` Türkçe mesajla biter.
  6. PDF üretimi uzarsa ya da düşerse `sim_karsilastir`'ın sonucu yine ekrana yazılır.
  7. `sim_ozet` ve `sim_karsilastir`, `sim_kayit`'e verilen adla (Türkçe harf, boşluk) denemeyi bulur.
  8. Köprü başka bir PX4 örneğinin kaydına yazmaz; çok uzun bir istekle kapanmaz.
  9. Kayıt sürerken sim saati başa dönerse kartta eksi ya da anlamsız sayı olmaz.
- **Kısıtlar:** Kayıtlı dosyaların biçimi ve arayüzün okuduğu alanlar değişmez (yalnız ekleme). Her düzeltme önce eski kodda düşen testle. `deney/m06-karsilastir-uyari` (967f8fcb03, 04.12) 1. maddenin ortak dala alınmamış önceki çözümüdür; yararlı olan testleri ve kodu buradan taşınır.
- **Kapsam dışı:** Sim testlerinin CI'da koşulması (repo sorumlusunun kararı); iki simin aynı video portunu kullanması.

**Bağımsız incelemeden sonra eklenen ölçütler (15.12):**
  10. Rota ilk saniyelerinde yeniden başlatılınca da (insan henüz başlangıç noktasında dururken) bu fark edilir, karar verilmez.
  11. Ölçülmeyen koşudaki takip kaybı kendi nedeni, bölümü ve kaçıncı koşuda olduğuyla yazılır. Karşılaştırma böyle bir denemeye "hiç kopmadı" demez.
  12. Ekranda aynı görünen iki sayıyla kazanan seçilmez; o ölçüt eşit sayılır. Rota yürürken başlayan kayıt bunu söyler.
  13. Son satırı yarım kalmış kayıt (elektrik kesintisi) yanlış "iki kez yürütülmüş" uyarısı vermez.
  14. Karşılaştırma da insanın rotadan önce yürüdüğünü söyler; "hepsinin kaydettiği kısım" yalnız doğruysa yazılır.
- **Bilinen sınır:** Tam aynı anda başlatılan iki gönderici seyrek olarak birlikte açık kalabilir (denetim ile bağlanma arasındaki an).
- **Uygulama kararları (15.12):** Rota, ground truth'ta yüzdesi yazılı satırlardır (`deneme_klasoru.route_runs`; kart, özet ve `sim_karsilastir` aynı tanımı kullanır). Bir kayıtta birden çok koşu varsa rotanın en çoğunu kapsayan koşu ölçülür (eşitse ilki), özet bunu söyler ve `sim_karsilastir` karar vermez. Rotanın farklı yerinden başlayan kayıtlara da karar verilmez. Yüzde sütunu olmayan eski kayıtlar önceki gibi okunur. `ozet.json`'ın `rota` bölümüne `ilk_yuzde`, `son_yuzde`, `kosu`, `kosu_sayisi`, `yuruyus_s`, `not` eklendi.
- **Bilinen sınır:** Vision'daki `kayit_metrikleri.py` rota başını eski tanımla (yürüyüşle birlikte) alır; tek denemenin içindeki karşılaştırmada kullanıldığı için kazananı etkilemez.

### Kurulum belgelerindeki eksikler (15.12)
Temiz klon denemesinde (15.12) kurulum adımları çalıştı; belgelerde yazmayan birkaç şey bulundu.

- **Amaç ve kabul ölçütleri:**
  1. Arayüzün ikonları için gereken `libqt5svg5` paketi sabit sürümüyle `tez/env/VERSIONS.md`'de ve geliştirme araçlarının `apt` satırında yazar.
  2. Kurulum sırası, Python paketlerini sabit sürümlerine getiren `requirements-lock.txt` adımını söyler.
  3. Intel/AMD + AMD ekran kartlı laptopta Gazebo'nun güçlü kartta nasıl çalıştırılacağı yazar.
  4. Sorun giderme tablosu iki belirtiyi açıklar: sim dalında `verify_pin`'in "KILIT BOZULMUS" demesi ve `kconfiglib is not installed`.
- **Kapsam dışı:** `sim_kur --denetle`'ye Qt paketi denetimi eklenmez: paketi yalnız Vision'daki arayüz kullanır, gereği kendi README'sinde yazar. `allowed-paths.txt` değişmez (repo sorumlusunun işi).

## Blok kartlarında girdi/çıktı: verinin adı ve taşıyıcısı (20.12)

- **Neden:** Ahmet (20.12): kapalı kartta yalnız komşu blokların adı vardı ("nereden: PX4'e gönder"), bunlar panelde zaten görünüyor. İstenen: kutuya giren ve çıkan verinin kendisi, PX4'ün mimari şemasındaki oklar gibi (`docs/assets/diagrams/PX4_Architecture.svg`: "Setpoints", "PWM / UART / CAN", "via UART / UDP"). Arayüz tarafı ve kararların tamamı Vision `2026-11-27-m20-genel-arayuz/spec.md`, "Blok girdi/çıktısı: verinin adı ve taşıyıcısı (20.12)".
- **Kabul ölçütleri:**
  1. Bu repodaki 7 kartın (`tez/sim/bloklar/`) her ucunda `signal` (verinin adı, en çok 40 karakter) ve `link` (taşıyıcı: MAVLink mesajı ve portu, uORB, gz topic'i, PWM / DShot), gerçek uçuşta farklıysa `link_real` var. Örnek: Takip modu çıktısı `trajectory_setpoint` · uORB; Dron çıktısı motor komutları · simde gz topic'i, gerçekte ESC'ye PWM / DShot.
  2. `tez/sim/testler/test_blok_bicimi.py` bunları denetler: alanlar dolu; aynı verinin iki ucunda eşit; uORB topic'leri PX4'ün `msg/` klasöründe, MAVLink mesajları ve portlar sim betiklerinde, gz topic'leri sim kodunun yayınladığı adlarda var.
  3. Her etiketin koddaki yeri rapora yazılır; bilinmeyen tahminle doldurulmaz.
- **Kapsam dışı:** Kurt'un modunun ve PX4'ün kodu (kart yalnız onları anlatır).
