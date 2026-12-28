# Kumanda stickleri: köprü tarafı (yalnız sim)

**İstek (Ahmet, 29.12):** QGC'deki sanal kumanda gibi stickler arayüze de eklensin; yalnız simülasyon için. Hold, Mission ve AUTO FOLLOW
sürerken stickle dokununca aracın tepkisi gözlensin.

Arayüz tarafı: Vision `agent-os/specs/2026-12-29-m20-kumanda-stickleri`.

## Ne yapılacak

1. `sim_px4_kopru` yeni bir istek alır (UDP 5612): `{"request": "sticks", "roll": r, "pitch": p, "yaw": y, "throttle": t}`. Dört değer de
   −1…1; 0 ortadır, throttle −1 en alt. Köprü bunu bekletmeden kendi bağlantısından PX4'e `MANUAL_CONTROL` olarak yollar
   (x = pitch, y = roll, r = yaw: −1000…1000; z = throttle: 0…1000, orta 500; `mavlink_receiver.cpp:2091`).
2. Geçerli isteğe cevap verilmez (saniyede 20 tane gelir). Eksik, sayı olmayan ya da aralık dışı değer `unsupported` cevabı alır ve PX4'e
   hiçbir şey gitmez.
3. Köprü son değeri kendisi tekrarlamaz: arayüz susarsa PX4 bunu gerçek kumandadaki gibi "kumanda koptu" görür.
4. Dron mesajına `output.manual_control` eklenir: PX4'ün **kabul ettiği** kumanda (`manual_control_setpoint`: valid, roll, pitch, yaw,
   throttle). 1 sn'den eskiyse null. Arayüz stickin PX4'e ulaştığını ve başka bir kumandanın (QGC'ninki) açık olduğunu buradan anlar.

## PX4'ün davranışı (koddan, v1.17.0)

- Simde `COM_RC_IN_MODE` 1: yalnız MAVLink kumandası; ilk gelen kaynak geçerli kaldıkça öbürü yok sayılır.
- `COM_RC_OVERRIDE` 1 (varsayılan): havadayken otomatik bir modda (AUTO FOLLOW da öyle kayıtlı) stick `COM_RC_STICK_OV` (%30/sn) hızından
  çabuk oynarsa Position'a geçilir.
- Kumanda bir kez geldikten sonra kesilirse kumanda kaybı failsafe'i başlar (`NAV_RCL_ACT` 2: Return).

## Kapsam dışı

PX4'ün kodu, parametreleri ve takip modu değişmez. Kumandanın düğmeleri ve aux kanalları yok. Gerçek uçuş yok: köprü yalnız simde çalışır ve
yalnız 127.0.0.1'deki PX4'e bağlıdır.
