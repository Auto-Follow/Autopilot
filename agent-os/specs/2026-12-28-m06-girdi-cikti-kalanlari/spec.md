# Blok kartları: girdi/çıktı incelemesinden kalanlar (PX4 ve sim tarafı)

**Madde:** m06 (simülasyon ortamı) · **Tarih:** 28.12.2026 · Arayüz tarafı: Vision `2026-12-28-m20-girdi-cikti-kalanlari`

## Amaç

21.12 incelemesinin bu repodaki iki küçük bulgusu: kartların eksik söylediği taşıyıcı (K2) ve yanlış anlaşılan lamba (K7).

## Yapılacaklar

1. **Konum kaynağı (K2).** Taşıyıcı "MAVLink 2, UDP 14030". Test MAVLink 1 sanıyordu. `sim_konum_paylas` MAVLink 1 ile
   başlar; PX4'ün ilk mesajı MAVLink 2 olduğu için pymavlink ilk konumdan önce 2'ye geçer.
2. **Dron'un çıktı lambası (K7).** Etiket motor komutlarını söylüyor, lamba ise ölçülen hız ve eğimden yanıyor. Kart bunu
   yeni `lamp_note` alanıyla söyler; arayüz lambanın ipucuna yazar.
3. Kart denetimi iki isteğe bağlı alanı tanır: `lamp_note` ve `lamp_empty` (Vision'daki denetimle aynı kurallar).

## Kararlar

- K2 karta yazılmadan önce gerçek PX4 ile denendi: gönderilen 12 mesajın 12'si MAVLink 2, PX4 konumu aldı
  (`px4-listener follow_target`).
- Gönderici değişmez: `MAVLINK20` ayarı eklemek sonucu değiştirmez, çünkü ilk konum zaten PX4'ün ilk mesajından sonra gider.
