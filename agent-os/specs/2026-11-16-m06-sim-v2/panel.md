# m06 — Sim paneli: tasarım

Yol haritası maddesi: **m06**. Durum: **tasarım onaylı, kod yok** (22.11.2026). Bu dosya panelin ne olacağını
anlatır; yapım `tasks.md`'de adım adım ilerler ve her parça ayrı onaylanır.

Tasarımın çalışan örneği depoda değildir (tarayıcıda açılan tek sayfa, örnek veriyle): `~/Desktop/Follow/
3_m06_Simulasyon/Arayuz_Arastirmasi/tasarim/v10/panel.html`. Bu dosya ile örnek ayrışırsa bu dosya geçerlidir.

## Neden

- Repo sorumlusu takibe özel bir arayüz istedi; görüntünün sistemdeki yeri ve gecikmesi görülebilmeli.
- Simi kullanan kişi tek pencerede şunları yapabilmeli: dronun kamerasını izlemek, takibin sayılarını okumak, insanı
  bir rotada ya da klavyeyle yürütmek, denemeyi kaydedip özetini görmek.
- Panel QGroundControl'ün ve Gazebo penceresinin yerini almaz: kalkış ve uçuş modu QGroundControl'de, sahne
  Gazebo'da kalır. Panel kapalıyken simülasyon aynen çalışır.

## Ekran

Görünüm QGroundControl'ün koyu renklerini kullanır (zemin #222 / #282828 / #333, vurgu #3A9BDC, iyi #00e04b,
uyarı #de8500, kötü #f32836), yazı tipi Ubuntu. Ekrandaki bütün yazılar Türkçedir.

**Üst şerit** (soldan sağa): simülasyon çalışıyor mu ve sim hızı (gerçek zamana oranı; 1,00 = gerçek zamanla aynı) ·
Duraklat · Adım · PX4 bağlı mı · uçuş modu · hedef
konumu PX4'e geliyor mu (saniyede kaç kez) · motorlar ve yükseklik · kayıt süresi · Kaydı başlat / durdur · sim saati ·
Yerleşim · Gazebo'yu aç · Gazebo penceresinin izlediği (dron / insan / serbest) · Yardım.

**Paneller:**

| Panel | İçinde ne var |
|---|---|
| Dronun kamerası | Canlı görüntü. İnsanın çevresine kutu ya da etiket çizilmez. Yardımcı çizgiler (uzaklık yayları, insanın yürüyeceği yol, orta işareti) tek düğmeyle açılır, kapanır. Durum rozeti: KADRAJDA / KISMEN / KAYIP; kayıpta insanın çıktığı kenarda ok. Sağ altta görüntünün gecikmesi ve panelin kare hızı. |
| Sayılar | 12 gösterge, 2 sütun × 6 satır: yerdeki uzaklık, kameraya uzaklık, sağ-sol açısı, aşağı bakış açısı, görünen kısım, kenar boşluğu, insanın hızı, dronun hızı, dronun eğimi, dronun yüksekliği, son kayıp, kayıp sayısı. Seçmeli iki gösterge: hedef konumu hatası, sim hızı. "Göstergeleri seç" ile göstergeler açılır, kapatılır, sıralanır. |
| Üstten görünüm | Dron, insan, kameranın yerde gördüğü alan, insanın yürüyeceği ve geçtiği yol (durum renginde), istenen uzaklık, önceki deneme (kesik gri), PX4'e paylaşılan konum (halka), klavyeyle istenen yön (mavi ok). |
| Olaylar | Bu denemenin olayları, sim saatiyle: rota başladı, insan kısmen görünüyor, kadrajdan çıktı (hangi kenar), yeniden görünüyor, kayıt başladı, işaretler. |
| Rota | Rota seçimi, hız çarpanı, Baştan başlat, Durdur / Sürdür; rotanın bölümleri (tıklanan bölümden başlar); insanın durumunu gösteren şerit; yüzde ve kalan süre; İşaret; Özeti göster. |
| Kalıplar | 16 hazır şekil: ileri-geri, zikzak, kıvrımlı, daire, kare, sekiz, üçgen, sarmal, dur-kalk, yaklaşma, yandan geçiş, U dönüşü, hızlanma, yerinde dön, rastgele, kadraj kenarı; ve "Boyut". Rota panelinde sekme olarak durur; "Kalıpları ayır" ile ayrı panel olur, "Birleştir" geri alır. |
| İnsanı klavyeyle yönet | Klavye açık / kapalı anahtarı, basılı tuşların gösterimi, yürüme hızı (başta 1,6 m/s) ve koşu hızı (başta 3,0 m/s). |

**Deneme özeti:** rotanın her bölümü için süre, insanın kadrajda / kısmen / kayıp geçirdiği pay, en uzun kayıp, uzaklık
hatası, yön hatası, en yakın geçiş; önceki denemeyle fark; bırakılan işaretler ve notları.

## Yerleşim

