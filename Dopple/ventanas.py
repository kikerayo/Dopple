"""Ventanas aparte de Dopple: el editor de caras, el taller de texturas y el cambio de iconos."""
import copy
import math
import random

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget)

import caras
import catalogo as cat
import esculturas
import iconos
import motor as mt
import personajes as per

PREVIA = "\u200bprevia"   # nombre de la cara que se está probando: no sale en ninguna lista


def _grupo(t, en):
    q = QGroupBox(t)
    c = QVBoxLayout(q)
    c.setContentsMargins(9, 6, 9, 9)
    c.setSpacing(4)
    en.addWidget(q)
    return c


def _boton(t, fn, ayuda=""):
    b = QPushButton(t, toolTip=ayuda, autoDefault=False)
    b.clicked.connect(lambda *_: fn())
    return b


# ---------------------------------------------------------------- caras
class EditorCaras(QDialog):
    """Inventa una cara: se ve en el momento en un personaje o en una bola."""
    LADO = 430

    def __init__(self, app, fila, nombre=None):
        super().__init__(app)
        self.app, self.r, self.quieto, self.editando = app, dict(caras.NADA), False, nombre
        self.setWindowTitle("Editor de caras")
        self.pinta = QTimer(self, interval=25, singleShot=True, timeout=self.ver)
        h = QHBoxLayout(self)
        izq = QVBoxLayout()
        h.addLayout(izq)
        self.foto = QLabel(alignment=Qt.AlignCenter)
        self.foto.setFixedSize(self.LADO, self.LADO)
        self.foto.setAccessibleName("Vista previa de la cara")
        izq.addWidget(self.foto)
        f = QHBoxLayout()
        f.addWidget(QLabel("Probar en"))
        self.en = QComboBox()
        self.en.addItems([n for n in per.nombres() if n != per.TELEFONO] + ["Una bola"])
        s = app.elegidos()
        o = next((x for x in s if x["forma"] == "Personaje" and x["texto"] != per.TELEFONO), None)
        self.en.setCurrentText(o["texto"].split("|")[0] if o else "Una bola" if s else "Sona")
        self.en.currentTextChanged.connect(lambda _: self.pinta.start())
        f.addWidget(self.en, 1)
        izq.addLayout(f)
        f = QHBoxLayout()
        self.partir = QComboBox()
        self.partir.addItem("Empezar desde...")
        self.partir.addItems([*caras.HECHAS, *caras.PROPIAS])
        self.partir.activated.connect(lambda i: i and self.pon((caras.HECHAS | caras.PROPIAS)[self.partir.currentText()]))
        f.addWidget(self.partir, 1)
        f.addWidget(_boton("Al azar", self.azar, "Una cara cualquiera, a ver qué sale"))
        f.addWidget(_boton("En blanco", lambda: self.pon(caras.NADA)))
        izq.addLayout(f)
        izq.addStretch()
        w = QWidget()
        zona = QScrollArea(widgetResizable=True, frameShape=QScrollArea.NoFrame, horizontalScrollBarPolicy=Qt.ScrollBarAlwaysOff)
        zona.setWidget(w)
        zona.setMinimumWidth(372)
        d = QVBoxLayout(w)
        dcha = QVBoxLayout()
        h.addLayout(dcha, 1)
        dcha.addWidget(zona, 1)
        self.combos, self.filas, self.marcas = {}, {}, {}
        c = _grupo("Ojos", d)
        g = QGridLayout()
        c.addLayout(g)
        for i, (k, t, xs) in enumerate((("ojo_d", "El que queda a la izquierda", caras.OJOS), ("ojo_i", "El que queda a la derecha", caras.OJOS))):
            self._combo(g, i, k, t, xs)
        self.iguales = QCheckBox("Los dos ojos iguales", checked=True)
        c.addWidget(self.iguales)

        def fila_(c, k, t, a=0, z=1, fo="{:.0%}"):
            self.filas[k] = fila(t, a, z, lambda x, k=k: self.mueve(k, x), fo)
            c.addWidget(self.filas[k])
        fila_(c, "cierra_d", "Cerrar izquierda")
        fila_(c, "cierra_i", "Cerrar derecha")
        fila_(c, "mira_x", "Mirar a los lados", -1, 1)
        fila_(c, "mira_y", "Mirar arriba", -1, 1)
        q = QLabel("Cerrar y mirar cambian los ojos normales. Los de manga ya vienen con su gesto.", wordWrap=True)
        c.addWidget(q)
        c = _grupo("Cejas", d)
        fila_(c, "cejas", "Levantarlas")
        fila_(c, "enfado", "Enfado")
        c = _grupo("Boca", d)
        g = QGridLayout()
        c.addLayout(g)
        self._combo(g, 0, "boca", "Forma", caras.BOCAS)
        fila_(c, "sonrisa", "Sonrisa", -1, 1)
        fila_(c, "abre", "Abrirla")
        fila_(c, "morritos", "Morritos")
        c = _grupo("Extras", d)
        fila_(c, "colorete", "Colorete")
        fila_(c, "susto", "Cara de susto")
        g = QHBoxLayout()
        c.addLayout(g)
        for k, t in (("lagrimas", "Lágrimas"), ("sudor", "Gota de sudor"), ("vena", "Vena de enfado")):
            self.marcas[k] = QCheckBox(t)
            self.marcas[k].toggled.connect(lambda x, k=k: self.mueve(k, int(x)))
            g.addWidget(self.marcas[k])
        d.addStretch()
        f = QHBoxLayout()
        dcha.addLayout(f)
        f.addWidget(QLabel("Nombre"))
        self.nombre = QLineEdit(nombre or "", placeholderText="Mi cara", maxLength=24)
        self.nombre.returnPressed.connect(self.guardar)
        f.addWidget(self.nombre, 1)
        f = QHBoxLayout()
        dcha.addLayout(f)
        f.addStretch()
        b = _boton("Guardar y ponérsela", self.guardar, "Queda en la pestaña Caras y, si hay algo elegido, se la pone")
        b.setDefault(True)
        f.addWidget(b)
        f.addWidget(_boton("Cerrar", self.reject))
        self.resize(880, 620)
        self.pon(caras.PROPIAS.get(nombre) or caras.HECHAS.get(nombre) or caras.NADA)

    def _combo(self, g, i, k, t, xs):
        q = self.combos[k] = QComboBox()
        q.addItems(xs)
        q.setMaxVisibleItems(16)
        q.setAccessibleName(t)
        q.activated.connect(lambda x: self.mueve(k, x))
        g.addWidget(QLabel(t), i, 0)
        g.addWidget(q, i, 1)

    def mueve(self, k, x):
        if self.quieto:
            return
        self.r[k] = x
        if self.iguales.isChecked() and k in ("ojo_i", "ojo_d"):
            self.r["ojo_i"] = self.r["ojo_d"] = x
            self.pon(self.r)
        elif self.iguales.isChecked() and k in ("cierra_i", "cierra_d"):
            self.r["cierra_i"] = self.r["cierra_d"] = x
            self.pon(self.r)
        self.pinta.start()

    def pon(self, r):
        self.quieto, self.r = True, dict(r)
        if self.r["ojo_i"] != self.r["ojo_d"] or self.r["cierra_i"] != self.r["cierra_d"]:
            self.iguales.setChecked(False)
        for k, q in self.combos.items():
            q.setCurrentIndex(self.r[k])
        for k, q in self.filas.items():
            q.poner(self.r[k])
        for k, q in self.marcas.items():
            q.setChecked(bool(self.r[k]))
        self.quieto = False
        self.pinta.start()

    def azar(self):
        a = random.random
        i = random.randrange(len(caras.OJOS)) if a() < .7 else 0
        self.iguales.setChecked(True)
        self.pon(caras.limpia(dict(ojo_i=i, ojo_d=i if a() < .75 else random.randrange(len(caras.OJOS)), boca=random.randrange(len(caras.BOCAS)), cejas=a(), enfado=random.choice((0, 0, 0, 1, .5)),
                                   sonrisa=a() * 2 - 1, abre=max(0, a() - .5), colorete=max(0, a() * 1.6 - .8), susto=float(a() < .1), lagrimas=int(a() < .12), sudor=int(a() < .15), vena=int(a() < .1),
                                   mira_x=(a() * 2 - 1) * .7, mira_y=(a() * 2 - 1) * .5)))

    def ver(self):
        """Enseña la receta tal como está."""
        n, m, v = self.en.currentText(), self.app.vista.motor, self.app.vista
        k = round(self.LADO * self.devicePixelRatioF())
        caras.per.CARAS[PREVIA] = self.r
        v.makeCurrent()
        try:
            if n == "Una bola":
                esculturas.CARAS[PREVIA] = lambda p: caras.pinta(p, self.r)
                m.subir_textura("cara:" + PREVIA, esculturas.pintar_cara(PREVIA))
                o, cam = cat.objeto("Esfera", color="#ffd9a8", cara=PREVIA, caja=[0, 0, .84, .84]), mt.Camara((0, .5, 0), 0, 3, 1.75)
            else:
                o = cat.objeto("Personaje", (0, 0, 0), color="#ffffff", texto=f"{n}|Parada|{PREVIA}", rugoso=.8)
                a, b = mt.limites([{**o, "texto": f"{n}|Parada|Normal"}])
                d = per._datos(n)
                i, pal = [str(x) for x in d["huesos"]].index("head"), d["paletas"][per.poses(n).index("Parada")]
                c = pal[i][:, :3] @ (d["pinta_v"][:, :3].mean(0) if "pinta_v" in d else d["reposo"][i]) + pal[i][:, 3]
                cam = mt.Camara(c, 0, 1, max(.55, float(b[1] - a[1]) * .60))
                clave = f"personaje:{n}|{PREVIA}"
                if clave in m.texs and "pinta" in d:   # ya está en la gráfica: solo se repinta la cara
                    base = per.textura(f"personaje:{n}|Normal")[:1024, :2048]
                    m.cambia_cara(clave, caras.en_personaje(n, self.r, base))
                else:
                    per.textura.cache_clear()
            im = m.foto([o], cam, dict(cat.AMBIENTES["Estudio"], sol=(.25, .5, 1)), k, k, suelo=False, fondo="#f3eefb", dibujo=True)
        finally:
            v.doneCurrent()
            caras.per.CARAS.pop(PREVIA, None)
            esculturas.CARAS.pop(PREVIA, None)
        p = QPixmap.fromImage(im)
        p.setDevicePixelRatio(self.devicePixelRatioF())
        self.foto.setPixmap(p)

    def guardar(self):
        n = caras.libre(self.nombre.text())
        if n in caras.PROPIAS and n != self.editando:
            if QMessageBox.question(self, "Dopple", f"Ya tienes una cara llamada «{n}». ¿La cambio por esta?") != QMessageBox.Yes:
                return
        self.app.cara_nueva(n, dict(self.r))
        self.accept()

    def done(self, x):
        self.pinta.stop()
        v = self.app.vista
        v.makeCurrent()
        v.motor.olvida_cara(PREVIA)
        v.doneCurrent()
        per.textura.cache_clear()
        super().done(x)


