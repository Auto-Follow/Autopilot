# Sonuç (28.12.2026)

İki bulgu da kapandı.

- **K2:** Konum kaynağı ve Follow Target'ın girdisi "MAVLink 2, UDP 14030". Gerçek PX4 ile denendi: gönderilen 12 mesajın 12'si
  MAVLink 2, PX4 konumu aldı. Sürüm geçişini kendi sürecinde koşan bir test koruyor (`test_the_position_goes_out_as_mavlink_2`).
- **K7:** Dron kartının çıktı lambası neye baktığını söylüyor (`lamp_note`).
- Kart denetimi `lamp_note` ve `lamp_empty` alanlarını tanıyor.

Canlı deneme arayüz tarafıyla birlikte: Vision `2026-12-28-m20-girdi-cikti-kalanlari/sonuc.md`.

**Testler:** 1215 geçti. Çalışma klasöründe alt modül olmadığı için `server_config` testi orada düşer, ana kopyada geçer.
