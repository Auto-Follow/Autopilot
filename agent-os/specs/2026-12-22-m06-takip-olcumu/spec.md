# Takip ölçümü: AUTO FOLLOW insanı hangi hızda ve gecikmede izliyor

Yol haritası maddesi 06. Sonuçları 17 (test ve ölçüm altyapısı), 18 (uçtan uca SITL takibi) ve 19'u (hata senaryoları) besler; o maddelerin çatı spec'leri yazılınca ölçütler oradan alınır.

## Amaç

İki soruya sayıyla cevap verir:

1. AUTO FOLLOW, yürüyen ve koşan insanı hangi hızda ve hangi gecikmede izliyor, rotanın neresinde kaybediyor?
2. İlk uçuşta insanın hızı ve modun ayarları hangi sınırlar içinde kalmalı?

Bugün bilinmeyen: yürüyüş hızında ve Raspberry Pi 5'in zamanlamasıyla takip sonucu simde ölçülmedi. 28 Kasım'daki 39 koşuda insan rotanın kendi hızlarıyla (6 m/s'ye kadar) hareket ediyordu ve yönü `sim_yon_paylas` veriyordu.

## Kapsam

- AUTO FOLLOW modunun (m15) kodu değişmez; yalnız çalıştırılır ve ölçülür. Vision reposu ve arayüz de değişmez.
- Yeni kod yalnız `tez/sim/` altındadır: koşuları penceresiz yürüten ve sonuç tablosunu çıkaran betik, testiyle.
- Kayıtlar repoya girmez (`.ulg`, kural 9); repoya sonuç tablosu ve rapor metni girer.

## Koşular

### A. Hız ve gecikme (48 koşu)

| Değişken | Değerler |
|---|---|
| İnsanın hızı | 0,8 · 1,4 (yürüyüş) · 2,5 · 3,5 m/s (koşu); `sim_rota takip_testi --hiz <m/s>` |
| Zamanlama | Pi: 45 ms, her kare (`ground_truth_pi_zamanlamasi`) · dizüstü: 130 ms, her 3 karede bir (`ground_truth_gecikmeli`) |
| Modun ayarı | varsayılan (`AF_VEL_MAX` 2, `AF_K_FF` 0) · hızlı (`AF_VEL_MAX` 5, `AF_K_FF` 1) |
| Tekrar | 3 |

Sabit olanlar: `duz_alan`, `gz_x500_kamera_35`, 9 m yükseklik, rüzgâr yok, rota `takip_testi`. Yön simin gerçek değerinden hesaplanır (algılama hatası yok); böylece ölçülen yalnız gecikme, hız ve moddur. Bütün koşular Vision zinciriyle yapılır. Koşu sırası tekrar tekrar döner (önce 16 ayarın birinci tekrarı, sonra ikincisi): yarıda kesilse de harita bütün ayarları kapsar.

`AF_VEL_MAX` 2 m/s iken 2,5 ve 3,5 m/s'lik insanın gerisinde kalmak beklenen sonuçtur; bulgu diye yazılmaz, sınır diye yazılır.

### A2. Hangi parametre bozuyor (24 koşu, 22.12'de A'nın sonucundan sonra eklendi)

A'da "hızlı" ayar varsayılandan kötü çıktı: 2,5 m/s'de insanı düz koşuda, 1,4 m/s'de dönüş ve slalomda bırakıyor. Kayıtlarda `AF_K_FF` 1 iken modun insan hızı kestirimi (gerçekte 2,5 m/s) 0,2–18 m/s arasında savruluyor, hız isteği de onunla; dron yavaşlayıp geride kalıyor. Bu ayar iki parametreyi birlikte değiştirdiği için etkileri ayrılmıyordu. A2 yalnız `AF_VEL_MAX` 5'i (`AF_K_FF` 0) aynı 4 hız × 2 zamanlama × 3 tekrarla ölçer.

### B. Kaybın ardındaki bölümler (yapılmadı)

Mod Hold'a geçince rotanın kalanı ölçülemez. Bu bölümleri ayrı ayrı koşmak ancak bir hızın sınırı onlara bağlıysa gerekir. A ve A2'de gerekmedi: önerilen iki ayarın sınırı (1,4 ve 2,5 m/s) bütün bölümleri ölçülmüş koşulardan geliyor, daha hızlı koşularda da ilk kayıp yeri sınırı belirliyor.

### C. Gerçeğe yaklaştırma (en çok 24 koşu)

Soru: A ve A2'de izlenen iki hız (1,4 m/s varsayılan ayarla, 2,5 m/s `AF_VEL_MAX` 5 ile), insanı simin gerçek değeri yerine **gerçek model** bulduğunda, başka yükseklikte ve rüzgârda da izleniyor mu?

| Koşul | Algılama | Yükseklik | Rüzgâr |
|---|---|---|---|
| `model` | gerçek model | 9 m | yok |
| `model6m` | gerçek model | 6 m | yok |
| `model15m` | gerçek model | 15 m | yok |
| `modelruzgar` | gerçek model | 9 m | ortalama 5 m/s |

- **Tekrar ve sıra:** her koşul 3 tekrar; önce dört koşulun 1,4 m/s'si. Bir koşulda 1,4 m/s "izliyor" değilse 2,5 m/s koşulmaz: cevap bellidir (`highest_followed`'un kuralı).
- **Nedeni ayırmak:** bir koşul izlenmezse aynı yükseklik ya da rüzgâr ground truth ile de (modelsiz) koşulur (`6m`, `15m`, `ruzgar`). İzlenen koşulda bu koşular gerekmez.
- **Gerçek model:** `coco_onnx_pi_esigi`: Pi'deki programın modeli (YOLOv8s, COCO) ve eşiği (0,4). Yönü Ortatepe'nin m10 hesabı verir. Hailo'nun INT8 dönüşümü ve 640×640 girişi yoktur.
- **Pi'nin zamanlaması, yavaşlatılmış simle:** model dizüstünde kare başına ~55 ms (tek başına), yan yana ~90 ms sürer; Pi'de kare 33 ms'de bir gelir. Bu yüzden gerçek modelli koşularda sim 0,3 hızda koşar (PX4'ün `PX4_SIM_SPEED_FACTOR`'ı): her kare işlenir, yön Pi'deki gibi 45 ms yaşında gider. PX4 ve mod sim saatiyle çalıştığı için uçuş değişmez; geçerlilik kuralı 1 istenen hızın 0,95'idir (0,285).
- **Yan yana:** 2 sim. Modelin dizüstündeki toplam hızı iki kopyada tavana ulaşır (ölçüldü: 1, 2, 3 kopya 18, 29, 28 kare/sn).
- **Yükseklik:** 6 ve 15 m seçildi (tezin uçuş yüksekliği 9 m'nin üçte ikisi ve 1,7 katı). Kamera açısı aynı olduğundan modun koruduğu yatay uzaklık ~7,3 ve ~20 m olur (9 m'de 11,6 m).
- **Rüzgâr:** PX4'ün kendi yolu (`windy.sdf`'deki `<wind>`) artı Gazebo'nun dalgalanma sistemi: doğuya doğru 5 m/s, 10 sn'de bir ±%40 (3–7 m/s). Yalnız koşunun klasöründeki dünya kopyasına yazılır. Yalnız pervanelere etki eder, gövdenin sürüklemesi simde yoktur. Kısa denemede asılı duran dron 1,6–5,2° yattı (rüzgârsız ~0,1°).
- **Sonradan eklenen deneme (22.12):** gerçek model izlenmeyince nedeni sınamak için, "hedef yok"u 0,3 sn bekleten bir taslakla her koşul birer kez koşuldu; geçerli koşulara sayılmaz (`sonuc.md`).
- Ek ölçüler (eşiksiz, bilgi): modelin insanı yakalama oranı, insansız geçen en uzun süre, verilen yönün gerçek yönden farkı; hepsi yalnız mod açıkken.

