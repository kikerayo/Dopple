"""Taller: esculpe tu propio accesorio o prenda encima del personaje, con el ratón, como si fuera arcilla.

La pieza es un bloque de cubitos con la distancia a su superficie. Cada pincelada cambia un trocito y se vuelve a sacar la malla.
"""
import base64
import hashlib
import json
import math
import os
import re
import zlib

import cv2
import numpy as np

from . import piezas, rig
from .editor import CARPETA, CREADOS
from .sculpt import _field, cap, ell, mesh, net

MIAS = CARPETA / "piezas"
TOPE = .03   # hasta esta distancia de la superficie se guarda el relieve
ZONA = {  # ranura: (esquina, esquina, cubito, huesos que la mueven)
    "gorro": ((-.38, 1.32, -.40), (.38, 2.05, .40), .0095, ("head",)), "gafas": ((-.26, 1.28, -.22), (.26, 1.68, .30), .0070, ("head",)), "orejas": ((-.42, 1.32, -.30), (.42, 2.00, .30), .0095, ("head",)),
    "ropa": ((-.62, .40, -.28), (.62, 1.40, .28), .0105, ("chest", "spine", "hips", "armL", "armR", "foreL", "foreR", "legL", "legR")), "abajo": ((-.36, .03, -.32), (.36, 1.05, .32), .0100, ("hips", "legL", "legR", "shinL", "shinR")),
    "zapatos": ((-.26, -.03, -.18), (.26, .48, .28), .0080, ("footL", "footR", "shinL", "shinR")), "cuello": ((-.30, .78, -.28), (.30, 1.42, .32), .0085, ("chest",)), "espalda": ((-.80, .25, -.62), (.80, 1.62, .04), .0120, ("chest",)),
    "cola": ((-.34, .10, -.85), (.34, 1.40, .04), .0110, ("hips",))}
MOLDES = {  # de dónde se puede partir en cada ranura, además de vacío
    "ropa": ("Camiseta", "Sudadera", "Abrigo"), "abajo": ("Pantalón", "Corto", "Falda", "Larga"), "gorro": ("Gorra", "De lana", "Bruja", "Corona"), "zapatos": ("Zapatillas", "Botas", "Patitas"),
    "gafas": ("Redondas", "De sol", "Mascarilla"), "orejas": ("Gato", "Conejo", "Cuernos"), "cuello": ("Bufanda", "Corbata"), "espalda": ("Capa", "Mochila", "Ángel"), "cola": ("Zorro", "Diablo")}
ACABADOS = {"Mate": (.05, 0.), "Brillante": (.9, 0.), "Con luz": (.1, 1.5)}
HERRAMIENTAS = ("Añadir", "Quitar", "Alisar", "Inflar")
MARCA = "★ "
COLOR = dict(gorro="Gorro", gafas="Gafas", orejas="Orejas", ropa="Ropa", abajo="Abajo", zapatos="Zapatos", cuello="Cuello", espalda="Espalda", cola="Cola")   # zona de color de cada una


def bloque(ran):
    lo, hi, vox, _ = ZONA[ran]
    n = np.ceil((np.array(hi) - lo) / vox).astype(int) + 1
    return np.full(n, TOPE, np.float32)


def ejes(ran, a=(0, 0, 0), b=None):
    lo, _, vox, _ = ZONA[ran]
    n = b if b is not None else bloque(ran).shape
    ax = [np.float32(lo[i]) + np.arange(a[i], n[i], dtype=np.float32) * vox for i in range(3)]
    return np.stack(np.meshgrid(*ax, indexing="ij"), -1)


