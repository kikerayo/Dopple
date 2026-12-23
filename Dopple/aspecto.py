"""Aspecto de la ventana: el Windows que tengas, o como si fuera 98, XP o 7 (o a oscuras)."""
import ctypes
import json
from ctypes import wintypes as wt

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QLinearGradient, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QStyleFactory, QWidget

import iconos

NOMBRES = {"": "El de tu Windows", "98": "Windows 98", "xp": "Windows XP", "7": "Windows 7", "noche": "Oscuro"}
actual = ""
_original = {}

XP = """
QMainWindow,QDialog,QMessageBox{background:#ece9d8} QToolTip{background:#ffffe1;color:#000;border:1px solid #000}
QMenuBar{background:#ece9d8;color:#000} QMenuBar::item{padding:3px 8px;background:transparent} QMenuBar::item:selected{background:#316ac5;color:#fff}
QMenu{background:#fff;color:#000;border:1px solid #aca899;padding:2px} QMenu::item{padding:4px 26px 4px 22px} QMenu::item:selected{background:#316ac5;color:#fff} QMenu::separator{height:1px;background:#aca899;margin:3px 4px} QMenu::item:disabled{color:#aca899}
QToolBar{border:0;border-bottom:1px solid #aca899;spacing:1px;padding:2px;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fbfaf5,stop:1 #e3dfcb)}
QToolButton{border:1px solid transparent;border-radius:3px;padding:3px;color:#000} QToolButton:hover{border:1px solid #cecbb7;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fff,stop:1 #efece0)}
QToolButton:checked,QToolButton:pressed{border:1px solid #9e9a86;background:#dedbcb} QToolButton:disabled{color:#aca899}
QPushButton{color:#000;border:1px solid #003c74;border-radius:3px;padding:4px 11px;min-height:14px;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fff,stop:.85 #ecebe5,stop:1 #d6d0c5)}
QPushButton:hover{border:2px solid #f3b13c;padding:3px 10px} QPushButton:pressed{background:#e2e1da} QPushButton:default{border:2px solid #8fb0e8;padding:3px 10px} QPushButton:disabled{color:#a1a192;border-color:#c9c7ba;background:#f5f4ea}
QGroupBox{border:1px solid #d0d0bf;border-radius:4px;margin-top:8px;padding-top:7px} QGroupBox::title{subcontrol-origin:margin;left:9px;padding:0 3px;color:#0046d5}
QTabWidget::pane{border:1px solid #919b9c;background:#fcfcfe;top:-1px} QTabBar::tab{border:1px solid #91a7b4;border-top-left-radius:3px;border-top-right-radius:3px;padding:4px 9px;margin-right:1px;color:#000;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fff,stop:1 #ecebe6)}
QTabBar::tab:selected{border-top:3px solid #ffc73c;border-bottom-color:#fcfcfe;background:#fcfcfe;padding-top:2px} QTabBar::tab:hover:!selected{border-top:3px solid #ffc73c;padding-top:2px}
QLineEdit,QAbstractSpinBox,QListWidget{background:#fff;color:#000;border:1px solid #7f9db9} QListWidget::item:selected{background:#316ac5;color:#fff}
QComboBox{background:#fff;color:#000;border:1px solid #7f9db9;padding:2px 4px} QComboBox QAbstractItemView{background:#fff;color:#000;selection-background-color:#316ac5;selection-color:#fff}
QSlider::groove:horizontal{height:3px;border:1px solid #9d9c99;background:#f0eee4;border-radius:2px} QSlider::handle:horizontal{width:9px;margin:-8px 0;border:1px solid #778892;border-radius:3px;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #21a121,stop:.18 #f5f4ec,stop:.82 #f5f4ec,stop:1 #21a121)} QSlider::handle:horizontal:hover{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f3b13c,stop:.18 #fffdf4,stop:.82 #fffdf4,stop:1 #f3b13c)}
QStatusBar{background:#ece9d8;color:#000;border-top:1px solid #aca899} QProgressBar{border:1px solid #686868;border-radius:3px;background:#fff} QProgressBar::chunk{background:#3cc83c;width:8px;margin:1px}
QScrollBar:vertical{width:17px;background:#f3f1ec;margin:17px 0} QScrollBar::handle:vertical{min-height:24px;border:1px solid #fff;border-radius:2px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #c9d9fb,stop:1 #b3c8f7)} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:16px;background:#c3d3fb;border:1px solid #fff;border-radius:2px;subcontrol-origin:margin} QScrollBar::add-line:vertical{subcontrol-position:bottom} QScrollBar::sub-line:vertical{subcontrol-position:top}
"""
SIETE = """
QMainWindow,QDialog,QMessageBox{background:#f0f0f0} QToolTip{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fff,stop:1 #e4e5f0);color:#4c4c4c;border:1px solid #767676;border-radius:2px}
QMenuBar{color:#1e395b;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fdfeff,stop:.5 #e6ecf6,stop:.51 #d8dfee,stop:1 #e6ebf6)} QMenuBar::item{padding:4px 9px;background:transparent} QMenuBar::item:selected{background:#c5d8f0;border:1px solid #8aaed6;border-radius:2px;padding:3px 8px}
QMenu{background:#f1f1f1;color:#000;border:1px solid #979797;padding:2px} QMenu::item{padding:4px 26px 4px 28px;border:1px solid transparent;border-radius:3px} QMenu::item:selected{border:1px solid #aecff7;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f3f8fe,stop:1 #d9e9fd)} QMenu::separator{height:1px;background:#e0e0e0;margin:3px 2px 3px 28px} QMenu::item:disabled{color:#8a8a8a}
QToolBar{border:0;border-bottom:1px solid #a0afc3;spacing:1px;padding:3px;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fafcfe,stop:.5 #e6f0fa,stop:.51 #dce6f4,stop:1 #ddeaf7)}
QToolButton{border:1px solid transparent;border-radius:3px;padding:3px;color:#1e395b} QToolButton:hover{border:1px solid #a4c3e8;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fbfdff,stop:.5 #e3effc,stop:.51 #cfe2f8,stop:1 #e6f1fd)} QToolButton:checked,QToolButton:pressed{border:1px solid #7a9ec9;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #cfe0f3,stop:1 #b7d0ec)} QToolButton:disabled{color:#9aa7b8}
QPushButton{color:#000;border:1px solid #707070;border-radius:3px;padding:4px 11px;min-height:14px;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f2f2f2,stop:.5 #ebebeb,stop:.51 #dddddd,stop:1 #cfcfcf)}
QPushButton:hover,QPushButton:default{border:1px solid #3c7fb1;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #eaf6fd,stop:.5 #d9f0fc,stop:.51 #bee6fd,stop:1 #a7d9f5)} QPushButton:pressed{border:1px solid #2c628b;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #e5f4fc,stop:.5 #c4e5f6,stop:.51 #98d1ef,stop:1 #68b3db)} QPushButton:disabled{color:#838383;border-color:#adb2b5;background:#f4f4f4}
QGroupBox{border:1px solid #d5dfe5;border-radius:4px;margin-top:8px;padding-top:7px} QGroupBox::title{subcontrol-origin:margin;left:9px;padding:0 3px;color:#003399}
QTabWidget::pane{border:1px solid #898c95;background:#fff;top:-1px} QTabBar::tab{border:1px solid #898c95;padding:4px 9px;margin-right:-1px;color:#000;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f2f2f2,stop:.5 #ebebeb,stop:.51 #dddddd,stop:1 #cfcfcf)} QTabBar::tab:selected{background:#fff;border-bottom-color:#fff} QTabBar::tab:hover:!selected{border-color:#3c7fb1;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #eaf6fd,stop:.51 #bee6fd,stop:1 #a7d9f5)}
QLineEdit,QAbstractSpinBox,QListWidget{background:#fff;color:#000;border:1px solid #abadb3} QLineEdit:focus{border:1px solid #3d7bad} QListWidget::item:selected{background:#cde6fb;color:#000}
QComboBox{color:#000;border:1px solid #707070;border-radius:3px;padding:2px 6px;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f2f2f2,stop:.5 #ebebeb,stop:.51 #dddddd,stop:1 #cfcfcf)} QComboBox:hover{border-color:#3c7fb1;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #eaf6fd,stop:.51 #bee6fd,stop:1 #a7d9f5)} QComboBox QAbstractItemView{background:#fff;color:#000;selection-background-color:#3399ff;selection-color:#fff}
QSlider::groove:horizontal{height:2px;border:1px solid #b0b0b0;background:#e7eaea} QSlider::handle:horizontal{width:9px;margin:-9px 0;border:1px solid #7a7a7a;border-radius:2px;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f4f4f4,stop:.5 #e6e6e6,stop:.51 #d2d2d2,stop:1 #dadada)} QSlider::handle:horizontal:hover{border-color:#3c7fb1;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #eaf6fd,stop:.51 #a9dbf7,stop:1 #c3e8fb)}
QStatusBar{background:#f1f5fb;color:#1e395b;border-top:1px solid #ccd9ea} QProgressBar{border:1px solid #b2b2b2;border-radius:3px;background:#e6e6e6} QProgressBar::chunk{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #cdffcd,stop:.5 #5be36b,stop:.51 #06b025,stop:1 #4be262)}
QScrollBar:vertical{width:16px;background:#f0f0f0} QScrollBar::handle:vertical{min-height:24px;border:1px solid #979797;border-radius:2px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #f5f5f5,stop:.5 #e9e9e9,stop:.51 #d9d9d9,stop:1 #c0c0c0)} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
"""
NOCHE = """
QToolTip{background:#2b2b33;color:#eee;border:1px solid #555} QToolBar{border:0;border-bottom:1px solid #141418;spacing:1px;padding:2px} QGroupBox{border:1px solid #44444f;border-radius:4px;margin-top:8px;padding-top:7px} QGroupBox::title{subcontrol-origin:margin;left:9px;padding:0 3px;color:#b9a5ff}
QToolButton{border:1px solid transparent;border-radius:4px;padding:3px} QToolButton:hover{background:#3b3b48} QToolButton:checked,QToolButton:pressed{background:#54449a} QMenuBar::item:selected,QMenu::item:selected{background:#54449a}
"""


