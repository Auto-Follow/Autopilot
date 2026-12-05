# AUTO FOLLOW (M15) sözlüğü: bizim verdiğimiz bütün adlar

> **Sürüm:** 9 (`AF_BETA` 0.10, metin düzeltmeleri), 2026-11-12 · **Durum:** guidance, filtre ve log mesajı yazıldı; kısa birim testi (Grup 3) geçti; Grup 2 sonrası kararlar (filtre ve sıra no sıfırlama, EKF sıfırlamasında kaydırma) işlendi; Grup 4'te mod açıkken SITL'de uçularak görüldü ve test göndericisi yazıldı (`implementation/grup-4-sitl-acik-cevrim.md`); Grup 5'te Hold isteği, `AF_YAWRATE_MAX`, sıra no kuralı (karar 1a) ve yön sıfırlamasında yaw kaydırma eklendi, `STATE_HOLD_ISTENDI` ve `hold_request_count` SITL'de görüldü (`implementation/grup-5-hold-gecisi.md`); Grup 6'da analiz script'i ve test göndericisinin S6/S7 seçenekleri eklendi, sözlük son kodla karşılaştırıldı (39 alan, 14 sabit, 17 parametre aynı). Bölüm 1, 3, 4, 5, 6 ve Bölüm 7'deki modül dosyaları **koddan doğrulandı** (✔). `STATE_*` ve `CHECK_*` sayısal değerleri artık kesin (`msg/AutoFollowStatus.msg`). Uçuşta (mod açıkken) değerler Grup 4'te SITL'de görüldü (S1–S5). Adlar **karar**; davranış ve değerler `spec.md`'den alındı. Kod yazıldıkça bu dosya **aynı commit'te** güncellenir.
>
> **Kapsam (Karar C3, 2026-11-10):** Yalnızca log alanları değil, M15'te bizim ad verdiğimiz her şey: mod, modül ve komutları, dosyalar, girdi mesajı, parametreler, log mesajı ve alanları, durumlar, doğrulama sonuçları, script'ler. Kullanıcı: "Bizim yazdığımız, isimlerini verdiğimiz her şeyi detaylı kaydet."

> ⚠️ **AUTO_FOLLOW_TARGET bizimle ilgili değildir.** PX4'ün kendi `AUTO_FOLLOW_TARGET` modu (GPS tabanlı Follow Me, `nav_state` = **19**, `msg/versioned/VehicleStatus.msg:55`; kod `FlightTaskAutoFollowTarget`, parametreler `FLW_TGT_*`) bizim **AUTO FOLLOW** modumuzla **ilgili değildir**. Bizimki dış modlara ayrılmış **23–30** aralığından bir numara alır; hangisi olduğu `auto_follow_status.mode_nav_state` alanında yazar. Bazı log araçları 19'u "Auto Follow" diye gösterebilir. Bizim kodda hiçbir şeye `AutoFollowTarget` / `follow_target` adı verilmez. RC anahtarı (`COM_FLTMODEx`) bizim modun dış mod sırasıyla ayarlanır: değer **100** = "External Mode 1" = bizim `nav_state` 23 (değer 23 değildir; `src/modules/manual_control/ManualControl.cpp:595`; Grup 4'te SITL'de denendi); QGC listesinde "Follow Me" ile "AUTO FOLLOW"u karıştırmayın.

**Nasıl okunur?** Logu (PlotJuggler, Flight Review ya da `tez/analiz/af_log_analiz.py`) açınca bizim alanlar `auto_follow_status.<alan>` diye görünür, ör. `auto_follow_status.state`. Aşağıdaki tablolarda her alanın ne demek olduğu, birimi, frame'i ve hangi durumda ne değer aldığı yazar.

