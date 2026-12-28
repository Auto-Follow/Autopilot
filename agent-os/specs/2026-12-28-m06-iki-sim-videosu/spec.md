# İki sim açıkken kaydın videosu

## Sorun
Her sim kamerasını QGroundControl için UDP 5600'e yolluyor, `sim_kayit` de videoyu buradan alıyor. İki sim açıkken iki görüntü tek
dosyada karışıyor ve kayıt "tamam" diyor. İki yapay yayınla denendi: 5 saniyelik kayıt 410 kare (13,7 sn) oldu, iki görüntü de
içindeydi.

## Çözüm
1. Kayıt başlarken birden çok sim yayın yapıyorsa video yayından değil, kaydedilen simin kendi Gazebo topic'inden alınır
   (`--video tam`); neden bir satırla yazılır.
2. İkinci sim kayıt sürerken açılırsa Kayıt kartında ve terminalde uyarı çıkar, `olaylar.txt`'ye yazılır. Uyarı kayıt bitene kadar
   kalır, çünkü video artık karışıktır.

## Kararlar
- **Port ayrılmıyor:** QGroundControl yalnız 5600'ü dinliyor; ikinci simin videosu orada görünmez olurdu.
- **Yayın yapan sim nasıl bulunur:** çalışan Gazebo'lardan yayın eklentisini (`libGstCameraSystem.so`) yüklemiş olanlar sayılır.
  Ölçüm koşularının dünyasında bu eklenti yok, sayılmazlar.
- `tam` her kareyi yeniden kodlar, işlemciye yüktür; yalnız iki sim açıkken devreye girer.

## Kapsam dışı
QGroundControl'ün ekranında iki görüntünün karışması; aynı bilgisayarda iki sim zaten yalnız deneme için açılır.

## Test
Sahte süreç klasörüyle sayım; seçimin ve uyarının birim testleri; iki gerçek simle tek deneme.
