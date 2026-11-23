# Görev grubu 7: kritik batarya ve GPS kaybı parametreleri (`AF_LOW_BAT`, `AF_GPS_LOSS`)

> **Tarih:** 2026-11-23 · **Dal:** `ozellik/m15-takip-kodu` · **Kaynak:** kullanıcının Notion işi "M15 – Takip kodu → 1. İki parametre ekle: kritik batarya ve GPS kaybı" (4 alt iş) · **Kararlar:** `planning/karar-gunlugu.md` "Görev grubu 7" (6 soru) · **Görev listesi:** `tasks.md` Görev grubu 7

## 1. Ne istendi, ne yapıldı

```
İstek (Notion)
 ├─ Kritik batarya parametresi: Kapalı (varsayılan) / RTL / Land
 ├─ GPS kaybı parametresi:      Kapalı (varsayılan) / Land
 ├─ PX4'ün kendi failsafe'leriyle çakışma kontrolü
 └─ SITL'de her seçenek + varsayılan kontrolü
Yapılan
 ├─ AF_LOW_BAT (0 Kapalı, 1 RTL, 2 Land) ve AF_GPS_LOSS (0 Kapalı, 1 Land), ikisinin varsayılanı 0
 ├─ Mod aktifken PX4 failsafe'leri ertelenir → batarya için AF_LOW_BAT hükmeder; mod pasifken PX4 hükmeder
 ├─ Batarya dışı bir failsafe başlarsa erteleme kapanır → PX4 kendi ayarıyla müdahale eder
 ├─ 5 yeni log alanı, 3 yeni birim testi (16/16)
 └─ SITL: 6 oturum, hepsi beklendiği gibi
```

## 2. PX4'ün kendi failsafe'leri (alt iş 3)

| Konu | PX4 v1.17.0'da | Kanıt |
|---|---|---|
| Batarya failsafe'i | `COM_LOW_BAT_ACT`: 0 uyarı (gerçek kart varsayılanı), 2 Land, 3 kritikte RTL / acilde Land. **SITL başlangıç dosyası 3 yapıyor** | `commander_params.c:289-293`, `failsafe.cpp:189-247`, `ROMFS/px4fmu_common/init.d-posix/rcS:190` |
| Batarya eşikleri | Düşük %15, kritik %7, acil %5 | `src/lib/battery/module.yaml` (`BAT_LOW_THR`, `BAT_CRIT_THR`, `BAT_EMERGEN_THR`) |
| Aksiyon gecikmesi | Önce `COM_FAIL_ACT_T` = 5 s Hold | `commander_params.c:311` |
| GPS kaybı | Ayrı bir GPS failsafe'i yok; EKF 5 s GPS'siz sürer (`EKF2_NOAID_TOUT`), sonra yerel konum geçersiz → mod çalışamaz → PX4 Descend | `ekf2/module.yaml:76-83`, `failsafe.cpp:699-702` |
| Failsafe erteleme | Bir dış mod, aktifken failsafe'leri erteleyebilir (`config_overrides_request.defer_failsafes`); commander yalnızca o mod aktifken uygular | `msg/versioned/ConfigOverrides.msg`, `ModeManagement.cpp:544-577, 604-628`, `Commander.cpp:2395-2398` |
| Ertelenemeyenler | Geofence, uçuş süresi, rüzgâr, kritik arıza, **mod çalışamaz (konum kaybı)** | `failsafe.cpp:543-641` (`cannotBeDeferred`) |
| İnişteyken RTL | Land sürerken gelen RTL failsafe'i uyarıya döner | `framework.cpp:617-624` |

**Sonuç:** Kullanıcının kuralı ("mod aktifse bizim parametre, pasifse PX4'ünkü") kilitli dosyaya dokunmadan failsafe ertelemeyle uygulanabiliyor. GPS'te Kapalı seçeneği yalnızca EKF konumu bırakana kadar (~5 s) takip ettirebilir; sonrası ertelenemez.

## 3. Nasıl çalışıyor

