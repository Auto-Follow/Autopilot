# Sonuç (29.12.2026)

Köprü arayüzün sticklerini PX4'e `MANUAL_CONTROL` olarak iletiyor; Dron mesajında PX4'ün kabul ettiği kumanda (`manual_control`) var.
Arayüzle birlikte, gerçek PX4 ve Gazebo ile üç uçuşta denendi:

| Uçarken | Stick | PX4 ne yaptı |
|---|---|---|
| Hold | ani %30 ileri | Position'a geçti, dron ileri gitti; bırakınca durdu, Position'da kaldı |
| Hold | ani %2 ve %4 | Hold'da kaldı |
| Hold | ani %6 ve %10 | Position'a geçti |
| Hold | saniyede %5 ile yavaşça %30'a | Hold'da kaldı, dron kımıldamadı |
| Mission (4,7 m/s) | ani %30 ileri | Position'a geçti, görev bırakıldı |
| AUTO FOLLOW (TAKİP) | saniyede %5 ile yavaşça %20'ye | AUTO FOLLOW sürdü |
| AUTO FOLLOW (TAKİP) | fareyle sürükleme (%48) | Position'a geçti; modu yeniden seçince takip sürdü |
| Hold ve AUTO FOLLOW | stickler kapatıldı | "Failsafe activated: entering Hold for 5 seconds", sonra Return |

Ayrıntı ve sınırlar: Vision `agent-os/specs/2026-12-29-m20-kumanda-stickleri/sonuc.md`.

PX4'ün kodu, parametreleri ve takip modu değişmedi.
