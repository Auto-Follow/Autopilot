# Rota kalıpları, bölümün içinden başlatma, kalan süre

Yol haritası m06 (simülasyon). Arayüz tarafı: Vision `agent-os/specs/2026-12-26-m20-arayuz-ozellikleri/`.

## Neden

Takip kodunu adım adım denemek için hazır basit hareketler gerekiyor (kare, daire, zikzak…). Bugün yalnız `takip_testi` ve `model_testi` var; başka bir hareket için rota dosyasını elle yazmak gerekiyor. Uzun bir bölümün yalnız sonunu görmek için de bölümü baştan beklemek gerekiyor.

## Ne yapılacak

1. **`sim_kalip <kalıp> [boyut] [--hiz <m/s>]`**: kalıbın rota dosyasını `~/auto-follow-rotalar/kalip_<kalıp>_<boyut>.txt` olarak yazar, `sim_rota`'nın denetiminden geçirir ve başlatır. Tek başına kalıpları listeler. `--yalniz-yaz` göndermez, `--json` arayüz içindir.
   - 16 kalıp: `ileri_geri`, `kare`, `dikdortgen`, `ucgen`, `daire`, `elips`, `sekiz`, `zikzak`, `kivrimli`, `sarmal`, `dur_kalk`, `yaklasma`, `yandan_gecis`, `u_donusu`, `hizlanma`, `yerinde_don`.
   - Boyut metre; her kalıbın kendi varsayılanı ve sınırı var. Kenarlar ayrı bölümdür, tek kenar yinelenebilir.
   - Aynı ad ve boyut her zaman aynı dosyayı verir; iki kayıt karşılaştırılabilir.
2. **Bölümün içinden başlatma**: `sim_rota takip_testi donus 50`; bölümün %50'sinden. İnsan önce o noktaya gider, bakışı ve hareketi oradan sürer.
3. **Kalan süre**: eklenti Rota durumunda rotanın kalan süresini (`kalan_s`) ve bölümün yüzdesini (`bolum_yuzde`) da söyler. Seçilen hız hesaba katılır.

## Varsayımlar ve kararlar

- Kalıplar eklentiye değil, rota dosyasına çevrilir: eklenti, denetim, kayıt ve özet dosyayı zaten biliyor; ikinci bir yol açılmaz.
- `rastgele` ve `kadraj_kenari` yapılmadı: ilki tekrarlanamaz (karşılaştırma bozulur), ikincisi drona bağlı olduğu için rota dosyası olamaz. Yerlerine istekte adı geçen `dikdortgen` ve `elips` kondu.
- Kalıplar dronun önünde, 13 m doğudan başlar (`takip_testi` gibi) ve ayrıntılı zeminin içinde kalır.

## Bitti sayılması için

- Her kalıp denetimden hatasız geçer; en az dördü simde yürütülür ve çizilen yol beklenen şekle uyar.
- `sim_rota <rota> <bölüm> <yüzde>` simde doğru noktadan başlar; bölümsüz ve yüzdesiz istekler eskisi gibi çalışır.
- Kalan süre, gerçekte geçen süreyle karşılaştırılır (fark yazılır).
- Bölümün ortasından başlayan bir kayıt karşılaştırmada baştan başlayanla karıştırılmaz.
