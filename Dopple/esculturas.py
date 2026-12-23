"""Plantillas esculpidas de Dopple y caras pintadas. Los personajes miran a +z."""
import json
import math
import random
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QRadialGradient

from catalogo import _par, objeto
from esculpir import A, B, C, E, Y, guardar, par, tira

TINTA, BL = "#1d1420", "#ffffff"
ARTE = Path(__file__).resolve().parent / "arte"


def pieza(nombre, vols, color, fino=90, cara="", caja=(0, 0, 1, 1), **k):
    return objeto("Esculpido", (0, 0, 0), (1, 1, 1), color, nombre=nombre, arcilla=guardar(vols, fino), cara=cara, caja=[float(x) for x in caja], **{"rugoso": .65, **k})


# --------------------------------------------------------------------- caras
def ligero(objs, k=.5):
    """Menos detalle, para miniaturas y para escenas con muchas cosas."""
    for o in objs:
        if o["arcilla"]:
            d = json.loads(o["arcilla"])
            d["fino"] = max(24, round(d["fino"] * k))
            o["arcilla"] = json.dumps(d, separators=(",", ":"))
    return objs


def _trazo(p, pts, ancho, color=TINTA):
    q = QPainterPath(QPointF(*pts[0]))
    if len(pts) == 3:
        q.quadTo(QPointF(*pts[1]), QPointF(*pts[2]))
    else:
        for a in pts[1:]:
            q.lineTo(QPointF(*a))
    p.setPen(QPen(QColor(color), ancho, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(q)


def _ovalo(p, x, y, a, b, color):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawEllipse(QPointF(x, y), a, b)


def _colorete(p, x, y, a, b):
    g = QRadialGradient(QPointF(0, 0), 1)
    g.setColorAt(0, QColor(255, 120, 130, 120))
    g.setColorAt(1, QColor(255, 105, 120, 0))
    p.save()
    p.translate(x, y)
    p.scale(a, b)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), 1, 1)
    p.restore()


def _ojo(p, m, x=112, y=215, a=44, b=60):
    """Ojo de animalito: óvalo oscuro con dos brillos."""
    cx = 256 + m * x
    _ovalo(p, cx, y, a, b, TINTA)
    _ovalo(p, cx, y + b * .42, a * .66, b * .42, "#5a3a52")
    _ovalo(p, cx - a * .28, y - b * .40, a * .40, b * .32, BL)
    _ovalo(p, cx + a * .34, y + b * .36, a * .19, b * .15, BL)


def _boca(p, y=352, w=34, h=26):
    """Boca de gatito, en forma de w."""
    for m in (1, -1):
        _trazo(p, [(256, y), (256 + m * w * .5, y + h * 1.6), (256 + m * w, y)], 11)


