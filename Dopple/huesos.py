"""Animación con huesos: esqueleto, posturas, fotogramas clave, cinemática inversa e inercia del pelo.

Una clave es un dict: t (fotograma), base (una de las poses del personaje), giros (hueso -> cuaternión que se suma a
la base), raiz (cuánto se mueve la cadera), cara, y paso (cómo se llega a la clave siguiente).
Los cuaterniones van en orden x, y, z, w. Todo está en las medidas del personaje: mira hacia +Z y su izquierda es +X.
"""
import json
import math
from functools import lru_cache

import numpy as np

import personajes as per
import tela

PASOS = ("Suave", "Con pausa", "Lineal", "A saltos")
DEDOS = ("thumb", "index", "middle", "ring", "pinky")
TRONCO = ("hips", "spine", "chest", "neck", "head")
LEGIBLE = {"hips": "Cadera", "spine": "Cintura", "chest": "Pecho", "neck": "Cuello", "head": "Cabeza", "arm": "Brazo", "fore": "Antebrazo", "hand": "Mano", "leg": "Muslo", "shin": "Pierna", "foot": "Pie",
           "thumb": "Pulgar", "index": "Índice", "middle": "Corazón", "ring": "Anular", "pinky": "Meñique", "tail": "Cola", "ear": "Oreja", "ant": "Antena", "tuft": "Flequillo"}


def legible(n):
    lado = {"L": " izq.", "R": " der."}.get(n[-1], "")
    raiz = (n[:-1] if lado else n).rstrip("0123456789")
    num = "".join(c for c in n if c.isdigit())
    return LEGIBLE.get(raiz, "Pelo") + (f" {int(num) + 1}" if num else "") + lado


# ---------------------------------------------------------------- cuaterniones
def por(a, b):
    ax, ay, az, aw = np.moveaxis(np.asarray(a, float), -1, 0)
    bx, by, bz, bw = np.moveaxis(np.asarray(b, float), -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


def conj(q):
    return np.asarray(q, float) * (-1, -1, -1, 1)


def eje(v, grados):
    v = np.asarray(v, float)
    a = math.radians(grados) / 2
    return np.append(v / (np.linalg.norm(v) or 1) * math.sin(a), math.cos(a))


def a_matriz(q):
    x, y, z, w = np.moveaxis(np.asarray(q, float), -1, 0)
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(x.shape + (3, 3))


def de_matriz(m):
    """Cuaternión de una matriz de giro 3x3."""
    k = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0],
                  [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
                  [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]])
    q = np.linalg.eigh(k)[1][:, -1]
    return q if q[3] >= 0 else -q


def entre(a, b):
    """Giro más corto que lleva la dirección a a la dirección b, como matriz."""
    a, b = a / (np.linalg.norm(a) or 1), b / (np.linalg.norm(b) or 1)
    v, c = np.cross(a, b), float(a @ b)
    if c < -.9999:
        p = np.cross(a, (1, 0, 0) if abs(a[0]) < .9 else (0, 1, 0))
        return a_matriz(eje(p, 180))
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def unir(a, b, u):
    """Interpola cuaterniones por el camino corto."""
    b = np.where((a * b).sum(-1, keepdims=True) < 0, -b, b)
    c = np.clip((a * b).sum(-1, keepdims=True), -1, 1)
    w = np.arccos(c)
    s = np.sin(w)
    r = np.where(s > 1e-4, (np.sin((1 - u) * w) * a + np.sin(u * w) * b) / np.where(s > 1e-4, s, 1), a * (1 - u) + b * u)
    return r / np.linalg.norm(r, axis=-1, keepdims=True)


