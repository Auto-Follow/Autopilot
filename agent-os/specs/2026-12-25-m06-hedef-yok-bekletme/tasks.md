# Görevler

Her grup ayrı commit. Koşular başka sim açıkken yapılmaz.

- [x] 1 Vision zinciri: `gonderici.yok_bekletme_s`; önce düşen testler, sonra kod. Varsayılanla davranış aynı.
  - 25.12: Vision `ee716bf`, `deney/ekip-denemesi`ne birleşti (`36602e7`, yerelde). Kurulmamış iki test atlandı, gerisi geçti (530).
- [x] 2 `mod_acma.py` (`_modelbekle`, son 5 sn'nin eğilimi) ve `takip_olcumu.py` (`--bolum f`); testleriyle.
  - Eski bölümlerin tabloları (C, D, D3, E) birebir aynı çıkıyor.
- [x] 3 İki canlı koşu: mesajların gerçekten 0,3 sn bekletildiği PX4'e giden kayıttan denetlenir.
  - 25.12 17:57: `uzaklasan_16_1` ve `uzaklasan_9_1` (`_modelbekle`) geçerli, ikisi de tuttu. "Hedef yok" en erken 0,33 sn sonra; 16 m koşusunda 65 kare susarak geçti, hiç "hedef yok" gitmedi.
- [ ] 4 30 koşu.
- [ ] 5 `sonuc.md`, "Kendin dene" adımları.
