# Sonuç: mod nerede açılmalı, mesaj kesilirse ne oluyor, yön ne kadar doğru

24–25.12.2026, hepsi simde. Ölçüt ve geçerlilik kuralları koşulardan önce yazıldı (`spec.md`).

## 1. Modu açma

Dron 9 m'de asılı, varsayılan ayar, yön ground truth'tan; 54 koşunun 54'ü geçerli. Sayılar üç tekrarın en kötüsüdür.

| İnsan | Açılışta uzaklık (m) | Sonuç | Görüntüde (%) | Yerine oturma (sn) | Hedefsiz bekleyiş | En büyük eğim (°) | En yakın (m) | En uzak (m) |
|---|---|---|---|---|---|---|---|---|
| duran | 7 | tuttu 3/3 | 98,7 | 4,2 | 2 | 9 | 7,1 | 12,1 |
| duran | 9 | tuttu 3/3 | 100,0 | 2,5 | 0 | 10 | 8,8 | 12,1 |
| duran | 12 | tuttu 3/3 | 100,0 | 0,0 | 0 | 1 | 11,7 | 12,1 |
| duran | 16 | tuttu 3/3 | 100,0 | 3,0 | 0 | 11 | 11,8 | 16,2 |
| duran | 20 | tuttu 3/3 | 98,9 | 5,6 | 2 | 10 | 11,8 | 19,8 |
| duran | 25 | zorlandı 3/3 | 94,6 | 11,7 | 9 | 9 | 11,9 | 24,8 |
| kenar | 9 | tuttu 3/3 | 100,0 | 2,5 | 0 | 9 | 9,1 | 12,1 |
| kenar | 12 | tuttu 3/3 | 100,0 | 0,0 | 0 | 1 | 11,8 | 12,1 |
| kenar | 20 | tuttu 3/3 | 98,9 | 5,8 | 2 | 11 | 11,9 | 19,9 |
| uzaklaşan | 9 | tuttu 3/3 | 100,0 | 0,0 | 0 | 7 | 9,1 | 15,0 |
| uzaklaşan | 12 | tuttu 3/3 | 100,0 | 0,0 | 0 | 4 | 12,1 | 14,9 |
| uzaklaşan | 16 | tuttu 3/3 | 99,5 | 5,9 | 1 | 12 | 14,7 | 17,6 |
| uzaklaşan | 20 | bıraktı 3/3 | 64,4 | – | 25 | 10 | 20,1 | 36,3 |
| yaklaşan | 12 | tuttu 3/3 | 100,0 | 0,0 | 0 | 4 | 9,1 | 11,9 |
| yaklaşan | 16 | tuttu 3/3 | 100,0 | 0,4 | 0 | 9 | 9,0 | 15,9 |
| yaklaşan | 20 | tuttu 3/3 | 99,4 | 2,2 | 1 | 11 | 9,0 | 19,9 |
| yana | 12 | tuttu 3/3 | 100,0 | 0,0 | 0 | 1 | 12,0 | 14,9 |
| yana | 20 | tuttu 3/3 | 98,5 | 5,5 | 3 | 10 | 13,4 | 20,1 |

"Yerine oturma": uzaklığın, istenenin (11,9 m) yanında kaldığı an; duran insanda 1 m, yürüyende 3,5 m sınırla. 0,0, açılışta zaten sınırın içinde demektir.

- **7–16 m arasında ölçülen her hücrede mod insanı tuttu:** duran, kenarda duran, uzaklaşan, yaklaşan ve yana yürüyen insanda 3/3.
- **20 m'de insanın yaptığına bağlı.** Duran, yaklaşan ve yana yürüyen insan tutuldu; uzaklaşan insan 3/3 bırakıldı (18–19. sn'de Hold).
- **25 m'de** duran insan bırakılmadı ama 9 kez gözden kaçtı; yerine 12 sn'de oturdu.
- İnsanın 30° kenarda olması sonucu değiştirmedi.

