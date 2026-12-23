"""Catálogo de Dopple: texturas, materiales, ambientes y plantillas."""
import itertools
import math
import random

import numpy as np

# ------------------------------------------------------------------- texturas
# Todas se generan con código y se repiten sin costuras. Alfa = relieve.
N = 512
Y, X = np.mgrid[0:N, 0:N] / N


def ruido(semilla, p=1.6, ex=1.0, ey=1.0, corte=0):
    """Ruido de nubes 0..1; ex y ey lo estiran."""
    fy, fx = np.meshgrid(np.fft.fftfreq(N, 1 / N) * ey, np.fft.fftfreq(N, 1 / N) * ex, indexing="ij")
    f = np.hypot(fx, fy)
    f[0, 0] = 1
    esp = np.fft.fft2(np.random.default_rng(semilla).standard_normal((N, N))) / f ** p
    esp[0, 0] = 0
    esp[f < corte] = 0
    r = np.fft.ifft2(esp).real
    return np.clip(r / r.std() * .2 + .5, 0, 1)


def celdas(semilla, n):
    """Distancias a la 1ª y 2ª celda más cercana, y qué celda es."""
    pts = np.random.default_rng(semilla).random((n, 2))
    d1, d2, cual = np.full((N, N), 9.0), np.full((N, N), 9.0), np.zeros((N, N), int)
    for i, (a, b) in enumerate(pts):
        dx, dy = np.abs(X - a), np.abs(Y - b)
        d = np.hypot(np.minimum(dx, 1 - dx), np.minimum(dy, 1 - dy))
        cerca = d < d1
        d2 = np.where(cerca, d1, np.minimum(d2, d))
        cual[cerca] = i
        d1 = np.minimum(d1, d)
    return d1 * math.sqrt(n), d2 * math.sqrt(n), cual


def rampa(v, *colores):
    cs = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in colores], float)
    x = np.linspace(0, 1, len(cs))
    return np.stack([np.interp(v, x, cs[:, k]) for k in range(3)], 2)


def paso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unir(rgb, alto):
    return np.dstack([np.clip(rgb, 0, 255), np.clip(alto, 0, 1) * 255]).astype("u1")


def madera():
    a = np.sin((X * 7 + ruido(1, 2, 1, 5) * 3) * 2 * math.pi) * .5 + .5
    v = a * .55 + ruido(2, .7, 1, 14) * .45
    return unir(rampa(v, "#6b3d1e", "#a5673a", "#c98d57"), v)


def tablas():
    t = (X * 4) % 1
    k = (X * 4).astype(int)
    v = ruido(3, 1, 1, 12) * .7 + np.array([.1, .3, 0, .22])[k]
    junta = paso(0, .03, t) * paso(1, .97, t)
    return unir(rampa(v, "#7a4a26", "#b97a45", "#d9a26a") * (.35 + .65 * junta)[..., None], v * .3 + junta * .7)


def ladrillo(n=8, m=4, seed=4, cols=("#8d3b27", "#b5533a", "#c96f50"), junta="#c9bfb0"):
    f = (Y * n).astype(int)
    x = (X * m + (f % 2) * .5) % m
    u, v = x % 1, (Y * n) % 1
    d = np.minimum(np.minimum(u, 1 - u) * n / m, np.minimum(v, 1 - v))
    masa = paso(.05, .11, d)
    tono = np.random.default_rng(seed).random((n, m))[f, x.astype(int)]
    r = ruido(seed, .9)
    c = rampa(tono * .7 + r * .3, *cols)
    return unir(rampa(r, junta, junta) * (1 - masa[..., None]) + c * masa[..., None], masa * .8 + r * .2)


def piedra():
    r = ruido(5, 1.2) * .6 + ruido(6, .6) * .4
    return unir(rampa(r, "#4e5054", "#85878a", "#b3b3b0"), r)


def empedrado():
    d1, d2, k = celdas(7, 45)
    masa = paso(.05, .3, d2 - d1)
    t = np.random.default_rng(7).random(45)[k] * .6 + ruido(8, 1) * .4
    return unir(rampa(t, "#6a6b70", "#94928e", "#b9b3a8") * (.35 + .65 * masa)[..., None], masa)


