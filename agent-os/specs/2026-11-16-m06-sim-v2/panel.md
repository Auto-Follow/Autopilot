# m06 — Sim paneli: tasarım

Yol haritası maddesi: **m06**. Durum: **tasarım onaylı, kod yok** (22.11.2026). Bu dosya panelin ne olacağını
anlatır; yapım `tasks.md`'de adım adım ilerler ve her parça ayrı onaylanır.

Tasarımın çalışan örneği depoda değildir (tarayıcıda açılan tek sayfa, örnek veriyle): `~/Desktop/Follow/
3_m06_Simulasyon/Arayuz_Arastirmasi/tasarim/v10/panel.html`. Bu dosya ile örnek ayrışırsa bu dosya geçerlidir.

## Neden

- Repo sorumlusu takibe özel bir arayüz istedi; görüntünün sistemdeki yeri ve gecikmesi görülebilmeli.
- Simi kullanan kişi tek pencerede şunları yapabilmeli: dronun kamerasını izlemek, takibin sayılarını okumak, insanı
  bir rotada ya da klavyeyle yürütmek, koşuyu kaydedip özetini görmek.
- Panel QGroundControl'ün ve Gazebo penceresinin yerini almaz: kalkış ve uçuş modu QGroundControl'de, sahne
  Gazebo'da kalır. Panel kapalıyken simülasyon aynen çalışır.

## Ekran

Görünüm QGroundControl'ün koyu renklerini kullanır (zemin #222 / #282828 / #333, vurgu #3A9BDC, iyi #00e04b,
uyarı #de8500, kötü #f32836), yazı tipi Ubuntu. Ekrandaki bütün yazılar Türkçedir.

**Üst şerit** (soldan sağa): simülasyon çalışıyor mu ve hızı · Duraklat · Adım · PX4 bağlı mı · uçuş modu · hedef
konumu PX4'e geliyor mu (saniyede kaç kez) · motorlar ve yükseklik · kayıt süresi · Kaydı başlat / durdur · sim saati ·
Düzen · Gazebo'yu aç · Gazebo penceresinin izlediği (dron / insan / serbest) · Yardım.

**Paneller:**

| Panel | İçinde ne var |
|---|---|
| Dronun kamerası | Canlı görüntü. İnsanın çevresine kutu ya da etiket çizilmez. Yardımcı çizgiler (uzaklık yayları, insanın yürüyeceği yol, orta işareti) tek düğmeyle açılır, kapanır. Durum rozeti: KADRAJDA / KISMEN / KAYIP; kayıpta insanın çıktığı kenarda ok. Sağ altta görüntünün gecikmesi ve panelin kare hızı. |
| Sayılar | 12 gösterge, 2 sütun × 6 satır: yerdeki uzaklık, görüş hattı, yön, aşağı bakış açısı, görünen pay, kenara kalan pay, insanın hızı, dronun hızı, dronun yatışı, dronun yüksekliği, son kayıp, kayıp sayısı. Seçmeli iki gösterge: hedef konumu hatası, simin hızı. "Düzenle" ile göstergeler açılır, kapatılır, sıralanır. |
| Üstten görünüm | Dron, insan, kameranın yerde gördüğü alan, insanın yürüyeceği ve geçtiği yol (durum renginde), istenen uzaklık, önceki koşu (kesik gri), PX4'e paylaşılan konum (halka), klavyeyle istenen yön (mavi ok). |
| Olaylar | Bu koşunun olayları, sim saatiyle: rota başladı, insan kısmen görünüyor, kadrajdan çıktı (hangi kenar), yeniden görünüyor, kayıt başladı, işaretler. |
| Koşu | Rota seçimi, hız, Baştan başlat, Durdur / Sürdür; rotanın bölümleri (tıklanan bölümden başlar); insanın durumunu gösteren şerit; yüzde ve kalan süre; İşaret; Özeti göster. |
| Kalıplar | 16 hazır şekil: ileri-geri, zikzak, kıvrımlı, daire, kare, sekiz, üçgen, sarmal, dur-kalk, yaklaşma, yandan geçiş, U dönüşü, hızlanma, yerinde dön, rastgele, kadraj kenarı; ve "Boyut". Koşu panelinde sekme olarak durur; "Kalıpları ayır" ile ayrı panel olur, "Birleştir" geri alır. |
| İnsanı klavyeyle sür | Klavye açık / kapalı anahtarı, basılı tuşların gösterimi, yürüme hızı (başta 1,6 m/s) ve koşu hızı (başta 3,0 m/s). |