# ------------------------------------------------------------------- esqueleto
class Esqueleto:
    def __init__(self, n):
        d = per._datos(n)
        self.n, self.nombres, self.padre = n, [str(x) for x in d["huesos"]], [int(x) for x in d["padres"]]
        self.ix = {x: i for i, x in enumerate(self.nombres)}
        self.reposo = d["reposo"].astype(float)
        pal = d["paletas"].astype(float)
        self.K = np.linalg.norm(pal[0][:, :, :3], axis=1)
        self.off = None
        self.bases = {}
        for p, m in zip(per.poses(n), pal):
            R = m[:, :, :3] / self.K[:, None, :]
            pos = np.einsum("nij,nj->ni", m[:, :, :3], self.reposo) + m[:, :, 3]
            L = np.array([de_matriz(R[i] if q < 0 else R[q].T @ R[i]) for i, q in enumerate(self.padre)])
            if self.off is None:
                self.off = np.array([np.zeros(3) if q < 0 else R[q].T @ (pos[i] - pos[q]) for i, q in enumerate(self.padre)])
            self.bases[p] = L, pos[0]
        self.muelles = [(int(i), t / np.linalg.norm(t), float(np.linalg.norm(t) * self.K[int(i)].mean()), float(k), float(w))
                        for i, k, w, *t in d["muelles"].astype(float) for t in [np.array(t) - self.reposo[int(i)]]]
        self.pelo = [x for x in self.nombres if x.rstrip("LR") not in LEGIBLE and not x.startswith(DEDOS) and x != "figura"]
        self.dedos = [x for x in self.nombres if x.startswith(DEDOS)]
        # Cuánto gira cada dedo al cerrarse: se saca de comparar la mano abierta con la relajada
        self.cierre = {}
        if "Salto" in self.bases and "Parada" in self.bases:
            for x in self.dedos:
                i, c = self.ix[x], (.25, .3, .35, .4, .45)[DEDOS.index(x[:-2])] - .05
                q = por(conj(self.bases["Salto"][0][i]), self.bases["Parada"][0][i])
                q = q if q[3] >= 0 else -q
                a = 2 * math.acos(min(1, q[3]))
                self.cierre[x] = self.bases["Salto"][0][i], (q[:3] / (np.linalg.norm(q[:3]) or 1), math.degrees(a) / c)
        # Caja de los vértices que lleva cada hueso: sirve para saber el tamaño sin mover la malla entera
        w, h, v = d["peso"], d["hueso"], d["pos"]
        self.cajas, dueno = {}, h[np.arange(len(h)), w.argmax(1)]
        for i in np.unique(dueno):
            q = v[dueno == i]
            a, b = q.min(0), q.max(0)
            self.cajas[int(i)] = np.array([[(a, b)[x][0], (a, b)[y][1], (a, b)[z][2], 1] for x in (0, 1) for y in (0, 1) for z in (0, 1)])

    def articulaciones(self, L, cadera):
        """Sitio y giro de cada hueso (en el espacio del personaje)."""
        M, R, pos = a_matriz(L), np.empty((len(L), 3, 3)), np.empty((len(L), 3))
        for i, p in enumerate(self.padre):
            if p < 0:
                R[i], pos[i] = M[i], cadera
            else:
                R[i], pos[i] = R[p] @ M[i], pos[p] + R[p] @ self.off[i]
        return pos, R

    def paleta(self, pos, R):
        m = R * self.K[:, None, :]
        return np.concatenate([m, (pos - np.einsum("nij,nj->ni", m, self.reposo))[:, :, None]], 2)

    def caja(self, pal):
        q = np.concatenate([c @ pal[i].T for i, c in self.cajas.items()])
        return q.min(0), q.max(0)


@lru_cache(20)
def esqueleto(n):
    return Esqueleto(n)


