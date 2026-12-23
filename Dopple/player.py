"""Dopple Player: entra en tus escenas de Dopple con un personaje.   Uso:  python player.py [escena.shl] [--quien Sona]"""
import json
import math
import os
import random
import sys
import time
import wave
from pathlib import Path

if __name__ == "__main__":
    try:
        import PySide6.QtOpenGLWidgets  # noqa: F401
    except ImportError:
        import dopple
        dopple.__file__ = os.path.abspath(__file__)   # que se relance este programa, no el editor
        dopple.preparar()

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QKeySequence, QPainter, QPen, QPixmap, QShortcut, QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import (QApplication, QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

import aspecto
import caras
import catalogo as cat
import cielos
import escena
import esculpir as esc
import esculturas
import fisica
import huesos as hu
import iconos
import motor as mt
import mundos
import personajes as per
import tela
import windows as win

CASA = Path.home() / ".dopple"
G, SALTO, CORRE, ESPRINTA, FPS = 24.0, 9.4, 4.6, 7.4, 24
GESTOS = {Qt.Key_1: ("Saludar", "Feliz"), Qt.Key_2: ("Bailar", "Feliz"), Qt.Key_3: ("Decir que sí", "Feliz"), Qt.Key_4: ("Decir que no", "¬¬"), Qt.Key_5: ("Saltar", "Risa a tope"), Qt.Key_6: ("Respirar", ">:D"), Qt.Key_7: ("Respirar", "-w-")}
AYUDA = """W A S D: moverte     Mayúsculas: correr más     Espacio: saltar
Arrastrar con el ratón: girar la cámara     Rueda: acercar o alejar
E: coger lo que tengas delante, y otra vez para lanzarlo
1 a 7: gestos y caras     R: volver al último punto     M: sonido
F11: pantalla completa     Esc: menú"""


# --------------------------------------------------------------- sonidos
class Sonidos:
    """Ruiditos hechos por código. Se guardan una vez y los toca Windows."""

    def __init__(self):
        self.d, self.si, self.ultimo = CASA / "sonidos", True, 0.0

    def _onda(self, n):
        t = np.linspace(0, 1, 44100)
        s = lambda f, a, z: np.sin(2 * math.pi * np.cumsum(np.broadcast_to(f, t.shape)) / 44100) * np.clip((t - a) * 400, 0, 1) * np.exp(-np.maximum(0, t - a) * z) * (t >= a)
        r = np.random.default_rng(1).standard_normal(44100)
        x = {"salto": lambda: s(260 + 900 * t, 0, 14) * .6, "moneda": lambda: s(988, 0, 9) * .5 + s(1319, .07, 6) * .6, "golpe": lambda: s(95 - 60 * t, 0, 22) + np.convolve(r, np.ones(30) / 30, "same") * np.exp(-t * 40) * .9,
             "muelle": lambda: s(180 + 500 * t + 60 * np.sin(t * 90), 0, 6) * .7, "mal": lambda: s(420 - 380 * np.minimum(1, t * 2), 0, 5) * .7, "control": lambda: s(659, 0, 8) * .5 + s(880, .09, 7) * .5 + s(1175, .18, 6) * .5,
             "meta": lambda: sum(s(f, i * .1, 4) * .4 for i, f in enumerate((523, 659, 784, 1047, 1319)))}[n]()
        x = x[:int(44100 * {"meta": 1, "control": .8}.get(n, .5))]
        x = x * np.minimum(1, np.linspace(len(x) / 900, 0, len(x)))
        return (np.tanh(x) * 11000).astype("<i2").tobytes()

    def toca(self, n):
        if not self.si or os.name != "nt" or n == "golpe" and time.time() - self.ultimo < .3:
            return
        import winsound
        f = self.d / f"{n}.wav"
        try:
            if not f.exists():
                self.d.mkdir(parents=True, exist_ok=True)
                with wave.open(str(f), "wb") as w:
                    w.setparams((1, 2, 44100, 0, "NONE", ""))
                    w.writeframes(self._onda(n))
            winsound.PlaySound(str(f), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            self.ultimo = time.time()
        except (OSError, RuntimeError):
            self.si = False


# --------------------------------------------------------------- muñeco
class Muneco:
    """Un personaje que se mueve: mezcla los ciclos de respirar, andar, correr y saltar según lo que haga."""

    def __init__(self, n, escala=1.5):
        self.o = cat.objeto("Personaje", (0, 0, 0), (escala,) * 3, "#ffffff", nombre=n, texto=f"{n}|Parada|Normal", rugoso=.7)
        self.n, self.e, self.k = n, hu.esqueleto(n), escala
        self.ciclos = {}
        self.pierna = hu._piernas(n)[1] * escala
        cabeza = float(self.e.articulaciones(*self.e.bases["Parada"])[0][self.e.ix["head"]][1])
        self.alto = cabeza * 1.28 * escala   # sin contar orejas, cuernos ni aros
        self.r = min(.42, self.alto * .17)
        a = self.e.articulaciones(*self.e.bases["Salto" if "Salto" in self.e.bases else "Parada"])
        self.aire = a[0] + (0, float(self.e.bases["Parada"][1][1]) - float(self.e.bases.get("Salto", self.e.bases["Parada"])[1][1]), 0), a[1]
        self.fase, self.t, self.mezcla, self.gesto, self.gesto_t, self.cara, self.num = 0.0, 0.0, {}, None, 0.0, "Normal", 0
        self.ropa, self.tela, self.resto, self.antes = tela.prendas(n), None, 0.0, None   # lo que lleva suelto: falda, corbata, coletas...

    def viste(self, dt, pos, R, vel, sube):
        """La ropa, arrastrada por lo que se mueve. Devuelve los huesos que añade."""
        a = self.antes or (pos, R)
        if self.tela is None:
            self.tela = self.ropa.asienta(pos, R)
        aire = np.array([0, -1.2 * max(-6.0, min(6.0, sube)), -1.2 * min(vel, 6.0)]) / self.k   # el aire que le da al avanzar, subir y caer
        self.resto = min(self.resto + dt, 3 * tela.DT)   # siempre a pasos iguales; si el PC va justo, la ropa va más lenta y no se cuelga
        n, (x, v) = int(self.resto / tela.DT + 1e-6), self.tela
        if n:
            self.resto -= n * tela.DT
            bulto, cuanto = self.ropa.propio(pos, R), self.ropa.reparto(pos, R, None)
            for k in range(1, n + 1):
                u = k / n
                x, v = self.ropa.paso(x, v, a[0] * (1 - u) + pos * u, a[1] * (1 - u) + R * u, bulto, np.array([0, -1.0, 0]), viento=aire, cuanto=cuanto)
            self.tela, self.antes = (x, v), (pos, R)
        return self.ropa.paleta(x, pos, R)

    def ciclo(self, m):
        if m not in self.ciclos:
            c = hu.movimiento(m, self.n, FPS)
            s = hu._secuencia(self.n, json.dumps(c), c[-1]["t"], True, FPS, True)
            self.ciclos[m] = np.array([p for p, _ in s]), np.array([R for _, R in s])
        return self.ciclos[m]

    def _en(self, m, u):
        p, R = self.ciclo(m)
        f = (u % 1) * len(p)
        i, k = int(f) % len(p), f % 1
        j = (i + 1) % len(p)
        return p[i] * (1 - k) + p[j] * k, R[i] * (1 - k) + R[j] * k

    def gesticula(self, m, cara):
        self.gesto, self.gesto_t, self.cara = m, 0.0, cara if cara in per.CARAS else "Feliz"

    def anima(self, dt, vel, en_suelo, sube=0.0):
        """Un fotograma: lo deja puesto para que se dibuje."""
        self.t += dt
        self.gesto_t += dt
        if vel > .5 or not en_suelo:
            if self.gesto:
                self.gesto, self.cara = None, "Normal"
        corre = min(1.0, max(0.0, (vel - 1.6) / 1.6))
        self.fase += vel * dt / (self.pierna * (1.2 + .48 * corre) * 1.25)
        quiere = {"aire": 1.0} if not en_suelo else {"Andar": 1 - corre, "Correr": corre} if vel > .3 else {self.gesto or "Respirar": 1.0}
        if self.gesto and self.gesto != "Bailar" and self.gesto_t > hu.MOVIMIENTOS[self.gesto][1] * 2:
            self.gesto, self.cara = None, "Normal"
        k = math.exp(-dt * 13)
        for m in set(self.mezcla) | set(quiere):
            self.mezcla[m] = self.mezcla.get(m, 0) * k + quiere.get(m, 0) * (1 - k)
        self.mezcla = {m: x for m, x in self.mezcla.items() if x > .01}
        t, pos, R = sum(self.mezcla.values()) or 1, 0, 0
        for m, x in self.mezcla.items():
            a, b = self.aire if m == "aire" else self._en(m, self.fase if m in ("Andar", "Correr") else (self.gesto_t if m == self.gesto else self.t) / hu.MOVIMIENTOS[m][1])
            pos, R = pos + a * x / t, R + b * x / t
        x = R[:, :, 0] / np.maximum(np.linalg.norm(R[:, :, 0], axis=1, keepdims=True), 1e-6)
        y = R[:, :, 1] - x * (R[:, :, 1] * x).sum(1, keepdims=True)
        y /= np.maximum(np.linalg.norm(y, axis=1, keepdims=True), 1e-6)
        R = np.stack([x, y, np.cross(x, y)], 2)
        self.num += 1
        pal = self.e.paleta(pos, R)
        if self.ropa:
            pal = np.concatenate([pal, self.viste(dt, pos, R, vel, sube)])
        hu.AHORA.fijas = {self.o["id"]: dict(pal=pal, pos=pos, R=R, cara=self.cara, tel=False, ficha="~jugador", e=self.e)}


# ---------------------------------------------------------------- juego
class Juego(QOpenGLWidget):
    """El mundo en marcha, visto desde detrás del personaje."""

    def __init__(self, ventana):
        super().__init__(ventana)
        self.v, self.motor, self.cam = ventana, None, mt.Camara(dist=6.5)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.son, self.teclas, self.raton = Sonidos(), set(), None
        self.objs, self.mundo, self.yo, self.aire, self.suelo = [], None, None, None, True
        self.texturas, self.en_pausa, self.aviso, self.aviso_t = {}, True, "", 0.0
        self.reloj = QTimer(self, interval=60, timeout=self.late)   # de reserva: lo normal es ir al ritmo de la pantalla
        self.frameSwapped.connect(lambda: self.reloj.isActive() and self.late())
        self.media = 1 / 60

    def initializeGL(self):
        self.motor, self.bota = mt.Motor(), False
        QTimer.singleShot(0, self.v.listo)

    # --- cargar un mundo
    def carga(self, d, quien, fisica_si):
        """Prepara el mundo d y coloca en él al personaje."""
        self.makeCurrent()
        for n, a in d.get("imagenes", {}).items():
            mt.PROPIAS.add(n)
            self.motor.subir_textura(n, a)
        usa = {o["tex"] for o in d["objs"]} | {d["aire"]["suelo"]}
        falta = [n for n in usa if n in cat.TEXTURAS and n not in self.texturas]
        if falta:
            try:
                with np.load(CASA / "texturas.npz") as z:
                    hechas = {n: z[n] for n in falta if n in z.files}
            except (OSError, ValueError, KeyError):
                hechas = {}
            for n in falta:
                self.texturas[n] = hechas.get(n) if n in hechas else cat.TEXTURAS[n]()
                self.motor.subir_textura(n, self.texturas[n])
        for n in {o["cara"] for o in d["objs"] if o["cara"]}:
            if "cara:" + n not in self.motor.texs and n in esculturas.CARAS:
                self.motor.subir_textura("cara:" + n, esculturas.pintar_cara(n))
        c, f = d["aire"], None
        if c["cielo"]:
            f = d.get("cielos", {}).get(c["cielo"]) or escena.cielo(c["cielo"])
            self.motor.subir_textura("cielo:" + c["cielo"], np.ascontiguousarray(f["rgba"][::-1]))
        self.doneCurrent()
        self.aire, self.suelo = escena.aire(d["ambiente"], c, f), d["hay_suelo"]
        self.objs = [o for o in d["objs"] if not o["oculto"]]
        hu.AHORA.anim, hu.AHORA.f, hu.AHORA.fijas = d.get("anim") or hu.nueva(), 0.0, {}
        self.animados = any(o["claves"] for o in self.objs)
        for o in self.objs:   # los que vienen animados del editor siguen con lo suyo
            if o["claves"]:
                hu.secuencia(o, hu.AHORA.anim, hu.AHORA.anim["inercia"])
        hu.AHORA.suelta = self.animados
        self.con_fisica = fisica_si
        self.monedas = {o["id"]: o for o in self.objs if o["papel"] == "Moneda"}
        self.total, self.cogidas = len(self.monedas), set()
        solidos = [o for o in self.objs if o["papel"] != "Moneda"]
        self.mundo = fisica.Mundo(solidos, self.suelo, () if fisica_si else {o["id"] for o in solidos})
        self.yo = Muneco(quien)
        for m in ("Respirar", "Andar", "Correr"):
            self.yo.ciclo(m)
        quietas = {o["id"] for o in solidos if self.mundo.im[self.mundo.de[o["id"]][0]] == 0 and not self.mundo.movil[self.mundo.de[o["id"]][0]] and not o["claves"]}
        self.lista = [*mt.juntar([o for o in self.objs if o["id"] in quietas]), *(o for o in self.objs if o["id"] not in quietas), self.yo.o]
        s = next((o for o in self.objs if o["papel"] == "Salida"), None)
        if s:
            mn, mx = mt.limites([s])
            self.casa = np.array([(mn[0] + mx[0]) / 2, mx[1] + .02, (mn[2] + mx[2]) / 2])
        elif self.objs:   # sin salida marcada: delante de la escena, o encima si no hay suelo
            mn, mx = mt.limites(self.objs)
            self.casa = np.array([(mn[0] + mx[0]) / 2, 0.02, mx[2] + 2.5]) if self.suelo else np.array([(mn[0] + mx[0]) / 2, mx[1] + .5, (mn[2] + mx[2]) / 2])
        else:
            self.casa = np.zeros(3)
        otros = mt.limites([o for o in self.objs if o["papel"] != "Salida"] or [self.yo.o])
        d = (otros[0] + otros[1]) / 2 - self.casa   # mira hacia donde está todo
        self.mira = math.degrees(math.atan2(d[0], d[2])) if math.hypot(d[0], d[2]) > .5 else 0.0
        self.salida, self.control, self.t, self.muertes, self.gana = self.casa.copy(), None, 0.0, 0, False
        self.p, self.vel, self.en_suelo, self.base, self.ultimo_suelo, self.quiso, self.lleva, self.confeti = self.casa.copy(), np.zeros(3), False, -1, 9.0, 9.0, None, []
        self.giro, self.cam.giro, self.cam.alto = self.mira, self.mira + 180, 16
        self.mats = {}
        self.ultimo = time.perf_counter()
        self.di("¡A jugar!" + (f"  Hay {self.total} monedas." if self.total else ""))

    def di(self, t, seg=3.0):
        self.aviso, self.aviso_t = t, seg

    def pausa(self, si):
        self.en_pausa = si
        self.teclas.clear()
        if si:
            self.reloj.stop()
        else:
            self.ultimo = time.perf_counter()
            self.reloj.start()
            self.setFocus()
        self.update()

    # --- un instante
    def late(self):
        self.reloj.start()
        t = time.perf_counter()
        dt, self.ultimo = min(.05, t - self.ultimo), t
        self.media = self.media * .95 + dt * .05
        try:
            self.avanza(dt)
        except OSError as e:
            self.pausa(True)
            self.v.pausa(str(e))
        self.update()

    def avanza(self, dt):
        self.t += dt * (not self.gana)
        self.aviso_t = max(0, self.aviso_t - dt)
        if self.animados:
            a = hu.AHORA.anim
            hu.AHORA.f = (hu.AHORA.f + dt * a["fps"]) % a["largo"]
        solas = escena.animadas(self.objs, self.t_mundo())
        if self.lleva is not None and self.mundo.agarre:
            f = np.array([math.sin(math.radians(self.giro)), 0, math.cos(math.radians(self.giro))])
            self.mundo.agarre[2] = self.p + f * (self.yo.r + .75) + (0, self.yo.alto * .55, 0)
        self.mundo.avanza(dt, solas)
        for g, x in self.mundo.golpes:
            if g > 3.5 and np.linalg.norm(x - self.p) < 14:
                self.son.toca("golpe")
        n = max(1, math.ceil(dt / .009))
        for _ in range(n):
            self.anda(dt / n)
        self.toca_cosas()
        v = math.hypot(self.vel[0], self.vel[2])
        self.yo.anima(dt, v, self.ultimo_suelo < .12, float(self.vel[1]))
        o = self.yo.o
        o["pos"], o["rot"] = [float(x) for x in self.p], [0, self.giro, 0]
        giro = mt.rotacion((90, self.t_mundo() * 150 % 360, 0))
        self.mats = {**self.mundo.mats(), **solas}
        for i, m in self.monedas.items():   # las monedas giran; las cogidas ya no están
            q = np.eye(4)
            q[:3, :3] = mt.rotacion((0, self.t_mundo() * 150 % 360, 0)) @ mt.rotacion(m["rot"]) * np.array(m["tam"])
            q[:3, 3] = solas[i][:3, 3] if i in solas else np.array(m["pos"]) + (0, .08 * math.sin(self.t_mundo() * 3 + m["id"]), 0)
            self.mats[i] = q
        for c in self.confeti:
            c[1][1] -= 9 * dt
            c[0] += c[1] * dt
            c[1] *= 1 - .9 * dt
        self.confeti = [c for c in self.confeti if c[0][1] > self.p[1] - 1]
        self.camara(dt)

    def t_mundo(self):
        return self.mundo.t

    def anda(self, dt):
        """Movimiento del personaje: tres bolas, una encima de otra, que no atraviesan nada."""
        T, w, r, alto = self.teclas, self.mundo, self.yo.r, self.yo.alto
        x = (Qt.Key_D in T) - (Qt.Key_A in T)
        z = (Qt.Key_W in T or Qt.Key_Up in T) - (Qt.Key_S in T or Qt.Key_Down in T)
        a = math.radians(self.cam.giro + 180)
        d = np.array([math.sin(a) * z - math.cos(a) * x, 0, math.cos(a) * z + math.sin(a) * x])
        l = float(np.linalg.norm(d))
        if l:
            d /= l
            falta = (math.degrees(math.atan2(d[0], d[2])) - self.giro + 180) % 360 - 180
            self.giro += falta * (1 - math.exp(-14 * dt))
        rap = (ESPRINTA if Qt.Key_Shift in T else CORRE) * (l > 0)
        k = 1 - math.exp(-(12 if self.en_suelo else 5.0 if l else 7.5) * dt)
        self.vel[0] += (d[0] * rap - self.vel[0]) * k
        self.vel[2] += (d[2] * rap - self.vel[2]) * k
        self.quiso, self.ultimo_suelo = self.quiso + dt, self.ultimo_suelo + dt
        if self.quiso < .13 and self.ultimo_suelo < .11:   # se perdona pulsar un pelín antes o después
            self.vel[1], self.quiso, self.ultimo_suelo, self.en_suelo, self.base = SALTO, 9.0, 9.0, False, -1
            self.son.toca("salto")
        self.vel[1] -= G * dt * (1.0 if self.vel[1] > 0 and (Qt.Key_Space in T or self.bota) else 1.45)
        self.vel[1] = max(-28, self.vel[1])
        p = self.p + self.vel * dt
        if self.base >= 0 and self.en_suelo:   # va montado en lo que pisa
            b = self.base
            p += (w.v[b] + np.cross(w.w[b], self.p - w.x[b])) * dt * (w.movil[b] or w.im[b] > 0)
            self.giro += math.degrees(w.w[b][1]) * dt * bool(w.movil[b])
        antes, baja = self.en_suelo, 0.0
        if antes and self.vel[1] <= 0:   # se pega al suelo en las cuestas abajo
            baja = .10
            p[1] -= baja
        self.en_suelo, self.base, toca = False, -1, {}
        for vuelta in range(3):
            movido = False
            for i, y in enumerate((r, alto * .5, alto - r)):
                for hondo, no, b, o in w.choca(p + (0, y, 0), r, w.agarre[0] if w.agarre else -1):
                    if o["papel"] == "Lava":
                        if hondo > r * .3:   # rozarla no quema
                            toca[o["id"]] = o
                        continue
                    toca[o["id"]] = o
                    movido = True
                    vb = w.v[b] + np.cross(w.w[b], p - w.x[b])
                    if i == 0 and (no[1] > .5 or no[1] > .22 and (antes or self.ultimo_suelo < .2) and self.vel[1] <= 0):
                        p[1] += min(hondo / no[1], .5 * r)   # en una cuesta sube recto, sin resbalar; y los bordillos los sube solo
                        if self.vel[1] <= vb[1] + .01:
                            if self.vel[1] < -9:
                                self.son.toca("golpe")
                            self.vel[1], self.en_suelo, self.base = 0.0, True, b
                        continue
                    c = float((self.vel - vb) @ no)
                    if w.im[b] > 0 and c < 0:   # empuja lo que no pesa mucho
                        m = 1 / w.im[b]
                        j = min(1.0, 2.2 / (m + .25))
                        w.empuja(b, no * (c * j * .95) * (1, .1, 1))
                        w.w[b] += np.cross(p + (0, y, 0) - no * r - w.x[b], no * c * j) * .12 * bool(w.ii[b].any())
                        p += no * hondo * (1 - j * .8)
                    else:
                        p += no * hondo
                    if c < 0:
                        self.vel -= no * c * (1, 1 if no[1] < -.3 or c < 0 and self.vel[1] > 0 else .2, 1) * (1 - .85 * j if w.im[b] > 0 else 1)
            if not movido:
                break
        if self.suelo and p[1] <= 0:
            if self.vel[1] < -9:
                self.son.toca("golpe")
            p[1], self.vel[1], self.en_suelo, self.base = 0.0, max(0.0, self.vel[1]), True, -1
        if baja and not self.en_suelo:
            p[1] += baja
        if self.en_suelo:
            self.ultimo_suelo, self.bota = 0.0, False
        self.p = p
        for o in toca.values():
            if o["papel"] == "Lava":
                self.muere("¡Quema!")
                return
            if o["papel"] == "Trampolín" and self.en_suelo:
                self.vel[1], self.en_suelo, self.ultimo_suelo, self.base = 15.5, False, 9.0, -1
                self.bota = True
                self.son.toca("muelle")
            elif o["papel"] == "Control" and self.control != o["id"]:
                self.control = o["id"]
                mn, mx = mt.limites([o])
                self.salida = np.array([(mn[0] + mx[0]) / 2, mx[1] + .02, (mn[2] + mx[2]) / 2])
                self.son.toca("control")
                self.di("Punto de control: si te caes, vuelves aquí.")
            elif o["papel"] == "Meta" and not self.gana:
                self.gana = True
                self.son.toca("meta")
                self.yo.gesticula("Bailar", "Risa a tope")
                self.di("¡Conseguido!", 9)
                a = random.Random(3)
                self.confeti = [[self.p + (a.uniform(-1.5, 1.5), 3 + a.random(), a.uniform(-1.5, 1.5)), np.array([a.uniform(-3, 3), a.uniform(2, 7), a.uniform(-3, 3)]), a.choice(mundos.CONFITE)] for _ in range(130)]
        if self.p[1] < min(self.casa[1], self.salida[1]) - 14:
            self.muere("¡Te has caído!")

    def toca_cosas(self):
        c = self.p + (0, self.yo.alto * .5, 0)
        for i, m in list(self.monedas.items()):
            q = self.mats[i][:3, 3] if i in self.mats else np.array(m["pos"])
            d = np.abs(q - c)
            if math.hypot(d[0], d[2]) < self.yo.r + max(m["tam"]) * .6 and d[1] < self.yo.alto * .5 + max(m["tam"]) * .5:
                del self.monedas[i]
                self.cogidas.add(i)
                self.lista = [o for o in self.lista if o["id"] != i]
                self.son.toca("moneda")
                if not self.monedas:
                    self.di("¡Todas las monedas!")

    def muere(self, t):
        self.muertes += 1
        self.son.toca("mal")
        self.vuelve(t)

    def vuelve(self, t=""):
        self.suelta(0)
        self.p, self.vel, self.en_suelo, self.base, self.ultimo_suelo = self.salida.copy(), np.zeros(3), False, -1, 9.0
        self.di(t, 1.6)

    def coge(self):
        """Coge lo que haya delante; si ya lleva algo, lo lanza."""
        if self.lleva is not None:
            self.suelta(11)
            return
        w, f = self.mundo, np.array([math.sin(math.radians(self.giro)), 0, math.cos(math.radians(self.giro))])
        c = self.p + f * (self.yo.r + .5) + (0, self.yo.alto * .4, 0)
        mejor, dist = None, 1.25
        for k, (b, o, *_) in enumerate(w.piezas):
            q = w.x[b] + w.R[b] @ w.centro[k]
            d = float(np.linalg.norm(q - c)) - w.alcance[k] * .8
            if w.im[b] > 0 and d < dist and 1 / w.im[b] < 6:
                mejor, dist = o, d
        if mejor:
            b = w.de[mejor["id"]][0]
            w.coge(mejor["id"], w.x[b])
            self.lleva = b
        else:
            self.di("No tienes nada delante que puedas levantar.", 1.8)

    def suelta(self, fuerza):
        if self.lleva is None:
            return
        b, self.lleva, self.mundo.agarre = self.lleva, None, None
        if fuerza:
            a, h = math.radians(self.giro), .45
            self.mundo.v[b] = self.vel * (1, 0, 1)
            self.mundo.empuja(b, np.array([math.sin(a), h, math.cos(a)]) * fuerza)
            self.son.toca("salto")

    def camara(self, dt):
        c = self.cam
        g = (Qt.Key_Right in self.teclas) - (Qt.Key_Left in self.teclas)
        c.giro -= g * 120 * dt
        quiere = self.p + (0, self.yo.alto * .82, 0)
        k = 1 - math.exp(-dt * 18)
        c.centro = quiere if np.linalg.norm(c.centro - quiere) > 6 else c.centro + (quiere - c.centro) * (1, k * .6, 1)
        largo = self.lejos = getattr(self, "lejos", 6.5)
        c.dist = 1.0
        d = c.ojo() - c.centro
        hay = self.mundo.rayo(c.centro, d / np.linalg.norm(d), largo + .3) - .3
        self.cerca = min(hay, getattr(self, "cerca", largo) + dt * 10) if hay < largo else min(largo, getattr(self, "cerca", largo) + dt * 10)
        c.dist = max(.6, self.cerca)
        if self.suelo and c.ojo()[1] < .15:
            c.alto = max(c.alto, math.degrees(math.asin(max(-1, min(1, (.15 - c.centro[1]) / c.dist)))))

    # --- dibujo
    def paintGL(self):
        if not self.motor:
            return
        r = self.devicePixelRatioF()
        w, h = max(1, round(self.width() * r)), max(1, round(self.height() * r))
        p = QPainter(self)
        if self.yo and self.mats:
            p.beginNativePainting()
            lista = self.lista if self.cam.dist > 1.1 else [o for o in self.lista if o is not self.yo.o]
            self.motor.dibujar(lista, self.cam, self.aire, w, h, self.defaultFramebufferObject(), suelo=self.suelo, rejilla=False, mats=self.mats, dibujo=True)
            p.endNativePainting()
            p.setRenderHint(QPainter.Antialiasing)
            self.marcador(p)
        else:
            p.fillRect(self.rect(), QColor("#cfe3f5"))
        p.end()

    def cartel(self, p, t, x, y, tam=13, fondo=QColor(20, 20, 34, 165)):
        """Texto en una pastilla; x es 0 izquierda, .5 centro, 1 derecha."""
        p.setFont(QFont("Segoe UI", tam, QFont.DemiBold))
        w, h = p.fontMetrics().horizontalAdvance(t) + tam * 2.2, p.fontMetrics().height() + tam * .7
        q = QRectF(14 + (self.width() - 28 - w) * x, y, w, h)
        p.setPen(Qt.NoPen)
        p.setBrush(fondo)
        p.drawRoundedRect(q, h / 2, h / 2)
        p.setPen(QColor("#ffffff"))
        p.drawText(q, Qt.AlignCenter, t)

    def marcador(self, p):
        vp = self.cam.vp(self.width() / max(1, self.height()))
        p.setPen(Qt.NoPen)
        for x, _, c in self.confeti:
            q = vp @ np.append(x, 1)
            if q[3] > .1:
                s = 90 / q[3]
                p.setBrush(QColor(c))
                p.drawRect(QRectF((q[0] / q[3] + 1) * self.width() / 2, (1 - q[1] / q[3]) * self.height() / 2, s, s * .6))
        self.cartel(p, f"{int(self.t // 60)}:{self.t % 60:04.1f}", .5, 12)
        if self.total:
            self.cartel(p, f"Monedas  {len(self.cogidas)} / {self.total}", 0, 12)
        if self.muertes:
            self.cartel(p, f"Caídas  {self.muertes}", 1, 12)
        if self.gana:
            self.cartel(p, f"¡Meta en {int(self.t // 60)}:{self.t % 60:04.1f}!", .5, self.height() * .22, 26, QColor(214, 120, 20, 220))
        elif self.aviso_t > 0 and self.aviso:
            self.cartel(p, self.aviso, .5, self.height() * .78, 14)
        if self.t < 9 and not self.gana:
            self.cartel(p, "WASD moverte    Espacio saltar    Mayúsculas correr    E coger y lanzar    Ratón girar la cámara    Esc menú", .5, self.height() - 46, 10)

    # --- teclado y ratón
    def keyPressEvent(self, e):
        if e.isAutoRepeat() or self.en_pausa:
            return
        k = e.key()
        if k == Qt.Key_Escape:
            self.v.pausa()
        elif k == Qt.Key_Space:
            self.quiso = 0.0
        elif k == Qt.Key_E:
            self.coge()
        elif k == Qt.Key_R:
            self.vuelve()
        elif k == Qt.Key_M:
            self.son.si = not self.son.si
            self.di("Con sonido" if self.son.si else "Sin sonido", 1.5)
        elif k in GESTOS and self.en_suelo:
            self.yo.gesticula(*GESTOS[k])
        self.teclas.add(k)

    def keyReleaseEvent(self, e):
        if not e.isAutoRepeat():
            self.teclas.discard(e.key())

    def focusOutEvent(self, e):
        self.teclas.clear()
        super().focusOutEvent(e)

    def mousePressEvent(self, e):
        self.raton = e.position()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseReleaseEvent(self, e):
        if not e.buttons():
            self.raton = None
            self.unsetCursor()

    def mouseMoveEvent(self, e):
        if self.raton is not None:
            d, self.raton = e.position() - self.raton, e.position()
            self.cam.giro -= d.x() * .35
            self.cam.alto = max(-35, min(80, self.cam.alto + d.y() * .3))

    def wheelEvent(self, e):
        self.lejos = max(1.0, min(22, getattr(self, "lejos", 6.5) * .999 ** e.angleDelta().y()))


# --------------------------------------------------------------- ventana
class Player(QWidget):
    def __init__(self, archivo=None, quien=""):
        super().__init__()
        self.setWindowTitle("Dopple Player")
        self.resize(1280, 780)
        self.suyos, self.archivo, self.jugando, self.en_menu = {}, archivo, None, True
        self.juego = Juego(self)
        c = QVBoxLayout(self)
        c.setContentsMargins(0, 0, 0, 0)
        c.addWidget(self.juego)
        self.menu = QFrame(self, frameShape=QFrame.StyledPanel, autoFillBackground=True)
        v = QVBoxLayout(self.menu)
        v.setContentsMargins(20, 14, 20, 16)
        t = QLabel("Dopple Player")
        t.setStyleSheet("font-size: 25px; font-weight: 700")
        v.addWidget(t)
        self.nota = QLabel("Elige con quién juegas y en qué mundo.", wordWrap=True)
        v.addWidget(self.nota)
        f = QHBoxLayout()
        v.addLayout(f, 1)
        self.quien, self.donde = self._lista(QSize(84, 88), QSize(98, 116)), self._lista(QSize(204, 128), QSize(218, 158))
        for q, titulo, k in ((self.quien, "Personaje", 5), (self.donde, "Mundo", 4)):
            g = QVBoxLayout()
            g.addWidget(QLabel(titulo))
            g.addWidget(q, 1)
            f.addLayout(g, k)
            q.setAccessibleName(titulo)
        self.vacio = QPixmap(204, 128)
        self.vacio.fill(QColor("#e4e8ee"))
        self.vacio = QIcon(self.vacio)
        for n in per.nombres():
            if n != per.TELEFONO:
                m = QPixmap(str(per.CARPETA / "mini" / f"{n}.png"))
                self.quien.addItem(QListWidgetItem(QIcon(m) if not m.isNull() else QIcon(), n))
        for n in mundos.MUNDOS:
            self.donde.addItem(QListWidgetItem(self.vacio, n))
        hay = self.quien.findItems(quien or "Sona", Qt.MatchExactly) or [self.quien.item(0)]
        self.quien.setCurrentItem(hay[0])
        self.donde.setCurrentRow(0)
        self.donde.itemDoubleClicked.connect(lambda _: self.entra())
        self.fisica = QCheckBox("Con física: las cosas se caen y se empujan", checked=True, toolTip="Quítala si tu escena tiene cosas flotando que deben quedarse quietas. También puedes marcarlas como fijas en el editor")
        v.addWidget(self.fisica)
        f = QHBoxLayout()
        v.addLayout(f)
        b = QPushButton("Abrir un mundo mío (.shl)...")
        b.clicked.connect(lambda: self.abre())
        f.addWidget(b)
        self.otra = QPushButton("Pantalla completa")
        self.otra.clicked.connect(self.completa)
        f.addWidget(self.otra)
        f.addStretch()
        self.sigue = QPushButton("Seguir")
        self.sigue.clicked.connect(self.seguir)
        self.sigue.hide()
        f.addWidget(self.sigue)
        self.jugar = QPushButton("Jugar", default=True)
        self.jugar.clicked.connect(self.entra)
        self.jugar.setMinimumWidth(130)
        f.addWidget(self.jugar)
        a = QLabel(AYUDA)
        v.addWidget(a)
        QShortcut(QKeySequence("F11"), self, activated=self.completa)
        self.setAcceptDrops(True)

    def _lista(self, icono, celda):
        q = QListWidget(viewMode=QListWidget.IconMode, movement=QListWidget.Static, resizeMode=QListWidget.Adjust, uniformItemSizes=True, wordWrap=True)
        q.setIconSize(icono)
        q.setGridSize(celda)
        return q

    def resizeEvent(self, e):
        w, h = min(960, self.width() - 40), min(640, self.height() - 40)
        self.menu.setGeometry((self.width() - w) // 2, (self.height() - h) // 2, w, h)
        super().resizeEvent(e)

    def listo(self):
        """Con la gráfica preparada: si viene una escena del editor, se entra directamente."""
        if self.archivo:
            if self.abre(self.archivo) and self.archivo.endswith("jugar.shl"):
                self.entra()
        QTimer.singleShot(60, self.fotos)

    def fotos(self):
        """Miniaturas de los mundos, de una en una."""
        for i in range(self.donde.count()):
            it = self.donde.item(i)
            if it.data(Qt.UserRole) is None and it.text() in mundos.MUNDOS:
                it.setData(Qt.UserRole, 1)
                f = CASA / "mundos" / f"{it.text()}_{Path(mundos.__file__).stat().st_size}.png"
                im = QImage(str(f))
                if im.isNull() and self.en_menu:
                    im = self.retrato(mundos.MUNDOS[it.text()]())
                    try:
                        f.parent.mkdir(parents=True, exist_ok=True)
                        im.save(str(f), "PNG")
                    except OSError:
                        pass
                if not im.isNull():
                    it.setIcon(QIcon(QPixmap.fromImage(im)))
                QTimer.singleShot(30, self.fotos)
                return

    def retrato(self, d):
        cam = mt.Camara(giro=205, alto=22)
        s = np.array(next((o["pos"] for o in d["objs"] if o["papel"] == "Salida"), (0, 0, 0)))
        cerca = [o for o in d["objs"] if np.linalg.norm(np.array(o["pos"]) - s) < 13]   # el principio del mundo, para que se vea algo
        cam.encuadrar(*mt.limites(cerca if len(cerca) > 5 else d["objs"]), aspecto=1.6)
        cam.dist *= .72
        self.juego.makeCurrent()
        im = self.juego.motor.foto(d["objs"], cam, escena.aire(d["ambiente"], d["aire"]), 408, 256, suelo=d["hay_suelo"], rejilla=False, dibujo=True)
        self.juego.doneCurrent()
        return im

    def abre(self, ruta=None):
        ruta = ruta or QFileDialog.getOpenFileName(self, "Abrir un mundo", "", "Escena de Dopple (*.shl)")[0]
        if not ruta:
            return False
        d = escena.leer(ruta)
        if d is None:
            self.nota.setText("No he podido abrir ese archivo: no parece una escena de Dopple.")
            return False
        n = "Mi escena" if Path(ruta).name == "jugar.shl" else Path(ruta).stem
        self.suyos[n] = ruta
        it = (self.donde.findItems(n, Qt.MatchExactly) or [None])[0]
        if it is None:
            it = QListWidgetItem(self.vacio, n)
            self.donde.insertItem(0, it)
        self.donde.setCurrentItem(it)
        self.nota.setText(f"«{n}» listo. Dale a Jugar.")
        return True

    def entra(self):
        n, q = self.donde.currentItem().text(), self.quien.currentItem().text()
        self.nota.setText(f"Preparando a {q}...")
        self.nota.repaint()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            d = escena.leer(self.suyos[n]) if n in self.suyos else mundos.MUNDOS[n]()
            if d is None:
                raise OSError("ese mundo ya no se puede leer")
            fisica._calculo()
            self.juego.carga(d, q, self.fisica.isChecked())
        except (OSError, ValueError) as e:
            self.nota.setText(f"No he podido entrar: {e}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.jugando = n
        self.seguir()

    def seguir(self):
        self.menu.hide()
        self.en_menu = False
        self.juego.pausa(False)

    def pausa(self, nota=""):
        self.juego.pausa(True)
        self.en_menu = True
        self.nota.setText(nota or "En pausa. Puedes seguir, o cambiar de personaje o de mundo.")
        self.sigue.setVisible(self.jugando is not None)
        self.menu.show()
        self.jugar.setFocus()
        QTimer.singleShot(60, self.fotos)

    def completa(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.en_menu:
            self.showNormal() if self.isFullScreen() else self.jugando and self.seguir()
            return
        super().keyPressEvent(e)

    def changeEvent(self, e):
        if e.type() == e.Type.ActivationChange and not self.isActiveWindow():
            self.juego.teclas.clear()
        super().changeEvent(e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        r = e.mimeData().urls()[0].toLocalFile()
        if r.lower().endswith(".shl"):
            if not self.en_menu:
                self.pausa()
            self.abre(r)

    def closeEvent(self, e):
        self.juego.reloj.stop()
        e.accept()


def principal():
    win.identidad()
    f = QSurfaceFormat()
    f.setVersion(3, 3)
    f.setProfile(QSurfaceFormat.CoreProfile)
    QSurfaceFormat.setDefaultFormat(f)
    app = QApplication(sys.argv)
    app.setApplicationName("Dopple Player")
    CASA.mkdir(exist_ok=True)
    esc.CACHE = CASA / "esculturas"
    iconos.MIOS = CASA / "iconos"
    if aspecto.lee(CASA):
        aspecto.pon(aspecto.lee(CASA))
    app.setWindowIcon(iconos.icono("jugar"))
    caras.lee(CASA)
    a = sys.argv[1:]
    quien = a[a.index("--quien") + 1] if "--quien" in a[:-1] else ""
    v = Player(next((x for x in a if x.lower().endswith(".shl")), None), quien)
    v.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    principal()
