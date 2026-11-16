# m06 — Simülasyon ortamı (v2): adımlar

Her adım, yapmaya karar verdiğimizde buraya eklenir. Bir adım bitince kısa notu yazılır:
ne geldi, ne değişti, ne çıkarıldı, ne gördüm.

## Adım 1 — Düz alan dünyası (16.11.2026)

**Ne yapıldı**
- PX4'ün hazır dünyası `Tools/simulation/gz/worlds/default.sdf`, `tez/sim/worlds/duz_alan.sdf` adıyla kopyalandı.
  İki fark var: dünyanın adı `duz_alan` oldu, en üste nereden geldiğini söyleyen bir yorum satırı eklendi.
  Şu an `make px4_sitl gz_x500` ile aynı şeyi açıyor; farklar ben ekledikçe oluşacak.
- `tez/sim/kur.sh` yazıldı: `tez/sim/worlds/` içindeki dünyaları PX4'ün klasörüne bağlar ve derleme ayarını yeniler.
  Depo indirildikten ve her `git pull`'dan sonra bir kez çalıştırılır.

**Kararlar**
- Simülasyon PX4'ün kendi komutuyla açılır: `make px4_sitl gz_x500_duz_alan`. Özel başlatıcı yok.
- Dünyanın adı `default` olmadı: PX4'ün kendi dosyasının yerine geçmek gerekirdi (kilitli klasör) ve hazır PX4 ile
  karşılaştırma kaybolurdu.
- Dosyalar `tez/sim/` altında: kısa, akılda kalır, simle ilgili her şey tek yerde. Alt klasör adları PX4'ünkiyle aynı
  (`worlds/`).
- Eski daldaki `duz_alan.sdf` getirilmedi: içinde bilmediğim değişiklikler vardı.
- PX4'ün model deposunu çatallamak (fork) en alışılmış yol olurdu; kilidi değiştirdiği için yapılmadı.

**Ne gördüm**
- Terminalde `Starting gazebo with world: .../worlds/duz_alan.sdf` ve `world: duz_alan, model: x500_0`.
- Gazebo'da gri düz zemin ve dron. QGroundControl açıkken `commander takeoff` ile dron kalktı.
- QGroundControl kapalıyken kalkış reddedildi (`Preflight Fail: No connection to the GCS`); PX4'ün x500 ayarı böyle.

**Komutlar**

    cd /home/ahmet/Desktop/Projects/Auto-Follow/Autopilot
    bash ./tez/sim/kur.sh
    make px4_sitl gz_x500_duz_alan

## Adım 2 — Zemin ve gökyüzü rengi (16.11.2026)

**Ne yapıldı**
- `tez/sim/worlds/duz_alan.sdf`'te dört satır değişti:
  - 16. satır, gökyüzü (arka plan): gri `0.7 0.7 0.7` → açık mavi `0.6 0.75 0.9`.
  - 45–47. satırlar, zemin: açık gri `0.8 0.8 0.8` → mat çim yeşili `0.30 0.45 0.20`; parlama `0.8` → `0.05`.

**Kararlar**
- Zemin şimdilik düz renk (PX4'ün `lawn` dünyasındaki yöntem). Dokulu çim (hazır çim modeli ya da kendi fotoğrafımız)
  kamera adımına bırakıldı: şu an kamera yok, doku hiçbir sonucu etkilemiyor.
- Renk, eski simin düz dünyasındaki renkle aynı ve kalabalık parkın koyu çimine (`0.30 0.40 0.18`) yakın.
- Gökyüzü düz renk; bulutlu gökyüzü eklenmedi.

**Ne gördüm**
- `make px4_sitl gz_x500_duz_alan` ile yeşil zemin ve mavi gökyüzü. Beğendim, kaldı.
