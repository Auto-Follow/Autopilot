# AUTO FOLLOW ile PX4'ün Follow Target modu aynı rotada

Yol haritası m06 (ölçüm). 25.12.2026. Ölçütler koşulardan önce yazıldı.

## Soru

PX4'ün hazır bir takip modu var: Follow Target. İnsanı kamerayla değil, insanın telefonunun GPS konumuyla izler. Tezin modu AUTO FOLLOW (m15) insanı kameradan gelen yönle izler. Aynı insan aynı rotayı yürürken:

1. İnsan ne kadar görüntüde kalıyor?
2. Uzaklık ne kadar tutuluyor, dron insana en çok ne kadar yaklaşıyor?
3. Dron ne kadar sert uçuyor?
4. 3,5 m/s koşan insanda (AUTO FOLLOW'un hiçbir ayarla izleyemediği hız) Follow Target ne yapıyor?

Amaç kazanan seçmek değil, iki yaklaşımın farkını sayıyla göstermek. İki modun kodu ve ayarları değişmez.

## Koşular (G bölümü)

Rota `takip_testi`, dron 9 m'de, rüzgâr yok, sim 1,0 hızda, 3 tekrar.

| Mod | Hedef bilgisi | Hız (m/s) | Koşu |
|---|---|---|---|
| Follow Target (`ft`) | telefon GPS'i gibi: ortalama ~3 m hata (60 sn'de bir değişir), 1 sn'de bir yeni konum | 1,4 · 2,5 · 3,5 | 9 yeni |
| Follow Target (`ft0`) | hatasız konum, 1 sn'de bir | 1,4 · 2,5 · 3,5 | 9 yeni |
| AUTO FOLLOW | ground truth yönü, Pi zamanlaması | 1,4 · 2,5 · 3,5 | elde (A) |
| AUTO FOLLOW | gerçek model; kuralsız ve 0,3 sn bekletmeyle | 1,4 · 2,5 | elde (C, F) |

- Follow Target'ın ayarları dron modelindekiler: `FLW_TGT_HT` 9, `FLW_TGT_DST` 11,4, `FLW_TGT_MAX_VEL` 2 (`2026-11-16-m06-sim-v2`, adım 18 ve 26). Uzaklık AUTO FOLLOW'unkiyle (~11,9 m) yaklaşık aynıdır.
- AUTO FOLLOW 1,4 m/s'de varsayılan ayarla, 2,5 ve 3,5 m/s'de `AF_VEL_MAX` 5 ile.
- Konumu `konum_paylas.py` gönderir; tekrarın numarası hata dizisinin tohumudur, yani her tekrarda başka bir hata vardır.
- Vision zinciri Follow Target koşularında da çalışır (bilgisayarın yükü ve kayıt aynı kalsın); Follow Target onu kullanmaz.

## Ölçü

Bölüm sonuçları takip ölçümündekilerdir: "izliyor" insanın en az yarısı bölümün en az %95'inde görüntüde demektir; değilse "zorlanıyor". "Kaybetti" modun insanı kendiliğinden bırakmasıdır; Follow Target'ın böyle bir davranışı yoktur, insan kadrajdan çıksa da izlemeyi sürdürür. Bu yüzden ayrıca, mod açıkken rota boyunca:

- insanın en az yarısının görüntüde olduğu süre (%) ve en uzun kayıp (sn),
- yatay uzaklığın medyanı ve en küçüğü (m), istenenden sapmanın %95 sınırı,
- en büyük eğim ve dönüş hızı.

Beklenti ve "başarılı" eşiği yazılmaz; sonuç bir karşılaştırma tablosudur.

## Geçerli koşu

Takip ölçümünün kuralları, bir değişiklikle: saniyedeki yön sayısı yerine PX4'ün kaydına giren konum mesajı sayısı (kayıt saniyede en çok 2 tane yazar; en az 1,8). Rota başlarken açık olan mod Follow Target olmalı.

## Bilinen sınırlar

- Karşılaştırma eşit bilgiyle değildir: Follow Target insanın hızını da mesajdan alır; AUTO FOLLOW yalnız yönü bilir. Gerçek modelin satırları AUTO FOLLOW için uçuşa en yakın olanlardır.
- Dronun kendi GPS'i simde gerçektekinden iyidir; telefonun hatası basit bir modeldir (yavaş dolaşan hata, sıçrama ve kopma yok).
- Follow Target'ta insan bir telefon taşımalı ve telefon yer istasyonuna bağlı olmalıdır; bu ölçümde bağlantı hiç kopmaz.
