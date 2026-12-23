"""Modo Satisfactorio: todo lo que tocas y todo lo que se mueve tiene su sonido.

Los sonidos se fabrican aquí. Las notas salen de una misma escala pentatónica, así que suenan bien en cualquier orden.
"""
import math
import random
import time

import numpy as np

RATE = 44100
SCALE = [round(261.63 * 2 ** ((12 * (i // 5) + (0, 2, 4, 7, 9)[i % 5]) / 12), 2) for i in range(16)]   # do mayor pentatónica


def _t(s):
    return np.arange(int(RATE * s)) / RATE


def _soft(x, n):
    return np.convolve(x, np.ones(n) / n, "same")


def _peak(x, top):
    """Nivela y suaviza los bordes, para que no haya chasquidos."""
    x = x * (top / max(1e-6, float(np.abs(x).max())))
    n = min(60, len(x) // 4)
    x[:n] *= np.linspace(0, 1, n)
    m = min(500, len(x) // 3)
    x[-m:] *= np.linspace(1, 0, m)
    return x


def synth():
    """nombre -> lista de variantes (ondas de -1 a 1)."""
    rng = np.random.default_rng(11)
    noise = lambda x: rng.normal(size=len(x))
    sweep = lambda f: np.sin(2 * np.pi * np.cumsum(f) / RATE)
    b = {}

    def thock(f, d, click, body):   # tecla mecánica: un clic corto y un golpe hueco
        x = _t(d)
        return _soft(noise(x), 3) * np.exp(-x * 900) * click + sweep(f * (1 + .5 * np.exp(-x * 90))) * np.exp(-x * body) + .35 * sweep(np.full(len(x), f * 2.7)) * np.exp(-x * body * 1.8)
    b["down"] = [_peak(thock(190 * k, .09, 1.3, 55), .55) for k in (.96, 1., 1.05)]
    b["up"] = [_peak(thock(420 * k, .05, 1., 110), .34) for k in (.96, 1., 1.05)]
    b["key"] = [_peak(thock(f, .10, 1.1, 48), .50) for f in (150, 162, 171, 184, 197)]
    b["hover"] = [_peak(thock(900 * k, .025, .5, 220), .12) for k in (.95, 1., 1.06)]
    b["tick"] = [_peak(thock(f * 2, .035, .7, 160), .30) for f in SCALE[:15]]   # muescas: más agudas cuanto más a la derecha

    def bar(f, d=.55):   # marimba
        x = _t(d)
        return sweep(np.full(len(x), f)) * np.exp(-x * 9) + .32 * sweep(np.full(len(x), f * 3.93)) * np.exp(-x * 26) + .10 * _soft(noise(x), 4) * np.exp(-x * 260)
    b["note"] = [_peak(bar(f), .50) for f in SCALE]

    def drop(f, d=.13):   # gota o burbuja
        x = _t(d)
        return sweep(f * (1 + 1.5 * (x / d) ** 1.6)) * np.exp(-x * 26) * np.minimum(1, x * 500)
    b["pop"] = [_peak(drop(f), .48) for f in (330, 392, 440, 523, 587, 659)]
    b["blink"] = [_peak(drop(f, .05), .10) for f in (1100, 1300)]

    def phrase(ids, gap, dec=11, bell=False):
        x = _t(gap * len(ids) + .45)
        out = np.zeros(len(x))
        for k, i in enumerate(ids):
            y = x - gap * k
            on = y >= 0
            f = SCALE[i] * (2 if bell else 1)
            out += on * np.exp(-np.maximum(y, 0) * dec) * (np.sin(2 * np.pi * f * y) + (.35 * np.sin(2 * np.pi * f * 2.76 * y) if bell else .2 * np.sin(2 * np.pi * f * 2 * y)))
        return out
    b["on"], b["off"] = [_peak(phrase((5, 9), .07), .42)], [_peak(phrase((7, 4), .07), .36)]
    b["ding"] = [_peak(phrase((5, 7, 9, 12), .065, 6, True), .42)]
    b["rec"], b["stop"] = [_peak(phrase((3, 5, 8), .09), .44)], [_peak(phrase((8, 5, 3), .09), .44)]
    b["scene"] = [_peak(phrase([(k + j) % 16 for j in (0, 2, 4, 7)], .045, 5), .40) for k in range(9)]

    def air(d, a, z, n):   # aire que pasa: ruido cada vez más o menos apagado
        x = _t(d)
        u = x / d
        w = _soft(noise(x), n) - _soft(noise(x), n * 6)
        return w * np.sin(np.pi * u ** .7) ** 2 * (1 + .25 * sweep(a + (z - a) * u))
    b["whoosh"] = [_peak(air(.26, 90, 220, n), .42) for n in (5, 7, 9, 12)]
    b["page"] = [_peak(air(.12, 300, 700, 2), .30), _peak(air(.14, 300, 600, 3), .30)]
    x = _t(.30)
    slide = lambda up: _soft(noise(x), 6) * np.sin(np.pi * x / .30) * .5 + sweep(180 + (260 * x / .30 if up else 260 * (1 - x / .30))) * np.sin(np.pi * x / .30) * .35
    end = np.concatenate([np.zeros(len(x) - 2400), thock(230, .2, 1, 50)[:2400]])
    b["open"], b["close"] = [_peak(slide(True) * .5 + end * .8, .46)], [_peak(slide(False) * .5 + end, .46)]
    x = _t(.20)
    b["shutter"] = [_peak(_soft(noise(x), 2) * (np.exp(-x * 170) + .8 * (x > .075) * np.exp(-np.maximum(x - .075, 0) * 130)) + .5 * sweep(np.full(len(x), 240.)) * np.exp(-x * 60), .55)]
    x = _t(.16)
    b["step"] = [_peak(sweep(f * (1 + np.exp(-x * 60))) * np.exp(-x * 34) + _soft(noise(x), 14) * np.exp(-x * 60) * 1.5, .50) for f in (62, 70, 78)]
    b["clap"] = [_peak((noise(x) - _soft(noise(x), 9)) * (np.exp(-x * 60) + .6 * np.exp(-np.abs(x - .011) * 420)), .50) for _ in range(3)]
    return b


class Satis:
    def __init__(self, snd):
        self.snd, self.on, self.last, self.seen, self.log = snd, True, {}, {}, None
        self.hand, self.arm, self.air, self.apart, self.eyes, self.dial, self.px = {}, dict(L=True, R=True), dict(L=False, R=False), False, False, 0., 0.
        self.floor = {}
        self.bank = {}
        if snd.ok:
            import pygame
            pygame.mixer.set_num_channels(32)
            self.bank = {n: [pygame.sndarray.make_sound(np.repeat((w * 30000).astype(np.int16)[:, None], 2, 1).copy()) for w in v] for n, v in synth().items()}

    def __call__(self, name, i=None, vol=1., pan=0., gap=.0):
        """i elige la variante (si no, al azar); pan va de -1 (izquierda) a 1; gap evita que se pise."""
        now = time.perf_counter()
        if not (self.on and self.snd.on and self.bank) or now - self.last.get(name, 0) < gap:
            return
        self.last[name] = now
        v = self.bank[name]
        c = (random.choice(v) if i is None else v[int(i) % len(v)]).play()
        if c:
            c.set_volume(vol * min(1, 1 - pan), vol * min(1, 1 + pan))
        if self.log is not None:
            self.log.append(name)

    def notch(self, t):
        """Una barra que se arrastra: suena una muesca cada poco, según la posición de 0 a 1."""
        k = int(min(.999, max(0, t)) * 30)
        if k != self.seen.get("notch"):
            self.seen["notch"] = k
            self("tick", k // 2, .8, (t - .5) * .5, .018)

    def turn(self, dx):
        """Girar la cámara con el ratón, como una rueda con muescas."""
        self.dial += dx
        if abs(self.dial) > 14:
            self.dial = 0.
            self("tick", 4, .45, gap=.03)

    def rub(self, d):
        self.px += abs(d)
        if self.px > 45:
            self.px = 0.
            self("pop", vol=.7, gap=.07)

    def step(self, app, face):
        """Mira qué ha cambiado, venga del ratón, del teclado o de un gesto."""
        p, v = app.power, app.vt
        state = dict(who=app.who, scene=app.r.scene, elem=p.element, ed=app.ed.open, vt=v.on, phone=v.p > .5, bust=app.bust, rec=bool(app.rec), mirror=app.solver.mirror, energy=p.on,
                     shield=p.shield_key, lev=p.lev_key, wings=p.wing_key, clones=app.clones.on, blur=v.blur, moves=app.moves, show=app.show,
                     count=math.ceil(max(0, app.count)), snap=math.ceil(max(0, v.count)))
        old, self.seen = self.seen, dict(self.seen, **state)
        if "who" in old:
            for k, n in state.items():
                if n != old[k]:
                    if k == "who":
                        self("pop")
                        self("note", n)
                    elif k == "scene":
                        self("whoosh", vol=.6)
                        self("scene", n)
                    elif k == "elem":
                        self("note", 5 + 2 * ("Plasma", "Fuego", "Hielo", "Rayo").index(n))
                    elif k in ("ed", "show", "phone"):
                        self("open" if n else "close")
                    elif k == "rec":
                        self("rec" if n else "stop")
                    elif k in ("count", "snap"):
                        self("note", 9) if n else self("ding")
                    else:
                        self("on" if n else "off")
        self.motion(app, face)

    def motion(self, app, face):
        """Manos que cortan el aire, palmadas, pasos y parpadeos."""
        b, S, now = app.body, app.body.scale, time.perf_counter()
        pos = {s: np.array(b.at("hand" + s, (0, 0, 0))) for s in "LR"}
        pan = lambda q: float(np.clip((q[0] - b.root[0]) / (.7 * S), -.7, .7))
        for s, q in pos.items():
            if s in self.hand:
                q0, t0 = self.hand[s]
                if now - t0 < .03:   # se mide cada 30 ms para no confundir temblores con gestos
                    continue
                speed = float(np.linalg.norm(q - q0)) / (now - t0) / S
                if speed > 2.4 and self.arm[s] and now - t0 < .2:
                    self.arm[s] = False
                    self("whoosh", vol=min(.75, .18 + (speed - 2.4) * .16), pan=pan(q), gap=.12)
                elif speed < 1.2:
                    self.arm[s] = True
            self.hand[s] = q, now
        d = float(np.linalg.norm(pos["L"] - pos["R"])) / S
        if d > .34:
            self.apart = True
        elif d < .13 and self.apart:
            self.apart = False
            self("clap", vol=.7, gap=.2)
        for s in "LR":
            q = b.at("foot" + s, (0, 0, 0))
            y = float(q[1]) / S
            low = self.floor[s] = min(y, self.floor.get(s, y) + .0004)   # aprende dónde está el suelo
            if y > low + .055:
                self.air[s] = True
            elif y < low + .02 and self.air[s]:
                self.air[s] = False
                self("step", vol=.8, pan=pan(q) * .6, gap=.1)
        shut = min(face[0], face[1])
        if shut > .6 and not self.eyes:
            self.eyes = True
            self("blink", gap=.15)
        elif shut < .3:
            self.eyes = False
