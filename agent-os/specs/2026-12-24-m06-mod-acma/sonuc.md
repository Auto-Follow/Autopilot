# Sonuç: mod nerede açılmalı, mesaj kesilirse ne oluyor, yön ne kadar doğru

24.12.2026, hepsi simde. Ölçüt ve geçerlilik kuralları koşulardan önce yazıldı (`spec.md`).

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

MODEL_BOLUMU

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

YON_BOLUMU

## İlk uçuş için

UCUS_BOLUMU

## Bu sonucun kapsamadıkları

- Dron açılışta hep asılıydı ve 9 m'deydi; hareket ederken ya da başka yükseklikte açma denenmedi.
- "Hedef yok" sınırı (insanın yarısı) simin kuralıdır; ground truth'lu koşularda uzaktaki insanın ne zaman kaybolduğunu bu belirliyor.
- Kesinti, süreci dondurarak yapıldı. Kabloda ya da telemetride tek tek düşen mesajlar denenmedi.
- Gerçek kamera, ışık, başka insanlar ve Hailo'nun INT8 modeli yok.
