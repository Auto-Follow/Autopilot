# Sonuç (29.12.2026)

Özet, videosunda Gazebo karelerinin %2'sinden fazlası eksik olan kayıtta uyarıyor. Dört gerçek kaydın kopyasında denendi:

| Kayıt | Eksik kare | Özet |
|---|---|---|
| 2026-12-05_04-21-48 | %0,4 (11 / 2755) | uyarı yok |
| 2026-12-01_23-23-55 | %5,5 (907 / 16599) | uyarıyor |
| 2026-12-01_23-48-16 | %13,1 (130 / 991) | uyarıyor |
| 2026-12-05_14-03-39 | %14,2 (228 / 1604) | özet yazılmıyor: bu kayıtta rota yok (eskiden beri böyle) |

Son kayıt için uyarıyı arayüz gösteriyor (Vision `2026-12-29-m20-eksik-kare-uyarisi`).

Eski kayıtların `ozet.txt` dosyaları kendiliğinden değişmez; uyarı, özet yeniden yazılınca eklenir.

Sim testleri: 1235 geçti. Düşen tek test (`server_config`) bu çalışma klasöründe alt modül olmadığı için düşüyor.