**Koşu özeti:** rotanın her bölümü için süre, insanın kadrajda / kısmen / kayıp geçirdiği pay, en uzun kayıp, uzaklık
hatası, yön hatası, en yakın geçiş; önceki koşuyla fark; bırakılan işaretler ve notları.

## Yerleşim

- Her panel kendi dikdörtgenidir; paneller üst üste binmez.
- Her panelin dört kenarı ve dört köşesi her zaman tutulup çekilebilir. Dışarı çekilince yoldaki paneller en küçük
  boylarına kadar sıkışır; içeri çekilince boş yer kalır. Kenar, komşu kenara 8 piksel kala ona yapışır. Çift tık
  kenarı boşluk bitene kadar uzatır.
- "Düzen" kipinde paneller sürüklenir: bir panelin kenarına bırakılan panel orayı ikiye böler, ortasına bırakılan
  onunla yer değiştirir, boş yere bırakılan boşluğu doldurur, pencerenin en kenarına bırakılan o kenar boyunca şerit
  olur. Bırakmadan önce nereye geleceği gösterilir.
- "Boşlukları doldur" boş kalan yerleri doldurur.
- Yerleşim kaydedilir; panel yeniden açıldığında aynı gelir.

## Klavyeyle sürüş

- W, A, S, D yön verir: görüntüde yukarı (drondan uzağa), sola, aşağı (drona doğru), sağa. İki tuş çapraz gider; zıt
  iki tuş birbirini götürür. Shift basılıyken insan koşar. Tuş bırakılınca insan durur.
- İnsan hep baktığı yöne yürür; yana ya da geri yürümez. Bu davranış eklentidedir (`tasks.md` Adım 21).
- Tuşlar klavyedeki yerlerinden okunur (klavye düzeni Türkçe Q ya da F olsa da aynı tuşlar).
- Basılı tuşlar her değiştiğinde yön, o andaki dronun baktığı yöne göre hesaplanır ve dünyadaki yön olarak tutulur.
  Böylece dron dönerken basılı duran tuş insanın yolunu bükmez.
- Tuş basılıyken komut saniyede en az 10 kez gönderilir (`/model/insan/cmd_yon`); bırakılınca hızı 0 olan komut
  gönderilir. Pencere odağını kaybederse bütün tuşlar bırakılmış sayılır.
- Bir rota yürürken tuşa basmak rotayı keser; "Koşuya dön" düğmesi insanı rotaya geri döndürür.

## Kısayollar

| Tuş | Ne yapar | Tuş | Ne yapar |
|---|---|---|---|
| Boşluk | Koşuyu durdur / sürdür | P | Simülasyonu duraklat / sürdür |
| R | Koşuyu baştan başlat | N | Simülasyonu tek adım ilerlet |
| + / − | Hızı artır / azalt | Y | Yardımcı çizgiler / yalın görüntü |
| ← / → | Önceki / sonraki bölüm | E | Sayıları düzenle |
| O | Koşu özeti | Ctrl+D | Hız katmanı (panelin kendi hız ölçümleri) |
| B | Bu ana işaret bırak | F1 ya da ? | Yardım |
| L | Son işarete not yaz | Esc | Açık pencereyi kapat |

## Panelin kullandığı veri

Panel yeni bir hesap getirmez; simde zaten olanı gösterir.

| Ne | Nereden |
|---|---|
| Kamera görüntüsü | Dronun kamerası (Gazebo). Hangi yoldan alınacağı açık konu (aşağıda). |
| Sayılar, durum, üstten görünüm | Gazebo'nun bildirdiği konumlar; hesap `gercek_degerler.py` ile aynı (`seen_by_camera`). |
| Rotanın adı, bölümü, yüzdesi | `/model/insan/bolum` |
| İnsana komut | `/model/insan/rota` (rota ve bölüm), `/model/insan/cmd_yon` (klavye) |
| PX4'ün durumu (bağlantı, uçuş modu, motorlar, hedef konumu, uyarılar) | MAVLink |
| Kayıt | `gercek_degerler.py`'nin yazdığı dosyayla aynı sütunlar; üstüne işaretler ve olaylar. |

