"""Motor de Dopple: formas, matemáticas, dibujado con OpenGL y exportación."""
import ctypes
import json
import math
import struct
from functools import lru_cache

import numpy as np
import OpenGL
OpenGL.ERROR_CHECKING = False
from OpenGL.GL import *  # noqa: E402,F403
import esculpir as esc  # noqa: E402
import huesos  # noqa: E402
import micro  # noqa: E402
import personajes as per  # noqa: E402
import tela  # noqa: E402
from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QFont, QImage, QPainterPath  # noqa: E402

# ---------------------------------------------------------------- matemáticas


def trasladar(p):
    m = np.eye(4)
    m[:3, 3] = p
    return m


@lru_cache(4000)
def _rotacion(*grados):
    """Matriz 3x3 desde ángulos X, Y, Z en grados."""
    x, y, z = np.radians(grados)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rz @ ry @ rx


def rotacion(grados):
    return _rotacion(*map(float, grados)).copy()


def angulos(r):
    """Inversa de rotacion()."""
    y = math.asin(max(-1, min(1, -r[2, 0])))
    if abs(r[2, 0]) < 0.99999:
        x, z = math.atan2(r[2, 1], r[2, 2]), math.atan2(r[1, 0], r[0, 0])
    else:
        x, z = math.atan2(-r[1, 2], r[1, 1]), 0.0
    return [math.degrees(a) for a in (x, y, z)]


@lru_cache(4000)
def _matriz(pos, rot, tam):
    m = np.eye(4)
    m[:3, :3] = rotacion(rot) * np.array(tam)
    m[:3, 3] = pos
    m.flags.writeable = False   # se comparte entre llamadas
    return m


def matriz(o):
    return _matriz(tuple(o["pos"]), tuple(o["rot"]), tuple(o["tam"]))


def perspectiva(fov, aspecto, cerca, lejos):
    f = 1 / math.tan(math.radians(fov) / 2)
    m = np.zeros((4, 4))
    m[0, 0], m[1, 1] = f / aspecto, f
    m[2, 2], m[2, 3] = (lejos + cerca) / (cerca - lejos), 2 * lejos * cerca / (cerca - lejos)
    m[3, 2] = -1
    return m


def mirar(ojo, a, arriba=(0, 1, 0)):
    f = np.subtract(a, ojo)
    f = f / np.linalg.norm(f)
    s = np.cross(f, arriba)
    s = s / np.linalg.norm(s)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = s, np.cross(s, f), -f
    return m @ trasladar(-np.asarray(ojo, float))


@lru_cache(500)
def lineal(hexa):
    """Color '#rrggbb' a RGB lineal."""
    c = np.array([int(hexa[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def olvida():
    """Suelta las mallas guardadas (un personaje ha cambiado)."""
    for f in (_malla_grande, _malla_normal, _caja):
        f.cache_clear()


class Camara:
    def __init__(self, centro=(0, 1, 0), giro=32, alto=20, dist=9):
        self.centro = np.array(centro, float)
        self.giro, self.alto, self.dist, self.fov = giro, alto, dist, 38
        self.cerca = 1e9   # a qué distancia está lo que se mira, al acercarse mucho

    def ojo(self):
        g, a = math.radians(self.giro), math.radians(self.alto)
        return self.centro + self.dist * np.array([math.sin(g) * math.cos(a), math.sin(a), math.cos(g) * math.cos(a)])

    def vista(self):
        return mirar(self.ojo(), self.centro)

    def vp(self, aspecto):
        return perspectiva(self.fov, aspecto, max(.0015, min(max(.02, self.dist * .01), self.cerca * .3)), self.dist * 4 + 300) @ self.vista()

    def rayo(self, x, y, w, h):
        inv = np.linalg.inv(self.vp(w / h))
        p = inv @ np.array([2 * x / w - 1, 1 - 2 * y / h, 1, 1])
        d = p[:3] / p[3] - self.ojo()
        return self.ojo(), d / np.linalg.norm(d)

    def encuadrar(self, mn, mx, aspecto=1.4):
        self.centro = (np.array(mn) + mx) / 2
        r = max(.4, np.linalg.norm(np.subtract(mx, mn)) / 2)
        self.dist = r / math.sin(math.radians(self.fov / 2)) / min(1, aspecto) * 1.02
        self.cerca = 1e9


# --------------------------------------------------------------------- formas


def rejilla(p):
    """Triángulos de una rejilla de puntos (filas, columnas, 3)."""
    a, b, c, d = p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]
    return np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3, 3), np.stack([a, c, d], 2).reshape(-1, 3, 3)])


def torno(perfil, seg=40):
    pr = np.array(perfil, float)
    a = np.linspace(0, 2 * math.pi, seg + 1)
    a[-1] = 0
    p = np.stack([pr[:, :1] * np.cos(a), np.repeat(pr[:, 1:], seg + 1, 1), pr[:, :1] * np.sin(a)], 2)
    return rejilla(p)


def arco(r, a0, a1, n, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(math.radians(a0), math.radians(a1), n)]


def cubo(r=.03):
    b = r * (1 - np.cos(np.linspace(0, math.pi / 2, 4)))
    g = np.concatenate([-.5 + b, np.linspace(-.5 + r, .5 - r, 9)[1:-1], (.5 - b)[::-1]])
    u, v = np.meshgrid(g, g)
    caras = []
    for eje in range(3):
        for s in (-.5, .5):
            p = np.zeros(u.shape + (3,))
            p[..., eje], p[..., (eje + 1) % 3], p[..., (eje + 2) % 3] = s, u, v
            if s > 0:
                p = p.transpose(1, 0, 2)
            caras.append(rejilla(p))
    t = np.concatenate(caras)
    dentro = np.clip(t, -.5 + r, .5 - r)
    d = t - dentro
    return dentro + r * d / np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-9)


def _area(p):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2


