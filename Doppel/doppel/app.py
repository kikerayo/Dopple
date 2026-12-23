"""Ventana, panel, cámara virtual y grabación."""
import argparse
import math
import os
import queue
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS", "0")   # escribir en un control no minimiza la pantalla completa
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import cv2
import numpy as np
import pygame

from . import creador, demo, fx, piezas, rig, taller
from .editor import Editor
from .gl import Texture
from .pats import Pat
from .powers import Power, SMOKE, STAR
from .render import SCENES, Renderer
from .satis import Satis
from .solve import Body, Solver
from .grabar import Tape, Writer
from .piezas import GENIOS
from .taller import CAM, GIRO, Taller
from .track import Camera, Packet, Phone, Tracker, Video
from .vestir import Vestidor
from .vtuber import FONDOS, IMAGES, ROOM, Vtuber, wallpaper
from .winui import EW, PW, UI, Nido

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "capturas"
BONES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24), (23, 25), (25, 27), (24, 26), (26, 28), (27, 31), (28, 32)]
CREEPY = ("ERROR: CORDURA NO ENCONTRADA", "RECHAZO DEL CROMO", "ELLOS TE VEN", "MÁS CROMO", "NO ERES TÚ", "MAX-TAC EN CAMINO", "SIEMPRE TUVO RAZÓN", "0x4B41544F // FALLO")


PICKER = """
import sys, tkinter
from tkinter import filedialog
from pathlib import Path
r = tkinter.Tk(); r.withdraw(); r.attributes('-topmost', True)
d = Path.home() / 'Videos'
foto = sys.argv[1:] == ['foto']
d = Path.home() / 'Pictures' if foto else d
p = filedialog.askopenfilename(parent=r, title='Elige la foto de fondo' if foto else 'Elige el vídeo que quieres que baile', initialdir=d if d.exists() else Path.home(),
    filetypes=[('Fotos', '*.png *.jpg *.jpeg *.webp *.bmp') if foto else ('Vídeos', '*.mp4 *.mov *.mkv *.webm *.avi *.m4v *.wmv'), ('Todos', '*.*')])
sys.stdout.buffer.write(p.encode('utf8'))
"""


