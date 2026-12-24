# Sonuç: AUTO FOLLOW insanı hangi hızda ve gecikmede izliyor

22–24.12.2026. 162 geçerli koşu, hepsi simde: A ve A2'de 72 (4 hız × 2 zamanlama × 3 ayar × 3 tekrar, yön ground truth'tan), C'de 30 (gerçek model, yükseklik, rüzgâr), D'de 60 (gecikme ve kısa kaybolma sınırı; 24.12). Ölçüt ve geçerlilik kuralları koşulardan önce yazıldı (`spec.md`).

## Kısa cevap

- **Gerçek modelle takip yürüyüşte bile kopuyor (C).** 1,4 m/s'de 12 koşunun 11'inde insan düz bölümde bırakıldı. Neden modelin arada kaçırdığı kareler ve buna verilen tepki: tek bir "hedef yok" mesajı dronu hemen durduruyor. Mesaj 0,3 sn bekletilince denenen dört koşulda da bütün rota izlendi (birer koşu). Yükseklik ve rüzgâr bu hızda neden değil: ground truth ile üçü de 3/3 izleniyor.

- **Yürüyüşte pay geniş, hafif koşuda yok (D).** 1,4 m/s'de yön 200 ms geç gelse de, insan 15 sn'de bir 0,8 sn görünmese de bütün rota izleniyor. 2,5 m/s'de 90 ms gecikme, saniyede 10 yön ya da 0,2 sn'lik tek bir kaybolma takibi koparıyor. Bu yüzden 2,5 m/s ilk uçuş önerisinden çıktı.

Aşağıdaki dört madde yönün ground truth'tan geldiği koşular içindir (A, A2):

- **Yürüyüşte (1,4 m/s) varsayılan ayar yetiyor.** İki zamanlamada da 3/3 koşuda, rotanın bütün bölümlerinde insan görüntüde; en büyük eğim 5–6°.
- **Koşan insan için `AF_VEL_MAX` 5 gerekiyor.** Pi zamanlamasında 2,5 m/s'ye kadar bütün bölümler 3/3 izleniyor.
- **`AF_K_FF` 1 takibi bozuyor.** 1,4 m/s'de bile 6 koşunun 3'ünde insan bırakılıyor.
- **3,5 m/s'yi hiçbir ayar rotanın sonuna kadar izlemedi.**

## Harita

Hücre: üç tekrarın sonucu. "İzliyor": mod insanı bırakmadı ve insanın en az yarısı her bölümde sürenin en az %95'inde görüntüde.

| Zamanlama | Ayar | 0,8 m/s | 1,4 m/s | 2,5 m/s | 3,5 m/s |
|---|---|---|---|---|---|
| Pi (45 ms, 30 yön/sn) | varsayılan (`AF_VEL_MAX` 2, `AF_K_FF` 0) | izliyor | izliyor | zorlanıyor 3/3 (dur-kalk, dönüş) | kaybetti 3/3 (düz, 24. sn) |
| Pi | `AF_VEL_MAX` 5 | izliyor | izliyor | **izliyor** | kaybetti 3/3 (daire, 107. sn) |
| Pi | `AF_VEL_MAX` 5, `AF_K_FF` 1 | izliyor | kaybetti 1/3 (slalom) | kaybetti 3/3 (düz, 23. sn) | kaybetti 3/3 (düz, 19. sn) |
| Dizüstü (130 ms, 10 yön/sn) | varsayılan | izliyor | izliyor | kaybetti 3/3 (1 dur-kalk, 2 geri) | kaybetti 3/3 (düz, 24. sn) |
| Dizüstü | `AF_VEL_MAX` 5 | izliyor | izliyor | kaybetti 3/3 (geri, 176. sn) | kaybetti 3/3 (düz, 21. sn) |
| Dizüstü | `AF_VEL_MAX` 5, `AF_K_FF` 1 | izliyor | kaybetti 2/3 (dönüş, slalom) | kaybetti 3/3 (düz, 23. sn) | kaybetti 3/3 (düz, 19. sn) |

Modun ölçtüğü gecikme medyanı Pi zamanlamasında 60 ms, dizüstünde 144 ms'dir (verilen 45 ve 130 ms'ye PX4'e ulaşma ve modun 50 Hz döngüsü eklenir).

Uçuşun sertliği (üç tekrarın en kötüsü, Pi zamanlaması):