def marmol():
    v = np.abs(ruido(9, 1.9) - .5) * 2
    w = np.abs(ruido(10, 1.7) - .5) * 2
    v = np.minimum(paso(0, .16, v), paso(0, .07, w) * .4 + .6)
    return unir(rampa(v, "#8b8f98", "#e4e3e0", "#f8f6f2"), np.ones((N, N)))


def hierba():
    r = ruido(11, .5) * .6 + ruido(12, 1.5) * .4
    return unir(rampa(r, "#2c5f1e", "#4f9132", "#8cc152"), r)


def tierra():
    r = ruido(13, .9)
    return unir(rampa(r, "#4a2f1d", "#775034", "#9d7550"), r)


def arena():
    r = np.sin((Y * 14 + ruido(14, 2) * 4) * 2 * math.pi) * .5 + .5
    return unir(rampa(r * .5 + ruido(15, .4) * .5, "#d2ab6c", "#e8c98f", "#f5dfb0"), r * .7 + .1)


def nieve():
    r = ruido(16, 1.6)
    return unir(rampa(r, "#d5e4f2", "#f3f8fd", "#ffffff"), r)


def agua():
    d1, d2, _ = celdas(17, 26)
    v = paso(.35, 0, d2 - d1) * .6 + ruido(17, 2) * .4
    return unir(rampa(v, "#1271a8", "#2fa3cf", "#b8f0f7"), v)


def hielo():
    d1, d2, _ = celdas(18, 14)
    g = paso(.06, 0, d2 - d1)
    v = ruido(19, 1.8) * .7 + g * .5
    return unir(rampa(v, "#7cc4e6", "#b8e4f5", "#ffffff"), 1 - g)


def lava():
    d1, d2, _ = celdas(20, 22)
    v = paso(.3, 0, d2 - d1 + (ruido(21, 1.3) - .5) * .35)
    return unir(rampa(v, "#1d1110", "#3a1610", "#e8400c", "#ffd34d"), 1 - v)


def cepillado():
    r = ruido(22, .5, .02, 1)
    return unir(rampa(r, "#a9adb3", "#d2d5d9", "#f0f1f3"), r * .3)


def oxido():
    v = paso(.42, .62, ruido(23, 1.4) * .75 + ruido(24, .6) * .25)
    return unir(rampa(v, "#7c8288", "#8b5a3a", "#a8481c"), 1 - v * ruido(25, .5))


def tela():
    a, b = np.sin(X * 64 * math.pi), np.sin(Y * 64 * math.pi)
    v = np.where((X * 32).astype(int) + (Y * 32).astype(int) & 1, np.abs(a), np.abs(b))
    return unir(rampa(v * .6 + ruido(26, .4) * .4, "#a7a7ad", "#d9d9dd", "#ffffff"), v)


def cuero():
    d1, d2, _ = celdas(27, 60)
    v = np.tile(paso(.0, .35, d2 - d1)[::2, ::2], (2, 2))
    return unir(rampa(v * .6 + ruido(28, 1.2) * .4, "#3f2113", "#6d3b20", "#935430"), v)


def baldosas():
    u, v = (X * 4) % 1, (Y * 4) % 1
    d = paso(.015, .045, np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)))
    par = ((X * 4).astype(int) + (Y * 4).astype(int)) & 1
    return unir(rampa(par * d, "#4b7f9c", "#eef3f4") * (.6 + .4 * d)[..., None], d)


def cuadros():
    par = ((X * 4).astype(int) + (Y * 4).astype(int)) & 1
    return unir(rampa(par, "#26262b", "#f6f6f4"), np.ones((N, N)))


def rayas():
    return unir(rampa((X * 8).astype(int) & 1, "#e4473c", "#ffffff"), np.ones((N, N)))


def lunares():
    u, v = (X * 4 + ((Y * 4).astype(int) & 1) * .5) % 1 - .5, (Y * 4) % 1 - .5
    return unir(rampa(paso(.27, .25, np.hypot(u, v)), "#ff8fb1", "#ffffff"), np.ones((N, N)))


