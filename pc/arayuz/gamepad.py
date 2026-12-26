"""Opsiyonel USB/Bluetooth oyun kolu (gamepad) okuyucu.

pygame yüklüyse bağlı oyun kolunu algılar ve diferansiyel palet sürüşü
(sol, sag) ile kısayol düğmelerini (acil dur, hız kademesi, LED) döndürür.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from .protokol import sinirla

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
try:
    import pygame
except ImportError:  # pragma: no cover
    pygame = None


@dataclass
class GamepadDurumu:
    bagli: bool = False
    isim: str = "Bağlı değil"
    sol: float = 0.0
    sag: float = 0.0
    aktif_girdi: bool = False
    acil_dur_basildi: bool = False
    led_degistir_basildi: bool = False
    hiz_artir_basildi: bool = False
    hiz_azalt_basildi: bool = False


class GamepadOkuyucu:
    """Ana iş parçacığından periyodik olarak çağrılan hafif gamepad okuyucu."""

    OLU_BOLGE = 0.14

    def __init__(self) -> None:
        self._hazir = False
        self._kol = None
        self._onceki_dugmeler: dict[int, bool] = {}
        self._sayac = 0

        if pygame is not None:
            try:
                pygame.init()
                pygame.joystick.init()
                self._hazir = True
                self._kol_tara()
            except Exception:
                self._hazir = False

    def _kol_tara(self) -> None:
        if not self._hazir or pygame is None:
            return
        try:
            adet = pygame.joystick.get_count()
            if adet > 0 and self._kol is None:
                self._kol = pygame.joystick.Joystick(0)
                self._kol.init()
            elif adet == 0 and self._kol is not None:
                self._kol = None
                self._onceki_dugmeler.clear()
        except Exception:
            self._kol = None

    def _kenar_tetik(self, indeks: int) -> bool:
        if self._kol is None or indeks >= self._kol.get_numbuttons():
            return False
        su_an = bool(self._kol.get_button(indeks))
        onceki = self._onceki_dugmeler.get(indeks, False)
        self._onceki_dugmeler[indeks] = su_an
        return su_an and not onceki

    def oku(self) -> GamepadDurumu:
        """Güncel gamepad eksen ve düğme durumunu döndürür."""
        if not self._hazir or pygame is None:
            return GamepadDurumu()

        try:
            pygame.event.pump()
        except Exception:
            return GamepadDurumu()

        self._sayac += 1
        if self._sayac % 30 == 0:
            self._kol_tara()

        if self._kol is None:
            return GamepadDurumu()

        try:
            # Sol analog dikey (eksen 1): yukarı = -1 → ileri = +1
            ileri = -self._kol.get_axis(1) if self._kol.get_numaxes() > 1 else 0.0
            # Sağ analog yatay (eksen 2 veya 3) ya da sol analog yatay (eksen 0)
            donus_x = self._kol.get_axis(0) if self._kol.get_numaxes() > 0 else 0.0
            if self._kol.get_numaxes() > 2 and abs(self._kol.get_axis(2)) > abs(donus_x):
                donus_x = self._kol.get_axis(2)

            if abs(ileri) < self.OLU_BOLGE:
                ileri = 0.0
            if abs(donus_x) < self.OLU_BOLGE:
                donus_x = 0.0

            sol = sinirla(ileri + donus_x, -1.0, 1.0)
            sag = sinirla(ileri - donus_x, -1.0, 1.0)
            aktif = (abs(sol) > 0.01) or (abs(sag) > 0.01)

            return GamepadDurumu(
                bagli=True,
                isim=self._kol.get_name(),
                sol=sol,
                sag=sag,
                aktif_girdi=aktif,
                acil_dur_basildi=self._kenar_tetik(1),     # B / Daire
                led_degistir_basildi=self._kenar_tetik(3), # Y / Üçgen
                hiz_azalt_basildi=self._kenar_tetik(4),    # LB
                hiz_artir_basildi=self._kenar_tetik(5),    # RB
            )
        except Exception:
            self._kol = None
            return GamepadDurumu()

    def kapat(self) -> None:
        if self._hazir and pygame is not None:
            try:
                pygame.joystick.quit()
                pygame.quit()
            except Exception:
                pass
            self._hazir = False
