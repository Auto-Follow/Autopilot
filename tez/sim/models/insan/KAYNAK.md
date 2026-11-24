# İnsan modeli: kaynak ve lisans

Animasyonlu insan — Gazebo Fuel **"actor"**, yazar **Mingfei**, sürüm 1:
https://app.gazebosim.org/Mingfei/fuel/models/actor

Lisans: **Creative Commons Attribution 4.0 International (CC BY 4.0)** —
http://creativecommons.org/licenses/by/4.0/ . Kullanırken kaynak gösterilmelidir (tezde de). Değiştirilmiş
kopyaların paylaşılmasına izin verir; yapılan değişiklikler aşağıda yazılıdır.

## Dosyalar (`meshes/`)

| Dosya | Ne | Kaynağa göre |
|---|---|---|
| `walk.dae` | İnsanın görünüşü (gövde, iskelet; yeşil üst, kot pantolon) | Değiştirilmedi |
| `stand_tez.dae` | Durma hareketi | `stand.dae`'den üretildi: değişiklik 3 |
| `walk_tez.dae` | Yürüme hareketi | `walk.dae`'den üretildi: değişiklik 1, 2, 3 |
| `run_tez.dae` | Koşma hareketi | `run.dae`'den üretildi: değişiklik 1, 2, 3 |

## Yapılan değişiklikler

Hareketin kendisi (yürüme / koşma döngüsü) aynıdır; yalnız Gazebo'da doğru görünmesi için şunlar yapıldı:

1. **Döngünün başlangıç anı.** Kaynak dosyada döngü adımın ortasında başlar; duruştan yürümeye geçen insan "donmuş
   hamle" pozunda kayıyor gibi görünüyordu. Kopyada döngü, ayakların yan yana geldiği andan başlar
   (kalça ilerlemesi: yürüme 0.37 m, koşu 0.24 m).
2. **Ayak kayması.** Kaynak dosyada kalça, bacakların attığı adımdan yaklaşık %9 fazla ilerler; Gazebo insanı kalça
   ilerlemesine göre taşıdığı için basan ayak yerde kayıyordu. Kopyada kalça ilerlemesi 0.91 ile çarpıldı.
3. **Ayakların zemine gömülmesi ve yana salınım.** Gazebo (gz-sim 8.15) kalça kemiğinin dosyada yazan yukarı-aşağı ve
   yana hareketini uygulamaz; dururken tabanlar 4–5 cm zemine giriyordu. Kopyalarda bu hareket kalçanın alt
   kemiklerine taşındı; insan 1.0 m kalça yüksekliğine konduğunda tabanlar zemindedir.

Kopyalar 15.11.2026'da üretildi. Üreten araç bu dalda değildir; `arsiv/m06-hedef-hareketleri-yarim` dalındaki
`tez/sim/araclar/animasyon.py`'dir (kaynak arşiv `actor.zip`, sha256
`edd48c4e609c32e88ab63dc770c1fd0a6c7847d28340a3ce88b65f01ae04e5b4`).

## Boy

Dosyalardaki insan **1,716 m**'dir (tabandan başın tepesine; yandan bakan kamerayla ölçüldü). Sim açılırken
`INSAN_BOYU` ile başka bir boy seçilirse (1,50–2,00 m; yazılmazsa 1,72 m) `InsanHareket` eklentisi bu dört dosyanın
`<unit meter>` satırı ölçekle çarpılmış kopyalarını `~/.cache/auto_follow/insan_boyu/` altına yazar ve insanı onlardan
kurar; depodaki dosyalar değişmez, kopyalar depoya girmez. Kemikler ve hareketler aynı ölçekle büyüdüğü için
hareketin kendisi aynı kalır; eklenti kalça hızlarını ve kalça yüksekliğini de aynı ölçekle çarpar (ayak kaymaz).

## Bilinen sınırlar

- 16.11.2026'da gözle kontrol edildi: duran insanda tabanlar zeminde; yürüyen ve koşan insanda basan ayak kaymıyor.