# --------------------------------------------------------------------- postura
class Postura:
    """Una postura que se puede tocar: giros locales de cada hueso y sitio de la cadera."""

    def __init__(self, n, base="Parada", L=None, cadera=None):
        self.e, self.base = esqueleto(n), base
        l0, c0 = self.e.bases[base]
        self.L, self.cadera = (l0 if L is None else L).copy(), (c0 if cadera is None else np.asarray(cadera, float)).copy()
        self.mira()

    def mira(self):
        self.pos, self.R = self.e.articulaciones(self.L, self.cadera)

    def de(self, h):
        return self.pos[self.e.ix[h]]

    def pon(self, h, R):
        """Fija el giro absoluto de un hueso; los que cuelgan de él lo siguen."""
        i = self.e.ix[h]
        p = self.e.padre[i]
        self.L[i] = de_matriz(R if p < 0 else self.R[p].T @ R)
        self.mira()

    def gira(self, h, v, grados):
        """Gira un hueso alrededor de un eje del personaje."""
        self.pon(h, a_matriz(eje(v, grados)) @ self.R[self.e.ix[h]])
        return self

    def apunta(self, h, hacia, desde):
        """Gira h para que el punto 'desde' quede en la dirección de 'hacia'."""
        o = self.de(h)
        self.pon(h, entre(desde - o, np.asarray(hacia, float) - o) @ self.R[self.e.ix[h]])

    def alcanza(self, punta, meta, plano=True):
        """Cinemática inversa de dos huesos: lleva una mano o un pie a un sitio doblando codo o rodilla."""
        s = punta[-1]
        a, b = ("arm" + s, "fore" + s) if punta.startswith("hand") else ("leg" + s, "shin" + s)
        guarda = self.R[self.e.ix[punta]].copy()
        A, B, C, T = self.de(a).copy(), self.de(b).copy(), self.de(punta).copy(), np.asarray(meta, float)
        l1, l2 = np.linalg.norm(B - A), np.linalg.norm(C - B)
        d = T - A
        D = np.linalg.norm(d)
        u = d / D if D > 1e-6 else np.array([0, -1.0, 0])
        D = min(max(D, abs(l1 - l2) + 1e-3, .12 * (l1 + l2)), (l1 + l2) * .9995)
        flex = B - A - u * ((B - A) @ u)   # hacia dónde dobla ahora
        pista = self.R[0] @ (np.array([0, 0, 1.0]) if a.startswith("leg") else np.array([.25 if s == "L" else -.25, -.35, -1.0]))   # rodillas adelante, codos atrás
        n = np.linalg.norm(flex) / l1
        flex = flex / (np.linalg.norm(flex) or 1) * min(1, n * 6) + (pista - u * (pista @ u)) * max(.0, 1 - n * 6)
        flex /= np.linalg.norm(flex) or 1
        x = (l1 * l1 - l2 * l2 + D * D) / (2 * D)
        codo = A + u * x + flex * math.sqrt(max(0, l1 * l1 - x * x))
        self.apunta(a, codo, B)
        self.apunta(b, A + u * D, self.de(punta).copy())
        if plano:
            self.pon(punta, guarda)
        return self

    def mueve(self, d, pies=True):
        """Mueve la cadera. Con pies fijos, las piernas se doblan solas."""
        fijos = {p: self.de(p).copy() for p in ("footL", "footR")} if pies else {}
        self.cadera = self.cadera + d
        self.mira()
        for p, q in fijos.items():
            self.alcanza(p, q)
        return self

    def mano(self, lado, cierre):
        """0 abierta, 1 puño."""
        for x, (q, (v, g)) in self.e.cierre.items():
            if x[-1] == lado:
                self.L[self.e.ix[x]] = por(q, eje(v, g * (cierre - .05)))
        self.mira()
        return self

    def cerrada(self, lado):
        """Cuánto está cerrada la mano, de 0 a 1."""
        if not self.e.cierre:
            return 0.0
        q0, (v, g) = self.e.cierre["middle1" + lado]
        q = por(conj(q0), self.L[self.e.ix["middle1" + lado]])
        a = math.degrees(2 * math.atan2(float(q[:3] @ v), float(q[3])))
        return max(0.0, min(1.0, ((a + 180) % 360 - 180) / (g or 1) + .05))

    def refleja(self):
        """Cambia izquierda por derecha."""
        e, L = self.e, self.L.copy()
        for i, x in enumerate(e.nombres):
            y = x[0] + x[1:].translate(str.maketrans("LR", "RL"))   # armL, ladoL0...
            L[i] = self.L[e.ix.get(y, i)] * (1, -1, -1, 1)
        self.L, self.cadera = L, self.cadera * (-1, 1, 1)
        self.mira()
        return self

    def clave(self, t, cara="Normal", paso="Suave"):
        l0, c0 = self.e.bases[self.base]
        d = por(conj(l0), self.L)
        d = np.where(d[:, 3:] < 0, -d, d)
        giros = {x: [round(float(v), 5) for v in q] for x, q in zip(self.e.nombres, d) if np.abs(q[:3]).max() > 4e-4}
        return dict(t=int(t), base=self.base, giros=giros, raiz=[round(float(v), 5) for v in self.cadera - c0], cara=cara, paso=paso)


def locales(n, c):
    """(giros locales, cadera) de una clave."""
    e = esqueleto(n)
    l, cad = e.bases[c["base"]]
    l = l.copy()
    for x, q in c["giros"].items():
        if x in e.ix:
            i = e.ix[x]
            l[i] = por(l[i], q)
    return l / np.linalg.norm(l, axis=1, keepdims=True), cad + c["raiz"]


def postura(n, c):
    return Postura(n, c["base"], *locales(n, c))


def valida(claves, n):
    """Comprueba las claves de un archivo; ValueError si no valen."""
    e, fuera = esqueleto(n), {}
    for c in claves:
        t = int(c["t"])
        if not 0 <= t <= 100000 or c["base"] not in e.bases or c["cara"] not in per.CARAS or c["paso"] not in PASOS:
            raise ValueError("clave dañada")
        giros = {str(k): [float(x) for x in q] for k, q in c["giros"].items() if k in e.ix}
        raiz = [float(x) for x in c["raiz"]]
        if len(raiz) != 3 or not all(len(q) == 4 and all(map(math.isfinite, q)) and any(q) for q in giros.values()) or not all(map(math.isfinite, raiz)):
            raise ValueError("clave dañada")
        fuera[t] = dict(t=t, base=c["base"], giros=giros, raiz=raiz, cara=c["cara"], paso=c["paso"])
    return [fuera[t] for t in sorted(fuera)]