### D. Gecikme ve kısa kaybolma sınırı (42 koşu, 23.12'de eklendi)

A ve C'de ölçülmeyen iki sınır:

1. **Gecikme:** yön en çok ne kadar geç gelebilir? A iki zamanlamayı ölçtü (Pi 45 ms, 30 yön/sn; dizüstü 130 ms, 10 yön/sn). İkisi birlikte değiştiği için 2,5 m/s'deki kaybın gecikmeden mi, seyrek yönden mi geldiği de bilinmiyor. Pi → Pixhawk hattı (yol haritası 12) bu sınırın altında kalmalıdır.
2. **Kısa kaybolma:** insan takip sırasında bir ağacın ya da direğin arkasından geçince (görüntü var, insan bulunamıyor) kaç saniyeye kadar takip sürüyor?

| Deney | İnsan ve ayar | Değerler |
|---|---|---|
| D1 gecikme, 30 yön/sn | 1,4 m/s, varsayılan | 130 · 200 · 300 · 400 ms |
| D1 gecikme, 30 yön/sn | 2,5 m/s, `AF_VEL_MAX` 5 | 90 · 130 ms |
| D1 seyrek yön | 2,5 m/s, `AF_VEL_MAX` 5 | 45 ms, 10 yön/sn |
| D2 kaybolma | 1,4 m/s, varsayılan, Pi zamanlaması | 0,2 · 0,5 · 0,8 · 1,5 sn |
| D2 kaybolma | 2,5 m/s, `AF_VEL_MAX` 5, Pi zamanlaması | 0,2 · 0,5 · 0,8 sn |