def pelo():
    r = ruido(29, .6, 1, 6)
    return unir(rampa(r, "#a9a9a9", "#dcdcdc", "#ffffff"), r)


def galaxia():
    a, b = ruido(30, 1.9), ruido(31, 1.7)
    c = rampa(a, "#0a0a24", "#2b1a5e", "#a1348f", "#ffb38a") * (.5 + b[..., None])
    e = np.random.default_rng(32).random((N, N)) > .9985
    e = e | np.roll(e, 1, 0) | np.roll(e, 1, 1)
    c[e] = 255
    return unir(c, np.ones((N, N)))


def bloque():
    g = np.random.default_rng(33).random((16, 16)).repeat(32, 0).repeat(32, 1)
    return unir(rampa(np.floor(g * 5) / 4, "#59402a", "#7d5a3b", "#a07850"), np.ones((N, N)))


def camuflaje():
    a, b = ruido(34, 2.2, corte=2), ruido(35, 2.2, corte=2)
    v = np.where(a > .58, 0, np.where(b > .57, 1, np.where(a + b < .85, 2, 3)))
    return unir(np.array([[58, 66, 40], [122, 104, 66], [35, 36, 30], [98, 116, 68]])[v], np.ones((N, N)))


def choco():
    u, v = (X * 3) % 1, (Y * 3) % 1
    d = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    k = paso(.02, .16, d)
    return unir(rampa(k * .7 + ruido(36, 1.4) * .3, "#2e160b", "#59301a", "#74431f"), k)


TEXTURAS = {"Madera": madera, "Tablas": tablas, "Ladrillo": ladrillo, "Piedra": piedra, "Empedrado": empedrado, "Mármol": marmol,
            "Hierba": hierba, "Tierra": tierra, "Arena": arena, "Nieve": nieve, "Agua": agua, "Hielo": hielo, "Lava": lava,
            "Metal cepillado": cepillado, "Óxido": oxido, "Tela": tela, "Cuero": cuero, "Pelo": pelo, "Baldosas": baldosas, "Cuadros": cuadros,
            "Rayas": rayas, "Lunares": lunares, "Galaxia": galaxia, "Bloque": bloque, "Camuflaje": camuflaje, "Chocolate": choco}


# ----------------------------------------------------------------- materiales
def _m(color="#ffffff", rugoso=.55, metal=0.0, luz=0.0, alfa=1.0, tex="", escala=1.0):
    return dict(color=color, rugoso=rugoso, metal=metal, luz=luz, alfa=alfa, tex=tex, escala=escala)


_ajuste = {"Mármol": dict(rugoso=.15), "Agua": dict(rugoso=.08), "Hielo": dict(rugoso=.1, alfa=.85), "Lava": dict(luz=.35), "Metal cepillado": dict(metal=1.0, rugoso=.3),
           "Óxido": dict(metal=.4, rugoso=.7), "Baldosas": dict(rugoso=.15), "Galaxia": dict(luz=.12, rugoso=.25), "Chocolate": dict(rugoso=.3),
           "Hierba": dict(rugoso=.95), "Tierra": dict(rugoso=.95), "Arena": dict(rugoso=.95), "Tela": dict(rugoso=.95), "Nieve": dict(rugoso=.8)}
MATERIALES = {
    "Plástico": _m("#ff5a4a", .3), "Goma": _m("#3b7ddd", .9), "Arcilla": _m("#d98e67", 1.0), "Oro": _m("#ffc24a", .2, 1.0), "Plata": _m("#e8eaee", .18, 1.0),
    "Cobre": _m("#e58a5c", .25, 1.0), "Espejo": _m("#ffffff", .03, 1.0), "Pintura de coche": _m("#c1121f", .12, .35), "Cristal": _m("#d8f1f5", .05, alfa=.28),
    "Gelatina": _m("#4bd07a", .1, alfa=.6), "Neón rosa": _m("#ff2f92", .4, luz=.8), "Neón azul": _m("#1fb6ff", .4, luz=.8), "Luz cálida": _m("#ffc46b", .5, luz=1.0),
    **{t: _m(tex=t, **{"rugoso": .7, **_ajuste.get(t, {})}) for t in TEXTURAS}}

