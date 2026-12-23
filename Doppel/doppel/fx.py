"""Sandevistan, CyberPSICOSIS, gestos y sonidos sintetizados."""
import colorsys
import math
import random

import numpy as np

from .solve import axis, mul

RATE = 44100


class Sound:
    def __init__(self):
        self.ok, self.on = False, True
        try:
            import pygame
            pygame.mixer.init(RATE, -16, 2, 512)
            self.ok = True
        except Exception:
            return
        t = lambda s: np.arange(int(RATE * s)) / RATE
        rng = np.random.default_rng(7)
        sweep = lambda f: np.sin(2 * np.pi * np.cumsum(f) / RATE)

        def low(x, n):
            return np.convolve(x, np.ones(n) / n, "same")
        a = t(1.1)
        up = sweep(90 + 1500 * (a / 1.1) ** 3) * np.exp(-((a - .75) / .33) ** 2) * .4 + low(rng.normal(size=len(a)), 9) * np.exp(-((a - .8) / .25) ** 2) * .5
        up += sweep(np.full(len(a), 52.)) * np.exp(-np.maximum(a - .8, 0) * 9) * (a > .8) * .8
        d = t(.9)
        down = sweep(1300 * np.exp(-d * 4.5) + 45) * np.exp(-d * 3) * .5 + low(rng.normal(size=len(d)), 25) * np.exp(-d * 5) * .6
        h = t(.9)
        beat = sum(sweep(48 + 50 * np.exp(-np.maximum(h - o, 0) * 30)) * np.exp(-np.maximum(h - o, 0) * 14) * (h > o) * g for o, g in ((0, 1.), (.24, .65)))
        g = t(.32)
        held = np.repeat(rng.uniform(-1, 1, 80), len(g) // 80 + 1)[:len(g)]
        glitch = np.sign(np.sin(2 * np.pi * (220 + 900 * np.abs(held)) * g)) * held * np.exp(-g * 6) * .28
        s = t(.55)
        shoot = sweep(900 * np.exp(-s * 9) + 80) * np.exp(-s * 7) * .55 + low(rng.normal(size=len(s)), 6) * np.exp(-s * 12) * .4
        n = lambda x, k=1: low(rng.normal(size=len(x)), k)
        w = t(1.0)
        bell = np.sin(np.pi * w)
        purr = n(w, 40) * (.5 + .5 * np.sin(2 * np.pi * 25 * w)) ** 2 * bell * 5
        growl = np.tanh(4 * sweep(58 + 14 * np.sin(2 * np.pi * 9 * w)) * (.6 + .4 * np.sin(2 * np.pi * 31 * w))) * bell * .6
        engine = np.tanh(2 * sweep(44 + 3 * np.sin(2 * np.pi * 4 * w))) * (.6 + .4 * np.sin(2 * np.pi * 22 * w)) * bell * .5
        giggle = sum(sweep(620 + 260 * np.exp(-np.maximum(w - o, 0) * 22)) * np.exp(-np.maximum(w - o, 0) * 26) * (w > o) for o in (0, .11, .22, .34)) * .25

        def notes(fs, d, dec, square=False):
            x = t(d * len(fs) + .3)
            tone = [np.sin(2 * np.pi * f * (x - i * d)) for i, f in enumerate(fs)]
            return sum((np.sign(y) * .5 if square else y) * np.exp(-np.maximum(x - i * d, 0) * dec) * (x >= i * d) for i, y in enumerate(tone)) * .28
        m = t(.35)
        hmpf = (sweep(330 - 260 * m) * .3 + n(m, 5) * .5) * np.exp(-m * 9)
        z = t(.22)
        zap = np.sign(sweep(np.abs(rng.normal(size=len(z)).cumsum()) * 6 + 300)) * np.exp(-z * 16) * .35
        b = t(1.6)
        beam = (np.tanh(3 * sweep(70 + 500 * np.exp(-b * 6))) * .55 + n(b, 4) * .5) * np.minimum(1, (1.6 - b) * 3)
        c = t(1.15)
        charge = sweep(130 + 700 * (c / 1.15) ** 2) * (.6 + .4 * np.sin(2 * np.pi * (6 + 14 * c) * c)) * (c / 1.15) * .45
        l = t(1.2)
        lift = (sweep(160 + 240 * l) + .6 * sweep(242 + 360 * l)) * np.sin(np.pi * l / 1.2) * .22
        o = t(1.1)
        boom = (np.tanh(3 * sweep(38 + 90 * np.exp(-o * 14))) * .8 + n(o, 14) * 1.2) * np.exp(-o * 5)
        r = t(1.4)
        roar = (np.tanh(3 * sweep(60 + 220 * (r / 1.4) ** 2)) * .4 + n(r, 5) * .6) * np.minimum(1, r * 4) * np.minimum(1, (1.4 - r) * 2.5)
        extra = dict(boom=boom, roar=roar, purr=purr, growl=growl, engine=engine, giggle=giggle, hmpf=hmpf, zap=zap, beam=beam, charge=charge, lift=lift,
                     beep=notes((880, 1175, 1568), .08, 22, True), spark=notes((1319, 1568, 2093, 2637), .06, 12), shield=notes((392, 587, 784), .05, 5))
        self.bank = {}
        for n, x in dict(sande=up, off=down, heart=beat, glitch=glitch, shoot=shoot, **extra).items():
            x = np.tanh(x) * np.minimum(1, np.arange(len(x))[::-1] / 400)
            self.bank[n] = pygame.sndarray.make_sound(np.repeat((x * 20000).astype(np.int16)[:, None], 2, 1).copy())

    def __call__(self, name, vol=.7):
        if self.ok and self.on:
            s = self.bank[name]
            s.set_volume(vol)
            s.play()


class Sandevistan:
    """Copias de colores del cuerpo mientras el mundo va a cámara lenta."""
    N, EVERY = 14, .055

    def __init__(self, snd):
        self.on, self.k, self.kick, self.snd = False, 0., 0., snd
        self.ghosts, self.next, self.hue, self.dir, self.px = [], 0., 0., -1., None

    def toggle(self):
        self.on = not self.on
        self.kick = 1. if self.on else .45
        self.snd("sande" if self.on else "off")

    def step(self, dt, palette, x):
        self.k += ((1. if self.on else 0.) - self.k) * min(1, dt * 7)
        self.kick *= math.exp(-dt * 3.2)
        if self.px is not None and abs(x - self.px) > .004:
            self.dir += ((-1. if x > self.px else 1.) - self.dir) * .15
        self.px = x
        for g in self.ghosts:
            g[1] += dt
        life = self.N * self.EVERY
        self.ghosts = [g for g in self.ghosts if g[1] < life]
        self.next -= dt
        if self.on and self.next <= 0:
            self.next = self.EVERY
            self.hue = (self.hue + .073) % 1
            c = np.array(colorsys.hsv_to_rgb((.40 + self.hue) % 1, .88, 1.))
            self.ghosts.append([palette.copy(), 0., tuple(c)])
        out = []
        for p, age, col in self.ghosts:
            if age < .03:
                continue
            q = p.copy()
            q[0::3, 3] += self.dir * age * 1.15
            q[2::3, 3] -= age * 1.1
            out.append((q, col, .62 * (1 - age / life) ** .8))
        return out

    @property
    def speed(self):
        return 1 - .86 * self.k


class Clones:
    """Cuatro copias sólidas que salen de tu cuerpo y repiten tus movimientos con retraso."""
    SPOTS = ((-.80, -.35, .14), (.80, -.35, .14), (-1.45, -.80, .28), (1.45, -.80, .28))  # x, z, retraso

    def __init__(self, snd):
        self.on, self.k, self.t, self.past, self.snd = False, 0., 0., [], snd

    def toggle(self):
        self.on = not self.on
        self.snd("sande" if self.on else "off", .5)

    def step(self, dt, palette, S, puff):
        """puff(x, z) suelta humo donde aparece o desaparece un clon."""
        was = self.k
        self.k += ((1. if self.on else 0.) - self.k) * min(1, dt * 6)
        if self.on and was < .02 or not self.on and was > .5 >= self.k:
            for x, z, _ in self.SPOTS:
                puff(x * S * max(self.k, .3), z * S * max(self.k, .3))
        if self.k < .02:
            self.past = []
            return []
        self.t += dt
        self.past = [p for p in self.past if self.t - p[0] < .5] + [(self.t, palette.copy())]
        out = []
        for x, z, lag in self.SPOTS:
            p = min(self.past, key=lambda q: abs(self.t - lag - q[0]))[1].copy()
            p[0::3, 3] += x * S * self.k
            p[2::3, 3] += z * S * self.k
            out.append(p)
        return out if self.k > .08 else []


class Psychosis:
    """La cordura baja con el Sandevistan; a cero, el cromo toma el control."""

    def __init__(self, snd):
        self.on, self.k, self.load, self.t, self.snd = False, 0., 0., 0., snd
        self.twitch, self.next, self.heart, self.msg = {}, 0., 0., 0

    def toggle(self):
        self.on = not self.on
        self.t = 0.
        if self.on:
            self.snd("glitch", .8)
        else:
            self.load = 0.
            self.snd("off", .5)

    def step(self, dt, sande):
        """Devuelve True en el momento en que se pierde la cordura."""
        broke = False
        if not self.on:
            self.load = min(1., max(0., self.load + (dt / 22 if sande else -dt / 12)))
            if self.load >= 1:
                self.toggle()
                broke = True
        else:
            self.t += dt
            self.load = 1.
        goal = min(1., .42 + self.t / 16) if self.on else 0.
        self.k += (goal - self.k) * min(1, dt * 3)
        if self.k > .1:
            self.heart -= dt
            if self.heart <= 0:
                self.heart = 1.25 - .6 * self.k
                self.snd("heart", .25 + .6 * self.k)
        self.next -= dt
        if self.on and self.next <= 0:
            self.next = random.uniform(.15, 1.5) * (1.35 - self.k)
            self.msg += 1
            n = random.choice(("head", "head", "chest", "armL", "armR", "foreL", "foreR", "handL", "handR"))
            v = np.random.normal(size=3)
            self.twitch[n] = [axis(v / np.linalg.norm(v), random.uniform(.25, .75) * self.k), random.uniform(.05, .20)]
            if random.random() < .3 * self.k:
                self.snd("glitch", .15 + .3 * self.k)
        return broke

    def shake(self, q, now, dt, f):
        """Temblor fino y espasmos sobre la postura ya calculada."""
        if self.k < .02:
            return
        for i, n in enumerate(("head", "armL", "armR", "foreL", "foreR", "handL", "handR", "chest")):
            a = .030 * self.k * self.k * math.sin(now * (47 + i * 5.3) + i)
            q[n] = mul(axis(((i % 3 == 0) * 1., (i % 3 == 1) * 1., (i % 3 == 2) * 1.), a), q[n])
        for n, v in list(self.twitch.items()):
            q[n] = mul(v[0], q[n])
            v[1] -= dt
            if v[1] <= 0:
                del self.twitch[n]
        f[7] += (.95 - f[7]) * self.k * .7   # sonrisa torcida
        f[5] = max(f[5], .8 * self.k)
        f[0] *= 1 - self.k * .8
        f[1] *= 1 - self.k * .8


class Gestures:
    """Muñecas cruzadas: Sandevistan. Las dos manos en la cabeza: CyberPSICOSIS."""

    def __init__(self):
        self.hold, self.lock = {"x": 0., "head": 0.}, 0.

    def step(self, dt, w, crossed, head):
        self.lock = max(0., self.lock - dt)
        seen = min(w["armL"], w["armR"], w["body"]) > .8
        now = {"x": seen and crossed, "head": seen and head["L"] and head["R"]}
        for k, need in (("x", .7), ("head", 1.0)):
            self.hold[k] = self.hold[k] + dt if now[k] and not self.lock else 0.
            if self.hold[k] > need:
                self.hold = dict.fromkeys(self.hold, 0.)
                self.lock = 2.5
                return k
        return None
