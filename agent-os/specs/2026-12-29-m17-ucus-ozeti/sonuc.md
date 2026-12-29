# Sonuç

**Tarih:** 29.12.2026 · **Durum:** bitti

## Ne yapıldı

- `tez/sim/ucus_ozeti.py` ve kısa komutu `ucus_ozeti <log.ulg> [<oturum>.jsonl]`.
- `ozet.py`: `ulog_frame`'in gerçek değer istemeyen kısmı `follow_speeds` oldu. İki özet aynı hesabı kullanır; `sim_ozet`'in sayıları değişmedi.
- 29 test (`testler/test_ucus_ozeti.py`). Günlükleri gerçek ULog baytlarıdır, pyulog okur.

## Kabul ölçütleri

| Ölçüt | Sonuç |
|---|---|
| 1. Altı gerçek günlük (Ağustos 2026) | Altısı da okundu. Bulunan başlangıç saati + süre, QGC'nin dosya adına yazdığı saatle 2 sn içinde aynı. Takip bölümü "hiç açılmamış" diyor |
| 2. Aynı adlı ölçüler | 91 sim kaydında, `ozet.json`'ı üreten hesapla aynı aralıkta hepsi birebir aynı |
| 3. Kestirimin doğruluğu | Aşağıda |
| 4. Bozuk, boş, yarım dosya | Neden yazılıyor, özet dosyası oluşmuyor; Pi kaydının yarım son satırı atlanıyor |

Denenen 93 kaydın ikisi karşılaştırılamadı: gerçek değer dosyalarında rota yok, onları `sim_ozet` de okumuyor.

## Kestirimler gerçekten ne kadar uzak

88 sim kaydı; yalnız modun takip ettiği anlar; fark = kestirim − gerçek değer, her kaydın kendi özet sayısı için.

| Özetteki sayı | Farkın medyanı | Mutlak fark, kayıtların %95'inde en çok | Mutlak fark, en çok |
|---|---|---|---|
| Uzaklık, medyan | −0,4 m | 1,1 m | 2,9 m |
| Uzaklık, %95 sınırı | −0,6 m | 3,0 m | 3,9 m |
| Yön hatası, ortalama | 0,0° | 0,4° | 0,9° |
| Yön hatası, %95 sınırı | 0,0° | 1,0° | 3,7° |

Mod insanı gerçekten biraz yakın sanıyor. Bu sayılar simindir: gerçek uçuşta kameranın bağlanma açısı, GPS yüksekliği ve eğimli zemin eklenir,
fark daha büyük olabilir.

**İnsanın hızı çıkarıldı.** Modun kestirimi (`target_vel_ned`), insanın sık kaybedildiği uzaklaşma koşularında 1,4 m/s yürüyen insan için 5,0 ve
7,7 m/s medyan verdi. Özette yanıltırdı.

## Mod değişiminin nedeni

- Sim kayıtlarında takip modunun kendi bıraktığı 41 çıkışın 41'i "takip modu istedi" diye bulundu.
- Gerçek günlüklerde kumanda anahtarı, stick, yer istasyonu ve PX4 failsafe'i (Low battery, Geofence) ayrılıyor.
- İlk denemede günlüklerdeki üç durum yanlış ya da nedensizdi: failsafe bitince seçili moda dönüş, pilotun modu değiştirirken gelen Geofence,
  arka arkaya iki pilot isteği. Üçü de düzeltildi.
- PX4'ün istek kaydı bırakmadan geçtiği modlar "PX4 kendisi (dışarıdan istek yok)" diye yazılıyor: Takeoff bitince Hold, görev bitince Return.

- **Düzeltme (29.12, m25 provası sırasında bulundu):** failsafe'in nedeni son mesajdan okunuyordu; kumanda, telemetri ve Geofence koşularında
  PX4'ün uyarı sesinin adını ("battery warning (fast)") yazdı. Artık PX4'ün kendi bayraklarından (`failsafe_flags`) okunuyor. Failsafe
  sürerken stickle devralma da artık "kumanda" diye yazılıyor; PX4 bunun için mesaj bırakmıyor.

## Pi kaydı

Gerçek bir uçuşun Pi kaydı henüz yok. Üç sim kaydının tespitleri, Vision'ın m10 dalındaki yazıcıyla (`TespitKaydi`) dosyaya yazıldı ve saati bilerek
731,25 sn kaydırıldı. Fark üçünde de 0,02 sn içinde bulundu (893, 1227 ve 9319 ortak yön). Başka uçuşun kaydı ve hiç kımıldamayan insan
eşleşmiyor; özet bunu söylüyor.

## Bilinen sınırlar

- Pi'nin yönü Pixhawk'a gönderen kısmı yazılmadı (m12). Gönderilen vektör kayıttakinden 0,000002'den çok farklıysa saatler eşlenmez, Pi'nin
  sayıları bütün kayıt için verilir.
- "İnsan bulunan kareler" bulma oranı değildir: insan görüntüde olmadığı için bulunamayan kareler de sayılır.
- İlk gerçek takip uçuşunun kayıtlarıyla yeniden denenmeli.
