"""Guarda un MP4 (H.264) con Media Foundation, que ya viene en Windows: no hay que instalar nada."""
import ctypes as C
import uuid

import numpy as np

U, Q, P, R = C.c_uint32, C.c_uint64, C.c_void_p, C.byref


class GUID(C.Structure):
    _fields_ = [("b", C.c_ubyte * 16)]


def guid(s):
    return GUID((C.c_ubyte * 16)(*uuid.UUID(s).bytes_le))


MAJOR, SUB = guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f"), guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
VIDEO, H264, NV12 = (guid(f"{n:08x}-0000-0010-8000-00aa00389b71") for n in (0x73646976, 0x34363248, 0x3231564E))
BITRATE, INTERLACE = guid("20332624-fb0d-4d9e-bd0d-cbf6786c102e"), guid("e2724bb8-e676-4806-b4b2-a8d6efb44ccd")
SIZE, FRATE, PAR = guid("1652c33d-d6b2-4012-b834-72030849a37d"), guid("c459a2e8-3d2c-4e44-b132-fee5156c7bb0"), guid("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6")


def llama(obj, hueco, *args, tipos=()):
    """Método número `hueco` de un objeto COM."""
    tabla = C.cast(obj, C.POINTER(C.POINTER(P))).contents
    return C.WINFUNCTYPE(C.HRESULT, P, *tipos)(tabla[hueco])(obj, *args)


def suelta(obj):
    if obj:
        C.WINFUNCTYPE(C.c_ulong, P)(C.cast(obj, C.POINTER(C.POINTER(P))).contents[2])(obj)


def nv12(rgb):
    """Imagen RGB (alto y ancho pares) al formato que pide el codificador."""
    a = rgb.astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    y = 16 + .257 * r + .504 * g + .098 * b
    m = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
    uv = np.stack([128 - .148 * m[..., 0] - .291 * m[..., 1] + .439 * m[..., 2], 128 + .439 * m[..., 0] - .368 * m[..., 1] - .071 * m[..., 2]], 2)
    return np.concatenate([y, uv.reshape(uv.shape[0], -1)]).round().clip(0, 255).astype(np.uint8)


class Video:
    def __init__(self, ruta, ancho, alto, fps):
        self.fps, self.n, self.sw, self.mf = fps, 0, P(), C.oledll.mfplat
        C.windll.ole32.CoInitializeEx(None, 0)   # Qt ya lo ha puesto a su manera: da igual que diga que no
        self.mf.MFStartup(0x20070, 0)
        try:
            C.oledll.mfreadwrite.MFCreateSinkWriterFromURL(C.c_wchar_p(str(ruta)), None, None, R(self.sw))
            par = lambda a, b: a << 32 | b
            v, i = {SIZE: par(ancho, alto), FRATE: par(fps, 1), PAR: par(1, 1)}, U()
            fuera = self.tipo(H264, {BITRATE: int(ancho * alto * max(24, fps) * .16), INTERLACE: 2}, v)
            dentro = self.tipo(NV12, {INTERLACE: 2}, v)
            llama(self.sw, 3, fuera, R(i), tipos=(P, P))
            llama(self.sw, 4, i, dentro, None, tipos=(U, P, P))
            suelta(fuera)
            suelta(dentro)
            self.pista = i.value
            llama(self.sw, 5)
        except OSError:
            self.cierra()
            raise

    def tipo(self, sub, chicos, grandes):
        t = P()
        self.mf.MFCreateMediaType(R(t))
        for k, x in ((MAJOR, VIDEO), (SUB, sub)):
            llama(t, 24, R(k), R(x), tipos=(P, P))
        for k, x in chicos.items():
            llama(t, 21, R(k), x, tipos=(P, U))
        for k, x in grandes.items():
            llama(t, 22, R(k), x, tipos=(P, Q))
        return t

    def pon(self, rgb):
        d = nv12(rgb)
        b, s, p = P(), P(), P()
        self.mf.MFCreateMemoryBuffer(d.nbytes, R(b))
        llama(b, 3, R(p), None, None, tipos=(P, P, P))
        C.memmove(p, d.ctypes.data, d.nbytes)
        llama(b, 4)
        llama(b, 6, d.nbytes, tipos=(U,))
        self.mf.MFCreateSample(R(s))
        llama(s, 42, b, tipos=(P,))
        t0, t1 = (k * 10_000_000 // self.fps for k in (self.n, self.n + 1))
        llama(s, 36, t0, tipos=(C.c_int64,))
        llama(s, 38, t1 - t0, tipos=(C.c_int64,))
        llama(self.sw, 6, self.pista, s, tipos=(U, P))
        suelta(s)
        suelta(b)
        self.n += 1

    def cierra(self):
        try:
            if self.n:
                llama(self.sw, 11)
        finally:
            suelta(self.sw)
            self.sw = P()
            self.mf.MFShutdown()


GUID.__hash__ = object.__hash__
