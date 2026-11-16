# Çim zemin: kaynak ve lisans

| Dosya | Ne | Kaynak |
|---|---|---|
| `materials/textures/cim.jpg` | Çim fotoğrafı (renk haritası, 1024 × 1024) | ambientCG **Grass001**, `Grass001_1K-JPG_Color.jpg`: https://ambientcg.com/view?id=Grass001 |
| `meshes/zemin.obj` | Düz kare, 500 m × 500 m | Elle yazıldı (4 köşe) |

Lisans: fotoğraf **CC0 1.0 (kamu malı)**: kullanım serbest, kaynak gösterme zorunlu değil (tezde yine de gösterilir).
Fotoğrafta tek değişiklik: bütün pikseller 1.55 ile çarpılarak açıldı (simde koyu duruyordu ve koyu renkli dron
zeminin üstünde zor seçiliyordu; ortalama renk 0.27 0.36 0.16 → 0.41 0.56 0.25) ve adı `cim.jpg` oldu.

Fotoğrafın gerçek boyutu 1.4 m'dir. `zemin.obj` bu fotoğrafı zemine 1.4 m'de bir yan yana döşer
(köşelerdeki doku koordinatı 500 / 1.4 = 357.1429).

Bilinen sınırlar: aynı fotoğraf tekrarlandığı için yukarıdan bakınca düzenli bir desen sezilebilir; zemin düzdür,
çimlerin yüksekliği yoktur.
