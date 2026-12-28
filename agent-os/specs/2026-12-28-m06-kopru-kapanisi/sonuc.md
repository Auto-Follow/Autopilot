# Sonuç (28.12.2026)

- Köprü, kendi PX4'ünün kapandığını gördükten sonra o porttan gelen veriyi okumuyor ve kapanırken hiçbir şey yollamıyor.
- Kendi PX4'ü yeniden açılırsa en geç 1 sn sonra eskisi gibi sürüyor. Seçeneksiz (terminalden açılan) köprü değişmedi.

**Gerçek simle deneme** (aynı numaralı iki sim, ayrı `GZ_PARTITION`, başsız; eski ve yeni köprü yan yana):

| | Sim a kapandıktan sonra köprünün yolladığı | Köprünün durması | Sim b'nin kendi köprüsü |
|---|---|---|---|
| eski | `LOGGING_STOP` | 12,5 sn, çıkış 0 | akışı aldı |
| yeni | yok | 13,0 sn, çıkış 0 | akışı aldı |

**Gerçek simde görülmeyen:** "başka PX4'ün verisi okunmaz" kuralı. İkinci PX4 yavaş ekran kartında ~13 sn'de açıldığı için köprü ayaktayken veri
yollamadı. Bu kuralı yalnız birim testi sınıyor.

**Değişmeyen sınır:** eski köprü kapanana kadar (~12 sn) aynı numaralı ikinci köprü açılamaz; "UDP … kullanımda" der.

**Testler:** sim 1225, 1224'ü geçti; kalan `server.config` testi çalışma klasöründe alt modül boş olduğu için düşer, ana kopyada geçer.
