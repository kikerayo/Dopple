"""Caras de Dopple: muchas ya hechas y las que inventa cada uno.

Una cara es una receta corta (qué ojos, qué boca, cejas, colorete...). La misma receta sirve para un personaje, que se
pinta con el mismo dibujo que usa Doppel, y para cualquier objeto, que se pinta aquí con QPainter.
"""
import json
import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QOffscreenSurface, QOpenGLContext, QPainter, QPainterPath, QPen, QPolygonF

import catalogo  # noqa: F401  (primero: esculturas y catalogo se necesitan la una a la otra)
import esculturas as esc
import personajes as per

OJOS = ["Normales", "Raya  -", "Contentos  ^", "Dormidos  u", "Apretados  > <", "Cruz  x", "Corazón", "Estrella", "Punto  .", "Redondos  O", "Mareados  @", "Llorando  T", "Entornados  ¬"]
BOCAS = ["Normal", "Gatito  w", "Risa grande  D", "Morritos  3", "Lengua fuera  P", "Ondulada  ~", "Colmillo", "Redonda  o", "Raya  -", "Pena  n", "Dientes"]
NADA = dict(ojo_i=0, ojo_d=0, boca=0, cierra_i=0.0, cierra_d=0.0, mira_x=0.0, mira_y=0.0, cejas=.1, enfado=0.0, abre=0.0, sonrisa=.45, morritos=0.0,
            colorete=0.0, susto=0.0, lagrimas=0, sudor=0, vena=0)


def cara(ojos=0, boca=0, **k):
    i, d = ojos if isinstance(ojos, tuple) else (ojos, ojos)
    return {**NADA, "ojo_i": i, "ojo_d": d, "boca": boca, **k}


HECHAS = {
    ">:D": cara(0, 2, enfado=1.0, cejas=0.0, sonrisa=1.0), "-w-": cara(1, 1, colorete=.4), ":3": cara(0, 1, sonrisa=.6), "^w^": cara(2, 1, colorete=.5, sonrisa=1.0), ">w<": cara(4, 1, colorete=.6),
    "uwu": cara(3, 1, colorete=.8), "owo": cara(9, 1), "Risa a tope": cara(4, 2, sonrisa=1.0), "Enamorada": cara(6, 2, colorete=.7, sonrisa=1.0), "Estrellitas": cara(7, 2, sonrisa=1.0, cejas=.8),
    "Llorando": cara(11, 9, cejas=.9), "Lagrimita": cara(0, 9, cejas=.9, sonrisa=-.8, lagrimas=1, cierra_i=.2, cierra_d=.2), "Mareo": cara(10, 5), "KO": cara(5, 4), "O_O": cara(9, 8), "Susto": cara(9, 5, susto=1.0, cejas=1.0),
    "Vergüenza": cara(0, 5, colorete=1.0, mira_x=.7, mira_y=-.4, cejas=.7, sudor=1), "Beso": cara((0, 2), 3, colorete=.6), "Lengua fuera": cara((0, 4), 4, sonrisa=1.0), "Colmillo": cara(0, 6, sonrisa=1.0, cejas=.4),
    "¬¬": cara(12, 8), "Furia": cara(0, 10, enfado=1.0, cejas=0.0, vena=1), "Dormida": cara(3, 7), "Sin ganas": cara(12, 5, sudor=1), "Puntitos": cara(8, 8), "Villana": cara(12, 6, enfado=1.0, sonrisa=1.0),
    "Pensando": cara(0, 8, mira_x=.7, mira_y=.8, cejas=.8), "Orgullo": cara(2, 6, colorete=.3, cejas=.5)}
PROPIAS = {}
RESERVADAS = set(per.CARAS) | set(esc.CARAS) | {"Ninguna"}


def limpia(r):
    """Receta de un archivo, comprobada."""
    f = {}
    for k, v in NADA.items():
        x = type(v)(r.get(k, v))
        if not math.isfinite(x):
            raise ValueError("cara dañada")
        f[k] = max(0, min({"ojo_i": len(OJOS) - 1, "ojo_d": len(OJOS) - 1, "boca": len(BOCAS) - 1}.get(k, 1), x)) if isinstance(v, int) else max(-1.0, min(1.0, x))
    return f


