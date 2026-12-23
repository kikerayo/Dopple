"""Física de Dopple: cosas que caen, ruedan, chocan y se empujan.

Cada grupo de la escena es un cuerpo rígido hecho de piezas convexas (planos) o bolas. Aquí se prepara todo; los
choques los calcula fisica.cs, que va compilado en fisica.dll, porque en Python solo no daría tiempo.
"""
import ctypes as C
import hashlib
import math
import uuid
from pathlib import Path

import numpy as np

import motor as mt

GRAVEDAD, PASOS, DT = 18.0, 5, 1 / 60   # algo más que en la Tierra: a esta escala se siente mejor
DIR = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], float)
DIR /= np.linalg.norm(DIR, axis=1)[:, None]
LADOS = np.array([(math.cos(a), 0, math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)])
_formas = {}


def _calculo():
    """El cálculo de choques (fisica.dll, hecho en C#). .NET viene con Windows; se carga una vez."""
    if _dll:
        return _dll[0]
    # Se copia fuera: Windows no deja cargar una biblioteca que viene marcada como descargada de internet
    aqui = Path(__file__).with_name("fisica.dll").read_bytes()
    casa = Path.home() / ".dopple"
    casa.mkdir(exist_ok=True)
    f = casa / f"fisica_{hashlib.sha1(aqui).hexdigest()[:8]}.dll"
    if not f.exists() or f.stat().st_size != len(aqui):
        f.write_bytes(aqui)

    def guid(t):
        return (C.c_ubyte * 16).from_buffer_copy(uuid.UUID(t).bytes_le)

    def llama(p, i, *a):
        """El método número i de un objeto COM."""
        fn = C.WINFUNCTYPE(C.c_long, C.c_void_p, *[C.c_void_p] * len(a))(C.cast(C.cast(p, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))[i])
        r = fn(p, *[C.cast(x, C.c_void_p) if not isinstance(x, (int, type(None))) else x for x in a])
        if r < 0:
            raise OSError(f"No se pudo poner en marcha la física (0x{r & 0xffffffff:08x})")
    meta, info, casa_net, ret, sitio = C.c_void_p(), C.c_void_p(), C.c_void_p(), C.c_ulong(), C.c_int64()
    if C.WinDLL("mscoree").CLRCreateInstance(guid("9280188d-0e8e-4867-b30c-7fa83884e8de"), guid("d332db9e-b9b3-4125-8207-a14884f53216"), C.byref(meta)) < 0:
        raise OSError("Falta .NET en este Windows")
    llama(meta, 3, C.c_wchar_p("v4.0.30319"), guid("bd39d1d2-ba2f-486a-89b0-b4b0cb466891"), C.byref(info))
    llama(info, 9, guid("90f1a06e-7712-4762-86b5-7a5eba6bdb02"), guid("90f1a06c-7712-4762-86b5-7a5eba6bdb02"), C.byref(casa_net))
    llama(casa_net, 3)
    llama(casa_net, 11, C.c_wchar_p(str(f)), C.c_wchar_p("Fisica"), C.c_wchar_p("Entra"), C.c_wchar_p(str(C.addressof(sitio))), C.byref(ret))
    _dll.append(C.WINFUNCTYPE(C.c_int, C.POINTER(Datos))(sitio.value))
    return _dll[0]


_dll = []
_D = C.c_void_p


class Datos(C.Structure):
    """Lo que comparte con fisica.cs, en el mismo orden."""
    _fields_ = [(k, C.c_int) for k in ("n", "piezas", "K", "puntos", "suelo", "pasos", "reset", "contactos")] + [(k, C.c_double) for k in ("dt", "grav", "margen")] + \
               [(k, _D) for k in ("x", "q", "v", "w", "im", "ii", "R", "rebote", "roce", "lento", "golpe", "duerme", "planos", "bola", "centro", "alcance", "pts", "cuantos", "cp", "ini", "choco")]


