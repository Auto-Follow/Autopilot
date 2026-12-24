# Görevler

Her grup ayrı commit. Koşular başka sim açıkken yapılmaz.

- [x] 1 Ölçü: önce düşen testler (dönüş, kenar, ilk ve kesintisiz bulma, bulunamadı, geçerlilik), sonra kod.
- [x] 2 Koşu: `takip_olcumu.py`'nin kalkış kısmı ortak fonksiyona; `yeniden_bulma.py`'nin `kos` ve `tablo` komutları. Bir canlı koşu.
  - 24.12 20:32, 1,4 m/s: geçerli, dört dönüş rotanın sırasıyla. Koşu ~7 dk, 55 MB; 30 kare/sn işlendi, hiç kare atlanmadı.
  - Sağ kenarda model insanı 0,26. sn'de tek karelik yakaladı, yarısı görünürken beklediği 1,5 sn'de hiç göremedi. Bu yüzden "kesintisiz bulunduğu anda görünen pay" eklendi.
  - `takip_olcumu.py`'nin D3 tablosu ayırmadan sonra da aynı çıkıyor.
- [ ] 3 6 koşu, tablo, `sonuc.md`; "Kendin dene" adımları.