COLORES = ["#ffffff", "#8b8f94", "#26262b", "#e4473c", "#ff8a3d", "#ffd23f", "#5fb84a", "#1f9e8f", "#38a3e0", "#3454d1", "#9b5de5", "#ff7eb0", "#8a5533", "#f2c9a1"]

# ------------------------------------------------------------------ ambientes
AMBIENTES = {
    "Día": dict(cielo="#5aa9e6", horizonte="#d9eefa", suelo="#a9c792", sol=(.55, .8, .5), luz="#fff3dc", fsol=2.3, fuerza=.85),
    "Estudio": dict(cielo="#f4f1ec", horizonte="#fbf9f6", suelo="#d9d4cc", sol=(.5, .9, .6), luz="#ffffff", fsol=1.6, fuerza=.9),
    "Atardecer": dict(cielo="#4a5fa5", horizonte="#ffb27a", suelo="#a87a5e", sol=(-.75, .32, .45), luz="#ff9d5c", fsol=3.0, fuerza=.75),
    "Noche": dict(cielo="#0b1330", horizonte="#2b3d6e", suelo="#28344c", sol=(-.4, .7, .4), luz="#a9c1ff", fsol=2.0, fuerza=1.5, estrellas=1),
    "Caramelo": dict(cielo="#ff9ecb", horizonte="#ffe3ef", suelo="#f7b6cf", sol=(.4, .8, .6), luz="#fff0e6", fsol=1.8, fuerza=.9),
    "Nevada": dict(cielo="#a9c3d9", horizonte="#eef4f8", suelo="#eef3f8", sol=(.5, .6, .4), luz="#f3f8ff", fsol=1.4, fuerza=.9),
    "Desierto": dict(cielo="#4f9bd1", horizonte="#f7e2b9", suelo="#e0b878", sol=(.3, .95, .3), luz="#ffedc4", fsol=2.6, fuerza=.8),
    "Espacio": dict(cielo="#05050d", horizonte="#24204a", suelo="#2a274a", sol=(.7, .5, .5), luz="#ffffff", fsol=2.6, fuerza=1.0, estrellas=1),
}

# ----------------------------------------------------------------- plantillas
ids = itertools.count(1)
ANIMACIONES = ["Quieto", "Girar", "Flotar", "Saltar", "Latir", "Balancear", "Ir y volver", "Subir y bajar"]


def objeto(forma, pos=(0, .5, 0), tam=(1, 1, 1), color="#ff5a4a", rot=(0, 0, 0), nombre=None, **k):
    o = dict(id=next(ids), nombre=nombre or forma, forma=forma, pos=[float(a) for a in pos], rot=[float(a) for a in rot], tam=[float(a) for a in tam],
             texto="", grupo=0, oculto=False, torcer=0, afilar=0, doblar=0, anima="Quieto", claves=[], arcilla="", cara="", caja=[0.0, .05, .8, .8], pega="Automático", tx=0.0, ty=0.0, tg=0.0, relieve=1.0,
             fijo=0, peso=1.0, rebote=.3, roce=.6, papel="", **_m(color, .5))
    if k.get("tex") in MATERIALES:
        o.update(MATERIALES[k["tex"]], color=color)
    o.update(k)
    return o


O = objeto
BL, NE = "#ffffff", "#22222a"


def _par(forma, x, y, z, tam, color, rot=(0, 0, 0), **k):
    """Pieza y su simétrica."""
    return [O(forma, (s * x, y, z), tam, color, (rot[0], s * rot[1], s * rot[2]), **k) for s in (1, -1)]


def casa():
    return [O("Cubo", (0, 1, 0), (2.4, 2, 2), "#fbeedd", nombre="Paredes", tex="Ladrillo"),
            O("Tejado", (0, 2.55, 0), (3, 1.15, 2.5), "#d8604a", nombre="Tejado", tex="Tablas"),
            O("Cubo", (0, .62, 1.01), (.6, 1.25, .1), BL, nombre="Puerta", tex="Madera"), O("Esfera", (.2, .6, 1.09), (.09, .09, .09), "#ffc24a", metal=1.0, rugoso=.2),
            *_par("Cubo", .8, 1.2, 1.01, (.55, .6, .08), BL, nombre="Marco"), *_par("Cubo", .8, 1.2, 1.04, (.43, .48, .06), "#ffd98a", nombre="Ventana", luz=.25),
            O("Cubo", (.75, 2.9, -.3), (.35, .9, .35), BL, nombre="Chimenea", tex="Ladrillo"), O("Cubo", (0, .04, 1.35), (.9, .08, .6), BL, nombre="Escalón", tex="Piedra")]