# --------------------------------------------------------------- interpolación
class Pista:
    """Las claves de un personaje, listas para preguntar por cualquier instante."""

    def __init__(self, n, claves, largo=0, bucle=True):
        self.n, self.claves, self.e = n, claves, esqueleto(n)
        ps = [locales(n, c) for c in claves]
        self.t = [c["t"] for c in claves]
        self.L = np.array([p[0] for p in ps])
        self.c = np.array([p[1] for p in ps])
        for k in range(1, len(ps)):   # cada giro, por el camino corto desde el anterior
            s = np.where((self.L[k] * self.L[k - 1]).sum(1, keepdims=True) < 0, -1, 1)
            self.L[k] *= s
        # Si acaba como empieza, el movimiento sigue al dar la vuelta: así un paso repetido no da tirones
        self.cierra = bucle and len(ps) > 2 and np.abs(np.abs((self.L[0] * self.L[-1]).sum(1)) - 1).max() < 1e-4 and np.abs(self.c[0] - self.c[-1]).max() < 1e-3

    def tangente(self, v, k):
        """Pendiente en la clave k para una curva que pasa por todas."""
        n, t = len(self.t), self.t
        if 0 < k < n - 1:
            a, b, ta, tb, m = v[k - 1], v[k + 1], t[k - 1], t[k + 1], v[k]
        elif self.cierra:
            a, b, ta, tb, m = v[n - 2], v[1], t[n - 2] - t[n - 1], t[1] - t[0], v[k]
            ta, tb = ta + t[k], tb + t[k]
            if v.ndim == 3:
                a, b = (np.where((x * m).sum(1, keepdims=True) < 0, -x, x) for x in (a, b))
        else:
            return np.zeros_like(v[k])
        return (b - a) / max(1, tb - ta)

    def en(self, f):
        """(giros locales, cadera) en el fotograma f, que puede tener decimales."""
        t = self.t
        if f <= t[0]:
            return self.L[0], self.c[0]
        if f >= t[-1]:
            return self.L[-1], self.c[-1]
        k = next(i for i in range(len(t) - 1) if f < t[i + 1])
        d = t[k + 1] - t[k]
        u, paso = (f - t[k]) / d, self.claves[k]["paso"]
        if paso == "A saltos":
            return self.L[k], self.c[k]
        if paso == "Suave":
            h = (2 * u ** 3 - 3 * u * u + 1, (u ** 3 - 2 * u * u + u) * d, 3 * u * u - 2 * u ** 3, (u ** 3 - u * u) * d)
            r = [h[0] * v[k] + h[1] * self.tangente(v, k) + h[2] * v[k + 1] + h[3] * self.tangente(v, k + 1) for v in (self.L, self.c)]
            return r[0] / np.linalg.norm(r[0], axis=1, keepdims=True), r[1]
        if paso == "Con pausa":
            u = u * u * (3 - 2 * u)
        return unir(self.L[k], self.L[k + 1], u), self.c[k] * (1 - u) + self.c[k + 1] * u

    def antes(self, f):
        """La clave que manda en ese momento: decide la cara y si lleva teléfono."""
        return next((c for c in reversed(self.claves) if c["t"] <= f), self.claves[0])


@lru_cache(24)
def _pista(n, texto, largo, bucle):
    return Pista(n, json.loads(texto), largo, bucle)


def pista(o, largo, bucle):
    return _pista(o["texto"].split("|")[0], json.dumps(o["claves"]), largo, bucle)


@lru_cache(12)
def _secuencia(n, texto, largo, bucle, fps, inercia):
    """Todos los fotogramas: [(sitios, giros absolutos)]. Con inercia, el pelo y la cola llegan tarde."""
    p, e = _pista(n, texto, largo, bucle), esqueleto(n)
    largo += not bucle   # en bucle, el último fotograma es otra vez el primero
    L = [p.en(f) for f in range(largo)]
    fuera = [e.articulaciones(*x) for x in L]
    if not inercia or not e.muelles:
        return fuera
    pasos = max(1, round(60 / fps))
    dt = 1 / fps / pasos
    sueltos = {m[0]: m for m in e.muelles}
    hijos = [i for i in range(len(e.padre)) if i in sueltos or any(q in sueltos for q in _arriba(e, i))]
    listos, punta, vel, antes = [], {}, {i: np.zeros(3) for i in sueltos}, fuera[-1 if bucle else 0]
    for vuelta in range(3 if bucle else 1):   # en bucle, unas vueltas de calentamiento para que el final case con el principio
        for f in range(largo):
            pos, R = fuera[f][0].copy(), fuera[f][1].copy()
            M = a_matriz(L[f][0])
            for s in range(pasos):
                k = (s + 1) / pasos
                for i in hijos:
                    q = e.padre[i]
                    Rp, pp = R[q], pos[q]
                    if q not in vel and s + 1 < pasos:   # entre fotogramas, la raíz del pelo avanza poco a poco
                        pp = antes[0][q] * (1 - k) + pos[q] * k
                    pos[i], R[i] = pp + Rp @ e.off[i], Rp @ M[i]
                    if i in sueltos:
                        _, d, largo_, kk, w = sueltos[i]
                        base = R[i] @ d
                        meta = pos[i] + base * largo_
                        x = punta.get(i, meta)
                        vel[i] = vel[i] + ((meta - x) * w * w - vel[i] * 2 * kk * w) * dt
                        x = x + vel[i] * dt
                        u = x - pos[i]
                        u = u / (np.linalg.norm(u) or 1)
                        c = float(u @ base)
                        if c < .82:   # tope: ningún mechón sale volando
                            z = u - base * c + 1e-6
                            u = base * .82 + z / np.linalg.norm(z) * .572
                        punta[i] = pos[i] + u * largo_
                        R[i] = entre(base, u) @ R[i]
            antes = pos, R
            if vuelta == (2 if bucle else 0):
                listos.append((pos, R))
    return listos


