# Sonuç: kullanıcı denemesi

26.12.2026. İki rol için ayrı ev klasörü, yerel bir "GitHub" ve geçici klonlar kuruldu; `tez-sitl-10` kılavuz taslağının F bölümü uygulandı. Gerçek dallara ve ana kopyalara dokunulmadı. Arayüz ekransız koştu; düğmelere senaryo bastı. Betikler ve koşular: `Follow/3_m06_Simulasyon/Deneme/2026-12-26-kullanici-denemesi/`.

**Kısa cevap:** İki rol de kendi kodunu simde deneyebiliyor. Engel çıkmadı. Üç kusur kodda düzeltildi, kılavuza iki eksik adım eklendi.

| No | Yolculuk | Sonuç |
|---|---|---|
| Y1 | Kontrol: simi kendi dalına birleştir, derle, yeni `AF_` ayarı (`AF_K_TRIAL`) ve yeni durum alanı (`range_error`) ekle | Geçti. Birleştirme çakışmasız (m15 dalı zaten m06'nın içinde); ayar ve alan kartta kendiliğinden, modülün açıklamasıyla çıktı; karttan yazıldı |
| Y2 | Kontrol: aynı rotayı iki ayarla kaydet, karşılaştır | Geçti. Yürüyüş hızında (1,4 m/s) iki ayar da bütün rotayı (293 sn) kopmadan bitirdi. `AF_K_TRIAL` 1 → 0,4: uzaklık hatasının %95 sınırı 3,1 → 7,2 m; ayar farkı rapora kendiliğinden yazıldı. Rapor yine de yalnız "Fark yok" diyordu, düzeltildi (KD5) |
| Y3 | Görüntü işleme: yeni dal, "Şablondan başla", kendi algılayıcısı (v0.2, OpenCV), rotada AUTO FOLLOW | Geçti. Uçarken takıldı (0,7–0,8 sn sınama); duran insanda, 13 m'de bulma %98, IoU 0,70; kayda dosyanın adı ve parmak izi yazıldı |
| Y4 | Görüntü işleme: ön işlemeyi boz | Geçti. `letterbox.py`'deki hata: 5 test düştü. Yön işlevinin adı: testler durdu. Kendi bloğundaki sessiz hata (kutu 36 piksel aşağıda): hata çıkmaz, bulma da düşmez (%97); yalnız IoU 0,70'ten 0,51'e iner. Sayılar duran insanla, her dosya 36 sn, tek ölçüm (`olc_blok.py`); ilk okumadaki "bulma %77" insan yürürken alınmıştı, sayılmadı |
| Y5 | Bilerek hata | Hepsi durduruldu, eski blok ya da sim zarar görmedi; iletiler aşağıda |

## Y5 iletileri

| Hata | Arayüzün yazdığı | Yeterli mi |
|---|---|---|
| PX4 kodu derlenmiyor | "Sim açılmadı… make: *** Error 1" ve son altı satır; asıl hata satırı görünmüyordu | Hayır, düzeltildi (KD1) |
| Model dosyası yok | "algılayıcının modeli kullanılamıyor: … dosyası yok" | Evet |
| Yön işlevinin adı değişmiş | "cannot import name 'pikselden_govde_dogrultusu' from …" | Evet |
| Blokta kurulu olmayan paket | "ModuleNotFoundError: No module named 'ultralytics'" | Evet; kılavuza not eklendi |
| Blokta yanlış giriş boyutu | OpenCV'nin kendi iletisi ("outTotal == inpTotal…"); dosyanın satırı yazmıyor | Kısmen (öneri 1) |
| Model dosyası olmayan bir dosya seçildi | "Model reddedildi: Model dosyası değil (.onnx ya da .pt olmalı): OKUBENI.txt"; eski model çalışmayı sürdürdü | Evet |

## Bulgular

| No | Önem | Bulgu | Ne yapıldı |
|---|---|---|---|
| KD1 | ORTA | Kendi PX4 kodu derlenmeyince "Simi aç" penceresi hatanın yerini göstermiyordu; kontrol tarafının en sık yaşayacağı durum | Düzeltildi (Vision `3246ad2`, `d7ac0ca`): dosya, satır ve derleyicinin sözü hem pencerede hem Olaylar'da; testleri var, gerçek derleme hatasıyla pencerede de görüldü |
| KD2 | ORTA | Kendi algılayıcısını ya da modelini ekleme yolu kılavuzda ve README'de yoktu; yalnız arayüzdeki kartta görülüyordu | Kılavuz F 3/3 adım 6; Vision README (`07bb63d`) |
| KD3 | KÜÇÜK | Takip moduna hiç girmemiş kayıtta karşılaştırma raporu "takipçi None" yazıyordu | Düzeltildi (`082f453822`), testi var |
| KD4 | KÜÇÜK | Aynı uçuşta ikinci kez "Baştan başlat" denince insan rotanın başına 3,5 m/s koşuyor ve dron onu bırakıyor; iki ayar böyle karşılaştırılamıyor. Rapor bunu doğru söylüyor ("Karar yok"), kılavuz söylemiyordu | Kılavuz F 2/3 adım 5: ikinci kayıttan önce sim yeniden açılır |
| KD5 | ORTA | İki deneme insanı aynı ölçüde görüntüde tutunca rapor yalnız "Fark yok … aynı" diyordu, uzaklık hatası iki katına çıkmış olsa bile. Ayar deneyen kişi "ayarım bir şey değiştirmedi" sanır | Düzeltildi (`67b412020a`): "İnsanı görüntüde tutmada fark yok" ve her denemenin uzaklık sayıları; kazanan yine seçilmez. Testi var |

## Öneriler (yapılmadı)

1. Kendi bloğu hata verince iletiye dosyanın satır numarası da eklensin.
2. Algılayıcı kartında aynı zincir iletisi üç yerde yazıyor; biri yeter.
3. Karşılaştırmada denemeler en yeniden eskiye sıralanıyor; "ayar farkı 0,4 → 1" bu yüzden ters okunabiliyor. Eskiden yeniye sıralansın.
4. Kartta IoU düşünce renk ya da uyarı çıksın: yanlış kutu çizen bir blokta bulma yüzdesi yüksek kalıyor, tek belirti IoU.

## Denenmeyenler

- Kurulum bölümü (paketler, Gazebo, `.venv`): geçici klonlar bu bilgisayarın hazır paketlerini kullandı.
- Gerçek terminal penceresi ve dosya seçme penceresi (ekransız koştu).
- `git push` sonrası GitHub'daki PR görünümü.
