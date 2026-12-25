# Sonuç: AUTO FOLLOW ile Follow Target aynı rotada

25.12.2026, hepsi simde. Follow Target ile 18 yeni koşu (18'i geçerli); AUTO FOLLOW satırları önceki ölçümlerin 21 koşusu. Ölçüler koşulardan önce yazıldı (`spec.md`).

## Kısa cevap

- **AUTO FOLLOW insanı daha iyi görüntüde tutuyor ve daha yumuşak uçuyor.** 1,4 ve 2,5 m/s'de, yön doğru geldiği sürece insan hiç kaybolmuyor. Follow Target'ta 2,5 m/s'de sürenin %12–16'sında insanın yarısından azı görünüyor.
- **Follow Target insanı hiç bırakmıyor.** Kameraya bakmadığı için insan görüntüden çıksa da izliyor. AUTO FOLLOW'un bıraktığı iki durumda (3,5 m/s; 1,4 m/s'de gerçek model, "hedef yok" kuralı olmadan) rotayı bitirdi.
- **Follow Target uzaklığı daha sıkı tutuyor, ama insana daha çok yaklaşıyor.** Medyan 11–12 m (istenen 11,4). AUTO FOLLOW 14–16 m'de geriden geliyor (istenen ~11,9). En yakın an 2,5 m/s'de telefon hatasıyla 1,8 m, AUTO FOLLOW'da 6,8 m.

## Sayılar

Mod açıkken, rota boyunca. Üç tekrarın en kötüsü; uzaklık medyanı üç tekrarın ortancası.

| İnsan (m/s) | Mod ve hedef bilgisi | Rota | Görüntüde (%) | En uzun kayıp (sn) | Uzaklık, medyan (m) | En yakın (m) | Uzaklık hatası, %95 sınırı (m) | En büyük eğim (°) |
|---|---|---|---|---|---|---|---|---|
| 1,4 | AUTO FOLLOW, ground truth yönü | bitti 3/3 | 100,0 | 0,0 | 13,9 | 9,3 | 2,9 | 5 |
| 1,4 | AUTO FOLLOW, gerçek model | **bıraktı 3/3** (44–51. sn) | 94,4 | 1,0 | 15,8 | 11,8 | 18,6 | 12 |
| 1,4 | AUTO FOLLOW, gerçek model, "hedef yok" 0,3 sn bekletiliyor | bitti 3/3 | 100,0 | 0,0 | 13,9 | 9,4 | 2,9 | 6 |
| 1,4 | Follow Target, hatasız konum | bitti 3/3 | 99,5 | 1,4 | 11,5 | 7,7 | 1,8 | 16 |
| 1,4 | Follow Target, telefon GPS'i (~3 m hata) | bitti 3/3 | 96,5 | 2,5 | 11,5 | 5,6 | 4,6 | 18 |
| 2,5 | AUTO FOLLOW, ground truth yönü | bitti 3/3 | 100,0 | 0,0 | 14,9 | 7,0 | 5,1 | 9 |
| 2,5 | AUTO FOLLOW, gerçek model | bitti 3/3 | 100,0 | 0,0 | 14,8 | 6,9 | 5,0 | 13 |
| 2,5 | AUTO FOLLOW, gerçek model, "hedef yok" 0,3 sn bekletiliyor | bitti 3/3 | 100,0 | 0,0 | 14,8 | 6,8 | 5,0 | 10 |
| 2,5 | Follow Target, hatasız konum | bitti 3/3 | 88,2 | 2,6 | 11,7 | 4,7 | 3,9 | 26 |
| 2,5 | Follow Target, telefon GPS'i (~3 m hata) | bitti 3/3 | 84,4 | 4,9 | 11,1 | 1,8 | 6,0 | 26 |
| 3,5 | AUTO FOLLOW, ground truth yönü | **bıraktı 3/3** (107. sn) | 98,5 | 1,1 | 16,0 | 3,2 | 7,1 | 9 |
| 3,5 | Follow Target, hatasız konum | bitti 3/3 | 72,4 | 6,0 | 12,0 | 1,8 | 6,4 | 29 |
| 3,5 | Follow Target, telefon GPS'i (~3 m hata) | bitti 3/3 | 70,3 | 6,0 | 11,6 | 2,1 | 8,7 | 29 |

Bırakan koşuların sayıları bıraktığı ana kadardır; rotanın zor bölümlerini içermez, bitirenlerle doğrudan karşılaştırılmaz.

## Follow Target'ta insan neden görüntüden çıkıyor

- **Düz yürüyüş ve koşuda sorun yok:** "yerinde" ve "düz" bölümlerinde her hızda insan sürenin %100'ünde görüntüde. Kayıplar durup kalkarken, dönerken ve daire çizerken.
- **Dron sert eğiliyor, kamera onunla birlikte dönüyor.** 1,4 ve 2,5 m/s'de insan çoğunlukla alt kenardan çıkıyor (1,4 m/s'de hepsi, 2,5 m/s'de %59–72): dron fren yaparken ya da geri giderken burnu ~10° kalkıyor, kamera yukarı bakıyor. İkinci neden üst kenar (%26–27): hızlanırken burun iniyor.
- **Mod, kamerası ayrıca yönlendirilen (gimballi) dron için yazılmış:** her an istediği kamera açısını da yayımlıyor (`follow_target_status.gimbal_pitch`). Bizim kameramız gövdeye sabit, bu istek boşa gidiyor.
- **Telefonun GPS hatası yakınlığı artırıyor:** insan 3 m yanlış yerde sanılınca dron o kadar yaklaşabiliyor. En yakın anlar insanın drona doğru koştuğu "geri" bölümünde (1,4 m/s'de "daire").

## Bu ne anlama geliyor

Karar değil, tez için okuma:

1. Sabit kameralı bir dronda insanı görüntüde tutmak için modun kendisi görüntüyü bilmeli; AUTO FOLLOW'un gerekçesi budur ve sayılar bunu destekliyor.
2. AUTO FOLLOW'un zayıf yanı bırakmasıdır: insan görülmezse iş biter. Gerçek modelle bu ancak "hedef yok" kuralıyla düzeliyor (`../2026-12-25-m06-hedef-yok-bekletme/sonuc.md`).
3. Follow Target'ın yakınlığı koşan insanla uçuşta güvenlik konusudur: dron 9 m yukarıda kalıyor, ama yatayda insanın 2 m yakınına geliyor.

## Bu sonucun kapsamadıkları

- Bilgi eşit değil: Follow Target insanın hızını da mesajdan alıyor. AUTO FOLLOW'un ground truth satırları da gerçekte yoktur; uçuşa en yakın satır gerçek modelinkidir.
- Follow Target'ın ayarları daha önce bu dron için seçilenlerdir; bu ölçümde yeniden ayarlanmadı. Daha düşük eğim sınırı (`MPC_TILTMAX_AIR`) onu yumuşatabilir; denenmedi.
- Telefonun hatası yavaş dolaşan ~3 m'lik bir hatadır; sıçrama, kopma ve yer istasyonu gecikmesi yok. Dronun kendi GPS'i gerçektekinden iyidir.
- 9 m yükseklik, rüzgârsız hava, tek rota.
