# Modu açma ve mesaj kesintisi: ekibin kodu, kolaydan zora

Yol haritası maddesi 06. AUTO FOLLOW (m15) ile pikselden yönün (m10) uçuştan önce simde kolaydan zora denenmesinin kalan parçaları. Sonucu 17–19. maddeleri ve ilk uçuşun adımlarını besler.

## Amaç

1. **Modu açma:** pilot AUTO FOLLOW'u insan yakındayken, uzaktayken, kenardayken ya da yürürken açarsa mod insanı tutuyor mu? Hangi uzaklıklar arasında açılmalı?
2. **Mesaj kesintisi:** yön mesajı kısa süre hiç gelmezse (Pi'deki program takılır) takip sürüyor mu? "Hedef yok" mesajından farkı ne?
3. **Yönün doğruluğu:** insan uzaklaşınca ve dron yatınca pikselden bulunan yön ne kadar bozuluyor?

Neden: bugüne kadarki 162 takip koşusunun hepsinde mod, insan 13 m önde ve dururken açıldı. İlk uçuşta böyle olmayacak. Dron hızlanırken burnunu eğer, kamera da gövdeye sabit olduğu için onunla döner: uzaktaki insan üst kenardan, yakındaki alt kenardan çıkabilir.

## Kolaydan zora sırasının durumu

22.11'de yazılan iki deneme sırasının (kontrol K1–K8, görüntü O1–O8) bugünkü durumu:

| Basamak | Durum |
|---|---|
| K1 duran insan · K2 düz yürüyüş ve hız · K3 dur-kalk, dönüş, slalom, daire · K4 drona yaklaşan · K6 gecikme ve seyreklik | Ölçüldü: `2026-12-22-m06-takip-olcumu`, A ve D1 |
| K5 kısa kaybolma ("hedef yok") | Ölçüldü: aynı spec, D2 |
| K7 mesajın kesilmesi | **Bu spec, 2. bölüm.** Yapay göndericiyle ve rotasız denenmişti (m15 grup 5), yürüyen insanla hayır |
| K8 / O8 pikselden yönle kapalı döngü | Ölçüldü: aynı spec, C (gerçek model ve m10'un yön hesabı) |
| O1–O2 kamera değerleri, saf geometri | m10'un kendi testleri |
| O3–O5, O7 uzaklık, koşu, yatıklık | **Bu spec, 3. bölüm**, eldeki kayıtlardan |
| O6 kenar, boş kadraj, yeniden bulma | Ölçüldü: `2026-12-24-m06-yeniden-bulma` |
| Çubukla ve anahtarla devralma, batarya, GPS kaybı | m15'in kendi SITL testleri (grup 4, 5, 7) |
| **Modun başka konumlarda açılması** | Sırada hiç yoktu; **bu spec, 1. bölüm** |

Pi'deki uçuş programının dönüşümü ayrıca koşulmaz: 23.12'de aynı kutulardan aynı yönü verdiği gösterildi (fark 0,02°).

## Kapsam

- m15, m10, model ve Vision zinciri değişmez; yalnız çalıştırılır ve ölçülür. Arayüz değişmez.
- Yeni kod yalnız `tez/sim/`: `mod_acma.py` ve testi (1. bölüm); `takip_olcumu.py`'ye kesinti koşulu (2. bölüm).
- Kayıtlar repoya girmez; repoya sonuç tablosu ve metni girer.

## 1. Modu açma

Dron 9 m'de Hold'da asılı, burnu doğuda. İnsan yerine gider, mod açılır, 30 sn ölçülür. Varsayılan ayar (`AF_VEL_MAX` 2, `AF_K_FF` 0), Pi zamanlaması (45 ms, 30 yön/sn), rüzgâr yok, 3 tekrar.

| Grup | İnsan | Açılıştaki yatay uzaklık (m) |
|---|---|---|
| duran | dronun tam önünde duruyor | 7 · 9 · 12 · 16 · 20 · 25 |
| kenar | dronun 30° sağında duruyor | 9 · 12 · 20 |
| uzaklaşan | 1,4 m/s ile dronun önünde ileri yürüyor | 9 · 12 · 16 · 20 |
| yaklaşan | 1,4 m/s ile drona doğru yürüyor | 12 · 16 · 20 |
| yana | 1,4 m/s ile sağdan sola geçiyor, tam öndeyken açılıyor | 12 · 20 |

- Uzaklıklar kameradan gelir: dron düz dururken 9 m'den insanın tamamı ~6,3–27 m arasında görünür. Modun tutmak istediği uzaklık 11,6 m'dir.
- 18 hücre × 3 = 54 koşu, yön ground truth'tan: ölçülen modun kendisidir.
- **Gerçek modelle:** her grubun tutan en yakın ve en uzak hücresi, 3 tekrar (en çok 30 koşu; sim 0,3 hızda, gerekçe takip ölçümünün C bölümünde). Tutmayan hücre modelle koşulmaz: ground truth üst sınırdır.

### Ölçü (koşulardan önce yazıldı, 24.12.2026)

Pencere: modun AUTO FOLLOW olduğu andan 30 sim saniyesi.

| Terim | Tanım |
|---|---|
| Tuttu | Mod kendiliğinden bırakmadı ve insanın en az yarısı pencerenin en az %95'inde görüntüde |
| Zorlandı | Mod bırakmadı, ama insan %95'ten az görüntüde |
| Bıraktı | Mod kendiliğinden Hold'a geçti |
| Yerine oturma süresi | Uzaklığın, istenenden farkı pencere sonuna kadar sınırın içinde kaldığı ilk an. Sınır duran insanda 1 m, yürüyende 3,5 m (kalıcı fark 1,4 / `AF_K_DIST` = 2,8 m'dir) |
| Hedefsiz bekleyiş | Modun TAKIP'ten KAYIP_BEKLE'ye geçiş sayısı |

Ayrıca en büyük eğim, en yakın uzaklık ve açılıştaki gerçek konum yazılır; bunların eşiği yoktur.

"Tutar" denen aralık: kendisi ve 12 m'ye doğru bütün ölçülmüş komşuları 3/3 "tuttu" olan uzaklıklar. Arası tahmin edilmez.

### Geçerli koşu

1. Sim hızı istenenin en az 0,95'i.
2. Pencerede saniyede en az 27 yön (30'un %90'ı).
3. Açılışta uzaklık istenenden en çok 1 m, yön en çok 5° farklı; dron asılı (en çok 0,3 m/s).
4. İnsan pencerede istenen hızda (duran ≤ 0,1; yürüyen 1,4 ± 0,1 m/s, medyan).
5. Mod elle değiştirilmemiş; ULog'da toplam 0,5 sn'den az delik.

## 2. Mesaj kesintisi

`takip_olcumu.py`'nin D2 deneyi, "hedef yok" yerine sessizlikle: Vision zincirinin süreci istenen süre dondurulur (SIGSTOP), sonra sürdürülür (SIGCONT). Pi'deki programın takılmasıdır; dönüşte biriken eski kareler de gerçekteki gibi gelir.

| İnsan ve ayar | Sessizlik (15 sn'de bir) | D2'de aynı süreyle "hedef yok" |
|---|---|---|
| 1,4 m/s, varsayılan | 0,4 · 0,8 sn | izliyor (0,5 ve 0,8) |
| 2,5 m/s, `AF_VEL_MAX` 5 | 0,2 · 0,4 · 0,8 sn | kaybetti (0,2 · 0,5 · 0,8) |

- 3 tekrar, 15 koşu; sıklık, ilk kesintinin yeri, başarı ölçütü ve geçerlilik D2'deki gibidir.
- Ek geçerlilik: ULog'da, istenen sürenin en az 0,8'i kadar mesajsız geçen aralık sayısı gönderilen kesinti sayısından en çok 1 eksik.
- **Koddan beklenen, bulgu diye yazılmaz:** 0,5 sn'ye kadar (`AF_DATA_TOUT`) mod kendi kestirimiyle sürdürür; sonra yerinde bekler; toplam 1,5 sn'de Hold ister.
- Neden 2,5 m/s de var: gönderen tarafın "hedef yok"u 0,3 sn bekletmesi önerisi (takip ölçümü, sonuç) bu hızda hiç denenmedi. Kısa sessizlik takibi koparmıyorsa öneri güçlenir, koparıyorsa zayıflar.

## 3. Yönün doğruluğu

Yeni koşu yok. Gerçek modelli bütün geçerli kayıtlarda (takip ölçümü C, yeniden bulma, bu spec'in modelli koşuları), insanın tamamı görünürken, bulunan yönün gerçek yönden farkı: yatay uzaklığa, dronun yatıklığına ve insanın hızına göre medyan ve %95 sınırı. Eşik yoktur.

## Bilinen sınırlar

- Dron açılışta hep asılı; hareket ederken açma denenmez.
- 9 m dışında yükseklik denenmez. Görüntüdeki yer açıya bağlı olduğundan sonuç başka yüksekliğe uzaklık/yükseklik oranıyla ancak kabaca taşınır; hız ve ivme ölçeklenmez.
- Hailo'nun INT8 dönüşümü ve gerçek görüntü (ışık, bulanıklık, başka insanlar) yoktur.
- Kesinti yalnız dizüstünde süreç dondurarak denenir; kablo ya da telemetri kaybı (mesajların tek tek düşmesi) değildir.

## Kabul ölçütleri

1. Tek komut bir koşuyu penceresiz yürütür ve kapatır; tek komut tabloyu kayıtlardan çıkarır.
2. Ölçünün tanımları testlidir.
3. 1. ve 2. bölümün bütün hücrelerinde 3 geçerli tekrar, 3. bölümün tablosu ve sonuç (`sonuc.md`).
4. Autopilot sim testleri yeşil.