# -------------------------------------------------------------- texturas
def dibujo(tipo, a, b, veces, giro):
    """Una textura repetible de 1024 con dos colores."""
    n = 1024
    im = QImage(n, n, QImage.Format_RGBA8888)
    im.fill(QColor(a))
    p = QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(b))
    k = n / veces
    if tipo == "Zigzag":
        for i in range(-1, veces + 1):
            m = 2 * veces
            arriba = [QPointF(j * n / m, i * k + (k / 2 if j % 2 else 0)) for j in range(m + 1)]
            p.drawPolygon(QPolygonF(arriba + [q + QPointF(0, k / 2) for q in reversed(arriba)]))
    elif tipo == "Cuadros":
        for i in range(veces):
            for j in range(veces):
                if (i + j) % 2:
                    p.drawRect(QRectF(i * k, j * k, k + .5, k + .5))
    elif tipo in ("Lunares", "Estrellas", "Corazones"):
        for i in range(-1, veces + 1):
            for j in range(-1, veces * 2 + 1):
                x, y, r = (i + .5 * (j % 2) + .25) * k, (j + .5) * k / 2, k * .2
                if tipo == "Lunares":
                    p.drawEllipse(QPointF(x, y), r, r)
                elif tipo == "Estrellas":
                    p.drawPolygon(QPolygonF([QPointF(x + r * q * math.sin(t * math.pi / 5), y - r * q * math.cos(t * math.pi / 5)) for t in range(10) for q in [.45 if t % 2 else 1.15]]))
                else:
                    p.drawPolygon(QPolygonF([QPointF(x + r * .068 * 16 * math.sin(t) ** 3, y - r * .068 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))) for t in np.linspace(0, 2 * math.pi, 40)]))
    p.end()
    f = np.frombuffer(im.constBits(), "u1").reshape(n, n, 4).copy()
    if tipo in ("Rayas", "Degradado", "Ondas", "Manchas", "Mármol"):
        y, x = np.mgrid[:n, :n] / n * 2 * math.pi
        if tipo == "Rayas":   # con vueltas enteras a lo ancho y a lo alto, casa siempre al repetirse
            u, v = round(veces * math.cos(math.radians(giro))), round(veces * math.sin(math.radians(giro)))
            t = np.clip(np.sin(u * x + v * y) * n / (math.pi * 2 * max(1, math.hypot(u, v))) + .5, 0, 1)
        elif tipo == "Degradado":
            t = .5 - .5 * np.cos(y * max(1, veces // 4))
        elif tipo == "Ondas":
            t = .5 + .5 * np.sin(y * veces + 1.6 * np.sin(x * max(1, veces // 3)))
            t = np.clip((t - .5) * 8 + .5, 0, 1)
        else:
            azar, t = np.random.default_rng(veces), 0
            for i in range(26):
                u, v = azar.integers(-veces, veces + 1, 2)
                t = t + np.sin(u * x + v * y + azar.uniform(0, 6.28)) / (1 + math.hypot(u, v) ** .8)
            t = .5 + .5 * np.sin(x * 2 + t * 3.2) ** 3 if tipo == "Mármol" else np.clip(t * 2.2 + .5, 0, 1)
        ca, cb = (np.array(QColor(c).getRgb()[:3], float) for c in (a, b))
        f[..., :3] = (ca + (cb - ca) * t[..., None]).round()
    return f


DIBUJOS = ("Rayas", "Cuadros", "Lunares", "Estrellas", "Corazones", "Zigzag", "Ondas", "Manchas", "Mármol", "Degradado")


def retoca(a, tono, sat, luz, cont, invierte, costura):
    """Copia de una textura con otros colores."""
    c = a[..., :3].astype(np.float32) / 255
    if costura:   # se funde con ella misma corrida media imagen: los bordes casan al repetirse
        n = c.shape[0]
        q = np.abs(np.linspace(-1, 1, n, dtype=np.float32))
        w = np.clip((np.maximum(q[:, None], q[None]) - .55) / .4, 0, 1)[..., None]
        w = w * w * (3 - 2 * w)
        c = c * (1 - w) + np.roll(c, (n // 2, n // 2), (0, 1)) * w
        for e in (0, 1):   # lo que quede en los bordes, a medias con el lado contrario
            v = np.clip(1 - np.arange(n, dtype=np.float32) / (n * .08), 0, 1) * .5
            v = (v[:, None] if e == 0 else v[None])[..., None]
            c = c * (1 - v - np.flip(v, e)) + np.flip(c, e) * (v + np.flip(v, e))
    if invierte:
        c = 1 - c
    gris = (c * (.299, .587, .114)).sum(-1, keepdims=True).astype(np.float32)
    if tono:   # giro alrededor del gris
        k, s = math.cos(math.radians(tono)), math.sin(math.radians(tono))
        m = np.array([[.299 + .701 * k + .168 * s, .587 - .587 * k + .330 * s, .114 - .114 * k - .497 * s], [.299 - .299 * k - .328 * s, .587 + .413 * k + .035 * s, .114 - .114 * k + .292 * s],
                      [.299 - .3 * k + 1.25 * s, .587 - .588 * k - 1.05 * s, .114 + .886 * k - .203 * s]], np.float32)
        c = c @ m.T
    c = (gris + (c - gris) * sat - .5) * cont + .5 + luz
    f = a.copy()
    f[..., :3] = (c.clip(0, 1) * 255).round()
    return f


class Texturas(QDialog):
    """Todo lo de la textura de lo elegido, junto y con la vista delante."""
    LADO = 300

    def __init__(self, app, fila):
        super().__init__(app)
        self.setWindowTitle("Taller de texturas")
        self.app, self.quieto, self.base, self.obj = app, False, "", None
        self.retrato = QTimer(self, interval=30, singleShot=True, timeout=self.ver)
        self.retoque = QTimer(self, interval=60, singleShot=True, timeout=self.retocar)
        h = QHBoxLayout(self)
        izq = QVBoxLayout()
        h.addLayout(izq)
        self.foto = QLabel(alignment=Qt.AlignCenter)
        self.foto.setFixedSize(self.LADO, self.LADO)
        self.foto.setAccessibleName("Así queda")
        izq.addWidget(self.foto)
        self.en = QLabel(wordWrap=True)
        izq.addWidget(self.en)
        izq.addWidget(QLabel("Tus texturas y las de Dopple"))
        self.lista = QListWidget(viewMode=QListWidget.IconMode, movement=QListWidget.Static, resizeMode=QListWidget.Adjust, uniformItemSizes=True)
        self.lista.setIconSize(QSize(58, 58))
        self.lista.setGridSize(QSize(70, 80))
        self.lista.itemClicked.connect(lambda i: self.elige(i.data(Qt.UserRole)))
        izq.addWidget(self.lista, 1)
        izq.addWidget(_boton("Usar una imagen mía...", self.imagen))
        w = QWidget()
        zona = QScrollArea(widgetResizable=True, frameShape=QScrollArea.NoFrame, horizontalScrollBarPolicy=Qt.ScrollBarAlwaysOff)
        zona.setWidget(w)
        zona.setMinimumWidth(376)
        h.addWidget(zona, 1)
        d = QVBoxLayout(w)
        self.filas = {}

        def pon(c, k, t, a, z, fo="{:.0%}", fn=None):
            self.filas[k] = fila(t, a, z, fn or (lambda x, k=k: self.cambia(**{k: x})), fo)
            c.addWidget(self.filas[k])
        c = _grupo("Colocarla", d)
        self.pega = QComboBox()
        self.pega.addItems(mt.PEGAR)
        self.pega.setAccessibleName("Cómo se pega")
        self.pega.activated.connect(lambda _: self.cambia(pega=self.pega.currentText()))
        c.addWidget(self.pega)
        pon(c, "escala", "Tamaño", .2, 5, "{:.1f}x", lambda x: self.cambia(escala=5.2 - x))
        pon(c, "tx", "Mover a lo ancho", -.5, .5)
        pon(c, "ty", "Mover a lo alto", -.5, .5)
        pon(c, "tg", "Girar", -180, 180, "{:.0f}°")
        c.addWidget(_boton("Recolocar", lambda: self.cambia(pega=mt.PEGAR[0], tx=0.0, ty=0.0, tg=0.0, escala=1.0)))
        c = _grupo("Superficie", d)
        pon(c, "relieve", "Relieve", 0, 4)
        pon(c, "rugoso", "Brillo", 0, 1, fn=lambda x: self.cambia(rugoso=1 - x))
        pon(c, "metal", "Metal", 0, 1)
        pon(c, "luz", "Luz propia", 0, 1)
        pon(c, "alfa", "Transparencia", 0, .95, fn=lambda x: self.cambia(alfa=1 - x))
        self.tinte = _boton("Teñir de otro color...", self.color, "El color de la cosa multiplica el de la textura. Blanco: se ve tal cual")
        c.addWidget(self.tinte)
        c = _grupo("Retocar los colores", d)
        self.sin = {"tono": 0.0, "sat": 1.0, "brillo": 0.0, "cont": 1.0}
        for k, t, a, z, fo in (("tono", "Tono", -180, 180, "{:.0f}°"), ("sat", "Color", 0, 2, "{:.0%}"), ("brillo", "Claridad", -.5, .5, "{:+.0%}"), ("cont", "Contraste", .2, 2, "{:.0%}")):
            pon(c, k, t, a, z, fo, lambda x: self.quieto or self.retoque.start())
            self.filas[k].poner(self.sin[k])
        g = QHBoxLayout()
        c.addLayout(g)
        self.invierte, self.costura = QCheckBox("Invertir"), QCheckBox("Que no se noten las uniones")
        for q in (self.invierte, self.costura):
            q.toggled.connect(lambda _: self.quieto or self.retoque.start())
            g.addWidget(q)
        c.addWidget(QLabel("El retoque se guarda como una textura nueva. La original no cambia.", wordWrap=True))
        c = _grupo("Dibujar una nueva", d)
        g = QHBoxLayout()
        c.addLayout(g)
        self.tipo = QComboBox()
        self.tipo.addItems(DIBUJOS)
        g.addWidget(self.tipo, 1)
        self.dos = ["#ffffff", "#8d42d2"]
        self.b_dos = [_boton(t, lambda i=i: self.color_dibujo(i)) for i, t in enumerate(("Fondo", "Dibujo"))]
        for b in self.b_dos:
            g.addWidget(b)
        pon(c, "veces", "Cuántas veces", 1, 24, "{:.0f}", lambda x: None)
        self.filas["veces"].poner(6)
        pon(c, "incl", "Inclinar rayas", 0, 180, "{:.0f}°", lambda x: None)
        self.filas["incl"].poner(0)
        c.addWidget(_boton("Crear y ponérsela", self.crear))
        d.addStretch()
        self._iconos_dos()
        self.resize(760, 760)
        self.llena()
        self.refresca()

    def llena(self):
        self.lista.clear()
        for n in [*cat.TEXTURAS, *self.app.propias]:
            a = self.app.texturas.get(n)
            if a is not None:
                q = np.ascontiguousarray(a[::-4, ::4, :3] if a.shape[0] >= 512 else a[::-1, :, :3])
                im = QImage(q.data, q.shape[1], q.shape[0], q.shape[1] * 3, QImage.Format_RGB888).scaled(116, 116, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                i = QListWidgetItem(QPixmap.fromImage(im), n)
                i.setToolTip(n)
                i.setData(Qt.UserRole, n)
                self.lista.addItem(i)

    # --- lo elegido
    def refresca(self):
        """Pone los controles como está lo elegido en la escena."""
        s = [o for o in self.app.elegidos() if o["forma"] != "Personaje"]
        o = self.obj = s[0] if s else None
        self.en.setText(f"Cambiando: {o['nombre']}" + (f" y {len(s) - 1} más" if len(s) > 1 else "") if o else "Elige en la escena a qué quieres ponerle la textura.")
        for q in (*self.filas.values(), self.pega, self.lista, self.tinte, self.invierte, self.costura):
            q.setEnabled(o is not None)
        if o:
            self.quieto = True
            self.pega.setCurrentText(o["pega"])
            for k in ("tx", "ty", "tg", "relieve", "metal", "luz"):
                self.filas[k].poner(o[k])
            for k, x in (("escala", 5.2 - o["escala"]), ("rugoso", 1 - o["rugoso"]), ("alfa", 1 - o["alfa"])):
                self.filas[k].poner(x)
            if o["tex"] != self.base and o["tex"] != self.base + self.COLA:   # otra textura: el retoque empieza de cero
                self.base = o["tex"].removesuffix(self.COLA) if o["tex"].removesuffix(self.COLA) in self.app.texturas else o["tex"]
                for k, x in self.sin.items():
                    self.filas[k].poner(x)
                self.invierte.setChecked(False)
                self.costura.setChecked(False)
            self.tinte.setIcon(iconos.color(o["color"]))
            self.quieto = False
        self.retrato.start()

    COLA = " retocada"

    def ver(self):
        o = copy.deepcopy(self.obj) if self.obj else cat.objeto("Esfera", color="#dddddd")
        cam = mt.Camara(giro=28, alto=16)
        cam.encuadrar(*mt.limites([o]))
        cam.dist *= .8
        v, k = self.app.vista, round(self.LADO * self.devicePixelRatioF())
        v.makeCurrent()
        im = v.motor.foto([o], cam, cat.AMBIENTES["Estudio"], k, k, suelo=False, fondo="#ffffff", dibujo=self.app.dibujo.isChecked())
        v.doneCurrent()
        p = QPixmap.fromImage(im)
        p.setDevicePixelRatio(self.devicePixelRatioF())
        self.foto.setPixmap(p)

    def cambia(self, **k):
        if self.quieto or not self.obj:
            return
        for o in self.app.elegidos():
            if o["forma"] != "Personaje":
                o.update(k)
        self.app.tocar(panel=False)
        self.refresca()

    def elige(self, n):
        self.base = ""
        self.cambia(tex=n, color="#ffffff" if n in self.app.propias else self.obj["color"], **({} if self.obj["tex"] else {"rugoso": .6, "metal": 0.0}))
        self.app.confirmar()

    def imagen(self):
        r = QFileDialog.getOpenFileName(self, "Elige una imagen", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp *.gif)")[0]
        n = self.app.leer_propia(r) if r else None
        if n:
            self.llena()
            if self.obj:
                self.elige(n)

    def color(self):
        c = QColorDialog.getColor(QColor(self.obj["color"]), self, "Color") if self.obj else None
        if c and c.isValid():
            self.cambia(color=c.name())

    def retocar(self):
        a = self.app.texturas.get(self.base)
        if not self.obj or a is None:
            return
        v = {k: self.filas[k].valor() for k in self.sin}
        n = self.base + self.COLA
        nueva = n not in self.app.propias
        self.app.registrar_propia(n, retoca(a, v["tono"], v["sat"], v["brillo"], v["cont"], self.invierte.isChecked(), self.costura.isChecked()), a[..., 3])
        if nueva:
            self.llena()
        self.cambia(tex=n)

    # --- dibujar
    def _iconos_dos(self):
        for b, c in zip(self.b_dos, self.dos):
            b.setIcon(iconos.color(c))

    def color_dibujo(self, i):
        c = QColorDialog.getColor(QColor(self.dos[i]), self, "Color")
        if c.isValid():
            self.dos[i] = c.name()
            self._iconos_dos()

    def crear(self):
        t, base, i = self.tipo.currentText(), self.tipo.currentText(), 2
        while t in self.app.texturas:
            t, i = f"{base} {i}", i + 1
        self.app.registrar_propia(t, dibujo(base, *self.dos, max(1, round(self.filas["veces"].valor())), self.filas["incl"].valor()))
        self.llena()
        if self.obj:
            self.elige(t)
        else:
            self.app.avisar(f"«{t}» ya está en Texturas.")


# ---------------------------------------------------------------- iconos
class Iconos(QDialog):
    """Cambia el dibujo de cualquier botón por una imagen."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.setWindowTitle("Cambiar iconos")
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Haz clic en un icono para poner una imagen tuya. Lo mejor es un PNG cuadrado y sin fondo.", wordWrap=True))
        self.lista = QListWidget(viewMode=QListWidget.IconMode, movement=QListWidget.Static, resizeMode=QListWidget.Adjust, uniformItemSizes=True)
        self.lista.setIconSize(QSize(48, 48))
        self.lista.setGridSize(QSize(92, 84))
        self.lista.itemClicked.connect(self.cambia)
        v.addWidget(self.lista, 1)
        f = QHBoxLayout()
        v.addLayout(f)
        f.addWidget(_boton("Quitar los míos", self.quita, "Vuelven los iconos del aspecto que tengas puesto"))
        f.addStretch()
        f.addWidget(_boton("Cerrar", self.accept))
        self.resize(620, 480)
        self.llena()

    def llena(self):
        self.lista.clear()
        for n in iconos.TODOS:
            i = QListWidgetItem(iconos.icono(n), iconos.TODOS[n])
            i.setData(Qt.UserRole, n)
            self.lista.addItem(i)

    def cambia(self, i):
        r = QFileDialog.getOpenFileName(self, f"Imagen para «{i.text()}»", "", "Imágenes (*.png *.ico *.jpg *.jpeg *.bmp *.webp *.gif)")[0]
        if r and not iconos.pon_mio(i.data(Qt.UserRole), r):
            self.app.avisar("No he podido leer esa imagen.")
        elif r:
            self.app.poner_iconos()
            self.llena()

    def quita(self):
        iconos.quita_mios()
        self.app.poner_iconos()
        self.llena()
