# Görevler

Her grup ayrı commit. Koşular başka sim açıkken yapılmaz.

- [x] 1 Modu açmanın ölçüsü: önce düşen testler (sonuç, yerine oturma, açılış konumu, geçerlilik, rota metni), sonra kod.
- [x] 2 Modu açma koşusu: `mod_acma.py`'nin `kos` ve `tablo` komutları. Bir canlı koşu.
  - 24.12 21:31: `duran_12_1` geçerli, 84 sn sürdü, 33 MB. Üç koşu yan yana da geçerli (sim hızı ve yön sayısı tam).
- [x] 3 `takip_olcumu.py`'ye kesinti koşulu (`--bolum e`), testleriyle. Bir canlı koşu.
  - 24.12 22:02: `2.5_pi_hizsiniri_1_sus0.2` geçerli; 12 kesintinin 12'si PX4'ün kaydında, 0,23–0,26 sn.
- [x] 4 Koşular: 54 + 15, sonra gerçek modelle seçilen hücreler.
  - 25.12 17:33: 54/54, 15/15, gerçek modelle 30/30 geçerli. Bilgisayar kapanırken yarıda kesilen 2 koşu sayılmadı, yeniden koşuldu.
- [x] 5 Yönün doğruluğu, kayıtlardan.
- [x] 6 `sonuc.md`, "Kendin dene" adımları.

## Kendin dene (~4 dk, pencere açılmaz)

Başka sim ya da QGroundControl açık olmamalı.

1. Bir koşu (insan 12 m'de duruyor, mod açılıyor):
   `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -B ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/mod_acma.py kos duran_12_1 --kok ~/mod_acma_deneme --vision ~/Desktop/Projects/Auto-Follow/Vision`
   Görürsün: ~1,5 dk sonra tek satırda "tuttu".
2. İnsanı bırakan koşu (20 m'de uzaklaşıyor):
   `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -B ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/mod_acma.py kos uzaklasan_20_1 --kok ~/mod_acma_deneme --vision ~/Desktop/Projects/Auto-Follow/Vision`
   Görürsün: ~1,5 dk sonra tek satırda "bıraktı".
3. Tablo:
   `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -B ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/mod_acma.py tablo --kok ~/mod_acma_deneme`
   Görürsün: "Ground truth, geçerli koşu: 2/54" ve `sonuc.md`'dekine yakın sayılar.
