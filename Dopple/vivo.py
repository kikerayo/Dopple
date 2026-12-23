"""Pestaña En vivo: Doppel (cámara, poderes y VTuber) dentro de la ventana de Dopple."""
import json
import time

from PySide6.QtCore import QEventLoop, QPoint, Qt, QTimer
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QGroupBox, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget

import personajes as per
import windows as win


class Vivo(QWidget):
    def __init__(self, app, casa):
        super().__init__()
        self.app, self.casa, self.proceso, self.aparte, self.desde = app, casa, None, False, 0.0
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.hojas = QStackedWidget()
        v.addWidget(self.hojas)
        # Hoja 1: elegir cómo salir
        w = QWidget()
        c = QVBoxLayout(w)
        g = QGroupBox("Muévete tú y se mueve tu personaje")
        g.setFixedWidth(470)
        k = QVBoxLayout(g)
        k.setContentsMargins(18, 14, 18, 16)
        k.setSpacing(8)
        f = QHBoxLayout()
        f.addWidget(QLabel("Personaje"))
        self.quien = QComboBox()
        f.addWidget(self.quien, 1)
        k.addLayout(f)
        self.nombres()
        self.botones = []
        for t, ay, a in (("Encender mi cámara", "Cuerpo entero, con poderes, bailes y editor de personajes", dict()), ("Modo VTuber", "De pecho para arriba y con tu cuarto o tu foto detrás", dict(vtuber=True)),
                         ("VTuber con mi escena de fondo", "Detrás se ve lo que has montado en Estudio", dict(vtuber=True, escena=True)), ("Probar sin cámara", "El personaje baila solo", dict(camara=False))):
            b = QPushButton(t)
            b.setMinimumHeight(34)
            b.clicked.connect(lambda _=0, a=a: self.empezar(self.quien.currentText(), **a))
            k.addWidget(b)
            q = QLabel(ay)
            q.setEnabled(False)
            k.addWidget(q)
            self.botones.append(b)
        self.suelta = QCheckBox("En una ventana aparte (cómodo para OBS)")
        k.addWidget(self.suelta)
        self.aviso = QLabel("La cámara se enciende solo cuando tú lo pides.", wordWrap=True)
        k.addWidget(self.aviso)
        c.addWidget(g, 0, Qt.AlignCenter)
        self.hojas.addWidget(w)
        # Hoja 2: Doppel funcionando
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(0)
        f = QHBoxLayout()
        f.setContentsMargins(8, 5, 8, 5)
        self.apagar = QPushButton("Apagar")
        self.apagar.clicked.connect(self.parar)
        self.fondo = QPushButton("Poner mi escena de fondo")
        self.fondo.clicked.connect(lambda: self.manda(fondo=str(self.app.foto_fondo())))
        self.nota = QLabel()
        for q in (self.apagar, self.fondo, self.nota):
            f.addWidget(q)
        f.addStretch()
        c.addLayout(f)
        self.sitio, self.hueco = QLabel(alignment=Qt.AlignCenter), None
        c.addWidget(self.sitio, 1)
        self.hojas.addWidget(w)
        self.reloj = QTimer(self, interval=300, timeout=self.mirar)

    def nombres(self):
        q = self.quien.currentText() or "Sona"
        self.quien.clear()
        self.quien.addItems([n for n in per.nombres() if n != per.TELEFONO])
        self.quien.setCurrentText(q)

    def encendido(self):
        return self.proceso is not None and self.proceso.poll() is None

    def empezar(self, quien, vtuber=False, escena=False, camara=True):
        if not win.doppel():
            self.aviso.setText("No encuentro la carpeta Doppel. Tiene que estar al lado de la de Dopple.")
            return None
        fondo = self.app.foto_fondo() if escena else None
        if self.encendido():   # ya está en marcha: se cambia sobre la marcha
            self.manda(avatar=quien, **(dict(vtuber=True) if vtuber else {}), **(dict(fondo=str(fondo)) if fondo else {}))
            return self.proceso
        self.aparte = self.suelta.isChecked()
        self.hueco = None if self.aparte else win.Hueco(int(self.window().winId()))
        self.proceso = win.vivo(quien, self.casa / "vivo.txt", fondo, camara, vtuber, self.hueco and self.hueco.id)
        self.desde = time.time()
        self.sitio.setText("Está en su propia ventana. Aquí la puedes apagar." if self.aparte else f"Preparando a {quien}...\nLa primera vez tarda un poco más.")
        self.nota.setText("Los atajos del teclado funcionan después de hacer clic en la escena. F11: pantalla completa.")
        self.hojas.setCurrentIndex(1)
        self.reloj.start()
        return self.proceso

    def manda(self, **k):
        """Una orden para Doppel, en una línea."""
        try:
            self.proceso.stdin.write((json.dumps(k) + "\n").encode())
            self.proceso.stdin.flush()
        except (OSError, ValueError, AttributeError):
            pass

    def coloca(self):
        if self.hueco:
            k, q = self.devicePixelRatioF(), self.sitio.mapTo(self.window(), QPoint(0, 0))
            self.hueco.pon(round(q.x() * k), round(q.y() * k), round(self.sitio.width() * k), round(self.sitio.height() * k), self.sitio.isVisible())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self.coloca)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self.coloca)

    def hideEvent(self, e):
        super().hideEvent(e)
        self.coloca()

    def mirar(self):
        if self.encendido():
            self.coloca()
            return
        if self.hueco:
            self.hueco.quita()
            self.hueco = None
        self.reloj.stop()
        mal = self.proceso is not None and self.proceso.returncode
        self.proceso = None
        self.hojas.setCurrentIndex(0)
        self.aviso.setText(f"Se ha cerrado con un error. El detalle está en {self.casa / 'vivo.txt'}" if mal else "La cámara se enciende solo cuando tú lo pides.")

    def parar(self):
        """Apaga Doppel y espera a que guarde lo suyo, sin congelar la ventana (si se congela, él no puede cerrarse)."""
        if not self.encendido():
            return
        self.manda(fin=True)
        p, t, b = self.proceso, time.time(), QEventLoop()
        self.apagar.setEnabled(False)
        while p.poll() is None and time.time() - t < 25:
            QTimer.singleShot(30, b.quit)
            b.exec()
        if p.poll() is None:
            p.kill()
            p.wait(5)
        self.apagar.setEnabled(True)
        self.mirar()
