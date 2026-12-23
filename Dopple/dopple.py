"""Dopple: un Blender demasiado fácil.   Uso:  python dopple.py [archivo.shl]"""
import os
import subprocess
import sys
from pathlib import Path

CASA = Path.home() / ".dopple"


def preparar():
    """La primera vez crea un entorno propio con lo que falta y se relanza en él."""
    try:
        import numpy, OpenGL, PySide6.QtOpenGLWidgets  # noqa: F401,E401
        return
    except ImportError:
        pass
    donde = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    primo = Path.home() / ".shlender" / "venv"   # el entorno de Shlender trae lo mismo: si está, no hay que descargar nada
    if not (CASA / "venv" / "listo.txt").exists() and (primo / "listo.txt").exists() and (primo / donde).exists() and not os.environ.get("DOPPLE_LISTO"):
        if subprocess.call([str(primo / donde), "-B", "-c", "import numpy, OpenGL, PySide6.QtOpenGLWidgets"], stderr=subprocess.DEVNULL) == 0:
            sys.exit(subprocess.call([str(primo / donde), "-B", os.path.abspath(__file__), *sys.argv[1:]], env={**os.environ, "DOPPLE_LISTO": "1"}))
    py = CASA / "venv" / donde
    if os.environ.get("DOPPLE_LISTO"):
        sys.exit(f"No se pudieron cargar las librerías. Borra la carpeta {CASA / 'venv'} y vuelve a abrir Dopple.")
    listo = CASA / "venv" / "listo.txt"   # solo existe si la instalación terminó bien
    if not (listo.exists() and py.exists()):
        print("Preparando Dopple (solo la primera vez, descarga unos 100 MB)...", flush=True)
        try:
            if not py.exists():
                subprocess.check_call([sys.executable, "-m", "venv", str(CASA / "venv")])
            subprocess.check_call([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", "PySide6-Essentials", "numpy", "PyOpenGL"])
            listo.write_text("ok")
        except (subprocess.CalledProcessError, OSError) as e:
            sys.exit(f"No se pudo instalar lo necesario. Comprueba tu conexión a internet.\n{e}")
    sys.exit(subprocess.call([str(py), os.path.abspath(__file__), *sys.argv[1:]], env={**os.environ, "DOPPLE_LISTO": "1"}))


import actualiza  # noqa: E402

if __name__ == "__main__":
    actualiza.aplica(__file__)   # si hay una versión nueva ya bajada, se coloca ahora
    preparar()

import copy  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

import numpy as np  # noqa: E402
from PySide6.QtCore import QEvent, QFileSystemWatcher, QPointF, QRectF, QSize, Qt, QTimer, Signal  # noqa: E402
from PySide6.QtGui import (QAction, QActionGroup, QColor, QFont, QIcon, QImage, QKeySequence, QPainter, QPen, QPixmap, QPolygonF,  # noqa: E402
                           QSurfaceFormat)
from PySide6.QtOpenGLWidgets import QOpenGLWidget  # noqa: E402
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox,  # noqa: E402
                               QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMenuBar,
                               QMessageBox, QPlainTextEdit, QProgressBar, QProgressDialog, QPushButton, QRadioButton, QScrollArea, QSizePolicy, QSlider, QTabBar, QTabWidget, QTextEdit, QToolBar, QToolButton, QVBoxLayout, QWidget)

import animar  # noqa: E402
import aspecto  # noqa: E402
import caras  # noqa: E402
import catalogo as cat  # noqa: E402
import cielos  # noqa: E402
import escena  # noqa: E402
import esculpir as esc  # noqa: E402
import esculturas  # noqa: E402
import fisica  # noqa: E402
import huesos as hu  # noqa: E402
import iconos  # noqa: E402
import micro  # noqa: E402
import motor as mt  # noqa: E402
import personajes as per  # noqa: E402
import ventanas  # noqa: E402
import vivo  # noqa: E402
import windows as win  # noqa: E402
import zumbido  # noqa: E402

EJES = [("#e4473c", (1, 0, 0)), ("#4fae3a", (0, 1, 0)), ("#2f7de0", (0, 0, 1))]
CONTROLES = """Ratón
  Arrastrar una cosa: moverla
  Arrastrar el fondo: girar la vista
  Rueda: acercar o alejar. Encima de una cosa, sigue hasta sus átomos y más allá
  Botón derecho y arrastrar: mirar alrededor
  Botón central, o Mayúsculas y arrastrar: desplazar la vista
  Ctrl y clic: elegir varias cosas (o varios huesos) a la vez
  Doble clic: elegir una pieza suelta de un conjunto

Teclas
  W A S D: moverte por la escena, como en Roblox. E sube, Q baja, con Mayúsculas más rápido
  P tiempo real: las cosas caen y chocan. Agárralas y lánzalas; X hace una explosión
  F5 jugar tu escena en Dopple Player
  G mover, R girar, T tamaño, B esculpir, H huesos, I imán
  Z viaja a los átomos, Esc vuelve
  Espacio animar, F centrar, Fin al suelo, Supr borrar
  Modo Huesos: K pone una clave, coma y punto cambian de fotograma
  Ctrl+C copia una foto, Ctrl+V pega una imagen como textura"""
ACERCA = """Dopple, estudio 3D sencillo.

Nace de Shlender y usa los personajes y el modelado de Doppel.
Sona es un personaje de @NosiaDelia.

Interfaz con los controles de Windows (Qt) y dibujo 3D con OpenGL."""


def cache_lista():
    return (CASA / "texturas.npz").exists()


class Vista(QOpenGLWidget):
    """Ventana 3D: cámara, selección con el ratón y tiradores."""
    lista = Signal()

    def __init__(self, app):
        super().__init__()
        self.app, self.cam, self.motor = app, mt.Camara(), None
        self.modo, self.accion, self.sobre = "mover", None, None
        self.raton, self.inicio, self.movido, self.t0 = QPointF(), QPointF(), False, time.time()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(320, 300)
        self.hondo, self.meta, self.foco, self.punto, self.ancla = 0.0, 0.0, None, None, None   # zoom por dentro de una pieza: 0 fuera, 1 a 6 cada etapa
        self.viaje, self.gira_m, self.destello, self.zum = None, [18.0, -24.0], 0.0, zumbido.Zumbido()
        self.latido = QTimer(self, interval=16, timeout=self.late)
        self.anda = QTimer(self, interval=12, timerType=Qt.PreciseTimer, timeout=self.andar)
        self.pulsadas, self.paso_v, self.anda_t = set(), np.zeros(3), 0.0
        QApplication.instance().installEventFilter(self)
        self.fis, self.fis_vieja, self.fis_t, self.mats_fis = None, False, 0.0, {}   # la escena en tiempo real
        self.pincel_en = None   # dónde se ve el círculo del pincel, y su radio en píxeles

    # --- dibujo
    def initializeGL(self):
        self.motor = mt.Motor()
        for n in cat.CARAS:
            t = "cara:" + n
            self.app.texturas[t] = esculturas.pintar_cara(n)
            self.motor.subir_textura(t, self.app.texturas[t])
        QTimer.singleShot(0, self.lista.emit)

    def tam_px(self):
        r = self.devicePixelRatioF()
        return max(1, round(self.width() * r)), max(1, round(self.height() * r))

    def paintGL(self):
        a = self.app
        if a.play.isChecked() and hu.AHORA.suelta:
            a.linea.avanza()
        w, h = self.tam_px()
        p = QPainter(self)
        p.beginNativePainting()
        if self.hondo < .2:
            self.motor.dibujar(a.objs + a.trazo, self.cam, a.aire(), w, h, self.defaultFramebufferObject(), sel=() if self.hondo else a.sel, suelo=a.suelo.isChecked(),
                               rejilla=a.rejilla.isChecked(), mats=self.en_marcha() or None, dibujo=a.dibujo.isChecked())
            si = bool(self.motor.escondidos)
            if si and not getattr(self, "avisado", False):
                QTimer.singleShot(0, lambda: a.avisar("Los personajes se esconden si los miras desde abajo. Sube la cámara y vuelven."))
            self.avisado = si
        if self.hondo:
            self.motor.micro(self.defaultFramebufferObject(), w, h, *self.interior())
        p.endNativePainting()
        p.setRenderHint(QPainter.Antialiasing)
        if self.destello > 0:
            p.fillRect(self.rect(), QColor(226, 238, 255, round(255 * min(1, self.destello))))
        if self.hondo:
            self.regla(p)
            p.end()
            return
        if self.modo == "huesos":
            a.control.pinta(p)
        else:
            self.tiradores(p)
        if self.modo == "esculpir" and self.pincel_en is not None:
            q, r = self.pincel_en
            p.setBrush(Qt.NoBrush)
            for c, g in ((QColor(20, 20, 26, 150), 4), (QColor("#ffffff"), 2)):
                p.setPen(QPen(c, g))
                p.drawEllipse(q, r, r)
        if not a.objs:
            p.setFont(QFont("Segoe UI", 15, QFont.DemiBold))
            p.setPen(QColor("#22222a"))
            p.drawText(self.rect(), Qt.AlignCenter, "Haz clic en una plantilla o una forma para empezar")
        p.end()

    def animadas(self, t=None):
        """Matrices del instante actual de lo que tiene animación sencilla."""
        return escena.animadas(self.app.objs, time.time() - self.t0 if t is None else t)

    def en_marcha(self):
        """Dónde está ahora cada cosa que no está en su sitio: {id: matriz}."""
        if self.fis:
            return self.mats_fis
        return self.animadas() if self.app.play.isChecked() else {}

    # --- tiempo real
    def tiempo_real(self, si):
        """Pone en marcha la física, o la quita y todo vuelve a su sitio."""
        if si:
            if not self.app.play.isChecked():
                self.t0 = time.time()
            self.fis = fisica.Mundo(self.app.objs, self.app.suelo.isChecked())
            self.fis_t, self.fis_vieja = time.time(), False
            self.mats_fis = self.fis.mats()
        else:
            self.fis, self.mats_fis = None, {}
        self.sobre = self.accion = None
        self.update()

    def cuadro(self):
        """Un fotograma en marcha: avanza la física y pide que se dibuje."""
        if self.fis:
            if self.fis_vieja:   # se ha tocado la escena: se rehace, y lo que no ha cambiado sigue por donde iba
                self.fis_vieja = False
                nuevo = fisica.Mundo(self.app.objs, self.app.suelo.isChecked())
                nuevo.hereda(self.fis)
                self.fis = nuevo
            t = time.time()
            solas = self.animadas()
            try:
                self.fis.avanza(t - self.fis_t, solas)
            except OSError as e:
                self.app.b_fis.trigger()
                self.app.avisar(str(e))
                return
            self.fis_t = t
            self.mats_fis = {**self.fis.mats(), **solas}
        self.update()

    def explosion(self):
        if not self.fis:
            self.app.avisar("La explosión es para el tiempo real: actívalo con P.")
            return
        q = self.mapFromGlobal(self.cursor().pos()).toPointF()
        q = q if self.rect().contains(q.toPoint()) else QPointF(self.width() / 2, self.height() / 2)
        o, p = self.objeto_en(q), None
        a, d = self.cam.rayo(q.x(), q.y(), self.width(), self.height())
        if o:
            p = a + d * mt.golpe(o, self.mats_fis.get(o["id"], mt.matriz(o)), a, d)
        elif d[1] < -.02:
            p = a - d * (a[1] / d[1])
        if p is not None:
            self.fis.explota(p + (0, -.3, 0))
            self.destello = .22
            self.latido.start()

    # --- moverse con el teclado
    PASEO = {"W": (0, 0, 1), "S": (0, 0, -1), "A": (-1, 0, 0), "D": (1, 0, 0), "E": (0, 1, 0), "Q": (0, -1, 0)}

    def eventFilter(self, w, e):
        """Lleva la cuenta de las letras de paseo pulsadas, esté donde esté el foco. Escribiendo texto, las letras son texto."""
        q = e.type()
        if q in (QEvent.KeyPress, QEvent.KeyRelease, QEvent.ShortcutOverride) and isinstance(w, QWidget) and w.window() is self.app:
            k = next((x for x in self.PASEO if e.key() == ord(x)), None)
            if k and q == QEvent.KeyRelease:
                if not e.isAutoRepeat():
                    self.pulsadas.discard(k)
            elif k and self.pasea(w) and not e.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
                if q == QEvent.ShortcutOverride:
                    e.accept()   # que no se la quede ningún atajo
                    return True
                if not e.isAutoRepeat():
                    self.pulsadas.add(k)
                    self.echa_a_andar()
                return True
        elif q == QEvent.ApplicationDeactivate or q == QEvent.WindowDeactivate and w is self.app:
            self.pulsadas.clear()   # la tecla se suelta en otra ventana y aquí no se entera nadie
        return False

    def pasea(self, w):
        """¿Con el foco ahí, las letras mueven la cámara? En las casillas de números sí: ahí no se escriben letras."""
        if not self.isVisible() or self.hondo:
            return False
        return isinstance(w.parent(), QAbstractSpinBox) or not isinstance(w, (QLineEdit, QTextEdit, QPlainTextEdit)) and not (isinstance(w, QComboBox) and w.isEditable())

    def andar(self):
        d = sum((np.array(self.PASEO[k], float) for k in self.pulsadas), np.zeros(3))
        t = time.time()
        dt, self.anda_t = min(.05, t - self.anda_t), t
        if self.hondo or not self.isVisible():
            self.pulsadas.clear()
        c, v = self.cam, self.cam.vista()
        d /= max(1, np.linalg.norm(d))
        prisa = bool(QApplication.keyboardModifiers() & Qt.ShiftModifier)
        quiero = (v[0, :3] * d[0] - v[2, :3] * d[2] + np.array([0, d[1], 0])) * max(1.5, min(40, c.dist * .8)) * (2.6 if prisa else 1)
        self.paso_v = quiero + (self.paso_v - quiero) * math.exp(-14 * dt)
        if not self.pulsadas and np.linalg.norm(self.paso_v) < .02 * max(1.5, c.dist * .8):   # al soltar, frena suave
            self.anda.stop()
            return
        c.centro = c.centro + self.paso_v * dt
        self.ancla = self.viaje = None
        self.update()

    def echa_a_andar(self):
        if not self.anda.isActive():
            self.anda_t, self.paso_v = time.time() - .012, np.zeros(3)
            self.anda.start()
            self.andar()   # un toque corto también mueve

    # --- zoom hasta los átomos
    def interior(self):
        return self.hondo, time.time() - self.t0, self.foco, mt.rotacion((*self.gira_m, 0))

    def regla(self, p):
        """Qué se está viendo y cuánto mide."""
        t = micro.rotulo(self.hondo, self.foco)
        p.setFont(QFont("Segoe UI", 12, QFont.DemiBold))
        w = max(300, p.fontMetrics().horizontalAdvance(t) + 36)
        q = QRectF((self.width() - w) / 2, self.height() - 78, w, 62)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(12, 12, 22, 185))
        p.drawRoundedRect(q, 8, 8)
        p.setPen(QColor("#ffffff"))
        p.drawText(q.adjusted(0, 6, 0, -30), Qt.AlignCenter, t)
        p.setFont(QFont("Segoe UI", 9))
        p.setPen(QColor("#b9c3dd"))
        p.drawText(q.adjusted(0, 32, 0, -4), Qt.AlignCenter, f"La pantalla mide unos {micro.medida(self.hondo)} de alto. Recreación. Esc: volver")

    def acercar(self, k, pos=None):
        """Escala la vista hacia lo que hay bajo el ratón: ese punto no se mueve de sitio."""
        c = self.cam
        if k >= 1:
            c.dist, c.cerca, self.ancla = min(150, c.dist * k), c.cerca * k, None
            return
        if self.ancla is None and pos is not None:
            o = self.objeto_en(pos)
            if o:
                a, d = c.rayo(pos.x(), pos.y(), self.width(), self.height())
                m = self.en_marcha().get(o["id"], mt.matriz(o))
                self.ancla = o, a + d * mt.golpe(o, m, a, d)
        if self.ancla is None:
            if c.dist <= .4:
                self.app.avisar("Pon el ratón encima de una cosa para acercarte hasta sus átomos.")
            c.dist = max(min(.4, c.dist), c.dist * k)
            return
        o, q = self.ancla
        c.centro, c.dist = q + (c.centro - q) * k, c.dist * k
        c.cerca = float(np.linalg.norm(c.ojo() - q))
        if c.cerca < .035 * max(1, max(o["tam"])):
            self.foco, self.hondo, self.meta = o, .001, max(self.meta, .06)
            self.sobre = None
            self.setCursor(Qt.SizeAllCursor)
            self.latido.start()

    def late(self):
        """Un latido del viaje: acerca, mueve los electrones y ajusta el zumbido."""
        if self.viaje is not None:
            if self.hondo:
                self.meta = min(self.viaje, self.meta + .011)
                if self.meta >= self.viaje:
                    self.viaje = None
            else:
                self.acercar(.955, self.punto)
                if self.ancla is None:
                    self.viaje = None
        self.destello = max(0.0, self.destello - .03)
        if self.hondo:
            self.hondo += (self.meta - self.hondo) * .16
            if self.hondo >= 5.97:   # más allá de todo: vuelve a empezar, desde fuera
                self.salir(.0)
                self.app.centrar()
                self.cam.dist, self.destello = min(150, self.cam.dist * 3.5), 1.25
                self.latido.start()
            elif self.hondo < .004:
                self.salir(1.35)
        suena = self.hondo and self.isVisible() and self.app.sonido.isChecked()
        self.zum.pon(min(1, .12 + self.hondo * .4) if suena else 0, self.hondo)
        if not self.hondo and self.destello <= 0 and self.viaje is None:
            self.latido.stop()
        self.update()

    def salir(self, k=0.0):
        """Fuera del interior. Con k, además se aparta un poco."""
        self.hondo = self.meta = 0.0
        self.viaje = self.foco = self.ancla = None
        self.zum.pon(0, 0)
        if k:
            c = self.cam
            c.dist, c.cerca = max(c.dist, .02) * k, c.cerca * k
        self.setCursor(Qt.ArrowCursor)
        self.update()

    def a_los_atomos(self):
        """Viaje automático hasta el átomo de lo elegido (o de lo que haya en el centro)."""
        if self.hondo:
            self.meta, self.viaje = max(self.meta, self.hondo), 2.5 if self.hondo < 2.4 else 5.99
            return
        s = self.app.elegidos()
        self.ancla, self.punto = None, None
        if s:
            q = self.pantalla(self.app.centro())
            if q is None or not self.rect().contains(q.toPoint()):
                self.app.centrar()
                q = self.pantalla(self.app.centro())
            self.punto = q
        for q in ([self.punto] if self.punto else []) + [QPointF(self.width() * x, self.height() * y) for y in (.5, .6, .4, .7, .3) for x in (.5, .42, .58, .34, .66)]:
            if self.objeto_en(q):
                self.punto, self.viaje = q, 2.5
                self.latido.start()
                return
        self.app.avisar("No veo nada a lo que acercarme. Pon algo en la escena, o pulsa Centrar.")

    # --- tiradores
    def pantalla(self, p):
        q = self.cam.vp(self.width() / self.height()) @ np.append(p, 1)
        return QPointF((q[0] / q[3] + 1) * self.width() / 2, (1 - q[1] / q[3]) * self.height() / 2) if q[3] > .01 else None

    def asas(self):
        """[(eje, dirección, puntos en pantalla)] del tirador actual."""
        s = self.app.elegidos()
        if not s or self.fis or self.app.play.isChecked() or self.modo in ("esculpir", "huesos"):
            return None, []
        c = self.app.centro()
        largo = np.linalg.norm(self.cam.ojo() - c) * .15
        r = mt.rotacion(s[0]["rot"]) if self.modo == "tamaño" and len(s) == 1 else np.eye(3)
        fuera = []
        for i in range(3):
            d = r[:, i]
            if self.modo == "girar":
                u, v = r[:, (i + 1) % 3], r[:, (i + 2) % 3]
                pts = [c + largo * (u * math.cos(a) + v * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 49)]
            else:
                pts = [c, c + d * largo * 1.15]
            pts = [self.pantalla(p) for p in pts]
            if None not in pts:
                fuera.append((i, d, pts))
        return self.pantalla(c), fuera

    def tiradores(self, p):
        c, asas = self.asas()
        if c is None:
            return
        activo = self.accion[1] if self.accion and self.accion[0] == "asa" else self.sobre
        for i, _, pts in asas:
            col = QColor("#ffffff" if i == activo else EJES[i][0])
            p.setPen(QPen(QColor(20, 20, 26, 130), 7 if self.modo != "girar" else 5, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF(pts))
            p.setPen(QPen(col, 4 if self.modo != "girar" else 3, Qt.SolidLine, Qt.RoundCap))
            p.drawPolyline(QPolygonF(pts))
            if self.modo == "girar":
                continue
            f = pts[-1]
            p.setPen(QPen(QColor(20, 20, 26, 130), 1.5))
            p.setBrush(col)
            if self.modo == "mover":
                d = f - pts[0]
                n = math.hypot(d.x(), d.y()) or 1
                d /= n
                q = QPointF(-d.y(), d.x())
                p.drawPolygon(QPolygonF([f + d * 13, f + q * 8 - d * 3, f - q * 8 - d * 3]))
            else:
                p.drawRect(int(f.x()) - 7, int(f.y()) - 7, 14, 14)
        p.setPen(QPen(QColor(20, 20, 26, 160), 1.5))
        p.setBrush(QColor("#ffffff" if activo == 3 else "#ffd23f"))
        p.drawEllipse(c, 8, 8)

    def asa_en(self, pos):
        c, asas = self.asas()
        if c is None:
            return None
        if self.modo != "girar" and math.hypot(pos.x() - c.x(), pos.y() - c.y()) < 11:
            return 3
        mejor, dist = None, 10
        for i, _, pts in asas:
            for a, b in zip(pts, pts[1:]):
                ab, ap = b - a, pos - a
                k = max(0, min(1, (ab.x() * ap.x() + ab.y() * ap.y()) / (ab.x() ** 2 + ab.y() ** 2 or 1)))
                d = math.hypot(ap.x() - ab.x() * k, ap.y() - ab.y() * k)
                if d < dist:
                    mejor, dist = i, d
        return mejor

    # --- ratón
    def objeto_en(self, pos):
        o, d = self.cam.rayo(pos.x(), pos.y(), self.width(), self.height())
        mats = self.en_marcha()
        mejor, dist = None, 1e9
        for x in self.app.objs:
            if not x["oculto"]:
                t = mt.golpe(x, mats.get(x["id"], mt.matriz(x)) if mats else mt.matriz(x), o, d)
                if t is not None and t < dist:
                    mejor, dist = x, t
        return mejor

    def en_plano(self, pos, punto, normal):
        o, d = self.cam.rayo(pos.x(), pos.y(), self.width(), self.height())
        k = float(np.dot(d, normal))
        if abs(k) < .02:
            return None
        t = float(np.dot(punto - o, normal)) / k
        return o + d * t if 0 < t < self.cam.dist * 12 else None

    def mousePressEvent(self, e):
        self.raton = self.inicio = e.position()
        self.movido, self.ancla, self.viaje = False, None, None
        a = self.app
        a.confirmar()
        if self.hondo:
            self.accion = ("átomo",)
            return
        if e.button() == Qt.LeftButton and not e.modifiers() & Qt.AltModifier:
            if self.modo == "esculpir":
                self.accion = ("pincel",) if a.empezar_trazo(e.position()) else ("cámara", "orbitar")
                self.update()
                return
            if self.modo == "huesos":
                if a.control.pulsa(e.position(), bool(e.modifiers() & Qt.ControlModifier)):
                    self.accion = ("hueso",)
                    self.update()
                    return
                o = self.objeto_en(e.position())
                if o and animar.es_figura(o) and o is not a.control.quien():
                    a.elegir([o])
                    a.linea.pon()
                self.accion = ("cámara", "mover" if e.modifiers() & Qt.ShiftModifier else "orbitar")
                self.update()
                return
            asa = self.asa_en(e.position())
            if asa is not None:
                self.agarrar("asa", asa, e.position())
                return
            o = self.objeto_en(e.position())
            if o:
                if o["id"] not in a.sel or e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier):
                    a.elegir(a.familia(o), sumar=bool(e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier)))
                if self.fis:
                    r, d = self.cam.rayo(e.position().x(), e.position().y(), self.width(), self.height())
                    q = r + d * mt.golpe(o, self.mats_fis.get(o["id"], mt.matriz(o)), r, d)
                    if self.fis.coge(o["id"], q):
                        self.accion = ("lanza", q, d)
                        self.setCursor(Qt.ClosedHandCursor)
                    else:
                        a.avisar("Eso está fijo o se mueve solo. Se cambia a la derecha, en Física y juego.")
                    return
                if a.sel and not a.play.isChecked():
                    self.agarrar("asa", 3, e.position(), "mover")
                return
        self.accion = ("cámara", "mirar" if e.button() == Qt.RightButton else "mover" if e.button() == Qt.MiddleButton or e.modifiers() & Qt.ShiftModifier else "orbitar")

    def agarrar(self, tipo, eje, pos, modo=None):
        c = self.app.centro()
        self.accion = (tipo, eje, modo or self.modo, c, copy.deepcopy(self.app.elegidos()))
        r = mt.rotacion(self.accion[4][0]["rot"]) if self.accion[2] == "tamaño" and len(self.accion[4]) == 1 else np.eye(3)
        self.dir = r[:, eje] if eje < 3 else None
        frente = self.cam.ojo() - c
        if self.accion[2] == "girar":
            self.normal = self.dir
            if abs(np.dot(frente / np.linalg.norm(frente), self.dir)) < .15:
                self.normal = None   # anillo de canto: se gira según lo que avanza el ratón
        elif eje == 3:
            self.normal = np.array([0, 1.0, 0]) if self.accion[2] == "mover" and self.cam.alto > 6 else frente / np.linalg.norm(frente)
        else:
            n = frente - self.dir * np.dot(frente, self.dir)
            self.normal = n / np.linalg.norm(n)
        self.agarre = self.en_plano(pos, c, self.normal) if self.normal is not None else None

    def mouseMoveEvent(self, e):
        pos = e.position()
        d = pos - self.raton
        self.raton = pos
        if d.x() or d.y():
            self.ancla = None if self.viaje is None else self.ancla
        if self.hondo:
            if self.accion:
                self.gira_m[0] += d.y() * .4
                self.gira_m[1] += d.x() * .4
            return
        if self.modo == "esculpir":
            self.pincel_en = self.app.circulo(pos) if not self.accion or self.accion[0] == "pincel" else None
            if self.accion == ("pincel",):
                self.app.seguir_trazo(pos)
            if not self.accion or self.accion[0] == "pincel":
                self.setCursor(Qt.CrossCursor if self.pincel_en else Qt.ArrowCursor)
                self.update()
                return
        if not self.accion and self.modo == "huesos":
            self.app.control.pasa(pos)
            return
        if not self.accion:
            s = self.asa_en(pos)
            if s != self.sobre:
                self.sobre = s
                self.setCursor(Qt.OpenHandCursor if s is not None else Qt.ArrowCursor)
                self.update()
            return
        if not self.movido and (pos - self.inicio).manhattanLength() < 4:
            return
        self.movido = True
        hu.AHORA.prisa = self.accion[0] not in ("cámara", "lanza")   # mientras se arrastra, la ropa va con menos pasos
        if self.accion[0] == "hueso":
            self.app.control.arrastra(pos)
        elif self.accion[0] == "lanza":
            q = self.en_plano(pos, self.accion[1], self.accion[2])
            if q is not None and self.fis and self.fis.agarre:
                self.fis.agarre[2] = np.maximum(q, (-1e9, .05 if self.app.suelo.isChecked() else -1e9, -1e9))
            return
        elif self.accion[0] == "cámara":
            c = self.cam
            if self.accion[1] == "orbitar":
                c.giro -= d.x() * .4
                c.alto = max(min(-20, c.alto), min(88, c.alto + d.y() * .35))
            elif self.accion[1] == "mirar":   # gira la cabeza sin moverse del sitio
                ojo = c.ojo()
                c.giro -= d.x() * .25
                c.alto = max(-85, min(88, c.alto + d.y() * .25))
                c.centro = c.centro + ojo - c.ojo()
            else:
                v = c.vista()
                k = c.dist * math.tan(math.radians(c.fov / 2)) * 2 / self.height()
                c.centro += (-v[0, :3] * d.x() + v[1, :3] * d.y()) * k
        else:
            self.arrastrar(pos, bool(e.modifiers() & Qt.ControlModifier))
        self.update()

    def arrastrar(self, pos, fino):
        _, eje, modo, c, antes = self.accion
        iman = self.app.iman.isChecked() != fino
        if self.normal is None:
            q = None
            ang = (pos.x() - self.inicio.x() + self.inicio.y() - pos.y()) * .6
        else:
            q = self.en_plano(pos, c, self.normal)
            if q is None or self.agarre is None:
                return
        objs = self.app.elegidos()
        if modo == "mover":
            m = q - self.agarre
            if eje < 3:
                m = self.dir * np.dot(m, self.dir)
            if iman:
                m = np.round(m * 4) / 4
            for o, a in zip(objs, antes):
                o["pos"] = [float(x) for x in np.array(a["pos"]) + m]
        elif modo == "girar":
            if q is not None:
                a, b = self.agarre - c, q - c
                ang = math.degrees(math.atan2(np.dot(np.cross(a, b), self.dir), np.dot(a, b)))
            if iman:
                ang = round(ang / 15) * 15
            r = mt.rotacion([ang if i == eje else 0 for i in range(3)])
            for o, a in zip(objs, antes):
                o["pos"] = [float(x) for x in c + r @ (np.array(a["pos"]) - c)]
                o["rot"] = mt.angulos(r @ mt.rotacion(a["rot"]))
        else:
            if eje < 3:
                k = np.dot(q - c, self.dir) / (np.dot(self.agarre - c, self.dir) or 1)
            else:
                k = 1 + (pos.x() - self.inicio.x() + self.inicio.y() - pos.y()) / 140
            k = max(.05, round(k * 10) / 10 if iman else k)
            uno = eje < 3 and len(objs) == 1
            for o, a in zip(objs, antes):
                o["tam"] = [float(x * (k if not uno or i == eje else 1)) for i, x in enumerate(a["tam"])]
                o["pos"] = [float(x) for x in c + (np.array(a["pos"]) - c) * (1 if uno else k)]
        self.app.tocar(panel=False)

    def mouseReleaseEvent(self, e):
        hu.AHORA.prisa = False
        if self.accion == ("átomo",) or self.hondo:
            self.accion = None
            return
        if self.accion == ("pincel",):
            self.accion = None
            self.app.acabar_trazo()
            return
        if self.accion and self.accion[0] == "lanza":
            if self.fis:
                self.fis.agarre = None
            self.setCursor(Qt.ArrowCursor)
        if self.accion and self.accion[0] == "cámara" and not self.movido and self.modo not in ("esculpir", "huesos") and e.button() == Qt.LeftButton:
            self.app.elegir([])
        self.accion = None
        self.app.control.suelta()
        self.app.confirmar()
        self.app.refrescar_panel()
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self.hondo:
            return
        if self.modo in ("esculpir", "huesos"):
            self.mousePressEvent(e)
            return
        o = self.objeto_en(e.position())
        if o and not self.fis:
            self.app.elegir([o])
            self.app.avisar("Pieza suelta elegida. Haz clic fuera y otra vez en ella para volver al conjunto.")

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        self.viaje = None
        if self.hondo:
            self.meta = max(0.0, min(6.0, self.meta + d / 120 * .09))
        else:
            self.acercar(.999 ** d, e.position())
        self.update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and (self.hondo or self.viaje is not None):
            self.salir(3.0)
            self.app.centrar()
            return
        super().keyPressEvent(e)

    def hideEvent(self, e):
        self.zum.pon(0, 0)
        super().hideEvent(e)


