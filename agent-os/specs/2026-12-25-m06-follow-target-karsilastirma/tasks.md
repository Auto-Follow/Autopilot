# Görevler

Her grup ayrı commit. Koşular başka sim açıkken yapılmaz.

- [x] 1 `takip_olcumu.py`: `ft` ve `ft0` koşulları (`--bolum g`), karşılaştırma tablosu; önce düşen testler. Eski bölümlerin tabloları birebir aynı kalır.
  - 25.12: önce 6 yeni test düştü, sonra geçti (iki ölçüm betiğinin testleri 163/163). A, C, D, D3, E, F tabloları birebir aynı.
- [x] 2 Bir canlı koşu: mod gerçekten Follow Target mı, konum geliyor mu, dron insanın arkasına geçiyor mu; kayıttan denetlenir.
  - 25.12 20:31: `1.4_pi_varsayilan_1_ft` rotanın sonuna kadar Follow Target'ta uçtu; saniyede 4 konum gidiyor, PX4'ün kaydında saniyede 2,0. İlk deneme mod açılmadan bitti: komut 1 numaralı araca gidiyordu, PX4'ün numarası örnek + 1.
  - Bu koşuda bulunan ve düzeltilen iki hata: `ozet.py`, m15 derlemede olduğunda Follow Target uçuşunun PX4 ölçülerini AUTO FOLLOW'un (o sırada boş) verisinden çıkarıyordu; `takip_olcumu.py` kaydın yalnız ilk ULog'unu okuyordu (Follow Target'a geçince kayıt `px4_2.ulg`'de sürer).
- [ ] 3 18 koşu.
- [ ] 4 `sonuc.md`, "Kendin dene" adımları.
