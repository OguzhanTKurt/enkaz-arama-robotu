"""PC ↔ Raspberry Pi haberleşme protokolü ve güvenlik sabitleri.

Proje belgelerindeki (docs/mimari.md, docs/guc-hatti.md, README.md) sınırlar
tek merkezde tanımlanır. Hem gerçek Pi komut köprüsü hem de yerel simülatör
aynı UDP JSON paket yapısını kullanır.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Optional

# --- Ağ varsayılanları ---
VARSAYILAN_PI_HOST = "192.168.50.2"
VARSAYILAN_SIM_HOST = "127.0.0.1"
VARSAYILAN_KOMUT_PORT = 5006     # 5005 echo_server.py için ayrılmıştır
VARSAYILAN_KAMERA_PORT = 5000    # pi/kamera_yayin.sh ile aynı port
KOMUT_FREKANSI_HZ = 20.0         # docs/mimari.md: ~20 Hz UDP sürüş komutu

# --- Güvenlik ve donanım sınırları (README.md & docs/guc-hatti.md) ---
FAILSAFE_SURESI_MS = 500.0       # Komut kesilirse motorların durma sınırı
BATARYA_DOLU_V = 12.6            # 3S Li-ion tam şarj (4,2 V/hücre)
BATARYA_UYARI_V = 10.5           # 3,5 V/hücre düşük batarya uyarısı
BATARYA_KRITIK_V = 9.9           # 3,3 V/hücre kritik uyarı ve güvenli kapatma
BMS_LIMIT_A = 8.0                # 3S BMS sürekli akım sınırı
SIGORTA_LIMIT_A = 10.0           # Ana hat cam sigortası
TAKILMA_ARTIS_ORANI = 0.40       # Akım artışı >= %40
TAKILMA_SURESI_MS = 300.0        # En az 300 ms sürerse takılma tespiti
DEVRILME_ACISI_DERECE = 35.0     # ADXL345 eğim / devrilme uyarı eşiği

# --- Ölçülebilir performans hedefleri (README.md) ---
HEDEF_RTT_P95_MS = 50.0
HEDEF_KAYIP_YUZDE = 0.1
HEDEF_GORUNTU_GECIKME_MS = 150.0


def sinirla(deger: float, alt: float, ust: float) -> float:
    """Sayısal değeri [alt, ust] aralığında tutar."""
    return max(alt, min(ust, float(deger)))


@dataclass
class KomutPaketi:
    """Operatör PC'den Pi'ye (~20 Hz) gönderilen sürüş ve sistem komutu."""

    sira: int = 0
    zaman_ms: float = 0.0
    sol: float = 0.0                # -1.0 .. 1.0 sol palet hedef PWM
    sag: float = 0.0                # -1.0 .. 1.0 sağ palet hedef PWM
    led: int = 0                    # 0 .. 100 LED PWM yüzdesi
    acil_dur: bool = False          # Acil durdurma mandalı (STBY düşük)
    ses_mic: bool = True            # Robot mikrofon dinleme açık
    ses_hoparlor: bool = False      # Operatör bas-konuş (hoparlör) aktif
    ses_kazanc: int = 70            # 0 .. 100 hoparlör kazancı
    sim_olay: Optional[Dict[str, Any]] = None  # Yalnızca simülatör arıza testi

    def kodla(self) -> bytes:
        veri = {
            "tip": "komut",
            "sira": int(self.sira),
            "zaman_ms": round(float(self.zaman_ms), 3),
            "sol": round(sinirla(self.sol, -1.0, 1.0), 4),
            "sag": round(sinirla(self.sag, -1.0, 1.0), 4),
            "led": int(sinirla(self.led, 0, 100)),
            "acil_dur": bool(self.acil_dur),
            "ses_mic": bool(self.ses_mic),
            "ses_hoparlor": bool(self.ses_hoparlor),
            "ses_kazanc": int(sinirla(self.ses_kazanc, 0, 100)),
        }
        if self.sim_olay:
            veri["sim_olay"] = self.sim_olay
        return json.dumps(veri, separators=(",", ":")).encode("utf-8")

    @classmethod
    def coz(cls, ham: bytes) -> Optional["KomutPaketi"]:
        try:
            veri = json.loads(ham.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(veri, dict) or veri.get("tip") != "komut":
            return None
        return cls(
            sira=int(veri.get("sira", 0)),
            zaman_ms=float(veri.get("zaman_ms", 0.0)),
            sol=sinirla(float(veri.get("sol", 0.0)), -1.0, 1.0),
            sag=sinirla(float(veri.get("sag", 0.0)), -1.0, 1.0),
            led=int(sinirla(float(veri.get("led", 0)), 0, 100)),
            acil_dur=bool(veri.get("acil_dur", False)),
            ses_mic=bool(veri.get("ses_mic", True)),
            ses_hoparlor=bool(veri.get("ses_hoparlor", False)),
            ses_kazanc=int(sinirla(float(veri.get("ses_kazanc", 70)), 0, 100)),
            sim_olay=veri.get("sim_olay") if isinstance(veri.get("sim_olay"), dict) else None,
        )


@dataclass
class TelemetriPaketi:
    """Pi/Pico'dan operatör PC'ye dönen telemetri ve güvenlik durumu."""

    sira: int = 0
    yanki_zaman_ms: float = 0.0
    batarya_v: float = 12.1
    akim_sol_a: float = 0.0
    akim_sag_a: float = 0.0
    akim_toplam_a: float = 0.9
    egim_pitch: float = 0.0
    egim_roll: float = 0.0
    devrilme_uyari: bool = False
    takilma_sol: bool = False
    takilma_sag: bool = False
    batarya_kritik: bool = False
    failsafe: bool = False
    failsafe_sure_ms: float = 0.0
    acil_dur: bool = False
    motor_sol_pwm: float = 0.0
    motor_sag_pwm: float = 0.0
    led_pwm: int = 0
    pi_sicaklik_c: float = 46.0
    pi_throttled: str = "0x0"
    mod: str = "SIM"
    ses_mic_seviye: float = 0.0
    ses_hoparlor_aktif: bool = False
    uyarilar: list[str] = field(default_factory=list)

    def kodla(self) -> bytes:
        veri = asdict(self)
        veri["tip"] = "telemetri"
        return json.dumps(veri, separators=(",", ":")).encode("utf-8")

    @classmethod
    def coz(cls, ham: bytes) -> Optional["TelemetriPaketi"]:
        try:
            veri = json.loads(ham.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(veri, dict) or veri.get("tip") != "telemetri":
            return None
        uyarilar_raw = veri.get("uyarilar", [])
        uyarilar = [str(u) for u in uyarilar_raw] if isinstance(uyarilar_raw, list) else []
        return cls(
            sira=int(veri.get("sira", 0)),
            yanki_zaman_ms=float(veri.get("yanki_zaman_ms", 0.0)),
            batarya_v=float(veri.get("batarya_v", 0.0)),
            akim_sol_a=float(veri.get("akim_sol_a", 0.0)),
            akim_sag_a=float(veri.get("akim_sag_a", 0.0)),
            akim_toplam_a=float(veri.get("akim_toplam_a", 0.0)),
            egim_pitch=float(veri.get("egim_pitch", 0.0)),
            egim_roll=float(veri.get("egim_roll", 0.0)),
            devrilme_uyari=bool(veri.get("devrilme_uyari", False)),
            takilma_sol=bool(veri.get("takilma_sol", False)),
            takilma_sag=bool(veri.get("takilma_sag", False)),
            batarya_kritik=bool(veri.get("batarya_kritik", False)),
            failsafe=bool(veri.get("failsafe", False)),
            failsafe_sure_ms=float(veri.get("failsafe_sure_ms", 0.0)),
            acil_dur=bool(veri.get("acil_dur", False)),
            motor_sol_pwm=float(veri.get("motor_sol_pwm", 0.0)),
            motor_sag_pwm=float(veri.get("motor_sag_pwm", 0.0)),
            led_pwm=int(veri.get("led_pwm", 0)),
            pi_sicaklik_c=float(veri.get("pi_sicaklik_c", 0.0)),
            pi_throttled=str(veri.get("pi_throttled", "0x0")),
            mod=str(veri.get("mod", "GERCEK")),
            ses_mic_seviye=float(veri.get("ses_mic_seviye", 0.0)),
            ses_hoparlor_aktif=bool(veri.get("ses_hoparlor_aktif", False)),
            uyarilar=uyarilar,
        )