def castillo():
    p = dict(tex="Ladrillo")
    c = "#cfd2d6"
    r = [O("Cubo", (0, .8, 0), (2.6, 1.6, 2.6), c, nombre="Muralla", **p), O("Cubo", (0, 1.7, 0), (1.3, 2, 1.3), c, nombre="Torreón", **p)]
    r += [O("Cubo", (x, 1.7, z), (.28, .25, .2), c, nombre="Almena", **p) for x in (-.8, -.27, .27, .8) for z in (1.2, -1.2)]
    r += [O("Cubo", (x, 2.8, z), (.24, .22, .24), c, nombre="Almena", **p) for x in (-.52, 0, .52) for z in (.52, -.52)]
    for x in (1.3, -1.3):
        for z in (1.3, -1.3):
            r += [O("Cilindro", (x, 1.15, z), (.8, 2.3, .8), c, nombre="Torre", **p), O("Cono", (x, 2.75, z), (1.05, .95, 1.05), "#3a63b8", nombre="Tejado", tex="Tablas")]
    return r + [O("Arco", (0, .55, 1.32), (.95, 1.1, .4), "#9fa2a6", nombre="Arco", tex="Piedra"), O("Cubo", (0, .42, 1.31), (.58, .84, .06), BL, nombre="Portón", tex="Madera"),
                O("Cilindro", (0, 3.2, 0), (.05, 1, .05), "#5b4636", nombre="Mástil"), O("Cubo", (.28, 3.52, 0), (.52, .3, .03), "#e4473c", nombre="Bandera")]


def espada():
    a = dict(metal=1.0, rugoso=.15)
    return [O("Cubo", (0, 1.85, 0), (.26, 2, .07), "#e8eef2", nombre="Hoja", **a), O("Pirámide", (0, 3, 0), (.26, .32, .07), "#e8eef2", nombre="Punta", **a), O("Cubo", (0, .84, 0), (.85, .13, .2), "#ffc24a", nombre="Guarda", **a),
            *_par("Esfera", .43, .84, 0, (.2, .2, .2), "#ffc24a", nombre="Adorno", **a), O("Cilindro", (0, .5, 0), (.13, .58, .13), BL, nombre="Puño", tex="Cuero", escala=3.0),
            O("Esfera", (0, .16, 0), (.26, .26, .26), "#ffc24a", nombre="Pomo", **a), O("Gema", (0, .85, .11), (.2, .2, .1), "#ff2f55", nombre="Rubí", rugoso=.05, luz=.3)]


def planeta():
    r = [O("Esfera", (0, 1.6, 0), (1.7, 1.7, 1.7), "#ffb27a", nombre="Planeta", tex="Arena", escala=.25), O("Tubo", (0, 1.6, 0), (3.1, .04, 3.1), "#e8c39a", (18, 0, 14), nombre="Anillo", metal=.5, rugoso=.4),
         O("Esfera", (1.9, 2.6, .3), (.4, .4, .4), "#c9ccd2", nombre="Luna", tex="Piedra")]
    return r


