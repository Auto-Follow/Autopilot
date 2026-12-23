# Görevler

Her grup ayrı commit; önce düşen test, sonra değişiklik. Grup bitince testler yeşil, sonra ortak sim dalına birleşir.

- [x] 1 Yazılar: terminal iletileri, kartlar, `--help`, rapor başlıkları, `TEZ_README.md`, m06 spec ve tasks.md'deki kişisel yol ve alıntılar, süre birimi "sn"; sözcük testi (`tez/sim/testler/test_gorunen_yazilar.py`) — 5169d6faea, 54ad4fbb98, 4d371565b3, 6f886dda46, 9210a350af, 7df9f681ed, 5ee7443d22, ab11a9fb7a, 30f8ea79e3; tam pytest 864 geçti, 1 düştü (worktree'de boş submodule), ruff temiz, verify_pin yalnız bilinen uyarılar (20.12)
  - Kalan küçükler: m06 tasks.md'de birkaç alıntı daha (ör. satır 166, 2693), spec'lerdeki Follow yolları; TEZ_README'de Hüseyin'in kurallarının hitabı değişti, ona not (mesaj taslağı 5. madde)
  - Rapor: Follow `3_m06_Simulasyon/Deneme/2026-12-20-adlandirma-autopilot-yazilar/rapor.md`
- [x] 2 Kayıtlı veri: `takip_analizi`, tireli klasörler; eski adları okuma — `deneme_klasoru.OLD_ROOT`, `rota.OLD_FOLDER`, eklentide `kOldRouteFolder`; tam pytest 939 geçti, 1 düştü (worktree'de boş submodule)
  - Bilgisayar adı yalnız arayüzün ölçüm dosyasında (`makine`) çıktı: işlemci adı Vision'daki eşinde (`m20`, görev 3)
- [x] 3 Komutlar, seçenekler, ortam değişkenleri; eski adların geçiş süresi (`testler/test_eski_adlar.py`)
  - Eskisi de çalışır ve yenisini söyler (bir sonraki etiketten sonra kalkar): `ozet`, `karsilastir`; `--tohum`, `--dolasma`, `--her`, `--cikti`, `--px4-gidince-dur`; `SIM_PX4_GIDINCE_DUR`
  - Kimse kullanmadığı için doğrudan değişti: `--kurt-betigi`, `--kapi`, `--video-kapisi`, `--istek-kapisi`, `TEZ_AUTO_FOLLOW_YAML` → `AUTO_FOLLOW_MODULE_YAML`, `TEZ_AUTO_FOLLOW_MSG` → `AUTO_FOLLOW_STATUS_MSG`
  - Kart ve durum mesajındaki alan adları (`dolasma`, `tohum`, `her`) değişmedi: zincir ve arayüz okuyor
- [x] 4 İç adlar, test adları ve test verisi; animasyon aracı — 961 test geçti, 1 düştü (worktree'de boş submodule)
  - `araclar/animasyon.py` arşiv dalından alındı; depodaki üç hareket dosyasını kaynağından birebir üretiyor (`testler/test_animasyon.py`, komutlar `models/insan/KAYNAK.md`)
  - `*_tez.dae` → `*_adjusted.dae`, eklentilerin ad alanı `tez::` → `auto_follow::` (bir kez `kur.sh` ister: eklentiler yeniden derlenir)
  - `insan_izle` modeli DEĞİŞMEDİ: arayüz insanın yerini bu adla okuyor (`arayuz/src/main.cpp`); değişseydi eski bir arayüz yeni simde insanı bulamazdı
- [x] 5 Yorumlar: kişi adları, ajan takma adları, sohbet alıntıları ve kişisel yollar çıktı; spec'lerdeki yerel yollar "çalışma arşivi: <konu>" oldu
  - Yalnız yorum ve docstring değişti: her dosyada kodun geri kalanı betikle karşılaştırıldı, birebir aynı; 961 test geçti, 1 düştü (worktree'de boş submodule)
  - Takip ölçümü bir kez baştan sona koşuldu (1,4 m/s, 7 bölümün hepsi "izliyor", açık süreç kalmadı; 23.12)
- [x] İnceleme ve başsız sim kaydı: 23.12'de ana kopyada bir tam uçuş (1,4 m/s) kaydedildi, 7 bölümün hepsi izlendi
- [ ] "Kendin dene": Vision'daki eş spec'in sonunda (iki repo birlikte denenir)
