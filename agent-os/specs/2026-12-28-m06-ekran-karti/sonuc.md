# Sonuç (28.12.2026)

Güçlü ekran kartı yokken, penceresiz canlı simde denendi (`Follow/3_m06_Simulasyon/Deneme/2026-12-28-ekran-karti/canli_kart.py`):

- **Arayüz:** sim açılınca Durum'da "Ekran kartı" satırı turuncu çıktı: "AMD Radeon Graphics · güçlü kart istendi (DRI_PRIME=1) ama bilgisayarda görünmüyor". Üst çubukta "Zayıf ekran kartı" yazdı. Sim kapanınca satır gitti.
- **Kayıt:** `deneme.yaml`'da `sim.ekran_karti` (`kart`, `durum`, `neden`); `sim_kayit` başta uyardı.
- **`sim_karsilastir`:** iki denemenin kartı farklıysa farklı ayarlar arasında adıyla görünür.

**Zayıf kart her zaman yavaş değil:** zincir kapalıyken kısa kayıtta sim 1,0 hızda koştu; zincir ve takip açıkken 0,60–0,66. Bu yüzden yazı "yavaş koşabilir".

**Denenmeyenler:** güçlü kart takılıyken canlı sim (kart servisten dönünce); NVIDIA ve Intel kartlı bilgisayar (yalnız örnek adlarla test edildi).

**Eski kayıtlar:** 28.12'den önceki denemelerde bu alan yok.
