# Sonuç (28.12.2026)

Aynı porta yayın yapan iki gerçek simle, penceresiz denendi
(`Follow/3_m06_Simulasyon/Deneme/2026-12-28-iki-sim-videosu/iki_sim.py`, 52 sn).

| Durum | Bir sim saniyesinde kare |
|---|---|
| Tek sim | 30,3 |
| Kayıt sürerken ikinci sim açıldı | 52–60: iki görüntü karışık; kayıt uyardı, `olaylar.txt`'ye "video karıştı" yazdı |
| Kayıt başlarken iki sim açık (yeni yol) | 30,1: yalnız kaydedilen simin kendi kamerası |

- Uyarı, ikinci simin ilk karesinden önce geldi: yayın eklentisi yüklenince sayılıyor.
- İkinci sim açılınca sürmekte olan kaydın videosu kurtarılmıyor; uyarı kaydı yeniden başlatmayı söylüyor.
- Yan yana koşan ölçümler etkilenmemişti: dünyalarında yayın yok. Elle iki sim açılmış eski bir kayıt var mı, aranmadı.

**Denenmeyen:** QGroundControl açıkken iki sim (ekranında iki görüntü karışır, kapsam dışı).

**Testler:** ana kopyada birleştirmeden sonra koşuldu, 1223 test geçti (7 yeni).