def registra(n, r, propia=True):
    """La cara n pasa a existir en toda la aplicación."""
    per.CARAS[n] = r
    esc.CARAS[n] = lambda p: pinta(p, r)
    if propia:
        PROPIAS[n] = r
    per.textura.cache_clear()


def quita(n):
    for d in (per.CARAS, esc.CARAS, PROPIAS):
        d.pop(n, None)
    per.textura.cache_clear()


def libre(n):
    """Un nombre que se pueda usar: sin barras y sin pisar los que ya vienen."""
    n = " ".join(n.replace("|", " ").split())[:24] or "Mi cara"
    f, k = n, 2
    while f in RESERVADAS or f in HECHAS:
        f, k = f"{n} {k}", k + 1
    return f


def lee(casa):
    try:
        for n, r in json.loads((Path(casa) / "caras.json").read_text(encoding="utf-8")).items():
            if libre(n) == n:
                registra(n, limpia(r))
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def guarda(casa):
    Path(casa).mkdir(exist_ok=True)
    (Path(casa) / "caras.json").write_text(json.dumps(PROPIAS, ensure_ascii=False, indent=1), encoding="utf-8")


def numeros(r):
    """La receta como la quiere el dibujo de Doppel: gesto (10 números) y ojos de manga (8)."""
    feliz = float(r["sonrisa"] > .8 and r["cierra_i"] > .9 and r["cierra_d"] > .9)
    return ([r["cierra_i"], r["cierra_d"], r["mira_x"], r["mira_y"], r["cejas"], r["enfado"], r["abre"], r["sonrisa"], r["morritos"], feliz],
            [r["ojo_i"], r["ojo_d"], r["boca"], r["colorete"], r["lagrimas"], r["sudor"], r["vena"], r["susto"]])


# ------------------------------------------------- caras de los personajes
class Pintor:
    """Una gráfica aparte, sin ventana, para pintar la cara de un personaje en su textura."""

    def __init__(self):
        self.sup = QOffscreenSurface()
        self.sup.create()
        self.ctx = QOpenGLContext()
        if not self.ctx.create():
            raise RuntimeError("sin gráfica")
        self.prog, self.mallas, self.w, self.h = None, {}, 2048, 1024

    def __call__(self, n, r, w=2048, h=1024):
        antes = QOpenGLContext.currentContext()
        sup = antes.surface() if antes else None
        if not self.ctx.makeCurrent(self.sup):
            raise RuntimeError("sin gráfica")
        try:
            return self._pinta(n, r, w, h)
        finally:
            antes.makeCurrent(sup) if antes else self.ctx.doneCurrent()

    def _pinta(self, n, r, w, h):
        import ctypes
        from OpenGL import GL as g
        import motor as mt
        d = per._datos(n)
        if "pinta" not in d:
            raise KeyError("personaje antiguo")
        if self.prog is None:
            v, f = (per.CARPETA / "cara.glsl").read_text(encoding="utf-8").split("//--- color\n")
            self.prog = mt.Programa("#version 330 core\n" + v, "#version 330 core\n" + f)
        k = (n, id(d["pinta_v"]))
        if k not in self.mallas:
            vao, b = g.glGenVertexArrays(1), g.glGenBuffers(2)
            g.glBindVertexArray(vao)
            g.glBindBuffer(g.GL_ARRAY_BUFFER, b[0])
            g.glBufferData(g.GL_ARRAY_BUFFER, d["pinta_v"].nbytes, d["pinta_v"], g.GL_STATIC_DRAW)
            for i, (c, en) in enumerate(((3, 0), (3, 12), (2, 24))):
                g.glEnableVertexAttribArray(i)
                g.glVertexAttribPointer(i, c, g.GL_FLOAT, g.GL_FALSE, 32, ctypes.c_void_p(en))
            g.glBindBuffer(g.GL_ELEMENT_ARRAY_BUFFER, b[1])
            g.glBufferData(g.GL_ELEMENT_ARRAY_BUFFER, d["pinta_i"].nbytes, d["pinta_i"], g.GL_STATIC_DRAW)
            ojos = None
            if "pinta_ojos" in d:
                im = per._imagen(d["pinta_ojos"])
                ojos = mt._textura(im.shape[1], im.shape[0], g.GL_RGBA8, g.GL_RGBA, g.GL_UNSIGNED_BYTE, im, g.GL_LINEAR)
                g.glGenerateMipmap(g.GL_TEXTURE_2D)
                g.glTexParameteri(g.GL_TEXTURE_2D, g.GL_TEXTURE_MIN_FILTER, g.GL_LINEAR_MIPMAP_LINEAR)
            self.mallas[k] = vao, len(d["pinta_i"].ravel()), ojos
        vao, cuantos, ojos = self.mallas[k]
        t = mt._textura(w, h, g.GL_RGBA8, g.GL_RGBA, g.GL_UNSIGNED_BYTE)
        f = mt._fbo(t)
        g.glViewport(0, 0, w, h)
        for x in (g.GL_DEPTH_TEST, g.GL_CULL_FACE, g.GL_BLEND):
            g.glDisable(x)
        u = json.loads(str(d["pinta"]))
        g.glClearColor(0, 0, 0, 0)
        g.glClear(g.GL_COLOR_BUFFER_BIT)
        g.glActiveTexture(g.GL_TEXTURE1)
        g.glBindTexture(g.GL_TEXTURE_2D, ojos or 0)
        g.glActiveTexture(g.GL_TEXTURE0)
        self.prog.usar(**u, uArt=1, uGloss=0.0, uGlow=0.0, uTime=0.0, uFlip=0.0, uBeat=0.0, uPsy=0.0, uAl=1.0, uEye=(0, 1, 4))
        for nombre, x in zip(("uF", "uX"), numeros(r)):
            g.glUniform1fv(g.glGetUniformLocation(self.prog.id, nombre), len(x), np.array(x, "f4"))
        g.glBindVertexArray(vao)
        g.glDrawElements(g.GL_TRIANGLES, cuantos, g.GL_UNSIGNED_INT, None)
        g.glPixelStorei(g.GL_PACK_ALIGNMENT, 1)
        a = np.frombuffer(g.glReadPixels(0, 0, w, h, g.GL_RGBA, g.GL_UNSIGNED_BYTE), "u1").reshape(h, w, 4)[::-1].copy()
        g.glBindVertexArray(0)
        g.glDeleteFramebuffers(1, [int(f)])
        g.glDeleteTextures(1, [int(t)])
        return a


