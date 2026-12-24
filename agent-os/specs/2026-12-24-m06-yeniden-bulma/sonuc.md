# Sonuç: görüntüye dönen insan kaç saniyede bulunuyor

24.12.2026. 6 geçerli koşu, 24 dönüş, hepsi simde ve gerçek modelle (YOLOv8s, eşik 0,4). Dron 9 m'de asılı, AUTO FOLLOW kapalı. Tanımlar koşulardan önce yazıldı (`spec.md`).

## Kısa cevap

- **24 dönüşün 24'ünde insan bulundu.**
- **Durmadan giren insan hemen bulunuyor.** Sol ve yakın kenardan (6–16 m) girince model onu en geç 0,33 sn'de buluyor ve en az 1 sn kesintisiz görüyor (12/12). İnsanın dörtte biriyle beşte ikisi arası görünürken.
- **Kenarda yarım duran insan görülmüyor.** Sağ kenarda insan yarısı görünürken 1,5 sn bekliyor; model bu sürede onu neredeyse hiç bulmuyor. Yürümeye başlayınca 0,3–1,2 sn içinde kesintisiz görüyor. Toplam 2,4–3,2 sn.
- **Uzakta (30–35 m) saniyeler sürüyor.** İlk bulma 1,6–2,6 sn, kesintisiz görme 1,6–5,8 sn.
- **Kadraj boşken yanlış alarm yok:** 3868 karenin hiçbirinde kutu yok (sahnede başka insan yoktur).

## Tablo

Hücre: üç tekrarın medyanı (en kötüsü); süreler sim saniyesi. "Kesintisiz": sonrasındaki 1 sn boyunca her karede bulunduğu ilk an. "Yarısı görününce" eksi ise yarısı görünmeden bulunmuştur.

| İnsan (m/s) | Kenar | Bulundu | İlk bulma (sn) | Yarısı görününce (sn) | Görünen pay (%) | Kesintisiz (sn) | O anda görünen pay (%) |
|---|---|---|---|---|---|---|---|
| 1,4 | sağ (duraklı) | 3/3 | 2,38 (2,44) | −0,06 (−0,06) | 40 (21) | 2,84 (3,17) | 96 (45) |
| 1,4 | sol | 3/3 | 0,20 (0,26) | −0,16 (−0,13) | 20 (12) | 0,30 (0,33) | 28 (26) |
| 1,4 | yakın | 3/3 | 0,30 (0,33) | −0,26 (−0,23) | 25 (22) | 0,30 (0,33) | 25 (22) |
| 1,4 | uzak (duraklı) | 3/3 | 2,21 (2,64) | −0,23 (0,07) | 48 (45) | 5,34 (5,84) | 70 (67) |
| 3,5 | sağ (duraklı) | 3/3 | 0,36 (2,28) | −0,16 (−0,10) | 35 (21) | 3,13 (3,17) | 100 (100) |
| 3,5 | sol | 3/3 | 0,16 (0,16) | −0,06 (−0,04) | 36 (16) | 0,16 (0,16) | 40 (36) |
| 3,5 | yakın | 3/3 | 0,20 (0,23) | −0,13 (−0,13) | 26 (22) | 0,20 (0,23) | 26 (22) |
| 3,5 | uzak (duraklı) | 3/3 | 1,65 (1,82) | −0,10 (0,00) | 48 (48) | 2,01 (4,52) | 52 (52) |

"İlk bulma" tek başına yanıltır: sağ kenarda altı dönüşün üçünde model insanı ilk 0,4 sn'de bir an yakaladı, sonra duruş boyunca kaybetti. AUTO FOLLOW'u ilgilendiren sayı "kesintisiz"dir, çünkü tek kaçan kare dronu durduruyor.

## Neden

İnsanın bir parçası görünürken modelin onu bulduğu karelerin payı (bütün geçişler, çıkarken ve girerken):

| Görünen pay | Sağ, sol, yakın kenar: yürürken ya da koşarken | Aynı kenarlarda dururken | Uzak kenar: yürürken ya da koşarken |
|---|---|---|---|
| %20–30 | %14 | %0 | %0 |
| %30–40 | %28 | %0 | %0 |
| %40–50 | %71 | %0 | %1 |
| %50–60 | %84 | %4 | %37 |
| %60–80 | %94 | %5 | %72 |
| %80–100 | %98 | – | %100 |

- **Duruş (sağ kenar):** duran insan 506 karenin 2'sinde bulundu. %30'un üstündeki duruşların hepsi sağ kenardadır: insan kameraya yandan, kolları gövdesinde duruyor ve kadrajda ince bir şerit kalıyor. Bu, her duruşun görülmediği anlamına gelmez: uzak kenarda kameraya dönük duran insanın belden aşağısı karelerin %17–100'ünde bulundu.
- **Uzaklık (uzak kenar):** 30–35 m'de insan ~90 piksel boyunda; yarısı ~45 piksel. Yürürken güvenle bulunması için en az %60'ı görünmeli.

## Uçuş için anlamı

- İnsan görüntüden çıkıp AUTO FOLLOW Hold'a geçtiyse pilot modu insanın **tamamı görüntüye girdikten sonra** açmalı; ~16 m'ye kadar 1 sn beklemek yeter.
- 30 m'nin ötesinde ~6 sn beklemeli ya da insanı yaklaştırmalı.
- "Hedef yok" 0,3 sn bekletilse de (takip ölçümü, C) kenarda yarım duran insanda takip kopar: kayıp 1 sn'yi geçiyor.

Bunlar öneridir; mod açıkken yeniden bulma ve pilotun modu yeniden açması denenmedi.

## Bu sonucun kapsamadıkları

- Sayılar simin görüntüsündendir. Gerçek kamerada, gerçek insanda ve Hailo'nun INT8 modelinde başka olur.
- Tek insan, tek duruş biçimi, düz alan, tek kamera açısı (35°), 9 m. Başka insanların olduğu yerde yanlış alarm ölçülmedi.
- Rota sağ ve uzak kenardan duraklı, sol ve yakın kenardan duraksız girer. Bu yüzden "sağ kenar soldan kötü" denemez.
- Süreler modelin karesinden ölçülür; yön PX4'e ~0,06 sn sonra ulaşır.

## Yeniden üretmek

`tez/sim/yeniden_bulma.py` (kullanımı dosyanın başında). Koşu ~5–7 dk ve ~50 MB; 2 sim yan yana 5 koşu 15 dk sürdü. Kullanılan kod: Autopilot bu dal, Vision `a243d2f`; sim hızı bütün koşularda 0,30.
