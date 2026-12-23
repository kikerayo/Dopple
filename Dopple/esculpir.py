"""Escultor de Dopple: volúmenes sencillos que se funden como plastilina.

Un volumen es un diccionario:
  t      tipo: "e" elipsoide, "c" cápsula cónica, "b" caja, "a" aro, "y" cilindro, "h" media esfera
  op     "+" suma, "-" corta, "p" solo pinta (no cambia la forma)
  k      cuánto se funde con lo anterior (.01 borde marcado, .15 plastilina)
  col    color propio "#rrggbb", o "" para usar el color del objeto
  m      opcional: matriz inversa 3x4 (12 números); s: su escala
El método (distancias fundidas y malla "surface nets") es el de la skill ModelajeDoppel.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

CACHE = None   # carpeta donde se guardan las mallas ya esculpidas
VERSION = 1


def giro(r):
    x, y, z = np.radians(r)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])).astype("f4")


# ------------------------------------------------------- volúmenes, a mano
def E(c, r, k=.1, col="", rot=(0, 0, 0), op="+"):
    return dict(t="e", c=list(c), r=list(r) if hasattr(r, "__len__") else [r] * 3, rot=list(rot), k=k, col=col, op=op)


def C(a, b, ra, rb, k=.1, col="", plano=None, op="+"):
    """Cápsula de a hasta b. plano=(eje, factor) la aplasta."""
    return dict(t="c", a=list(a), b=list(b), ra=ra, rb=rb, plano=list(plano) if plano else None, k=k, col=col, op=op)


def B(c, h, r=.03, k=.03, col="", rot=(0, 0, 0), op="+"):
    """Caja; h son las medias medidas y r el redondeo."""
    return dict(t="b", c=list(c), h=list(h), r=r, rot=list(rot), k=k, col=col, op=op)


def A(c, R, r, k=.03, col="", rot=(0, 0, 0), op="+"):
    """Aro tumbado."""
    return dict(t="a", c=list(c), R=R, r=r, rot=list(rot), k=k, col=col, op=op)


def Y(c, r, h, red=.03, k=.03, col="", rot=(0, 0, 0), op="+"):
    """Cilindro de radio r y media altura h."""
    return dict(t="y", c=list(c), r=r, h=h, red=red, rot=list(rot), k=k, col=col, op=op)


def tira(pts, radios, k=.06, col="", colores=None):
    """Cápsulas seguidas: colas, tentáculos, mechones."""
    return [C(a, b, ra, rb, k, colores[i] if colores else col) for i, (a, b, ra, rb) in enumerate(zip(pts, pts[1:], radios, radios[1:]))]


def par(*ps):
    """Los volúmenes dados y sus simétricos en x."""
    r = []
    for p in ps:
        r.append(p)
        q = dict(p)
        for n in "abc":
            if n in q:
                q[n] = [-q[n][0], *q[n][1:]]
        if "rot" in q:
            q["rot"] = [q["rot"][0], -q["rot"][1], -q["rot"][2]]
        r.append(q)
    return r


# ------------------------------------------------------------- distancias
def _dist(v, p):
    if v.get("m"):
        m = np.array(v["m"], "f4").reshape(3, 4)
        return _dist({**v, "m": None}, p @ m[:, :3].T + m[:, 3]) * v["s"]
    t = v["t"]
    if t == "c":
        a, b = np.array(v["a"], "f4"), np.array(v["b"], "f4")
        ba = b - a
        h = np.clip(((p - a) @ ba) / (float(ba @ ba) + 1e-9), 0, 1)
        d = p - (a + h[:, None] * ba)
        f = 1.0
        if v.get("plano"):
            f = v["plano"][1]
            d[:, int(v["plano"][0])] /= f
        return (np.sqrt(np.einsum("ij,ij->i", d, d)) - (v["ra"] + (v["rb"] - v["ra"]) * h)) * f
    q = p - np.array(v["c"], "f4")
    if any(v["rot"]):
        q = q @ giro(v["rot"])
    if t == "e":
        r = np.array(v["r"], "f4")
        k0 = np.linalg.norm(q / r, axis=1)
        return k0 * (k0 - 1) / np.maximum(np.linalg.norm(q / (r * r), axis=1), 1e-6)
    if t == "b":
        q = np.abs(q) - (np.array(v["h"], "f4") - v["r"])
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - v["r"]
    if t == "a":
        return np.hypot(np.hypot(q[:, 0], q[:, 2]) - v["R"], q[:, 1]) - v["r"]
    if t == "y":
        e = np.stack([np.hypot(q[:, 0], q[:, 2]) - (v["r"] - v["red"]), np.abs(q[:, 1]) - (v["h"] - v["red"])], 1)
        return np.linalg.norm(np.maximum(e, 0), axis=1) + np.minimum(e.max(1), 0) - v["red"]
    if t == "h":
        return np.maximum(np.linalg.norm(q, axis=1) - v["r"], -q[:, 1])
    raise ValueError("volumen desconocido")


def _campo(vs, p):
    d = None
    for v in vs:
        if v["op"] == "p":
            continue
        e, k = _dist(v, p), max(v["k"], 1e-4)
        if d is None:
            d = e
        elif v["op"] == "+":
            h = np.clip(.5 + .5 * (d - e) / k, 0, 1)
            d = d + (e - d) * h - k * h * (1 - h)
        else:
            h = np.clip(.5 - .5 * (d + e) / k, 0, 1)
            d = d + (-e - d) * h + k * h * (1 - h)
    return d


def caja(v):
    """Límites aproximados (por exceso) de un volumen."""
    if v["t"] == "c":
        a, b, r = np.array(v["a"]), np.array(v["b"]), max(v["ra"], v["rb"])
        e = np.full(3, r)
        if v.get("plano"):
            e[int(v["plano"][0])] *= max(1, v["plano"][1])
        lo, hi = np.minimum(a, b) - e, np.maximum(a, b) + e
    else:
        e = np.array({"e": lambda: v["r"], "b": lambda: v["h"], "a": lambda: [v["R"] + v["r"], v["r"], v["R"] + v["r"]],
                      "y": lambda: [v["r"], v["h"], v["r"]], "h": lambda: [v["r"]] * 3}[v["t"]](), float)
        e = np.abs(giro(v["rot"])) @ e
        lo, hi = np.array(v["c"]) - e, np.array(v["c"]) + e
    if v.get("m"):
        m = np.linalg.inv(np.vstack([np.array(v["m"], float).reshape(3, 4), [0, 0, 0, 1]]))
        c = np.array(np.meshgrid(*zip(lo, hi))).reshape(3, -1)
        q = m[:3, :3] @ c + m[:3, 3:]
        lo, hi = q.min(1), q.max(1)
    return lo, hi


def leer(texto):
    """Lee y comprueba los volúmenes guardados. ValueError si están dañados."""
    try:
        d = json.loads(texto)
        vs, fino = d["v"], float(d["fino"])
        if not 1 <= len(vs) <= 3000 or vs[0]["op"] != "+" or not 20 <= fino <= 200:
            raise ValueError
        for v in vs:
            if v["op"] not in "+-p" or not np.isfinite(np.concatenate(caja(v))).all() or not math.isfinite(v["k"]):
                raise ValueError
            _dist(v, np.zeros((1, 3), "f4"))
            if v["col"]:
                int(v["col"][1:7], 16)
        return vs, fino
    except (KeyError, TypeError, IndexError, ValueError, AttributeError, np.linalg.LinAlgError) as e:
        raise ValueError("escultura dañada") from e


def guardar(vs, fino=80):
    """fino = cuántos cubitos caben en el lado más largo."""
    def r(x):
        return [r(y) for y in x] if isinstance(x, (list, tuple)) else round(float(x), 5) if isinstance(x, (float, np.floating)) else x
    return json.dumps({"fino": fino, "v": [{k: r(x) for k, x in v.items() if x is not None} for v in vs]}, separators=(",", ":"))


ESQ = np.array([[i & 1, i >> 1 & 1, i >> 2 & 1] for i in range(8)])
ARISTAS = [(i, i | b) for i in range(8) for b in (1, 2, 4) if not i & b]


def _lineal(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def esculpir(texto):
    """(vértices, normales, pintura rgba, triángulos) de la escultura."""
    fich = None
    if CACHE:
        fich = Path(CACHE) / (hashlib.sha1(f"{VERSION}{texto}".encode()).hexdigest() + ".npz")
        try:
            with np.load(fich) as z:
                return z["p"], z["n"], z["c"], z["t"]
        except Exception:   # no está o está dañada: se vuelve a esculpir
            pass
    vs, fino = leer(texto)
    cs = [caja(v) for v in vs if v["op"] == "+"]
    k = max(v["k"] for v in vs if v["op"] != "p")
    lo, hi = np.min([c[0] for c in cs], 0), np.max([c[1] for c in cs], 0)
    vox = float((hi - lo).max()) / fino
    lo, hi = lo - 2 * vox - k * .3, hi + 2 * vox + k * .3
    # Primero en grueso: solo se afina cerca de la superficie.
    G = 5
    nb = np.maximum(1, np.ceil((hi - lo) / vox / G).astype(int))
    n = nb * G + 1
    lo = lo.astype("f4")
    cen = np.stack(np.meshgrid(*[np.arange(b) for b in nb], indexing="ij"), -1).reshape(-1, 3)
    db = _campo(vs, (lo + (cen * G + G / 2) * vox).astype("f4"))
    v = np.repeat(np.repeat(np.repeat(db.reshape(nb), G, 0), G, 1), G, 2)
    v = np.pad(v, ((0, 1),) * 3, mode="edge").astype("f4")
    cerca = cen[np.abs(db) < G * vox * 1.9]
    of = np.stack(np.meshgrid(*[np.arange(G + 1)] * 3, indexing="ij"), -1).reshape(-1, 3)
    for trozo in np.array_split(cerca, len(cerca) // 300 + 1):
        i = (trozo[:, None] * G + of).reshape(-1, 3)
        v[tuple(i.T)] = _campo(vs, (lo + i * vox).astype("f4"))
    s = v < 0
    e = [s[x:n[0] - 1 + x, y:n[1] - 1 + y, z:n[2] - 1 + z] for x, y, z in ESQ]
    cuenta = sum(a.astype("i1") for a in e)
    cel = np.argwhere((cuenta > 0) & (cuenta < 8))
    if not len(cel):
        raise ValueError("escultura vacía")
    cv = np.stack([v[tuple((cel + o).T)] for o in ESQ], 1)
    suma, num = np.zeros((len(cel), 3), "f4"), np.zeros(len(cel), "f4")
    for a, b in ARISTAS:
        m = (cv[:, a] < 0) != (cv[:, b] < 0)
        t = cv[m, a] / (cv[m, a] - cv[m, b])
        suma[m] += ESQ[a] + t[:, None] * (ESQ[b] - ESQ[a])
        num[m] += 1
    P = (lo + (cel + suma / num[:, None]) * vox).astype("f4")

    def grad(p):
        h = vox * .35
        return np.stack([_campo(vs, p + d) - _campo(vs, p - d) for d in np.eye(3, dtype="f4") * h], 1) / (2 * h)
    g = grad(P)
    P = P - np.clip(_campo(vs, P)[:, None] * g / np.maximum((g * g).sum(1, keepdims=True), .2), -vox * .6, vox * .6)
    N = grad(P)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
    ids = np.full(n, -1, "i8")
    ids[tuple(cel.T)] = np.arange(len(cel))
    caras = []
    for eje in range(3):
        u, w = (eje + 1) % 3, (eje + 2) % 3
        s0, s1 = [slice(None)] * 3, [slice(None)] * 3
        s0[eje], s1[eje] = slice(0, -1), slice(1, None)
        a = np.argwhere(s[tuple(s0)] != s[tuple(s1)])
        a = a[(a[:, u] > 0) & (a[:, w] > 0)]
        du, dw = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[w]
        q = np.stack([ids[tuple((a - o).T)] for o in (0 * du, du, du + dw, dw)], 1)
        f = ~s[tuple(a.T)]
        q[f] = q[f][:, ::-1]
        caras.append(q)
    q = np.concatenate(caras)
    T = q[(q >= 0).all(1)][:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3).astype("i4")
    # Pintura: manda el volumen más cercano, con el borde un poco difuminado.
    col = np.zeros((len(P), 4))
    mas = [x for x in vs if x["op"] == "+"]
    if any(x["col"] for x in mas):
        D = np.stack([_dist(x, P) for x in mas], 1)
        W = np.exp(-(D - D.min(1, keepdims=True)) / (vox * .55))
        W /= W.sum(1, keepdims=True)
        propio = np.array([[*_lineal(x["col"]), 1] if x["col"] else [0, 0, 0, 0] for x in mas])
        col = W @ propio
        col[:, :3] /= np.maximum(col[:, 3:], 1e-6)
    for x in vs:
        if x["op"] == "p":
            w = np.clip(.5 - _dist(x, P) / max(x["k"], vox * .8), 0, 1)[:, None]
            nuevo = np.array(_lineal(x["col"]))
            a = col[:, 3:]
            col[:, :3] = (nuevo * w + col[:, :3] * a * (1 - w)) / np.maximum(w + a * (1 - w), 1e-6)
            col[:, 3:] = w + a * (1 - w)
    r = P, N.astype("f4"), col.astype("f4"), T
    if fich:
        try:
            fich.parent.mkdir(parents=True, exist_ok=True)
            tmp = fich.with_suffix(".tmp.npz")
            np.savez(tmp, p=r[0], n=r[1], c=r[2], t=r[3])
            tmp.replace(fich)
        except OSError:
            pass
    return r


# ----------------------------------------------- fundir objetos ya colocados
def _unidad(forma):
    """La forma básica, de lado 1, como volumen."""
    return {"Esfera": lambda: E((0, 0, 0), .5), "Cubo": lambda: B((0, 0, 0), (.5, .5, .5), .03), "Cápsula": lambda: C((0, -.25, 0), (0, .25, 0), .25, .25),
            "Cilindro": lambda: Y((0, 0, 0), .5, .5, .02), "Cono": lambda: C((0, -.42, 0), (0, .47, 0), .46, .02), "Rosquilla": lambda: A((0, 0, 0), .35, .15),
            "Media esfera": lambda: dict(t="h", c=[0, -.25, 0], r=.5, rot=[0, 0, 0], k=.1, col="", op="+")}[forma]()


FUNDIBLES = ("Esfera", "Cubo", "Cápsula", "Cilindro", "Cono", "Rosquilla", "Media esfera", "Esculpido")


def fundir(objs, matrices, k):
    """Une varios objetos en una sola escultura. Devuelve el texto de la arcilla."""
    base = objs[0]["color"]
    grupos, fino = [], 60
    for o, m in zip(objs, matrices):
        esc = float(np.linalg.norm(m[:3, :3], axis=0).min())
        if o["forma"] == "Esculpido":
            vs, f = leer(o["arcilla"])
            fino = max(fino, f)
        else:
            vs = [_unidad(o["forma"])]
        inv = np.linalg.inv(m)
        listos = []
        for v in vs:
            v = dict(v)
            if v["op"] == "+" and not v["col"] and o["color"] != base:
                v["col"] = o["color"]
            if o["forma"] == "Esfera" and not v.get("m"):   # exacto: sin deformar la fusión
                v.update(c=[float(x) for x in m[:3, 3]], r=[float(np.linalg.norm(m[:3, i])) / 2 for i in range(3)], rot=list(o["rot"]))
            else:
                w = np.vstack([np.array(v["m"], float).reshape(3, 4), [0, 0, 0, 1]]) @ inv if v.get("m") else inv
                v["m"], v["s"] = [float(x) for x in w[:3].ravel()], v.get("s", 1.0) * esc
            listos.append(v)
        listos[0]["k"] = k
        grupos.append(listos)
    return guardar([v for g in grupos for v in g if v["op"] == "+"] + [v for g in grupos for v in g if v["op"] != "+"], min(130, fino + 20))
