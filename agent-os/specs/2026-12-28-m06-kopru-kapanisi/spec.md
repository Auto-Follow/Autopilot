# Kapanan simin köprüsü başka PX4'e dokunmaz

## Amaç
Arayüzün başlattığı köprü (`sim_px4_kopru`), PX4'ü kapandıktan sonra ~12 sn daha açık kalıyor. Köprünün portu yalnız PX4'ün
numarasına bağlı. Bu sürede aynı numaralı başka bir sim (başka `GZ_PARTITION`) açılırsa köprü:
- onun değerlerini kapanan simin değeri gibi gösterebiliyor,
- kapanırken ona "ULog akışını durdur" (`LOGGING_STOP`) yolluyor (08.12 denemesinde gerçekten ulaştı).

## Kapsam
- `px4_kopru.py`: köprü, kendi PX4'ünün kapandığını gördüğü sürece (`--px4-yoksa-dur`) o porttan gelen veriyi okumaz ve kapanırken
  `LOGGING_STOP` yollamaz; yanıt da beklemez.
- Kapsam dışı: seçeneksiz köprü (terminalden açılan) eskisi gibi yeni PX4'ü bekler. Portun paylaşılması da değişmez: eski köprü
  kapanana kadar aynı numaralı ikinci köprü açılamaz ve bunu kendi söyler.

## Kararlar
- Ölçüt, köprünün zaten saniyede bir yaptığı arama (`Px4Gone`): PX4'ün aynı numara ve aynı `GZ_PARTITION` ile çalışıp çalışmadığı.
  Kendi PX4'ü yeniden açılırsa en geç 1 sn sonra yeniden okunur.
- PX4 kapalıyken "akış durduruldu, ULog'da ~0,2 sn delik" olayı yazılmaz: delik, çalışan kaydedicide olur.

## Test
Önce düşen testler: kapanışta komut gitmemesi, başka PX4'ün verisinin okunmaması, kendi PX4'ü dönünce sürmesi. Sonra gerçek iki sim
(41 numara, iki ayrı `GZ_PARTITION`), başsız.
