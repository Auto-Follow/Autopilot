# Görevler

Her grup ayrı commit. Koşular başka sim açıkken yapılmaz.

- [x] 1 Modu açmanın ölçüsü: önce düşen testler (sonuç, yerine oturma, açılış konumu, geçerlilik, rota metni), sonra kod.
- [x] 2 Modu açma koşusu: `mod_acma.py`'nin `kos` ve `tablo` komutları. Bir canlı koşu.
  - 24.12 21:31: `duran_12_1` geçerli, 84 sn sürdü, 33 MB. Üç koşu yan yana da geçerli (sim hızı ve yön sayısı tam).
- [x] 3 `takip_olcumu.py`'ye kesinti koşulu (`--bolum e`), testleriyle. Bir canlı koşu.
  - 24.12 22:02: `2.5_pi_hizsiniri_1_sus0.2` geçerli; 12 kesintinin 12'si PX4'ün kaydında, 0,23–0,26 sn.
- [ ] 4 Koşular: 54 + 15, sonra gerçek modelle seçilen hücreler.
- [ ] 5 Yönün doğruluğu, kayıtlardan.
- [ ] 6 `sonuc.md`, "Kendin dene" adımları.
