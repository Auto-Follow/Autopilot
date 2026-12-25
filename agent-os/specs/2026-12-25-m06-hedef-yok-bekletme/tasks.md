# Görevler

Her grup ayrı commit. Koşular başka sim açıkken yapılmaz.

- [x] 1 Vision zinciri: `gonderici.yok_bekletme_s`; önce düşen testler, sonra kod. Varsayılanla davranış aynı.
  - 25.12: Vision `ee716bf`, `deney/ekip-denemesi`ne birleşti (`36602e7`, yerelde). Kurulmamış iki test atlandı, gerisi geçti (530).
- [x] 2 `mod_acma.py` (`_modelbekle`, son 5 sn'nin eğilimi) ve `takip_olcumu.py` (`--bolum f`); testleriyle.
  - Eski bölümlerin tabloları (C, D, D3, E) birebir aynı çıkıyor.
- [x] 3 İki canlı koşu: mesajların gerçekten 0,3 sn bekletildiği PX4'e giden kayıttan denetlenir.
  - 25.12 17:57: `uzaklasan_16_1` ve `uzaklasan_9_1` (`_modelbekle`) geçerli, ikisi de tuttu. "Hedef yok" en erken 0,33 sn sonra; 16 m koşusunda 65 kare susarak geçti, hiç "hedef yok" gitmedi.
- [x] 4 30 koşu.
  - 25.12 19:39: 30/30 geçerli, yinelenen yok. Ölçüt sağlandı. Kuralın uygulandığı, zincirin 27 koşudaki kaydından denetlendi.
  - Beklenmeyen: 2,5 m/s gerçek modelle kuralsız da izlendi; nedeni kayıttan arandı (`sonuc.md`, 2. bölüm).
- [x] 5 `sonuc.md`, "Kendin dene" adımları.

## Kendin dene (~8 dk, pencere açılmaz)

Başka sim ya da QGroundControl açık olmamalı.

1. Bugünkü davranış (insan 16 m'de uzaklaşıyor, gerçek model):
   `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -B ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/mod_acma.py kos uzaklasan_16_1_model --kok ~/bekletme_deneme --vision ~/Desktop/Projects/Auto-Follow/Vision`
   Görürsün: ~4 dk sonra tek satırda çoğu kez "bıraktı"; "tuttu" çıkarsa tablodaki son sütun aranın hâlâ açıldığını gösterir (ör. 0,9 m/s).
2. Aynı koşu, kuralla:
   `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -B ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/mod_acma.py kos uzaklasan_16_1_modelbekle --kok ~/bekletme_deneme --vision ~/Desktop/Projects/Auto-Follow/Vision`
   Görürsün: ~4 dk sonra tek satırda "tuttu".
3. Tablo:
   `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -B ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/mod_acma.py tablo --kok ~/bekletme_deneme`
   Görürsün: iki ayrı tabloda birer koşu; kurallıda "Hedefsiz bekleyiş" 0 ve son sütun 0,0.
   - 25.12 19:51: üç adım birleşmiş ana kopyada denendi.
