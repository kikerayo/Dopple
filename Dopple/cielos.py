"""Cielos de Dopple: panoramas de 360 grados, skybox en cruz, fotos de fondo y dos cielos hechos por código."""
import base64
import math

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage

HECHOS = ("Nubes", "Nebulosa")
NADA = dict(cielo="", giro=0.0, color_cielo="", suelo="", color_suelo="", dibujo=1.0,
            luz_mia=0, luz_giro=48.0, luz_alto=47.0, luz_fuerza=1.0, luz_relleno=1.0, luz_color="", lamparas=0)   # sin tocar: manda el ambiente


def _rgba(im):
    im = im.convertToFormat(QImage.Format_RGBA8888)
    return np.frombuffer(im.constBits(), "u1").reshape(im.height(), im.bytesPerLine())[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def _direcciones(w, h):
    """Hacia dónde mira cada píxel del panorama (fila 0, arriba)."""
    a, b = (np.arange(w) + .5) / w * 2 * math.pi - math.pi, math.pi / 2 - (np.arange(h) + .5) / h * math.pi
    a, b = np.meshgrid(a, b)
    return np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)


def es_cruz(a):
    """Skybox en cruz: 4 x 3 caras y las esquinas vacías, de un solo color."""
    h, w = a.shape[:2]
    if abs(w / h - 4 / 3) > .02:
        return False
    c = w // 4
    return all(a[y * c + 4:(y + 1) * c - 4, x * c + 4:(x + 1) * c - 4, :3].std((0, 1)).max() < 4 or a[y * c + 4:(y + 1) * c - 4, x * c + 4:(x + 1) * c - 4, 3].max() < 9
               for y, x in ((0, 0), (0, 2), (0, 3), (2, 0), (2, 2), (2, 3)))