def _casillas(tema):
    """Casillas y botones redondos de la época: una hoja de estilo no sabe dibujar la marca, así que va en una imagen."""
    borde, tinta, fondo = {"xp": ("#1d5281", "#21a121", "#ffffff"), "7": ("#8e8f8f", "#31347c", "#f6f6f6")}[tema]
    iconos.MIOS.parent.mkdir(exist_ok=True)
    f = iconos.MIOS.parent / f"marca_{tema}.png"
    m = QPixmap(13, 13)
    m.fill(Qt.transparent)
    p = QPainter(m)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(tinta), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(2.5, 5.8), QPointF(4.7, 8.2), QPointF(8.8, 2.8)])
    p.end()
    m.save(str(f), "PNG")
    c = "QCheckBox::indicator,QGroupBox::indicator"
    return (f"{c},QRadioButton::indicator{{width:11px;height:11px;border:1px solid {borde};background:{fondo}}} {c.replace('indicator', 'indicator:checked')}{{image:url({f.as_posix()})}} "
            f"QRadioButton::indicator{{border-radius:6px}} QRadioButton::indicator:checked{{background:qradialgradient(cx:.5,cy:.5,radius:.5,fx:.5,fy:.5,stop:0 {tinta},stop:.5 {tinta},stop:.6 {fondo},stop:1 {fondo})}}")