def _cruz(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _cortan(a, b, c, d):
    if a in (c, d) or b in (c, d):
        return False
    return (_cruz(a, b, c) > 0) != (_cruz(a, b, d) > 0) and (_cruz(c, d, a) > 0) != (_cruz(c, d, b) > 0)


def triangular(fuera, huecos):
    """Recorta orejas; cada hueco se une al contorno con un puente."""
    poli = list(fuera)
    pend = sorted(huecos, key=lambda h: -max(p[0] for p in h))
    while pend:
        h = pend.pop(0)
        i = max(range(len(h)), key=lambda k: h[k][0])
        m = h[i]
        bordes = list(zip(poli, poli[1:] + poli[:1])) + [e for k in [h] + pend for e in zip(k, k[1:] + k[:1])]
        orden = sorted(range(len(poli)), key=lambda k: (poli[k][0] - m[0]) ** 2 + (poli[k][1] - m[1]) ** 2)
        j = next((k for k in orden if not any(_cortan(m, poli[k], a, b) for a, b in bordes)), orden[0])
        poli = poli[:j + 1] + h[i:] + h[:i + 1] + poli[j:]
    tris = []
    while len(poli) > 3:
        n = len(poli)
        corte = None
        for i in range(n):
            a, b, c = poli[i - 1], poli[i], poli[(i + 1) % n]
            if _cruz(a, b, c) <= 1e-12:
                continue
            if any(p not in (a, b, c) and _cruz(a, b, p) >= 0 and _cruz(b, c, p) >= 0 and _cruz(c, a, p) >= 0 for p in poli):
                continue
            corte = i
            tris.append((a, b, c))
            break
        poli.pop(corte if corte is not None else min(range(n), key=lambda i: abs(_cruz(poli[i - 1], poli[i], poli[(i + 1) % n]))))
    tris.append(tuple(poli))
    return tris


def extruir(contornos, fondo=.25):
    """Contornos sueltos -> sólido. Detecta solo qué contornos son huecos."""
    cs = []
    for c in contornos:
        limpio = [tuple(map(float, p)) for i, p in enumerate(c) if math.dist(p, c[i - 1]) > 1e-6]
        if len(limpio) > 2 and abs(_area(limpio)) > 1e-7:
            cs.append(limpio)

    def dentro(p, poli):
        r = False
        for a, b in zip(poli, poli[1:] + poli[:1]):
            if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
                r = not r
        return r
    nivel = [sum(dentro(c[0], k) for k in cs if k is not c) for c in cs]
    tris, z = [], fondo / 2
    for c, n in zip(cs, nivel):
        if n % 2:
            continue
        fuera = c if _area(c) > 0 else c[::-1]
        hs = [k if _area(k) < 0 else k[::-1] for k, m in zip(cs, nivel) if m == n + 1 and dentro(k[0], c)]
        for a, b, d in triangular(fuera, hs):
            tris += [[(*a, z), (*b, z), (*d, z)], [(*a, -z), (*d, -z), (*b, -z)]]
        for k in [fuera] + hs:
            for a, b in zip(k, k[1:] + k[:1]):
                tris += [[(*a, -z), (*b, -z), (*b, z)], [(*a, -z), (*b, z), (*a, z)]]
    return np.array(tris, float) if tris else np.zeros((0, 3, 3))


def encajar(t):
    mn, mx = t.min((0, 1)), t.max((0, 1))
    return (t - (mn + mx) / 2) / max(mx - mn)


def letras(texto):
    f = QFont("Arial Rounded MT Bold")
    f.setStyleHint(QFont.SansSerif)
    f.setBold(True)
    f.setPixelSize(100)
    cam = QPainterPath()
    for i, linea in enumerate((texto or "?").split("\n")):
        cam.addText(0, i * 115, f, linea)
    t = extruir([[(p.x() / 100, -p.y() / 100) for p in s] for s in cam.simplified().toSubpathPolygons()], .25)
    if not len(t):
        return cubo()
    return t - (t.min((0, 1)) + t.max((0, 1))) / 2


def _estrella():
    return [[(r * math.sin(i * math.pi / 5), r * math.cos(i * math.pi / 5)) for i, r in enumerate([1, .45] * 5)]]


def _corazon():
    ts = np.linspace(0, 2 * math.pi, 49)[:-1]
    return [[(16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) for t in ts]]


def _engranaje(n=12):
    p = []
    for i in range(n):
        for d, r in ((-.3, .8), (-.17, 1), (.17, 1), (.3, .8)):
            a = (i + d) * 2 * math.pi / n
            p.append((r * math.cos(a), r * math.sin(a)))
    return [p, arco(.35, 0, 345, 24)]


def _luna():
    a = math.degrees(math.acos(.35))
    fuera = arco(1, a, 360 - a, 36)
    x, y = fuera[0]
    r = math.hypot(x - .75, y)
    b = math.degrees(math.atan2(y, x - .75))
    return [fuera + arco(r, 360 - b, b, 28, .75)[1:-1]]


def _tubo(r0, r1):
    return [(r0, -.5), (r1, -.5), (r1, 0), (r1, .5), (r0, .5), (r0, 0), (r0, -.5)]


alturas = list(np.linspace(-.5, .5, 13))
FORMAS = {
    "Cubo": cubo,
    "Esfera": lambda: torno([(max(0, math.cos(a)) * .5, math.sin(a) * .5) for a in np.linspace(-math.pi / 2, math.pi / 2, 25)], 48),
    "Cilindro": lambda: torno([(0, -.5)] + [(.5, y) for y in alturas] + [(0, .5)], 48),
    "Cono": lambda: torno([(0, -.5)] + [(.5 * (.5 - y), y) for y in alturas], 48),
    "Pirámide": lambda: torno([(0, -.5)] + [(.7071 * (.5 - y), y) for y in alturas], 4) @ rotacion((0, 45, 0)).T,
    "Rosquilla": lambda: torno(arco(.15, -180, 180, 25, .35), 56),
    "Cápsula": lambda: torno(arco(.25, -90, 0, 9, 0, -.25) + [(.25, 0)] + arco(.25, 0, 90, 9, 0, .25), 40),
    "Media esfera": lambda: torno([(0, -.25)] + arco(.5, 0, 90, 14, 0, -.25), 48),
    "Tubo": lambda: torno(_tubo(.34, .5), 48),
    "Prisma": lambda: torno([(0, -.5)] + [(.5, y) for y in alturas] + [(0, .5)], 6),
    "Rampa": lambda: extruir([[(-.5, -.5), (.5, -.5), (.5, .5)]], 1),
    "Tejado": lambda: extruir([[(-.5, -.5), (.5, -.5), (0, .5)]], 1),
    "Escalera": lambda: extruir([[(-.5, -.5), (.5, -.5)] + [p for i in range(5, 0, -1) for p in ((-.5 + i * .2, -.5 + i * .2), (-.7 + i * .2, -.5 + i * .2))]], 1),
    "Arco": lambda: extruir([[(-.5, -.5), (-.3, -.5)] + arco(.3, 180, 0, 20) + [(.3, -.5), (.5, -.5)] + arco(.5, 0, 180, 28)], .35),
    "Estrella": lambda: encajar(extruir(_estrella(), .5)),
    "Corazón": lambda: encajar(extruir(_corazon(), 9)),
    "Luna": lambda: encajar(extruir(_luna(), .5)),
    "Rayo": lambda: encajar(extruir([[(.1, 1), (-.5, -.1), (-.08, -.1), (-.25, -1), (.5, .25), (.08, .25), (.45, 1)]], .4)),
    "Engranaje": lambda: encajar(extruir(_engranaje(), .5)),
    "Gema": lambda: encajar(torno([(0, -.6), (.6, .1), (.4, .4), (0, .4)], 8)),
    "Taza": lambda: torno([(0, -.5), (.34, -.5), (.4, -.46), (.42, 0), (.42, .48), (.4, .5), (.37, .48), (.36, 0), (.34, -.4), (0, -.42)], 48),
    "Jarrón": lambda: torno([(0, -.5), (.2, -.5), (.27, -.4), (.36, -.2), (.37, -.05), (.3, .13), (.17, .27), (.14, .36), (.2, .5), (.17, .5), (.11, .36), (.13, .27), (.25, .13), (.3, -.1), (.2, -.42), (0, -.44)], 48),
}


def deformar(t, torcer, afilar, doblar):
    p = t.copy()
    y = p[..., 1].copy()
    if afilar:
        k = 1 - afilar * (y + .5)
        p[..., 0] *= k
        p[..., 2] *= k
    if torcer:
        a = math.radians(torcer) * y
        x, z = p[..., 0].copy(), p[..., 2].copy()
        p[..., 0], p[..., 2] = x * np.cos(a) + z * np.sin(a), z * np.cos(a) - x * np.sin(a)
    if abs(doblar) > .5:
        k = math.radians(doblar)
        q = 1 / k - p[..., 0]
        p[..., 0], p[..., 1] = 1 / k - q * np.cos(k * y), q * np.sin(k * y)
    return p


def malla(forma, *resto):
    """(posiciones, normales, pintura) sin índices: cada 3 filas, un triángulo.
    La pintura es rgba, o (u, v, opacidad, 2) si el color sale de la textura de un personaje."""
    return (_malla_grande if forma == "Personaje" else _malla_normal)(forma, *resto)


@lru_cache(6)
def _malla_grande(*k):
    return _hacer_malla(*k)


@lru_cache(160)
def _malla_normal(*k):
    return _hacer_malla(*k)


def _hacer_malla(forma, texto="", torcer=0, afilar=0, doblar=0, arcilla=""):
    c = None
    if forma == "Fundida":
        return FUNDIDAS[texto]
    if forma in ("Esculpido", "Personaje"):
        if forma == "Personaje":
            p, n, uv, i, op, al = per.geometria(texto)
            c = np.hstack([uv, np.ones((len(p), 1)), np.full((len(p), 1), 2.0)]).astype("f4")
            c[np.unique(i[op:]), 2] = al
        else:
            p, n, c, i = esc.esculpir(arcilla)
        i = i.ravel()
        if not (torcer or afilar or doblar):
            return p[i], n[i], c[i]
        mn, mx = p.min(0), p.max(0)   # las deformaciones piensan en una altura de 1
        alto = max(1e-6, mx[1] - mn[1])
        q = deformar(((p - (mn + mx) / 2) / alto)[None].astype(float), torcer, afilar, doblar)[0] * alto + (mn + mx) / 2
        t, c = q[i].reshape(-1, 3, 3), c[i].reshape(-1, 3, 4)
    else:
        t = letras(texto) if forma == "Texto" else FORMAS[forma]()
        if torcer or afilar or doblar:
            t = deformar(t, torcer, afilar, doblar)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    largo = np.linalg.norm(n, axis=1)
    t, n = t[largo > 1e-12], n[largo > 1e-12]
    if c is not None:
        c = c[largo > 1e-12]
    if np.einsum("ij,ij->i", t[:, 0], n).sum() < 0:   # volumen negativo: del revés
        t, n = t[:, ::-1], -n
        c = c[:, ::-1] if c is not None else None
    p = t.reshape(-1, 3)
    cara = np.repeat(n, 3, 0)
    unit = cara / np.linalg.norm(cara, axis=1, keepdims=True)
    # Suaviza las caras vecinas que forman menos de 42 grados.
    _, inv = np.unique(np.round(p * 1e4).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    if c is not None:   # escultura: todo suave, sin mirar ángulos (mucho más rápido)
        nor = np.stack([np.bincount(inv, cara[:, k]) for k in range(3)], 1)[inv]
    else:
        orden = np.argsort(inv, kind="stable")
        nor = np.empty_like(p)
        for g in np.split(orden, np.flatnonzero(np.diff(inv[orden])) + 1):
            nor[g] = (unit[g] @ unit[g].T > .743) @ cara[g]
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    return p.astype("f4"), nor.astype("f4"), (c.reshape(-1, 4) if c is not None else np.zeros((len(p), 4))).astype("f4")


FUNDIDAS = {}   # mallas de cosas quietas juntadas en una sola, para dibujarlas de una vez


def juntar(objs):
    """Junta en pocas mallas las cosas lisas que no se van a mover. Devuelve lo que hay que dibujar en su lugar."""
    FUNDIDAS.clear()
    montones, resto = {}, []
    for o in objs:
        if o["tex"] or o["cara"] or o["alfa"] < .99 or o["forma"] == "Personaje" or np.prod(o["tam"]) == 0:
            resto.append(o)
        else:
            montones.setdefault((o["rugoso"], o["metal"], o["luz"]), []).append(o)
    for i, g in enumerate(montones.values()):
        if len(g) < 3:
            resto += g
            continue
        ps, ns, cs = [], [], []
        for o in g:
            p, n, c = malla_de(o)
            m = matriz(o)
            q, k = p @ m[:3, :3].T + m[:3, 3], n @ np.linalg.inv(m[:3, :3])
            k /= np.maximum(np.linalg.norm(k, axis=1, keepdims=True), 1e-9)
            c = np.hstack([lineal(o["color"]) * (1 - c[:, 3:]) + c[:, :3] * c[:, 3:], np.ones((len(p), 1))])
            if np.linalg.det(m[:3, :3]) < 0:   # reflejada: los triángulos van al revés
                q, k, c = (x.reshape(-1, 3, x.shape[1])[:, ::-1].reshape(-1, x.shape[1]) for x in (q, k, c))
            ps.append(q), ns.append(k), cs.append(c)
        nombre = f"{i}-{id(g)}"
        FUNDIDAS[nombre] = tuple(np.concatenate(x).astype("f4") for x in (ps, ns, cs))
        resto.append({**g[0], "id": -1 - i, "forma": "Fundida", "texto": nombre, "color": "#ffffff", "pos": [0, 0, 0], "rot": [0, 0, 0], "tam": [1, 1, 1], "torcer": 0, "afilar": 0, "doblar": 0, "arcilla": "", "claves": [], "grupo": 0})
    return resto


def malla_de(o):
    return malla(*clave(o))


@lru_cache(4000)
def _caja(clave, pos, rot, tam):
    m = _matriz(pos, rot, tam)
    q = malla(*clave)[0] @ m[:3, :3].T + m[:3, 3]
    return q.min(0), q.max(0)


def clave(o):
    texto = o.get("texto", "")
    if o["forma"] == "Personaje":
        v = huesos.AHORA.ve(o)
        texto = texto.split("|")[0] + "|" + v["ficha"] if v else "|".join(texto.split("|")[:2])   # la cara es textura, no cambia la malla
    return o["forma"], texto, o["torcer"], o["afilar"], o["doblar"], o.get("arcilla", "")


def texto_cara(o):
    """'Nombre|Pose|Cara' con la cara que toca en este momento."""
    v = huesos.AHORA.ve(o)
    return f"{o['texto'].split('|')[0]}|Parada|{v['cara']}" if v else o["texto"]


def esquinas(o):
    """Las ocho esquinas de la caja de una cosa, en sus propias medidas."""
    a, b = _caja(clave(o), (0, 0, 0), (0, 0, 0), (1, 1, 1))
    return np.array([[(a, b)[x][0], (a, b)[y][1], (a, b)[z][2], 1] for x in (0, 1) for y in (0, 1) for z in (0, 1)])


def _tramo(a, b, x):
    return min(1.0, max(0.0, (x - a) / (b - a)))


def desde_abajo(o, m, ojo):
    """Cuánto hay que esconder a un personaje porque la cámara se le mete por debajo: 0 nada, 1 del todo."""
    if o["forma"] != "Personaje" or o["texto"] == per.TELEFONO:
        return 0.0
    v = huesos.AHORA.ve(o)
    i = v["e"].ix["hips"] if v else 0
    c = m[:3, :3] @ (v["pos"][i] if v else np.array([0, .8, 0])) + m[:3, 3]
    eje = m[:3, :3] @ (v["R"][i][:, 1] if v else np.array([0, 1.0, 0]))
    d = np.asarray(ojo, float) - c
    d, eje = d / max(np.linalg.norm(d), 1e-9), eje / max(np.linalg.norm(eje), 1e-9)
    cono = math.degrees(math.acos(max(-1, min(1, -float(d @ eje)))))   # 0: justo por debajo del cuerpo, esté como esté
    sube = math.degrees(math.asin(max(-1, min(1, -float(d[1])))))   # lo que la cámara mira hacia arriba
    return max(_tramo(42, 32, cono), _tramo(28, 38, sube) * _tramo(80, 70, cono))


def en_marcha(lista, mats):
    """Como limites, para [(cosa, matriz)] que se están moviendo: no toca las mallas."""
    a, b = [], []
    quietas = [o for o, _ in lista if o["id"] not in mats or huesos.AHORA.ve(o)]
    if quietas:
        x, y = limites(quietas)
        a.append(x), b.append(y)
    for o, m in lista:
        if o["id"] in mats:
            v = huesos.AHORA.ve(o)
            if v:
                p, q = v["e"].caja(v["pal"])
                e = np.array([[(p, q)[x][0], (p, q)[y][1], (p, q)[z][2], 1] for x in (0, 1) for y in (0, 1) for z in (0, 1)])
            else:
                e = esquinas(o)
            c = e @ m[:3].T
            a.append(c.min(0)), b.append(c.max(0))
    return np.min(a, 0), np.max(b, 0)


def limites(objs):
    """Caja que contiene todos los objetos."""
    if not objs:
        return np.zeros(3), np.ones(3)
    cs = []
    for o in objs:
        v = huesos.AHORA.ve(o)
        if v:   # animado: con la caja de cada hueso, que es mucho más rápido que mover la malla
            a, b = v["e"].caja(v["pal"])
            q = np.array([[(a, b)[x][0], (a, b)[y][1], (a, b)[z][2], 1] for x in (0, 1) for y in (0, 1) for z in (0, 1)]) @ matriz(o)[:3].T
            cs.append((q.min(0), q.max(0)))
        else:
            cs.append(_caja(clave(o), tuple(o["pos"]), tuple(o["rot"]), tuple(o["tam"])))
    return np.min([c[0] for c in cs], 0), np.max([c[1] for c in cs], 0)


def golpe(o, m, origen, direc):
    """Distancia del rayo al objeto, o None."""
    try:
        inv = np.linalg.inv(m)
    except np.linalg.LinAlgError:
        return None
    a, d = (inv @ np.append(origen, 1))[:3], inv[:3, :3] @ direc
    mn, mx = _caja(clave(o), (0, 0, 0), (0, 0, 0), (1, 1, 1))   # descarte rápido con la caja
    q = np.where(np.abs(d) < 1e-9, 1e-9, d)
    t0, t1 = (mn - a) / q, (mx - a) / q
    if np.minimum(t0, t1).max() > np.maximum(t0, t1).min():
        return None
    p = malla_de(o)[0].reshape(-1, 3, 3)
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    h = np.cross(d, e2)
    det = np.einsum("ij,ij->i", e1, h)
    det = np.where(np.abs(det) < 1e-12, np.inf, det)
    s = a - p[:, 0]
    u = np.einsum("ij,ij->i", s, h) / det
    q = np.cross(s, e1)
    v = (q @ d) / det
    t = np.einsum("ij,ij->i", e2, q) / det
    ok = (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-5)
    return float(t[ok].min()) if ok.any() else None


# --------------------------------------------------------------------- OpenGL

V_OBJ = """#version 330 core
layout(location=0) in vec3 aP; layout(location=1) in vec3 aN; layout(location=2) in vec4 aT; layout(location=3) in vec4 aH; layout(location=4) in vec4 aW;
uniform vec4 uB[600]; uniform int uPiel; uniform mat4 uM, uVP; uniform mat3 uN; uniform vec3 uTam; uniform vec2 uBorde; uniform float uLejos; uniform vec3 uHondo;
out vec3 P, N, L, LN, LP; out vec4 T;
void main(){ vec3 p=aP, n=aN;
  if(uPiel==1){ vec4 a=vec4(0),b=a,c=a; for(int i=0;i<4;i++){ int k=int(aH[i]+.5)*3; a+=uB[k]*aW[i]; b+=uB[k+1]*aW[i]; c+=uB[k+2]*aW[i]; }
    vec4 q=vec4(aP,1); p=vec3(dot(a,q),dot(b,q),dot(c,q)); n=vec3(dot(a.xyz,aN),dot(b.xyz,aN),dot(c.xyz,aN)); }
  n=dot(n,n)>1e-12?normalize(n):vec3(0,1,0); // una normal nula sale negra y con halo en algunas gráficas
  vec4 w=uM*vec4(p,1); P=w.xyz; N=uN*n; L=p*uTam; LN=n; LP=p; T=aT; gl_Position=uVP*w;
  if(uBorde.x>0){ vec2 d=(mat3(uVP)*normalize(N)).xy; gl_Position.xy+=d/max(length(d),1e-4)*uBorde*min(gl_Position.w,uLejos);
    gl_Position.z=(uHondo.x+uHondo.y/(gl_Position.w+uHondo.z*min(gl_Position.w,uLejos)))*gl_Position.w; } }"""  # el contorno, un pelo más atrás: no asoma por los pliegues finos

V_PLENO = """#version 330 core
out vec2 uv; void main(){ uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(uv*2-1,1,1); }"""

CIELO = """
uniform vec3 uCielo,uHoriz,uSuelo,uSol,uSolCol; uniform float uFuerza,uEstrellas,uPanoG; uniform sampler2D uPano; uniform int uConPano;
vec3 foto(vec3 c){ c=min(c,vec3(.86)); return (sqrt((.59*c-.03)*(.59*c-.03)+.56*c*(2.51-2.43*c))+.59*c-.03)/(2*(2.51-2.43*c))/.8; } // al revés que el tono final: la foto sale con sus colores
vec3 pano(vec3 d,float l){ return textureLod(uPano,vec2(fract(atan(d.x,d.z)/6.2831853+.5+uPanoG),asin(clamp(d.y,-1,1))/3.1415927+.5),l).rgb; }
vec3 cielo(vec3 d){
  if(uConPano==1) return foto(pano(d,4.));
  vec3 c = d.y>0 ? mix(uHoriz,uCielo,pow(d.y,.55)) : mix(uHoriz,uSuelo,smoothstep(0,.25,-d.y));
  return c*uFuerza;
}"""

F_OBJ = "#version 330 core\n" + CIELO + """
in vec3 P,N,L,LN,LP; in vec4 T; out vec4 C;
uniform sampler2D uCara,uAtlas; uniform vec4 uCaja; uniform int uConCara,uToon;
uniform vec3 uOjo,uCol,uTam; uniform mat4 uLuz; uniform vec4 uLamp[8]; uniform vec3 uLampC[8]; uniform int uLamps; uniform mat3 uN; // uLamp: lámparas, sitio y tamaño
uniform float uRug,uMetal,uEmi,uAlfa,uEsc,uRelieve; uniform int uModo,uPega,uConSuelo; uniform mat3 uEje; uniform vec2 uGira,uMueve;
uniform sampler2D uTex; uniform sampler2DShadow uSom;
const vec2 D[12]=vec2[](vec2(-.33,-.41),vec2(-.84,.07),vec2(-.70,.46),vec2(-.20,.62),vec2(.96,-.19),vec2(.47,-.48),vec2(.52,.77),vec2(.19,-.89),vec2(-.32,-.93),vec2(.0,.1),vec2(.79,.2),vec2(-.45,.1));
vec2 col2(vec2 a){ a-=.5; return vec2(a.x*uGira.x+a.y*uGira.y,a.y*uGira.x-a.x*uGira.y)+.5-uMueve; } // girar y mover el dibujo
vec3 lamparas(vec3 n,vec3 p,int toon){ // las cosas con luz propia alumbran lo de alrededor
  vec3 s=vec3(0);
  for(int i=0;i<uLamps;i++){ vec3 d=uLamp[i].xyz-p; float r=length(d), a=max(r-uLamp[i].w,0), l=max(dot(n,d/max(r,1e-4)),0); if(toon==1) l=smoothstep(.1,.18,l)*.8; s+=uLampC[i]*l/(1+a*a*.9); }
  return s;
}
float sombra(vec3 n){
  vec3 q=(uLuz*vec4(P+n*.02,1)).xyz*.5+.5;
  if(q.z>1||any(lessThan(q.xy,vec2(0)))||any(greaterThan(q.xy,vec2(1)))) return 1;
  float a=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453)*6.283, s=0;
  mat2 r=mat2(cos(a),sin(a),-sin(a),cos(a));
  for(int i=0;i<12;i++) s+=texture(uSom,vec3(q.xy+r*D[i]*.0022,q.z-.0012));
  return s/12;
}
void main(){
  if(uModo==1){ // suelo con cuadrícula
    float dist=length(P-uOjo), s=sombra(vec3(0,1,0));
    vec2 g=abs(fract(P.xz-.5)-.5)/max(fwidth(P.xz),1e-4);
    float raya=(1-min(min(g.x,g.y),1))*uEsc*exp(-dist*.05);
    vec3 b=(uConSuelo>0?texture(uTex,P.xz*uRug*.5).rgb:uSuelo)*(uFuerza*.62+uSolCol*max(uSol.y,0)*.42*s+lamparas(vec3(0,1,0),P,0)*.55);
    b=mix(b,b*.55,raya*.6);
    C=vec4(b,exp(-pow(length(P.xz-uOjo.xz)/max(18,length(uOjo)*3.2),2))); return;
  }
  vec3 n=dot(N,N)>1e-12?normalize(N):vec3(0,1,0), V=normalize(uOjo-P); if(dot(n,V)<0) n=-n;
  vec3 w=pow(abs(dot(LN,LN)>1e-12?normalize(LN):vec3(0,1,0)),vec3(6)); w/=w.x+w.y+w.z;
  vec3 q=L*uEsc+.5;
  vec4 tx=texture(uTex,col2(q.zy)), ty=texture(uTex,col2(q.xz)), tz=texture(uTex,col2(q.xy)), t=tx*w.x+ty*w.y+tz*w.z;
  if(uPega==3) t=texture(uTex,col2(LP.xy*uEsc+.5)); // de frente, como una foto
  else if(uPega>0){ // 1: rodea la forma como un globo terráqueo; 2: como la etiqueta de una lata
    vec3 d=uPega==1?uEje*normalize(LP):LP; float a=atan(d.x,d.z)/6.2831853, b=fract(a);   // dos cortes distintos: se deriva con el que no salta aquí
    float v=uPega==1?asin(clamp(d.y,-1,1))/3.1415927+.5:d.y+.5, r=max(1,floor(uEsc+.5));
    vec2 k=vec2(a+.5,v)*r, dx=vec2(abs(dFdx(a))<abs(dFdx(b))?dFdx(a):dFdx(b),dFdx(v))*r, dy=vec2(abs(dFdy(a))<abs(dFdy(b))?dFdy(a):dFdy(b),dFdy(v))*r;
    if(uPega==2){
      if(abs(normalize(LN).y)>.8){ k=vec2(LP.x,-LP.z)*r+.5; dx=dFdx(k); dy=dFdy(k); } // tapas
      vec2 z=k; k=col2(z); dx=col2(z+dx)-k; dy=col2(z+dy)-k;
    }
    t=textureGrad(uTex,k,dx,dy);
  }
  if(uRelieve>0){ // relieve: pendiente de la altura en cada plano
    vec3 fq=fwidth(q); float e=clamp(max(fq.x,max(fq.y,fq.z)),.004,.05); vec2 u=vec2(e,0), v=vec2(0,e);
    vec3 g=w.x*vec3(0,texture(uTex,col2(q.zy+v)).a-tx.a,texture(uTex,col2(q.zy+u)).a-tx.a)
          +w.y*vec3(texture(uTex,col2(q.xz+u)).a-ty.a,0,texture(uTex,col2(q.xz+v)).a-ty.a)
          +w.z*vec3(texture(uTex,col2(q.xy+u)).a-tz.a,texture(uTex,col2(q.xy+v)).a-tz.a,0);
    g=uN*(g*uTam)/e*uRelieve; n=normalize(n-(g-n*dot(g,n)));
  }
  float alfa=uAlfa; vec3 col=uCol;
  if(T.a>1.5){ vec4 a=texture(uAtlas,T.xy,-.5); col*=a.rgb; alfa*=T.z*a.a; } else col=mix(uCol,T.rgb,T.a); // personaje, o escultura pintada
  col*=t.rgb;
  if(uConCara==1&&LN.z>.08){ vec2 c=(LP.xy-uCaja.xy)/uCaja.zw+.5;
    if(all(greaterThan(c,vec2(0)))&&all(lessThan(c,vec2(1)))){ vec4 f=texture(uCara,c); col=col*(1-f.a)+f.rgb; } }
  vec3 R=reflect(-V,n), H=normalize(V+uSol);
  float nl=max(dot(n,uSol),0), nv=max(dot(n,V),.001), nh=max(dot(n,H),0), vh=max(dot(V,H),0);
  float rg=clamp(uRug,.05,1), a=rg*rg, a2=a*a, k=(rg+1)*(rg+1)/8;
  vec3 F0=mix(vec3(.04),col,uMetal), F=F0+(1-F0)*pow(max(1-vh,0),5);
  float d=nh*nh*(a2-1)+1, D_=a2/(3.1416*d*d);
  vec3 esp=F*D_/(4*(nl*(1-k)+k)*(nv*(1-k)+k));
  float s=nl>0?sombra(normalize(N)):0;
  vec3 luz=(col*(1-uMetal)/3.1416*(1-F)+min(esp,vec3(12)))*nl*s*uSolCol*2.0;
  vec3 amb=mix(uSuelo,mix(uHoriz,uCielo,.45),n.y*.5+.5)*uFuerza*.72;
  float caja=smoothstep(.55,.75,R.y)*smoothstep(.75,.45,abs(R.x-.15)); // ventana de luz para los brillos
  vec3 ref=mix(cielo(R)+caja*uFuerza*1.2,amb,rg*.85);
  vec3 Fa=F0+(max(vec3(1-rg),F0)-F0)*pow(max(1-nv,0),5);
  float ao=mix(1,.55+.45*smoothstep(0,.7,P.y),step(0,P.y)*max(-n.y,0));
  if(uToon==1){ // dibujo: dos tonos, sombra lila y brillo recortado
    float l=smoothstep(.12,.17,nl*mix(1,s,.85)), b=smoothstep(.5,.56,pow(nh,mix(400.,24.,rg)))*(1-rg)*l;
    vec3 amb2=(mix(uHoriz,uCielo,.3)*.55+.35)*uFuerza, tono=uSolCol*.42+amb2*.55;
    float borde=smoothstep(.70,.78,1-nv)*l*.16;
    C=vec4(col*(mix(vec3(.60,.50,.74),vec3(1),l)*tono+lamparas(n,P,1)*.6)+b*.8+borde+col*uEmi*3,mix(alfa,1,b)); return;
  }
  vec3 c=luz+(col*(1-uMetal)*(1-Fa)*amb+ref*Fa)*ao+col*(lamparas(n,P,0)*(1-uMetal*.6)*.6+uEmi*5);
  C=vec4(c, mix(alfa,1,(1-alfa)*max(Fa.r,min(esp.r*nl,1))));
}"""

F_CIELO = "#version 330 core\n" + CIELO + """
in vec2 uv; out vec4 C; uniform mat4 uInv; uniform vec3 uOjo,uFondo; uniform int uLiso; uniform float uAsp;
void main(){
  if(uLiso==1){ C=vec4(uFondo,1); return; }
  if(uConPano==2){ vec2 s=vec2(textureSize(uPano,0)); float a=uAsp*s.y/s.x; C=vec4(foto(texture(uPano,(uv-.5)*(a>1?vec2(1,1/a):vec2(a,1))+.5).rgb),1); return; }
  vec4 p=uInv*vec4(uv*2-1,1,1); vec3 d=normalize(p.xyz/p.w-uOjo);
  if(uConPano==1){ C=vec4(foto(pano(d,0.)),1); return; }
  vec3 c=cielo(d); float s=max(dot(d,uSol),0);
  c+=uSolCol*(pow(s,900.)*6+pow(s,12.)*.06)*(1-uEstrellas*.6);
  if(uEstrellas>0&&d.y>0){ vec3 g=floor(d*150); float h=fract(sin(dot(g,vec3(127.1,311.7,74.7)))*43758.5453);
    c+=step(.9965,h)*smoothstep(.5,.1,length(fract(d*150)-.5))*3*smoothstep(0,.3,d.y); }
  C=vec4(c,1);
}"""

F_NADA = "#version 330 core\nout vec4 C; uniform vec3 uC; void main(){ C=vec4(uC,1); }"

F_BLUR = """#version 330 core
in vec2 uv; out vec4 C; uniform sampler2D uA; uniform vec2 uPaso; uniform float uUmbral;
void main(){ vec3 c=vec3(0); float w[5]=float[](.227,.195,.122,.054,.016);
  for(int i=-4;i<=4;i++){ vec3 t=texture(uA,uv+uPaso*i).rgb; if(!(dot(t,t)<1e9)) t=vec3(0); t=min(t,vec3(8)); c+=max(t-uUmbral,vec3(0))*w[abs(i)]; }
  C=vec4(c,1); }"""

F_FIN = """#version 330 core
in vec2 uv; out vec4 C; uniform sampler2D uA,uB,uSel; uniform vec2 uPx; uniform int uLiso;
vec3 aces(vec3 x){ return clamp(x*(2.51*x+.03)/(x*(2.43*x+.59)+.14),0,1); }
void main(){
  vec3 c=aces((texture(uA,uv).rgb+texture(uB,uv).rgb*.55)*.8);
  c=mix(12.92*c,1.055*pow(max(c,vec3(1e-5)),vec3(1/2.4))-.055,step(.0031308,c));
  float m=texture(uSel,uv).r, o=0;
  for(int i=0;i<12;i++){ float a=i*.5236; o=max(o,texture(uSel,uv+vec2(cos(a),sin(a))*uPx*2.5).r); }
  C=vec4(mix(c,vec3(1,.33,.2),max(o-m,0)),1);
}"""


class Programa:
    def __init__(self, v, f):
        self.id = glCreateProgram()
        for tipo, src in ((GL_VERTEX_SHADER, v), (GL_FRAGMENT_SHADER, f)):
            s = glCreateShader(tipo)
            glShaderSource(s, src)
            glCompileShader(s)
            if not glGetShaderiv(s, GL_COMPILE_STATUS):
                raise RuntimeError(glGetShaderInfoLog(s).decode(errors="replace"))
            glAttachShader(self.id, s)
        glLinkProgram(self.id)
        if not glGetProgramiv(self.id, GL_LINK_STATUS):
            raise RuntimeError(glGetProgramInfoLog(self.id).decode(errors="replace"))
        self.loc, self.tiene = {}, {}   # sitio de cada valor, y el último que se mandó

    def usar(self, **k):
        glUseProgram(self.id)
        self.poner(**k)

    def poner(self, **k):
        for n, v in k.items():
            if n not in self.loc:
                self.loc[n] = glGetUniformLocation(self.id, n)
            u = self.loc[n]
            if isinstance(v, (int, float)):
                if self.tiene.get(n) == v and type(self.tiene[n]) is type(v):   # ya lo sabe: hablar con la gráfica es lo que más tarda
                    continue
                self.tiene[n] = v
                glUniform1i(u, v) if isinstance(v, int) else glUniform1f(u, v)
            else:
                a = np.asarray(v, "f4")
                b = a.tobytes()
                if self.tiene.get(n) == b:
                    continue
                self.tiene[n] = b
                if a.shape == (4, 4):
                    glUniformMatrix4fv(u, 1, GL_TRUE, a)
                elif a.shape == (3, 3):
                    glUniformMatrix3fv(u, 1, GL_TRUE, a)
                else:
                    {2: glUniform2f, 3: glUniform3f, 4: glUniform4f}[len(a)](u, *map(float, a))


def _textura(w, h, interno, formato, tipo, datos=None, filtro=GL_LINEAR):
    t = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, t)
    glTexImage2D(GL_TEXTURE_2D, 0, interno, w, h, 0, formato, tipo, datos)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, filtro)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, filtro)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
    return t


