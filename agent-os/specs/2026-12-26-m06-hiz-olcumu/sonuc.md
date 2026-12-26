# Sonuç: hız ölçümü

26.12.2026. Gazebo güçlü ekran kartında, algılama gerçek modelle (`v02_onnx`, active mode), üç yardımcı ve kayıt açık, Follow Target uçuyor. Arayüz 1920 × 1080, ekransız. Betikler ve ham sayılar: `Follow/3_m06_Simulasyon/Deneme/2026-12-26-hiz-olcumu/`.

| No | Ölçüt | Sonuç | Karar |
|---|---|---|---|
| H1 | RTF en az 0,99 | 34 dk'lık uçuşta medyan 1,000; yük yokken 85 dolayı okumanın 4'ü altında (en az 0,968). Dört ölçüm koşusunda 8 okumanın 1'i altında (0,988) | Sağlandı |
| H2 | Pencere gecikmesi 20 ms'nin altında | %99'u sağlıyor (en çok 16,6 ms), en kötü anlar sağlamıyor (23–48 ms) | Kısmen |
| H3 | Tuş → hareket en çok 100 ms | Medyan 64–70 ms, en çok 104 ms (6 koşu, 135 basış); bunun 30 ms'si ölçümün kendi payı, yani gerçekte en çok ~74 ms | Sağlandı |
| H4 | Gerçek QGC de açıkken H1 ve H2 | RTF 0,995–0,998 (3 koşu, 6 okuma); pencere gecikmesi QGC'siz koşularla aynı aralıkta | H1 sağlandı, H2 kısmen |

## H2: en kötü anlar

Her bölüm için koşuların en yüksek değeri, ms:

| Bölüm | %99, QGC yerine betikle (4 koşu) | en kötü | %99, gerçek QGC ile (3 koşu) | en kötü |
|---|---|---|---|---|
| Uçuş | 16,5 | 32,5 | 14,5 | 25,2 |
| Bloklar | 16,6 | 37,2 | 13,8 | 31,9 |
| Kayıtlar | 9,4 | 24,8 | 11,3 | 32,7 |
| Kurulum | 8,9 | 30,5 | 10,7 | 26,9 |
| Görünüm değişimi | 12,8 | 23,0 | 14,9 | 33,1 |
| Klavye | 15,3 | 48,3 | 15,7 | 42,6 |

Ortanca her yerde 0,2 ms'nin altında.

En uzun iş hemen hep aynı: `main.qml`'deki `refreshPipeline`. Saniyede 5 kez çalışıyor, her seferinde 8–15 ms, en kötü 39 ms sürüyor; Bloklar ekranı kapalıyken de bütün kutuları yeniden kuruyor. En kötü an iki üç ekran karesi kadar; sık değil. Bu yüzden şimdi düzeltilmedi, sıra 19'un (optimizasyon) ilk işi olarak yazıldı.

## H3: nasıl ölçüldü

Tuşa basılmadan 30 ms önce yazılan satırdan, Gazebo'nun yayınında insanın 0,5 mm oynadığı ana kadar. Yani sayının 30 ms'si ölçümün kendi payı; insanın konumu da 20 ms'de bir yayımlanıyor. Gerçek gecikme yazılandan az.

## H4: gerçek QGroundControl

QGC 5.1.4 kendi ayar klasörüyle, ekransız açıldı. PX4'e bağlandı, MAVLink'i arayüze yönlendirdi, kalkış ve bütün uçuş onunla yapıldı. QGC yaklaşık bir işlemci çekirdeği kullanıyor. Algılama saniyede 8–10 kare (betikle 8–12); sim hızı değişmiyor.

## Ölçülmedi

- Ekrandaki pencereler ve Gazebo penceresi (ekransız koştu).
- QGC'deki görüntü donması: yalnız Ahmet'in ekranında görülüyor.
- Başka bilgisayar.