**Uzakta neden kopuyor** (kayıttan; üç tekrarda da aynı):

1. Mod açılınca dron insana yaklaşmak için hızlanıyor, burnu 9–10° eğiliyor. Kamera gövdeye sabit olduğundan aşağı bakıyor; uzaktaki insan görüntünün üst kenarından çıkıyor (ilk saniyede tamamı).
2. Zincir "hedef yok" diyor, mod fren yapıyor, burun kalkıyor, insan yeniden görünüyor. 0,7 sn'de bir yineleniyor.
3. Dron bu yüzden 2 m/s yerine ortalama 0,7 m/s ile gidiyor. İnsan 1,4 m/s ile uzaklaşınca ara açılıyor ve 18–19. sn'de mod Hold'a geçiyor. Duran insanda ara yavaş da olsa kapanıyor ve takip kurtuluyor.

16 m'de insan üst kenardan yalnız bir kez taşıyor (görünen pay en az %24, mod 0,16 sn bekliyor); dron hızlanıp arayı kapatabiliyor.

### Gerçek modelle

Seçilen 10 hücre, 3'er tekrar (sim 0,3 hızda, Pi zamanlaması); 30 koşunun 30'u geçerli.

| İnsan | Açılışta uzaklık (m) | Sonuç | Görüntüde (%) | Yerine oturma (sn) | Hedefsiz bekleyiş | En büyük eğim (°) | En yakın (m) | En uzak (m) |
|---|---|---|---|---|---|---|---|---|
| duran | 7 | tuttu 3/3 | 98,3 | 4,3 | 2 | 10 | 7,1 | 12,1 |
| duran | 20 | tuttu 3/3 | 98,8 | 6,4 | 8 | 11 | 11,8 | 19,8 |
| kenar | 9 | tuttu 3/3 | 100,0 | 2,4 | 0 | 9 | 9,0 | 12,1 |
| kenar | 20 | tuttu 3/3 | 98,9 | 5,7 | 2 | 11 | 11,8 | 19,8 |
| uzaklaşan | 9 | tuttu 3/3, **ama ara açılıyor** | 100,0 | – | 34 | 11 | 9,1 | 19,7 |
| uzaklaşan | 16 | **bıraktı 3/3** | 92,5 | – | 59 | 12 | 16,0 | 32,7 |
| yaklaşan | 12 | tuttu 3/3 | 100,0 | 0,0 | 0 | 4 | 9,2 | 12,0 |
| yaklaşan | 20 | tuttu 3/3 | 99,3 | 2,2 | 1 | 11 | 9,1 | 20,0 |
| yana | 12 | tuttu 3/3, **ama ara açılıyor** | 100,0 | – | 17 | 10 | 11,9 | 18,7 |
| yana | 20 | tuttu 3/3 | 98,2 | – | 14 | 10 | 13,3 | 20,1 |

- **Duran ve yaklaşan insanda ground truth ile aynı:** ölçülen her uzaklıkta tuttu.
- **Uzaklaşan insanda daha kötü:** 16 m'de ground truth 3/3 tutmuştu, gerçek model 3/3 bıraktı (açılıştan 24–28 sn sonra).
- **Uzaklaşan 9 m ve yana 12 m'deki "tuttu"ya güvenilmemeli.** Ölçüt 30 sn'ye bakıyor. Bu sürenin sonunda uzaklık, ground truth'taki 14,9 m yerine 16,0–19,3 m (uzaklaşan) ve 17,3–18,6 m (yana). Uzaklaşan insanda ara koşunun sonunda hâlâ 0,8–1,0 m/s ile açılıyor. Daha uzun koşularda gerçek modelle 1,4 m/s yürüyen insan 12 koşunun 11'inde bırakılmıştı (`../2026-12-22-m06-takip-olcumu/sonuc.md`, C).

