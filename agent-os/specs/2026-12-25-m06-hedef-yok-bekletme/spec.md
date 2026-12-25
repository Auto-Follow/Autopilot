# "Hedef yok"u 0,3 sn bekletmek: takip kurtuluyor mu?

Yol haritası m06 (ölçüm); zincirdeki seçenek m12. 25.12.2026. Ölçütler koşulardan önce yazıldı.

## Soru

Gerçek model, görüntüdeki insanı bazı karelerde bulamıyor. Vision zinciri her birinde "hedef yok" gönderiyor, AUTO FOLLOW (m15) hemen fren yapıyor ve uzaklaşan insan arayı açıyor (`../2026-12-24-m06-mod-acma/sonuc.md`). Kural: gönderen taraf, insan 0,3 sn boyunca bulunamadan "hedef yok" demez, o ana kadar hiç mesaj göndermez.

Kural daha önce yalnız 1,4 m/s'de, birer koşuyla ve depo dışı bir taslakla denendi (`../2026-12-22-m06-takip-olcumu/sonuc.md`, C). Burada üç şey ölçülür:

1. Uzaklaşan insanda mod açılınca takip sürüyor mu?
2. Bütün rota, 1,4 ve 2,5 m/s'de, gerçek modelle izleniyor mu?
3. İnsan gerçekten kaybolduğunda (0,2 ve 0,5 sn) kural ne kazandırıyor?

## Zincirdeki seçenek (Vision, m12)

- Preset'te `gonderici.yok_bekletme_s` [sn]; varsayılan **0 = bugünkü davranış**. Ortak preset'lerin hiçbiri değişmez.
- İnsan en son `t` anındaki karede bulunduysa, `t + yok_bekletme_s`'den önceki hedefsiz karelerin kararı "yok" yerine "bekle" olur: o kare için mesaj gitmez.
- Hiç insan bulunmadıysa ve sim yeniden başladıysa bekletme yoktur.
- Seçenek ölçüm içindir. Kuralın kendisi Pi ↔ Pixhawk arayüzünün kararıdır (ortak spec, m05); burada karar verilmez.

m15'in kodu, ayarları ve uçuştaki Pi programı değişmez. m15'in yazılı davranışı: mesaj gelmezse 0,5 sn (`AF_DATA_TOUT`) kendi kestirimiyle sürdürür.

## Koşular

Dron 9 m'de, Pi zamanlaması (45 ms, 30 kare/sn), rüzgâr yok, 3 tekrar.

| Bölüm | Koşu | Koşul |
|---|---|---|
| 1. Mod açma (`mod_acma.py`, `_modelbekle`) | uzaklaşan 9, 16, 20 m; yana 12 m; duran 20 m | gerçek model + kural |
| 2. Bütün rota (`takip_olcumu.py --bolum f`) | 1,4 m/s varsayılan; 2,5 m/s `AF_VEL_MAX` 5 | gerçek model + kural |
| | 2,5 m/s `AF_VEL_MAX` 5 | gerçek model, kuralsız (karşılaştırma; hiç koşulmamıştı) |
| 3. Kaybolan insan (`--bolum f`) | 2,5 m/s `AF_VEL_MAX` 5; 15 sn'de bir 0,2 ve 0,5 sn görünmez | ground truth + kural |

15 + 15 = 30 koşu. Kuralsız karşılıkları eldedir (mod açma; takip ölçümü A, C, D2).

## Ölçü

Tanımlar önceki iki ölçümünkidir: mod açmada "tuttu / zorlandı / bıraktı", rotada "izliyor / zorlanıyor / kaybetti". 30 sn'lik mod açmada sonuç yetmediği için ayrıca **sürenin son 5 sn'sinde uzaklığın değişme hızı** verilir (m/s; artı: ara açılıyor).

Kural işe yarıyor denmesi için: 1. bölümde uzaklaşan 9 ve 16 m ile yana 12 m 3/3 "tuttu" ve son 5 sn'de ara 0,2 m/s'den hızlı açılmıyor; 2. bölümde 1,4 m/s 3/3 bütün rota "izliyor". 20 m ve 2,5 m/s için beklenti yazılmaz.

## Geçerli koşu

Önceki ölçümlerin kuralları, iki değişiklikle (kural mesaj sayısını azalttığı için):

- Saniyedeki yön sayısı yerine zincirin **karar verdiği kare sayısı** (en az 27/sn).
- 3. bölümde modun bekleyişi yerine, insanın zincirde bulunamadığı aralıkların sayısı (istenen sürenin en az 0,8'i) saklama sayısından en çok 1 eksik.

## Bilinen sınırlar

- 0,3 sn dışında değer, 9 m dışında yükseklik ve rüzgâr denenmez.
- Kaçırma oranı simin görüntüsü ve YOLOv8s ONNX içindir; Hailo'nun INT8 modeli ve gerçek kamera başka oran verir.
- Kuralın bedeli: insan gerçekten kaybolunca dron 0,3 sn daha geç fren yapar.