```
Her çevrim (50 Hz), Run():
 ├─ update_failsafe_inputs()
 │   ├─ failsafe_flags → battery_warning, battery_low_remaining_time
 │   ├─ batarya dışı ertelenebilen bayraklar (RC, bağlantı, motor arızası, dengesiz pervane …)
 │   │   └─ mod aktifken biri YÜKSELİRSE → _defer_blocked = true, QGC "AUTO FOLLOW: failsafe, PX4 takes over"
 │   └─ vehicle_gps_position: fix_type ≥ 3 ise son fix anı; 0,5 s fix yoksa gps_lost
 ├─ (doğrulama, filtre, durum makinesi, setpoint: değişmedi)
 ├─ warn_battery_and_gps()  → seviye her yükseldiğinde ve GPS kaybında bir kez QGC uyarısı
 ├─ update_mode_request()   → öncelik Land > RTL > Hold; VEHICLE_CMD_SET_NAV_STATE; ret: 1 s arayla 3 kez
 └─ update_failsafe_defer() → config_overrides_request (yalnızca değişince): defer = !_defer_blocked
```

| Durum (mod aktif, arm'lı) | `AF_LOW_BAT` 0 | 1 | 2 |
|---|---|---|---|
| Batarya düşük (%15) | Uyarı | Uyarı | Uyarı |
| Kritik (%7) ya da kalan süre az | Uyarı, takip sürer | **Hemen RTL** | **Hemen Land** |
| Acil (%5) | Uyarı, takip sürer | (zaten RTL'de) | (zaten Land'de) |

| Durum (mod aktif, arm'lı) | `AF_GPS_LOSS` 0 | 1 |
|---|---|---|
| 0,5 s 3D fix yok | Uyarı, takip sürer; ~5 s sonra PX4 Descend (engellenemez) | **Hemen Land**; konum gidince PX4 inişi Descend olarak sürdürür |

- Disarm iken RTL/Land istenmez (Hold ile aynı kural; masa testi modda kalır). Uyarı metni o zaman "tracking continues" der.
- Mod RTL/Land'e ya da Hold'a geçince bizim mod pasif olur, erteleme biter ve PX4'ün ertelenmiş aksiyonu (koşul hâlâ sürüyorsa) devreye girer. Kullanıcının kuralı budur. Ör. `AF_LOW_BAT` = 0, `COM_LOW_BAT_ACT` = 3, pilot Position'a geçerse: 5 s Hold → Land (G7B0'da görüldü). Land sürerken PX4'ün RTL'si uyarıya döner (G7B2).

### Kod içi kararlar

| No | Konu | Seçilen | Neden |
|---|---|---|---|
| K7.1 | "Batarya dışı failsafe" nasıl anlaşılır? | `failsafe_flags` bayrağının mod aktifken **yükselmesi** (önceden var olan sayılmaz) | PX4'ün failsafe'leri de yükselen kenarla tetiklenir; mod girişinden önce var olan koşulu PX4 zaten ele almış ya da yok saymıştır. Bayrağın kendisine bakmak SITL'de (kumandasız) ertelemeyi hiç açtırmayabilirdi |
| K7.2 | Erteleme süresi | Sınırsız (`-1`) | Kural "mod aktif olduğu sürece"; PX4 varsayılanı 30 s |
| K7.3 | GPS kaybı süresi | 0,5 s (sabit, `GPS_LOSS_TIMEOUT`) | Kısa titremeleri ve alıcının susmasını kapsar; EKF'nin 5 s'lik süresinin içinde Land başlar |
| K7.4 | Mod isteği yolu | Hold, RTL, Land aynı yoldan; öncelik Land > RTL > Hold; yeni istek sayacı sıfırlar | Grup 5'in denenmiş yolu; `hold_request_count` artık istenen modun istek sayısı |
| K7.5 | "Kalan uçuş süresi az" | Batarya sayılır, `AF_LOW_BAT`'a uyar | Kullanıcının seçtiği seçeneğin parçası (soru 5) |
| K7.6 | QGC uyarıları | Seviye her yükseldiğinde bir kez (düşük, kritik, acil), GPS kaybında bir kez (fix dönünce yeniden kurulur), batarya dışı failsafe'te bir kez | Erteleme sırasında PX4'ün kendi failsafe uyarıları da susabileceği için |

## 4. Derleme ve test

| Kontrol | Sonuç |
|---|---|
| `make px4_sitl` | Uyarısız |
| `make tests TESTFILTER=AutoFollowGuidance` | 16/16 (yeni: `BatteryAndGpsConditions`, `NonBatteryFailsafesExcludeBattery`, `ModeRequestPriority`) |
| `make px4_fmu-v6c_default` | Flash **1 939 108 B (%98,63)**, önceki 1 937 316 B'den +1 792 B; kalan ~26 KB |
| `tez/pin/verify_pin.sh --worktree` | Önceki gibi 15 dosya, hepsi onay bekleyen 7 yolun içinde; yeni dosya yok |

### SITL (2026-11-23, `~/m15-sitl-araclari/G7*.py`, `run.sh`; ULog'lar `~/Desktop/Tez Dökümanları/AUTO-FOLLOW LOG/`)

Ortak akış: Position'da 10 m kalkış, kapalı çevrim duran hedef 20 m önde, AUTO FOLLOW, 12 s takip, sonra olay. Batarya `SIM_BAT_MIN_PCT` (%6 → kritik, %0 → acil), GPS `SIM_GPS_USED` = 0 (fix_type 0). Zamanlar ULog'dan (`grup7/analiz_g7.py`). **Bütün oturumlarda `COM_LOW_BAT_ACT` = 3** (SITL varsayılanı).

| Oturum | Ayar | Olay | Sonuç | ULog |
|---|---|---|---|---|
| G7B0 | Varsayılanlar (`AF_LOW_BAT` 0, `AF_GPS_LOSS` 0 görüldü) | Kritik, sonra acil | Kritikte ve acilde **AUTO FOLLOW'da kaldı** ("battery critical / emergency, tracking continues"); 38 s takip sürdü. Position'a geçilince PX4: 5 s Hold → Land, indi | `19_05_43.ulg` |
| G7B1 | `AF_LOW_BAT` 1 | Kritik | Kritikten **20 ms** sonra RTL; eve döndü, indi. PX4'ün RTL'si "zaten RTL'de" diye yinelenmedi | `19_08_22.ulg` |
| G7B2 | `AF_LOW_BAT` 2 | Kritik | Kritikten **10 ms** sonra Land; PX4'ün RTL'si araya girmedi, indi | `19_10_20.ulg` |
| G7G0 | `AF_GPS_LOSS` 0 | Fix kaybı | **0,49 s**'de "GPS lost, tracking continues", takip sürdü; fix kaybından **5,0 s** sonra yerel konum geçersiz, PX4 Descend (blind land) | `19_12_38.ulg` |
| G7G1 | `AF_GPS_LOSS` 1 | Fix kaybı | **0,51 s**'de Land; 5,0 s'de konum gidince PX4 inişi Descend olarak sürdürdü, indi | `19_14_16.ulg` |
| G7R | Varsayılanlar | Takipte kumanda sinyali kesildi (RC kaybı) | **0,64 s**'de "failsafe, PX4 takes over", erteleme kapandı; PX4 5 s Hold → RTL (`NAV_RCL_ACT` 2); mod bitince erteleme bir sonraki oturum için yeniden açıldı | `19_16_36.ulg` |

**Denenmeyenler:** `COM_LOW_BAT_ACT` = 0 ile oturum (PX4 aksiyonu olmadığı için daha kolay durum; 3 ile çakışmalı durum denendi). `AF_LOW_BAT` = 1 iken `COM_LOW_BAT_ACT` = 2 (RTL'den sonra PX4'ün Land'i devreye girer, kurala göre beklenen). Kalan uçuş süresi uyarısı SITL'de üretilmedi (birim testinde). RTL/Land reddi SITL'de üretilemedi (Hold reddi gibi; birim testindeki politika aynı).

## 5. Bilinen sınırlar ve kullanıcıya not

- **Erteleme açıkken PX4'ün kendi batarya uyarıları** (failsafe mesajları) susabilir; bunun yerine modülün "AUTO FOLLOW: battery …" uyarıları düşer. `health_and_arming_checks` mesajları ("Low battery", "Critical battery") ve uyarı sesi SITL'de yine geldi.
- **Kapalı = karar pilotta.** `AF_LOW_BAT` = 0 iken batarya acil seviyede de takip sürer; pilot inmezse batarya havada bitebilir. Bu, kullanıcının bilerek verdiği karar (soru 2).
- **GPS Kapalı ~5 s.** EKF konumu bırakınca PX4'ün Descend'i ertelenemez.
- Gerçek uçuştan önce önerilen ayar (Grup 0 madde 0.5) `COM_LOW_BAT_ACT` = 3: mod dışındaki uçuşu korur; mod içinde `AF_LOW_BAT` hükmeder.