def _arriba(e, i):
    while (i := e.padre[i]) >= 0:
        yield i


def secuencia(o, anim, inercia=True):
    return _secuencia(o["texto"].split("|")[0], json.dumps(o["claves"]), int(anim["largo"]), bool(anim["bucle"]), int(anim["fps"]), inercia)


# ------------------------------------------------------------------ ropa suelta
def quieta(o):
    """La postura de un personaje sin animar, escrita como una clave."""
    _, p, c = per.partes(o["texto"])
    return dict(t=0, base=p, giros={}, raiz=[0.0, 0.0, 0.0], cara=c, paso="Suave")


@lru_cache(60)
def _quietas(texto):
    return [quieta(dict(texto=texto))]


def _vecinos(vec, f, anim):
    """El bulto de los demás en el fotograma f, o None si no hay nadie."""
    r = []
    for n, claves, M in vec:
        e = esqueleto(n)
        r.append(tela.lleva_a(tela.cuerpo(n).en(e, *e.articulaciones(*_pista(n, claves, int(anim["largo"]), bool(anim["bucle"])).en(f))), np.frombuffer(M).reshape(4, 4)))
    return r


def _muebles(mue):
    """Cajas, y bolas como un bulto más."""
    cajas, bolas = [], []
    for forma, M in mue:
        M = np.frombuffer(M).reshape(4, 4)
        if abs(np.linalg.det(M[:3, :3])) < 1e-9:
            continue
        if forma == "Cubo":
            cajas.append((M, np.linalg.inv(M)))
        else:
            s = np.linalg.norm(M[:3, :3], axis=0)
            z = np.zeros((0, 3))
            bolas.append((z, z, np.zeros(0), np.zeros(0), M[None, :3, 3], (M[:3, :3] / s)[None], s[None] / 2))
    return cajas, bolas


def _suelo(s, ab):
    return None if s is None else (np.array(s), -np.array(ab))


def _asentada(n, pos, R, cerca, pasos, f, anim):
    vec, mue, ab, s = cerca
    cajas, bolas = _muebles(mue)
    otros = _vecinos(vec, f, anim) + bolas
    return tela.prendas(n).asienta(pos, R, tela.junta(otros) if otros else None, ab, cajas, _suelo(s, ab), pasos)[0]


class Telas:
    """La ropa en cada fotograma, arrastrada por el movimiento. Se calcula según hace falta: así darle a Play no espera."""
    ANTES = 24   # fotogramas de carrerilla: en bucle, para que el final case con el principio

    def __init__(self, n, fr, largo, bucle, fps, cerca):
        self.fr, self.ropa, self.bucle = fr, tela.prendas(n), bucle
        self.vec, mue, ab, s = cerca
        self.cajas, self.bolas = _muebles(mue)
        self.anim, self.su, self.ab = dict(largo=largo, bucle=bucle), _suelo(s, ab), np.array(ab)
        self.pasos, self.dt = max(1, round(60 / fps)), 1 / fps / max(1, round(60 / fps))
        self.hechos = {}   # fotograma: (nudos, velocidad)

    def __len__(self):
        return len(self.fr)

    def _otros(self, f):
        g = _vecinos(self.vec, f, self.anim) + self.bolas if self.vec or self.bolas else None
        return tela.junta(g) if g else None

    def _avanza(self, x, v, f):
        a, b, otros = self.fr[f - 1 if f or self.bucle else 0], self.fr[f], self._otros(f)
        mio = self.ropa.propio(*b)
        bulto, cuanto = tela.junta([mio, otros]) if otros else mio, self.ropa.reparto(*b, otros)
        for k in range(1, self.pasos + 1):
            u = k / self.pasos
            x, v = self.ropa.paso(x, v, a[0] * (1 - u) + b[0] * u, a[1] * (1 - u) + b[1] * u, bulto, self.ab, self.cajas, self.su, self.dt, cuanto=cuanto)
        return x, v

    def __getitem__(self, f):
        if not 0 <= f < len(self.fr):
            raise IndexError(f)
        if f not in self.hechos:
            i = next((i for i in range(f - 1, max(-1, f - 2 * self.ANTES), -1) if i in self.hechos), None)
            if i is None:
                i = f - self.ANTES if self.bucle else max(-1, f - self.ANTES)
                j = i % len(self.fr) if self.bucle else max(0, i)
                x, v = self.ropa.asienta(*self.fr[j], self._otros(j), self.ab, self.cajas, self.su)
                v = v * 0
                for g in range(i + 1, f):   # la carrerilla no se guarda
                    x, v = self._avanza(x, v, g % len(self.fr))
                i = f - 1
            else:
                x, v = self.hechos[i]
            for g in range(i + 1, f + 1):
                x, v = self.hechos[g] = self._avanza(x, v, g)
        return self.hechos[f][0]


