"""Modo Huesos: coger los huesos con el ratón, línea de tiempo y fotogramas clave."""
import copy
import math
import time

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QCheckBox, QComboBox, QBoxLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QSpinBox, QStyle, QToolButton, QVBoxLayout, QWidget

import huesos as hu
import iconos
import motor as mt
import personajes as per

COLOR = {"L": "#3aa0ff", "R": "#ff6a5a", "": "#ffd23f", "pelo": "#c79bff"}
EJES = ("#e4473c", "#4fae3a", "#2f7de0")
A = hu.AHORA


def es_figura(o):
    return o["forma"] == "Personaje" and o["texto"] != per.TELEFONO


def lado(h, pelo=()):
    return "pelo" if h in pelo else "" if h in hu.TRONCO or h == "raiz" else h[-1] if h[-1] in "LR" else ""


class Control:
    """Lo que pasa en el dibujo 3D cuando está puesto el modo Huesos."""

    def __init__(self, app):
        self.app, self.hueso, self.sobre, self.accion, self.copiada = app, "", None, None, None
        self.mas = set()   # puntos elegidos a la vez, con Ctrl

    # --- a quién y en qué postura
    def quien(self):
        s = [o for o in self.app.elegidos() if es_figura(o)] or [o for o in self.app.objs if es_figura(o)]
        return s[0] if s else None

    def postura(self, o):
        n, base, _ = (o["texto"].split("|") + ["", ""])[:3]
        if not o["claves"]:
            return hu.Postura(n, base or "Parada")
        p = hu.pista(o, A.anim["largo"], A.anim["bucle"])
        return hu.Postura(n, p.antes(A.f)["base"], *p.en(A.f))

    def escribe(self, o, p, cara=None):
        """Guarda la postura como clave del fotograma actual."""
        f, viejas = round(A.f), o["claves"]
        if not viejas:
            n, base, c = per.partes(o["texto"])
            viejas = [] if f == 0 else [hu.Postura(n, base).clave(0, c)]
            antes = dict(cara=c, paso="Suave")
        else:
            antes = hu.pista(o, A.anim["largo"], A.anim["bucle"]).antes(f)
        o["claves"] = sorted([c for c in viejas if c["t"] != f] + [p.clave(f, cara or antes["cara"], antes["paso"])], key=lambda c: c["t"])

    # --- puntos que se pueden coger
    def puntos(self, p):
        """{nombre: (hueso, sitio en el personaje, qué hace)}: 'lleva' la mano o el pie, 'cadera', 'raiz' o 'apunta' el hueso."""
        e, r = p.e, {}
        punta = {m[0]: m for m in e.muelles}
        hijo = {}
        for i, q in enumerate(e.padre):
            if q >= 0:
                hijo.setdefault(q, i)
        for i, h in enumerate(e.nombres):
            if h == "hips":
                r[h] = h, p.pos[i], "cadera"
                r["raiz"] = h, p.pos[i] * (1, 0, 1), "raiz"
            elif h == "head":
                r[h] = h, p.pos[i] + p.R[i] @ (np.array([0, .30, .0]) * e.K[i]), "apunta"
            elif h.startswith(("hand", "foot")):
                r[h] = h, p.pos[i], "lleva"
                fin = p.de("middle0" + h[-1]) if h[0] == "h" else p.pos[i] + p.R[i] @ (np.array([0, -.05, .13]) * e.K[i])
                r["punta " + h] = h, fin, "apunta"
            elif h in ("figura",):
                continue
            elif i in punta:
                _, d, l, *_ = punta[i]
                r[h] = h, p.pos[i] + p.R[i] @ d * l, "apunta"
            elif h.startswith(hu.DEDOS):
                if h[:-1].endswith("2"):
                    r[h] = h, p.pos[i] + (p.pos[i] - p.pos[e.padre[i]]) * .8, "apunta"
                else:
                    r[h] = h, p.pos[e.ix[h[:-2] + str(int(h[-2]) + 1) + h[-1]]], "apunta"
            elif i in hijo and h not in ("fore" + h[-1], "shin" + h[-1]):
                r[h] = h, p.pos[hijo[i]] if h != "chest" else p.de("neck"), "apunta"
        return r

    def visibles(self, o, p):
        """Los puntos en pantalla. Los dedos solo salen de cerca o si se está con esa mano."""
        v, m = self.app.vista, mt.matriz(o)
        fuera = {}
        px = v.height() / (2 * v.cam.dist * math.tan(math.radians(v.cam.fov / 2))) * abs(o["tam"][1])   # píxeles por unidad
        for k, (h, x, que) in self.puntos(p).items():
            dedo = h.startswith(hu.DEDOS)
            if dedo and px < 900 and not (self.hueso.startswith(hu.DEDOS + ("hand",)) and self.hueso[-1] == h[-1] and px > 330):
                continue
            q = v.pantalla((m @ np.append(x, 1))[:3])
            if q is not None:
                fuera[k] = h, q, que, 3.5 if dedo else 5 if h in p.e.pelo or k.startswith("punta") else 7
        return fuera

    def anillos(self, o, p):
        """[(eje en la escena, puntos)] para girar el hueso elegido."""
        if self.hueso not in p.e.ix:
            return None, []
        i, m, v = p.e.ix[self.hueso], mt.matriz(o), self.app.vista
        c = (m @ np.append(p.pos[i], 1))[:3]
        r = float(np.linalg.norm(v.cam.ojo() - c)) * .085
        giro = mt.rotacion(o["rot"]) @ p.R[i]
        fuera = []
        for k in range(3):
            a, b = giro[:, (k + 1) % 3], giro[:, (k + 2) % 3]
            q = [v.pantalla(c + r * (a * math.cos(t) + b * math.sin(t))) for t in np.linspace(0, 2 * math.pi, 41)]
            if None not in q:
                fuera.append((k, giro[:, k], q))
        return c, fuera

    # --- dibujo
    def pinta(self, g):
        o = self.quien()
        if o is None or self.app.play.isChecked():
            return
        p, v = self.postura(o), self.app.vista
        m, e = mt.matriz(o), p.e
        s = [v.pantalla((m @ np.append(x, 1))[:3]) for x in p.pos]
        for grosor, tinta in ((5, "#80141420"), (2.4, None)):
            for i, q in enumerate(e.padre):
                h = e.nombres[i]
                if q < 0 or None in (s[i], s[q]) or h.startswith(hu.DEDOS) or h == "figura":
                    continue
                if h in e.pelo and (e.nombres[q] not in e.pelo or grosor > 4):   # del pelo, solo el mechón: así no tapa la cara
                    continue
                g.setPen(QPen(QColor(tinta) if tinta else QColor(COLOR[lado(h, e.pelo)]), grosor, Qt.SolidLine, Qt.RoundCap))
                g.drawLine(s[q], s[i])
        _, an = self.anillos(o, p)
        g.setBrush(Qt.NoBrush)
        for k, _, q in an:
            vivo = ("anillo", k) in (self.sobre, self.accion and self.accion[0])
            for c, w in ((QColor(20, 20, 26, 130), 5), (QColor("#ffffff" if vivo else EJES[k]), 3)):
                g.setPen(QPen(c, w))
                g.drawPolyline(QPolygonF(q))
        for k, (h, q, que, r) in self.visibles(o, p).items():
            vivo = ("punto", k) in (self.sobre, self.accion and self.accion[0])
            g.setPen(QPen(QColor("#1b1b22"), 1.5))
            g.setBrush(QColor("#ffffff") if vivo else QColor(COLOR[lado(h, e.pelo)]).lighter(130) if h == self.hueso else QColor(COLOR[lado(h, e.pelo)]))
            r += 2 * vivo
            if k in self.mas and len(self.mas) > 1:   # elegidos con Ctrl
                g.setPen(QPen(QColor("#ffd23f"), 3))
                r += 1
            if que == "lleva":
                g.drawRect(QRectF(q.x() - r, q.y() - r, 2 * r, 2 * r))
            elif que == "cadera":
                g.drawPolygon(QPolygonF([q + QPointF(0, -r - 4), q + QPointF(r + 4, 0), q + QPointF(0, r + 4), q + QPointF(-r - 4, 0)]))
            elif que == "raiz":
                g.drawEllipse(q, r + 9, (r + 9) * .45)
            else:
                g.drawEllipse(q, r, r)
        if self.sobre and self.sobre[0] == "punto" and not self.accion:
            k = self.sobre[1]
            t = "Mover entero" if k == "raiz" else ("Girar " + hu.legible(k[6:]).lower()) if k.startswith("punta") else hu.legible(k)
            q = self.app.vista.raton + QPointF(16, -10)
            f = g.fontMetrics().boundingRect(t)
            g.setPen(QPen(QColor("#767676"), 1))
            g.setBrush(QColor("#ffffff"))
            g.drawRect(QRectF(q.x() - 5, q.y() - f.height() + 1, f.width() + 11, f.height() + 5))
            g.setPen(QColor("#1b1b22"))
            g.drawText(q, t)

    # --- ratón
    def que_hay(self, pos):
        o = self.quien()
        if o is None or self.app.play.isChecked():
            return None
        p = self.postura(o)
        mejor, dist = None, 1.0
        for k, (h, q, que, r) in self.visibles(o, p).items():
            d = q - pos
            a = (d.x() / (r + 11)) ** 2 + (d.y() / (r * .45 + 9)) ** 2 if que == "raiz" else (math.hypot(d.x(), d.y()) / (r + 5)) ** 2
            if a < dist:
                mejor, dist = ("punto", k), a
        if mejor:
            return mejor
        dist = 8
        for k, _, q in self.anillos(o, p)[1]:
            for a, b in zip(q, q[1:]):
                ab, ap = b - a, pos - a
                t = max(0, min(1, (ab.x() * ap.x() + ab.y() * ap.y()) / (ab.x() ** 2 + ab.y() ** 2 or 1)))
                d = math.hypot(ap.x() - ab.x() * t, ap.y() - ab.y() * t)
                if d < dist:
                    mejor, dist = ("anillo", k), d
        return mejor

    def pasa(self, pos):
        s = self.que_hay(pos)
        if s != self.sobre or s:
            self.sobre = s
            self.app.vista.setCursor(Qt.OpenHandCursor if s else Qt.ArrowCursor)
            self.app.vista.update()

    def pulsa(self, pos, sumar=False):
        """True si se ha cogido algo. Con sumar (Ctrl), el punto entra o sale del grupo elegido."""
        o, que = self.quien(), self.que_hay(pos)
        if not que:
            if not sumar:
                self.mas = set()
            return False
        if que[0] == "punto":
            if sumar and que[1] in self.mas and len(self.mas) > 1:
                self.mas = self.mas - {que[1]}
                self.hueso = self.puntos(self.postura(o))[next(iter(self.mas))][0]
                self.app.refrescar_panel()
                return True
            self.mas = self.mas | {que[1]} if sumar else self.mas if que[1] in self.mas else {que[1]}
        self.app.sel = {o["id"]}
        v, p = self.app.vista, self.postura(o)
        self.sobre = que
        if que[0] == "punto":
            self.hueso, x, tipo = self.puntos(p)[que[1]]
            c = (mt.matriz(o) @ np.append(x, 1))[:3]
            n = np.array([0, 1.0, 0]) if tipo == "raiz" else v.cam.ojo() - c
        else:
            c, an = self.anillos(o, p)
            tipo, n = "anillo", next(e for k, e, _ in an if k == que[1])
        n = n / np.linalg.norm(n)
        ojo = v.cam.ojo() - c
        canto = tipo == "anillo" and abs(ojo @ n) / np.linalg.norm(ojo) < .15
        self.accion = que, tipo, p, c, n, None if canto else v.en_plano(pos, c, n), pos, o
        self.app.refrescar_panel()
        return True

    def arrastra(self, pos):
        que, tipo, p0, c, n, desde, inicio, o = self.accion
        v = self.app.vista
        p = hu.Postura(p0.e.n, p0.base, p0.L, p0.cadera)
        if tipo == "anillo":
            q = v.en_plano(pos, c, n) if desde is not None else None
            if q is not None:
                a, b = desde - c, q - c
                g = math.degrees(math.atan2(np.dot(np.cross(a, b), n), np.dot(a, b)))
            else:
                g = (pos.x() - inicio.x() + inicio.y() - pos.y()) * .6
            if self.app.iman.isChecked():
                g = round(g / 15) * 15
            eje = p0.R[p0.e.ix[self.hueso]][:, que[1]]
            for h in self.varios(p0):   # cada hueso elegido gira sobre sí mismo lo mismo
                p.gira(h, eje, g)
        else:
            q = v.en_plano(pos, c, n)
            if q is None or desde is None:
                return
            inv = np.linalg.inv(mt.matriz(o))
            d = inv[:3, :3] @ (q - desde)
            de, orden = self.puntos(p0), ("raiz", "cadera", "apunta", "lleva")
            for k in sorted(self.mas & set(de) or {que[1]}, key=lambda k: (orden.index(de[k][2]), p0.e.ix[de[k][0]])):
                h, x, t = de[k]
                if t == "raiz":
                    p.mueve(d * (1, 0, 1), False)
                elif t == "cadera":
                    p.mueve(d)
                elif t == "lleva":
                    p.alcanza(h, x + d)
                else:
                    p.apunta(h, x + d, self.puntos(p)[k][1])
        self.escribe(o, p)
        self.app.tocar(panel=False)
        self.app.linea.pon()

    def suelta(self):
        self.accion = None

    def varios(self, p):
        """Los huesos elegidos, de los de arriba a los de abajo."""
        q = self.puntos(p)
        return sorted({self.hueso} | {q[k][0] for k in self.mas if k in q}, key=lambda h: p.e.ix.get(h, 0)) if len(self.mas) > 1 else [self.hueso]

    # --- órdenes de los botones
    def cambia(self, fn, cara=None):
        """Aplica fn a la postura actual y la guarda."""
        o = self.quien()
        if o is None:
            self.app.avisar("Pon antes un personaje en la escena.")
            return
        p = self.postura(o)
        self.escribe(o, fn(p) or p, cara)
        self.app.tocar()
        self.app.confirmar()
        self.app.linea.pon()

    def endereza(self):
        """Devuelve el hueso elegido, y los que cuelgan de él, a como estaban en la pose."""
        def fn(p):
            if self.hueso not in p.e.ix:
                return hu.Postura(p.e.n, p.base)
            for i in [p.e.ix[h] for h in self.varios(p)]:
                for k in [i] + [k for k in range(len(p.L)) if i in hu._arriba(p.e, k)]:
                    p.L[k] = p.e.bases[p.base][0][k]
            p.mira()
        self.cambia(fn)


