# m06 — Simülasyon ortamı (v2): gereksinimler

Yol haritası maddesi: **m06**. Dal: `ozellik/m06-sim-v2` (main'den boş başladı, 16.11.2026).

Bu dosya Ahmet'in sözleriyle yazılır. Yeni bir karar verdikçe buraya eklenir.

## Neden baştan kuruyorum

- Simi kendim, adım adım kuruyorum. Her adımı anlayıp istediğim gibi düzenliyorum; sonra bir sonraki adıma geçiyorum.
- İçini bilmediğim, anlatamadığım bir sistem benim değil. Sonunda proje tam istediğim gibi olsun ve ekip
  arkadaşlarım gibi tek tek deneme yapabileyim.

## Ne istiyorum

- Sahnede **tek bir insan** olacak. Kalabalık olmayacak.
- İnsan **kendi başına hareket etmeyecek**; yalnız benim verdiğim komutları uygulayacak.
- İnsan, eski simdeki insanımın aynısı olacak; hareketleri çok iyiydi.
- `takip_testi` rotasının geçtiği yerde toprak yol olacak; insanın nereye yürüyeceği görülsün.
- Simi tek pencereden izleyip yönetebileceğim, takibe özel bir panel olacak; tasarımı `panel.md`'de.
- Panel asla kasmayacak; hızı ölçülerek kanıtlanır. Tarayıcı sayfası değil, yerel pencere olacak.

## Nasıl çalışıyoruz

- Adımlar baştan topluca kararlaştırılmaz. Her adım sırası gelince konuşulur; bazı adımlar yapılmayabilir.
- Her işlemden önce Claude ne yapacağını söyler ve onayımı bekler.
- İşler olabilecek en saf, en alışılmış, en bilinen yöntemle yapılır (PX4 ve Gazebo belgelerindeki yol).
- Temel, PX4'ün hazır simülasyonudur. Üstüne ne eklenecekse ben söylerim; adım adım, düşünerek eklenir.
- Projede bilmediğim kod olmayacak. Kod yazmıyorum ama kodlara hâkim olacağım: her dosya eklenmeden önce bana anlatılır.
- İzin verilmeyen bir şey yapılmaz (kilit, izinli yollar).
- Eski dal (`ozellik/m06-sim-ortami`) yalnız başvuru kaynağıdır; oradan dosya getirilmez.
- Erken adımlarda gereken geçici kodlar dosyada `# GECICI: <ne zaman değişecek>` diye işaretlenir.

## Değişmeyen kararlar (istersem değiştiririm)

- Kamera 35° aşağı bakar.
- Uçuş yüksekliği 9 m.
- Dron insanın 12.9 m gerisinde durur.
  Not (23.11.2026): Takip uzaklığı Yusuf Kurt'un m15 tanımıyla ölçülür: hedefte izlenen nokta yerden 1,0 m
  (AF_TGT_HGT), açı 35° (AF_TRK_ANG = kamera açısı) → 9 m'de (9 − 1,0) / tan 35° = 11,4 m yatay. 12,9 m görüntünün
  ortasının yere değdiği yerdir (ayaklar). PX4'ün Follow Target'ı da 11,4 m'ye ayarlandı (FLW_TGT_DST).

## Varsayımlar

- Ortak spec'ler (m03, m04, m05) henüz yazılmadı. Eksen, birim ve mesaj tanımları ilgili adımda bu başlık
  altına varsayım olarak yazılır; ortak spec yazılınca ona göre güncellenir.