## Kabul ölçütleri

| Ölçüt | Sınır | Bugünkü ölçüm |
|---|---|---|
| Pencerenin gecikmesi (sürüklerken de) | < 20 ms | 11 ms, sürüklerken 19 ms (Qt Quick deneme programı) |
| Tuşa basıştan insanın harekete başlamasına | < 100 ms | ölçülmedi |
| Panel açıkken simin hızı | ≥ 0,99 | **0,97: tutmuyor** (kamerasız panel 0,99) |

Ölçümlerin ayrıntısı: `~/Desktop/Follow/m06_Arayuz_Olcum_ve_Hawkeye.pdf` (depoda değil).

## Teknoloji

- **Qt Quick (C++ + QML), Qt 5.15.13.** Aynı ekranda Tkinter ile karşılaştırıldı: Qt Quick 144 yenileme/sn, en çok
  11 ms gecikme, kamera karesi ekrana ortanca 16 ms'de; Tkinter 54 yenileme/sn, 32 ms, sürüklerken 86 ms.
- Qt paketleri (`qtdeclarative5-dev`, `qtquickcontrols2-5-dev`) Gazebo ile birlikte kuruludur ama
  `tez/env/VERSIONS.md`'de yoktur: kod yazılmadan önce repo sorumlusuna sorulur ve sürüm oraya yazılır (kural 4).
- Panel yerel bir penceredir; tarayıcı sayfası değildir.

## Simde gerekenler (panelden önce ya da onunla birlikte)

- `InsanHareket` eklentisi: rotanın yalnız seçili bölümünü yürütme, hız ölçekleme (koşu şeridindeki "Hız"),
  kalıpları yürütme (kalıbın noktaları panelden mi gelir, eklentide mi üretilir: o adımda kararlaştırılır).
- Hazır olanlar: yön komutu (Adım 21), rotayı seçili bölümden başlatma ve bölüm / yüzde duyurusu (Adım 10, 17),
  gerçek değer hesabı (Adım 14, 22).

## Yapım sırası

Her parça ayrı konuşulur ve ayrı onaylanır; sıra değişebilir, parça atlanabilir.

1. İskelet: pencere, üst şeritteki lambalar, serbest yerleşim.
2. Kamera.
3. Sayılar.
4. Üstten görünüm.
5. Koşu şeridi (önce eklentide gerekenler).
6. Klavye.
7. Kayıt, özet, işaretler.
8. Uçuş modu ve PX4 uyarıları.

## Açık konular

- **Simin hızı ölçütü tutmuyor (0,97).** Bedel kamera karesini alıp küçültmekte; çizim bedelsiz. Denenecek yol:
  görüntüyü Gazebo konusundan değil H.264 yayınından almak (kayıttan çözme 0,99–1,00 ölçüldü; canlısı denenmedi,
  yayının tek alıcısı QGroundControl olduğu için kapı düzeni değişmeli). Çözülene kadar panel kamerasız da
  çalışabilmelidir.
- Qt paketlerinin `VERSIONS.md`'ye girmesi (repo sorumlusu).
- Panelin depodaki yeri ve adı.
- Tuş → hareket gecikmesi gerçek panelle ölçülecek.

## Sonraya bırakılanlar

Kaydı simsiz oynatma, hazır yerleşimler, iz kipleri, komut satırı seçenekleri; hedef tahmini işareti (PX4'ün insanı
nerede sandığı), senaryo koşucusu, Gazebo sahnesinde izler; farklı zemin ve ışık, uçuş kayıtlarını (`.ulg`) izleme.

## Varsayımlar

- "Hedef konumu" lambası ve paylaşılan konum halkası bugün PX4'ün hazır takibine (`FOLLOW_TARGET`) göredir; m15'in
  yön mesajı (`AF_LOS`) ya da ortak arayüz belgesi (yol haritası 3–5) gelince lamba ona göre güncellenir.
