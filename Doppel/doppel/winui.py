"""Panel y editor con los controles de Windows (ttk usa el tema del sistema), dentro de la ventana 3D."""
import ctypes
import json
import math
import queue
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes as wt
from tkinter import colorchooser, messagebox, ttk

import cv2
import numpy as np
import pygame

from . import creador, piezas, rig, taller
from .editor import CHILD, EYE_TYPES, FACE, NO_BROWS, NO_EYES, OPTIONS, SWATCH, TABS, shapes, zones
from .powers import ELEMENTS
from .render import SCENES
from .rig import NO_ADULT
from .vtuber import ROOM

PW, EW = 312, 344   # anchos del panel y del editor
VIEW = (292, 164)

U = ctypes.WinDLL("user32")
U.GetWindowLongPtrW.restype = ctypes.c_ssize_t
U.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
U.SetWindowLongPtrW.restype = ctypes.c_ssize_t
U.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
U.SetParent.restype = wt.HWND
U.SetParent.argtypes = [wt.HWND, wt.HWND]
U.SetWindowPos.argtypes = [wt.HWND, wt.HWND, *[ctypes.c_int] * 4, wt.UINT]
U.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
U.IsWindow.argtypes = U.IsWindowVisible.argtypes = [wt.HWND]
U.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
U.GetFocus.restype = U.GetForegroundWindow.restype = wt.HWND
U.SetFocus.argtypes = [wt.HWND]
U.IsChild.argtypes = [wt.HWND, wt.HWND]
U.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
U.MonitorFromWindow.restype = wt.HANDLE
U.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
U.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.c_void_p]
STYLE, CHILD_WS, POPUP, CLIP = -16, 0x40000000, 0x80000000, 0x02000000


class Nido:
    """Doppel metido en la ventana de Dopple: ocupa el hueco que le dejan y atiende las órdenes que llegan por la entrada."""

    def __init__(self, app, padre):
        self.app, self.padre, self.host, self.tam, self.cola = app, padre, pygame.display.get_wm_info()["window"], None, queue.Queue()
        self.todo = {"avatar": app.por_nombre, "fondo": lambda p: app.room(p, keep=False), "vtuber": lambda v: app.vt.on == v or app.vtuber()}
        threading.Thread(target=self.oye, daemon=True).start()
        if padre:
            self.mete()

    def oye(self):
        try:
            for x in open(sys.stdin.fileno(), "rb", buffering=0, closefd=False):   # sin memoria intermedia: con ella, Python se atasca al cerrar
                self.cola.put(json.loads(x))
        except (OSError, ValueError, AttributeError):
            pass
        self.cola.put({"fin": True})   # Dopple se ha cerrado: no se queda la cámara encendida

    def mete(self):
        s = U.GetWindowLongPtrW(self.host, STYLE)
        U.SetWindowLongPtrW(self.host, STYLE, s & ~(POPUP | 0x00CF0000) | CHILD_WS | CLIP)
        U.SetParent(self.host, self.padre)
        self.tam = None
        self.cabe()
        U.ShowWindow(self.host, 5)

    def saca(self):
        """A pantalla completa sale del hueco; al volver, entra otra vez."""
        U.SetParent(self.host, None)
        s = U.GetWindowLongPtrW(self.host, STYLE)
        U.SetWindowLongPtrW(self.host, STYLE, s & ~CHILD_WS | POPUP)

    def cabe(self):
        r = wt.RECT()
        U.GetClientRect(self.padre, r)
        if self.tam != (r.right, r.bottom) and r.right > 0:
            self.tam = r.right, r.bottom
            U.SetWindowPos(self.host, None, 0, 0, r.right, r.bottom, 0x34)

    def paso(self):
        """False si hay que cerrar."""
        while not self.cola.empty():
            d = self.cola.get()
            if d.get("fin"):
                return False
            for k, v in d.items():
                if k in self.todo:
                    self.todo[k](v)
        if self.padre and not self.app.full:
            if not U.IsWindow(self.padre):
                return False
            self.cabe()
        return True

    def se_ve(self):
        return bool(U.IsWindowVisible(self.host))


class Dock:
    """Una franja de controles pegada a un lado de la ventana de pygame."""

    def __init__(self, root, host, width):
        self.w, self.at, self.on = width, None, None
        self.top = tk.Toplevel(root)
        self.top.overrideredirect(True)
        self.top.geometry(f"{width}x600-4000+0")
        self.top.update()
        self.hwnd = int(self.top.wm_frame(), 16)
        U.ShowWindow(self.hwnd, 0)
        s = U.GetWindowLongPtrW(self.hwnd, STYLE)
        U.SetWindowLongPtrW(self.hwnd, STYLE, s & ~POPUP | CHILD_WS | CLIP)
        U.SetParent(self.hwnd, host)

    def place(self, x, h, on, y=0):
        if on and self.at != (x, h):
            self.at = x, h
            self.top.geometry(f"{self.w}x{h}+{x}+{y}")
            self.top.update_idletasks()
            U.SetWindowPos(self.hwnd, None, x, y, self.w, h, 0x14)   # sin activar ni cambiar el orden
        if on != self.on:
            self.on = on
            U.ShowWindow(self.hwnd, 8 if on else 0)


def ppm(s):
    return b"P6 %d %d 255\n" % s.get_size() + pygame.image.tobytes(s, "RGB")


