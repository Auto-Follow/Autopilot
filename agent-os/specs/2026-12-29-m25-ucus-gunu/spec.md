# Uçuş günü listesi ve pilot provası (öneri Ö5)

**Madde:** m25 (kontrollü takip uçuş testleri) · **Tarih:** 29.12.2026 · **Onay:** Ahmet, 29.12

## Amaç

İlk takip uçuşundan önce iki şey hazır olsun:

1. **Uçuş günü listesi (1 sayfa):** evde, sahada, takipten hemen önce ve uçuştan sonra bakılacaklar.
2. **Pilot provası:** pilotun simde kendi yapacağı kısa adımlar. Her adımda ne yapacağı, dronun ne yapacağı ve ne kadar sürede yapacağı yazılı.

Çıktı: `Follow/Ucus_Gunu.pdf` (liste ilk sayfa, prova ondan sonra).

## Kural

Listede ve provada yalnız kaynağı olan şey yazılır: gerçek dronun ayar dosyası (`22.08.2026.params`), Ağustos günlükleri, takip modunun kodu ve
belgesi, simde ölçülen sonuç. Ekibin karar vermesi gereken yer "karar" diye işaretlenir; karar verilmiş gibi yazılmaz.

## Simde denenecek durumlar

Takip sürerken, gerçek dronun güvenlik ayarlarıyla (kumanda kaybı, telemetri kaybı, batarya eşikleri, çit, eve dönüş). Her biri ekransız bir koşu.

| Koşu | Olay | Bakılacak |
|---|---|---|
| devralma | stick, mod anahtarı (Position), Hold | mod ne kadar sürede bırakılıyor, dron nerede duruyor |
| kaybolma | insan 0,5 sn ve 5 sn görünmüyor; Pi'nin programı donuyor | ne zaman Hold, insan dönünce takip kendiliğinden açılıyor mu |
| kumanda | kumanda sinyali kesiliyor, sonra geri geliyor | bekleme, eve dönüş, pilotun yeniden devralması |
| telemetri | yer istasyonu kopuyor | takip ne zaman bırakılıyor |
| batarya | dolu → düşük → kritik → acil, gerçek dronun bugünkü ayarıyla | dron kendiliğinden bir şey yapıyor mu |
| batarya_inis | aynısı, `AF_LOW_BAT` ve `COM_LOW_BAT_ACT` iniş ya da dönüşe ayarlı | ne yaptığı |
| cit | takip ederken yatay çit aşılıyor | Hold ve pilotun çıkışı |

Ölçüler ULog'dan, sim saatiyle.

## Kabul ölçütleri

1. Yedi durumun her biri simde uçuruldu; provadaki her "dron şunu yapar" cümlesinin arkasında bir koşu var.
2. Prova adımları arayüz, QGC ve `pxh>` satırıyla yapılabiliyor; pilotun betik yazması gerekmiyor.
3. Liste bir sayfaya sığıyor.

## Kapsam dışı

PX4 kodu ve parametreleri, takip modu, Pi programı ve arayüz değişmez. Başarı ölçütleri (m01), montaj (m22), masa denemesi (m23), yasal izinlerin
alınması. Gerçek dronun ayarlarını değiştirmek ekibin işidir; belge yalnız neyin karar beklediğini söyler.
