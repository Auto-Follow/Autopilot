# Görevler

Her grup ayrı commit. Koşular başka sim açıkken yapılmaz.

- [x] 1 `takip_olcumu.py`: `ft` ve `ft0` koşulları (`--bolum g`), karşılaştırma tablosu; önce düşen testler. Eski bölümlerin tabloları birebir aynı kalır.
  - 25.12: önce 6 yeni test düştü, sonra geçti (iki ölçüm betiğinin testleri 163/163). A, C, D, D3, E, F tabloları birebir aynı.
- [x] 2 Bir canlı koşu: mod gerçekten Follow Target mı, konum geliyor mu, dron insanın arkasına geçiyor mu; kayıttan denetlenir.
  - 25.12 20:31: `1.4_pi_varsayilan_1_ft` rotanın sonuna kadar Follow Target'ta uçtu; saniyede 4 konum gidiyor, PX4'ün kaydında saniyede 2,0. İlk deneme mod açılmadan bitti: komut 1 numaralı araca gidiyordu, PX4'ün numarası örnek + 1.
  - Bu koşuda bulunan ve düzeltilen iki hata: `ozet.py`, m15 derlemede olduğunda Follow Target uçuşunun PX4 ölçülerini AUTO FOLLOW'un (o sırada boş) verisinden çıkarıyordu; `takip_olcumu.py` kaydın yalnız ilk ULog'unu okuyordu (Follow Target'a geçince kayıt `px4_2.ulg`'de sürer).
- [x] 3 18 koşu.
  - 25.12 20:59: 18/18 geçerli. Görüntüden çıkmanın nedeni (kenar, eğim, bölüm) kayıttan ayrıca çıkarıldı.
- [x] 4 `sonuc.md`, "Kendin dene" adımları.

## Kendin dene (~6 dk, pencere açılmaz)

Başka sim ya da QGroundControl açık olmamalı.

1. Bir Follow Target koşusu (insan 2,5 m/s, telefon GPS'i):
   `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -B ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/takip_olcumu.py kos 2.5_pi_varsayilan_1_ft --kok ~/ft_deneme --vision ~/Desktop/Projects/Auto-Follow/Vision`
   Görürsün: ~4,5 dk sonra tek satırda "yerinde izliyor, duz izliyor", öbür bölümlerin çoğunda "zorlanıyor".
2. Tablo:
   `~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -B ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/takip_olcumu.py tablo --bolum g --kok ~/ft_deneme`
   Görürsün: 2,5 m/s için bir Follow Target satırı ve `sonuc.md`'dekine yakın sayılar.