| Ayar | İnsan (m/s) | Uzaklık hatası, %95 sınırı (m) | En büyük eğim (°) | Hedefsiz bekleyiş sayısı |
|---|---|---|---|---|
| varsayılan | 1,4 | 2,9 | 5 | 0 |
| varsayılan | 2,5 | 14,2 | 12 | 45 |
| `AF_VEL_MAX` 5 | 1,4 | 2,9 | 5 | 0 |
| `AF_VEL_MAX` 5 | 2,5 | 5,1 | 9 | 0 |

## Neden kaybediyor

1. **Hız sınırı yetmiyor (varsayılan ayar, 2,5 m/s ve üstü).** Dron en çok 2 m/s uçar, aradaki uzaklık sürekli açılır; insan görüntünün üst kenarından çıkar. Ayarın beklenen sonucudur. Uzaklık ~28 m olunca insan yarıdan az görünüyor (3,5 m/s'de 19,5. sn, 2,5 m/s'de 38. sn; üç tekrarda da aynı).
2. **İnsan drona doğru koşup altından geçiyor (`AF_VEL_MAX` 5; Pi'de 3,5, dizüstünde 2,5 m/s).** Dron geri çekilmiyor, insan ~8 m'ye gelince görüntünün alt kenarından çıkmaya başlıyor, sonra dronun altından geçiyor.
3. **Hız kestirimi savruluyor (`AF_K_FF` 1).** İnsan 2,5 m/s ile koşarken modun kestirimi 0,4–11 m/s arasında savruluyor (değerlerin %90'ı; en çok 20), hız isteği de onu izliyor; dronun hızı medyan 0,5 m/s'ye düşüyor ve insan uzaklaşıyor. `AF_K_FF` 0 iken aynı kestirim 2,4–2,9 m/s, dronun hızı 2,5 m/s'dir (`AF_VEL_MAX` 5). 0 ile 1 arasındaki değerler ölçülmedi.
4. **Kalkışta burun eğilmesi, uzun gecikmede (`AF_VEL_MAX` 5, dizüstü, 3,5 m/s).** Dron hızlanırken ~10° öne eğiliyor, kamera da onunla aşağı bakıyor ve insan üst kenardan çıkıyor; 130 ms'lik gecikmede bundan sonra kestirim 3. maddedeki gibi savruluyor (0–16 m/s) ve dron 0,6–0,8 m/s'de kalıyor. Pi zamanlamasında aynı kalkış sorunsuz geçiliyor.

## C: gerçek model, yükseklik, rüzgâr

Pi zamanlaması; 1,4 m/s varsayılan ayarla, 2,5 m/s `AF_VEL_MAX` 5 ile. Her hücre 3 tekrar.

| Koşul | 1,4 m/s, ground truth | 1,4 m/s, gerçek model | 2,5 m/s, ground truth |
|---|---|---|---|
| 9 m | izliyor | **kaybetti 3/3** (düz, 44–51. sn) | izliyor |
| 6 m | izliyor | **kaybetti 3/3** (düz, 34–35. sn) | kaybetti 3/3 (geri, 146. sn) |
| 15 m | izliyor | **kaybetti 3/3** (düz, 26. sn) | izliyor |
| 9 m, rüzgâr (3–7 m/s) | izliyor | **kaybetti 2/3** (düz, 53–54. sn), zorlanıyor 1/3 | kaybetti 3/3 (geri, 177. sn) |

2,5 m/s gerçek modelle koşulmadı: 1,4 m/s izlenmiyor.

**Gerçek modelle neden kopuyor:**

1. Model insanı arada tek tek karelerde kaçırıyor (YOLOv8s COCO, eşik 0,4).
2. Vision zinciri kutu bulamadığı her karede "hedef yok" (`AF_LOS` `data[5]` = 0) gönderiyor.
3. m15 bu mesajla beklemeden KAYIP_BEKLE'ye geçiyor: hız isteği sıfırlanıyor, bulunduğu yeri tutuyor (`AutoFollowGuidance.cpp` `update_state`, `AutoFollow.cpp` `publish_setpoint`). m15 spec'inde yazılı davranıştır, hata değildir; 0,5 sn'lik `AF_DATA_TOUT` yalnız mesaj hiç gelmeyince beklenir.
4. Dron her kaçırmada fren yapıyor, ortalama hızı insanınkinin altına düşüyor, uzaklık açılıyor, insan küçülüyor ve kaçırma artıyor. Sonunda 1 sn aralıksız kaçırmada (`AF_LOST_T`) Hold.

Düz bölümün sonuna kadar kaçırma oranı (12 koşu birlikte, insanın en az yarısı görüntüdeyken):

| Yatay uzaklık (m) | 0–9 | 9–13 | 13–16 | 16–20 | 20–25 | 25–30 | 30–45 |
|---|---|---|---|---|---|---|---|
| Kaçırılan kare (%) | 0,1 | 1,7 | 2,7 | 8,6 | 14,7 | 29,4 | 59,4 |

Modun koruduğu uzaklık 9 m yükseklikte 11,6 m, 15 m'de 20 m'dir: 15 m'de dron daha başlangıçta zor bölgededir ve en erken orada kaybediyor. Modelin verdiği yön doğrudur: gerçek yönden farkının %95 sınırı 0,2–0,7°.

**Çözüm denemesi (4 koşu, her koşulda bir tekrar; geçerli koşulara sayılmadı):** Vision zinciri "hedef yok"u ancak insan 0,3 sn boyunca bulunamazsa gönderdi; daha kısa boşlukta hiç mesaj gitmedi. m15 bu sessizlikte kendi kestirimiyle izlemeyi sürdürür (`AF_DATA_TOUT` 0,5 sn). m15'in kodu ve ayarları aynı kaldı, zincirdeki değişiklik depo dışında bir taslaktır.

| 1,4 m/s, gerçek model | Bugünkü: sonuç | Bugünkü: en büyük uzaklık (m) | 0,3 sn: sonuç | 0,3 sn: en büyük uzaklık (m) | 0,3 sn: kaçırılan kare (%) |
|---|---|---|---|---|---|
| 9 m | kaybetti (50. sn) | 33,9 | izliyor, bütün rota | 14,8 | 0,6 |
| 6 m | kaybetti (34. sn) | 23,4 | izliyor, bütün rota | 10,8 | 1,0 |
| 15 m | kaybetti (26. sn) | 40,2 | izliyor, bütün rota | 24,0 | 6,2 |
| 9 m, rüzgâr | zorlanıyor | 37,1 | izliyor, bütün rota | 15,0 | 0,7 |

Uzaklık hatasının %95 sınırı 2,8–2,9 m'ye indi (ground truth ile 2,9–3,0). 15 m'de pay az: 4 kez hedefsiz beklendi, en uzun boşluk 0,53 sn. Tek tekrar olduğu için bu bir ölçüm sonucu değil, yönü gösteren bir denemedir; 0,3 sn dışında değer denenmedi.

**2,5 m/s'de neden kopuyor (6 m ve rüzgâr):** insan drona doğru koşuyor, dron yeterince geri çekilmiyor, insan 5–8 m yakında görüntünün alt kenarından çıkıp dronun altından geçiyor. Rüzgârsız 9 m'nin payı da azdı: "geri" bölümünde en yakın 7,0 m'de insanın %57'si görünüyordu.

## D: yön ne kadar geç gelebilir, insan ne kadar görünmeyebilir

Ground truth, 9 m, rüzgârsız; 1,4 m/s varsayılan ayarla, 2,5 m/s `AF_VEL_MAX` 5 ile. Her satır 3 tekrar.

| Ne değişti | 1,4 m/s | 2,5 m/s |
|---|---|---|
| Hiçbir şey (45 ms, 30 yön/sn; A) | izliyor | izliyor |
| Gecikme 90 ms | – | **kaybetti 3/3** (geri, 176. sn) |
| Gecikme 130 ms | izliyor | **kaybetti 3/3** (geri, 176. sn) |
| Gecikme 200 ms | izliyor | – |
| Gecikme 300 ms | zorlanıyor 1/3 (geri) | – |
| Gecikme 400 ms | zorlanıyor 3/3 | – |
| Saniyede 10 yön (45 ms) | – | **kaybetti 3/3** (geri, 177. sn) |
| 15 sn'de bir 0,2 sn kaybolma | izliyor | **kaybetti 3/3** (28–38. sn) |
| 15 sn'de bir 0,5 sn kaybolma | izliyor | **kaybetti 3/3** (27–37. sn) |
| 15 sn'de bir 0,8 sn kaybolma | izliyor | **kaybetti 3/3** (24–32. sn) |
| 15 sn'de bir 1,5 sn kaybolma | Hold 3/3, ilk kaybolmada (beklenen) | – |

Gecikme, yönün gönderildiği andaki yaşıdır; modun ölçtüğü değer ~12–15 ms fazladır (200 → 212 ms). A'da dizüstü zamanlaması (130 ms ve saniyede 10 yön birlikte) 1,4 m/s'de izleniyordu.

**Sınırlar** (kendisi ve daha küçük bütün değerleri izlenen en büyük ölçülmüş değer):

| İnsan | Gecikme | Kısa kaybolma |
|---|---|---|
| 1,4 m/s | 200 ms | 0,8 sn (1 sn'de mod Hold'a geçer) |
| 2,5 m/s | 45 ms (Pi'nin bugünkü değeri; pay yok) | yok (0,2 sn bile fazla) |

**2,5 m/s'de kaybolunca neden toparlanamıyor** (kayıttan, 1. tekrar, 0,2 sn):

1. "Hedef yok" gelince mod hız isteğini sıfırlıyor; dron 0,25 sn içinde 17° geriye yatıp fren yapıyor, 2,5 m/s'den ~1 m/s'ye düşüyor.
2. İnsan 0,2 sn sonra bulunuyor, ama istek dronun o anki hızından değil sıfırdan büyüyor (`AutoFollow.cpp`: moda ilk girişte o anki hız alınır, kayıptan dönüşte sıfırdan başlar).
3. Arayı kapatmak için hızlanırken burun 8–11° eğiliyor; kamera gövdeye sabit olduğundan aşağı bakıyor ve insan üst kenardan çıkıyor (görünen kısım %100'den %2–31'e).
4. Yeniden "hedef yok", yeniden fren. Her turda uzaklık ~1,3 m açılıyor; 12 sn sonra ~36 m'de Hold.

1,4 m/s'de aynı fren var (en büyük eğim 5° yerine 10–13°), ama toparlanırken insan görüntüde kalıyor.

**Gecikme ve seyrek yön neden "geri"de koparıyor:** insan drona doğru koşarken 45 ms'de bile en yakın 7 m'de yalnız %57–60'ı görüntüde. Yön biraz geç ya da seyrek gelince bu %50'nin altına iniyor, zincir "hedef yok" diyor ve dron geri çekilmeyi bırakıp duruyor; insan altından geçiyor. %50 simin kuralıdır; gerçek model yarım insanı bulabilir de kaçırabilir de.

**Yumuşak hızlanma çare değil (D3, 18 koşu):** 2,5 m/s'de `AF_ACC_MAX` 3 yerine 1,5 ve 1,0 denendi. İkisinde de 0,2 ve 0,5 sn'lik kaybolma 3/3 kopardı (26–37. sn): burun daha az eğiliyor ama fren aynı kaldığı için uzaklık yine açılıyor. 1,0'da kaybolma olmadan da "geri" 3/3 kaybediliyor.

**Gerçek modelle fark:** C'de 1,4 m/s bile kopuyordu, çünkü model kareleri 15 sn'de bir değil sık sık kaçırıyor ve uzaklık arttıkça daha çok kaçırıyor. D, seyrek ve kısa kaybolmanın yürüyüşte zararsız olduğunu gösterir; C'nin sonucunu değiştirmez.

**Kalan yollar (ayar değil, davranış; kararı sahiplerinin):**

- Gönderen taraf kısa boşlukta "hedef yok" demez (C'deki 0,3 sn denemesi; 2,5 m/s'de denenmedi).
- Mod kayıptan dönünce hız isteğini, ilk girişte yaptığı gibi, dronun o anki hızından başlatır (denenmedi).

## İlk uçuş için önerilen sınırlar

| | Ayar | İnsan |
|---|---|---|
| 1. adım | varsayılan: `AF_VEL_MAX` 2, `AF_K_FF` 0; yükseklik 6–9 m | yürüyüş, en çok 1,4 m/s |
| 2. adım | **Şimdilik yok.** 2,5 m/s ancak kısa kaybolma davranışı değiştikten ve simde yeniden ölçüldükten sonra (D) | – |

- **Önce "hedef yok" kuralı değişmeli:** gönderen taraf, insan 0,3 sn boyunca bulunamadan "hedef yok" demesin. Bugünkü davranışla 1. adımın da insanı bırakması beklenir. Kural Pi ↔ Pixhawk arayüzüne aittir (ortak spec m05 yazılınca oraya girer); değer orada kesinleşir.
- 15 m bu modelle önerilmez: kural değişse de payı az.
- `AF_K_FF` 0 kalır.
- İnsan drona doğru koşmaz.
- 1. adımda uçuş kaydından gecikme (`auto_follow_status.latency`) okunur: medyanı ~210 ms'nin altında olmalı (D'de izlenen en büyük değer). Pi → Pixhawk hattı bu bütçeye göre tasarlanır (yol haritası 5 ve 12).
- İnsan bir engelin arkasında 0,8 sn'den uzun kalmaz; 1 sn'de mod Hold'a geçer ve kendiliğinden geri dönmez, pilot yeniden açar.

1,4 m/s ölçülmüş bir hızdır; 1,4 ile 2,5 arası ölçülmedi, tahmin de edilmez.

## Aynı koşu yinelenince sonuç aynı mı?

Büyük ölçüde evet (24.12'de eldeki kayıtlardan hesaplandı, yeni koşu yok). Üçer kez koşulan 43 ayarın 37'sinde yedi bölümün yedisi de üç tekrarda aynı sonucu verdi. Kaybolmalı 11 ayar bu hesaba girmez: onlarda tekrarlar bilerek rotanın başka yerlerini dener.

- **Takip sürerken** tekrarların arası küçük: uzaklık hatasının %95 sınırı 21 ayarın 20'sinde en çok 0,17 m oynuyor (medyan 0,03 m).
- **İnsan bırakılırken** de öyle: üç tekrarı da aynı bölümde bırakan 18 ayarda bırakma anları birbirine medyan 0,4 sn yakın (en çok 6,2 sn, gerçek modelle).
- **Değişen 6 ayarın hepsi sınırda:** `AF_K_FF` 1 ile 1,4 m/s (iki zamanlama), dizüstü zamanlaması ve varsayılan ayarla 2,5 m/s, 300 ve 400 ms gecikme, gerçek modelle rüzgâr.

Sonuç: tek koşu, sınırdan uzak bir ayarda güvenilir; sınıra yakın ayarda değil. Üç tekrar kuralı bu yüzden kalır.

## Bu sonucun kapsamadıkları

- **Gerçek modelin sayıları simin görüntüsündendir.** Kaçırma oranı gerçek kamerada, gerçek insanda ve Hailo'nun INT8 modelinde başka olur; ilk uçuş kaydından ölçülmeli. Mekanizma (tek kare kaçınca dron duruyor) modele bağlı değildir.
- Gerçek modelli koşularda sim 0,3 hızdaydı ve yönün yaşı Pi'ninkinden biraz büyüktü (medyan 60 ms, Pi zamanlamasında 48).
- Rüzgâr yalnız pervanelere etki etti; gövdenin sürüklemesi ve gerçek uçağın kütlesi simde yok.
- Tek kamera açısı (35°), düz alan, tek insan.
- Pi'nin 45 ms'si Pi'deki tespit programının ölçümünden alındı; Pixhawk'a seri hatla gönderim henüz yok.

- D'de kaybolma yapaydır: kutu belli bir süre "görünmüyor" yayınlandı, görüntüde engel yok. Kaybolmadan sonra insan hep aynı hızla yürüyordu ve hemen bulundu; gerçek modelin yeniden bulması ayrıca ölçüldü: yürüyerek giren insanda ~0,3 sn, kenarda yarım duranda 2,4–3,2 sn, 30 m'nin ötesinde 6 sn'ye kadar (`../2026-12-24-m06-yeniden-bulma/sonuc.md`).

## Ölçümde bulunan ve düzeltilen hata

`sim_rota` mesajı sime bazen ulaşmıyordu ama "Gönderildi" yazıyordu: 152 mesajdan en az 4'ü (3 hız, 1 rota). Hız ulaşmayınca insan rotanın kendi hızlarıyla, 6 m/s'ye kadar yürüyordu. Bu dört koşu sayılmadı ve yinelendi. `sim_rota` artık eklentinin mesajı aldığını doğruluyor, almadıysa yeniden gönderiyor, hiç ulaşmazsa hata veriyor. Hızın kayda yazılması (`deneme.yaml`, `sim.insan_hizi`) hatayı görünür kıldı: eski kayıtlarda `--hiz` kullanıldıysa oradaki değere bakılmalı.

## Yeniden üretmek

`tez/sim/takip_olcumu.py` (kullanımı dosyanın başında; C için `--bolum c`, D için `--bolum d` ve `d3`). D'nin 60 koşusu 3 sim yan yana ~75 dk sürdü, koşu başına en çok ~120 MB; Autopilot `8af0cf8217`, Vision `a243d2f`. 72 koşu 3 sim yan yana ~2 saat sürer, ~17 GB yer tutar (yarısı Gazebo'nun oynatma kaydı). Kullanılan kod: Autopilot bu dal, Vision `6afefae`; sim hızı bütün koşularda en az 0,95.
