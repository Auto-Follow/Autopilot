# Sonuç: uçuş günü listesi ve pilot provası

29.12.2026. Belge: `Follow/Ucus_Gunu.pdf` (3 sayfa: liste, "bir şey olursa" tablosu ile ekip kararları, pilot provası). Kaynağı
`Follow/3_m06_Simulasyon/kaynak_md/Ucus_Gunu/yaz.py`. Koşular `Follow/3_m06_Simulasyon/Deneme/2026-12-29-ucus-gunu/`: `prova.py` ve `olc.py`
(ekransız, ULog'dan ölçüm), `canli.py` (arayüzle, ekransız). Hepsi simde, her durum birer kez; süreler gerçek uçuşta farklı olabilir.

## Ölçülenler (gerçek dronun 22.08.2026 ayarlarıyla)

| Durum | Dron ne yaptı |
|---|---|
| Stick hızlı itildi | hemen Position; 1,4 m/s'den 1,7 sn'de, 1,7 m'de durdu |
| Stick yavaş itildi (saniyede %5) | hiçbir şey; takip sürdü (`COM_RC_STICK_OV` stickin hızına bakar) |
| İnsan 0,5 sn / 6 sn görünmedi | bekledi, takip kendisi sürdü / 1 sn sonra Hold, insan dönünce takip açılmadı |
| Pi'nin programı dondu | 1,5 sn sonra Hold |
| Kumanda kesildi | Hold, 5 sn sonra Return; kumanda dönünce Return sürdü, stick oynayınca Position |
| Yer istasyonu sustu | yaklaşık 12 sn sonra Hold; bağlantı dönünce Hold'da kaldı |
| Batarya %10, %4, %2 | yalnız uyarı, takip sürdü (`AF_LOW_BAT` 0, `COM_LOW_BAT_ACT` 0) |
| Batarya, `AF_LOW_BAT` 2 / 1 (`COM_LOW_BAT_ACT` 3) | kritikte Land, 13 sn'de yerde / Return, 16 sn'de yerde |
| Geofence aşıldı (`GF_ACTION` 2) | Hold; stick etkisiz; mod değişince Position |
| GPS kesildi (`SIM_GPS_USED` 0) | uyarı; 4,5–5 sn sonra Descend. Altitude hem hemen hem Descend sırasında kabul edildi; dron yerinde durmadı, 11–12 sn sonra hâlâ 0,4–0,6 m/s |

Provanın yedi adımı arayüzle de denendi (`canli.py kumanda`, `canli.py batarya`): iki koşu da hatasız bitti. QGC'nin mod listesinden Position
seçmek yerine aynı isteği yapan `commander mode posctl` kullanıldı; QGC'nin kendisi açılmadı.

## Gerçek uçuş günlüklerinden (4–5 Ağustos, altı uçuş)

- Geofence üç kez aşıldı (log_21, log_23, log_25). log_23 ve log_25'te pilot Hold'dayken stickleri oynattı, dron kımıldamadı; mod anahtarıyla çıktı.
- Batarya uyarısı yük altındaki gerilim düşüşüyle erken geliyor: log_23'te "acil" 83. sn'de, uçuş 625 sn. Son iki uçuş 14,6 V ve 14,4 V ile
  kalkmış; log_25'te gerilim 11,89 V'a indi. Liste bu yüzden yüzdeyi değil gerilimi sınır alır; 16,4 V ve 14,0 V **öneridir**.

## Karşılaşılan sorunlar

- `failure gps off` Gazebo'da işlemiyor ("Timeout waiting for ack"); o iki koşu geçersiz (`gecersiz_failure_komutu/`), `SIM_GPS_USED` 0 ile yinelendi.
- `batarya_donus`'un ilk koşusunda üç sim yan yana açılırken PX4 takip modunu yanıtsız sayıp düşürdü; ikinci koşu geçerli.
- Arayüzlü ilk koşularda rota baştan başlayınca insan uzaklaşıp kayboldu ve üç adım düştü. Provada rota yalnız 7. adımda başlatılıyor.
- Koşular `ucus_ozeti`'nin failsafe nedenini yanlış yazdığını gösterdi ("battery warning"); `failsafe_flags`'ten okunacak biçimde düzeltildi (m17).

## Karar bekleyenler (belgenin ikinci sayfasında)

Batarya bitince ne olacağı, `BAT1_CAPACITY` (5200 → 6200 mAh batarya), AUTO FOLLOW'un kumandada bir anahtara atanması, Geofence ölçüleri, görev dağılımı.
Liste, m12 (Pi → Pixhawk gönderici) ve m23 (masa denemesi) bitmeden sonuna kadar işaretlenemez.