- 3 tekrar, 9 m, ground truth, rüzgârsız. Karşılaştırma satırları A'nın Pi zamanlamalı koşularıdır (45 ms, kaybolma yok); yeniden koşulmaz.
- **Kaybolma nasıl yapılır:** `kutu_paylas.py`, `/model/insan/sakla` topic'ine gelen süre boyunca (sim saniyesi) kutuyu "insanın %0'ı görüntüde" diye yayınlar; Vision zinciri bugünkü kuralıyla her karede "hedef yok" gönderir. İnsan yürümeyi sürdürür, kamera görüntüsü değişmez.
- **Sıklık:** 15 sn'de bir; ilki rotanın 10., 15. ve 20. sn'sinde (1., 2., 3. tekrar). Böylece üç tekrar rotanın üç ayrı yerini dener.
- **Başarı ölçütü değişmez** (aşağıdaki tablo). Sınır: kendisi ve daha küçük bütün değerleri "izliyor" olan en büyük **ölçülmüş** değer. Arası tahmin edilmez.
- **Koddan beklenen, bulgu diye yazılmaz:** m15 "hedef yok" gelince beklemeden durur, 1 sn sonra (`AF_LOST_T`) Hold'a geçer ve kendiliğinden dönmez; 1,5 sn'lik kaybolma bu yüzden her koşuda Hold'dur. 0,5 sn'den (`AF_DATA_TOUT`) yaşlı yön reddedilir. Ölçülen, bu sınırların altında takibin sürüp sürmediğidir.
- **Geçerlilik:** aşağıdaki kurallara ek olarak, kaybolmalı koşuda modun hedefsiz bekleyiş sayısı gönderilen kaybolma sayısından en çok 1 eksik olabilir (mesaj ulaşmış olmalı).
- Gazebo'nun oynatma kaydı (`state.tlog`) ölçüm koşularında artık yazılmaz: yerin yarısını tutuyordu, sonuçta kullanılmıyor.

#### D3. Yumuşak hızlanma kaybolmayı kurtarıyor mu? (18 koşu, 24.12'de D bitmeden eklendi)

D'nin ilk koşularında 2,5 m/s'de 0,2 sn'lik tek bir kaybolma takibi kopardı. Kayıttaki sıra: "hedef yok" → mod hız isteğini sıfırlar (`AutoFollow.cpp` `publish_setpoint`), dron ~1 m/s'ye düşer → insan bulunur, istek sıfırdan `AF_ACC_MAX` (3 m/s²) ile büyür → burun 8–11° eğilir, insan görüntünün üst kenarından çıkar → yeniden "hedef yok". Her turda uzaklık açılır.

Soru: yalnız ayarla, hızlanma yumuşatılınca bu döngü kırılıyor mu?

| İnsan ve ayar | `AF_ACC_MAX` | Kaybolma |
|---|---|---|
| 2,5 m/s, `AF_VEL_MAX` 5, Pi zamanlaması | 1,5 · 1,0 m/s² | yok · 0,2 · 0,5 sn |

- 3 tekrar; sıklık, ölçüt ve geçerlilik D2'deki gibidir. Karşılaştırma satırları `AF_ACC_MAX` 3'lü D2 ve A koşularıdır.
- Kaybolmasız satır şunun içindir: yavaş hızlanan dron, duran ve kalkan insanı kaybolma olmadan da kaçırabilir.
- Yalnız D2'de 2,5 m/s, 0,2 sn üç tekrarın en az ikisinde "izliyor" değilse koşulur; öyle değilse soru düşer.
- Ayar işe yararsa öneridir; m15'in varsayılanını değiştirmek o maddenin sahibinin kararıdır.

## Başarı ölçütü (koşulardan önce yazıldı, 22.12.2026)

Her rota bölümü (yerinde, duz, dur_kalk, donus, slalom, daire, geri) ayrı değerlendirilir:

| Sonuç | Tanım |
|---|---|
| İzliyor | Mod Hold'a geçmedi; insanın en az yarısı bölüm süresinin en az %95'inde görüntüde |
| Zorlanıyor | Mod Hold'a geçmedi ama %95 sağlanmadı |
| Kaybetti | Mod bu bölümde insanı kendisi bıraktı (Hold) |
| Ölçülemedi | Mod daha önceki bir bölümde bıraktı |