def _pieza(o):
    """(planos (k,4), puntos (n,4: con radio), caja (mn,mx)) de una cosa, en sus medidas ya escaladas y sin girar."""
    k = (*mt.clave(o), *map(float, o["tam"]))
    if k in _formas:
        return _formas[k]
    p = np.unique(mt.malla_de(o)[0].round(4), axis=0).astype(float) * np.array(o["tam"], float)
    mn, mx = p.min(0), p.max(0)
    t = np.abs(o["tam"])
    if o["forma"] == "Esfera" and t.max() < t.min() * 1.05 and not (o["torcer"] or o["afilar"] or o["doblar"]):
        r = float(t.mean()) / 2
        f = np.zeros((0, 4)), np.array([[0, 0, 0, r]]), (mn, mx)
    else:
        redonda = o["forma"] in ("Cilindro", "Cono", "Cápsula", "Rosquilla", "Esfera")
        d = np.concatenate([DIR, LADOS]) if redonda else DIR
        if o["forma"] in ("Tejado", "Pirámide", "Cuña", "Rampa", "Cono"):   # también las caras inclinadas de verdad
            n = np.unique((mt.malla_de(o)[1].astype(float) / np.array(o["tam"], float)).round(3), axis=0)
            n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            d = np.concatenate([d, n[:: max(1, len(n) // 24)]])
        s = p @ d.T
        planos = np.concatenate([d, -s.max(0)[:, None]], 1)
        gordo = float(min(.05, .15 * max(1e-3, (mx - mn).min())))   # puntos metidos hacia dentro y con ese radio: esquinas romas que apoyan bien
        cual, primera = np.unique(s.argmax(0), return_index=True)
        pts = p[cual] - gordo * d[primera]
        if o["forma"] == "Cubo":   # y puntos por las aristas largas, para que no se cuelen las cosas finas
            mn2, mx2 = mn + gordo, mx - gordo
            esq = np.array([[(mn2, mx2)[a][0], (mn2, mx2)[b][1], (mn2, mx2)[c][2]] for a in (0, 1) for b in (0, 1) for c in (0, 1)])
            pts = esq
            for i in range(3):
                veces = min(5, int((mx - mn)[i] / max(.35, np.median(mx - mn) * .6)))
                for c in esq[esq[:, i] < mx2[i] - 1e-6]:
                    for j in range(1, veces):
                        q = c.copy()
                        q[i] += (mx2 - mn2)[i] * j / veces
                        pts = np.vstack([pts, q])
        f = planos, np.concatenate([pts, np.full((len(pts), 1), gordo)], 1), (mn, mx)
    if len(_formas) > 600:
        _formas.clear()
    _formas[k] = f
    return f


class Mundo:
    """La escena en marcha. mats() da las matrices para dibujarla; la escena original no se toca."""

    def __init__(self, objs, suelo=True, quieto=()):
        self.objs = [o for o in objs if not o["oculto"]]
        self.suelo, self.t, self.sobra, self.agarre, self.golpes = suelo, 0.0, 0.0, None, []
        grupos = {}
        for o in self.objs:
            grupos.setdefault(o["grupo"] or -o["id"], []).append(o)
        n = len(grupos)
        self.x, self.q, self.v, self.w = np.zeros((n, 3)), np.tile([0, 0, 0, 1.0], (n, 1)), np.zeros((n, 3)), np.zeros((n, 3))
        self.im, self.ii, self.lento, self.duerme = np.zeros(n), np.zeros((n, 3, 3)), np.zeros(n), np.zeros(n, "u1")   # inversas de masa e inercia (en reposo)
        self.masa, self.rebote, self.roce, self.movil = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n, bool)
        self.R = np.tile(np.eye(3), (n, 1, 1))
        self.firma = [tuple((o["id"], *o["pos"], *o["rot"]) for o in g) for g in grupos.values()]   # quién es cada cuerpo y dónde está en la escena
        self.sitios = {k: b for b, k in enumerate(self.firma)}
        self.piezas, self.de = [], {}   # (cuerpo, cosa, planos, puntos, radio de la bola)
        for b, g in enumerate(grupos.values()):
            fijo = any(o["fijo"] for o in g) or any(o["id"] in quieto for o in g)
            self.movil[b] = any(o["anima"] != "Quieto" for o in g)   # con animación propia: se mueve sola y empuja
            ms, cs, es = [], [], []
            for o in g:
                pl, pt, (mn, mx) = _pieza(o)
                R, t = mt.rotacion(o["rot"]), mx - mn
                m = max(1e-4, float(np.prod(np.maximum(t, .02))) * (.52 if not len(pl) else 1) * o["peso"] * (.6 + 2 * o["metal"]))
                ms.append(m), cs.append(np.array(o["pos"], float) + R @ ((mn + mx) / 2)), es.append((R, t))
            M = sum(ms)
            c = sum(m * x for m, x in zip(ms, cs)) / M
            I = np.zeros((3, 3))
            for o, m, x, (R, t) in zip(g, ms, cs, es):
                d = x - c
                I += m * (R @ np.diag([t[1] ** 2 + t[2] ** 2, t[0] ** 2 + t[2] ** 2, t[0] ** 2 + t[1] ** 2]) @ R.T / 12 + (d @ d) * np.eye(3) - np.outer(d, d))
            self.x[b], self.masa[b] = c, M
            if not fijo and not self.movil[b]:
                self.im[b] = 1 / M
                if not any(o["forma"] == "Personaje" for o in g):   # los personajes no se caen de lado
                    self.ii[b] = np.linalg.inv(I + np.eye(3) * 1e-6 * M)
            self.rebote[b], self.roce[b] = max(o["rebote"] for o in g), float(np.mean([o["roce"] for o in g]))
            for o in g:
                pl, pt, caja = _pieza(o)
                R, p = mt.rotacion(o["rot"]), np.array(o["pos"], float) - c
                a = np.concatenate([pl[:, :3] @ R.T, (pl[:, 3] - (pl[:, :3] @ R.T) @ p)[:, None]], 1) if len(pl) else pl
                self.de[o["id"]] = b, p, mt.matriz(o)
                self.piezas.append((b, o, a, np.concatenate([pt[:, :3] @ R.T + p, pt[:, 3:]], 1), 0 if len(pl) else pt[0, 3]))
        self.nuevo = {o["id"]: mt.matriz(o) for o in self.objs}
        self._juntar()
        self.x0, self.R0 = self.x.copy(), self.R.copy()

    def _juntar(self):
        """Las piezas en tablas, para calcularlas todas a la vez."""
        P = self.piezas
        K = max([len(p[2]) for p in P] + [1])
        self.planos = np.full((len(P), K, 4), 0.0)
        self.planos[:, :, 3] = -1e9
        for i, p in enumerate(P):
            self.planos[i, :len(p[2])] = p[2]
        self.bola = np.array([p[4] for p in P], float)
        self.centro = np.array([p[3][0, :3] if p[4] else (p[3][:, :3].min(0) + p[3][:, :3].max(0)) / 2 for p in P]).reshape(-1, 3)
        self.alcance = np.array([p[4] or np.linalg.norm(p[3][:, :3] - c, axis=1).max() for p, c in zip(P, self.centro)], float)
        self.cp = np.array([p[0] for p in P], int)
        self.pts = np.concatenate([p[3] for p in P]) if P else np.zeros((0, 4))
        self.dp = np.repeat(np.arange(len(P)), [len(p[3]) for p in P])
        self.ini = np.cumsum([0] + [len(p[3]) for p in P])

        n = len(self.x)
        self.golpe, self.choco, self.cuantos = np.zeros(n), np.zeros(n, "i4"), np.array([len(p[2]) for p in P], "i4")
        self.d = Datos(n=n, piezas=len(P), K=K, puntos=len(self.pts), suelo=int(self.suelo), pasos=PASOS, reset=1, grav=GRAVEDAD, margen=.02)
        for k in ("x", "q", "v", "w", "im", "ii", "R", "rebote", "roce", "lento", "golpe", "duerme", "planos", "bola", "centro", "alcance", "pts", "cuantos", "cp", "ini", "choco"):
            a = np.ascontiguousarray(getattr(self, k), {"duerme": "u1", "cuantos": "i4", "cp": "i4", "ini": "i4", "choco": "i4"}.get(k, "f8"))
            setattr(self, k, a)   # las dos partes miran la misma memoria
            setattr(self.d, k, a.ctypes.data)

    def paso(self, dt=DT, mats=None):
        """Avanza un instante."""
        if not len(self.x):
            return
        hechos = set()
        for i, m in (mats or {}).items():   # lo que tiene animación propia va por donde le toca, y empuja
            b, _, m0 = self.de.get(i, (None,) * 3)
            if b is None or not self.movil[b] or b in hechos:
                continue
            hechos.add(b)
            g = m @ np.linalg.inv(m0)
            giro = g[:3, :3] / np.cbrt(max(1e-9, abs(np.linalg.det(g[:3, :3]))))
            self.v[b] = ((g @ np.append(self.x0[b], 1))[:3] - self.x[b]) / dt
            e = giro @ self.R[b].T   # lo que falta por girar
            u = np.array([e[2, 1] - e[1, 2], e[0, 2] - e[2, 0], e[1, 0] - e[0, 1]]) / 2
            self.w[b] = u / dt
        if self.agarre:   # el ratón tira de la cosa
            b, p, z = self.agarre
            self.despierta(b)
            self.v[b] = self.v[b] * .3 + (z - self.x[b] - self.R[b] @ p) * 9
            self.w[b] *= .9
        self.d.dt = dt
        if _calculo()(C.byref(self.d)) < 0:
            raise OSError("La física ha fallado")
        self.d.reset = 0
        self.t += dt

    def hereda(self, otro):
        """Sigue por donde iba el mundo de antes en lo que no ha cambiado de sitio en la escena."""
        for b, k in enumerate(self.firma):
            a = otro.sitios.get(k)
            if a is None or not np.allclose(self.x0[b], otro.x0[a], atol=.5):
                continue
            self.R[b] = otro.R[a]
            self.q[b] = otro.q[a]
            self.x[b] = otro.x[a] + self.x0[b] - otro.x0[a]
            self.v[b], self.w[b] = otro.v[a] * (self.im[b] > 0), otro.w[a] * (self.im[b] > 0)
            if otro.agarre and otro.agarre[0] == a and self.im[b] > 0:
                self.agarre = [b, otro.agarre[1], otro.agarre[2]]
        self.sobra = otro.sobra

    def despierta(self, b=None):
        if b is None:
            self.duerme[:] = 0
            self.lento[:] = 0
        else:
            self.duerme[b], self.lento[b] = 0, 0
            d = np.linalg.norm(self.x - self.x[b], axis=1)   # y a sus vecinos, que igual se apoyaban en él
            cerca = d < 3 + self.alcance.max(initial=0)
            self.duerme[cerca] = 0
            self.lento[cerca] = 0

    def avanza(self, dt, mats=None):
        """Avanza el tiempo real que haya pasado, sin querer recuperar lo que se perdió."""
        self.sobra = min(self.sobra + dt, 3 * DT)
        golpes = []
        while self.sobra >= DT:
            self.sobra -= DT
            self.paso(DT, mats)
            golpes += [(float(self.golpe[b]), self.x[b].copy()) for b in np.flatnonzero(self.golpe > 1.5)]
        self.golpes = golpes

    def mats(self):
        """{id: matriz} de cada cosa ahora mismo."""
        r = dict(self.nuevo)
        cuales = [(i, b, m) for i, (b, _, m) in self.de.items() if self.im[b] > 0 or self.movil[b] or self.x[b, 1] < -50]
        if cuales:
            b = np.array([c[1] for c in cuales])
            g = np.zeros((len(b), 4, 4))
            g[:, :3, :3] = self.R[b] @ self.R0[b].transpose(0, 2, 1)
            g[:, :3, 3] = self.x[b] - np.einsum("nij,nj->ni", g[:, :3, :3], self.x0[b])
            g[:, 3, 3] = 1
            for (i, _, _), m in zip(cuales, g @ np.array([c[2] for c in cuales])):
                r[i] = m
        return r

    # --- manejarlo
    def coge(self, i, punto):
        b = self.de[i][0]
        if self.im[b] > 0:
            self.agarre = [b, self.R[b].T @ (np.asarray(punto, float) - self.x[b]), np.asarray(punto, float)]
            return True
        return False

    def empuja(self, b, dv, w=None):
        if self.im[b] > 0:
            self.despierta(b)
            self.v[b] += dv
            if w is not None:
                self.w[b] += w

    def explota(self, punto, fuerza=9.0, radio=6.0):
        """Todo lo de alrededor sale volando."""
        for b in range(len(self.x)):
            d = self.x[b] - punto
            l = float(np.linalg.norm(d))
            if l < radio and self.im[b] > 0:
                k = fuerza * (1 - l / radio)
                self.empuja(b, d / max(l, .2) * k + np.array([0, k * .7, 0]), np.random.default_rng(b).uniform(-4, 4, 3) * (self.ii[b].any()))

    # --- para el jugador
    def choca(self, c, r, salvo=-1):
        """Lo que toca una bola en c de radio r: [(hondo, normal hacia fuera, cuerpo, cosa)]."""
        if not len(self.piezas):
            return []
        R, x = self.R[self.cp], self.x[self.cp]
        cen = x + np.einsum("nij,nj->ni", R, self.centro)
        s = np.flatnonzero((((cen - c) ** 2).sum(1) < (self.alcance + r) ** 2) & (self.cp != salvo))
        f = []
        for k in s:
            b, o, pl, _, bola = self.piezas[k]
            l = R[k].T @ (c - x[k])
            if bola:
                u = l - self.centro[k]
                d = float(np.linalg.norm(u))
                no, d = u / d if d > 1e-6 else np.array([0, 1.0, 0]), d - bola
            else:
                h = pl[:, :3] @ l + pl[:, 3]
                e = int(h.argmax())
                d, no = float(h[e]), pl[e, :3]
                if d > r:
                    continue
                if d > 0:
                    z = l.copy()
                    for _ in range(12):
                        h = pl[:, :3] @ z + pl[:, 3]
                        e = int(h.argmax())
                        if h[e] < 1e-5:
                            break
                        z = z - h[e] * pl[e, :3]
                    u = l - z
                    q = float(np.linalg.norm(u))
                    if q > 1e-6:
                        d, no = q, u / q
            if d < r:
                f.append((r - d, R[k] @ no, int(b), o))
        return f

    def rayo(self, a, d, largo):
        """A qué distancia tropieza un rayo con algo (o largo). Sirve para que la cámara no atraviese paredes."""
        mejor = largo
        if not len(self.piezas):
            return mejor
        c = self.x[self.cp] + np.einsum("nij,nj->ni", self.R[self.cp], self.centro) - a
        t = np.clip(c @ d, 0, largo)
        for k in np.flatnonzero(((c - t[:, None] * d) ** 2).sum(1) < self.alcance ** 2):   # solo las que tiene a mano
            b, o, pl, _, bola = self.piezas[k]
            if o["alfa"] < .5 or o.get("papel") == "Moneda":
                continue
            l, u = self.R[b].T @ (a - self.x[b]), self.R[b].T @ d
            if bola:
                m = l - self.centro[k]
                B, C = m @ u, m @ m - bola * bola
                D = B * B - C
                if D > 0 and C > 0 and 0 < -B - math.sqrt(D) < mejor:
                    mejor = -B - math.sqrt(D)
                continue
            n, h = pl[:, :3] @ u, pl[:, :3] @ l + pl[:, 3]
            with np.errstate(divide="ignore", invalid="ignore"):
                t = -h / n
            if ((np.abs(n) < 1e-9) & (h > 0)).any():
                continue
            en, sal = t[n < -1e-9].max(initial=-1e9), t[n > 1e-9].min(initial=1e9)
            if 0 < en < sal and en < mejor:
                mejor = en
        return mejor
