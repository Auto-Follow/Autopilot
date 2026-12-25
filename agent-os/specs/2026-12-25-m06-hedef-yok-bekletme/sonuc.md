# Sonuç: "hedef yok"u 0,3 sn bekletmek takibi kurtarıyor

25.12.2026, hepsi simde. 30 koşunun 30'u geçerli; ölçüt koşulardan önce yazıldı (`spec.md`) ve **sağlandı**. Sayılar üç tekrarın en kötüsüdür.

**Kısa cevap:** Gerçek modelle 1,4 m/s yürüyen ve uzaklaşan insan, bugünkü davranışta bırakılıyor; kuralla bütün rotada izleniyor. Kural yalnız kısa kaçırmaları kurtarır: insan görüntüden gerçekten çıkarsa (20 m'de uzaklaşan insan) yetmez.

Kuralın uygulandığı, zincirin 27 koşudaki kaydından denetlendi: "hedef yok" insan son görüldükten en erken 0,30 sn sonra gitti (kuralsız 0,03), art arda iki mesajın arası en çok 0,33 sn oldu. Modun beklediği 0,5 sn (`AF_DATA_TOUT`) hiç dolmadı.

## 1. Modu açma, gerçek model

| İnsan | Açılışta uzaklık (m) | Kuralsız | Son 5 sn'de ara (m/s) | Frenleme | Kuralla | Son 5 sn'de ara (m/s) | Frenleme |
|---|---|---|---|---|---|---|---|
| uzaklaşan | 9 | tuttu 3/3, ara açılıyor | 0,4 | 34 | **tuttu 3/3** | 0,0 | 0 |
| uzaklaşan | 16 | **bıraktı 3/3** | 1,3 | 59 | **tuttu 3/3** | 0,0 | 0 |
| uzaklaşan | 20 | koşulmadı (ground truth: bıraktı 3/3) | – | – | zorlandı 3/3, ara açılıyor | 0,5 | 26 |
| yana | 12 | tuttu 3/3, ara açılıyor | 0,4 | 17 | **tuttu 3/3** | 0,0 | 0 |
| duran | 20 | tuttu 3/3 | 0,0 | 8 | tuttu 3/3 | 0,0 | 1 |

"Frenleme": modun hedefsiz bekleyişe geçme sayısı.

- **Uzaklaşan ve yana yürüyen insanda uzaklık 15 m'ye oturuyor ve orada kalıyor**; ground truth ile aynı değer (14,9 m).
- **Kuralsız 16 m, 30 sn'lik sürenin sınırında:** üç koşuda mod 24–28. sn'de bıraktı. Birleştirmeden sonra denetim için yapılan dördüncü kuralsız koşu (sayılara katılmadı) süre bitmeden bırakmadı, ama 51 kez frenledi; ara 25,6 m'ye çıkmıştı ve 0,9 m/s ile açılıyordu. Aynı anda yinelenen kurallı koşu yine 0 frenlemeyle tuttu (en uzak 17,1 m). Kuralın etkisini "bıraktı" sözcüğünden çok frenleme sayısı ve aranın açılma hızı gösteriyor.
- **20 m'de uzaklaşan insan yine izlenemiyor.** Üç koşuda zincir 87 kez "hedef yok" dedi; 87'sinde de insanın yarısından çoğu görüntünün dışındaydı, yani neden modelin kaçırması değil: dron hızlanırken burnu eğiliyor, gövdeye sabit kamera aşağı bakıyor, insan üst kenardan ~0,5 sn çıkıyor. 30 sn'nin sonunda uzaklık 30–31 m.

## 2. Bütün rota, gerçek model

| İnsan | Ayar | Kuralsız | Kuralla |
|---|---|---|---|
| 1,4 m/s | varsayılan | **kaybetti 3/3** (düz, 44–51. sn; 70 frenleme) | **izliyor 3/3**, bütün rota, 0 frenleme |
| 2,5 m/s | `AF_VEL_MAX` 5 | izliyor 3/3, 3 frenleme | izliyor 3/3, 0 frenleme |

1,4 m/s'de kuralla uzaklık hatasının %95 sınırı 2,9 m, en büyük eğim 6°; ground truth ile 2,9 m ve 5°.

**2,5 m/s kuralsız da izlendi; bu beklenmiyordu** (takip ölçümü, C bölümü bu koşuyu "1,4 m/s izlenmiyor" diye atlamıştı). Nedeni modelin bu insanı neredeyse hiç kaçırmaması. İnsan bütünüyle görünürken kaçırılan kare:

| Uzaklık (m) | 1,4 m/s, kuralsız | 2,5 m/s, kuralsız |
|---|---|---|
| 14–16 | %2,9 (1092 kare) | %0,0 (4808 kare) |
| 16–18 | %6,8 (874 kare) | %0,04 (4585 kare) |

Sim 2 m/s'nin üstünde yürüme yerine koşma animasyonunu oynatıyor; en olası açıklama, modelin koşan duruşu daha kolay tanıması. Ayrıca denenmedi. 1,4 m/s'de kuralla da kaçırmalar düz bölümde toplanıyor (%3,8; rotanın öbür bölümlerinde %0,0). **Kaçırma oranı yalnız uzaklığa bağlı değil**; bu yüzden gerçek uçuşa sayı olarak taşınamaz.

## 3. İnsan gerçekten kaybolunca (ground truth, 2,5 m/s, 15 sn'de bir)

| Görünmediği süre | Kuralsız | Kuralla |
|---|---|---|
| 0,2 sn | **kaybetti 3/3** (28–38. sn) | **izliyor 3/3**, hiç frenlemeden |
| 0,5 sn | **kaybetti 3/3** (27–37. sn) | kaybetti 1/3 (37. sn); 2/3 rotayı bitirdi ama zorlanarak |

- 0,5 sn'de kural freni yalnız geciktiriyor. Sonra aynı döngü kuruluyor: fren, hızlanma, burnun eğilmesi, insanın üst kenardan çıkması. Rotayı bitiren iki koşuda ara 28 ve 38 m'ye açıldı, ancak insan durup kalkmaya ya da dönmeye başlayınca kapandı.
- **Bedeli:** insan gerçekten kaybolduğunda dron 0,3 sn daha geç fren yapıyor. Ölçülen koşularda bunun zararı görülmedi.

## Öneri

Karar, modu ve göndericiyi yazanlarla ortak arayüzündür (m05); burada bir şey değiştirilmedi.

1. **Gönderen taraf, insanı 0,3 sn boyunca bulamadan "hedef yok" demesin, o ana kadar sussun.** m15'te değişiklik gerekmiyor.
2. Kural varsa ilk uçuşların sırası: duran, yaklaşan, sonra uzaklaşan insan. Mod yine 9–16 m'de açılsın.
3. 20 m'de uzaklaşan insanda mod açılmasın; kural bunu çözmüyor.

Kural yoksa önceki öneri geçerli: uzaklaşan insanla denenmesin (`../2026-12-24-m06-mod-acma/sonuc.md`).

## Bu sonucun kapsamadıkları

- Yalnız 0,3 sn, 9 m yükseklik, rüzgârsız hava denendi. 6 m, 15 m ve rüzgârda kural birer koşuyla denenmişti (takip ölçümü, C).
- 20 m'de uzaklaşan insan gerçek modelle kuralsız koşulmadı; karşılaştırma ground truth iledir.
- Mod açma koşuları 30 sn sürer.
- Model YOLOv8s ONNX, görüntü simin. Hailo'nun INT8 modeli ve gerçek kamera başka oranda kaçırır; 0,3 sn'nin yetip yetmediğini gerçek görüntüdeki **en uzun kaçırma süresi** belirler.
