# Yeniden bulma: görüntüye dönen insan kaç saniyede bulunuyor

Yol haritası maddesi 06. `2026-12-22-m06-takip-olcumu`'nun ölçmediği bir soruyu kapatır; sonucu 17–19. maddeleri besler.

## Amaç

İnsan kameranın görüntüsünden çıkıp dört kenardan geri girdiğinde:

1. Gerçek model onu kaç saniyede yeniden buluyor?
2. Bulduktan sonra kesintisiz görüyor mu?

Neden önemli: AUTO FOLLOW (m15) insanı 1 sn bulamazsa Hold'a geçer ve kendiliğinden dönmez. Pilot modu yeniden açtığında yönün gelmiş olması gerekir. İkinci soru, tek bir "hedef yok" mesajı dronu hemen durdurduğu için sorulur (takip ölçümü, C).

## Kapsam

- AUTO FOLLOW, model ve Vision zinciri değişmez; yalnız çalıştırılır ve ölçülür.
- Yeni kod: `tez/sim/yeniden_bulma.py` ve testi. `takip_olcumu.py`'de simi açıp kaydı başlatan kısım ortak bir fonksiyona ayrılır; davranışı değişmez.
- Kayıtlar repoya girmez; repoya sonuç tablosu ve rapor metni girer.

## Koşular (6)

| Ne | Değer |
|---|---|
| Rota | `model_testi`, bölüm `sinirlar`: insan her kenardan bir kez çıkar ve girer (sağ, sol, yakın, uzak) |
| İnsanın hızı | 1,4 m/s (yürüyüş) · 3,5 m/s (koşu); `sim_rota --hiz` |
| Tekrar | 3 (hız başına kenar başına 3 dönüş, toplam 24) |
| Dron | 9 m'de Hold'da asılı; AUTO FOLLOW hiç açılmaz |
| Algılama | `coco_onnx_pi_esigi` (Pi'deki programın modeli ve 0,4 eşiği), yön 45 ms yaşında |
| Sim hızı | 0,3 (her kare işlensin diye; gerekçe takip ölçümünün C bölümünde) |
| Dünya | `duz_alan`, rüzgâr yok |

Dronun asılı durması bilinçlidir: hareket eden dronda insanın görüntüye dönüşü dronun hareketine de bağlı olurdu.

## Ölçü (koşulardan önce yazıldı, 24.12.2026)

Bütün süreler sim saniyesidir ve kameranın kare saatinden hesaplanır (kare 33 ms'de bir).

| Terim | Tanım |
|---|---|
| Dönüş | İnsan en az 0,3 sn tamamen görüntü dışında kaldıktan sonra bir parçasının göründüğü ilk kare |
| Bulundu | Modelin seçtiği kutu ile gerçek kutunun (görüntünün içindeki kısmının) örtüşmesi (IoU) en az 0,3 (`ozet.py`'nin kuralı) |
| İlk bulma süresi | Dönüşten, insanın bulunduğu ilk kareye |
| Yarısı görününce | İnsanın en az yarısının göründüğü ilk kareden, bulunduğu ilk kareye; eksi değer, yarısı görünmeden bulundu demektir |
| Kesintisiz bulma süresi | Dönüşten, sonrasındaki 1 sn boyunca her karede bulunduğu ilk kareye |
| Bulunduğu anda görünen pay | İlk bulma karesinde insanın görüntüdeki yüzdesi |
| Kesintisiz bulunduğu anda görünen pay | Kesintisiz bulmanın başladığı karede aynı yüzde (ilk koşudan sonra eklendi: ilk bulma tek karelik bir yakalama olabiliyor) |

- Dönüş, insan yeniden tamamen çıkana kadar sürer; o ana kadar bulunmazsa "bulunamadı" yazılır.
- Kenar, dönüş karesinde gerçek kutunun görüntüden en çok taştığı taraftır.
- Kadraj boşken modelin kutu vermesi (yanlış alarm) ayrıca yazılır: pilot modu o sırada açarsa dron yanlış hedefe döner.
- Geçti/kaldı eşiği yoktur: ekibin başarı ölçütü "karar bekliyor" listesindedir.

## Geçerli koşu

1. Sim hızı istenenin en az 0,95'i (0,285).
2. Zincirin karar verdiği kare sayısı, sim saniyesinde en az 27 (30'un %90'ı).
3. İnsan istenen hızda yürümüş, rota sonuna kadar gitmiş (en az %97).
4. Dört dönüş, rotanın sırasıyla: sağ, sol, yakın, uzak.

## Bilinen sınırlar

- Rota sağ ve uzak kenardan girerken insanı yarısı görünürken 1,5 sn bekletir; sol ve yakın kenardan durmadan girer. Kenarlar bu yüzden yalnız süreye bakılarak karşılaştırılmaz; "yarısı görününce" ve "görünen pay" bunun için vardır.
- Uzak kenar ~32–36 m'dedir, öbürleri 4–16 m'de: uzak kenarın süresi uzaklığın etkisini de taşır.
- Hailo'nun INT8 dönüşümü ve gerçek görüntü (ışık, bulanıklık, başka insanlar) yoktur.

## Kabul ölçütleri

1. Tek komut bir koşuyu penceresiz yürütür ve kapatır; tek komut tabloyu kayıtlardan çıkarır.
2. Ölçünün tanımları testlidir.
3. 6 geçerli koşu ve sonuç (`sonuc.md`).
4. Autopilot sim testleri yeşil.