@lru_cache(24)
def _con_tela(n, texto, largo, bucle, fps, inercia, cerca):
    return Telas(n, _secuencia(n, texto, largo, bucle, fps, inercia), largo, bucle, fps, cerca)


# ----------------------------------------------------------- lo que se ve ahora
class Ahora:
    """Postura de cada personaje animado en el fotograma actual."""

    def __init__(self):
        self.anim, self.f, self.suelta, self.memo, self.fichas, self.n = nueva(), 0.0, False, {}, {}, 0
        self.gente, self.muebles, self.libres, self.cerca, self.textos, self.prisa = [], [], set(), {}, {}, False   # prisa: se está arrastrando algo, la ropa se calcula a la ligera
        self.fijas = {}   # posturas que pone otro por su cuenta (Dopple Player), por cosa

    def escena(self, objs, mats=None):
        """Lo que hay en la escena: la ropa choca con los demás personajes y con las cajas y bolas. Lo que se está moviendo no cuenta."""
        q = [o for o in objs if not o.get("oculto") and not (mats and o["id"] in mats)]
        self.gente, self.muebles = [o for o in q if o["forma"] == "Personaje" and o["texto"] != per.TELEFONO], [o for o in q if o["forma"] in ("Cubo", "Esfera")]
        self.libres, self.cerca = set(mats or ()), {}

    def alrededor(self, o):
        """(vecinos, muebles, hacia dónde cae, suelo) para la ropa de o, en sus propias medidas. Lo que no está cerca no sale."""
        if o.get("id") not in self.cerca:
            self.cerca[o.get("id")] = self._alrededor(o)
        return self.cerca[o.get("id")]

    def texto(self, c):
        """Las claves como texto, sin volver a escribirlas si no han cambiado."""
        v = self.textos.get(id(c))
        if not v or v[0] is not c:
            if len(self.textos) > 100:
                self.textos.clear()
            v = self.textos[id(c)] = c, json.dumps(c)
        return v[1]

    def _alrededor(self, o):
        import motor as mt
        M = mt.matriz(o)
        if o.get("id") in self.libres or abs(np.linalg.det(M[:3, :3])) < 1e-9:
            return (), (), (0.0, -1.0, 0.0), None
        I = np.linalg.inv(M)
        yo, tam = M[:3, 3], 2.2 * np.linalg.norm(M[:3, :3], axis=0).max()
        vec = tuple((q["texto"].split("|")[0], self.texto(q["claves"] or _quietas(q["texto"])), (I @ mt.matriz(q)).round(5).tobytes()) for q in self.gente
                    if q is not o and q.get("id") != o.get("id") and np.linalg.norm(np.array(q["pos"]) - yo) < tam + 2.2 * max(map(abs, q["tam"])))
        mue = tuple((q["forma"], (I @ mt.matriz(q)).round(5).tobytes()) for q in self.muebles if np.linalg.norm(np.array(q["pos"]) - yo) < tam + max(map(abs, q["tam"])))
        ab = M[:3, :3].T @ np.array([0, -1.0, 0])
        k = np.linalg.norm(M[:3, :3], axis=0).mean()
        ab = ab / (np.linalg.norm(ab) or 1)
        return vec, mue, tuple(ab.round(5)), tuple((ab * M[1, 3] / k).round(5)) if M[1, 3] > -.05 else None

    def telas(self, o):
        """La ropa de o, fotograma a fotograma, con la animación en marcha."""
        a = self.anim
        return _con_tela(o["texto"].split("|")[0], self.texto(o["claves"]), int(a["largo"]), bool(a["bucle"]), int(a["fps"]), bool(a["inercia"]), self.alrededor(o))

    def ve(self, o):
        """dict(pal, pos, R, cara, tel, ficha, e) o None si el personaje no está animado."""
        if o["forma"] != "Personaje":
            return None
        if o.get("id") in self.fijas:
            return self.fijas[o["id"]]
        quien = o["texto"].split("|")[0]
        ropa = tela.prendas(quien)
        if not o.get("claves"):
            if not ropa:
                return None
            o = {**o, "claves": _quietas(o["texto"])}   # sin animar, pero con la ropa en su sitio
        cerca = self.alrededor(o) if ropa else None
        firma = quien, round(self.f, 3), self.suelta, self.prisa, cerca, *self.anim.values()
        v = self.memo.get(o["id"])
        if v and v["claves"] is o["claves"] and v["firma"] == firma:
            return v
        e, p = esqueleto(quien), pista(o, self.anim["largo"], self.anim["bucle"])
        c = p.antes(self.f)
        if self.suelta:   # en marcha: con la inercia ya calculada, y a medio camino entre dos fotogramas
            s = secuencia(o, self.anim, self.anim["inercia"])
            k = min(int(self.f), len(s) - 1)
            u, (pos, R) = self.f - k, s[k]
            if u > .02 and c["paso"] != "A saltos" and (k + 1 < len(s) or p.cierra):
                b = s[(k + 1) % len(s)]
                pos, R = pos * (1 - u) + b[0] * u, R * (1 - u) + b[1] * u
                x = R[:, :, 0] / np.linalg.norm(R[:, :, 0], axis=1, keepdims=True)
                y = R[:, :, 1] - x * (R[:, :, 1] * x).sum(1, keepdims=True)
                y /= np.linalg.norm(y, axis=1, keepdims=True)
                R = np.stack([x, y, np.cross(x, y)], 2)
        else:
            pos, R = e.articulaciones(*p.en(self.f))
        pal = e.paleta(pos, R)
        if ropa:
            if self.suelta and len(o["claves"]) > 1:
                t = self.telas(o)
                k = min(int(self.f), len(t) - 1)
                u, x = self.f - k, t[k]
                if u > .02 and c["paso"] != "A saltos" and (k + 1 < len(t) or p.cierra):
                    x = x * (1 - u) + t[(k + 1) % len(t)] * u
            else:
                x = _asentada(quien, pos, R, cerca, 20 if self.prisa else 44, round(self.f, 3), self.anim)
            pal = np.concatenate([pal, ropa.paleta(x, pos, R)])
        self.n += 1
        ficha = f"~{self.n}"
        v = self.memo[o["id"]] = self.fichas[ficha] = dict(pal=pal, pos=pos, R=R, cara=c["cara"], tel=c["base"] == "iPhone", ficha=ficha, e=e, claves=o["claves"], firma=firma)
        for k in list(self.fichas)[:-60]:
            del self.fichas[k]
        if len(self.memo) > 200:
            self.memo = {o["id"]: v}
        return v