def _fbo(tex, adj=GL_COLOR_ATTACHMENT0):
    f = glGenFramebuffers(1)
    glBindFramebuffer(GL_FRAMEBUFFER, f)
    glFramebufferTexture2D(GL_FRAMEBUFFER, adj, GL_TEXTURE_2D, tex, 0)
    return f


class Lienzo:
    """Texturas intermedias para un tamaño de imagen."""

    def __init__(self, w, h):
        self.w, self.h, self.bw, self.bh = w, h, max(1, w // 4), max(1, h // 4)
        self.rb = glGenRenderbuffers(2)
        self.ms = glGenFramebuffers(1)
        glBindFramebuffer(GL_FRAMEBUFFER, self.ms)
        for r, f, a in ((self.rb[0], GL_RGBA16F, GL_COLOR_ATTACHMENT0), (self.rb[1], GL_DEPTH_COMPONENT24, GL_DEPTH_ATTACHMENT)):
            glBindRenderbuffer(GL_RENDERBUFFER, r)
            glRenderbufferStorageMultisample(GL_RENDERBUFFER, 4, f, w, h)
            glFramebufferRenderbuffer(GL_FRAMEBUFFER, a, GL_RENDERBUFFER, r)
        self.tex = [_textura(w, h, GL_RGBA16F, GL_RGBA, GL_FLOAT), _textura(w, h, GL_R8, GL_RED, GL_UNSIGNED_BYTE),
                    _textura(self.bw, self.bh, GL_RGBA16F, GL_RGBA, GL_FLOAT), _textura(self.bw, self.bh, GL_RGBA16F, GL_RGBA, GL_FLOAT)]
        self.fbo = [_fbo(t) for t in self.tex]

    def borrar(self):
        glDeleteFramebuffers(5, [int(self.ms)] + [int(f) for f in self.fbo])
        glDeleteTextures(4, [int(t) for t in self.tex])
        glDeleteRenderbuffers(2, self.rb)


class Motor:
    SOM = 2048

    def __init__(self):
        self.obj, self.cielo = Programa(V_OBJ, F_OBJ), Programa(V_PLENO, F_CIELO)
        self.nada, self.prog_micro = Programa(V_OBJ, F_NADA), None
        self.blur, self.fin = Programa(V_PLENO, F_BLUR), Programa(V_PLENO, F_FIN)
        self.vacio = glGenVertexArrays(1)
        self.vaos, self.pieles, self.texs, self.medias, self.lienzo = {}, {}, {}, {}, None
        self.blanca = _textura(1, 1, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE, np.full(4, 255, "u1"))
        self.somtex = _textura(self.SOM, self.SOM, GL_DEPTH_COMPONENT24, GL_DEPTH_COMPONENT, GL_FLOAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_MODE, GL_COMPARE_REF_TO_TEXTURE)
        self.somfbo = _fbo(self.somtex, GL_DEPTH_ATTACHMENT)
        glDrawBuffer(GL_NONE)
        glReadBuffer(GL_NONE)
        self.suelo = self._vao(np.array([[-1, 0, -1], [-1, 0, 1], [1, 0, 1], [-1, 0, -1], [1, 0, 1], [1, 0, -1]], "f4"),
                               np.tile(np.array([0, 1, 0], "f4"), (6, 1)))

    def _vao(self, p, n, c=None):
        d = np.hstack([p, n, np.zeros((len(p), 4)) if c is None else c]).astype("f4")
        vao, vbo = glGenVertexArrays(1), glGenBuffers(1)
        glBindVertexArray(vao)
        glBindBuffer(GL_ARRAY_BUFFER, vbo)
        glBufferData(GL_ARRAY_BUFFER, d.nbytes, d, GL_STATIC_DRAW)
        for i, k in ((0, 3), (1, 3), (2, 4)):
            glEnableVertexAttribArray(i)
            glVertexAttribPointer(i, k, GL_FLOAT, GL_FALSE, 40, ctypes.c_void_p(12 * i))
        opacos = len(p) if c is None or not (c[:, 3] > 1.5).any() else int((c[:, 2] > .99).sum())
        return vao, vbo, len(p), opacos

    def _piel(self, n):
        """Malla con huesos en la gráfica: se sube una vez y luego solo cambian los huesos."""
        if n not in self.pieles:
            s = per.piel(n)
            d = np.hstack([s["pos"], s["nor"], s["uv"], s["alfa"][:, None], np.full((len(s["pos"]), 1), 2.0), s["hueso"], s["peso"]]).astype("f4")
            vao, vbo, ebo = glGenVertexArrays(1), glGenBuffers(1), glGenBuffers(1)
            glBindVertexArray(vao)
            glBindBuffer(GL_ARRAY_BUFFER, vbo)
            glBufferData(GL_ARRAY_BUFFER, d.nbytes, d, GL_STATIC_DRAW)
            for i, (k, en) in enumerate(((3, 0), (3, 12), (4, 24), (4, 40), (4, 56))):
                glEnableVertexAttribArray(i)
                glVertexAttribPointer(i, k, GL_FLOAT, GL_FALSE, 72, ctypes.c_void_p(en))
            glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, ebo)
            glBufferData(GL_ELEMENT_ARRAY_BUFFER, s["tri"].nbytes, s["tri"], GL_STATIC_DRAW)
            self.pieles[n] = vao, s["tramos"]
        return self.pieles[n]

    def subir_textura(self, nombre, rgba):
        if nombre in self.texs:
            glDeleteTextures(1, [int(self.texs[nombre])])
        h, w = rgba.shape[:2]
        t = _textura(w, h, GL_SRGB8_ALPHA8, GL_RGBA, GL_UNSIGNED_BYTE, np.ascontiguousarray(rgba))
        glGenerateMipmap(GL_TEXTURE_2D)
        for k, v in ((GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR), (GL_TEXTURE_WRAP_S, GL_REPEAT), (GL_TEXTURE_WRAP_T, GL_REPEAT)):
            glTexParameteri(GL_TEXTURE_2D, k, v)
        self.texs[nombre] = t
        self.medias[nombre] = ((rgba[::16, ::16, :3] / 255) ** 2.2).mean((0, 1))   # color medio, para el zoom a los átomos

    def _malla(self, o):
        k = clave(o)
        if k not in self.vaos:
            grandes = sum(x[0] == "Personaje" for x in self.vaos)
            if len(self.vaos) > 300 or grandes > 24:   # las deformaciones generan muchas mallas de paso
                for v, b, *_ in self.vaos.values():
                    glDeleteVertexArrays(1, [int(v)])
                    glDeleteBuffers(1, [int(b)])
                self.vaos.clear()
            self.vaos[k] = self._vao(*malla(*k))
        return self.vaos[k]

    def olvida(self, n):
        """Suelta lo que hay en la gráfica de ese personaje."""
        self.pieles.pop(n, None)
        for k in [k for k in self.vaos if k[0] == "Personaje"]:
            v, b, *_ = self.vaos.pop(k)
            glDeleteVertexArrays(1, [int(v)])
            glDeleteBuffers(1, [int(b)])
        for k in [k for k in self.texs if k.startswith(f"personaje:{n}|")]:
            glDeleteTextures(1, [int(self.texs.pop(k))])

    def _atlas(self, texto):
        """Textura del personaje con su cara; se sube la primera vez que hace falta."""
        k = per.clave_textura(texto)
        if k not in self.texs:
            viejas = [n for n in self.texs if n.startswith("personaje:")]
            if len(viejas) > 15:
                for n in viejas:
                    glDeleteTextures(1, [int(self.texs.pop(n))])
            glActiveTexture(GL_TEXTURE3)   # sin pisar las que ya están puestas
            self.subir_textura(k, per.textura(k))
            glTexParameterf(GL_TEXTURE_2D, 0x84FE, 8.0)   # filtrado anisótropo: franjas y dibujos nítidos aunque estén de lado
            glActiveTexture(GL_TEXTURE0)
        return self.texs[k]

    def _dibuja(self, prog, o, m):
        v = huesos.AHORA.ve(o)
        if v and not (o["torcer"] or o["afilar"] or o["doblar"]):
            vao, (op, nt, claro) = self._piel(o["texto"].split("|")[0])
            prog.poner(uM=m, uPiel=1)
            if "uB" not in prog.loc:
                prog.loc["uB"] = glGetUniformLocation(prog.id, "uB")
            b = v["pal"].reshape(-1, 4).astype("f4")
            glUniform4fv(prog.loc["uB"], len(b), b)
            glBindVertexArray(vao)
            glDrawElements(GL_TRIANGLES, 3 * (op + nt * v["tel"]), GL_UNSIGNED_INT, None)
            if claro and prog is not self.nada:
                glDrawElements(GL_TRIANGLES, 3 * claro, GL_UNSIGNED_INT, ctypes.c_void_p(12 * (op + nt)))
            prog.poner(uPiel=0)
            return
        vao, _, n, opacos = self._malla(o)
        n = opacos if prog is self.nada else n
        prog.poner(uM=m)
        glBindVertexArray(vao)
        glDrawArrays(GL_TRIANGLES, 0, n)

    def dibujar(self, objs, cam, amb, w, h, destino, sel=(), suelo=True, rejilla=True, mats=None, fondo=None, dibujo=False):
        """Dibuja la escena en el framebuffer 'destino'."""
        if not self.lienzo or (self.lienzo.w, self.lienzo.h) != (w, h):
            if self.lienzo:
                self.lienzo.borrar()
            self.lienzo = Lienzo(w, h)
        huesos.AHORA.escena(objs, mats)
        lz = self.lienzo
        lista = [(o, mats[o["id"]] if mats and o["id"] in mats else matriz(o)) for o in objs if not o.get("oculto")]
        ojo, self.escondidos, todos, lista = cam.ojo(), set(), lista, []
        for o, m in todos:   # visto desde abajo, un personaje se desvanece
            k = desde_abajo(o, m, ojo)
            if k >= .99:
                self.escondidos.add(o["id"])
            else:
                lista.append(({**o, "alfa": o["alfa"] * (1 - k) * .98, "velo": True} if k > 0 else o, m))
        glDisable(GL_BLEND)
        glDisable(GL_CULL_FACE)
        glDisable(GL_SCISSOR_TEST)
        glDisable(GL_STENCIL_TEST)
        glColorMask(True, True, True, True)
        glDepthMask(True)
        glEnable(GL_DEPTH_TEST)
        glDepthFunc(GL_LEQUAL)
        # 1. Sombras
        sol = np.array(amb["sol"], float)
        sol /= np.linalg.norm(sol)
        if lista:
            mn, mx = en_marcha(lista, mats) if mats else limites([o for o, _ in lista])
            aire = (mx - mn) * .02 + .05
            mn, mx = mn - aire, mx + aire
        else:
            mn, mx = -np.ones(3), np.ones(3)
        centro, radio = (mn + mx) / 2, max(1.5, float(np.linalg.norm(mx - mn)) / 2)
        orto = np.diag([1 / radio, 1 / radio, -1 / (2 * radio), 1.0])
        orto[2, 3] = -1
        luz = orto @ mirar(centro + sol * 2 * radio, centro, (0, 1, 0) if abs(sol[1]) < .99 else (1, 0, 0))
        glBindFramebuffer(GL_FRAMEBUFFER, self.somfbo)
        glViewport(0, 0, self.SOM, self.SOM)
        glClear(GL_DEPTH_BUFFER_BIT)
        self.nada.usar(uVP=luz, uBorde=[0, 0], uC=[1, 1, 1])
        for o, m in lista:
            if o["alfa"] > .5 and o["luz"] < .5:
                self._dibuja(self.nada, o, m)
        # 2. Escena
        vp = cam.vp(w / h)
        glBindFramebuffer(GL_FRAMEBUFFER, lz.ms)
        glViewport(0, 0, w, h)
        glClearColor(0, 0, 0, 1)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        cie = dict(uCielo=lineal(amb["cielo"]), uHoriz=lineal(amb["horizonte"]), uSuelo=lineal(amb["suelo"]), uSol=sol,
                   uSolCol=lineal(amb["luz"]) * amb["fsol"], uFuerza=float(amb["fuerza"]), uEstrellas=float(amb.get("estrellas", 0)),
                   uPano=4, uConPano=int(amb.get("pano_modo", 0)), uPanoG=float(amb.get("pano_giro", 0)))
        glActiveTexture(GL_TEXTURE4)
        glBindTexture(GL_TEXTURE_2D, self.texs.get(amb.get("pano"), self.blanca))
        glActiveTexture(GL_TEXTURE0)
        glDisable(GL_DEPTH_TEST)
        glBindVertexArray(self.vacio)
        self.cielo.usar(uInv=np.linalg.inv(vp), uOjo=ojo, uLiso=int(fondo is not None), uFondo=lineal(fondo or "#ffffff"), uAsp=w / h, **cie)
        glDrawArrays(GL_TRIANGLES, 0, 3)
        glEnable(GL_DEPTH_TEST)
        glActiveTexture(GL_TEXTURE1)
        glBindTexture(GL_TEXTURE_2D, self.somtex)
        glActiveTexture(GL_TEXTURE0)
        self.obj.usar(uVP=vp, uOjo=ojo, uLuz=luz, uTex=0, uSom=1, uCara=2, uAtlas=3, uBorde=[0, 0], uToon=int(dibujo), uModo=0, **cie)
        self._lamparas([(o, m) for o, m in lista if o["luz"] > .05 and o["forma"] != "Personaje"] if amb.get("lamparas") else [], cam.centro)
        lista = self._a_la_vista(lista, vp)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        for o, m in (x for x in lista if x[0]["alfa"] >= .99):
            self._pinta(o, m)
        if dibujo:   # contorno: la misma malla, un poco hinchada y del revés
            glEnable(GL_CULL_FACE)
            glCullFace(GL_FRONT)
            f = float(vp[2, :3] @ vp[3, :3] / (vp[3, :3] @ vp[3, :3]))   # cómo se convierte la distancia en profundidad
            self.nada.usar(uVP=vp, uBorde=[4.4 / max(w, 700), 4.4 / max(w, 700) * w / h], uLejos=5.0, uHondo=[f, float(vp[2, 3] - f * vp[3, 3]), .005], uC=[.022, .010, .026])
            for o, m in lista:
                if o["alfa"] >= .99 and o["luz"] < .7:
                    glFrontFace(GL_CCW if np.linalg.det(m[:3, :3]) > 0 else GL_CW)
                    self.nada.poner(uN=np.linalg.inv(m[:3, :3]).T)
                    self._dibuja(self.nada, o, m)
            glCullFace(GL_BACK)
            glDisable(GL_CULL_FACE)
            self.obj.usar()
        if suelo and ojo[1] > 0:
            tam = cam.dist * 4 + 120
            m = np.diag([tam, 1, tam, 1.0])
            m[:3, 3] = [ojo[0], 0, ojo[2]]
            self.obj.poner(uModo=1, uM=m, uN=np.eye(3), uTam=[1, 1, 1], uConCara=0, uEsc=float(rejilla), uConSuelo=int(amb.get("suelo_tex") in self.texs), uRug=float(amb.get("suelo_k", 1)))
            glBindTexture(GL_TEXTURE_2D, self.texs.get(amb.get("suelo_tex"), self.blanca))
            glEnable(GL_POLYGON_OFFSET_FILL)
            glPolygonOffset(1, 1)
            glBindVertexArray(self.suelo[0])
            glDrawArrays(GL_TRIANGLES, 0, 6)
            glDisable(GL_POLYGON_OFFSET_FILL)
            self.obj.poner(uModo=0)
        glDepthMask(False)
        for o, m in sorted((x for x in lista if x[0]["alfa"] < .99), key=lambda x: -np.linalg.norm(x[1][:3, 3] - ojo)):
            if o.get("velo"):   # primero solo la profundidad: así, al desvanecerse, no se ve lo que hay debajo de la ropa
                glDepthMask(True)
                glColorMask(False, False, False, False)
                self.nada.usar(uVP=vp, uBorde=[0, 0], uC=[1, 1, 1])
                self._dibuja(self.nada, o, m)
                glColorMask(True, True, True, True)
                glDepthMask(False)
                self.obj.usar()
            self._pinta(o, m)
        glDepthMask(True)
        glDisable(GL_BLEND)
        glDisable(GL_DEPTH_TEST)
        # 3. Resolver, contorno de selección, resplandor y tono final
        glBindFramebuffer(GL_READ_FRAMEBUFFER, lz.ms)
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, lz.fbo[0])
        glBlitFramebuffer(0, 0, w, h, 0, 0, w, h, GL_COLOR_BUFFER_BIT, GL_NEAREST)
        glBindFramebuffer(GL_FRAMEBUFFER, lz.fbo[1])
        glClear(GL_COLOR_BUFFER_BIT)
        self.nada.usar(uVP=vp, uBorde=[0, 0], uC=[1, 1, 1])
        for o, m in lista:
            if o["id"] in sel:
                self._dibuja(self.nada, o, m)
        glBindVertexArray(self.vacio)
        glViewport(0, 0, lz.bw, lz.bh)
        self.blur.usar(uA=0)
        for i in range(4):
            glBindFramebuffer(GL_FRAMEBUFFER, lz.fbo[2 + i % 2])
            glBindTexture(GL_TEXTURE_2D, lz.tex[0] if i == 0 else lz.tex[3 - i % 2])
            e = 1.0 if i < 2 else 2.2
            self.blur.poner(uPaso=[e / lz.bw, 0] if i % 2 == 0 else [0, e / lz.bh], uUmbral=1.1 if i == 0 else 0.0)
            glDrawArrays(GL_TRIANGLES, 0, 3)
        glBindFramebuffer(GL_FRAMEBUFFER, destino)
        glViewport(0, 0, w, h)
        for i, t in ((1, lz.tex[3]), (2, lz.tex[1]), (0, lz.tex[0])):
            glActiveTexture(GL_TEXTURE0 + i)
            glBindTexture(GL_TEXTURE_2D, t)
        self.fin.usar(uA=0, uB=1, uSel=2, uPx=[1 / w, 1 / h])
        glDrawArrays(GL_TRIANGLES, 0, 3)
        for i in (2, 1, 0):
            glActiveTexture(GL_TEXTURE0 + i)
            glBindTexture(GL_TEXTURE_2D, 0)
        glBindVertexArray(0)
        glUseProgram(0)

    def _a_la_vista(self, lista, vp):
        """Quita lo que cae entero fuera de la pantalla."""
        if len(lista) < 12:
            return lista
        c = np.empty((len(lista), 4))
        for i, (o, m) in enumerate(lista):
            if huesos.AHORA.ve(o):
                c[i] = 0, 0, 0, 1e9
                continue
            mn, mx = _caja(clave(o), (0, 0, 0), (0, 0, 0), (1, 1, 1))
            q = (mn + mx) / 2
            c[i, :3] = m[:3, :3] @ q + m[:3, 3]
            c[i, 3] = math.sqrt(float(((mx - mn) ** 2).sum()) * float((m[:3, :3] ** 2).sum(0).max())) / 2 * 1.05
        p = np.array([vp[3] + vp[0], vp[3] - vp[0], vp[3] + vp[1], vp[3] - vp[1], vp[3]])
        p /= np.linalg.norm(p[:, :3], axis=1, keepdims=True)
        d = c[:, :3] @ p[:, :3].T + p[:, 3]
        return [x for x, si in zip(lista, (d > -c[:, 3:]).all(1)) if si]

    def _lamparas(self, cosas, centro):
        """Las ocho cosas con luz propia más cercanas a lo que se mira."""
        r = []
        for o, m in cosas:
            mn, mx = _caja(clave(o), (0, 0, 0), (0, 0, 0), (1, 1, 1))
            c, t = (m @ np.append((mn + mx) / 2, 1))[:3], float(np.linalg.norm((mx - mn) * np.linalg.norm(m[:3, :3], axis=0))) / 3.5
            r.append((float(np.linalg.norm(c - centro)), [*c, t], lineal(o["color"]) * o["luz"] * min(6, 1.2 + 2.2 * t) * 1.6))
        r = sorted(r, key=lambda x: x[0])[:8]
        self.obj.poner(uLamps=len(r))
        for nombre, k, n, f in (("uLamp", 1, 4, glUniform4fv), ("uLampC", 2, 3, glUniform3fv)):
            if nombre not in self.obj.loc:
                self.obj.loc[nombre] = glGetUniformLocation(self.obj.id, nombre)
            if r:
                f(self.obj.loc[nombre], len(r), np.array([x[k] for x in r], "f4").reshape(-1, n))

    def cambia_cara(self, clave, esquina):
        """Repinta solo la cara de un personaje que ya está en la gráfica."""
        glActiveTexture(GL_TEXTURE3)
        glBindTexture(GL_TEXTURE_2D, self.texs[clave])
        h, w = esquina.shape[:2]
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, np.ascontiguousarray(esquina))
        glGenerateMipmap(GL_TEXTURE_2D)
        glActiveTexture(GL_TEXTURE0)

    def olvida_cara(self, n):
        for k in [k for k in self.texs if k.startswith("personaje:") and k.endswith("|" + n)]:
            glDeleteTextures(1, [int(self.texs.pop(k))])

    def _pinta(self, o, m):
        try:
            n = np.linalg.inv(m[:3, :3]).T
        except np.linalg.LinAlgError:
            return
        tex = self.texs.get(o["tex"])
        glBindTexture(GL_TEXTURE_2D, tex if tex is not None else self.blanca)
        cara = self.texs.get("cara:" + o["cara"]) if o.get("cara") else None
        if cara is not None:
            glActiveTexture(GL_TEXTURE2)
            glBindTexture(GL_TEXTURE_2D, cara)
            glActiveTexture(GL_TEXTURE0)
            self.obj.poner(uCaja=o["caja"])
        if o["forma"] == "Personaje":
            atlas = self._atlas(texto_cara(o))
            glActiveTexture(GL_TEXTURE3)
            glBindTexture(GL_TEXTURE_2D, atlas)
            glActiveTexture(GL_TEXTURE0)
        self.obj.poner(uConCara=int(cara is not None), uN=n, uTam=np.linalg.norm(m[:3, :3], axis=0), uCol=lineal(o["color"]), uRug=float(o["rugoso"]), uMetal=float(o["metal"]),
                       uEmi=float(o["luz"]), uAlfa=float(o["alfa"]), uEsc=float(o["escala"]), uRelieve=.018 * float(o.get("relieve", 1)) if tex is not None and not pegado(o) else 0.0, uPega=pegado(o), uEje=eje_globo(o),
                       uGira=[math.cos(math.radians(o["tg"])), math.sin(math.radians(o["tg"]))], uMueve=[float(o["tx"]), float(o["ty"])])
        if o["alfa"] < .99:   # sin caras traseras: lo transparente queda limpio
            glEnable(GL_CULL_FACE)
            glFrontFace(GL_CCW if np.linalg.det(m[:3, :3]) > 0 else GL_CW)
        self._dibuja(self.obj, o, m)
        glDisable(GL_CULL_FACE)

    def micro(self, destino, w, h, z, t, o, giro):
        """Encima de la escena: el interior de la pieza 'o' a 'z' etapas de zoom."""
        if self.prog_micro is None:
            self.prog_micro = Programa(V_PLENO, micro.F_MICRO)
        e, metal, vivo = micro.de_que(o)
        c = lineal(o["color"]) * self.medias.get(o["tex"], 1.0)
        if o["forma"] == "Personaje":
            c = lineal("#f0b9a0")
        glBindFramebuffer(GL_FRAMEBUFFER, destino)
        glViewport(0, 0, w, h)
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glBindVertexArray(self.vacio)
        self.prog_micro.usar(uRes=[w, h], uZ=float(z), uT=float(t), uCol=c, uAtomo=lineal(e[4]), uR=giro, uMetal=int(metal), uVivo=int(vivo), uP=int(e[2]), uN2=int(e[3]))
        glDrawArrays(GL_TRIANGLES, 0, 3)
        glDisable(GL_BLEND)
        glBindVertexArray(0)
        glUseProgram(0)

    def foto(self, objs, cam, amb, w, h, micro=None, **k):
        """Devuelve la escena como QImage."""
        t = _textura(w, h, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE)
        f = _fbo(t)
        self.dibujar(objs, cam, amb, w, h, f, **k)
        if micro:
            self.micro(f, w, h, *micro)
        glBindFramebuffer(GL_FRAMEBUFFER, f)
        glPixelStorei(GL_PACK_ALIGNMENT, 1)
        d = bytes(glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE))
        glDeleteFramebuffers(1, [int(f)])
        glDeleteTextures(1, [int(t)])
        return QImage(d, w, h, w * 4, QImage.Format_RGBX8888).flipped().copy()


