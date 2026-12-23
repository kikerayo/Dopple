"""Zumbido de reactor del zoom a los átomos: se calcula al vuelo y sale por la tarjeta de sonido con lo que trae Windows."""
import ctypes
import math
import sys
import threading
import time

import numpy as np

RITMO, TROZO = 32000, 1280


class _Formato(ctypes.Structure):
    _fields_ = [("tag", ctypes.c_ushort), ("canales", ctypes.c_ushort), ("ritmo", ctypes.c_uint), ("bytes", ctypes.c_uint), ("bloque", ctypes.c_ushort), ("bits", ctypes.c_ushort), ("extra", ctypes.c_ushort)]


class _Trozo(ctypes.Structure):
    _fields_ = [("datos", ctypes.c_void_p), ("largo", ctypes.c_uint), ("grabado", ctypes.c_uint), ("dato", ctypes.c_size_t), ("marcas", ctypes.c_uint), ("vueltas", ctypes.c_uint), ("sig", ctypes.c_void_p), ("res", ctypes.c_size_t)]


class Onda:
    """Un trozo de sonido tras otro, sin saltos entre ellos."""

    def __init__(self):
        self.t, self.v, self.z, self.fase, self.bajo, self.azar = 0, 0.0, 0.0, np.zeros(4), 0.0, np.random.default_rng(3)

    def trozo(self, fuerza, z):
        n, t = TROZO, (self.t + np.arange(TROZO)) / RITMO
        v = np.linspace(self.v, self.v + (fuerza - self.v) * .16, n)
        z1 = self.z + (z - self.z) * .2
        zz = np.linspace(self.z, z1, n)
        self.v, self.z, self.t = float(v[-1]), z1, self.t + n
        base = 46 * 2 ** (zz * .2)   # sube de tono según se entra
        s = 0
        for i, (k, g) in enumerate(((1, .55), (2, .30), (3.01, .13), (8.02, .035))):   # el transformador: grave, sus armónicos y un silbido fino
            f = self.fase[i] + np.cumsum(base * k) / RITMO
            self.fase[i] = f[-1] % 1
            s = s + g * np.sin(2 * math.pi * f) * (1 + (.25 * np.sin(2 * math.pi * t * (.7 + i * .43)) if i else 0))
        s = np.tanh(s * 1.7) * (.80 + .20 * np.sin(2 * math.pi * t * (1.1 + self.z * .5)))   # late
        r = self.azar.standard_normal(n)
        q = np.empty(n)
        b = self.bajo
        for i in range(0, n, 8):   # ruido grave, como agua hirviendo
            b += (float(r[i:i + 8].mean()) * 2.8 - b) * .09
            q[i:i + 8] = b
        self.bajo = b
        q = np.convolve(np.concatenate([np.full(8, q[0]), q]), np.ones(9) / 9, "valid")
        s = s * .62 + q * .34
        cerca = max(0.0, 1 - abs(self.z - 3.1) / 1.3)   # contador Geiger alrededor del núcleo
        for i in np.flatnonzero(self.azar.random(n) < cerca * 16 / RITMO):
            m = min(n - i, 90)
            s[i:i + m] += .5 * np.exp(-np.arange(m) / 14) * np.sin(np.arange(m) * .9)
        return np.clip(s * v * .5, -1, 1)


class Zumbido:
    def __init__(self):
        self.fuerza, self.z, self.hilo, self.vivo = 0.0, 0.0, None, True

    def pon(self, fuerza, z):
        """fuerza 0..1; a cero se apaga solo, bajando poco a poco."""
        self.fuerza, self.z = fuerza, z
        if fuerza > 0 and self.vivo and sys.platform == "win32" and not (self.hilo and self.hilo.is_alive()):
            self.hilo = threading.Thread(target=self._suena, daemon=True)
            self.hilo.start()

    def cerrar(self):
        self.vivo, self.fuerza = False, 0.0
        if self.hilo:
            self.hilo.join(1.5)

    def _suena(self):
        w, h = ctypes.WinDLL("winmm"), ctypes.c_void_p()
        f = _Formato(1, 1, RITMO, RITMO * 2, 2, 16, 0)
        if w.waveOutOpen(ctypes.byref(h), 0xFFFFFFFF, ctypes.byref(f), None, None, 0):
            return   # sin altavoces: se ve igual, pero callado
        onda, tam = Onda(), ctypes.sizeof(_Trozo)
        mem = [ctypes.create_string_buffer(TROZO * 2) for _ in range(4)]
        cab = [_Trozo(ctypes.addressof(m), TROZO * 2) for m in mem]
        for c in cab:
            w.waveOutPrepareHeader(h, ctypes.byref(c), tam)
            c.marcas |= 1
        try:
            while self.vivo and (self.fuerza > 0 or onda.v > .002):
                for m, c in zip(mem, cab):
                    if c.marcas & 1:
                        m.raw = (onda.trozo(self.fuerza, self.z) * 32000).astype("<i2").tobytes()
                        c.marcas &= ~1
                        if w.waveOutWrite(h, ctypes.byref(c), tam):
                            return
                time.sleep(.008)
        finally:
            w.waveOutReset(h)
            for c in cab:
                w.waveOutUnprepareHeader(h, ctypes.byref(c), tam)
            w.waveOutClose(h)