**Neden:** model, görüntüdeki insanı bazı karelerde bulamıyor; her birinde "hedef yok" gidiyor ve dron fren yapıyor. 16 m'de uzaklaşan insanda 163 frenin 157'si, insanın en az yarısı görünürken başladı (ground truth bunların hepsinde yön verirdi), 102'si bütünüyle görünürken. Fren dronu yavaşlatıyor, ara açılıyor, uzaktaki insanı model daha çok kaçırıyor:

| Uzaklık (m), insan bütünüyle görüntüde | Kare | Modelin bulamadığı (%) |
|---|---|---|
| 0–9 | 173 | 0,0 |
| 9–12 | 12449 | 0,1 |
| 12–16 | 11067 | 0,9 |
| 16–20 | 3720 | 4,2 |
| 20–25 | 653 | 7,7 |
| 25–30 | 263 | 26,2 |

Kareler bağımsız değildir (30 koşudan art arda alınmış); oranlar kabaca okunmalı.

## 2. Mesaj kesintisi

Vision zinciri 15 sn'de bir donduruldu; 15 koşunun 15'i geçerli. "Hedef yok" sütunu karşılaştırma içindir (`2026-12-22-m06-takip-olcumu`, D2).

| İnsan ve ayar | Süre | Hiç mesaj gelmiyor | Aynı sürede "hedef yok" geliyor |
|---|---|---|---|
| 1,4 m/s, varsayılan | 0,4 sn (D2: 0,5) | izliyor 3/3, hiç duraksamadan | izliyor 3/3, her seferinde fren |
| 1,4 m/s, varsayılan | 0,8 sn | izliyor 3/3, her seferinde fren | izliyor 3/3, her seferinde fren |
| 2,5 m/s, `AF_VEL_MAX` 5 | 0,2 sn | **izliyor 3/3**, hiç duraksamadan | **kaybetti 3/3** (28–38. sn) |
| 2,5 m/s, `AF_VEL_MAX` 5 | 0,4 sn (D2: 0,5) | **izliyor 3/3**, hiç duraksamadan | **kaybetti 3/3** (27–37. sn) |
| 2,5 m/s, `AF_VEL_MAX` 5 | 0,8 sn | kaybetti 3/3 (25–33. sn) | kaybetti 3/3 (24–32. sn) |

PX4'ün kaydındaki gerçek sessizlik istenenden biraz uzundur: 0,2 → en çok 0,29; 0,4 → en çok 0,50; 0,8 → en çok 0,92 sn.

