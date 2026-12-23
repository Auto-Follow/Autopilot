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
| `stand_adjusted.dae` | Durma hareketi | `stand.dae`'den üretildi: değişiklik 3 |
| `walk_adjusted.dae` | Yürüme hareketi | `walk.dae`'den üretildi: değişiklik 1, 2, 3 |
| `run_adjusted.dae` | Koşma hareketi | `run.dae`'den üretildi: değişiklik 1, 2, 3 |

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

Kopyaları `tez/sim/araclar/animasyon.py` üretir; dosyalar depoda olduğu için sim'i kurarken çalıştırmak gerekmez.
Yeniden üretmek için kaynak arşiv: https://fuel.gazebosim.org/1.0/Mingfei/models/actor/1/actor.zip (sha256
`edd48c4e609c32e88ab63dc770c1fd0a6c7847d28340a3ce88b65f01ae04e5b4`). Arşivin `meshes/` klasöründe, çıkan dosya bu
klasördekiyle birebir aynıdır (23.12.2026'da denendi):

```bash
ARAC=~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/araclar/animasyon.py
python3 $ARAC stand.dae stand_adjusted.dae walk.dae 0 1 her_kare
python3 $ARAC walk.dae walk_adjusted.dae walk.dae 0.37 0.91 her_kare
python3 $ARAC run.dae run_adjusted.dae walk.dae 0.24 0.91 temas
```

## Boy

Dosyalardaki insan **1,716 m**'dir (tabandan başın tepesine; yandan bakan kamerayla ölçüldü). Sim açılırken
`INSAN_BOYU` ile başka bir boy seçilirse (1,50–2,00 m; yazılmazsa 1,72 m) `InsanHareket` eklentisi bu dört dosyanın
`<unit meter>` satırı ölçekle çarpılmış kopyalarını `~/.cache/auto_follow/insan_boyu/` altına yazar ve insanı onlardan
kurar; depodaki dosyalar değişmez, kopyalar depoya girmez. Kemikler ve hareketler aynı ölçekle büyüdüğü için
hareketin kendisi aynı kalır; eklenti kalça hızlarını ve kalça yüksekliğini de aynı ölçekle çarpar (ayak kaymaz).

## Bilinen sınırlar

- 16.11.2026'da gözle kontrol edildi: duran insanda tabanlar zeminde; yürüyen ve koşan insanda basan ayak kaymıyor.
- Yavaş yürüyüşte ayak kayması (07.12.2026'da giderildi): eklenti bacakları en az 0,6 m/s'lik yürüyüş temposunda
  oynatıyordu; 0,3–0,6 m/s'de basan ayak yerde geriye kayıyordu (sabit yan kamerayla ölçüldü: 0,3 m/s'de 0,29 m/s,
  0,1 saniyede 8 piksel ≈ 2,7 cm; 0,45 m/s'de 0,14 m/s). Artık yürüyen insanın bacakları katedilen yol kadar
  oynar (`plugins/insan_hareket/InsanAdim.hpp`, testi `testler/test_insan_adimi.py`); alt tempo yalnız yerinde
  dönüşte, duruşun son adımında ve yavaşken keskin dönüşte kalır. Ölçüm, video ve betikler Follow'da:
  `3_m06_Simulasyon/Deneme/ayak_0712/`.
- Animasyonun adım boyu sabittir (yürüyüşte bir adım 0,64 m; Gazebo bir animasyonun genliğini değiştiremez). Bu
  yüzden çok yavaş yürüyüşte adım uzun ve tempo düşüktür: 0,3 m/s'de bir adım 2,1 sn sürer (dakikada ~28 adım;
  gerçek bir insan bu hızda daha kısa ve daha sık adım atar). Kayan ayaktan daha az göze batar, ama "ağır çekim"
  gibi görünür. Gerçekçi çok yavaş yürüyüş için kısa adımlı ayrı bir yürüyüş animasyonu gerekir.