def _risa(p, y=330, w=52, h=66):
    q = QPainterPath(QPointF(256 - w, y))
    q.quadTo(QPointF(256, y + 12), QPointF(256 + w, y))
    q.cubicTo(QPointF(256 + w * .8, y + h * 1.25), QPointF(256 - w * .8, y + h * 1.25), QPointF(256 - w, y))
    p.setPen(QPen(QColor(TINTA), 10, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor("#8a2440"))
    p.drawPath(q)
    p.setClipPath(q)
    _ovalo(p, 256, y + h * .95, w * .6, h * .36, "#ff8b96")
    p.setClipping(False)


def _humano(p, cual):
    ojo = QImage(str(ARTE / f"ojo_{cual}.png"))
    for m in (1, -1):
        p.save()
        p.translate(256 + m * 101, 238)
        p.scale(m * .43, .43)
        p.drawImage(QRectF(-200, -365, 512, 608), ojo)
        p.restore()
        _colorete(p, 256 + m * 148, 345, 48, 30)
    _trazo(p, [(232, 398), (256, 420), (280, 398)], 8, "#a8425a")


def cara_ojitos(p):
    for m in (1, -1):
        _ojo(p, m)
        _colorete(p, 256 + m * 168, 318, 46, 32)
    _boca(p)


def cara_feliz(p):
    for m in (1, -1):
        c = 256 + m * 112
        _trazo(p, [(c - 46, 236), (c, 146), (c + 46, 236)], 19)
        _colorete(p, 256 + m * 168, 310, 50, 34)
    _risa(p)


def cara_dormido(p):
    for m in (1, -1):
        c = 256 + m * 112
        _trazo(p, [(c - 48, 208), (c, 282), (c + 48, 208)], 17)
        _colorete(p, 256 + m * 168, 318, 46, 32)
    _ovalo(p, 256, 366, 17, 21, "#8a2440")


def cara_enfado(p):
    for m in (1, -1):
        _ojo(p, m, y=228, b=54)
        _trazo(p, [(256 + m * 52, 186), (256 + m * 170, 132)], 24)
    _trazo(p, [(208, 388), (256, 330), (304, 388)], 14)


def cara_guino(p):
    _ojo(p, -1)
    _trazo(p, [(320, 226), (368, 150), (416, 226)], 19)
    for m in (1, -1):
        _colorete(p, 256 + m * 168, 318, 46, 32)
    _risa(p, 336, 40, 48)


def cara_asombro(p):
    for m in (1, -1):
        c = 256 + m * 112
        _ovalo(p, c, 212, 56, 66, TINTA)
        _ovalo(p, c, 212, 46, 56, BL)
        _ovalo(p, c, 216, 19, 24, TINTA)
        _trazo(p, [(c - 38, 118), (c, 88), (c + 38, 118)], 13)
    _ovalo(p, 256, 366, 28, 38, TINTA)
    _ovalo(p, 256, 370, 18, 27, "#c2405a")


def cara_ojos_grandes(p):
    """Solo ojos, para bichos que ya llevan su boca esculpida."""
    for m in (1, -1):
        _ojo(p, m, x=118, y=230, a=52, b=70)


CARAS = {"Ojitos": cara_ojitos, "Feliz": cara_feliz, "Dormido": cara_dormido, "Enfado": cara_enfado, "Guiño": cara_guino, "Asombro": cara_asombro,
         "Solo ojos": cara_ojos_grandes, "Chico": lambda p: _humano(p, "chico"), "Chica": lambda p: _humano(p, "chica")}


def pintar_cara(n):
    """Cara como matriz RGBA premultiplicada, con la fila 0 abajo."""
    im = QImage(512, 512, QImage.Format_RGBA8888_Premultiplied)
    im.fill(Qt.transparent)
    p = QPainter(im)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    CARAS[n](p)
    p.end()
    im = im.flipped()   # hay que conservarla viva mientras se copia
    return np.frombuffer(im.constBits(), "u1").reshape(512, 512, 4).copy()


# ------------------------------------------------------------------ animales
def gato():
    n, cr = "#f0a04b", "#fff1de"
    osc = "#cf7426"
    cuerpo = [E((0, .58, -.06), (.40, .52, .38), .1), E((0, .82, .06), (.30, .30, .27), .15), E((0, .62, .19), (.21, .33, .19), .06, cr),
              *par(E((.32, .27, .02), (.20, .26, .31), .10), C((.15, .62, .24), (.15, .14, .36), .125, .115, .06), E((.15, .09, .43), (.145, .10, .18), .05, cr), E((.36, .08, .30), (.13, .09, .20), .05, cr)),
              *tira([(0, .20, -.36), (.34, .13, -.52), (.62, .14, -.28), (.68, .20, .02), (.62, .36, .16)], [.11, .11, .115, .115, .09], .06, colores=["", "", "", cr])]
    cabeza = [E((0, 1.45, .06), (.56, .48, .46), .1), *par(E((.27, 1.30, .22), (.27, .23, .24), .12), C((.33, 1.72, .04), (.45, 2.05, .02), .20, .045, .08, plano=(2, .55)))]
    cabeza += [*par(E((.085, 1.27, .47), (.12, .095, .095), .05, cr)), E((0, 1.20, .43), (.10, .08, .08), .06, cr)]
    pinta = [*par(C((.345, 1.74, .16), (.43, 1.96, .13), .10, .02, .03, "#ff9fae", op="p"), C((.56, 1.42, .08), (.36, 1.40, .30), .030, .012, .02, osc, op="p"), C((.55, 1.27, .08), (.38, 1.28, .32), .026, .012, .02, osc, op="p")),
             C((0, 1.98, .02), (0, 1.76, .36), .045, .018, .02, osc, op="p"), *par(C((.14, 1.96, .02), (.12, 1.78, .33), .036, .014, .02, osc, op="p")),
             *[C((-.3, y, -.44), (.3, y, -.44), .035, .035, .02, osc, op="p") for y in (.5, .72, .92)]]
    bigotes = [x for s in (1, -1) for k in (-1, 0, 1) for x in [C((s * .17, 1.27 + k * .022, .52), (s * .56, 1.27 + k * .085, .44), .007, .004, .001)]]
    return [pieza("Gato", cuerpo + cabeza + pinta, n, 125, "Ojitos", (0, 1.44, .92, .86)), pieza("Nariz", [E((0, 1.335, .565), (.05, .034, .03), .01)], "#f2657c", 24, rugoso=.25), pieza("Bigotes", bigotes, BL, 150)]


def husky():
    n, bl = "#66707d", "#ffffff"
    cuerpo = [C((0, .72, .22), (0, .70, -.42), .33, .30, .1), E((0, .80, .32), (.30, .36, .24), .1, bl), E((0, .52, -.05), (.25, .17, .42), .08, bl),
              *par(C((.18, .60, .28), (.19, .16, .30), .135, .12, .08, bl), C((.19, .60, -.44), (.20, .16, -.46), .16, .12, .08, bl), E((.19, .09, .36), (.14, .10, .18), .04, bl), E((.20, .09, -.40), (.14, .10, .18), .04, bl)),
              ]
    cola = [*tira([(0, .88, -.66), (0, 1.14, -.86), (0, 1.40, -.80), (0, 1.48, -.56), (0, 1.36, -.42)], [.13, .19, .20, .17, .08], .06, colores=["", "", bl, bl])]
    cuerpo.append(cola[0])
    cabeza = [E((0, 1.42, .34), (.47, .43, .41), .1), *par(E((.24, 1.27, .46), (.23, .20, .22), .10, bl), C((.27, 1.70, .30), (.34, 2.06, .28), .17, .03, .06, plano=(2, .55))),
              E((0, 1.24, .74), (.20, .15, .20), .08, bl), E((0, 1.13, .66), (.15, .09, .17), .04, bl)]
    pinta = [*par(C((.275, 1.74, .42), (.33, 1.96, .38), .085, .015, .03, "#ffc9c4", op="p"), E((.17, 1.63, .66), (.10, .06, .12), .03, bl, op="p")), C((0, 1.35, .82), (0, 1.62, .74), .07, .03, .03, bl, op="p")]
    return [pieza("Husky", cuerpo + cabeza + pinta, n, 125, "Solo ojos", (0, 1.46, .80, .80)), pieza("Cola", cola, n, 45), pieza("Nariz", [E((0, 1.33, .935), (.075, .052, .05), .01)], TINTA, 24, rugoso=.15),
            pieza("Lengua", [C((0, 1.10, .80), (0, .99, .86), .062, .055, .02, plano=(2, .45))], "#ff7f8f", 24, rugoso=.35),
            pieza("Collar", [A((0, 1.03, .28), .275, .045, .01, rot=(14, 0, 0)), E((0, .93, .57), .065, .01, "#ffc24a")], "#d62839", 60, rugoso=.4)]


def conejo():
    n, r = "#f3e9e2", "#ffb3bf"
    v = [E((0, .46, -.02), (.38, .44, .35), .1), *par(E((.20, .11, .20), (.16, .11, .27), .06), C((.27, .60, .18), (.17, .42, .34), .10, .085, .05)), E((0, .30, -.36), .14, .04, BL),
         E((0, 1.10, .04), (.47, .41, .40), .08), *par(E((.22, .97, .20), (.22, .18, .20), .10), C((.17, 1.42, 0), (.24, 1.98, -.04), .125, .11, .06, plano=(2, .55)))]
    v += [*par(C((.175, 1.46, .07), (.235, 1.94, .04), .062, .055, .03, r, op="p")), E((0, .46, .34), (.22, .27, .12), .05, BL, op="p"), *par(E((.20, .06, .44), (.085, .06, .06), .02, r, op="p"))]
    return [pieza("Conejo", v, n, 110, "Ojitos", (0, 1.07, .80, .74)), pieza("Nariz", [E((0, 1.005, .428), (.040, .028, .025), .01)], "#f2657c", 24, rugoso=.25),
            pieza("Zanahoria", [C((-.13, .36, .46), (.12, .50, .46), .025, .085, .02), *[C((.15, .52, .46), (.24 + d, .62 - d, .46), .02, .028, .01, "#5fb84a") for d in (-.05, 0, .05)]], "#ff8a3d", 60)]


def pinguino():
    n, bl, na = "#2f3d57", "#ffffff", "#ff9d2e"
    v = [E((0, .66, 0), (.50, .62, .44), .1), E((0, 1.12, .02), (.42, .40, .39), .2), *par(C((.44, .82, 0), (.66, .40, .05), .12, .07, .08, plano=(2, .5))), E((0, .16, -.42), (.13, .09, .16), .1)]
    v += [E((0, .55, .36), (.36, .46, .24), .03, bl, op="p"), *par(E((.15, 1.12, .32), (.20, .23, .20), .03, bl, op="p"))]
    return [pieza("Pingüino", v, n, 95, "Solo ojos", (0, 1.13, .66, .66)), pieza("Pico", [C((0, 1.00, .36), (0, .97, .54), .085, .025, .02, plano=(1, .6))], na, 30, rugoso=.35),
            pieza("Patas", par(E((.20, .055, .20), (.17, .065, .24), .02)), na, 50, rugoso=.4),
            pieza("Bufanda", [A((0, .87, .02), .425, .075, .02), C((.20, .84, .42), (.25, .52, .47), .085, .095, .03, plano=(2, .5))], "#e4473c", 80, tex="Tela", escala=.8)]


def dragon():
    n, ba, cu = "#4fb286", "#ffe7a6", "#ffcf5a"
    v = [E((0, .56, -.05), (.42, .50, .40), .1), E((0, .52, .16), (.31, .42, .24), .08, ba), E((0, 1.42, .06), (.52, .44, .44), .12), E((0, 1.25, .38), (.29, .20, .24), .12), *par(E((.28, 1.28, .20), (.22, .20, .22), .10)),
         *par(C((.36, .74, .12), (.42, .52, .36), .12, .10, .06), E((.24, .12, .16), (.19, .13, .28), .07), C((.44, 1.55, -.02), (.72, 1.66, -.10), .10, .02, .05, plano=(2, .5))),
         *tira([(0, .30, -.36), (.10, .16, -.70), (.34, .14, -.95), (.62, .20, -1.0)], [.24, .17, .11, .06], .06)]
    v += [*par(E((.10, 1.34, .60), (.028, .036, .05), .02, "#2c6b50", op="p"), E((.24, .06, .42), (.12, .06, .07), .02, ba, op="p"))]
    puas = [C((0, y, z), (0, y + h * .75, z - h * .8), .085, .012, .01, plano=(0, .6)) for y, z, h in ((1.78, -.10, .22), (1.58, -.32, .20), (1.10, -.36, .18), (.82, -.42, .20), (.52, -.42, .20))]
    puas += [C((.62, .24, -1.0), (.80, .34, -1.02), .12, .015, .02, plano=(2, .5))]
    alas = par(C((.18, .92, -.32), (.70, 1.42, -.52), .055, .035, .03, "#3a8c69"), *[C((.70, 1.40, -.52), q, .035, .012, .02, "#3a8c69") for q in ((1.02, 1.00, -.56), (.74, .78, -.52), (.42, .70, -.44))],
               B((.64, 1.06, -.50), (.27, .26, .035), .03, .10, rot=(0, 14, 40)))
    return [pieza("Dragón", v, n, 125, "Solo ojos", (0, 1.50, .92, .86)), pieza("Púas", puas, cu, 100), pieza("Alas", alas, "#ffb45c", 110), pieza("Cuernos", par(C((.20, 1.78, 0), (.30, 2.06, -.12), .075, .02, .01)), "#fff3d6", 50),
            pieza("Colmillos", par(C((.13, 1.13, .55), (.13, 1.05, .56), .026, .005, .01)), BL, 40)]


def pulpo():
    v = [E((0, 1.02, 0), (.56, .58, .54), .1), E((0, .56, .02), (.42, .26, .40), .15)]
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        s, c = math.sin(a), math.cos(a)
        v += tira([(.26 * s, .46, .26 * c), (.52 * s, .20, .52 * c), (.82 * s, .10, .82 * c), (1.02 * s + .10 * c, .17, 1.02 * c - .10 * s), (1.00 * s + .24 * c, .32, 1.00 * c - .24 * s)], [.17, .15, .12, .085, .05], .07)
    v += [E((x, y, z), (.075, .085, .075), .02, "#e0567c", op="p") for x, y, z in ((.24, 1.52, .12), (-.10, 1.58, .06), (.44, 1.32, .10), (-.36, 1.42, .12), (.06, 1.55, -.20), (-.44, 1.25, -.22))]
    return [pieza("Pulpo", v, "#ff86a3", 130, "Ojitos", (0, .98, .90, .86), rugoso=.35)]


def fantasma():
    v = [E((0, 1.12, 0), (.50, .54, .46), .1), Y((0, .70, 0), .50, .44, .05, .12)]
    v += [E((.44 * math.sin(a), .27, .44 * math.cos(a)), (.19, .17, .19), .08) for a in np.linspace(0, 2 * math.pi, 9)[:-1]] + [B((0, .02, 0), (1, .16, 1), .001, .05, op="-")]
    v += par(C((.46, .92, .10), (.70, 1.06, .24), .12, .09, .08))
    return [pieza("Fantasma", v, "#f4f3ff", 95, "Asombro", (0, 1.13, .84, .84), luz=.06)]


# ------------------------------------------------------------------ personas
def _cabeza(piel):
    return [E((0, 1.56, 0), (.415, .435, .425), .1), E((0, 1.34, .07), (.325, .285, .31), .16), E((0, 1.17, .16), (.115, .105, .14), .15), E((0, 1.345, .385), (.024, .028, .032), .045),
            *par(E((.405, 1.42, -.01), (.055, .095, .065), .03)), C((0, .92, -.01), (0, 1.20, 0), .115, .11, .05)]


def _cuerpo(ropa, piel, piernas, zapato, suela):
    ropa = pieza("Sudadera", [E((0, .74, 0), (.30, .28, .23), .1), E((0, .54, .01), (.29, .20, .235), .12), A((0, .95, -.03), .185, .085, .06), E((0, .86, -.24), (.21, .17, .10), .08),
                              *par(C((.23, .87, 0), (.42, .64, .03), .115, .105, .07), C((.42, .64, .03), (.47, .44, .11), .105, .115, .04)), B((0, .56, .235), (.155, .085, .03), .03, .025)], ropa, 75, rugoso=.85)
    manos = pieza("Manos", par(E((.48, .345, .13), (.09, .10, .09), .02), C((.44, .37, .19), (.40, .33, .23), .035, .032, .03)), piel, 70)
    pant = pieza("Pantalón", [E((0, .42, 0), (.265, .13, .21), .08), *par(C((.135, .40, 0), (.145, .17, .01), .145, .125, .05))], piernas, 70)
    zap = pieza("Zapatos", par(E((.15, .115, .07), (.135, .115, .20), .03), C((.15, .20, 0), (.15, .14, 0), .12, .12, .05), E((.15, .045, .07), (.145, .05, .215), .01, suela)), zapato, 70, rugoso=.35)
    return [ropa, manos, pant, zap]


def _flequillo(tips, r=.075):
    v = []
    for x0, x, y in tips:
        m = (x * .92, (y + 1.90) * .5 + .03, .425 - abs(x) * .45)
        v += [C((x0, 1.92, .16), m, r * .5, r * .85, .07), C(m, (x * 1.04, y, .465 - abs(x) * .62), r * .85, .010, .025)]
    return v


def chico():
    piel, pelo = "#f6c9a6", "#6a4027"
    casco = [E((0, 1.60, -.05), (.475, .485, .475), .1), B((0, 1.28, .46), (.37, .40, .43), .18, .07, op="-")]
    puntas = [C((a, b, c), (d, e, f), .17, .015, .04) for a, b, c, d, e, f in ((.22, 1.90, -.05, .42, 2.16, .02), (-.05, 1.96, -.05, .06, 2.30, .05), (-.26, 1.88, -.05, -.46, 2.10, -.02), (.34, 1.66, -.22, .58, 1.80, -.32), (-.34, 1.66, -.22, -.58, 1.78, -.32),
                                                                         (.20, 1.38, -.38, .30, 1.14, -.46), (-.20, 1.38, -.38, -.30, 1.14, -.46), (0, 1.36, -.42, 0, 1.08, -.50))]
    lados = par(C((.40, 1.62, .10), (.43, 1.28, .16), .085, .012, .03))
    fleq = _flequillo([(-.18, -.36, 1.56), (-.12, -.20, 1.63), (-.02, -.03, 1.60), (.08, .17, 1.66), (.17, .35, 1.55)])
    return [pieza("Cabeza", _cabeza(piel), piel, 70, "Chico", (0, 1.40, .86, .86), rugoso=.7), pieza("Pelo", casco + puntas + lados + fleq, pelo, 100, rugoso=.45)] + _cuerpo("#38a3e0", piel, "#36425e", "#e4473c", BL)


def chica():
    piel, pelo, laz = "#f9d3b8", "#c9583a", "#ffd23f"
    casco = [E((0, 1.60, -.05), (.475, .48, .475), .1), B((0, 1.28, .46), (.37, .40, .43), .18, .07, op="-"), E((0, 1.36, -.24), (.36, .30, .20), .1)]
    lados = par(C((.40, 1.64, .12), (.42, 1.14, .20), .085, .014, .03))
    fleq = _flequillo([(-.20, -.35, 1.57), (-.13, -.20, 1.60), (-.05, -.065, 1.61), (.04, .065, 1.61), (.13, .20, 1.60), (.20, .35, 1.57)], .07)
    coletas = par(*tira([(.44, 1.78, -.14), (.68, 1.72, -.18), (.80, 1.40, -.18), (.76, 1.06, -.14), (.84, .84, -.10)], [.10, .17, .17, .12, .015], .05))
    vestido = [E((0, .80, 0), (.235, .20, .19), .08), C((0, .74, 0), (0, .40, 0), .20, .39, .08), B((0, .02, 0), (1, .27, 1), .001, .03, op="-"), *par(E((.25, .86, 0), (.13, .12, .13), .05))]
    return [pieza("Cabeza", _cabeza(piel), piel, 70, "Chica", (0, 1.40, .86, .86), rugoso=.7), pieza("Pelo", casco + lados + fleq, pelo, 110, rugoso=.4), pieza("Coletas", coletas, pelo, 100, rugoso=.4),
            pieza("Lazos", par(E((.47, 1.79, -.13), (.06, .075, .075), .01), E((.45, 1.91, -.10), (.055, .10, .07), .02, rot=(0, 0, -15)), E((.51, 1.67, -.10), (.055, .10, .07), .02, rot=(0, 0, 15))), laz, 90, rugoso=.4),
            pieza("Vestido", vestido, "#9b5de5", 80), pieza("Cuello", [A((0, .965, 0), .145, .045, .02), *par(E((.075, .93, .15), (.085, .05, .05), .02, rot=(0, 0, -25)))], BL, 50),
            pieza("Brazos", par(C((.27, .84, 0), (.40, .62, .06), .075, .068, .03), C((.40, .62, .06), (.44, .46, .15), .068, .06, .02), E((.45, .41, .17), (.075, .085, .075), .03)), piel, 80),
            pieza("Medias", par(C((.13, .42, 0), (.135, .14, .01), .10, .09, .03)), "#fff6ee", 50), pieza("Zapatos", par(E((.14, .10, .07), (.115, .10, .18), .03), E((.14, .04, .07), (.122, .045, .19), .01, BL)), "#3b3057", 60, rugoso=.25)]


def robot():
    c, g, o = "#4fb3bf", "#e8ecef", "#4a525c"
    m = dict(metal=.35, rugoso=.28)
    return [pieza("Cabeza", [B((0, 1.55, 0), (.50, .38, .38), .20, .05), *par(Y((.52, 1.55, 0), .15, .07, .04, .02, o, rot=(0, 0, 90))), C((0, 1.90, 0), (0, 2.12, 0), .035, .028, .03, o), E((0, 2.17, 0), .075, .01, "#ff4d4d")], g, 90, **m),
            pieza("Pantalla", [B((0, 1.55, .335), (.38, .26, .07), .14, .02)], "#16222e", 60, "Ojos led", (0, 1.55, .70, .70), rugoso=.12),
            pieza("Cuerpo", [B((0, .80, 0), (.36, .32, .28), .16, .05), Y((0, 1.12, 0), .14, .08, .03, .02, o), *par(E((.41, .96, 0), .13, .03, g))], c, 70, **m),
            pieza("Panel", [B((0, .82, .27), (.20, .16, .04), .05, .01), E((-.09, .76, .31), (.045, .045, .02), .005, "#ffd23f"), E((.01, .76, .31), (.045, .045, .02), .005, "#5fb84a"), E((.11, .76, .31), (.045, .045, .02), .005, "#e4473c"), B((0, .89, .30), (.14, .03, .02), .015, .005, "#4dffd2")], g, 60, **m),
            pieza("Brazos", [*par(*tira([(.44, .92, 0), (.58, .74, .04), (.56, .52, .16)], [.075, .07, .07], .02, o), E((.55, .46, .19), (.125, .12, .125), .02), *[C((.55 + d, .42, .26), (.55 + d * 1.5, .33, .31), .042, .034, .01) for d in (-.07, .07)])], g, 100, **m),
            pieza("Piernas", [*par(C((.17, .52, 0), (.18, .22, 0), .085, .085, .02, o), E((.18, .12, .05), (.18, .13, .24), .03), B((.18, -.10, 0), (.3, .11, .5), .001, .01, op="-"))], c, 70, **m)]


def cara_led(p):
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    for m in (1, -1):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#5dffe0"))
        p.drawRoundedRect(QRectF(256 + m * 112 - 34, 160, 68, 104), 30, 30)
        _ovalo(p, 256 + m * 112 - 9, 188, 13, 15, BL)
    _trazo(p, [(200, 326), (256, 384), (312, 326)], 16, "#5dffe0")


CARAS["Ojos led"] = cara_led


def muneco():
    v = [E((0, .52, 0), (.64, .56, .62), .1), E((0, 1.20, 0), (.46, .42, .45), .10), E((0, 1.76, .01), (.38, .36, .37), .07), E((0, .02, 0), (.80, .10, .78), .15)]
    ramas = par(C((.40, 1.28, 0), (.86, 1.58, .06), .045, .030, .01), C((.72, 1.49, .04), (.78, 1.70, .06), .026, .016, .02), C((.80, 1.54, .05), (.98, 1.54, .10), .026, .016, .02))
    return [pieza("Muñeco de nieve", v, "#f7fbff", 95, "Feliz", (0, 1.76, .66, .62), rugoso=.8), pieza("Zanahoria", [C((0, 1.72, .34), (0, 1.69, .70), .07, .014, .01)], "#ff8a3d", 40), pieza("Ramas", ramas, "#7a4f30", 120),
            pieza("Botones", [E((0, y, z), (.055, .055, .03), .01) for y, z in ((1.36, .425), (1.18, .455), (.86, .555))], TINTA, 60, rugoso=.3),
            pieza("Bufanda", [A((0, 1.50, .01), .33, .085, .03), C((.17, 1.46, .32), (.25, 1.08, .44), .085, .095, .05, plano=(2, .5))], "#d62839", 80, tex="Tela", escala=.8),
            pieza("Sombrero", [Y((0, 2.05, 0), .45, .035, .03, .02), Y((0, 2.26, 0), .29, .24, .05, .04), A((0, 2.12, 0), .275, .04, .01, "#d62839")], "#2b2733", 80, rugoso=.6)]


# --------------------------------------------------------------- naturaleza
def _copa(rng, c, r, n, alto=.75):
    v = [E(c, (r, r * alto, r), .1)]
    for i in range(n):
        a, h = i * 2.4 + rng.uniform(-.2, .2), rng.uniform(-.45, .85)
        q = math.sqrt(max(0, 1 - h * h))
        t = r * rng.uniform(.38, .52)
        v.append(E((c[0] + r * .82 * q * math.sin(a), c[1] + r * .78 * alto * h, c[2] + r * .82 * q * math.cos(a)), (t, t * .88, t), .09))
    return v


def arbol():
    rng = random.Random(5)
    tronco = [C((0, .05, 0), (.03, .75, 0), .20, .14, .1), C((.03, .75, 0), (0, 1.35, 0), .14, .12, .1), C((.03, .80, 0), (.42, 1.30, .10), .10, .07, .08), C((0, .90, 0), (-.40, 1.30, .05), .09, .06, .08),
              *[C((0, .16, 0), (.36 * math.sin(a), .02, .36 * math.cos(a)), .11, .04, .08) for a in (.3, 1.7, 2.9, 4.2, 5.4)], B((0, -.2, 0), (1, .2, 1), .001, .01, op="-")]
    man = [E(p, (.085, .08, .085), .01) for p in ((.52, 1.72, .74), (-.44, 1.62, .78), (.05, 2.25, .78), (.86, 2.0, .28), (-.78, 2.08, .36))]
    return [pieza("Copa", _copa(rng, (0, 2.0, 0), .82, 16), "#63b04a", 85, rugoso=.85), pieza("Tronco", tronco, "#8a5a38", 80, rugoso=.85), pieza("Manzanas", man, "#e23b2e", 120, rugoso=.25)]


def pino():
    v = []
    for y, r, h in ((.62, .74, .62), (1.12, .58, .56), (1.58, .42, .56)):
        v.append(C((0, y - .02, 0), (0, y + h, 0), r * .62, .05, .06))
        for i in range(9):
            a = i * 2 * math.pi / 9 + y
            v.append(C((r * .45 * math.sin(a), y + .06, r * .45 * math.cos(a)), (r * math.sin(a), y - .16, r * math.cos(a)), .15, .045, .06))
    return [pieza("Pino", v, "#3f8f5f", 95, rugoso=.85), pieza("Tronco", [C((0, .04, 0), (0, .6, 0), .17, .14, .05), B((0, -.2, 0), (1, .2, 1), .001, .01, op="-")], "#7c5033", 40, rugoso=.85)]


def flor():
    pet = [C((.20 * math.sin(a), 1.62 + .20 * math.cos(a), .03), (.44 * math.sin(a), 1.62 + .44 * math.cos(a), .10), .11, .175, .02, plano=(2, .42)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]
    mac = [Y((0, .27, 0), .30, .26, .05, .05), A((0, .50, 0), .315, .055, .02), E((0, .02, 0), (.24, .06, .24), .05)]
    return [pieza("Pétalos", pet, "#ff7eb0", 85, rugoso=.6), pieza("Centro", [E((0, 1.62, .10), (.215, .215, .12), .02)], "#ffd23f", 50, "Feliz", (0, 1.62, .36, .36)),
            pieza("Tallo", tira([(0, .5, 0), (.05, .9, -.02), (.02, 1.25, -.03), (0, 1.60, -.02)], [.045, .042, .04, .04]) + par(*tira([(.03, .78, 0), (.24, .98, .04), (.44, .96, .08)], [.03, .11, .012], .05)), "#5fb04a", 90),
            pieza("Maceta", mac + [E((0, .53, 0), (.27, .05, .27), .01, "#5d3c28")], "#d9774f", 60, "Ojitos", (0, .27, .40, .40), rugoso=.7)]


def seta():
    som = [E((0, .88, 0), (.78, .66, .78), .1), B((0, .42, 0), (1.2, .38, 1.2), .001, .10, op="-")]
    lun = [E(q, (t, t * .8, t), .02, "#fffaf0", op="p") for q, t in (((0, 1.50, .16), .20), ((.52, 1.20, .40), .17), ((-.46, 1.24, .44), .18), ((.06, 1.08, .74), .13), ((-.62, 1.16, -.24), .19), ((.50, 1.30, -.34), .18), ((-.06, 1.35, -.52), .17))]
    pie = [C((0, .26, 0), (0, .72, 0), .32, .25, .1), E((0, .14, 0), (.36, .17, .35), .08), *par(E((.17, .045, .20), (.12, .07, .15), .04), C((.31, .42, .08), (.44, .34, .18), .075, .06, .05))]
    return [pieza("Sombrero", som + lun, "#e23b2e", 80, rugoso=.35), pieza("Láminas", [E((0, .80, 0), (.68, .07, .68), .02)], "#f7dfc0", 32), pieza("Setita", pie, "#fff0dc", 60, "Ojitos", (0, .40, .52, .50))]


def nube():
    rng = random.Random(2)
    v = [E((x, .5 + y, z), r, .1) for x, y, z, r in ((0, .10, 0, .48), (.48, 0, .02, .36), (-.48, 0, 0, .38), (.86, -.08, 0, .24), (-.86, -.08, 0, .25), (.24, .28, -.05, .34), (-.22, .24, -.05, .34))]
    return [pieza("Nube", v + [E((rng.uniform(-.6, .6), .35, rng.uniform(-.2, .2)), .25, .1) for _ in range(4)], BL, 90, "Dormido", (0, .56, .62, .60), rugoso=.9)]


# ----------------------------------------------------------- cosas y comida
def coche():
    r, o, cr = "#e4473c", "#2b2733", "#dfe5ea"
    casco = [B((0, .52, 0), (.62, .25, 1.10), .20, .06), E((0, .56, .72), (.52, .20, .46), .12), B((0, .92, -.12), (.47, .28, .60), .20, .10), *par(E((.58, .42, .70), (.14, .26, .36), .08), E((.58, .42, -.68), (.14, .26, .36), .08)),
             *par(*[Y((.62, .30, z), .285, .22, .02, .02, rot=(0, 0, 90), op="-") for z in (.70, -.68)])]
    lunas = [B((0, .95, -.12), (.40, .165, .615), .09, .02), B((0, .95, -.12), (.485, .165, .44), .09, .02)]
    ruedas = [x for z in (.70, -.68) for x in par(Y((.58, .27, z), .27, .125, .08, .02, rot=(0, 0, 90)), Y((.665, .27, z), .155, .06, .03, .005, cr, rot=(0, 0, 90)))]
    return [pieza("Carrocería", casco, r, 120, metal=.25, rugoso=.15), pieza("Cristales", lunas, "#25384a", 70, rugoso=.05), pieza("Ruedas", ruedas, o, 110, rugoso=.8),
            pieza("Faros", par(E((.38, .60, 1.06), (.13, .12, .08), .01)), "#fff2c4", 60, luz=.45), pieza("Pilotos", par(E((.42, .60, -1.09), (.12, .075, .05), .01)), "#ff2b2b", 60, luz=.35),
            pieza("Parachoques", [C((-.48, .36, 1.09), (.48, .36, 1.09), .065, .065, .02), C((-.48, .36, -1.09), (.48, .36, -1.09), .065, .065, .02)], cr, 110, metal=.9, rugoso=.2),
            pieza("Sonrisa", tira([(-.20, .52, 1.155), (-.08, .475, 1.17), (.08, .475, 1.17), (.20, .52, 1.155)], [.02] * 4, .01), o, 60)]


def cohete():
    r, bl = "#e4473c", "#f6f6f4"
    v = [E((0, 1.45, 0), (.52, 1.05, .52), .1), B((0, .28, 0), (1, .22, 1), .001, .05, op="-"), B((0, 2.42, 0), (.7, .40, .7), .001, .005, r, op="+")]
    v = [v[0], v[1], E((0, 2.62, 0), (.40, .55, .40), .001, r, op="p"), A((0, .82, 0), .47, .07, .02, "#3454d1", op="p")]
    al = [C((.40 * math.sin(a), .85, .40 * math.cos(a)), (.80 * math.sin(a), .22, .80 * math.cos(a)), .13, .07, .05) for a in np.radians([60, 180, 300])]
    al += [C((.40 * math.sin(a), .62, .40 * math.cos(a)), (.72 * math.sin(a), .36, .72 * math.cos(a)), .10, .09, .06) for a in np.radians([60, 180, 300])]
    fuego = [E((0, .24, 0), (.25, .24, .25), .05), *[C((.10 * math.sin(a), .16, .10 * math.cos(a)), (.14 * math.sin(a), -.16 - .1 * (i % 2), .14 * math.cos(a)), .11, .015, .04) for i, a in enumerate(np.linspace(0, 6.28, 6)[:-1])], C((0, .1, 0), (0, -.38, 0), .15, .015, .04)]
    r_ = [pieza("Cuerpo", v, bl, 110, rugoso=.25), pieza("Aletas", al, r, 80, rugoso=.25), pieza("Motor", [Y((0, .46, 0), .28, .10, .04, .02)], "#4a525c", 40, metal=.8, rugoso=.35), pieza("Fuego", fuego, "#ff8a1f", 60, luz=.8),
          pieza("Marco", [A((0, 1.62, .47), .20, .055, .01, rot=(86, 0, 0))], "#ffc24a", 50, metal=.9, rugoso=.25), pieza("Ventanilla", [E((0, 1.62, .46), (.19, .19, .07), .01)], "#7fd8ff", 40, "Ojitos", (0, 1.62, .32, .32), rugoso=.08)]
    for o in r_:
        o["pos"][1] = .42
    return r_


def donut():
    rng = random.Random(4)
    gla = [A((0, .50, 0), .62, .315, .02), B((0, .16, 0), (1.3, .30, 1.3), .001, .06, op="-")]
    for i in range(13):
        a = i * 2 * math.pi / 13 + rng.uniform(-.1, .1)
        q = .62 + .305
        gla.append(C((q * math.sin(a), .52, q * math.cos(a)), (q * math.sin(a), .40 - rng.uniform(0, .13), q * math.cos(a)), .075, .07, .07))
    fid = []
    for i in range(46):
        a, k, g = rng.uniform(0, 6.283), rng.uniform(-.8, .8), rng.uniform(0, 3.14)
        c = np.array([(.62 + .325 * math.sin(k)) * math.sin(a), .50 + .325 * math.cos(k), (.62 + .325 * math.sin(k)) * math.cos(a)])
        d = np.array([math.sin(g), -.45 * math.sin(k) * math.cos(g - a), math.cos(g)]) * .05
        fid.append(C(c - d, c + d, .021, .021, .004, rng.choice(["#ffd23f", "#38a3e0", "#ffffff", "#5fb84a", "#9b5de5"])))
    return [pieza("Masa", [A((0, .42, 0), .62, .32, .02)], "#e0a05a", 60, rugoso=.8), pieza("Glaseado", gla, "#ff7eb0", 100, rugoso=.18), pieza("Fideos", fid, "#ffffff", 190, rugoso=.35)]


def hamburguesa():
    rng = random.Random(2)
    sem = []
    for i in range(34):
        a, k = i * 2.4, math.sqrt((i + .5) / 34) * 1.05
        sem.append(E((.84 * math.sin(k) * math.sin(a), .86 + .555 * math.cos(k), .84 * math.sin(k) * math.cos(a)), (.030, .022, .048), .003, rot=(0, math.degrees(a), 0)))
    lech = [E((.74 * math.sin(a), .80 + .035 * math.sin(i * 2.6), .74 * math.cos(a)), (.20, .055, .20), .05, rot=(12 * math.sin(i * 2.1), 0, 12 * math.cos(i * 1.7))) for i, a in enumerate(np.linspace(0, 6.283, 15)[:-1])] + [Y((0, .79, 0), .72, .04, .03, .05)]
    q = [B((0, .615, 0), (.62, .032, .62), .03, .04, rot=(0, 20, 0))]
    for a in np.radians([65, 155, 245, 335]):
        q.append(C((.72 * math.sin(a), .60, .72 * math.cos(a)), (.89 * math.sin(a), .44, .89 * math.cos(a)), .075, .03, .08, plano=None))
    carne = [Y((0, .46, 0), .84, .125, .11, .03)] + [E((.80 * math.sin(a), .46 + rng.uniform(-.04, .04), .80 * math.cos(a)), .095, .06) for a in np.linspace(0, 6.283, 21)[:-1]]
    return [pieza("Pan de arriba", [E((0, .87, 0), (.86, .56, .86), .1), B((0, .55, 0), (1.2, .33, 1.2), .001, .10, op="-")], "#e09a4e", 70, "Feliz", (0, 1.12, .70, .50), rugoso=.4), pieza("Sésamo", sem, "#fff1cf", 200),
            pieza("Lechuga", lech, "#83c744", 100, rugoso=.5), pieza("Tomate", par(Y((.30, .695, .22), .40, .045, .035, .01), Y((.30, .695, -.26), .40, .045, .035, .01)), "#e4473c", 90, rugoso=.2),
            pieza("Queso", q, "#ffc02e", 80, rugoso=.35), pieza("Carne", carne, "#6f3f22", 80, rugoso=.85), pieza("Pan de abajo", [Y((0, .17, 0), .82, .17, .13, .05)], "#d98f45", 60, rugoso=.6)]


def barco():
    casco = [E((0, .62, 0), (.56, .58, 1.20), .1), B((0, 1.12, 0), (1, .50, 2), .001, .02, op="-"), E((0, .74, 0), (.45, .36, 1.05), .04, "#b9814f", op="-"), B((0, -.32, 0), (1, .42, 2), .001, .01, op="-")]
    vela = [E((0, 1.72, .16), (.62, .62, .26), .05), E((0, 1.72, .02), (.66, .70, .26), .04, op="-")]
    agua = [Y((0, .05, 0), 1.9, .05, .04, .05)] + [C((1.1 * math.sin(a), .10, 1.45 * math.cos(a)), (1.1 * math.sin(a + .45), .10, 1.45 * math.cos(a + .45)), .055, .05, .08, "#dff6fb") for a in np.linspace(0, 6.283, 9)[:-1]]
    return [pieza("Casco", casco, "#ffffff", 80, tex="Madera", escala=.5), pieza("Cubierta", [E((0, .52, 0), (.47, .05, 1.06), .02)], "#e8b878", 60, tex="Tablas"), pieza("Mástil", [C((0, .5, -.08), (0, 2.55, -.08), .055, .04, .02), C((-.58, 2.24, -.03), (.58, 2.24, -.03), .035, .035, .02)], "#7a4f30", 80),
            pieza("Vela", vela, "#fff6e4", 90, "Feliz", (0, 1.72, .80, .80), rugoso=.85), pieza("Bandera", [C((0, 2.52, -.12), (0, 2.47, -.44), .09, .015, .02, plano=(0, .3))], "#e4473c", 40),
            pieza("Agua", agua, "#38b0dd", 110, rugoso=.1)]


ESCULTURAS = {"Gato": gato, "Husky": husky, "Conejo": conejo, "Pingüino": pinguino, "Dragón": dragon, "Pulpo": pulpo, "Fantasma": fantasma, "Chico": chico, "Chica": chica, "Robot": robot, "Muñeco de nieve": muneco,
              "Árbol": arbol, "Pino": pino, "Flor": flor, "Seta": seta, "Nube": nube, "Coche": coche, "Cohete": cohete, "Barco": barco, "Donut": donut, "Hamburguesa": hamburguesa}
