# Gerçek uçuş kaydından özet (öneri Ö3)

**Madde:** m17 (test ve ölçüm altyapısı) · **Tarih:** 29.12.2026 · **Onay:** Ahmet, 29.12

## Amaç

Sim denemesinin özeti `sim_ozet` ile çıkıyor; gerçek uçuşun özeti yok, çünkü `sim_ozet` Gazebo'nun gerçek konumlarını ister. İlk takip uçuşundan
sonra aynı gün "takip nasıldı, ne zaman ve neden bıraktı, Pi insanı ne kadar buldu" sorularının cevabı tek komutla çıksın.

```
ucus_ozeti <log.ulg> [<oturum>.jsonl]
```

- `log.ulg`: Pixhawk'ın SD kartındaki günlük. Yeterlidir; öbürü isteğe bağlı.
- `oturum.jsonl`: Pi'deki `insan_tespiti` programının tespit kaydı (Vision dalı `ozellik/m10-tespit-govde-dogrultusu`, biçim sürümü 1 ve 2).

Ekrana yazar; günlüğün yanına `<ad>_ozet.txt` ve `<ad>_ozet.json` koyar. Kayıtların kendisi değişmez.

## Neler ölçülebilir

Gerçek uçuşta insanın gerçek yeri bilinmez. Buna göre simin ölçüleri üçe ayrılır:

| Ölçü | Simde | Gerçek uçuşta |
|---|---|---|
| Takipte geçen süre, KAYIP_BEKLE sayısı ve süresi, Hold isteği | günlükten | **aynısı** |
| İstenen ve ölçülen hız, kırpma, gecikme | günlükten | **aynısı** |
| Mod geçişleri ve takipten çıkış nedeni | günlük + olaylar | **aynısı**, neden daha ayrıntılı: kumanda, yer istasyonu, PX4 failsafe, takip modu |
| Dron–insan uzaklığı, uzaklık hatası | Gazebo'nun konumu | **kestirim**: takip modunun kendi hesabı (`range_est`, `range_desired`) |
| Burna göre yön hatası | Gazebo'nun konumu | **kestirim**: gelen yön mesajının yere göre hâli (`los_ned`) ve dronun yönü |
| İnsanı bulma | bulma oranı (gerçek kutuya göre) | **başka ölçü**: kişi bulunan kare payı; insan görüntüde değilken de düşer |
| Kayıp | insanın yarısından azı görüntüde | **başka ölçü**: Pi'nin en az 0,3 sn kişi bulamadığı aralık |
| İnsanın hızı | Gazebo'nun konumu | **gösterilmez**: modun kestirimi (`target_vel_ned`) insan sık kaybedilince 1,4 yerine 5–8 m/s çıkıyor (sim kayıtlarında ölçüldü) |
| IoU, yanlış alarm, kestirimin hatası, görünen kısım | Gazebo'nun konumu | **ölçülemez**; özette adıyla yazılır |

Yalnız gerçek uçuşta: reddedilen mesajların nedeni, batarya, GPS, günlükteki boşluklar, kare hızı ve atlanan kareler, kutu yüksekliği, kutunun
kenara uzaklığı.

Aynı olan ölçülerin JSON adları `ozet.json`'dakiyle aynıdır; kestirim olanların adı `_kestirim` ile biter. Sayılar uçuş boyunca ve takibe her giriş
için ayrı verilir. Takip yalnız AUTO FOLLOW'dur; PX4'ün Follow Target modu mod listesinde görünür, ölçülmez.

## İki kaydın saati

Pixhawk ve Pi ayrı saat kullanır. Pi yön mesajı yolluyorsa aynı yön vektörü iki kayıtta da vardır; saat farkı bunların eşleşmesinden bulunur ve Pi
ölçüleri takip aralıklarına da bölünür. Eşleşme yoksa Pi ölçüleri yalnız bütün kayıt için verilir ve özet bunu söyler.

## Varsayımlar (ortak spec m03, m05 yazılınca güncellenir)

- Pi'nin yollayacağı vektör, tespit kaydındaki `secilen.govde` ile aynıdır (gönderici henüz yazılmadı, m12).
- Pi'nin bildirdiği yaş (`data[3]`), karenin çekildiği andan gönderime kadar geçen süredir.
- Tespit kaydı deneme biçimidir; başka bir sürüm gelirse araç bunu söyler ve okumaz.

## Kabul ölçütleri

1. Ağustos'un altı gerçek günlüğünde çalışır (takip modu yok: uçuş bölümü çıkar, takip bölümü "yok" der).
2. Sim kayıtlarının günlüğü gerçek uçuş günlüğü gibi verilince aynı adlı ölçüler `ozet.json` ile aynı çıkar.
3. Aynı kayıtlarda kestirim ölçülerinin gerçek değerden farkı ölçülüp `sonuc.md`'ye yazılır.
4. Bozuk, boş ya da yarım dosyada neden yazılır; Pi kaydının yarım son satırı atlanır.

## Kapsam dışı

Başarı eşikleri (m01), grafikler (`tez/analiz/af_log_analiz.py` çiziyor), sim ile gerçek uçuşun karşılaştırılması (Ö4), Pi videosu.