_pintor = None


def en_personaje(n, r, base):
    """La esquina de la textura del personaje n con la receta r; base es la cara normal, que rellena los bordes."""
    global _pintor
    if _pintor is None:
        _pintor = Pintor()
    h, w = base.shape[:2]
    a = _pintor(n, r, w, h)
    f = base.copy()
    dentro = a[:, :, 3] > 127
    f[dentro, :3] = a[dentro, :3]
    return f


# --------------------------------------------------- caras de los objetos
T, AZUL, GORDO = esc.TINTA, "#7fd0ff", 1.4   # GORDO: que los trazos se vean también de lejos


def _lapiz(p, c, w=.24):
    p.setPen(QPen(QColor(c), w * GORDO if w < 1 else w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)


def _curva(p, f, a=-1, b=1, c=T, w=.24):
    _lapiz(p, c, w)
    p.drawPolyline(QPolygonF([QPointF(x, f(x)) for x in np.linspace(a, b, 33)]))


def _lleno(p, c, camino, borde=T, w=.12):
    p.setPen(QPen(QColor(borde), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin) if borde else Qt.NoPen)
    p.setBrush(QColor(c))
    p.drawPath(camino)


def _elipse(x, y, a, b):
    q = QPainterPath()
    q.addEllipse(QPointF(x, y), a, b)
    return q


def _gota(x, y, k):
    q = QPainterPath(QPointF(x, y - k))
    q.cubicTo(QPointF(x + k * .2, y - k * .4), QPointF(x + k * .62, y), QPointF(x + k * .55, y + k * .3))
    q.arcTo(QRectF(x - k * .55, y - k * .25, k * 1.1, k * 1.1), 0, -180)
    q.cubicTo(QPointF(x - k * .62, y), QPointF(x - k * .2, y - k * .4), QPointF(x, y - k))
    return q


def _ojo(p, n, r, lado):   # en anchos de ojo, con la y hacia abajo y la x hacia fuera
    if n == 1:
        _curva(p, lambda x: 0, -.85, .85)
    elif n in (2, 3):
        _curva(p, lambda x: (1 if n == 2 else -1) * (x * x * 1.05 - .5), -.92, .92)
    elif n == 4:
        _lapiz(p, T)
        p.drawPolyline(QPolygonF([QPointF(.75, -.65), QPointF(-.65, 0), QPointF(.75, .65)]))
    elif n == 5:
        _lapiz(p, T)
        p.drawLine(QPointF(-.62, -.62), QPointF(.62, .62))
        p.drawLine(QPointF(-.62, .62), QPointF(.62, -.62))
    elif n == 6:
        q = QPainterPath(QPointF(0, .98))
        q.cubicTo(QPointF(.35, .55), QPointF(1.12, .12), QPointF(1.06, -.40))
        q.cubicTo(QPointF(1.0, -1.02), QPointF(.22, -1.02), QPointF(0, -.42))
        q.cubicTo(QPointF(-.22, -1.02), QPointF(-1.0, -1.02), QPointF(-1.06, -.40))
        q.cubicTo(QPointF(-1.12, .12), QPointF(-.35, .55), QPointF(0, .98))
        _lleno(p, "#ff3d6b", q)
        _lleno(p, "#ffffff", _elipse(-.45, -.45, .18, .14), None)
    elif n == 7:
        q = QPainterPath()
        q.addPolygon(QPolygonF([QPointF(k * math.sin(a), -k * math.cos(a)) for i in range(10) for a, k in [(i * math.pi / 5, .52 if i % 2 else 1.12)]]))
        q.closeSubpath()
        _lleno(p, "#ffd238", q)
    elif n == 8:
        _lleno(p, T, _elipse(0, 0, .30, .38), None)
    elif n == 9:
        _lleno(p, "#ffffff", _elipse(0, 0, .88, .88))
        _lleno(p, T, _elipse(0, 0, .18, .18), None)
    elif n == 10:
        _lapiz(p, T, .17)
        p.drawPolyline(QPolygonF([QPointF(a / 17 * math.cos(a), a / 17 * math.sin(a)) for a in np.linspace(.3, 15.7, 120)]))
    elif n == 11:
        q = QPainterPath()
        q.addRoundedRect(QRectF(-.42, 0, .84, 1.8), .25, .25)
        _lleno(p, AZUL, q, None)
        _curva(p, lambda x: 0, -.85, .85)
    elif n == 12:
        p.save()
        p.setClipRect(QRectF(-1.2, -.1, 2.4, 1.4))
        _lleno(p, "#ffffff", _elipse(0, 0, .86, .86))
        _lleno(p, T, _elipse(0, .12, .40, .40), None)
        p.restore()
        _curva(p, lambda x: -.12, -.95, .95)
    else:   # el ojo de siempre, abierto lo que diga la receta
        ab = 1 - r["cierra_i" if lado > 0 else "cierra_d"]
        if ab < .2:
            _ojo(p, 2 if r["sonrisa"] > .7 else 1, r, lado)
            return
        x, y = r["mira_x"] * .22 * lado, -r["mira_y"] * .2
        for c, a, b, dx, dy in ((T, .95, 1.28, 0, 0), ("#5a3a52", .63, .54, 0, .54), ("#ffffff", .38, .40, -.27 * lado, -.50), ("#ffffff", .18, .19, .32 * lado, .46)):
            _lleno(p, c, _elipse(x + dx, y + dy * ab, a, b * ab), None)


def _boca(p, n, r):
    if n == 1:
        _curva(p, lambda x: .42 * abs(math.sin(math.pi * x)), -1, 1, w=.21)
    elif n == 2 or n == 0 and r["abre"] > .12:
        k = 1.4 if n == 2 else .3 + 1.2 * r["abre"]
        a = 1.12 if n == 2 else .75 + .35 * max(0, r["sonrisa"]) - .4 * r["morritos"]
        q = QPainterPath(QPointF(-a, -.3))
        q.quadTo(QPointF(0, -.3 + .25 * max(0, r["sonrisa"])), QPointF(a, -.3))
        q.cubicTo(QPointF(a * .85, -.3 + k * 1.35), QPointF(-a * .85, -.3 + k * 1.35), QPointF(-a, -.3))
        _lleno(p, "#6d1226", q, w=.22)
        p.save()
        p.setClipPath(q)
        _lleno(p, "#ff8b96", _elipse(0, -.3 + k, a * .62, k * .36), None)
        if n == 2:
            p.fillRect(QRectF(-2, -.4, 4, .36), QColor("#ffffff"))
        p.restore()
        _lapiz(p, T, .2)
        p.drawPath(q)
    elif n == 3:
        _lapiz(p, T, .2)
        for y in (-.3, .3):
            p.drawArc(QRectF(-.3, y - .3, .6, .6), 90 * 16, -180 * 16)
    elif n == 4:
        q = QPainterPath()
        q.addRoundedRect(QRectF(-.18, .05, .74, .9), .36, .36)
        _lleno(p, "#ff8090", q)
        _curva(p, lambda x: .15 - .28 * x * x, w=.21)
    elif n == 5:
        _curva(p, lambda x: -.17 * math.sin(7 * x), -1.12, 1.12, w=.2)
    elif n == 6:
        q = QPainterPath()
        q.addPolygon(QPolygonF([QPointF(.2, .1), QPointF(.66, .1), QPointF(.44, .62)]))
        q.closeSubpath()
        _lleno(p, "#ffffff", q)
        _curva(p, lambda x: .2 - .42 * x * x, w=.21)
    elif n == 7:
        _lleno(p, "#9e2a3e", _elipse(0, 0, .34, .44), w=.2)
    elif n == 8:
        _curva(p, lambda x: 0, -.75, .75, w=.21)
    elif n == 9:
        _curva(p, lambda x: .55 * x * x - .2, -.95, .95, w=.21)
    elif n == 10:
        q = QPainterPath()
        q.addRoundedRect(QRectF(-1.02, -.45, 2.04, .9), .2, .2)
        _lleno(p, "#ffffff", q, w=.2)
        _lapiz(p, T, .07)
        p.drawLine(QPointF(-1, 0), QPointF(1, 0))
        for x in (-.6, -.2, .2, .6):
            p.drawLine(QPointF(x, -.42), QPointF(x, .42))
    else:
        s, a = r["sonrisa"], 1 - .5 * r["morritos"]
        _curva(p, lambda x: .5 * s * (.5 - (x / a) ** 2), -a, a, w=.21)


def pinta(p, r):
    """Pinta la receta en un cuadro de 512 x 512."""
    if r["susto"] > .01:
        q = QPainterPath()
        q.addRoundedRect(QRectF(40, 20, 432, 250), 120, 120)
        c = QColor("#6a74c8")
        c.setAlphaF(.35 * r["susto"])
        _lleno(p, c, q, None)
        _lapiz(p, "#3f4688", 6)
        for i in range(5):
            p.drawLine(QPointF(196 + 30 * i, 36), QPointF(196 + 30 * i, 84 + 16 * (i % 2)))
    for m in (1, -1):   # m=1: el ojo que queda a la derecha de la imagen, que es el izquierdo suyo
        if r["colorete"] > .01:
            p.setOpacity(min(1, r["colorete"] * 1.2))
            esc._colorete(p, 256 + m * 166, 316, 50, 32)
            p.setOpacity(1)
        p.save()
        p.translate(256 + m * 112, 212)
        p.scale(m * 53, 53)
        _ojo(p, r["ojo_i" if m > 0 else "ojo_d"], r, m)
        if r["enfado"] > .1 or r["cejas"] > .35:
            y, k = -1.62 - .35 * r["cejas"] + .35 * r["enfado"], .52 * r["enfado"] - .16 * r["cejas"]
            _lapiz(p, T, .3 if r["enfado"] > .5 else .22)
            p.drawLine(QPointF(-.85, y + k), QPointF(.95, y - k))
        if r["lagrimas"]:
            _lleno(p, AZUL, _gota(.45, 1.75, .5), "#2f6bc0", .1)
        p.restore()
    p.save()
    p.translate(256, 352)
    p.scale(46, 46)
    _boca(p, r["boca"], r)
    p.restore()
    p.save()
    p.scale(48, 48)
    if r["sudor"]:
        _lleno(p, AZUL, _gota(9.35, 2.35, .62), "#2f6bc0", .1)
    if r["vena"]:
        _lapiz(p, "#e0182c", .2)
        for a in range(4):
            p.save()
            p.translate(1.6, 1.7)
            p.rotate(90 * a)
            p.drawArc(QRectF(.16, .16, 1.0, 1.0), 95 * 16, 80 * 16)
            p.restore()
    p.restore()


for _n, _r in HECHAS.items():
    registra(_n, _r, False)