def _paleta(**k):
    p = QPalette()
    for n, c in k.items():
        p.setColor(getattr(QPalette, n), QColor(c))
    gris = QColor(k.get("Off", "#808080"))
    for r in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, r, gris)
    return p


def _color(p):
    return {k: v for k, v in p.items() if k != "Off"}


TEMAS = {   # estilo de Qt, hoja, letra, colores
    "98": ("Windows", "QToolTip{background:#ffffe1;color:#000;border:1px solid #000} QToolBar{border:0;border-bottom:1px solid #808080;spacing:0;padding:1px}", ("MS Sans Serif", "Microsoft Sans Serif", "Tahoma"),
           dict(Window="#c0c0c0", Button="#c0c0c0", Base="#ffffff", AlternateBase="#dfdfdf", Text="#000000", WindowText="#000000", ButtonText="#000000", Highlight="#000080", HighlightedText="#ffffff", Light="#ffffff",
                Midlight="#dfdfdf", Mid="#a0a0a0", Dark="#808080", Shadow="#000000", ToolTipBase="#ffffe1", ToolTipText="#000000", PlaceholderText="#808080")),
    "xp": ("Fusion", XP, ("Tahoma",), dict(Window="#ece9d8", Button="#ece9d8", Base="#ffffff", AlternateBase="#f5f3e9", Text="#000000", WindowText="#000000", ButtonText="#000000", Highlight="#316ac5", HighlightedText="#ffffff", Mid="#aca899", PlaceholderText="#8a887c")),
    "7": ("Fusion", SIETE, ("Segoe UI",), dict(Window="#f0f0f0", Button="#f0f0f0", Base="#ffffff", AlternateBase="#f5f8fc", Text="#000000", WindowText="#000000", ButtonText="#000000", Highlight="#3399ff", HighlightedText="#ffffff", Mid="#a0a0a0", PlaceholderText="#8a8a8a")),
    "noche": ("Fusion", NOCHE, ("Segoe UI",), dict(Window="#26262d", Button="#33333d", Base="#1c1c22", AlternateBase="#24242b", Text="#ececf2", WindowText="#ececf2", ButtonText="#ececf2", Highlight="#7c5cff", HighlightedText="#ffffff", Mid="#4a4a57",
                                                   Dark="#141418", Light="#4a4a57", PlaceholderText="#8c8c9c", ToolTipBase="#2b2b33", ToolTipText="#eeeeee", Link="#b9a5ff")),
}