- **Yarım saniyeye kadar sessizlik takibi hiç etkilemiyor.** Mod kendi kestirimiyle sürdürüyor (`AF_DATA_TOUT` 0,5 sn): bekleme yok, uzaklık hatası ve eğim kesintisiz koşuyla aynı (2,5 m/s'de %95 sınırı 5,1 m, en büyük eğim 9°).
- **Zararı veren kısa boşluk değil, boşlukta gönderilen "hedef yok" mesajı.** Aynı 2,5 m/s'de 0,2 sn'lik "hedef yok" üç kez de koparıyor.
- **0,5 sn'den uzun sessizlik "hedef yok" gibidir:** mod fren yapıyor; yürüyüşte toparlıyor, 2,5 m/s'de koparıyor.
- Dondurulan program uyanınca biriken eski kareler takibi bozmadı.

Gönderen tarafın "hedef yok"u 0,3 sn bekletmesi önerisi (takip ölçümü, sonuç) böylece ground truth ile 2,5 m/s'de de destekleniyor: 0,4 sn'lik boşluk zararsız. Öneri 1,4 m/s'de gerçek modelle birer koşu denenmişti; gerçek modelle 2,5 m/s'de hâlâ denenmedi. Karar, modu ve göndericiyi yazanlarındır.

## 3. Yönün doğruluğu

Gerçek modelin bulduğu yön, aynı karenin gerçek yönüyle karşılaştırıldı: 48 koşu (takip 12, yeniden bulma 6, mod açma 30), dron ~9 m'de, insan bütünüyle görüntüde. "Yerdeki sapma", yönün gösterdiği yerin insanın gerçek yerinden uzaklığıdır.

| Yatay uzaklık (m) | Kare | Yön farkı medyan (°) | %95 sınırı (°) | Yerdeki sapma medyan (m) | %95 sınırı (m) |
|---|---|---|---|---|---|
| 0–9 | 1227 | 0,27 | 0,62 | 0,07 | 0,17 |
| 9–13 | 27991 | 0,21 | 0,67 | 0,07 | 0,21 |
| 13–16 | 16938 | 0,21 | 0,41 | 0,09 | 0,17 |
| 16–20 | 8038 | 0,16 | 0,31 | 0,10 | 0,23 |
| 20–25 | 3788 | 0,13 | 0,30 | 0,11 | 0,27 |
| 25–30 | 1510 | 0,11 | 0,22 | 0,11 | 0,29 |
| 30–45 | 937 | 0,11 | 0,21 | 0,17 | 0,39 |

- **Bulunan insanın yönü her uzaklıkta yeterince doğru:** karelerin %95'inde yerdeki sapma 0,4 m'nin altında. Takibi bozan yönün hatası değil, yönün hiç gelmemesi.
- Dronun eğimi (0–10°) farkı artırmıyor: %95 sınırı 0,4–0,6°.
- En büyük fark drona doğru yürüyen insanda: yön dikeyde medyan 0,3° yukarıyı gösteriyor.
- Bu, simin kusursuz kamera modeliyle bulunan alt sınırdır. Gerçek dronda kameranın takılma açısı, mercek bozulması ve Pixhawk'ın eğim hatası buna eklenir.

## İlk uçuş için

Simdeki sonuca göre öneri; karar uçuşu yapacak ekibindir (dron ~9 m'de, varsayılan ayar):

1. **Mod, insan 9–16 m uzakta ve bütünüyle görüntüdeyken, dururken açılsın.** 7 m'de açılınca insan kısa süre kadrajdan taşıyor, 20 m'de dron yaklaşırken birkaç kez fren yapıyor.
2. **İlk deneme duran insanla, sonra drona doğru yürüyenle yapılsın.** Gerçek modelle ölçülen bütün koşularda tutan bu ikisi.
3. **"Hedef yok" kuralı bugünkü gibi kalırsa uzaklaşan insanın bırakılması beklenmeli.** Gönderen taraf 0,3 sn'den kısa boşlukta "hedef yok" yerine susarsa takip sürüyor: 0,4 sn'lik sessizlik ground truth ile zararsız (bölüm 2), kural gerçek modelle birer koşuda bütün rotayı izletti (takip ölçümü, C). Kuralla mod açma sonradan ölçüldü: `../2026-12-25-m06-hedef-yok-bekletme/sonuc.md`.
4. Dron bırakırsa Hold'a geçiyor. Pilot modu yeniden açmadan önce insana 9–16 m'ye kadar yaklaşsın.

## Bu sonucun kapsamadıkları

- Dron açılışta hep asılıydı ve 9 m'deydi; hareket ederken ya da başka yükseklikte açma denenmedi.
- Her koşuda mod açıldıktan sonraki 30 sn ölçüldü; "tuttu" daha uzun süre tutacağı anlamına gelmez.
- Gerçek modelle yalnız 10 hücre koşuldu; duran insanda 9–16 m arası ve 20 m'de uzaklaşan insan gerçek modelle denenmedi.
- "Hedef yok" sınırı (insanın yarısı) simin kuralıdır; ground truth'lu koşularda uzaktaki insanın ne zaman kaybolduğunu bu belirliyor.
- Kesinti, süreci dondurarak yapıldı. Kabloda ya da telemetride tek tek düşen mesajlar denenmedi.
- Gerçek kamera, ışık, başka insanlar ve Hailo'nun INT8 modeli yok.
