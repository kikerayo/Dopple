"""Cambiarse de ropa. La de arriba se saca por la cabeza y la nueva entra por el mismo sitio, siempre con una camiseta básica debajo;
el resto cambia dentro de una nube de humo."""
import math

import numpy as np

from . import piezas, rig
from .editor import CREADOS
from .powers import SMOKE, STAR
from .solve import FINGERS, SIDE, conj, mix, mul, reach

SACA, VUELA, METE = .85, 1.12, 1.30   # hasta cuándo se la quita, hasta cuándo desaparece y desde cuándo baja la nueva
FIN = 2.25


def suave(a, b, x):
    x = min(1., max(0., (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def fija(p):
    """La piel y la camiseta de debajo no se quitan."""
    return p["name"] == "arms" or p["name"].startswith("bajo_")


def basica(piel):
    """La camiseta que lleva siempre debajo."""
    d = piezas.camiseta()
    for p in d["parts"]:
        p["clave"] = ("basica", p["name"])
        c = piel if p["name"] == "arms" else rig.pal("f7f6fb" if p["name"] == "shirt" else "dcd9e8")
        p["mat"].update(color=c, color2=c, ranura="basica", orig=(c, c), deco=0)
        p["name"] = "basica_" + p["name"]
    return d["parts"]


class Vestidor:
    def __init__(self, app):
        self.a, self.t, self.nuevo, self.humo = app, None, None, None
        self.w = 0.

    @property
    def activo(self):
        return self.t is not None

    def camiseta(self, viejo, nuevo):
        """Empieza a cambiarse la parte de arriba. Si ya estaba en ello, solo cambia la prenda que se va a poner."""
        if self.activo and self.t >= VUELA:
            self.acaba()
            viejo = self.a.avatars[self.a.who]
        seguir = self.t or 0.
        caras = [p for p in nuevo["parts"] if p["name"] in ("face", "robot_shell")]
        piel = caras[0]["mat"]["color"]
        if self.activo:
            vieja = [p for p in self.a.avatars[self.a.who]["parts"] if p["mat"].get("prenda") == "vieja"]
        else:
            vieja = []
            for p in viejo["parts"]:
                if p["mat"].get("ranura") == "ropa" and not fija(p):
                    m = dict(p["mat"], prenda="vieja", orig=(p["mat"]["color"], p["mat"]["color2"]))
                    vieja.append(dict(p, name="vieja_" + p["name"], mat=m))
        partes = []
        for p in nuevo["parts"]:
            r = p["mat"].get("ranura")
            m = dict(p["mat"], prenda="nueva") if r == "ropa" and not fija(p) else dict(p["mat"], prenda="espera") if r in ("ropa", "cuello", "espalda") else p["mat"]
            partes.append(dict(p, mat=m))
        self.nuevo = nuevo
        ix = nuevo["ix"]
        for p in (base := basica(piel)):
            rig.malla(p, ix)
        self.a.avatars[self.a.who] = dict(nuevo, parts=partes + vieja + base)
        self.t = seguir
        self.a.ponte(self.a.avatars[self.a.who], True)

    def acaba(self):
        """Deja puesto lo nuevo sin esperar."""
        if self.activo:
            self.t, n, self.nuevo = None, self.nuevo, None
            self.a.r.prenda = None
            self.a.avatars[self.a.who] = n
            self.a.ponte(n, True)

    def nube(self, alto=(.12, .45, .80), fn=None, gordo=.17):
        """Humo que tapa el cambio. fn se ejecuta cuando ya no se ve nada."""
        if self.humo:
            self.humo[1]()
        b, S = self.a.body, self.a.body.scale
        for h in alto:
            for x in (-.10, .10):
                self.a.power.spawn((b.root[0] + x * S, h * S, b.root[2] + .06 * S), (0, .22, .10), (.90, .88, .97), gordo * S, .95, 7, .42, SMOKE)
        self.humo = [.16, fn or (lambda: None)]

    def paso(self, dt, q, body):
        """Avanza el cambio y lleva las manos a la prenda. Devuelve lo que necesita el dibujo."""
        if self.humo:
            self.humo[0] -= dt
            if self.humo[0] <= 0:
                f, self.humo = self.humo[1], None
                f()
        if not self.activo:
            self.w = 0.
            return
        antes, self.t = self.t, self.t + dt
        t, S = self.t, body.scale
        if t >= FIN:
            self.acaba()
            self.brillo(body)
            return
        self.w = suave(0, .22, t) * (1 - suave(FIN - .28, FIN, t))
        # el bajo sube de la cadera al pecho; luego toda la prenda sale hacia arriba. Al ponérsela, lo mismo al revés
        quita = t < (VUELA + METE) / 2
        u = suave(.18, .60, t) if quita else 1 - suave(METE + .42, FIN - .30, t)
        sube = suave(.52, SACA, t) if quita else 1 - suave(METE, METE + .48, t)
        k = 1 - suave(SACA, VUELA, t) if quita else suave(VUELA + .04, METE, t)
        if antes < VUELA <= t:
            c = (body.pos[body.ix["handL"]] + body.pos[body.ix["handR"]]) / 2
            self.a.power.spawn(c, (0, .3, 0), (.92, .90, .98), .10 * S, .55, 8, .35, SMOKE)
        ix = body.ix
        ch, R = body.pos[ix["chest"]], body.R[ix["chest"]]
        hombro = (body.pos[ix["armL"]] + body.pos[ix["armR"]]) / 2
        filo = .80 + .38 * u   # altura del bajo, en las medidas del personaje sin escalar
        for s in "LR":
            m = SIDE[s]
            # primero agarra el bajo por delante; después, manos arriba
            bajo = ch + R @ (np.array([.105 * m, (filo - body.bind[ix["chest"]][1]), .150]) * S)
            alto = hombro + np.array([.135 * m, .485, .05]) * S
            self.mano(body, q, s, bajo * (1 - sube) + alto * sube + np.array([.10 * m, 0, .10]) * S * 4 * sube * (1 - sube))
        manos = (body.pos[ix["handL"]] + body.pos[ix["handR"]]) / 2
        self.a.r.prenda = dict(quita=quita, forma=(filo, .72 * S * sube, k, 1.), centro=tuple(map(float, manos)), eje=(float(ch[0]), float(sube), float(ch[2])), S=S, ensancha=math.sin(math.pi * min(1., sube * 1.05)))

    def mano(self, body, q, s, sitio):
        """Como reach, pero la mano sigue la línea del antebrazo."""
        vieja = q["hand" + s]
        dedos = {n: mul(conj(vieja), q[n]) for n in (f"{f}{k}{s}" for f in FINGERS for k in range(3))}
        reach(body, q, s, sitio, vieja, self.w)
        q["hand" + s] = mix(vieja, q["fore" + s], self.w)
        for n, r in dedos.items():
            q[n] = mul(q["hand" + s], r)

    def brillo(self, body):
        S = body.scale
        for x, y in ((-.22, 1.22), (.24, 1.05), (.16, 1.36)):
            self.a.power.spawn(body.root + np.array([x, y, .16]) * S, (0, .1, 0), (1., .95, .75), .05 * S, .5, 1, 0., STAR)