def pon(cual, ventana=None):
    """Cambia toda la aplicación de golpe."""
    global actual
    app = QApplication.instance()
    if not _original:
        _original.update(estilo=app.style().name(), letra=app.font(), colores=QPalette(app.palette()))
    actual = cual if cual in NOMBRES else ""
    app.setStyleSheet("")
    if actual:
        estilo, hoja, letras, colores = TEMAS[actual]
        app.setStyle(QStyleFactory.create(estilo))
        app.setPalette(_paleta(**_color(colores)))
        hay = set(QFontDatabase.families())
        f = QFont(next((x for x in letras if x in hay), "Tahoma"))
        f.setPointSizeF(8.25 if actual in ("98", "xp") else 9)
        if actual == "98":
            f.setStyleStrategy(QFont.NoAntialias)
        app.setFont(f)
        app.setStyleSheet(hoja + (_casillas(actual) if actual in ("xp", "7") else ""))
    else:
        app.setStyle(QStyleFactory.create(_original["estilo"]))
        app.setPalette(_original["colores"])
        app.setFont(_original["letra"])
    iconos.epoca = actual
    if ventana:
        ventana.marco.pon(actual)


def lee(casa):
    try:
        d = json.loads((casa / "aspecto.json").read_text(encoding="utf-8"))
        return d["tema"] if d["tema"] in NOMBRES else ""
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def guarda(casa):
    try:
        casa.mkdir(exist_ok=True)
        (casa / "aspecto.json").write_text(json.dumps(dict(tema=actual)), encoding="utf-8")
    except OSError:
        pass