- Bir ayar bir hızda "izliyor" sayılır: üç tekrarın üçünde, bütün bölümlerde "İzliyor".
- İlk uçuş için önerilen insan hızı: Pi zamanlamasında "izliyor" sayılan en yüksek **ölçülmüş** hız. Arası ve ötesi tahmin edilmez.
- %95 bizim seçimimizdir; ekibin başarı ölçütü "karar bekliyor" listesindedir. Eşik değişirse tablo kayıtlardan yeniden çıkar.
- Eşiksiz, bilgi olarak verilenler: uzaklık ve yön hatası (medyan, %95 sınırı), en büyük eğim ve dönüş hızı, kısa kayıpların sayısı, gerçekleşen gecikme.

## Geçerli koşu

Bir koşu ancak şunların hepsi sağlanırsa sayılır; sağlanmazsa nedeniyle birlikte yazılır ve yinelenir:

1. Simin hızı (sim süresi / gerçek süre) koşu boyunca en az 0,95 (C'nin gerçek modelli koşularında istenen 0,3'ün 0,95'i).
2. PX4'e saniyede gelen yön sayısı beklenenin %90'ından az değil (Pi 30, dizüstü 10).
3. Rota başlamadan AUTO FOLLOW açık ve insan görüntüde.
4. ULog'da delik yok ya da toplamı 0,5 sn'nin altında.
5. İnsan rotayı istenen hızda yürümüş (kaydın kartındaki hız). 22.12'de eklendi: A'nın 3 koşusunda `sim_rota --hiz` mesajı kaybolmuş, insan rotanın kendi hızlarıyla (6 m/s'ye kadar) yürümüştü. `sim_rota` artık hızın yürürlüğe girdiğini eklentiden doğruluyor, kaybolursa yeniden gönderiyor.
6. Mod insanı bırakmadıysa rota sonuna kadar yürünmüş; mod elle değiştirilmemiş.

## Birden fazla sim yan yana

A'nın rota süresi toplam ~3,7 saat, açılış ve kapanışla ~4,7 saat. Süreyi kısaltmak için 2–3 sim yan yana koşar: her biri kendi `GZ_PARTITION`'ı ve PX4 örnek numarasıyla (1, 2, 3; 0 ekibin elle açtığı simindir). PX4'ün portları örnek numarasıyla kayar; Vision zincirininkiler koşunun kendi klasörüne yazılan preset'te verilir. Görüntü yayını (QGroundControl'ün videosu, UDP 5600) koşularda kapalıdır: kimse izlemez, sim başına ~2 çekirdek harcar ve ekibin açık QGroundControl'üne karışırdı. Yan yana koşu ancak şu gösterilince kullanılır: aynı ayar tek başına ve yan yana koşunca geçerlilik koşullarının hepsi sağlanıyor ve bölüm sonuçları aynı.

Başka bir sim ya da QGroundControl açılırsa koşular durur, yarım kalan koşu silinmez ama sayılmaz; betik kaldığı yerden sürer.

## Kabul ölçütleri

1. Tek komut bir koşuyu penceresiz yürütür, kaydeder, özetler ve açtığı her süreci kapatır.
2. Tek komut kalan bütün koşuları yürütür; yeniden başlatılınca bitmiş koşuları atlar.
3. Tek komut kayıtlardan hız × zamanlama × ayar × bölüm tablosunu çıkarır; ölçüt ve geçerlilik kuralları testlidir.
4. A ve A2'nin 72 geçerli koşusu ve tablosu; ilk uçuş için önerilen sınırlar gerekçesiyle.
5. Autopilot testleri yeşil; `verify_pin.sh --worktree` ortak sim dalında zaten verdiği uyarılara (m15'in 15 dosyası) yenisini eklemez.

## Varsayımlar

- Pi zamanlaması (45 ms, 30 yön/sn) Pi'deki tespit programının ölçümünden gelir; Pixhawk'a gerçek seri hatla gönderim henüz yok, 2 ms pay varsayımdır.
- AF_LOS'un taşınması (MAVLink `DEBUG_FLOAT_ARRAY`) ve gövde ekseni ortak spec'ler (m03, m05) yazılınca kesinleşir.
- 28 Kasım ölçümünde yön aralığı 20/40 ms idi (`sim_yon_paylas`), burada 32/36 ms (Vision zinciri); iki ölçüm karşılaştırılırken bu fark yazılır.