# ---------------------------------------------------------------- exportación


def png(rgba, con_alfa=False):
    a = np.ascontiguousarray(rgba).copy()
    if con_alfa:   # las caras se guardan premultiplicadas; el PNG no
        a[..., :3] = np.minimum(255, a[..., :3] * 255.0 / np.maximum(a[..., 3:], 1))
    else:
        a[..., 3] = 255
    h, w = a.shape[:2]
    datos = QByteArray()
    b = QBuffer(datos)
    b.open(QIODevice.WriteOnly)
    QImage(a.tobytes(), w, h, w * 4, QImage.Format_RGBA8888).save(b, "PNG")
    b.close()
    return bytes(datos)


def en_mundo(o):
    p, n, c = malla_de(o)
    m = matriz(o)
    q = p @ m[:3, :3].T + m[:3, 3]
    k = n @ np.linalg.inv(m[:3, :3])
    k /= np.maximum(np.linalg.norm(k, axis=1, keepdims=True), 1e-12)
    if np.linalg.det(m[:3, :3]) < 0:   # espejo: hay que invertir los triángulos
        q, k, c = (x.reshape(-1, 3, x.shape[1])[:, ::-1].reshape(-1, x.shape[1]) for x in (q, k, c))
    return q.astype("<f4"), k.astype("<f4"), c.astype("<f4")


