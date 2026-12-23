"""Ropa y accesorios con física: faldas de tela y cosas que cuelgan.

La falda es una malla de nudos (columnas alrededor, filas hacia abajo) cogida a la cintura. Los nudos no se estiran, pesan,
intentan volver a su forma y no pueden entrar en las piernas, en otros personajes, en cajas y bolas ni en el suelo.
Cada nudo hace de hueso: la malla del personaje se mueve con ellos igual que con los demás huesos.
"""
import math
from functools import lru_cache

import numpy as np

import personajes as per

COLS, FILAS = 14, 5
FALDAS = ("skirt", "peplum")
CUELGAN = {"tie": 3, "scarf": 3, "colas": 2, "bell": 1, "bow": 1}   # accesorio -> en cuántos trozos se dobla
BLANDO = ("hair", "ring", "beads", "whiskers", "brim", "bangL", "bangR", "tail", "ears", "inner", "orejas", "lazo", "nudo", "colas", "tie", "flower", "scarf", "bell", "bow", "phones", "seam") + FALDAS
DT, VUELTAS, HOLGURA = 1 / 60, 3, .010


def _une(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _entre(a, b):
    """Giros más cortos que llevan las direcciones a a las b (muchas a la vez)."""
    a, b = _une(a), _une(b)
    v, c = np.cross(a, b), (a * b).sum(-1)
    k = np.zeros(a.shape[:-1] + (3, 3))
    k[..., 0, 1], k[..., 0, 2], k[..., 1, 0], k[..., 1, 2], k[..., 2, 0], k[..., 2, 1] = -v[..., 2], v[..., 1], v[..., 2], -v[..., 0], -v[..., 1], v[..., 0]
    return np.eye(3) + k + k @ k / np.maximum(1 + c, .05)[..., None, None]


# ------------------------------------------------------------------- cuerpos
class Cuerpo:
    """El bulto de un personaje, sin pelo ni ropa suelta: cápsulas en brazos y piernas, y elipsoides en lo demás."""

    def __init__(self, n):
        d = per._datos(n)
        self.nombres = nom = [str(x) for x in d["huesos"]]
        ix, v, rep = {x: i for i, x in enumerate(nom)}, d["pos"], d["reposo"].astype(float)
        dueno = d["hueso"][np.arange(len(v)), d["peso"].argmax(1)]
        duro = np.ones(len(v), bool)
        if "pieza" in d:
            duro = ~np.isin(d["pieza"], [i for i, x in enumerate(d["piezas"]) if str(x) in BLANDO])
        self.caps, self.elip = [], []   # (hueso, a, b, ra, rb) y (hueso, centro, radios), en reposo
        for h, sig in (("arm", "fore"), ("fore", "hand"), ("leg", "shin"), ("shin", "foot")):
            for s in "LR":
                q = v[duro & (dueno == ix[h + s])]
                if len(q) < 20:
                    continue
                a, b = rep[ix[h + s]], rep[ix[sig + s]]
                u = (b - a) / np.linalg.norm(b - a)
                t = (q - a) @ u / np.linalg.norm(b - a)
                r = np.linalg.norm(q - a - np.outer((q - a) @ u, u), axis=1)
                ra, rb = (float(np.percentile(r[k], 80)) if k.sum() > 8 else float(np.percentile(r, 60)) for k in (t < .4, t > .6))
                self.caps.append((ix[h + s], a, b, ra, rb))
        grupos = [(ix[h], dueno == ix[h]) for h in ("hips", "spine", "chest", "neck", "footL", "footR") if h in ix]
        for s in "LR":
            dedos = [ix[x] for x in nom if x[-1] == s and x.startswith(("hand", "thumb", "index", "middle", "ring", "pinky"))]
            grupos.append((ix["hand" + s], np.isin(dueno, dedos)))
        cab = dueno == ix["head"]
        if "pieza" in d:   # cabeza y sombrero, por separado
            som = np.isin(d["pieza"], [i for i, x in enumerate(d["piezas"]) if str(x) == "hat"])
            grupos += [(ix["head"], cab & ~som), (ix["head"], cab & som)]
        else:
            grupos.append((ix["head"], cab))
        for i, k in grupos:
            q = v[k & duro]
            if len(q) > 20:
                a, b = np.percentile(q, 1.5, axis=0), np.percentile(q, 98.5, axis=0)
                self.elip.append((i, (a + b) / 2, np.maximum((b - a) / 2, .012)))
        self.rep = rep
        self.ic, self.ie = np.array([c[0] for c in self.caps], int), np.array([c[0] for c in self.elip], int)
        self.A, self.B = np.array([c[1] for c in self.caps]).reshape(-1, 3), np.array([c[2] for c in self.caps]).reshape(-1, 3)
        self.ra, self.rb = np.array([c[3] for c in self.caps]), np.array([c[4] for c in self.caps])
        self.C, self.S = np.array([c[1] for c in self.elip]).reshape(-1, 3), np.array([c[2] for c in self.elip]).reshape(-1, 3)

    def en(self, e, pos, R):
        """Los bultos con esa postura: (A, B, ra, rb, centros, giros, radios)."""
        k = e.K.mean(1)
        lleva = lambda i, p: pos[i] + np.einsum("nij,nj->ni", R[i], (p - self.rep[i]) * e.K[i])
        return lleva(self.ic, self.A), lleva(self.ic, self.B), self.ra * k[self.ic], self.rb * k[self.ic], lleva(self.ie, self.C), R[self.ie], self.S * e.K[self.ie]


@lru_cache(20)
def cuerpo(n):
    return Cuerpo(n)


def lleva_a(b, M):
    """Los mismos bultos vistos desde otro sitio (matriz 4x4)."""
    A, B, ra, rb, C, G, S = b
    k = abs(np.linalg.det(M[:3, :3])) ** (1 / 3)
    m = lambda p: p @ M[:3, :3].T + M[:3, 3]
    return m(A), m(B), ra * k, rb * k, m(C), (M[:3, :3] / k) @ G, S * k


def cerca(b, mn, mx):
    """Solo los bultos que tocan esa caja."""
    A, B, ra, rb, C, G, S = b
    r = np.maximum(ra, rb)[:, None] + HOLGURA
    i = ((np.minimum(A, B) - r < mx) & (np.maximum(A, B) + r > mn)).all(1)
    r = S.max(1, keepdims=True) + HOLGURA
    j = ((C - r < mx) & (C + r > mn)).all(1)
    return A[i], B[i], ra[i], rb[i], C[j], G[j], S[j]


def junta(bs):
    return tuple(np.concatenate(x) for x in zip(*bs))


# --------------------------------------------------------------------- prendas
class Prendas:
    """Los nudos de todo lo que lleva suelto un personaje, y qué puntos de su malla cogen."""

    def __init__(self, n):
        d = per._datos(n)
        import huesos
        self.n, self.e = n, huesos.esqueleto(n)
        ix, v = self.e.ix, d["pos"].astype(float)
        nom = [str(x) for x in d["piezas"]]
        w = d["peso"] / d["peso"].sum(1, keepdims=True).astype(float)
        self.hueso, self.peso = d["hueso"].astype("u1").copy(), w.astype("f4")
        self.base = len(self.e.padre)
        X, padre, fijo, arriba, muelle, freno = [], [], [], [], [], []   # por nudo
        pares, blandos = [], []   # (i, j, cuánto se resiste a encoger)
        self.falda = None
        fal = np.isin(d["pieza"], [i for i, x in enumerate(nom) if x in FALDAS])
        if fal.any():
            q = v[fal]
            y0 = float(q[:, 1].min())
            y1 = min(.93, float(q[:, 1].max()) - .02)
            ang = np.arctan2(q[:, 0], q[:, 2]) % (2 * math.pi)
            r = np.hypot(q[:, 0], q[:, 2])
            ys = np.linspace(y1, y0, FILAS)
            G = np.empty((FILAS, COLS, 3))
            for f, y in enumerate(ys):
                for c in range(COLS):
                    a = 2 * math.pi * c / COLS
                    cerca = (np.abs((ang - a + math.pi) % (2 * math.pi) - math.pi) < .30) & (np.abs(q[:, 1] - y) < .035)
                    G[f, c] = math.sin(a), 0, math.cos(a)
                    G[f, c] *= np.percentile(r[cerca], 85) if cerca.sum() > 3 else (np.linalg.norm(G[f - 1, c, [0, 2]]) if f else .1)
                    G[f, c, 1] = y
            k = lambda f, c: f * COLS + c % COLS
            for f in range(FILAS):
                for c in range(COLS):
                    X.append(G[f, c]), padre.append(ix["hips"]), fijo.append(f == 0), arriba.append(k(f - 1, c) if f else -1)
                    muelle.append((0, .34, .16, .10, .08)[f]), freno.append(.90)
                    if f:
                        pares.append((k(f - 1, c), k(f, c), 1.0))
                        pares.append((k(f, c), k(f, c + 1), .12))
                        pares.append((k(f - 1, c), k(f, c + 1), .05)), pares.append((k(f, c), k(f - 1, c + 1), .05))
            # Cuánto acompaña cada nudo a cada muslo: lo mismo que los puntos de la malla que tiene cerca
            Y = G.reshape(-1, 3)
            i = ((Y[:, None] - q) ** 2).sum(2).argsort(1)[:, :24]
            hq, wq = d["hueso"][fal], w[fal]
            self.piernas = [ix["legL"], ix["legR"]]
            self.sigue = np.stack([(wq * (hq == b)).sum(1)[i].mean(1) for b in self.piernas], 1)
            self.sigue[:COLS] = 0
            centro = len(X)   # de aquí cuelga el forro: cierra la falda por dentro, siempre
            X.append(np.array([0, y0, 0.])), padre.append(ix["hips"]), fijo.append(True), arriba.append(-1), muelle.append(0), freno.append(.9)
            self.falda = centro
            # cada punto de la malla, entre los cuatro nudos que lo rodean
            fc = ang / (2 * math.pi) * COLS
            c0 = np.floor(fc).astype(int)
            fc = fc - c0
            ff = np.clip((y1 - q[:, 1]) / (y1 - y0) * (FILAS - 1), 0, FILAS - 1 - 1e-6)
            f0 = np.floor(ff).astype(int)
            ff = ff - f0
            h = np.stack([k(f0, c0), k(f0, c0 + 1), k(f0 + 1, c0), k(f0 + 1, c0 + 1)], 1)
            pw = np.stack([(1 - ff) * (1 - fc), (1 - ff) * fc, ff * (1 - fc), ff * fc], 1)
            pared = np.hypot(*G[-1, :, [0, 2]])
            rho = np.clip(r / np.maximum(pared[c0 % COLS] * (1 - fc) + pared[(c0 + 1) % COLS] * fc, 1e-6), 0, 1)
            dentro = (q[:, 1] < y0 + .012) & (rho < .93)
            h[dentro] = np.stack([k(FILAS - 1, c0), k(FILAS - 1, c0 + 1), np.full(len(q), centro), np.full(len(q), centro)], 1)[dentro]
            pw[dentro] = np.stack([rho * (1 - fc), rho * fc, 1 - rho, rho * 0], 1)[dentro]
            alto = q[:, 1] > y1
            i = np.flatnonzero(fal)
            self.hueso[i[~alto]] = (h[~alto] + self.base).astype("u1")
            self.peso[i[~alto]] = pw[~alto]
            # lo de encima de la primera fila va con la cadera, igual que esa fila: así no se abre una raja
            self.hueso[i[alto]], self.peso[i[alto]] = np.array([ix["hips"], 0, 0, 0], "u1"), np.array([1, 0, 0, 0], "f4")
        self.cadenas = []
        for p, x in enumerate(nom):
            if x not in CUELGAN:
                continue
            i = np.flatnonzero(d["pieza"] == p)
            q = v[i]
            if x == "scarf":   # solo la punta que cuelga: lo del cuello va con el pecho
                i = i[q[:, 1] < 1.215]
                q = v[i]
            if len(i) < 12:
                continue
            cuelga = int(np.bincount(d["hueso"][i, d["peso"][i].argmax(1)]).argmax())
            m = CUELGAN[x]
            y1, y0 = q[:, 1].max(), q[:, 1].min()
            ys = np.linspace(y1, y0, m + 1)
            pr = len(X)
            for j, y in enumerate(ys):
                c = q[np.abs(q[:, 1] - y) < max(.006, (y1 - y0) / m * .35)]
                X.append(np.array([*((c.min(0) + c.max(0)) / 2)[[0]], y, ((c.min(0) + c.max(0)) / 2)[2]]))
                padre.append(cuelga), fijo.append(j == 0), arriba.append(pr + j - 1 if j else -1), muelle.append(.05 if m > 1 else .03), freno.append(.965)
                if j:
                    pares.append((pr + j - 1, pr + j, 1.0))
            f = np.clip((y1 - q[:, 1]) / (y1 - y0) * m, 0, m - 1e-6)
            # Un trozo se mueve con el nudo de abajo; en las juntas, a medias con el siguiente
            t = np.clip(f - .5, 0, m - 1)
            j = np.minimum(np.floor(t).astype(int), m - 1)
            u = t - j
            self.hueso[i] = np.stack([pr + j + 1, pr + np.minimum(j + 2, m), np.zeros(len(i), int), np.zeros(len(i), int)], 1) + [self.base, self.base, 0, 0]
            self.peso[i] = np.stack([1 - u, u, u * 0, u * 0], 1)
            self.cadenas.append((x, pr, m + 1))
        self.vacia = not X
        if self.vacia:
            return
        self.X0, self.padre = np.array(X), np.array(padre)
        self.fijo, self.arriba = np.array(fijo), np.array(arriba)
        self.hay = self.arriba >= 0
        self.muelle, self.freno = np.array(muelle)[:, None], np.array(freno)[:, None]
        self.i, self.j, self.enc = np.array([p[0] for p in pares]), np.array([p[1] for p in pares]), np.array([p[2] for p in pares])
        # Reparto de cada corrección entre los nudos que toca, como una matriz: es lo más rápido con tan pocos
        N, P = len(X), len(pares)
        self.S, inv = np.zeros((N, P)), np.where(self.fijo, 0, 1.0)
        s = np.maximum(inv[self.i] + inv[self.j], 1e-9)
        self.S[self.i, np.arange(P)], self.S[self.j, np.arange(P)] = inv[self.i] / s, -inv[self.j] / s
        self.S /= np.maximum(1, np.abs(self.S).sum(1, keepdims=True) * .55)
        self.k = self.e.K.mean(1)[self.padre]
        self.largo = np.linalg.norm((self.X0[self.i] - self.X0[self.j]), axis=1) * self.k[self.i]
        self.suelto, self.pier = ~self.fijo, []
        self._encoge_cuerpo()

    def _encoge_cuerpo(self):
        """Los bultos propios se quedan por debajo de la ropa en reposo: de pie, la ropa está exactamente como se modeló."""
        e, c = self.e, cuerpo(self.n)
        Q = np.tile(np.eye(3), (self.base, 1, 1))
        pos = np.array([np.zeros(3)] * self.base)
        for i, p in enumerate(e.padre):
            pos[i] = e.reposo[i] if p < 0 else pos[p] + e.off[i]
        self.rep = pos, Q
        b = list(c.en(e, pos, Q))
        P = self.meta(pos, Q)[self.suelto]
        A, B, ra, rb, C, G, S = b
        if len(A):
            ab = B - A
            t = np.clip(((P[:, None] - A) * ab).sum(2) / (ab * ab).sum(1), 0, 1)
            d = np.linalg.norm(P[:, None] - A - ab * t[..., None], axis=2) - HOLGURA
            self.fc = np.clip((d / (ra + (rb - ra) * t)).min(0), .3, 1)
        else:
            self.fc = np.ones(0)
        u = np.einsum("eji,nej->nei", G, P[:, None] - C) / (S + HOLGURA)
        self.fe = np.clip(np.linalg.norm(u, axis=2).min(0), .3, 1)
        # De qué lado de cada muslo y pierna cae cada nudo, visto desde ese hueso: la pierna lo empuja siempre hacia ahí y nunca lo atraviesa
        self.pier = [i for i, x in enumerate(c.caps) if e.nombres[x[0]].startswith(("leg", "shin"))] if self.falda is not None else []
        if self.pier:
            P = self.meta(pos, Q)[:self.falda]
            a, b = c.A[self.pier], c.B[self.pier]
            eje = _une(b - a)
            d = P[:, None] - a
            d = d - eje * (d * eje).sum(2, keepdims=True)
            centro = np.abs(P[:, None, 0]) < .03   # los de delante y detrás, rectos: ni a un muslo ni al otro
            d[..., 0] = np.where(centro, 0, d[..., 0])
            # Por delante y por detrás, sobre todo hacia delante y hacia atrás: así un muslo que sube levanta la tela
            d[..., 2] = np.where(np.abs(P[:, None, 2]) > .45 * np.abs(P[:, None, 0]), np.sign(P[:, None, 2]) * np.maximum(np.abs(d[..., 2]), 2.2 * np.abs(d[..., 0])), d[..., 2])
            self.lado = _une(d)
            self.eje = eje

    def propio(self, pos, R):
        A, B, ra, rb, C, G, S = cuerpo(self.n).en(self.e, pos, R)
        return A, B, ra * self.fc, rb * self.fc, C, G, (S + HOLGURA) * self.fe[:, None] - HOLGURA

    def aparta(self, y, piernas):
        """Saca la falda de las piernas propias, por el lado que le toca a cada nudo."""
        A, B, r0, r1, N = piernas
        n = self.falda
        p = y[COLS:n]
        ab, d = B - A, p[:, None] - A
        t = np.clip((d * ab).sum(2) / (ab * ab).sum(1), -.15, 1)
        d = d - ab * t[..., None]
        r, dd = r0 + (r1 - r0) * np.maximum(t, 0) + HOLGURA, (d * d).sum(2)
        dentro = dd < r * r
        if dentro.any():
            u = N[:, COLS:].transpose(1, 0, 2)
            k = (d * u).sum(2)
            s = np.where(dentro, np.minimum(-k + np.sqrt(np.maximum(0, k * k - dd + r * r)), .04), 0)
            i, m = s.argmax(1), np.arange(len(p))
            y[COLS:n] = p + s[m, i][:, None] * u[m, i]
        return y

    def meta(self, pos, R, cuanto=None):
        """Dónde estaría cada nudo si la ropa fuera dura. cuanto: por columna de la falda, si acompaña a los muslos (1) o cuelga de la cadera (0)."""
        p, e = self.padre, self.e
        x = pos[p] + np.einsum("nij,nj->ni", R[p], (self.X0 - e.reposo[p]) * e.K[p])
        if self.falda is not None:   # el forro sube hasta la entrepierna
            if cuanto is not None:
                n, y = self.falda, x[:self.falda].copy()
                for j, b in enumerate(self.piernas):
                    y += ((pos[b] + ((self.X0[:n] - e.reposo[b]) * e.K[b]) @ R[b].T) - x[:n]) * self.sigue[:, j:j + 1]
                x[:n] += (y - x[:n]) * np.tile(cuanto, FILAS)[:, None]
            i = p[self.falda]
            x[self.falda] = pos[i] + R[i] @ ((np.array([0, .80, 0]) - e.reposo[i]) * e.K[i])
        return x

    def reparto(self, pos, R, otros):
        """Qué columnas de la falda acompañan a los muslos: todas, menos las que ahí se meterían en otro cuerpo."""
        if self.falda is None:
            return None
        k = np.ones(COLS)
        if otros is not None:
            q = self.meta(pos, R, k)[:self.falda]
            choque = np.linalg.norm(choca(q, otros) - q, axis=1).reshape(FILAS, COLS)[1:].max(0)
            k = 1 - np.clip(choque / .02, 0, 1)
            k = np.minimum(k, np.minimum(np.roll(k, 1), np.roll(k, -1)) * .5 + .5)
        return k

    def paso(self, x, v, pos, R, bultos, abajo, caja=None, suelo=None, dt=DT, viento=None, cuanto=None, M=None):
        """Avanza un instante. Devuelve los nudos y su velocidad."""
        M, Rp = self.meta(pos, R, cuanto) if M is None else M, R[self.padre]
        lib, ar = self.suelto, self.arriba
        # de pie, el peso ya está en la forma del dibujo: solo cuenta lo que se inclina el cuerpo
        cae = -Rp[:, :, 1]
        g = 9.8 * (abajo - cae * np.maximum(0, cae @ abajo)[:, None])
        v = v * self.freno + g * dt * .8
        if viento is not None:
            v = v + viento * dt
        r = np.linalg.norm(v, axis=1, keepdims=True)
        v = v * np.minimum(1, 5 / np.maximum(r, 1e-9))
        y = np.where(lib[:, None], x + v * dt, M)
        D = (M - M[ar])
        piernas = None
        if self.pier:
            i, Rh = self.pier, R[self.padre[0]]
            q, w = self.eje @ Rh.T, bultos[1][i] - bultos[0][i]
            # con la pierna doblada, un poco más de holgura: la tela entre dos nudos va recta y la rodilla asomaría
            mas = .024 * self.k[0] * np.clip((1 - (q * _une(w)).sum(1)) / .06, 0, 1)
            piernas = bultos[0][i], bultos[1][i], bultos[2][i] + mas, bultos[3][i] + mas, np.einsum("pij,npj->pni", _entre(q, w) @ Rh, self.lado)
        for vuelta in range(VUELTAS):
            # cada nudo quiere seguir la dirección de la prenda desde el nudo de arriba
            f = np.where(self.hay[:, None], y[ar] + D - y, 0)
            y = y + f * self.muelle * lib[:, None]
            d = y[self.j] - y[self.i]
            L = np.linalg.norm(d, axis=1)
            s = (L - self.largo) / np.maximum(L, 1e-6)
            y = y + self.S @ (d * (np.where(s < 0, self.enc, 1) * s)[:, None])
            if piernas and vuelta != 1:
                y = self.aparta(y, piernas)
            y[lib] = choca(y[lib], bultos, caja, suelo, 1 + (vuelta == VUELTAS - 1))
        if self.falda is not None:   # el forro cierra el bajo; si hay alguien ahí en medio, sube a la entrepierna
            w = 0.0 if cuanto is None else 1 - float(cuanto.min())
            y[self.falda] = y[self.falda - COLS:self.falda].mean(0) * (1 - w) + M[self.falda] * w
        return y, np.where(lib[:, None], (y - x) / dt, 0)

    def paleta(self, x, pos, R):
        """Un hueso por nudo: dónde está y hacia dónde mira la tela ahí."""
        M, Rp = self.meta(pos, R), R[self.padre]   # respecto a colgar recta de la cadera
        G = Rp.copy()
        if self.falda is not None:
            F = lambda q: _marco(q[:self.falda].reshape(FILAS, COLS, 3))
            G[:self.falda] = (F(x) @ np.swapaxes(F(M), -1, -2)).reshape(-1, 3, 3) @ Rp[:self.falda]
            G[:COLS] = Rp[:COLS]
        for _, p, m in self.cadenas:
            a, b = np.arange(p, p + m - 1), np.arange(p + 1, p + m)
            G[b] = _entre(M[b] - M[a], x[b] - x[a]) @ Rp[b]
        m = G * self.e.K[self.padre][:, None, :]
        return np.concatenate([m, (x - np.einsum("nij,nj->ni", m, self.X0))[:, :, None]], 2)

    def asienta(self, pos, R, otros=None, abajo=(0, -1.0, 0), caja=None, suelo=None, pasos=44):
        """La ropa ya quieta con esa postura: parte de estar de pie y va hasta ella poco a poco."""
        abajo = np.asarray(abajo, float)
        rp, rR = self.rep
        c = self.padre[0]
        gira = R[c]   # el cuerpo de pie, puesto donde está ahora la cadera
        fin = self.propio(pos, R)
        ini = self.propio(pos[c] + (rp - rp[c]) @ gira.T, gira @ rR)
        x = de_pie = self.meta(pos, R)
        v = np.zeros_like(x)
        # Hasta dónde puede llegar la tela: lo que quede fuera no hace falta mirarlo
        mn, mx = np.minimum(x[self.fijo].min(0), x.min(0)) - .30, np.maximum(x[self.fijo].max(0), x.max(0)) + .30
        otros = cerca(otros, mn, mx) if otros is not None else None
        cuanto = self.reparto(pos, R, otros)
        sentado = self.meta(pos, R, cuanto)
        for k in range(pasos):
            u = min(1.0, (k + 1) / (pasos * .55))
            u = u * u * (3 - 2 * u)
            b = tuple(a * (1 - u) + z * u for a, z in zip(ini, fin))
            if otros is not None:
                A, B, ra, rb, C, G, S = otros
                w = min(1.0, 1.6 * u)   # los demás llegan antes que las piernas
                b = junta((b, (A, B, ra * w, rb * w, C, G, S * max(w, .05))))
            x, v = self.paso(x, v * (.8 if k > pasos * .6 else 1), pos, R, b, abajo, caja, suelo, cuanto=cuanto, M=de_pie * (1 - u) + sentado * u)
        return x, v


def _marco(q):
    """Base de tres ejes en cada nudo de la malla: a lo ancho, a lo alto y hacia fuera."""
    a = np.roll(q, -1, 1) - np.roll(q, 1, 1)
    b = np.empty_like(q)
    b[1:-1], b[0], b[-1] = q[:-2] - q[2:], q[0] - q[1], q[-2] - q[-1]
    b = _une(b)
    a = _une(a - b * (a * b).sum(-1, keepdims=True))
    return np.stack([a, b, np.cross(a, b)], -1)


def choca(p, bultos, caja=None, suelo=None, veces=1):
    """Saca los puntos de donde no pueden estar."""
    A, B, ra, rb, C, G, S = bultos
    for _ in range(veces):   # salir de uno puede meterlo en otro
        if len(A):
            ab = B - A
            t = np.clip(((p[:, None] - A) * ab).sum(2) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
            d = p[:, None] - A - ab * t[..., None]
            L = np.sqrt((d * d).sum(2))
            h = ra + (rb - ra) * t + HOLGURA - L
            i = h.argmax(1)
            n = np.arange(len(p))
            q = h[n, i]
            p = p + np.where(q > 0, q, 0)[:, None] * d[n, i] / np.maximum(L[n, i], 1e-6)[:, None]
        if len(C):
            u = np.einsum("eji,nej->nei", G, p[:, None] - C)
            s = S + HOLGURA
            r = np.sqrt(((u / s) ** 2).sum(2))
            i = r.argmin(1)
            n = np.arange(len(p))
            m = r[n, i]
            q = m < 1
            if q.any():
                i, n, m = i[q], n[q], np.maximum(m[q], .02)
                w = u[n, i]
                nor = w / s[i] ** 2   # por donde menos hay que andar: hacia fuera de la superficie, no del centro
                nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
                a, b, c = ((nor / s[i]) ** 2).sum(1), (w * nor / s[i] ** 2).sum(1), m * m - 1
                f = (-b + np.sqrt(np.maximum(0, b * b - a * c))) / np.maximum(a, 1e-9)
                p = p.copy()
                p[n] = p[n] + np.einsum("nij,nj->ni", G[i], nor * f[:, None])
    for M, I in caja or ():   # cajas: se sale por la cara más cercana
        u = p @ I[:3, :3].T + I[:3, 3]
        k = np.linalg.norm(M[:3, :3], axis=0)
        s = .5 + HOLGURA / k
        h = (s - np.abs(u)) * k
        q = (h > 0).all(1)
        if q.any():
            e = h[q].argmin(1)
            u[np.flatnonzero(q), e] = np.where(u[np.flatnonzero(q), e] < 0, -1, 1) * s[e]
            p = p.copy()
            p[q] = u[q] @ M[:3, :3].T + M[:3, 3]
    if suelo is not None:   # (punto, normal)
        h = (p - suelo[0]) @ suelo[1] - HOLGURA
        p = p - np.minimum(h, 0)[:, None] * suelo[1]
    return p


@lru_cache(20)
def prendas(n):
    """Lo que lleva suelto un personaje, o None (o hecho con un Doppel antiguo, que no dice qué es cada pieza)."""
    if n == per.TELEFONO or "pieza" not in per._datos(n):
        return None
    p = Prendas(n)
    return None if p.vacia else p
