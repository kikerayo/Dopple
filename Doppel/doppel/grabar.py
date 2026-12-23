"""Graba MP4 (H.264 + AAC) con Media Foundation de Windows: lo que Discord, WhatsApp y los navegadores reproducen.

Para arreglar una grabación vieja:  python -m doppel.grabar capturas/archivo.mp4
"""
import ctypes as C
import sys
import uuid
from pathlib import Path

import cv2
import numpy as np

RATE, FPS = 44100, 30
STEP = RATE // FPS


class GUID(C.Structure):
    _fields_ = [("b", C.c_ubyte * 16)]
    __hash__ = object.__hash__


def guid(s):
    return GUID((C.c_ubyte * 16)(*uuid.UUID(s).bytes_le))


def fmt(n):
    return guid(f"{n:08x}-0000-0010-8000-00aa00389b71")


MAJOR, SUB = guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f"), guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
VIDEO, AUDIO, H264, IYUV, AAC, PCM = map(fmt, (0x73646976, 0x73647561, 0x34363248, 0x56555949, 0x1610, 1))
BITRATE, INTERLACE = guid("20332624-fb0d-4d9e-bd0d-cbf6786c102e"), guid("e2724bb8-e676-4806-b4b2-a8d6efb44ccd")
SIZE, FRATE, PAR = guid("1652c33d-d6b2-4012-b834-72030849a37d"), guid("c459a2e8-3d2c-4e44-b132-fee5156c7bb0"), guid("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6")
CHANNELS, HERTZ, BITS = guid("37e48bf5-645e-4c5b-89de-ada9e29b696a"), guid("5faeeae7-0290-4c31-9e8a-c534f68d9dba"), guid("f2deb57f-40fa-4764-aa33-ed4f2d1ff669")
BYTES, ALIGN = guid("1aab75c8-cfef-451c-ab95-ac034b8e1731"), guid("322de230-9eeb-43bd-ab7a-ff412251541d")
U, Q, P, R = C.c_uint32, C.c_uint64, C.c_void_p, C.byref


def call(obj, slot, *args, types=()):
    """Método número `slot` de un objeto COM."""
    table = C.cast(obj, C.POINTER(C.POINTER(P))).contents
    return C.WINFUNCTYPE(C.HRESULT, P, *types)(table[slot])(obj, *args)


def release(obj):
    if obj:
        table = C.cast(obj, C.POINTER(C.POINTER(P))).contents
        C.WINFUNCTYPE(C.c_ulong, P)(table[2])(obj)


class Writer:
    """Se crea, se usa y se cierra en el mismo hilo."""

    def __init__(self, path, size, bitrate=4_000_000):
        self.size, self.n, self.sw = size, 0, P()
        C.oledll.ole32.CoInitializeEx.restype = C.c_long
        C.windll.ole32.CoInitializeEx(None, 0)
        self.mf = C.oledll.mfplat
        self.mf.MFStartup(0x20070, 0)
        C.oledll.mfreadwrite.MFCreateSinkWriterFromURL(C.c_wchar_p(str(path)), None, None, R(self.sw))
        w, h = size
        pair = lambda a, b: a << 32 | b
        v = {SIZE: pair(w, h), FRATE: pair(FPS, 1), PAR: pair(1, 1)}
        a = {CHANNELS: 2, HERTZ: RATE, BITS: 16}
        self.v = self.stream(self.type(VIDEO, H264, {BITRATE: bitrate, INTERLACE: 2}, v), self.type(VIDEO, IYUV, {INTERLACE: 2}, v))
        self.a = self.stream(self.type(AUDIO, AAC, {**a, BYTES: 20000}), self.type(AUDIO, PCM, {**a, ALIGN: 4, BYTES: RATE * 4}))
        call(self.sw, 5)

    def type(self, major, sub, small, big=None):
        t = P()
        self.mf.MFCreateMediaType(R(t))
        for k, x in ((MAJOR, major), (SUB, sub)):
            call(t, 24, R(k), R(x), types=(P, P))
        for k, x in small.items():
            call(t, 21, R(k), x, types=(P, U))
        for k, x in (big or {}).items():
            call(t, 22, R(k), x, types=(P, Q))
        return t

    def stream(self, out, inp):
        i = U()
        call(self.sw, 3, out, R(i), types=(P, P))
        call(self.sw, 4, i, inp, None, types=(U, P, P))
        release(out)
        release(inp)
        return i.value

    def sample(self, stream, raw, t, dur):
        b, s, p = P(), P(), P()
        self.mf.MFCreateMemoryBuffer(raw.nbytes, R(b))
        call(b, 3, R(p), None, None, types=(P, P, P))
        C.memmove(p, raw.ctypes.data, raw.nbytes)
        call(b, 4)
        call(b, 6, raw.nbytes, types=(U,))
        self.mf.MFCreateSample(R(s))
        call(s, 42, b, types=(P,))
        call(s, 36, t, types=(C.c_int64,))
        call(s, 38, dur, types=(C.c_int64,))
        call(self.sw, 6, stream, s, types=(U, P))
        release(s)
        release(b)

    def write(self, bgr, sound=None):
        """Un cuadro y su 1/30 de segundo de sonido (int16 estéreo)."""
        if sound is None:
            sound = np.zeros((STEP, 2), np.int16)
        t, d = self.n * 10_000_000 // FPS, 10_000_000 // FPS
        self.sample(self.v, np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2YUV_I420)), t, d)
        self.sample(self.a, np.ascontiguousarray(sound, np.int16), t, d)
        self.n += 1

    def close(self):
        try:
            if self.n:
                call(self.sw, 11)
        finally:
            release(self.sw)
            self.sw = P()
            self.mf.MFShutdown()
            C.windll.ole32.CoUninitialize()


class Tape:
    """Va cortando la música en trozos de un cuadro, sin saltos salvo pausa o repetición."""

    def __init__(self):
        self.at, self.src = 0, None

    def cut(self, pcm, pos):
        if pcm is None or pos is None:
            self.src = None
            return None
        want = int(pos * RATE)
        if self.src is not pcm or abs(want - self.at) > RATE * .12:
            self.src, self.at = pcm, want
        i, self.at = self.at, self.at + STEP
        out = np.zeros((STEP, 2), np.int16)
        a, b = max(0, i), min(len(pcm), i + STEP)
        if b > a:
            out[a - i:b - i] = pcm[a:b]
        return out


def convert(path):
    path = Path(path)
    out = path.with_name(path.stem + "-discord.mp4")
    if out.exists():
        raise SystemExit(f"Ya existe {out}")
    cap = cv2.VideoCapture(str(path))
    ok, f = cap.read()
    if not ok:
        raise SystemExit(f"No pude abrir {path}")
    size = (f.shape[1] // 2 * 2, f.shape[0] // 2 * 2)
    fps = cap.get(cv2.CAP_PROP_FPS) or FPS
    w, n = Writer(out.resolve(), size), 0
    while ok:
        n += 1
        while w.n < n * FPS / fps - .01:
            w.write(np.ascontiguousarray(f[:size[1], :size[0]]))
        ok, f = cap.read()
    w.close()
    print(f"Listo: {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Uso: python -m doppel.grabar capturas/archivo.mp4")
    for x in sys.argv[1:]:
        convert(x)
