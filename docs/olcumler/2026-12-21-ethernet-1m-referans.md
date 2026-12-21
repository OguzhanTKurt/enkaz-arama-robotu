# Ethernet ölçümü — 1 m Cat6 (referans)

- **Tarih:** 21.12.2026
- **Bağlantı:** Operatör PC (`192.168.50.1`) ↔ Raspberry Pi 4 (`192.168.50.2`), doğrudan, 1 m Cat6
- **Amaç:** 20 m robot kablosuyla yapılacak ölçümlere karşılaştırma tabanı oluşturmak
- **Yazılım:** Raspberry Pi OS (Debian 13 Trixie, 64-bit), iperf3 3.18 (Pi), iperf3 3.21 (Windows)

## Sonuçlar

| Test | Sonuç |
|---|---|
| Bağlantı hızı (`/sys/class/net/eth0/speed`) | 1000 Mb/s |
| ping (20 paket) | %0 kayıp, < 1 ms |
| iperf3 TCP, PC → Pi (10 s) | **949 Mbit/s** (alıcı) |
| iperf3 TCP, Pi → PC (10 s, `-R`) | **911 Mbit/s** (alıcı), 0 yeniden gönderim |

## Yorum

Gigabit hattın pratik üst sınırına (~940 Mbit/s) ulaşılıyor. Pi → PC yönündeki küçük düşüş ve dalgalanma
(890–949 Mbit/s) Pi tarafındaki işlemci/kesme yükünden kaynaklanabilir; görüntü akışı için gereken bant
genişliği (birkaç Mbit/s) bunun çok altında kalır.

## Tekrarlanması

```bash
# Pi
iperf3 -s -D
# PC
iperf3 -c 192.168.50.2 -t 10
iperf3 -c 192.168.50.2 -t 10 -R
```