class Marco(QWidget):
    """Barra de título propia, como las de antes. Con el aspecto normal no se ve y manda la de Windows."""
    ALTO = {"98": 22, "xp": 30, "7": 30, "noche": 30}

    def __init__(self, ventana):
        super().__init__(ventana)
        self.v, self.sobre, self.pulsado, self.tema = ventana, None, None, ""
        self.setMouseTracking(True)
        self.setAccessibleName("Barra de título")
        self.hide()
        ventana.windowTitleChanged.connect(lambda _: self.update())
        ventana.installEventFilter(self)

    def pon(self, tema):
        self.tema = tema
        self.setVisible(bool(tema))
        if tema:
            self.setFixedHeight(self.ALTO[tema])
        self.recoloca()

    def recoloca(self):
        """Avisa a Windows de que el borde ha cambiado."""
        ctypes.windll.user32.SetWindowPos(wt.HWND(int(self.v.winId())), None, 0, 0, 0, 0, 0x37)

    def eventFilter(self, _, e):
        if e.type() in (QEvent.WindowActivate, QEvent.WindowDeactivate, QEvent.WindowStateChange):
            self.update()
        return False

    def botones(self):
        w, h, b = self.width(), self.height(), {}
        a, l, y, sep = {"98": (16, 14, (h - 14) // 2, 2), "xp": (21, 21, 5, 2)}.get(self.tema, (46 if self.tema == "noche" else 29, h if self.tema == "noche" else 19, 0, 0))
        x = w - (3 if self.tema == "98" else 5 if self.tema == "xp" else 6 if self.tema == "7" else 0)
        for n in ("cerrar", "agrandar", "menguar"):
            an = 45 if self.tema == "7" and n == "cerrar" else a
            x -= an
            b[n] = QRect(x, y, an, l)
            x -= sep if n != "cerrar" or self.tema != "98" else 2
        return b

    def paintEvent(self, _):
        p, w, h, viva = QPainter(self), self.width(), self.height(), self.v.isActiveWindow()
        t = self.tema
        p.setRenderHint(QPainter.Antialiasing, t != "98")
        g = QLinearGradient(0, 0, w if t == "98" else 0, 0 if t == "98" else h)
        for x, c in {"98": ((0, "#000080" if viva else "#808080"), (1, "#1084d0" if viva else "#b5b5b5")),
                     "xp": ((0, "#0a59de"), (.06, "#3f8cf3"), (.12, "#2a76ea"), (.2, "#0855dd"), (.85, "#0460f0"), (.95, "#0450d0"), (1, "#0138a5")) if viva else ((0, "#7697e7"), (.1, "#a0b8f0"), (.2, "#7a96df"), (1, "#7b99e1")),
                     "7": ((0, "#dcebfb"), (.45, "#bfd8f3"), (.46, "#a9c8ea"), (1, "#c3dbf4")) if viva else ((0, "#eef4fb"), (1, "#dbe6f2")), "noche": ((0, "#1c1c22"), (1, "#1c1c22"))}[t]:
            g.setColorAt(x, QColor(c))
        p.fillRect(self.rect(), g)
        k = 16 if t == "98" else 18
        self.v.windowIcon().paint(p, QRect(5, (h - k) // 2, k, k))
        f = QFont("Trebuchet MS" if t == "xp" else self.font().family())
        f.setPointSizeF(10 if t == "xp" else 8.25 if t == "98" else 9)
        f.setBold(t in ("98", "xp"))
        p.setFont(f)
        b = self.botones()
        q = QRect(k + 11, 0, min(r.left() for r in b.values()) - k - 16, h)
        s = p.fontMetrics().elidedText(self.v.windowTitle(), Qt.ElideRight, q.width())
        if t == "xp":
            p.setPen(QColor(10, 24, 100))
            p.drawText(q.translated(1, 1), Qt.AlignVCenter, s)
        p.setPen(QColor("#ffffff" if t in ("98", "xp") else "#d8d8e2" if t == "noche" else "#101820"))
        p.drawText(q, Qt.AlignVCenter, s)
        for n, r in b.items():
            self._boton(p, n, r)

    def _boton(self, p, n, r):
        t, sobre, abajo = self.tema, self.sobre == n, self.pulsado == n and self.sobre == n
        tinta, x = "#ffffff", QRectF(r)
        if t == "98":
            p.fillRect(r, QColor("#c0c0c0"))
            for (a, b), c in (((r.topLeft(), r.topRight()), "#ffffff"), ((r.topLeft(), r.bottomLeft()), "#ffffff"), ((r.bottomLeft(), r.bottomRight()), "#000000"), ((r.topRight(), r.bottomRight()), "#000000")):
                p.setPen(QColor({"#ffffff": "#000000", "#000000": "#ffffff"}[c] if abajo else c))
                p.drawLine(a, b)
            tinta = "#000000"
        elif t in ("xp", "7"):
            c = QColor("#d5452a" if n == "cerrar" else "#2f6fe8" if t == "xp" else "#b7cfe9")
            c = c.lighter(122) if sobre and not abajo else c.darker(125) if abajo else c
            g = QLinearGradient(0, x.top(), 0, x.bottom())
            for y, q in ((0, c.lighter(150)), (.45, c.lighter(112)), (.5, c.darker(106)), (1, c.lighter(118))):
                g.setColorAt(y, q)
            p.setPen(QPen(QColor("#ffffff") if t == "xp" else QColor(60, 80, 110, 170), 1))
            p.setBrush(g)
            p.drawRoundedRect(x.adjusted(.5, .5 if t == "xp" else -4, -.5, -.5), 3, 3)
            tinta = "#ffffff" if t == "xp" or n == "cerrar" else "#22344c"
        elif sobre:
            p.fillRect(r, QColor("#e81123" if n == "cerrar" else "#3a3a46"))
        c, k = QPointF(x.center().x(), x.center().y() + (1 if abajo and t == "98" else 0)), 3.5 if t == "98" else 4.5
        p.setPen(QPen(QColor(tinta), 1.6 if t == "98" else 2 if t != "noche" else 1.1))
        p.setBrush(Qt.NoBrush)
        if n == "cerrar":
            p.drawLine(c + QPointF(-k, -k), c + QPointF(k, k))
            p.drawLine(c + QPointF(-k, k), c + QPointF(k, -k))
        elif n == "menguar":
            p.drawLine(c + QPointF(-k, k), c + QPointF(k * .7, k))
        elif self.v.isMaximized():
            p.drawRect(QRectF(c.x() - k, c.y() - k * .3, k * 1.4, k * 1.3))
            p.drawRect(QRectF(c.x() - k * .3, c.y() - k, k * 1.4, k * 1.3))
        else:
            p.drawRect(QRectF(c.x() - k, c.y() - k, 2 * k, 2 * k))
            p.drawLine(c + QPointF(-k, -k + 1), c + QPointF(k, -k + 1))

    # --- ratón
    def en(self, q):
        return next((n for n, r in self.botones().items() if r.contains(q)), None)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.pulsado = self.en(e.position().toPoint())
            if not self.pulsado:
                self.v.windowHandle().startSystemMove()
            self.update()

    def mouseMoveEvent(self, e):
        s = self.en(e.position().toPoint())
        if s != self.sobre:
            self.sobre = s
            self.update()

    def leaveEvent(self, _):
        self.sobre = None
        self.update()

    def mouseReleaseEvent(self, e):
        n, self.pulsado = self.pulsado, None
        self.update()
        if n and n == self.en(e.position().toPoint()):
            {"cerrar": self.v.close, "menguar": self.v.showMinimized, "agrandar": self.v.showNormal if self.v.isMaximized() else self.v.showMaximized}[n]()

    def mouseDoubleClickEvent(self, e):
        if not self.en(e.position().toPoint()):
            self.v.showNormal() if self.v.isMaximized() else self.v.showMaximized()

    # --- Windows
    def nativo(self, tipo, msg):
        """Mensajes de Windows: quita su barra de título pero deja los bordes para cambiar el tamaño, y el acoplar a los lados."""
        if not self.tema or tipo != b"windows_generic_MSG":
            return None
        m = wt.MSG.from_address(int(msg))
        if m.message == 0x0083 and m.wParam:   # WM_NCCALCSIZE
            if ctypes.windll.user32.IsZoomed(wt.HWND(m.hWnd)):   # agrandada, Windows la saca un poco de la pantalla
                r, u = wt.RECT.from_address(m.lParam), ctypes.windll.user32
                bx, by = u.GetSystemMetrics(32) + u.GetSystemMetrics(92), u.GetSystemMetrics(33) + u.GetSystemMetrics(92)
                r.left, r.top, r.right, r.bottom = r.left + bx, r.top + by, r.right - bx, r.bottom - by
            return True, 0
        if m.message == 0x0084 and not self.v.isMaximized():   # WM_NCHITTEST
            r = wt.RECT()
            ctypes.windll.user32.GetWindowRect(wt.HWND(m.hWnd), ctypes.byref(r))
            x, y, b = ctypes.c_short(m.lParam & 0xffff).value, ctypes.c_short(m.lParam >> 16 & 0xffff).value, 6
            i, d, a, z = x < r.left + b, x >= r.right - b, y < r.top + b, y >= r.bottom - b
            k = 13 if a and i else 14 if a and d else 16 if z and i else 17 if z and d else 10 if i else 11 if d else 12 if a else 15 if z else 0
            if k:
                return True, k
        return None