class Regla(QWidget):
    """Regla con los fotogramas y una fila de claves por personaje."""
    IZQ, ALTO, FILA = 116, 24, 24

    def __init__(self, linea):
        super().__init__()
        self.l, self.accion, self.marca = linea, None, None   # marca: (id del personaje, fotograma) de la clave elegida
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName("Línea de tiempo")

    def filas(self):
        return [o for o in self.l.app.objs if es_figura(o)][:6]

    def ajusta(self):
        self.setFixedHeight(self.ALTO + self.FILA * max(1, len(self.filas())) + 3)
        self.update()

    def x(self, f):
        return self.IZQ + 10 + (self.width() - self.IZQ - 24) * f / max(1, A.anim["largo"])

    def f(self, x):
        return max(0, min(A.anim["largo"], round((x - self.IZQ - 10) / max(1, self.width() - self.IZQ - 24) * A.anim["largo"])))

    def paintEvent(self, _):
        g, pal = QPainter(self), self.palette()
        g.setRenderHint(QPainter.Antialiasing)
        base, texto, linea, mano = pal.color(QPalette.Base), pal.color(QPalette.Text), pal.color(QPalette.Mid), pal.color(QPalette.Highlight)
        g.fillRect(self.rect(), base)
        g.fillRect(0, 0, self.width(), self.ALTO, pal.color(QPalette.Window))
        largo, fps = A.anim["largo"], A.anim["fps"]
        ancho = (self.width() - self.IZQ - 24) / largo
        salto = next((s for s in (1, 2, 5, 10, fps, 2 * fps, 5 * fps, 10 * fps, 30 * fps, 60 * fps) if s * ancho >= 34), 120 * fps)
        fs, yo = self.filas(), self.l.control.quien()
        for i, o in enumerate(fs):
            y = self.ALTO + i * self.FILA
            if o is yo:
                c = QColor(mano)
                c.setAlpha(36)
                g.fillRect(0, y, self.width(), self.FILA, c)
        for f in range(0, largo + 1, salto):
            x = self.x(f)
            g.setPen(QPen(linea, 1))
            g.drawLine(QPointF(x, self.ALTO - 5), QPointF(x, self.height()))
            g.setPen(texto)
            g.drawText(QRectF(x - 30, 1, 60, self.ALTO - 7), Qt.AlignCenter, str(f))
        g.setPen(texto)
        if not fs:
            g.drawText(QRectF(self.IZQ, self.ALTO, self.width() - self.IZQ, self.FILA), Qt.AlignCenter, "Pon un personaje de la pestaña Personajes para animarlo")
        for i, o in enumerate(fs):
            y = self.ALTO + i * self.FILA
            g.setPen(linea)
            g.drawLine(0, y, self.width(), y)
            g.setPen(texto)
            g.drawText(QRectF(8, y, self.IZQ - 12, self.FILA), Qt.AlignVCenter | Qt.AlignLeft, g.fontMetrics().elidedText(o["nombre"], Qt.ElideRight, self.IZQ - 14))
            for c in o["claves"]:
                q, r = QPointF(self.x(c["t"]), y + self.FILA / 2), 6
                g.setPen(QPen(texto, 1))
                g.setBrush(mano if self.marca == (o["id"], c["t"]) else QColor("#ffd23f") if c["t"] == round(A.f) else QColor("#c9ced6"))
                g.drawPolygon(QPolygonF([q + QPointF(0, -r), q + QPointF(r, 0), q + QPointF(0, r), q + QPointF(-r, 0)]))
        x = self.x(A.f)
        g.setPen(QPen(QColor("#d13c30"), 1.6))
        g.drawLine(QPointF(x, 0), QPointF(x, self.height()))
        g.setBrush(QColor("#d13c30"))
        g.drawPolygon(QPolygonF([QPointF(x - 5, 0), QPointF(x + 5, 0), QPointF(x + 5, 5), QPointF(x, 10), QPointF(x - 5, 5)]))

    def clave_en(self, p):
        i = int((p.y() - self.ALTO) // self.FILA)
        fs = self.filas()
        if p.y() < self.ALTO or i >= len(fs):
            return None, None
        c = min(fs[i]["claves"], key=lambda c: abs(self.x(c["t"]) - p.x()), default=None)
        return fs[i], c if c and abs(self.x(c["t"]) - p.x()) < 8 else None

    def mousePressEvent(self, e):
        p = e.position()
        o, c = self.clave_en(p)
        a = self.l.app
        a.confirmar()
        if o:
            a.elegir([o])
        self.marca = (o["id"], c["t"]) if c else None
        if c:
            self.l.ve(c["t"])
            self.accion = o, c["t"], o["claves"]
            if e.button() == Qt.RightButton:
                self.accion = None
                self.l.menu_clave(e.globalPosition().toPoint())
        elif p.x() > self.IZQ:
            self.accion = "regla"
            self.l.ve(self.f(p.x()))
            if e.button() == Qt.RightButton:
                self.accion = None
                self.l.menu_clave(e.globalPosition().toPoint())
        self.update()

    def mouseMoveEvent(self, e):
        f = self.f(e.position().x())
        if self.accion == "regla":
            self.l.ve(f)
        elif self.accion:   # arrastrar una clave la cambia de sitio
            o, t, antes = self.accion
            o["claves"] = sorted([c for c in antes if c["t"] not in (t, f)] + [{**next(c for c in antes if c["t"] == t), "t": f}], key=lambda c: c["t"])
            self.marca = o["id"], f
            self.l.ve(f)
            self.l.app.tocar(panel=False)

    def mouseReleaseEvent(self, _):
        self.accion = None
        self.l.app.confirmar()


class Linea(QWidget):
    """Barra de abajo del modo Huesos."""

    def __init__(self, app, control):
        super().__init__()
        self.app, self.control, self.t0, self.quieto = app, control, 0.0, False
        self.regla = Regla(self)
        c = QVBoxLayout(self)
        c.setContentsMargins(8, 6, 8, 6)
        c.setSpacing(5)
        self.filas = QBoxLayout(QBoxLayout.LeftToRight)   # una fila, o dos si no cabe
        self.filas.setSpacing(4)
        h, self.fila2 = QHBoxLayout(), QHBoxLayout()
        self.fila1 = h
        for q in (h, self.fila2):
            q.setSpacing(4)
        self.filas.addLayout(h)
        self.filas.addLayout(self.fila2, 1)
        c.addLayout(self.filas)
        c.addWidget(self.regla)

        def boton(texto, fn, ayuda, icono=None):
            b = QToolButton(text=texto, toolTip=ayuda, autoRaise=False)
            b.setAccessibleName(ayuda)
            if icono is not None:
                b.setIcon(self.style().standardIcon(icono) if not isinstance(icono, str) else iconos.icono(icono))
                if isinstance(icono, str):
                    app.con_icono.append((b, icono))
                b.setIconSize(QSize(16, 16))
                if texto:
                    b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.clicked.connect(lambda *_: fn())
            h.addWidget(b)
            return b
        boton("", lambda: self.salta(-1), "Clave anterior", QStyle.SP_MediaSkipBackward)
        self.b_play = boton("", app.play.trigger, "Reproducir o parar (Espacio)", QStyle.SP_MediaPlay)
        boton("", lambda: self.salta(1), "Clave siguiente", QStyle.SP_MediaSkipForward)
        self.f = QSpinBox(toolTip="Fotograma actual", keyboardTracking=False)
        self.f.setAccessibleName("Fotograma actual")
        self.f.valueChanged.connect(self.ve)
        h.addWidget(self.f)
        h.addSpacing(8)
        boton("Clave", lambda: control.cambia(lambda p: p), "Guarda la postura en este fotograma (K)", "clave")
        boton("Quitar", self.quita, "Borra la clave de este fotograma", "borrar")
        boton("Copiar", self.copia, "Copia la postura")
        self.b_pega = boton("Pegar", self.pega, "Pega la postura copiada en este fotograma")
        boton("Espejo", lambda: control.cambia(lambda p: p.refleja()), "Cambia izquierda por derecha en esta postura")
        h = self.fila2
        b = QToolButton(text="Movimientos", popupMode=QToolButton.InstantPopup, toolTip="Animaciones ya hechas, que luego puedes retocar")
        m = QMenu(b)
        for n in hu.MOVIMIENTOS:
            m.addAction(n, lambda n=n: self.movimiento(n))
        m.addSeparator()
        for n in ("Andar", "Correr"):
            m.addAction(f"{n} hacia delante", lambda n=n: self.movimiento(n, True))
        m.addSeparator()
        m.addAction("Quitar la animación del personaje", self.vacia)
        b.setMenu(m)
        h.addWidget(b)
        h.addStretch()
        self.bucle, self.inercia = QCheckBox("Bucle", toolTip="Al llegar al final, vuelve a empezar"), QCheckBox("Pelo suelto", toolTip="El pelo, las orejas y la cola se mueven solos al reproducir")
        for q, k in ((self.bucle, "bucle"), (self.inercia, "inercia")):
            q.toggled.connect(lambda x, k=k: self.ajusta(k, bool(x)))
            h.addWidget(q)
        h.addWidget(QLabel("  Duración"))
        self.largo, self.fps = QSpinBox(toolTip="Fotogramas que dura", keyboardTracking=False), QComboBox(toolTip="Fotogramas por segundo")
        self.largo.setRange(2, 7200)
        self.largo.setAccessibleName("Duración en fotogramas")
        self.largo.valueChanged.connect(lambda x: self.ajusta("largo", x))
        for x in (12, 24, 30, 60):
            self.fps.addItem(f"{x} por segundo", x)
        self.fps.setAccessibleName("Fotogramas por segundo")
        self.fps.activated.connect(lambda _: self.ajusta("fps", self.fps.currentData()))
        h.addWidget(self.largo)
        h.addWidget(self.fps)
        b = QPushButton("Guardar vídeo...")
        b.clicked.connect(lambda: app.video())
        h.addWidget(b)
        self.pon()

    def minimumSizeHint(self):
        s = super().minimumSizeHint()
        return QSize(max(q.minimumSize().width() for q in (self.fila1, self.fila2)) + 16, s.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        cabe = self.fila1.sizeHint().width() + self.fila2.minimumSize().width() + 24 <= self.width()
        d = QBoxLayout.LeftToRight if cabe else QBoxLayout.TopToBottom
        if self.filas.direction() != d:
            self.filas.setDirection(d)
            self.fila1.setAlignment(Qt.Alignment() if cabe else Qt.AlignLeft)
            self.updateGeometry()

    # --- estado
    def pon(self):
        """Pone los controles como está la animación."""
        a, self.quieto = A.anim, True
        self.f.setMaximum(a["largo"])
        self.f.setValue(round(A.f))
        self.bucle.setChecked(a["bucle"])
        self.inercia.setChecked(a["inercia"])
        self.largo.setValue(a["largo"])
        i = self.fps.findData(a["fps"])
        if i < 0:
            self.fps.addItem(f"{a['fps']} por segundo", a["fps"])
            i = self.fps.count() - 1
        self.fps.setCurrentIndex(i)
        self.b_pega.setEnabled(self.control.copiada is not None)
        self.b_play.setIcon(self.style().standardIcon(QStyle.SP_MediaPause if self.app.play.isChecked() else QStyle.SP_MediaPlay))
        self.quieto = False
        self.regla.ajusta()

    def ajusta(self, k, x):
        if self.quieto or A.anim[k] == x:
            return
        A.anim = {**A.anim, k: x}
        A.f = min(A.f, A.anim["largo"])
        self.rebobina()
        self.app.tocar(panel=False)
        self.app.confirmar()
        self.pon()

    def ve(self, f):
        """Va a un fotograma; si se estaba reproduciendo, para."""
        if self.quieto:
            return
        if self.app.play.isChecked():
            self.app.play.trigger()
        A.f, A.suelta = float(f), False
        self.pon()
        self.app.refrescar_panel()
        self.app.vista.update()

    def rebobina(self):
        self.t0 = time.time() - (0 if A.f >= A.anim["largo"] else A.f) / A.anim["fps"]

    def avanza(self):
        """En marcha: coloca el fotograma que toca según el reloj."""
        a = A.anim
        f = (time.time() - self.t0) * a["fps"]
        if a["bucle"]:
            f %= a["largo"]
        elif f >= a["largo"]:
            f = a["largo"]
            if not any(o["anima"] != "Quieto" for o in self.app.objs) and self.app.play.isChecked():
                self.app.play.trigger()
        A.f = float(f)
        self.quieto = True
        self.f.setValue(int(f))
        self.quieto = False
        self.regla.update()

    # --- órdenes
    def salta(self, d):
        o = self.control.quien()
        ts = [c["t"] for c in o["claves"]] if o else []
        f = round(A.f)
        ts = [t for t in ts if (t - f) * d > 0]
        self.ve((min if d > 0 else max)(ts) if ts else (A.anim["largo"] if d > 0 else 0))

    def quita(self):
        o = self.control.quien()
        if o and any(c["t"] == round(A.f) for c in o["claves"]):
            o["claves"] = [c for c in o["claves"] if c["t"] != round(A.f)]
            self.app.tocar()
            self.app.confirmar()
            self.pon()
        else:
            self.app.avisar("En este fotograma no hay ninguna clave.")

    def copia(self):
        o = self.control.quien()
        if o:
            self.control.copiada = self.control.postura(o).clave(0, self.cara(o))
            self.app.avisar("Postura copiada. Ve a otro fotograma, o elige otro personaje, y pulsa Pegar.")
            self.pon()

    def pega(self):
        c = self.control.copiada
        self.control.cambia(lambda p: hu.postura(p.e.n, {**c, "giros": {k: q for k, q in c["giros"].items() if k in p.e.ix}}), c["cara"])

    def cara(self, o):
        v = A.ve(o)
        return v["cara"] if v else per.partes(o["texto"])[2]

    def movimiento(self, n, avanza=False):
        o = self.control.quien()
        if not o:
            self.app.avisar("Pon antes un personaje en la escena.")
            return
        a, otros = A.anim, any(x["claves"] for x in self.app.objs if x is not o)
        quien = o["texto"].split("|")[0]
        o["claves"] = hu.movimiento(n, quien, a["fps"], 0, a["largo"] if otros or avanza else None, avanza)
        if not otros or o["claves"][-1]["t"] > a["largo"]:   # solo en la escena: la duración se ajusta para que el bucle case
            A.anim = {**a, "largo": max(2, o["claves"][-1]["t"])}
        A.f = 0.0
        self.app.sel = {o["id"]}
        self.app.tocar()
        self.app.confirmar()
        self.rebobina()
        self.pon()
        if not self.app.play.isChecked():
            self.app.play.trigger()

    def vacia(self):
        o = self.control.quien()
        if o and o["claves"]:
            o["claves"] = []
            self.app.tocar()
            self.app.confirmar()
            self.pon()

    def paso(self, t):
        """Cómo se llega desde esta clave a la siguiente."""
        o = self.control.quien()
        if o and o["claves"]:
            c = hu.pista(o, A.anim["largo"], A.anim["bucle"]).antes(A.f)
            o["claves"] = [{**x, "paso": t} if x["t"] == c["t"] else x for x in copy.copy(o["claves"])]
            self.app.tocar()
            self.app.confirmar()

    def menu_clave(self, donde):
        m = QMenu(self)
        o = self.control.quien()
        hay = o and any(c["t"] == round(A.f) for c in o["claves"])
        if not hay:
            m.addAction("Poner clave aquí", lambda: self.control.cambia(lambda p: p))
        m.addAction("Copiar postura", self.copia)
        m.addAction("Pegar postura", self.pega).setEnabled(self.control.copiada is not None)
        if hay:
            m.addAction("Quitar clave", self.quita)
            s = m.addMenu("Hasta la siguiente clave")
            ya = next(c["paso"] for c in o["claves"] if c["t"] == round(A.f))
            for t in hu.PASOS:
                q = s.addAction(t, lambda t=t: self.paso(t))
                q.setCheckable(True)
                q.setChecked(t == ya)
        m.exec(donde)