- Her panel kendi dikdörtgenidir; paneller üst üste binmez.
- Her panelin dört kenarı ve dört köşesi her zaman tutulup çekilebilir. Dışarı çekilince yoldaki paneller en küçük
  boylarına kadar sıkışır; içeri çekilince boş yer kalır. Kenar, komşu kenara 8 piksel kala ona yapışır. Çift tık
  kenarı boşluk bitene kadar uzatır.
- "Yerleşim" modunda paneller sürüklenir: bir panelin kenarına bırakılan panel orayı ikiye böler, ortasına bırakılan
  onunla yer değiştirir, boş yere bırakılan boşluğu doldurur, pencerenin en kenarına bırakılan o kenar boyunca şerit
  olur. Bırakmadan önce nereye geleceği gösterilir.
- "Boşlukları doldur" boş kalan yerleri doldurur.
- Yerleşim kaydedilir; panel yeniden açıldığında aynı gelir.

## Klavyeyle yönetme

- W, A, S, D yön verir: görüntüde yukarı (drondan uzağa), sola, aşağı (drona doğru), sağa. İki tuş çapraz gider; zıt
  iki tuş birbirini götürür. Shift basılıyken insan koşar. Tuş bırakılınca insan durur.
- İnsan hep baktığı yöne yürür; yana ya da geri yürümez. Bu davranış eklentidedir (`tasks.md` Adım 21).
- Tuşlar klavyedeki yerlerinden okunur (klavye düzeni Türkçe Q ya da F olsa da aynı tuşlar).
- Basılı tuşlar her değiştiğinde yön, o andaki dronun baktığı yöne göre hesaplanır ve dünyadaki yön olarak tutulur.
  Böylece dron dönerken basılı duran tuş insanın yolunu bükmez.
- Tuş basılıyken komut saniyede en az 10 kez gönderilir (`/model/insan/cmd_yon`); bırakılınca hızı 0 olan komut
  gönderilir. Pencere odağını kaybederse bütün tuşlar bırakılmış sayılır.
- Bir rota yürürken tuşa basmak rotayı keser; "Rotaya dön" düğmesi insanı rotaya geri döndürür.

## Kısayollar

| Tuş | Ne yapar | Tuş | Ne yapar |
|---|---|---|---|
| Boşluk | Rotayı durdur / sürdür | P | Simülasyonu duraklat / sürdür |
| R | Rotayı baştan başlat | N | Simülasyonu tek adım ilerlet |
| + / − | Hız çarpanını artır / azalt | Y | Yardımcı çizgiler / yalın görüntü |
| ← / → | Önceki / sonraki bölüm | E | Göstergeleri seç |
| O | Deneme özeti | Ctrl+D | Hız katmanı (panelin kendi hız ölçümleri) |
| B | Bu ana işaret bırak | F1 ya da ? | Yardım |
| L | Son işarete not yaz | Esc | Açık pencereyi kapat |

## Panelin kullandığı veri

Panel yeni bir hesap getirmez; simde zaten olanı gösterir.

| Ne | Nereden |
|---|---|
| Kamera görüntüsü | Dronun kamerası (Gazebo). Hangi yoldan alınacağı açık konu (aşağıda). |
| Sayılar, durum, üstten görünüm | Gazebo'nun bildirdiği konumlar; hesap `tez/sim/sim_ortak.py`'deki `seen_by_camera` (kayıt betiği `gercek_degerler.py` de onu kullanır). |
| Rotanın adı, bölümü, yüzdesi | `/model/insan/bolum` |
| İnsana komut | `/model/insan/rota` (rota ve bölüm), `/model/insan/cmd_yon` (klavye) |
| PX4'ün durumu (bağlantı, uçuş modu, motorlar, hedef konumu, uyarılar) | MAVLink |
| Kayıt | `gercek_degerler.py`'nin yazdığı dosyayla aynı sütunlar; üstüne işaretler ve olaylar. |

**Görüntü ve zaman.** Panel kameranın görüntüsüne açıldığı andan kapanana kadar abone kalır; sekme ya da görünüm
değişince aboneliği bırakıp yeniden almaz. Gecikme ya da "kaç sn önce" gibi değerler mesajların sim damgasıyla
(`header.stamp` ya da `/world/<dunya>/clock`) hesaplanır, bilgisayarın saatinden sim zamanı tahmin edilmez
(`tasks.md` Adım 26). Penceresiz, yalıtılmış bir simde ilk abonelikte sim ~1–1,5 sn durabilir: dizüstünün dış ekran
kartı 5 sn çizim olmayınca uyuyor ve Gazebo onun uyanmasını bekliyor. Standart `make px4_sitl gz_...` siminde
kamera zaten sürekli çizildiği için bu olmaz.

## Kabul ölçütleri

| Ölçüt | Sınır | Bugünkü ölçüm |
|---|---|---|
| Pencerenin gecikmesi (sürüklerken de) | < 20 ms | 11 ms, sürüklerken 19 ms (Qt Quick deneme programı) |
| Tuşa basıştan insanın harekete başlamasına | < 100 ms | ölçülmedi |
| Panel açıkken simin hızı | ≥ 0,99 | **0,97: tutmuyor** (kamerasız panel 0,99) |

