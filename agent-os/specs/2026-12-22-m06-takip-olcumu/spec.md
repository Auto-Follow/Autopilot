# Takip ölçümü: AUTO FOLLOW insanı hangi hızda ve gecikmede izliyor

Yol haritası maddesi 06. Sonuçları 17 (test ve ölçüm altyapısı), 18 (uçtan uca SITL takibi) ve 19'u (hata senaryoları) besler; o maddelerin çatı spec'leri yazılınca ölçütler oradan alınır.

## Amaç

İki soruya sayıyla cevap verir:

1. AUTO FOLLOW, yürüyen ve koşan insanı hangi hızda ve hangi gecikmede izliyor, rotanın neresinde kaybediyor?
2. İlk uçuşta insanın hızı ve modun ayarları hangi sınırlar içinde kalmalı?

Bugün bilinmeyen: yürüyüş hızında ve Raspberry Pi 5'in zamanlamasıyla takip sonucu simde ölçülmedi. 28 Kasım'daki 39 koşuda insan rotanın kendi hızlarıyla (6 m/s'ye kadar) hareket ediyordu ve yönü `sim_yon_paylas` veriyordu.

## Kapsam

- AUTO FOLLOW modunun (m15) kodu değişmez; yalnız çalıştırılır ve ölçülür. Vision reposu ve arayüz de değişmez.
- Yeni kod yalnız `tez/sim/` altındadır: koşuları penceresiz yürüten ve sonuç tablosunu çıkaran betik, testiyle.
- Kayıtlar repoya girmez (`.ulg`, kural 9); repoya sonuç tablosu ve rapor metni girer.

## Koşular

### A. Hız ve gecikme (48 koşu)

| Değişken | Değerler |
|---|---|
| İnsanın hızı | 0,8 · 1,4 (yürüyüş) · 2,5 · 3,5 m/s (koşu); `sim_rota takip_testi --hiz <m/s>` |
| Zamanlama | Pi: 45 ms, her kare (`kusursuz_pi_zamanlamasi`) · dizüstü: 130 ms, her 3 karede bir (`kusursuz_gecikmeli`) |
| Modun ayarı | varsayılan (`AF_VEL_MAX` 2, `AF_K_FF` 0) · hızlı (`AF_VEL_MAX` 5, `AF_K_FF` 1) |
| Tekrar | 3 |

Sabit olanlar: `duz_alan`, `gz_x500_kamera_35`, 9 m yükseklik, rüzgâr yok, rota `takip_testi`. Yön simin gerçek değerinden hesaplanır (algılama hatası yok); böylece ölçülen yalnız gecikme, hız ve moddur. Bütün koşular Vision zinciriyle yapılır. Koşu sırası tekrar tekrar döner (önce 16 ayarın birinci tekrarı, sonra ikincisi): yarıda kesilse de harita bütün ayarları kapsar.

`AF_VEL_MAX` 2 m/s iken 2,5 ve 3,5 m/s'lik insanın gerisinde kalmak beklenen sonuçtur; bulgu diye yazılmaz, sınır diye yazılır.

### A2. Hangi parametre bozuyor (24 koşu, 22.12'de A'nın sonucundan sonra eklendi)

A'da "hızlı" ayar varsayılandan kötü çıktı: 2,5 m/s'de insanı düz koşuda, 1,4 m/s'de dönüş ve slalomda bırakıyor. Kayıtlarda `AF_K_FF` 1 iken modun insan hızı kestirimi (gerçekte 2,5 m/s) 0,2–18 m/s arasında savruluyor, hız isteği de onunla; dron yavaşlayıp geride kalıyor. Bu ayar iki parametreyi birlikte değiştirdiği için etkileri ayrılmıyordu. A2 yalnız `AF_VEL_MAX` 5'i (`AF_K_FF` 0) aynı 4 hız × 2 zamanlama × 3 tekrarla ölçer.

### B. Kaybın ardındaki bölümler (yapılmadı)

Mod Hold'a geçince rotanın kalanı ölçülemez. Bu bölümleri ayrı ayrı koşmak ancak bir hızın sınırı onlara bağlıysa gerekir. A ve A2'de gerekmedi: önerilen iki ayarın sınırı (1,4 ve 2,5 m/s) bütün bölümleri ölçülmüş koşulardan geliyor, daha hızlı koşularda da ilk kayıp yeri sınırı belirliyor.

### C. Gerçeğe yaklaştırma

Yalnız izlenen hızlarda (1,4 m/s varsayılan ayarla, 2,5 m/s `AF_VEL_MAX` 5 ile), her biri 3 tekrar:

1. Gerçek algılama (`coco_onnx_pi_esigi`): model insanı kaçırınca mod ne yapıyor.
2. Yükseklik: 9 m'den alçak ve yüksek birer değer.
3. Rüzgâr: simin rüzgârı destekleyip desteklemediğine tek koşuda bakılır.

Model dizüstünde kare başına ~70 ms sürer; zamanlaması Pi'nin değil dizüstünündür ve yan yana koşu sayısı yeniden sınanır. Kesin değerler ilk denemeden sonra buraya yazılır.

## Başarı ölçütü (koşulardan önce yazıldı, 22.12.2026)

Her rota bölümü (yerinde, duz, dur_kalk, donus, slalom, daire, geri) ayrı değerlendirilir:

| Sonuç | Tanım |
|---|---|
| İzliyor | Mod Hold'a geçmedi; insanın en az yarısı bölüm süresinin en az %95'inde görüntüde |
| Zorlanıyor | Mod Hold'a geçmedi ama %95 sağlanmadı |
| Kaybetti | Mod bu bölümde insanı kendisi bıraktı (Hold) |
| Ölçülemedi | Mod daha önceki bir bölümde bıraktı |

- Bir ayar bir hızda "izliyor" sayılır: üç tekrarın üçünde, bütün bölümlerde "İzliyor".
- İlk uçuş için önerilen insan hızı: Pi zamanlamasında "izliyor" sayılan en yüksek **ölçülmüş** hız. Arası ve ötesi tahmin edilmez.
- %95 bizim seçimimizdir; ekibin başarı ölçütü "karar bekliyor" listesindedir. Eşik değişirse tablo kayıtlardan yeniden çıkar.
- Eşiksiz, bilgi olarak verilenler: uzaklık ve yön hatası (medyan, %95 sınırı), en büyük eğim ve dönüş hızı, kısa kayıpların sayısı, gerçekleşen gecikme.

## Geçerli koşu

Bir koşu ancak şunların hepsi sağlanırsa sayılır; sağlanmazsa nedeniyle birlikte yazılır ve yinelenir:

1. Simin hızı (sim süresi / gerçek süre) koşu boyunca en az 0,95.
2. PX4'e saniyede gelen yön sayısı beklenenin %90'ından az değil (Pi 30, dizüstü 10).
3. Rota başlamadan AUTO FOLLOW açık ve insan görüntüde.
4. ULog'da delik yok ya da toplamı 0,5 sn'nin altında.
5. İnsan rotayı istenen hızda yürümüş (kaydın kartındaki hız). 22.12'de eklendi: A'nın 3 koşusunda `sim_rota --hiz` mesajı kaybolmuş, insan rotanın kendi hızlarıyla (6 m/s'ye kadar) yürümüştü. `sim_rota` artık hızın yürürlüğe girdiğini eklentiden doğruluyor, kaybolursa yeniden gönderiyor.
6. Mod insanı bırakmadıysa rota sonuna kadar yürünmüş; mod elle değiştirilmemiş.

## Birden fazla sim yan yana

A'nın rota süresi toplam ~3,7 saat, açılış ve kapanışla ~4,7 saat. Süreyi kısaltmak için 2–3 sim yan yana koşar: her biri kendi `GZ_PARTITION`'ı ve PX4 örnek numarasıyla (1, 2, 3; 0 ekibin elle açtığı simindir). PX4'ün portları örnek numarasıyla kayar; Vision zincirininkiler koşunun kendi klasörüne yazılan preset'te verilir. Görüntü yayını (QGroundControl'ün videosu, UDP 5600) koşularda kapalıdır: kimse izlemez, sim başına ~2 çekirdek harcar ve ekibin açık QGroundControl'üne karışırdı. Yan yana koşu ancak şu gösterilince kullanılır: aynı ayar tek başına ve yan yana koşunca geçerlilik koşullarının hepsi sağlanıyor ve bölüm sonuçları aynı.

Başka bir sim ya da QGroundControl açılırsa koşular durur, yarım kalan koşu silinmez ama sayılmaz; betik kaldığı yerden sürer.

## Kabul ölçütleri

1. Tek komut bir koşuyu penceresiz yürütür, kaydeder, özetler ve açtığı her süreci kapatır.
2. Tek komut kalan bütün koşuları yürütür; yeniden başlatılınca bitmiş koşuları atlar.
3. Tek komut kayıtlardan hız × zamanlama × ayar × bölüm tablosunu çıkarır; ölçüt ve geçerlilik kuralları testlidir.
4. A ve A2'nin 72 geçerli koşusu ve tablosu; ilk uçuş için önerilen sınırlar gerekçesiyle.
5. Autopilot testleri yeşil; `verify_pin.sh --worktree` ortak sim dalında zaten verdiği uyarılara (m15'in 15 dosyası) yenisini eklemez.

## Varsayımlar

- Pi zamanlaması (45 ms, 30 yön/sn) Pi'deki tespit programının ölçümünden gelir; Pixhawk'a gerçek seri hatla gönderim henüz yok, 2 ms pay varsayımdır.
- AF_LOS'un taşınması (MAVLink `DEBUG_FLOAT_ARRAY`) ve gövde ekseni ortak spec'ler (m03, m05) yazılınca kesinleşir.
- 28 Kasım ölçümünde yön aralığı 20/40 ms idi (`sim_yon_paylas`), burada 32/36 ms (Vision zinciri); iki ölçüm karşılaştırılırken bu fark yazılır.
