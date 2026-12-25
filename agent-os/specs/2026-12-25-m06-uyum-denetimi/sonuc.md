# Sonuç: kod incelemesi ve uyum denetimi

## Kod incelemesi

15.12'deki incelemelerden sonra değişen her şey okundu (Autopilot `87b25fcd27`, Vision `1c1e75e` tabanından bu yana).

| # | Önem | Bulgu | Ne yapıldı |
|---|---|---|---|
| K1 | KÜÇÜK | `kutu_paylas.py`: insan bir kez saklandıktan sonra sim yeniden açılınca, yeni simde aynı saniyede kendiliğinden yeniden saklanıyordu. Ölçümü sessizce bozardı. | Düzeltildi (`a06e400f4d`), testi var |
| K2 | KÜÇÜK | `takip_olcumu.py`, `mod_acma.py`, `yeniden_bulma.py`: durdurma isteği iki kez gelince kapanış yarıda kesiliyor, PX4 ve Gazebo açık kalabiliyordu. | Düzeltildi (`85fb27ec29`), testi var |
| K3 | KÜÇÜK | Ad temizliği sekiz yorum satırını bozmuş (Vision). Davranışa etkisi yok. | Düzeltildi (Vision `491e631`) |
| K4 | KÜÇÜK | `mod_acma.py`: mod hiç açılmazsa neden yerine Python hata dökümü yazılıyor. Koşu yine sayılmıyor. | Not |
| K5 | KÜÇÜK | Ölçüm betiklerinde Ctrl+C tam yeni koşu açılırken gelirse o koşu açılmış olabilir. Çok nadir. | Not |

Vision zincirinde ve arayüzde davranış hatası bulunmadı.

## Uyum denetimi

Yarım: U1 bitti, U3'ün bir bölümü yapıldı; U2, U4–U8 koşulmadı. Düzenek: `Follow/3_m06_Simulasyon/Deneme/2026-12-25-uyum-denetimi/betikler/`.

### U1 açılış sırası

QGC'nin yerinde onun gibi davranan bir betik var (gerçek QGC denenmedi).

| Sıra | Sonuç |
|---|---|
| QGC, arayüz, sim ("Simi aç") | Geçti: kalkış, Follow Target, iniş |
| sim, QGC, yardımcılar, arayüz (hepsi terminalden) | Geçti |
| sim, arayüz, yardımcılar, QGC | Geçti |
| arayüz, QGC, sim, yardımcılar | Koştu, çıktısı henüz okunmadı |

### U3 ani ölüm (`kill -9`)

| Ölen | Sonuç |
|---|---|
| Ground truth, konum, köprü betikleri | Uçuş sürdü, Olaylar "durdu" dedi, yeniden başlatılınca bağlandı |
| QGC | Uçuş ve kayıt sürdü, Durum nedenini yazdı, açılınca bağlandı |
| Zincir (AUTO FOLLOW sırasında) | Dron 2,6 sn'de Hold'a geçti; zincir yeniden açılıp active oldu |
| Kayıt | **Hata, B1** |
| Arayüz, Gazebo, PX4 | Koşulmadı |

### Bulgular

| # | Önem | Bulgu | Durum |
|---|---|---|---|
| B1 | ORTA | `sim_kayit` aniden ölürse (elektrik, bellek) `denemeler/aktif` bağı kalıyor. Arayüz bunu hep "kayıt sürüyor" sayıyor: yeni kayıt başlatılamıyor, Durdur "bulunamadı" diyor. Koda göre arayüzü yeniden açmak da çözmez; terminalden yeni `sim_kayit` bağı yeniler. | Düzeltilmedi |
| B2 | KÜÇÜK | Aynı durumda köprü, olaylarını ölen denemenin klasörüne yazmayı sürdürür (koddan). | Not |
| B3 | KÜÇÜK | Sim açılırken Olaylar'a bir kez boş yere "Simülasyon görünmüyor" düşebiliyor (iki koşuda görüldü). | Not |

B1'in düzeltmesi: `arayuz/qml/main.qml` `recording`, `records.activeFolder`'a değil yalnız `sim_kayit` sürecine ve `records.jobs`'a baksın; `RecordsContent.qml`'deki "sürüyor" da `recording`'e bağlansın. Önce düşen test: `record_ask_guards.json`, `sinama_artik_bag` adımından sonra `!root.recording`.