def nueva():
    """Ajustes de una animación recién empezada."""
    return dict(fps=24, largo=72, bucle=True, inercia=True)


def ajustes(d):
    """Los ajustes leídos de un archivo, o los normales si falta algo o no valen."""
    a = nueva()
    if isinstance(d, dict):
        for k, lo, hi in (("fps", 6, 60), ("largo", 2, 7200)):
            if isinstance(d.get(k), int) and lo <= d[k] <= hi:
                a[k] = d[k]
        a.update({k: bool(d[k]) for k in ("bucle", "inercia") if k in d})
    return a


AHORA = Ahora()


# -------------------------------------------------------- movimientos ya hechos
def _piernas(n):
    p = Postura(n)
    return p, float(np.linalg.norm(p.de("legL") - p.de("shinL")) + np.linalg.norm(p.de("shinL") - p.de("footL")))


def _paso(n, u, corre):
    """Un instante del ciclo de andar o correr, sin moverse del sitio."""
    p, l = _piernas(n)
    suelo = {s: p.de("foot" + s).copy() for s in "LR"}
    s, c = math.sin(2 * math.pi * u), math.cos(2 * math.pi * u)
    if corre:
        p.gira("spine", (1, 0, 0), 11)
    p.mueve(np.array([.012 * s * l, (-.035 + .035 * math.cos(4 * math.pi * u)) * l * (1.8 if corre else 1) - (.03 * l if corre else 0), 0]), False)
    p.gira("hips", (0, 1, 0), 7 * c)
    for lado, f in (("L", u), ("R", u + .5)):
        f %= 1
        ancho = l * (.42 if corre else .30)
        if f < .5:   # apoyado: el pie va hacia atrás
            z, y, a = ancho * (1 - 4 * f), 0, -14 + 40 * max(0, f - .36) / .14 * .6 + 14 * min(1, f / .08)
        else:   # en el aire: sube y vuelve adelante
            g = (f - .5) * 2
            z, y, a = -ancho * math.cos(math.pi * g), math.sin(math.pi * g) * l * (.42 if corre else .15), 24 * (1 - g) ** 2 * (2 if corre else 1) - 14 * g
        p.alcanza("foot" + lado, suelo[lado] + (0, y + max(0, a) / 57 * l * .10, z))
        p.gira("foot" + lado, (1, 0, 0), a)
    p.gira("spine", (0, 1, 0), -12 * c)
    p.gira("neck", (0, 1, 0), 6 * c)
    for lado, m in (("L", 1), ("R", -1)):
        p.gira("arm" + lado, (1, 0, 0), m * c * (46 if corre else 26))
        p.gira("fore" + lado, (1, 0, 0), -75 if corre else -14 + m * c * 8)
        if corre:
            p.mano(lado, .8)
    return p


