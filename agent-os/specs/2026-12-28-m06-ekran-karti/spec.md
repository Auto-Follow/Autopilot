# Sim hangi ekran kartıyla çiziliyor (m06; ekranı m20)

**Neden:** 27.12'de laptopun güçlü ekran kartı kayboldu, sim zayıf kartta 0,99 yerine 0,64–0,73 hızda koştu ve hiçbir program bunu söylemedi; ~80 dakika sonra fark edildi. Kayıtlar da hangi kartla çizildiklerini yazmıyor, bir ölçümün geçerli olup olmadığı sonradan anlaşılamıyor.

## Gereksinimler

1. Tek program söyler: `tez/sim/ekran_karti.py [--json]`. Çalışan Gazebo'nun kullandığı kartın adı, durumu, nedeni.
2. Ad, Gazebo sürecinin açık tuttuğu `ogre2.log`'daki `GL_RENDERER` satırından okunur: istenen değil, gerçekten kullanılan kart. Başka bir simin günlüğü karışmaz (`GZ_PARTITION`).
3. Durumlar:
   - `iyi`: ayrı ekran kartı ya da bilgisayarın tek kartı olan tümleşik kart
   - `zayif`: tümleşik kart çiziyor, ama güçlü kart istenmiş (`DRI_PRIME`, `__NV_PRIME_RENDER_OFFLOAD`) ya da bilgisayarda bir kart daha var
   - `yazilim`: ekran kartı hiç kullanılmıyor (llvmpipe)
   - `bilinmiyor`: sim kapalı ya da günlükte henüz yok
4. `sim_kayit` kartı `deneme.yaml`'a yazar (`sim.ekran_karti`) ve `zayif` / `yazilim` ise başta uyarır.
5. Arayüz: sim açılınca bir kez sorulur, Durum'da "Ekran kartı" satırı çıkar; `zayif` / `yazilim` turuncu. Yalnız tümleşik kartı olan ekip arkadaşına sürekli uyarı çıkmaz.

## Varsayımlar

Ekipteki kartların adları (NVIDIA, Intel) örnek satırlarla denendi, o bilgisayarlarda denenmedi.

## Kapsam dışı

Kartı seçmek ya da değiştirmek; simi durdurmak.