def cofre():
    o = dict(metal=1.0, rugoso=.25)
    rng = random.Random(1)
    mon = [O("Cilindro", (rng.uniform(-.6, .6), .78 + rng.uniform(0, .13), rng.uniform(-.3, .3)), (.24, .04, .24), "#ffc93a", (rng.uniform(-35, 35), 0, rng.uniform(-35, 35)), nombre="Moneda", **o) for _ in range(28)]
    return [O("Cubo", (0, .4, 0), (1.6, .8, 1), BL, nombre="Cofre", tex="Tablas"), O("Cilindro", (0, 1.13, -.62), (1, 1.6, .55), BL, (0, 0, 90), nombre="Tapa", tex="Tablas"), *_par("Cubo", .6, .42, 0, (.14, .84, 1.04), "#d9a23a", nombre="Refuerzo", **o),
            O("Cubo", (0, .62, .51), (.28, .32, .08), "#ffc24a", nombre="Cerradura", **o), *mon, O("Gema", (.3, .95, .15), (.26, .26, .26), "#38d6ff", nombre="Diamante", rugoso=.05, luz=.2), O("Gema", (-.35, .95, .1), (.22, .22, .22), "#ff2f55", nombre="Rubí", rugoso=.05, luz=.2)]


def farola():
    n = dict(metal=.8, rugoso=.4)
    return [O("Cilindro", (0, .1, 0), (.5, .2, .5), "#2b3036", nombre="Base", **n), O("Cilindro", (0, 1.5, 0), (.11, 2.8, .11), "#2b3036", nombre="Poste", **n), O("Esfera", (0, 3.02, 0), (.42, .5, .42), "#ffd38a", nombre="Bombilla", luz=.9), O("Cono", (0, 3.38, 0), (.62, .28, .62), "#2b3036", nombre="Tapa", **n)]


def mesa():
    m = dict(tex="Madera")
    r = [O("Cubo", (0, 1.05, 0), (2, .12, 1.2), BL, nombre="Tablero", **m)] + [x for z in (.48, -.48) for x in _par("Cubo", .88, .5, z, (.13, 1, .13), BL, nombre="Pata", **m)]
    r += [O("Cubo", (0, .6, 1.05), (.7, .09, .65), BL, nombre="Asiento", **m), O("Cubo", (0, 1.1, 1.35), (.7, .85, .08), BL, nombre="Respaldo", **m)] + [x for z in (.8, 1.32) for x in _par("Cubo", .29, .29, z, (.08, .58, .08), BL, nombre="Pata", **m)]
    return r + [O("Taza", (.45, 1.28, .1), (.36, .34, .36), "#38a3e0", nombre="Taza", rugoso=.15), O("Jarrón", (-.45, 1.45, -.1), (.55, .7, .55), "#f4f1ea", nombre="Jarrón", rugoso=.15)]


def letrero():
    return [O("Texto", (0, .9, 0), (1.1, 1.1, 1), "#ff2f92", nombre="Texto", texto="HOLA", luz=.6), O("Cubo", (0, .2, 0), (3.2, .4, .9), "#2b2b33", nombre="Base", rugoso=.3)]


def trofeo():
    a = dict(metal=1.0, rugoso=.18)
    return [O("Cubo", (0, .2, 0), (.9, .4, .9), "#2b2b33", nombre="Base", rugoso=.2), O("Cilindro", (0, .65, 0), (.3, .5, .3), "#ffc24a", nombre="Pie", afilar=.4, **a), O("Taza", (0, 1.4, 0), (1.3, 1.1, 1.3), "#ffc24a", nombre="Copa", afilar=-.35, **a),
            *_par("Rosquilla", .72, 1.5, 0, (.6, .45, .6), "#ffc24a", (90, 0, 0), nombre="Asa", **a), O("Estrella", (0, 1.45, .62), (.42, .42, .3), "#fff3c4", (8, 0, 0), nombre="Estrella", **a)]


def mover(objs, x=0, z=0, giro=0, k=1.0, y=0):
    """Coloca una plantilla dentro de otra escena."""
    from motor import angulos, rotacion
    r = rotacion((0, giro, 0))
    for o in objs:
        o["pos"] = [float(a) for a in r @ np.array(o["pos"]) * k + (x, y, z)]
        o["rot"] = angulos(r @ rotacion(o["rot"]))
        o["tam"] = [a * k for a in o["tam"]]
    return objs


def grupos(*partes):
    """Une varias plantillas dejando cada una como grupo aparte."""
    r = []
    for g, p in enumerate(partes, 1):
        for o in p:
            o["grupo"] = -g
        r += p
    return r


