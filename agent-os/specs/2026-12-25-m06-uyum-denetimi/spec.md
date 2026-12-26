# Kod incelemesi ve uyum denetimi

Yol haritası m06; arayüz tarafı m20, zincir tarafı m12. 25.12.2026.

## Soru

1. Sim, arayüz ve zincir kodunda kalan hata, güvenlik ya da bakım sorunu var mı?
2. Gazebo, PX4, QGroundControl, arayüz, zincir ve kayıt birlikte çalışırken çöken, kendiliğinden kapanan, açılmayan, takılan ya da kasan bir şey var mı; bir parça başkasını bozuyor mu?

## 1. Kod incelemesi

Bütün kod 15.12'de iki parçada incelendi ve bulgular düzeltildi (sim `87b25fcd27`, arayüz ve zincir `1c1e75e`). Bu inceleme o günden sonrasını ve o gün okunmayanları kapsar:

| Kapsam | Nerede |
|---|---|
| 15.12'den sonra değişen sim kodu | `tez/sim` (`git diff 87b25fcd27`), özellikle `takip_olcumu.py`, `mod_acma.py`, `yeniden_bulma.py`, `ozet.py`, `rota.py`, `px4_kopru.py` |
| 15.12'den sonra değişen arayüz ve zincir kodu | Vision `arayuz/`, `src/vision/zincir/` (`git diff 1c1e75e`) |
| O gün okunmayanlar | `zemin_uret.py`'nin kalanı, `araclar/animasyon.py`, `models/insan/rotalar`, Vision `ultralytics_pt.py`, `kamera_modeli.py` |

Bakılan açılar: yanlış sonuç, çökme, takılma, sessizce yanlış ölçme; ağ kapıları, dosya yolları, süreç durdurma; tekrar eden kod, ölü kod, belge ile kodun ayrılması.

Kapsam dışı: m15'in PX4 modülü ve araçları (`src/modules/auto_follow`, `tez/analiz`, `tez/sitl`), uçuştaki Pi programı (`insan_tespiti.py`, `pi/`), PX4'ün kendi kodu. Bunlara yalnız sim ile konuştukları yerde bakılır; hata görülürse düzeltilmez, not edilir.

## 2. Uyum denetimi

Gerçek Gazebo, PX4, QGroundControl, arayüz ve zincirle, hepsi aynı anda ve ekransız.

| No | Durum | Beklenen |
|---|---|---|
| U1 | Açılış sırası: önce QGC, önce arayüz, önce sim (terminalden) | Her sırada kamera, MAVLink, kartlar gelir; kimse kapanmaz |
| U2 | Bütün akış: kalkış, Follow Target, zincir active, AUTO FOLLOW, kayıt, özet, karşılaştırma, oynatma, iniş | Hepsi biter, hata satırı yok |
| U3 | Tek parçanın ani ölümü (`kill -9`): QGC, arayüz, zincir, köprü, konum, kutu, kayıt, Gazebo, PX4 | Öbürleri sürer; arayüz ne olduğunu söyler; ölen yeniden açılınca bağlanır |
| U4 | Her şey açıkken simin üç kez kapanıp açılması | Artan süreç, kapı ya da dosya kalmaz; hepsi yeniden bağlanır |
| U5 | Aynı programın ikincisi: arayüz, zincir, köprü, kayıt, sim | İkincisi nedenini söyleyip kapanır ya da birinciyi bozmaz |
| U6 | Kullanılan kapının başka programda olması | Anlaşılır mesaj, sessiz bozulma yok |
| U7 | Uzun çalışma: hepsi açık, kayıt sürerken en az 30 dk | Bellek büyümesi durur, sim hızı en az 0,99, çökme yok |
| U8 | Bilgisayar yük altındayken | Yavaşlar ama kopmaz; arayüz yavaşlığı söyler |

Ölçü: süreçlerin çıkış kodu, günlüklerdeki hata satırları, sim hızı, süreç başına bellek ve işlemci, kapanıştan sonra kalan süreç, arayüzün Olaylar ve Durum yazıları.

## Bulgularla ne yapılır

- Kesin hata: önce düşen testle gösterilir, düzeltilir, ayrı commit.
- Görünüşü ya da davranışı değiştiren düzeltme yapılmaz; öneri olarak yazılır.
- Daha önce bulunup ertelenmiş maddeler yinelenmez.

Önem: **ENGEL** (kullanan iş yapamaz ya da yanlış sonuç alır ve bunu göremez), **ORTA** (sık ya da sessiz), **KÜÇÜK**.

## Bilinen sınırlar

- Tek bilgisayar (AMD ekran kartı, 16 çekirdek, 15 GB bellek); NVIDIA'da ve zayıf bilgisayarda denenmez.
- Pencereler ekranda açılmaz: ekrandaki takılma ve Gazebo penceresi ölçülmez (sıra 12'nin işi).
