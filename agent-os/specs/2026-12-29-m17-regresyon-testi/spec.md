# Kod değişince takip bozuldu mu: tek komutluk test (öneri Ö2)

**Madde:** m17 (test ve ölçüm altyapısı) · **Tarih:** 29.12.2026 · **Onay:** Ahmet, 29.12

## Amaç

Takip kodunu ya da algılamayı değiştiren kişi, değişikliğin takibi bozup bozmadığını simi elle açmadan, birkaç dakikada görsün.

```
sim_regresyon                      # takip kodu: üç kısa uçuş, yaklaşık 2,5 dakika
sim_regresyon --preset <ad>        # algılama: o preset'le tek uçuş, gerçek model
```

Uçuşlar ekransızdır. Sonuç, depodaki referansla karşılaştırılır ve tek sözle söylenir: **AYNI, DAHA İYİ, DAHA KÖTÜ, DEĞİŞTİ** (bazı ölçüler iyi,
bazıları kötü) ya da **BOZULDU** (insan bırakıldı veya bir güvenlik davranışı çalışmadı). Altında hangi ölçünün ne kadar değiştiği yazar.

## Eldekiler

- `takip_olcumu.py`: ekransız koşu, kendi Gazebo bölümü ve PX4 örneği, geçerlilik kuralları. Yeniden yazılmaz, kullanılır.
- 22–24.12 ölçümleri: ground truth yönüyle aynı ayarın üç tekrarı birbirine çok yakın (uzaklık hatası %1–4, en büyük eğim 0,2°, yön hatası %5
  içinde), bozulmuş ayarların farkı 2–5 kat. **Bu yüzden durum başına tek uçuş yeter.**
- 29.12 pilot provası: stickle geri alma, insanın kaybolması ve zincirin susması için hazır adımlar.

## Uçuşlar

Kısa rota (yaklaşık 78 m): düz yürüyüş, dik dönüşler, dur-kalk, dronun üstüne doğru yürüyüş. Dosyası depoda; arayüzün rota listesine girmez.

| Uçuş | İçinde | Neyi yakalar |
|---|---|---|
| `yuruyus` | 1,4 m/s, dronun varsayılan ayarları, Pi zamanlaması | ilk uçuşun koşulu |
| `kosu` | 2,5 m/s, `AF_VEL_MAX` 5 | payın az olduğu yer: küçük bozulma önce burada görünür |
| `guvenlik` | 0,5 sn kaybolma, 3 sn kaybolma, zincirin susması, stickle geri alma | takip sürmeli / Hold / Hold / Position |
| `algilama` | 1,4 m/s, gerçek model (yalnız `--preset` ile) | bulunan kare payı, yön hatası, takibin sürmesi |

## Karar kuralı

- Referans, değişmemiş kodla yapılan tekrarların **ölçü ölçü bütün değerleridir** (`tez/sim/regresyon_referansi.json`; hangi commit, ne zaman).
- Bir ölçü, referansın en küçük ve en büyük değerinin dışına, **payından fazla** çıkarsa değişmiş sayılır. Pay: referansın kendi yayılımı ile o
  ölçünün anlamlı en küçük farkından büyük olanı (ör. uzaklıkta 0,15 m). Paylar koddadır ve tabloda yazar.
- İnsanın görüntüde kalması, hedefsiz bekleme ya da takip süresi kötüleştiyse söz DAHA KÖTÜ'dür, başka ölçüler iyileşse de (ilk
  denemede `AF_K_FF` 1, insan kadrajdan taştığı hâlde "DEĞİŞTİ" denmişti). Ölçüler yalnız mod açıkken sayılır.
- İnsanın bırakılması ya da bir güvenlik davranışının olmaması tek başına BOZULDU'dur.
- Sim gerçek zamanın %95'inden yavaşsa ya da yönler seyrekse uçuş sayılmaz; o uçuş bir kez tek başına yinelenir. Yine olmazsa "ölçülemedi" denir,
  sonuç uydurulmaz.

## Davranış

- Açık bir sim, QGC ya da arayüz varsa başlamaz. Kendi süreçlerini kapatır, yarıda Ctrl+C'de de.
- `src/modules/auto_follow` derlemeden yeniyse durur ve `make px4_sitl` der: eski derlemeyi sınayıp "aynı" demek en kötü hatadır.
- `--ayar AF_K_FF=0.5` bir PX4 ayarını yalnız bu test için değiştirir.
- `--referans-yaz` referansı o anki kodla yeniler (bilerek yapılan bir değişiklikten sonra; dosya commit edilir).
- Çıktı `~/auto-follow-kayitlar/regresyon/`: son testin kayıtları (her testte yenilenir) ve bütün sonuçların bir satırlık listesi.
- Çıkış kodu: 0 aynı ya da daha iyi, 1 değişti/daha kötü/bozuldu, 2 ölçülemedi.

## Kabul ölçütleri

1. Değişmemiş kodda art arda en az beş testte AYNI der (yanlış alarm yok).
2. Bilerek bozulan en az dört durumu yakalar: `AF_K_FF` 1, düşük `AF_VEL_MAX`, yavaş kazanç, geciken yön.
3. Testin tamamı bu bilgisayarda 3 dakikayı geçmez (algılama uçuşu hariç).
4. Kapanınca açık süreç kalmaz; elle açılan sime ve kayıt klasörlerine dokunmaz.

## Kapsam dışı

Takip kodu, Vision, arayüz ve PX4 ayarları değişmez. CI'da koşmaz (Gazebo'nun kamerası ekran kartı ister). Gerçek uçuş hakkında söz söylemez.