def isla():
    base = [O("Cilindro", (0, .25, 0), (6.4, .5, 6.4), BL, nombre="Césped", tex="Hierba"), O("Cono", (0, -.95, 0), (6.3, 2, 6.3), BL, (180, 0, 0), nombre="Roca", tex="Piedra")]
    ps = grupos(base, mover(casa(), -.7, -.6, 15, .8, .5), mover(arbol(), 1.9, -.9, 40, .75, .5), mover(pino(), -2.4, .7, 0, .6, .5), mover(pino(), -1.9, 1.5, 0, .45, .5), mover(gato(), 1.3, 1.2, 20, .6, .5), mover(seta(), 0, 2.2, 0, .3, .5), mover(farola(), 2.4, .9, 0, .5, .5))
    for o in ps:
        o["pos"][1] += 2
    return ps


def bosque():
    rng = random.Random(8)
    ps = [[O("Cubo", (0, .05, 0), (11, .1, 11), BL, nombre="Suelo", tex="Hierba")]]
    for i in range(5):
        for j in range(5):
            if (i, j) != (2, 3):
                x, z = (i - 2) * 2.1 + rng.uniform(-.5, .5), (j - 2) * 2.1 + rng.uniform(-.5, .5)
                f = rng.choice([pino, pino, arbol, seta])
                ps.append(mover(f(), x, z, rng.uniform(0, 360), rng.uniform(.6, 1) * (.4 if f is seta else 1), .1))
    ps.append(mover(husky(), 0, 2.3, 15, .8, .1))
    return grupos(*ps)


def ciudad():
    rng = random.Random(3)
    ps = [[O("Cubo", (0, .05, 0), (11, .1, 11), "#5c6066", nombre="Asfalto", tex="Piedra")], [O("Cubo", (x, .11, 0), (.1, .03, .6), BL, (0, 90, 0), nombre="Línea") for x in np.arange(-5, 5.1, 1.1)]]
    for x in (-4, -1.4, 1.4, 4):
        for z in (-3.4, 3.4):
            h = rng.uniform(1.8, 4.8)
            c = rng.choice(["#e9c46a", "#e76f51", "#8ecae6", "#f4f1ea", "#a3b18a", "#cdb4db"])
            s = 1 if z < 0 else -1
            v = [O("Cubo", (x + dx, .6 + k * .62, z + s * 1.01), (.32, .34, .05), "#ffe3a1" if rng.random() < .6 else "#33475b", nombre="Ventana", luz=.3 if rng.random() < .6 else 0.0, rugoso=.1) for dx in (-.6, 0, .6) for k in range(int((h - .5) / .62))]
            ps.append([O("Cubo", (x, .1 + h / 2, z), (2, h, 2), c, nombre="Edificio"), O("Cubo", (x, h + .15, z), (2.12, .12, 2.12), "#4c4f55", nombre="Azotea"), *v])
    ps += [mover(coche(), -2, .7, 90, .55, .1), mover(coche(), 2.4, -.7, -90, .55, .1), mover(farola(), 0, 1.7, 0, .6, .1), mover(farola(), 2.7, 1.7, 0, .6, .1), mover(persona(), -.3, -1.7, 0, .4, .1)]
    for o in ps[-4]:
        if o["color"] == "#e4473c":
            o["color"] = "#ffd23f"
    return grupos(*ps)


# Los personajes y cosas redondeadas están esculpidos en esculturas.py.
import esculturas as _e  # noqa: E402  (va aquí porque usa objeto() de este archivo)
arbol, pino, coche, gato, husky, persona, seta = _e.arbol, _e.pino, _e.coche, _e.gato, _e.husky, _e.chico, _e.seta
CARAS = _e.CARAS


def _aligerar(f):
    return lambda: _e.ligero(f())


isla, bosque, ciudad = _aligerar(isla), _aligerar(bosque), _aligerar(ciudad)
PLANTILLAS = {"Isla flotante": isla, "Bosque": bosque, "Ciudad": ciudad, **_e.ESCULTURAS, "Casa": casa, "Castillo": castillo, "Planeta": planeta, "Mesa y silla": mesa,
              "Farola": farola, "Espada": espada, "Cofre": cofre, "Trofeo": trofeo, "Letrero": letrero}