def molde(ran, op):
    """Convierte una pieza del catálogo en arcilla."""
    v, g = bloque(ran), ejes(ran)
    P = g.reshape(-1, 3)
    d = piezas.PIEZAS[ran][op]()
    piel = [n for n, _ in d["zonas"].get("Piel", ())]   # la piel no se esculpe
    partes = [p for p in d["parts"] if p["name"] not in piel]
    if op == "Pantalón":
        partes += [q for q in piezas.pantalon_corto()["parts"] if q["name"] == "shorts"]
    if op in ("Sudadera", "Abrigo"):   # que cubra también la camiseta de debajo
        partes += [q for q in piezas.camiseta()["parts"] if q["name"] != "arms"]
    for p in partes:
        d = np.concatenate([_field(p["prims"], c) for c in np.array_split(P, len(P) // 60000 + 1)]).reshape(v.shape)
        inside = np.all([(g[..., i] >= p["lo"][i]) & (g[..., i] <= p["hi"][i]) for i in range(3)], axis=0)
        v = np.minimum(v, np.where(inside, d, TOPE))
    if ran in ("ropa", "abajo", "zapatos"):
        v = v - .006   # un pelín más holgada que lo que lleva debajo
    return borde(np.clip(v, -TOPE, TOPE))


def borde(v):
    """Las caras del bloque siempre están vacías: así la malla queda cerrada."""
    for i in range(3):
        s = [slice(None)] * 3
        for k in (0, -1):
            s[i] = k
            v[tuple(s)] = TOPE
    return v


_CUERPO = None


def pesos(P, ran):
    """Qué huesos mueven cada punto, según qué parte del cuerpo tenga más cerca."""
    global _CUERPO
    hs = ZONA[ran][3]
    if len(hs) == 1:
        return np.full((len(P), 4), hs[0]), np.tile(np.float32([1, 0, 0, 0]), (len(P), 1))
    if _CUERPO is None:
        a, l = rig.limb_prims()
        pie = rig.both(lambda s, m: [ell(rig.P("foot" + s) + (0, -.04, .05), (.05, .04, .10), "foot" + s), cap(rig.P("foot" + s) + (0, .05, 0), rig.P("foot" + s), .045, .045, "foot" + s)])
        _CUERPO = a + l + rig.slim_torso() + pie
    D = np.stack([np.min([q.fn(P) for q in _CUERPO if q.bone == h], axis=0) for h in hs], 1)
    W = np.exp(-(D - D.min(1, keepdims=True)) / .022)
    if W.shape[1] < 4:
        W = np.pad(W, ((0, 0), (0, 4 - W.shape[1])))
        hs = hs + (hs[0],) * (4 - len(hs))
    t = np.argsort(-W, 1)[:, :4]
    W = np.take_along_axis(W, t, 1)
    return np.array(hs)[t], (W / W.sum(1, keepdims=True)).astype(np.float32)


def malla(v, ran):
    """Bloque -> (vértices, normales, huesos, pesos, triángulos), como sculpt.mesh. None si está vacío."""
    lo, _, vox, _ = ZONA[ran]
    if not (v < 0).any():
        return None
    P, N, tri = net(v, np.float32(lo), vox)
    b, w = pesos(P, ran)
    return P, N, b, w, tri


# ---------------------------------------------------------------- guardar y cargar
def tapada(q, d):
    """Malla de algo que va debajo, sin los trozos que la pieza propia cubre del todo: así no asoman al moverse."""
    P, N, b, w, t = mesh(q["prims"], q["lo"], q["hi"], q["vox"], q["spread"])
    v = desempaqueta(d)
    lo, _, vox, _ = ZONA[d["ranura"]]
    i = np.round((P - np.float32(lo)) / vox).astype(int)
    ok = ((i >= 0) & (i < v.shape)).all(1)
    i = np.clip(i, 0, np.array(v.shape) - 1)
    dentro = ok & (v[tuple(i.T)] < .005)
    k = ~dentro[t].all(1)
    return P, N, b, w, t[k] if k.any() else t[:1]


def empaqueta(v):
    return base64.b64encode(zlib.compress(np.round(np.clip(v, -TOPE, TOPE) / TOPE * 127).astype(np.int8).tobytes(), 9)).decode()


def desempaqueta(d):
    n = bloque(d["ranura"]).shape
    raw = zlib.decompressobj().decompress(base64.b64decode(d["barro"]), int(np.prod(n)) + 1)   # con tope: un archivo ajeno no puede llenar la memoria
    if len(raw) != np.prod(n):
        raise ValueError("tamaño incorrecto")
    return borde(np.frombuffer(raw, np.int8).reshape(n).astype(np.float32) * (TOPE / 127))


def valida(d):
    try:
        ok = isinstance(d, dict) and d.get("ranura") in ZONA and isinstance(d.get("nombre"), str) and re.fullmatch(r"[0-9a-f]{6}", d.get("color", "")) and d.get("acabado") in ACABADOS and len(d["barro"]) < 1_500_000
        return bool(ok) and (desempaqueta(d) < 0).any()
    except (KeyError, ValueError, TypeError, zlib.error):
        return False


def sello(d):
    return hashlib.sha1((d["barro"] + d["acabado"] + d["ranura"]).encode()).hexdigest()[:10]


def hacer(d):
    """La función que la mete en el catálogo de piezas."""
    ran, s = d["ranura"], sello(d)

    def f():
        gl, luz = ACABADOS[d["acabado"]]
        lo, hi, vox, _ = ZONA[ran]
        p = rig.part("mia_" + ran, [], lo, hi, vox, d["color"], gloss=gl, glow=luz, line=0 if luz else .9)
        p["hacer"], p["sello"] = lambda: malla(desempaqueta(d), ran), s
        zona = COLOR[ran]
        base = piezas.pz()
        if ran == "ropa":   # debajo, siempre la camiseta básica
            base = piezas.camiseta()
            for q in base["parts"]:
                if q["name"] != "arms":
                    q["name"] = "bajo_" + q["name"]
                    q["mat"].update(color=rig.pal("f7f6fb"), color2=rig.pal("f7f6fb"), deco=0)
            base["zonas"] = {"Piel": base["zonas"]["Piel"], "Detalles": [("bajo_shirt", "ab")]}
        elif ran == "abajo":
            base = piezas.pantalon_corto()
            base["zonas"] = {"Piel": base["zonas"]["Piel"], "Detalles": base["zonas"]["Abajo"]}
        elif ran == "zapatos":
            base = piezas._pie("ffffff", "Suelas")
        for q in base["parts"]:
            q["hacer"], q["sello"] = (lambda q=q: tapada(q, d)), s
        base["parts"].append(p)
        base["zonas"][zona] = [(p["name"], "ab")]
        base["sello"] = s
        return base
    f.mia = d
    return f


def registra(d):
    piezas.PIEZAS[d["ranura"]][MARCA + d["nombre"]] = hacer(d)
    return MARCA + d["nombre"]


def limpio(n):
    return re.sub(r"[^\w \-]", "", str(n)).strip()[:14].strip() or "Mi pieza"


def fichero(d):
    return MIAS / f"{d['ranura']} - {d['nombre']}.json"


def guarda(d):
    MIAS.mkdir(parents=True, exist_ok=True)
    f = fichero(d)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf8")
    os.replace(tmp, f)
    return registra(d)


def carga():
    for f in sorted(MIAS.glob("*.json")) if MIAS.exists() else ():
        try:
            d = json.loads(f.read_text(encoding="utf8"))
        except (OSError, ValueError):
            continue
        if valida(d):
            d["nombre"] = limpio(d["nombre"])
            registra(d)


def lleva(receta):
    """Las piezas propias que usa un personaje, para que viajen dentro de su archivo."""
    return [f.mia for k, o in receta.items() if hasattr(f := piezas.PIEZAS[k].get(o), "mia")]


def recibe(d):
    """Al abrir un personaje de otra persona, guarda también sus piezas propias. Si el nombre ya es de otra, le busca uno y arregla la receta."""
    for p in d.get("propias") or [] if isinstance(d.get("propias"), list) else []:
        if not valida(p):
            continue
        viejo = MARCA + p["nombre"]
        p["nombre"] = limpio(p["nombre"])
        base, i, ops = p["nombre"], 2, piezas.PIEZAS[p["ranura"]]
        while (o := ops.get(MARCA + p["nombre"])) and sello(o.mia) != sello(p):
            p["nombre"], i = f"{base[:11]} {i}", i + 1
        n = guarda(p) if not o else MARCA + p["nombre"]
        if d["piezas"].get(p["ranura"]) == viejo:
            d["piezas"][p["ranura"]] = n


def borra(ran, op):
    f = piezas.PIEZAS[ran].pop(op)
    a, d = fichero(f.mia), MIAS / "borradas"
    if a.exists():
        d.mkdir(exist_ok=True)
        os.replace(a, d / a.name)


# ---------------------------------------------------------------- la mesa de trabajo
class Taller:
    def __init__(self, app, ran, op=None):
        self.a, self.ran = app, ran
        self.tool, self.r, self.espejo, self.color, self.acabado = "Añadir", .035, True, "ff8a2e", "Mate"
        self.nombre, self.viejo = "Mi pieza", None
        self.v = bloque(ran)
        self.pila, self.rehacer = [], []
        self.punto = None   # dónde apunta el ratón: (sitio, normal)
        self.trazo, self.mira = False, None
        self.antes = None
        self.ultimo = None
        self.toca = 0.
        mia = getattr(piezas.PIEZAS[ran].get(op), "mia", None)
        if mia:
            self.v, self.nombre, self.viejo, self.color, self.acabado = desempaqueta(mia), mia["nombre"], op, mia["color"], mia["acabado"]
        n = rig.NAMES[app.who]
        # el personaje sin la pieza de esa ranura, en su postura de reposo
        rec = dict(CREADOS[n]["piezas"])
        rec[ran] = {"ropa": "Camiseta", "abajo": "Corto", "zapatos": "Calcetines"}.get(ran, "Nada")
        base = self.base = piezas.monta(n, rec)
        self._ix(base)
        for p in base["parts"]:
            rig.malla(p, base["ix"])
        self.pieza = rig.part("mia_" + ran, [], *ZONA[ran][:3], self.color)
        self.pieza["mat"]["suelto"] = True
        self.pieza["data"], self.pieza["index"] = np.zeros((3, 14), np.float32), np.zeros((1, 3), np.uint32)
        base["parts"].append(self.pieza)
        T = [p["data"][:, :3][p["index"].reshape(-1, 3)] for p in base["parts"][:-1] if not p["mat"].get("alpha")]
        T = np.concatenate(T).astype(np.float32)
        lo, hi = np.float32(ZONA[ran][0]) - .05, np.float32(ZONA[ran][1]) + .05
        self.tri = T[((T.max(1) > lo) & (T.min(1) < hi)).all(1)]   # solo se puede tocar lo que queda dentro del bloque
        self.app_pon()

    def app_pon(self):
        """Carga al personaje en reposo, con sus colores. Lo que lleva debajo de la pieza va en blanco."""
        a = self.a
        a.r.set_avatar(self.base)
        nadie = type("Nadie", (), dict(shape=lambda *_: None))()
        a.ed.apply(self.base["name"], self.base, nadie, a.r)
        for p in self.base["parts"][:-1]:
            if p["mat"]["ranura"] == self.ran and p["name"] not in ("arms", "legs"):
                p["mat"]["color"] = p["mat"]["color2"] = rig.pal("f7f6fb")
        self.mapa()

    @staticmethod
    def _ix(a):
        names = [*rig.J, *a["extra"]]
        a["ix"] = {n: k for k, n in enumerate(names)}
        a["names"] = names
        return a["ix"]

    def mapa(self):
        """Saca otra vez la malla de la pieza y la manda a la tarjeta gráfica."""
        m, p = malla(self.v, self.ran), self.pieza
        gl, luz = ACABADOS[self.acabado]
        c = rig.pal(self.color)
        p["mat"].update(color=c, color2=c, gloss=gl, glow=luz, line=0 if luz else .9)
        if m is None:
            p["data"], p["index"], self.mia = np.zeros((3, 14), np.float32), np.zeros((1, 3), np.uint32), None
        else:
            P, N, b, w, t = m
            ix = self.base["ix"]
            p["data"] = np.concatenate([P, N, np.vectorize(ix.get)(b).astype(np.float32), w], 1).astype(np.float32)
            p["index"], self.mia = t.astype(np.uint32), P[t]
        self.a.r.cambia_pieza(p)

    def quieto(self):
        """Paleta en reposo: cada hueso, quieto en su sitio."""
        M = np.zeros((len(self.base["names"]) * 3, 4), np.float32)
        M[0::3, 0] = M[1::3, 1] = M[2::3, 2] = 1
        return M

    @staticmethod
    def choca(T, o, d):
        """Primer triángulo que toca el rayo: (distancia, normal)."""
        if T is None or not len(T):
            return None
        a, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
        h = np.cross(d, e2)
        det = (e1 * h).sum(1)
        ok = np.abs(det) > 1e-12
        f = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s = o - a
        u = f * (s * h).sum(1)
        q = np.cross(s, e1)
        v = f * (q @ d)
        t = f * (e2 * q).sum(1)
        ok &= (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001) & (t > .02)
        if not ok.any():
            return None
        i = np.flatnonzero(ok)[t[ok].argmin()]
        n = np.cross(e1[i], e2[i])
        n = n / (np.linalg.norm(n) + 1e-12)
        return float(t[i]), n if n @ d < 0 else -n

    def apunta(self, o, d):
        """o, d: rayo desde la cámara por el ratón."""
        o, d = np.float32(o), np.float32(d)
        # al añadir o quitar, el trazo se apoya en la forma que había al pulsar: si no, el pincel perseguiría su propia arcilla
        mia = self.antes if self.trazo and self.tool in ("Añadir", "Quitar") else self.mia
        c = [x for x in (self.choca(mia, o, d), self.choca(self.tri, o, d) if self.tool in ("Añadir",) or mia is None else None) if x]
        if not c:
            self.punto = None
            return
        t, n = min(c, key=lambda x: x[0])
        self.punto = o + d * t, n

    def guarda_paso(self):
        self.pila = (self.pila + [(self.v * (127 / TOPE)).astype(np.int8)])[-30:]
        self.rehacer = []

    def deshaz(self, otra=False):
        de, a = (self.rehacer, self.pila) if otra else (self.pila, self.rehacer)
        if de:
            a.append((self.v * (127 / TOPE)).astype(np.int8))
            self.v = de.pop().astype(np.float32) * (TOPE / 127)
            self.mapa()

    def pinta(self, salto=False):
        """Una pincelada donde apunta el ratón."""
        if self.punto is None:
            return
        p, n = self.punto
        if self.ultimo is not None and not salto and np.linalg.norm(p - self.ultimo) < self.r * .30 and self.tool != "Inflar":
            return
        # en un trazo rápido, rellena el hueco entre dos puntos
        pasos = [p]
        if self.ultimo is not None and self.tool in ("Añadir", "Quitar"):
            k = min(12, int(np.linalg.norm(p - self.ultimo) / (self.r * .5)))
            if np.linalg.norm(p - self.ultimo) < self.r * 6:
                pasos = [self.ultimo + (p - self.ultimo) * (i + 1) / (k + 1) for i in range(k + 1)]
        self.ultimo = p
        for q in pasos:
            c = q + n * self.r * (.30 if self.tool == "Añadir" else .15 if self.tool == "Quitar" else 0)
            self.dab(c)
            if self.espejo and abs(c[0]) > self.r * .15:
                self.dab(c * (-1, 1, 1))
        borde(self.v)
        self.mapa()

    def dab(self, c):
        lo, _, vox, _ = ZONA[self.ran]
        r, m = self.r, self.r + TOPE + .01
        a = np.maximum(0, np.floor((c - m - lo) / vox)).astype(int)
        b = np.minimum(self.v.shape, np.ceil((c + m - lo) / vox) + 1).astype(int)
        if (b <= a + 2).any():
            return
        s = tuple(slice(i, j) for i, j in zip(a, b))
        g, v = ejes(self.ran, a, b), self.v[s]
        dist = np.linalg.norm(g - np.float32(c), axis=-1)
        if self.tool in ("Añadir", "Quitar"):
            e, k = dist - r, r * .45
            if self.tool == "Añadir":
                h = np.clip(.5 + .5 * (v - e) / k, 0, 1)
                w = v + (e - v) * h - k * h * (1 - h)
            else:
                h = np.clip(.5 - .5 * (v + e) / k, 0, 1)
                w = v + (-e - v) * h + k * h * (1 - h)
        else:
            f = np.clip(1 - dist / (r * 1.5), 0, 1)
            f = f * f * (3 - 2 * f)
            if self.tool == "Inflar":
                w = v - f * vox * .55
            else:
                w = v.copy()
                for _ in range(2):
                    x = np.pad(w, 1, mode="edge")
                    x = (x[2:, 1:-1, 1:-1] + x[:-2, 1:-1, 1:-1] + x[1:-1, 2:, 1:-1] + x[1:-1, :-2, 1:-1] + x[1:-1, 1:-1, 2:] + x[1:-1, 1:-1, :-2]) / 6
                    w = w + (x - w) * f * .9
        self.v[s] = np.clip(w, -TOPE, TOPE)

    def empieza(self, op):
        """Arcilla nueva: vacía o con la forma de una pieza del catálogo."""
        self.guarda_paso()
        self.v = molde(self.ran, op) if op else bloque(self.ran)
        self.mapa()

    def datos(self, mini=""):
        return dict(ranura=self.ran, nombre=limpio(self.nombre), color=self.color, acabado=self.acabado, barro=empaqueta(self.v), mini=mini)

    def foto(self, im):
        """Miniatura a partir de la imagen de la ventana, recortada alrededor de la pieza."""
        ok, b = cv2.imencode(".png", cv2.resize(im, (68, 60), interpolation=cv2.INTER_AREA))
        return base64.b64encode(b.tobytes()).decode() if ok else ""

    def vista(self):
        lo, hi = np.array(ZONA[self.ran][0]), np.array(ZONA[self.ran][1])
        if self.mia is not None:
            lo, hi = self.mia.reshape(-1, 3).min(0), self.mia.reshape(-1, 3).max(0)
        return (lo + hi) / 2, float(np.linalg.norm(hi - lo))

    def rayo(self, x, y, W, H, vp):
        """Del punto de la ventana a un rayo en el mundo."""
        inv = np.linalg.inv(vp)
        q = [inv @ np.array([x / W * 2 - 1, 1 - y / H * 2, z, 1.]) for z in (-1., 1.)]
        a, b = (v[:3] / v[3] for v in q)
        return a, (b - a) / np.linalg.norm(b - a)


CAM = {"gorro": (1.60, 2.1), "gafas": (1.49, 1.3), "orejas": (1.62, 2.0), "ropa": (1.02, 2.8), "abajo": (.56, 2.6), "zapatos": (.20, 1.6), "cuello": (1.12, 1.9), "espalda": (1.02, 3.2), "cola": (.80, 2.8)}   # altura y distancia de la cámara
GIRO = {"espalda": math.pi, "cola": 2.6}
