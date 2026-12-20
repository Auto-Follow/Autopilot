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

## 23.11.2026 Hüseyin'le toplantıdan çıkanlar (24.11'de eklendi)

Aynen (benim yazdığım):
- Ulog, video kaydı vb. aklıma gelmeyen birçok kayıt dosyaları olmasını istiyorum. Tüm bu kayıtların kolay bir
  şekilde bir insan tarafından incelenebilir ve başka kayıtlarla karşılaştırılabilir olmasını istiyorum.
- Simülasyon arayüzündeki bazı panelleri istersem kapatıp açabiliyor olmak istiyorum.
- Boşta olan yani olmayan kısımları Claude kodlasın: Yusuf Ortatepe'nin yazması gereken kod kısımları (model, pikselden
  yön), Yusuf Kurt'un yazdığı kontrol kodunu da simde kullanabilecek hâle getirmek.
- Mimarideki, stackteki, diyagramdaki, döngüdeki her bir kısım bir blok; bu blokları istediğim zaman alternatifleriyle
  değiştirebilmeliyim: sim-yon'u akıştan çıkarıp yerine Ortatepe'nin kod dosyasını atmak; modeli çıkarıp başka bir
  model dosyasını takmak; Kurt'un takip kodunu yerleştirip QGC'den AUTO FOLLOW'a basıp takip yaptırmak.
- Arayüzde "Model yükle" ile istediğim modeli seçip kullanabilmeliyim; modelin confidence yüzdesini değiştirebilmeliyim.
  Hepsi kolay ve basit olmalı: arayüzden tıklayıp Ubuntu'nun dosya gezgininden bir dosya seçmek gibi.
- Arayüz genel olacak: istersem gerçek uçuşta, istersem simde kullanabilmeliyim. Gerekli olmayan paneller başta kapalı
  gelip istersem açılabilmeli; v4 gibi biraz daha basit görünmeli. Her şeyi arayüzden yapabilmeliyim; kullanımı çok
  basit ve herkese uygun olmalı.
- `commander takeoff`, `commander land` gibi kısa komutlar zaten var: ayrı `sim-in`, `sim-kalk` komutu gerekmez; `sim-ac`
  yerine de PX4'ün kendi `make` komutu (Adım 40'ta yapıldı).
- İstediğimde Gazebo'daki insanın boyunu değiştirebilmek; insanı değiştirmek.

Ayrıca (24.11): her işte Claude sözlerime bağlı kalmadan en iyi yöntemi kendisi seçsin, önceki simin yöntemlerini de
karşılaştırsın.

Araştırma, kararlar ve tasarım: `~/Desktop/Follow/3_m06_Simulasyon/Bloklar_Arastirmasi/` (a1–a4 raporları,
`kararlar.md`) ve `~/Desktop/Follow/m06_Bloklar_ve_Arayuz_Tasarimi.pdf`. Hangi kısmın hangi yol haritası maddesine ve
repoya gireceği Hüseyin'e soruluyor (kilitli PX4 dosyaları, Vision'a yazılacak kod, arayüzün yeri).