class UI:
    def __init__(self, app):
        self.app, self.host = app, pygame.display.get_wm_info()["window"]
        U.SetWindowLongPtrW(self.host, STYLE, U.GetWindowLongPtrW(self.host, STYLE) | CLIP)   # OpenGL no pinta encima de los controles
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.tk.eval("bind TScale <Button-1> {ttk::scale::Jump %W %x %y}")   # pulsar la barra lleva el tirador ahí
        self.todo, self.slides, self.live, self.t, self.zimg = [], {}, [], 0., {}
        self.link = self.dance = self.msg_txt = self.ed_key = None
        self.vt_on, self.front = False, True
        self.panel, self.editor = Dock(self.root, self.host, PW), Dock(self.root, self.host, EW)
        self.waiting = Dock(self.root, self.host, 300)
        f = ttk.Frame(self.waiting.top, padding=12, relief="solid", borderwidth=1)
        f.pack(fill="both", expand=True)
        self.wait_txt = ttk.Label(f)
        self.wait_txt.pack(anchor="w")
        self.wait_bar = ttk.Progressbar(f, maximum=1.)
        self.wait_bar.pack(fill="x", pady=(8, 0))
        self.noises()
        self.build()

    def noises(self):
        """Modo Satisfactorio: cada control suena al pasar por encima, al pulsarlo y al soltarlo."""
        s, bind = self.app.sat, lambda c, e, fn: self.root.bind_class(c, e, fn, add="+")
        for c in ("TButton", "TCheckbutton", "TRadiobutton"):
            bind(c, "<Enter>", lambda e: s("hover", gap=.03))
            bind(c, "<ButtonPress-1>", lambda e: s("down"))
            bind(c, "<ButtonRelease-1>", lambda e: s("up"))
        bind("TNotebook", "<<NotebookTabChanged>>", lambda e: s("page", gap=.1))
        bind("TNotebook", "<ButtonPress-1>", lambda e: s("down"))
        bind("TScale", "<Enter>", lambda e: s("hover", gap=.03))
        bind("TScale", "<ButtonPress-1>", lambda e: s("down", vol=.6))
        bind("TScale", "<ButtonRelease-1>", lambda e: s("up"))
        bind("TEntry", "<Key>", lambda e: s("key"))

    # ------------------------------------------------ piezas
    def do(self, fn):
        """Las órdenes se ejecutan en el bucle principal, no dentro de Tk."""
        return lambda *_: self.todo.append(fn)

    def group(self, parent, text):
        f = ttk.LabelFrame(parent, text=text, padding=(7, 1, 7, 5))
        f.pack(fill="x", padx=6, pady=(5, 0))
        return f

    def button(self, parent, text, fn, r=0, c=0, span=1):
        """text puede ser una función si el rótulo cambia."""
        b = ttk.Button(parent, text=text() if callable(text) else text, command=self.do(fn), takefocus=0, width=1)
        b.grid(row=r, column=c, columnspan=span, sticky="ew", padx=1, pady=1)
        for i in range(c, c + span):
            parent.columnconfigure(i, weight=1, uniform="c")
        if callable(text):
            self.live.append((b, lambda b=b: b.cget("text"), text, lambda v, b=b: b.configure(text=v)))
        return b

    def check(self, parent, text, get, fn, r=0, c=0, span=1, live=None):
        v = tk.BooleanVar(self.root, bool(get()))
        b = ttk.Checkbutton(parent, text=text, variable=v, command=self.do(fn), takefocus=0)
        b.var = v
        b.grid(row=r, column=c, columnspan=span, sticky="w", padx=1)
        for i in range(c, c + span):
            parent.columnconfigure(i, weight=1, uniform="c")
        (self.live if live is None else live).append((b, v.get, lambda: bool(get()), v.set))
        return b

    def radios(self, parent, names, get, fn, cols, r=0, live=None, images=None):
        v = tk.StringVar(self.root, get() or "")
        for i, n in enumerate(names):
            extra = dict(image=images[n], compound="left") if images else {}
            ttk.Radiobutton(parent, text=(" " if images else "") + n, value=n, variable=v, command=self.do(lambda n=n: fn(n)), takefocus=0, **extra).grid(
                row=r + i // cols, column=i % cols, sticky="w", padx=1)
        for i in range(cols):
            parent.columnconfigure(i, weight=1, uniform="c")
        (self.live if live is None else live).append((parent, v.get, lambda: get() or "", v.set))
        return v

    # ------------------------------------------------ panel
    def build(self):
        a, top = self.app, self.panel.top
        flag = lambda o, k, t: lambda: a.flag(o, k, t)
        self.view = tk.PhotoImage(master=self.root, width=VIEW[0], height=VIEW[1])
        tk.Label(top, image=self.view, bd=1, relief="sunken").pack(pady=(7, 3))
        f = ttk.Frame(top)
        f.pack(fill="x", padx=9)
        for n, k in (("Cuerpo", "body"), ("Cara", "face"), ("Izq.", "hL"), ("Der.", "hR")):
            q = ttk.Label(f, text=n)
            q.pack(side="left", padx=(0, 9))
            self.live.append((q, lambda q=q: q.instate(["disabled"]), lambda k=k: a.solver.w[k] <= .5, lambda v, q=q: q.state(["disabled" if v else "!disabled"])))
        self.det = ttk.Label(f)
        self.det.pack(side="right")
        # avisos, dirección del móvil y enlace: solo salen cuando hacen falta
        self.slot = ttk.Frame(top)
        self.slot.pack(fill="x", padx=9)
        self.msg = ttk.Label(self.slot, wraplength=PW - 20)
        self.url = ttk.Entry(self.slot)
        self.ask = ttk.Frame(self.slot)
        ttk.Label(self.ask, text="Enlace o ruta:").pack(side="left")
        ttk.Button(self.ask, text="Abrir", width=7, command=self.do(self.go), takefocus=0).pack(side="right")
        self.entry = ttk.Entry(self.ask)
        self.entry.pack(side="left", fill="x", expand=True, padx=4)
        self.entry.bind("<Return>", self.do(self.go))
        self.entry.bind("<Escape>", self.do(self.close_link))

        # abajo, siempre a la vista
        bar = ttk.Frame(top)
        bar.pack(side="bottom", fill="x")
        ttk.Separator(bar).pack(fill="x")
        ttk.Label(bar, text="H oculta el panel · F11 pantalla completa").pack(side="left", padx=6, pady=2)
        self.fps = ttk.Label(bar)
        self.fps.pack(side="right", padx=6)
        g = ttk.Frame(top, padding=(6, 4, 6, 6))
        g.pack(side="bottom", fill="x")
        c = ttk.Frame(g)
        c.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.check(c, "Espejo", lambda: a.solver.mirror, flag(a.solver, "mirror", "Espejo"))
        self.check(c, "Primer plano", lambda: a.bust, lambda: setattr(a, "bust", not a.bust), 0, 1)
        self.check(c, "Sonido", lambda: a.snd.on, flag(a.snd, "on", "Sonido"), 0, 2)
        self.check(c, "Modo Satisfactorio: todo suena (A)", lambda: a.sat.on and a.snd.on, a.satisfy, 1, 0, 3)
        self.button(g, lambda: "Cerrar el editor (T)" if a.ed.open else "Editor de personaje (T)", a.toggle_editor, 1, 0, 3)
        self.button(g, "Calibrar (C)", a.calibrate, 2, 0)
        self.button(g, "Foto (F)", a.photo, 2, 1)
        self.button(g, lambda: "Parar (R)" if a.rec else "Grabar (R)", a.record, 2, 2)

        self.nb = ttk.Notebook(top, takefocus=0)
        self.nb.pack(fill="both", expand=True, padx=6, pady=(6, 0))
        main, pw_tab, vt_tab = (ttk.Frame(self.nb) for _ in range(3))
        for q, t in ((main, "Avatar"), (pw_tab, "Poderes"), (vt_tab, "VTuber")):
            self.nb.add(q, text=t)

        g = self.group(main, "Fuente")
        self.radios(g, ("Cámara", "Móvil", "Enlace", "Demo"), self.source, self.pick_source, 4)
        self.b_dance = ttk.Frame(g)
        self.b_dance.grid(row=1, column=0, columnspan=4, sticky="ew")
        self.button(self.b_dance, "Bailar un vídeo... (X)", a.choose)
        self.b_moves = ttk.Frame(g)
        self.button(self.b_moves, "Otro (X)", a.choose)
        self.button(self.b_moves, lambda: "Seguir (Z)" if a.dance and a.tracker.source.paused else "Pausa (Z)", a.pause, 0, 1)
        self.check(self.b_moves, "Gestos", lambda: a.moves, flag(a, "moves", "Poderes con gestos"), 0, 2)
        g = self.group(main, "Personaje")
        self.radios(g, rig.NAMES[:rig.FIJOS], lambda: rig.NAMES[a.who] if a.who < rig.FIJOS else "", lambda n: a.pick(rig.NAMES.index(n)), 3)
        self.mios = ttk.Combobox(g, state="readonly", width=1, takefocus=0)
        self.mios.grid(row=9, column=0, columnspan=2, sticky="ew", padx=1, pady=(3, 1))
        self.mios.bind("<<ComboboxSelected>>", self.do(lambda: self.mios.get() in rig.NAMES and a.pick(rig.NAMES.index(self.mios.get()))))
        self.button(g, "Crear (F2)", a.crea, 9, 2)
        self.radios(self.group(main, "Escenario"), SCENES[:ROOM], lambda: SCENES[a.r.scene], lambda n: setattr(a.r, "scene", SCENES.index(n)), 3)

        p = a.power
        g = self.group(pw_tab, "Elemento (Q)")
        self.radios(g, list(ELEMENTS), lambda: p.element, lambda n: setattr(p, "element", n), 4)
        g = self.group(pw_tab, "Lanzar")
        for i, (t, fn) in enumerate((("Cañón (K)", p.fire), ("Superaura (V)", p.super), ("Meteoritos (O)", p.meteors), ("Golpe sísmico (U)", p.quake))):
            self.button(g, t, fn, i // 2, i % 2)
        g = self.group(pw_tab, "Activos")
        for i, (t, get, fn) in enumerate((("Energía (E)", lambda: p.on, flag(p, "on", "Energía")), ("Escudo (G)", lambda: p.shield_key, flag(p, "shield_key", "Escudo")),
                                          ("Levitar (L)", lambda: p.lev_key, flag(p, "lev_key", "Levitar")), ("Alas (I)", lambda: p.wing_key, a.wings),
                                          ("Clones (J)", lambda: a.clones.on, a.clones.toggle))):
            self.check(g, t, get, fn, i // 2, i % 2)
        g = self.group(pw_tab, "Cromo")
        self.check(g, "Sandevistan (S)", lambda: a.sande.on, a.san)
        self.check(g, "CyberPSICOSIS (P)", lambda: a.psy.on, a.mad, 0, 1)
        ttk.Label(g, text="Cordura").grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.sanity = ttk.Progressbar(g, maximum=100, value=100)
        self.sanity.grid(row=2, column=0, columnspan=2, sticky="ew")

        v = a.vt
        g = self.group(vt_tab, "Modo VTuber")
        self.check(g, "Encendido (Y)", lambda: v.on, a.vtuber)
        self.check(g, "Sacar el iPhone (W)", lambda: v.forced or v.p > .5, a.phone_key, 0, 1)
        self.see = ttk.Label(g, wraplength=PW - 50)
        self.see.grid(row=1, column=0, columnspan=2, sticky="w")
        g = self.group(vt_tab, "Fondo")
        self.button(g, "Mi cuarto", a.room, 0, 0)
        self.button(g, "Elegir foto...", lambda: a.choose("foto"), 0, 1)
        self.button(g, lambda: f"Foto en {math.ceil(v.count)}..." if v.count > 0 else "Hacer foto", a.snap, 1, 0)
        self.button(g, "Fondo de Windows", a.desk, 1, 1)
        self.check(g, "Desenfocar fondo", lambda: v.blur, a.blur, 2, 0, 2)

    def source(self):
        a = self.app
        if self.link:
            return "Enlace"
        if a.demo:
            return "Demo"
        k = type(a.tracker.source).__name__ if a.tracker else ""
        return {"Camera": "Cámara", "Phone": "Móvil", "Video": "" if a.dance else "Enlace"}.get(k, "")

    def pick_source(self, n):
        a = self.app
        if n == "Enlace":
            self.link = True
            self.ask.pack(fill="x", pady=(3, 0))
            self.entry.delete(0, "end")
            self.entry.focus_force()
            return
        self.close_link()
        if n == "Móvil":
            a.phone_source()
        else:
            a.next_camera() if n == "Cámara" else a.use_demo()

    def close_link(self):
        self.link = None
        self.ask.pack_forget()
        self.shrink()
        self.release()

    def shrink(self):
        if not self.slot.pack_slaves():
            self.slot.configure(height=1)   # Tk no encoge solo un marco vacío

    def go(self):
        url = self.entry.get().strip().strip('"')
        self.close_link()
        if url:
            self.app.link(url)

    def fullscreen(self, on):
        """Ventana sin bordes que ocupa el monitor: la pantalla completa exclusiva no se lleva bien con los controles."""
        frame = 0x00CF0000   # título, bordes y botones
        nido = self.app.nido if self.app.nido and self.app.nido.padre else None
        if nido and not on:
            U.SetWindowPos(self.host, -2, 0, 0, 0, 0, 0x13)
            nido.mete()
            return self.release()
        if nido:
            info = (ctypes.c_long * 10)(40)
            U.GetMonitorInfoW(U.MonitorFromWindow(self.host, 2), info)
            nido.saca()
            x, y, x2, y2 = info[1:5]
            U.SetWindowPos(self.host, -1, x, y, x2 - x, y2 - y + 1, 0x60)
            U.ShowWindow(self.host, 5)
            self.front = True
            U.SetForegroundWindow(wt.HWND(self.host))
            return self.release()
        s = U.GetWindowLongPtrW(self.host, STYLE)
        if on:
            self.old, self.front = wt.RECT(), True
            self.zoomed = U.IsZoomed(wt.HWND(self.host))
            if self.zoomed:
                U.ShowWindow(self.host, 9)
                s = U.GetWindowLongPtrW(self.host, STYLE)
            U.GetWindowRect(self.host, self.old)
            info = (ctypes.c_long * 10)(40)
            U.GetMonitorInfoW(U.MonitorFromWindow(self.host, 2), info)
            U.SetWindowLongPtrW(self.host, STYLE, s & ~frame)
            x, y, x2, y2 = info[1:5]
            y2 += 1   # si mide justo lo que el monitor, el driver la trata como exclusiva y no refresca
        else:
            U.SetWindowLongPtrW(self.host, STYLE, s | frame)
            x, y, x2, y2 = self.old.left, self.old.top, self.old.right, self.old.bottom
        U.SetWindowPos(self.host, -1 if on else -2, x, y, x2 - x, y2 - y, 0x20)   # por delante de la barra de tareas
        if not on and self.zoomed:
            U.ShowWindow(self.host, 3)

    def wait(self, text=None, k=0.):
        """Aviso con barra mientras el programa está ocupado. Sin texto, se quita."""
        if text:
            w, h = pygame.display.get_window_size()
            self.wait_txt.configure(text=text)
            self.wait_bar.configure(value=k)
            self.waiting.at = None
            self.waiting.place((w - 300) // 2, 74, True, h // 2 - 37)
            self.waiting.top.update()
        else:
            self.waiting.place(0, 0, False)

    def release(self):
        """Devuelve el teclado a la ventana 3D, para que sigan los atajos."""
        U.SetFocus(self.host)

    # ------------------------------------------------ editor
    def build_editor(self, name):
        a, ed, top = self.app, self.app.ed, self.editor.top
        for q in top.winfo_children():
            q.destroy()
        self.elive, self.scales, self.name = [], [], name
        d = ed.data[name]

        def change(fn):
            def run(*_):
                fn(*_)
                ed.save()
                a.dress()
            return run
        if name in creador.CREADOS:
            f = ttk.Frame(top)
            f.pack(fill="x", padx=9, pady=(7, 3))
            ttk.Label(f, text="Se llama").pack(side="left")
            e = self.apodo = ttk.Entry(f)
            e.insert(0, name)
            e.pack(side="left", fill="x", expand=True, padx=(5, 3))
            ok = self.do(lambda: a.bautiza(e.get()) if e.winfo_exists() else None)
            e.bind("<Return>", ok)
            ttk.Button(f, text="Cambiar", width=8, takefocus=0, command=ok).pack(side="left")
        else:
            ttk.Label(top, text=f"Editor de {name}").pack(anchor="w", padx=9, pady=(7, 3))
        g = ttk.Frame(top, padding=(6, 4, 6, 6))
        g.pack(side="bottom", fill="x")
        n = len(self.live)
        def vacia():
            creador.CREADOS[name]["piezas"].update(piezas.BASE)
            creador.zonas(name)
            a.rehaz()
        self.button(g, "Al azar", lambda: a.sorpresa() if ed.tab == "Piezas" else change(lambda: ed.shuffle(name))(), 0, 0)
        self.button(g, "Quitar cambios", lambda: vacia() if ed.tab == "Piezas" else change(lambda: ed.reset(name))(), 0, 1)
        self.button(g, "Cerrar (T)", a.toggle_editor, 0, 2)
        del self.live[n:]
        mio = name in creador.CREADOS
        tabs = ("Piezas",) + TABS if mio else TABS
        if ed.tab not in tabs:
            ed.tab = tabs[0]
        nb = self.enb = ttk.Notebook(top, takefocus=0)
        nb.pack(fill="both", expand=True, padx=6)
        tab = {t: ttk.Frame(nb) for t in tabs}
        for t, q in tab.items():
            nb.add(q, text=t)
        nb.select(tab[ed.tab])
        nb.bind("<<NotebookTabChanged>>", lambda e: setattr(ed, "tab", tabs[nb.index("current")]))

        def slider(parent, r, text, kind, i, get, show, strip=False):
            """get da la posición 0-1; show, el valor escrito."""
            ttk.Label(parent, text=text).grid(row=r, column=0, sticky="w")
            s = ttk.Scale(parent, from_=0, to=1, value=get(), takefocus=0, command=lambda v: self.slides.__setitem__((kind, i), float(v)))
            s.grid(row=r, column=1, sticky="ew", padx=4, pady=1)
            s.bind("<ButtonRelease-1>", self.do(ed.save), add="+")
            q = ttk.Label(parent, text=show(), width=5, anchor="e")
            q.grid(row=r, column=2, sticky="e")
            parent.columnconfigure(1, weight=1)
            self.scales.append((s, get, q, show))
            if strip:
                im = tk.PhotoImage(master=self.root, width=150, height=8)
                tk.Label(parent, image=im, bd=0).grid(row=r + 1, column=1, sticky="ew", padx=4)
                return im

        if mio:
            self.catalogo(tab["Piezas"], name)
            q = self.group(tab["Cuerpo"], "Carácter: cómo reacciona a las caricias")

            def genio(n):
                creador.CREADOS[name]["genio"] = n
                ed.save()
            self.radios(q, list(piezas.GENIOS), lambda: creador.CREADOS[name]["genio"] if name in creador.CREADOS else "", genio, 3, live=self.elive)
        q = self.group(tab["Cuerpo"], "Proporciones")
        if name not in NO_ADULT:
            f = ttk.Frame(q)
            f.grid(row=0, column=0, columnspan=3, sticky="w")
            self.check(f, "Versión adulta", lambda: ed.data[name].get("adulto", False), change(lambda: ed.data[name].__setitem__("adulto", not ed.data[name].get("adulto", False))), live=self.elive)
        for r, (i, (k, text, lo, hi)) in enumerate(shapes(name), 1):
            val = lambda k=k: d["forma"].get(k, 1.)
            slider(q, r, text.split(":")[0], "forma", i, lambda val=val, lo=lo, hi=hi: (val() - lo) / (hi - lo), lambda val=val: f"{val() * 100:.0f}%")

        feats = {x[0]: (i, x) for i, x in enumerate(FACE)}

        def feature(parent, r, k):
            i, (_, text, lo, hi, std) = feats[k]
            val = lambda: d["rasgos"].get(k, std)
            slider(parent, r, text, "rasgos", i, lambda: (val() - lo) / (hi - lo), lambda: f"{val() * 100:+.0f}" if std == 0 else f"{val() * 100:.0f}%")

        def option(parent, key, names, get, cols):
            f = ttk.Frame(parent)
            f.grid(row=0, column=0, columnspan=3, sticky="ew")
            self.radios(f, names, get, lambda n: change(lambda: d["rasgos"].__setitem__(key, n))(), cols, live=self.elive)
        cara = tab["Cara"]
        if name not in NO_EYES:
            own = "Sona" if name in CHILD else "Original"   # los originales de Sona y Katie ya son los de tipo Sona
            names = [n for n in EYE_TYPES if name not in CHILD or n != "Original"]
            option(self.group(cara, "Tipo de ojos"), "tipo", names, lambda: own if d["rasgos"].get("tipo", own) == "Original" else d["rasgos"].get("tipo", own), len(names))
        for title, key, force in (("Expresión base", "gesto", "gesto_k"), ("Postura", "pose", "pose_k")):
            g = self.group(cara, title)
            option(g, key, list(OPTIONS[key]), lambda key=key: d["rasgos"].get(key, "Natural"), 3)
            feature(g, 1, force)
        g = self.group(cara, "Rasgos")
        for r, k in enumerate(("ojos", "redondos", "separa", "giro") + (() if name in NO_BROWS else ("ceja_y", "ceja_a", "ceja_g"))):
            feature(g, r, k)

        zs = list(zones(name))
        if ed.zone not in zs:
            ed.zone = zs[0]
        self.zimg = {z: tk.PhotoImage(master=self.root, width=13, height=13) for z in zs}
        self.zcol = {}
        if mio and "Piel" in zs:
            f = self.group(tab["Color"], "Tono de piel")
            self.pieles = []
            for c in piezas.TONOS:
                im = tk.PhotoImage(master=self.root, width=17, height=17)
                im.put("#" + c, to=(0, 0, 17, 17))
                self.pieles.append(im)
                ttk.Button(f, image=im, style="Toolbutton", takefocus=0, command=self.do(change(lambda c=c: ed.swatch(name, c, "Piel")))).pack(side="left", expand=True)
        self.radios(self.group(tab["Color"], "Zona"), zs, lambda: ed.zone, lambda z: setattr(ed, "zone", z), 3, live=self.elive, images=self.zimg)
        g = self.group(tab["Color"], "Color")
        cur = lambda i: ed.current(name, ed.zone)[i]
        self.strips = [slider(g, i * 2, t, "hsv", i, lambda i=i: cur(i), lambda i=i, m=m, u=u: f"{cur(i) * m:.0f}{u}", True)
                       for i, (t, m, u) in enumerate((("Tono", 360, "°"), ("Intensidad", 100, "%"), ("Brillo", 100, "%")))]
        self.strip_key = None
        f = ttk.Frame(g)
        f.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self.sw = []
        for i, c in enumerate(SWATCH):
            im = tk.PhotoImage(master=self.root, width=17, height=17)
            im.put("#" + c, to=(0, 0, 17, 17))
            self.sw.append(im)
            ttk.Button(f, image=im, style="Toolbutton", takefocus=0, command=self.do(change(lambda c=c: ed.swatch(name, c)))).pack(side="left", expand=True)

    # ------------------------------------------------ creador
    def catalogo(self, top, name):
        """Las piezas, con su dibujo. Arriba se elige la parte del cuerpo."""
        a, nombres = self.app, dict(piezas.RANURAS)
        style = ttk.Style(self.root)
        style.configure("Mini.Toolbutton", font=("Segoe UI", 8), padding=1)
        f = ttk.Frame(top)
        f.pack(fill="x", padx=6, pady=(5, 2))
        v = tk.StringVar(self.root, nombres[self.ranura])
        for i, (k, t) in enumerate(piezas.RANURAS):
            ttk.Radiobutton(f, text=t, value=t, variable=v, style="Toolbutton", takefocus=0, command=self.do(lambda k=k: self.ver(k))).grid(row=i // 5, column=i % 5, sticky="ew")
        for i in range(5):
            f.columnconfigure(i, weight=1, uniform="r")
        ttk.Separator(top).pack(fill="x", padx=6)
        self.elive.append((f, v.get, lambda: nombres[self.ranura], v.set))
        self.rejilla = ttk.Frame(top)
        self.rejilla.pack(fill="both", expand=True, padx=5, pady=3)
        g = ttk.Frame(top)
        g.pack(side="bottom", fill="x", padx=6, pady=(0, 4))
        n = len(self.live)
        self.button(g, "Llevar a Dopple", a.a_dopple, 0, 0)
        self.button(g, "Compartir", a.comparte, 0, 1)
        self.button(g, "Borrar", self.despedida, 0, 2)
        del self.live[n:]
        self.pag = 0
        self.tiles(name)

    ranura, pag, dibujos = "pelo", 0, {}

    def ver(self, k):
        self.ranura, self.pag = k, 0
        self.tiles(self.name)

    def dibujo(self, op):
        k = self.ranura, op, getattr(piezas.PIEZAS[self.ranura][op], "mia", {}).get("mini", "")[:80]
        if k not in self.dibujos:
            try:
                mini = k[2] and piezas.PIEZAS[self.ranura][op].mia["mini"]
                self.dibujos[k] = tk.PhotoImage(master=self.root, data=mini) if mini else tk.PhotoImage(master=self.root, file=str(creador.MINI / f"{creador.clave(self.ranura, op)}.png"))
            except (tk.TclError, OSError):
                self.dibujos[k] = tk.PhotoImage(master=self.root, width=68, height=60)
        return self.dibujos[k]

    def tiles(self, name):
        """Rejilla de botones de la ranura elegida. Con muchas piezas propias, se pasa de página."""
        a, top, ran = self.app, self.rejilla, self.ranura
        for q in top.winfo_children():
            q.destroy()
        if hasattr(self, "vtile"):
            self.elive[:] = [x for x in self.elive if x[0] is not self.vtile]
        puesta = lambda: creador.CREADOS[name]["piezas"][self.ranura] if name in creador.CREADOS else ""
        ops, por = list(piezas.PIEZAS[ran]), 16 if self.app.r.size[1] >= 780 else 12
        pags = (len(ops) + por - 1) // por
        self.pag %= pags
        f = self.vtile = ttk.Frame(top)
        f.pack(fill="x")
        v = tk.StringVar(self.root, puesta())
        for i, op in enumerate(ops[self.pag * por:(self.pag + 1) * por]):
            ttk.Radiobutton(f, text=op.removeprefix(taller.MARCA), image=self.dibujo(op), compound="top", value=op, variable=v, style="Mini.Toolbutton", takefocus=0, command=self.do(lambda op=op: a.pieza(ran, op))).grid(row=i // 4, column=i % 4, sticky="nsew", padx=1, pady=1)
        for i in range(4):
            f.columnconfigure(i, weight=1, uniform="t")
        self.elive.append((f, v.get, puesta, v.set))
        g = ttk.Frame(top)
        g.pack(fill="x", pady=(3, 0))
        n, r = len(self.live), 0
        if pags > 1:
            self.button(g, f"Más piezas ({self.pag + 1} de {pags})", lambda: (setattr(self, "pag", self.pag + 1), self.tiles(name)), 0, 0, 2)
            r = 1
        if ran in taller.ZONA:
            self.button(g, "Esculpir una pieza mía...", lambda: a.abre_taller(ran), r, 0, 2)
            mia = lambda: hasattr(piezas.PIEZAS[ran].get(puesta()), "mia")
            b1, b2 = self.button(g, "Retocar la mía", lambda: a.abre_taller(ran, puesta()), r + 1, 0), self.button(g, "Borrar la mía", lambda: self.tira(ran, puesta()), r + 1, 1)
            for b in (b1, b2):   # solo sirven con una pieza propia puesta
                self.elive.append((f, lambda b=b: not b.instate(["disabled"]), mia, lambda x, b=b: b.state(["!disabled" if x else "disabled"])))
        del self.live[n:]

    def tira(self, ran, op):
        if messagebox.askyesno("Borrar pieza", f"¿Quitar «{op.removeprefix(taller.MARCA)}» de tus piezas?\nSu archivo se queda en personajes/piezas/borradas.", parent=self.root):
            self.app.borra_pieza(ran, op)

    def despedida(self):
        n = rig.NAMES[self.app.who]
        if messagebox.askyesno("Borrar personaje", f"¿Borrar a {n}?\nSu archivo se queda en personajes/borrados, por si te arrepientes.", parent=self.root):
            self.app.borra_creado()

    def build_taller(self, t):
        """Panel de herramientas mientras se esculpe."""
        a, top = self.app, self.editor.top
        for q in top.winfo_children():
            q.destroy()
        self.elive, self.scales, self.zimg = [], [], {}
        self.slides.clear()
        ttk.Label(top, text=f"Taller: {dict(piezas.RANURAS)[t.ran].lower()}").pack(anchor="w", padx=9, pady=(7, 0))
        ttk.Label(top, wraplength=EW - 22, text="Pulsa y arrastra sobre la figura para esculpir. Fuera de ella, o con el botón derecho, giras la vista. La rueda acerca; con Ctrl cambia el pincel.").pack(anchor="w", padx=9, pady=(2, 0))
        n = len(self.live)
        g = ttk.Frame(top, padding=(6, 4, 6, 6))
        g.pack(side="bottom", fill="x")
        self.button(g, "Guardar", a.guarda_taller, 0, 0)
        self.button(g, "Salir sin guardar", a.cierra_taller, 0, 1)
        g = self.group(top, "Herramienta")
        self.radios(g, taller.HERRAMIENTAS, lambda: t.tool, lambda x: setattr(t, "tool", x), 4, live=self.elive)
        f = ttk.Frame(g)
        f.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(4, 0))
        ttk.Label(f, text="Tamaño").pack(side="left")
        s = ttk.Scale(f, from_=.008, to=.12, value=t.r, takefocus=0, command=lambda x: setattr(t, "r", float(x)))
        s.pack(side="left", fill="x", expand=True, padx=6)
        self.elive.append((s, lambda: round(s.get(), 4), lambda: round(t.r, 4), lambda x: s.configure(value=x)))
        f = ttk.Frame(g)
        f.grid(row=2, column=0, columnspan=4, sticky="ew")
        self.check(f, "Los dos lados a la vez", lambda: t.espejo, lambda: setattr(t, "espejo", not t.espejo), live=self.elive)
        f = ttk.Frame(g)
        f.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(3, 0))
        self.button(f, "Deshacer (Ctrl+Z)", t.deshaz, 0, 0)
        self.button(f, "Rehacer (Ctrl+Y)", lambda: t.deshaz(True), 0, 1)
        g = self.group(top, "Empezar desde")
        for i, op in enumerate(("Vacío",) + taller.MOLDES[t.ran]):
            self.button(g, op, lambda op=op: t.empieza(None if op == "Vacío" else op), i // 3, i % 3)
        g = self.group(top, "Color y acabado")

        def pinta(c):
            t.color = c
            t.mapa()
        f = ttk.Frame(g)
        f.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.sw = []
        for c in SWATCH:
            im = tk.PhotoImage(master=self.root, width=17, height=17)
            im.put("#" + c, to=(0, 0, 17, 17))
            self.sw.append(im)
            ttk.Button(f, image=im, style="Toolbutton", takefocus=0, command=self.do(lambda c=c: pinta(c))).pack(side="left", expand=True)

        def otro():
            c = colorchooser.askcolor("#" + t.color, parent=self.root, title="Color de la pieza")[1]
            if c:
                pinta(c[1:])
        f = ttk.Frame(g)
        f.grid(row=1, column=0, columnspan=3, sticky="ew", pady=3)
        self.button(f, "Otro color...", otro)

        def acaba(x):
            t.acabado = x
            t.mapa()
        self.radios(g, list(taller.ACABADOS), lambda: t.acabado, acaba, 3, r=2, live=self.elive)
        g = self.group(top, "Nombre de la pieza")
        e = ttk.Entry(g)
        e.insert(0, t.nombre)
        e.pack(fill="x", pady=2)
        e.bind("<KeyRelease>", lambda _: setattr(t, "nombre", e.get()))
        del self.live[n:]

    def sync_editor(self):
        a, ed = self.app, self.app.ed
        name = rig.NAMES[a.who]
        if a.taller:
            if self.ed_key is not a.taller:
                self.ed_key = a.taller
                self.build_taller(a.taller)
            return self.refresh(self.elive)
        key = name, tuple(zones(name))   # al cambiar de piezas cambian los colores que se pueden elegir
        if self.ed_key != key:
            self.ed_key = key
            self.slides.clear()
            self.build_editor(name)
        self.refresh(self.elive)
        for s, get, q, show in self.scales:
            if not s.instate(["pressed"]) and abs(s.get() - get()) > 1e-3:
                s.configure(value=get())
            if q.cget("text") != show():
                q.configure(text=show())
        for z, im in self.zimg.items():
            c = "#%02x%02x%02x" % ed._rgb(ed.current(name, z))
            if self.zcol.get(z) != c:
                self.zcol[z] = c
                im.put("#808080", to=(0, 0, 13, 13))
                im.put(c, to=(1, 1, 12, 12))
        h, s, v = key = tuple(ed.current(name, ed.zone))
        if key != self.strip_key:
            self.strip_key = key
            for im, fn in zip(self.strips, (lambda t: (t, .85, 1.), lambda t: (h, t, max(v, .35)), lambda t: (h, s, t))):
                im.configure(data=b"P6 150 8 255\n" + bytes(b for x in range(150) for b in ed._rgb(fn(x / 149))) * 8)

    # ------------------------------------------------ cada cuadro
    @staticmethod
    def refresh(live):
        for _, have, want, put in live:
            w = want()
            if have() != w:
                put(w)

    def pump(self):
        """Atiende a los controles y ejecuta lo que se haya pulsado."""
        self.root.update()
        ed = self.app.ed
        if self.slides:
            s, self.slides = self.slides, {}
            for (kind, i), t in s.items():
                ed.put(self.name, kind, i, t)
                self.app.sat.notch(t)
            self.app.dress()
        todo, self.todo = self.todo, []
        for fn in todo:
            fn()
            self.t = 0.
        if self.app.full and (front := U.GetForegroundWindow() == self.host) != self.front:   # con Alt+Tab deja pasar a las demás
            self.front = front
            U.SetWindowPos(self.host, -1 if front else -2, 0, 0, 0, 0, 0x13)
        f = U.GetFocus()
        if f and f != self.host and U.IsChild(self.host, f):
            q = self.root.focus_get()
            if q is None or q.winfo_class() != "TEntry" or not q.winfo_ismapped():
                self.release()

    def step(self, pk, now):
        a = self.app
        w, h = a.r.size
        self.panel.place(0, h, a.show)
        self.editor.place(w - EW, h, a.ed.open)
        if now - self.t < .07:
            return
        self.t = now
        if a.ed.open:
            self.sync_editor()
        if a.show:
            self.sync(pk)

    def sync(self, pk):
        a = self.app
        self.refresh(self.live)
        mios = list(rig.NAMES[rig.FIJOS:])
        if list(self.mios.cget("values")) != mios:
            self.mios.configure(values=mios)
        aqui = rig.NAMES[a.who] if a.who >= rig.FIJOS else "Mis personajes" if mios else "Aún no has creado"
        if self.mios.get() != aqui:
            self.mios.set(aqui)
        src = a.tracker.source if a.tracker and not a.demo else None
        frame = src.frame if src else None
        s = self.preview(pk, frame)
        self.view.configure(data=ppm(s), height=s.get_height())
        if bool(a.dance) != self.dance:
            self.dance = bool(a.dance)
            on, off = (self.b_moves, self.b_dance) if self.dance else (self.b_dance, self.b_moves)
            off.grid_forget()
            on.grid(row=1, column=0, columnspan=4, sticky="ew")
        if a.vt.on != self.vt_on:
            self.vt_on = a.vt.on
            self.nb.select(2 if self.vt_on else 0)
        det = [v for k, v in a.tracker.fps.items() if k != "teléfono"] if src else []
        self.text(self.det, f"{min(det):.0f} det/s" if det else "")
        self.text(self.fps, f"{a.fps:.0f} fps")
        self.sanity.configure(value=round(100 * (1 - a.psy.load)))
        see = src and time.perf_counter() - pk.t_phone < 1
        self.text(self.see, "Teléfono a la vista" if see else "Enciende la cámara para detectar tu teléfono" if not src else "Buscando un teléfono..." if a.vt.on else "Enciéndelo y enseña tu teléfono a la cámara")
        err = (src.error if src else "") or (a.tracker.error if a.tracker else "")
        url = a.phone.url if a.phone and a.phone.url and frame is None else ""
        key = err or ("Abre Phone Cam en el móvil y pega esta dirección:" if url else ""), url
        if key != self.msg_txt:
            self.msg_txt = key
            self.msg.pack_forget()
            self.url.pack_forget()
            if key[0]:
                self.msg.configure(text=key[0], foreground="#b00020" if err else "")
                self.msg.pack(fill="x")
            if url:
                self.url.configure(state="normal")
                self.url.delete(0, "end")
                self.url.insert(0, url)
                self.url.configure(state="readonly")
                self.url.pack(fill="x")
            self.shrink()

    @staticmethod
    def text(q, t):
        if q.cget("text") != t:
            q.configure(text=t)

    def preview(self, pk, frame):
        """Lo que ve la cámara, con el esqueleto encima."""
        a, W, H = self.app, VIEW[0], VIEW[1] if self.app.r.size[1] >= 720 else 78   # en ventanas bajas deja sitio a los controles
        s = pygame.Surface((W, H))
        s.fill((24, 26, 32))
        acc = tuple(int(255 * c) for c in a.r.acc)
        if frame is not None:
            h, w = frame.shape[:2]
            k = min(W / w, H / h)
            im = cv2.cvtColor(cv2.resize(frame, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
            if a.solver.mirror:
                im = im[:, ::-1]
            p = pygame.image.frombuffer(np.ascontiguousarray(im).tobytes(), (im.shape[1], im.shape[0]), "RGB")
            x, y = (W - p.get_width()) // 2, (H - p.get_height()) // 2
            s.blit(p, (x, y))
            a.skeleton(s, pk, x, y, *p.get_size(), acc)
        elif a.demo:
            a.skeleton(s, pk, 0, 0, W, H, acc, True)
        else:
            t = a.F["small"].render("Esperando al móvil..." if a.phone else "Buscando imagen...", True, (225, 225, 230))
            s.blit(t, ((W - t.get_width()) // 2, H // 2 - 9))
        return s

    def close(self):
        self.root.destroy()