def de_cruz(a):
    """De la cruz al panorama. El centro del panorama es la cara de delante."""
    c = a.shape[1] // 4
    w = min(4096, c * 4)
    x, y, z = _direcciones(w, w // 2)
    ax, ay, az = np.abs(x), np.abs(y), np.abs(z)
    m = np.maximum(np.maximum(ax, ay), az)
    casos = [(az >= m) & (z > 0), (az >= m) & (z <= 0), (ax >= m) & (x > 0), (ax >= m) & (x <= 0), (ay >= m) & (y > 0), (ay >= m) & (y <= 0)]
    col, fil = np.select(casos, [1, 3, 2, 0, 1, 1]), np.select(casos, [1, 1, 1, 1, 0, 2])
    u, v = np.select(casos, [x, -x, -z, z, x, x]) / m, np.select(casos, [-y, -y, -y, -y, z, -z]) / m
    q = lambda t: np.clip(((t + 1) / 2 * c).astype(int), 1, c - 2)
    return a[fil * c + q(v), col * c + q(u)]


def tonos(a):
    """Colores de luz que pegan con la imagen: arriba, en el horizonte y abajo."""
    h = len(a)
    f = lambda y0, y1: "#%02x%02x%02x" % tuple(int(x) for x in a[int(h * y0):max(int(h * y0) + 1, int(h * y1)), ::4, :3].reshape(-1, 3).mean(0))
    return dict(cielo=f(0, .35), horizonte=f(.40, .55), suelo=f(.65, 1))


def preparar(a):
    """dict(rgba, modo, tonos) desde una imagen RGBA. Modo 1: rodea la escena. Modo 2: foto fija detrás."""
    modo = 1
    if es_cruz(a):
        a = de_cruz(a)
    elif not 1.9 <= a.shape[1] / a.shape[0] <= 2.1:
        modo = 2
    if a.shape[1] > 4096 or a.shape[0] > 4096:
        k = 4096 / max(a.shape[:2])
        im = QImage(np.ascontiguousarray(a).tobytes(), a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888)
        a = _rgba(im.scaled(round(a.shape[1] * k), round(a.shape[0] * k), Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    a[..., 3] = 255
    return dict(rgba=a, modo=modo, tonos=tonos(a))


def leer(ruta):
    im = QImage(ruta)
    return None if im.isNull() else preparar(_rgba(im))


def a_texto(f):
    a = np.ascontiguousarray(f["rgba"])
    d = QByteArray()
    b = QBuffer(d)
    b.open(QIODevice.WriteOnly)
    QImage(a.tobytes(), a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888).convertToFormat(QImage.Format_RGB888).save(b, "JPG", 90)
    b.close()
    return dict(jpg=base64.b64encode(bytes(d)).decode(), modo=f["modo"])


def de_texto(d):
    im = QImage.fromData(base64.b64decode(d["jpg"]))
    if im.isNull() or d["modo"] not in (1, 2):
        raise ValueError("cielo dañado")
    a = _rgba(im)
    return dict(rgba=a, modo=d["modo"], tonos=tonos(a))


def _ruido(p, semilla):
    """Ruido suave en 3D: en una esfera no tiene costura."""
    r = np.random.default_rng(semilla).random((32, 32, 32), "f4")
    i = np.floor(p).astype(int)
    f = p - i
    f = f * f * (3 - 2 * f)
    s = 0
    for k in range(8):
        d = [(k >> j) & 1 for j in range(3)]
        w = np.prod([f[j] if d[j] else 1 - f[j] for j in range(3)], 0)
        s = s + w * r[tuple((i[j] + d[j]) & 31 for j in range(3))]
    return s


def hacer(n, w=1536):
    """Cielos sin foto: se calculan la primera vez que se eligen."""
    d = np.stack(_direcciones(w, w // 2)).astype("f4")
    nubes = lambda k, s, o=5: sum(_ruido(d * k * 2 ** i + 7.3 * i + 40, s + i) / 2 ** i for i in range(o)) / sum(1 / 2 ** i for i in range(o))
    y = d[1]
    mez = lambda a, b, t: np.array(a, "f4") * (1 - t[..., None]) + np.array(b, "f4") * t[..., None]
    if n == "Nubes":
        c = mez((214, 233, 247), (58, 126, 206), np.clip(y, 0, 1) ** .6)
        q = d / np.maximum(.16, np.abs(y))[None]   # las nubes, tumbadas hacia el horizonte
        v = sum(_ruido(q * 1.1 * 2 ** i + 50 + 5 * i, 60 + i) / 2 ** i for i in range(5)) / 1.94
        t = np.clip((v - .47) * 5, 0, 1) * np.clip(y * 5, 0, 1)
        c = c * (1 - t[..., None]) + mez((255, 255, 255), (188, 200, 219), np.clip((v - .58) * 4, 0, 1)) * t[..., None]
        c = np.where((y < 0)[..., None], mez((214, 233, 247), (150, 176, 168), np.clip(-y * 4, 0, 1)), c)
    else:
        a, b = nubes(1.6, 70), nubes(2.3, 80)
        c = mez((5, 6, 20), (70, 26, 120), np.clip((a - .42) * 4, 0, 1))
        c = c + np.array((205, 60, 130), "f4") * (np.clip((b - .52) * 4, 0, 1) * np.clip((a - .45) * 4, 0, 1))[..., None]
        c = c + np.array((40, 150, 190), "f4") * (np.clip((nubes(3.1, 90) - .56) * 4, 0, 1) * np.clip((.62 - a) * 4, 0, 1))[..., None]
        r = np.random.default_rng(5)
        m = r.random(y.shape) < .0016 * np.sqrt(np.maximum(0, 1 - y * y))
        c[m] = 150 + 105 * r.random((int(m.sum()), 1))
    a = np.dstack([np.clip(c, 0, 255), np.full(y.shape, 255)]).astype("u1")
    return dict(rgba=a, modo=1, tonos=tonos(a))