def _saludo(n, u):
    p = postura(n, dict(base="Saludo", giros={}, raiz=[0, 0, 0]))
    s = math.sin(2 * math.pi * u * 2)
    return p.gira("foreR", (0, 0, 1), 20 * s).gira("handR", (0, 0, 1), 12 * math.sin(2 * math.pi * u * 2 - .6)).gira("head", (0, 0, 1), 4 * math.sin(2 * math.pi * u)).gira("spine", (0, 0, 1), 2.5 * math.sin(2 * math.pi * u))


def _respira(n, u):
    p, l = _piernas(n)
    s = .5 - .5 * math.cos(2 * math.pi * u)
    p.mueve(np.array([0, -.012 * l * (1 - s), 0]))
    p.gira("chest", (1, 0, 0), -3.5 * s).gira("neck", (1, 0, 0), 3 * s)
    return p.gira("armL", (0, 0, 1), 3 * s).gira("armR", (0, 0, 1), -3 * s)


def _baila(n, u):
    p, l = _piernas(n)
    s, b = math.sin(2 * math.pi * u), abs(math.sin(2 * math.pi * u * 2))
    p.mueve(np.array([.085 * l * s, -.10 * l * b, 0]))
    p.gira("hips", (0, 0, 1), -7 * s).gira("spine", (0, 0, 1), 11 * s).gira("chest", (0, 1, 0), 14 * s).gira("head", (0, 0, 1), -9 * s)
    h = p.de("chest")
    for lado, m in (("L", 1), ("R", -1)):
        k = .5 + .5 * m * s
        p.alcanza("hand" + lado, h + np.array([m * .42 * l, (-.02 + .62 * k) * l, .34 * l]), False)
        p.mano(lado, .75 - .6 * k)
    return p


def _salta(n, u):
    p, l = _piernas(n)
    agacha = max(math.exp(-((u - .22) / .09) ** 2), .8 * math.exp(-((u - .80) / .07) ** 2))
    aire = max(0, 1 - ((u - .52) / .20) ** 2)
    p.mueve(np.array([0, -.34 * l * agacha, 0]))
    p.mueve(np.array([0, .75 * l * aire, 0]), False)
    p.gira("spine", (1, 0, 0), 24 * agacha - 6 * aire)
    for lado, m in (("L", 1), ("R", -1)):
        p.gira("arm" + lado, (1, 0, 0), 55 * agacha - 12 * aire).gira("arm" + lado, (0, 0, 1), m * 95 * min(1, aire * 1.4))
        if aire > 0:
            p.gira("foot" + lado, (1, 0, 0), 32 * aire)
    return p


def _cabeza(v, g):
    return lambda n, u: _piernas(n)[0].gira("neck", v, g * .4 * math.sin(4 * math.pi * u)).gira("head", v, g * math.sin(4 * math.pi * u))


# nombre -> (función(personaje, 0-1), segundos, cuántas claves, cara)
MOVIMIENTOS = {
    "Respirar": (_respira, 3.0, 4, "Normal"), "Saludar": (_saludo, 1.5, 12, "Feliz"), "Andar": (lambda n, u: _paso(n, u, False), 1.0, 12, "Normal"),
    "Correr": (lambda n, u: _paso(n, u, True), .667, 8, "Normal"), "Bailar": (_baila, 2.0, 16, "Feliz"), "Saltar": (_salta, 1.25, 15, "Feliz"),
    "Decir que sí": (_cabeza((1, 0, 0), 13), 1.5, 12, "Feliz"), "Decir que no": (_cabeza((0, 1, 0), 22), 1.5, 12, "Triste")}


def movimiento(nombre, n, fps, desde=0, hasta=None, avanza=False):
    """Claves de un movimiento ya hecho, repetido hasta llenar el tiempo pedido. Con avanza, al andar se recorre camino."""
    fn, seg, k, cara = MOVIMIENTOS[nombre]
    largo = max(k, round(seg * fps))
    veces = max(1, round((hasta - desde) / largo)) if hasta else 1
    ciclo = [fn(n, i / k) for i in range(k)]
    claves = {}
    for v in range(veces):
        for i in range(k + (v == veces - 1)):
            t = desde + round((v + i / k) * largo)
            c = claves[t] = ciclo[i % k].clave(t, cara)
            if avanza and nombre in ("Andar", "Correr"):
                zancada = _piernas(n)[1] * (.42 * 4 if nombre == "Correr" else .30 * 4)
                c["raiz"] = [c["raiz"][0], c["raiz"][1], round(c["raiz"][2] + zancada * (v + i / k), 5)]
    return [claves[t] for t in sorted(claves)]