class Pestanas(QTabBar):
    """Pestañas normales de Windows, un poco más estrechas para que quepan las seis."""

    def tabSizeHint(self, i):
        return QSize(self.fontMetrics().horizontalAdvance(self.tabText(i)) + 25, super().tabSizeHint(i).height())


class Fila(QWidget):
    """Deslizador con nombre y valor."""

    def __init__(self, texto, mn, mx, al_mover, formato="{:.0%}"):
        super().__init__()
        self.mn, self.mx, self.formato = mn, mx, formato
        c = QHBoxLayout(self)
        c.setContentsMargins(0, 2, 0, 2)
        t = QLabel(texto)
        t.setFixedWidth(104)
        self.s, self.n = QSlider(Qt.Horizontal), QLabel()
        self.s.setRange(0, 200)
        self.s.setAccessibleName(texto)
        self.n.setFixedWidth(42)
        self.n.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        for w in (t, self.s, self.n):
            c.addWidget(w)
        self.s.valueChanged.connect(lambda _: (self.n.setText(formato.format(self.valor())), al_mover(self.valor())))

    def valor(self):
        return round(self.mn + (self.mx - self.mn) * self.s.value() / 200, 4)

    def poner(self, v):
        self.s.blockSignals(True)
        self.s.setValue(round((v - self.mn) / (self.mx - self.mn) * 200))
        self.s.blockSignals(False)
        self.n.setText(self.formato.format(v))


