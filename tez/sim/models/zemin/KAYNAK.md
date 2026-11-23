# Zemin: kaynak ve lisans

`duz_alan` dünyasının zemini: çim ve `takip_testi` rotasının geçtiği yerde toprak yol. Bu klasördeki `model.sdf`,
`meshes/` ve `materials/textures/` dosyaları `tez/sim/zemin_uret.py` ile üretilir; elle düzenlenmez.

| Dosya | Ne | Kaynak |
|---|---|---|
| `kaynak/Grass001_1K-JPG_Color.jpg` | Sık yeşil çim fotoğrafı (gerçek boyutu 1,4 m) | ambientCG **Grass001**: https://ambientcg.com/view?id=Grass001 |
| `kaynak/Grass004_1K-JPG_Color.jpg` | Açık, kuru çim (1,4 m) | ambientCG **Grass004**: https://ambientcg.com/view?id=Grass004 |
| `kaynak/Ground037_1K-JPG_Color.jpg` | Aşınmış çim ve toprak (2,1 m) | ambientCG **Ground037**: https://ambientcg.com/view?id=Ground037 |
| `kaynak/dry_mud_field_001_diff_1k.jpg` | Kurumuş toprak yol (3 m) | Poly Haven **dry_mud_field_001** (Rob Tuytel, Rico Cilliers): https://polyhaven.com/a/dry_mud_field_001 |
| `materials/textures/zemin_<i>_<j>.jpg` | Rotanın çevresindeki 120 m × 120 m'lik alanın 25 parçası (her biri 24 m, 2048 × 2048) | `zemin_uret.py` |
| `materials/textures/zemin_gecis_<yön>_<k>.jpg` | Bu alanın çevresindeki 8 m genişliğindeki geçiş şeridi; her kenarda 5 parça (`kuzey`, `guney`, `dogu`, `bati`; köşeler kuzey ve güney parçalarındadır). İç kenarı ayrıntılı zeminin devamı, dış kenarı dış resmin kendisidir | `zemin_uret.py` |
| `materials/textures/zemin_dis.jpg` | Geçiş şeridinin dışındaki zemin: 48 m'de bir tekrarlanan tek resim | `zemin_uret.py` |
| `meshes/*.obj` | Her resmin serildiği düz kare | `zemin_uret.py` |

Lisans: dört fotoğraf da **CC0 1.0 (kamu malı)**: kullanım serbest, kaynak gösterme zorunlu değil (tezde yine de
gösterilir).

## Zemin nasıl üretildi

Tarif, bu projenin önceki simülasyonundaki (`cayir` dünyası) zeminin tarifidir; ağaçlar alınmadı.

- Dört fotoğraf karıştırılır: sık çim, açık çim, aşınmış çim, toprak. Hangisinin nerede görüneceğini düzgün rastgele
  desenler belirler: geniş açık çim bölgeleri, aşınmış yamalar ve yol.
- Yol, insanın `takip_testi` rotasında gerçekten yürüdüğü yerden geçer ve 3,2 m genişliğindedir. Üstünde toprak
  vardır; iki yanında 1,2 m'ye kadar aşınmış çim şeridine karışır; kenarı çeyrek metre kadar içeri dışarı oynar.
- Her fotoğraf küçük hücreler hâlinde, her hücrede rastgele döndürülüp kaydırılarak döşenir; böylece fotoğrafın
  kendi tekrarı yukarıdan bakınca ızgara gibi görünmez.
- Renkler önceki simülasyondakinin 1,37 katı aydınlıktır (bu simülasyonda çim, koyu renkli dron zeminde seçilsin
  diye açılmıştı).
- Ayrıntılı alanla dış resim birbirine benzemez: dış resimde aşınmış yama yoktur, geniş açık/koyu çim desenleri
  başkadır ve ortalamada biraz daha açık renklidir. Doğrudan yan yana konunca sınırları dron kamerasında ve Gazebo'da
  düz bir çizgi olarak görünüyordu. Bu yüzden aralarında 8 m genişliğinde bir geçiş şeridi vardır: şeridin iç kenarı
  ayrıntılı zeminin aynısı, dış kenarı dış resmin aynısıdır (aynı yerde aynı piksel); arada biri ötekine yumuşakça
  karışır ve karışmanın yarı yarıya olduğu çizgi birkaç metre içeri dışarı oynar. Ayrıntılı alanın 25 parçası bundan
  etkilenmez. Önceki simülasyonda bu şerit yoktu (orada da kenar aynıydı).
- Aynı girdiler her bilgisayarda aynı resimleri verir.

Rota değişirse zemin yeniden üretilir (üretim yaklaşık 4 dakika sürer). Komutlar deponun kökünden (`Autopilot/`)
çalıştırılır; `tez/sim/kur.sh` daha önce bir kez çalıştırılmış olmalıdır.

1. Simülasyonu kameralı dronla açın: `make px4_sitl gz_x500_kamera_35_duz_alan`. Dronu kaldırmak gerekmez. Kamerasız
   dronla (`gz_x500_duz_alan`) kayıt boş kalır: `gercek_degerler.py` dronun kamerasının bilgisi gelmeden satır yazmaz.
2. İkinci bir terminalde kaydı başlatın: `python3 tez/sim/gercek_degerler.py --cikti /tmp/yol.csv`
3. Üçüncü bir terminalde rotayı başlatın: `gz topic -t /model/insan/rota -m gz.msgs.StringMsg -p 'data: "takip_testi"'`.
   Bunu sim açıldıktan sonra, insan başka bir rota yürümeden ya da klavyeyle yönetilmeden yapın: rota insanın
   durduğu yerden başlar.
4. İnsan rotayı bitirince kaydı Ctrl+C ile durdurun. Rota bitince kaydın ekran satırları `rota yok` ile biter
   (`takip_testi` yaklaşık 2 dakika 43 saniye sürer).
5. Zemini üretin: `python3 tez/sim/zemin_uret.py /tmp/yol.csv`. Resimler ve mesh'ler (3B şekil dosyaları)
   bu klasördekilerin üzerine yazılır; yeni zemin, sim yeniden açılınca görünür. Değişen dosyaları commit edin.

Betik NumPy ve Pillow kullanır; yalnız zemini yeniden üreten kişide gerekir, simülasyonu çalıştırmak için gerekmez.

Bilinen sınırlar: zemin düzdür (tümsek, çukur, tekerlek izi yok); çimler düz resimdir (yükseklikleri yok); resimler
pikseli 1,2 cm olacak ayrıntıdadır, yere çok yakından bakınca bulanık görünür; rotanın batı ucunda daire ile geri
dönüş aynı yerden geçtiği için yol orada genişler; `model_testi` rotası ve klavyeyle yönetme için yol yoktur.
Ayrıntılı alanın dışı tekrarlanan tek bir resimdir: geçiş şeridinin ötesinde zemin daha düzdür (aşınmış yama yoktur)
ve yukarıdan bakınca ayrıntılı alan, kenarı çizgisiz de olsa, çevresinden biraz daha koyu ve lekeli görünür.
