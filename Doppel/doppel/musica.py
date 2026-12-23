"""Música de un vídeo: la saca con OpenCV, la reproduce y detecta los golpes de ritmo."""
import io
import os
import shutil
import tempfile
import threading
import wave

import cv2
import numpy as np

MAX = 15 * 60  # segundos de música que se cargan en memoria
HZ = 50


def _read(path):
    a = cv2.VideoCapture(path, cv2.CAP_MSMF, [cv2.CAP_PROP_AUDIO_STREAM, 0, cv2.CAP_PROP_VIDEO_STREAM, -1, cv2.CAP_PROP_AUDIO_DATA_DEPTH, cv2.CV_16S])
    try:
        if not a.isOpened():
            return None
        base, ch = int(a.get(cv2.CAP_PROP_AUDIO_BASE_INDEX)), int(a.get(cv2.CAP_PROP_AUDIO_TOTAL_CHANNELS))
        rate, out, n = int(a.get(cv2.CAP_PROP_AUDIO_SAMPLES_PER_SECOND)), [], 0
        while rate > 0 and n < MAX * rate and a.grab():
            c = [a.retrieve(None, base + k)[1] for k in range(min(2, max(1, ch)))]
            if any(x is None for x in c):
                break
            c = [x.ravel() for x in c]
            out.append(np.stack([c[0], c[-1]], 1))
            n += len(c[0])
        return (np.concatenate(out), rate) if n else None
    finally:
        a.release()


def decode(path):
    """(muestras int16 estéreo, frecuencia) o None si no hay sonido legible."""
    r = _read(path)
    if r is None and not path.isascii():  # Windows no siempre acepta acentos en la ruta
        d = tempfile.mkdtemp(prefix="doppel")
        try:
            t = os.path.join(d, "v" + os.path.splitext(path)[1])
            try:
                os.link(path, t)
            except OSError:
                shutil.copyfile(path, t)
            r = _read(t)
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return r


def beats(pcm, rate):
    """Curva 0..1 a 50 Hz que salta con cada golpe de graves."""
    x = pcm.mean(1, dtype=np.float32) / 32768
    x = x[:len(x) // 8 * 8].reshape(-1, 8).mean(1)
    r = rate / 8
    k = max(1, int(r / 150))
    c = np.cumsum(np.concatenate([np.zeros(k), x]))
    low = (c[k:] - c[:-k]) / k
    n = int(len(low) / r * HZ)
    if n < 10:
        return np.zeros(1)
    e = np.sqrt(np.add.reduceat(low ** 2, (np.arange(n) * r / HZ).astype(int)) / (r / HZ))
    past = np.convolve(e, np.ones(6) / 6)[:n]
    rise = np.maximum(0, e - np.concatenate([[0], past[:-1]]) * 1.15)
    rise /= max(np.percentile(rise, 97), 1e-3)
    v, out = 0., np.empty(n)
    for i, q in enumerate(np.minimum(rise, 1)):
        v = max(v * .86, q)
        out[i] = v
    return out


class Music:
    lock, owner = threading.Lock(), None  # solo suena una a la vez

    def __init__(self, path):
        import pygame
        self.m = pygame.mixer.music
        r = decode(path)
        if r and r[1] != 44100:  # todo a 44,1 kHz: así se graba
            x, k = np.arange(int(len(r[0]) * 44100 / r[1])) * r[1] / 44100, np.arange(len(r[0]))
            r = np.stack([np.interp(x, k, r[0][:, c]) for c in (0, 1)], 1).astype(np.int16), 44100
        self.pcm = r[0] if r else None
        self.ok = r is not None and pygame.mixer.get_init() is not None
        self.env = beats(*r) if r else np.zeros(1)
        if self.ok:
            f = io.BytesIO()
            with wave.open(f, "wb") as w:
                w.setnchannels(2)
                w.setsampwidth(2)
                w.setframerate(r[1])
                w.writeframes(r[0].tobytes())
            f.seek(0)
            self.wav = f
            with Music.lock:
                Music.owner = self
                self.m.load(f, "wav")

    def _do(self, fn):
        with Music.lock:
            if self.ok and Music.owner is self:
                fn()

    def play(self):
        self._do(self.m.play)

    def pause(self, on):
        self._do(self.m.pause if on else self.m.unpause)

    def stop(self):
        self._do(self.m.stop)

    def volume(self, v):
        self._do(lambda: self.m.set_volume(v))

    def beat(self, t):
        i = int(t * HZ)
        return float(self.env[i]) if 0 <= i < len(self.env) else 0.
