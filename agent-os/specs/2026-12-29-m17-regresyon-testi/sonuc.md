# Sonuç: `sim_regresyon`

29.12.2026. Kod: `tez/sim/regresyon.py`, `regresyon_rotasi.txt`, `regresyon_referansi.json`, komut `tez/sim/komutlar/sim_regresyon`, testler
`testler/test_regresyon.py`. `takip_olcumu.py`'ye yalnız rota, ayar ve preset seçilebilsin diye ek yapıldı; eski ölçümlerin hesabı aynı.
Denemeler `Follow/3_m06_Simulasyon/Deneme/2026-12-29-regresyon/`. Hepsi simde.

## Kabul ölçütleri

| Ölçüt | Sonuç |
|---|---|
| Değişmemiş kodda yanlış alarm yok | takip testinde 5/5 AYNI; algılama uçuşunda 2/2 AYNI |
| Bilerek bozulan en az dört durumu yakalar | 5/5 (aşağıda); algılamada 1/1 |
| En çok 3 dakika | 118–120 sn. Bir uçuş yavaş kalıp yinelenirse 3,5 dakika (bir kez oldu). Algılama uçuşu ~5,5 dakika |
| Açık süreç kalmaz | Ctrl+C'de üç sim birkaç saniyede kapandı, süreç kalmadı; ikinci bir test yanında başlamadı |

## Bozma denemeleri

| Ne değişti | Söz | Neyi gördü |
|---|---|---|
| `AF_VEL_MAX` 1,2 | BOZULDU | koşan insan bırakıldı, yürüyende uzaklık hatası 2,9 → 4,6 m |
| `AF_K_DIST` 0,35 (0,5 yerine) | BOZULDU | koşan insan bırakıldı, yürüyende uzaklık hatası 4,0 m |
| `AF_K_FF` 1 | DEĞİŞTİ → kural düzeltildi, bugünkü kuralla DAHA KÖTÜ | koşan insan karelerin %93'ünde görüntüde, eğim 3,9 → 11,4° |
| Yön 130 ms gecikmeli | DAHA KÖTÜ | gecikme 60 → 144 ms; takibin kendisi bu rotada değişmedi |
| `AF_LOST_T` 2 | DEĞİŞTİ | kaybolunca Hold 1,04 → 2,02 sn |
| Algılama eşiği 0,7 (0,4 yerine) | BOZULDU | bulunan kare %99 → %75, takip 65 → 19 sn |

`AF_K_FF` 1 denemesi kural düzeltilmeden önce yapıldı, sonra yeniden uçulmadı: yeni sözü kaydedilen tablo ve test verir.

## Referansın yayılımı (altı tekrar)

Yürüyen insanda uzaklık hatası 2,81–2,88 m, eğim 3,9–4,0°; koşanda 4,84–5,21 m, 6,5–6,8°; Hold'a geçiş 1,04 sn (0,01 içinde). Gerçek modelde
yayılım daha geniş: uzaklık hatası 3,4–5,0 m, hedefsiz bekleme 6–13 kez. Yani algılama uçuşu küçük farkları göremez.

## Karşılaşılan sorunlar

- Dron daha pencerenin başında Hold'daysa ölçü hesabı çöküyordu (tam da bozuk kodda); birim testi yakaladı, düzeldi.
- İnsan bırakıldıktan sonraki saniyeler "görüntüde" ve "yön hatası" ölçülerine karışıyordu; artık yalnız mod açıkken sayılıyor. Referans uçuşlarında
  değerler aynı çıktı.
- Sim gerçek zamanın %94'ünde kalan iki uçuş kendiliğinden tek başına yinelendi.

## Sınırlar

- Referans bu bilgisayarda yazıldı (güçlü ekran kartı yokken). Başka bilgisayarda ilk iş değişmemiş kodla bir kez koşmak: AYNI demeli.
- PX4'ün C++ kodu değiştirilip derlenerek denenmedi; bozmalar ayar, gecikme ve algılama eşiğiyle yapıldı.
- Rota kısa: uzun yürüyüşte ortaya çıkan kopma (gerçek modelle 44. sn'den sonra) burada görülmez. Onun için `takip_olcumu.py`.
- Ekibin v0.2 modeli bu simde insanı karelerin %71'inde buldu (COCO modeli %99). Simdeki insan yapay olduğu için bu, gerçek görüntüdeki başarıyı göstermez.
