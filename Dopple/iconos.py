"""Iconos de la barra de herramientas, dibujados por código a 24 y 48 px."""
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

AZUL, VERDE, ROJO, AMBAR, GRIS, LILA = "#2f7dd1", "#3f9c35", "#d13c30", "#e8a317", "#6b7480", "#8a5cc9"


def _tono(c, y0=3, y1=21):
    g = QLinearGradient(0, y0, 0, y1)
    g.setColorAt(0, QColor(c).lighter(150))
    g.setColorAt(1, QColor(c))
    return QBrush(g)


def _linea(p, c, g=2.0):
    p.setPen(QPen(QColor(c), g, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)


def _lleno(p, c):
    p.setPen(QPen(QColor(c).darker(145), 1, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(_tono(c))


def _poli(p, *q):
    p.drawPolygon(QPolygonF([QPointF(*x) for x in q]))


def _flecha(p, x, y, ang, t=4.5):
    a = math.radians(ang)
    _poli(p, *[(x + t * k * math.cos(a + d), y + t * k * math.sin(a + d)) for k, d in ((1, 0), (.8, 2.3), (.8, -2.3))])


def _hoja(p, x=5, y=2.5, w=14, h=19):
    p.setPen(QPen(QColor("#7b8794"), 1))
    p.setBrush(QColor("#ffffff"))
    _poli(p, (x, y), (x + w - 5, y), (x + w, y + 5), (x + w, y + h), (x, y + h))
    p.setBrush(QColor("#dbe4ee"))
    _poli(p, (x + w - 5, y), (x + w, y + 5), (x + w - 5, y + 5))


def _cubo(p, cx, cy, r, c):
    a, b = r * .87, r * .5
    p.setPen(QPen(QColor(c).darker(160), .9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    for k, q in ((155, ((0, -r), (a, -b), (0, 0), (-a, -b))), (115, ((-a, -b), (0, 0), (0, r), (-a, b))), (85, ((a, -b), (0, 0), (0, r), (a, b)))):
        p.setBrush(QColor(c).lighter(k) if k > 99 else QColor(c).darker(118))
        _poli(p, *[(cx + x, cy + y) for x, y in q])


def _pinta(p, n):
    if n == "nuevo":
        _hoja(p)
        _lleno(p, AMBAR)
        _poli(p, *[(6.5 + r * math.sin(i * math.pi / 4), 6.5 - r * math.cos(i * math.pi / 4)) for i, r in enumerate((4.8, 2) * 4)])
    elif n == "abrir":
        _lleno(p, "#e3b341")
        _poli(p, (2.5, 5), (9, 5), (11, 7.5), (20, 7.5), (20, 19.5), (2.5, 19.5))
        _lleno(p, "#f6d060")
        _poli(p, (5.5, 11), (22.5, 11), (19.5, 19.5), (2.5, 19.5))
    elif n == "guardar":
        _lleno(p, "#4a78c2")
        p.drawRoundedRect(QRectF(3, 3, 18, 18), 1.6, 1.6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawRect(QRectF(6.5, 3.6, 11, 7.4))
        p.setBrush(QColor("#dde3ea"))
        p.drawRect(QRectF(7.5, 14, 9, 6.6))
        p.setBrush(QColor("#33548c"))
        p.drawRect(QRectF(9, 15, 2.4, 4.6))
    elif n in ("deshacer", "rehacer"):
        if n == "rehacer":
            p.translate(24, 0)
            p.scale(-1, 1)
        c = QPainterPath(QPointF(6, 10))
        c.cubicTo(12, 5, 21, 8, 19, 18.5)
        _linea(p, AZUL, 3.2)
        p.drawPath(c)
        _lleno(p, AZUL)
        _poli(p, (2, 11.2), (9.4, 4.6), (10, 13.2))
    elif n == "mover":
        _linea(p, AZUL, 2.2)
        p.drawLine(QPointF(12, 5), QPointF(12, 19))
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
        _lleno(p, AZUL)
        for x, y, a in ((12, 4.5, -90), (12, 19.5, 90), (4.5, 12, 180), (19.5, 12, 0)):
            _flecha(p, x, y, a, 3.8)
    elif n == "girar":
        _linea(p, VERDE, 2.8)
        p.drawArc(QRectF(4, 4, 16, 16), 60 * 16, 285 * 16)
        _lleno(p, VERDE)
        _flecha(p, 17.4, 6.2, 40, 4.8)
    elif n == "tamaño":
        _lleno(p, "#9db4d0")
        p.drawRect(QRectF(3, 13, 8, 8))
        _linea(p, GRIS, 1)
        p.drawRect(QRectF(3, 3, 18, 18))
        _linea(p, AMBAR, 2.4)
        p.drawLine(QPointF(12, 12), QPointF(17, 7))
        _lleno(p, AMBAR)
        _flecha(p, 17.6, 6.4, -45, 4)
    elif n == "esculpir":
        _lleno(p, "#d9a37a")
        p.drawEllipse(QRectF(2.5, 9, 14, 12.5))
        _lleno(p, GRIS)
        _poli(p, (11, 13.5), (18.5, 3), (21.5, 5), (13.6, 15.2))
        _lleno(p, ROJO)
        _poli(p, (10.4, 16.6), (11, 13.5), (13.6, 15.2))
    elif n == "huesos":
        for g, c in ((6.2, "#5d6672"), (4, "#f4f1e6")):
            p.setPen(QPen(QColor(c), g, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(7.5, 16.5), QPointF(16.5, 7.5))
            for x, y in ((5, 15.5), (8.5, 19), (15.5, 5), (19, 8.5)):
                p.drawPoint(QPointF(x, y)) if g < 5 else p.drawEllipse(QRectF(x - .4, y - .4, .8, .8))
    elif n == "clave":
        _lleno(p, AMBAR)
        _poli(p, (12, 3), (21, 12), (12, 21), (3, 12))
    elif n == "iman":
        c = QPainterPath(QPointF(6, 5))
        c.lineTo(6, 12)
        c.arcTo(QRectF(6, 6.5, 12, 12), 180, 180)
        c.lineTo(18, 5)
        _linea(p, "#8f221a", 6.4)
        p.drawPath(c)
        _linea(p, ROJO, 4.6)
        p.drawPath(c)
        p.setPen(QPen(QColor("#e8edf2"), 4.6, Qt.SolidLine, Qt.FlatCap))
        for x in (6, 18):
            p.drawLine(QPointF(x, 2.8), QPointF(x, 7))
    elif n == "duplicar":
        _hoja(p, 3, 2.5, 12, 15)
        _hoja(p, 9, 6.5, 12, 15)
    elif n == "repetir":
        for x, y in ((6.5, 7), (17, 7), (6.5, 17), (17, 17)):
            _cubo(p, x, y, 5, AZUL)
    elif n == "fundir":
        _lleno(p, LILA)
        c = QPainterPath()
        c.addEllipse(QRectF(2, 7, 11.5, 11.5))
        e = QPainterPath()
        e.addEllipse(QRectF(10, 4, 12, 12))
        p.drawPath(c.united(e))
    elif n == "suelo":
        _cubo(p, 12, 10, 6.5, AMBAR)
        _linea(p, VERDE, 2.6)
        p.drawLine(QPointF(2.5, 20), QPointF(21.5, 20))
    elif n == "borrar":
        _linea(p, "#8f221a", 5)
        for a, b in (((6, 6), (18, 18)), ((18, 6), (6, 18))):
            p.drawLine(QPointF(*a), QPointF(*b))
        _linea(p, ROJO, 3.2)
        for a, b in (((6, 6), (18, 18)), ((18, 6), (6, 18))):
            p.drawLine(QPointF(*a), QPointF(*b))
    elif n == "animar":
        _lleno(p, VERDE)
        _poli(p, (6, 3), (20.5, 12), (6, 21))
    elif n == "centrar":
        _linea(p, GRIS, 2)
        for x, y, i, j in ((3, 3, 1, 1), (21, 3, -1, 1), (3, 21, 1, -1), (21, 21, -1, -1)):
            p.drawPolyline(QPolygonF([QPointF(x + 5 * i, y), QPointF(x, y), QPointF(x, y + 5 * j)]))
        _cubo(p, 12, 12, 5.5, AZUL)
    elif n == "foto":
        _lleno(p, GRIS)
        _poli(p, (8, 6), (9.5, 3.5), (14.5, 3.5), (16, 6))
        p.drawRoundedRect(QRectF(2, 6, 20, 14), 2, 2)
        _lleno(p, "#5aa3e6")
        p.drawEllipse(QRectF(7.5, 8.5, 9, 9))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 190))
        p.drawEllipse(QRectF(9.3, 10.2, 3, 3))
    elif n == "vtuber":
        _lleno(p, "#f08cc0")
        _poli(p, (4.5, 10), (5, 2), (11, 6))
        _poli(p, (19.5, 10), (19, 2), (13, 6))
        p.setPen(QPen(QColor("#b98568"), 1))
        p.setBrush(QColor("#ffe6d2"))
        p.drawEllipse(QRectF(3.5, 5, 17, 16.5))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3a2a4a"))
        for x in (7.2, 13.8):
            p.drawEllipse(QRectF(x, 10.5, 3, 4.6))
        _linea(p, "#c0504a", 1.4)
        p.drawArc(QRectF(9.5, 14, 5, 4), 200 * 16, 140 * 16)
    elif n == "atomo":
        for a in (0, 60, 120):
            p.save()
            p.translate(12, 12)
            p.rotate(a)
            _linea(p, AZUL, 1.5)
            p.drawEllipse(QRectF(-10, -4, 20, 8))
            p.restore()
        _lleno(p, ROJO)
        p.drawEllipse(QRectF(9, 9, 6, 6))
    elif n == "exportar":
        _cubo(p, 9.5, 14, 7, ROJO)
        _linea(p, VERDE, 2.6)
        p.drawLine(QPointF(12, 11), QPointF(18.4, 5))
        _lleno(p, VERDE)
        _flecha(p, 18.8, 4.6, -43, 4.6)
    elif n == "fisica":   # una pelota que bota
        _linea(p, GRIS, 1.6)
        p.drawLine(QPointF(2.5, 21), QPointF(21.5, 21))
        p.setPen(QPen(QColor(AZUL), 1.5, Qt.DotLine, Qt.RoundCap))
        q = QPainterPath(QPointF(3, 5))
        q.quadTo(QPointF(8, 6), QPointF(9, 19))
        q.quadTo(QPointF(11, 9), QPointF(15, 10))
        p.drawPath(q)
        _lleno(p, ROJO)
        p.drawEllipse(QPointF(17, 12), 4.6, 4.6)
    elif n == "jugar":   # mando
        _lleno(p, LILA)
        q = QPainterPath()
        q.addRoundedRect(QRectF(2, 7, 20, 11), 5.5, 5.5)
        p.drawPath(q)
        _linea(p, "#ffffff", 2)
        p.drawLine(QPointF(5, 12.5), QPointF(10, 12.5))
        p.drawLine(QPointF(7.5, 10), QPointF(7.5, 15))
        p.setPen(Qt.NoPen)
        for x, y, c in ((15, 14, "#ffd23f"), (18, 11, "#7dff9a")):
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(x, y), 1.5, 1.5)
    elif n == "app":
        _cubo(p, 12, 12, 11, AMBAR)


epoca = ""      # aspecto puesto: cambia cómo se dibujan
MIOS = None     # carpeta con las imágenes del usuario
TODOS = {"nuevo": "Nuevo", "abrir": "Abrir", "guardar": "Guardar", "deshacer": "Deshacer", "rehacer": "Rehacer", "mover": "Mover", "girar": "Girar", "tamaño": "Tamaño", "esculpir": "Esculpir", "huesos": "Huesos",
         "iman": "Imán", "duplicar": "Duplicar", "repetir": "Repetir", "fundir": "Fundir", "suelo": "Al suelo", "borrar": "Borrar", "animar": "Animar", "fisica": "Física", "jugar": "Jugar", "centrar": "Centrar",
         "atomo": "Átomos", "foto": "Foto", "vtuber": "VTuber", "exportar": "Exportar", "clave": "Clave"}
VGA = [QColor(c).getRgb()[:3] for c in ("#000000", "#800000", "#008000", "#808000", "#000080", "#800080", "#008080", "#c0c0c0", "#808080", "#ff0000", "#00ff00", "#ffff00", "#0000ff", "#ff00ff", "#00ffff", "#ffffff")]


def pon_mio(n, ruta):
    im = QImage(ruta)
    if im.isNull():
        return False
    MIOS.mkdir(parents=True, exist_ok=True)
    return im.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(str(MIOS / f"{n}.png"), "PNG")


def quita_mios():
    for n in TODOS:
        (MIOS / f"{n}.png").unlink(missing_ok=True)


def _dieciseis(m):
    """Como en Windows 98: 24 puntos, 16 colores y ni un borde suavizado."""
    a = np.frombuffer(m.toImage().convertToFormat(QImage.Format_RGBA8888).constBits(), "u1").reshape(24, 24, 4).astype(int)
    pal = np.array(VGA)
    c = a[..., :3] * 1.12 - 8
    f = np.dstack([pal[((c[:, :, None] - pal) ** 2).sum(-1).argmin(-1)], np.where(a[..., 3] > 110, 255, 0)]).astype("u1").copy()
    return QPixmap.fromImage(QImage(f.data, 24, 24, 96, QImage.Format_RGBA8888).copy())


def _brillo(m, t, xp):
    """XP: colores más vivos y sombra. 7: reflejo de cristal en la mitad de arriba."""
    r = QPixmap(t, t)
    r.fill(Qt.transparent)
    p = QPainter(r)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    if xp:
        s = QPixmap(m)
        q = QPainter(s)
        q.setCompositionMode(QPainter.CompositionMode_SourceIn)
        q.fillRect(s.rect(), QColor(30, 40, 80, 90))
        q.end()
        p.drawPixmap(QRectF(t * .06, t * .07, t * .95, t * .95), s, QRectF(s.rect()))
    p.drawPixmap(QRectF(0, 0, t * .96, t * .96), m, QRectF(m.rect()))
    g = QPixmap(m)
    q = QPainter(g)
    q.setCompositionMode(QPainter.CompositionMode_SourceIn)
    b = QLinearGradient(0, 0, 0, t)
    for x, k in ((0, 150), (.46, 70), (.5, 0), (1, 0)) if not xp else ((0, 90), (.7, 0)):
        b.setColorAt(x, QColor(255, 255, 255, k))
    q.fillRect(g.rect(), b)
    q.end()
    p.drawPixmap(QRectF(0, 0, t * .96, t * .96), g, QRectF(g.rect()))
    p.end()
    return r


def icono(n):
    r = QIcon()
    if MIOS and (MIOS / f"{n}.png").exists():
        m = QPixmap(str(MIOS / f"{n}.png"))
        if not m.isNull():
            return QIcon(m)
    for t in (24, 48):
        m = QPixmap(t, t)
        m.fill(Qt.transparent)
        p = QPainter(m)
        p.setRenderHint(QPainter.Antialiasing, epoca != "98")
        p.scale(t / 24, t / 24)
        _pinta(p, n)
        p.end()
        if epoca == "98":
            if t == 24:
                m = _dieciseis(m)
                r.addPixmap(m)
                r.addPixmap(m.scaled(48, 48))
            continue
        r.addPixmap(_brillo(m, t, epoca == "xp") if epoca in ("xp", "7") else m)
    return r


def color(c, w=26, h=18):
    """Muestra de color para un botón."""
    m = QPixmap(w, h)
    m.fill(QColor(c))
    p = QPainter(m)
    p.setPen(QColor(0, 0, 0, 90))
    p.drawRect(0, 0, w - 1, h - 1)
    p.end()
    return QIcon(m)
