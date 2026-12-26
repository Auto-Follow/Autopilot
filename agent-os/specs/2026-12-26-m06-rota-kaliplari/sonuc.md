# Sonuç

26.12.2026. Canlı simde, ekransız denendi: `Follow/3_m06_Simulasyon/Deneme/2026-12-26-rota-kaliplari/` (`betikler/canli.py`, `kosular/canli/`).

- **`sim_kalip`:** 16 kalıp; her biri en küçük, kendi ve en büyük boyutunda denetimden uyarısız geçiyor. Altısı simde yürütüldü (kare 10, daire 10, sekiz 16, sarmal 12, u_donusu 8, yerinde_don 1); yürünen yolun sınırları beklenenle 0,5 m içinde aynı (sarmal: köşeler içten dönüldüğü için dışta 0,5 m dar).
- **Kalan süre:** altı kalıpta başta söylenen süre gerçekten en çok 2,1 sn ayrıldı; `takip_testi`'nin `geri` bölümünde yol boyunca en çok 4,2 sn (koşarken köşeler geniş yayla kesiliyor).
- **Bölümün içinden başlatma:** `donus 50` → 54. satır, (70,3, 35,0); `yerinde 60` → dönüşün ortası; `geri 50` → 95. satır, beklerken. `donus 150` reddedildi. Yüzdesiz ve bölümsüz istekler değişmedi.
- **Ortadan başlayan kayıt:** yeni iş gerekmedi. Karşılaştırma, kayıtların rotaya kaçıncı yüzdeden başladığına zaten bakıyor; %1'den çok ayrılırsa karar vermiyor (`test_karsilastir.py`, `begin=` testleri).

Testler: `test_kalip.py` (72), `test_rota_dosyasi.py`'ye iki test, `test_komutlar.py`'ye beş örnek.

## Dene

```bash
sim_kalip
sim_kalip kare 15
sim_rota takip_testi donus 50
```

## Bilinen sınır

`git` satırı olmayan bir rota yüzdeyle başlatılırsa bölümün başından başlar: öyle bir rota insanın durduğu yerde yürütülür, gidilecek bir nokta yoktur.
