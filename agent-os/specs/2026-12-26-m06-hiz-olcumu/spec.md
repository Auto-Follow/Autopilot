# Hız ölçümü: sim, arayüz ve QGroundControl birlikte

Yol haritası m06; arayüz tarafı m20. 26.12.2026. Sıra 12.

## Soru

Her şey aynı anda çalışırken sim gerçek zamanda koşuyor mu, arayüz takılıyor mu, klavyeyle insan gecikmeden yürüyor mu?

## Ölçütler

| No | Ne | Ölçüt | Nasıl ölçülür |
|---|---|---|---|
| H1 | Sim hızı (RTF) | en az 0,99 | Arayüzün 10 sn ortalaması; 30 dk'lık U7 koşusu ve her H koşusu |
| H2 | Pencere gecikmesi | %99'u ve en kötüsü 20 ms'nin altında | Arayüzün kendi ölçümü (`measure_start`), dört ekranda; kamera, kayıt ve zincir açıkken |
| H3 | Tuş → insanın hareketi | en çok 100 ms | W tuşuna basılan an ile Gazebo'da insanın ilk hareketi; en az 20 basış |
| H4 | QGC ve arayüz birlikte | H1 ve H2 yine sağlanır | Gerçek QGroundControl, kendi ayar klasörüyle ve ekransız |

## Kapsam dışı

- QGC'deki görüntü donması. 30.11'deki raporda neden bulunamadı; yalnız Ahmet'in ekranında görülüyor. Ekransız ölçülemez, burada yinelenmez.
- Gazebo penceresi ve gerçek ekranda çizim. Ekrana pencere açmak Ahmet'e sorulur.
- Optimizasyon (sıra 19). Ölçüt sağlanmazsa ve kullanan kişi takılma görüyorsa düzeltilir, yoksa sayısı yazılır.

## Koşul

Ahmet'in olağan kullanımı: Gazebo güçlü ekran kartında (`DRI_PRIME=1`), algılama gerçek modelle (`v02_onnx`), üç yardımcı ve kayıt açık. Aynı anda başka ölçüm ya da derleme koşmaz.

