# m06 — Simülasyon ortamı (v2): adımlar

Her adım, yapmaya karar verdiğimizde buraya eklenir. Bir adım bitince kısa notu yazılır:
ne geldi, ne değişti, ne çıkarıldı, ne gördüm.

## Adım 1 — Düz alan dünyası (16.11.2026)

**Ne yapıldı**
- PX4'ün hazır dünyası `Tools/simulation/gz/worlds/default.sdf`, `tez/sim/worlds/duz_alan.sdf` adıyla kopyalandı.
  İki fark var: dünyanın adı `duz_alan` oldu, en üste nereden geldiğini söyleyen bir yorum satırı eklendi.
  Şu an `make px4_sitl gz_x500` ile aynı şeyi açıyor; farklar ben ekledikçe oluşacak.
- `tez/sim/kur.sh` yazıldı: `tez/sim/worlds/` içindeki dünyaları PX4'e tanıtır (PX4'ün klasörüne kısayol koyar) ve
  derleme ayarını yeniler. Depo indirildikten ve her `git pull`'dan sonra bir kez çalıştırılır.

**Kararlar**
- Simülasyon PX4'ün kendi komutuyla açılır: `make px4_sitl gz_x500_duz_alan`. Özel başlatıcı yok.
- Dünyanın adı `default` olmadı: PX4'ün kendi dosyasının yerine geçmek gerekirdi (kilitli klasör) ve hazır PX4 ile
  karşılaştırma kaybolurdu.
- Dosyalar `tez/sim/` altında: kısa, akılda kalır, simle ilgili her şey tek yerde. Alt klasör adları PX4'ünkiyle aynı
  (`worlds/`).
- Eski daldaki `duz_alan.sdf` getirilmedi: içinde bilmediğim değişiklikler vardı.
- PX4'ün model deposunu çatallamak (fork) en alışılmış yol olurdu; kilidi değiştirdiği için yapılmadı.

**Ne gördüm**
- Terminalde `Starting gazebo with world: .../worlds/duz_alan.sdf` ve `world: duz_alan, model: x500_0`.
- Gazebo'da gri düz zemin ve dron. QGroundControl açıkken `commander takeoff` ile dron kalktı.
- QGroundControl kapalıyken kalkış reddedildi (`Preflight Fail: No connection to the GCS`); PX4'ün x500 ayarı böyle.

**Komutlar**

    cd ~/Desktop/Projects/Auto-Follow/Autopilot
    bash ./tez/sim/kur.sh
    make px4_sitl gz_x500_duz_alan

## Adım 2 — Zemin ve gökyüzü rengi (16.11.2026)

**Ne yapıldı**
- `tez/sim/worlds/duz_alan.sdf`'te dört satır değişti:
  - 16. satır, gökyüzü (arka plan): gri `0.7 0.7 0.7` → açık mavi `0.6 0.75 0.9`.
  - 45–47. satırlar, zemin: açık gri `0.8 0.8 0.8` → mat çim yeşili `0.30 0.45 0.20`; parlama `0.8` → `0.05`.

**Kararlar**
- Zemin şimdilik düz renk (PX4'ün `lawn` dünyasındaki yöntem). Dokulu çim (hazır çim modeli ya da kendi fotoğrafımız)
  kamera adımına bırakıldı: şu an kamera yok, doku hiçbir sonucu etkilemiyor.
- Renk, eski simin düz dünyasındaki renkle aynı ve kalabalık parkın koyu çimine (`0.30 0.40 0.18`) yakın.
- Gökyüzü düz renk; bulutlu gökyüzü eklenmedi.

**Ne gördüm**
- `make px4_sitl gz_x500_duz_alan` ile yeşil zemin ve mavi gökyüzü. Beğendim, kaldı.

## Adım 3 — Duran insan (16.11.2026)

**Ne yapıldı**
- Dünyaya bir insan eklendi (adı `insan`; `duz_alan.sdf`, `<actor>`): dronun 13 m önünde (`13 0`), ayakta duruyor.
- İnsan, eski simdeki insanın aynısı: `tez/sim/models/insan/meshes/` içinde dört dosya (9.4 MB). Görünüş `walk.dae`,
  hareketler `stand_tez.dae`, `walk_tez.dae`, `run_tez.dae`. Kaynak, lisans ve dosyalarda neyin değiştirildiği
  `tez/sim/models/insan/KAYNAK.md`'de.
- `tez/sim/kur.sh` artık modelleri de PX4'e tanıtıyor (`tez/sim/models/` → PX4'ün model klasörü); dünyalar için
  olan döngünün aynısı.

**Kararlar**
- İnsan Gazebo'nun kendi yöntemiyle eklendi (`<actor>`: Gazebo'nun hareket eden insan nesnesi); model Gazebo'nun
  kütüphanesindeki Mingfei "actor" modeli (Gazebo'nun örneklerindeki model). MakeHuman ile üretilen insan seçilmedi:
  Blender ve ~400 satır kod gerektiriyor.
- Ham model yerine eski simdeki düzeltilmiş dosyalar kullanıldı: hareketleri çok iyiydi, aynısını istedim.
- Dosyalar git'e girdi: ekip yalnız `git pull` ve `kur.sh` ile birebir aynı insanı görür. Lisans (CC BY 4.0)
  değiştirilmiş kopyaların paylaşılmasına izin veriyor; tezde kaynak gösterilecek.
- Bu dosyaları üreten araç bu dalda yok (`arsiv/m06-hedef-hareketleri-yarim` dalında); gerekirse ayrıca konuşulur.

**Ne gördüm**
- Önce ham `stand.dae` ile: insan ayakta, ama ayakların bir kısmı zemine gömülü.
- Düzeltilmiş `stand_tez.dae` ile: ayaklar zeminde. Eski çalışmada yarım kalan ayak düzeltmesi böylece gözle doğrulandı
  (duran insan için; yürüme ve koşma sıradaki adımda görülecek).

## Adım 4 — Yürüyen insan: `InsanHareket` eklentisi, 1. parça (16.11.2026)

**Amaç:** insan yalnız benim komutlarımla hareket edecek; önce klavyeyle, sonra önceden yazılmış listeyle. Bu adım
onun ilk parçası: henüz komut yok, insan düz yürüyor.

**Ne yapıldı**
- `tez/sim/plugins/insan_hareket/`: C++ ile yazılmış Gazebo eklentisi (`CMakeLists.txt`, `InsanHareket.hpp`,
  `InsanHareket.cpp`; 113 satır). İnsanı her fizik adımında baktığı yöne 1.4 m/s ile ilerletir; bacak hareketini
  yürünen yola bağlar (yol / 0.2194 m/s: `walk_tez.dae`'nin kalça hızı), böylece basan ayak kaymaz.
- `duz_alan.sdf`: insanın duruş rotası (`<script>`) çıktı; başlangıç yeri (`13 0 1.0`), yürüme hareketi
  (`walk_tez.dae`) ve eklenti geldi.
- `tez/sim/kur.sh`: `tez/sim/plugins/` altındaki eklentileri derler ve PX4'ün eklenti klasörüne (`build/` içinde)
  kısayolunu koyar.

**Kararlar**
- Gazebo'nun hazır "işareti takip eden insan" eklentisi (`FollowActor`) kullanılmadı: insan doğrudan yönetilemiyor,
  durunca adımın ortasında donuyor, koşma yok.
- Eklenti C++ ile yazıldı, Python ile değil: Python arayüzünde değişikliği Gazebo penceresine bildiren çağrı yok;
  eski çalışmada pencere insanı donuk çiziyordu. C++, Gazebo ve PX4 eklentilerinin de dili.
- Ad: `insan_hareket` / `InsanHareket` ("sürücü" taşıt çağrıştırdığı için seçilmedi).
- Sıradaki parçalar: komut alma, klavye, doğal hareket (hızlanma, dönme, dur–yürü–koş), sonra yazılı liste.

**Ne gördüm**
- İnsan Gazebo penceresinde yürüyor (donuk değil), drondan uzaklaşarak doğuya gidiyor; ayaklar kaymıyor.
- Gazebo penceresinin sağ tık menüsündeki "Follow / Track" seçenekleri dronda var, insanda yok (Adım 5'te çözüldü).

## Adım 5 — İnsanı Gazebo penceresinde takip: `insan_izle` modeli (16.11.2026)

**Sorun:** Entity Tree'de drona (`x500_0`) sağ tıklayıp Follow diyebiliyorum, insana diyemiyorum.

**Neden:** Gazebo'nun menüsü Follow ve Track'i yalnız model, link, visual, light ve performer türlerinde açıyor
(gz-sim 8 kaynak kodu, `EntityContextMenu.qml`). İnsan "actor" türünde; listede yok. Gazebo'nun kendisi değiştirilmez.

**Ne yapıldı**
- `duz_alan.sdf`: görünmez, içi boş bir model (`insan_izle`) ve eklentiye `<follow_model>insan_izle</follow_model>`.
- `InsanHareket`: bu modeli her adımda insanın olduğu yere taşır (22 satır). `<follow_model>` yazılmazsa eskisi gibi çalışır.

**Nasıl kullanılır:** Entity Tree'de `insan_izle`'ye sağ tık → Follow. Uzaklık Gazebo'nun varsayılanı (3 m geri, 2 m
yukarı); değiştirmek için pencerenin eklenti menüsünden "Camera Tracking Config".

**Kararlar**
- Betik (`.sh`) istemedim: dronda nasıl elle Follow diyorsam insanda da öyle olsun.
- İnsan gözünden bakış (first person) eklenmedi: tezde bir işe yaramıyor, actor'a kamera takılamadığı için sallantı
  gerçek olmaz, ek kamera simi yavaşlatır. Sunum videosu için en sonda yeniden bakılabilir.

**Bilinen sınır:** "geride" insanın arkası değil dünyanın batısı. İnsan dönünce bakış onunla dönmez (dönme parçasında ele alınacak).

**Ne gördüm:** `insan_izle`'ye Follow deyince pencere insanı takip ediyor.

## Adım 6 — İnsan komutla hareket ediyor; klavye Gazebo'nun Teleop paneliyle (16.11.2026)

**Ne yapıldı**
- `InsanHareket` artık kendi başına yürümüyor; komut bekliyor. Komut Gazebo'nun standart hız mesajı
  (`gz.msgs.Twist`, "cmd_vel"); topic'i (Gazebo'da adı olan mesaj kanalı) `/model/insan/cmd_vel`. İçinde ileri hız
  [m/s] ve dönüş hızı [rad/s, sola artı].
- Her adımda önce döner, sonra baktığı yöne ilerler. Hız varsa yürüme, yoksa durma hareketi oynar; hareket
  değişince yenisi baştan başlar. Eksi hız 0 sayılır (geri yürüme yok).
- `duz_alan.sdf`: `<speed>` satırı çıktı.

**Klavyeyle nasıl yönetilir (kod yok, hepsi Gazebo penceresinden)**
1. Entity Tree'de `insan_izle` → sağ tık → Follow.
2. Sağ üstteki üç nokta menüsü → Teleop.
3. Topic: `/model/insan/cmd_vel` (Enter). Forward 1.4, Yaw 0.5.
4. "Input from keyboard" açılır, 3B görüntüye bir kez tıklanır. W ileri, A / D dönüş, tuş bırakılınca durur.

**Kararlar**
- Komut biçimi Gazebo'nun standart `cmd_vel` mesajı: robotların sürüldüğü mesaj ve Gazebo'nun hazır Teleop paneli
  bunu gönderiyor; klavye için ayrı program yazılmadı.
- Klavyeyle yönetme oyunlardaki gibi: ileri tuşu insanın baktığı yöne yürütür.

**Henüz yok (sıradaki parça: doğal hareket):** hızlanma ve yavaşlama (komut gelince hız anında değişir), koşma
(hız ne olursa olsun yürüme hareketi), durduğu yerde dönerken adım atma.

**Ne gördüm:** insan başta duruyor; tuşla yürüyor, bırakınca duruyor.

## Adım 7 — Doğal hareket ve çim zemin (16–17.11.2026)

**Ne yapıldı: insanın hareketi (`InsanHareket`, 276 satır)**
- Hızlanma ve yavaşlama: yürürken 2.0, koşarken 2.5 m/s². En yüksek hız 6 m/s.
- Koşma: hız 2.1 m/s'yi geçince koşma hareketi (`run_tez.dae`), 1.9'un altında yürüme.
- Hızlıyken dönüş yumuşar (yana ivme sınırı: yürürken 1.5, koşarken 3.0 m/s²).
- İleri komut yokken dönüş istenirse insan olduğu yerde, adım atarak döner; dönüş hızı komutun 2 katı.
- Dururken adımını bitirir: ayakların yan yana geleceği noktada duracak şekilde fren yapar, sonra durma pozuna geçer.
- Yürüme ↔ koşma geçişi de yalnız ayakların yan yana geldiği anda yapılır.
- Sayıların hepsi `InsanHareket.cpp`'nin başında adlarıyla durur.

**Ne yapıldı: zemin**
- `tez/sim/models/cim_zemin/`: çim fotoğrafı (ambientCG Grass001, CC0; 1.55 kat açıldı) ve onu 1.4 m'de bir
  tekrarlayan 500 m × 500 m düz kare. `duz_alan.sdf`'te zeminin görünüşü düz renk yerine bu oldu.

**Benim bulgularım ve kararlar**
- Dururken 0.3 m'lik çemberde dönmek "yeterince küçük değil" → olduğu yerde dönüş.
- Dönerken yavaşlaması gereksiz bulundu → kaldırıldı. Yay yarıçapı = hız ÷ dönüş hızı; dar yay için Teleop'ta Yaw artırılır
  (1.4 m/s'de Yaw 0.75 → 1.9 m).
- Yürümeden koşmaya geçiş ve durunca poz sıçraması "biraz göze batıyor" → geçişler ayakların yan yana geldiği ana
  alındı.
- "Dönüş hâlâ aynı" sorununun sebebi hareket değil görüntüydü: Follow bakışı insanla birlikte dönüyor ve düz, tek
  renk zeminde dönüş anlaşılmıyordu. Dokulu zemin bunun için eklendi (kamera adımını beklemedi).
- Zemin rengi dron rahat seçilsin diye açıldı (1.25 → 1.4 → 1.5 → 1.6 → 1.55 kat).
- İnsanın boyu 172 cm (model dosyasından ölçüldü).

**Kullanım notları**
- Takip kamerası geride kalmasın: üç nokta menüsü → "Camera Tracking Config" → Follow P Gain 1.
- Follow bakışı insanın arkasında kalır (oyunlardaki üçüncü şahıs bakışı).

**Bilinen sınırlar**
- Yerinde dönerken adımlar yürüme hareketinin tam boy adımları; "yerinde yürüyor" gibi görünür. Küçük adımlar için
  ayrı bir dönme hareketi üretmek gerekir.
- Gazebo iki hareketi karıştıramaz; geçişte kollarda küçük bir sıçrama kalabilir.
- Aynı çim fotoğrafı tekrarlandığı için yukarıdan düzenli bir desen sezilebilir.
- Her seferinde Teleop açıp topic yazmak uğraştırıcı; ileride ana arayüze kolay bir insan yönlendirme eklenecek.

**Ne gördüm:** dönüş anlaşılıyor; yürüme, durma ve koşmada ayak kayması görmedim. Son renk ayarına (1.55) bakmadım.

## Adım 8 — Kameralı dron: `x500_kamera_35` (17.11.2026)

**Ne yapıldı**
- `tez/sim/models/x500_kamera_35/`: PX4'ün x500'ü ve üstünde sabit bir kamera. PX4'ün hazır kameralı modeliyle
  (`x500_mono_cam`) aynı biçimde: "x500'ü al, kamerayı tak".
- `tez/sim/airframes/22001_gz_x500_kamera_35`: PX4'ün bu model için ayar dosyası (hazır `4010_gz_x500_mono_cam`
  ile aynı; x500'ün ayarlarını yükler). 22000–22999 arası PX4'te özel modellere ayrılmış.
- `tez/sim/kur.sh`: ayar dosyalarını PX4'e tanıtır (PX4'ün ayar klasörüne ve derleme klasörüne kısayol koyar).
- Komut: `make px4_sitl gz_x500_kamera_35_duz_alan`.

**Kameranın değerleri**

| Değer | Seçim | Neden |
|---|---|---|
| Eğim | 35° aşağı, sabit (gimbal, yani kamerayı dengede tutan döner tutucu yok) | Değişmeyen kararım |
| Yatay görüş açısı | 66° | Raspberry Pi Camera Module 3, standart lens |
| Çözünürlük | 2304 × 1296, 30 kare/sn | Gerçek kameranın bir çalışma modu |
| Yer | Gövde merkezinin 9 cm önü, 3.5 cm altı | Sarı tutucunun hemen önü (tahmin; gerçek dronda ölçülecek) |

**Benim tespitlerim ve kararlar**
- PX4'ün x500 çizimi gerçek dronuma göre 180° tersti: çizimde raylar önde, sarı tutucu arkadaydı. Gerçek dronda
  Pixhawk'ın oku kameranın olduğu tarafı gösterir; GPS ve uzun raylar arkadadır. Kendi modelimizde yalnız gövde
  resmi 180° çevrildi (SDF'in `experimental:params` özelliğiyle, 5 satır); motorlar, sensörler ve uçuş aynı.
- Gerçek dronda ön taraftaki ray kısa; bu yüzden kamera 15.1 cm'de değil 9 cm'de.
- Hüseyin'e sim tamamen bitince soracağım. O zamana kadar ayar dosyası `tez/sim/airframes/` altında durur ve
  `kur.sh` PX4'e tanıtır; PX4'ün kilitli klasörlerine commit edilen bir şey yok. İzin gelirse dosya PX4'ün kendi
  ayar klasörüne taşınır; komut değişmez.
- Çözünürlük gerçek kameradaki gibi tutuldu; sim hızını (gerçek zamana oranı; 1,00 = gerçek zamanla aynı) düşürmedi.

**Ne görüldü**
- 9 m yükseklikten: 13 m öndeki insan görüntünün ortasında, yaklaşık 175 piksel boyunda; önünü kapatan bir şey yok.
- PX4 modeli adıyla buldu (`SYS_AUTOSTART=22001`), kamera saniyede 30 kare verdi, sim hızı gerçek zamanın %100'ü
  (pencere kapalıyken ölçüldü).
- Pencerede baktım: sarı tutucu ve kamera dronun önünde; iyi.

**Bilinen sınırlar**
- Lens bozulması ve görüntü gürültüsü yok (gerçek kamera kalibre edilince eklenir).
- İnsanın yeşil üstü çimin üstünde az seçiliyor (algılama adımında konuşulacak).
- Kamerasız ve kameralı model arasında her geçişte PX4 ayarlarını sıfırlayıp yeniden yükler (PX4'ün normal davranışı).
- PX4 yeniden derlenirse derleme klasöründeki kısayol silinebilir; `kur.sh` yeniden çalıştırılır.
- `experimental:params` adında "deneysel" geçen bir SDF özelliği; kurulu Gazebo sürümünde çalışıyor.

## Adım 9 — Kalkış yüksekliği 9 m ve kameranın yerde gördüğü alan (17.11.2026)

**Ne yapıldı**
- `tez/sim/airframes/22001_gz_x500_kamera_35`: `param set-default MIS_TAKEOFF_ALT 9`. Kameralı dronla
  `commander takeoff` artık 9 m'ye çıkar (PX4'ün varsayılanı 2.5 m). Kamerasız `x500` değişmedi.

**Benim tespitlerim ve kararlar**
- Arkadaşlarımın bilgisayarında benden farklı hiçbir şey olmayacak; onlar da ben ne yapıyorsam yapabilmeli. Simin
  davranışını değiştiren her ayar git'teki bir dosyadan gelir. Bu ayar bir ölçüm sırasında yalnız benim bilgisayarıma
  kaydedilmişti; ayar dosyasına taşındı (PX4'ün kendi ayar dosyalarındaki yöntem: `param set-default`).
- İnsanın yürüyeceği rotaların ölçüleri dron 9 m'deyken geçerli; bu yüzden 9 m herkeste aynı olmalı.

**Ne görüldü**
- Temiz ayarlarla açılan PX4'te `MIS_TAKEOFF_ALT` 9.0 geldi.
- Dron 9 m'de düz dururken insanın ayaktan başa tamamının göründüğü alan (açılardan hesaplandı; simde dört köşeye
  konan işaretler görüntünün tam köşelerine düştü):

  | Dronun önünde | İnsanın görüntüdeki boyu | Yana en çok |
  |---|---|---|
  | 6.4 m (en yakın; daha yakında ayaklar kesilir) | yaklaşık 200 piksel | ±6.0 m |
  | 13 m (insanın başladığı yer) | 170 piksel | ±9.6 m |
  | 20 m | 138 piksel | ±13.3 m |
  | 27.3 m (en uzak; daha uzakta baş kesilir) | 115 piksel | ±17.1 m |

  Zemin 33.7 m'ye kadar görünür. Yakın kenarda bel 5.8 m'de, baş 5.2 m'de; uzak kenarda bel 30.5 m'de kesilir.
- Dron PX4 ile 9 m'de 95 saniye havada dururken: yeri ±5 cm, eğimi ±0.45°, burun yönü yaklaşık 1° oynadı. Bu
  yüzden yakın sınır 6.25–6.50 m, uzak sınır 26.5–28.1 m arasında gezdi; yan sınır 13 m ileride ±0.26 m oynadı.

**Bilinen sınırlar**
- Simde rüzgâr yok; gerçek uçuşta dron daha çok oynar. Bu sayılar yalnız sim içindir.
- Bel için boyun yarısı (86 cm) alındı; modelin gerçek bel yüksekliği ölçülmedi.

## Adım 10 — İnsan dosyadaki rotayı yürüyor; `model_testi` rotasının ilk dört bölümü (17–18.11.2026)

**Ne yapıldı**
- `InsanHareket`: `/model/insan/rota` topic'ine bir rota dosyasının adı yollanınca insan o dosyadaki rota komutlarını
  sırayla yapar. Dosyalar `tez/sim/models/insan/rotalar/` altında durur (`duz_alan.sdf`'te `<route_folder>`).
- Dosyadaki satırlar: `git <x> <y> <hız>`, `don <derece> [<hız>]`, `bekle <saniye>`, `bolum <ad>`.
- `git`'ten sonraki satır da `git` ise insan durmaz; köşeyi yürürken kavis çizerek döner. Değilse o noktada durur.
- Komutta dosya adından sonra bölüm adı yazılırsa (`model_testi sekiz`) rota o bölümden başlar; rota yürürken
  yollanırsa insan olduğu yerden o bölüme geçer.
- `rotalar/model_testi.txt`: dron 9 m'de havada dururken algılama modelini denemek için. İnsan hep kadrajda.

  | Bölüm | İnsan ne yapar | Süre |
  |---|---|---|
  | `yaklas` | Koşarak uzaklaşır, en uzakta tam tur; yürüyerek yaklaşır, en yakın sağ köşede tam tur | 29 sn |
  | `capraz_yuru` | Köşeden köşeye yürür (drondan uzağa), en uzak kenar boyunca koşar | 23 sn |
  | `capraz_kos` | Köşeden köşeye koşar (drona doğru), en yakın kenar boyunca yürür | 16 sn |
  | `sekiz` | Koşarak sekiz çizer; halkalar yan kenarlara uzanır | 22 sn |

**Benim tespitlerim ve kararlar**
- İki rota olacak: biri algılama modelini (Yusuf Ortatepe), öbürü takip kodunu (Yusuf Kurt) en ince ayrıntısına
  kadar zorlayacak. Bu adım birincisinin kadraj içindeki kısmı.
- İlk hâli (her noktada dur, dön, yürü; 4 dakika) çok yavaş ve kesikti. İnsan akıcı olmalı: durmadan geçer,
  koşar, tur 3 saniye sürer.
- Aynı şekli hem yürüyerek hem koşarak tekrarlamak gereksiz; her şekil bir kez, yarısı yürüyerek yarısı koşarak.
  Rota 4 dk 53 sn'den 1 dk 31 sn'ye indi.
- Rotanın istenen yerine atlanabilmeli; bu yüzden bölümler var. Kaydırma çubuğu arayüz işi, sonraya kaldı.
- Kenar boşlukları: yakın kenara 0.5 m, yan kenarlara 0.75 m, uzak kenara 1.5 m.

**Ne görüldü**
- Penceresiz simde bütün yol boyunca insanın tamamı kadrajda; kenar boşluğu en çok 4 cm aşıldı.
- Aynı rota iki ayrı denemede santimetresine aynı noktada bitti.
- Bölümden başlatma, yürürken bölüme atlama ve olmayan bölüm adı (hata verir, rota başlamaz) denendi.

**Bilinen sınırlar**
- İnsan keskin köşelere tam varmaz; durmadan dönebilmek için köşeye 3–4 m kala döner.
- Koşan insan 4 m yarıçaptan dar dönemez; keskin köşelerden önce yavaşlar ve yürüyerek döner.
- Orta uzaklıkta ve yan kenarlarda durup dönme yok; yan kenarlardan yalnız sekizde, koşarak geçilir.
- Koşarken durma noktası 1 m kadar sapabilir; rotada durulan her noktaya yürüyerek varılır.
- Kadrajdan çıkma ve geri girme, ani dur-kalk, uzun hareketsizlik henüz yok (sıradaki bölümler).

## Adım 11 — `model_testi` rotası tamamlandı: kenar geçişleri eklendi, rota kısaltıldı (18.11.2026)

**Ne yapıldı**
- `rotalar/model_testi.txt` dört bölüm oldu; toplam 2 dk 10 sn. Eklenti değişmedi.

  | Bölüm | İnsan ne yapar | Süre |
  |---|---|---|
  | `yaklas` | Koşarak uzaklaşır, en uzakta tam tur; yürüyerek yaklaşır, en yakın sağ köşede tam tur | 29 sn |
  | `capraz` | Yürüyerek köşeden köşeye, drondan uzağa | 15 sn |
  | `gecisler` | En uzak kenar boyunca koşar, aniden durur, 4 sn kıpırdamaz; geri dönüp yürür, aniden durur | 22 sn |
  | `sinirlar` | Dört kenardan birer kez çıkar ve girer; sonda kadraj boş kalır | 1 dk 4 sn |

- `sinirlar` bölümünde kenarlar:

  | Kenar | Çıkış | Giriş | Durduğunda görünen |
  |---|---|---|---|
  | Sağ | Koşarak | Yürüyerek; girerken kenarda 1.5 sn durur | yaklaşık yarısı |
  | Sol | Yürüyerek; çıkarken kenarda 1.5 sn durur | Koşarak | yaklaşık yarısı |
  | Yakın | Yürüyerek; kenarda 1.5 sn durur | Koşarak | belden yukarısı |
  | Uzak | Koşarak; sonra kadraj boş | Yürüyerek; kenarda 1.5 sn durur | belden aşağısı |

**Benim tespitlerim ve kararlar**
- Model yarım görünen insanı kaybediyor mu ve kadraja yeniden giren insanı ne kadar çabuk buluyor, bunlar da
  denenmeli; bu yüzden insan kenarlarda kısmen ve tamamen çıkıyor, fazla beklemeden geri giriyor.
- Rota olabildiğince kısa olmalı. Sırayla çıkarılanlar: aynı şeklin iki hızda tekrarı, kenarlarda durup dönme,
  her kenardan ikinci geçiş, sekiz, koşarak çapraz; beklemeler kısaltıldı. 4 dk 53 sn'den 2 dk 10 sn'ye indi.
- Çıkarılanların bedeli kabul edildi: her kenardan tek hızla giriliyor (sağ ve uzaktan yürüyerek, sol ve yakından
  koşarak); sürekli dönerek koşma ve koşarak çapraz yok.

**Ne görüldü**
- Penceresiz simde dört geçişin her birinde insan 3.5–4 sn hiç görünmedi; sondaki boş kadraj 8.6 sn sürdü.
- Kenarda durduğunda görünen kısım (dron tam düz dururken): sağda %57, solda %41, yakında %48, uzakta %52.
  Bir bölümden başlatınca %43–52 arasında kaldı.
- Aynı rota iki denemede aynı noktada bitti; her bölümden doğrudan başlatma çalıştı.

**Bilinen sınırlar**
- Kenarda görünen kısım dronun havadaki oynamasıyla değişir (yan ve yakın kenarda görünür bant yalnız 1.1–1.2 m).
  Kesin oran ve yeniden bulma süresi için insanın ve dronun gerçek konumları kaydedilmeli (sıradaki iş).
- İnsan adımını bitirip durduğu için durak yeri adım boyuyla (64 cm) oynar. Yan kenarlarda geçiş hattı bu yüzden
  13 m yerine 12.6 ve 12.35 m'de; rota değişirse duraklar yeniden ölçülmeli.

## Adım 12 — `takip_testi` rotası: takip kodunu deneyen hareketler (19.11.2026)

**Ne yapıldı**
- `rotalar/takip_testi.txt`: dron insanı takip ederken insanın yaptığı hareketler; 2 dk 43 sn, 336 m. Eklenti
  değişmedi.

  | Bölüm | İnsan ne yapar | Dronda aranan hata | Süre |
  |---|---|---|---|
  | `yerinde` | Kıpırdamaz, sonra olduğu yerde tam tur döner | Yerinde duramama, titreme | 7 sn |
  | `duz` | Düz çizgide hız basamakları: 0.8, 1.6, 3.5, 6 m/s; sonra yavaşlayıp durur | Geride kalma, en yüksek hız | 26 sn |
  | `dur_kalk` | Bir kez yürüyerek, iki kez koşarak kalkar ve durur | Geç tepki, insanın üstüne gelme | 21 sn |
  | `donus` | Durmadan dik dönüşler, yürüyerek ve koşarak, sağa ve sola | İnsanı yandan kaçırma | 25 sn |
  | `slalom` | Koşarak zikzak: dar ve sık, sonra geniş | Sağa sola savrulma | 26 sn |
  | `daire` | Koşarak bir tam daire | Sürekli dönüşe yetişememe | 17 sn |
  | `geri` | Geri dönüp drona doğru gider: yürürken durup dönerek, koşarken yay çizerek | Geri çekilememe, insanın alta girmesi | 41 sn |

**Benim tespitlerim ve kararlar**
- Bu rota Yusuf Kurt'un takip kodu için; en küçük hatayı gösterecek kadar ayrıntılı olmalı. Hangi hataların
  aranacağını Claude önerdi, ben onayladım.
- Her bölüm tek bir şeyi dener ve kolaydan zora sıralıdır. İnsan her bölüme durarak başlar ve durarak bitirir;
  böylece dronun her harekete verdiği karşılık öbürlerinden ayrılır.
- Rota kısa olmalı; test etmeyen her şey çıkarıldı (sondaki başa dönüş, ikinci daire, tekrar eden dur-kalk).
  3 dk 19 sn'den 2 dk 43 sn'ye indi. Kalan duruşlar ve tekrarlar ölçüm için gerekli.

**Ne görüldü**
- Penceresiz simde rota baştan sona yürüdü; iki deneme aynı noktada bitti; bölümden başlatma çalıştı.
- Koşan insan durma komutunda 3.5 m/s'den sıfıra 0.1 saniyede iniyor (Adım 7'deki duruş kodunun sonucu). Gerçek
  dışı olduğu için bu rotada koşudan duruşlar iki satırla yazıldı: insan önce yürüyüşe düşer, sonra durur.

**Bilinen sınırlar**
- Rotanın takip kodunu ne kadar iyi sınadığı henüz görülmedi; ortada takip kodu yok. Dron şimdilik yerinde durur.
- "Dron ne kadar iyi takip etti" sorusu ancak insanın ve dronun gerçek konumları kaydedilince ölçülür (sıradaki iş).
- Eklentide koşudan duruş hâlâ sert; klavyeyle ya da başka bir rotada koşarken durdurulan insan olduğu yerde donar.
- Rota başladığı yerden 43 m uzakta biter; baştan yeniden başlatılırsa insan önce oraya yürür.

## Adım 13 — Ekranda görünen yazılar Türkçe (19.11.2026)

**Ne yapıldı**
- `kur.sh`'ın terminale yazdıkları Türkçe oldu (`bağlandı`, `derlendi`, `ATLANDI`, `NOT`, `HATA`, `bitti`).
- `InsanHareket` eklentisinin terminale yazdıkları Türkçe oldu (ör. `rota [...] başladı: 59 işin 51. işinden`,
  `rota bitti`, `[...] dosyasında [...] bölümü yok`).
- Üç modelin `model.config` dosyasındaki açıklama Türkçe oldu.

**Benim tespitlerim ve kararlar**
- Kod, değişken adları, kod yorumları ve commit mesajları İngilizce kalır; bunların dışında kalan, insanın okuduğu
  her yazı Türkçedir. Bu dalda bu kurala uymayan yerler tarandı ve düzeltildi.

**Ne görüldü**
- Belgeler (`tasks.md`, `requirements.md`, `KAYNAK.md`, `TEZ_README.md`'ye eklenen satırlar) ve rota dosyaları zaten
  Türkçeydi. Eklenti derlendi; rota eskisiyle aynı noktada bitti.

**Bilinen sınırlar**
- Eklentinin yazdığı `stand` / `walk` / `run` satırları dünya dosyasındaki animasyon adlarıdır, çevrilmedi.
- Airframe dosyasındaki `@name` satırı PX4'ün okuduğu bir kod yorumudur, İngilizce kaldı.

## Adım 14 — Gerçek değerlerin kaydı: `gercek_degerler.py` (19.11.2026)

**Ne yapıldı**
- `tez/sim/gercek_degerler.py`: sim çalışırken yanında çalıştırılır; saniyede yaklaşık 50 satırlık bir CSV yazar
  (varsayılan yer `~/auto_follow_kayitlar/kayit_<tarih>_<saat>.csv`; kayıtlar repoya girmez). Ctrl+C ile durur ve
  özet yazar. Yalnız ekibin sabit sürümlü Gazebo Python araçlarını kullanır (`python3-gz-transport13`,
  `python3-gz-msgs10`); simin içine dokunmaz.
- Her satırda 34 sütun:

  | Sütunlar | Ne |
  |---|---|
  | `t` | Simin saati [s]; kamera kareleri de aynı saati taşır |
  | `person_x/y/z`, `person_yaw`, `person_speed` | İnsanın ayak tabanının yeri, baktığı yön, hızı |
  | `drone_x/y/z`, `drone_roll/pitch/yaw`, `drone_qw/qx/qy/qz`, `drone_speed` | Dron gövdesinin (`base_link`) yeri; yönü hem üç açı hem kuaterniyon (dönüşü 4 sayıyla yazan biçim) olarak; hızı |
  | `camera_x/y/z` | Kameranın yeri |
  | `ground_distance`, `range` | Dron–insan arası yerdeki uzaklık; kameradan insanın ortasına uzaklık |
  | `bearing`, `elevation` | İnsan dronun burnunun ne kadar sağında (+), ne kadar aşağısında (−) |
  | `los_x/y/z` | Kameradan insanın ortasına yön, uzunluğu 1, PX4 gövde ekseninde (ileri, sağ, aşağı) |
  | `center_u/v`, `box_u_min/v_min/u_max/v_max` | İnsanın görüntüdeki ortası ve çevresindeki kutu [piksel; soldan, üstten] |
  | `visible` | İnsanın görüntünün içinde kalan kısmı (0–1) |

  Yerler Gazebo'nun dünyasında (x doğu, y kuzey, z yukarı, metre); açılar radyan. Sütunların anlamı betikte adlarının
  yanında da yazılı.

**Benim tespitlerim ve kararlar**
- Kayıt kapsamlı olmalı; neyin nasıl kaydedileceğine Claude depoları inceleyerek karar verdi, ben onayladım.
  İncelemede görülen: Yusuf Ortatepe'nin m10 gereksinim belgesi (`Vision`, `ozellik/m10-piksel-body-frame`) kodunun
  çıktısını "gövde ekseninde birim yön" olarak tanımlıyor ve doğrusunu Gazebo'daki gerçek dron ve insan konumlarından
  hesaplayıp açı hatasını ölçecek; `los_x/y/z` tam bu değer. Yusuf Kurt'un henüz dalı yok; yol haritasına göre önce
  sentetik hedef vektörüyle deneyecek, uzaklık ve yön sütunları bunun için.
- Kamera değerleri ve kameranın dron üzerindeki yeri dosyadan değil simden okunur (`camera_info` ve `pose/info`
  topic'leri); böylece betik simle çelişemez.
- Sütun adları İngilizce (kodun okuduğu adlar); ekrana yazılanlar ve seçenek adları (`--cikti`, `--dron`) Türkçe.

**Ne görüldü**
- Dron PX4 ile havadayken (penceresiz) `model_testi sinirlar` yürütüldü: 75 saniyede 3780 satır. Kameranın gerçek
  kareleri alındı ve kayıttaki kutu üstlerine çizildi: kutu insanı baştan ayağa sarıyor, kenarda kesilen insanda da
  tutuyor. Kare ile satırın zamanı arasındaki fark en çok 8 ms.
- **Adım 9'daki görüş alanı tablosu hatalı çıktı.** Gazebo dronun yerini modelin tabanından bildiriyor; gövde bunun
  0.24 m üstünde. Adım 9 kamerayı yerden 8.97 m'de saymıştı; kalkıştan sonra kamera gerçekte yaklaşık 9.18 m'de.
  İnsanın tamamının göründüğü aralık 6.35–27.26 m değil, 6.50–28.06 m; alan %2 kadar daha büyük.
- `model_testi` `sinirlar` duraklarında insanın gerçekte görünen kısmı: sağda %85, solda %34, yakında %30, uzakta %67
  (Adım 11'de %57 / %41 / %48 / %52 yazılmıştı). Farkın bir kısmı yukarıdaki hatadan, bir kısmı dronun havada
  oynamasından: bu denemede gövde yüksekliği 8.98–9.32 m arasında gezdi, burun yönü −0.5°'den −1.1°'ye kaydı.

**Bilinen sınırlar**
- Adım 9'daki tablo ve Adım 11'deki durak yerleri henüz düzeltilmedi (sıradaki iş). `model_testi`'nin kadraj içi
  bölümleri etkilenmez: alan büyüdüğü için kenar boşlukları artmış olur.
- Kutu, ayakta duran 1.72 m boyunda ve 0.5 m enindeki insana göredir; koşarken uzanan kol ve bacak biraz taşar.
- Rotanın hangi bölümünde olunduğu kayıtta yok (eklentinin bunu bildirmesi gerekir).
- PX4'ün uçuş kaydıyla (ULog) saat eşleştirmesi yok; yol haritası madde 17'nin işi.
- Sütunları ve kamera değerlerini ekibe anlatan Türkçe belge henüz yazılmadı (sıradaki iş).

## Adım 15 — Görüş alanı sayılarının düzeltilmesi ve `sinirlar` duraklarının yeniden ayarı (19.11.2026)

**Ne yapıldı**
- Adım 9'daki görüş alanı tablosu düzeltildi. Kalkıştan sonra dron gövdesi yerden yaklaşık 9.24 m'de, kamera
  9.2 m'de durur (Adım 9 kamerayı 8.97 m'de saymıştı). İnsanın omuzlarıyla birlikte tamamı dronun 6.5–28.2 m
  önünde görünür (en yakında boyu 195, en uzakta 111 piksel). Aradaki uzaklıklarda:

  | Dronun önünde | İnsanın görüntüdeki boyu | Yana en çok |
  |---|---|---|
  | 7 m | 194 piksel | ±6.2 m |
  | 13 m | 167 piksel | ±9.4 m |
  | 20 m | 137 piksel | ±13.1 m |
  | 25.5 m | 118 piksel | ±16.0 m |

  Yakın kenarda insanın yarısı 5.9 m'de, hiçbir yeri 5.3 m'de; uzak kenarda yarısı 31.4 m'de, hiçbir yeri 34.6 m'de
  görünür.
- `model_testi.txt` `sinirlar` bölümünde durak yerleri bu sayılara göre yeniden ayarlandı (yedi satır): sağ kenar
  hattı x 12.6 → 12.35; yakın kenar hattı y 4.2 → 4, durağı x 5.75 → 5.9; uzak kenar durağı x 30.5 → 31.4, dışarı
  çıkış x 35.2 → 36.2. Rotanın süresi değişmedi.

**Benim tespitlerim ve kararlar**
- Hata Claude'undu: Gazebo dronun yerini modelin tabanından bildirir, gövde 0.24 m üstündedir. Kayıt betiğinin
  kutuları gerçek karelerin üstüne çizilince fark edildi.

**Ne görüldü**
- Rotanın tamamı dron PX4 ile havadayken yürütüldü ve kaydedildi (140 s). Kadraj içi üç bölümde insanın tamamı her
  an görünüyor (3413 satırın hepsinde).
- Duraklarda gerçekte görünen kısım: yakında %44, uzakta %48, sağda %84, solda %14. Dron tam düz dursa sağ %50,
  sol %53 olurdu; bu denemede burnu 1.1° sağa dönüktü.

**Bilinen sınırlar**
- Yan kenarlarda görünen kısım dronun burun yönüne çok duyarlı: 1° yaklaşık 22 cm eder, görünür bant 1.2 m'dir.
  Gerçek görünen kısım her denemede kayıttan (`visible`) okunmalı.
- Adım 9 ve Adım 11 notlarındaki eski sayılar yerinde bırakıldı; geçerli olan bu adımdakilerdir.

## Adım 16 — Görüntünün koda ulaştığının örneği ve ekip için kamera belgesi (19.11.2026)

**Ne yapıldı**
- `tez/sim/kamera_karesi.py`: sim açıkken kameradan bir kare alır, NumPy dizisine çevirir,
  `~/auto_follow_kayitlar/kare_<sim saati>.png` olarak kaydeder, boyutunu ve zamanını yazar. `.venv-tez`'in Python'uyla
  çalışır (OpenCV 5.0.0.93, NumPy). Algılama yapmaz; m06 şartındaki "kamera görüntüsü laptop'taki kod tarafından okunur"
  sözünün kanıtıdır.
- Ekip için belge: "m06 Simülasyonu: Kamera ve Gerçek Değerler Kaydı" (PDF, 11 sayfa;
  `~/Desktop/Follow/m06_Kamera_ve_Gercek_Degerler_Kaydi.pdf`; 23.11'den beri `~/Desktop/Follow/9_Arsiv/m06_eski_belgeler/`
  altında, yerini `m06_Simulasyon_Kilavuzu.pdf` aldı). Belge şunları anlatır:
  - simi çalıştırma adımları,
  - kameranın gördüğü alan (yandan ve üstten çizim),
  - kameranın değerleri ve dron üzerindeki yeri (PX4 gövde ekseninde),
  - görüntüyü koda almak için kısa bir Python kodu,
  - gerçek değerler kaydıyla karşılaştırma örneği,
  - bilinen sınırlar.

  Ek A görüntü mesajının ayrıntılarını, Ek B kaydın 34 sütununu verir.

**Benim tespitlerim ve kararlar**
- Belge ekibe PDF olarak verilir, repoda `.md` olarak tutulmaz. Arkadaşlar okuyacağı için okuyucuya göre düzenlendi:
  önce ne yapılacağı, ayrıntılar sonda ek olarak.
- Örnek NumPy + OpenCV ile yazıldı, çünkü Vision kodunun izleyeceği yola en yakını bu.
- Pikselden yöne çevirme hesabı belgeye yazılmadı; o m10'un işi. Belge yalnız gereken değerleri verir.

**Ne görüldü**
- Kameranın kendi bildirdiği değerler (`camera_info`): odak 1773.925 piksel, görüntü merkezi (1152, 648), lens bozulması
  yok. Görüntü RGB, bir kare 9 MB, sim saatine göre saniyede 30 kare.
- Dron havadayken, insan rotadayken kendi simimde `kamera_karesi.py` ile kare aldım: 2304 × 1296, renkler doğru, insan
  görünüyor.
- PX4'ün `GstCameraSystem` eklentisi aynı görüntüyü sıkıştırıp UDP 5600'e de yolluyor. Paketlerin geldiği görüldü;
  QGC'de açılması denenmedi.

**Bilinen sınırlar**
- Belgedeki kısa Python kodu simsiz çalıştırıldı (hatasız başlıyor). Kare gelince çalışan satırları
  `kamera_karesi.py` ile aynı.
- Belge repoda değil. Sim bitince Hüseyin'e sorulacak: belge repoda mı dursun?

## Adım 17 — Rotanın bölümü ve yüzdesi duyuruluyor, kayda üç sütun (20.11.2026)

**Ne yapıldı**
- `InsanHareket` eklentisi, rota yürürken insanın rotanın neresinde olduğunu `/model/insan/bolum` topic'inde duyurur:
  `model_testi capraz %35` (rota, bölüm, rotanın yüzde kaçı bitti).
  - Bölüm değişince hemen, ayrıca sim saatine göre saniyede bir duyurur.
  - Rota yokken (başlamadı, bitti ya da klavyeyle kesildi) `rota yok` der.
  - İlk `bolum` satırından önceki rota komutlarında bölüm `-` olarak yazılır.
- Yüzde şöyle hesaplanır: her rota komutunun beklenen süresi toplanır (git: yol / hız, don: açı / dönüş hızı,
  bekle: süre). Biten rota komutları ve o anki komutun biten kısmı bu toplamın yüzde kaçıysa duyurulan odur. Rota
  bir bölümden başlatılsa da yüzde rotanın tamamına göre verilir.
- `gercek_degerler.py` bu duyuruyu dinler ve kayda üç sütun ekler: `route`, `section`, `progress` (toplam 37). Ekrana
  yazdığı satırın sonunda da rota, bölüm ve yüzde görünür.
- Belge (PDF) güncellendi: Topic Echo ile izleme (1. bölüm), yeni sütunlar (5. bölüm, Ek B), sınırlar.

**Benim tespitlerim ve kararlar**
- Claude önerdi, ben onayladım: topic adı `/model/insan/bolum`; içerik rota + bölüm + yüzde; saniyede bir tekrar; rota
  yokken `rota yok`. Önce boş metindi, ama terminalde boş satır göründüğü için değiştirildi.
- Yüzdeyi ben istedim: rotanın genel olarak yüzde kaçta olduğunu o an görebilmek için. İlk hâlinde sayı yalnızdı
  (`capraz 35`) ve anlaşılmıyordu; önüne `%` kondu. Kayıttaki `progress` sütunu hesap kolay olsun diye sade sayıdır.
- Bunu görmek için ayrı terminal yerine Gazebo penceresinin Topic Echo aracı kullanılır: üç nokta → Topic Echo →
  `/model/insan/bolum`.
- Publisher aracıyla rota pencereden de başlatılabiliyor. Ama yeni açılan yayıncının ilk mesajı kayboluyor, her açılışta
  ilk seferde anahtarı kapatıp açmak gerekiyor; bu yüzden belgeye konmadı.

**Ne görüldü**
- Proje dışında, dronsuz, 8 kat hızlı bir simde `model_testi` denendi.
  - Bölümler beklenen sürelerle geldi: `yaklas` 28 sn, `capraz` 16 sn, `gecisler` 21 sn, `sinirlar` 65 sn; toplam
    130 sn.
  - Duyurulan yüzde, gerçek geçen süreden en çok 4.9 yüzde puanı saptı. `gecisler` başında 35'ten 39'a sıçradı, çünkü
    köşe kavisle kesilince kalan yol bir anda bitti sayılıyor. Grafik: `Follow/3_m06_Simulasyon/Deneme/m06_bolum_yuzde_deneme.png`.
  - `sinirlar`'dan başlatınca yüzde %54'ten başladı; klavye komutuyla duyuru `rota yok`'a döndü.
- Kendi simimde Topic Echo'da önce `rota yok` göründü. Rota başlayınca `model_testi yaklas %0, %1, %2…` geldi, bölüm
  geçişinde `capraz %22`. Değiştirilmiş kayıt betiği simime bağlanınca 37 sütun yazdı; bölüm geçişi kayıtta da aynı anda
  göründü.
- PX4, Gazebo'yu `--verbose=1` ile başlattığı için eklentinin terminale yazdığı satırlar (`bölüm [capraz] başladı`
  dahil) normal simde görünmüyor.

**Bilinen sınırlar**
- Yüzde bir tahmin: insanın hızlanması, yavaşlaması ve köşe kavisleri hesaba katılmaz.
- Kayıt rota yürürken başlatılırsa ilk duyuruya kadar (en çok 1 sn) üç sütun boş kalır.
- Topic Echo ve Publisher panelleri kaydedilmiyor; her sim açılışında menüden yeniden eklenmeleri gerekiyor. Herkeste
  kendiliğinden açılmaları arayüz işinin parçası.

## Adım 18 — Follow Target modu için takip ayarları; sim terminalindeki hata satırları giderildi (21.11.2026)

**Ne yapıldı**
- Dronun ayar dosyasına (`tez/sim/airframes/22001_gz_x500_kamera_35`) PX4'ün kendi takip modu (Follow Target) için üç
  ayar eklendi: `FLW_TGT_HT 9` (takip yüksekliği, m), `FLW_TGT_DST 12` (insana uzaklık, m), `FLW_TGT_MAX_VEL 2` (insanın
  çevresinde dönme hızı sınırı, m/s). PX4'ün kendi değerleri 8, 8 ve 5.
- Aynı dosyaya `export GST_REGISTRY_FORK=no` eklendi. Sim terminalinde arada çıkan
  `NodeShared::Publish() Error: Interrupted system call` ve `ERROR [vehicle_imu] ... timestamp error` satırlarını
  giderir.
- Follow Target modu, kendi takip kodumuzla karşılaştırma ölçütü olarak denendi. Bunun için insanın konumunu PX4'e
  telefon gibi paylaşan bir betik yazıldı (`konum_paylas.py`). Betik henüz proje dışında
  (`~/Desktop/Follow/3_m06_Simulasyon/Deneme/follow_me/`); projeye eklenmedi.

**Benim tespitlerim ve kararlar**
- İnsan bize konum paylaşıyormuş gibi bir takip istedim; konum telefon gibi paylaşılsın dedim (seyrek ve hatalı).
  Sayıları Claude önerdi: saniyede 4 mesaj, saniyede 1 yeni konum, yavaş kayan yaklaşık 3 m hata.
- QGC'de modun adı Follow Me değil Follow Target; ad PX4'ten geliyor.
- İlk denemenin ortasında insanın kadrajda kalmadığını görüp takip yüksekliğini QGC'den 9 m yaptım. Sonra Claude
  ayarları tek tek değiştirip aynı rotayı yeniden denedi. En iyi sonucu veren değerlerin dosyaya yazılmasını Claude
  önerdi, ben onayladım.
- Terminalin temiz görünmesini istedim. Nedenini Claude buldu:
  - Gazebo açılırken PX4'ün kamera yayını eklentisi (GStreamer) kısa ömürlü bir yardımcı program başlatıyor.
  - O program kapanınca Gazebo'yu çalıştıran Ruby bir zamanlayıcı kuruyor ve Gazebo'yu saniyede 10 kez kesiyor.
  - Kesinti arada bir saat mesajının gönderimine denk geliyor, mesaj atılıyor; PX4 art arda iki IMU (ivme ve dönüş
    ölçen sensör) ölçümüne aynı zamanı veriyor.

  `GST_REGISTRY_FORK=no` GStreamer'ın belgeli ayarı: aynı işi yardımcı program açmadan yaptırıyor. Claude önerdi, ben
  onayladım.
- Ayar dronun ayar dosyasına yazıldı, çünkü PX4 bu dosyayı Gazebo'yu başlatmadan hemen önce okuyor ve PX4'ün kendi
  dosyaları kilitli. Böylece komut değişmiyor, ayar herkese git'ten geliyor.

**Ne görüldü**
- Takip denemeleri (`takip_testi`, `duz`…`geri` bölümleri, 156 sn; konum hatası yaklaşık 3 m). İnsanın tamamı kadrajda /
  hiç görünmüyor / drona en yakın olduğu an:
  - `FLW_TGT_DST 8`, `MAX_VEL 5` (ilk 72 sn yükseklik 8 m, sonra 9 m): %50 / %36 / 0,1 m
  - `HT 9`, `DST 12`, `MAX_VEL 5`: %62 / %26 / 0,7 m
  - `HT 9`, `DST 12`, `MAX_VEL 10`: %62 / %26 / 0,7 m
  - `HT 9`, `DST 12`, `MAX_VEL 2`: %68 / %21 / 1,8 m (dosyaya yazılan)
  - `HT 9`, `DST 12`, `MAX_VEL 2`, `FLW_TGT_RS 0,5`: %66 / %24 / 0,7 m
- Dosyaya yazılan ayarlarda kadrajın kaybedildiği %32'nin dağılımı: dronun eğimi 8°'den fazla %16, insan yanda %9, insan
  çok yakın %6, diğer %1. En zayıf bölümler `dur_kalk` (%42) ve `daire` (%49).
- Hata satırları: kendi simimin çıktısında 35 `Interrupted system call` ve 33 IMU hatası vardı, hep yan yana.
- Ölçüm (Claude'un ayrı klasörde açtığı deneme simleri):
  - Ayarsız: 1 yardımcı program, Gazebo'ya 90 sn'de 1041 kesinti. Ayarlı: yardımcı program yok, kesinti 0.
  - Follow Target modunda bütün rota: ayarlı hata yok; ayarın çıkarıldığı kopyada aynı satır çifti 1 kez çıktı.
  - Kamera yayını (UDP 5600) ayarlı ve ayarsız aynı: 75 sn'de yaklaşık 29 400 paket, 32,9 MB.

**Bilinen sınırlar**
- Her ayar tek denemeyle ölçüldü. İlk denemenin koşulları karışık (yükseklik ortasında değişti, konum hatası dizisi
  farklı).
- Kamera sabit olduğu için takip ayarlarıyla insan ancak yaklaşık üçte iki oranında tam kadrajda kalıyor.
- İlk denemede hata satırlarının 56 sn'de 27 kez çıkmasının nedeni bulunamadı; deneme simlerinde satırlar çok seyrek
  çıktı.
- Düzeltme yalnız bu dron dosyasıyla açılan simde geçerli.
- Bir bilgisayarda bozuk bir GStreamer eklentisi varsa, eskiden yardımcı program çökerdi; bu ayarla Gazebo açılışta
  çökebilir.
- QGC'de kamera görüntüsünün açıldığına gözle bakılmadı.
- `px4-listener <topic> -n <sayı>` komutu sayı 1'den büyükken simin terminaline her mesajda "ekranı temizle" kodu
  yolluyor (PX4'ün kendi davranışı); terminalde yüzlerce boş satır birikiyor.
- `konum_paylas.py` projede değil; adı ve projeye eklenmesi konuşulacak.

## Adım 19 — İnsanın konumunu PX4'e paylaşan betik projede: `konum_paylas.py` (21.11.2026)

**Ne yapıldı**
- Adım 18'de proje dışında duran betik, değiştirilmeden `tez/sim/konum_paylas.py` olarak projeye eklendi.
- Betik, sim açıkken insanın gerçek yerini Gazebo'dan okur, bir telefonun GPS'i gibi bozar ve PX4'e `FOLLOW_TARGET`
  mesajıyla yollar. PX4 için bu, QGC çalıştıran bir telefonun konum paylaşmasıyla aynıdır.
  - Mesaj saniyede 4 kez gider; konum saniyede 1 kez yenilenir.
  - Konumun hatası yavaş kayar (yaklaşık 60 saniyede başka bir hataya); büyüklüğü `--hata` ile verilir (varsayılan
    3 m, `--hata 0` hatasız). `--tohum` aynı hata dizisini yeniden verir.
  - İnsan 0,3 m/s'den yavaşsa hız yollanmaz (telefon dururken yön bildirmez).
- Kullanımı: sim açıkken `python3 tez/sim/konum_paylas.py`, sonra QGC'den Follow Target moduna geçilir.

**Benim tespitlerim ve kararlar**
- Claude önerdi, ben onayladım: betiğin adı `konum_paylas.py` kalır ve `gercek_degerler.py`'nin yanında durur. Betik
  dünya dosyasını kendi yanındaki `worlds` klasöründe arıyor; `tez/sim` altında bu klasör zaten var.
- Yeni paket gerekmedi: `pymavlink 2.4.50` ve Gazebo Python bağları `tez/env/VERSIONS.md`'de zaten sabit.

**Ne görüldü**
- Projeye eklenen dosya, Adım 18'deki denemelerde kullanılan dosyayla birebir aynı.
- Claude'un ayrı klasörde açtığı penceresiz deneme siminde (dron yerde) betik projedeki yerinden çalıştırıldı
  (`--hata 3 --tohum 1`):
  - Betik PX4'ü buldu ve saniyede bir durum satırı yazdı. İnsan 13 m doğuda duruyordu; paylaşılan konum 4,5 m hatalıydı,
    hız 0.
  - PX4'ün `follow_target` konusunda konum göründü: enlem 47.397994, boylam 8.546385. Bu, dünyanın sıfır noktasından
    yaklaşık 16,7 m doğu ve 2,6 m kuzey eder; betiğin yazdığı hatayla uyuşuyor.

**Bilinen sınırlar**
- Projedeki kopyayla yalnız yerde, duran insanla deneme yapıldı; Follow Target uçuşu bu kopyayla yinelenmedi.
- Hata modeli bir tahmin; gerçek bir telefonun GPS'iyle karşılaştırılmadı.
- Betik PX4'ün 14540 portunu dinler. Aynı portu kullanan başka bir programla birlikte çalışması denenmedi.
- Betik ekip kılavuzunda (PDF) henüz anlatılmıyor.

## Adım 20 — İnsan durmadan önce yavaşlıyor: durma kodunun düzeltmesi (21.11.2026)

**Ne yapıldı**
- `InsanHareket` eklentisinde durma kuralı düzeltildi. Adım 7'deki kod "bu adımda fren yapamıyorsa bir adım sonra dur"
  diyordu, ama insan ilk ayak geçişinde, hızı ne olursa olsun bir anda duruyordu.
- Yeni kural: insan, freninin sığdığı ilk adımın sonunda durur; gerekirse birkaç adım daha atar. Ayakta durma
  animasyonuna ancak hızı çok düşünce (kalan fren yolu 5 cm'den az) geçer.
- Rota kodu durma emrini aynı hesapla verir (`StopDistance()`), böylece insan durak noktasında durur.
- Rota koduna bir kural eklendi: rota komutu yürüyüş hızı isterken insan hâlâ koşu animasyonundaysa (koşudan
  yavaşlıyorsa) durma emri ancak duruş noktaya yakın (±0,32 m) bitecekse ya da insan noktaya vardıysa verilir. Yoksa
  insan yürüyüşe geçene kadar beklenir, çünkü koşu adımı uzun (2,1 m), yürüyüş adımı kısadır (0,64 m).

**Benim tespitlerim ve kararlar**
- Tutarsızlığı Claude buldu ve düzeltmeyi önerdi; kod değişmeden önce bana gösterildi, ben onayladım.
- Claude'un ilk hesabı (rotalardaki yürüyüş duraklarının %93'ü sert) yanlış çıktı: o hesap yalnız klavyeyle rastgele
  bir anda durdurmak için geçerliydi. Rota, durma emrini adımın başında verdiği için eski kod rotalarda çoğu durakta
  zaten yumuşak duruyordu. Asıl sorun klavyeyle durmada ve koşarak varılan duraklardaydı.
- Rota koduna eklenen kural başta önerilmemişti. İlk denemede iki durakta insan noktayı 1,3–1,6 m geçince eklendi.

**Ne görüldü**
- Ölçümler Claude'un ayrı klasörde açtığı deneme siminde yapıldı (PX4'süz, penceresiz, 4 kat hızlı; konum her 0,068
  sim saniyesinde bir örneklendi). "Sert duruş": iki örnek arasında 1 m/s'den fazla hız kaybı.
- Klavye gibi komutla, rastgele anda durdurma (her hızda 12 duruş):
  - 1,6 m/s: eski kodda 7 sert duruş, durma süresi 0,14–0,48 sn. Yeni kodda sert duruş yok; en büyük kayıp 0,38 m/s,
    durma yolu 0,7–1,2 m, süre 0,8–1,2 sn.
  - 4 m/s: eski kodda 12 sert duruş (en çok 3,37 m/s kayıp). Yeni kodda sert duruş yok; en büyük kayıp 0,41 m/s, durma
    yolu 3,3–5,3 m, süre 1,6–2,1 sn.
- Rotalar (`model_testi` 13 duruş, `takip_testi` 10 duruş):
  - Eski kodda 4 sert duruş: `model_testi`'de 3,5 m/s ile varılan üç durak (2,5–2,6 m/s kayıp) ve `takip_testi`'de `duz`
    bölümünün sonu (1,6 m/s). Yeni kodda sert duruş yok; en büyük kayıp 0,40 m/s.
  - Duruş yerleri eskiye göre en çok 0,61 m değişti (`sinirlar`'da (12,3, −9,9) ve `duz` sonu (82, 0)); ortanca
    (medyan: değerlerin yarısı bundan küçük) fark `model_testi`'de 0,19 m, `takip_testi`'de 0,09 m.
  - Durak noktasına en uzak duruş: `model_testi`'de 1,18 m (eskiden 0,99 m; ikisi de 3,5 m/s ile varılan (36,2, 2,0)
    durağı), `takip_testi`'de 0,71 m (eskiden 0,24 m).
  - Rota süreleri: `model_testi` 130,2 → 131,0 sn, `takip_testi` 163,2 → 163,4 sn.
- Kendi simimde baktım: klavyeyle yürürken ve koşarken (4 m/s) tuşu bırakarak ve `model_testi` rotasının `gecisler`
  bölümüyle. Duruş doğal görünüyor.

**Bilinen sınırlar**
- Koşarak durakta duran insanın son adımı koşu animasyonuyla, yavaşlayarak biter.
- Koşu hızıyla varılan duraklarda duruş yeri bir koşu adımı kadar (2,1 m) oynayabilir; bu eski kodda da böyleydi.
- Adım 18'deki takip denemeleri eski durma koduyla yapıldı; duruş yerleri en çok 0,6 m değiştiği için o sayılar yeni
  kodla birebir karşılaştırılamaz.
- `sinirlar` durakları Adım 15'te uçuşta denenmişti; yeni duruş yerleriyle uçuş yinelenmedi.

## Adım 21 — İnsan klavyeyle oyunlardaki gibi yönetilebiliyor: yön komutu `cmd_yon` (22.11.2026)

**Ne yapıldı**
- `InsanHareket` eklentisine ikinci bir komut eklendi: yön komutu. `/model/insan/cmd_yon` topic'inden
  `gz.msgs.CmdVel2D` mesajı gelir: hız [m/s] ve gidilecek yön (dünyada, radyan; 0 = doğu, sola doğru artar).
- İnsan o yöne döner ve yüzü o yöne bakarak yürür; yana ya da geri yürümez.
  - Yönden 45°'ye kadar sapmışsa hızını korur ve kıvrılarak döner.
  - Sapma büyüdükçe yavaşlar; 135° ve üstünde durur, yerinde döner (saniyede en çok 120°), sonra yürür.
  - Dururken yöne bakmıyorsa önce yerinde döner.
- Komut yinelenmelidir: yarım saniye (gerçek zaman) yeni komut gelmezse insan durur. Hızı 0 olan komut da durdurur.
- Yön komutu, `cmd_vel` gibi, yürüyen rotayı keser.
- Eski `cmd_vel` komutu (ileri hız + dönüş hızı) ve rotalar değişmedi. Yeni paket gerekmedi: `CmdVel2D` Gazebo'nun
  kendi mesajıdır.

**Benim tespitlerim ve kararlar**
- Klavyede W ile A ya da D'ye birlikte basınca insanın daire çizmesini istemedim: çapraz gitmeli, yalnız A ya da D
  basılınca o yöne dönüp yürümeli; oyunlardaki gibi. Claude'dan geniş bir araştırma istedim (dört kol: oyun motorları,
  yönün hangi eksene göre verileceği, gerçek insan ölçümleri, simülatörler).
- Dönüş ve yavaşlama sayıları oyun motorlarından değil gerçek insan ölçümlerinden seçildi (Claude önerdi): oyunlardaki
  anlık dönüş (saniyede 360–540°) insanın yapamadığı bir şey, sim gerçekçi kalmalı.
- İlk denemede W'ye A ya da D eklenince insan anlık yavaşlıyordu. Sordum; gerekmediği çıktı, eşik 20°'den 45°'ye
  çekildi.
- Tuşların yönü kameraya göre okunacak ve tuşlar değişene kadar sabit kalacak; bu çevirmeyi klavyeyi okuyan program
  (panel) yapar, eklenti dronu bilmez. Böylece dron dönerken basılı tuş insanın yolunu bükmez. Claude önerdi, ben
  onayladım.
- Topic adını Claude'a bıraktım: `cmd_yon` (öbür topic'lerle, `cmd_vel`, `rota`, `bolum`, aynı kalıpta).
- Koşu bana gereğinden hızlı göründü: tasarım örneğindeki 4 m/s hızlı bir koşuymuş (saatte 14,4 km). Örnekteki koşu
  ayarı 3 m/s'ye çekildi. Rotalardaki koşu hızlarına (3,5 m/s) dokunulmadı.

**Ne görüldü**
- Ölçümler Claude'un ayrı açtığı deneme siminde yapıldı (PX4'süz, penceresiz, gerçek zaman hızında, saniyede 20
  komut; yürüme 1,6 m/s, koşma 4 m/s). "Döndü": yüzü yeni yöne 10°'den yakın.
  - Yürürken 45° (W'den W+D'ye): 0,66 sn'de döndü, hız düşmedi.
  - Yürürken 90°: 1,34 sn, en düşük hız 1,13 m/s. Gerçek insanda ölçülen: 1,46 sn ve 1,13 m/s.
  - Yürürken tersine: 2,20 sn. Gerçek insanda ölçülen: 2,22 sn.
  - Duruştan 90°: 0,68 sn'de döndü, 1,38 sn'de hızındaydı. Duruştan 180°: 1,44 ve 2,12 sn.
  - Koşarken 45°: 0,81 sn, hız düşmedi. 90°: 1,72 sn, en düşük 3,0 m/s. Tersine: 2,83 sn, en düşük 1,4 m/s.
  - Yana kayma yok (hareket yönü ile bakış yönü arası en çok 0,9°).
  - Hızı 0 olan komutla yürürken 0,8–1,1 sn'de, koşarken 2,1 sn'de durdu. Komut kesilince 1,2 sn'de durdu.
- Projedeki derlemeyle rotalar eski kodla aynı yürüdü: `model_testi` 131,0 sn (dün 131,0), `takip_testi` 163,4 sn
  (dün 163,5); ikisi de aynı yerde bitti (en çok 1 cm fark).
- `tez/pin/verify_pin.sh --worktree`: KILIT SAĞLAM.
- Araştırma raporu, ölçüm tablosu ve yolların resmi: `~/Desktop/Follow/3_m06_Simulasyon/Klavye_Arastirmasi/m06_Klavye_Kontrolu.pdf` (depoda değil).

**Bilinen sınırlar**
- Bu komutu klavyeden gönderecek program (panel) henüz yok; komut yalnız deneme betiğiyle gönderildi. Kendi simimde
  klavyeyle denemedim; tuşların hissine yalnız tasarım örneğinde (tarayıcıda) baktım.
- Tuşların yönünü kameraya göre okuma kuralı panelin işi; eklentide yok, simde denenmedi.
- Koşudaki dönüş ve fren sınırları sporcu ölçümlerinden aşağı çekilerek seçildi; sporcu olmayanlar için ölçüm
  bulunamadı.
- Zaman aşımı gerçek zamanla ölçülür: sim gerçek zamandan yavaş koşarsa süre sim saatinde daha kısa olur.
- Uçuşta (dron havadayken) yön komutuyla deneme yapılmadı.

## Adım 22 — İnsanın yönünü PX4'e Raspberry Pi gibi paylaşan betik: `yon_paylas.py` (22.11.2026)

**Ne yapıldı**
- Yeni betik `tez/sim/yon_paylas.py`: sim açıkken kameradan insana giden yönü PX4'e gönderir. Mesaj, Yusuf Kurt'un
  takip modunun (m15) Pi'den beklediği biçimdedir: MAVLink 2 `DEBUG_FLOAT_ARRAY`, adı `AF_LOS`.
  - `data[0..2]`: kameradan insanın ortasına yön, uzunluğu 1, gövde eksenlerinde (ileri, sağ, aşağı). Kameranın
    eğimi içindedir. Yön dronun gövdesine göredir: dronun eğimi değişince yön de onunla değişir (yere paralel
    eksene çevrilmez).
  - `data[3]`: gecikme [ms] (Yusuf Kurt'un kodunda `INPUT_AGE`, AF_LOS mesajının 4. sayısı); yönün doğru olduğu
    andan gönderime kadar geçen sim süresi. Kurt'un `auto_follow status` çıktısındaki `latency` ayrı bir şeydir: bu
    gecikme + mesajın PX4'e varma süresi.
  - `data[4]`: sıra numarası (1, 2, 3 ...). `data[5]`: hedef var 1 / yok 0.
- Kameranın her karesinde bir mesaj gider (saniyede 30). Görüntünün kendisi alınmaz; yön Gazebo'nun bildirdiği
  konumlardan hesaplanır.
- İnsanın yarısından azı görüntüdeyse "hedef yok" denir ve son geçerli yön gönderilir (hiç görülmediyse 1, 0, 0);
  NaN gönderilmez.
- Seçenekler: `--gecikme <ms>` her mesajı o kadar geç yollar (Pi'nin bir kareyi işleme süresi yerine),
  `--her <N>` N karede bir mesaj yollar, `--gorunen <oran>` "hedef var" eşiğini değiştirir.
- `gercek_degerler.py`: kameranın insandan ne gördüğünü bulan hesap tek bir işleve (`seen_by_camera`) taşındı; kayıt
  betiği de yeni betik de onu kullanır. Yazdığı dosya değişmedi. Açıklamadaki "saniyede yaklaşık 60 satır" 50 oldu.

**Benim tespitlerim ve kararlar**
- Yusuf Kurt 20.11'de simin `AF_LOS` gönderebilmesini istedi; eski `TEZ_LOS` (`DEBUG_VECT`) zaman bilgisini
  taşımıyordu.
- Betik simin bildiği doğru yönü gönderir: hatasız bir görüntü işleme kodunun göndereceği şeydir. Yönü görüntüden
  bulmak Yusuf Ortatepe'nin işi (m10–m12).
- Adı, "hedef var" kuralını (insanın en az yarısı görüntüde) ve hesabın tek işlevde toplanmasını Claude'a bıraktım.
- `--gecikme` ve `--her` seçeneklerini Claude önerdi: gerçek Pi 11 ms'de ve her karede yanıt vermeyecek; Yusuf
  modunu geç ve seyrek gelen bilgiyle de deneyebilsin.
- Betiği kendi simimde dron havadayken çalıştırdım: PX4'te `listener debug_array` mesajı `AF_LOS` adıyla gösterdi.

**Ne görüldü**
- Ölçümler Claude'un ayrı açtığı penceresiz deneme siminde yapıldı (9 m'de eğik duran sabit bir dron, insan
  `model_testi`'nin `sinirlar` bölümünü yürürken, 60 sn).
  - Saniyede 30,3 mesaj; sıra numarası hep 1 arttı; vektör uzunluğu 1,000000; NaN yok.
  - Yön, aynı anda tutulan `gercek_degerler.py` kaydıyla aynı (bileşen başına fark en çok 0,000005: kaydın
    yuvarlaması).
  - Gecikme: ortanca 11 ms, en çok 23 ms (açılışın ilk saniyesinde bir kez 83 ms).
  - İnsan görüntüye 5 kez girip çıktı; `data[5]` (hedef var / yok) her seferinde kuralla uyuştu, hedef yokken son
    geçerli yön gitti.
  - `--gecikme 80 --her 2`: gecikme 80–84 ms, saniyede 15,2 mesaj.
  - `konum_paylas.py` ile birlikte, iki başlatma sırasında da ikisi birden çalıştı.
  - Sim hızı değişmedi (1,000).
- Eski ve yeni `gercek_degerler.py` aynı simi aynı anda kaydetti: 3211 ortak satırın hepsi aynı.
- `tez/pin/verify_pin.sh --worktree`: KILIT SAĞLAM.

**Bilinen sınırlar**
- Yusuf Kurt'un moduyla uçtan uca denenmedi: modu kendi dalında (`ozellik/m15-takip-kodu`), bu dalda yok.
- Mesajın biçimi ortak arayüz belgesi (yol haritası 3–5) yazılana kadar m15'in kullandığı biçimdir; o belgeyle
  değişirse betik de değişir.
- Simde insanın ortası yerden 0,86 m'dir; m15 bu noktayı 1,0 m kabul ediyor (`AF_TGT_HGT`): uzaklıkta ~0,2 m fark.
- İnsan görüntüdeyse ne kadar uzakta olursa olsun "hedef var" denir; gerçek algılama uzakta insanı kaçırabilir.
- Konumlar saniyede 50 kez geldiği için yön kareden en çok 16 ms eski olabilir; gecikme bunu sayar.

## Adım 23 — Panelin tasarımı spec'e yazıldı: `panel.md` (22.11.2026)

**Ne yapıldı**
- `panel.md` eklendi: panelin ekranı, yerleşim davranışı, klavyeyle yönetme kuralları, kısayollar, kullandığı veri,
  kabul ölçütleri, teknoloji, simde gerekenler, yapım sırası ve açık konular.
- `planning/requirements.md`'ye panel için iki satır eklendi.
- Kod yok.

**Benim tespitlerim ve kararlar**
- Tasarım, tarayıcıda açılan örnek üzerinde on sürümde olgunlaştı; onayladığım sürüm v10 (depoda değil).
- Panel parça parça yapılacak; her parça ayrı konuşulup ayrı onaylanacak.

**Bilinen sınırlar**
- "Panel açıkken simin hızı ≥ 0,99" ölçütü bugün tutmuyor (0,97); çözüm yolu `panel.md`'nin açık konularında.
- Qt paketleri `tez/env/VERSIONS.md`'de yok; kod yazılmadan önce repo sorumlusuna sorulacak.
- Panelin depodaki yeri ve adı belli değil.

## Adım 24 — Zemin eski simdeki gibi; `takip_testi` rotasının geçtiği yerde toprak yol (22.11.2026)

**Ne yapıldı**
- Yeni model `tez/sim/models/zemin/`: `duz_alan` dünyasının zemini. Rotanın çevresindeki 120 m × 120 m'lik alan
  25 parçadan oluşur (her biri 24 m, kendi resmiyle); dışı 48 m'de bir tekrarlanan tek resimdir.
- Zeminde iki tür çim (koyu ve açık bölgeler), yer yer aşınmış yamalar ve toprak yol vardır. Yol, insanın
  `takip_testi` rotasında yürüdüğü yerden geçer; 3,2 m genişliğindedir; kenarı düzensizdir ve iki yanında aşınmış
  çim şeridine karışır.
- Yeni betik `tez/sim/zemin_uret.py` zemini üretir: dört kamu malı fotoğrafı (sık çim, açık çim, aşınmış çim,
  toprak) rastgele desenlerle karıştırır. Yolun yerini, insan rotayı yürürken tutulan gerçek değer kaydından alır.
- `duz_alan.sdf`: zeminin eski çim resmi çıktı, yerine `zemin` modeli eklendi. Üstünde durulan düzlem değişmedi.
- `tez/sim/models/cim_zemin/` silindi (Adım 7'deki tek çim fotoğrafı; artık kullanılmıyor).
- Kaynaklar ve yeniden üretme adımları `models/zemin/KAYNAK.md`'de. Üretilen resimler depoda durur; kimsenin
  kendi bilgisayarında üretmesi gerekmez.

**Benim tespitlerim ve kararlar**
- Yolu ben istedim: insanın nereye doğru yürüyeceği görülebilsin.
- Önce çimin üstüne ayrı bir şerit olarak denendi (tek doku, sonra üç katman); ikisi de yapıştırma gibi durdu.
  Eski simdeki yol çok daha gerçekçiydi: orada yol zeminin resmine boyanmıştı.
- Bu yüzden eski simin zemin tarifi aynen alındı (ağaçlar hariç). Tarifi değiştiren denemeleri beğenmedim.
- Yol yalnız `takip_testi`'nde olsun dedim. Genişliği eski simdekinin iki katı yaptırdım (3,2 m).
- Renkler eski simdekinin 1,37 katı aydınlık: bu simde çimi açmıştım (Adım 7), palet öyle kaldı.
- Üretilen resimlerin depoda durmasını Claude önerdi, kabul ettim: herkeste aynı olur, kimseye paket kurdurmaz.
- Kendi simimde dronu kaldırıp insanı `takip_testi`'nde yürüttüm; zemin ve yol güzel görünüyor.

**Ne görüldü**
- Zemin projede `python3 tez/sim/zemin_uret.py <kayıt>` ile üretildi (yaklaşık 4 dakika); 26 resim ve 26 mesh (3B
  şekil dosyası), beğendiğim deneme üretimiyle bayt bayt aynı çıktı.
- Projedeki dünya penceresiz açıldı: `zemin` yüklendi, hata yok; insan `takip_testi`'nde yolun üstünde yürüdü.
- Kamera görüntüsü alınırken sim hızı 1,000 ve saniyede 30 kare; düz çimdekiyle aynı. Simin belleği 551 MB'tan
  589 MB'a çıktı.
- `tez/sim/kur.sh` çalıştırılmadan sim açılmadı (`Unable to find uri[model://zemin]`); `kur.sh`'tan sonra açıldı.
- `tez/pin/verify_pin.sh --worktree`: KILIT SAĞLAM.

**Bilinen sınırlar**
- Rota dosyası değişirse zemin yeniden üretilmelidir; betik NumPy ve Pillow ister (yalnız üreten kişide).
- Depo yaklaşık 40 MB büyüdü; rota her değiştiğinde yeniden büyür.
- Bu dalı alan herkes bir kez `tez/sim/kur.sh` çalıştırmalıdır; yoksa sim zemini bulamaz ve açılmaz. `kur.sh`
  silinen `cim_zemin` modelinin eski bağlantısını kaldırmaz (zararsız, boşta kalır).
- Resimler pikseli 1,2 cm olacak ayrıntıdadır; yere çok yakından bakınca bulanık görünür.
- `model_testi` ve klavyeyle yönetme için yol yoktur; yol sahnede hep durur.
- Rotanın batı ucunda daire ile geri dönüş aynı yerden geçtiği için yol orada genişler.
- Eski simdeki ağaçlar alınmadı.
- Kılavuzdaki kamera resimleri bu zeminden önce çekildi.

## Adım 25 — Simin kullandığı paketler sabit sürümleriyle `VERSIONS.md`'de (23.11.2026)

**Ne yapıldı**
- `tez/env/VERSIONS.md`'ye simin kullandığı ama yazılı olmayan paketler, bu bilgisayarda kurulu sabit sürümleriyle
  eklendi: Gazebo geliştirme paketleri (eklenti `InsanHareket` bunlarla derlenir), panel için Qt 5.15.13 paketleri,
  Gazebo Python bağlarının kullandığı protobuf 3.21.12, zemin üretimi için NumPy 2.5.3 ve Pillow 10.2.0, PX4'ün
  kamera görüntüsünü QGroundControl'e yollayan GStreamer 1.24.
- Qt paketlerini dondurma komutu ve sürüm kontrolüne iki satır eklendi.

**Benim tespitlerim ve kararlar**
- Kural 4: sabit sürümüyle yazılmayan araç kullanılmaz. `zemin_uret.py` (Adım 24) NumPy ve Pillow'u bu kayıt olmadan
  kullanıyordu; panel de Qt kullanacak. Kaydı panel kodundan önce bu dalda yaptım.
- Hüseyin'in onayını PR'da isteyeceğim. Çatıdaki `docs/02-ortak-yazilim-surumleri.md` ve `tech-stack.md`'ye
  yazmadım (tech-stack'i Hüseyin günceller; çatıya yazmak ayrı PR); PR açıklamasında belirtilecek.
- Qt paketleri bende elle değil Gazebo'yla birlikte kurulmuş ve dondurulmamış; dondurma komutunu ekledim, kendi
  makinemde çalıştırmadım (sistem ayarı).

**Ne görüldü**
- Yazılan sürümler `dpkg-query` ve `python3 -c "import numpy, PIL; ..."` ile bu bilgisayarda doğrulandı.

## Adım 26 — İkinci görüşte bulunan hatalar düzeltildi (23.11.2026)

**Ne yapıldı**
- Sim, Claude'un ayrı klasörlerde çalışan ajanlarına baştan sona inceletildi: temiz bir klonda kılavuzu izleme, hata ve
  güvenlik, bakım ve sadelik, kurallara uyum. Bulunan kesin hatalar tek tek düzeltildi; her biri ayrı commit (28
  commit, yalnız `tez/sim/` altında 11 dosya). Her satır: dosya, ne değişti, neden.
- `yon_paylas.py`:
  - Sim saati artık Gazebo'nun saatinden (`/world/<dunya>/clock` topic'i, her fizik adımında gelir) okunuyor. Önce
    bilgisayarın saatinden tahmin ediliyordu: sim gerçek zamandan yavaşken ya da bir an durunca `data[3]`'e (gecikme)
    fazla yazılıyor, `--gecikme` kısa uygulanıyordu.
  - `--her 0`, `--gecikme nan`, `--gorunen 2` gibi yanlış değerlerde Türkçe hata verip duruyor; önce ya çöküyor ya da
    sessizce yanlış çalışıyordu.
  - PX4 beklenirken tuttuğu kareler en çok 300 (10 sn); önce bellek saatte ~90 MB büyüyordu.
- `yon_paylas.py`, `konum_paylas.py`: `kill -INT` ve `kill -TERM` ile Ctrl+C gibi duruyorlar (son satırı yazıp 0 ile).
  Önce bir betikten arka plana atılınca `kill -INT` onları hiç durdurmuyordu; PX4 beklenirken Ctrl+C hata izi basıyordu.
- `konum_paylas.py`: varsayılan bağlantı `udpin:127.0.0.1:14030` (K1, aşağıda).
- `gercek_degerler.py`:
  - Dosya kapandıktan sonra satır yazılmıyor (yazma ve kapatma tek kilit altında). Önce Ctrl+C anında gelen bir konum
    mesajı `ValueError` basıyordu.
  - Satırlar Python'un `csv` modülüyle yazılıyor: adında virgül olan bir rota ya da bölüm sütunları kaydırmıyor. Normal
    kayıtlar bayt bayt aynı.
  - Sim yeniden başlayınca (sim saati geri gidince) uyarı ve özet yazıp 0 ile çıkıyor (K2). Önce sessizce bekliyor,
    sonra yeni denemeyi aynı dosyaya yazmayı sürdürüyordu.
  - `--cikti` var olan bir dosyayı silmiyor: Türkçe hata ve 1 (K4).
  - Çıkışta seyrek görülen çökme ("terminate called", çıkış 134) yok: kayıt kapanıp özet yazılınca süreç doğrudan
    bitiriliyor (`os._exit`). Nedeni: Python kapanırken Gazebo'nun iş parçacığı hâlâ bir mesajı işliyordu.
- `kamera_karesi.py`:
  - Aynı nedenle çıkıştaki "terminate called without an active exception" çökmesi yok (aynı yöntem).
  - Kare kaydedilemezse (klasör yazılamıyor, disk dolu) Türkçe hata ve 1; önce "Kaydedildi" deyip 0 ile çıkıyordu.
  - Aynı adlı kare varsa adın sonuna `_2`, `_3` ekliyor (K4).
- `InsanHareket` eklentisi (C++):
  - NaN ya da sonsuz sayı içeren `cmd_vel` / `cmd_yon` komutları atılıyor, sayılıyor ve terminale seyrek bir Türkçe
    hata satırı yazılıyor. Önce tek bir bozuk mesaj insanın yerini kalıcı olarak NaN yapıyordu.
  - Gazebo'yla haberleşen nesne (`_node`) artık geri çağrıların kullandığı üyelerden önce yok ediliyor (C++ üyeleri
    tanım sırasının tersiyle yok eder). Sim kapanırken yeni bir komutun silinmiş belleğe dokunabildiği an kapandı.
  - `Announce` işlevinin, aynı adlı üyeyi gölgeleyen parametresi `_route_file` oldu; derleme uyarısız.
  - Başlıktaki örnek bölüm `takip_testi donus` (önceki örnek `model_testi hareket` diye bir bölüm yoktu).
- `kur.sh`:
  - Git'in `exclude` dosyalarının yeri `git rev-parse --git-path` ile bulunuyor; önce git worktree'de (aynı deponun
    ikinci çalışma klasörü) yarıda duruyordu.
  - PX4'te aynı adlı gerçek bir eklenti dosyası varsa ona dokunmuyor (`ATLANDI`); önce sessizce kısayolla değiştirirdi.
  - Boş bir klasörde `*` adlı bozuk kısayol üretmiyor (`nullglob`).
  - PX4 derlenmemişse hiçbir şey yapmadan `HATA` yazıp 1 ile duruyor (K5); önce "bitti" deyip 0 ile çıkıyordu.
  - `tez/sim`'i gösteren bozuk kısayolları ve onların `exclude` satırlarını siliyor (K5). Adım 24'te silinen
    `cim_zemin` modelinin eski kısayolunu artık kaldırıyor.
- `zemin_uret.py`:
  - Modelin adı ve `model://` adresleri çıktı klasörünün adından; önce hep `zemin` yazıyordu (başka klasöre üretilen
    zemin sessizce `zemin`'in resimlerini gösterirdi).
  - Toprak yol yalnız kaydın `takip_testi` satırlarından çiziliyor; kayıtta başka rota da varsa yol yanlış çıkıyordu.
    Bugünkü zemin bayt bayt aynı üretiliyor.
  - Kullanım satırı üç argümanı da anlatıyor.
- `worlds/duz_alan.sdf`: ilk yorum, PX4'ün `default.sdf`'inden neyin değiştiğini doğru sayıyor (önce "yalnız dünyanın
  adı değişti" diyordu).
- `models/zemin/KAYNAK.md`: zemini yeniden üretme tarifi tam: hangi komut hangi terminalde, kameralı dron neden
  gerekli, kalkış gerekmez, rotanın bittiği nasıl anlaşılır.
- `airframes/22001_gz_x500_kamera_35`: `FLW_TGT_DST 12` → `11.4` (K6) ve üstündeki yorum.

**Benim tespitlerim ve kararlar**
- İncelemeyi, bulguları ve düzeltmeleri Claude önerdi. Kesin hatalar simde doğrulandıktan sonra sorulmadan düzeltildi;
  davranışı değiştirenlerde karar benim (K1–K6, 22.11.2026 gece).
- **K1:** `konum_paylas.py` PX4'ün onboard payload bağlantısına (SITL'in araçtaki ek bir cihaz için açtığı ikinci
  MAVLink bağlantısı: UDP 14030; `-i 1` ile açılan ikinci PX4'te 14031) geçti; `yon_paylas.py` 14540'ta kaldı. Neden:
  iki betik aynı portu dinleyince, aynı anda başlatılırsa biri PX4'ü hiç bulmuyordu. Ekip standardında
  (`agent-os/standards/python/companion.md`) 14540 Pi kodunundur; `yon_paylas.py` Pi gibi davrandığı için orada kalır.
  Claude'un ilk önerisi tersiydi (`yon_paylas.py`'yi taşımak); standardı atlamıştı, düzeltildi.
- **K2:** kayıt, sim yeniden başlayınca uyarıp düzgün kapanır.
- **K3:** `cmd_vel`'de de 0,5 sn yeni komut gelmezse insan dursun dedim; sonra **geri aldım**. Neden: Gazebo'nun
  Teleop paneli (gz-gui 8.4.0) `cmd_vel`'i yalnız bir şey olunca yolluyor: düğme sekmesinde tık başına tek mesaj,
  kaydırma çubuğunda yalnız oynatılınca, klavye sekmesinde işletim sisteminin tuş tekrarıyla (ilk tekrar ~0,5 sn
  sonra). 0,5 sn'lik zaman aşımı Teleop'u bozardı (kaynak: gz-gui 8.4.0'ın `Teleop.cc`, `Teleop.qml` dosyaları).
  `cmd_vel` Gazebo'nun standart davranışında kalır: son komut yeni komut gelene dek geçerlidir; durdurmak için
  Teleop'un Stop düğmesi ya da sıfır hız. Zaman aşımı yalnız `cmd_yon`'da (panelin klavyesi) var.
- **K4:** `--cikti` var olan dosyayı silmez, hata verir; aynı adlı kareye `_2` eklenir.
- **K5:** `kur.sh` PX4 derlenmemişse hata koduyla durur; `tez/sim`'i gösteren bozuk kısayolları temizler.
- **K6:** takip uzaklığının ölçüsü Yusuf Kurt'unki (m15): hedefte izlenen nokta yerden 1,0 m (`AF_TGT_HGT`), açı 35°
  → (9 − 1,0) / tan 35° = 11,4 m. PX4'ün Follow Target'ı da 11,4 m'ye ayarlandı; ikisi aynı uzaklıkta karşılaştırılır.
  `planning/requirements.md`'deki 12,9 m cümlesinin altına not düştüm. `AF_LOS`'un gösterdiği nokta insanın ortası
  (0,86 m) kalır; Kurt'a "simde `AF_TGT_HGT` 0,86 birebir tutar" diye yazılacak.
- `data[3]` için Türkçe metinlerde "yaş" yerine "gecikme" denir (Kurt'un kodunda `INPUT_AGE`, AF_LOS mesajının 4.
  sayısı). Kurt'un `auto_follow status` çıktısındaki `latency` ayrı bir şeydir: bu gecikme + mesajın PX4'e varma süresi.

**Ne görüldü**
- Düzeltmeler Claude'un ayrı klasörde açtığı penceresiz deneme simlerinde denendi (PX4'lü ve PX4'süz; kameraya sürekli
  bir abone açıktı, standart simdeki gibi). Kesin hataların hepsi geçti:
  - Gecikme sim saatiyle doğru: `--gecikme 80` gerçek zaman hızındaki simde de, %70 hızla giden simde de 80,0 ms
    (önce %70 hızda gerçekte 8 ms iken 433 ms yazılıyordu). Sim 5 sn duraklatılınca 300 ms'lik gecikme en çok 304 ms.
  - NaN komutta insan yerinde kaldı, terminalde hata satırı çıktı, ardından rota normal yürüdü.
  - `kamera_karesi.py` 20 kez: çökme 0. Yazılamayan klasörde hata ve 1. `gercek_degerler.py` 20 durdurmada
    `ValueError` 0, 20'sinde de çıkış 0; bütün kayıtlarda 37 sütun.
  - `kill -INT` / `-TERM` altı durumda da 0 ve son satır. Yanlış seçeneklerde hata ve 2. PX4 bulunamazken bellek 3
    dakikada büyümedi. Sim 8 kez açılıp kapandı, çökme yok.
  - İki paylaşan betik PX4'ten önce ve aynı anda başlatıldı: ikisi de PX4'ü buldu (K1). Var olan kayıt dosyası korundu.
    Derlenmemiş bir klonda `kur.sh` `HATA` ve 1. Bozuk kısayol silindi. PX4'te `FLW_TGT_DST` 11.4.
- `AF_LOS` gecikmesi sim saatiyle (dron havada, insan `takip_testi`'nde, 5208 mesaj): ortanca 8 ms, en çok 24 ms. PX4'ün
  aldığı değer de aynı. Adım 22'deki 11 / 23 ms bilgisayarın saatiyle yapılmış bir tahmindi. Kurt'un `latency`'si
  ortanca 12–20 ms, en çok 40 ms.
- Follow Target, `FLW_TGT_DST 11.4` ile (`takip_testi`'nin `duz`…`geri` bölümleri, ~3 m konum hatası, aynı tohumla iki
  deneme): insanın tamamı kadrajda %67,7 / %67,6, hiç görünmüyor %23,5 / %23,3, ortanca uzaklık 11,2 m. 12 m'nin
  Adım 18'deki kaydı aynı hesapla: %67,8 / %21,4, ortanca 12,1 m. "Tamamı" aynı kaldı, "hiç" ~2 yüzde puanı arttı. En
  zayıf bölümler yine `daire` (%44–46) ve `dur_kalk` (%50–51).
- Kurt'un modu (m15; `AF_TRK_ANG 35`, `AF_VEL_MAX 5`, `AF_K_FF 1`) rotada üç kare alınırken: gecikme yüzünden reddedilen
  mesaj 0 (düzeltmeden önce 89–90).
- **Kare alınınca simin bir an durmasının kökü bulundu.** Dizüstünün dış ekran kartı (AMD RX 6600M) 5 sn hiçbir şey
  çizmeyince güç tasarrufu için uykuya geçiyor. Penceresiz deneme siminde kameraya kimse abone değilken kamera
  çizilmiyor. Yeni bir görüntü abonesi gelince (`kamera_karesi.py`, `gz topic -e`) Gazebo kartın uyanmasını ~1 sn (ilk
  seferde 1,2–1,5 sn) bekliyor; bu sürede sim de, onunla adım adım ilerleyen PX4 de (lockstep: ikisi birbirini
  bekleyerek ilerler) duruyor. Eski `yon_paylas.py` gecikmeyi bilgisayarın saatiyle hesapladığı için durmadan sonraki
  1 sn'deki 30 mesaja 1–1,4 sn gecikme yazıyordu, m15 de onları reddediyordu. Sim saatiyle ret 0. Standart
  `make px4_sitl gz_...` siminde PX4'ün kamera yayını eklentisi kameraya sürekli abone olduğu için bu durma olmaz
  (koddan; ölçülmedi). Yeni zemin suçsuz: eski çimli ve zeminsiz dünyada da aynısı oldu.

**Bilinen sınırlar**
- Eklentinin yok edilme sırası (yukarıda `_node`) tam çözüm değil: Gazebo'nun nesnesi o an çalışmakta olan bir geri
  çağrının bitmesini beklemiyor; sim kapanırken çok nadiren o çağrı silinmiş belleğe dokunabilir.
- Kayıt (K2) yeniden başlamayı ancak dronun ve insanın yeri gelince anlıyor. Dron dünyadan silinirse (PX4'süz simde
  dünyayı sıfırlamak gibi) betik bir şey yazmadan bekliyor. Gerçek kullanımda (sim kapatılıp açılır, PX4 dronu ekler)
  çalışıyor: 0,59 sn'de kapandı.
- Dünya sıfırlanınca `insan_izle` (0, 0)'a gidiyor (dünya dosyasında 13, 0); rota verilince düzeliyor. Sıfırlama PX4'lü
  simi zaten bozuyor: dünya sıfırlanmamalı.
- `kur.sh`, gösterdiği yer `..` içeren biçimde (kısaltılmamış yolla) yazılmış bozuk bir kısayolu silmiyor. Kendi
  kurduğu kısayollar böyle olmadığı için önemi düşük.
- Aynı anda alınan kareler (`kamera_karesi.py` üç kez birden) aynı ada yazıyor: ad önce denetleniyor, sonra yazılıyor.
  Sırayla alınınca `_2`, `_3` çalışıyor. Adım 28'de düzeltiliyor.
- `cmd_vel`'de zaman aşımı yok (K3 geri alındı): komutu gönderen program kapanırsa insan son komutla yürümeyi
  sürdürür; Teleop'ta Stop ile ya da sıfır hızla durur.
- Kurt'un modu bu ayarlarla iki denemenin ikisinde de `donus` → `slalom` geçişinde Hold'a düştü: insan 3,5 m/s ile
  drona doğru koşunca görüntünün altından çıkıyor (uzaklık 3,6–4,6 m), 1 sn "hedef yok" → Hold. Bu m06'dan değil;
  Kurt'a bildirilecek.
- Penceresiz denenemeyenler: Teleop paneli, QGC'de mod seçimi, pencereli standart sim.

## Adım 27 — Ortak modül `sim_ortak.py`, tip ipuçları, ruff ve testler (23.11.2026)

**Ne yapıldı**
- Yeni dosya `tez/sim/sim_ortak.py`: betiklerin paylaştığı değerler ve hesaplar tek yerde (K7). İçinde:
  - Simdeki adlar: dünya `duz_alan`, dron `x500_kamera_35_0`, `insan_izle`, actor `insan`, dronun `base_link`'i,
    kameranın `camera_link`'i ve sensörü `imager`. `--dunya`, `--dron`, `--insan` seçenekleri her betikte aynı
    varsayılan ve aynı yardım metniyle buradan gelir.
  - İnsanın ölçüleri: kalça yerden 1,0 m (Gazebo insanın yerini kalçasından bildirir), boy 1,72 m, omuz eninin yarısı
    0,25 m.
  - Topic adları (konum, sim saati, kamera, insanın komutları), sim zamanını saniyeye çevirme, `camera_info`'yu ve
    dronun parçalarının (link) yerini okuma.
  - Kameranın insandan ne gördüğünü bulan hesap (`seen_by_camera` ve dönüş hesapları); `gercek_degerler.py`'den aynen
    taşındı.
  - Yalnız Python'un kendi kütüphanesini kullanır, Gazebo'yu içe aktarmaz: testler simsiz çalışır.

  Önce aynı değer betiklerde ayrı ayrı yazılıydı (`duz_alan` 4, `x500_kamera_35_0` 3 kez, kalça 1,0 iki betikte); biri
  değişip öbürü unutulursa betik hiçbir uyarı vermeden yanlış çalışırdı. Yalnız bir betiğin kullandığı değerler
  (portlar, `AF_LOS` adı, telefonun hata sayıları) kendi betiğinde kaldı.
- `gercek_degerler.py`: kayıt satırı tek tablodan yazılıyor (`COLUMNS`: her sütunun adı, nasıl yazılacağı ve anlamı,
  dosyadaki sırasıyla). Önce sütun adları ve değerleri, elle aynı sırada tutulan iki ayrı listeydi; biri kayarsa bütün
  sütunlar sessizce kayardı. Artık değeri unutulan bir sütun hata verip durur.
- Tip ipuçları (her argümanın ve dönen değerin türü kodda yazılı): beş betiğin bütün işlevlerinde. Herkese açık her
  işlev ve sınıfa kısa bir açıklama (docstring). Standart (`agent-os/standards/global/coding-style.md`) ikisini de
  istiyor.
- ruff (Python kodunu biçimleyen ve hata arayan araç; 0.16.9, `tez/env/analiz-requirements.txt`'te sabit): ayarı
  `tez/sim/ruff.toml`, eski simin ve Vision'ın tarifiyle (satır en çok 120 karakter, Python 3.12; kurallar E, F, W, I,
  B, UP, N, ANN). Ayar çatının kökünde değil (kural 8). Bütün betiklere `ruff format` uygulandı; `ruff check` temiz.
- Testler `tez/sim/testler/` altında (pytest; 61 test). Sim, PX4 ve donanım gerekmez: Gazebo'nun ve PX4'ün yerine
  `sahte.py` geçer (gerçek Gazebo mesajlarını kurar, MAVLink baytlarını pymavlink'le paketler, sanal bir saat yürütür).
  - `test_sim_ortak.py` (14): kamera hesabı elle hesaplanan değerlerle: kameranın ekseni üstündeki insan görüntünün tam
    ortasında; bilinen bir yerin pikseli ve yönü; kenardaki insan kısmen görünür; kameranın arkasındaki görünmez; yön
    hep 1 uzunlukta ve PX4 gövde ekseninde (ileri, sağ, aşağı).
  - `test_tek_kaynak.py` (4): `sim_ortak.py`'deki adlar ve kalça yüksekliği dünya dosyası, kamera modeli, airframe ve
    eklentideki değerlerle aynı.
  - `test_yon_paylas.py` (10): gönderilen baytlar pymavlink'le geri okunur: `AF_LOS` biçimi, yön, gecikme (sim %70
    hızla giderken de 80 ms), sıra numarası, hedef var / yok; yanlış seçeneklerde hata.
  - `test_konum_paylas.py` (2): `FOLLOW_TARGET`'teki konum, yükseklik, hız ve hata; aynı `--tohum` aynı hata dizisi.
  - `test_rotalar.py` (22): iki rota dosyasının her satırı eklentinin okuma kurallarına uyuyor; hiçbir hız eklentinin
    sınırını (6 m/s) aşmıyor; her bölümün adı tek.
  - `test_gercek_degerler.py` (6), `test_kamera_karesi.py` (3): kayıt tablosu, virgüllü adlar, sim yeniden başlayınca
    kaydın bitmesi, var olan dosya; karenin kaydı, `_2`.
- Çalıştırma, deponun kökünden:

      ~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -m pytest tez/sim/testler
      ~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -m ruff check --config tez/sim/ruff.toml tez/sim

**Benim tespitlerim ve kararlar**
- **K7:** ortak modül, gerçekçilik işinden (Aşama 3: başka insan modeli, başka dünya) önce yapılır; o işte değişecek
  değerler tek yerde olsun. İçeriğini Claude önerdi.
- **K8:** standartlara uyum: spec.md, küçük pytest testleri (standart: "yeni özellik testsiz birleştirilmez"), tip
  ipuçları ve ruff, kısa commit başlığı (Adım 25'ten beri ilk satır en çok 72 karakter, ayrıntı gövdede). Hepsini Claude
  önerdi; "ne öneriyorsan yapabilirsin" dedim.
- Yeni paket gerekmedi: pytest 9.1.1, ruff 0.16.9 ve OpenCV `tez/env/analiz-requirements.txt`'te, pymavlink
  `.venv-tez`'te.

**Ne görüldü**
- Davranışın aynı kaldığı, her alt adımdan sonra betikleri değişiklikten önceki hâlleriyle aynı mesajlarla çalıştırıp
  çıktıları karşılaştırarak gösterildi (Claude'un ayrı klasöründe):
  - Sahte Gazebo ve PX4'le 20 senaryo (dron dönüp eğiliyor, insan uzaklaşıp dronun altından geçiyor, sim yeniden
    başlıyor, sim %70 hızla gidiyor, PX4 yok): ekran, CSV, MAVLink baytları ve PNG'lerden oluşan 77 dosyanın 77'si bayt
    bayt aynı.
  - Gerçek Gazebo haberleşmesi ve UDP ile: 300 satırlık kayıt, PX4'e giden 300 `AF_LOS` ve 100 `FOLLOW_TARGET` bayt bayt
    aynı; betikler deponun kökünden de `tez/sim` içinden de çalışıyor.
  - `--help` ve hata mesajları aynı (20 dosyanın 19'u; tek fark `zemin_uret.py`'nin argümansız çalıştırılınca verdiği
    hatadaki satır numaraları).
  - Zemin baştan üretildi: 54 dosya depodaki zeminle bayt bayt aynı.
- Testlerin hatayı gerçekten yakaladığı denendi: Adım 26'daki düzeltmeler tek tek geri alınınca her biri en az bir
  testi kırdı (ör. sim saati kullanılmayınca 2, kalça 0,95 m yapılınca 6 test).
- `ruff format --check`: 17 dosya biçimli; `ruff check`: temiz; `pytest`: 61 testin hepsi geçti (0,7 sn).
- Her commit kendi başına çalışıyor: ruff ayarından sonra ruff temiz, testler eklendikçe 18 → 30 → 52 → 61 geçiyor.

**Bilinen sınırlar**
- Dünya dosyasındaki kalça yüksekliği ve eklentinin topic adları Python'dan okunamıyor (o dosyalara bu adımda
  dokunulmadı). Tek kaynak yerine `test_tek_kaynak.py` onları her test çalışmasında `sim_ortak.py` ile karşılaştırıyor.
- Testler Gazebo'nun ve PX4'ün yerine sahte düzenek kullanır; simin kendisini sınamaz (sim denemeleri Adım 26'daki gibi
  ayrıca yapılır).
- Yan bulgu, düzeltilmedi: `konum_paylas.py` `FOLLOW_TARGET`'i 0,25 sn'de değil 0,26 sn'de bir gönderiyor (saniyede
  ~3,85; ekranı "4" diyor), çünkü zamanı 20 ms'de bir gelen konum mesajlarıyla denetliyor. Davranış değişikliği olduğu
  için bana sorulacak.
- `ruff format`'ın uygulandığı commit büyük (313 satır eklendi, 140 çıktı); anlam değişikliği yukarıdaki bayt bayt
  karşılaştırmayla dışlandı.
- Testler çalışınca `tez/sim` altında `.pytest_cache` ve `__pycache__` oluşur; git'te görünmez.

## Adım 28 — Anlaşılır Türkçe kelimeler; son iki küçük düzeltme; `cmd_vel` olduğu gibi kaldı (23.11.2026)

**Ne yapıldı**
- `kamera_karesi.py`: aynı sim anında birden çok kare alınınca biri ötekinin üstüne yazılıyordu (iki program aynı
  anda "bu ad boş mu" diye bakıp ikisi de "boş" buluyordu). Artık kare dosyası yalnız ad boşsa açılıyor; doluysa
  `_2`, `_3`… ekleniyor.
- `konum_paylas.py`: konum saniyede 4 değil 3,85 kez gidiyordu (her aralık 0,26 s oluyordu). Bir sonraki gönderme
  artık planlanan zamandan 0,25 s sonra; ortalama saniyede 4,0.
- Koddaki Türkçe metinler (terminal çıktıları, yardım metinleri, eklentinin mesajları, `kur.sh`, model açıklamaları)
  ve spec dosyaları anlaşılır kelimelerle yazıldı: gecikme (eskiden "yaş"), port ("kapı"), topic ("konu"),
  deneme ("koşu", bir deneme anlamında), karşılaştırma ölçütü ("taban"), kısayol / "PX4'e tanıtıldı" ("bağ"),
  rota komutu ("iş"), sağ-sol açısı ("yön", kayıttaki açı), sıra numarası, lens, eğim, insan, uzaklık, klavyeyle
  yönetmek. Panelin tasarımındaki yazılar: Rotayı baştan başlat, Rotaya dön, Hız çarpanı, Yerleşim, Kameraya
  uzaklık, Kenar boşluğu (ve Rota şeridi, Deneme özeti). Komut, seçenek, topic, dosya ve CSV adları değişmedi.
- `InsanHareket.hpp` ve eklentinin açılış mesajları iki komutun farkını söylüyor: `cmd_vel` son komut yenisi
  gelene dek geçerli; `cmd_yon` yarım saniye tekrarlanmazsa insan durur.

**Benim tespitlerim ve kararlar**
- "Yaş" bana bir şey çağrıştırmadı, kafa karıştırdı; "gecikme" dedim. Bu süreyi ayarlayan seçenek zaten
  `--gecikme`. Kodda Yusuf Kurt'un adı kalır: AF_LOS mesajının 4. sayısı onun kodunda `INPUT_AGE`.
- Şimdiye kadarki bütün Türkçe metinlerin aynı gözle taranmasını istedim; Claude'un tablosunu onayladım. "Sim hızı"
  kaldı (benim kelimem); insan için "klavyeyle sürmek" yerine "klavyeyle yönetmek".
- Adım 26'da önerilen `cmd_vel` zaman aşımını geri aldım: Gazebo'nun Teleop paneli (gz-gui 8.4.0) `cmd_vel`'i
  yalnız tıklayınca ya da tuşa basınca bir kez yolluyor (Claude kaynak kodundan gösterdi); zaman aşımı paneli
  bozardı. Zaman aşımı yalnız `cmd_yon`'da var.

**Ne görüldü**
- Testler 61'den 65'e çıktı, hepsi geçiyor; `ruff check` ve `ruff format --check` temiz; eklenti uyarısız derleniyor.
- Aynı anda üç kare alan deneyde: eskisinde çoğunlukla tek dosya kalıyordu, yenisinde 5 denemenin 5'inde üç dosya.
- Konum paylaşımı: önce saniyede 3,846, sonra 4,000 mesaj (sahte ve gerçek gz-transport ile).
- `kur.sh` projede çalıştı: "PX4'e tanıtıldı: …" satırları, eklenti derlendi.
- `tez/pin/verify_pin.sh --worktree`: KILIT SAĞLAM.

**Bilinen sınırlar**
- Konum artık biraz daha sık gittiği için Follow Target denemeleri Adım 26'daki sayılarla birebir aynı çıkmayabilir;
  Aşama 2 denemelerinde yeniden ölçülecek.
- Eski adımlardaki terminal çıktısı alıntıları (ör. `bağlandı`, "59 işin 51. işinden") o günün kaydı olarak kaldı.
- Kılavuz ve Yusuf Kurt'un belgesindeki ekran satırları ("yaş", "sıra", "yön") belgeler yenilenirken değişecek.

## Adım 29 — Testleri çalıştıran kısa betik: `tez/sim/testler/calistir.sh` (23.11.2026)

**Ne yapıldı**
- Yeni betik `tez/sim/testler/calistir.sh`: kendi klasöründeki testleri her klasörden çalıştırır. `.venv-tez`'in
  Python'unu kullanır (`tez/env/VERSIONS.md`, "Laptop analiz/araç Python ortamı"; pytest orada); o yoksa pytest'i
  olan `python3`'ü. İkisi de yoksa `.venv-tez`'in nasıl kurulacağını Türkçe yazar ve 1 ile çıkar. Seçenekleri
  pytest'e gider (ör. `-k rota`). Adım 30'dan beri kısa komutu `sim-test`.
- `--rootdir`: pytest'in kökü testlerin klasöründe kalır. O olmadan `~`'dan çalıştırınca pytest `~`'yu kök alır,
  önbelleğini oraya koyar ve deponun üstündeki klasörlerde `conftest.py` arar.
- `ruff.toml` ve `conftest.py` artık betiği gösteriyor; `conftest.py` betiksiz çalıştırma için uzun komutu da yazıyor.

**Benim tespitlerim ve kararlar**
- Testleri çalıştıran komut 140 karakterdi; kopyalarken sonu kesildi. Klasörü kesilen `pytest` bütün PX4 deposunu
  taradı ve bu testlerle ilgisi olmayan 87 hata verdi. Kısa bir betik istedim.

**Ne görüldü**
- Claude'un ayrı klasöründe: deponun kökünden, `~`'dan ve `tez/sim`'den çalıştırınca 65 testin hepsi geçti;
  `-k rota`: 23 geçti, 42 seçilmedi.
- `.venv-tez` yokken (ya da pytest'siz bir `.venv-tez` ile) ve `python3`'te pytest yokken: Türkçe satırlar ve 1.
  `.venv-tez` yokken pytest'li `python3` ile: 65 test `python3` ile geçti.
- shellcheck 0.9.0: bulgu yok; `ruff check` ve `ruff format --check`: temiz.

**Bilinen sınırlar**
- Betik `.venv-tez`'i yalnız `~/Desktop/Projects/Auto-Follow/.venv-tez`'te arar (`VERSIONS.md`'deki yer).
- Bu not Adım 29 yapılırken yazılmamıştı; Adım 31'de, o adımın commit mesajından eklendi.

## Adım 30 — Kısa komutlar: `sim-ac`, `sim-kalk`, `sim-rota` … (23.11.2026)

**Ne yapıldı**
- Yeni klasör `tez/sim/komutlar/`: simi kullanmak için sekiz kısa komut. Her biri birkaç satırlık bir bash betiği.
  `kur.sh` onları `~/.local/bin`'e kısayol olarak koyar; her terminalde, her klasörden çalışırlar. `--help` (ya da
  `-h`) her birinin ne yaptığını Türkçe söyler.

  | Kısa komut | Ne yapar | Yerine geçtiği uzun komut |
  |---|---|---|
  | `sim-ac [dünya]` | simi kameralı dronla açar; dünya verilmezse `duz_alan` | deponun kökünde `make px4_sitl gz_x500_kamera_35_duz_alan` |
  | `sim-kalk` | dronu 9 m'ye kaldırır (airframe'deki `MIS_TAKEOFF_ALT`) | PX4 terminalinde `commander takeoff` |
  | `sim-rota <rota> [bölüm]` | insanı rotada yürütür (ör. `sim-rota takip_testi donus`) | `gz topic -t /model/insan/rota -m gz.msgs.StringMsg -p 'data: "takip_testi donus"'` |
  | `sim-kayit` | gerçek değerleri CSV'ye kaydeder | `python3 tez/sim/gercek_degerler.py` |
  | `sim-kare` | kameradan bir kare alır | `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python tez/sim/kamera_karesi.py` |
  | `sim-konum` | insanın konumunu PX4'e telefon gibi paylaşır (Follow Target) | `python3 tez/sim/konum_paylas.py` |
  | `sim-yon` | kameradan insana giden yönü PX4'e paylaşır (`AF_LOS`) | `python3 tez/sim/yon_paylas.py` |
  | `sim-test` | simsiz testleri çalıştırır | `tez/sim/testler/calistir.sh` |

  Seçenekler aynen geçer: `sim-yon --gecikme 80`, `sim-kayit --cikti deneme.csv`, `sim-test -k rota`,
  `sim-kalk --instance 1` (`-i 1` ile açılan ikinci PX4).
- Yanlış bir girdide ya da sim kapalıyken her komut ne yapılacağını Türkçe söyler ve 1 ile çıkar:
  - `sim-ac`: olmayan dünyada var olan dünyaların listesi; PX4'e henüz tanıtılmamış dünyada çalıştırılacak `kur.sh`
    komutu (tam yoluyla).
  - `sim-kalk`: PX4 derlenmemişse ya da PX4'e ulaşılamazsa (sim kapalı) ne yapılacağı. PX4'ün kendi satırı da görünür
    ("PX4 server not running").
  - `sim-rota`: rota adı yoksa, rota ya da bölüm yanlışsa rotaların ve bölümlerinin listesi. Bölümler rota
    dosyalarındaki `bolum` satırlarından, eklentinin okuduğu kuralla okunur. Sim kapalıysa uyarır: `gz topic -p`
    kimse dinlemezken de hatasız biter, insan kıpırdamaz ve nedeni görünmez. Bu yüzden önce eklentinin topic'i
    (`/model/insan/rota`) `gz topic -l`'de aranır.
  - `sim-kare`: `.venv-tez` yoksa (OpenCV orada) onu kurma adımları.
- `kur.sh`:
  - `tez/sim/komutlar/`'daki her dosyayı `~/.local/bin`'e kısayol olarak koyar; klasör yoksa açar.
  - `~/.local/bin`'de aynı adlı bir dosya ya da başka bir yeri gösteren kısayol varsa (başka bir klon, kullanıcının
    kendi programı) ona dokunmaz: `ATLANDI` der, nereyi gösterdiğini ve nasıl değiştirileceğini yazar.
  - Gösterdiği dosya artık olmayan ve bir `tez/sim/komutlar` klasörünü gösteren kısayolları siler (silinmiş ya da adı
    değişmiş komut, taşınmış ya da silinmiş klon). `~/.local/bin`'deki başka hiçbir şeye dokunmaz.
  - Sonunda kısa komutları tek satırda sayar; `~/.local/bin` PATH'te değilse "oturumu kapatıp açın" der.
- Testler: `tez/sim/testler/test_komutlar.py` (52 test). Komutlar ve `kur.sh` program olarak çalıştırılır; make, gz,
  px4-commander, python3 ve cmake yerine, nasıl çağrıldıklarını yazan küçük sahte programlar geçer. Her çalıştırmada
  `HOME` geçici bir klasördür: gerçek `~/.local/bin`'e yazılmaz, sim ve PX4 açılmaz.

**Benim tespitlerim ve kararlar**
- Uzun komutları kopyalarken karıştırıyorum (Adım 29'da testlerin komutu 140 karakterdi, sonu kesildi). "Komutların
  hepsi kısa olsun, uzun komut yazmak istemiyorum hiçbir zaman … nasıl öneriyorsan öyle kısalt" dedim. Komutları,
  adlarını ve `~/.local/bin` yöntemini Claude önerdi.
- QGroundControl'ün Takeoff kaydırıcısıyla kaldırınca dron ~3 m'de kaldı (kayıtta en yüksek 3,08 m); kamera insanı
  göremedi. Airframe'deki 9 m (`MIS_TAKEOFF_ALT`) `commander takeoff` ile kullanılıyor. Kalkış artık `sim-kalk` ile.
- Neden `~/.local/bin`: kullanıcının kendi programları için Ubuntu'nun standart yeri; `~/.profile` oturum açılırken
  o klasörü PATH'e ekler (bu bilgisayarda zaten PATH'te). Kısayol depodaki dosyayı gösterdiği için `git pull` komutları
  hemen günceller ve herkeste aynıdır (Adım 9).
- Kısa komutlar `kur.sh`'ta PX4 derlemesi denetiminden **sonra**, öbür kısayollarla birlikte tanıtılır. Neden: derleme
  yokken `kur.sh` hiçbir şey yapmadan `HATA` ve 1 ile durur (Adım 26, K5); komutlar önce tanıtılsaydı yarım iş kalırdı.
  Derleme olmadan komutlar zaten işe yaramaz: `sim-ac` `kur.sh`'ın kısayollarını, `sim-kalk` PX4'ün derlemesini ister.
- `sim-ac` PX4'ün kendi komutunu çalıştırır; özel bir başlatıcı değildir (spec: "Özel başlatıcı yoktur").

**Ne görüldü**
- Claude'un ayrı klasöründe, geçici bir `HOME` ile (gerçek `~/.local/bin`'e dokunulmadı; sim ve PX4 açılmadı):
  - `sim-ac`, `sim-kalk`, `sim-rota`, `sim-test`: `--help` Türkçe, 0. `sim-kayit`, `sim-konum`, `sim-yon`, `sim-kare`:
    `--help` betiklerin kendi yardımı, 0.
  - `sim-ac yok_dunya`: `HATA: "yok_dunya" adında bir dünya yok` ve `Var olan dünyalar: duz_alan`, 1.
  - `sim-rota yok` ve `sim-rota takip_testi yok`: rotaların ve bölümlerin listesi, 1. Sim kapalıyken
    `sim-rota takip_testi donus`: `HATA: sim açık değil (/model/insan/rota topic'i yok)`, 1 (2,1 sn). Yalnız
    `/model/insan/rota`'yı dinleyen küçük bir Python programına karşı (ayrı bir gz bölmesinde, `GZ_PARTITION`): mesaj
    `takip_testi donus` olarak ulaştı, 0 (3,0 sn). gz-transport 13.6.0'da `gz topic -l` yalnız dinlenen topic'leri de
    listeliyor; eklentinin `rota` topic'i böyledir.
  - `sim-kalk` derlemesiz klonda: `HATA: PX4 derlenmemiş (… yok). Önce simi açın: sim-ac`, 1.
  - `sim-kare` OpenCV'siz: `.venv-tez`'i kurma adımları, 1.
  - `kur.sh` sahte bir depoda (PX4 derlemesi yalnız `CMakeCache.txt`, cmake sahte): 8 kısayol kuruldu; ikinci
    çalıştırmada aynı; başka yeri gösteren `sim-kalk` ve aynı adlı dosya `sim-test` `ATLANDI`; silinmiş bir komutun ve
    taşınmış bir klonun kırık kısayolu silindi (ikincisi yeniden kuruldu); kullanıcının kırık başka kısayolu kaldı.
    PATH'te değilken `NOT` satırı çıktı. Derlemesiz klonda: `HATA`, 1, `HOME`'da hiçbir şey yok.
- Testler: 117 testin hepsi geçti (65 + 52; 1,5 sn). Yeni testlerin her biri, denetlediği davranış bilerek bozulunca
  kırıldı (12 değişiklik; ör. `"$@"`'ın unutulması, `readlink -f`'in unutulması, kısayolların derleme denetiminden
  önce kurulması). `ruff check` ve `ruff format --check` temiz; shellcheck 0.9.0: komutlarda ve `kur.sh`'ta bulgu yok.
- **Gerçek simde henüz denenmedi:** `sim-ac`, `sim-kalk` ve `sim-rota` simde ana oturumda denenecek.

**Bilinen sınırlar**
- `sim-kalk` kalkışın olup olmadığını bilmez: PX4'ün `commander takeoff`'u kalkış reddedilince de 0 ile biter; ret
  nedeni ("Preflight Fail: No connection to the GCS" gibi) sim terminalinde ve QGC'de yazar. Bu yüzden komut her
  seferinde QGC'yi bir satırla hatırlatır.
- `sim-kalk`'ın söylediği 9 m airframe'in varsayılanıdır (`param set-default`). QGC'de `MIS_TAKEOFF_ALT` değiştirilirse
  PX4 o değeri kullanır, komut yine "9 m" der. Bir test, komuttaki 9'un airframe'deki değerle aynı olduğunu denetler.
- QGC'nin kaydırıcısının neden ~3 m önerdiği incelenmedi.
- `sim-rota` simi bulmak için ~2 sn bekler (`gz topic -l`, gz'nin keşif süresi kadar bekliyor).
- `kur.sh`'ın kendisi kısa komut değildir: ilk kurulumda (kısa komutlar henüz yokken) ve her `git pull`'dan sonra yine
  `bash ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/kur.sh`. İstenirse bunun için de bir kısa komut eklenebilir.
- `~/.local/bin` ilk kez `kur.sh` ile açıldıysa kısa komutlar oturum kapatılıp açılana dek bulunmaz (Ubuntu'nun
  `~/.profile`'ı klasörü yalnız varsa ekler); `kur.sh` bunu söyler.
- `~/.local/bin`'de başka bir klonun kısayolları varsa (`ATLANDI`) komutlar o klonu çalıştırır; `kur.sh` bunu söyler,
  değiştirmez.
- Belgelerdeki öteki uzun komutlar (`models/zemin/KAYNAK.md`'deki `gz topic …`, betiklerin başındaki kullanım
  satırları, kılavuz) bu adımda değişmedi.

## Adım 31 — Sim tek pencerede: `sim-baslat`, `sim-kapat`; `kur.sh` için `sim-kur` (23.11.2026)

**Ne yapıldı**
- Yeni kısa komut `sim-baslat [dünya]`: çağrıldığı terminali bölmelere ayırır (tmux; oturumun adı `sim`). Yeni
  pencere açmaz.

      ┌──────────────── SIM ────────────────┐
      │ sim-ac [dünya]: PX4 ve Gazebo       │
      ├────── YÖN ───────┬────── KONUM ─────┤
      │ sim-yon          │ sim-konum        │
      ├──────────────── KOMUT ──────────────┤
      │ sim-kalk, sim-rota takip_testi ...  │
      └─────────────────────────────────────┘

  - SIM üstte, yüksekliğin yaklaşık yarısı; YÖN ve KONUM ortada yan yana; KOMUT altta, imleç orada. Bölmelerin adı
    üst kenarlarında. YÖN ve KONUM PX4'ü kendileri bekler ("PX4 bekleniyor"); hepsi aynı anda başlar.
  - KOMUT bölmesi açılınca iki satır yazar:

        Komutları buraya yazın: sim-kalk, sim-rota takip_testi, sim-kare, sim-kayit
        Kapatmak için: sim-kapat. Yazı kopyalamak için Shift'e basılı tutarak seçin.

  - Fare yalnız bu oturumda açık: tıklanan bölme seçilir, kenarı sürüklenince bölme büyür, tekerlek geriye kaydırır.
    Bütün ayarlar `sim` oturumunun, penceresinin ya da bölmelerinin kendi ayarı; başka tmux oturumları ve
    `~/.tmux.conf` olduğu gibi kalır.
  - Bölmedeki program bitince (Ctrl+C, hata) bölme kapanmaz: çıktısı kalır, altına "sim-ac kapandı. Yeniden
    başlatmak için bu bölmede: sim-ac" yazar ve aynı bölmede bir kabuk açılır.
  - Bölmeler terminalin boyutunda kurulur, sonra gösterilir. 160x45'lik terminalde SIM / orta / KOMUT 20 / 10 / 11
    satır; tmux'un varsayılan 80x24'ünde kurulup sonradan büyütülseydi 17 / 12 / 12 olurdu.
  - Sim zaten açıksa ikincisini açmaz: "Sim zaten açık; ona bağlanılıyor" der ve açık simi gösterir. Bir dünya
    verildiyse onun kullanılmadığını ve nasıl kullanılacağını da söyler (`sim-kapat`, sonra `sim-baslat <dünya>`).
  - Pencereden dönülünce terminale "Sim penceresi kapandı." ya da sim arka planda sürüyorsa "Geri dönmek için:
    sim-baslat · kapatmak için: sim-kapat" yazar.
  - tmux yoksa `sudo apt install tmux` der, 1. `sim` adında, `sim-baslat`'ın açmadığı bir tmux oturumu varsa ona
    dokunmaz: `HATA`, 1. Ad hep tam karşılaştırılır (`=sim:`); adı "sim" ile başlayan başka bir oturum sim sayılmaz.
- Yeni kısa komut `sim-kapat`: `sim` oturumunun bölmelerine Ctrl+C gönderir (SIM, YÖN, KONUM; KOMUT'ta çalışan bir
  program varsa ona da), programlar kapanınca (en çok 10 sn) oturumu kapatır. PX4, Gazebo ve betikler kendi
  terminallerinde Ctrl+C'ye basılmış gibi kapanır, özetlerini yazar. 10 sn'de kapanmayan programın bölmesini söyler
  ve onunla birlikte kapatır. KOMUT bölmesinden de çalışır: kendi bölmesine Ctrl+C göndermez, kendini beklemez. Sim
  yoksa "Açık bir sim penceresi yok", 0. Başka tmux oturumlarına ve başka süreçlere dokunmaz.
- Yeni kısa komut `sim-kur`: `tez/sim/kur.sh`'ı çalıştırır; her `git pull`'dan sonra uzun yol yerine. İlk kurulumda
  yoktur (onu da `kur.sh` koyar): PX4 bir kez derlenir (`make px4_sitl`), `kur.sh` bir kez uzun yoluyla çalıştırılır
  (`bash ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/kur.sh`). `sim-kur --help` bunu söyler.
- `tez/env/VERSIONS.md`, "Aynı olması önerilir": tmux 3.4 (Ubuntu 24.04 paketi 3.4-1ubuntu0.2). tmux zaten
  "Geliştirme araçları (apt)" komutundaydı, sürümsüz.
- Testler (`tez/sim/testler/test_komutlar.py`) 52'den 71'e; hepsi 136. tmux testleri her test için ayrı bir tmux
  sunucusuyla çalışır (soketi `/tmp`'de yeni bir klasörde, `TMUX_TMPDIR`): kullanıcının tmux oturumları görülmez.
  sim-ac, sim-yon ve sim-konum yerine Ctrl+C'ye kadar çalışan, Ctrl+C'de 0,3 sn'de "özet" yazıp make gibi sinyalle
  ölen sahte programlar geçer. Biri `script` ile kurulan gerçek bir terminalde (120x40) çalışır. tmux yoksa tmux
  testleri atlanır.

**Benim tespitlerim ve kararlar**
- "Her birini ayrı terminalde açmak can sıkıcı… bir sürü terminal açmaya uğraşıyor ve bunlar ekranda yer
  kaplıyor" dedim. Bölmeli tek pencereyi (tmux) ve yerleşimi Claude'un önizlemesinden seçtim. Beğenmezsem sonra
  sekmeli pencereye (gnome-terminal sekmeleri) geçilebilir; her bölmede yalnız bir kısa komut çalıştığı için sekmeli
  sürüm aynı komutları sekmelerde açar.
- Sim açıkken ikinci `sim-baslat`: ikinci sim açılmaz, açık olana bağlanılır (Claude'un önerisi). Neden: terminal
  penceresi kapatılınca sim arka planda sürer; ikinci bir sim ilkiyle çakışırdı (aynı PX4 portları, iki Gazebo).
  Bağlanmak kaybolan pencereyi geri getirir.
- `sim-kur`, Adım 30'un bilinen sınırı için ("`kur.sh`'ın kendisi kısa komut değildir").

**Ne görüldü**
- Claude'un ayrı klasöründe; geçici bir `HOME`, kendi tmux sunucusu (soketi ayrı klasörde) ve sahte sim-ac, sim-yon,
  sim-konum ile. Gerçek `~/.local/bin`'e, kullanıcının tmux oturumlarına ve ekranına dokunulmadı; sim ve PX4
  açılmadı.
  - `sim-baslat` (terminal yokken): "Burası bir terminal değil: sim arka planda açık…", 0.
    `tmux list-panes -s -t =sim: -F '#{pane_title} #{pane_current_command}'`: `SIM bash`, `YÖN bash`, `KONUM bash`,
    `KOMUT bash`. Program, bölmenin kabuğunun çocuğu olarak çalışıyor (`/bin/sh …/komutlar/sim-ac`, `…/sim-yon`,
    `…/sim-konum`). 80x24'te SIM 80x10, YÖN 39x5, KONUM 40x5, KOMUT 80x6; imleç KOMUT'ta.
  - KOMUT'un `capture-pane`'i: yukarıdaki iki satır ve kabuğun istemi.
  - İkinci `sim-baslat orman`: `Sim zaten açık; ona bağlanılıyor …` ve `Not: "orman" kullanılmadı …`; tek oturum,
    4 bölme, programlar yeniden başlamadı.
  - `sim-kapat`: üç sahte program Ctrl+C aldı ve özetini yazdı; oturum kapandı, `simulasyon` adlı başka oturum ve
    programı olduğu gibi kaldı. Yeniden `sim-kapat`: "Açık bir sim penceresi yok", 0.
  - Gerçek terminal yolu (`script` ile 120x40): `sim-baslat` pencereyi terminalin boyutunda gösterdi; KOMUT'a
    yazılan `sim-baslat` açık simi buldu; KOMUT'a yazılan `sim-kapat` pencereyi kapattı, terminalde "Sim penceresi
    kapandı." yazdı.
- Bulunan hata: ilk sürümde bölmenin kabuğu `set -m` ile çalışıyordu. Ctrl+C'de kendini sinyalle öldüren bir
  programda (make böyle yapar) kabuk da bitiyor, bölme kapanıyordu. İlk sahte program `exit 130` ile çıktığı için
  testler bunu görmedi. Düzeltme `trap : INT`; sahte program artık make gibi sinyalle ölüyor.
- Komutların her satırı bilerek bir kez bozuldu (22 değişiklik; ör. `set -m`, Ctrl+C'nin yok sayılması, `exec bash`
  yok, adın baştan eşleşmesi, fare her oturumda, Ctrl+C'den sonra beklememek, kendi bölmesine Ctrl+C). İkisi önce
  hiçbir testi kırmadı (terminal boyutu, tmux içinde `switch-client`); terminal testi genişletildi, şimdi 22'sinin
  hepsi en az bir testi kırıyor.
- Testler: 136'sı geçiyor (5 kez üst üste, ~4,5 sn). `ruff check` ve `ruff format --check`: temiz. shellcheck 0.9.0:
  komutlarda bulgu yok.
- **Gerçek simde ve Ahmet'in terminalinde henüz denenmedi.**

**Bilinen sınırlar**
- Terminal penceresini kapatmak simi kapatmaz (tmux böyle çalışır): PX4 ve Gazebo arka planda sürer, Gazebo
  penceresi açık kalır. Geri dönmek için `sim-baslat`, kapatmak için `sim-kapat`. Ctrl+B ardından d de pencereden
  ayrılır (sim sürer).
- Fare açıkken fareyle seçilen yazı tmux'a kopyalanır, panoya değil: panoya kopyalamak için Shift basılıyken
  seçilir (KOMUT'un ipucu söylüyor).
- `sim-kapat` pencereyi kapatınca programların son satırları (özetleri) da ekrandan gider. Okumak için önce o
  bölmede Ctrl+C, sonra `sim-kapat`.
- Yanlış dünya adında hata SIM bölmesinde görünür (sim-ac'ın kendi mesajı); YÖN ve KONUM PX4'ü beklemeyi sürdürür. O
  bölmede doğru adla `sim-ac <dünya>` yazılır.
- `pane_current_command` her bölmede `bash` gösterir: program, bölmenin kabuğunun altında çalışır (bölme kapanmasın
  diye). `sim-kapat` programın bitişini bu kabuğun çocuğu kalmamasından anlar.
- Bölme adları tmux'un bölme başlığıdır; bir program terminal kaçış koduyla başlığı değiştirirse kenardaki ad da
  değişir (tmux 3.4'te bunu kapatan ayar yok). `sim-kapat` adlara bakmaz.
- Küçük terminalde bölmeler küçük: 80x24'te YÖN ve KONUM 5, KOMUT 6 satır. Kenar fareyle sürüklenerek büyütülür.
- Başka bir tmux içinde çalıştırılınca o tmux'un penceresi sim oturumuna geçer (`switch-client`), iç içe tmux açılmaz.
- tmux testleri soketi `/tmp/sim-tmux-…` klasöründe kurar (yol kısa olmalı: soket yolu en çok 107 bayt, pytest'in
  klasörleri daha uzun); test bitince klasör silinir.

## Adım 32 — Sim tek pencerede Terminator ile (yoksa GNOME Terminal sekmeleri); "Waiting for Gazebo world"ün nedeni (23.11.2026)

**Ne yapıldı**
- `sim-baslat [dünya]` tmux kullanmıyor: yeni bir pencere açar ve hemen döner (çağrıldığı terminal boşalır; o
  terminal kapatılsa da sim sürer).
  - Terminator kuruluysa tek pencere, dört bölme:

        ┌──────────── SIM ────────────┬──── YÖN ────┐
        │ sim-ac [dünya]: PX4, Gazebo │ sim-yon     │
        │                             ├─── KONUM ───┤
        │                             │ sim-konum   │
        ├─────────────────── KOMUT ─────────────────┤
        │ sim-kalk, sim-rota takip_testi ...        │
        └───────────────────────────────────────────┘

    Pencere 1280x720 piksel açılır; üst kısım yüksekliğin 3/4'ü, SIM genişliğin %60'ı, YÖN ile KONUM yarı yarıya;
    imleç KOMUT'ta. Bir bölme başlık çubuğundan sürüklenip başka bir bölmenin üstüne bırakılınca yer değiştirir;
    aradaki çizgi sürüklenince boyutu değişir (Terminator'ın kendi özellikleri). Kopyala Ctrl+Shift+C, yapıştır
    Ctrl+Shift+V, sağ tık menüsü, seçip orta tık: terminalin her zamanki yolları; fareyi yakalayan bir şey yok.
  - Terminator kurulu değilse: "Terminator kurulu değil (bölmeli pencere için: sudo apt install terminator); şimdilik
    sekmeli açılıyor." ve GNOME Terminal'de bir pencere, dört sekme (SIM, YÖN, KONUM, KOMUT; KOMUT açık gelir). Bir
    sekme pencereden dışarı sürüklenince ayrı pencere olur, geri sürüklenince yine sekme.
  - Pencerenin ayarını `sim-baslat` kendi çalışma klasörüne yazar (`/run/user/<uid>/sim-baslat-<kullanıcı>/`):
    `terminator.config` (`terminator -u -g <dosya> -l sim`) ya da `gnome-terminal.config`
    (`gnome-terminal --load-config=<dosya>`). `~/.config/terminator/config`'e dokunulmaz; `-u` ile açık başka bir
    Terminator penceresine karışmaz. GNOME Terminal sekmesinden çağrılsa da sekmeler yeni pencereye gider.
  - Her bölmeyi (sekmeyi) `tez/sim/pencere.sh` çalıştırır. Adları SIM, YÖN, KONUM, KOMUT: Terminator'da başlık
    çubuğunda, GNOME Terminal'de sekmede. Kabuğun istemi (`~/.bashrc`, "kullanıcı@bilgisayar: klasör") başlığı
    ezmesin diye `tez/sim/pencere.bashrc` sekmenin adını istemin sonunda yeniden yazar.
  - YÖN ve KONUM, Gazebo dünyası açılınca başlar: "sim-yon, Gazebo dünyası (duz_alan) açılınca başlar: SIM'de sim-ac
    onu açıyor. Beklemeyi durdurmak için: Ctrl+C". Dünya, PX4'ün kendi denetimiyle bekleniyor (aşağıda neden).
    `sim-baslat orman` gibi bir dünya verilince sim-yon ve sim-konum da `--dunya orman` ile başlar.
  - Program kapanınca (Ctrl+C, hata) bölme kapanmaz: çıktısı kalır, "sim-ac kapandı. Yeniden başlatmak için burada:
    sim-ac" yazar, bir kabuk açılır. SIM'de sim-ac kapandığında YÖN'de sim-yon hâlâ açıksa, sim-ac'ı yeniden
    başlatmadan önce sim-yon'un durdurulmasını, Gazebo açılınca yeniden başlatılmasını söyler.
  - KOMUT açılınca komutları, `sim-kapat`'ı, bölmelerin (sekmelerin) nasıl taşındığını ve kopyala/yapıştırı yazar.
  - Sim açıkken ikinci `sim-baslat`: "Sim zaten açık (Terminator penceresinde); kapatmak için: sim-kapat", 0; bir dünya
    verildiyse onun kullanılmadığını ve nasıl kullanılacağını da söyler. Grafik oturum yoksa (DISPLAY ve
    WAYLAND_DISPLAY boş) ya da ne Terminator ne GNOME Terminal varsa: her komutun ayrı terminalde nasıl
    çalıştırılacağını söyler (önce sim-ac, Gazebo açılınca sim-yon ve sim-konum), 1.
- `sim-kapat`: her bölme, terminalin onun için başlattığı sürecin ve çalışan programının pid'ini, başlangıç zamanını
  ve süreç grubunu çalışma klasörüne yazar. `sim-kapat` her programa, kayıt hâlâ o programı gösteriyorsa (aynı pid,
  aynı başlangıç zamanı), süreç grubuna Ctrl+C (SIGINT) gönderir: make, PX4 ve Gazebo kendi terminalindeki gibi
  kapanır, sim-yon ve sim-konum özetlerini yazar. Programı bitmiş bir bölmede sonradan başlatılmış bir program
  (yeniden açılan sim-ac, KOMUT'ta sim-kayit) varsa ona da; kendisine değil. En çok 10 sn bekler, kapanmayanı söyler,
  sonra bölmelerin kabuklarına SIGHUP gönderir (terminal bir sekmeyi kapatırken yaptığı gibi): pencere kapanır.
  KOMUT'tan çalışınca kendi bölmesini en son kapatır. Eski ya da bozuk kayıtlara aldanmaz, onları siler. Açık sim
  yoksa "Açık bir sim yok (sim-baslat açar).", 0. Başka terminallere ve başka süreçlere dokunmaz.
- `tez/env/VERSIONS.md`: "tmux 3.4" satırı kalktı; yerine Terminator 2.1.3 (terminator 2.1.3-1, önerilir) ve GNOME
  Terminal 3.52.0 (gnome-terminal 3.52.0-1ubuntu2, Ubuntu masaüstüyle gelir; yedek). `terminator` "Geliştirme
  araçları (apt)" komutuna, `terminator --version` sürüm kontrolüne eklendi; `tmux` o komutta Adım 31'den önce de
  vardı, kaldı.
- `TEZ_README.md`: sorun giderme tablosuna "gazebo already running world … Waiting for Gazebo world" satırı.
- Testler (`tez/sim/testler/test_komutlar.py`): tmux testleri (9) kalktı, 17 yeni test; hepsi 144. Terminator ve GNOME
  Terminal yerine `tez/sim/testler/sahte_terminal.py` geçer: pencere açmaz, sim-baslat'ın yazdığı ayarı gerçek
  terminalin okuduğu gibi okur (GNOME Terminal'inkini GLib ile) ve her bölmeyi kendi sözde terminalinde (pty)
  çalıştırır; Ctrl+C, iş denetimi ve başlık gerçekteki gibi çalışır. Gerçek terminaller bu testlerin PATH'inde yok;
  DISPLAY ve D-Bus adresi hiçbir programın ulaşamayacağı yerler; çalışma klasörü ve HOME geçici.

**Benim tespitlerim ve kararlar**
- tmux'lu pencereyi denedim: "Düzgün çalışmıyor, ayrıca terminal ekranları simülasyon paneli gibi istediğimiz ekranı
  istediğimiz yere alabiliyor olmamız gerek, kopyaladığım bir şeyi terminallere yapıştıramıyorum, ayrıca
  terminallerdeki bir şeyi de kopyalayamıyorum." dedim. tmux fareyi kendisi yakalıyordu (seçilen yazı panoya değil
  tmux'a gidiyordu) ve bölmeleri yalnız kendi tuşlarıyla taşıyordu.
- Önce GNOME Terminal sekmeleri önerildi. "Birbirleri yerine sürüklenebilecek ve büyüklükleri simülasyon panelindeki
  gibi ayarlanabilecek mi" diye sordum: sekmelerin yalnız sırası değişir, yan yana boyutlanmazlar. Bu yüzden
  Terminator seçildi: bölmeler başlıktan sürüklenip yer değiştirir, aradaki çizgiyle boyutlanır. Yerleşimi
  önizlemeden ben seçtim. Terminator'ı `sudo apt install terminator` ile kurdum; kurulu olmayan arkadaşlar için GNOME
  Terminal sekmeleri yedek olarak kaldı.
- tmux'lu denemede SIM bölmesinde PX4 "Waiting for Gazebo world"de takıldı, Gazebo açılmadı. Nedeni (Claude buldu):
  PX4'ün `px4-rc.gzsim`'i Gazebo'yu yalnız `gz topic -l` hiçbir `/world/*/clock` göstermiyorsa başlatır. sim-yon
  (`yon_paylas.py`) ilk anında `/world/duz_alan/clock`'a abone olur ve gz-transport 13 yalnız dinlenen topic'i de
  listeler. tmux'ta YÖN, SIM ile aynı anda başladığı için PX4 "gazebo already running world: duz_alan" deyip
  Gazebo'yu başlatmadı ve olmayan dünyayı bekledi. Ayrı terminallerde sim-yon'u Gazebo açıldıktan sonra
  başlattığımız için bu daha önce görülmedi. Şimdi YÖN ve KONUM dünyayı bekliyor.
- Bölme oranları, pencere boyutu (1280x720), Terminator'da 10 000 satırlık geri kaydırma (GNOME Terminal'in
  varsayılanı) ve yardımcı dosyaların adları (`pencere.sh`, `pencere.bashrc`) Claude'un seçimi; istersem değişir.

**Ne görüldü**
- Neden denemesi (sim açılmadı; ayrı bir gz bölümünde, `GZ_PARTITION`, `GZ_IP=127.0.0.1`): yalnız
  `/world/duz_alan/clock`'a abone olan küçük bir Python programı varken `gz topic -l` → `/world/duz_alan/clock`;
  `px4-rc.gzsim`'in 35. satırı aynı komutla `gz_world='duz_alan'` buldu; 69. satırın denetimi
  `No service providers on service [/world/duz_alan/scene/info]`. Abone yokken 35. satır boş. `~/.gz/sim/log`'daki
  son sunucu kaydı 03:46: tmux'lu denemede Gazebo sunucusu hiç açılmamış.
- GNOME Terminal 3.52.0'ın kaynağında (etiket 3.52.0, `src/terminal-options.cc`, `src/terminal.cc`): `-e`/`--command`
  kullanımdan kalkmış, uyarı basıyor; `--` sonrasındaki komut kendi komutu olmayan bütün sekmelere gidiyor (sekme
  başına komut verilemiyor); `--load-config` uyarısız, sekme başına `Title` ve `Command`, pencere başına
  `ActiveTerminal` okuyor. Dosyadan gelen pencere çağıranın penceresine eklenmiyor: ilk sekme yeni pencere açıyor,
  sonrakiler ona giriyor. `gnome-terminal --help-all`: `--load-config=FILE Load a terminal configuration file`.
- Terminator 2.1.3'ün paketi kurulmadan açılıp okundu: `-u` (D-Bus yok: açık başka bir Terminator'a gitmez), `-g`
  (ayar dosyası; bir ayar kaydedilirse de o dosyaya), `-l` (düzen). Düzende `command` kullanıcının kabuğuyla
  (`$SHELL -c`) çalışır; `title` başlık çubuğunda sabit kalır; `uuid` ile `last_active_term` imleci KOMUT'a koyar;
  `VPaned` üst/alt, `HPaned` sol/sağ. Bir bölme kapanırken Terminator kabuğa SIGHUP gönderir (sim-kapat da öyle).
- Sahte terminallerle (Claude'un ayrı klasöründe; gerçek pencere, sim ve kullanıcının süreçleri açılmadı):
  - `sim-baslat orman`: tek çağrı `terminator -u -g <çalışma klasörü>/terminator.config -l sim`; düzen yukarıdaki
    gibi; imleç KOMUT'ta; 1 sn'den kısa sürede döndü. SIM'de sim-ac `orman` ile başladı; YÖN ve KONUM dünyayı
    sordu (`gz service -i --service /world/orman/scene/info`) ve dünya "açılana" dek başlamadı, sonra
    `--dunya orman` ile başladı.
  - SIM'de Ctrl+C: çıktı kaldı, "sim-ac orman kapandı. Yeniden başlatmak için burada: sim-ac orman" ve sim-yon
    uyarısı; yazılan komut çalıştı. Ubuntu'nunki gibi başlık yazan bir `~/.bashrc` ile de sekmenin son başlığı SIM.
  - İkinci `sim-baslat`: "Sim zaten açık (Terminator penceresinde) …", terminal yeniden çağrılmadı.
  - `sim-kapat` (dışarıdan, KOMUT'tan, SIM'in kabuğundan): üç sahte program Ctrl+C aldı, özetini yazdı; KOMUT'ta
    çalışan program da; pencere kapandı. Aynı adlı başka bir `sim-yon` süreci ve eski kayıtlardaki `sleep` süreci
    yaşamayı sürdürdü. Ctrl+C'yi dinlemeyen program için `NOT: … kapatılıyor: YÖN`, sonra pencereyle kapandı.
  - Terminator yokken: yedek mesajı, `gnome-terminal --load-config=…`, `GNOME_TERMINAL_SCREEN` verilmedi, dört
    sekme tek pencerede, KOMUT açık; sim-kapat aynı biçimde kapattı.
- Komutların ve `pencere.sh`'ın satırları bilerek bozuldu (24 değişiklik; ör. `-u`'nun, `setsid`'in,
  `env -u GNOME_TERMINAL_SCREEN`'in, dünya beklemesinin, `trap : INT`'in, başlangıç zamanı denetiminin, kendi
  grubunu atlamanın unutulması); hepsi en az bir testi kırdı.
- Bulunan hata: `sim-kapat`'ın (Adım 31'den beri) ve `sim-baslat`'ın beklemesi bash'in `SECONDS`'ıyla ölçülüyordu.
  `SECONDS` tam saniye saydığı için bekleme bir saniyeye kadar erken bitebiliyordu (10 sn yerine 9 küsur; testteki
  1 sn'lik sürümde bazen hemen). Tam takım 6. çalıştırmada bir kez bu yüzden kırıldı. Bekleme artık 0,2 sn'lik
  adımlarla sayılıyor; o test 30 kez üst üste geçti.
- Testler: 144'ü geçiyor (~18 sn). `ruff check` ve `ruff format --check`: temiz. shellcheck 0.9.0: bulgu yok.
- **Gerçek Terminator ve GNOME Terminal penceresinde ve gerçek simde henüz denenmedi.**

**Bilinen sınırlar**
- sim-yon elle, Gazebo açılmadan önce başlatılırsa aynı takılma olur (`sim-baslat` sırayı kendisi tutar). SIM'de
  sim-ac'ı yeniden başlatırken önce YÖN'de sim-yon durdurulmalı; SIM bunu yazar. Kalıcı çözüm `yon_paylas.py`'nin
  saate dünya açılınca abone olması olabilir; bu adımda betik değişmedi.
- Terminator kendi ayar dosyasıyla açılır: kişinin Terminator profili (yazı tipi, renkler) bu pencerede yok; herkeste
  aynı görünür. Terminator'ın Tercihler'inden bir ayar kaydedilirse o dosyaya yazılır (bir sonraki `sim-baslat`
  dosyayı yeniden yazar); Terminator kaydederken `~/.config/terminator` klasörü yoksa boş olarak açar.
- Wayland'de pencerenin ekrandaki yerini program seçemez; pencere 1280x720 açılır, kenarından büyütülür.
- Pencereyi X ile kapatmak: Terminator "Close multiple terminals?" diye sorar; onaylanırsa programlar Ctrl+C
  almadan kapanır, özetlerini yazmaz. Düzgün kapatmak için `sim-kapat`.
- GNOME Terminal profilinde "komut bitince terminali açık tut / yeniden başlat" seçiliyse `sim-kapat`'tan sonra
  sekmeler kapanmaz (varsayılan: kapanır).
- GNOME Terminal'de bir program kaçış koduyla terminal başlığını değiştirirse sekmenin adı o program çalışırken
  değişir; program bitince geri gelir. Terminator'da başlık çubuğu hep bölmenin adıdır.
- Yanlış dünya adında hata SIM'de görünür (sim-ac'ın mesajı); YÖN ve KONUM o dünyayı beklemeyi sürdürür, Ctrl+C ile
  durur.
- `sim-kapat` KOMUT'tan çalışınca kendi çıktısı da pencereyle gider.
- `XDG_RUNTIME_DIR` yoksa çalışma klasörü `/tmp/sim-baslat-<kullanıcı>`; başkasına aitse ya da kısayolsa
  `sim-baslat` onu kullanmaz, `HATA` der.

## Adım 33 — sim-yon saate yalnız dünya açıkken abone; "Waiting for Gazebo world" sim-yon'dan olmuyor (23.11.2026)

**Ne yapıldı**
- `yon_paylas.py` (sim-yon) Gazebo'nun saatine (`/world/<dunya>/clock`) artık yalnız dünya açıkken abone oluyor:
  saati yayınlayan biri (Gazebo) var mı diye bakıyor (`Node.topic_info`), PX4 bulununca hemen ve sonra her 0,5 sn'de.
  Dünya kapanınca aboneliği bırakıyor, yeniden açılınca yine abone oluyor. Gazebo saati yayınlarken topic zaten
  listede olduğu için aboneliği PX4'ün bulduğunu hiç değiştirmiyor. Sim yeniden başlayınca (pozların zamanı geri
  gidince) eski saati unutuyor. Saat gelene kadar gecikme, Adım 26'daki gibi en yeni pozun zamanıyla ölçülüyor.
- Testlerin sahte düzeneği (`tez/sim/testler/sahte.py`) dünyayı açıp kapatabiliyor ve gz-transport 13 gibi
  `topic_info`, `unsubscribe`, `topic_list` (`gz topic -l`) yanıtlıyor. İki yeni test (`test_yon_paylas.py`):
  betik dünyadan önce açık, dünya açılıyor, kapanıyor, yeniden açılıyor → PX4'ün 35. satırı dünya yokken boş;
  gecikme iki açılışta da saatle doğru. Ayrıca PX4 bulunduğunda dünya açıksa ilk mesaj da saatle ölçülüyor.
- `spec.md` ve `TEZ_README.md`'nin sorun giderme satırı buna göre güncellendi.

**Benim tespitlerim ve kararlar**
- Kesin hata: Adım 32'de tmux'lu denemede gördüğüm takılmanın kökü. Adım 26'nın getirdiği bir gerileme (saat
  aboneliği o adımda eklendi): sim-yon PX4'ten önce ya da onunla birlikte açılınca PX4 Gazebo'yu hiç açmıyordu.
  Kesin hata olduğu için sorulmadan düzeltildi.
- "Dünya açık" işareti olarak saatin yayıncısı (PX4'ün kendi `scene/info` denetimi değil) ve 0,5 sn Claude'un
  seçimi; istersem değişir. Neden yayıncı: betiğin aboneliği yalnız Gazebo'nun kendisi zaten listedeyken var olur.
- `pencere.sh`'taki bekleme (Adım 32) bu adımda değişmedi; kalıp kalmayacağı ayrı karar.

**Ne görüldü** (Claude'un ayrı klasöründe, ayrı gz bölümünde `GZ_PARTITION=claude_f8`, `GZ_IP=127.0.0.1`; gerçek sim
ve PX4 açılmadı)
- Yeniden gösterim (`a2d333b69e`): yalnız `yon_paylas.py` açıkken `gz topic -l` → `/world/duz_alan/clock`,
  `camera_info`, `pose/info`; `px4-rc.gzsim`'in 35. satırının komutu `gz_world='duz_alan'`; 69. satır
  `No service providers on service [/world/duz_alan/scene/info]`. Abone yokken 35. satır boş.
- 35. satırın deseni (`^/world/.*/clock`) yalnız saati yakalıyor; `pose/info` ve `camera_info` aboneliği zararsız.
  Diğer betikler saate abone değil (`gercek_degerler.py`: `camera_info`, `pose/info`, `/model/insan/bolum`;
  `konum_paylas.py`: `pose/info`; `kamera_karesi.py`: `image`; `sim-rota`: `/model/insan/rota`'ya yayın); değişmedi.
- Uçtan uca: gerçek gz-transport, sahte dünya (saat 250/sn, poz 50/sn, `camera_info` 30/sn), sahte PX4 (heartbeat,
  AF_LOS'u kaydeder), `--gecikme 10`. 35. satırın bulduğu, eski / yeni:

  | An | Eski | Yeni |
  |---|---|---|
  | Betik açık, dünya ve PX4 yok | `duz_alan` | boş |
  | Dünya ve PX4 açık | `duz_alan` | `duz_alan` (Gazebo'nun kendisi) |
  | Dünya kapandı (sim-ac Ctrl+C), betik açık | `duz_alan` | boş |
  | Dünya yeniden açık (sim saati 0'dan) | `duz_alan` | `duz_alan` |

  Gecikme: ilk açılışta 302 mesaj, 12–16 ms (eskisiyle aynı); yeniden açılışta 207 mesaj, 12–16 ms, yalnız ilk üçü
  20 ms (sonraki bakışa kadar pozların zamanı).
- Gazebo `kill -9` ile ölünce: 2,2 sn'de biten denetim hâlâ `duz_alan`, 4,3 sn'de biten boş.
- Saat akarken abone ol / bırak 2000 kez: takılma ve çökme yok.
- Testler: 146'sı geçiyor (2 yeni). `ruff check` ve `ruff format --check`: temiz. Özgün `yon_paylas.py` ile yeni
  test kırıldı (dünya yokken 35. satır `duz_alan`); dünya kapanınca aboneliği bırakmamak, eski saati unutmamak
  (gecikme 3000 ms), PX4 bulununca ilk bakışı atlamak: her biri bir testi kırdı.
- **Gerçek simde henüz denenmedi.**

**Bilinen sınırlar**
- Gazebo çökerse (düzgün kapanmazsa) gz-transport onu ~3 sn sonra unutuyor; sim-yon saati o kadar ve 0,5 sn daha
  dinliyor. Bu arada PX4 yeniden başlatılırsa aynı takılma olur (ölçüm: en çok 4,3 sn). Ctrl+C ile kapanışta en çok
  0,5 sn.
- Saati elle dinleyen başka bir program (ör. `gz topic -e -t /world/duz_alan/clock`) aynı takılmayı yapar.
- Yeniden açılan dünyada ilk bakışa kadar (en çok 0,5 sn) gecikme pozların zamanıyla ölçülür (en çok bir poz aralığı,
  20 ms, geride). Gerçekte dron dünyaya PX4 onu ekleyince gelir; o sürede mesaj az ya da hiç yok.
- SIM'deki "Önce YÖN'de sim-yon'u Ctrl+C ile durdurun" uyarısı ve `pencere.sh`'ın bekleme gerekçesini anlatan yorumu
  (Adım 32) artık doğru değil; bekleme kararıyla birlikte ele alınacak.

## Adım 34 — Sim penceresi GNOME Terminal sekmeleriyle; pencere çökünce Gazebo da kapanır; sim-in, sim-dur (23.11.2026)

**Ne yapıldı**
- `sim-baslat` her zaman GNOME Terminal'de tek pencere, dört sekme açar (SIM, YÖN, KONUM, KOMUT; KOMUT açık gelir);
  görünüş her zamanki terminalim. Terminator yolu kalktı. Sekme pencereden dışarı sürüklenince ayrı pencere olur;
  Super + ← / → pencereyi ekranın yarısına oturtur; kopyala Ctrl+Shift+C, yapıştır Ctrl+Shift+V ya da sağ tık.
- YÖN ve KONUM SIM ile hemen başlar (Adım 33'ten beri `sim-yon` PX4'ün Gazebo'yu açmasını engellemiyor).
- `sim-ac` make'i kendi altında çalıştırır; make hangi nedenle biterse bitsin (Ctrl+C, terminal kapandı ya da çöktü,
  hata) PX4'ün başlattığı Gazebo'yu da kapatır. `sim-kapat` arkada kalmış Gazebo'yu da bulup kapatır. Ortak işlevler
  `tez/sim/surecler.sh`'ta.
- Yedek kısa komutlar: `sim-in` (dron bulunduğu yere iner), `sim-dur` (insan yerinde durur, rota kesilir). Toplam 13
  kısa komut. VERSIONS.md'de Terminator yok, GNOME Terminal 3.52.0 var.
- `panel.md`'ye "Panel çökerse iş sürer" bölümü (beş kural, Aşama 4'ün kabul ölçütü).

**Benim tespitlerim ve kararlar**
- Terminator'lı pencereyi denedim: "Paneller istediğim kadar güzel çalışmıyor" ve "Terminatör arayüzü neden normal
  default terminal gibi değil, alışık değilim". Terminator'ı bıraktım; GNOME Terminal sekmeleri.
- Denerken Terminator 2.1.3 çöktü ("terminal numarası ekle" kısayolu; aynı hata dışarıdan yazı sürüklenince de çıkıyor).
  PX4 kapandı ama Gazebo açık kaldı: dron otopilotsuz devrilip yerde döndü. Bu güvenlik hatası düzeltildi.
- Panel çökse bile işin sürmesini ve terminal komutlarının ikinci yol olmasını istedim (`sim-in`, `sim-dur`, panel.md).
- Seçenekleri Claude'dan bağımsız istedim: B (GNOME sekmeleri) varsayılan; yan yana bölme isteyen için VS Code'un
  terminal paneli (`sim-vscode`) sonra eklenecek; Tilix ancak ikisi de olmazsa.

**Ne görüldü**
- 169 test geçiyor (sahte terminal, sahte make ve gz ile: Gazebo make'in altı ayrı bitiş biçiminde de kapandı; başka
  simlerin Gazebo'suna dokunulmadı). ruff, shellcheck temiz; `tez/pin/verify_pin.sh --worktree`: KILIT SAĞLAM.
- Gerçek GNOME Terminal penceresinde ve gerçek simde henüz denenmedi.

**Bilinen sınırlar**
- `sim-ac` kendisi `kill -9` ile öldürülürse Gazebo'yu kapatamaz (pencerede `sim-kapat` kapatır).
- `sim-baslat` açılmadan önce arkada kalmış Gazebo'ya bakmıyor; kalmışsa önce `sim-kapat`.
- `sim-in` inişin bitmesini beklemez; `sim-dur`'dan sonra rota yeniden `sim-rota` ile başlar.

## Adım 35 — `sim-baslat` GNOME Terminal 3.52'de açılmıyordu: sekmeler tek tek açılıyor (23.11.2026)

**Ne yapıldı**
- `sim-baslat` pencereyi `--load-config` dosyasıyla değil, her sekme için ayrı bir `gnome-terminal` çağrısıyla açar:
  önce `--window` ile SIM, sonra `--tab` ile YÖN, KONUM ve en son KOMUT (son açılan sekme açık gelir, imleç KOMUT'ta).
  Her çağrıda `--title` sekmenin adını verir; `--print-environment` terminalin sunucusunu ve açtığı sekmeyi söyler
  (`GNOME_TERMINAL_SERVICE`, `GNOME_TERMINAL_SCREEN`), öbür sekmeler bu ikisiyle SIM'in penceresine girer.
  `pencere.sh`, `pencere.bashrc`, `sim-kapat` ve kayıtlar aynı; `gnome-terminal.config` ve `SIM_PENCERE_SH` kalktı.
- Bir sekme açılmazsa `sim-baslat` durur, terminalin yazdığını (`pencere.log`) ve açık kalanları söyler: "HATA: GNOME
  Terminal penceresinin KONUM sekmesi açılamadı … Açılan sekmeler (SIM, YÖN) ve programları açık kaldı; kapatmak
  için: sim-kapat".
- Sahte terminal (`tez/sim/testler/sahte_terminal.py`) GNOME Terminal 3.52'ye benzetildi: istemci ve sunucu ayrı
  (ilk çağrı sunucuyu başlatır, sunucu son sekmesiyle biter); `--window`, `--tab`, `--title`, `--print-environment`,
  `--load-config`, `GNOME_TERMINAL_SERVICE` / `GNOME_TERMINAL_SCREEN` kuralları ve hata mesajları gerçekteki gibi.
  Gerçek hatayı da veriyor: Adım 34'ün `sim-baslat`'ı onunla, benim gördüğümle bire bir aynı çıktıyı veriyor.
- `spec.md`: `sim-baslat` satırı, test sayısı, "Tek pencere" doğrulaması.

**Benim tespitlerim ve kararlar**
- Gerçek bilgisayarda `sim-baslat` çalıştırdım: "HATA: GNOME Terminal penceresi açılamadı. Yazdıkları
  (…/pencere.log): # Failed to parse arguments: Can only use --wait once". Testler sahte terminal kullandığı için
  bunu yakalamamıştı; sahte terminal gerçeğine benzetilsin istedim. Kesin hata olduğu için düzeltildi.
- Neden (Claude buldu, GNOME Terminal 3.52.0 kaynağı, `src/terminal-options.cc`): `initial_tab_new` (187–203)
  sekmenin `wait` alanını ilklemiyor; yalnız `add_new_window` (`apply_tab_defaults`, 264–268) ilkliyor.
  `--load-config`'in sekmeleri (`terminal_options_merge_config`, 1249) ve bir çağrıda ilk sekmeden sonraki `--tab`'ler
  (584) bellekte ne varsa onunla kalıyor; 1146–1160'taki denetim birden çoğunu görünce duruyor. `Command=` ile ilgisi
  yok: komutsuz iki sekmeli dosya da aynı hatayı veriyor. Upstream'de yalnız master'da düzeltilmiş (3056b8e8,
  2025-05-03, "client: legacy: Initialise --wait to false", issue #8122); hiçbir sürüm etiketinde ve Ubuntu 24.04'ün
  3.52.0'ında yok. Adım 32'deki kaynak okuması bunu kaçırmıştı.
- Önerilen yol "SIM'deki `pencere.sh` öbür sekmeleri açsın" idi; Claude sekmeleri `sim-baslat`'ın kendisinin açmasını
  seçti (`--print-environment`, `src/terminal.cc` 568–569, 610–616): sekmeleri açan tek yer, açılmayan sekmede hemen
  durup söyleyebiliyor, sim-ac gecikmeden başlıyor, `pencere.sh` değişmiyor. GNOME Terminal sekmeyi açamadığında da 0
  ile bitiyor (`handle_create_instance_error`); `sim-baslat` bu yüzden çıkış koduna değil sekmenin adlandırılmasına
  bakıyor. `GNOME_TERMINAL_SCREEN` yalnız `GNOME_TERMINAL_SERVICE` ile birlikte kullanılıyor (`factory_proxy_new`):
  ikisi de veriliyor.

**Ne görüldü** (Claude'un ayrı klasöründe; ekranıma, oturumuma ve süreçlerime dokunulmadı)
- Gerçek `gnome-terminal` başsız (GDK Broadway ekranı, D-Bus yok): 4, 2 (komutsuz) ve 1 komutlu sekmeli
  `--load-config` 5'te 5 "Can only use --wait once"; tek sekmeli dosya ve yeni çağrılar ayrıştırmayı geçti.
- Uçtan uca, gerçek GNOME Terminal sunucusuyla (kendi D-Bus oturumu, Broadway ekranı, sahte sim-ac/sim-yon/sim-konum):
  `sim-baslat orman` 0,44 sn'de döndü, `pencere.log` boş; 4 sekme **1 pencerede** (Broadway'in gönderdiği yüzeyler
  sayıldı: 866x687 piksel; tek sekmeli pencere 866x646, aradaki sekme çubuğu); programlar `orman` ile başladı; ikinci
  `sim-baslat` "Sim zaten açık"; `sim-kapat` üçüne Ctrl+C gönderdi, pencere kapandı. Karşı örnek: yalnız
  `GNOME_TERMINAL_SCREEN` verilen `--tab` yeni pencere açtı, iki değişkenle aynı pencereye girdi.
- 178 test geçiyor (9 yeni). `sim-baslat` 11 biçimde bozuldu (ör. `GNOME_TERMINAL_SERVICE`'i ya da
  `env -u GNOME_TERMINAL_SCREEN`'i unutmak, sekmeyi adlandırılmadan açılmış saymak, sırayı değiştirmek): her biri en
  az bir testi kırdı. ruff, shellcheck temiz.
- **Ekrandaki gerçek GNOME Terminal penceresinde ve gerçek simde henüz denenmedi.**

**Bilinen sınırlar**
- Bir sekme açılmazsa açılmış olanlar ve programları (SIM'de sim-ac: PX4, Gazebo) açık kalır; `sim-baslat` bunu
  söyler, `sim-kapat` kapatır; kendiliğinden kapatmıyor.
- Sahte terminal gerçeğinin yalnız `sim-baslat`'ın kullandığı kısmını taklit eder; öbür seçeneklerde (`--wait` …)
  "taklit edilmiyor" deyip durur. İlklenmemiş tek bir `--wait`'te gerçek istemcinin ne yapacağı belirsiz (sekmenin
  kapanmasını bekleyebilir); sahte terminal orada da durur.

## Adım 36 — Tek pencere bırakıldı: `sim-baslat` ve `sim-kapat` kalktı, sim ayrı terminallerde (23.11.2026)

**Ne yapıldı**
- `tez/sim/komutlar/sim-baslat`, `tez/sim/komutlar/sim-kapat`, `tez/sim/pencere.sh`, `tez/sim/pencere.bashrc` ve
  sahte GNOME Terminal (`tez/sim/testler/sahte_terminal.py`) kalktı; yalnız bunları sınayan testler de. Kalan 11 kısa
  komut aynı: `sim-ac`, `sim-yon`, `sim-konum`, `sim-kalk`, `sim-in`, `sim-rota`, `sim-dur`, `sim-kare`, `sim-kayit`,
  `sim-test`, `sim-kur`.
- Sim ayrı terminallerde açılır: birinde `sim-ac`, gerekirse ayrı ayrı `sim-yon` ve `sim-konum` (ikisi PX4'ü kendisi
  bekler), bir başkasında öbür kısa komutlar. Rahat, tek görüntü Aşama 4'teki panelin işi.
- `sim-ac`'ın Gazebo koruması aynı: make hangi nedenle biterse bitsin (Ctrl+C, terminal kapandı ya da çöktü, hata)
  PX4'ün başlattığı Gazebo kapanır. `tez/sim/surecler.sh`'ı artık yalnız `sim-ac` okuyor; yalnız `sim-kapat` için olan
  kısım (arkada kalan Gazebo'yu `tez/sim/worlds` klasöründeki herhangi bir dünyayla bulmak) kalktı, `sim-ac` açtığı tek
  dünyanın dosyasıyla bakıyor (önceden de öyleydi). Gazebo'ya dünyası kendi klasöründen verildiğinde de bulunması
  önceden yalnız bir `sim-kapat` testinde sınanıyordu; şimdi bir `sim-ac` testinde.
- `kur.sh` değişmedi: `git pull`'dan sonra `~/.local/bin`'de kırık kalan `sim-baslat` ve `sim-kapat` kısayollarını
  zaten siliyor ("kısa komut silindi: sim-baslat (gösterdiği dosya artık yok)"). Testi bu iki adla yazıldı.
- `tez/env/VERSIONS.md`: GNOME Terminal satırı ve "Sürüm kontrolü"ndeki `dpkg-query … gnome-terminal` satırı kalktı;
  `tez/` içinde başka hiçbir dosya `gnome-terminal` çağırmıyor. Dosya Adım 31'den önceki hâline döndü.
- `spec.md` ve `TEZ_README.md`: kısa komutlar bugünkü gibi; tek pencere bir cümleyle Adım 31–36'ya gönderiyor.
  TEZ_README'de arkada kalan Gazebo için `sim-kapat`'ın yerine `pkill -INT -f "gz sim"`.

**Benim tespitlerim ve kararlar**
- GNOME Terminal sekmelerini denedim: "Bir sekmeyi pencereden dışarı sürükle… yapamadım. Sim sekmesine detach dedim.
  PC'deki tüm terminaller çöktü, kapandı… Bu iş sürekli başımıza böyle şeyler çıkaracaksa yapmamak daha mantıklı olur
  mu?" "Detach Terminal" `gnome-terminal-server`'ı çökertti; bilgisayardaki bütün terminaller (Claude'unki dahil)
  kapandı.
- Claude önerdi: tek pencereyi bırak. Üç yolun üçü de sorun çıkardı: tmux (fare ve kopyalama, Gazebo takılması),
  Terminator (alışık değilim, çöktü, arkada kalan Gazebo dronu devirdi), GNOME Terminal sekmeleri (sunucusu çöktü).
  Bu çöküşte Gazebo koruması (Adım 34) çalıştı, arkada süreç kalmadı.
- "ne öneriyorsan, ne mantıklıysa onu yapalım": tek pencere bırakıldı.

**Ne görüldü** (Claude'un ayrı klasöründe; ekranıma, oturumuma ve süreçlerime dokunulmadı; pencere açılmadı)
- 147 test geçiyor (178'den 32'si kalktı: 26 pencere testi ve iki komutun 6 parametreli örneği; 1 yeni). ruff,
  shellcheck temiz; `tez/pin/verify_pin.sh`: KILIT SAĞLAM.
- `surecler.sh` iki biçimde bozuldu: dünyayı Gazebo'nun klasöründen okumayınca yeni test, dünyanın dosyası yerine
  klasörüne bakınca "başkasının Gazebo'sunu bırakır" testi kırıldı.
- `kur.sh` geçici `HOME` ile: Adım 35'in ucuyla 13 kısayol kuruldu; dosyalar yeni uca geçince `sim-baslat` ve
  `sim-kapat` kısayolları kırık kaldı; yeni `kur.sh` ikisini sildi, 11 kısayol kaldı, kırık kısayol 0.
- Kısa komutların `--help`'lerinde ve hata mesajlarında `sim-baslat` ya da `sim-kapat` geçmiyor.
- Gerçek simde ayrı terminallerle henüz denenmedi.

**Bilinen sınırlar**
- `sim-ac` `kill -9` ile öldürülürse Gazebo'yu kapatamaz (Adım 34). Onu bulup kapatan `sim-kapat` artık yok; o zaman
  `pkill -INT -f "gz sim"`: bilgisayardaki bütün Gazebo'ları kapatır, yalnız bu simin Gazebo'sunu değil.
- Sim en az üç terminal ister (`sim-ac`, `sim-yon`, `sim-konum`; komutlar için bir dördüncüsü); terminallerin
  yerleşimi kişinin kendi işi.
- `sim-baslat`'ın çalışma klasörü (`/run/user/<uid>/sim-baslat-<kullanıcı>`) bilgisayarda kalmışsa bir şey yapmaz;
  oturum kapanınca silinir.

## Adım 37 — Hüseyin'e anlatım için hazırlık: kılavuz temiz klonda denendi, prova (23.11.2026)

**Ne yapıldı**
- Ekip belgeleri (depo dışında, `Follow/`): kılavuz bugünkü dala göre yenilendi (22 sayfa: hızlı başlangıç, kısa
  komutlar, iki terminal, QGC'li ve QGC'siz Follow Target, sorun giderme); Hüseyin'e özet (10 sayfa); sistem
  mimarisi akış şemaları (6 sayfa).
- `spec.md`: "Bilinen sınırlar"da Adım 28'de düzelmiş iki madde (aynı anda alınan kareler, konumun saniyede 3,85
  gitmesi) "düzeltildi" oldu.
- Airframe 22001: "Follow Target 11.4 ile yeniden ölçülecek" yorumu düzeltildi (Adım 26'da ölçüldü); parametre aynı.
- `kur.sh`: `~/.local/bin` PATH'te değilse "oturumu kapatıp açın"ın yanında "beklemeden: source ~/.profile" der.

**Benim tespitlerim ve kararlar**
- Bu akşam Hüseyin'e online anlatacağım, Cuma arkadaşlarım deneyecek: önce anlatım ve belgeler, gerçekçilik ve panel
  Cuma'dan sonra (kapsam küçülmedi, yalnız sıra).

**Ne görüldü**
- Kılavuz, temiz bir klonda (ayrı ev klasörü, ayrı `GZ_PARTITION`, penceresiz) komut komut izlendi: alt modüller
  ~2,5 dk, `make px4_sitl` ~1 dk, `kur.sh` derlemeden önce hata verip 1 ile çıkıyor, sim-kalk 9,26 m, iki rota,
  sim-kare, sim-kayit (saniyede 50 satır, 37 sütun), sim-konum ve sim-yon aynı anda PX4'ü buldu, 147 test,
  sim-ac Ctrl+C ile kapanınca Gazebo 0,3 sn'de kapandı. QGC yerine MAVProxy kullanıldı.
- Prova benim bilgisayarımda, gerçek pencereler ve QGC ile: sim-ac, QGC bağlandı, sim-kalk (9,0 m), sim-rota, sim-kare,
  sim-kayit, sim-konum ve QGC'de **Follow Target** (QGC'deki adı bu), sim-in, kapanış. Kayıt: dron Hold'dayken
  insanın görünen kısmı 0 (26–32 m uzakta, kadraj dışında); Follow Target'ta 97 sn: tamamı görüntüde %94, hiç %3,
  ortanca uzaklık 10,6 m.

**Bilinen sınırlar**
- Kılavuzdaki Gazebo penceresi ve terminal görüntüleri hâlâ eski zeminli (görünür pencere ister).
- Kılavuz QGC'yi `~/Applications/` yolundan açıyor (VERSIONS.md ile aynı); kendi bilgisayarımda `~/Desktop/`'ta.

## Adım 38 — Yeni rota ya da bölüm: insan başlangıç noktasına koşarak gidiyor (23.11.2026)

**Ne yapıldı**
- `InsanHareket`: yeni bir rota ya da bölüm başlatılınca insan önce onun başladığı noktaya 3,5 m/s koşar, son 3 m'yi
  1,6 m/s yürür ve orada durur; rota ancak ondan sonra kendi satırlarıyla başlar (geçiş). Önce insan rotanın ilk
  satırının hızıyla gidiyordu (`takip_testi`'de 1,6 m/s).
- Başlangıç noktası, rota baştan yürünseydi insanın o an duracağı yer: bir önceki `git` satırının noktası (ilk bölümde
  kendi ilk `git` noktası). `model_testi`'nin `gecisler` ve `sinirlar` bölümlerinde insan önce önceki bölümün bittiği
  yere gider, sonra bölümün ilk hareketini yapar.
- İnsan noktaya 0,5 m'den yakınsa geçiş olmaz. Işınlama yok.
- Geçiş rotaya sayılmaz: yüzde geçiş boyunca bölümün başında kalır; rotanın toplam süresi artık insanın nerede
  durduğuna bağlı değil. `/model/insan/bolum` geçişte `takip_testi slalom başına gidiyor` der.
- `gercek_degerler.py`: geçiş satırlarında `route` dolu, `section` ve `progress` boş.
- Belgeler: iki rota dosyasının başlığı, `sim-rota --help`, `spec.md` (K10).

**Benim tespitlerim ve kararlar**
- (K10) Rota bitip yeniden başlatılınca insan 70 m'yi yürüyerek ~45 sn'de geliyordu; beklemek istemiyorum. Başlangıç
  noktasına koşarak (3,5 m/s) gitsin; geçiş kayıtta ve bölüm yüzdelerinde sayılmasın; ışınlama olmasın (dron takip
  ederken insanın birden yok olması takip kodunu yanlış sınar).
- Claude'un önerip onayladığım ayrıntılar: son 3 m yürüyerek (koşarak duran insan noktayı 2,1 m geçebiliyor), 0,5 m
  eşiği, başlangıç noktasının "önceki `git`in noktası" olması, `başına gidiyor` sözü, kayıtta bölümün boş kalması.

**Ne görüldü** (yalıtılmış penceresiz sim, PX4'süz)
- (13, 0)'dan `takip_testi slalom`: önce 37,3 m 1,6 m/s ile 24,2 sn (kayıtta 1210 satır `slalom` sayıldı); sonra
  36,8 m 13,1 sn, ortanca 3,5 m/s, geçiş bölüme sayılmadı, varınca `slalom %48`.
- `donus`'ta durdurup `takip_testi`: 68,9 m 21,7 sn (yürüyerek ~43 sn), ortanca 3,5 m/s; varınca `yerinde %0`.
- İnsan her geçişte noktanın 0,07–0,29 m yakınında durdu. Başlangıçtayken geçiş olmadı. Geçiş sürerken aynı komut
  yeniden verilince insan durmadan yeni noktaya koştu. Ayak kayması ya da havada yürüme görülmedi.
- 149 test, ruff temiz, eklenti uyarısız derleniyor.

**Bilinen sınırlar**
- `cmd_yon` (klavye) geçişi keser; tuş basılıyken rota verilirse rota başlamaz (bugünkü davranış).
- Kalıplar, bölümün içine kaydırma ve hız çarpanı ayrı iş (K11–K13; Cuma'dan sonra, panelle).

## Adım 39 — Zeminin ayrıntılı alanının kenarındaki çizgi giderildi (23.11.2026)

**Ne yapıldı**
- `zemin_uret.py`: 120 m'lik ayrıntılı alanla dışındaki 48 m'lik tekrarlanan resim arasına 8 m genişliğinde bir
  geçiş şeridi eklendi (20 parça: her kenarda 5; köşeler kuzey ve güney parçalarında). Şeridin iç kenarı ayrıntılı
  zeminin devamı, dış kenarı dış resmin aynısı; arada ikisi yumuşakça karışır, karışma çizgisi birkaç metre oynar.
- Ayrıntılı alanın 25 parçası ve dış resim bayt bayt aynı (yol ve iç alan değişmedi). Değişen eski dosyalar yalnız
  `model.sdf` ve `meshes/zemin_dis.obj`. Yeni test `test_zemin_uret.py` (4 test). `KAYNAK.md` güncellendi.

**Benim tespitlerim ve kararlar**
- (K9) Provada dron kamerasında, rotanın doğu ucunda zeminin içinde düz bir çizgi gördüm; olmasın.
- Nedeni: ayrıntılı alanın dışı ayrı bir resim; deseni ve tonu tutmuyor (ortalamada %8, doğu kenarında %15 açık).
  Önceki simde de aynıydı.
- Claude kenar parçalarını yeniden üretmek yerine dışa bir şerit eklemeyi önerdi: iç alan değişmiyor, depo daha az
  büyüyor (16 kenar parçası 21,4 MB; şerit 6,8 MB). Kabul ettim; genişlik 8 m, adlar `zemin_gecis_<yön>_<k>`.
  Dalın depoya getirdiği büyüme bununla 50 MB'ı aşıyor; bilerek onayladım.
- Yüksekten bakınca kalan kare bölge ve dıştaki 48 m'lik tekrar şimdilik kalıyor. Sonra için adaylar: dış resmi iç
  alanın tarifiyle üretmek (B, ~1 MB) ya da dışarıyı tek, büyük, tekrarsız, düşük ayrıntılı bir resim yapmak (C,
  5–8 MB); gerçekçilik aşamasında sınıra doğal ayraç (tarla sınırı, ağaç sırası).

**Ne görüldü**
- Önce/sonra kareleri `Follow/3_m06_Simulasyon/Deneme/zemin_kenari/02_…`–`10_…`: dron kamerasında (beş yön) ve 25 m,
  40 m eğik bakışta çizgi yok; 200 m tepeden keskin kenar yok, ayrıntılı alan biraz koyu bir bölge olarak seçiliyor.
- Değişmemiş üretici 54 dosyanın hepsini bayt bayt aynı üretti; yenisi ikinci çalıştırmada da aynı.
- Sim hızı (kamera izlenirken, RX 6600M): önce 1,000, sonra 1,000; kamera saniyede 30 kare.
- 153 test, ruff temiz.

**Bilinen sınırlar**
- Dış resim 48 m'de bir tekrarlanan tek resim; şeridin ötesinde zemin daha düz, yukarıdan bakınca ayrıntılı alan
  çizgisiz da olsa seçilir.

## Adım 40 — `sim-ac`, `sim-kalk`, `sim-in` kalktı: PX4'ün kendi komutları (24.11.2026)

**Ne yapıldı**
- `tez/sim/komutlar/sim-ac`, `sim-kalk`, `sim-in` ve yalnız `sim-ac`'ın kullandığı `tez/sim/surecler.sh` silindi;
  testleri (31 test) çıktı. Kalan 8 kısa komut: `sim-rota`, `sim-dur`, `sim-kayit`, `sim-kare`, `sim-konum`,
  `sim-yon`, `sim-test`, `sim-kur`.
- Sim artık yalnız PX4'ün kendi yoluyla açılır, kaldırılır ve indirilir: deponun kökünde
  `make px4_sitl gz_x500_kamera_35_duz_alan`; o terminalin `pxh>` satırında `commander takeoff` ve `commander land`;
  kapatmak Ctrl+C.
- `sim-rota` ve `sim-dur` sim kapalıyken artık "sim-ac çalıştırın" değil, açmak için gereken iki satırı yazıyor
  (`cd <depo>`, `make px4_sitl gz_x500_kamera_35_duz_alan`).
- `kur.sh` bir sonraki çalıştırmada üç komutun `~/.local/bin`'de kalan kırık kısayollarını siliyor (testi var).
- spec.md (Gereksinimler 1, kısa komut tablosu, kabul ölçütleri) ve TEZ_README (sorun giderme, sık kullanılan
  komutlar) güncellendi.

**Benim tespitlerim ve kararlar**
- 23.11 Hüseyin toplantısından sonra: "px4_sitl üzerinden commander takeoff, commander land gibi kısa komutlarla
  istediğimi yapabiliyorken neden ayrı bir terminalde sim-in, sim-kalk diyeyim"; "Yusuf Kurt'un make komutu varken
  neden sim-ac". Doğru: `sim-kalk` içeride tam olarak `commander takeoff`, `sim-in` `commander land`, `sim-ac`
  `make px4_sitl gz_x500_kamera_35_<dünya>` çalıştırıyordu. Kurt'un `make px4_sitl gz_x500`'ü ile bizimki aynı komut;
  sondaki ad yalnız dronu ve dünyayı seçer, derlenen kod bulunulan dalınkidir.
- Kısa komut yalnız standart yolu gerçekten uzun olan işe yazılır (ör. `sim-rota`'nın standart hâli
  `gz topic -t /model/insan/rota -m gz.msgs.StringMsg -p 'data: "takip_testi"'`).
- `sim-ac`'ın tek fazlası (terminal kapanınca PX4'ün başlattığı Gazebo'yu da kapatmak, Adım 34) bırakıldı. Claude
  seçenekleri tarttı: (a) bırakmak, (b) korumayı airframe'in açılış betiğine taşımak, (c) `sim-ac`'ı tutmak.
  (b) PX4'ün açılışına alışılmamış bir süreç ekler, (c) Ahmet'in kararına aykırı. (a) seçildi: PX4'ün standart
  davranışı (Ctrl+C Gazebo'yu da kapatır; terminal kapanırsa `pkill -INT -f "gz sim"`); koruma, simi açıp kapatacak
  arayüzde yeniden kurulacak.

**Ne görüldü**
- 122 test geçer; `ruff check`, `ruff format --check`, `shellcheck`: temiz. Depoda eski adlar yalnız bu dosyanın
  geçmiş adımlarında.

## Adım 41 — Airframe: Kurt'un modu için simin iki değeri (24.11.2026)

**Ne yapıldı**
- `22001_gz_x500_kamera_35`: `param set-default -s AF_TRK_ANG 35` (kameranın eğimi; m15'in varsayılanı 30) ve
  `param set-default -s AF_TGT_HGT 0.86` (`sim-yon`'un nişan aldığı nokta, 1,72 m'lik insanın ortası; m15'in
  varsayılanı 1,0). `-s`: derlenen PX4'te `auto_follow` yoksa (bu dal tek başına) hatasız geçer (`param.cpp:153`);
  Kurt'un kodu aynı derlemeye girince kendiliğinden uygulanır. Öbür `AF_*` ayarları Kurt'unki kalır.
- `test_tek_kaynak.py`: yeni test, iki değerin kamera modelindeki eğimle ve `sim_ortak.PERSON_HEIGHT / 2` ile aynı
  olduğunu denetler. 123 test.
- `FLW_TGT_DST` 11,4 kaldı (Adım 18 ve 26'nın ölçümleri geçerli kalsın); `AF_TGT_HGT` 0,86 ile m15 11,6 m'de durur.

**Kararlar**
- Bu iki sayı ayar tercihi değil, simin geometrisi: insan boyu değişebilir olunca (yapılacak) `AF_TGT_HGT` de ona
  göre yazılmalı.
- Kurt'un modunu simde denemek için yerel deneme dalı `deney/m06-m15-birlesik` (push yok), ayrı çalışma klasörü
  `~/Desktop/Projects/Autopilot-m15-deneme` (git worktree; kendi derlemesi var, bu dala dokunmaz).

## Adım 42 — Kurt'un modu (AUTO FOLLOW) simde uçtan uca, yerel deneme dalında (24.11.2026)

**Ne yapıldı**
- Yerel deneme dalı `deney/m06-m15-birlesik` (push yok) = bu dal + `origin/ozellik/m15-takip-kodu` (çakışmasız);
  ayrı çalışma klasörü `~/Desktop/Projects/Autopilot-m15-deneme` (git worktree; alt modüller asıl klasörün
  kopyalarından, PX4 kendi derlemesi). `kur.sh` orada da çalıştı.
- Yalıtılmış, penceresiz iki koşu (`takip_testi`, yön kaynağı sim-yon; PX4 instance 1, ayrı Gazebo bölümü). Betikler
  ve kayıtlar repo dışında: `~/Desktop/Follow/3_m06_Simulasyon/Deneme/m15_birlesik/`.

**Ne görüldü**
- Açılışta `mode 'AUTO FOLLOW' registered: nav_state 23`; Adım 41'in iki değeri okundu (`AF_TRK_ANG` 35,
  `AF_TGT_HGT` 0,86).

| | Kurt'un varsayılanları | `AF_VEL_MAX` 5, `AF_K_FF` 1 |
|---|---|---|
| Hold'a düşüş | 85,8 s (insan koşunca geride kaldı) | rota boyunca yok |
| İnsanın en az yarısı / tamamı görüntüde | %17,1 / %16,3 | %98,7 / %95,0 |
| Dron–insan yatay uzaklık, ortanca (en az–en çok) | 49,3 m (12,0–62,6) | 12,2 m (6,8–20,3) |
| İnsanın burna göre yönü, mutlak ortalama | 82,6° | 3,5° |
| Yarısından azının göründüğü en uzun süre | 135,0 s | 0,2 s |

- Entegrasyon çalışıyor. Varsayılan 2 m/s hız sınırı koşan insanı (3,5–6 m/s) izlemeye yetmiyor: Kurt'un ayar
  seçimi; 22.11'deki proje dışı denemeyle aynı.

**Kararlar ve sınırlar**
- Kalıcı birleşme Hüseyin'in kararı: Kurt'un dalı kilitli 5 PX4 dosyasını değiştiriyor ve 2 yeni yol ekliyor;
  seçenekler (izin listesi / `EXTERNAL_MODULES_LOCATION` / ayrı kart dosyası) tasarım belgesinde.
- Ahmet'in QGC ile deneme adımları: `~/Desktop/Follow/3_m06_Simulasyon/Bloklar_Arastirmasi/bolum6_kurt.md`.

## Adım 43 — `.pt` → `.onnx` için `onnx` 1.17.0 sabitlendi (24.11.2026)

**Ne yapıldı**
- Ahmet'in onayıyla `.venv-tez`'e `onnx==1.17.0` kuruldu; `VERSIONS.md` (bölüm 2) ve `analiz-requirements.txt`'ye
  yazıldı (kural 4). Aynı onayla PlotJuggler 3.17.2 (VERSIONS.md'de zaten sabit) `~/Applications`'a kuruldu, sha256
  tuttu.

**Neden 1.17.0**
- Ultralytics 8.4.174 `onnx>=1.12.0,<2.0.0` istiyor. 1.18.0 ve sonrası `protobuf` 7.36.2'yi de kuruyor; venv'deki bu
  sürüm Gazebo Python bağlarının kullandığı sistem protobuf'unu (python3-protobuf 3.21.12, Python'da `4.21.12`
  görünür) gölgelerdi. 1.17.0 başka hiçbir paketi değiştirmeden kuruluyor (`pip install --dry-run --report`).

**Ne görüldü**
- `YOLO("person_detection_model_v0.2.pt").export(format="onnx", imgsz=640, simplify=False, opset=17)` 1,3 sn;
  `onnx.checker` temiz; çıkış (5, 8400). Aynı sim karesinde OpenCV DNN + `.onnx` ile Ultralytics + `.pt` aynı kutuyu
  buluyor (köşe farkı < 0,6 px, güven 0,709 / 0,706).
- `simplify=False` verilmeli: yoksa Ultralytics `onnxslim` ister (kurulu değil). Ultralytics'in `.onnx`'i kendisi
  çalıştırması `onnxruntime` ister; tasarımda `.onnx`'i OpenCV çalıştırıyor, kurulmadı. Kendiliğinden paket kurmasın
  diye `YOLO_AUTOINSTALL=False`, `YOLO_OFFLINE=1`.

**Açık**
- `docs/02-ortak-yazilim-surumleri.md` ve `agent-os/product/tech-stack.md` (çatı repo) PR aşamasında güncellenecek;
  torch ve Ultralytics'in nerede sabitleneceği Hüseyin'e soruldu (tasarım belgesi H8).

## Adım 44 — İnsanın boyu sim açılırken seçilir: `INSAN_BOYU` (24.11.2026)

**Ne yapıldı**
- Kullanıcı: `INSAN_BOYU=1.85 make px4_sitl gz_x500_kamera_35_duz_alan`. 1,50–2,00 m, nokta ya da virgülle
  (`1.85`, `1,85`), milimetreye yuvarlanır. Yazılmazsa 1,72 m (herkeste aynı). Sayı değilse ya da aralık dışındaysa
  simin terminaline Türkçe hata satırı yazılır (`185` gibi santimetreye "metre yazın" uyarısı) ve sim 1,72 m'lik
  insanla yine açılır. Açık simde boy değişmez: Ctrl+C, sonra komut yeni boyla.
- `InsanHareket` eklentisi (`Configure`'da, simin ilk adımından önce): actor'ün dört dosyasının (görünüş
  `walk.dae` + `stand_tez`, `walk_tez`, `run_tez`) `<unit meter>` satırı ölçekle (boy / 1,716) çarpılmış kopyalarını
  `~/.cache/auto_follow/insan_boyu/<mm>_<iz>/` altına yazar (`<iz>`: kaynak dosyaların yolunun FNV-1a'sı; iki klon ya
  da worktree aynı klasörü paylaşmaz; önce başka adla yazılıp tek adımda yeniden adlandırılır, aynı anda açılan iki
  sim yarım dosya okumaz) ve actor'ü kendi SDF öğesinden (kopyası, dosya adları değiştirilmiş) `sdf::Actor::Load` ile
  yeniden kurar. Denemedeki `const_cast` yok. Ölçek üye değişken; kalça hızları ve kalça yüksekliği onunla çarpılır.
  Kopyalar yazılamazsa dosyalardaki insan (1,716 m) açılır ve hata satırı bunu söyler.
- Eklenti boyu `/model/insan/boy`'da (`gz.msgs.Double`) gerçek zamanla saniyede bir duyurur, sim duraklatılmışken de
  (gz-transport son mesajı saklamaz).
- `sim_ortak.py`: `MESH_HEIGHT` 1,716, `PERSON_HEIGHT` 1,72 (varsayılan), `person_of(boy)` (kalça, omuz aynı oranla),
  `HeightListener` (boyu topic'ten alır; gelene dek bekletir; 3 sn gelmezse 1,72 ve uyarı; sonra yeni boy gelirse
  ona geçer); `seen_by_camera` insanın ölçüsünü alır. `gercek_degerler.py` (`sim_kayit`), `yon_paylas.py`
  (`sim_yon_paylas`), `konum_paylas.py` (`sim_konum_paylas`) boyu buradan alır ve açılışta yazar; kayıtta yeni sütun
  `person_height` (38 sütun).
- `AF_TGT_HGT` 0,86 kaldı: varsayılan boyun yarısı (`test_tek_kaynak.py`); gerçek uçuşta da boy bilinmez.
- Belgeler: TEZ_README (komut + iki sorun giderme satırı), `models/insan/KAYNAK.md` ("Boy"), `duz_alan.sdf`'te actor'ün
  yanına not.
- Testler: 54 yeni, toplam 177. `test_insan_boyu.py` `InsanBoyu.hpp`'yi g++ ile (`-Wall -Wextra -Werror`) derleyip
  `INSAN_BOYU` değerlerini (aralık uçları, virgül, santimetre, sayı olmayanlar, `nan`, `inf`), dört dosyanın ölçekli
  kopyasını (yalnız `<unit>` satırı değişir) ve kopya klasörlerini dener; `HeightListener`; üç betik 1,85 m'yle ve
  topic yokken; eklentinin sayıları = `sim_ortak`'ınkiler.

**Ne görüldü** (yalıtılmış, penceresiz Gazebo; ölçüm dünyası = `duz_alan` zemin resmi olmadan; yan kamera 15 m,
1600 × 1000, hfov 0,5; her biri iki koşu)

| | Duyurulan boy | Yan kamerada (duruş, 10 karenin ortancası) | Basan ayak yürürken (1,6 m/s); ilk satır ölçülen, ötekiler bugünküne göre fark | Koşarken (3,5 m/s); aynı |
|---|---|---|---|---|
| Bugünkü eklenti | — | 1,714 m | +0,227 m/s | +0,331 m/s |
| `INSAN_BOYU=1.50` | 1,50 | 1,496 | −0,012 (fark) | +0,101 (fark) |
| Değişkensiz | 1,72 | 1,719 | +0,005 | +0,002 |
| `INSAN_BOYU=1.85` | 1,85 | 1,843 | +0,044 | +0,014 |
| `INSAN_BOYU=2.00` | 2,00 | 2,006 / 1,992 | −0,005 | +0,020 |
| Karşı deneme: 1,85, kalça hızları ölçeksiz | 1,85 | 1,843 / 1,858 | −0,098 | −0,272 |

- Boy: ölçülen / duyurulan 0,996–1,003 (duruş hareketi baş tepesini ±5 mm oynatıyor; bugünkü insan da 1,714). Gazebo'nun
  kendi COLLADA okuyucusunda ağın boyu: dosya 1,71603, kopyalar 1,85004 ve 1,50003 m. Tabanlar her boyda zeminde.
- Ayak kayması: basan ayağın orta noktasının hızı (a4'ün yöntemi; topuktan parmağa yuvarlanma yüzünden bugünkü
  insanda da +0,23 / +0,33). Kalça hızlarını ölçeklemenin etkisi 1,85'te yürürken +0,14, koşarken +0,29 m/s (karşı
  denemeyle fark; hesap +0,125 ve +0,273): ölçüm kaymayı yakalıyor, düzeltme tutuyor. 1,50'de koşuda +0,10 iki koşuda
  da aynı; kalça hızı hatası olsaydı 1,85 ve 2,00'de de görülürdü (orada +0,01/+0,02); büyük olasılıkla küçük ayakta
  ölçüm bandının (zeminin 4 cm üstü) ayağın daha büyük kısmını kapsaması. Gözle bakılacak.
- Gazebo penceresinin açılışta aldığı dünya durumunda (`/world/duz_alan/state`) insanın dört dosyası da ölçekli
  kopyalar; depodaki dosya adları hiç geçmiyor. Pencereyle gözle: Ahmet'le bakılacak.
- Geçersiz değer (`abc`, `185`): PX4'ün Gazebo'yu açtığı ayrıntı düzeyinde (`--verbose=1`) kırmızı hata satırı
  çıkıyor, duyurulan boy 1,72.
- Uçtan uca (PX4 instance 3 Gazebo'yu kendisi açtı, `INSAN_BOYU=1.85`): Gazebo sunucusunun ortamında
  `INSAN_BOYU=1.85` (make → `cmake -E env ... bin/px4` → rcS → `gz sim` yolu), topic 1,85; `commander takeoff`;
  `sim_yon_paylas` ve `sim_kayit` "İnsanın boyu 1.85 m (Gazebo'daki insan eklentisinin söylediği)."; kayıtta 3192 satırın
  hepsinde `person_height` 1.850, `person_z` 0.000. Eski eklentiyle: iki betik 3 sn sonra uyarıp 1,72'ye düştü.
- Sim hızı (RTF): dron kamerası açıkken eski ve yeni eklentiyle 1,000; uçtan uca iki koşuda 1,000.
- 177 test, `ruff check`, `ruff format --check`, `shellcheck`: temiz; `verify_pin.sh --worktree`: KILIT SAĞLAM.

**Kararlar ve sınırlar**
- Varsayılan 1,72 m'de de kopyalar üretilir (ölçek 1,0023): duyurulan boy her zaman gerçek boy olsun, `INSAN_BOYU=1.72`
  ile değişkensiz aynı insan olsun diye. Bugünkü insan 4 mm uzadı.
- Actor dünya dosyası okunduktan sonra kurulduğu için "yüklenmeden önce değiştirmek" yok; temiz yol, actor'ü kendi
  SDF öğesinden yeni dosya adlarıyla yeniden kurmak (Gazebo'nun dünya dosyasından kurduğu gibi). Tasarımın 2.
  seçeneğine (insanı açılışta yaratan dünya eklentisi) gerek kalmadı.
- Kalça: `z += (ölçek − 1) × 1,0` (dünya dosyasındaki z, ölçeklenmemiş kalçayla zemin yüksekliğinin toplamı;
  çarpmak yalnız zemin 0'dayken doğru olurdu).
- Boy kayda `person_height` sütunuyla girer; tasarımdaki deneme tarifi (`deneme.yaml`) 4. adımda gelecek.
- Sim yeniden başlatılınca betikler yeni boya en çok 1 sn içinde geçer (o arada önceki boy).
- Başarı satırı (`gzmsg`) PX4'ün terminalinde görünmez (`GZ_VERBOSE=1`); boyu `sim_yon_paylas`/`sim_kayit` açılışta yazar.
- Kopyalar `~/.cache/...`'te birikir (boy başına ~9 MB); silmek güvenli, her açılışta yeniden yazılır.
- Gazebo penceresinin yeni boyu gösterdiğine gözle bakılmadı (pencere açılmadı); Ahmet'le bakılacak.

## Adım 45 — Deneme kaydı ve karşılaştırma: `sim_kayit`, `ozet`, `karsilastir` (24–27.11.2026)

**Ne yapıldı**
- Tasarım belgesi Bölüm 7 / karar K5 uygulandı; k1 prototipi (`ozet.py`, `karsilastir.py`) projeye taşındı.
  Her deneme repo dışında tek klasör: `~/auto_follow_kayitlar/denemeler/<YYYY-MM-DD>_<HH-MM-SS>_<ad>/`
  (`deneme_klasoru.py`): `deneme.yaml` (kart), `px4.ulg` (+ `px4_2.ulg`), `gercek_degerler.csv`, `kamera.mkv` +
  `kamera_kareler.csv`, `olaylar.txt` (sim saatinde, kaynağıyla), `gazebo_kaydi.yaml` + `gazebo/state.tlog`,
  `terminal/`; `ozet` yazar: `ozet.json`, `ozet.txt`, `<ad>.csv`. Vision'ın `algilama.csv` / `af_los.csv` /
  `tarif.yaml`'ı varsa okunur (sözleşme spec.md Varsayımlar'da).
- `sim_kayit [ad]` (`kayit.py`): açık PX4'ü bulur, kaydediciyi yeniden başlatır (`logger stop`, `start`, `on`),
  gerçek değerleri ve kamerayı kaydeder, Gazebo'nun söylediklerini sim saatiyle `olaylar.txt`'ye yazar; Ctrl+C'de
  ULog'u klasöre koyar, olayları ekler, oturumun Gazebo kaydına başvurur, kartı bitirir, özeti yazar. 20 GB'ı geçince
  uyarır, silmez. `ozet [deneme]`, `karsilastir [deneme] [deneme]` (rapor HTML/PDF, grafikler, PlotJuggler düzeni,
  yan yana video) kısa komutları (`kur.sh` bağlar).
- `duz_alan.sdf`: LogRecord (oturum başına bir Gazebo kaydı) ve bu yüzden PX4 `server.config`'inin 13 sistemi dünyada;
  GstCameraSystem QGC'nin görüntüsünü `127.255.255.255:5600`'e yollar. Airframe 22001: `SDLOG_MODE 0`.
- Kamera videosu varsayılan olarak GstCameraSystem'in QGC için ürettiği H.264 yayınıdır, yeniden kodlanmadan
  (`--video yayin`); eski yol (`--video 720p`, Gazebo'nun her karesi libx264) seçenek olarak kaldı.
- Commit'ler `deney/m06-kayit` dalında, 45a–45n (rapor.md'de liste).

**Benim tespitlerim ve kararlar**
- Video: Gazebo'nun her karesini (2304×1296 RGB, ~9 MB, saniyede 30) Python'a alıp yeniden kodlamak simi
  yavaşlatıyordu (27.11, kayıt açık 0,943 / 0,916, kapalı 1,000). Seçenekler iç içe ölçüldü (kaydedicinin işlemci
  payı, bir çekirdeğin yüzdesi; temiz pencerelerin RTF'si): yayın %8, 1,003; 720p libx264 %142, 0,938;
  `nice -n 19` %135, 0,927; VAAPI (RX 6600M) %76, 0,884; 640×360 %90. Boş çekirdekte RTF hepsinde ~1,0 kalabiliyor,
  makine meşgulken ayrışıyor. Seçilen yayın: ek kodlama yok, ham kare kopyası yok, QGC'nin gördüğü görüntünün
  aynısı (tam boy, daha keskin). Bedeli: disk ~30 MB/dk (720p ~10–13) ve kare zamanı geldiği andaki sim saati
  (Gazebo damgasından ortanca 60 ms, %90'ı 48–68 ms geç; GstCameraSystem duvar saatiyle damgalıyor).
- 127.0.0.1'e giden UDP'yi yalnız son bağlanan soket alır: kayıt 5600'e bağlansaydı QGC görüntüyü kaybederdi. Loopback
  yayın adresine giden paketi kapıdaki her soket alır (testi var). QGC 5.1.4 `udp://0.0.0.0:5600`'e bağlanır
  (ikilisindeki adres; yalnız 127.0.0.1'e bağlansaydı yayını almazdı); görüntünün QGC'de geldiği simde gözle
  doğrulanacak (Açık).
- Follow Target'ın tahmincisi yalnız mod çalışırken yayında; kaydedici isteğe bağlı konuyu yalnız açılışta varsa alır
  (`logged_topics.cpp:70-72, 463`). Kayıt konuyu görünce kaydediciyi bir kez daha başlatır (`px4_2.ulg`), `ozet`
  birleştirir.
- Gazebo Harmonic'in `gz sim`'i (Ruby) adını değiştirip komut satırını tek satır yapar: Gazebo kaydı `/proc`'ta bu
  biçimle aranır.
- Gazebo kaydı dron uçarken ~19 MB/sim-dk (a3'ün 3,2–3,5'i dronsuz sahneydi): her fizik adımında (250 Hz) 9 varlık
  değişiyor. `<record_period>` gz-sim 8.15'te etkisiz kaldı (denendi, geri alındı). RTF'ye etkisi görülmedi: eski
  dünya (LogRecord'suz) 4 pencerede 1,000, kayıtlı dünyada videosuz 0,997–1,000 (aynı gün, ayrı oturumlar); Gazebo
  sunucusu %303–310 → %351–407 çekirdek.

**Ne görüldü**
- İki Follow Target denemesi (`ft_yavas` FLW_TGT_MAX_VEL 2, `ft_hizli` 5) kaydedildi ve karşılaştırıldı; rapor,
  PlotJuggler düzeni, yan yana video `~/Desktop/Follow/3_m06_Simulasyon/Deneme/kayit/`.
- k1'in iki koşusunda özet sayıları k1'inkiyle aynı (190 + 360 sayı, tablolar hücre hücre).
- 210 test geçer; `ruff check`, `ruff format --check`, `shellcheck`, `verify_pin.sh --worktree`: temiz.

**Açık**
- `docs/02-ortak-yazilim-surumleri.md` ve `agent-os/product/tech-stack.md` (çatı repo): ffmpeg 6.1.1, PyYAML 6.0.1,
  PyGObject 3.48.2 PR aşamasında (kural 4).
- PlotJuggler düzeninin pencerede açıldığı Ahmet'le görülecek (`-n -l`).
- QGC'nin yayın adresinden görüntüyü aldığı Ahmet'in simde gözle doğrulanacak.

## Adım 46 — Kusursuz kutu: insanın kameradaki gerçek kutusu her karede, `sim_kutu_paylas` (24.11 / 27.11.2026)

**Ne yapıldı**
- 46a: `tez/sim/kutu_paylas.py`: her kamera karesinde (`camera_info`) bir `gz.msgs.Float_V`, konu
  `/model/insan/kutu`; damga karenin kendi damgası; `data = [u_min, v_min, u_max, v_max, görünen]` [px,
  kırpılmamış] ya da insan kameranın arkasındaysa `[]`. Kutu `seen_by_camera`'dan (`sim_yon_paylas`'la aynı hesap). İnsanın
  boyu eklentiden; boy gelmeden yayın yok. Görüntüyü dinlemez. 9 test (`test_kutu_paylas.py`; `sahte.py`'ye
  yayınlananı tutan sahte `advertise`).
- 46b: kısa komut `sim_kutu_paylas` (`tez/sim/komutlar/`), TEZ_README'de üç satır (kısa komutlar, insan boyu, sorun giderme); `test_komutlar.py` ve
  `test_tek_kaynak.py` yeni komutu tanır.
- 46c: `places_of_frame` (`sim_ortak.py`): kare, damgasından geç olmayan en yeni poz mesajının konumlarıyla eşlenir;
  `sim_yon_paylas` ve `sim_kutu_paylas` artık aynı kuralı kullanır. 189 test.

**Neden ayrı betik**
- m12'nin "kusursuz kutu" algılayıcısı kutuyu Vision zincirinin içinde okur; zincir yönü PX4'e kendisi gönderirken
  `sim_yon_paylas` kapalıdır, kutu yine gerekir. Biçim m12 spec'inin "Varsayımlar"ındaki öneri (A1); adı ve biçimi m06
  belirler.
- Kare zamanı `camera_info`'dan: Gazebo onu her karede görüntüyle aynı damgayla yollar (ölçüldü). Görüntüyü dinlemek
  simi yavaşlatırdı (1. ölçümde görüntü dinlenirken RTF 0,909).

**Ne görüldü (yalıtılmış, penceresiz sim; dron 9 m'de, `model_testi`)**
- 1. ölçüm (24.11, 46c'den önce): 1818 karenin 1818'ine kutu; `sim_yon_paylas`'ın kutusundan fark 15 karede en çok 2,45 px.
  Neden: Gazebo poz mesajlarını ve kareleri ayrı iş parçacıklarından yolluyor; karenin 4 ms sonrasının poz mesajı
  bazen kareden önce geliyordu; `sim_yon_paylas` gelen en yeniyi, `sim_kutu_paylas` kareden geç olmayan en yeniyi alıyordu. 46c
  ikisini aynı kurala bağladı.
- 2. ölçüm (27.11, 46c ile; dört koşu, 5569 kare): 5569 karenin 5569'una kutu, karesiz kutu 0. `sim_yon_paylas`'ın aynı
  karedeki kutusundan fark en çok 1,2e-4 px; tek istisna insan neredeyse kameranın düzlemindeyken (değer 308474 px)
  1,5e-2 px. İkisi de `Float_V`'nin float32 yuvarlaması (göreli ≤ 6e-8): gerçek fark 0. Sonraki poz mesajı 8 karede
  yine kareden önce geldi; artık ikisi de aynı konumu aldı. Boş/dolu uyuşmazlığı 0.
- Zaman: kutu `camera_info`'dan ortanca 1,1–1,2 ms sonra (en çok 3,8 ms), görüntüden ortanca 16 ms önce gelir (en
  geç durumda 3,4 ms önce; görüntüden sonra gelen 0, m12'nin 50 ms'lik beklemesini aşan 0). Sim saniyesinde 30,3
  kutu; kare arası 32–36 ms.
- Sim hızı (iç içe A/B, aynı oturum, 30'ar sn): kapalı / açık / kapalı / açık = 1,000 / 1,000 / 1,000 / 1,000; 1 dk
  yük ortalaması 0,12 / 0,31 / 0,41 / 0,38. `sim_kutu_paylas` simi yavaşlatmıyor.
- Boş kutu: insan dronun ~6 m arkasına koşunca `data` boş geldi (607 karenin 423'ü; `sim_yon_paylas` da aynı 423 karede
  "arkada"). Kenardan çıkarken kutu görüntüyü
  aşar, görünen pay doğru azalır (resimler `~/Desktop/Follow/3_m06_Simulasyon/Deneme/sim_kutu/01…05_*.jpg`).

**Kararlar ve sınırlar**
- Kutu ayakta duran insanın ölçülerinden (boy, omuz 0,5 m, kalça 1,0 m) hesaplanan kutudur; bir algılama modelinin
  ya da etiketçinin çizeceği kutu biraz farklıdır (m08/m10'da karşılaştırılabilir).
- Konu ve biçim kesin değil: m05 ICD / m12 kesinleşince değişebilir ("Varsayımlar").
- Bu commit'ler `deney/m06-m15-birlesik`'e de alınacak (m12 GG2'den önce).

## Adım 47 — Kısa komutların adları alt çizgili: `sim_rota`, `sim_yon_paylas` … (27.11.2026)

**Ne yapıldı**
- 8 kısa komut `git mv` ile yeni adına taşındı; `--help` metinleri, hata ve ipucu satırları (ör. "sim açık değil,
  önce make …" sonrası "yeniden sim_rota"), `kur.sh`'ın açıklaması, airframe'in `AF_TGT_HGT` notu, testler ve
  belgeler (TEZ_README, spec.md) yeni adlarla. Eski adlara takma ad yok.

  | Eski | Yeni |
  |---|---|
  | `sim-rota` | `sim_rota` |
  | `sim-dur` | `sim_dur` |
  | `sim-yon` | `sim_yon_paylas` |
  | `sim-konum` | `sim_konum_paylas` |
  | `sim-kare` | `sim_kare` |
  | `sim-kayit` | `sim_kayit` |
  | `sim-test` | `sim_test` |
  | `sim-kur` | `sim_kur` |

- Yeni test `tez/sim/testler/test_eski_adlar.py` (7 test, toplam 130): her kısa komutun adı `[a-z0-9]` ve `_`
  (Türkçe harf yok); eski adlar (yukarıdaki 8 ve deney dallarında değişecek `sim-kutu`, `vision-zinciri`,
  `vision-ayar`) `tez/`, TEZ_README, spec.md ve tasks.md'nin Adım 43'ten sonraki adımlarında geçmiyor; `kur.sh`
  eski adların bu depoyu gösteren kısayollarını siliyor, başka bir klonu gösterene dokunmuyor. Eski adları yazan tek
  dosya bu test. `test_komutlar.py`'nin `kur.sh` için kurduğu sahte depo düz bir işlev de oldu (yeni test kullanıyor).

**Neden (kararlar.md K11)**
- Ahmet'in yazdığı öbür her şey (make hedefi `gz_x500_kamera_35_duz_alan`, rota ve bölüm adları `takip_testi donus`,
  parametreler) zaten alt çizgili; düz çizgi bunların da değişmesini isterdi. Bir değeri PX4'e paylaşan komutlar
  betiklerinin adını taşıyor (`yon_paylas.py` → `sim_yon_paylas`).
- Tarihçe olduğu gibi kaldı: bu dosyanın Adım 1–43'ü ve `planning/requirements.md` eski adlarla. `sim-ac`,
  `sim-baslat`, `sim-in`, `sim-kalk`, `sim-kapat` (Adım 36 ve 40'ta kalktı) yeni ad almadı; spec.md'de geçmiş olarak
  anılıyorlar.

**`kur.sh` ne yapıyor**
- Yeni bir kod gerekmedi: Adım 26/40'taki temizlik (`~/.local/bin`'de bir `tez/sim/komutlar` dosyasını gösteren
  kırık kısayol silinir) eski adların kısayollarını da siliyor, çünkü gösterdikleri dosya artık yok. Eski adla başka
  bir klonu (dosyası hâlâ duran) gösteren kısayol, kullanıcının kendi dosyaları ve başka kırık kısayollar kalıyor.
- Sahte HOME ile aynı çalışma klasöründe gerçek geçiş denendi (`cmake` sahte; yalnız `~/.local/bin`'e bakıldı):
  `ozellik/m06-sim-v2` (`ee12a312f3`) üzerinde eski `kur.sh` 7 eski kısayolu kurdu (`sim-kare` başka bir klonu
  gösterdiği için `ATLANDI`); `deney/m06-adlar`'a geçip yeni `kur.sh`: 7 satır `kısa komut silindi: sim-… (gösterdiği
  dosya artık yok)`, 8 yeni kısayol; başka klonu gösteren `sim-kare`, kullanıcının dosyası ve kırık aracı aynı kaldı.
  İkinci çalıştırma hiçbir şey değiştirmedi. Asıl klasörün `.git/info/exclude`'u değişmedi (sha256 aynı).

**Ne görüldü (yalıtılmış, penceresiz sim; PX4 instance 8)**
- `sim_rota takip_testi duz` → eklentinin durumu `takip_testi duz %7`; `sim_dur` → `rota yok`; `sim_dur x` → Türkçe
  hata, 1.
- `sim_kare` 2304×1296 kare kaydetti; `sim_yon_paylas` 15 sn'de 433 mesaj (saniyede 30), PX4'te `debug_array`
  `AF_LOS` geldi; `sim_konum_paylas` konumu paylaştı (~2–3 m hatalı, Adım 19'daki gibi).
- 130 test geçer; `ruff check`, `ruff format --check`, `shellcheck`, `verify_pin.sh --worktree`: temiz.

**Deney dallarından alınacak commit'ler nasıl uyar**
- Bir commit'in değiştirdiği komut dosyası (ör. `deney/m06-kayit`'te `sim-kayit`) git'in yeniden adlandırma bulmasıyla
  yeni adlı dosyaya uygulanır; yeni eklenen komut (`sim-kutu`) cherry-pick'ten sonra `git mv` ile `sim_kutu_paylas`
  olur. Metinlerdeki eski adlar (betik mesajları, testler, TEZ_README, tasks.md'nin 44–46. adımları) aynı
  commit'lerde yeni adlarla yazılır; `test_eski_adlar.py` kalanı dosya ve satır numarasıyla gösterir.
- Ayrıntılı liste (dal dal, dosya ve satır): `~/Desktop/Follow/3_m06_Simulasyon/Deneme/komut_adlari/rapor.md`.

## Adım 48 — Deney dallarının birleşimi: insan boyu, kusursuz kutu, deneme kaydı (28.11.2026)

**Ne alındı** (yerel dal `deney/m06-birlesim`, `ozellik/m06-sim-v2` `98abe54166`'nın üstünde; `git cherry-pick -x`,
commit mesajları olduğu gibi)
- `deney/m06-insan-boyu` (Adım 44a–44d, 4 commit), `deney/m06-sim-kutu` (46a–46c, 3 commit), `deney/m06-kayit`
  (45a–45n, 16 commit; 45k ile 45l arka arkaya). `deney/m06-m15-birlesik` (Kurt'un dalı) alınmadı.

**Çakışmalar** (5; hepsi Adım 47'nin yeni adlarıyla dalın eklediği satırın aynı yerde buluşması)
- 46b `TEZ_README.md` kısa komutlar satırı: asıl dalın satırı + dalın eklediği kutu komutu.
- 46b `test_komutlar.py` `PYTHON_SCRIPTS`: asıl dalın sözlüğü + `kutu_paylas.py`.
- 45f `tez/sim/komutlar/sim_kayit` (git yeniden adlandırmayı buldu): dalın içeriği (`kayit.py`, `analiz_python.sh`),
  dosyanın adı zaten yeni olduğu için içindeki ad da yeni (`NAME=sim_kayit`).
- 45f `test_komutlar.py`: `PYTHON_SCRIPTS`'ten `sim_kayit` çıktı (artık `kayit.py`), yeni `ANALYSIS_SCRIPTS`'te
  `sim_kayit`; dalın eklediği testler + asıl dalın `sim_test` başlığı.
- 45g `TEZ_README.md` kısa komutlar satırı: `sim_kayit [ad]`, `ozet`, `karsilastir` asıl dalın satırına eklendi.
- Kilitli PX4 dosyası değişmedi (`verify_pin.sh --worktree`; değişen dosyalar yalnız `tez/`, `agent-os/`, TEZ_README).

**Ad düzeltmeleri** (eski adlara takma ad yok)
- 48a: TEZ_README'de Adım 44'ün iki satırı. 48b: kutu komutu `git mv` ile `sim_kutu_paylas`; `kutu_paylas.py`,
  `sim_ortak.py`, `yon_paylas.py`, testler, TEZ_README. 48c: deneme kaydının metinleri (kullanım, Türkçe hata ve
  olay notları, karşılaştırma raporunun alt notu, yorumlar, dünya, airframe, `VERSIONS.md`).
- 48d (veri adı): `kayit.py` deneme kartına (`deneme.yaml`) blokları `sim_yon_paylas`, `sim_konum_paylas` diye
  yazar. Adım 47'den önce kaydedilmiş deneme klasörlerinin kartında eski adlar kalır: `deneme_klasoru.read_card`
  onları yeni adla okur (`OLD_BLOCK_NAMES`; dosya değişmez), böylece `ozet` tek ad yazar, `karsilastir` eski ve yeni
  denemenin yön kaynağını "farklı ayar" saymaz (iki test). `test_eski_adlar.py` yalnız o tek satırı atlar ve
  dosyanın başka satırında eski ad olmadığını, sözlükte yalnız Adım 47'nin adları olduğunu denetler.
- 48e: dalların `tasks_md_notu.md` metinleri Adım 44, 45, 46 olarak (47'den önce) yeni adlarla. 48f: dalların
  `spec_md_notu.md` metinleri spec.md'ye; deneme kaydı gereksinim 11 oldu (9 ve 10'un numarası değişmesin diye).
- Ara commit'lerde (46b–48d arası) bekçi test eski adları gösterir; dalın ucunda her şey temiz.

**Ne görüldü**
- 286 test geçer (asıl dal 130; insan boyu +54, kutu +12, kayıt +87, Adım 48 +3); `ruff check`, `ruff format
  --check`, `shellcheck` (kur.sh, 11 komut, `analiz_python.sh`, calistir.sh), `verify_pin.sh --worktree`: temiz.
- `kur.sh` geçici `HOME`'la: eski adlı 4 kırık kısayol silindi, 11 kısa komut kuruldu (`karsilastir ozet sim_dur
  sim_kare sim_kayit sim_konum_paylas sim_kur sim_kutu_paylas sim_rota sim_test sim_yon_paylas`), başka klonu
  gösteren kısayol kaldı; ikinci çalıştırma bir şey değiştirmedi; asıl klasörün `.git/info/exclude`'u aynı.
- Yalıtılmış, penceresiz sim (PX4 instance 11, `INSAN_BOYU=1.85`, kısa komutlar geçici `HOME`'daki kısayollardan):
  `/model/insan/boy` 1.85; kalkış 9 m; `sim_kutu_paylas` 10 sim-sn'de 303–304 mesaj (30,3/sim-sn, hepsi dolu, damga
  arası 32–36 ms); `sim_kayit bi_deneme` Follow Target'la `takip_testi`'nin 107,5 sn'sini kaydetti: `px4.ulg` +
  `px4_2.ulg`, `gercek_degerler.csv` 6122 satır 38 sütun (`person_height` hepsi 1.850), `kamera.mkv` 3662 kare
  (2304×1296 H.264, kopya kare 0), kartta `sim_yon_paylas` / `sim_konum_paylas`, `insan_boyu_m` 1.85; `ozet` okudu
  (en az yarısı görüntüde %74,6, takip modunda %95,3). Sim hızı 0,986–1,000 (yük 8–8,5). Kartı eski adlarla
  değiştirilmiş kopyası: `ozet` "Yön kaynağı: sim_yon_paylas", `karsilastir` farklı ayar listesi boş.

**Açık**
- Ekranda bakılacaklar (Ahmet): Gazebo penceresinde 1,85 m'lik insan, QGC'de video (deneme kaydı yayını
  `127.255.255.255:5600`'e yolluyor), PlotJuggler'da karşılaştırma düzeni.
- Asıl dala alınınca asıl klasörde bir kez `sim_kur` (eski adlı kısayolları siler, yenileri ve eklentiyi kurar).

## Adım 49 — Açık bloklar, m06'nın payı: ground truth yönü ve blok kataloğu (28.11.2026)

**Neden** (kararlar.md K12; tasarım `~/Desktop/Follow/m06_Acik_Bloklar_Tasarimi.pdf` §1.1 c, §3, §5.3, §6, §7.1)
- Ahmet 28.11'de açık bloklar tasarımını onayladı: takip zincirinin her parçası görünen, değiştirilebilir bir kutu.
  `sim_yon_paylas`'ın beş işi beş kutuya dağılıyor; "yönü gerçek geometriden hesapla" işi için zincirin (m12) bir
  "ground truth yönü" seçeneği olacak ve yönü `sim_kutu_paylas`'tan okuyacak. Kartların sabit metinleri katalog
  dosyalarında; Vision'ın 6 slotu Vision'da (m12), PX4 ve sim tarafının kutuları burada.

**Ne yapıldı** (gereksinim 12; yerel dal `deney/m06-acik-bloklar`, `ed24e0d670`'nın üstünde)
- 49a: spec (gereksinim 12, Kabul ölçütleri, Varsayımlar: kataloğun şeması ve üç eki, H23, H26) ve bu bölüm.
- 49b: `sim_kutu_paylas` her karede `[u_min, v_min, u_max, v_max, görünen, los_x, los_y, los_z]` ya da `[]`. `los`
  `seen_by_camera`'nın, kutuyla aynı karenin aynı konumlarından (`box_of` yalnız üç sayı ekler). İlk 5 değer aynı;
  m06'da tam 5 değer bekleyen tek okuyucu testlerdi (4 test güncellendi). Terminal satırı yönü de yazar
  (`yön 11.5° solda, 32.5° aşağıda`, `sim_yon_paylas`'ın biçimi). 2 yeni test: aynı senaryo üç betikten geçer, her
  karede kutunun yönü `sim_yon_paylas`'ın AF_LOS'uyla (float32, < 1e-5°) ve `gercek_degerler.csv`'nin `los_x/y/z`'siyle
  (5 basamak) aynı; insan kadraj dışında ama öndeyken de yön var (görünen 0). Vision zinciri "en az 5 değer" okuyor
  (vb'nin dalında `bloklar.py`, `golge.py`, `metrikler.py`).
- 49c: `tez/sim/bloklar/` 7 kart (`takip_modu`, `dron`, `dunya_insan`, `rota`, `ground_truth`, `kayit`,
  `konum_kaynagi`) + `test_bloklar.py` (20 test) + TEZ_README'de bir satır. Kurt'un AUTO FOLLOW'unun kartı bizim
  dosyamızda; onun dosyalarına dokunulmadı.

**Kararlar**
- Şema m12'ninki (vb'nin dalı, spec "Varsayımlar"; okuyucu `vision/zincir/katalog.py`), üç ekle: `row`
  (`pipeline` / `sim` / `konum`, tasarım §4.2'nin üç sırası; `order` 7–13 tek başına satırı söylemiyordu), seçenekte
  `params` (PX4 parametresi → Türkçe satır), `swap`'ta `build` ve `sim_restart` (tasarım §3'ün "Değişince" sütunu).
  Neden `params`: tasarım §5.3 PX4 parametrelerinin açıklaması ve sınırları kopyalanmasın diyor; m12'nin `settings`'i
  ise sayıları zorunlu tutuyor, ayrıca `parameters.json`'da `FLW_TGT_DST`'nin üst sınırı yok. Ad listesi + Türkçe
  satır; sayılar `parameters.json`'dan, değer PX4'ten.
- Ayar yalnız bugün gerçekten değişen ikisi: `insan_boyu` (`INSAN_BOYU`, 1,50–2,00, varsayılan 1,72; test
  `InsanBoyu.hpp` ile karşılaştırır) ve `hata` (`sim_konum_paylas --hata`, varsayılan 3,0). Betik `--hata`'ya üst sınır
  koymuyor: kartın 10 m'si bir öneri ve kartta öyle yazıyor. Konum hatasının dolaşma süresi, güncelleme aralığı
  betiğin sabitleri: önce dışarı açılmalı (tasarım §7.1, sonraki iş).
- Kurt'un modülü bu dalda yok: `AF_*` testi `TEZ_AUTO_FOLLOW_YAML` ile gösterilen `module.yaml`'ı okur, yoksa atlanır
  ve nedenini yazar. Birleşik ağaçla (`~/Desktop/Projects/Autopilot-m15-deneme`): kartta 15 `AF_*`, onun dosyasında
  16 (`AF_ENABLE` açılışta modülü başlatır, takip ayarı değil).

**Ne görüldü** (yalıtılmış, penceresiz sim: `GZ_PARTITION=claude_sy`, PX4 instance 13; dron 9 m'de, `takip_testi`
Follow Target'la; `sim_yon_paylas` PX4 yerine AF_LOS'u kaydeden küçük bir alıcıya gönderdi; 28.11 02:40–02:43)
- `sim_kutu_paylas`'ın 1963 mesajının 1963'ü 8 değerli. Aynı karede (kare damgasından geç olmayan en yeni poz =
  AF_LOS'un `time_usec`'i) `sim_yon_paylas`'ın "hedef var" AF_LOS'uyla 1394 karenin 1394'ünde fark tam 0 (iki float32
  aynı sayı); öbür 569 karede AF_LOS "hedef yok" ve son geçerli yön (karşılaştırılmaz). `gercek_degerler.csv`'nin
  aynı konum satırıyla ortanca 2,1e-4°, en çok 4,6e-4°: CSV yönü 5 basamakla yazıyor (bileşen başına ≤ 5e-6); asıl
  hesap aynı. Yön uzunluğunun 1'den farkı en çok 4e-8.
- Saniyede 30,3 mesaj (iki açık evrede 917 ve 913 mesaj / 30 sim-sn); damga arası 32–36 ms; boş mesaj 0 (insan
  hep önde).
- Sim hızı (iç içe A/B, 30'ar sim-sn; sim saatinin 0,25 sn'lik örnekleriyle): kutu kapalı / açık / kapalı / açık
  = 0,969 / 1,000 / 0,999 / 0,979; 1 dk yük ortalaması 3,2 → 4,5 / 4,5 → 5,2 / 5,2 → 6,3 / 5,8 → 5,4. Düşüşler
  kapalı evrede de var: `sim_kutu_paylas` simi yavaşlatmıyor (Adım 46'nın 1,000'leri gibi); yük başka işlerden.
- Testler: 308 (Adım 48: 286; 49b +2, 49c +20; Kurt'un modülü yokken 1'i atlanır); `ruff check`, `ruff format
  --check`, `shellcheck`, `verify_pin.sh --worktree`: temiz. Betikler ve ham sonuçlar:
  `~/Desktop/Follow/3_m06_Simulasyon/Deneme/acik_bloklar_m06/`.

**Açık**
- PX4 köprüsü (tasarım §5.6) ve onun canlı verdiği Takip modu / Dron metrikleri: deneme kapısından sonra.
- Kataloğun şeması (H23) ve Kurt'un kart metni (H26): Hüseyin'e ve Kurt'a.
- Arayüz (m20) iki kataloğu tek okuyucuyla okumak isterse `row`, `params` ve `swap` değerleri m12'nin şemasına da
  yazılmalı.

## Adım 50 — Dört alan adı Türkçe (Ahmet, 28.11.2026)

**Ne yapıldı** (yerel dal `deney/m06-alan-adlari`, `bb5e1304af`'nin üstünde)
- Ahmet'in kararı (28.11 ~03:08; `~/Desktop/Follow/3_m06_Simulasyon/Bloklar_Arastirmasi/terimler_2811.md` "Kod ve
  veri adları"): katalog dosyalarında ve durum mesajında dört alan adı Türkçe: `slots` → `yuvalar`, `metrics` →
  `metrikler`, `ground_truth` → `gercek`, `settings` → `ayarlar`. Öbür alanlar (`slot`, `option`, `name`, `what`,
  `swap`, `row`, `params`, metrik adları ...) İngilizce kalır.
- 50a: `tez/sim/bloklar/` 7 kart: kartın ve seçeneğin `ayarlar`'ı, kartın `metrikler`'i, metriğin `gercek`'i.
  `yuvalar` yalnız Vision zincirinin durum mesajında (kataloğumuzda yok). Slot kimliği `ground_truth` ve çıkışın
  `kind: ground_truth`'u değer olduğu için aynı kaldı. `test_bloklar.py`'nin denetleyicisi yeni adları ister, eskisini
  (`settings`) bilinmeyen anahtar diye reddeder (1 yeni test).
- 50b: spec.md "Varsayımlar"daki şema maddesi ve bu not. Vision tarafını ps ajanı yapıyor (dal `deney/m12-presetler`);
  şema iki yanda aynı adlarla.

**Ne görüldü**
- 309 test (Kurt'un modülü yokken 1'i atlanır); `ruff check`, `ruff format --check`, `test_eski_adlar.py`,
  `verify_pin.sh --worktree`: temiz.

## Adım 51 — SİM satırının kutuları canlı: durum mesajı (28.11.2026)

**Neden** (kararlar.md K12; tasarım `~/Desktop/Follow/m06_Acik_Bloklar_Tasarimi.pdf` §3, §4.2, §6, §7.1)
- Açık bloklar tasarımında SİM satırının kutuları (Dünya ve insan, Rota, Ground truth, Kayıt) ve konum hattındaki
  Konum kaynağı da açık kutu: ayarları, canlı durumu ve metrikleri arayüzde görünmeli. Bugün `sim_konum_paylas`,
  `sim_kutu_paylas` ve `sim_kayit` yalnız terminale yazıyor; konum hatasının modeli (~3 m, 60 sn'de dolaşan, saniyede
  bir yeni konum, hız gürültüsü) betiğin içinde gizli.

**Plan** (gereksinim 13; yerel dal `deney/m06-sim-kutulari`, `5f429727a5`'in üstünde; her harf bir commit, testler önce)
- 51a: spec (gereksinim 13, Varsayımlar: SİM durum mesajının şeması, yayın gecikmesi, Vision durumunun kayda gelmesi)
  ve bu plan.
- 51b: `sim_ortak.py`'ye durum mesajının ortak parçaları (konu adı, zarf, JSON, son 30 sim-sn'nin penceresi,
  ortanca / p95); testleri.
- 51c: `sim_konum_paylas`: hata modeli adlandırılmış ayarlarla (`--dolasma`, `--guncelleme`, `--hiz-gurultusu`;
  `--hata`, `--tohum` aynı), durum mesajı (ayarlar, ground truth ↔ paylaşılan konum, konum hatası metrikleri);
  `konum_kaynagi.yaml` ayarlarla aynı; testler (eski davranış aynı tohumla aynı).
- 51d: `sim_kutu_paylas`: `--gorunen` ve durum mesajı (son kutu, yön, uzaklık, hedef var; metrikler);
  `ground_truth.yaml`'a ayar ve metrik; testler.
- 51e: `sim_kayit`: durum mesajı (dosyalar, MB, uyarılar, son mesaj `off`); kartta `saat.yayin_gecikmesi_ms` ve
  `bloklar.yuvalar` (Vision durumu `--vision-durum` portundan, SİM slotları `/auto_follow/sim_durum`'dan); eski
  kartların okunması (geriye uyum testi); `kayit.yaml` ve `rota.yaml` notları.
- 51f: kısa başsız sim denemesi (dört betik birlikte: `sim_konum_paylas`, `sim_kutu_paylas`, `sim_kayit`,
  `sim_rota`): durum mesajları geliyor mu (hız, boyut), konum hatası metriği betiğin kendi hatasıyla tutarlı mı,
  sim hızı (iç içe A/B, `uptime`); bu bölümün "Ne görüldü"sü, Kabul ölçütleri, TEZ_README.

**Ne yapıldı** (yerel dal `deney/m06-sim-kutulari`, `5f429727a5`'in üstünde)
- 51a spec; 51b `sim_ortak.py`: konu `STATUS_TOPIC`, `status_entry` / `status_text` (zarf + Vision sürüm 2 slot
  anahtarları, NaN'sız tek satır JSON, ≤ 2 KB), `Window` (son 30 sim-sn), `quantile`, `RateCounter`; `ruff.toml`'da
  `kutu_paylas` birinci taraf modüllere eklendi (49b'den kalan sıralama hatası).
- 51c `sim_konum_paylas`: `--dolasma`, `--guncelleme`, `--hiz-gurultusu` (varsayılanlar eski sabitler); varsayılanlarla
  ve aynı tohumla FOLLOW_TARGET mesajları eski betikle bayt bayt aynı (iki tohum, `hata` 3 ve 5; tek seferlik
  karşılaştırma testi, depoda değil). `LiveState`: PX4 beklenirken `no_data`, sonra ayarlar, ground truth ↔ paylaşılan
  konum, konum hatası metrikleri; durunca `off`. `sahte.py`'nin PX4'ü `wait_heartbeat(timeout=...)`'u pymavlink gibi
  yanıtlıyor.
- 51d `sim_kutu_paylas`: `--gorunen` (0,5) ve `Boxes.live_state`; eşik yayınlanan kutuyu değiştirmiyor (test).
- 51e `sim_kayit`: `RecordState` (dosyalar, MB, uyarılar), kartta `saat.yayin_gecikmesi_ms` / `_kaynagi`,
  `bloklar.yuvalar` (13 slot), `bloklar.vision_durumu`; `VisionStatus` (`--vision-durum`, 5614; kullanımdaki portu
  çalmaz, söyler); `SimStates`; `deneme_klasoru.stream_delay`, `card_stream_delay`, `card_slots` (eski kartlar);
  `karsilastir` slotun `kaynak`'ını ve `vision_durumu`'nu ayar farkı saymıyor. `kutu_paylas.py` blok programı.
- 51g (ana oturumun isteği): kartların metinlerinde K13 terimleri (`ground_truth.yaml` `code_name`: "ground truth").
- 51f (denemede görüldü, düzeltildi): `sim_kayit` 0,2 sn'lik döngüsünde durumu 0,6 sn'de bir yolluyordu (saniyede
  1,6) → planla saniyede 1,95; son mesaj (`off`, "kayıt bitti") iki koşunun birinde kayboldu (`os._exit` gz-transport'un
  iş parçacığından önce geldi) → çıkmadan 0,3 sn bekleme; sonraki koşuda geldi.
- 51h: bu not, Kabul ölçütleri, TEZ_README'de bir satır.
- 51i (kl'nin kılavuzda bulduğu, ana oturum iletti): `karsilastir` raporunda "Rota boyunca (ground truth)" ve
  "Farklı ayarlar" hücresinde her ayar ayrı satır (iki uzun parametre adı birbirine taşıyordu; test); `ozet`'te
  "RTF (ortalama)", "ground truth"; `sim_kayit` satırı ve yardım metinlerinde K13 terimleri. Testler 345.

**Kararlar**
- Yol: tek gz konusu `/auto_follow/sim_durum`, `StringMsg` JSON, slot başına mesaj, saniyede 2 (gerekçe gereksinim 13'te:
  arayüz gz konularını zaten okuyor, çok dinleyici, sim hızına etkisi yok, gerçek uçuşta yok). Vision gibi UDP
  seçilmedi: 5610'un tek dinleyicisi var, her betiğe ayrı port gerekirdi.
- Ayar adları kısa komutun seçenek adlarıyla aynı (`hata` = `--hata`, `hiz_gurultusu` = `--hiz-gurultusu`); "hedef var"
  eşiği Vision'ın adıyla `gorunen_esigi` (seçenek `--gorunen`, `sim_yon_paylas`'ınki gibi). `tohum` kaydırıcı olmadığı
  için kartın `ayarlar`'ında değil, durumda var.
- Konum hatası iki türlü: PX4'ün gördüğü (her mesajda paylaşılan ↔ o anki ground truth; konumun eskiliği de içinde) ve
  modelin kendi hatası (ölçme anında). İkincisi ayarla karşılaştırmak için (ortancası ≈ 0,83 × `hata`).
- Yayın gecikmesi her denemede ölçülmüyor (Varsayımlar); kart k2'nin ölçümünü kaynağıyla yazar.
- Kartın slot listesi sözlük (slot → seçenek), liste değil: `karsilastir`'ın düzleştirmesinde
  `bloklar.yuvalar.<slot>.option` farkı okunur bir satır olur.
- Rota için kod yok: `/model/insan/bolum` ve rota dosyaları yetiyor (eklentiye C++ değişikliği gerekmedi).

**Ne görüldü** (yalıtılmış, penceresiz sim: `GZ_PARTITION=claude_sk`, PX4 instance 15; dron kalkış yüksekliğinde (9 m)
duruyor, insan `model_testi`'nde; takip modu yok. Evreler 30'ar sim-sn: A = durum yayınlayan betik yok, B =
`sim_konum_paylas --tohum 7` + `sim_kutu_paylas` + `sim_kayit --video yayin` + (zaten yürüyen) `sim_rota`. Vision
zinciri yerine sahte bir durum göndericisi `--vision-durum`'un portuna sürüm 2 paketleri yolladı. Koşu 1 28.11
03:45–03:49 (A1 B1 A2 B2), koşu 2 03:55–03:58 (A1 B1, 51f'den sonra))
- Sim hızı (RTF, iç içe A/B): koşu 1 A1 / B1 / A2 / B2 = 1,002 / 1,001 / 0,994 / 1,001; koşu 2 A1 / B1 = 0,997 /
  0,994. 1 dk yük ortalaması 3,9 → 7,4 (koşu 1), 4,2 → 5,2 (koşu 2). Üç betik (ve kaydın kendi video / ground truth
  kaydedicileri) simi yavaşlatmıyor.
- Durum mesajları: A evrelerinin içinde 0 (betikler kapalıyken konu boş). B'de `sim_konum_paylas` ve `sim_kutu_paylas`
  1,99–2,01 mesaj/sn, `sim_kayit` 1,60–1,67 (koşu 1) → 1,95 (koşu 2, 51f); en büyüğü 719 bayt (sınır 2048), ortanca
  597–658. Durumlar: başta `no_data` ("PX4 bekleniyor", insanın boyu henüz gelmedi), sonra `running`, durunca `off`;
  kayıtta uyarı yok (video, ULog, ground truth büyüdü).
- Konum kaynağı (`hata` 3, `tohum` 7): son 30 sim-sn'de konum hatası ortanca 2,66 / 2,57 / 2,56 m, p95 3,87 / 4,19 /
  3,64 m; modelin kendi hatası ortanca 2,72 / 2,67 / 2,67 m. Betiğin terminale yazdığı iç hatanın son 30 değeri
  ortanca 2,70 / 2,70 / 2,65 m (1,70–3,70): metrik iç hatayla tutarlı. Bağımsız denetim: durum mesajındaki paylaşılan
  konum ↔ kaydın `gercek_degerler.csv`'si (aynı sim anı) ortanca 2,64 / 2,59 / 2,51 m; betiğin ground truth konumu
  kayıttakinden en çok 7 mm farklı. 4,0 mesaj/sim-sn.
- Ground truth: 30,3 mesaj/sim-sn, mesajsız kare 0 (pencere başında, boy gelene dek ilk 16 kare), boş mesaj 0; durumdaki
  kutu kaydın aynı konum satırının kutusuyla aynı (en çok 0,00 px, 66–67 mesaj); hedef var payı 1,0 / 0,595 (koşu 1
  B2'de insan kısmen kadrajdan çıkıyor) / 1,0.
- Kayıt kartı: `saat.yayin_gecikmesi_ms` 60 ve kaynağı; `bloklar.yuvalar`'ın 13 slotu (Vision'ın altısı sahte
  göndericiden `Vision durumu (UDP 5635)`, 70–71 paket; `ground_truth: acik` ve `konum_kaynagi: sim_konum_paylas`
  ayarlarıyla `/auto_follow/sim_durum`'dan; `takip_modu: yok`, `rota: model_testi`, `kayit: yayin`). `ozet` her üç
  kayıtta çalıştı. Kayıt 35 sn'de ~28 MB (ULog 10,9, video 16,9, ground truth 0,47).
- Testler: 343 (Adım 50: 309; 51b +8, 51c +9 (`test_bloklar` güncellendi), 51d +6, 51e +13 (−2 sayım farkı birleşik
  parametrelerden); Kurt'un modülü yokken 1'i atlanır); `ruff check`, `ruff format --check`, `shellcheck`,
  `test_eski_adlar.py`, `verify_pin.sh --worktree`: temiz. Betikler ve ham sonuçlar:
  `~/Desktop/Follow/3_m06_Simulasyon/Deneme/sim_kutulari/`.

**Açık**
- Vision'ın profiline `127.0.0.1:5614` eklenmeden kartın Vision slotları "yok" (Vision'ın işi; bu dalda yapılmadı).
- Yayın gecikmesi her denemede ölçülmüyor (Varsayımlar); GstCameraSystem değişirse yeniden ölçülür (H28).
- Arayüz (m20) bu konuyu okuyacak (ar'a not raporda); PX4 köprüsü, Takip modu ve Dron kutuları ayrı iş.

## Adım 52 — PX4 köprüsü: Takip modu ve Dron kutularının içi canlı (28.11.2026)

**Neden** (kararlar.md K12; tasarım `~/Desktop/Follow/m06_Acik_Bloklar_Tasarimi.pdf` §4.9, §5.6, §5.7)
- Pipeline'ın 7. ve 8. kutusu (Takip modu, Dron) PX4'ün içinde: Kurt'un modunun (m15) içini bugün yalnız uçuştan sonra
  ULog'dan görüyoruz. Tasarım simde ULog'un MAVLink üstünden canlı akışını (yol B) seçti, önce yarım günlük bir deneme
  kapısıyla. kp'nin kapısı (28.11, `~/Desktop/Follow/3_m06_Simulasyon/Deneme/px4_kopru_kapisi/rapor.md`): B çalışıyor
  (`auto_follow_status` saniyede 50, dosya ULog'uyla birebir; RTF farkı yok; kopan parça < %0,01; hızlı okumayla köprü
  işlemcisi %5,4), dört koşulla: STOP → ACCEPTED → START sırası ve geri çekilme, akış kalkıştan önce ve her başlangıç
  olay olarak, soketten `struct` ile okuma, iki denemede tutmazsa tek mesajlık `px4-listener` (yol C).

**Plan** (gereksinim 14; yerel dal `deney/m06-px4-kopru`, `f01675b9cd`'nin üstünde; her harf bir commit, testler önce)
- 52a: spec (gereksinim 14; Varsayımlar: köprünün mesajı, istek kanalı, olay satırları; H25, H27) ve bu plan.
- 52b: `.post` (tek ek MAVLink bağlantısı) ve `kur.sh`'ın onu yalnız derlemenin airframe klasörüne bağlaması; test.
- 52c: `ulog_akisi.py` (MAVLink çerçeveleri, parçaların birleştirilmesi, ULog iletileri, konuların çözülmesi) ve
  testleri (sahte ULog: başlık + veri, sıra boşluğu, yeniden yakalama, iç içe biçim, parametreler).
- 52d: `px4_kopru.py` ve `sim_px4_kopru`: sıra ve geri çekilme, yol C, Kurt'un alanlarının adımlara eşlemesi,
  metrikler, arayüze mesaj (5613), istek kanalı (5612), olaylar; testleri (sahte PX4).
- 52e: `ozet`: PX4 ULog'undaki delikler ve köprünün olaylarıyla nedenleri; test.
- 52f: kısa headless sim denemesi (Kurt'un modlu birleşik ağacın ikilisi, `takip_testi`, AUTO FOLLOW, `sim_yon_paylas`,
  Follow Target isteği, `sim_kayit`'in kaydediciyi yeniden başlatması): mesaj hızı, `auto_follow_status` Hz, köprünün
  işlemcisi, RTF (iç içe A/B, `uptime`), dosya ULog'unun delikleri; bu bölümün "Ne görüldü"sü, Kabul ölçütleri,
  TEZ_README.
- (eklendi) 52g: K13 terimleri; 52h: Dron kutusunun istenen hızı (ar2'nin bulgusu); 52i: Gazebo'nun konumları
  saniyede 10; 52j: bu not, Kabul ölçütleri, Varsayımlar, TEZ_README.

**Ne yapıldı** (yerel dal `deney/m06-px4-kopru`, `f01675b9cd`'nin üstünde)
- 52a spec (gereksinim 14, Varsayımlar: köprünün mesajı, istek kanalı, olay satırları; H27).
- 52b `tez/sim/airframes/22001_gz_x500_kamera_35.post`: `mavlink start -u $((14560+px4_instance)) -r 4000000 -m minimal
  -o $((24560+px4_instance))`; `kur.sh` onu yalnız derlemenin airframe klasörüne bağlar (ROMFS'a bağlanınca gz
  köprüsünün CMake'i `.post`'tan sahte make hedefleri üretiyordu); test.
- 52c `ulog_akisi.py` (yalnız standart kütüphane): datagramdaki MAVLink çerçeveleri, LOGGING_DATA(_ACKED)'in `struct`
  ile açılması, parçaların sıra numarasıyla birleşmesi (boşlukta `first_message_offset`'ten yeniden yakalama, geç ya da
  iki kez gelen parça), ULog iletileri (F, A, P, D; iç içe biçimler boyuyla atlanır), istenen konuların ve alanların
  çözülmesi (yalnız örnek 0).
- 52d `px4_kopru.py` + `sim_px4_kopru`: `StreamControl` (kp'nin dört koşulu), `Live` (son değerler, 30 sim-sn'lik
  pencereler, metrikler, iki slotun mesajı), `STEPS` (Kurt'un alanları → dört adım + durum makinesi; tabloda olmayan
  `other`'a), `Truth` (ground truth: `/model/insan/kutu`, `pose/info`), `Record` (olaylar `olaylar.txt`'ye), istek
  kanalı, yol C (`Listener`: `px4-listener` tek mesajlık).
- 52e `ozet`: PX4 ULog'undaki delikler (`vehicle_local_position`'da ≥ 0,3 sn) ve köprünün olaylarıyla nedenleri.
- 52f (deneme 1'in bulgusu) `sim_kayit` kaydediciyi yeniden başlatınca yeni kaydedici `vehicle_command`'daki son
  komutu (köprünün `LOGGING_START`'ı) yeniden işleyip akışı kendisi yeniden başlatıyor; 52d'nin köprüsü bu yeni
  başlığı tanımadan ~10 sn yanlış çözüyordu → akışın ortasında başka başlangıç zamanlı dosya başlığı = yeni akış
  (biçimler, konu numaraları, parametreler baştan). Parça başına daha az iş: hızlı konular 20 ms'de bir çözülür,
  istenmeyen iletiler kopyasız atlanır, tik 20 ms.
- 52g K13 terimleri (TEZ_README "ground truth değerleri"; spec ve tasks'ta "headless").
- 52h (ar2'nin bulgusu) deneme 1'de Dron kutusunun `speed_sp`'si AUTO FOLLOW boyunca 0'dı. Ahmet'in 27.11 ULog'larında
  AUTO FOLLOW'da `trajectory_setpoint.velocity` Kurt'un `vel_cmd`'si (z NaN): konu doğru. Nedeni 52f'nin hatası:
  kaydedici yeniden başladıktan sonra `trajectory_setpoint`'in yeni numarası alınmamış, kutu Hold'un son değerinde
  kalmıştı. Yeni akışta başka numaralı konularla test; ayrıca 1 sim-sn'den (`FRESH_S`) eski istek gösterilmez (`null`).
- 52i deneme 3'te köprü rota boyunca bir çekirdeğin %10,4'ünü kullandı (ölçüt < %10): ana iş parçacığı %6,0, Gazebo'nun
  `pose/info`'sunun (dünyanın bütün link'leri) Python çağrısı %2,4 → `SubscribeOptions.msgs_per_sec` 10 (uzaklık
  hatası metriği her örneğe 0,1 sn içinde bir konum bulur; test).

**Kararlar**
- Okuma kp'nin H1'i gibi soketten ve `struct` ile; pymavlink yalnız öbür çerçeveler için. Konu biçimleri ULog'un
  kendi F iletilerinden (Kurt'un depo dosyasına bağımlılık yok).
- Arayüze UDP 5613, SİM kutularının zarfıyla (aynı ayrıştırıcı); gz konusu seçilmedi: Takip modu mesajı ~2 KB ve
  saniyede 10, arayüz zaten Vision'ın UDP durumunu okuyor (m20 spec'iyle uyumlu, H27).
- Yeniden isteme kp'nin kuralıyla en az 5 sim-sn sessizlikten sonra; kaydedici yeniden başlayınca daha erken istemek
  (PX4'ün `[logger]` STATUSTEXT'i) kp'nin koşulunu değiştirir: yapılmadı, açık.
- Olaylar ve delik nedenleri `olaylar.txt` üstünden (`ozet` başka bir kaynağa bakmaz).

**Ne görüldü** (yalıtılmış, penceresiz sim: `GZ_PARTITION=claude_kb`, PX4 örneği 17; Kurt'un modlu birleşik ağacın
ikilisi (yalnız okundu), bu dalın airframe'i ve `.post`'u; `AF_VEL_MAX 5`, `AF_K_FF 1`. Deneme 1 28.11 04:32–04:39
(52d/e), deneme 2 29.11 00:18–00:24 (52f: iç içe B1 A1 B2 A2 B3 A3 B4, 30'ar sim-sn, havada; `sim_kayit`; `kill -9`),
deneme 3 00:27–00:31 (52h: `sim_kayit`, AUTO FOLLOW `takip_testi`, Follow Target isteği), deneme 4 00:43–00:48 (52i; deneme 3'ün aynısı))
- `.post` tuttu: `mode: Minimal, data rate: 4000000 B/s on udp port 14577 remote port 24577`. Akış PX4 konuşur
  konuşmaz (arm'dan önce) başladı; başlık 415–424 parça; `running` iken `auto_follow_status` saniyede 50 (ortanca);
  her slot saniyede 9,6–10,4 mesaj; Takip modu ortanca 1,8–2,2 KB, Dron ~0,6 KB. Kopan parça bir akışta 3–26,
  neredeyse hepsi başlıktan sonraki ilk saniyelerde.
- RTF (deneme 2, iç içe): B1 / A1 / B2 / A2 / B3 / A3 / B4 = 0,943 / 0,956 / 0,902 / 0,912 / 0,982 / 1,000 / 1,000;
  köprü açık ortalama 0,957, kapalı 0,956; 1 dk yük 6,1–9,1 (başka ajanların işleri). Köprünün ölçülebilir etkisi yok;
  yükün oynattığı fark (0,90–1,00) daha büyük.
- Köprünün işlemcisi (bir çekirdeğin %'si): deneme 2 havada 9,1–9,8 (ana iş parçacığı 5,1–5,4; Gazebo çağrısı
  2,1–2,3; ZMQ ~2); deneme 3 rota boyunca 10,4 (6,0; 2,4; yük 8–11); deneme 4 (52i: Gazebo'nun konumları saniyede 10) rota boyunca 8,2 (5,3; Gazebo çağrısı 2,4 → ~0,9; yük 6,8);
  Gazebo `pose/info`'yu saniyede 50,8 kez (78 konum) yayınlıyor. Uzaklık hatası metriği 52i'den sonra da her AUTO
  FOLLOW mesajında dolu (924 / 924, ortanca −0,44 m; deneme 3'te de −0,44). Deneme 1 (52d) 10,0–11,4.
- Dosya ULog'unun delikleri: akış dosya açıkken başlarsa 1,65–1,70 sn, durunca 0,19–0,20 sn (deneme 1–3, bütün olaylar;
  köprünün olayındaki aralık dosyayla ±5 ms). Arm'dan önce başlayan akışın uçuşun ULog'unda deliği yok (deneme 2).
- `sim_kayit` kaydediciyi yeniden başlatınca: son komut köprünün `LOGGING_START`'ıysa PX4 akışı kendisi yeniden
  başlattı (deneme 2'de 2/2, deneme 3'te kaydın sonunda 1/1); köprü yeni başlığı okudu, bir şey istemedi, olayı yazdı;
  kaydın ULog'u ~1,6 sn geç başladı (içinde delik yok). Son komut başkasıysa (kalkış, DO_SET_MODE) akış durdu; köprü
  5,1 sn sonra yeniden istedi; delik kaydın ULog'unun içine düştü ve `ozet` "delik (köprü akışı başladı)" dedi
  (deneme 3: t_rota −7,2 sn ve Follow Target'a geçince `sim_kayit`'in yeni konular için yeniden başlatmasında
  t_rota 170,5 sn).
- `kill -9`: yeni köprü 2 sn sonra; STOP (eski akış sürüyordu) → START; dosyada 0,19 + 1,69 sn; arayüz en uzun
  2,3 sn mesajsız, 4,7 sn sonra yine `running`.
- Dron kutusu (deneme 3, 52h): AUTO FOLLOW'da 1230 mesajın `speed_sp`'si dosya ULog'unun `trajectory_setpoint`'iyle
  aynı (fark ortanca 0,002 m/s, %95 0,005; 0,1'den büyük olan 1154 / 1154); `vel_err_median` her mesajda dolu (ortanca
  0,52 m/s). Follow Target'a geçince akış ~6,7 sn yokken `speed_sp` `null` (219 mesajın 54'ü): eski değer gösterilmedi.
- Follow Target isteği köprüden: deneme 1'de 2 ms, deneme 3'te 1 ms `accepted`; `olaylar.txt`'de `istek: Follow Target`.
- Testler: 406 (Adım 51: 345; Adım 52 +61: `px4_kopru` 40, `ulog_akisi` 15, kısa komut ve `.post` 4, `ozet` 2;
  Kurt'un dosyaları (`TEZ_AUTO_FOLLOW_MSG`, `TEZ_AUTO_FOLLOW_YAML`) yokken 2'si atlanır); `ruff check`, `ruff format --check`, `shellcheck`, `test_eski_adlar.py`,
  `verify_pin.sh --worktree`: temiz. Betikler ve ham sonuçlar: `~/Desktop/Follow/3_m06_Simulasyon/Deneme/px4_kopru/`.

**Açık**
- Yol C simde denenmedi (B hep tuttu); testlerde ve kp'nin C2 ölçümünde.
- Kaydedici yeniden başlayınca (ör. `sim_kayit` Follow Target'ın konuları için) canlı kutular ~6,7 sn veri almıyor;
  PX4'ün `[logger]` STATUSTEXT'iyle hemen yeniden istemek kp'nin "en az 5 sn" koşulunu değiştirir (kp'ye / ana oturuma).
- PX4 akışı kendisi yeniden başlatınca deliğin ~1,7 sn'si boyunca kutular `running` kalıyor (son değerler).
- Arayüz (m20, ar2) Takip modu ve Dron kartlarını bu mesajdan okuyacak (rapor §7).

## Adım 53 — rv'nin bağımsız incelemesinin bulguları (29.11.2026)

**Neden.** rv ajanı Adım 44–51'in kodunu bağımsız inceledi (`~/Desktop/Follow/3_m06_Simulasyon/Deneme/inceleme_2811/
rapor.md`, kanıt betikleri `betikler/b1–b6`): 1 yüksek, 5 orta, 8 düşük kesin bulgu, 1 şüphe. Bu adım onları düzeltir
(O5 hariç: Gazebo oturum kaydı, Adım 54'te k6'nın). Açık bloklar tasarımı §6'nın "Kamera yayını" satırı (yalnız bilgi)
da burada, çünkü Y1 ile aynı yer (yayın videosu).

**Plan** (yerel dal `deney/m06-rv-duzeltme`, `6864572954`'ün üstünde; her bulgu: önce eski kodda kalan test, sonra
düzeltme; birbirine bağlı olmayanlar ayrı commit)

| Bulgu | Düzeltme | Test |
|---|---|---|
| Y1 yan yana video sim saatinde değil | `karsilastir`: her çıktı karesi 1/30 sim-sn; her girişten görüntü anı (`kamera_kareler.csv`'nin `t_sim`'i − yayın gecikmesi) o andan geç olmayan en yeni kare; etiket ve `yan_yana_kare` anı aynı saatle; iki video ortak bir andan başlar | kare numarası resmine yazılı iki örnek video, RTF 0,9 ve 1,0: çıktının her karesinde iki yarının anı aynı; aynı `t_sim`'li kareler |
| (ek) yayın karelerinde aynı `t_sim` | `kamera_kaydi`: kaydın sim saati bayatsa (kayıt başında ~90 ms görüldü) karenin sim saati duvar saatiyle ileri kestirilir; sütunun anlamı aynı | bayat saat, taze saat, sınır, RTF |
| O1 geç yeniden başlatmadan sonra eski ULog izleniyor | `restart_for_late_topics` yeni ULog'u `log_file_seen`'e yazar, büyüme ölçüsünü sıfırlar | yeniden başlatmadan sonra canlı durumda uyarı yok, MB yeni ULog'un |
| O2 `ozet` kareyi en yakın satırla eşliyor | eşleşme kuralı tek yerde (`sim_ortak.place_index`): karenin damgasından geç olmayan en yeni satır; `sim_yon_paylas`, `sim_kutu_paylas`, `ozet` onu kullanır | dönen yön, 4 ms adımlı kareler: ground truth preset'i 0° ve IoU 1 |
| O3 kapanan terminalde kapanış yarıda | `say` OSError'ı yutar, çıktı `terminal/sim_kayit.txt`'ye de gider; kapanış `try/finally`: kaydedici her durumda yeniden başlar | `say` OSError fırlatırken kapanış kaydediciyi yeniden başlatır, kart "bitti" |
| O4 çıktı klasörü deneme adından | klasör adı deneme klasörlerinin adlarından (tarih-saat dahil); karşılaştırmanın kendi dosyaları her koşuda yeniden yazılır, eskisi silinir; rapor yalnız bu koşunun karesini gömer | aynı adlı iki çift arka arkaya; `--video-yok` raporunda kare yok |
| D1 `--video` doğrulanmıyor | başlamadan reddedilir (çıkış 2, klasör açılmaz) | geçersiz `--video` |
| D2 açılıştaki Ctrl+C | sinyal işleyicileri `Node()`'dan hemen sonra; kaydedicinin yeniden başlatılması kesilse de "start" çalışır | `logger start` kesilirken |
| D3 karttaki slotlar son ana göre | kayıt sürerken blok programları ve slot durumları toplanır; kapanan/sonradan açılan söylenir | `running` → `off` |
| D4 `msg_hz` mesajsız kareleri sayıyor | süre yayınlanan mesajların ilk ve sonundan | ilk 1 sn'si mesajsız pencere |
| D5 "yaş" terimi | "gecikme" (`yas_ms` adı aynı) | ekrandaki yazılarda "yaş" yok |
| D6 `test_insan_boyu` klon yolu | başka klonun yolu `tmp_path`'ten | kendisi |
| D7 README'deki uyarı | README gerçekte görüneni yazar | belge |
| D8 kapanışta `state.tlog`'un sha256'sı | `file_list` atlanacak klasörü alır | atlanan klasör okunmaz |
| D9 (şüphe) ULog'un ilk komutu | gerçek ULog'la doğrulandı (aşağıda); kural "damgası ULog'un başından önce" | başından 0,5 sn sonraki komut olay |
| Kamera yayını (tasarım §6) | kayıt kartında ve Kayıt kutusunun durumunda ölçülen gecikme, kodlama, kopya kare için dürüst bilgi | kart ve durum |

kb (Adım 52) bitince onun `6864572954`'ten sonraki iki commit'i (52i, 52j) bu dala `cherry-pick` ile alındı (29.11
00:51; `tasks.md` çakıştı: Adım 52'nin sonu ve bu adım ikisi de kaldı).

**Ne yapıldı** (her harf bir commit; her bulgunun testi önce yazıldı ve eski kodda kaldı, çıktıları
`~/Desktop/Follow/3_m06_Simulasyon/Deneme/inceleme_2811/kanit_rd/ciktilar/*_eski_kod.txt`)
- 53a: bu plan, spec'te değişen metinler.
- 53b **Y1**: `karsilastir` yan yana videoyu sim saatiyle kurar (`picture_times`, `side_by_side_plan`): her çıktı karesi
  1/30 sim-sn, her denemeden görüntüsü (`t_sim` − kartın yayın gecikmesi) o andan geç olmayan en yeni kare; iki video
  aynı andan başlar (en çok 5 s önce); videolar ffmpeg'le bir kez çözülür, kareleri Python seçer, ffmpeg kodlar.
  Test: karelerinde kendi numarası yazılı iki video (biri 30 kare/sim-sn, öbürü RTF 0,9'da 30 kare/duvar-sn ve 60 ms
  gecikmeli, üç aynı `t_sim`'li kare): çıktının her karesi kuralın verdiği kare (eski kod ilk kareden başlayarak başka
  kareler gösterdi). 53r: etiketin saniyesi bir milisaniye eksik kalmasın (gerçek karşılaştırmada "t_rota 1 s" yazan
  t_rota 2,0 karesi).
- 53c (ana oturumun isteği, kök neden): `kamera_kaydi` saati bayatken (son saat mesajı 20 ms'den eski) karenin sim
  saatini duvar saatiyle ve son 2 sn'nin RTF'siyle ileri taşır (`ArrivalClock`, en çok 0,25 sn, geri gitmez); taze saatte
  sütun aynı kalır (60 ms'lik gecikme geçerli). 4 test.
- 53d **O2**: kare ↔ ground truth eşleşmesi tek kural `sim_ortak.place_index` (bisect): `places_of_frame` ve `ozet`
  (`truth_rows`, `paired_truth`) onu kullanır; `FRAME_MATCH_S` = en çok bir poz aralığı (20 ms) önce. Test: dönen yön
  (60°/s), kayan kutu, 4 ms adımlı kareler: ground truth preset'i 0° ve IoU 1 (eski kod 1,2°).
- 53e **O3**: `sim_kayit`'in ekranı `Screen`: terminale (yazamayınca ya da SIGHUP gelince bırakır) ve her zaman
  `terminal/sim_kayit.txt`'ye; kapanış `close_recording()`: her adım ayrı (biri hata verirse uyarı, öbürleri sürer),
  önce kaydedici; döngünün hatası da kaydı aynı yoldan bitirir. 2 test.
- 53f **O1**: geç yeniden başlatma yeni ULog'u `log_file_seen` yapar, eskisi `earlier_logs`'a; MB ikisinin toplamı; yol
  değişince "büyüdü" sayılır. Test (rv'nin b1'i): uyarı yok, MB iki ULog'un; yeni ULog durunca uyarı yine gelir.
- 53g **O4**: çıktı klasörü deneme klasörlerinin adlarından (`<klasör1>__<klasör2>`, çok uzunsa tarih-saat + sha1);
  karşılaştırmanın kendi dosyaları önce silinir; rapor yalnız bu koşunun karesini gösterir. Test (rv'nin b5'i).
- 53h **D1**: `--video` argparse `choices` (katalogla aynı): çıkış 2, klasör açılmaz, PX4'e dokunulmaz.
- 53i **D2**: sinyal işleyicileri argümanlardan hemen sonra; saat beklenirken Ctrl+C klasörü siler; `restart_logger`
  durdurduktan sonra kesilse de yeniden başlatır. 2 test.
- 53j **D3**: `BlockWatch` blok programlarını 2 sn'de bir ve sonda arar (`calisti_sim_s`); `SimStates` kutunun ilk
  duyulduğu ve "off" dediği sim anını tutar: slotta "deneme sırasında kapandı / başladı" notu; `karsilastir` bunları
  ayar saymaz.
- 53k **D4**: `msg_hz`'in süresi mesajların ilk ve sonundan (eski: 26,99, yeni: 30).
- 53l **D5**: "AF_LOS gecikmesi (`yas_ms`)"; ekrandaki yazılarda "yaş" arayan test.
- 53m **D6**: başka klonun yolu `tmp_path`'ten.
- 53n **D8**: `file_list(..., skip=("gazebo",))`: oturum kaydı sha256 için okunmaz.
- 53o **D9** (şüphe → doğrulandı): 7 gerçek ULog'da `vehicle_command`'ın ilk satırı başlangıçtan 0,3–40 sn önce, damgası
  değişmeden; kural "damgası ULog'un başından önce" (kuyruktaki ikinci eski satır da). 7 ULog'da olaylar aynı kaldı.
- 53p **D7**: TEZ_README'nin sorun giderme satırı `sim_kayit`'in gerçekte gösterdiğini yazar.
- 53q **Kamera yayını** (tasarım §6, yalnız bilgi; GstCameraSystem'e dokunulmadı): Kayıt durumunda `output.stream`
  (`delay_ms`, `frames`, `gazebo_frames` (camera_info'dan), `copies`: yayinda `null`), metrik `missing_frames`;
  kartın `kayitlar.video`'su `kodlama` (ffprobe), `kopya_kare` `null` + `kopya_notu`, `gazebo_karesi`, `eksik_kare`;
  `ozet` "kopya kare yok (ölçülmez)" der, "%0" demez; `kayit.yaml` kodlamayı, gecikmeyi, kopyaları anlatır; 2 KB'yi
  aşan durum mesajı ilk uyarıyla gider (kayıt durmaz). 53s: kare sayımı her 2 sn'de dosyanın yalnız yeni satırlarını
  okur (53q bütün dosyayı ayrıştırıyordu: bir saatte 108 000 satır).
- 53t (ana oturumun ek işi; ar2'nin gerçek simdeki bulgusu: Follow Target uçarken köprünün `output.follow_target`'ı
  boş): kaydedici isteğe bağlı konuyu yalnız başlarken alır, akışın `LOGGING_START`'ı listeyi tazelemez. Köprü,
  Follow Target'ta, tahminci ve durum akışın başlığında yokken ve kayıt sürmüyorken (`aktif` yok) bu konular
  görünür görünmez kaydediciyi bir kez yeniden başlatır: `sim_kayit`'ın yolu tek işlev oldu
  (`kayit.restart_if_appeared`), köprü onu `logger on`'suz çağırır (SDLOG_MODE neyse o). `logger_topics.txt`
  seçilmedi (bütün varsayılan listeyi değiştirir). 3 test: kayıt yokken bir kez, `sim_kayit` sürerken hiç, Follow
  Target dışında hiç.
- 53v (köprü denemesinde bulundu): 53t'den sonra da `output.follow_target` boştu. PX4'ün kaydedicisi konuyu sondaki
  dolgusu olmadan yazar (`logger.cpp:761`, `o_size_no_padding`), biçim dolguyu adıyla taşır; `ulog_akisi.Decoder`
  biçimden kısa mesajı reddediyordu. Artık son çözülen alana dek uzanan mesaj çözülür. Gerçek ULog'lar akış gibi
  verilince (eski / yeni / pyulog): `vehicle_attitude` 0 / 65012 / 65012, `vehicle_status` 0 / 525 / 525, Follow
  Target'ın konuları 0 / 78–184 / aynı; `auto_follow_status` 13032 ve `trajectory_setpoint` 1305 her üçünde aynı
  (kb'nin 50/sn ve istenen hız eşitliği etkilenmedi; eğim MAVLink ATTITUDE'undan 10/sn gelmişti).

**Benim tespitlerim ve kararlar**
- rv'nin Y1 mekanizması yanlış, bulgu doğru: GstCameraSystem'in `videorate`'i drop-only (en çok 30 kare/duvar-sn) ve
  döngü her Gazebo karesini bir kez iter: yayın duvar saatinde 30 kare değil, Gazebo'nun kare hızında (ölçüm: bi, ft_*,
  Y1, Y2'de 30,30 kare/sim-sn; RTF 0,925'te 30,29). Hata yine var: video n/30 sn, kareler 30,3/sim-sn (200 sn'de ~2 sn),
  kayıp kareler ve videosu rotadan 5 sn'den az önce başlayan deneme. Düzeltme her durumda CSV'nin `t_sim`'i.
- Yayında kopya kare yok: bi'nin 3662 karesi çözüldü (ffmpeg framemd5, 47,6 sn, %219 çekirdek), iki aynı kare yok;
  ko'nun bulduğu aynı `t_sim`'li 10–12. kareler üç farklı resim: kaydın sim saati ~90 ms bayattı (her yayin kaydının
  ilk saniyesinde bir kez, yükte bir kez daha). Kök düzeltme 53c; eski kayıtlarda yan yana video aynı `t_sim`'li
  karelerden sonuncusunu gösterir (≤ 0,1 sn duraklama, test).
- O2'nin bedeli: gerçek bir modelin karesi `t_kare` anının resmidir, eşlendiği satır en çok 16 ms eski. 9 gerçek Vision
  koşusunda (p1, vz) yön farkı %95 +0,01–0,07°, IoU ortanca −0,004; ground truth preset'i ise tam 0. Kural spec'in
  (gereksinim 12) ve "kusursuz sınaması"nın kuralı; iki tarafı da `t_kare`'ye ara değerlemek ayrı iş (Açık).
- O3'te rv'nin "SIGHUP'ta çıktıyı dosyaya yönlendir" önerisi genişletildi: çıktı baştan beri dosyaya da gider
  (terminal kapanmasa da kayıt kendi günlüğünü tutar).
- O4'te klasör adı "aynı ad varsa _2" yerine klasör adlarından: aynı iki deneme her zaman aynı klasöre gider (yeniden
  karşılaştırma eskisinin yerine yazar), farklı iki çift asla.

**Ne görüldü** (kanıtlar `~/Desktop/Follow/3_m06_Simulasyon/Deneme/inceleme_2811/kanit_rd/`; rapor
`inceleme_2811/duzeltme_rapor.md`)
- rv'nin betikleri yeni kodla: b1 uyarı yok, MB 0,0051 → 0,0901; b2 (rv'nin modeli RTF 0,9) etiket farkı −20 sn → −0,02
  sn; b3 yön farkı 1,2° → 0°; b4 en uzun adla durum 1966 bayt (sınır 2048); b5 iki klasör, eski kare yok; b6 `Screen`'le
  kapanış sürüyor, satırlar dosyada.
- Gerçek kayıtlar: k2'nin ft_yavas/ft_hizli'si yan yana (rota boyunca 4905 kare): etiketle görüntünün anı arası eski en
  çok 1,02 / 1,22 sn, yeni 0,06 / 0,10 sn; iki yarı arası eski 0,70, yeni 0,09 sn. Gerçek karşılaştırma (iki 2304×1296
  4:4:4 video, 173 sn) 55,6 sn'de (`nice -n 19`, %931 çekirdek, 343 MB). bi'nin `ozet`'i: yalnız kamera alanları
  değişti (Vision kaydı yok). O2 9 gerçek Vision koşusunda: yön farkı %95 +0,01–0,07°, IoU −0,002–0,008.
- Sim denemesi (yalıtılmış, penceresiz: `GZ_PARTITION=claude_rd`, PX4 örnek 23; 29.11 01:14–01:22; iki Follow Target
  kaydı, `sim_konum_paylas` + `sim_kutu_paylas` + `sim_kayit --video yayin`, `takip_testi`; ikincisi Gazebo'nun
  `set_physics`'iyle RTF 0,92):
  - Kayıt kutusu: geç yeniden başlatmadan (Follow Target'tan 1 sn sonra, `px4_2.ulg`) sonra "ULog büyümüyor" uyarısı
    yok (382 + 438 mesajda yalnız "sim yavaş", 19 / 20); `px4.ulg` MB küçülmeden 0,19 → 57,8 / 62,4.
  - Yayın: Gazebo'nun karesi = videonun karesi (eksik 0 / 1); kare/sim-sn 30,31 / 30,30, kare/duvar-sn 29,72 / 27,79
    (RTF 0,981 / 0,917): yayın Gazebo'nun kare hızında, duvar saatinde değil. Kaydın başındaki aynı `t_sim`'li kareler
    yok (53c; rd_a'da ortada tek bir 2'li). Kartta kodlama "h264 High 4:4:4 Predictive, yuv444p, 2304×1296".
  - D3: rd_b'de 60. sn'de durdurulan `sim_kutu_paylas`: slotta "deneme sırasında kapandı (sim 310,3 s)", programın
    `calisti_sim_s`'i [242,6, 309,9].
  - Y1, iki RTF yan yana (rota boyunca 4917 kare): etiket hatası eski 1,69 / 1,68 sn, yeni 0,06 / 0,05 sn; iki yarının
    anı arası eski 0,08 sn (ikisi de aynı %1 kayıyor), yeni 0,06 sn.
- Testler 437 (Adım 53: +25), 2'si atlanır (Kurt'un dosyaları yok); `ruff check`, `ruff format --check`,
  `shellcheck`, `test_eski_adlar.py`, `verify_pin.sh --worktree`: temiz.

**Açık**
- O2: ground truth'u `t_kare`'ye ara değerlemek (preset'te ve `ozet`'te birlikte); bugünkü taban ≤ 16 ms.
- Tasarım PDF'inin §5.5'i "karenin zamanına en yakın satır" diyor; kural artık "geç olmayan en yeni" (PDF güncellenecek).
- O5 (Gazebo oturum kaydı) k6'da, Adım 54.

## Adım 54 — Öbür kapalı kutular: Kurulum denetimi ve Rota (29.11.2026)

**Neden** (kararlar.md K12; tasarım `~/Desktop/Follow/m06_Acik_Bloklar_Tasarimi.pdf` §6, §3, A4; rv'nin O5'i)
- Tasarım §6'nın m06'da kalan iki kapalı kutusu: `kur.sh` (neyi bağladığı, kısa komutların hangi klasörü gösterdiği;
  27.11'de kısa komutlar bir worktree'yi gösteriyordu) ve rota (yürünen satır görünmüyor; kendi rota dosyası yalnız
  depoya konarak kullanılabiliyor). rv'nin O5'i: dünyadaki `LogRecord` her simde `~/.gz/sim/log`'a sınırsız yazıyor
  (uçuşta ~19 MB/sim-dk), kimse görmüyor; dünyadaki yorum 3,5 MB/dk diyor.

**Plan** (gereksinim 15; yerel dal `deney/m06-kapali-kutular`, `842159e805`'in (Adım 52) üstünde; her harf bir commit,
testler önce; Kamera yayını ve rv'nin öbür bulguları Adım 53'te, ayrı dalda)
- 54a: spec (gereksinim 15; Varsayımlar: Rota slotunun mesajı, iki denetimin JSON'u) ve bu plan.
- 54b: `kurulum_denetimi.py` + `kur.sh --denetle` (`sim_kur --denetle`): PX4 derlemesi, bağlar, eklentiler, kısa
  komutlar, `.venv-tez` sürümleri, Gazebo oturum kaydı; hiçbir şey değiştirmez; testler (sahte HOME, sahte depo).
- 54c: eklenti: rota dosyasının okunması `RotaDosyasi.hpp`'ye (satır numarası ve metni, kendi dosyası, tam yol, ad
  çakışması, Rota slotunun JSON'u); `InsanHareket` Rota slotunu `/auto_follow/sim_durum`'a yayınlar; g++ testleri.
- 54d: `rota.py` + `sim_rota`: kendi rota dosyası, tam yol, `--denetle` (HATA / uyarı, satır numaralı, `--json`),
  göndermeden önce denetim; testler (Python ↔ C++ okuyucu aynı satırları kabul eder).
- 54e: katalog `bloklar/rota.yaml`; `duz_alan.sdf`'in kayıt yorumu ölçülen sayıyla.
- 54f: kısa headless sim denemesi (kendi rota dosyasıyla `sim_rota`, Rota slotunun Hz'i ve satırın doğruluğu, sahte
  HOME'la `kur.sh` + bozulmuş bağla denetim, Gazebo kaydının dronsuz boyu, `LogRecord`'u çalışırken ekleme denemesi);
  bu bölümün "Ne görüldü"sü, Kabul ölçütleri, TEZ_README.
- (eklendi) 54f: `duz_alan.sdf`'in yorum satırları (54e'nin satırları uzundu); 54g: denemenin gösterdiği iki düzeltme
  (aşağıda); 54h: bu not, Kabul ölçütleri, TEZ_README.

**Ne yapıldı** (yerel dal `deney/m06-kapali-kutular`, `842159e805`'in üstünde)
- 54a spec (gereksinim 15; Varsayımlar: Rota slotunun mesajı, kurulum ve rota denetiminin JSON'u).
- 54b `tez/sim/kurulum_denetimi.py` + `kur.sh --denetle` (`sim_kur --denetle`): her şeyden önce çalışır (PX4 derlemesi
  yokken de), yalnız standart kütüphane, hiçbir şeyi değiştirmez; satırlar `✓` / `uyarı` / `HATA` + ne yapılmalı;
  `--json`; HATA'da çıkış 1.
- 54c `plugins/insan_hareket/RotaDosyasi.hpp` (Gazebo'suz C++, testler g++ `-Werror` ile derler): rota dosyasının
  okunması (her iş satır numarası ve metniyle; BOM ve Windows satır sonu okunur; okunamayan satır numarası ve beklenen
  biçimiyle), istenen rotanın dosyası (depo → `~/auto_follow_rotalar` ya da tam yol; çakışan ad reddedilir), Rota
  slotunun JSON'u. `InsanHareket` onu `/auto_follow/sim_durum`'a yollar; `/model/insan/bolum` değişmedi.
- 54d `tez/sim/rota.py` + `sim_rota` (ince bash): kendi rota dosyası, tam yol, `--denetle [--json]`, göndermeden önce
  denetim. Python ↔ C++ çapraz testi (36 satır) bir fark buldu: eklentinin `>>`'ı `don 90 +`'yı varsayılan hızla
  alıyordu; eklenti artık sayıları tam kelime okuyor (`from_chars`), ikisi aynı.
- 54e `bloklar/rota.yaml` (yürünen satır, kendi dosya, metrik yok gerekçesi; test) ve `duz_alan.sdf`'in kayıt yorumu
  (uçuşta ~19 MB/sim-dk, dronsuz ~3,5).
- 54g denetimde: kısa komutların bir kısmı eksik bir kısmı worktree'yi gösterince düzeltme iki kez verilmiyordu → tek
  düzeltme önce; Gazebo oturumlarından kaç tanesinde gerçekten kayıt (`state.tlog`) olduğu sayılıyor.

**Ne görüldü** (29.11, 01:23–01:27; yalıtılmış, penceresiz, dronsuz sim: `GZ_PARTITION=claude_k6`, sahte HOME; PX4
gerekmedi; betik ve ham sonuçlar `~/Desktop/Follow/3_m06_Simulasyon/Deneme/kapali_kutular_m06/sp_yedek_2911/`)
- Sahte HOME'la `kur.sh` (çıkış 0, eklenti bu dalın koduyla derlendi, uyarısız) → `sim_kur --denetle`: 12 ✓, 2 uyarı.
  Uyarılardan biri tam 27.11'in sorunu: kısa komutlar worktree'yi (`Autopilot-birlesim`) gösteriyor, asıl klon
  `~/Desktop/Projects/Auto-Follow/Autopilot`; öbürü sahte HOME'da `.venv-tez` yok. Bilerek bozulmuş bağ (dünyanın
  kısayolu `/nowhere`'e) ve silinmiş bir kısa komutla: 2 HATA, çıkış 1; `kur.sh`'tan sonra yine 0 HATA.
- Gerçek kurulumda (yalnız okuyarak, gerçek HOME): `Autopilot-birlesim`'in derlemesinde `.post` bağı yoktu (HATA;
  kb kendi kopyasıyla denemişti), `sim_px4_kopru` asıl klonda olmadığı için kısa komutu yok (uyarı), `.venv-tez`'in 56
  sabit sürümü tutuyor. `~/.gz/sim/log`: 84,9 MB, 1110 oturum klasörü, yalnız 1'inde kayıt (`state.tlog`, 58 MB,
  28.11); öbürleri Gazebo'nun her oturumda açtığı konsol yazıları (`server_console.log`, LogRecord'dan bağımsız).
- Rota slotu: 96,7 sn'de 206 mesaj (2,13/sn; iki mesaj arası ortanca 500 ms, en çok 504 ms; satır değişince 4 ms'de
  ek mesaj), en büyük 1152 bayt (sınır 2048). Sim 5 sn duraklatılınca 9 mesaj (1,87/sn), `t_sim` 46,7'de sabit.
  `/model/insan/bolum`: 97 mesajın hepsi eski biçimde.
- Kendi rota dosyası (`~/auto_follow_rotalar/k6_deneme.txt`, `sim_rota k6_deneme` ve `... ikinci`): 88 mesajın
  88'inde metin dosyadaki satırla aynı; aynı satırdaki ardışık 66 mesaj çiftinin hiçbirinde hareket satıra ters
  değil (`git`'te noktaya yaklaşıyor, `don`/`bekle`'de yerinde). Satır geçişlerinde insan: duracağı `git` noktasına
  0,26 m / 0,05 m, durmadan geçtiği köşede 1,5–1,6 m (yürüyüş) ve 4,0 m (koşu) önce döner (eklentinin köşe
  kavisi, Adım 10). İlk satır (`git 13 0`) atlandı: insan zaten oradaydı (K10).
- Hatalı istekler: okunamayan dosya `sim_rota`'dan gönderilmedi (iki HATA satırı, numaralarıyla); doğrudan eklentiye
  gidince Rota slotu `warning`, `reason` eklentinin satır numaralı hatası; depodakiyle aynı adlı kendi dosya `sim_rota`
  tarafından reddedildi. `option`'lar sırayla: `yok` → `dosya` → `yok` (uyarı) → `takip_testi` → `klavye`
  (`sim_dur`).
- Gazebo oturum kaydı dronsuz: 91 sim-sn'de 5,21 MB (~3,4 MB/sim-dk; uçuştaki ~19 MB/sim-dk Adım 45'in).
- **LogRecord'u çalışan dünyaya eklemek** (kayıtsız dünya kopyası): gz-sim 8.15'in `/world/duz_alan/entity/system/add`
  servisi (`gz.msgs.EntityPlugin_V`, `record_path` ile) `true` döndü; kayıt eklendiği andan yazmaya başladı (20 sn'de
  1,15 MB, verilen klasöre) ve `gz sim --playback` onu açıp konumları yayınladı. Kaldırmanın servisi yok (sim
  kapanana dek yazar) ve bir süreçte tek LogRecord olabilir ("A LogRecord instance has already been started").
- Testler: 500 (Adım 52: 406; Adım 54 +94: kurulum denetimi 19, eklentinin okuyucusu ve mesajı 57 (36 çapraz satır
  dahil), `rota.py` ve katalog 18; `sim_rota`'nın eski 14 testi değişmeden geçiyor; Kurt'un dosyaları yokken 2'si atlanır);
  `ruff check`, `ruff format --check`, `shellcheck -x`, `test_eski_adlar.py`, `verify_pin.sh --worktree`: temiz.

**Gazebo oturum kaydını yalnız `sim_kayit` sırasında açmak** (rv O5; araştırıldı, uygulanmadı)
- A — bugünkü gibi (dünyada LogRecord) + denetimde boyut: her oturum kayıtlı (sonradan oynatmaya karar verilebilir);
  uçuşta saatte ~1,1 GB birikir, silmek kullanıcıda.
- B — iki dünya (kayıtlı / kayıtsız, iki make hedefi): standart ve basit; ama simi açarken karar vermek gerekir,
  kayıt için sim yeniden açılır; iki dosya aynı kalmalı (test).
- C — `sim_kayit` başlarken LogRecord'u servisle eklemek (`record_path` = deneme klasörü): kayıt doğrudan denemenin
  klasörüne, yalnız denemeden sonrası. Ama kaldırılamıyor (sim kapanana dek yazar) ve aynı simde ikinci `sim_kayit`
  ikinci bir LogRecord ekleyemez (ilkinin klasörüne yazmayı sürdürür); dünya kayıtsız olmalı, yani A'dan vazgeçilir.
- D — en eski oturumları kendiliğinden silmek: dosya siler, karar Ahmet'in.
- Öneri: bugün A + denetim (bu adım). Kayıttan oynatmanın Gazebo kaydı gerçekten kullanılınca C (`sim_kayit`'in işi,
  `kayit.py` rd'de): deneme başına bir sim açılışıyla tek kayıt kuralı yazılır; o güne dek gerçek HOME'da birikme
  küçük (1 kayıt, 58 MB: Ahmet'in asıl dalının dünyasında LogRecord yok, birleşim dallarında var).

**Açık**
- Arayüz (m20, ar2) Rota kutusunu `/auto_follow/sim_durum`'un `rota` slotundan okuyacak (rapor §"Arayüz bunu böyle
  okur"); Yardım → Kurulum denetimi `sim_kur --denetle --json`.
- Ö3 (eklentinin rota kataloğunu konuda duyurması) yapılmadı: arayüz depo klasörünü ve `~/auto_follow_rotalar`'ı
  okur ya da `sim_rota --denetle <rota> --json`'u çağırır.
- Kamera yayını satırı (tasarım §6) Adım 53'te (rd).

## Adım 53 ve 54 asıl dalda (29.11.2026 ~20:10)

- Ahmet'in onayıyla: önce `deney/m06-kapali-kutular` (Adım 54, `f7dfc6b52b`) ileri sarıldı, sonra
  `deney/m06-rv-duzeltme`'nin yalnız kendi 23 commit'i (Adım 53a–w; o daldaki 52i/52j kopyaları alınmadı) sırayla
  `cherry-pick` edildi. Kodda çakışma yok; `tasks.md`, `spec.md`, `TEZ_README.md` çakıştı, iki tarafın metni de kaldı
  (Adım 53 bölümü Adım 54'ün önünde). Bütün kod dosyaları kendi dal uçlarındakiyle aynı (dosya dosya denetlendi).
- 529 test geçti, 2 atlandı (toplam 531); `verify_pin.sh --worktree`: KILIT SAGLAM.
- Köprünün gerçek simdeki Follow Target denemesi (53t + 53v sonrası, `rd_kopru.sh`'ın kopyası, 29.11 17:24–17:26):
  kaydedici 42,1 sn'de Follow Target'ın konuları için yeniden başladı, akış 47,2 sn'de yeniden geldi; Takip modu
  kutusunun `output.follow_target`'ı 49,8 sn'den Hold'a kadar her tam mesajda dolu (`estimator` `valid` True, `stale`
  False). Kutunun durumu `warning`: bu derlemede `auto_follow_status` yok (Kurt'un modu yok), beklenen.

## Adım 55 — Takipte hız ve eğim sınırları; kamera açısı (29–30.11.2026)

**Neden** (gereksinim, 29.11)
- Ahmet köprüyü kendi simiyle denerken Follow Target'ı "dron hızı, anlık ivmelenmesi tehlikeli derecede hızlı" buldu.
  ULog'u (`22_35_08.ulg`): yatay hız en çok 11,7 m/s, ivme 9,1 m/s², eğim 47°; parametreler PX4 varsayılanı
  (`MPC_XY_VEL_MAX 12`, `MPC_TILTMAX_AIR 45`). g1'in bulgusu: Kurt'un modu kayıpta ivme sınırı olmadan frenliyor.
- Ahmet 02:20: hangi kamera eğimi insanı takip için en iyi (35, 30, 40, 45)?

**Plan** (yerel dal `deney/m06-hiz-siniri`, k6'nın ucu `f7dfc6b52b`'nin üstünde; fh ajanı)
- Kaynaktan: iki modda hangi sınır gerçekten etkili. A/B: `takip_testi`, aynı `sim_konum_paylas` tohumu, her ayar en az
  2 koşu, yalıtılmış headless sim. Seçilen değerler airframe'e (55a), spec ve bu not (55b, 55c). Açı: modelin yalnız
  kamera eğimi değişmiş kopyalarıyla, seçilen sınırlarla; kalıcı açı değişikliği yok (yalnız öneri).

**Ne yapıldı**
- 55a airframe: `MPC_XY_VEL_MAX 5`, `MPC_TILTMAX_AIR 30`, `MPC_VEL_MANUAL 5` (gerekçeli yorumlarla).
- 55b spec (gereksinim 7'nin airframe satırı, Kabul ölçütleri); 55c bu not.

**Kaynak bulgusu** (PX4 v1.17.0, yalnız okundu)
- Follow Target'ın görevi `FlightTask`'tan türer (yumuşatma yok); konum + hız + ivme isteği olduğu gibi
  `mc_pos_control`'e gider. Kurt'un modu `trajectory_setpoint`'i kendisi yayımlar; kayıpta hız isteği bir adımda 0.
- `PositionControl`'de yalnız iki sınır: hız isteği `MPC_XY_VEL_MAX` ile kırpılır, itkinin eğimi `MPC_TILTMAX_AIR` ile.
  İvme sınırı yok. `MPC_ACC_HOR`, `MPC_ACC_HOR_MAX`, `MPC_JERK_AUTO` yalnız FlightTaskAuto / Manual / Orbit / Goto'da:
  bu iki modda etkisiz.
- Ahmet'in uçuşu: Follow Target'a istenen noktadan 41 m uzakta girilmiş; hız isteği 12,00'de, eğim isteği 45,00°'de
  kırpık; gerçek eğim 47,0° (0,29 sn, tutum denetleyicisinin aşması).

**Ne görüldü** (29.11 17:35 – 30.11 01:38; yalıtılmış, penceresiz sim, PX4 örneği 25, `GZ_PARTITION=claude_fh`; her
koşu taze sim, RTF 0,998–1,000; betikler, ham sonuçlar ve rapor `~/Desktop/Follow/3_m06_Simulasyon/Deneme/hiz_siniri/`)
- A/B (ayar başına 2 koşu): Follow Target 17 m'den girişte PX4 varsayılanıyla en çok 10,2 m/s, 8,5 m/s², 43,6°,
  152°/s; 5 m/s + 30° ile 5,4 m/s, 5,4 m/s², 28,9°, 103°/s; insanın en az yarısı görüntüde %72,8 → %74,7, insana en
  yakın 3,5 → 4,6 m. `MPC_ACC_HOR`/`_MAX`/`MPC_JERK_AUTO` değişince uçuş aynı (kaynak bulgusu ölçümle doğrulandı).
  Kurt'un modu (`AF_VEL_MAX 5`) sınırlarla aynı uçuyor; 25° kayıp frenini yumuşatıyor ama insan drona koşarken iki
  koşuda da kaybettirdi; `MC_ROLLRATE_MAX`/`MC_PITCHRATE_MAX` 90 fren açısal hızını %12–18 düşürdü. Kayıp freni
  Kurt'un kodunda basamak (sözlü öneri raporda).
- Kamera açısı (seçilen sınırlarla; Follow Target `FLW_TGT_DST` = 14,4 / 11,9 / 9,9 / 8,3 m, Kurt'un modu
  `AF_TRK_ANG` = açı; Follow Target 2, Kurt'un modu 3 koşu):
  - Follow Target (açı küçüldükçe insan görüntüde daha çok, dron insandan daha uzak): insanın en az yarısı
    görüntüde 30° %80,9, 35° %74,4, 40° %71,4, 45° %67,0; insana en yakın (yerde) 8,1 / 5,1 / 3,1 / 1,4 m; insanın
    görüntüdeki boyu (ortanca) 173 / 188 / 194 / 202 px. İki koşu arası fark ≤ 1 puan.
  - Kurt'un modu (ground truth yön): Hold'a düşüş 30° 3/3 (üçü de slalomda), 35° 1/3, 40° 2/3 ("geri"de), 45° 3/3;
    hepsi insan drona koşarken: dron yön değiştirirken burnunu kaldırıyor, insan görüntünün altından çıkıyor,
    KAYIP_BEKLE'de dron duruyor, 1 sn sonra Hold (kök neden kayıp freni). Uzaklık hatası |%95| 35–40°'ta en küçük
    (5,1–5,4 m); insan 159 / 173 / 183 / 185 px; insana en yakın, Hold'dan hemen önce 2,6 (35°), 2,8 (40°), 0,9 m (45°).
  - Denetimler: kameranın eğimi her koşuda ground truth'tan 30,00 / 35,00 / 40,00 / 45,00°; Python tarafı açıyı
    Gazebo'dan okuyor (kodda sabit değil). 30.11'deki Follow Target koşuları asıl derlemenin yeni ikilisiyle (PX4
    kaynağı aynı, md5 git hash'i yüzünden farklı): aynı açıda eski ↔ yeni %74,9 ↔ %73,9.
- Önerilen açı: 35° (bugünkü model, değişiklik yok), yedek 40°: Kurt'un modunda en az Hold (30° bu kodla
  sistematik kötü), Follow Target'ta insana en az 5,1 m (40°: 3,1, 45°: 1,4), kadraj 30°'den sonra en iyisi. 3 koşuyla
  35° ↔ 40° farkı anlamlı değil; eşitlikte bugünkü açı kalır (model, airframe, ölçümler, Vision'ın varsayımları).
  Simde olmayanlar (gökyüzü/pozlama, rüzgârda sabit eğim, algılama modelinin bakış açısı) raporda söz olarak.

**Açık**
- Gerçek dron için hız/eğim önerisi (ilk uçuşlarda `MPC_XY_VEL_MAX` 3–4, `MPC_TILTMAX_AIR` 25–30; geofence) ve Kurt'un
  freni: Hüseyin ve Kurt'un kararı (rapordaki mesaj taslakları).
- Kalıcı bir kamera açısı seçeneği (`INSAN_BOYU` gibi) yalnız öneri; model 35°'te kalıyor.

## Adım 56 — r2'nin bağımsız incelemesinin bulguları (29.11.2026)

**Neden.** r2 ajanı asıl daldaki Adım 52–54 kodunu (PX4 köprüsü, rv'nin bulgularının düzeltmeleri, kapalı kutular)
bağımsız inceledi (`~/Desktop/Follow/3_m06_Simulasyon/Deneme/inceleme_2911/rapor.md`, kanıt betikleri
`betikler/c1–c6b`): 1 yüksek, 1 orta, 7 düşük kesin bulgu. Bu adım onları düzeltir. (Adım 55 fh'nin, ayrı dalda:
`deney/m06-hiz-siniri`, yalnız airframe parametreleri.)

**Plan** (yerel dal `deney/m06-r2-duzeltme`, asıl dalın ucu `57f0b318b4`'ün üstünde; her bulgu: önce eski kodda kalan
test, sonra düzeltme; birbirine bağlı olmayanlar ayrı commit; arayüzün okuduğu mesajların biçimi (alan adları,
`status` değerleri, `reason`) değişmez)

| Bulgu | Düzeltme | Test |
|---|---|---|
| Y1 PX4 yeniden açılınca köprü eski PX4'ün değerlerini taze ve `running` gösteriyor | PX4'ün saati geri gidince köprünün o PX4'ten bildiği her şey silinir (son değerler, pencereler, metrikler, parametreler, son istek); tazelik iki yönlü (`0 ≤ t_sim − t ≤ 1 sim-sn`); Takip modu yalnız `auto_follow_status`'un son örneği 1 sim-sn'den gençken `running`, değilse `warning` + nedeni ve Kurt'un değerleri `null`. kp'nin dört koşulu (sıra, zaman, okuma, yol C) değişmez | r2'nin c2 / c2b senaryoları: Kurt'un modlu PX4 → modsuz PX4 (`warning`, `speed_sp` `null`, mod HEARTBEAT'ten); aynı ikili Hold'da ve disarmed (`speed_sp` `null`); yeniden başlamadan sonra STOP → ACCEPTED → START; akış susunca Takip modu `warning` |
| O1 Follow Target bitince de onun değerleri gösteriliyor | her konu son örneği 1 sim-sn'den gençken gösterilir; hiçbiri değilse `output.follow_target` `null` | Follow Target → Hold: 2 sn sonra `null`; Follow Target sürerken dolu |
| D3 akış dönünce metrik pencereleri siliniyor | köprünün pencereleri (iki saatten: akışın örnekleri ve MAVLink'in) geri giden zamanı sırasına koyar; silmek yalnız PX4 yeniden açılınca (Y1) | r2'nin c6b'si: 2 sn `vehicle_status`'suz, sonra HEARTBEAT'lerden eski damgalı örnek: pencere korunur ve sıralı |
| D4 `in_view_share` kutusuz kareleri atlıyor | boş kutu mesajı (insanın bir parçası kameranın arkasında) "görüntüde değil" sayılır | takip modunda boş kutu mesajlarıyla pay düşer |
| D1 `sim_rota --denetle` ile eklenti bazı satırlarda farklı karar veriyor | iki okuyucuda tek kural (gereksinim 15): satır yalnız `\n`'de biter (CRLF'nin `\r`'si satır sonunun parçası); dosya UTF-8 değilse Latin-1 okunur; komut kısmında (`#`'ten önce) boşluk ve sekme dışında görünmez ya da kontrol karakteri HATA, adıyla (ör. "U+00A0 bölünmez boşluk"); sayılar yalnız ASCII rakamla; sıfır olmayan ama 0'a yuvarlanan sayı (1e-400) HATA | ortak test dosyası `testler/rota_satirlari.json` (r2'nin 16 kenar satırı, Latin-1, sayı sınırları) iki okuyucuya da verilir: beklenen karar, satır numarası ve nedeni ikisinde de aynı |
| D2 boşluklu klasörden göreli yolla verilen rota: denetim geçiyor, eklenti yolu bölüyor | denetim eklentiye gidecek tam yolu da sınar: boşluk, tırnak, ters bölü varsa HATA + ne yapılmalı | `tmp_path / "a b" / "x.txt"` göreli yolla: HATA, gönderilmez |
| D5 reddedilen tek istekten sonra Rota kutusu `warning`'de kalıyor | ret, insanı hiçbir şey yürütmüyorsa bir sonraki isteğe ya da klavye komutuna kadar, bir rota ya da klavye sürüyorsa 10 sn `warning`; rota bitince, klavye komutunda ve başlayan istekte kalkar; hata `output.request`'te kalır. Karar `RotaDosyasi.hpp`'de (Gazebo'suz, g++ ile test edilir) | rota yürürken ret: 10 sn `warning`, sonra `running`; rota yokken ret: `warning`, süresiz; klavyeden ya da bitişten sonra uyarı yok |
| D6 README yol C'nin nedenini yanlış anlatıyor | PX4 kaynağına göre: köprünün STOP'u başka programın ULog akışını keser; yol C, PX4 START'ı iki kez kabul etmeyince ya da 10 sn veri vermeyince | belge |
| D7 `.post`'un portu 20 ve üstü örnekte başka örneğin offboard portuyla çakışıyor | PX4'ün dinlediği port 15560 + örnek: `px4-rc.mavlink`'in bütün portlarıyla 0–99 arası her örnekte ayrı; spec'teki söz düzeltilir | `test_komutlar.py`: 0–99 arası her örnek çiftinde `.post`'un iki portu `px4-rc.mavlink`'in portlarından ve birbirinden ayrı |

Kanıt: r2'nin betikleri (c1–c6b) düzeltilmiş kodla yeniden; kısa headless sim: köprü açıkken PX4 kapatılıp açılır
(kutular "veri yok"a düşer, yeni PX4'ün değerleriyle döner) ve Follow Target → Hold (`follow_target` `null`).
Rapor: `~/Desktop/Follow/3_m06_Simulasyon/Deneme/inceleme_2911/duzeltme_rapor.md`.

**Yapılanlar** (her bulgu: önce test, test eski kodda kaldı, sonra düzeltme; eski kodun çıktıları
`inceleme_2911/kanit_rf/ciktilar/*_eski_kod.txt`)
- Y1: 56b (`Live.forget`, tazelik ±1 sim-sn, Kurt'un konusu susunca `warning`; 4 test), 56g (PX4 yalnız son 3 sn'de
  ATTITUDE'u geldiyse canlı; sim 1'de bulundu; 1 test), 56n (PX4 konuşup saati gelmiyorken kutular hiçbir değer
  taşımaz; sim 2'de bulundu; 1 test).
- O1: 56c (`output.follow_target`'ta yalnız taze konular, hiçbiri değilse `null`; 2 test).
- D1: 56h (iki okuyucuda tek kural; ortak dosya `testler/rota_satirlari.json`, 40 durum, eski okuyucularla 25'i
  kaldı), 56l (reddedilen görünmez karakter iki okuyucuda da satırda `<U+XXXX>`; 1 test), 56m (`--help`'in rota
  listesi dosyayı denetimin okuyuşuyla okur; 1 test).
- D2 56i, D3 56d, D4 56f, D5 56j, D6 56k (belge), D7 56e (port 15560 + örnek); her biri birer ya da ikişer test.

**Benim tespitlerim ve kararlar**
- Y1'de tazelik `|t_sim − t| ≤ 1 sim-sn`, yukarıdaki plandaki ve r2'nin önerdiği `0 ≤ t_sim − t ≤ 1` değil: akışın bir
  örneği son ATTITUDE'tan biraz yeni olabilir (test). Yeniden başlama saatin geri gitmesiyle ayrıca yakalanır.
- Sahte PX4'te görünmeyen iki kalıntıyı gerçek sim gösterdi:
  - sim 1: PX4 #2'nin HEARTBEAT'i ilk ATTITUDE'undan 0,2 sn önce geldi, o mesajda kutular PX4 #1'in değerleriyle
    `warning` / `running` gösterdi (56g);
  - sim 2: aynı aralık 3,8 sn sürdü, kutular `no_data`'ydı ama `output`'larında PX4 #1'in `armed`'ı, modu ve
    istenen hızı vardı. Arayüzün pipeline kutuları bunları gri gösterir (`bridgeBox` değerleri durumdan bağımsız
    yazar). 56n: saat gelene dek değerlerin hangi PX4'ün olduğu bilinmez, mesaj boş bir `Live`'dan kurulur.
    `stopped` (duraklatılmış sim) son değerleri tutar, aynı PX4'ün saati sürerse değerler geri gelir.
- r2'nin c6 (a)'sı yeni kodda da dolu gösteriyor, çünkü betik sahte saati 0,2 sn ilerletip 20 sn'lik Hold'u bir anda
  veriyor: köprünün saatinde (30,2) Follow Target hâlâ sürüyor. Betiğin niyetine uyan c6c saati gerçekten ilerletiyor:
  eski kod 0,5 / 2 / 20 sn sonra dolu, yeni kod 0,5 sn sonra dolu (≤ 1 sn), 2 ve 20 sn sonra `null`.
- r2'nin c3'ü yeni kodda 1 FARKLI gösteriyor ("yalnız CR satır sonu"): betik Python'a dosyayı `Path.read_text` ile
  veriyor, evrensel satır sonları tek CR'yi satır sonu yapıyor. Komutun kendi okuyuşuyla (c3b) 0 / 16. r2'nin raporu
  eski kod için "16'nın 10'u" diyor; kendi çıktısında 11 FARKLI satır var.
- D5'te klavye de "insanı yürüten" sayıldı (kutu klavyede de `running`); süre 10 sn (gerçek zaman).
- D7'de "örnek < 20" sınırı yerine çakışmayan taban (15560): sınır unutulur.

**Ne görüldü** (kanıtlar `~/Desktop/Follow/3_m06_Simulasyon/Deneme/inceleme_2911/kanit_rf/`)
- r2'nin betikleri, eski kod (`57f0b318b4`) → yeni kod: c2 PX4 #2'de `running` AUTO FOLLOW armed `speed_sp 1.5` →
  `warning` "Kurt'un modu yok", Hold, disarmed, `speed_sp None`; c2b `speed_sp 1.5` → `None`; c3 11 / 16 FARKLI →
  1 (c3b: 0); c4 "HATA yok", eklenti başka dosya arar → HATA, gönderilmez; c6b pencere 65 → 1 / 67 → 68; c6c yukarıda;
  c1 (çözücü, `ulog_akisi.py` dalda değişmedi) r2'nin çıktısıyla aynı.
- Sim 2 (yalıtılmış, penceresiz: `GZ_PARTITION=claude_rf`, PX4 örnek 27; 30.11 01:12–01:17):
  - O1: Follow Target'ta 299 mesaj (konular kaydedicinin geç yeniden başlamasından sonra dolu); Hold'a geçince
    `estimator` ve `status` 0,9 sim-sn içinde çıktı, `target` konum paylaşımı sürdükçe kaldı; konum paylaşımı
    durunca `follow_target` 1,1 sn (duvar) sonra `null`, 2 sn'den sonra dolu mesaj 0.
  - Y1: PX4 #2'nin saati geldikten sonra 957 + 957 `running` / `warning` mesajında PX4 #1'in değeri 0. Önceki
    3,7 sn'deki 38 "saati bekleniyor" mesajının 38'i PX4 #1'in değerlerini taşıyordu → 56n.
  - D5 (istekler `gz topic` ile; `sim_rota` yanlış adı göndermez): rota yürürken ret 10,0 sn `warning`, sonra
    `running`; ret + klavye komutu: klavye komutunda kalktı; klavyedeyken ret 10,0 sn; kendi 3 sn'lik rotası
    yürürken ret: rota bitince `no_data` "rota yok". Hata her durumda `output.request`'te. Simin ilk isteği
    (`rf_yok_1`) eklentiye ulaşmadı (Gazebo günlüğünde yok): "hiçbir şey yürütmüyorken" durumu sim 3'te.
- Sim 3 (56n'den sonra; 30.11 01:26–01:28): kalkış (armed, havada), sonra:
  - D5: kendi 3 sn'lik rotası bitince (hiçbir şey yürütmüyor) ret 15,1 sn boyunca, bir sonraki isteğe dek `warning`;
    başlayan rota onu kapattı.
  - Y1: PX4 ve Gazebo kapat-aç. PX4 #2'nin "saati bekleniyor" mesajı (bu kez ~0,1 sn) hiçbir değer taşımadı. Saati
    geldikten sonra 268 + 268 `running` / `warning` mesajında PX4 #1'in değeri 0.
  - PX4 #1 kapanırken son HEARTBEAT'i son ATTITUDE'undan ~0,1 sn sonra geldi. Kutular bir mesaj boyunca
    "saati bekleniyor" (değersiz), sonra `stopped` (son değerlerle).
- Testler 585 (Adım 56: +56), 2'si atlanır (Kurt'un dosyaları yok); `ruff check`, `ruff format --check`,
  `shellcheck`, `test_eski_adlar.py`, eklentinin g++ testleri, `verify_pin.sh --worktree` (KILIT SAGLAM), `kur.sh`
  sahte HOME'la (eklenti derlendi): temiz.

**Açık**
- r2'nin "Testin sınamadığı" listesi: gerçek ULog'la kalıcı çözücü testi (`TEZ_AUTO_FOLLOW_ULOG` yoksa atlanır).
- `ozet`'in `FRAME_MATCH_S` 20 → 24 ms (r2: bulgu değil).
- Köprü ile `sim_kayit` farklı `--kok` ile açılırsa köprü kaydın ortasında kaydediciyi yeniden başlatabilir (r2:
  varsayılan olmayan seçenek).

## Adım 55 ve 56 asıl dalda (30.11.2026 ~01:52)

- Ahmet'in onayıyla: önce `deney/m06-r2-duzeltme` (Adım 56, `774a21d4ca`; asıl ucun üstünde) ileri sarıldı, sonra
  `deney/m06-hiz-siniri`'nin üç commit'i (Adım 55a–c; dalın tabanı `f7dfc6b52b`) sırayla `cherry-pick` edildi. Kodda
  çakışma yok; yalnız `tasks.md`'nin sonu çakıştı: sıra "Adım 53 ve 54 asıl dalda" → Adım 55 → Adım 56, iki bölüm de
  kaynak dallarındakiyle aynı. `tez/` dalların uçlarıyla aynı (Adım 56'nın kodu + Adım 55'in airframe'i).
- 585 test geçti, 2 atlandı; `verify_pin.sh --worktree`: KILIT SAGLAM; `kur.sh` (gerçek HOME): `.post` tanıtıldı,
  `insan_hareket` derlendi; `make px4_sitl`: derlemedeki airframe'de `MPC_XY_VEL_MAX 5`, `MPC_TILTMAX_AIR 30`,
  `MPC_VEL_MANUAL 5`; `sim_kur --denetle`: 14 ✓, 0 uyarı, 0 HATA.
- Simi açık olan kullanıcı: köprünün portu değişti (Adım 56e: 15560 + örnek), sim yeniden açılmalı. Önceden elle
  `param set` edilmiş hız/eğim değerleri airframe'in `set-default`'unu ezer (gerekirse `param reset`; Adım 55 rapor §7).

## Adım 58 — `af_los.csv`'ye `kare_no` (30.11.2026)

(Adım 57 başka bir dalda: kamera yayınının kasması.)

- **Neden:** Vision zinciri (m12, Görev grubu 25, r3 D6; yerel kopyada `649fc81`) `af_los.csv`'nin en sonuna `kare_no`
  ekledi: aynı sim zamanlı karelerin kararları Vision'ın kendi ölçümünde birbirine karışıyordu. m06'nın sütun listesinde
  (`deneme_klasoru.py` `LOS_COLUMNS`) ve dosya sözleşmesinde (spec, Varsayımlar) bu sütun yoktu.
- **m06'nın hesabı değişmez:** `ozet.los_metrics` her kararı karenin sim zamanındaki ground truth ile karşılaştırır, aynı
  zamanlı karelerde bu değer de aynıdır; sütunlar adlarıyla okunur. Sütunu olmayan eski kayıtlar da okunur.
- **Yapılacak:** 58a spec ve bu bölüm; 58b `LOS_COLUMNS`, örnek deneme ve test (sütun listesi dosyayla aynı; sütunsuz eski
  kayıt aynı sayıları verir; test eski listeyle kalmalı).
- **Yapıldı (30.11):** 58a `dab4fe1c4c`, 58b `7e1507a6e5`. Yeni test eski listeyle kaldı (dosyada `kare_no` var, listede
  yok), yeni listeyle geçti; `kare_no`'suz kayıt aynı `af_los` sayılarını verdi. Hepsi: 586 geçti, 2 atlandı; ruff temiz;
  `verify_pin.sh --worktree`: KILIT SAGLAM. Gerçek bir deneme kaydıyla denenmedi (örnek denemeyle sınandı).
- **Açık:** sözleşmenin kesin hâli ortak spec m05'te yazılacak; `kare_no` oraya da girmeli.

## Adım 58 asıl dalda (30.11.2026 ~21:34)

- Ahmet'in onayıyla `deney/m06-los-kare-no` (`7d0641e199`; asıl ucun, `3cae703f94`'ün üstünde) ileri sarıldı; dosyalar
  dalın ucuyla aynı. Asıl klasörde 586 test geçti, 2 atlandı; `verify_pin.sh --worktree`: KILIT SAGLAM.
- `kur.sh` ve derleme gerekmez (yalnız Python sütun listesi, testler ve belge); sim ve uçuş davranışı değişmez.

## Adım 59 — Gazebo'yu dinleyen üç betik kapanırken çökmesin (01.12.2026)

(Adım 57 başka bir dalda: kamera yayınının kasması.)

- **Sorun:** `sim_kutu_paylas` Ctrl+C ile kapanırken son satırı ("Kutu yayını durdu: …") yazdıktan sonra SIGABRT ile
  çöktü: "terminate called without an active exception" (çıkış kodu 134). Gerçek simde iki kez görüldü (01.12 06:09
  ve 20:36, ikisi de `kutu_paylas`; oran değil).
- **Neden:** Python kapanırken gz-transport'un kendi iş parçacığı bir geri çağrının içinde olabiliyor; Python bu
  iş parçacığını C++'ın `std::terminate` çağıracağı biçimde bitiriyor. Aynı sorun `kamera_karesi.py`'de görülmüştü;
  orada, `gercek_degerler.py`, `kamera_kaydi.py`, `kayit.py` ve `px4_kopru.py`'de çıkış `os._exit(code)` ile
  yapılıyordu. `kutu_paylas.py`, `konum_paylas.py`, `yon_paylas.py`'de yapılmıyordu.
- **Yapılan (59a, `46987ce6cc`):** üç betik `sim_ortak.run_script(main)` ile çalışır ve öbür beşi gibi `os._exit`
  ile çıkar. Önce son ileti (`status: off`) için 0,3 sn beklenir (`kayit.py`'deki bekleme), ekrana yazılanlar
  diske/terminale yazılır, çıkış kodu korunur (hata olursa 1, beklenmeyen Ctrl+C'de 130; hata metni yine yazılır).
  Kapanışta ikinci bir Ctrl+C bu adımları kesmez. Ahmet'in gördüğü kapanış satırları aynı; kapanış 0,02–0,06 sn
  yerine ~0,31 sn sürer.
- **Test:** `testler/test_kapanis.py` (gz yok, 12 test): Ctrl+C'de ve hatada kapanış `os._exit` ile biter, önce
  bekleme ve yazma yapılır, çıkış kodu korunur; `tez/sim`'de gz düğümü açan her betik `run_script(main)` ya da
  `os._exit(code)` ile biter (yeni betik eklenirse de). Yeni test eski kodda 12/12 kaldı, yeni kodda geçti.
- **Ölçüm (simsiz, yalıtılmış `GZ_PARTITION=claude_ck`; küçük bir gz yayıncısı poz, kamera, saat ve boy konularını
  yayınlar; konum ve yön için PX4'süz ve sahte MAVLink heartbeat'li iki durum; her durumda 20 deneme, Ctrl+C ile
  kapanış; çekirdek dökümü kapalı, `/var/crash` ve `apport.log` her koşudan sonra aynı):**

  | Kod | Yayın sıklığı | Deneme | SIGABRT |
  |---|---|---|---|
  | eski | gerçek (poz 50, kamera 30, saat 250 /sn) | 101 | 0 |
  | eski | ×10 (poz 500, kamera 300, saat 2500 /sn) | 100 | 2 (`konum_paylas` ve `yon_paylas`, ikisi heartbeat'li) |
  | yeni | gerçek | 100 | 0 |
  | yeni | ×10 | 100 | 0 |

  Çöken iki denemenin son satırları gerçek simdekiyle aynı ("… durdu." + "terminate called without an active
  exception"). Son `status: off` iletisi yayıncının günlüğünde her `kutu` / `konum` denemesinde var (eski ve yeni).
  Ayrıntı ve koşu dosyaları: `Follow/3_m06_Simulasyon/Deneme/kapanis_cokmesi/`.
- **Tarama:** `tez/sim`'de gz düğümü açan 8 betik var; 8'i de artık `os._exit` ile çıkıyor. Vision zinciri
  (`ana.py`) zaten `os._exit` kullanıyor (yalnız okundu).
- Testler 598 geçti (586 + 12), 2 atlandı; `ruff check`, `ruff format --check` temiz; `verify_pin.sh --worktree`:
  KILIT SAGLAM. Dal `deney/m06-kapanis-cokmesi` (`976aedf158`'in üstünde); asıl dala alınmadı.
- **Açık:** düzeltmeden sonra gerçek simde kapanış denenmedi (çökme gerçek simde seyrek; oran ölçülmedi).

## Adım 59 asıl dalda (01.12.2026 ~21:06)

- Ahmet'in onayıyla ("rapor gelince al") `deney/m06-kapanis-cokmesi` (`0a16c3bf55`; asıl ucun, `976aedf158`'in üstünde)
  ileri sarıldı; dosyalar dalın ucuyla aynı. Asıl klasörde 598 test geçti, 2 atlandı; `verify_pin.sh --worktree`:
  KILIT SAGLAM.
- `kur.sh` ve derleme gerekmez (yalnız Python, testler ve belge): kısa komutlar asıl klasördeki betikleri çalıştırır,
  değişiklik hemen geçerli. Sim ve uçuş davranışı değişmez; yalnız üç betiğin kapanışı ~0,3 sn uzar.

## Adım 60 — `karsilastir`'ın kararı ve raporun ilk sayfası (01.12.2026; kr)

- **Sorun:** `verdict()` yalnız "insanın en az yarısı görüntüde"nin en büyüğüne bakıyordu. 01.12'nin uçtan uca kayıtlarında
  A (Follow Target, rota 163,9 sn, hiç kopmadı, %75,9) ile C (AUTO FOLLOW + AF_K_FF 1, 100,1 sn kaydedildi, 80,7. sn'de koptu,
  %77,9) karşılaştırılınca "Daha iyi: C" dedi. İlk sayfada uzun deneme adlarının başlıkları binişiyor, "Farklı ayarlar" sütunu
  uzun yollarla sayfayı dolduruyordu.
- **60a (`6cdb007ffb`):** karar, hepsinin kaydettiği ortak kısımda (rotanın ilk *T* sn'si) sırayla: takip moduna girdi mi →
  kopmadı mı → hepsi koptuysa daha geç kopan → insanın en az yarısı görüntüde. Cümle kısmı ve süresini yazar; kalın işaret
  yalnız kararın ayıramadığı denemeler arasında. Hiçbiri takibe girmediyse ya da rotalar farklıysa "Karar yok"; her şeyde
  eşitse "Fark yok"; üç denemede "Sıra: …" ve gerekirse ikili karşılaştırma önerisi. Eşik yok, `ozet`'in ölçümleri aynı.
  6 yeni test eski kodda kaldı.
- **60b (`13189d0df9`):** uzun adlar `_`'den sonra kırılır, txt sütunları ada göre geniş; ayarlar iki tablonun altında ayrı
  bir tabloda (kısa adlar), programların tam yolları ve komut satırları ayrı küçük bir listede (eksiksiz). 2 yeni test.
- **Gerçek kayıtlarla (kopyalar, birer koşu):** A–C artık A (ilk 100,1 sn'de C koptu, A kopmadı), A–B A, B–C C, A–B–C C (ortak
  kısım ilk 50,3 sn; ayrıca "karsilastir A C" önerisi, o da A). Eski ↔ yeni ilk sayfalar:
  `Follow/3_m06_Simulasyon/Deneme/karsilastirma_karari/{1..4}_ilk_sayfa_eski_yeni_*.jpg`.
- **Not:** kr'nin denemesinde `TMPDIR` uzun bir yola verilince Chrome'un soket yolu 108 karakteri aştı ve Chrome SIGABRT ile
  çöktü (Ubuntu'nun hata penceresi çıktı); `karsilastir`'ın kodundan değil, normal ortamda `TMPDIR` kısa.

## Adım 61 — zincirin preset adı karta (01.12.2026; ana oturum, ua'nın ENGEL 2'si)

- **Sorun:** Vision zinciri deneme klasörüne `tarif.yaml`'ı çalışan ayarlar `tarif` altında, blokların dosyası ve sha256'sı
  `bloklar` altında olacak biçimde yazıyor (Vision `src/vision/zincir/ana.py`, `tarif_kaydi`). `merge_recipe` tahmin edilen düz
  biçimi okuyordu: kartın `bloklar.vision_zinciri.tarif` alanına preset adı yerine bütün `tarif` sözlüğü yazıldı. Arayüzün
  Kayıtlar'ında "Yön kaynağı · model" "—" oldu (arayüz ad bekliyor; ua `9576b3a` ile sözlükten adı okutuyor), Vision'ın
  kayıttan yeniden çalıştırması preset'i adıyla bulamadı.
- **61a (`0f2e4330a8`):** `merge_recipe` iç içe biçimi okur (düz biçim de okunur): ad `tarif.ad`, model dosyası ve sha256
  zincirin açtığı dosyadan (`bloklar.algilayici`), güven eşiği preset'ten. `ozet.txt`'ye zincir kullanıldıysa "Vision zinciri:
  <preset>   model: <dosya adı>   güven eşiği: <değer>" satırı (61'den önceki kartlarda sözlüğün içindeki ad okunur). "Yön
  kaynağı" değişmedi (shadow mode'da zincir PX4'e yön göndermez). 3 yeni test eski kodda kaldı.


## Adım 60 ve 61 asıl dalda (01.12.2026 ~21:37)

- Ahmet'in onayıyla ("İkisini de al") `deney/m06-karsilastirma-karari`'nın iki commit'i (`a7b3471c51`, `3a071d9fe3`; `976aedf158`'den
  çıkmıştı) ve `deney/m06-tarif-adi`'nın `f17633dc3f`'i asıl dalın ucuna (`b8583ae64b`) cherry-pick ile alındı: `6cdb007ffb`,
  `13189d0df9`, `0f2e4330a8`. Çakışma yok. Asıl klasörde 609 test geçti, 2 atlandı (598 + 8 + 3); `ruff format --check` ve
  `ruff check` temiz; `verify_pin.sh --worktree`: KILIT SAGLAM.
- `kur.sh` ve derleme gerekmez (yalnız Python, testler ve belge).

## Adım 62 — köprü PX4'ün mod listesini ister (01.12.2026; mk, ua'nın ENGEL 1'inin kökü)

- **Sorun:** arayüz QGC'den sonra açılınca (ya da yeniden açılınca) PX4'ün mod listesi gelmiyordu: Mod ▾'da AUTO FOLLOW
  seçilemiyor, uçuş modu "Dış mod 1" görünüyordu (PX4 v1.17 listeyi yalnız isteyene yollar; istek QGC'den bağlanırken gider).
- **62a (`75b35a1d38`; deney dalında `4a35fdb2fa`):** köprü kendi bağlantısından listeyi ister ve Dron mesajının
  `output.available_modes`'una koyar (spec gereksinim 14). Var olan alanlar ve iletiler aynı. 10 yeni test eski kodda kaldı.
  Arayüz tarafı Vision `a33d4c8` (QGC'nin listesi yoksa köprününkini kullanır; yalnız sim).
- **Gerçek sim (PX4 37, penceresiz, tek koşu):** eski köprüyle QGC'den sonra açılan arayüzde mod sayısı 0; yeni köprüyle 26 mod,
  AUTO FOLLOW menüden seçildi, 789 ms'de PX4 `nav_state` 23, arayüzde adı AUTO FOLLOW. Rapor: `Follow/3_m06_Simulasyon/Deneme/kopru_modlar/`.
- **Sınır:** gerçek uçuşta köprü yok; QGC'den sonra açılan arayüze liste yine gelmez, çare QGC'yi kapatıp açmak (arayüzün notu).

- **Asıl dalda (01.12 ~22:05):** Ahmet'in onayıyla ("Al") cherry-pick; asıl klasörde 619 test geçti, 2 atlandı (609 + 10); ruff temiz;
  `verify_pin.sh --worktree`: KILIT SAGLAM. `kur.sh` ve derleme gerekmez (yalnız Python, test ve belge).

## Adım 60c — `karsilastir`'ın r10 bulguları (01.12.2026; kc)

- **Sorun (bağımsız inceleme r10 O1–O3, D1; sr'nin gerçek simli kosu2'si):** rota öncesindeki bir kopuş kararı değiştiriyordu (O1);
  rotadan önce elle takipten çıkarılan deneme kazanabiliyordu (O2); bölümsüz rotada karşılaştırma çöküyordu (O3; `zaman.png`'deki
  `zip(strict=True)` yüzünden Adım 45d'den beri, Adım 60'tan önce de: r10'un "gerileme" sözü doğru değil); 0,02 s farklı iki tam
  kayıt "farklı uzunluklar" sayılıyordu (D1); rota kayıt sırasında başa sarılınca karşılaştırma çöküyordu (sr kosu2).
- **Commit'ler (asıl dalda):** `82823c92f0` test üreticisi (`ornek_deneme`: `events`, `route`, `sections`); `4467177616` O1 + O2: karar
  yalnız [0, T]'ye bakar (`followed()`); `155da64497` O3: `plot_time`, `part_text`, "en zayıf bölüm"; `d64f1b620e` D1: bir satır
  (`ROW_S`, var olan sabit); `b0ddbd4a32` sr kosu2: test ve "(bölüm dışında)". 5 yeni test, beşi de eski kodda kaldı.
- Karar kuralı ve `ozet` ölçümleri aynı; yeni eşik yok. Gerçek kayıtlar: A–C, A–B, B–C ve A–B–C'nin `karsilastirma.txt`'si Adım
  60'takiyle bayt bayt aynı (A, A, C, C). Rapor: `Follow/3_m06_Simulasyon/Deneme/karsilastir_duzeltme/`.
- Bilgi: rota yürütülmeden kaydedilen denemenin özeti yazılmaz (tasarım gereği: `ozet` "rota yok … sim_rota ile rota yürütün" der).

- **Asıl dalda (01.12 ~22:46):** Ahmet'in onayıyla ("Al") beş commit cherry-pick edildi (`cb458d087a`'nın üstüne); asıl klasörde 624 test
  geçti, 2 atlandı (619 + 5); ruff temiz; `verify_pin.sh --worktree`: KILIT SAGLAM. `kur.sh` ve derleme gerekmez.

## Adım 61a (04.12) — `ozet` kayıttan sonraki zincir satırlarını saymıyor (04.12.2026; zny'nin bulgusu, zfx)

- Not: 01.12'deki "Adım 61a" (preset adı) başka iştir; bu bölüm ve 61b 04.12'nin commit'leridir.
- **Sorun:** kayıt bitince zincir eski deneme klasörüne yazmayı sürdürüyor; `karsilastir` özeti yeniden yazınca sayılar büyüyordu
  (b'de gönderilen AF_LOS ilk özette 569, yeniden yazılınca 1264; shadow koşan ft'de 0 yerine 278).
- **Commit'ler:** `46b6b5c2d5` testler; `90895f6117` düzeltme (`ozet.py`, `in_record`). 5 yeni test durumu, 4'ü eski kodda kaldı;
  beşincisi fazla kesmeye karşı koruma.
- **Kaydın sonu:** ground truth'un son satırı (kartın bitiş saati 0,35–0,50 s erken; ona göre kesmek eşleşen kareleri atardı).
- **Gerçek denemeler (b, c, res ft, res af, Ahmet'in c'si; kopyalar):** kopma, görüntü yüzdesi, yakalama, yön farkı aynı; b'de gönderilen AF_LOS
  1264 → 562, ft'de 278 → 0.
- 628 test geçti, 2 atlandı, 1 kaldı (o klasörde eksik dosya; birleşik hâlde 650 / 0 / 0).
- **Gerçek simde denendi:** zgd'nin üç kaydında fazla 49, 51, 53 satır sayılmadı, yeniden özetlenince 0 fark. pr2'nin tam rota kaydında 5353
  satırın 5303'ü (kayıttan sonra 51 satır var; biri 0,02 s'lik payın içinde), AUTO FOLLOW kaydında (C) 1622 satırın 1569'u sayıldı. Sim kayıt
  sürerken kapanırsa ilk özet 7–8 (z7) ve 22–23 (y1) satır
  eksik: zincir dosyaya saniyede bir yazar; yeniden özetlenince düzelir (zgd K3).
- Dört eski kayıtta (apb) yalnız algılama ve AF_LOS satırları değişti (gönderilen: ft_deneme 670 → 444, ft_once_kayit 1311 → 1011); görüntü
  yüzdeleri aynı.
- **Açık (KÜÇÜK, zgd K4, K7):** özet, gönderim denetiminin reddettiği karar sayısını söylemiyor (active'de "555 karar, 0 gönderildi"
  görünür); sim kayıt
  sürerken kapanırsa `olaylar.txt`'ye giren "kayıt klasörü değişti" satırının saati `nan`.
- **Denenmedi:** 1000 ms gecikmeli kayıt.
  Rapor: `Follow/3_m06_Simulasyon/Deneme/ozet_kayit_sonu_0412/`; inceleme r13: girebilir.

## Adım 61b (04.12) — `karsilastir` tek satırlık bölümde durmuyor (04.12.2026; prv'nin ORTA 2'si, kar)

- **Sorun:** bir bölümde tek satır kayıt varsa `KeyError: 'en_az_yarisi_goruntude_yuzde'` ile duruyor, rapor çıkmıyordu. Aynı hata
  beş yerde vardı (bölüm grafiği, "en zayıf bölüm", kısmın adı, "Uzaklık %5–%95", kararın nedeni).
- **Commit'ler:** `52bc3b8668` testler; `b7e2f7ede8` düzeltme (`karsilastir.py`). 18 yeni test durumu; 17'si eski kodda `KeyError` ile
  kaldı. Sağlam 6 karşılaştırmanın 36 dosyası eskisiyle birebir aynı.
- **Ayrı iş (`c66a7d30ee`):** özette saat sınırı 1 → 2 saniye (r13 Z-a): zincir gecikme ayarı en çok 1000 ms ve yüklü bilgisayarda satır 1
  saniyeyi geçebilir;
  eski sınır kalan bütün satırları atardı. 1 yeni test. Zincir dosyası olan 36 eski kayıtta 1 ve 2 saniye aynı.
- `b8b7101d5a`: yalnız yorum satırı, ruff'ın 120 karakter sınırı için.
- Kendi klasöründe 647 geçti, 2 atlandı, 1 kaldı (eksik dosya). Birleşik dalda (`9414c8f739`, eksik `server.config` kopyalanarak) **650
  geçti, 0 atlandı, 0 kaldı**.
- Eski kayıtlar (apb): b / c çiftinin kararı aynı; eski kodun `KeyError` ile durduğu ft çifti artık rapor veriyor.
- `verify_pin`: bilinen 15 PX4 dosyası ve indirilmemiş submodule'ler; yeni hata yok (apb).
- Arayüzün Karşılaştır düğmesiyle iki, terminalden dört karşılaştırma: altısı da bitti, `KeyError` yok; html, pdf ve yan yana video üretildi (zgd).
- **Açık:** kayıt eski rotanın sonunda başladıysa "Daha iyi" kararı yanıltabilir (kar ORTA 1); r13'ün "gecikme + her N" maddesi (yapılmadı).
  Küçük (r16): üç denemede sonuç, biri ölçülemezse denemelerin sırasına bağlı olabilir.
  **Denenmedi:** tek satırlık bölümü olan yeni kayıt gerçek simde, o kayıtla yan yana video, 1000 ms gecikmeli gerçek kayıt. Rapor:
  `Follow/3_m06_Simulasyon/Deneme/karsilastir_tek_ornek_0412/`; inceleme r16: beş commit de girebilir (ENGEL yok; r16 `b8b7101d5a`'yı
  görmedi, o yalnız yorum).

### 06.12.2026 — Takip modu kartı bütün AF_ parametrelerini kendiliğinden gösterir
- [x] Takip modu kartı Kurt'un BÜTÜN AF_ parametrelerini kendiliğinden gösterir: `tez/sim/bloklar/takip_modu.yaml`'da auto_follow seçeneğine `param_prefix: AF_`; köprü (`px4_kopru.CardParameters`, `Live.settings`) önce yaml'daki adları kendi sırasıyla, sonra PX4'ün ULog'unda bu önekle başlayan öbürlerini adına göre verir (AF_ENABLE ve Kurt'un ekleyeceği yeni parametre satırsız gelir); `params` satırları isteğe bağlı Türkçe ek; şema testi param_prefix'i denetler, AF_ENABLE istisnası kalktı. (kartaf, 06.12; commit'ler d6664aca00, 56aa61486d; tez/sim pytest 687 geçti, 1 ilgisiz kaldı: submodule yok)

### 06.12.2026 — gz-transport kuyruk sınırı (hwm, ram_0612'nin kalıcı düzeltmesi)
- [x] gz-transport'un kuyrukları (`GZ_TRANSPORT_SNDHWM`, `GZ_TRANSPORT_RCVHWM`) kullanıcı kendisi koymadıysa 50 ileti: `sim_ortak` içe aktarılınca (bütün `tez/sim` betikleri ilk `Node()`'dan önce onu içe aktarır) ve airframe `22001_gz_x500_kamera_35` (PX4'ün rcS'i onu `gz sim`'den önce aynı sh'de okur: arayüzsüz `make px4_sitl gz_x500_kamera_35_duz_alan` yolunda da gz sunucusu ve penceresi alır; PX4 dosyasına dokunulmaz). Neden: varsayılan 1000 ileti × 6,2 MB'lık 1080p kare; yetişemeyen tek abone belleği ~1 dk'da 13 GiB'e çıkardı (`Follow/3_m06_Simulasyon/Deneme/ram_0612/rapor.md`). (hwm, 06.12; ölçüm: `Follow/3_m06_Simulasyon/Deneme/hwm_0612/rapor.md`: arayüzün açtığı gibi açılan 11 dk'lık başsız oturumda PX4 ve gz sunucusu 50/50, bellek düz (gz sunucusu 841→842 MB), PX4'te uçuş boyunca EKF/zaman aşımı/lockstep/gz_bridge uyarısı yok, takip eski oturumla aynı; yavaş abone: bizim betik 339 MB + gz sunucusu ~980 MB (önce 5 GB + 4,8 GB), makine en çok 4,97 GiB; commit'ler 6d915ab8c8, 3a428dd96f; tez/sim pytest 693 geçti)

### 06.12.2026 — Kayıt sırasında değişen PX4 ayarı ve geri gitmeyen rota yüzdesi (kayit_ayar_0612)
- [x] Kayıt sırasında değişen PX4 ayarı `deneme.yaml`'a girer: `bloklar.takipci.parametre_degisimleri: [{t_sim, ad, eski, yeni}]` (bütün ULog'lardan, sırasıyla; SITL'in kendi koyduğu ayarlar hariç; ULog okunamazsa `null`). `px4_parametreleri` ve `varsayilandan_farkli` eskisi gibi rota başındaki değerler. `ozet`: `ozet.json` → `rota.px4_ayari: {etiket, degisti, degisimler: [{t_rota_s, ad, eski, yeni}]}` (yalnız rota sırasındakiler; bu özellikten önceki kartlarda `olaylar.txt`'nin "parametre: AD = değer" olaylarından), `ozet.txt`'de "PX4 ayarı (rotada): …" ve özetin AF_/FLW_ değeriyle yaptığı hesaplar rota başındaki değeri kullandığı notu. `karsilastir`: rota sırasında ayarı değişen deneme → "Karar yok: PX4 ayarı rota sırasında değişti (ad: AF_X 0,5 → 1)"; ayar tablosunda "PX4 ayarı (rotada)" satırı (insanın hızı değişen denemeyle aynı yol: o deneme tek bir ayarın sınavı değil).
- [x] Rotanın yüzdesi geri gitmez ve hız değişince sıçramaz (InsanHareket, `RotaDosyasi.hpp` `RoutePercentShown`): hız değiştiği anda gösterilen yüzde tutulur, yalnız rotanın kalanı yeni hızla yeniden tartılır (gösterilen = o anki + (100 − o anki) × kalanın biten payı); gösterilen yüzde hiç azalmaz; yeni rota baştan başlar.
- Bitti (07.12, kayit_ayar_0612; commit'ler c5a8fed034 önce testler, 198d69c88f kart/ozet/karsilastir, 936d3b4c2b eklenti yüzdesi): pytest 706 geçti (1 ilgisiz: worktree'de server.config yok), ruff temiz, eklenti 0 uyarı. Başsız sim koşusu: kart `parametre_degisimleri`'ni yazdı, ozet "PX4 ayarı (rotada): değişti: AF_K_DIST 0,5 → 1" dedi, karsilastir "Karar yok" dedi; eski kartta değişikliği `olaylar.txt`'ten buldu. Rota yüzdesi hız değişince geri gitmedi (taban: 17→16, 51→46; dal: 17→17, 51→51). Rapor `Follow/3_m06_Simulasyon/Deneme/kayit_ayar_0612/rapor.md`.

### 07.12.2026 — karsilastir'ın iki küçük kusuru (kucuk_0712)
- [x] Hız ve PX4 ayarı rotada birlikte değişince "Karar yok" cümlesi ikisini de söyler: "rota sırasında insanın hızı değişti (…) ve PX4 ayarı değişti (…)". Biri değişince cümleler eskisi gibi.
- [x] "Geri, Geri yarım": rota dosyası (ileri, geri) ve eklenti doğruydu. ozet yalnız takip_testi'nin bölüm adlarını ölçüyordu: kendi rotanın `ileri`si atlanıyor, `geri`si ölçülüyordu. Artık bilmediği bölümü olan rota yalnız bütün olarak ölçülüyor (model_testi gibi; `ozet.measured_sections`). Tek bölümde biten kısım "X yarım" yazılıyor ("X, X yarım" değil). takip_testi'nin bölümleri, adları ve numaraları değişmedi.
- Bitti (07.12, kucuk_0712): pytest 713 geçti, 1 kaldı (ilgisiz: worktree'de server.config yok). Eski kodda yeni 7 testin 5'i kaldı. ruff temiz. kayit_ayar_0612'nin gerçek kayıtlarında karsilastir "Dayanak: rotanın ilk 44,1 saniyesi, hepsinin kaydettiği kısım." ve "Karar yok: rota sırasında insanın hızı değişti (hiz) ve PX4 ayarı değişti (ayar: AF_K_DIST 0,5 → 1)." yazdı. Commit'ler `cbc7b6b386`, `651af8b4a6`, `b10015a67a`.

### 07.12.2026 — Yavaş yürüyüşte ayak kayması (ayak_0712)
- [x] Yavaş yürüyüşte basan ayağın kayması giderildi (07.12, ayak_0712): bacaklar yürürken katedilen yol kadar oynuyor (`InsanAdim.hpp` `LegSpeed`). Alt tempo 0,6 m/s yalnız yerinde dönüşte, duruşun son adımında ve yavaşken keskin dönüşte kalıyor. Sabit yan kamerayla ölçüldü: 0,3 m/s'de 0,1 s'de −8 → 0 px, 0,45 m/s'de −4 → 0 px; 0,6 ve 1,4 m/s değişmedi; yerinde dönüş aynı, duruş 0,84 → 0,92 s. Test `test_insan_adimi.py` (eski kuralda 4/12 kırık). Commit'ler `e9159d4745`, `1aeca0750e`, `e4a57e6356`. Kalan: 0,3 m/s'de uzun ve yavaş adım (kısa adımlı animasyon gerekir).

### 08–12.12.2026 — Sim yardımcıları PX4 gidince kendileri durur (yardimci_0712 → yardimci_dur_0812)
- [x] **Yardımcılar PX4 gidince kendileri durur (yardimci_dur_0812, ORTA):** sim_px4_kopru, sim_kutu_paylas ve sim_konum_paylas'a --px4-gidince-dur SN eklendi (varsayılanı SIM_PX4_GIDINCE_DUR). Betik, kendi GZ_PARTITION'ındaki PX4'ü (köprü: kendi örneğini) bir kez gördükten sonra PX4 SN sn çalışmazsa Ctrl+C almış gibi durur: son satırı aynı, çıkış kodu 0. Seçenek verilmezse eskisi gibi yeni PX4'ü bekler. Önce 12 test (eski kodda kalıyordu), sonra kod (a9b00c370b, fc11611346). Sahte PX4 süreciyle uçtan uca denendi; gerçek simde 12.12'de denendi (aşağıda).
- [x] **PX4 gidince dur: gerçek simde doğrulandı (yardimci_dur_0812/gercek_sim, 12.12):** PX4 SITL + Gazebo (başsız, örnek 41/42, ayrı bölümler). Uçuşta (~5 dk, kalkış, Follow Target, iniş) hiçbir yardımcı kendiliğinden durmadı. PX4 Ctrl+C ya da SIGKILL ile gidince üçü 10,4–11,9 sn'de 0 koduyla, son satırlarıyla durdu. Seçeneksiz köprü "PX4 yeniden başladı" diyor. İki sim aynı anda: yalnız kapananınkiler durdu. Arayüzle: arayüz kapanıp sonra sim kapanınca kendileri durdu, arayüz açıkken önce onun Ctrl+C'si geldi. Küçük hata: kendi durması sürerken gelen Ctrl+C konum/kutu'yu 130 koduyla ve traceback'le bitiriyordu. Önce test (ef82b62c91), sonra düzeltme (dc48bc7d6e): durma kararıyla SIGINT ve SIGTERM yok sayılır. Kalan (KÜÇÜK, ayrı iş): köprü portu numaraya göre; aynı numaralı başka bir PX4 ~12 sn içinde açılırsa köprünün son LOGGING_STOP'u ona gider.

### 12–13.12.2026 — Blok kartlarının girdisi ve çıktısı (giris → giris2 canlı sim)
- [x] `test_bloklar.py` şeması: `input`/`output` anahtarları (giris, 12.12)
- [x] `test_blok_bicimi.py` (önce test: 67ce982906; eski kartlarda 11 test düşer)
- [x] 7 kartın girdi/çıktısı (fe337625cf)
- [ ] Kurt `auto_follow_status`'a alan ekler ya da adını değiştirirse Takip modu kartı. `test_blok_bicimi` bunu yakalar; düzeltme Kurt'un kodunda değil kartta yapılır.
- [x] Köprü: Takip modu girdisi yalnız AF_LOS gelirken; `los_timestamp` 0 ya da 1 sn'den eskiyse null (önce test 959a0cbf2f, düzeltme 593b5fd2f2).
- [x] Canlı simde doğrulandı (giris2 k4): gölge kipte ok 5 "yok", AUTO FOLLOW'da "geliyor", zincir durunca ~2 sn'de "AF_LOS almıyor".

### 15.12.2026 — İnsan modelinin kaynak notu
- [x] `models/insan/model.config`: `<author>` (Mingfei, Gazebo Fuel) (7a30b4a8cf)
- [x] pytest (kurulum denetimi dahil): 761 geçti, 1 kaldı (ilgisiz: çalışma kopyasında alt modül boş, server.config yok; birleşince ana kopyada geçti)

### 15.12.2026 — Kayıt, karşılaştırma ve gönderici düzeltmeleri
- [x] 1 Rotanın başına yürüyüş ve yeniden başlatılan rota (ozet, kayit, karsilastir): önce testler, sonra düzeltme; gerçek eski kayıtlarda önce / sonra — `2438f054cf`; 162 gerçek kaydın 148'i aynı, 7'si değişti
- [x] 2 Özet tablosu ham dosyanın üstüne yazmaz — `e18a745f65`
- [x] 3 Port denetimi: `sim_yon_paylas`, `sim_konum_paylas` — `1f27c38ea0`
- [x] 4 `cmd_yon` olayı — `b2b560be75`
- [x] 5 Okunamayan ULog, eksik ham dosya — `22e8fe543b`
- [x] 6 PDF zaman aşımı — `6f5332920f`
- [x] 7 Deneme adını bulma — `6a65baca25`
- [x] 8 Köprü: başka örneğin kaydı, uzun istek — `7ef80d466d`
- [x] 9 Saat başa dönünce kart — `1be5944a50`
- [x] 10 Baştaki yeniden başlatma (bağımsız inceleme, ORTA 1) — `c2a899b350`
- [x] 11 Ölçülmeyen koşudaki takip kaybı (ORTA 2) — `ebbc5fa924`
- [x] 12–14 Küçükler: ekranda aynı sayı = eşit, geç başlayan kayıt, yarım son satır, yürüyüşün karşılaştırmada söylenmesi, not metinleri, `cmd_yon` aboneliğinin testi — `09c3d876a6`, `1086d882ff`, `c90656eab8`; tam pytest: 850 geçti, 1 düştü (worktree'de boş submodule), ruff temiz
- [x] Bağımsız inceleme (ENGEL 0, ORTA 2, KÜÇÜK 8; ikisi ve altı küçük düzeltildi), birleştirme
- [ ] Gerçek simde kısa deneme: klavyeyle yürütme olayı, ikinci gönderici

### 15.12.2026 — Kurulum belgelerindeki eksikler
- [x] 1 VERSIONS.md: `libqt5svg5`, AMD ekran kartı
- [x] 2 TEZ_README.md: `requirements-lock.txt` adımı, sorun giderme satırları
- Denetim: ana kopyada `verify_pin` 15 dosyayı sayıyor, hepsi m15'in; `test_kurulum_denetimi` 19 geçti. `libqt5svg5` 5.15.13-1 kurulu makinede ikonlar var, eklenti gizlenince yok (temiz klon denemesi).

### 20.12.2026 — Blok kartlarında girdi/çıktı: verinin adı ve taşıyıcısı
- [x] 1 `test_blok_bicimi.py`: 6 yeni test (her uçta `signal` / `link`; okun iki ucunda aynı ad; uORB topic'i PX4 `msg/`'de; AF_LOS, FOLLOW_TARGET ve portlar `yon_paylas.py`, `konum_paylas.py`, `kayit.py`'de; gz topic'leri `sim_ortak` ve `gz_bridge`'de; Dron'un canlı alanları "ölçülen"). Okuyucu 40 karakter sınırını denetler. Eski kartta 6'sı düşer (`89c6f957a6`).
- [x] 2 Yedi kart: `signal`, `link`, `link_real` (Takip modu girdisi TELEM2, Dron ve Dünya ve insan ESC'ye PWM / DShot). Dron çıktısı motor komutları, canlı satırı ölçülen değerler. Ground truth girdisi `via` ile. Kod kanıtı rapor `2026-12-20-girdi-cikti-verisi/rapor.md` (`fd6c978b91`). Tam pytest 872 + bilinen 1 (boş submodule), ruff temiz.
- [x] Bağımsız inceleme (Vision tarafıyla birlikte, 21.12): Autopilot tarafında ENGEL / ORTA 0; iki küçük ek:
  - [x] Follow Target seçeneği kendi girdisini yazar (`options[].input`: FOLLOW_TARGET, UDP 14030; alan Vision spec'inde) (22.12; önce düşen test `a70420749e`, kart `2442cf3d6e`; pytest 875 + bilinen 1)
  - [ ] (ertelendi 22.12, Follow `Bekleyen_Isler.md` bölüm E) Konum kaynağı çıktısı "MAVLink 2, UDP 14030": pymavlink PX4'ün ilk mesajından sonra kendisi MAVLink 2'ye geçer; testteki MAVLink 1 varsayımı kalkar
