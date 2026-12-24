# Görevler

Her grup ayrı commit. Ağır işler (koşular, derleme) başka sim açıkken yapılmaz.

- [x] 1 Tek deneme koşusu: taslak betikle 1,4 m/s, Pi zamanlaması, varsayılan ayar. Bakılacaklar: PX4 örnek numarası 1 ile portlar, sim hızı, işlemci, bölüm sonuçları, Hold'un yeri. Taslak repoya girmez; bulgular buraya yazılır.
  - 22.12, 1,4 m/s, Pi zamanlaması, varsayılan ayar: rotanın tamamı (293 sn) izlendi, insan %100 görüntüde, kayıp ve Hold yok; uzaklık hatası medyan 2,0 m. Sim hızı 1,00, ULog'da delik yok.
  - PX4 örnek numarası 1 ile bütün bağlantılar çalışıyor; yer istasyonu heartbeat'i PX4'ün kendi portuna (18570 + örnek) gidiyor, 14550 boş kalıyor.
  - Yük ~3,3 çekirdek (Gazebo 2,6), ~1,1 GB bellek; koşu başına ~45 sn açılış, ~10 sn kapanış. ULog 285 sn'de 83 MB: 48 koşu ~4 GB.
- [x] 2 Yan yana koşu: aynı ayar tek başına, 2'li ve 3'lü; geçerlilik koşulları ve bölüm sonuçları karşılaştırılır, sayı seçilir.
  - 22.12, ekibin simi olduğu gibi: 3 sim yan yana sim hızı 0,68 (işlemci %94), 2 sim 0,97 (%80). Yükün çoğu QGroundControl'e giden x264 görüntü yayını (sim başına ~2 çekirdek). Yayın ölçümde kapatıldı: dünya dosyasının koşu klasöründeki kopyasından yalnız o eklenti çıkarılır; Vision zinciri kareyi zaten Gazebo'dan alır.
  - Yayın kapalıyken 3 sim yan yana: sim hızı 0,99–1,00, işlemci %60. Seçilen sayı 3.
  - Aynı ayar (1,4 m/s, Pi, varsayılan) tek başına ve üçü yan yana: iki koşu da geçerli, yedi bölümün sonucu aynı; medyan uzaklık 13,98 / 13,88 m, yön hatasının %95 sınırı 2,48° / 2,48°, gecikme medyan 60 / 60 ms, en büyük eğim 5,5° / 5,4°. 2'li karşılaştırma gerekmedi.
- [x] 3 Koşu betiği: önce düşen testler (sıra, bitmiş koşuyu atlama, preset'in örnek numarasına göre yazılması, geçerlilik), sonra kod.
- [x] 4 Sonuç tablosu: önce düşen testler (dört sonuç, üç tekrarın birleşmesi), sonra kod.
- [x] 5 A koşuları (48) ve A2 koşuları (24).
  - 22.12: A'nın 48 koşusu bitti (17:57–19:11, 3 sim yan yana); 3'ü sayılmadı (0.8_pi_varsayilan_2, 3.5_pi_varsayilan_1 ve _2: insanın hızı sime ulaşmamış), yeniden koşulur.
  - 22.12 20:08: 72 geçerli koşu tamam (`sonuc.md`). Bir koşuda rota mesajı kaybolmuş, 900 sn'de bırakılıp yinelendi.
  - `sim_rota` düzeltmesi: hız ve rota eklentiden doğrulanır, en çok 4 kez gönderilir, ulaşmazsa hata verir.
  - Uzaklık hatası ve en uzun kayıp yalnız mod açıkken ölçülür; Hold'dan sonraki saniyeler katılmaz.
- [x] 6 B koşuları: gerekmedi (gerekçe spec'te).
- [x] 7 C koşuları: gerçek algılama, yükseklik, rüzgâr (kapsam ve değerler spec'te).
  - 22.12, taslak betikle ~60 sn'lik denemeler (rotanın ilk 20 sim sn'si), gerçek model, Pi zamanlaması: 0,4 hızda 2 sim → sim saniyesinde 26,6 yön (gereken 27), model medyan 88 ms; 0,25 hızda 3 sim → 29 yön ama model 126 ms, yönün yaşı 60 ms (Pi'de 48). Seçilen 0,3 hız, 2 sim.
  - 15 m'de insan yaklaşık her 7 karenin birinde bulunamadı (%15), 9 m'de %1'in altında.
  - Koşunun ev klasörü boş olduğundan preset'in `~/auto-follow-modeller` yolu bulunamıyordu; betik tam yolu yazar.
  - [x] Önce düşen testler, sonra kod: koşullar, hızlı koşunun yavaşa bağlanması, yavaş sim, rüzgâr, algılama ölçüleri, C tablosu.
  - 22.12 21:10: gerçek modelle 12 koşu (hepsi 1,4 m/s): 11'i düz bölümde kaybetti, biri (rüzgâr) zorlandı. 2,5 m/s kurala göre koşulmadı.
  - 22.12 21:41: ground truth karşılıkları (6 m, 15 m, rüzgâr), 18 koşu: 1,4 m/s hepsinde 3/3 izlendi; 2,5 m/s 6 m'de ve rüzgârda "geri" bölümünde 3/3 kaybedildi.
  - 22.12 22:27: depo dışında taslak deneme, "hedef yok" 0,3 sn sonra: dört koşulun dördünde bütün rota izlendi. İlk seferinde taslaktaki bir hata yüzünden zincir açılmadı, düzeltilip yinelendi.
- [ ] 8 Sonuç raporu ve ilk uçuş sınırları (`sonuc.md`, tamam); "Kendin dene" adımları.
- [x] 9 D: gecikme ve kısa kaybolma sınırı (kapsam, değerler ve ölçüt spec'te).
  - [x] Önce düşen testler, sonra kod: `kutu_paylas.py`'ın `/model/insan/sakla`'sı; `takip_olcumu.py`'da D'nin zamanlamaları, kaybolmaları, sırası, geçerliliği ve tablosu; dünyadan oynatma kaydının çıkarılması.
  - [x] Canlı tek koşu: kaybolma PX4'e ulaşıyor mu, süresi doğru mu.
  - 23.12, üç koşu yan yana, üçü de geçerli: 0,5 sn istenince mod 0,52–0,54 sn hedefsiz bekliyor (19 kaybolmanın 19'u), 0,2 sn istenince 0,20–0,24 sn; 400 ms istenince modun ölçtüğü gecikme medyan 412 ms. Koşu başına yer 121 MB (oynatma kaydı olmadan, yarısı).
  - [x] 42 koşu, tablo, `sonuc.md`'nin D bölümü ve ilk uçuş önerisine etkisi.
  - 24.12 19:41: 42 geçerli koşu. Bilgisayar kapanırken yarıda kesilen 3 koşu sayılmadı, yinelendi.
  - [x] D3 (18 koşu): D2'de 2,5 m/s, 0,2 sn 3/3 koptuğu için koşuldu. 24.12 19:57: yumuşak hızlanma kopuşu önlemiyor.
