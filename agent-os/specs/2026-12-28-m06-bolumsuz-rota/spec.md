# Bölümsüz rotada özet ve karşılaştırma nedenini söylesin (m06)

**Neden:** kendi rotasında ya da `model_testi`'nde bölüm ölçümü yok. Karşılaştırma yine de `takip_testi`'nin yedi satırını "–" ile dolduruyor, iki boş grafik çiziyor; özet de nedenini yazmıyor. Okuyan, ölçümün bozulduğunu sanabilir.

## Gereksinimler

1. Denemelerin hiçbirinde bölüm yoksa `karsilastirma.txt`'de tablo yerine tek satır neden yazar; `bolumler.png`'de iki boş grafiğin içinde de aynı neden yazar.
2. `ozet.txt`, bölüm yoksa aynı nedeni bir satırla söyler.
3. Bölümü olan denemelerin çıktısı değişmez.

## Görevler

- [ ] Kod ve testler
- [ ] Bütün sim testleri, gerçek bir kayıtla deneme, sonuç
