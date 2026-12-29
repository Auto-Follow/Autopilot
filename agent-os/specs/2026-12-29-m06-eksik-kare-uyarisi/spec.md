# Videosu geciken kayıtta özet uyarır (öneri Ö8'in ilk kısmı, Autopilot tarafı)

**Madde:** m06 · **Tarih:** 29.12.2026 · **Onay:** Ahmet, 29.12

## Amaç

Bilgisayar yetişemeyince kayıt videosu kendi saat listesinden (`kamera_kareler.csv`) geri kalıyor. Oynatmada insanın gerçek kutusu görüntüdeki
insanın üstünde durmuyor; o videodan hesaplanan bulma oranı ve IoU yanlış çıkıyor. Kayıt bunu hiçbir yerde söylemiyor.

## Yapılacak

`ozet.py`: Gazebo'nun ürettiği karelerin %2'sinden fazlası videoda yoksa `uyarilar`a bir uyarı eklenir; `ozet.txt`'de ve karşılaştırma
raporunda görünür. `kamera` bölümüne `gazebo_karesi` ve `eksik_yuzde` yazılır. Kare sayısı bilinmiyorsa uyarı yoktur.

## %2 eşiği nereden

Gerçek kayıtlarda videonun gecikmesi, modelin kutusu gerçek kutuyla kaydırılarak eşlenip ölçüldü
(`Deneme/2026-12-28-oynatma-ve-surumler/gecikme.py`):

| Kayıt | Eksik kare | Videonun gecikmesi |
|---|---|---|
| 2026-12-05_04-21-48 | %0,4 | 0,04–0,12 sn |
| 2026-12-01_23-23-55 | %5,5 | 2,12–2,24 sn |
| 2026-12-05_14-03-39 | %14,2 | 2,16–2,26 sn |

%0,4 ile %5,5 arasında kayıt yok; %2 bu aralıktan seçildi.

## Kapsam dışı

Gecikmenin düzeltilmesi (Ö8'in ikinci kısmı, onaylanmadı). `algilama.csv`'den gelen canlı ölçümler bundan etkilenmez.
Arayüzün uyarısı Vision'da: `2026-12-29-m20-eksik-kare-uyarisi`.
