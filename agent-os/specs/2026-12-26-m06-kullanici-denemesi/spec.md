# Kullanıcı denemesi: Kurt ve Ortatepe kendi kodunu simde dener

Yol haritası m06. Sıra 13'ün kalanı (iki kullanıcı yolculuğu, kusur avı, PDF). Eski plan: `Deneme/ikinci_gorus/raporlar/u1_urun_testi_plan/plan.md` (22.11); arayüz o günden sonra değişti, bu yüzden adımlar bugünkü kılavuza göre yeniden kuruldu.

## Soru

İki kişi yalnız kılavuza bakarak kendi kodunu simde deneyebiliyor mu; nerede takılıyor, yanlış ya da eksik ne yazıyor?

## Nasıl

Geçici klonlarda, onların yerine geçerek, kılavuzdaki komutlar aynen. Gerçek dallarına, kodlarına ve ana kopyalara dokunulmaz; klonlar sonunda silinir.

| No | Kim | Yolculuk |
|---|---|---|
| Y1 | Kurt | Simi kendi dalına birleştir, derle, simi aç; AF_ ayarını karttan değiştir; yeni bir parametre ve yeni bir durum alanı ekle, derle: kartta kendiliğinden çıkıyor mu |
| Y2 | Kurt | Aynı rotayı eski ve yeni ayarla kaydet, karşılaştır: fark doğru mu okunuyor |
| Y3 | Ortatepe | Ahmet'in dalından yeni dal aç, kendi algılayıcısını blok olarak ekle, modelini seç, rotada çalıştır, sayılarını oku |
| Y4 | Ortatepe | Ön işlemeyi bozan bir değişiklik yap: testler ve arayüz bunu söylüyor mu |
| Y5 | İkisi | Bilerek hata: derlenmeyen kod, eksik model, yanlış ayar. Mesaj ne yapılacağını söylüyor mu |

Koşul kapsama (hız, gecikme, kaybolma, modu açma, kesinti) 22–25.12'de ölçüldü, yinelenmez.

## Çıktı

Bulgu listesi (ENGEL / ORTA / KÜÇÜK), kesin hataların düzeltmesi, kılavuzda yanlış yerlerin düzeltilmesi ve sıra 13'ün bütün sonuçlarını toplayan kısa bir PDF.