PROPIAS = set()   # imágenes que ha puesto el usuario
PEGAR = ("Automático", "Por los lados", "Envolver (planeta)", "Enrollar (lata)", "De frente (foto)")


def pegado(o):
    """Cómo va la textura: 0 por los lados, 1 envuelta, 2 enrollada, 3 de frente."""
    i = PEGAR.index(o["pega"])
    return i - 1 if i else int(o["forma"] == "Esfera" and o["tex"] in PROPIAS)


def eje_globo(o):
    """De la esfera a la imagen: lo contrario de rodarla (X), cabecearla (Y) e inclinarla (giro)."""
    return (rotacion((0, 0, o["tg"])) @ rotacion((-180 * o["ty"], 0, 0)) @ rotacion((0, 360 * o["tx"], 0))).T


def uvs(o):
    """Dónde cae la textura en cada vértice; lo mismo que hace F_OBJ, para exportar."""
    p, modo = malla_de(o)[0].reshape(-1, 3, 3).astype(float), pegado(o)
    cara = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    if modo == 0:   # cada triángulo usa el plano al que mira
        q = p * np.abs(o["tam"]) * o["escala"] + .5
        uv = np.take_along_axis(q, np.array([[2, 1], [0, 2], [0, 1]])[np.abs(cara).argmax(1)][:, None, :].repeat(3, 1), 2)
    elif modo == 3:
        uv = p[..., :2] * o["escala"] + .5
    else:   # que ningún triángulo cruce la imagen entera en la costura ni en los polos
        d = p / np.maximum(np.linalg.norm(p, axis=2, keepdims=True), 1e-9) @ eje_globo(o).T if modo == 1 else p
        u = np.arctan2(d[..., 0], d[..., 2]) / (2 * math.pi) + .5
        polo = np.hypot(d[..., 0], d[..., 2]) < 1e-4
        a, b = np.where(polo, -9, u).max(1, keepdims=True), np.where(polo, 9, u).min(1, keepdims=True)
        u = np.where((a - b > .5) & (u < .5), u + 1, u)
        u = np.where(polo, (np.where(polo, 0, u).sum(1) / np.maximum((~polo).sum(1), 1))[:, None], u)
        r = max(1, math.floor(o["escala"] + .5))
        uv = np.stack([u, np.arcsin(np.clip(d[..., 1], -1, 1)) / math.pi + .5 if modo == 1 else d[..., 1] + .5], 2) * r
        if modo == 2:
            tapa = np.abs(cara[:, 1]) > .8 * np.maximum(np.linalg.norm(cara, axis=1), 1e-12)
            uv = np.where(tapa[:, None, None], np.stack([p[..., 0], -p[..., 2]], 2) * r + .5, uv)
    if modo != 1:
        c, s = math.cos(math.radians(o["tg"])), math.sin(math.radians(o["tg"]))
        uv = (uv - .5) @ np.array([[c, -s], [s, c]]) + .5 - (o["tx"], o["ty"])
    return (uv[:, ::-1] if np.prod(o["tam"]) < 0 else uv).reshape(-1, 2).astype("<f4")