class Recorder:
    """Escribe a 30 fps constantes en otro hilo para no frenar el dibujo."""

    def __init__(self, size):
        OUT.mkdir(exist_ok=True)
        self.path = OUT / time.strftime("doppel-%Y%m%d-%H%M%S.mp4")
        self.size = (size[0] // 2 * 2, size[1] // 2 * 2)
        self.q, self.t0, self.n = queue.Queue(12), time.perf_counter(), 0
        self.ok, ready = False, threading.Event()
        self.th = threading.Thread(target=self.run, args=(ready,), daemon=True)
        self.th.start()
        ready.wait(5)

    def due(self):
        return int((time.perf_counter() - self.t0) * 30) + 1 - self.n

    def add(self, img, n, pcm=None, pos=None):
        try:
            self.q.put_nowait((img, n, pcm, pos))
            self.n += n
        except queue.Full:
            pass

    def run(self, ready):
        try:
            w = Writer(self.path, self.size)
            self.ok = True
        except OSError:
            return
        finally:
            ready.set()
        tape = Tape()
        try:
            while (it := self.q.get()) is not None:
                img, n, pcm, pos = it
                if (img.shape[1], img.shape[0]) != self.size:
                    img = cv2.resize(img, self.size)
                for k in range(n):
                    w.write(img, tape.cut(pcm, None if pos is None else pos + k / 30))
        except OSError:
            self.ok = False
        finally:
            w.close()

    def close(self):
        while self.th.is_alive():
            try:
                self.q.put(None, timeout=.2)
                break
            except queue.Full:
                pass
        self.th.join(20)


class App:
    def __init__(self, args):
        pygame.init()
        g = pygame.display.gl_set_attribute
        g(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
        g(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        g(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
        flags = pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE | (pygame.HIDDEN if args.test or args.dentro else 0)
        self.full = False
        try:
            pygame.display.set_mode((1280, 800), flags, vsync=-1)  # adaptativo: si un cuadro llega tarde no espera otro turno
        except pygame.error:
            pygame.display.set_mode((1280, 800), flags)
        pygame.display.set_caption("DOPPEL")
        self.args, self.vt = args, Vtuber()
        f = lambda n, s: pygame.font.Font(pygame.font.match_font(n) or None, s)
        self.F = dict(big=f("bahnschrift", 34), mid=f("bahnschrift", 17), small=f("segoeui", 14), tiny=f("bahnschrift", 12), huge=f("bahnschrift", 54))
        self.r = Renderer()
        self.snd = fx.Sound()
        self.sat = Satis(self.snd)
        self.solver, self.sande, self.psy = Solver(), fx.Sandevistan(self.snd), fx.Psychosis(self.snd)
        self.power, self.gest = Power(self.snd), fx.Gestures()
        self.clones = fx.Clones(self.snd)
        self.pat, self.rub, self.over, self.bubble, self.bubble_txt = Pat(self.snd, self.power), None, False, None, None
        self.avatars, self.body, self.who = {}, None, 0
        self.toast_tex = None
        self.fist = False
        creador.carga()
        self.ed = Editor(ROOT / "ajustes.json")
        self.vest = Vestidor(self)
        self.toast, self.toast_until, self.creep, self.creep_id = "", 0., None, -1
        self.show, self.demo = True, True
        self.yaw, self.pitch, self.dist, self.bust = 0., .06, 4.0, False
        self.c_to, self.c_d = np.array([0, .92, 0]), 4.0
        self.rec, self.world, self.fps, self.count = None, 0., 60., 0.
        self.cam_index, self.phone_t = -1, 0.
        self.loading("Esculpiendo personajes…")
        self.por_nombre(args.avatar)
        self.r.scene = args.escena
        self.tracker = None
        self.ui = UI(self)
        if args.escena == ROOM and not self.vt.restore(self.r):
            self.r.scene = 4
        if args.fuente == "demo":
            pass
        elif args.fuente == "camara":
            self.next_camera()
        elif args.fuente == "movil":
            self.use(Phone())
        else:
            self.use(Video(args.fuente))
        if getattr(args, "vtuber", False):
            self.vtuber()
        if getattr(args, "fondo", None):
            self.room(args.fondo, keep=False)
        if args.ordenes:
            self.nido = Nido(self, args.dentro)

    # ------------------------------------------------ acciones
    def say(self, text, s=2.6):
        self.toast, self.toast_until, self.toast_new = text, time.perf_counter() + s, True

    ui = nido = None

    def loading(self, text):
        """Solo al arrancar. Dibujarlo a mitad del programa tumbaba de vez en cuando el driver de AMD: para eso está ui.wait."""
        w, h = pygame.display.get_window_size()
        self.r.resize(w, h)
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        s.fill((14, 10, 30, 255))
        for f, t, y, c in (("huge", "DOPPEL", -40, (53, 224, 208)), ("mid", text, 20, (220, 215, 240))):
            i = self.F[f].render(t, True, c)
            s.blit(i, ((w - i.get_width()) // 2, h // 2 + y))
        t = self.texture(s)
        self.r.out.bind()
        self.r.rect(t, 0, 0, w, h)
        self.r.present()
        pygame.display.flip()
        pygame.event.pump()

    @staticmethod
    def texture(s, old=None):
        w, h = s.get_size()
        if old is None or (old.w, old.h) != (w, h):
            if old:
                from .gl import delete
                delete("Textures", old.id)
            old = Texture(w, h)
        old.upload(pygame.image.tobytes(s, "RGBA"))
        return old

    enviando, enviado, taller = False, None, None

    def por_nombre(self, n):
        """Número o nombre: Dopple manda el nombre, que vale también para los personajes creados."""
        n = str(n)
        self.pick(int(n) if n.isdigit() else rig.NAMES.index(n) if n in rig.NAMES else 0)

    def pick(self, i):
        self.vest.acaba()
        if self.taller:
            self.cierra_taller()
        self.who = i % len(rig.BUILDERS)
        if self.who not in self.avatars:
            self.avatars[self.who] = rig.build(self.who, lambda n, k: self.ui and self.ui.wait(f"Esculpiendo a {n}...", k))
            if self.ui:
                self.ui.wait()
        a = self.avatars[self.who]
        self.r.set_avatar(a)
        old = self.body
        self.body = Body(a)
        self.dress()
        if old:
            self.body.root = old.root
        self.pat = Pat(self.snd, self.power)
        self.power.p, self.power.shots = self.power.p[:0], []
        self.sande.ghosts = []  # las copias viejas tienen otro esqueleto

    def ponte(self, a, igual):
        """Carga en la tarjeta gráfica un personaje ya hecho. igual: conserva la postura, porque el esqueleto no cambia."""
        self.r.set_avatar(a)
        old = self.body
        if not (igual and old and old.names == a["names"]):
            self.body = Body(a)
            if old:   # que no vuelva a la postura de T: hereda la de antes
                self.body.root = old.root
                for n, k in self.body.ix.items():
                    if n in old.ix:
                        self.body.q[k] = old.q[old.ix[n]]
                    elif self.body.parent[k] >= 0:
                        self.body.q[k] = self.body.q[self.body.parent[k]]
            self.dress()
            for _ in range(24 if old else 0):
                self.body.step({}, self.body.root * (1, 0, 1), 0., 1 / 30)
            self.sande.ghosts = []
        else:
            old.a = a
            self.dress()

    # ------------------------------------------------ creador de personajes
    def crea(self, d=None):
        """Personaje nuevo. d: receta; si falta, uno básico."""
        self.vest.acaba()
        i = creador.registra(d or dict(nombre="Personaje"))
        n = rig.NAMES[i]
        self.ed.data[n] = self.ed._clean(n, creador.CREADOS[n])
        self.ed.save()
        self.pick(i)
        self.ed.open, self.ed.tab = True, "Piezas"
        self.ui.ed_key = None
        self.vest.nube((.2, .7, 1.2, 1.6))
        self.say(f"¡Hola, {n}!", 2.)

    def pieza(self, ranura, op, otra=False):
        """Le pone otra pieza al personaje creado que está en pantalla."""
        n = rig.NAMES[self.who]
        c = creador.CREADOS[n]["piezas"]
        if c[ranura] == op and not otra:
            return
        if self.vest.humo:
            self.vest.humo[0] = 0.
            self.vest.humo[1]()
            self.vest.humo = None
        if ranura != "ropa":
            self.vest.acaba()
        creador.cambia(n, ranura, op)
        self.ed.save()
        viejo = self.avatars[self.who]
        nuevo = self.esculpe()
        if ranura == "ropa":
            self.vest.camiseta(viejo, nuevo)
            return
        self.avatars[self.who] = nuevo

        def pon(i=self.who):
            if self.who == i and self.avatars.get(i) is nuevo:
                self.ponte(nuevo, True)
        if ranura in ("abajo", "zapatos"):
            self.vest.nube((.12, .45, .80) if ranura == "abajo" else (.08,), pon)
        else:
            pon()

    # ------------------------------------------------ taller
    def abre_taller(self, ranura, op=None):
        """Esculpir una pieza propia para esa ranura, o retocar una que ya es tuya."""
        self.vest.acaba()
        self.taller = Taller(self, ranura, op)
        self.t_yaw, self.t_pitch, self.t_zoom = GIRO.get(ranura, .45), .10, CAM[ranura][1]
        self.ui.ed_key, self.ed.open = None, True
        self.power.p = self.power.p[:0]

    def cierra_taller(self):
        self.taller = None
        self.ui.ed_key = None
        a, self.body = self.avatars[self.who], None
        self.ponte(a, False)

    def guarda_taller(self):
        t, n = self.taller, rig.NAMES[self.who]
        if t.mia is None:
            return self.say("Aún no hay nada esculpido", 2.)
        ran, t.nombre = t.ran, taller.limpio(t.nombre)
        base, i = t.nombre, 2
        while taller.MARCA + t.nombre in piezas.PIEZAS[ran] and taller.MARCA + t.nombre != t.viejo:   # no pisa otra pieza con el mismo nombre
            t.nombre, i = f"{base[:11]} {i}", i + 1
        try:
            op = taller.guarda(t.datos(t.foto(self.retrato())))
        except OSError:
            return self.say("No pude guardar la pieza: ¿queda sitio en el disco?", 4.)
        self.ed.data[n]["color"].pop(taller.COLOR[ran], None)
        self.avatars = {k: v for k, v in self.avatars.items() if k == self.who or creador.CREADOS.get(rig.NAMES[k], {}).get("piezas", {}).get(ran) != op}
        self.cierra_taller()
        self.pieza(ran, op, True)
        self.say(f"{t.nombre}, guardada en tus piezas", 2.5)

    def borra_pieza(self, ranura, op):
        """Quita una pieza propia del catálogo; quien la llevara se queda con la normal."""
        yo = rig.NAMES[self.who]
        for i, n in enumerate(rig.NAMES):
            if n != yo and n in creador.CREADOS and creador.CREADOS[n]["piezas"][ranura] == op:
                creador.cambia(n, ranura, piezas.BASE[ranura])
                self.avatars.pop(i, None)
        self.pieza(ranura, piezas.BASE[ranura])
        self.vest.acaba()
        taller.borra(ranura, op)
        self.ui.ed_key = None
        self.ed.save()

    def retrato(self):
        """Imagen de la pieza sola, sobre fondo liso, para su botón."""
        t, r = self.taller, self.r
        esc, partes = r.scene, r.parts
        c, d = t.vista()
        g = self.t_yaw
        r.scene = 3
        r.parts = [x for x in r.every if x[1] is t.pieza["mat"]]
        e = c + d * 1.9 * np.array([math.sin(g), .15, math.cos(g)])
        r.draw(t.quieto(), np.zeros(10, np.float32), e, c, 32, 0, 1., np.zeros(3))
        im = r.grab().copy()
        r.scene, r.parts = esc, partes
        h, w = im.shape[:2]
        k = min(h, w * 60 // 68)
        im = im[(h - k) // 2:(h + k) // 2, max(0, (w - k * 68 // 60) // 2):(w + k * 68 // 60) // 2]
        im = np.where((np.abs(im.astype(int) - (0, 255, 0)).max(2, keepdims=True) > 60), im, np.array((226, 220, 220))).astype(np.uint8)
        return im

    def rayo(self, pos):
        W, H = self.r.size
        self.taller.apunta(*self.taller.rayo(*pos, W, H, self.r.vp))

    def eventos_taller(self, e):
        """El ratón esculpe sobre la figura y gira la vista fuera de ella."""
        t = self.taller
        ctrl = pygame.key.get_mods() & pygame.KMOD_CTRL
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.ui.release()
            self.rayo(e.pos)
            if t.punto:
                t.guarda_paso()
                t.trazo, t.ultimo, t.antes = True, None, t.mia
                t.pinta(True)
                self.sat("down")
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            t.trazo = False
        elif e.type == pygame.MOUSEMOTION:
            if e.buttons[0] and t.trazo:
                t.mira = e.pos
            elif e.buttons[0] or e.buttons[2] or e.buttons[1]:
                self.t_yaw -= e.rel[0] * .008
                self.t_pitch = min(1.3, max(-.9, self.t_pitch + e.rel[1] * .006))
            else:
                t.mira = e.pos
        elif e.type == pygame.MOUSEWHEEL:
            if ctrl:
                t.r = min(.12, max(.008, t.r * 1.12 ** e.y))
            else:
                self.t_zoom = min(6., max(.5, self.t_zoom * .9 ** e.y))
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_z and ctrl:
                t.deshaz(bool(e.mod & pygame.KMOD_SHIFT))
            elif e.key == pygame.K_y and ctrl:
                t.deshaz(True)
            elif e.key == pygame.K_F11 or e.key == pygame.K_ESCAPE and self.full:
                self.fullscreen()

    def frame_taller(self, now, dt):
        t = self.taller
        if t.mira:
            (x, y), W = t.mira, self.r.size[0]
            if x < W - EW and x > (PW if self.show else 0):
                self.rayo(t.mira)
            else:
                t.punto = None
            if t.trazo and t.punto and (t.tool != "Inflar" or now - t.toca > .04):
                t.toca = now
                t.pinta()
        c = np.array([0, CAM[t.ran][0], 0.])
        eye = c + self.t_zoom * np.array([math.sin(self.t_yaw) * math.cos(self.t_pitch), math.sin(self.t_pitch), math.cos(self.t_yaw) * math.cos(self.t_pitch)])
        eye[1] = max(.05, eye[1])
        pts = None
        if t.punto:   # aro del pincel, pegado a la superficie
            p, n = t.punto
            a = np.cross(n, (0, 1, 0) if abs(n[1]) < .9 else (1, 0, 0))
            a /= np.linalg.norm(a)
            b = np.cross(n, a)
            th = np.linspace(0, 2 * np.pi, 40, endpoint=False)[:, None]
            pts = np.zeros((40, 8), np.float32)
            pts[:, :3], pts[:, 3], pts[:, 4:7] = p + n * .006 + (a * np.cos(th) + b * np.sin(th)) * t.r, .0045 + .0012 * self.t_zoom, (1., .75, .25) if t.tool != "Quitar" else (1., .25, .3)
            pts[:, 7] = .9
            if t.espejo and abs(p[0]) > t.r * .15:
                q = pts.copy()
                q[:, 0] *= -1
                pts = np.concatenate([pts, q])
        face = np.zeros(10, np.float32)
        face[7] = .5
        W = self.r.size[0]
        self.r.prop = self.r.prenda = None
        self.r.draw(t.quieto(), face, eye, c, 32, ((PW if self.show else 0) - EW) / W, now % 600, np.zeros(3), pts, wall=now)
        return Packet()

    def esculpe(self):
        a = rig.build(self.who, lambda n, k: self.ui and self.ui.wait(f"Esculpiendo a {n}...", k))
        if self.ui:
            self.ui.wait()
        return a

    def rehaz(self):
        """Tras cambiar muchas piezas a la vez: todo entra en una nube de humo."""
        self.vest.acaba()
        self.ed.save()
        nuevo = self.avatars[self.who] = self.esculpe()
        self.vest.nube((.2, .7, 1.2, 1.6), lambda i=self.who: self.who == i and self.avatars.get(i) is nuevo and self.ponte(nuevo, True))

    def sorpresa(self):
        n = rig.NAMES[self.who]
        p, c = creador.azar()
        creador.CREADOS[n]["piezas"].update(p)
        creador.zonas(n)
        self.ed.data[n]["color"] = c
        self.rehaz()

    def bautiza(self, texto):
        """Cambia el nombre del personaje creado."""
        n = rig.NAMES[self.who]
        nuevo = creador.nombre_libre(texto, n)
        if nuevo == n:
            return
        d = dict(creador.CREADOS[n], nombre=nuevo)
        self.borra_creado(d, f"Ahora se llama {nuevo}")

    def borra_creado(self, sigue=None, aviso=None):
        """Quita el personaje en pantalla. sigue: receta del que ocupa su lugar."""
        self.vest.acaba()
        i, n = self.who, rig.NAMES[self.who]
        creador.quita(n, guardar=sigue is None)
        self.ed.data.pop(n, None)
        self.avatars = {k: v for k, v in self.avatars.items() if k < i}   # los de detrás cambian de número
        if sigue:
            j = creador.registra(sigue)
            m = rig.NAMES[j]
            self.ed.data[m] = self.ed._clean(m, creador.CREADOS[m])
            self.ed.save()
            self.pick(j)
        else:
            self.ed.open = False
            self.pick(max(0, min(i, len(rig.NAMES) - 1)))
        self.ui.ed_key = None
        self.say(aviso or f"{n} se ha ido. Su archivo está en personajes/borrados", 3.)

    def a_dopple(self):
        """Prepara el personaje para Dopple en otro proceso, para no parar la ventana."""
        n, d = rig.NAMES[self.who], ROOT.parent / "Dopple" / "personajes"
        if self.enviando:
            return self.say("Espera, que ya estoy mandando uno", 2.)
        if not d.is_dir():
            return self.say("No encuentro Dopple: deja las carpetas Doppel y Dopple juntas", 4.)
        self.ed.save()
        self.say(f"Preparando a {n} para Dopple…", 4.)

        def va():
            try:
                r = subprocess.run([sys.executable, "-X", "utf8", "-m", "doppel.a_dopple", str(d), n], cwd=ROOT, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self.enviado = f"{n} ya está en Personajes, en el Estudio 3D" if r.returncode == 0 and (d / f"{n}.npz").exists() else f"No pude llevar a {n} a Dopple"
            finally:
                self.enviando = False
        self.enviando, self.enviado = True, None
        threading.Thread(target=va, daemon=True).start()

    def comparte(self):
        """Abre la carpeta con el archivo del personaje ya seleccionado."""
        self.ed.save()
        subprocess.Popen(f'explorer /select,"{creador.CARPETA / (rig.NAMES[self.who] + ".json")}"')
        self.say("Pasa ese archivo: se suelta en la ventana de Doppel y ya está", 4.)

    def dress(self):
        """Aplica al personaje lo elegido en el editor."""
        self.ed.apply(rig.NAMES[self.who], self.avatars[self.who], self.body, self.r)

    def toggle_editor(self):
        self.ed.open = not self.ed.open

    def phone_source(self):
        self.use(Phone())

    def link(self, url):
        self.use(Video(url))

    def use(self, src):
        if self.tracker is None:
            self.ui.wait("Despertando la visión...", .5)
            self.tracker = Tracker(self.args.ligero)
            self.ui.wait()
            self.tracker.look = self.vt.on
        self.demo = False
        self.mirror_for(isinstance(src, Video) and not src.net)
        self.solver.reset()
        self.tracker.set_source(src)
        self.phone = src if isinstance(src, Phone) else None
        self.say(f"Fuente: {src.name}")

    dance, choosing, chosen, moves, old_mirror, told = False, False, None, False, True, ""

    def mirror_for(self, dance):
        """Un vídeo se copia tal cual, sin espejo; al volver a la cámara se recupera el tuyo."""
        if dance and not self.dance:
            self.old_mirror, self.solver.mirror = self.solver.mirror, False
        elif self.dance and not dance:
            self.solver.mirror = self.old_mirror
        self.dance, self.told = dance, ""

    def choose(self, *what):
        """Selector de archivos en otro proceso, para no congelar la ventana."""
        if self.choosing:
            return
        self.choosing = True

        def ask():
            try:
                r = subprocess.run([sys.executable, "-X", "utf8", "-c", PICKER, *what], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self.chosen = r.stdout.decode("utf8").strip() or None
            finally:
                self.choosing = False
        threading.Thread(target=ask, daemon=True).start()

    def pause(self):
        if self.dance:
            src = self.tracker.source
            src.paused = not src.paused
            self.say("Pausa" if src.paused else "¡Sigue!", 1.2)

    def dancing(self):
        """Avisos, volumen y archivo recién elegido."""
        if self.enviado:
            self.say(self.enviado, 5.)
            self.enviado = None
        if self.chosen:
            f, self.chosen = self.chosen, None
            self.open(f)
        if self.dance:
            src = self.tracker.source
            if src.note != self.told:
                self.told = src.note
                self.say(src.note, 3)
            if src.music:
                src.music.volume(.85 if self.snd.on else 0.)

    # ------------------------------------------------ modo VTuber
    def open(self, f):
        """Un archivo soltado o elegido: las fotos van de fondo y lo demás se baila."""
        if Path(f).suffix.lower() == ".json":
            d = creador.lee(f)
            self.crea({**d, "nombre": d.get("nombre") or Path(f).stem}) if d else self.say("Ese archivo no es un personaje de Doppel", 3.)
        elif Path(f).suffix.lower() in IMAGES:
            self.room(f)
        else:
            self.use(Video(f))

    def room(self, path=None, keep=True):
        """Pone tu cuarto (o la foto que elijas) detrás del personaje."""
        if path is None and not self.r.photo and not self.vt.restore(self.r):
            return self.choose("foto")
        if path is not None:
            if not self.vt.load(self.r, path):
                return self.say("No pude abrir esa imagen", 3)
            if keep:   # el fondo que manda Dopple es solo para esta vez
                self.vt.remember()
            self.say("Fondo puesto", 1.6)
        self.r.scene = ROOM

    def desk(self):
        p = wallpaper()
        self.room(p) if p else self.say("No encontré tu fondo de Windows")

    def vtuber(self):
        v = self.vt
        v.on = not v.on
        if self.tracker:
            self.tracker.look = v.on
        if v.on:
            self.before = self.bust, self.r.scene, self.power.on
            self.bust, self.power.on = True, False
            if self.r.photo or v.restore(self.r):
                self.r.scene = ROOM
            self.say("Modo VTuber. Enseña tu teléfono a la cámara", 4)
        else:
            v.forced = False
            self.bust, self.r.scene, self.power.on = self.before
            self.say("Modo VTuber apagado", 1.5)

    def blur(self):
        self.vt.blur = not self.vt.blur
        if self.r.photo:
            self.vt.load(self.r)

    def snap(self):
        """Cuenta atrás para salir del plano y fotografiar el cuarto con la cámara."""
        if self.demo or self.dance or self.tracker is None or self.tracker.source.frame is None:
            return self.say("Primero enciende la cámara", 2.5)
        self.vt.count = 6.

    def shooting(self, dt):
        v = self.vt
        if v.count <= 0:
            return
        a, v.count = math.ceil(v.count), v.count - dt
        if v.count > 0:
            if math.ceil(v.count) != a or a == 6:
                self.say(f"Sal del plano… {math.ceil(v.count)}", 1.3)
        elif not self.demo and self.tracker and self.tracker.source.frame is not None:
            self.room(v.snap(self.tracker.source.frame, self.solver.mirror))
            self.say("Foto de tu cuarto guardada en fondos", 3)

    def phone_key(self):
        self.vt.forced = not self.vt.forced

    def next_scene(self):
        self.r.scene = (self.r.scene + 1) % (len(SCENES) if self.r.photo else ROOM)

    def use_demo(self):
        self.mirror_for(False)
        if self.tracker:
            self.tracker.set_source(None)
        self.demo, self.phone = True, None
        self.solver.reset()
        self.say("Demo: baile automático")

    phone = None

    def next_camera(self):
        self.cam_index = (self.cam_index + 1) % 5
        self.use(Camera(self.cam_index))

    def scan(self):
        """Si una cámara no abre, prueba la siguiente; si no hay ninguna, pasa a la demo."""
        src = self.tracker.source if self.tracker and not self.demo else None
        if not isinstance(src, Camera) or not src.error or src.id:
            return
        self.tries += 1
        if self.tries < 5:
            self.next_camera()
        else:
            self.tries = 0
            self.use_demo()
            self.say("No encontré ninguna cámara: conecta una o usa Móvil", 6)

    tries = 0

    def calibrate(self):
        self.count = 3.0

    def photo(self):
        OUT.mkdir(exist_ok=True)
        p = OUT / time.strftime("doppel-%Y%m%d-%H%M%S.png")
        ok, b = cv2.imencode(".png", self.r.grab())
        p.write_bytes(b.tobytes())
        self.sat("shutter")
        self.say(f"Foto guardada: capturas/{p.name}")

    def record(self):
        if self.rec:
            self.rec.close()
            self.say(f"Vídeo guardado: capturas/{self.rec.path.name}" if self.rec.ok else "La grabación se cortó por un error", 4)
            self.rec = None
        else:
            self.rec = Recorder(self.r.size)
            if not self.rec.ok:
                self.rec.close()
                self.rec = None
                self.say("No pude crear el vídeo")

    def san(self):
        self.sande.toggle()
        self.say("SANDEVISTAN" if self.sande.on else "Sandevistan apagado", 1.4)

    def mad(self):
        self.psy.toggle()
        self.say("CYBERPSICOSIS" if self.psy.on else "Bloqueador inyectado. Respira, choom.", 2)

    def satisfy(self):
        """Modo Satisfactorio: sonido en todo."""
        s = self.sat
        s.on = not (s.on and self.snd.on)
        self.snd.on = self.snd.on or s.on
        s("ding")
        self.say("Modo Satisfactorio" if s.on else "Modo Satisfactorio apagado", 1.5)

    def flag(self, obj, name, text):
        setattr(obj, name, not getattr(obj, name))
        self.say(f"{text}: {'sí' if getattr(obj, name) else 'no'}", 1.5)
        if name == "mirror":
            self.solver.reset()

    def wings(self):
        self.power.on = True
        self.flag(self.power, "wing_key", "Alas")

    def puff(self, x, z):
        r = self.body.root
        for h in (.3, .8, 1.3):
            self.power.spawn((r[0] + x, h * self.body.scale, r[2] + z), (0, .25, 0), (.86, .84, .95), .16 * self.body.scale, .8, 4, .5, SMOKE)

    def element(self):
        self.power.next_element()
        self.say(f"Elemento: {self.power.element}", 1.5)

    def on_screen(self, local):
        """Punto de la cabeza en píxeles de la ventana."""
        W, H = self.r.size
        v = self.r.vp @ np.append(self.body.at("head", local), 1)
        return (v[0] / v[3] * .5 + .5) * W, (.5 - v[1] / v[3] * .5) * H

    def covered(self, pos):
        """¿Está ese punto debajo de los controles?"""
        return self.show and pos[0] < PW or self.ed.open and pos[0] >= self.r.size[0] - EW

    def on_head(self, pos):
        if not hasattr(self.r, "vp") or self.covered(pos):
            return False
        (x, y), (_, y2) = self.on_screen((0, .13, 0)), self.on_screen((0, .30, 0))
        return math.hypot(pos[0] - x, pos[1] - y) < max(24, abs(y - y2) * 1.05)

    def fullscreen(self):
        self.full = not self.full
        self.ui.fullscreen(self.full)

    # ------------------------------------------------ eventos
    def events(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            if self.taller:
                self.eventos_taller(e)
                continue
            if e.type == pygame.DROPFILE:
                self.open(e.file)
            elif e.type == pygame.KEYDOWN:
                self.sat("key")
                k = {pygame.K_s: self.san, pygame.K_p: self.mad, pygame.K_c: self.calibrate, pygame.K_r: self.record, pygame.K_f: self.photo,
                     pygame.K_h: lambda: setattr(self, "show", not self.show), pygame.K_m: lambda: self.flag(self.solver, "mirror", "Espejo"),
                     pygame.K_b: lambda: setattr(self, "bust", not self.bust), pygame.K_e: lambda: self.flag(self.power, "on", "Energía"),
                     pygame.K_d: self.use_demo, pygame.K_TAB: lambda: self.pick(self.who + 1), pygame.K_F11: self.fullscreen, pygame.K_F2: self.crea,
                     pygame.K_SPACE: self.next_scene, pygame.K_y: self.vtuber, pygame.K_w: self.phone_key, pygame.K_n: lambda: self.flag(self.snd, "on", "Sonido"),
                     pygame.K_q: self.element, pygame.K_x: self.choose, pygame.K_a: self.satisfy, pygame.K_z: self.pause, pygame.K_t: self.toggle_editor, pygame.K_k: self.power.fire, pygame.K_g: lambda: self.flag(self.power, "shield_key", "Escudo"),
                     pygame.K_l: lambda: self.flag(self.power, "lev_key", "Levitar"),
                     pygame.K_j: self.clones.toggle, pygame.K_i: self.wings, pygame.K_v: self.power.super, pygame.K_o: self.power.meteors, pygame.K_u: self.power.quake,
                     **{(pygame.K_1 + i if i < 9 else pygame.K_0): (lambda i=i: self.pick(i)) for i in range(min(10, len(rig.NAMES)))}}.get(e.key)
                if e.key == pygame.K_ESCAPE:
                    if self.full:
                        self.fullscreen()
                    elif not (self.nido and self.nido.padre):
                        return False
                elif k:
                    k()
                self.ui.t = 0.
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                self.ui.release()
                if self.on_head(e.pos):
                    self.rub = 0.
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                self.rub = None
            elif e.type == pygame.MOUSEMOTION and e.buttons[0] and self.rub is not None:
                self.rub += e.rel[0] + e.rel[1] * .3
                self.sat.rub(math.hypot(*e.rel))
            elif e.type == pygame.MOUSEMOTION and e.buttons[0] and not self.covered(e.pos):
                self.yaw -= e.rel[0] * .008
                self.sat.turn(e.rel[0] + e.rel[1])
                self.pitch = min(1.2, max(-.05, self.pitch + e.rel[1] * .006))
            elif e.type == pygame.MOUSEWHEEL:
                self.dist = min(8, max(1.2, self.dist * .9 ** e.y))
                self.sat("tick", 14 - self.dist * 1.7, .8)
        return True

    # ------------------------------------------------ vista de la cámara
    def skeleton(self, s, pk, ox, oy, w, h, acc, synth=False):
        now = time.perf_counter()
        mir = self.solver.mirror
        mx = lambda p: (ox + float(1 - p[0] if mir else p[0]) * w, oy + float(p[1]) * h)
        if pk.pose_img is not None and (synth or now - pk.t_pose < .5):
            for a, b in BONES:
                if min(pk.pose[a, 3], pk.pose[b, 3]) > .4:
                    pygame.draw.aaline(s, acc, mx(pk.pose_img[a]), mx(pk.pose_img[b]))
            if synth:
                pygame.draw.circle(s, acc, mx(pk.pose_img[0]), 7, 1)
        if not synth:
            for d in "LR":
                if d in pk.hands_px and now - pk.t_hand[d] < .4:
                    for p in pk.hands_px[d]:
                        pygame.draw.circle(s, (255, 120, 170), mx(p), 1)
            if pk.face_px is not None and now - pk.t_face < .4:
                for p in pk.face_px[::6]:
                    s.fill((255, 255, 255), (*mx(p), 1, 1))

    # ------------------------------------------------ cuadro
    def frame(self, now, dt):
        self.shooting(dt)
        if self.taller:
            return self.frame_taller(now, dt)
        if self.demo:
            pk = demo.packet(now)
        elif self.tracker:
            with self.tracker.lock:
                pk = self.tracker.packet
        else:
            pk = Packet()
        if self.count > 0:
            a = math.ceil(self.count)
            self.count -= dt
            if self.count <= 0:
                self.solver.calibrate()
                self.say("¡Calibrado!", 1.2)
            elif math.ceil(self.count) != a or self.toast[:4] != "Mira":
                self.say(f"Mira al frente, espalda recta… {math.ceil(self.count)}", 1.2)
        q = self.solver(pk, now, dt)
        face = self.solver.face.copy()
        self.ed.act(rig.NAMES[self.who], q, face)
        self.psy.shake(q, now, dt, face)
        name, S = rig.NAMES[self.who], self.body.scale
        if name in creador.CREADOS:   # los creados reaccionan según el carácter que les hayas puesto
            name = GENIOS[creador.CREADOS[name]["genio"]]
        over = self.rub is not None or self.on_head(pygame.mouse.get_pos())
        if over != self.over:
            self.over = over
            pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if over else pygame.SYSTEM_CURSOR_ARROW)
        was = self.pat.stage
        free = (not self.dance or self.moves) and not self.vt.on  # bailando, la coreografía no dispara poderes
        self.pat.step(dt, name, self.body, self.solver.sense, self.rub, free and not self.demo)
        if rig.NAMES[self.who] == "Crush":
            if was < 2 == self.pat.stage:
                self.say("NEW GAME CRUSH UNLOCKED", 3.)
            fist = max(self.solver.curl[s] if self.solver.w["h" + s] > .5 else 0. for s in "LR")
            if fist > .75 and not self.fist:  # puño cerrado: destello en las gafas
                self.fist = True
                for m in (-1, 1):
                    self.power.spawn(self.body.at("head", (.085 * m, .155, .150)), (0, 0, 0), (.75, .95, 1.), .075 * S, .55, 1, 0., STAR)
            elif fist < .45:
                self.fist = False
        if self.rub is not None:
            self.rub = 0.
        hop = self.pat.pose(q, face, name, self.body, now)
        self.vt.step(dt, now, pk, q, self.body, self.solver)
        self.vest.paso(dt, q, self.body)
        air = self.power.lev * (.42 + .05 * math.sin(now * 1.8)) * S
        self.body.step(q, self.solver.root, self.solver.lift + hop + air, dt)
        if not self.demo and free:
            g = self.gest.step(dt, self.solver.w, self.solver.crossed, self.solver.sense["head"])
            if g == "x":
                self.san()
            elif g == "head":
                self.mad()
        self.r.prop = self.vt.draw(self.body)
        pal = self.body.palette()
        ghosts = self.sande.step(dt, pal, float(self.body.pos[0, 0]))
        if self.psy.step(dt, self.sande.on):
            self.say("DEMASIADO CROMO, CHOOM", 2.5)
        wdt = dt * self.sande.speed
        self.world += wdt
        acc = self.r.acc
        sense = dict(self.solver.sense, sure=False) if self.demo else self.solver.sense  # en la demo el escudo no salta solo
        live = {s: self.solver.w["h" + s] if free else 0. for s in "LR"}
        if not free:
            sense = Solver.sense
        pts = self.power.step(dt if self.sande.k < .05 else wdt, self.body, self.solver.curl, live, acc, sense, self.body.R[self.body.ix["chest"]][:, 2])
        clones = self.clones.step(dt, pal, S, self.puff)
        if self.psy.k > .3:  # dos sombras rojas que no siguen del todo al cuerpo
            for m in (-1, 1):
                p = pal.copy()
                p[0::3, 3] += m * (.09 + .07 * math.sin(now * 2.1 + m)) * self.psy.k
                p[2::3, 3] -= .12
                ghosts.append((p, (.95, .05, .12), .34 * self.psy.k))
        # cámara
        head = self.body.at("head", (0, .10, 0))
        to = head + (0, -.10, 0) if self.bust else np.array([self.body.root[0] * .55, .92 * (1 + (S - 1) * .80) + self.power.lev * .22, self.body.root[2] * .4])
        d = self.dist * (.42 if self.bust else 1) * (1 + max(0, S - 1) * .66 + min(0, S - 1) * .4) * (1 + .38 * self.clones.k)
        k = 1 - math.exp(-dt * 5)
        self.c_to = self.c_to + (to - self.c_to) * k
        self.c_d += (d - self.c_d) * k
        sway = .02 * math.sin(now * .37) + self.psy.k * .012 * math.sin(now * 9.1)
        yw, pt = self.yaw + sway, self.pitch - min(.16, (S - 1) * .30)  # a los gigantes se les mira desde abajo
        eye = self.c_to + self.c_d * np.array([math.sin(yw) * math.cos(pt), math.sin(pt), math.cos(yw) * math.cos(pt)])
        eye[1] = max(.06, eye[1])
        W, H = self.r.size
        shift = ((PW if self.show else 0) - (EW if self.ed.open else 0)) / W
        beat = max(0., math.cos(now * demo.BPM / 60 * 2 * math.pi)) ** 4 if self.demo else self.tracker.source.beat(now) if self.dance else 0.
        self.r.draw(pal, face, eye, self.c_to, 32 + 9 * self.sande.k * .5 + 6 * self.sande.kick, shift, self.world, self.body.root, pts,
                    beat, self.power.flash, ghosts, self.sande.k, self.psy.k,
                    min(1., self.sande.kick + self.power.kick * .5), now, S,
                    (self.body.at("chest", (0, .02, .02)), self.body.R[self.body.ix["chest"]], self.power.shield, tuple(self.power.colors(acc)[0])), clones)
        self.sat.step(self, face)
        self.talk(W)
        self.creepy(W, H)
        return pk

    def talk(self, W):
        """Bocadillo con lo que dice el personaje al acariciarlo."""
        p = self.pat
        if p.said <= 0 or not p.line or self.r.scene == 3:
            return
        if self.bubble_txt != p.line:
            self.bubble_txt = p.line
            t = self.F["mid"].render(p.line, True, (30, 20, 50))
            s = pygame.Surface((t.get_width() + 30, 46), pygame.SRCALPHA)
            pygame.draw.polygon(s, (255, 255, 255, 240), ((16, 30), (34, 30), (12, 45)))
            pygame.draw.rect(s, (255, 255, 255, 240), (0, 0, s.get_width(), 34), border_radius=15)
            s.blit(t, (15, 8))
            self.bubble = self.texture(s, self.bubble)
        x, y = self.on_screen((.19, .26, 0))
        b = self.bubble
        self.r.out.bind()
        self.r.rect(b, min(x, W - b.w - 8), max(8, y - b.h), b.w, b.h, min(1., p.said * 4))

    def creepy(self, W, H):
        """Mensajes del cromo; forman parte de la imagen y salen en las grabaciones."""
        if self.psy.k < .3 or self.r.scene == 3:
            return
        if self.creep_id != self.psy.msg:
            self.creep_id = self.psy.msg
            t = self.F["huge" if random.random() < .35 else "big"].render(random.choice(CREEPY), True, (255, 40, 60))
            s = pygame.Surface((t.get_width() + 8, t.get_height()), pygame.SRCALPHA)
            c = t.copy()
            c.fill((90, 255, 255, 110), special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(c, (7, 0))
            s.blit(t, (0, 0))
            self.creep = self.texture(s, self.creep)
            x0 = PW + 40 if self.show else 30
            self.creep_at = (random.randint(x0, max(x0 + 1, W - s.get_width() - 20)), random.choice((random.uniform(.05, .2), random.uniform(.78, .92))))
        self.r.out.bind()
        x, y = self.creep_at
        self.r.rect(self.creep, x, H * y, self.creep.w, self.creep.h, min(1., self.psy.k * 1.1))

    def run(self):
        last = time.perf_counter()
        clock = pygame.time.Clock()
        while self.events():
            now = time.perf_counter()
            dt = min(.1, now - last)
            last = now
            self.fps += (1 / max(dt, 1e-3) - self.fps) * .05
            if self.nido and not self.nido.paso():
                break
            w, h = pygame.display.get_window_size()
            if w < 64 or h < 64 or not (self.args.test or pygame.display.get_active()) or self.nido and self.nido.padre and not self.nido.se_ve():
                time.sleep(.05)
                continue
            if self.rec and (w, h) != self.r.size:
                self.record()  # el tamaño del vídeo no puede cambiar a mitad
            self.r.resize(w, h)
            self.ui.pump()
            self.scan()
            self.dancing()
            pk = self.frame(now, dt)
            if self.rec and (n := self.rec.due()) > 0:
                src = self.tracker.source if self.dance and self.snd.on else None
                self.rec.add(self.r.grab(), n, *(src.sound(now) if src else ()))
            if self.phone and now - self.phone_t > .1:
                self.phone_t = now
                img = self.r.grab()
                k = 480 / img.shape[0]
                self.phone.view = cv2.imencode(".jpg", cv2.resize(img, (int(w * k), 480)), [1, 72])[1].tobytes()
            self.r.present()
            self.ui.step(pk, now)
            if now < self.toast_until:
                if self.toast_new:
                    self.toast_new = False
                    t = self.F["mid"].render(self.toast, True, (245, 242, 255))
                    s = pygame.Surface((t.get_width() + 36, 38), pygame.SRCALPHA)
                    pygame.draw.rect(s, (14, 10, 30, 225), s.get_rect(), border_radius=19)
                    s.blit(t, (18, 10))
                    self.toast_tex = self.texture(s, self.toast_tex)
                x0, x1 = PW if self.show else 0, w - (EW if self.ed.open else 0)
                self.r.rect(self.toast_tex, x0 + (x1 - x0 - self.toast_tex.w) / 2, h - 66, self.toast_tex.w, 38, min(1, (self.toast_until - now) * 4))
            pygame.display.flip()
            clock.tick(90)
            if self.args.test and self.test(now):
                break
        if self.rec:
            self.record()
        if self.tracker:
            self.tracker.close()
        if self.nido and self.nido.padre and not self.full:
            self.nido.saca()
        self.ui.close()
        pygame.quit()

    def test(self, now):
        return False


def main():
    p = argparse.ArgumentParser(prog="Doppel", description="Avatar 3D que copia tu cuerpo")
    p.add_argument("fuente", nargs="?", default="camara", help="camara, demo, movil, un vídeo o un enlace")
    p.add_argument("--avatar", default="0", help="número o nombre")
    p.add_argument("--escena", type=int, default=0, choices=range(len(SCENES)))
    p.add_argument("--vtuber", action="store_true", help="empieza en modo VTuber")
    p.add_argument("--fondo", help="imagen que va detrás del personaje")
    p.add_argument("--ligero", action="store_true", help="modelo de cuerpo más rápido")
    p.add_argument("--test", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--dentro", type=int, help=argparse.SUPPRESS)   # ventana de Dopple donde meterse
    p.add_argument("--ordenes", action="store_true", help=argparse.SUPPRESS)
    os.chdir(ROOT)
    App(p.parse_args()).run()


if __name__ == "__main__":
    main()
