# Sonuç: AUTO FOLLOW insanı hangi hızda ve gecikmede izliyor

22.12.2026. 72 geçerli koşu (4 hız × 2 zamanlama × 3 ayar × 3 tekrar), hepsi simde. Ölçüt ve geçerlilik kuralları koşulardan önce yazıldı (`spec.md`).

## Kısa cevap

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

## İlk uçuş için önerilen sınırlar

| | Ayar | İnsan |
|---|---|---|
| 1. adım | varsayılan: `AF_VEL_MAX` 2, `AF_K_FF` 0 | yürüyüş, en çok 1,4 m/s |
| 2. adım, 1. adım sorunsuzsa | `AF_VEL_MAX` 5, `AF_K_FF` 0 | hafif koşu, en çok 2,5 m/s |

- `AF_K_FF` 0 kalır.
- İnsan drona doğru koşmaz.
- 2. adımdan önce uçuş kaydından gecikme (`auto_follow_status.latency`) okunur: sonuç 60 ms medyan içindir, 144 ms'de 2,5 m/s kaybediliyor.

Bunlar ölçülmüş en yüksek hızlardır; 1,4 ile 2,5 ve 2,5 ile 3,5 arası ölçülmedi, tahmin de edilmez.

## Bu sonucun kapsamadıkları

- **Algılama kusursuzdu:** yön simin gerçek değerinden geliyor. Gerçek model insanı kaçırdığında ne olacağı ölçülmedi (C koşuları).
- Tek yükseklik (9 m), tek kamera açısı (35°), rüzgâr yok, düz alan, tek insan.
- Pi'nin 45 ms'si Pi'deki tespit programının ölçümünden alındı; Pixhawk'a seri hatla gönderim henüz yok.

## Ölçümde bulunan ve düzeltilen hata

`sim_rota` mesajı sime bazen ulaşmıyordu ama "Gönderildi" yazıyordu: 152 mesajdan en az 4'ü (3 hız, 1 rota). Hız ulaşmayınca insan rotanın kendi hızlarıyla, 6 m/s'ye kadar yürüyordu. Bu dört koşu sayılmadı ve yinelendi. `sim_rota` artık eklentinin mesajı aldığını doğruluyor, almadıysa yeniden gönderiyor, hiç ulaşmazsa hata veriyor. Hızın kayda yazılması (`deneme.yaml`, `sim.insan_hizi`) hatayı görünür kıldı: eski kayıtlarda `--hiz` kullanıldıysa oradaki değere bakılmalı.

## Yeniden üretmek

`tez/sim/takip_olcumu.py` (kullanımı dosyanın başında). 72 koşu 3 sim yan yana ~2 saat sürer, ~17 GB yer tutar (yarısı Gazebo'nun oynatma kaydı). Kullanılan kod: Autopilot bu dal, Vision `6afefae`; sim hızı bütün koşularda en az 0,95.