def exportar_stl(objs, ruta):
    """STL binario con Z hacia arriba, 1 unidad = 10 mm."""
    t = np.concatenate([en_mundo(o)[0] for o in objs]).reshape(-1, 3, 3) * 10
    t = np.stack([t[..., 0], -t[..., 2], t[..., 1]], 2)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    r = np.zeros(len(t), [("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    r["n"], r["v"] = n, t
    with open(ruta, "wb") as f:
        f.write(b"Dopple".ljust(80) + struct.pack("<I", len(t)) + r.tobytes())


def exportar_obj(objs, ruta):
    mtl = ruta.rsplit(".", 1)[0] + ".mtl"
    nombre = mtl.replace("\\", "/").rsplit("/", 1)[-1]
    with open(ruta, "w", encoding="utf-8") as f, open(mtl, "w", encoding="utf-8") as g:
        f.write(f"# Dopple\nmtllib {nombre}\n")
        i = 1
        for k, o in enumerate(objs):
            p, n, pin = en_mundo(o)
            c = [int(o["color"][j:j + 2], 16) / 255 for j in (1, 3, 5)]
            g.write(f"newmtl m{k}\nKd {c[0]:.4f} {c[1]:.4f} {c[2]:.4f}\nd {o['alfa']}\nPr {o['rugoso']}\nPm {o['metal']}\n")
            f.write(f"o {o['nombre'].replace(' ', '_')}_{k}\nusemtl m{k}\n")
            if o["forma"] == "Personaje":   # el color de cada vértice se lee de su textura
                a = per.textura(per.clave_textura(o["texto"]))
                h, w = a.shape[:2]
                q = a[(pin[:, 1] * h).astype(int).clip(0, h - 1), (pin[:, 0] * w).astype(int).clip(0, w - 1), :3] / 255
                pin = np.hstack([np.where(q <= .04045, q / 12.92, ((q + .055) / 1.055) ** 2.4) * lineal(o["color"]), np.ones((len(q), 1))])
            rgb = lineal(o["color"]) * (1 - pin[:, 3:]) + pin[:, :3] * pin[:, 3:]   # color por vértice: Blender lo lee
            rgb = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.maximum(rgb, 1e-9) ** (1 / 2.4) - .055).clip(0, 1)
            f.writelines("v %.5f %.5f %.5f %.4f %.4f %.4f\n" % (*a, *b) for a, b in zip(p.tolist(), rgb.tolist()))
            f.writelines(f"vn {a:.4f} {b:.4f} {d:.4f}\n" for a, b, d in n.tolist())
            f.writelines(f"f {j}//{j} {j+1}//{j+1} {j+2}//{j+2}\n" for j in range(i, i + len(p), 3))
            i += len(p)


def exportar_glb(objs, ruta, texturas):
    """GLB con materiales y texturas incrustadas."""
    huesos.AHORA.escena(objs)
    datos, vistas, acc, mats, mallas, nodos, imgs = bytearray(), [], [], [], [], [], {}

    def vista(b, **k):
        while len(datos) % 4:
            datos.append(0)
        vistas.append({"buffer": 0, "byteOffset": len(datos), "byteLength": len(b), **k})
        datos.extend(b)
        return len(vistas) - 1

    def atributo(a, **k):
        acc.append({"bufferView": vista(a.tobytes(), target=34962), "componentType": 5126, "count": len(a), "type": f"VEC{a.shape[1]}", **k})
        return len(acc) - 1
    raices, canales, muestras = [], [], []

    def suelto(a, tipo, forma, **k):
        acc.append({"bufferView": vista(a.tobytes(), **k), "componentType": tipo, "count": len(a), "type": forma})
        return len(acc) - 1

    def con_huesos(o):
        """Personaje animado: malla en reposo, esqueleto y un giro por hueso y fotograma."""
        n, a, s = o["texto"].split("|")[0], huesos.AHORA.anim, huesos.secuencia(o, huesos.AHORA.anim, huesos.AHORA.anim["inercia"])
        if a["bucle"]:
            s = s + s[:1]
        e, q = huesos.esqueleto(n), np.tile([0, 0, 0, 1.0], (len(huesos.esqueleto(n).padre), 1))
        ref = e.articulaciones(q, e.bases["Parada"][1])
        ropa, pal = tela.prendas(n), e.paleta(*ref)
        if ropa:   # cada nudo de la ropa sale como un hueso más, con su sitio y su giro en cada fotograma
            if len(o["claves"]) > 1:
                w = huesos.AHORA.telas(o)
                w = [w[f] for f in range(len(w))]
                w = np.array(w + w[:1] if a["bucle"] else w)
            else:
                w = np.array([huesos._asentada(n, *s[0], huesos.AHORA.alrededor(o), 44, 0, a)] * len(s))
            K, x0 = e.K[ropa.padre][:, None, :], ropa.meta(*ref)
            if ropa.falda is not None:   # el forro parte de donde está modelado, como lo demás: si no, al doblar no casa
                i = ropa.padre[ropa.falda]
                x0[ropa.falda] = ref[0][i] + ref[1][i] @ ((ropa.X0[ropa.falda] - e.reposo[i]) * e.K[i])
            pr = ropa.paleta(x0, *ref)
            pal, G0 = np.concatenate([pal, pr]), pr[:, :, :3] / K
            Q = np.array([[huesos.de_matriz(g) for g in (ropa.paleta(x, *q)[:, :, :3] / K) @ G0.transpose(0, 2, 1)] for x, q in zip(w, s)])
            for f in range(1, len(Q)):
                Q[f] *= np.where((Q[f] * Q[f - 1]).sum(1, keepdims=True) < 0, -1, 1)
        p, nor, uv, tri, op, al = per.doblada(n, pal, o["claves"][0]["base"] == "iPhone")
        sk = per.piel(n)
        peso = sk["peso"] / sk["peso"].sum(1, keepdims=True)
        k = per.clave_textura(f"{n}|Parada|{o['claves'][0]['cara']}")
        if k not in imgs:
            imgs[k] = (len(imgs), vista(png(per.textura(k))))
        at = {"POSITION": atributo(p.astype("<f4"), min=p.min(0).tolist(), max=p.max(0).tolist()), "NORMAL": atributo(nor.astype("<f4")), "TEXCOORD_0": atributo(uv.astype("<f4")),
              "JOINTS_0": suelto(np.where(peso > 0, sk["hueso"], 0).astype("u1"), 5121, "VEC4", target=34962), "WEIGHTS_0": atributo(peso.astype("<f4"))}
        prims = []
        for t, alfa in ((tri[:op], 1.0), (tri[op:], al)):
            if len(t):
                alfa *= o["alfa"]
                mats.append({"name": o["nombre"] + (" (transparente)" if alfa < .99 else ""), "doubleSided": True, **({"alphaMode": "BLEND"} if alfa < .99 else {}),
                             "pbrMetallicRoughness": {"baseColorTexture": {"index": imgs[k][0]}, "baseColorFactor": lineal(o["color"]).tolist() + [alfa], "metallicFactor": o["metal"], "roughnessFactor": o["rugoso"]}})
                prims.append({"material": len(mats) - 1, "attributes": at, "indices": suelto(t.astype("<u4").ravel(), 5125, "SCALAR", target=34963)})
        mallas.append({"primitives": prims})
        # giros de cada hueso respecto a su padre, con el signo seguido para que no den la vuelta larga
        R = np.array([x[1] for x in s])
        L = np.array([[huesos.de_matriz(R[f, i] if j < 0 else R[f, j].T @ R[f, i]) for i, j in enumerate(e.padre)] for f in range(len(s))])
        for f in range(1, len(L)):
            L[f] *= np.where((L[f] * L[f - 1]).sum(1, keepdims=True) < 0, -1, 1)
        cad = np.array([x[0][0] for x in s])
        base = len(nodos) + 1
        nodos.append({"name": o["nombre"], "translation": list(map(float, o["pos"])), "rotation": huesos.de_matriz(rotacion(o["rot"])).tolist(), "scale": list(map(float, o["tam"])), "children": [base]})
        raices.append(base - 1)
        for i, h in enumerate(e.nombres):
            hijos = [base + j for j, q in enumerate(e.padre) if q == i]
            nodos.append({"name": h, "translation": (cad[0] if i == 0 else e.off[i]).tolist(), "rotation": L[0, i].tolist(), **({"children": hijos} if hijos else {})})
        inv = np.tile(np.eye(4), (len(e.padre) + (len(x0) if ropa else 0), 1, 1))
        inv[:, :3, 3] = -np.concatenate([ref[0], x0]) if ropa else -ref[0]
        b2 = len(nodos)
        if ropa:
            for i in range(len(x0)):
                nodos.append({"name": f"ropa{i}", "translation": w[0, i].tolist(), "rotation": Q[0, i].tolist()})
            nodos[base - 1]["children"] += list(range(b2, b2 + len(x0)))
        pieles.append({"joints": list(range(base, base + len(e.padre))) + list(range(b2, len(nodos))), "skeleton": base - 1 if ropa else base, "inverseBindMatrices": suelto(inv.transpose(0, 2, 1).astype("<f4"), 5126, "MAT4")})
        nodos.append({"mesh": len(mallas) - 1, "skin": len(pieles) - 1, "name": o["nombre"] + " (malla)"})
        raices.append(len(nodos) - 1)
        t = (np.arange(len(s)) / a["fps"]).astype("<f4")
        tiempo = suelto(t, 5126, "SCALAR")
        acc[tiempo].update(min=[float(t[0])], max=[float(t[-1])])
        for j, camino, v in [(base, "translation", cad)] + [(base + i, "rotation", L[:, i]) for i in range(len(e.padre))] + ([(b2 + i, c, z[:, i]) for i in range(len(x0)) for c, z in (("translation", w), ("rotation", Q))] if ropa else []):
            if np.ptp(v, axis=0).max() > 1e-5:
                muestras.append({"input": tiempo, "output": suelto(v.astype("<f4"), 5126, f"VEC{v.shape[1]}"), "interpolation": "LINEAR"})
                canales.append({"sampler": len(muestras) - 1, "target": {"node": j, "path": camino}})
    pieles = []
    for i, o in enumerate(objs):
        if o["forma"] == "Personaje" and o.get("claves"):
            con_huesos(o)
            continue
        raices.append(len(nodos))
        p, n, pin = en_mundo(o)
        if o["forma"] == "Personaje":   # su propia textura; lo transparente (halos, velos) va aparte
            k = per.clave_textura(texto_cara(o))
            if k not in imgs:
                imgs[k] = (len(imgs), vista(png(per.textura(k))))
            prims = []
            for claro in (False, True):
                si = (pin[:, 2] < .99) == claro
                if si.any():
                    al = float(pin[si, 2].mean()) * o["alfa"]
                    mats.append({"name": o["nombre"] + (" (transparente)" if claro else ""), "doubleSided": True, **({"alphaMode": "BLEND"} if al < .99 else {}),
                                 "pbrMetallicRoughness": {"baseColorTexture": {"index": imgs[k][0]}, "baseColorFactor": lineal(o["color"]).tolist() + [al], "metallicFactor": o["metal"], "roughnessFactor": o["rugoso"]}})
                    q = p[si]
                    prims.append({"material": len(mats) - 1, "attributes": {"POSITION": atributo(q, min=q.min(0).tolist(), max=q.max(0).tolist()), "NORMAL": atributo(n[si]), "TEXCOORD_0": atributo(pin[si, :2])}})
            mallas.append({"primitives": prims})
            nodos.append({"mesh": i, "name": o["nombre"]})
            continue
        c = lineal(o["color"]).tolist()
        base = np.array(c)
        pbr = {"baseColorFactor": c + [o["alfa"]], "metallicFactor": o["metal"], "roughnessFactor": o["rugoso"]}
        mat = {"name": o["nombre"], "pbrMetallicRoughness": pbr, "doubleSided": True}
        at = {"POSITION": atributo(p, min=p.min(0).tolist(), max=p.max(0).tolist()), "NORMAL": atributo(n)}
        if pin[:, 3].any():   # pintura de la escultura: color por vértice
            at["COLOR_0"] = atributo(np.hstack([base * (1 - pin[:, 3:]) + pin[:, :3] * pin[:, 3:], np.ones((len(p), 1))]).astype("<f4"))
            pbr["baseColorFactor"] = [1, 1, 1, o["alfa"]]
        if o["tex"] in texturas:
            if o["tex"] not in imgs:
                imgs[o["tex"]] = (len(imgs), vista(png(texturas[o["tex"]])))
            pbr["baseColorTexture"] = {"index": imgs[o["tex"]][0]}
            at["TEXCOORD_0"] = atributo(uvs(o))
        if o["luz"]:
            mat["emissiveFactor"] = [min(1, x * o["luz"]) for x in c]
        if o["alfa"] < .99:
            mat["alphaMode"] = "BLEND"
        mats.append(mat)
        prims = [{"attributes": at, "material": len(mats) - 1}]
        t = "cara:" + o.get("cara", "")
        if t in texturas:   # la cara va en una piel finísima por encima, con su propia textura
            lp, ln, _ = malla_de(o)
            uv = (lp[:, :2] - o["caja"][:2]) / o["caja"][2:] + .5
            if np.prod(o["tam"]) < 0:
                uv, ln = (x.reshape(-1, 3, x.shape[1])[:, ::-1].reshape(-1, x.shape[1]) for x in (uv, ln))
            uv3 = uv.reshape(-1, 3, 2)
            si = np.repeat((ln[:, 2].reshape(-1, 3) > .08).all(1) & (uv3.max(1) > 0).all(1) & (uv3.min(1) < 1).all(1), 3)
            if si.any():
                if t not in imgs:
                    imgs[t] = (len(imgs), vista(png(texturas[t], True)))
                q = (p + n * float((p.max(0) - p.min(0)).max()) * .002)[si].astype("<f4")
                mats.append({"name": "Cara", "alphaMode": "BLEND", "pbrMetallicRoughness": {"baseColorTexture": {"index": imgs[t][0]}, "metallicFactor": 0, "roughnessFactor": .5}})
                prims.append({"material": len(mats) - 1, "attributes": {"POSITION": atributo(q, min=q.min(0).tolist(), max=q.max(0).tolist()), "NORMAL": atributo(n[si]), "TEXCOORD_0": atributo(uv[si].astype("<f4"))}})
        mallas.append({"primitives": prims})
        nodos.append({"mesh": i, "name": o["nombre"]})
    while len(datos) % 4:
        datos.append(0)
    g = {"asset": {"version": "2.0", "generator": "Dopple"}, "scene": 0, "scenes": [{"nodes": raices}], "nodes": nodos,
         "meshes": mallas, "materials": mats, "accessors": acc, "bufferViews": vistas, "buffers": [{"byteLength": len(datos)}]}
    if imgs:
        g["images"] = [{"bufferView": v, "mimeType": "image/png"} for _, v in imgs.values()]
        g["samplers"] = [{"wrapS": 10497, "wrapT": 10497}, {"wrapS": 33071, "wrapT": 33071}]
        g["textures"] = [{"source": k, "sampler": int(n.startswith(("cara:", "personaje:")))} for n, (k, _) in imgs.items()]
    if pieles:
        g["skins"] = pieles
    if canales:
        g["animations"] = [{"name": "Animación", "channels": canales, "samplers": muestras}]
    j = json.dumps(g).encode()
    j += b" " * (-len(j) % 4)
    with open(ruta, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(datos)))
        f.write(struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(datos), b"BIN\0") + datos)