**Frame'ler:** **body FRD** = drone'a bağlı (x ileri, y sağ, z aşağı) · **NED** = dünyaya bağlı (x kuzey, y doğu, z aşağı; orijin kalkış yeri, PX4'ün yerel konumu).

---

## 1. Mod ve modül

| Ad | Ne | Nerede görülür | Not | Kod |
|---|---|---|---|---|
| `AUTO FOLLOW` | Uçuş modunun kayıt adı | QGC mod listesi, RC anahtarı ayarı | Ad **değişmemeli**: PX4 modun yerini adın hash'iyle hatırlar (`COM_MODE${i}_HASH`, `src/modules/commander/module.yaml:5-16`). PX4 modu 23–30 aralığından bir `nav_state`'e atar. SITL'de **23** aldı; durdurup yeniden başlatınca yine 23 (`COM_MODE0_HASH` doldu). Grup 4: 10 SITL açılışının hepsinde 23, parametreler silinmeden yeniden açılışta da 23. PX4'ün kendi mesajlarında (STATUSTEXT, olay) mod "External 1" diye geçer, ör. `Switching to External 1 is currently not available`. | ✔ koddan doğrulandı (`AutoFollow.hpp`, `MODE_NAME`; SITL `commander status`: `External Mode 1: nav_state: 23, name: AUTO FOLLOW`) |
| `auto_follow` | PX4 modülü ve konsol komutu | `pxh>` (SITL) / NSH (6C) konsolu, `top`, `work_queue status` | Komutlar: `auto_follow start` (başlat ve modu kaydet), `auto_follow stop` (kaydı sil, PX4 kaldırana kadar en fazla 1 s bekle, durdur), `auto_follow status` (kayıt durumu, mod numarası, mod aktif mi, yerde mi, iç durum `STATE_*`, son `check_result`, `accept_count`, `no_target_count`, `hold_request_count`, nedene göre atılan mesaj sayıları, çevrim süresi/aralığı). Atılan mesaj için konsola en fazla saniyede bir `input sample rejected: CHECK_...` uyarısı düşer ("hedef yok" için uyarı yok). Hold 3 istekte de kabul edilmezse QGC'ye, konsola ve ULog'a **bir kez** kritik uyarı düşer: `AUTO FOLLOW: Hold rejected, holding position` (metin **geçici**, kullanıcıya soruldu: `implementation/grup-5-hold-gecisi.md` Bölüm 8 soru 1). Açılışta `rc.mc_apps` satırıyla kendiliğinden başlar, ama yalnızca `AF_ENABLE` = 1 ise (Karar B2-b, A13). **Grup 7:** `status` çıktısına `mode_request` / `request_count` ve erteleme, batarya, GPS satırı eklendi; yeni QGC uyarıları (her biri bir kez): `AUTO FOLLOW: battery <low|critical|emergency>, <tracking continues|RTL|Land>`, `AUTO FOLLOW: low remaining flight time, …`, `AUTO FOLLOW: GPS lost, <tracking continues|Land>`, `AUTO FOLLOW: failsafe, PX4 takes over` (batarya dışı failsafe, erteleme kapandı), `AUTO FOLLOW: <RTL|Land> rejected, pilot must take over`. İş kuyruğu `nav_and_controllers`, 50 Hz. Konsolda `perf` sayaçları `auto_follow: cycle` ve `auto_follow: interval` adıyla görünür. | ✔ koddan doğrulandı (`CMakeLists.txt` `MAIN auto_follow`; SITL'de üç komut denendi; Grup 2'de `status` çıktısı genişledi, SITL'de görüldü) |
| `CONFIG_MODULES_AUTO_FOLLOW` | Modülü firmware'e katan ayar | `boards/px4/sitl/default.px4board`, `boards/px4/fmu-v6c/default.px4board` | `=y` olunca modül derlenir. | ✔ koddan doğrulandı (`Kconfig`, iki kart dosyası) |
| `src/modules/auto_follow/` | Modülün klasörü | Repo | İçindeki dosyalar Bölüm 7'de. | ✔ |
| `rc.mc_apps` satırı | Açılışta başlatma | `ROMFS/px4fmu_common/init.d/rc.mc_apps` (dosyanın sonu) | `if param compare -s AF_ENABLE 1` → `then` → `auto_follow start` → `fi`; üstünde bir açıklama satırı. `MC_NN_EN` bloğunun kalıbı. | ✔ koddan doğrulandı (SITL: `AF_ENABLE` = 1 iken başladı, 0 iken başlamadı) |

## 2. Girdi mesajı (Pi → Pixhawk)

Pi, MAVLink `DEBUG_FLOAT_ARRAY` mesajını **MAVLink 2** ile gönderir (veri kısmı MAVLink 2'nin ek alanı; MAVLink 1 ile gelirse değerler 0 olur). PX4 bunu uORB `debug_array`'e çevirir. **Varsayım** (ICD yazılınca kesinleşir).

| Ad | Ne | Birim / frame | Not |
|---|---|---|---|
| `AF_LOS` | Mesajın `name` alanı | — | En fazla 9 karakter. Bu adı taşımayan `debug_array` örnekleri yalnızca sayılır (`CHECK_NAME`), `los_*` alanlarına yazılmaz. ✔ koddan doğrulandı (`AutoFollowGuidance.hpp`, `INPUT_NAME`; ad tam eşleşmeli, "AF_LOSX" geçmez) |
| `data[0]`, `data[1]`, `data[2]` | Hedef yönü: LOS birim vektörünün x, y, z bileşenleri | body FRD | Uzunluğu 1 olmalı (tolerans `AF_NORM_TOL`). z > 0 = hedef aşağıda. |
| `data[3]` | Yaş: görüntünün çekildiği andan gönderime kadar geçen süre | ms | Pixhawk gerçek yaşı `(şimdi − varış) + data[3]` diye hesaplar. |
| `data[4]` | Sıra numarası | — | Her mesajda artar. Float olarak gelir; 2²⁴'e kadar (30 Hz'de ~155 saat) kesin. Pixhawk "önceki" numarayı yalnızca `AF_DATA_TOUT` (0,5 s) boyunca **hiç `AF_LOS` adlı mesaj gelmezse** unutur (Karar 2026-11-11, 1a; 5b-a'nın inceltilmesi): yeniden başlayan Pi (susup 1'den sayar) kabul edilir, aynı mesajı tekrarlayan donmuş Pi'nin mesajları hep atılır (→ 0,5 s'de KAYIP_BEKLE, 1,5 s'de Hold; Grup 5'te SITL'de görüldü). |
| `data[5]` | Hedef var (1) / yok (0) | — | 0 bozuk veri sayılmaz; KAYIP_BEKLE'yi hemen başlatır. |

✔ Yerleşim koddan doğrulandı (`AutoFollowGuidance.hpp`, `InputIndex`; SITL'de pymavlink ile gönderilen değerler `los_*` alanlarında aynen görüldü). `data[6..57]` kullanılmaz.

Logda bu ham değerler `auto_follow_status`'un `los_*` alanlarına kopyalanmış olarak görülür (Bölüm 4.2). Ham `debug_array` yalnızca PX4'ün debug log profili açıksa loglanır; gerek yoktur.

## 3. Parametreler (`AF_*`, QGC → Parameters)

QGC'de **`AUTO FOLLOW`** grubu altında görünürler (Karar 2026-11-10; açıklamalar İngilizce, PX4 geleneği; Türkçe açıklamalar bu tabloda).

Hepsi QGC'den değiştirilir, derleme gerekmez. Açılar QGC'de **derece** girilir, kod içinde radyana çevrilir. Min–max dışındaki değer QGC'de girilemez.

✔ **Koddan doğrulandı (Grup 1; Grup 5'te `AF_YAWRATE_MAX` eklendi, 17 parametre):** parametrelerin adı, varsayılanı, birimi ve min–max'ı `src/modules/auto_follow/module.yaml` ile bu tabloyla birebir aynı; SITL'de `param show AF_*` ile görüldü. `AF_ENABLE` tam sayıdır (0/1) ve "değişince yeniden başlatma gerekir" diye işaretlidir; modül bu parametreyi okumaz, yalnızca `rc.mc_apps` okur. Birimsiz parametreler (`AF_K_FF`, `AF_ALPHA`, `AF_BETA`, `AF_NORM_TOL`) QGC'de birimsiz görünür. QGC'deki parametre **grubu** `AUTO FOLLOW` (Karar 2026-11-10, kullanıcı "öneri"; rapor §5.1 U1.2).

| Ad | Ne işe yarar | Varsayılan | Birim | Min–max | Ne zaman değiştirilir? |
|---|---|---|---|---|---|
| `AF_ENABLE` | AUTO FOLLOW modülünü açılışta başlat (1) ya da başlatma (0). 0 iken mod QGC listesinde görünmez | **1** | — | 0–1 | **Varsayılan 1 (kullanıcı kararı 2026-11-12; önce 0 idi):** her derlemede ve ilk yüklemede modül açılışta başlar, mod listede görünür. Kapatmak için 0 yap, QGC'den **Reboot Vehicle** (güç kesmek gerekmez); açmak için yeniden 1 + reboot. Daha önce elle 0 kaydedilmiş bir parametre dosyası 0'da kalır. SITL'de `PX4_PARAM_AF_ENABLE=1` artık gerekmez |
| `AF_TRK_ANG` | Takip açısı: hedefe bu aşağı bakış açısıyla bakılacak mesafede durulur. İstenen mesafe = yükseklik farkı / tan(`AF_TRK_ANG`) | 30 | deg | 5–85 | Kamera eğimi (m06) bilinince ona eşitlenir. Büyük açı = daha yakın takip. |
| `AF_K_DIST` | Mesafe kazancı K: 1 m mesafe hatası için kaç m/s hız istenir | 0.5 | 1/s | 0–2 | Mesafe yavaş toplanıyorsa artır, salınım varsa azalt. |
| `AF_K_FF` | Hedef hızı katsayısı c: filtrenin bulduğu hedef hızının ne kadarı hız isteğine eklenir (0 = kapalı) | 0 | — | 0–1.5 | Açık çevrim testlerde **0**. Yürüyen hedefte (kapalı çevrim) geride kalınıyorsa açılır. |
| `AF_VEL_MAX` | En büyük yatay hız isteği | 2 | m/s | 0.1–5 | İlk uçuşlarda düşük tutulur. |
| `AF_ACC_MAX` | Hız isteğinin değişim sınırı (ivme) | 3 | m/s² | 0.5–5 | Sert eğilme görülürse azaltılır. 3 = PX4'ün otomatik modlarındaki değer. |
| `AF_ALPHA` | Alpha-beta filtresinin konum katsayısı: büyük = ölçüme hızlı uyar ama gürültülü | 0.5 | — | 0–1 | SITL'de log analizine göre ayarlanır. |
| `AF_BETA` | Alpha-beta filtresinin hız katsayısı: büyük = hız kestirimi hızlı ama gürültülü | **0.10** | — | 0–1 | `AF_ALPHA` ile birlikte. İlk değer 0.17 idi (β ≈ α²/(2−α), Benedict–Bordner); S7 taramasından sonra **0.10** (kullanıcı kararı 2026-11-12, Grup 6 soru 5-b): `AF_K_FF` = 1,0'da 0.17 hız kestirimini titretiyordu (±0,3 m/s), 0.10'da sakin (±0,03 m/s); bedeli hedefin hızına ~0,56 s'de yetişmesi (0.17'de 0,3–0,4 s). |
| `AF_DATA_TOUT` | Veri zaman aşımı: bu süre geçerli veri gelmezse KAYIP_BEKLE. Yaşı bundan büyük mesaj da atılır | 0.5 | s | 0.1–5 | Pi'nin gönderim hızına göre. |
| `AF_LOST_T` | KAYIP_BEKLE'de bu süre dolarsa Hold istenir | 1.0 | s | 0–30 | İlk uçuşlarda kısa. Güven arttıkça uzatılır (kısa kayıplarda takip kesilmesin). |
| `AF_YAW_MIN_D` | Hedefe yatay mesafe bunun altındaysa burun çevrilmez (son yaw tutulur) | 1 | m | 0–10 | Hedef tam altındayken burun sağa sola savrulmasın diye. |
| `AF_YAWRATE_MAX` | Burun yönü isteğinin en büyük dönüş hızı: komut edilen yaw her çevrimde en fazla `AF_YAWRATE_MAX × geçen süre` kadar değişir (kısa yoldan, ±180°'yi geçerek). Yalnızca TAKIP'te etkili (beklemede yaw zaten sabit). PX4'ün kendi sınırı `MC_YAWRATE_MAX` (200°/s) ayrıca geçerli | 60 | deg/s | 5–200 | Kullanıcının kararı (2026-11-11, "AF_YAWRATE_MAX 60"); 60 = PX4'ün otomatik modlarındaki `MPC_YAWRAUTO_MAX`. Dönüş sert görünürse azalt, hedef yana kaçıyorsa artır. ✔ Grup 5: SITL S2'de komut tam 60,0°/s, drone 59,9°/s döndü (sınır yokken 192°/s) |
| `AF_TGT_HGT` | Hedefte bakılan noktanın yerden yüksekliği (insanın gövdesi) | 1.0 | m | 0–2.5 | Model insanın neresini işaretliyorsa ona göre. |
| `AF_GND_OFS` | Hedefin durduğu zeminin kalkış yerine göre yüksekliği | 0 | m | −20–20 | Kalkış yeri ile takip alanı farklı yükseklikteyse. Flash'a sığmazsa çıkarılacak ilk parametre. |
| `AF_NORM_TOL` | LOS uzunluğunun 1'den en fazla ne kadar sapabileceği | 0.1 | — | 0.01–0.5 | — |
| `AF_MIN_DEP` | En küçük aşağı bakış açısı; daha sığ bakışlar atılır (mesafe hatası çok büyür) | 10 | deg | 1–60 | — |
| `AF_MAX_RNG` | En büyük kabul edilen yatay mesafe | 40 | m | 1–200 | — |
| `AF_LOW_BAT` | AUTO FOLLOW aktifken kritik (%7) ya da acil (%5) batarya veya "kalan uçuş süresi az" uyarısında ne yapılacağı: **0** QGC'ye uyarı, takip sürer (acilde de; karar pilotta) · **1** hemen RTL · **2** hemen Land. Mod aktifken PX4'ün batarya failsafe'i (`COM_LOW_BAT_ACT`) ertelenir ve bu parametre hükmeder; mod pasifken hiçbir etkisi yok, `COM_LOW_BAT_ACT` geçerli | 0 | — | 0–2 | Kullanıcının kararı (2026-11-23, ad dahil). ✔ Grup 7 SITL: 0'da kritik ve acilde takip sürdü; 1'de kritikten 20 ms sonra RTL; 2'de 10 ms sonra Land (`COM_LOW_BAT_ACT` = 3 iken) |
| `AF_GPS_LOSS` | AUTO FOLLOW aktifken GPS alıcısı 0,5 s 3D fix vermezse: **0** QGC'ye uyarı, takip sürer (EKF konumu ~5 s sonra bırakınca PX4 modu keser ve Descend yapar; bu ertelenemez) · **1** hemen Land (konum henüz geçerliyken) | 0 | — | 0–1 | Kullanıcının kararı (2026-11-23, ad dahil). ✔ Grup 7 SITL: 0'da 0,49 s'de uyarı, 5,0 s'de PX4 Descend; 1'de 0,51 s'de Land |

## 4. Log mesajı `auto_follow_status`

- **Mesaj dosyası:** `msg/AutoFollowStatus.msg` → uORB topic `auto_follow_status`.
- **Ne zaman yayınlanır:** Modül çalıştığı sürece her çevrimde, **saniyede 50 kez**; mod kapalıyken (PASIF) de. Böylece masa testinde de, modu açmadan önceki anlar da logda görünür.
- **Kaydı:** PX4'ün varsayılan log listesine eklenir (`src/modules/logger/logged_topics.cpp`); her logda her zaman vardır, ayar açmak gerekmez. Log ancak PX4 log alırken tutulur (`SDLOG_MODE`; gerçek kartta varsayılan yalnız arm iken).
- **Geri dönüş:** Hüseyin `msg/` ve `logged_topics.cpp` yollarını onaylamazsa bu mesaj olmaz; aynı değerler `debug_array`'e konur ve logda `data[0]`, `data[1]`… diye görünür. O durumda bu bölüme "`data[i]` ↔ alan" eşleme tablosu eklenir.
- ✔ **Koddan doğrulandı (Grup 2):** 39 alanın adı ve tipi `msg/AutoFollowStatus.msg` ile bu tablolarla birebir aynı, önek yok. `msg/CMakeLists.txt`'te listeye, `logged_topics.cpp`'de `add_default_topics`'e (`add_topic("auto_follow_status")`, aralıksız) birer satır. SITL'de: `uorb top` 50 Hz, ULog'da (pyulog 1.2.4) alanlar kendi adlarıyla, diziler `los_frd[0]`, `los_frd[1]`… diye; 96 s'de 4 809 örnek (50,0 Hz), mod kapalıyken de.
- **NaN** = "henüz hesaplanmadı / bu durumda hesaplanmıyor". Grafik araçlarında NaN olan yerlerde çizgi kesilir.
- "Hangi durumda ne değer" sütunu artık kodun yaptığını yazar; mod açıkken görülecek değerler Grup 4'te SITL'de doğrulanacak.

### 4.1 Durum ve mod

| Alan | Tip | Birim | Anlam | Hangi durumda ne değer |
|---|---|---|---|---|
| `timestamp` | uint64 | µs | Mesajın yayın anı (PX4 saati, açılıştan beri) | Her mesajda |
| `mode_nav_state` | uint8 | — | PX4'ün AUTO FOLLOW'a verdiği mod numarası | 23–30. Kayıt henüz yoksa 0. **19 değildir** (⚠️ yukarıdaki uyarı) |
| `mode_active` | bool | — | PX4'ün şu anki modu AUTO FOLLOW mu | `vehicle_status.nav_state == mode_nav_state` ise 1; kayıt yoksa 0 |
| `state` | uint8 | — | Modun iç durumu | Bkz. Bölüm 5 (`STATE_*`). `mode_active` = 0 iken her zaman 0 (PASIF) |

### 4.2 Pi'den gelen ham veri (son `AF_LOS` mesajı)

| Alan | Tip | Birim | Anlam | Hangi durumda ne değer |
|---|---|---|---|---|
| `los_timestamp` | uint64 | µs | Son `AF_LOS` mesajının Pixhawk'a **varış** anı | Mesaj hiç gelmediyse 0. Adı `AF_LOS` olmayan mesaj bu alanları değiştirmez (Grup 2 notu Bölüm 7, soru 1) |
| `los_frd` | float32[3] | — (body FRD) | Ham LOS x, y, z (`data[0..2]`) | Doğrulamadan geçmese de son gelen `AF_LOS` değeri yazılır (NaN gelirse NaN). Hiç gelmediyse 0 |
| `los_age` | float32 | ms | Pi'nin bildirdiği yaş (`data[3]`) | Aynı |
| `los_seq` | uint32 | — | Sıra numarası (`data[4]`, tam sayıya çevrilmiş) | Aynı. `data[4]` negatif, NaN ya da 2³² üstüyse 0 yazılır (kontrol yine gelen float değerle yapılır) |
| `los_target` | bool | — | Hedef var bayrağı (`data[5]` = 1 ise 1) | 1'den farklı her değer 0 yazılır ve `CHECK_NO_TARGET` olur; TAKIP'teyken KAYIP_BEKLE hemen başlar |

### 4.3 Doğrulama ve sayaçlar

| Alan | Tip | Birim | Anlam | Hangi durumda ne değer |
|---|---|---|---|---|
| `check_result` | uint8 | — | Son `debug_array` mesajının doğrulama sonucu (adı `AF_LOS` olmayanlar dahil) | Bkz. Bölüm 6 (`CHECK_*`). Yeni mesaj gelene kadar aynı kalır; hiç mesaj gelmediyse 0 (dikkat: `CHECK_OK` ile aynı değer; `los_timestamp` = 0 ve `accept_count` = 0 "mesaj yok" demektir) |
| `accept_count` | uint32 | adet | Kabul edilen mesaj sayısı (açılıştan beri) | 9 kontrolü geçen her mesajda 1 artar, mod kapalıyken de |
| `reject_name_count` | uint32 | adet | Adı `AF_LOS` olmadığı için atılan | `CHECK_NAME` |
| `reject_nonfinite_count` | uint32 | adet | NaN / sonsuz değer içerdiği için atılan | `CHECK_NONFINITE` |
| `reject_norm_count` | uint32 | adet | LOS uzunluğu 1'den çok saptığı için atılan | `CHECK_NORM` |
| `reject_seq_count` | uint32 | adet | Sıra no artmadığı için (tekrar / geri) atılan | `CHECK_SEQ`. "Önceki" = 1–4. kontrolleri geçen son mesajın numarası (Karar 5a); `AF_DATA_TOUT` boyunca **hiç `AF_LOS` adlı mesaj** gelmezse unutulur, sonraki mesaj bu kontrolden geçer (Karar 2026-11-11, 1a). Donmuş Pi aynı mesajı tekrarlarsa her tekrar burada sayılır |
| `reject_age_count` | uint32 | adet | Gerçek yaş `AF_DATA_TOUT`'tan büyük olduğu için atılan | `CHECK_AGE` |
| `reject_position_count` | uint32 | adet | Drone'un kendi yerel konumu geçersiz olduğu için atılan | `CHECK_POSITION` (ör. masada GPS yok) |
| `reject_depression_count` | uint32 | adet | Aşağı bakış açısı `AF_MIN_DEP`'ten küçük olduğu için atılan | `CHECK_DEPRESSION` |
| `reject_range_count` | uint32 | adet | Yükseklik farkı ≤ 0 ya da mesafe `AF_MAX_RNG`'den büyük olduğu için atılan | `CHECK_RANGE` |
| `no_target_count` | uint32 | adet | "Hedef yok" bayrağıyla gelen mesaj sayısı | `CHECK_NO_TARGET` (bozuk veri değil; konsol uyarısı basılmaz) |

Bütün sayaçlar açılıştan beri sayar, sıfırlanmaz, mod kapalıyken de artar. Aynı sayılar `auto_follow status` çıktısında da görülür. Nedene göre `perf` sayacı yoktur (Karar 2026-11-10, 2-a); sayaçlar yalnızca bu log mesajında ve `auto_follow status`'ta.
| Alan | Tip | Birim | Anlamı | Not |
|---|---|---|---|---|
| `latency` | float32 | ms | Kullanılan ölçümün toplam gecikmesi = (işlem anı − varış) + yaş | Son **kabul edilen** mesajın değeri; hiç kabul edilmediyse NaN. İşlem anı varıştan en fazla ~20 ms sonradır. Gecikme telafisi gerekip gerekmediği buna bakılarak karar verilecek (m13/m16) |

### 4.4 Geometri (yönden hedefin yerine)

| Alan | Tip | Birim | Anlam | Hangi durumda ne değer |
|---|---|---|---|---|
| `los_ned` | float32[3] | — (NED) | Dünyaya çevrilmiş LOS (birim uzunluğa getirilip mesajın işlendiği çevrimdeki en son tutumla; varıştan en fazla ~20 ms sonra) | Bu bölümdeki dört alan, geometri adımına ulaşan **son** mesajındır (ilk 7 kontrolü geçen; kontrol 8 ya da 9'da atılanlar dahil). Hiç ulaşmadıysa NaN |
| `depression` | float32 | rad | Aşağı bakış açısı δ = asin(`los_ned` z) | Örnek: LOS (0.8, 0, 0.6), düz uçuş → 0.644 rad (36.9°; SITL'de yerde 0.6436 görüldü). Hedef yukarıdaysa negatif |
| `height_diff` | float32 | m | Yükseklik farkı h = drone yüksekliği − `AF_GND_OFS` − `AF_TGT_HGT` | Örnek: 10 m irtifa → 9.0 m. Drone yerdeyken ≈ −1.0 m (→ `CHECK_RANGE`). Açı kontrolünde (`CHECK_DEPRESSION`) atılan mesajda NaN |
| `range_meas` | float32 | m | Bu ölçümden çıkan yatay mesafe d = h / tan(δ) | Örnek → 12.0 m. h ≤ 0 iken negatif çıkar (mesaj atılır). `CHECK_DEPRESSION`'da NaN |

### 4.5 Alpha-beta filtresi (girdi ve çıktı)

| Alan | Tip | Birim | Anlam | Hangi durumda ne değer |
|---|---|---|---|---|
| `target_meas_ned` | float32[2] | m (NED x, y) | **Filtre girdisi:** bu ölçümden bulunan hedef konumu | Geometriye ulaşan son mesajın; kontrol 8 ya da 9'da atıldıysa NaN. Hiç yoksa NaN |
| `target_est_ned` | float32[2] | m (NED x, y) | **Filtre çıktısı:** kestirilen hedef konumu | Her çevrimde (mod kapalıyken de) son hızla ilerletilir. İlk kabul edilen ölçümde ölçüme eşit. Filtre kurulmadıysa ya da EKF konum **veya yön** sıfırlamasından sonra (yön: Karar 2026-11-11, 3-b) yeni ölçüm gelene kadar NaN. **Uzun kesinti (Karar 2026-11-10, 3):** `AF_DATA_TOUT` (0,5 s) boyunca 9 kontrolü geçen mesaj gelmezse NaN olur (filtre sıfırlanır; mod kapalıyken süre son geçerli mesajdan, açıkken `max(son geçerli mesaj, giriş anı)`'ndan sayılır, yani TAKIP → KAYIP_BEKLE ile aynı çevrimde); sonraki ilk kabul edilen ölçümde yine ölçüme eşit |
| `target_vel_ned` | float32[2] | m/s (NED x, y) | **Filtre çıktısı:** kestirilen hedef hızı | İlk ölçümde 0. Kurulmadıysa NaN. `target_est_ned` ile birlikte uzun kesintide ve EKF konum sıfırlamasında NaN olur; yeniden kurulunca 0'dan başlar (eski hız taşınmaz). Açık çevrimde drone'un kendi hızına yakın çıkar (hedef drone'la "kayar"); bu yüzden orada `AF_K_FF` = 0 |
| `filter_updated` | bool | — | Bu çevrimde yeni ölçümle düzeltme yapıldı mı | Yalnızca 9 kontrolü geçen mesajın işlendiği çevrimde 1; diğer çevrimlerde 0 (yalnızca tahmin) |

### 4.6 Guidance (karar ve PX4'e giden istek)

| Alan | Tip | Birim | Anlam | Hangi durumda ne değer |
|---|---|---|---|---|
| `range_est` | float32 | m | Kestirilen hedefe yatay mesafe | Yalnızca TAKIP'te (yerel konum geçerli, filtre kurulu); diğer durumlarda NaN |
| `range_desired` | float32 | m | İstenen mesafe = h / tan(`AF_TRK_ANG`); h = son **kabul edilen** mesajın `height_diff`'i | Örnek: h = 9.0 m, 30° → 15.6 m. TAKIP dışında NaN |
| `vel_cmd_law` | float32[2] | m/s (NED x, y) | Kuralın istediği hız, sınırlardan **önce** | Örnek: (12.0 − 15.6) · 0.5 → 1.8 m/s geri. TAKIP dışında NaN |
| `vel_cmd` | float32[2] | m/s (NED x, y) | `AF_VEL_MAX` kırpması ve `AF_ACC_MAX` sınırından **sonra**, PX4'e giden hız. İvme sınırı vektörün büyüklüğüne uygulanır (her yönde aynı) | KAYIP_BEKLE ve HOLD_ISTENDI'de 0; TAKIP'te yerel konum geçersizse ya da filtre kurulu değilse 0. Moda girişte drone'un o anki yatay hızından başlar; KAYIP_BEKLE'den TAKIP'e dönüşte 0'dan. PASIF'te NaN |
| `yaw_cmd` | float32 | rad (NED) | Burun yönü isteği (drone → kestirilen hedef), **`AF_YAWRATE_MAX` ile sınırlanmış** hâli (`trajectory_setpoint.yaw`'a giden) | Moda girişte drone'un o anki yönü; TAKIP'te hedef yönüne her çevrimde en fazla `AF_YAWRATE_MAX × dt` yaklaşır (60°/s'de 1,2°); KAYIP_BEKLE ve HOLD_ISTENDI'de son yaw. **EKF yön sıfırlamasında** (`heading_reset_counter` değişir) `delta_heading` kadar kaydırılır (Karar D5-a; drone dönmez, logda değer sıçrama kadar değişir; SITL'de görülmedi, doğrulanacak). PASIF'te NaN |
| `yaw_frozen` | bool | — | Hedef `AF_YAW_MIN_D`'den yakın olduğu için yaw sabit mi | Yalnızca TAKIP'te 1 olabilir; diğer durumlarda 0 |
| `alt_hold_z` | float32 | m (NED z, aşağı +) | Tutulan irtifa: moda girildiği andaki z | Örnek: 10 m irtifa → −10.0. PASIF'te NaN. Girişte irtifa geçersizse NaN (yalnızca masada olabilir; o zaman PX4'e dikey hız 0 istenir). **EKF dikey konum sıfırlamasında** (`z_reset_counter` değişir) `delta_z` kadar kaydırılır; drone gerçekte aynı irtifada kalır, logda değer sıçrama kadar değişir (Karar 2026-11-10, 4). Tutulan yatay konum da (logda alanı yok, `trajectory_setpoint.position[0..1]`'de görülür) `delta_xy` kadar kaydırılır |

### 4.7 Süreler

| Alan | Tip | Birim | Anlam | Hangi durumda ne değer |
|---|---|---|---|---|
| `time_since_valid` | float32 | s | Son geçerli (9 kontrolü geçen) mesajdan beri geçen süre, mesajın varış anından | Mod açıkken `max(son geçerli, giriş anı)`'ndan sayılır (hedefsiz girişte giriş anından). TAKIP'te `AF_DATA_TOUT`'u geçince KAYIP_BEKLE. PASIF'te hiç geçerli mesaj gelmediyse NaN |
| `lost_time` | float32 | s | Hold sayacı: `AF_LOST_T`'ye doğru sayılan süre | TAKIP ve PASIF'te 0. Veri kesilince ya da "hedef yok" gelince KAYIP_BEKLE'nin başından sayar. **Hedefsiz girişte** ilk `AF_DATA_TOUT` (0.5 s) boyunca 0 kalır, sonra sayar (Hold girişten 1.5 s sonra, A3). `AF_LOST_T`'yi geçince HOLD_ISTENDI; HOLD_ISTENDI'de saymaya devam eder |
| `hold_request_count` | uint8 | adet | Şu anki `mode_request` (Hold, RTL ya da Land) için PX4'e gönderilen istek sayısı (Görev grubu 7'den önce yalnızca Hold) | Her HOLD_ISTENDI döneminin başında sıfırdan sayar; ilk istek o çevrimde gider, yani normalde **1** (logda 0 görünmez). PX4 kabul etmezse (ret ya da 1 s içinde cevap yok) 1 s arayla en fazla **3**. Mod kapandıktan sonra (PASIF) bir sonraki döneme kadar son değer kalır; açılıştan beri hiç Hold istenmediyse 0. 3 olup durum HOLD_ISTENDI'de kalıyorsa Hold kabul edilmemiştir (QGC uyarısı düşer). İsteğin kendisi `vehicle_command`'da (komut 100001 = `VEHICLE_CMD_SET_NAV_STATE`, `param1` = 4), cevabı `vehicle_command_ack`'te (sonuç 0 = kabul, 1 = şimdilik ret). ✔ Grup 5: SITL'deki bütün Hold'larda (7) 1, PX4 her seferinde kabul etti | · **Grup 7:** istenen mod değişince (ör. Hold → Land) sıfırdan sayar; RTL/Land için de normalde 1 (SITL'de hepsi ilk istekte kabul edildi)
| `mode_request` | uint8 | — | Modülün commander'dan istediği mod: 0 `REQUEST_NONE`, 1 `REQUEST_HOLD` (hedef kaybı), 2 `REQUEST_RTL` (kritik batarya, `AF_LOW_BAT` 1), 3 `REQUEST_LAND` (kritik batarya `AF_LOW_BAT` 2 ya da GPS kaybı `AF_GPS_LOSS` 1) | Yalnızca mod aktifken 0 dışı; öncelik Land > RTL > Hold; disarm iken RTL/Land yok. PX4 kabul edip mod değişince 0 olur (logda tek bir çevrim görülebilir). ✔ Grup 7 SITL |
| `battery_warning` | uint8 | — | `failsafe_flags.battery_warning`: 0 yok, 1 düşük (`BAT_LOW_THR` %15), 2 kritik (`BAT_CRIT_THR` %7), 3 acil (`BAT_EMERGEN_THR` %5), 4 arızalı | Mod kapalıyken de yazılır. 2 ve üstü `AF_LOW_BAT`'ı devreye sokar. ✔ Grup 7 SITL |
| `battery_low_remaining_time` | bool | — | `failsafe_flags.battery_low_remaining_time` (PX4'ün kalan uçuş süresi tahmini az) | Batarya sayılır: 1 olunca `AF_LOW_BAT` uygulanır. SITL'de üretilmedi (birim testinde) |
| `gps_lost` | bool | — | `vehicle_gps_position`'da son 0,5 s'dir 3D fix (`fix_type` ≥ 3) yok; ilk fix'ten önce de 1 | Mod kapalıyken de yazılır. ✔ Grup 7 SITL: fix kaybından 0,49–0,51 s sonra 1 |
| `failsafe_defer` | bool | — | Modülün commander'dan PX4 failsafe'lerini ertelemesini istediği (`config_overrides_request.defer_failsafes`); commander bunu **yalnızca AUTO FOLLOW aktifken** uygular | Kayıttan sonra 1. Mod aktifken batarya dışı ertelenebilen bir failsafe (RC kaybı, bağlantı kaybı, motor arızası, dengesiz pervane …) yükselirse 0 olur ve QGC'ye `AUTO FOLLOW: failsafe, PX4 takes over` düşer; mod pasif olunca yine 1. ✔ Grup 7 SITL (RC kaybında 0,64 s) |

## 5. Durumlar (`state` alanı)

✔ **Koddan doğrulandı (Grup 2, Grup 5):** adlar ve değerler `msg/AutoFollowStatus.msg` sabitleriyle aynı; geçişler `AutoFollowGuidance.cpp` `update_state`. Grup 5'ten beri HOLD_ISTENDI'ye geçilince PX4'ten Hold istenir (`AutoFollow.cpp` `update_hold_request`; tekrar kuralı `hold_action`); SITL'de son geçerli mesajdan ~1,53 s sonra `nav_state` = 4 oldu.

| Değer | Ad | Ne demek | Drone ne yapar | Nasıl çıkılır |
|---|---|---|---|---|
| 0 | `STATE_PASIF` | Mod kapalı | AUTO FOLLOW hiçbir istek göndermez; gelen veri yine doğrulanır, geometri ve filtre çalışır, loglanır (guidance çalışmaz) | Pilot AUTO FOLLOW'u açınca: son `AF_DATA_TOUT` içinde geçerli mesaj varsa ve ondan sonra "hedef yok" gelmediyse TAKIP, yoksa KAYIP_BEKLE |
| 1 | `STATE_TAKIP` | Geçerli veri var | Hedefi takip eder: hız + sabit irtifa + burun hedefte | `AF_DATA_TOUT` (0.5 s) geçerli veri yoksa ya da Pi "hedef yok" derse → KAYIP_BEKLE · pilot başka moda geçerse → PASIF |
| 2 | `STATE_KAYIP_BEKLE` | Hedef kayıp, kısa bekleme | Yerinde bekler: kayıp anındaki konum, hız 0, son yaw, giriş irtifası | `AF_LOST_T` (1.0 s) dolmadan geçerli veri gelirse → TAKIP (kendiliğinden) · dolarsa ve **araç arm'lıysa** → HOLD_ISTENDI · **disarm iken** (masa testi; Karar 2026-11-12) süre dolsa da KAYIP_BEKLE'de kalır, geçerli veri gelince → TAKIP; `lost_time` saymaya devam eder · pilot başka moda geçerse → PASIF |
| 3 | `STATE_HOLD_ISTENDI` | PX4'ten Hold istendi | Bu duruma girilen çevrimde PX4'e Hold isteği gönderilir; PX4 Hold moduna geçene kadar yerinde bekler (KAYIP_BEKLE'deki tutma noktası). PX4 reddederse 1 s arayla en fazla 3 istek; üçü de kabul edilmezse QGC'ye bir kez uyarı, drone bu durumda yerinde beklemeyi sürdürür, modül başka mod (RTL, iniş) istemez. Normalde bu durum yalnızca 1–2 çevrim (20–40 ms) sürer | PX4 Hold'a geçince → PASIF. Takibe **kendiliğinden dönülmez**: RC anahtarı yerinde bırakılırsa ve veri geri gelse de Hold sürer; pilot modu yeniden açar (RC anahtarını başka konuma alıp geri getirir ya da QGC'den seçer). ✔ Grup 5'te SITL'de ikisi de denendi. Pilot başka moda geçerse de → PASIF |

**Zaman çizelgeleri:**
- Veri kesilirse: `son geçerli mesaj ──0.5 s──▶ KAYIP_BEKLE ──1.0 s──▶ Hold` (toplam 1.5 s).
- Pi "hedef yok" derse: `bayrak 0 ──▶ KAYIP_BEKLE (hemen) ──1.0 s──▶ Hold`.
- Hedef görünmezken moda girilirse: `giriş ──▶ KAYIP_BEKLE ──(girişten 1.5 s)──▶ Hold`.

## 6. Doğrulama sonuçları (`check_result` alanı)

Kontroller bu sırayla yapılır; ilk geçilemeyen kontrol sonucu belirler. ✔ **Koddan doğrulandı (Grup 2):** sayısal değerler (0–9) kesin (`msg/AutoFollowStatus.msg`), sıra `AutoFollowGuidance.cpp` (`check_input` 1–7, `compute_geometry` 8–9). SITL'de 0, 1, 2, 3, 4, 5, 6, 8, 9 değerleri gönderilen test mesajlarıyla görüldü (7 için GPS'siz ortam gerekir). Kontroller "NaN geçemez" biçiminde yazıldı.

| Değer | Ad | Ne demek | Sayaç |
|---|---|---|---|
| 0 | `CHECK_OK` | Mesaj kabul edildi, filtreye girdi | `accept_count` |
| 1 | `CHECK_NAME` | Mesajın adı `AF_LOS` değil (başka bir program da `debug_array` gönderiyor olabilir) | `reject_name_count` |
| 2 | `CHECK_NONFINITE` | Değerlerden biri NaN ya da sonsuz | `reject_nonfinite_count` |
| 3 | `CHECK_NORM` | LOS uzunluğu 1'den `AF_NORM_TOL`'den fazla sapıyor | `reject_norm_count` |
| 4 | `CHECK_SEQ` | Sıra no öncekinden büyük değil (tekrar ya da geri). "Önceki" = 1–4. kontrolleri geçen son mesajın sıra no'su; ilk mesajda ve `AF_DATA_TOUT` boyunca hiç `AF_LOS` gelmedikten sonraki mesajda karşılaştırma yok (Karar 1a) | `reject_seq_count` |
| 5 | `CHECK_AGE` | Gerçek yaş = (şimdi − varış) + `data[3]`, `AF_DATA_TOUT`'tan küçük değil (görüntü çok eski) | `reject_age_count` |
| 6 | `CHECK_NO_TARGET` | Pi "hedef yok" dedi (`data[5]` 1 değil); bozuk veri değil, TAKIP'teyken KAYIP_BEKLE hemen başlar | `no_target_count` |
| 7 | `CHECK_POSITION` | Drone'un kendi yerel konumu geçersiz (ör. GPS yok, masa testi) | `reject_position_count` |
| 8 | `CHECK_DEPRESSION` | Aşağı bakış açısı `AF_MIN_DEP`'ten küçük (hedef ufka çok yakın ya da yukarıda) | `reject_depression_count` |
| 9 | `CHECK_RANGE` | Yükseklik farkı ≤ 0 ya da mesafe `AF_MAX_RNG`'den büyük | `reject_range_count` |

## 7. Dosyalar ve script'ler

| Ad | Ne | Kilit durumu |
|---|---|---|
| `src/modules/auto_follow/AutoFollow.cpp/.hpp` | Modülün ana kodu: PX4'e kayıt, 50 Hz çevrim, girdi okuma, setpoint, Hold isteği ve log yayını | Kilitli, onay gerekli · ✔ Grup 1 (kayıt, arming check, 50 Hz), Grup 2 (girdi, setpoint, log), Grup 5 (Hold isteği, yaw sınırı, yön sıfırlaması, sıra no kuralı) |
| `src/modules/auto_follow/AutoFollowGuidance.cpp/.hpp` | Hesaplar: doğrulama, geometri, guidance kuralı, sınırlar (hız, ivme, yaw hızı), durum makinesi, Hold tekrar kuralı (ayrı kütüphane `AutoFollowGuidance`, birim testi için; uORB ve parametre okumaz) | Kilitli, onay gerekli · ✔ Grup 2'de yazıldı, Grup 5'te yaw sınırı ve Hold tekrar kuralı eklendi |
| `src/modules/auto_follow/AlphaBetaFilter.hpp` | Alpha-beta filtresi sınıfı | Kilitli, onay gerekli · ✔ Grup 2'de yazıldı |
| `src/modules/auto_follow/AutoFollowGuidanceTest.cpp` | Kısa birim testi (`make tests TESTFILTER=AutoFollowGuidance`) | Kilitli, onay gerekli · ✔ Grup 3'te yazıldı (7 test), düzeltme turunda 9, Grup 5'te 12 test; hepsi geçti |
| `src/modules/auto_follow/CMakeLists.txt`, `Kconfig`, `module.yaml` | Derleme, açma ayarı, parametre tanımları | Kilitli, onay gerekli · ✔ Grup 1'de yazıldı |
| `msg/AutoFollowStatus.msg` | Log mesajının tanımı (Bölüm 4) | Kilitli, onay gerekli · ✔ Grup 2'de yazıldı |
| `msg/CMakeLists.txt` (satır) | Mesaj listesine `AutoFollowStatus.msg` | Kilitli, onay gerekli · ✔ Grup 2'de yazıldı |
| `src/modules/logger/logged_topics.cpp` (satır) | `add_topic("auto_follow_status");`: her logda, her yayın (aralıksız) | Kilitli, onay gerekli · ✔ Grup 2'de yazıldı |
| `ROMFS/px4fmu_common/init.d/rc.mc_apps` (satır) | `AF_ENABLE` = 1 ise açılışta `auto_follow start` | Kilitli, onay gerekli (7. yol) · ✔ Grup 1'de yazıldı |
| `tez/sitl/af_los_gonder.py` | Geçici test göndericisi: Pi gibi `AF_LOS` gönderir (açık / kapalı çevrim). Seçenekler (kullanıcının geçici kararı, 2026-11-10): `--cevrim acik\|kapali`, `--los X Y Z` (varsayılan 0.8 0 0.6), `--senaryo <kes\|hedef-yok\|yanlis-ad\|nan\|norm\|sira\|eski\|ufuk\|uzak>`, `--hiz` (20 Hz), `--yas` (50 ms), `--baglanti` (varsayılan `udpin:0.0.0.0:14540`: PX4 SITL onboard kanalı 14580'i dinler, 14540'a gönderir). **Grup 6 (karar 2026-11-11):** `--hedef-mesafe METRE` (varsayılan 20): kapalı çevrimde hedefin başlangıçtaki yatay uzaklığı · `--hedef-aci DERECE` (varsayılan 0, pozitif = burnun sağı): hedefin başlangıçta burna göre yönü; ikisi yalnızca `--cevrim kapali` ile kullanılır. **S7 L yolu:** 1,4 m/s, 20 s drone'dan uzaklaşma yönünde, 90° sağa dönüp 20 s (karar 2026-11-11); yürüme gönderici başladıktan 10 s sonra başlar, yol bitince hedef durur. Komut satırı seçeneği yok: dosyadaki `HEDEF_YOL` sabiti `L_YOLU` yapılarak açılır (seçenek adı kullanıcıya sorulacak). Senaryoların zaman çizelgesi, bozuk değerler ve hedef yolu dosyanın başındaki sabitlerde | İzinli · ✔ Grup 4'te yazıldı, SITL'de kullanıldı; Grup 6'da S6–S7 seçenekleri eklendi |
| `tez/analiz/af_log_analiz.py` | ULog'u pyulog 1.2.4 ile okuyup ölçüleri çıkaran script (karar 2026-11-11). Kullanım `af_log_analiz.py <ulog> [--aralik BAS BIT] [--grafik KLASÖR] [--csv DOSYA]`; senaryo seçeneği yok: logdaki her AUTO FOLLOW **bölümünü** (`mode_active` = 1 olan ardışık çevrimler) kendisi bulur, her bölüm için spec Bölüm 11'in ölçülerini Türkçe başlıklı Markdown tabloyla basar. Ölçü adları (ör. "Oturma süresi", "Aşma", "Kırpma süresi", "Burun oturma süresi", "Girdi–çıktı uzaklığı") ve hesap yöntemleri rehberde. `--aralik`: zaman PX4 açılışından beri saniye. `--grafik`: her bölüm için 6 PNG, ad `<log>_bolum<N>_<mesafe\|burun\|hiz\|filtre\|harita\|durum>.png` · `--csv`: sütunlar `bolum, grup, olcu, deger, birim, not`. Grafik ve CSV repoya girmez | İzinli · ✔ Grup 6'da yazıldı, Grup 4–6 loglarında denendi |
| `tez/analiz/BENIOKU.md` | Analiz script'inin rehberi: kurulum, örnek komutlar, her ölçünün anlamı ve hesabı, iyi/kötü örnekler, gerçek bir logdan örnek çıktı, grafiklerin ve filtre girdisi/çıktısının yorumu, sık hatalar | İzinli · ✔ Grup 6 |
| `~/Desktop/AUTO-FOLLOW LOG/` | Her SITL testinden sonra ULog'un kopyalandığı klasör (repo dışı) | — |

## Belge geçmişi

| Sürüm | Tarih | Ne |
|---|---|---|
| 1 | 2026-11-10 | İlk sürüm (write-spec turu): bütün adlar, spec'teki tanımlarla; kod henüz yok |
| 2 | 2026-11-10 | Görev grubu 1: mod adı, modül ve komutları, `CONFIG_MODULES_AUTO_FOLLOW`, `rc.mc_apps` satırı, 16 parametre ve modül dosyaları koddan doğrulandı; SITL'de alınan mod numarası (23) yazıldı; QGC parametre grubu adı onay bekliyor |
| 3 | 2026-11-10 | Görev grubu 2: girdi yerleşimi, log mesajının 39 alanı, `STATE_*` (0–3) ve `CHECK_*` (0–9) değerleri koddan doğrulandı; "hangi durumda ne değer" sütunu kodla dolduruldu (NaN anlamı, PASIF'teki değerler, hedefsiz girişte `lost_time`); `auto_follow status` çıktısı ve konsol uyarısı; yanlış adlı mesajın `los_*`'a yazılmaması ve `perf` sayaçları kullanıcıya soruldu |
| 4 | 2026-11-10 | Görev grubu 3: `AutoFollowGuidanceTest.cpp` yazıldı (dosya satırı işaretlendi); yeni ad yok |
| 5 | 2026-11-10 | Grup 2 düzeltme turu: "hangi durumda ne değer" güncellendi: `target_est_ned` / `target_vel_ned` uzun kesintide (`AF_DATA_TOUT`) NaN olur (Karar 3); `alt_hold_z` EKF dikey sıfırlamasında `delta_z` kadar kayar (Karar 4); sıra no hafızası `AF_DATA_TOUT` sonra unutulur (`data[4]`, `reject_seq_count`; Karar 5b-a); `perf` sayacı yok (Karar 2-a). Yeni ad yok |
| 6 | 2026-11-11 | Görev grubu 4: `tez/sitl/af_los_gonder.py` satırı (seçenekler, bağlantı varsayılanı `udpin:0.0.0.0:14540`); `AUTO FOLLOW` satırına SITL sonucu ve PX4 mesajlarındaki "External 1" adı; uyarıdaki RC anahtarı cümlesi düzeltildi (`COM_FLTMODEx` = 100, 23 değil). Yeni ad yok |
| 7 | 2026-11-11 | Görev grubu 5: `AF_YAWRATE_MAX` satırı (yeni parametre, 17 parametre); `STATE_HOLD_ISTENDI` ve `hold_request_count` gerçekleşen hâliyle (istek, tekrar, QGC uyarısı, dönem başında sıfırlama) ve SITL sonucuyla; sıra no kuralı karar 1a'ya göre (`data[4]`, `reject_seq_count`); `yaw_cmd` yaw sınırı ve yön sıfırlamasında kaydırma; `auto_follow` satırına geçici QGC uyarı metni; QGC parametre grubu "onay bekliyor" notu karara göre düzeltildi. Yeni log alanı yok |
| 8 | 2026-11-12 | Görev grubu 6: `tez/sitl/af_los_gonder.py` satırına `--hedef-mesafe`, `--hedef-aci` ve S7 L yolu (`HEDEF_YOL` sabiti); `tez/analiz/af_log_analiz.py` satırı (kullanım, bölüm, grafik ve CSV adları) ve yeni `tez/analiz/BENIOKU.md` satırı. Son kodla karşılaştırma: `msg/AutoFollowStatus.msg` 39 alan, 4 `STATE_*`, 10 `CHECK_*`, `module.yaml` 17 parametre sözlükle aynı. PX4 kodu değişmedi; yeni log alanı ve parametre yok |
| 9 | 2026-11-12 | `AF_BETA` varsayılanı 0.17 → **0.10** (kullanıcı kararı, Grup 6 soru 5-b; S7 taraması); `latency` satırına tablo başlığı eklendi (tablodan kopmuştu); son doğrulamanın bulduğu metin düzeltmeleri |
| 10 | 2026-11-12 | `STATE_KAYIP_BEKLE`: disarm iken HOLD_ISTENDI'ye geçilmez (kullanıcı kararı; masa testi); `auto_follow status` çıktısına `armed` eklendi |
| 11 | 2026-11-23 | Görev grubu 7: `AF_LOW_BAT`, `AF_GPS_LOSS` (19 parametre); yeni alanlar `mode_request` (+4 sabit), `battery_warning`, `battery_low_remaining_time`, `gps_lost`, `failsafe_defer`; `hold_request_count` artık istenen modun (Hold/RTL/Land) istek sayısı; `auto_follow status` iki satır; yeni QGC uyarıları |
