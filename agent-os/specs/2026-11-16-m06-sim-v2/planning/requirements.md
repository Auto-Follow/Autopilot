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

## Nasıl çalışıyoruz

- Adımlar baştan topluca kararlaştırılmaz. Her adım sırası gelince konuşulur; bazı adımlar yapılmayabilir.
- Her işlemden önce Claude ne yapacağını söyler ve onayımı bekler.
- Her parça sıfırdan yazılmaz: eski daldaki (`ozellik/m06-sim-ortami`) çalışan hâli temel alınır, birlikte okunur,
  neyin kalacağına / değişeceğine / çıkacağına ben karar veririm.
- Erken adımlarda gereken geçici kodlar dosyada `# GECICI: <ne zaman değişecek>` diye işaretlenir.

## Değişmeyen kararlar (istersem değiştiririm)

- Kamera 35° aşağı bakar.
- Uçuş yüksekliği 9 m.
- Dron kişinin 12.9 m gerisinde durur.

## Varsayımlar

- Ortak spec'ler (m03, m04, m05) henüz yazılmadı. Frame, eksen, birim ve mesaj tanımları ilgili adımda bu başlık
  altına varsayım olarak yazılır; ortak spec yazılınca ona göre güncellenir.
