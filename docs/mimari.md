# Mimari

## Görev dağılımı

| İş | Çalıştığı yer | Neden |
|---|---|---|
| Kamera yakalama ve H.264 kodlama | Pi 4 | Donanım kodlayıcı |
| Ses (mikrofon ve hoparlör) | Pi 4 + USB ses kartı | Sürücüsüz, değiştirilebilir |
| Ağ ve PC ile haberleşme | Pi 4 | Gigabit Ethernet |
| PC ↔ Pico komut köprüsü | Pi 4 | |
| Motor PWM, yumuşak kalkış | Pico | 16 donanım PWM kanalı, sabit zamanlama |
| Failsafe | Pico | Linux'tan bağımsız; komut 500 ms gelmezse motorlar durur |
| INA219 / ADXL345 okuma, takılma tespiti | Pico | Kısa ve düzenli ölçüm döngüsü |

## Ağ

| Cihaz | Arayüz | Adres |
|---|---|---|
| Operatör PC | Ethernet | `192.168.50.1/24` |
| Raspberry Pi 4 | `eth0` | `192.168.50.2/24` (ağ geçidi yok) |
| Raspberry Pi 4 | `wlan0` | DHCP (yalnızca geliştirme sırasında internet için) |

Robot hattında ağ geçidi tanımlanmaz; internet trafiği kabloya hiç binmez.

## Veri akışları

```mermaid
sequenceDiagram
    participant PC as Operatör PC
    participant Pi as Raspberry Pi 4
    participant Pico as Pico
    PC->>Pi: Sürüş komutu (UDP, ~20 Hz)
    Pi->>Pico: Komut (USB seri)
    Pico-->>Pi: Telemetri (akım, gerilim, eğim)
    Pi-->>PC: Telemetri
    Pi-->>PC: Görüntü (H.264 / RTP)
    Pi-->>PC: Ses (mikrofon, 16 kHz PCM, TCP 5001)
    PC->>Pi: Ses (operatör → hoparlör)
    Note over Pico: 500 ms komut gelmezse<br/>motorlar durur
```

## Pico pin planı

Aynı taraftaki iki motorun girişleri sürücünün dibinde köprülüdür (PWMA–PWMB, AIN1–BIN1, AIN2–BIN2).

| İşlev | Sol sürücü | Sağ sürücü |
|---|---|---|
| PWM / IN1 / IN2 | GP2 / GP3 / GP4 | GP8 / GP9 / GP10 |
| STBY (iki sürücü ortak) | GP14 | GP14 |
| LED PWM (AOD4184) | GP15 | |
| I²C0 SDA / SCL (INA219 ×2, ADXL345) | GP16 / GP17 | |
| UART0 TX / RX (yedek bağlantı, Pi pin 10 / pin 8) | GP0 / GP1 | |

## I²C adresleri

| Cihaz | Adres |
|---|---|
| INA219 sol | `0x40` |
| INA219 sağ | `0x41` (A0 köprülü) |
| ADXL345 | `0x53` |