class Dopple(QMainWindow):
    puesta_al_dia = Signal(str, object)
    def __init__(self, abrir=None, recuperar=True):
        super().__init__()
        self.objs, self.sel, self.ambiente, self.propias = [], set(), "Día", {}
        self.cielo, self.cielos = dict(cielos.NADA), {}   # lo que el usuario cambia del ambiente, y sus panoramas
        self.pila, self.pos_pila, self.ruta, self.guardado = [], -1, None, None
        self.texturas, self.cola, self.recuperar = {}, [], recuperar
        self.trazo, self.puntos, self.barro, self.color_pincel = [], [], None, ""
        self.abrir_al_empezar = abrir
        self.con_icono, self.taller = [], None   # botones con dibujo, y el taller de texturas si está abierto
        iconos.MIOS = CASA / "iconos"
        iconos.epoca = aspecto.lee(CASA)
        caras.lee(CASA)
        self.setWindowTitle("Dopple")
        self.resize(1480, 880)
        hu.AHORA.anim, hu.AHORA.f, hu.AHORA.suelta = hu.nueva(), 0.0, False
        self.vista, self.control = Vista(self), animar.Control(self)
        self.reloj = QTimer(self, interval=450, singleShot=True, timeout=self.confirmar)
        self.cuadro = QTimer(self, interval=12, timerType=Qt.PreciseTimer, timeout=self.vista.cuadro)
        self._interfaz()
        if iconos.epoca:
            aspecto.pon(iconos.epoca, self)
        self.refrescar_panel()
        self.vista.lista.connect(self.arrancar)
        self.setAcceptDrops(True)

    # ------------------------------------------------------------- interfaz
    def _interfaz(self):
        # Menús y barra de herramientas: controles normales de Windows, dibujados con el tema que tenga puesto el sistema
        self.marco, self.barra = aspecto.Marco(self), QMenuBar()
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(0)
        c.addWidget(self.marco)
        c.addWidget(self.barra)
        self.setMenuWidget(w)
        self.herr = self.addToolBar("Herramientas")
        self.herr.setMovable(False)
        self.herr.setIconSize(QSize(24, 24))
        self.herr.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.herr.setContextMenuPolicy(Qt.PreventContextMenu)

        def menu(texto, padre=None):
            return (padre or self.barra).addMenu(texto)

        def orden(m, texto, fn=None, tecla="", ayuda="", marca=False, icono="", corto=""):
            """Una orden del menú; con icono, sale también en la barra de herramientas."""
            q = QAction(texto, self, checkable=marca)
            if tecla:
                q.setShortcut(QKeySequence(tecla))
            if fn:
                q.triggered.connect(lambda *_: fn())
            q.setStatusTip(ayuda or texto.replace("&", "").replace("...", ""))
            m.addAction(q)
            if icono:
                q.setIcon(iconos.icono(icono))
                self.con_icono.append((q, icono))
                q.setIconText(corto or texto.replace("&", "").replace("...", ""))
                q.setToolTip((ayuda or q.iconText()) + (f"  ({q.shortcut().toString(QKeySequence.NativeText)})" if tecla else ""))
                self.herr.addAction(q)
            return q

        def abanico(m, texto, cosas, icono, ayuda=""):
            """Submenú que también es un botón con flecha en la barra."""
            s = menu(texto, m)
            for t, f in cosas:
                s.addAction(t, f)
            b = QToolButton(text=texto.replace("&", ""), popupMode=QToolButton.InstantPopup, toolTip=ayuda, statusTip=ayuda)
            b.setIcon(iconos.icono(icono))
            self.con_icono.append((b, icono))
            b.setMenu(s)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            self.herr.addWidget(b)
            return s
        m = menu("&Archivo")
        orden(m, "&Nuevo", self.nuevo, "Ctrl+N", "Empieza una escena vacía", icono="nuevo")
        orden(m, "&Abrir...", self.abrir, "Ctrl+O", "Abre una escena guardada", icono="abrir")
        orden(m, "&Guardar", self.guardar, "Ctrl+S", "Guarda la escena", icono="guardar")
        orden(m, "Guardar &como...", lambda: self.guardar(True), "Ctrl+Shift+S")
        m.addSeparator()
        exp = menu("&Exportar", m)
        for t, e in (("GLB, con texturas (Blender, Unity, Godot...)", "glb"), ("STL, para impresión 3D", "stl"), ("OBJ, solo colores", "obj")):
            exp.addAction(t, lambda e=e: self.exportar(e))
        exp.addSeparator()
        exp.addAction("Vídeo MP4 de la animación...", lambda: self.video())
        foto = orden(m, "Guardar &foto...", self.foto, "F12", "Guarda una imagen PNG en alta calidad")
        m.addSeparator()
        orden(m, "Crear acceso &directo en el escritorio", self.atajo)
        self.puesta_al_dia.connect(self.al_dia)
        if actualiza.paquete():
            orden(m, "&Buscar actualizaciones...", lambda: self.busca_nueva(True), ayuda=f"Tienes la versión {actualiza.VERSION}. Mira si hay otra más nueva")
            q = orden(m, "Actualizarse &sola", ayuda="Al abrirse, baja la versión nueva si la hay y la coloca la próxima vez", marca=True)
            q.setChecked(actualiza.activa())
            q.toggled.connect(actualiza.pon_activa)
        m.addSeparator()
        orden(m, "&Salir", self.close, "Alt+F4")
        m = menu("&Edición")
        self.herr.addSeparator()
        self.b_des = orden(m, "&Deshacer", lambda: self.viajar(-1), "Ctrl+Z", icono="deshacer")
        self.b_reh = orden(m, "&Rehacer", lambda: self.viajar(1), "Ctrl+Y", icono="rehacer")
        self.herr.addSeparator()
        m.addSeparator()
        orden(m, "&Copiar foto de la escena", self.copiar_foto, "Ctrl+C", "Copia la imagen para pegarla en otro programa")
        orden(m, "&Pegar imagen como textura", self.pegar, "Ctrl+V")
        orden(m, "Seleccionar &todo", lambda: self.elegir(self.objs), "Ctrl+A")
        m.addSeparator()
        editar = m
        for t, k, fn in (("clave", "K", lambda: self.control.cambia(lambda p: p)), ("antes", ",", lambda: self.linea.ve(max(0, round(hu.AHORA.f) - 1))),
                         ("despues", ".", lambda: self.linea.ve(min(hu.AHORA.anim["largo"], round(hu.AHORA.f) + 1)))):   # teclas del modo Huesos
            q = QAction(t, self, shortcut=QKeySequence(k))
            q.triggered.connect(lambda *_, fn=fn: fn() if self.vista.modo == "huesos" else None)
            self.addAction(q)
        m = menu("&Herramientas")
        g = QActionGroup(self)
        for t, k in (("Mover", "G"), ("Girar", "R"), ("Tamaño", "T")):
            q = orden(m, t, lambda t=t: self.modo(t.lower()), k, f"{t} lo elegido", True, t.lower())
            g.addAction(q)
            q.setChecked(t == "Mover")
        self.b_esc = orden(m, "Esculpir", lambda: self.modo("esculpir"), "B", "Modela con el ratón, como arcilla", True, "esculpir")
        g.addAction(self.b_esc)
        self.b_hue = orden(m, "Huesos", lambda: self.modo("huesos"), "H", "Anima a los personajes moviendo sus huesos", True, "huesos")
        g.addAction(self.b_hue)
        m.addSeparator()
        self.iman = orden(m, "Imán", None, "I", "Mueve y gira a saltos exactos", True, "iman")
        self.herr.addSeparator()
        orden(editar, "D&uplicar", self.duplicar, "Ctrl+D", "Copia lo elegido al lado", icono="duplicar")
        abanico(editar, "R&epetir", (("5 en fila", lambda: self.repetir("fila")), ("8 en círculo", lambda: self.repetir("círculo")), ("Cuadrícula de 4 x 4", lambda: self.repetir("cuadrícula")), ("Espejo", lambda: self.repetir("espejo"))),
                "repetir", "Copias en fila, en círculo o en espejo")
        abanico(editar, "&Fundir", [(t, lambda k=k: self.fundir(k)) for t, k in (("Un poco", .06), ("Bastante", .18), ("Como plastilina", .4))], "fundir", "Junta lo elegido en una sola figura, como plastilina")
        orden(editar, "Al &suelo", self.al_suelo, "End", "Apoya lo elegido en el suelo", icono="suelo")
        orden(editar, "&Borrar", self.borrar, "Del", "Borra lo elegido", icono="borrar")
        self.herr.addSeparator()
        m = menu("&Ver")
        self.play = orden(m, "&Animar", self.animar, "Space", "Pone en marcha las animaciones", True, "animar")
        self.b_fis = orden(m, "Tiempo &real, con física", self.tiempo_real, "P", "Las cosas caen, ruedan y chocan. Agárralas y lánzalas. Al apagarlo, todo vuelve a su sitio", True, "fisica", "Tiempo real")
        orden(m, "&Jugar esta escena", self.jugar, "F5", "Entra en tu escena con un personaje, en Dopple Player", icono="jugar", corto="Jugar")
        self.b_queda = orden(m, "&Dejar las cosas donde han caído", self.quedarse, "", "Guarda en la escena cómo está todo ahora mismo y apaga el tiempo real")
        orden(m, "E&xplosión", lambda: self.vista.explosion(), "X", "En tiempo real, todo sale volando desde donde esté el ratón")
        self.b_queda.setEnabled(False)
        orden(m, "&Centrar", self.centrar, "F", "Encuadra lo elegido, o todo", icono="centrar")
        self.b_ato = orden(m, "Viajar a los á&tomos", lambda: self.vista.a_los_atomos(), "Z", "Se acerca a lo elegido hasta ver sus átomos. Con la rueda también se puede", icono="atomo", corto="Átomos")
        self.sonido = orden(m, "&Sonido de reactor en los átomos", None, "", "El zumbido que suena al acercarse a los átomos", True)
        self.sonido.setChecked(not (CASA / "sin_zumbido").exists())
        self.sonido.triggered.connect(self._sonido)
        m.addSeparator()
        a = menu("As&pecto", m)
        g = QActionGroup(self)
        for k, t in aspecto.NOMBRES.items():
            q = QAction(t, self, checkable=True, checked=k == iconos.epoca)
            q.triggered.connect(lambda *_, k=k: self.poner_aspecto(k))
            g.addAction(q)
            a.addAction(q)
        a.addSeparator()
        a.addAction("Cambiar &iconos...", lambda: ventanas.Iconos(self).exec())
        self.herr.addAction(foto)
        foto.setIcon(iconos.icono("foto"))
        self.con_icono.append((foto, "foto"))
        foto.setIconText("Foto")
        m = menu("V&Tuber")
        cosas = (("Con mi cuarto de fondo", lambda: self.vtuber()), ("Con esta escena de fondo", lambda: self.vtuber(True)))
        for t, f in cosas:
            m.addAction(t, f)
        for t, ic, s, ay in (("VTuber", "vtuber", m, "Sal en cámara con tu personaje"), ("Exportar", "exportar", exp, "Lleva tu modelo a otros programas")):
            b = QToolButton(text=t, popupMode=QToolButton.InstantPopup, toolTip=ay, statusTip=ay)
            b.setIcon(iconos.icono(ic))
            self.con_icono.append((b, ic))
            b.setMenu(s)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            self.herr.addWidget(b)
        m = menu("A&yuda")
        orden(m, "&Controles", lambda: QMessageBox.information(self, "Controles de Dopple", CONTROLES), "F1")
        orden(m, "&Acerca de Dopple", lambda: QMessageBox.about(self, "Acerca de Dopple", ACERCA))

        # Barra de estado: avisos, progreso y cuentas
        self.progreso = QProgressBar(maximumWidth=150, textVisible=False)
        self.progreso.setFixedHeight(15)
        self.cuenta = QLabel()
        self.statusBar().addPermanentWidget(self.progreso)
        self.statusBar().addPermanentWidget(self.cuenta)

        def caja(texto, en):
            """Grupo con título, como los de Windows. Devuelve su columna."""
            q = QGroupBox(texto)
            q.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
            c = QVBoxLayout(q)
            c.setContentsMargins(9, 6, 9, 9)
            c.setSpacing(4)
            en.addWidget(q)
            return c

        # Izquierda: el catálogo
        izq = QWidget()
        izq.setFixedWidth(432)
        v = QVBoxLayout(izq)
        v.setContentsMargins(10, 10, 6, 6)
        self.busca = QLineEdit(placeholderText="Buscar: casa, oro, ladrillo...", clearButtonEnabled=True)
        self.busca.textChanged.connect(self.buscar)
        v.addWidget(self.busca)
        self.tabs = QTabWidget()
        self.caja_cielo = self._cielo()
        self.tabs.setTabBar(Pestanas())
        self.listas = {}
        for t, nombres, fn in (("Personajes", per.nombres(), self.poner_personaje), ("Plantillas", cat.PLANTILLAS, self.poner_plantilla), ("Formas", [*mt.FORMAS, "Texto"], self.poner_forma),
                               ("Texturas", cat.MATERIALES, self.poner_material), ("Caras", ["Ninguna", *cat.CARAS], self.poner_cara), ("Ambiente", cat.AMBIENTES, self.poner_ambiente)):
            q = QListWidget(frameShape=QListWidget.NoFrame, viewMode=QListWidget.IconMode, movement=QListWidget.Static, resizeMode=QListWidget.Adjust, uniformItemSizes=True, wordWrap=True)
            tam = QSize(114, 119) if t == "Personajes" else QSize(176, 140) if t in ("Plantillas", "Ambiente") else QSize(78, 74)
            q.setIconSize(tam)
            q.setGridSize(QSize(tam.width() + 10, tam.height() + 32))
            q.setSelectionMode(QAbstractItemView.NoSelection)
            q.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
            vacio = QPixmap(tam)
            vacio.fill(QColor("#ffffff"))
            for n in nombres:
                q.addItem(QListWidgetItem(QIcon(vacio), n))
            q.itemClicked.connect(lambda i, fn=fn: fn(i.text()))
            self.listas[t] = q
            if t == "Texturas":
                w = QWidget()
                c = QVBoxLayout(w)
                c.setContentsMargins(0, 6, 0, 0)
                f = QPushButton("Usar una imagen mía...")
                f.clicked.connect(lambda: self.imagen_propia())
                c.addWidget(f)
                f = QPushButton("Taller de texturas...", toolTip="Colocar, dar relieve, cambiar los colores o dibujar una nueva")
                f.clicked.connect(self.abrir_taller)
                c.addWidget(f)
                c.addWidget(q)
                self.tabs.addTab(w, t)
            elif t == "Caras":
                w = QWidget()
                c = QVBoxLayout(w)
                c.setContentsMargins(0, 6, 0, 0)
                f = QPushButton("Crear una cara...")
                f.clicked.connect(lambda: self.editar_cara())
                c.addWidget(f)
                c.addWidget(q)
                q.setContextMenuPolicy(Qt.CustomContextMenu)
                q.customContextMenuRequested.connect(self._menu_cara)
                self.tabs.addTab(w, t)
            elif t == "Ambiente":
                w = QWidget()
                c = QVBoxLayout(w)
                c.setContentsMargins(0, 6, 0, 0)
                c.addWidget(self.caja_cielo)
                c.addWidget(self._luz())
                c.addWidget(q)
                self.tabs.addTab(w, t)
            else:
                self.tabs.addTab(q, t)
        v.addWidget(self.tabs)

        # Derecha: propiedades
        der = QScrollArea(widgetResizable=True, frameShape=QScrollArea.NoFrame, horizontalScrollBarPolicy=Qt.ScrollBarAlwaysOff)
        der.setFixedWidth(332)
        w = QWidget()
        der.setWidget(w)
        d = QVBoxLayout(w)
        d.setContentsMargins(12, 8, 12, 12)
        d.setSpacing(5)
        fuera = d
        d = caja("En la escena", fuera)
        self.arbol = QListWidget(selectionMode=QAbstractItemView.ExtendedSelection)
        self.arbol.setFixedHeight(140)
        self.arbol.itemSelectionChanged.connect(self._desde_lista)
        d.addWidget(self.arbol)
        f = QHBoxLayout()
        self.suelo, self.rejilla = QCheckBox("Suelo", checked=True), QCheckBox("Cuadrícula", checked=True)
        self.dibujo = QCheckBox("Dibujo", checked=True)
        self.dibujo.setToolTip("Estilo dibujo animado, con contorno")
        for q in (self.suelo, self.rejilla, self.dibujo):
            q.toggled.connect(self.vista.update)
            q.toggled.connect(lambda _: setattr(self.vista, "fis_vieja", True))
            f.addWidget(q)
        f.addStretch()
        d.addLayout(f)
        d = fuera
        self.nada = QLabel("Elige algo en la escena para cambiarle el color, la forma o la textura.", wordWrap=True)
        d.addWidget(self.nada)
        self.props = QWidget()
        d.addWidget(self.props)
        d.addStretch()
        p = QVBoxLayout(self.props)
        p.setContentsMargins(0, 0, 0, 0)
        p.setSpacing(4)
        todo = p
        p = caja("Objeto", todo)
        self.nombre = QLineEdit(placeholderText="Nombre")
        self.nombre.textEdited.connect(lambda t: self.cambiar(nombre=t or "Objeto"))
        self.texto = QLineEdit(placeholderText="Escribe tu texto")
        self.texto.textEdited.connect(lambda t: self.cambiar(texto=t))
        p.addWidget(self.nombre)
        p.addWidget(self.texto)
        self.de_personaje = QWidget()
        r = QGridLayout(self.de_personaje)
        r.setContentsMargins(0, 0, 0, 0)
        self.pose, self.cara_per = QComboBox(), QComboBox()
        self.cara_per.addItems(per.CARAS)
        for i, (t, q) in enumerate((("Pose", self.pose), ("Cara", self.cara_per))):
            r.addWidget(QLabel(t), i, 0)
            r.addWidget(q, i, 1)
            q.setAccessibleName(t)
            q.textActivated.connect(lambda *_, q=q: self._personaje(q))
        r.setColumnStretch(1, 1)
        p.addWidget(self.de_personaje)
        self.g_huesos = QGroupBox("Huesos")
        r = QGridLayout(self.g_huesos)
        self.t_hueso = QLabel(wordWrap=True)
        r.addWidget(self.t_hueso, 0, 0, 1, 2)
        self.punos = {}
        for i, (s, t) in enumerate((("L", "Puño izquierdo"), ("R", "Puño derecho")), 1):
            self.punos[s] = Fila(t, 0, 1, lambda x, s=s: self._puno(s, x))
            r.addWidget(self.punos[s], i, 0, 1, 2)
        for i, (t, fn, ay) in enumerate((("Enderezar", self.control.endereza, "Devuelve el hueso elegido a como estaba en la pose"),
                                         ("Pose entera", lambda: (setattr(self.control, "hueso", ""), self.control.endereza()), "Quita todos los cambios de esta postura"))):
            q = QPushButton(t, toolTip=ay)
            q.clicked.connect(lambda *_, fn=fn: fn())
            r.addWidget(q, 3, i)
        self.t_paso, self.paso = QLabel("Hasta la siguiente"), QComboBox(toolTip="Cómo se mueve desde esta clave hasta la siguiente")
        self.paso.addItems(hu.PASOS)
        self.paso.setAccessibleName("Movimiento hasta la siguiente clave")
        self.paso.textActivated.connect(lambda t: self.linea.paso(t))
        r.addWidget(self.t_paso, 4, 0)
        r.addWidget(self.paso, 4, 1)
        todo.addWidget(self.g_huesos)
        f = QHBoxLayout()
        self.b_agr, q = QPushButton("Agrupar"), QPushButton("Sorpréndeme")
        self.b_agr.clicked.connect(self.agrupar)
        q.clicked.connect(self.sorpresa)
        q.setToolTip("Colores al azar que combinan")
        f.addWidget(self.b_agr)
        f.addWidget(q)
        p.addLayout(f)
        p = caja("Color", todo)
        r = QGridLayout()
        r.setSpacing(5)
        for i, c in enumerate(cat.COLORES):
            q = QToolButton(autoRaise=True, toolTip=c)
            q.setIconSize(QSize(26, 18))
            q.setIcon(iconos.color(c))
            q.setAccessibleName("Color " + c)
            q.clicked.connect(lambda *_, c=c: self.cambiar(color=c, ya=True))
            r.addWidget(q, i // 7, i % 7)
        p.addLayout(r)
        q = QPushButton("Otro color...")
        q.clicked.connect(self.otro_color)
        p.addWidget(q)
        p = caja("Material", todo)
        self.filas = {}
        for k, t, a, z in (("rugoso", "Brillo", 0, 1), ("metal", "Metal", 0, 1), ("luz", "Luz propia", 0, 1), ("alfa", "Transparencia", 0, .95), ("escala", "Dibujo", .2, 5)):
            al = {"rugoso": lambda x: self.cambiar(rugoso=1 - x), "alfa": lambda x: self.cambiar(alfa=1 - x), "escala": lambda x: self.cambiar(escala=5.2 - x)}.get(k, lambda x, k=k: self.cambiar(**{k: x}))
            self.filas[k] = Fila(t, a, z, al, "{:.1f}" if k == "escala" else "{:.0%}")
            p.addWidget(self.filas[k])
        self.filas["escala"].setToolTip("Tamaño del dibujo de la textura")
        self.pega = QComboBox(toolTip="Cómo se pega la textura a la forma")
        self.pega.addItems(mt.PEGAR)
        self.pega.setAccessibleName("Cómo se pega la textura")
        self.pega.textActivated.connect(lambda t: self.cambiar(pega=t, ya=True))
        p.addWidget(self.pega)
        for k, t, z, fo in (("tx", "Mover a lo ancho", .5, "{:.0%}"), ("ty", "Mover a lo alto", .5, "{:.0%}"), ("tg", "Girar dibujo", 180, "{:.0f}°")):
            self.filas[k] = Fila(t, -z, z, lambda x, k=k: self.cambiar(**{k: x}), fo)
            p.addWidget(self.filas[k])
        self.recolocar = QPushButton("Recolocar textura")
        self.recolocar.clicked.connect(lambda: self.cambiar(pega=mt.PEGAR[0], tx=0.0, ty=0.0, tg=0.0, escala=1.0, ya=True))
        p.addWidget(self.recolocar)
        q = QPushButton("Taller de texturas...")
        q.clicked.connect(self.abrir_taller)
        p.addWidget(q)
        self.quitar = QPushButton("Quitar textura")
        self.quitar.clicked.connect(lambda: self.cambiar(tex="", ya=True))
        p.addWidget(self.quitar)
        p = caja("Deformar", todo)
        for k, t, a, z, fo in (("torcer", "Retorcer", -360, 360, "{:.0f}°"), ("afilar", "Afilar", -1, 1, "{:.0%}"), ("doblar", "Doblar", -180, 180, "{:.0f}°")):
            self.filas[k] = Fila(t, a, z, lambda x, k=k: self.cambiar(**{k: x}), fo)
            p.addWidget(self.filas[k])
        q = QPushButton("Quitar deformación")
        q.clicked.connect(lambda: self.cambiar(torcer=0, afilar=0, doblar=0, ya=True))
        p.addWidget(q)
        p = caja("Animación", todo)
        self.anima = QComboBox()
        self.anima.addItems(cat.ANIMACIONES)
        self.anima.textActivated.connect(self._anima)
        p.addWidget(self.anima)
        p = caja("Física y juego", todo)
        self.fijo = QCheckBox("Fijo: ni se cae ni se mueve")
        self.fijo.clicked.connect(lambda x: self.cambiar(fijo=int(x), ya=True))
        p.addWidget(self.fijo)
        for k, t, a, z, fo in (("peso", "Peso", .1, 10, "{:.1f}x"), ("rebote", "Rebote", 0, 1, "{:.0%}"), ("roce", "Agarre", 0, 1.5, "{:.0%}")):
            self.filas[k] = Fila(t, a, z, lambda x, k=k: self.cambiar(**{k: x}), fo)
            p.addWidget(self.filas[k])
        self.papel = QComboBox(toolTip="Qué hace en Dopple Player")
        for k, t in escena.PAPELES.items():
            self.papel.addItem(t, k)
        self.papel.setAccessibleName("Qué hace en el juego")
        self.papel.activated.connect(lambda _: self.cambiar(papel=self.papel.currentData(), ya=True))
        r = QHBoxLayout()
        r.addWidget(QLabel("En el juego"))
        r.addWidget(self.papel, 1)
        p.addLayout(r)
        self.exacto = QGroupBox("Medidas exactas")
        r = QGridLayout(self.exacto)
        self.nums = {}
        for i, (k, t) in enumerate((("pos", "Sitio"), ("rot", "Giro"), ("tam", "Tamaño")), 1):
            r.addWidget(QLabel(t), i, 0)
            for j in range(3):
                n = QDoubleSpinBox(decimals=0 if k == "rot" else 2, singleStep=15 if k == "rot" else .1, keyboardTracking=False)
                n.setRange(.01 if k == "tam" else -9999, 9999)
                n.setToolTip("XYZ"[j])
                n.setAccessibleName(f"{t} {'XYZ'[j]}")
                n.valueChanged.connect(lambda x, k=k, j=j: self._numero(k, j, x))
                r.addWidget(n, i, j + 1)
                self.nums[k, j] = n
        todo.addWidget(self.exacto)

        centro = QWidget()
        c = QHBoxLayout(centro)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(0)
        self.linea = animar.Linea(self, self.control)
        self.linea.hide()
        medio = QVBoxLayout()
        medio.setSpacing(0)
        medio.addWidget(self.vista, 1)
        medio.addWidget(self.linea)
        c.addWidget(izq)
        c.addLayout(medio, 1)
        c.addWidget(der)
        self.vivo = vivo.Vivo(self, CASA)
        self.salas = QTabWidget(documentMode=True)
        self.salas.addTab(centro, "Estudio 3D")
        self.salas.addTab(self.vivo, "En vivo: cámara y VTuber")
        self.salas.currentChanged.connect(self._sala)
        self.setCentralWidget(self.salas)
        self.vigia = QFileSystemWatcher([str(per.CARPETA)], self) if per.CARPETA.is_dir() else None
        if self.vigia:   # personajes que llegan desde En vivo
            self.fechas = {f.stem: f.stat().st_mtime_ns for f in per.CARPETA.glob("*.npz")}
            self.espera = QTimer(self, interval=700, singleShot=True, timeout=self._llegan)
            self.vigia.directoryChanged.connect(lambda _: self.espera.start())
        self.addToolBarBreak()
        self.addToolBar(self._pincel())
        self.refrescar_aire()

    def _sala(self, i):
        """Estudio o En vivo. En vivo, las teclas del estudio no hacen nada: se borraría algo sin verlo."""
        if i:
            self.vista.salir()
            if self.vista.fis:
                self.b_fis.trigger()
            self.apagadas = [q for q in self.findChildren(QAction) if q.isEnabled() and not q.shortcut().isEmpty() and q.shortcut().toString() not in ("Alt+F4", "F1")]
            self.barras = [b for b in (self.herr, self.p_barra) if b.isVisible()]
            for q in self.apagadas:
                q.setEnabled(False)
            for b in self.barras:
                b.hide()
        else:
            for q in self.apagadas:
                q.setEnabled(True)
            for b in self.barras:
                b.show()
            self.vista.setFocus()

    def _llegan(self):
        """Un personaje nuevo o cambiado en la carpeta: se puede usar sin cerrar el programa."""
        try:
            ahora = {f.stem: f.stat().st_mtime_ns for f in per.CARPETA.glob("*.npz")}
        except OSError:
            return
        q = self.listas["Personajes"]
        for n in [n for n, t in ahora.items() if self.fechas.get(n) != t]:
            try:
                with np.load(per.CARPETA / f"{n}.npz") as z:
                    z["poses"]
            except Exception:   # aún se está escribiendo
                self.espera.start()
                return
            nuevo = n not in self.fechas
            self.fechas[n] = ahora[n]
            per.olvida()
            mt.olvida()
            self.vista.makeCurrent()
            self.vista.motor.olvida(n)
            (per.CARPETA / "mini" / f"{n}.png").unlink(missing_ok=True)
            it = next((q.item(i) for i in range(q.count()) if q.item(i).text() == n), None) or QListWidgetItem(n)
            if nuevo:
                q.insertItem(max(0, q.count() - 1), it)
            try:
                it.setIcon(QIcon(QPixmap.fromImage(self.miniatura("Personajes", n))))
            finally:
                self.vista.doneCurrent()
            self.vivo.nombres()
            self.avisar(f"{n} ya está en Personajes.")
        self.vista.update()

    def _sonido(self):
        try:
            (CASA / "sin_zumbido").unlink(missing_ok=True) if self.sonido.isChecked() else (CASA / "sin_zumbido").touch()
        except OSError:
            pass

    # ------------------------------------------------------ cielo y suelo
    def _cielo(self):
        g = QGroupBox("Tu cielo y tu suelo")
        c = QVBoxLayout(g)
        c.setContentsMargins(9, 6, 9, 9)
        c.setSpacing(4)

        def fila(t, *ws):
            f = QHBoxLayout()
            q = QLabel(t)
            q.setFixedWidth(48)
            f.addWidget(q)
            for w in ws:
                f.addWidget(w, 1 if isinstance(w, QComboBox) else 0)
            c.addLayout(f)
        self.c_cielo, self.c_suelo = QComboBox(), QComboBox()
        for q in (self.c_cielo, self.c_suelo):
            q.setMaxVisibleItems(18)
        b1, b2, b3, b4 = (QPushButton(t, toolTip=a) for t, a in (("Imagen...", "Un skybox: panorama de 360 grados o cruz de seis caras. Una foto normal queda fija detrás"), ("Color...", "Cielo de un solo color"),
                                                                ("Imagen...", "Cualquier imagen, repetida por el suelo"), ("Color...", "Suelo de un solo color")))
        b1.clicked.connect(lambda: self.cielo_propio())
        b2.clicked.connect(lambda: self._color_aire("color_cielo", "cielo", "Color del cielo"))
        b3.clicked.connect(lambda: self.suelo_propio())
        b4.clicked.connect(lambda: self._color_aire("color_suelo", "suelo", "Color del suelo"))
        self.c_cielo.activated.connect(lambda _: self.poner_aire(cielo=self.c_cielo.currentData(), color_cielo=""))
        self.c_suelo.activated.connect(lambda _: self.poner_aire(suelo=self.c_suelo.currentData(), color_suelo=""))
        fila("Cielo", self.c_cielo, b1, b2)
        self.f_giro = Fila("Girar cielo", 0, 360, lambda x: self.poner_aire(ya=False, giro=x), "{:.0f}°")
        c.addWidget(self.f_giro)
        fila("Suelo", self.c_suelo, b3, b4)
        self.f_dib = Fila("Tamaño dibujo", .1, 6, lambda x: self.poner_aire(ya=False, dibujo=x), "{:.1f}x")
        c.addWidget(self.f_dib)
        self.b_aire = QPushButton("Volver al del ambiente")
        self.b_aire.clicked.connect(lambda: self.poner_aire(**{k: v for k, v in cielos.NADA.items() if k[:3] not in ("luz", "lam")}))
        c.addWidget(self.b_aire)
        return g

    def _luz(self):
        g = self.g_luz = QGroupBox("Tu luz", checkable=True, checked=False)
        g.setToolTip("Coloca el sol donde quieras y cambia su fuerza y su color")
        c = QVBoxLayout(g)
        c.setContentsMargins(9, 6, 9, 9)
        c.setSpacing(2)
        self.w_luz = QWidget()
        d = QVBoxLayout(self.w_luz)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(2)
        self.f_luz = {}
        for k, t, a, z, fo in (("luz_giro", "De dónde viene", 0, 360, "{:.0f}°"), ("luz_alto", "Altura del sol", 3, 90, "{:.0f}°"), ("luz_fuerza", "Fuerza", 0, 3, "{:.0%}"), ("luz_relleno", "Luz en la sombra", 0, 2.5, "{:.0%}")):
            self.f_luz[k] = Fila(t, a, z, lambda x, k=k: self.poner_aire(ya=False, **{k: x}), fo)
            d.addWidget(self.f_luz[k])
        self.b_luz = QPushButton("Color de la luz...")
        self.b_luz.clicked.connect(lambda: self._color_aire("luz_color", "luz", "Color de la luz"))
        d.addWidget(self.b_luz)
        c.addWidget(self.w_luz)
        g.toggled.connect(self._luz_mia)
        w = QWidget()
        f = QHBoxLayout(w)
        f.setContentsMargins(4, 0, 4, 0)
        self.c_lamp = QCheckBox("Lo que brilla alumbra", toolTip="Las cosas con Luz propia iluminan lo que tienen alrededor (las 8 más cercanas)")
        self.c_lamp.clicked.connect(lambda x: self.poner_aire(lamparas=int(x)))
        b = QPushButton("Añadir lámpara")
        b.clicked.connect(self.lampara)
        f.addWidget(self.c_lamp, 1)
        f.addWidget(b)
        fuera = QWidget()
        v = QVBoxLayout(fuera)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        v.addWidget(g)
        v.addWidget(w)
        return fuera

    def _luz_mia(self, si):
        self.w_luz.setVisible(si)
        if self.quieta_luz:
            return
        k = {}
        if si and not self.cielo["luz_color"]:   # empieza como el sol del ambiente
            k["luz_giro"], k["luz_alto"] = escena.luz_de(self.ambiente)
        self.poner_aire(luz_mia=int(si), **k)

    quieta_luz = False

    def lampara(self):
        self.agregar([cat.objeto("Esfera", (0, 1.2, 0), (.5,) * 3, "#ffd98a", nombre="Lámpara", luz=1.0, fijo=1)])
        self.poner_aire(lamparas=1)
        self.avisar("Lámpara puesta: muévela y cámbiale el color o la Luz propia. De noche es cuando mejor se ve.")

    # --------------------------------------------------- caras inventadas
    def editar_cara(self, n=None):
        ventanas.EditorCaras(self, Fila, n).exec()

    def _menu_cara(self, donde):
        q = self.listas["Caras"]
        it = q.itemAt(donde)
        n = it.text() if it else ""
        if n not in caras.PROPIAS and n not in caras.HECHAS:
            return
        m = QMenu(self)
        m.addAction("Editar..." if n in caras.PROPIAS else "Hacer otra a partir de esta...", lambda: self.editar_cara(n))
        if n in caras.PROPIAS:
            m.addAction("Borrar", lambda: self.borrar_cara(n))
        m.exec(q.viewport().mapToGlobal(donde))

    def borrar_cara(self, n):
        if QMessageBox.question(self, "Dopple", f"¿Borro la cara «{n}» de tu lista? Quien la lleve puesta la conserva.") == QMessageBox.Yes:
            caras.PROPIAS.pop(n, None)
            caras.guarda(CASA)
            q = self.listas["Caras"]
            for i in reversed(range(q.count())):
                if q.item(i).text() == n:
                    q.takeItem(i)

    def caras_listas(self, nombres):
        """Mete caras inventadas en la gráfica y en las listas."""
        self.vista.makeCurrent()
        q = self.listas["Caras"]
        for n in nombres:
            self.texturas["cara:" + n] = esculturas.pintar_cara(n)
            self.vista.motor.subir_textura("cara:" + n, self.texturas["cara:" + n])
            self.vista.motor.olvida_cara(n)
            im = self.miniatura("Caras", n)
            it = next((q.item(i) for i in range(q.count()) if q.item(i).text() == n), None)
            if not it:
                it = QListWidgetItem(n)
                q.insertItem(1, it)
            it.setIcon(QIcon(QPixmap.fromImage(im)))
        self.vista.doneCurrent()
        per.textura.cache_clear()
        for n in per.CARAS:
            if self.cara_per.findText(n) < 0:
                self.cara_per.addItem(n)
        self.vista.update()

    def cara_nueva(self, n, receta):
        """Llega del editor: se guarda y se le pone a lo elegido."""
        caras.registra(n, receta)
        caras.guarda(CASA)
        self.caras_listas([n])
        if self.sel:
            self.poner_cara(n)
        self.avisar(f"«{n}» ya está en Caras." + ("" if self.sel else " Elige a alguien en la escena y haz clic en ella para ponérsela."))

    # ------------------------------------------------ aspecto, taller, juego
    def poner_iconos(self):
        for b, n in self.con_icono:
            b.setIcon(iconos.icono(n))

    def poner_aspecto(self, k):
        aspecto.pon(k, self)
        aspecto.guarda(CASA)
        self.poner_iconos()
        self.tabs.tabBar().updateGeometry()

    def abrir_taller(self):
        if self.taller is None:
            self.taller = ventanas.Texturas(self, Fila)
        self.taller.llena()
        self.taller.refresca()
        self.taller.show()
        self.taller.raise_()

    def tiempo_real(self):
        si = self.b_fis.isChecked()
        if si:
            if not any(not o["oculto"] for o in self.objs):
                self.b_fis.setChecked(False)
                self.avisar("Pon algo en la escena para verlo caer.")
                return
            self.vista.salir()
            if self.vista.modo in ("esculpir", "huesos"):
                next(q for q in self.findChildren(QAction) if q.text() == "Mover").trigger()
            try:
                fisica._calculo()
            except OSError as e:
                self.b_fis.setChecked(False)
                self.avisar(f"No puedo encender la física: {e}")
                return
        self.vista.tiempo_real(si)
        self.b_queda.setEnabled(si)
        self.cuadro.start() if si or self.play.isChecked() else self.cuadro.stop()
        if si:
            self.avisar("Tiempo real: agarra las cosas y lánzalas. X, explosión. P, parar y que todo vuelva a su sitio.")
        self.refrescar_panel()

    def quedarse(self):
        """La escena se queda como la ha dejado la física."""
        if not self.vista.fis:
            return
        for o in self.objs:
            m, a = self.vista.fis.mats().get(o["id"]), mt.matriz(o)
            if m is not None and o["anima"] == "Quieto" and np.abs(m - a).max() > 1e-4:
                o["pos"] = [round(float(x), 5) for x in m[:3, 3]]
                o["rot"] = mt.angulos(m[:3, :3] @ np.linalg.inv(a[:3, :3]) @ mt.rotacion(o["rot"]))
        self.b_fis.trigger()
        self.tocar()
        self.confirmar()
        self.avisar("Todo se queda donde ha caído. Ctrl+Z lo deshace.")

    def jugar(self):
        """Abre esta escena en Dopple Player, en su propia ventana."""
        if self.vista.fis:
            self.b_fis.trigger()
        self.confirmar()
        f, o = CASA / "jugar.shl", self.primero()
        try:
            CASA.mkdir(exist_ok=True)
            f.write_text(self.archivo(), encoding="utf-8")
            self.juego = subprocess.Popen([sys.executable, "-X", "utf8", str(Path(__file__).resolve().with_name("player.py")), str(f), "--quien", o["texto"].split("|")[0] if o else ""],
                                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stderr=open(CASA / "player.txt", "w", encoding="utf-8"))
        except OSError as e:
            self.avisar(f"No he podido abrir Dopple Player: {e.strerror}")
            return
        self.avisar("Abriendo Dopple Player...")

    def nativeEvent(self, tipo, msg):
        r = self.marco.nativo(tipo, msg) if hasattr(self, "marco") else None
        return r or super().nativeEvent(tipo, msg)

    def refrescar_aire(self):
        a = self.cielo
        for q, k, color, extra in ((self.c_cielo, "cielo", "color_cielo", [*cielos.HECHOS, *(n for n in self.cielos if n not in cielos.HECHOS)]),
                                   (self.c_suelo, "suelo", "color_suelo", [*cat.TEXTURAS, *self.propias])):
            q.clear()
            q.addItem("Color liso" if a[color] else "El del ambiente", "")
            for n in extra:
                q.addItem(n, n)
            q.setCurrentIndex(max(0, q.findData(a[k])))
        self.f_giro.poner(a["giro"])
        self.f_dib.poner(a["dibujo"])
        self.f_giro.setVisible(bool(a["cielo"]) and self.panorama(a["cielo"])["modo"] == 1)
        self.f_dib.setVisible(bool(a["suelo"]))
        self.b_aire.setVisible(any(a[k] != v for k, v in cielos.NADA.items() if k[:3] not in ("luz", "lam")))
        self.quieta_luz = True
        self.g_luz.setChecked(bool(a["luz_mia"]))
        self.w_luz.setVisible(bool(a["luz_mia"]))
        self.quieta_luz = False
        for k, q in self.f_luz.items():
            q.poner(a[k])
        self.b_luz.setIcon(iconos.color(a["luz_color"] or cat.AMBIENTES[self.ambiente]["luz"]))
        self.c_lamp.setChecked(bool(a["lamparas"]))

    def panorama(self, n):
        """El cielo de ese nombre, ya en la gráfica."""
        if n not in self.cielos:
            self.cielos[n] = escena.cielo(n)
        f = self.cielos[n]
        if not f.get("puesto") and self.vista.motor:
            self.vista.makeCurrent()
            self.vista.motor.subir_textura("cielo:" + n, np.ascontiguousarray(f["rgba"][::-1]))
            self.vista.doneCurrent()
            f["puesto"] = True
        return f

    def aire(self):
        """El ambiente elegido, con el cielo y el suelo del usuario encima."""
        n = self.cielo["cielo"]
        return escena.aire(self.ambiente, self.cielo, (self.cielos[n] if self.cielos.get(n, {}).get("puesto") else self.panorama(n)) if n else None)

    def poner_aire(self, ya=True, **k):
        self.cielo = {**self.cielo, **k}
        if k.get("cielo"):
            self.panorama(k["cielo"])
        if ("suelo" in k or "color_suelo" in k) and (self.cielo["suelo"] or self.cielo["color_suelo"]):
            self.suelo.setChecked(True)
        self.tocar(panel=False)
        if ya:
            self.confirmar()
            self.refrescar_aire()

    def _color_aire(self, k, otro, titulo):
        c = QColorDialog.getColor(QColor(self.aire()[otro]), self, titulo)
        if c.isValid():
            self.poner_aire(**{k: c.name()}, **({otro: ""} if otro in self.cielo else {}))

    def cielo_propio(self, ruta=None):
        ruta = ruta or QFileDialog.getOpenFileName(self, "Elige un cielo", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp)")[0]
        if not ruta:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            f = cielos.leer(ruta)
        finally:
            QApplication.restoreOverrideCursor()
        if f is None:
            self.avisar("No he podido abrir esa imagen.")
            return
        n = base = Path(ruta).stem[:40] or "Mi cielo"
        i = 2
        while n in self.cielos or n in cielos.HECHOS:
            n, i = f"{base} {i}", i + 1
        self.cielos[n] = f
        self.poner_aire(cielo=n, color_cielo="", giro=0.0)
        self.avisar("Cielo puesto: rodea toda la escena." if f["modo"] == 1 else "Foto puesta de fondo. Para que rodee la escena, usa un panorama de 360 grados (el doble de ancho que de alto).")

    def suelo_propio(self, ruta=None):
        ruta = ruta or QFileDialog.getOpenFileName(self, "Elige una imagen para el suelo", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp *.gif)")[0]
        n = self.leer_propia(ruta) if ruta else None
        if n:
            self.poner_aire(suelo=n, color_suelo="")

    def _pincel(self):
        """Barra que aparece al esculpir."""
        self.p_barra = QToolBar("Esculpir", movable=False)
        self.p_barra.setContextMenuPolicy(Qt.PreventContextMenu)
        w = QWidget()
        self.p_barra.addWidget(w)
        h = QHBoxLayout(w)
        h.setContentsMargins(8, 3, 8, 3)
        h.setSpacing(12)
        self.p_modo = QButtonGroup(self)
        for i, (t, ay) in enumerate((("Añadir", "Pone arcilla"), ("Quitar", "Excava"), ("Pintar", "Cambia el color sin tocar la forma"))):
            q = QRadioButton(t, toolTip=ay)
            q.setChecked(i == 0)
            self.p_modo.addButton(q, i)
            h.addWidget(q)
        self.p_tam = Fila("Grosor", .02, .30, lambda x: self.vista.update())
        self.p_tam.poner(.09)
        self.p_tam.setFixedWidth(270)
        h.addWidget(self.p_tam)
        self.p_sim = QCheckBox("Los dos lados a la vez", checked=True)
        h.addWidget(self.p_sim)
        self.p_color = QPushButton("Color: el suyo")
        self.p_color.clicked.connect(self.elegir_color_pincel)
        h.addWidget(self.p_color)
        q = QPushButton("Bola nueva")
        q.clicked.connect(self.bola)
        h.addWidget(q)
        h.addStretch()
        self.p_barra.hide()
        return self.p_barra

    # ------------------------------------------------------------- esculpir
    def elegir_color_pincel(self):
        c = QColorDialog.getColor(QColor(self.color_pincel or "#ff5a4a"), self, "Color de la arcilla")
        if c.isValid():
            self.color_pincel = c.name()
            self.p_color.setText("Color")
            self.p_color.setIcon(iconos.color(c.name(), 16, 16))

    def bola(self):
        """Una bola de arcilla para empezar de cero."""
        self.agregar([cat.objeto("Esculpido", (0, 0, 0), color="#f0c9a4", nombre="Arcilla", arcilla=esc.guardar([esc.E((0, .8, 0), .8, .1)], 70))])

    def es_arcilla(self, o):
        return o["forma"] in esc.FUNDIBLES and not (o["torcer"] or o["afilar"] or o["doblar"])

    def radio(self, o):
        """Radio del pincel en las medidas propias del objeto."""
        mn, mx = mt._caja(mt.clave(o), (0, 0, 0), (0, 0, 0), (1, 1, 1))
        return self.p_tam.valor() * float((mx - mn).max())

    def toque(self, pos, o):
        """Punto del objeto (en sus coordenadas) bajo el ratón y dirección de la vista, o None."""
        v = self.vista
        a, d = v.cam.rayo(pos.x(), pos.y(), v.width(), v.height())
        m = mt.matriz(o)
        t = mt.golpe(o, m, a, d)
        if t is None:
            return None
        inv = np.linalg.inv(m)
        u = inv[:3, :3] @ d
        return (inv @ np.append(a + d * t, 1))[:3], u / np.linalg.norm(u)

    def circulo(self, pos):
        o = self.barro or self.vista.objeto_en(pos)
        if not o or not self.es_arcilla(o):
            return None
        v = self.vista
        r = self.radio(o) * float(np.abs(o["tam"]).mean())
        return pos, max(3.0, r / (2 * v.cam.dist * math.tan(math.radians(v.cam.fov / 2))) * v.height())

    def empezar_trazo(self, pos):
        o = self.vista.objeto_en(pos)
        if not o:
            return False
        if not self.es_arcilla(o):
            self.avisar("Los personajes ya vienen esculpidos: cámbiales la pose y la cara a la derecha." if o["forma"] == "Personaje" else
                        "Eso no es arcilla. Sirven esferas, cubos, cápsulas, cilindros, conos, rosquillas y esculturas, sin deformar.")
            return False
        self.elegir([o])
        self.barro, self.puntos, self.trazo = o, [], []
        self.seguir_trazo(pos)
        return True

    def seguir_trazo(self, pos):
        o = self.barro
        t = self.toque(pos, o)
        if t is None:
            return
        p, d = t
        r, modo = self.radio(o), self.p_modo.checkedId()
        c = p + d * r * (.35, -.35, 0)[modo]
        if self.puntos and np.linalg.norm(c - self.puntos[-1]) < r * .4:
            return
        self.puntos.append(c)
        m, k = mt.matriz(o), float(np.abs(o["tam"]).mean())
        for x in ([c, c * (-1, 1, 1)] if self.p_sim.isChecked() else [c]):   # vista previa: bolitas donde pasará el pincel
            w = m @ np.append(x, 1)
            self.trazo.append(cat.objeto("Esfera", w[:3], (r * 2 * k,) * 3, color="#c93a30" if modo == 1 else self.color_pincel or o["color"], rugoso=o["rugoso"], alfa=.45 if modo == 1 else 1.0))

    def acabar_trazo(self):
        """Convierte el recorrido del ratón en arcilla de verdad."""
        o, ps, self.barro, self.puntos = self.barro, self.puntos, None, []
        if not o or not ps:
            self.trazo = []
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            r, modo = self.radio(o), self.p_modo.checkedId()
            texto = o["arcilla"] if o["forma"] == "Esculpido" else esc.fundir([{**o, "rot": [0, 0, 0]}], [np.eye(4)], .01)
            vs, fino = esc.leer(texto)
            op, k = ("+", "-", "p")[modo], r * (.55, .25, .25)[modo]
            col = "" if modo == 1 else self.color_pincel or ("#ff5a4a" if modo == 2 else "")
            for s in ((1, -1) if self.p_sim.isChecked() else (1,)):
                q = [[float(x) for x in p * (s, 1, 1)] for p in ps]
                vs += [esc.E(q[0], r, k, col, op=op)] if len(q) == 1 else [esc.C(a, b, r, r, k, col, op=op) for a, b in zip(q, q[1:])]
            nuevo = esc.guardar(vs, max(fino, 90, min(150, 5 / max(.02, self.p_tam.valor()))))
            esc.leer(nuevo)
            esc.esculpir(nuevo)
            o.update(forma="Esculpido", arcilla=nuevo)
        except (ValueError, np.linalg.LinAlgError):
            self.avisar("Ahí no puedo: te quedarías sin arcilla o ya hay demasiados trazos.")
        finally:
            QApplication.restoreOverrideCursor()
        self.trazo = []
        self.tocar()
        self.confirmar()

    # ----------------------------------------------------------- personajes
    def poner_personaje(self, n):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            tel = n == per.TELEFONO
            o = cat.objeto("Personaje", (0, 0, 0), (1, 1, 1) if tel else (1.5,) * 3, color="#ffffff", nombre=n, texto=n if tel else n + "|Parada|Normal", rugoso=.3 if tel else .7)
            o["pos"][1] = -float(mt.limites([o])[0][1])
            self.agregar([o])
        finally:
            QApplication.restoreOverrideCursor()

    def _personaje(self, cual=None):
        """Aplica la pose y la cara elegidas en el panel; en un personaje animado, solo en el fotograma actual."""
        for o in self.elegidos():
            if o["forma"] != "Personaje" or o["texto"] == per.TELEFONO:
                continue
            if o["claves"] or self.vista.modo == "huesos":
                p = self.control.postura(o)
                self.control.escribe(o, p if cual is self.cara_per else hu.Postura(p.e.n, self.pose.currentText()), self.cara_per.currentText())
                continue
            pie = mt.limites([o])[0][1]
            o["texto"] = "|".join((o["texto"].split("|")[0], self.pose.currentText(), self.cara_per.currentText()))
            if self.pose.currentText() != "Salto":
                o["pos"][1] += float(pie - mt.limites([o])[0][1])   # los pies siguen a la misma altura
        self.tocar()
        self.confirmar()
        self.linea.pon()

    def _puno(self, lado, x):
        o = self.control.quien()
        if o:
            self.control.escribe(o, self.control.postura(o).mano(lado, x))
            self.tocar(panel=False)
            self.linea.pon()

    def primero(self):
        """El personaje elegido o, si no, el primero de la escena."""
        return next((o for o in self.elegidos() + self.objs if o["forma"] == "Personaje" and o["texto"] != per.TELEFONO), None)

    def foto_fondo(self):
        """La escena para ponerla detrás en vivo. Sale sin el personaje: ese vas a ser tú."""
        CASA.mkdir(exist_ok=True)
        f, o, todos = CASA / "fondo_vtuber.png", self.primero(), self.objs
        self.objs = [x for x in todos if x is not o]
        try:
            self.vista.salir()
            self.foto(f)
        finally:
            self.objs = todos
        return f

    def vtuber(self, escena=False, camara=True):
        """Pasa a En vivo con el personaje elegido y, si se pide, esta escena detrás."""
        o = self.primero()
        quien = o["texto"].split("|")[0] if o else self.vivo.quien.currentText() or "Sona"
        self.vivo.quien.setCurrentText(quien)
        self.salas.setCurrentIndex(1)
        return self.vivo.empezar(quien, vtuber=True, escena=escena, camara=camara)

    # -------------------------------------------------------------- Windows
    def atajo(self):
        f = win.acceso_directo(CASA / "Dopple.ico")
        self.avisar("Acceso directo creado en el escritorio." if f else "No he podido crear el acceso directo.")

    def copiar_foto(self):
        self.foto("portapapeles")

    def pegar(self):
        im = QApplication.clipboard().image()
        if im.isNull():
            self.avisar("No hay ninguna imagen copiada.")
            return
        CASA.mkdir(exist_ok=True)
        f = CASA / "Imagen pegada.png"
        im.save(str(f), "PNG")
        self.imagen_propia(str(f))

    def busca_nueva(self, a_mano=False):
        """Mira en GitHub si hay una versión nueva, sin parar nada."""
        self.a_mano = a_mano
        if a_mano:
            self.avisar("Buscando una versión nueva...")
        actualiza.busca(self.puesta_al_dia.emit)

    def al_dia(self, estado, d):
        if estado != "lista":
            if self.a_mano:
                QMessageBox.information(self, "Dopple", f"Ya tienes la última versión ({actualiza.VERSION})." if estado == "al_dia" else "No he podido mirarlo. Comprueba tu conexión a internet y prueba otra vez.")
            return
        if not self.a_mano:
            self.avisar(f"Dopple {d['version']} ya está bajado. Se pondrá solo la próxima vez que lo abras.")
            return
        c = QMessageBox(QMessageBox.Question, "Dopple", f"Dopple {d['version']} ya está bajado. ¿Lo pongo ahora?", parent=self)
        c.setInformativeText((d.get("notas") or "") + "\n\nSe cierra y se vuelve a abrir. Si tienes algo sin guardar, te preguntará antes.")
        si = c.addButton("Poner ahora", QMessageBox.AcceptRole)
        c.addButton("La próxima vez", QMessageBox.RejectRole)
        c.exec()
        if c.clickedButton() is si:
            actualiza.pon_activa(True)
            if self.close():
                subprocess.Popen([str(actualiza.RAIZ / "Dopple.exe")], cwd=actualiza.RAIZ, env={k: v for k, v in os.environ.items() if k != "DOPPLE_NUEVA"})

    def avisar(self, t):
        self.statusBar().showMessage(t, 9000)

    def buscar(self, t):
        t = t.strip().lower()
        primero = None
        for k, (n, q) in enumerate(self.listas.items()):
            hay = 0
            for i in range(q.count()):
                it = q.item(i)
                it.setHidden(t not in it.text().lower())
                hay += not it.isHidden()
            if hay and primero is None:
                primero = k
            if hay and k == self.tabs.currentIndex():
                primero = k
        if t and primero is not None:
            self.tabs.setCurrentIndex(primero)

    # ------------------------------------------------------------- arranque
    def arrancar(self):
        """Con OpenGL listo: escena inicial, texturas en segundo plano y miniaturas."""
        if self.pila:
            return
        auto = CASA / "autoguardado.shl"
        if self.abrir_al_empezar:
            self.cargar(self.abrir_al_empezar)
        elif self.recuperar and auto.exists():
            self.cargar(auto, avisa=False)
            self.ruta = None
            self.avisar("He recuperado tu última escena. Para empezar de cero: Archivo, Nuevo.")
        if not self.objs and not self.abrir_al_empezar:
            self.agregar(cat.isla(), "Isla flotante")
            self.elegir([])
            self.avisar("Arrastra las cosas para moverlas. Arrastra el fondo para girar la vista.")
        if not self.pila:
            self.confirmar()
        self.guardado = self.estado()
        self.titulo()
        self.centrar()
        if actualiza.paquete():
            n = actualiza.recien()
            if n:
                self.avisar(f"Dopple se ha actualizado a la versión {n['version']}.")
            if actualiza.activa():
                QTimer.singleShot(4000, self.busca_nueva)
        cache = CASA / "texturas.npz"
        self.hilos = None
        try:
            with np.load(cache) as z:
                assert set(z.files) == set(cat.TEXTURAS)
                self.futuros = {n: z[n] for n in z.files}
        except Exception:   # sin caché o dañada: se generan de nuevo
            self.hilos = ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) - 1)))
            self.futuros = {n: self.hilos.submit(f) for n, f in cat.TEXTURAS.items()}
        if self.hilos is None:
            self.hilos = ThreadPoolExecutor(max(1, min(3, (os.cpu_count() or 2) - 1)))
        # Las esculturas ligeras (miniaturas) se preparan aparte; luego, las de verdad, que quedan en disco.
        self.ligeras = {n: self.hilos.submit(lambda f=f: mt.limites(esculturas.ligero(f()))) for n, f in cat.PLANTILLAS.items()}
        for f in esculturas.ESCULTURAS.values():
            self.hilos.submit(lambda f=f: [esc.esculpir(o["arcilla"]) for o in f()])
        self.cola = [(t, i) for t in ("Personajes", "Formas", "Texturas", "Caras", "Ambiente", "Plantillas") for i in range(self.listas[t].count())]
        self.progreso.setRange(0, len(self.cola) + len(self.futuros))
        self.obrero = QTimer(self, interval=5, timeout=self.trabajar)
        self.obrero.start()

    def trabajar(self):
        """Un trocito de trabajo por vuelta, para no congelar la ventana."""
        self.progreso.setValue(self.progreso.maximum() - len(self.cola) - len(self.futuros))
        self.vista.makeCurrent()
        for n, f in list(self.futuros.items()):
            if isinstance(f, np.ndarray) or f.done():
                self.texturas[n] = f if isinstance(f, np.ndarray) else f.result()
                self.vista.motor.subir_textura(n, self.texturas[n])
                del self.futuros[n]
                self.vista.update()
                self.vista.doneCurrent()
                if not self.futuros and not cache_lista():
                    try:
                        CASA.mkdir(exist_ok=True)
                        np.savez(CASA / "texturas.npz", **{n: self.texturas[n] for n in cat.TEXTURAS})
                    except OSError:
                        pass
                return
        lista = [x for x in self.cola if x[0] != "Plantillas" or self.ligeras[self.listas[x[0]].item(x[1]).text()].done()]
        if lista and not self.futuros:
            t, i = lista[0]
            self.cola.remove(lista[0])
            q = self.listas[t].item(i)
            q.setIcon(QIcon(QPixmap.fromImage(self.miniatura(t, q.text()))))
        self.vista.doneCurrent()
        if not self.cola and not self.futuros:
            self.obrero.stop()
            self.progreso.hide()
            self.hilos.shutdown(wait=False)
            self.vista.update()

    def miniatura(self, t, n):
        amb, k, w, h = cat.AMBIENTES["Estudio"], dict(suelo=False, fondo="#ffffff"), 156, 148
        cam = mt.Camara(giro=28, alto=16)
        if t == "Personajes":
            return self.retrato(n, cam)
        if t == "Plantillas":
            o, w, h = esculturas.ligero(cat.PLANTILLAS[n]()), 252, 200
        elif t == "Formas":
            o = [cat.objeto(n, color="#ffc21a", texto="Abc", rugoso=.35)]
        elif t == "Texturas":
            o = [cat.objeto("Esfera", **cat.MATERIALES[n])]
        elif t == "Caras":
            o = [cat.objeto("Esfera", color="#ffd9a8" if n != "Ojos led" else "#22303f", cara=n, caja=[0, 0, .84, .84])]
            cam.giro, cam.alto = 0, 4
        else:
            o, amb, w, h, k = cat.casa() + esculturas.ligero(cat.mover(cat.pino(), 2.1, .4)), cat.AMBIENTES[n], 252, 200, dict(rejilla=False)
        cam.encuadrar(*mt.limites(o), aspecto=w / h)
        cam.dist *= .84 if t == "Plantillas" else 1 if t == "Ambiente" else .72
        return self.vista.motor.foto(o, cam, amb, w, h, **k)

    def retrato(self, n, cam):
        """Miniatura de un personaje; se guarda para no repetirla."""
        f = per.CARPETA / "mini" / f"{n}.png"
        im = QImage(str(f))
        if not im.isNull():
            return im
        tel = n == per.TELEFONO
        o = [cat.objeto("Personaje", (0, 0, 0), color="#ffffff", texto=n if tel else n + "|Saludo|Feliz", rugoso=.7)]
        mn, mx = mt.limites(o)
        if not tel:   # de pecho para arriba
            mn = mn + (mx - mn) * (0, .50, 0)
        cam.encuadrar(mn, mx, aspecto=252 / 264)
        cam.giro, cam.alto, cam.dist = 205 if tel else 6, 8 if tel else 3, cam.dist * .84
        im = self.vista.motor.foto(o, cam, cat.AMBIENTES["Estudio"], 252, 264, suelo=False, fondo="#ffffff", dibujo=True)
        try:
            f.parent.mkdir(exist_ok=True)
            im.save(str(f), "PNG")
        except OSError:
            pass
        return im

    # ------------------------------------------------------ escena y deshacer
    def elegidos(self):
        return [o for o in self.objs if o["id"] in self.sel]

    def familia(self, o):
        return [x for x in self.objs if x["grupo"] == o["grupo"]] if o["grupo"] else [o]

    def centro(self):
        mn, mx = mt.limites(self.elegidos())
        return (mn + mx) / 2

    def elegir(self, objs, sumar=False):
        ids = {o["id"] for o in objs}
        if sumar:
            self.sel = self.sel - ids if ids <= self.sel else self.sel | ids
        else:
            self.sel = ids
        self.refrescar_panel()
        self.vista.update()

    def estado(self):
        return json.dumps(dict(objs=self.objs, ambiente=self.ambiente, cielo=self.cielo, anim=hu.AHORA.anim), ensure_ascii=False)

    def tocar(self, panel=True):
        """Algo cambió: redibuja y apunta el cambio enseguida."""
        self.vista.fis_vieja = True
        self.reloj.start()
        if panel:
            self.refrescar_panel()
        self.vista.update()

    def confirmar(self):
        self.reloj.stop()
        e = self.estado()
        if self.pos_pila >= 0 and self.pila[self.pos_pila] == e:
            return
        self.vista.fis_vieja = True
        self.pila = self.pila[max(0, self.pos_pila - 80):self.pos_pila + 1] + [e]
        self.pos_pila = len(self.pila) - 1
        self.titulo()
        self.autoguardar()

    def autoguardar(self):
        if not self.recuperar:
            return
        try:
            CASA.mkdir(exist_ok=True)
            tmp = CASA / "autoguardado.tmp"
            tmp.write_text(self.archivo(), encoding="utf-8")
            tmp.replace(CASA / "autoguardado.shl")
        except OSError:
            pass

    def viajar(self, d):
        self.confirmar()
        if 0 <= self.pos_pila + d < len(self.pila):
            self.pos_pila += d
            self._poner_estado(json.loads(self.pila[self.pos_pila]))
            self.titulo()
            self.autoguardar()

    def _poner_estado(self, e):
        self.objs, self.ambiente, self.cielo, hu.AHORA.anim = e["objs"], e["ambiente"], e["cielo"], e["anim"]
        self.refrescar_aire()
        self.vista.fis_vieja = True
        hu.AHORA.f = min(hu.AHORA.f, hu.AHORA.anim["largo"])
        self.sel &= {o["id"] for o in self.objs}
        self.linea.pon()
        self.refrescar_panel()
        self.vista.update()

    def titulo(self):
        cambios = self.guardado is not None and self.pila and self.pila[self.pos_pila] != self.guardado
        self.setWindowTitle(f"{Path(self.ruta).stem if self.ruta else 'Sin título'}{' (sin guardar)' if cambios else ''} - Dopple")
        self.b_des.setEnabled(self.pos_pila > 0)
        self.b_reh.setEnabled(self.pos_pila < len(self.pila) - 1)

    # ---------------------------------------------------------- añadir cosas
    def nuevo_grupo(self):
        return max([o["grupo"] for o in self.objs] + [0]) + 1

    def agregar(self, objs, titulo=None):
        """Añade objetos en un hueco libre y los deja elegidos."""
        g = self.nuevo_grupo()
        marcas = {}
        for o in objs:
            if o["grupo"] or len(objs) > 1:
                o["grupo"] = marcas.setdefault(o["grupo"], g + len(marcas))
        mn, mx = mt.limites(objs)
        if self.objs:
            x = self.vista.cam.centro[0] - (mn[0] + mx[0]) / 2
            z = self.vista.cam.centro[2] - (mn[2] + mx[2]) / 2
            cajas = {}
            for o in self.objs:
                cajas.setdefault(o["grupo"] or -o["id"], []).append(o)
            cajas = [mt.limites(v) for v in cajas.values()]

            def choca(x):
                return next((b for b in cajas if mn[0] + x < b[1][0] + .15 and mx[0] + x > b[0][0] - .15 and mn[2] + z < b[1][2] + .15 and mx[2] + z > b[0][2] - .15), None)
            for _ in range(200):
                b = choca(x)
                if b is None:
                    break
                x = b[1][0] + .2 - mn[0]
            for o in objs:
                o["pos"][0] += float(x)
                o["pos"][2] += float(z)
        self.objs += objs
        self.elegir(objs)
        self.confirmar()
        v = self.vista
        fuera = [v.pantalla(p) for p in mt.limites(objs)]
        if any(p is None or not v.rect().contains(p.toPoint()) for p in fuera):
            self.centrar(todo=True)

    def poner_plantilla(self, n):
        QApplication.setOverrideCursor(Qt.WaitCursor)   # esculpir por primera vez tarda unos segundos
        try:
            self.agregar(cat.PLANTILLAS[n]())
        finally:
            QApplication.restoreOverrideCursor()

    def poner_forma(self, n):
        o = cat.objeto(n, color=random.choice(cat.COLORES[3:12]), texto="Hola" if n == "Texto" else "")
        o["pos"][1] = -float(mt.malla_de(o)[0][:, 1].min())
        self.agregar([o])

    def poner_material(self, n):
        m = cat.MATERIALES.get(n) or cat._m(tex=n, rugoso=.6)
        if not self.sel:
            self.avisar("Primero elige en la escena a qué quieres ponerle la textura.")
            return
        self.cambiar(**m, ya=True)

    def poner_cara(self, n):
        s = self.elegidos()
        if not s:
            self.avisar("Primero elige en la escena a quién quieres ponerle la cara.")
            return
        figuras = [o for o in s if o["forma"] == "Personaje" and o["texto"] != per.TELEFONO]
        if figuras:
            c = "Normal" if n == "Ninguna" else n
            if c not in per.CARAS:
                self.avisar("Esa cara es solo para objetos. A los personajes les van las de debajo y las que tú inventes.")
                return
            for o in figuras:
                if o["claves"] or self.vista.modo == "huesos":
                    self.control.escribe(o, self.control.postura(o), c)
                else:
                    o["texto"] = "|".join((*o["texto"].split("|")[:2], c))
            self.tocar()
            self.confirmar()
            self.linea.pon()
            return
        con = [o for o in s if o["cara"]]
        if not con and n != "Ninguna":   # en un grupo sin cara, va en la pieza más grande
            con = [max(s, key=lambda o: float(np.prod(np.subtract(*mt.limites([o])[::-1]))))]
            mn, mx = mt.malla_de(con[0])[0].min(0), mt.malla_de(con[0])[0].max(0)
            lado = float(min(mx[0] - mn[0], mx[1] - mn[1])) * .84
            con[0]["caja"] = [float(mn[0] + mx[0]) / 2, float(mn[1] + mx[1]) / 2, lado, lado]
        for o in con:
            o["cara"] = "" if n == "Ninguna" else n
        self.tocar()
        self.confirmar()

    def fundir(self, k):
        s = self.elegidos()
        if len(s) < 2:
            self.avisar("Elige dos o más cosas para fundirlas. Con Mayúsculas y clic se suman a la selección.")
            return
        mal = sorted({o["forma"] for o in s if o["forma"] not in esc.FUNDIBLES or o["torcer"] or o["afilar"] or o["doblar"]})
        if mal:
            self.avisar(f"Esto no se puede fundir: {', '.join(mal)}. Sirven esferas, cubos, cápsulas, cilindros, conos, rosquillas y esculturas, sin deformar.")
            return
        s.sort(key=lambda o: -float(np.prod(np.subtract(*mt.limites([o])[::-1]))))   # la más grande manda en color y material
        medida = float(np.mean([np.subtract(*mt.limites([o])[::-1]).min() for o in s]))
        try:
            arcilla = esc.fundir(s, [mt.matriz(o) for o in s], max(.005, k * medida))
            esc.esculpir(arcilla)
        except (ValueError, np.linalg.LinAlgError):
            self.avisar("Son demasiadas piezas para fundirlas de una vez. Prueba con menos.")
            return
        o = cat.objeto("Esculpido", (0, 0, 0), nombre="Escultura", arcilla=arcilla, **{c: s[0][c] for c in ("color", "rugoso", "metal", "luz", "alfa", "tex", "escala")})
        con = next((x for x in s if x["cara"]), None)
        if con and not any(con["rot"]):   # conserva la cara si la pieza miraba al frente
            c, t = con["caja"], con["tam"]
            o["cara"], o["caja"] = con["cara"], [c[0] * t[0] + con["pos"][0], c[1] * t[1] + con["pos"][1], c[2] * abs(t[0]), c[3] * abs(t[1])]
        self.objs = [x for x in self.objs if x["id"] not in self.sel] + [o]
        self.elegir([o])
        self.confirmar()

    def poner_ambiente(self, n):
        self.ambiente = n
        self.tocar()
        self.confirmar()
        self.refrescar_aire()

    def imagen_propia(self, ruta=None):
        if not self.sel:
            self.avisar("Primero elige en la escena a qué quieres ponerle la imagen.")
            return
        ruta = ruta or QFileDialog.getOpenFileName(self, "Elige una imagen", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp *.gif)")[0]
        if not ruta:
            return
        n = self.leer_propia(ruta)
        if n:
            self.poner_material(n)

    def leer_propia(self, ruta):
        """Mete una imagen del usuario entre las texturas. Devuelve su nombre."""
        im = QImage(ruta)
        if im.isNull():
            self.avisar("No he podido leer esa imagen. Prueba con un PNG o un JPG.")
            return None
        im = im.convertToFormat(QImage.Format_RGBA8888).scaled(1024, 1024, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).flipped()
        a = np.frombuffer(im.constBits(), "u1").reshape(1024, im.bytesPerLine())[:, :4096].reshape(1024, 1024, 4).copy()
        base = n = Path(ruta).stem[:24]
        i = 2
        while n in cat.TEXTURAS or n in cat.MATERIALES or n in self.propias:
            n, i = f"{base} {i}", i + 1
        self.registrar_propia(n, a)
        return n

    def registrar_propia(self, n, a, relieve=255):
        a = a.copy()
        a[..., 3] = relieve   # 255: liso
        mt.PROPIAS.add(n)
        self.propias[n] = self.texturas[n] = a
        self.vista.makeCurrent()
        self.vista.motor.subir_textura(n, a)
        o = [cat.objeto("Esfera", **cat._m(tex=n))]
        cam = mt.Camara(giro=28, alto=16)
        cam.encuadrar(*mt.limites(o))
        im = self.vista.motor.foto(o, cam, cat.AMBIENTES["Estudio"], 156, 148, suelo=False, fondo="#ffffff")
        self.vista.doneCurrent()
        q = self.listas["Texturas"]
        for i in reversed(range(q.count())):
            if q.item(i).text() == n:
                q.takeItem(i)
        q.addItem(QListWidgetItem(QIcon(QPixmap.fromImage(im)), n))

    # ---------------------------------------------------------- herramientas
    def modo(self, m):
        if self.vista.fis and m in ("esculpir", "huesos"):
            self.b_fis.trigger()
        self.vista.modo = m
        self.p_barra.setVisible(m == "esculpir")
        self.vista.pincel_en = None
        self.vista.setCursor(Qt.ArrowCursor)
        self.linea.setVisible(m == "huesos")
        self.control.sobre = None
        self.vista.setAccessibleName("Dibujo 3D")
        if m == "huesos":
            if not any(animar.es_figura(o) for o in self.objs):
                self.tabs.setCurrentIndex(list(self.listas).index("Personajes"))
                self.avisar("Pon un personaje de la lista de la izquierda para animarlo.")
            else:
                self.elegir([self.control.quien()])
                self.avisar("Arrastra los puntos: cuadrados para llevar manos y pies, redondos para doblar. Cada cambio se guarda en el fotograma actual.")
            self.linea.pon()
        self.refrescar_panel()
        if m == "esculpir":
            if not any(self.es_arcilla(o) for o in self.objs):
                self.bola()
            self.avisar("Pasa el ratón por la arcilla para modelar. Arrastra el fondo para girar la vista.")
        self.vista.sobre = None
        self.vista.update()

    def cambiar(self, ya=False, **k):
        for o in self.elegidos():
            o.update(k)
        self.tocar(panel=ya or "nombre" in k)
        if ya:
            self.confirmar()

    def _numero(self, k, j, x):
        for o in self.elegidos():
            o[k][j] = -x if k == "tam" and o[k][j] < 0 else x   # conserva el espejo
        self.tocar(panel=False)

    def _anima(self, t):
        self.cambiar(anima=t, ya=True)
        if t != "Quieto" and not self.play.isChecked():
            self.play.trigger()

    def animar(self):
        self.vista.t0 = time.time()
        con = any(o["claves"] for o in self.objs)
        if self.play.isChecked():
            if not con and all(o["anima"] == "Quieto" for o in self.objs):
                self.play.setChecked(False)
                self.avisar("Aún no hay nada animado. Mueve los huesos de un personaje (H) o elige algo y ponle una animación en el panel de la derecha.")
                self.linea.pon()
                return
            if con:
                self.preparar_huesos()
                self.linea.rebobina()
            self.cuadro.start()
        else:
            if not self.vista.fis:
                self.cuadro.stop()
            hu.AHORA.f, hu.AHORA.suelta = float(min(hu.AHORA.anim["largo"], round(hu.AHORA.f))), False
        self.linea.pon()
        self.refrescar_panel()
        self.vista.update()

    def preparar_huesos(self):
        """Calcula de una vez el pelo suelto de todos, para que luego vaya fluido."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for o in self.objs:
                if o["claves"] and not o["oculto"]:
                    hu.secuencia(o, hu.AHORA.anim, hu.AHORA.anim["inercia"])
        finally:
            QApplication.restoreOverrideCursor()
        hu.AHORA.suelta = True

    def video(self, ruta=None):
        """Guarda la animación entera en un MP4, vista desde la cámara actual."""
        a = hu.AHORA
        if not any(o["claves"] or o["anima"] != "Quieto" for o in self.objs):
            self.avisar("Aún no hay nada animado que guardar.")
            return False
        elegida = not ruta
        ruta = ruta or QFileDialog.getSaveFileName(self, "Guardar vídeo", "Mi animación.mp4", "Vídeo MP4 (*.mp4)")[0]
        if not ruta:
            return False
        if self.play.isChecked():
            self.play.trigger()
        import video
        largo, fps, antes = a.anim["largo"], a.anim["fps"], a.f
        h = 1080
        w = min(1920, round(h * self.vista.width() / self.vista.height() / 2) * 2)
        h = round(w * self.vista.height() / self.vista.width() / 2) * 2 if w == 1920 else h
        cuadros = list(range(largo + (not a.anim["bucle"])))
        if len(cuadros) < fps * 3 and a.anim["bucle"]:   # un bucle corto se repite hasta unos tres segundos
            cuadros *= math.ceil(fps * 3 / len(cuadros))
        barra = QProgressDialog("Guardando el vídeo...", "Cancelar", 0, len(cuadros), self, windowTitle="Dopple", minimumDuration=0)
        barra.setWindowModality(Qt.WindowModal)
        v, bien, fallo = None, False, ""
        self.vista.setUpdatesEnabled(False)   # la ventana espera: así no se pelean por la gráfica
        try:
            self.preparar_huesos()
            aire = self.aire()
            v = video.Video(ruta, w, h, fps)
            for i, f in enumerate(cuadros):
                a.f = float(f)
                self.vista.makeCurrent()
                im = self.vista.motor.foto(self.objs, self.vista.cam, aire, w, h, suelo=self.suelo.isChecked(), rejilla=False, mats=self.vista.animadas(i / fps),
                                           dibujo=self.dibujo.isChecked())
                self.vista.doneCurrent()
                im = im.convertToFormat(QImage.Format_RGBA8888)
                v.pon(np.frombuffer(im.constBits(), "u1").reshape(h, w, 4)[..., :3])
                barra.setValue(i + 1)
                a.suelta = True   # por si algo de la ventana lo ha tocado mientras tanto
                if barra.wasCanceled() and i + 1 < len(cuadros):
                    break
            else:
                bien = True
        except OSError as e:
            fallo = e.strerror or "Windows no ha podido crear el vídeo"
        finally:
            if v:
                try:
                    v.cierra()
                except OSError as e:
                    bien, fallo = False, e.strerror or "no se ha podido cerrar el archivo"
            barra.close()
            self.vista.setUpdatesEnabled(True)
            a.f, a.suelta = antes, False
            self.linea.pon()
            self.vista.update()
        if not bien:
            if v:
                Path(ruta).unlink(missing_ok=True)
            self.avisar(f"No he podido guardar el vídeo: {fallo}." if fallo else "Vídeo cancelado.")
            return False
        self.avisar(f"Vídeo guardado: {Path(ruta).name}")
        if elegida:
            win.ver_en_carpeta(ruta)
        return True

    def otro_color(self):
        s = self.elegidos()
        c = QColorDialog.getColor(QColor(s[0]["color"]), self, "Elige un color") if s else None
        if c and c.isValid():
            self.cambiar(color=c.name(), ya=True)

    def sorpresa(self):
        h, mapa = random.random(), {}
        for o in self.elegidos():
            if o["color"] not in mapa:
                i = len(mapa)
                mapa[o["color"]] = QColor.fromHsvF((h + (0, .08, .5, .58, .92)[i % 5]) % 1, random.uniform(.35, .8), random.uniform(.7, 1)).name()
            o["color"] = mapa[o["color"]]
        self.tocar()
        self.confirmar()

    def agrupar(self):
        s = self.elegidos()
        juntos = len(s) > 1 and s[0]["grupo"] and all(o["grupo"] == s[0]["grupo"] for o in s)
        g = 0 if juntos else self.nuevo_grupo()
        for o in s:
            o["grupo"] = g
        self.tocar()
        self.confirmar()

    def copiar(self, objs):
        """Copias con identidad y grupos nuevos."""
        g, marcas, r = self.nuevo_grupo(), {}, copy.deepcopy(objs)
        for o in r:
            o["id"] = next(cat.ids)
            if o["grupo"]:
                o["grupo"] = marcas.setdefault(o["grupo"], g + len(marcas))
        self.objs += r
        return r

    def duplicar(self):
        s = self.elegidos()
        if s:
            mn, mx = mt.limites(s)
            r = self.copiar(s)
            for o in r:
                o["pos"][0] += float(mx[0] - mn[0]) + .2
            self.elegir(r)
            self.confirmar()

    def repetir(self, como):
        s = self.elegidos()
        if not s:
            self.avisar("Primero elige lo que quieres repetir.")
            return
        mn, mx = mt.limites(s)
        c, t = (mn + mx) / 2, mx - mn + .25
        todo = list(s)
        if como == "espejo":
            r = self.copiar(s)
            for o in r:   # reflejo en X: invierte el tamaño X y los giros Y y Z
                o["pos"][0] = float(2 * mx[0] + .2 - o["pos"][0])
                o["tam"][0] *= -1
                o["rot"][1] *= -1
                o["rot"][2] *= -1
            todo = r
        elif como == "círculo":
            radio = max(t[0], t[2]) * 8 / (2 * math.pi) * 1.1
            for i in range(1, 8):
                r = self.copiar(s)
                g = mt.rotacion((0, i * 45, 0))
                eje = c - (0, 0, radio)
                for o in r:
                    o["pos"] = [float(x) for x in eje + g @ (np.array(o["pos"]) - eje)]
                    o["rot"] = mt.angulos(g @ mt.rotacion(o["rot"]))
                todo += r
        else:
            for i, j in ([(i, 0) for i in range(1, 5)] if como == "fila" else [(i, j) for i in range(4) for j in range(4) if i or j]):
                r = self.copiar(s)
                for o in r:
                    o["pos"][0] += float(t[0] * i)
                    o["pos"][2] -= float(t[2] * j)
                todo += r
        self.elegir(todo)
        self.confirmar()
        self.centrar(todo=True)

    def al_suelo(self):
        vistos = set()
        for o in self.elegidos():
            k = o["grupo"] or -o["id"]
            if k not in vistos:
                vistos.add(k)
                g = [x for x in self.elegidos() if (x["grupo"] or -x["id"]) == k]
                y = float(mt.limites(g)[0][1])
                for x in g:
                    x["pos"][1] -= y
        self.tocar()
        self.confirmar()

    def borrar(self):
        if self.sel:
            n = len(self.sel)
            self.objs = [o for o in self.objs if o["id"] not in self.sel]
            self.elegir([])
            self.confirmar()
            self.avisar(f"Borrado ({n} {'pieza' if n == 1 else 'piezas'}). Ctrl+Z lo recupera.")

    def centrar(self, todo=False):
        o = self.objs if todo else self.elegidos() or self.objs
        if o:
            self.vista.cam.encuadrar(*mt.limites(o), aspecto=self.vista.width() / max(1, self.vista.height()))
            self.vista.update()

    # --------------------------------------------------------------- paneles
    def refrescar_panel(self):
        s = self.elegidos()
        if self.taller and self.taller.isVisible():
            self.taller.refresca()
        self.linea.regla.ajusta()
        self.arbol.blockSignals(True)
        firma = [(o["id"], o["nombre"], o["grupo"]) for o in self.objs]
        if getattr(self, "_firma", None) != firma:
            self._firma = firma
            self.arbol.clear()
            for o in self.objs:
                i = QListWidgetItem(o["nombre"] + (f"  ·  grupo {o['grupo']}" if o["grupo"] else ""))
                i.setData(Qt.UserRole, o["id"])
                self.arbol.addItem(i)
        for i in range(self.arbol.count()):
            it = self.arbol.item(i)
            it.setSelected(it.data(Qt.UserRole) in self.sel)
        self.arbol.blockSignals(False)
        self.cuenta.setText(f"  {len(s)} de {len(self.objs)} elegidos  " if s else f"  {len(self.objs)} objetos  ")
        self.props.setVisible(bool(s))
        self.nada.setVisible(not s)
        if not s:
            return
        o = s[0]
        solo = len(s) == 1
        self.nombre.setVisible(solo)
        self.exacto.setVisible(solo)
        p = next((x for x in s if x["forma"] == "Personaje" and x["texto"] != per.TELEFONO), None)
        self.de_personaje.setVisible(p is not None)
        if p:
            n, a, c = per.partes(p["texto"])
            if [self.pose.itemText(i) for i in range(self.pose.count())] != per.poses(n):
                self.pose.clear()
                self.pose.addItems(per.poses(n))
            v = hu.AHORA.ve(p)
            if v:
                k = hu.pista(p, hu.AHORA.anim["largo"], hu.AHORA.anim["bucle"]).antes(hu.AHORA.f)
                a, c = k["base"], k["cara"]
                self.paso.setCurrentText(k["paso"])
            self.pose.setCurrentText(a)
            self.cara_per.setCurrentText(c)
            if self.vista.modo == "huesos" and not self.play.isChecked():
                x = self.control.postura(p)
                for s_, q in self.punos.items():
                    q.poner(x.cerrada(s_))
            h = self.control.hueso
            self.t_hueso.setText(f"Elegido: {hu.legible(h)}" if h in hu.esqueleto(n).ix else "Haz clic en un hueso para girarlo con los anillos.")
            self.t_paso.setVisible(v is not None)
            self.paso.setVisible(v is not None)
        self.g_huesos.setVisible(p is not None and self.vista.modo == "huesos")
        self.texto.setVisible(any(x["forma"] == "Texto" for x in s) and solo)
        for q, v in ((self.nombre, o["nombre"]), (self.texto, o["texto"])):
            if q.text() != v:
                q.setText(v)
        self.b_agr.setEnabled(not solo)
        self.b_agr.setText("Separar" if not solo and o["grupo"] and all(x["grupo"] == o["grupo"] for x in s) else "Agrupar")
        for k, f in self.filas.items():
            f.poner({"rugoso": 1 - o["rugoso"], "alfa": 1 - o["alfa"], "escala": 5.2 - o["escala"]}.get(k, o[k]))
        con = any(x["tex"] for x in s)
        self.quitar.setVisible(con)
        self.pega.setCurrentText(o["pega"])
        for q in (self.pega, self.recolocar, *(self.filas[k] for k in ("escala", "tx", "ty", "tg"))):
            q.setVisible(con)
        self.anima.setCurrentText(o["anima"])
        self.fijo.setChecked(bool(o["fijo"]))
        self.papel.setCurrentIndex(max(0, self.papel.findData(o["papel"])))
        for (k, j), n in self.nums.items():
            n.blockSignals(True)
            n.setValue(abs(o[k][j]) if k == "tam" else o[k][j])
            n.blockSignals(False)

    def _desde_lista(self):
        self.sel = {i.data(Qt.UserRole) for i in self.arbol.selectedItems()}
        self.refrescar_panel()
        self.vista.update()

    # -------------------------------------------------------------- archivos
    def archivo(self):
        usadas = {o["tex"] for o in self.objs} | {self.cielo["suelo"]}
        suyos, n = {}, self.cielo["cielo"]
        if n and n not in cielos.HECHOS:
            f = self.cielos[n]
            suyos[n] = f["texto"] = f.get("texto") or cielos.a_texto(f)
        return json.dumps(dict(shlender=1, objs=self.objs, ambiente=self.ambiente, cielo=self.cielo, cielos=suyos, anim=hu.AHORA.anim, caras=escena.caras_de(self.objs), hay_suelo=self.suelo.isChecked(),
                               imagenes={n: escena.imagen(a) for n, a in self.propias.items() if n in usadas}), ensure_ascii=False)

    def seguro(self):
        """Pregunta antes de perder cambios sin guardar."""
        self.confirmar()
        if self.pila[self.pos_pila] == self.guardado or not self.objs:
            return True
        r = QMessageBox(QMessageBox.Question, "Dopple", "¿Quieres guardar los cambios de esta escena?", parent=self)
        g, n = r.addButton("Guardar", QMessageBox.AcceptRole), r.addButton("No guardar", QMessageBox.DestructiveRole)
        r.addButton("Cancelar", QMessageBox.RejectRole)
        r.exec()
        return self.guardar() if r.clickedButton() is g else r.clickedButton() is n

    def nuevo(self):
        if self.seguro():
            if self.vista.fis:
                self.b_fis.trigger()
            self.objs, self.sel, self.ruta, self.pila, self.pos_pila = [], set(), None, [], -1
            hu.AHORA.anim, hu.AHORA.f = hu.nueva(), 0.0
            self.cielo = dict(cielos.NADA)
            self.refrescar_aire()
            self.vista.salir()
            self.linea.pon()
            self.vista.cam = mt.Camara()
            self.confirmar()
            self.guardado = self.estado()
            self.titulo()
            self.refrescar_panel()
            self.vista.update()

    def abrir(self):
        if self.seguro():
            r = QFileDialog.getOpenFileName(self, "Abrir escena", "", "Escena de Dopple (*.shl)")[0]
            if r:
                self.cargar(r)

    def cargar(self, ruta, avisa=True):
        d = escena.leer(ruta)
        if d is None:
            if avisa:
                self.avisar("No he podido abrir ese archivo: no parece una escena de Dopple.")
            return False
        if self.vista.fis:
            self.b_fis.trigger()
        if d["caras"]:
            self.caras_listas(d["caras"])
        for n, a in d["imagenes"].items():
            self.registrar_propia(n, a, a[..., 3])
        if self.play.isChecked():
            self.play.trigger()
        self.objs, self.sel = d["objs"], set()
        hu.AHORA.anim, hu.AHORA.f = d["anim"], 0.0
        self.ambiente = d["ambiente"]
        self.cielos.update(d["cielos"])
        self.cielo = d["aire"]
        self.suelo.setChecked(d["hay_suelo"])
        self.vista.salir()
        self.refrescar_aire()
        self.ruta, self.pila, self.pos_pila = str(ruta), [], -1
        self.confirmar()
        self.guardado = self.estado()
        self.titulo()
        self.refrescar_panel()
        self.linea.pon()
        self.centrar()
        if d["faltan"]:
            QTimer.singleShot(0, lambda: self.avisar(f"{', '.join(sorted(set(d['faltan'])))} ya no viene con Dopple: he abierto la escena sin ese personaje."))
        return True

    def guardar(self, como=False):
        self.confirmar()
        r = self.ruta
        if como or not r:
            r = QFileDialog.getSaveFileName(self, "Guardar escena", "Mi escena.shl", "Escena de Dopple (*.shl)")[0]
        if not r:
            return False
        try:
            Path(r).write_text(self.archivo(), encoding="utf-8")
        except OSError as e:
            self.avisar(f"No he podido guardar ahí: {e.strerror}")
            return False
        self.ruta, self.guardado = r, self.estado()
        self.titulo()
        self.avisar(f"Guardado en {Path(r).name}")
        return True

    def foto(self, ruta=None):
        ruta = ruta or QFileDialog.getSaveFileName(self, "Guardar foto", "Mi foto.png", "Imagen PNG (*.png)")[0]
        if not ruta:
            return
        w = 1920
        h = max(200, min(2160, round(w * self.vista.height() / self.vista.width())))
        aire = self.aire()
        self.vista.makeCurrent()
        im = self.vista.motor.foto(self.objs, self.vista.cam, aire, w, h, micro=self.vista.interior() if self.vista.hondo else None, suelo=self.suelo.isChecked(), rejilla=False,
                                   mats=self.vista.en_marcha() or None, dibujo=self.dibujo.isChecked())
        self.vista.doneCurrent()
        if ruta == "portapapeles":
            QApplication.clipboard().setImage(im)
            self.avisar("Foto copiada: pégala donde quieras con Ctrl+V.")
            return
        ruta = str(ruta)
        self.avisar(f"Foto guardada en {Path(ruta).name}" if im.save(ruta, "PNG") else "No he podido guardar la foto ahí.")

    def exportar(self, tipo, ruta=None):
        objs = [o for o in self.objs if not o["oculto"]]
        if not objs:
            self.avisar("La escena está vacía: añade algo antes de exportar.")
            return
        elegida = not ruta
        ruta = ruta or QFileDialog.getSaveFileName(self, "Exportar", f"Mi modelo.{tipo}", f"{tipo.upper()} (*.{tipo})")[0]
        if not ruta:
            return
        if any(o["tex"] in self.futuros for o in objs):
            self.avisar("Aún estoy preparando las texturas. Prueba en unos segundos.")
            return
        try:
            mt.exportar_glb(objs, ruta, self.texturas) if tipo == "glb" else (mt.exportar_stl if tipo == "stl" else mt.exportar_obj)(objs, ruta)
            self.avisar(f"Exportado: {Path(ruta).name}")
            if elegida:
                win.ver_en_carpeta(ruta)
        except OSError as e:
            self.avisar(f"No he podido exportar ahí: {e.strerror}")

    # --------------------------------------------------------------- ventana
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        r = e.mimeData().urls()[0].toLocalFile()
        if r.lower().endswith(".shl"):
            if self.seguro():
                self.cargar(r)
        elif r and self.listas["Ambiente"].isVisible():
            self.cielo_propio(r)
        elif r:
            self.imagen_propia(r)

    def closeEvent(self, e):
        if self.pila and not self.seguro():
            e.ignore()
            return
        self.vivo.parar()
        self.vista.zum.cerrar()
        if getattr(self, "hilos", None):
            self.hilos.shutdown(wait=False, cancel_futures=True)
        e.accept()


def principal():
    win.identidad()
    f = QSurfaceFormat()
    f.setVersion(3, 3)
    f.setProfile(QSurfaceFormat.CoreProfile)
    QSurfaceFormat.setDefaultFormat(f)
    app = QApplication(sys.argv)
    app.setApplicationName("Dopple")
    icono = QPixmap(64, 64)
    icono.fill(Qt.transparent)
    p = QPainter(icono)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    for col, pts in (("#ffd23f", [(32, 4), (60, 19), (32, 34), (4, 19)]), ("#e4473c", [(4, 19), (32, 34), (32, 62), (4, 46)]), ("#22222a", [(60, 19), (32, 34), (32, 62), (60, 46)])):
        p.setBrush(QColor(col))
        p.drawPolygon(QPolygonF([QPointF(*q) for q in pts]))
    p.end()
    app.setWindowIcon(QIcon(icono))
    CASA.mkdir(exist_ok=True)
    icono.save(str(CASA / "Dopple.ico"), "ICO")
    esc.CACHE = CASA / "esculturas"
    v = Dopple(sys.argv[1] if len(sys.argv) > 1 else None)
    v.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    principal()