Ölçümlerin ayrıntısı: `~/Desktop/Follow/3_m06_Simulasyon/Arayuz_Arastirmasi/m06_Arayuz_Olcum_ve_Hawkeye.pdf` (depoda değil).

### Panel çökerse iş sürer (23.11.2026)

Panel simin yöneticisi değil, ekranıdır (QGroundControl ile PX4 gibi: QGroundControl çökünce dron düşmez). Kararım:
panel çöktüğünde ya da kapandığında yaptığım iş, dron ve kayıt kaybolmamalı; terminaldeki kısa komutlar ikinci yol
olarak her zaman çalışmalı.

1. Panel hiçbir programın sahibi değildir: sim, PX4, Gazebo, yön ve konum paylaşımı ve kayıt ayrı süreçlerde çalışır;
   panel kapanınca ya da çökünce hiçbiri durmaz.
2. Paneldeki her işin terminalde kısa bir karşılığı vardır (`sim-*` komutları: rota, kalkış, iniş, insanı durdurma,
   kare, kayıt, kapatma).
3. Panel yeniden açılınca kaldığı yerden görünür: durumu kendi belleğinden değil, simin topic'lerinden okur.
4. Kayıt panelde değil, ayrı programda (`gercek_degerler.py`) tutulur.
5. Kabul denemesi: panel çalışırken zorla kapatılır (`kill -9`); sim, dron ve kayıt sürmeli, panel yeniden açılınca
   aynı durumu göstermeli.

Panel drona komut yollamadığı için dron panel çökünce PX4'te ne yapıyorsa onu sürdürür. Klavyeyle yönetilen insan
`cmd_yon` yarım saniye tekrarlanmayınca kendiliğinden durur.

## Teknoloji

- **Qt Quick (C++ + QML), Qt 5.15.13.** Aynı ekranda Tkinter ile karşılaştırıldı: Qt Quick 144 yenileme/sn, en çok
  11 ms gecikme, kamera karesi ekrana ortanca 16 ms'de; Tkinter 54 yenileme/sn, 32 ms, sürüklerken 86 ms.
- Qt paketleri (`qtdeclarative5-dev`, `qtquickcontrols2-5-dev`) Gazebo ile birlikte kuruludur; sabit sürümleri
  `tez/env/VERSIONS.md`'ye bu dalda yazıldı (`tasks.md` Adım 25, kural 4). Repo sorumlusunun onayı PR'da istenir.
- Panel yerel bir penceredir; tarayıcı sayfası değildir.

## Simde gerekenler (panelden önce ya da onunla birlikte)

- `InsanHareket` eklentisi: rotanın yalnız seçili bölümünü yürütme, hız ölçekleme (rota şeridindeki "Hız çarpanı"),
  kalıpları yürütme (kalıbın noktaları panelden mi gelir, eklentide mi üretilir: o adımda kararlaştırılır).
- Hazır olanlar: yön komutu (Adım 21), rotayı seçili bölümden başlatma ve bölüm / yüzde duyurusu (Adım 10, 17),
  gerçek değer hesabı (Adım 14, 22).

## Yapım sırası

Her parça ayrı konuşulur ve ayrı onaylanır; sıra değişebilir, parça atlanabilir.

1. İskelet: pencere, üst şeritteki lambalar, serbest yerleşim.
2. Kamera.
3. Sayılar.
4. Üstten görünüm.
5. Rota şeridi (önce eklentide gerekenler).
6. Klavye.
7. Kayıt, özet, işaretler.
8. Uçuş modu ve PX4 uyarıları.

## Açık konular

- **Simin hızı ölçütü tutmuyor (0,97).** Bedel kamera karesini alıp küçültmekte; çizim bedelsiz. Denenecek yol:
  görüntüyü Gazebo topic'inden (Gazebo'da adı olan mesaj kanalı) değil H.264 yayınından (PX4'ün QGroundControl'e
  yolladığı sıkıştırılmış görüntü) almak (kayıttan çözme 0,99–1,00 ölçüldü; canlısı denenmedi, yayının tek alıcısı
  QGroundControl olduğu için port düzeni değişmeli). Çözülene kadar panel kamerasız da
  çalışabilmelidir.
- Qt paketlerinin `VERSIONS.md`'deki sürümlerine repo sorumlusunun onayı (PR'da).
- Panelin depodaki yeri ve adı.
- Tuş → hareket gecikmesi gerçek panelle ölçülecek.

## Sonraya bırakılanlar

Kaydı simsiz oynatma, hazır yerleşimler, iz türleri, komut satırı seçenekleri; hedef tahmini işareti (PX4'ün insanı
nerede sandığı), senaryo oynatıcı, Gazebo sahnesinde izler; farklı zemin ve ışık, uçuş kayıtlarını (`.ulg`) izleme.

## Varsayımlar

- "Hedef konumu" lambası ve paylaşılan konum halkası bugün PX4'ün hazır takibine (`FOLLOW_TARGET`) göredir; m15'in
  yön mesajı (`AF_LOS`) ya da ortak arayüz belgesi (yol haritası 3–5) gelince lamba ona göre güncellenir.
