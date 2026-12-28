# Bölümsüz rotada özet ve karşılaştırma nedenini söylesin (m06)

**Neden:** kendi rotasında ya da `model_testi`'nde bölüm ölçümü yok. Karşılaştırma yine de `takip_testi`'nin yedi satırını "–" ile dolduruyor, iki boş grafik çiziyor; özet de nedenini yazmıyor. Okuyan, ölçümün bozulduğunu sanabilir.

## Gereksinimler

1. Denemelerin hiçbirinde bölüm yoksa `karsilastirma.txt`'de tablo yerine tek satır neden yazar; `bolumler.png`'de iki boş grafiğin içinde de aynı neden yazar.
2. `ozet.txt`, bölüm yoksa aynı nedeni bir satırla söyler.
3. Bölümü olan denemelerin çıktısı değişmez.

## Görevler

- [x] Kod ve testler
- [x] Bütün sim testleri, gerçek bir kayıtla deneme, sonuç

## Sonuç (28.12.2026)

- `karsilastirma.txt` ve `ozet.txt` artık tek satır yazıyor: "Bölüm bölüm ölçüm yok: bölümler yalnız takip_testi'nde ölçülür, bu kayıt bütün olarak ölçüldü". Grafikte boş iki kutunun içinde "bu rotada ölçülen bölüm yok" yazıyor.
- Denemelerden birinde bölüm varsa tablo eskisi gibi; grafikte ortak bölüm yoksa "ortak bölüm yok" yazıyor.
- İki gerçek sim kaydının bölüm adları değiştirilerek denendi. Sim testleri: 1211 geçti; geçici klasörde düşen tek test, alt depo inmediği için (`server.config`), ana kopyada ayrıca koşulur.
