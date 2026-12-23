"""Poderes. Puño: cargar y disparar. Manos juntas: rayo. Palmas al frente: escudo. Brazos arriba: levitar.
Cruz: alas. Puños abajo: superaura. Un brazo al cielo: meteoritos. Bajar de golpe tras levitar: golpe sísmico."""
import math
import random

import numpy as np

from .solve import SIDE, unit

HEART, STAR, SMOKE, VEIN, CLOVER = 4., 6., 8., 10., 12.  # formas de partícula; se les suma la opacidad (< 2)
ELEMENTS = {  # color, color secundario, gravedad de las chispas
    "Plasma": (None, None, 0.), "Fuego": ((1., .42, .08), (1., .12, .03), 1.5),
    "Hielo": ((.45, .85, 1.), (.85, .97, 1.), -.7), "Rayo": ((.62, .55, 1.), (1., .95, .55), 0.)}
LIMIT = 2200


def bolt(a, b, amp, col, S):
    n = 60
    u = np.linspace(0, 1, n)
    knots = np.random.normal(size=(8, 3)) * amp
    knots[0] = knots[-1] = 0
    j = np.stack([np.interp(u, np.linspace(0, 1, 8), knots[:, i]) for i in range(3)], 1)
    P = a + np.outer(u, b - a) + j
    return np.concatenate([P, np.full((n, 1), .030 * S), np.tile(col, (n, 1)), np.full((n, 1), 1.)], 1).tolist()


class Power:
    def __init__(self, snd):
        self.on, self.snd, self.element = True, snd, "Plasma"
        self.charge, self.shots, self.p = {"L": 0., "R": 0.}, [], np.zeros((0, 13))
        self.prev, self.flash, self.clock, self.kick = {}, 0., 0., 0.
        self.kame, self.beam, self.forced, self.aim = 0., 0., 0., np.array([.8, .1, .6])
        self.shield, self.shield_key, self.t_shield = 0., False, 0.
        self.lev, self.lev_key, self.t_lev = 0., False, 0.
        self.wings, self.wing_key, self.aura, self.aura_t = 0., False, 0., 0.
        self.rain, self.rocks, self.waves, self.drop = 0., [], [], False
        self.hold = dict.fromkeys(("cruz", "aura", "cielo"), 0.)
        self.rest = dict.fromkeys(self.hold, 0.)

    def next_element(self):
        k = list(ELEMENTS)
        self.element = k[(k.index(self.element) + 1) % len(k)]

    def super(self):
        """Superaura: 10 segundos de disparos más fuertes. Repetir la apaga."""
        self.on = True
        self.aura_t = 0. if self.aura_t > 0 else 10.
        if self.aura_t:
            self.flash, self.kick = 1., .8
            self.snd("roar", .8)

    def meteors(self):
        self.on, self.rain = True, 3.2
        self.snd("lift", .5)

    def quake(self, at=None, S=1.):
        """Golpe sísmico: ondas en el suelo y cascotes."""
        self.on = True
        self.drop = True if at is None else False
        if at is not None:
            self._impact(np.asarray(at, float), 1.5, S, *self.last[:2])

    def _impact(self, at, pw, S, col, col2):
        self.waves.append([at * (1, 0, 1) + (0, .02, 0), 0., pw])
        self.waves = self.waves[-14:]
        self.kick, self.flash = max(self.kick, .5 * pw), max(self.flash, .35 * pw)
        n = int(20 * pw)
        a = np.random.uniform(0, 6.283, n)
        v = np.stack([np.cos(a), np.random.uniform(.6, 2.2, n), np.sin(a)], 1) * np.random.uniform(.5, 1.5, (n, 1)) * pw * S
        for i in range(n):
            self.spawn(at + (0, .03, 0), v[i], col if i % 2 else col2, .020 * S, .9, grav=-3.5)
        self.spawn(at + (0, .08, 0), (0, .4, 0), (.55, .50, .55), .12 * S, 1., int(5 * pw), .5, SMOKE)
        self.snd("boom", min(1., .45 * pw))

    def _poses(self, dt, body, curl, sense, seen, petting):
        """Gestos de cuerpo entero, medidos por la dirección de los brazos."""
        d = {s: [body.R[body.ix[b + s]] @ np.array([SIDE[s], 0, 0]) for b in ("arm", "fore")] for s in "LR"}
        sure = self.on and sense["sure"] and not petting
        flat = all(abs(v[1]) < .30 and v[0] * SIDE[s] > .85 for s in "LR" for v in d[s])
        up = {s: min(v[1] for v in d[s]) > .86 for s in "LR"}
        low = {s: d[s][0][1] < -.55 for s in "LR"}
        fists = seen and min(curl.values()) > .62 and all(low.values()) and all(d[s][1][1] < .35 for s in "LR") and sense["gap"] > .3
        out = None
        for k, now, need, rest in (("cruz", flat, 1., 3.), ("aura", fists, 2., 12.), ("cielo", up["L"] and low["R"] or up["R"] and low["L"], 1., 6.)):
            self.rest[k] = max(0., self.rest[k] - dt)
            self.hold[k] = self.hold[k] + dt if sure and now and not self.rest[k] else 0.
            if self.hold[k] > need:
                self.hold[k], self.rest[k], out = 0., rest, k
        if out == "cruz":
            self.wing_key = not self.wing_key
        elif out == "aura" and self.aura_t <= 0:
            self.super()
        elif out == "cielo":
            self.meteors()

    def _wings(self, dt, body, col, col2, S, t):
        up = self.on and self.wing_key
        if up and self.wings < .02:
            self.snd("lift", .5)
        self.wings += ((1. if up else 0.) - self.wings) * min(1, dt * 5)
        k = self.wings
        if k < .03:
            return []
        c, R, pts = body.at("chest", (0, .06, -.09)), body.R[body.ix["chest"]], []
        flap = .20 * math.sin(t * (6. if self.lev > .3 else 2.4))
        for m in (-1, 1):
            for i in range(9):
                f = i / 8
                a = 1.25 - 1.75 * f + flap * (1 - .4 * f)
                L = (.92 - .52 * f) * k
                u = np.linspace(.10, 1, 24)
                bend = a - .55 * u ** 2
                x, y = .05 + np.cos(bend) * u * L, np.sin(bend) * u * L + .10 * np.sin(u * 2.4)
                P = c + (np.stack([m * x, y, -.05 - .16 * u + .03 * np.sin(t * 3 + f * 4) * u], 1) * S) @ R.T
                w = u[:, None]
                pts.append(np.concatenate([P, (.150 - .085 * w) * S, col * (1 - w) + col2 * w, np.full((24, 1), .34 * k)], 1))
        if random.random() < dt * 14:
            m = random.choice((-1, 1))
            self.spawn(c + R @ np.array([m * random.uniform(.3, .8), random.uniform(-.1, .6), -.15]) * S, (0, -.18, 0), col2, .016 * S, 1.6, 1, .1)
        return np.concatenate(pts).tolist()

    def _aura(self, dt, body, col, col2, S, t):
        self.aura_t = max(0., self.aura_t - dt) if self.on else 0.
        self.aura += ((1. if self.aura_t > 0 else 0.) - self.aura) * min(1, dt * 4)
        k = self.aura
        if k < .03:
            return []
        g, pts = body.pos[0], []
        lo = body.low if hasattr(body, "low") else 0.
        for _ in range(np.random.poisson(dt * 190 * k)):
            a, h = random.random() * 6.283, random.random()
            r = (.30 - .12 * h) * S
            at = np.array([g[0] + math.cos(a) * r, h * 1.45 * S + self.lev * .4 * S, g[2] + math.sin(a) * r])
            self.spawn(at, (-math.cos(a) * .25, 1.7, -math.sin(a) * .25), col if random.random() < .6 else col2, .150 * S, .50)
        if random.random() < dt * 9 * k:
            a = random.random() * 6.283
            b = g + np.array([math.cos(a) * .42, random.uniform(-.5, .6), math.sin(a) * .42]) * S
            pts += bolt(b, b + np.random.normal(size=3) * .28 * S, .06 * S, col2, S)
        a = np.linspace(0, 6.283, 91)[:-1]
        r = (.42 + .05 * np.sin(a * 9 + t * 11)) * S
        pts += np.stack([g[0] + np.cos(a) * r, np.full(90, .03), g[2] + np.sin(a) * r, np.full(90, .13 * S), *np.outer(col, np.ones(90)), np.full(90, .26 * k)], 1).tolist()
        self.kick = max(self.kick, .10 * k)
        return pts

    def _sky(self, dt, body, col, col2, S):
        """Meteoritos, ondas del suelo y el golpe al caer."""
        g, pts = body.pos[0] * (1, 0, 1), []
        hot, hot2 = (np.array((1., .45, .10)), np.array((1., .85, .45))) if self.element == "Plasma" else (col, col2)
        if self.drop:
            self.drop = False
            self._impact(g, 1.6, S, col, col2)
        if self.rain > 0:
            self.rain -= dt
            if random.random() < dt * 6.5:
                a, r = random.uniform(-.5, 3.64), random.uniform(.75, 2.1)  # caen alrededor, casi nunca entre la cámara y tú
                goal = g + np.array([math.cos(a) * r, 0, -math.sin(a) * r]) * S
                v = np.array([-1.5, -5.2, .7]) * S
                self.rocks.append([goal - v * .75, v, .75, random.uniform(.7, 1.2)])
        for k in self.rocks:
            k[0] += k[1] * dt
            k[2] -= dt
            pts += [[*k[0], .18 * S * k[3], *hot2, 1.], [*k[0], .34 * S * k[3], *hot, .6]]
            for j in range(9):
                pts.append([*(k[0] - k[1] * .014 * (j + 1)), .19 * S * k[3] * (1 - j / 10), *hot, .55 * (1 - j / 9)])
            if k[2] <= 0:
                self._impact(k[0], k[3] * .8, S, hot, hot2)
        self.rocks = [k for k in self.rocks if k[2] > 0]
        a = np.linspace(0, 6.283, 111)[:-1]
        for w in self.waves:
            w[1] += dt
            f = w[1] / .9
            for j, lag in enumerate((0., .16) if w[2] > 1.2 else (0.,)):
                q = f - lag
                if 0 < q < 1:
                    r = (1 - (1 - q) ** 2) * 1.35 * w[2] * S
                    pts += np.stack([w[0][0] + np.cos(a) * r, np.full(110, .03), w[0][2] + np.sin(a) * r, np.full(110, (.10 + .14 * q) * S),
                                     *np.outer(col2 if j else col, np.ones(110)), np.full(110, (1 - q) * .5)], 1).tolist()
        self.waves = [w for w in self.waves if w[1] < 1.1]
        return pts

    def fire(self):
        """Rayo desde el teclado o el panel: se carga solo y dispara."""
        if self.beam <= 0 and self.forced <= 0:
            self.on, self.forced = True, 1.25

    def colors(self, acc):
        c1, c2, g = ELEMENTS[self.element]
        return np.array(c1 or acc), np.array(c2 or np.array(acc) * .5 + .5), g

    def spawn(self, at, vel, col, size, life, n=1, spread=0., shape=0., grav=0.):
        k = np.zeros((n, 13))
        k[:, :3] = at
        k[:, 3:6] = np.asarray(vel) + np.random.normal(size=(n, 3)) * spread
        k[:, 6:9], k[:, 9], k[:, 10] = col, life * np.random.uniform(.55, 1, n), size * np.random.uniform(.75, 1.2, n)
        k[:, 11], k[:, 12] = shape, grav
        self.p = np.concatenate([self.p, k])[-900:]

    def suck(self, c, r, col, size, S):
        """Chispa que viaja hacia el centro mientras se carga."""
        d = unit(np.random.normal(size=3)) * r * S
        self.spawn(c + d, -d * 2.5, col, size * S, .38)

    def step(self, dt, body, curl, live, acc, sense, front):
        self.clock += dt
        S, t, pts = body.scale, self.clock, []
        col, col2, grav = self.colors(acc)
        self.last = col, col2
        self.flash *= math.exp(-dt * 5)
        self.kick *= math.exp(-dt * 5)
        H = {s: body.at("hand" + s, (.062 * SIDE[s], -.035, 0)) for s in "LR"}
        seen = min(live.values()) > .5
        petting = any(sense["head"].values())
        self._poses(dt, body, curl, sense, seen, petting)
        high = self.lev
        pts += self._levitate(dt, body, sense, col, S, t)
        if self.t_lev > .8:
            self.floated = True
        elif getattr(self, "floated", False) and self.lev < .30:  # bajó los brazos después de levitar: aterriza a lo grande
            self.floated = False
            if not self.lev_key and high > self.lev and sense["sure"]:
                self.drop = True
        pts += self._wings(dt, body, col, col2, S, t) + self._aura(dt, body, col, col2, S, t) + self._sky(dt, body, col, col2, S)
        self._shield(dt, body, curl, sense, seen)
        pts += self._beam(dt, (H["L"] + H["R"]) / 2, sense, petting, col, col2, grav, S, t, front)
        for s in "LR":
            pts += self._hand(dt, s, H[s], body, curl[s], live[s] > .5, sense["head"][s], col, col2, grav, S, t)
        gap = float(np.linalg.norm(H["L"] - H["R"]))
        if self.on and self.element == "Rayo" and seen and max(curl.values()) < .45 and .10 * S < gap < .95 * S and self.beam <= 0 and self.kame < .05:
            pts += bolt(H["L"], H["R"], .05 * S, col, S) + bolt(H["L"], H["R"], .05 * S, col2, S)
            if random.random() < dt * 4:
                self.snd("zap", .22)
        for k in self.shots:
            k[0] += k[1] * dt
            k[2] += dt
            fade = max(0., 1 - k[2] / 1.1)
            pts += [[*k[0], .13 * S * k[3], *col, fade], [*k[0], .20 * S * k[3] + k[2] * .5, *(col2 * .8), -fade * .6]]
            self.spawn(k[0], -k[1] * .06, col * .8, .014 * S, .5, 1, .25, grav=grav)
            if self.element == "Rayo" and fade > .2:
                pts += bolt(k[0], k[0] + np.random.normal(size=3) * .3 * S, .05 * S, col2, S)
        self.shots = [k for k in self.shots if k[2] < 1.1]
        p = self.p
        if len(p):
            p[:, :3] += p[:, 3:6] * dt
            p[:, 3:6] *= math.exp(-dt * 2.2)
            p[:, 4] += p[:, 12] * dt
            p[:, 9] -= dt
            p = self.p = p[p[:, 9] > 0]
        a = np.zeros((len(p), 8), np.float32)
        a[:, :3], a[:, 3], a[:, 4:7], a[:, 7] = p[:, :3], p[:, 10], p[:, 6:9], np.clip(p[:, 9] * 3, .01, 1) + p[:, 11]
        return np.concatenate([a, np.array(pts, np.float32).reshape(-1, 8)])[-LIMIT:]

    def _levitate(self, dt, body, sense, col, S, t):
        self.t_lev = self.t_lev + dt if self.on and sense["raised"] else 0.
        up = self.lev_key or self.t_lev > .45
        if up and self.lev < .02:
            self.snd("lift", .5)
        self.lev += ((1. if up else 0.) - self.lev) * min(1, dt * (2.2 if up else 3.5))
        if self.lev < .05:
            return []
        g, pts = body.pos[0] * (1, 0, 1), []
        if random.random() < dt * 70 * self.lev:
            a, r = random.random() * 6.283, .25 + .25 * random.random()
            self.spawn(g + (math.cos(a) * r * S, .02, math.sin(a) * r * S), (-math.sin(a) * .5, .9 + random.random(), math.cos(a) * .5), col * .8, .014 * S, .9)
        a = np.linspace(0, 6.283, 41)[:-1]
        for k in range(3):
            f = (t * .7 + k / 3) % 1
            r = (.18 + .45 * f) * S
            pts += np.stack([g[0] + np.cos(a) * r, np.full(40, .02), g[2] + np.sin(a) * r, np.full(40, .032 * S), *np.outer(col, np.ones(40)),
                             np.full(40, (1 - f) * .55 * self.lev)], 1).tolist()
        return pts

    def _shield(self, dt, body, curl, sense, seen):
        open_ = all(curl[s] < .38 and float((body.R[body.ix["hand" + s]] @ np.array([0, -1., 0]))[2]) > .55 for s in "LR")
        want = self.on and seen and open_ and sense["sure"] and not sense["raised"] and sense["gap"] > .2
        self.t_shield = self.t_shield + dt if want else 0.
        up = self.shield_key or self.t_shield > .45
        if up and self.shield < .02:
            self.snd("shield", .6)
        self.shield += ((1. if up else 0.) - self.shield) * min(1, dt * 6)

    def _beam(self, dt, mid, sense, petting, col, col2, grav, S, t, front):
        self.forced = max(0., self.forced - dt)
        pts = []
        if self.beam > 0:
            self.beam -= dt
        elif self.on and (sense["joined"] and not petting or self.forced > .06):
            if self.kame < .03:
                self.snd("charge", .55)
            self.kame = min(1., self.kame + dt / 1.1)
            if random.random() < dt * 110:
                self.suck(mid, .45, col, .013, S)
        elif self.kame > .75 and (self.forced > 0 or sense["sure"]):
            self.beam, self.kame, self.flash, self.kick = 1.5, 0., 1.2, 1.
            self.aim = unit(np.array([.92 if front[0] >= -.05 else -.92, .10, .48]))
            self.snd("beam", .9)
        else:
            self.kame = max(0., self.kame - dt * 1.4)
        if self.kame > .03:
            f = self.kame * (1 + .1 * math.sin(t * 34))
            pts += [[*mid, .17 * S * f, *col, self.kame], [*mid, .09 * S * f, *col2, self.kame],
                    [*mid, .30 * S * (1.15 - .4 * ((t * 2) % 1)), *(col * .7), -self.kame * .6]]
        if self.beam > 0:
            f = min(1., self.beam / .35) * min(1., (1.5 - self.beam) / .08)
            n, L = 64, 6.5 * min(1., (1.5 - self.beam) / .22)
            u = np.linspace(0, 1, n) ** 1.15
            side = np.cross(self.aim, (0, 1, 0))
            w = u * 26 - t * 42
            P = mid + np.outer(u * L, self.aim) + (np.outer(np.sin(w), (0, 1, 0)) + np.outer(np.cos(w), side)) * .018 * S
            for size, c, al in ((.24, col, .30), (.12, col2, .55)):
                pts += np.concatenate([P, np.full((n, 1), size * S * f), np.tile(c, (n, 1)), np.full((n, 1), al)], 1).tolist()
            pts += [[*mid, .34 * S * f, *col, .5], [*mid, .45 * S * ((t * 5) % 1), *col2, -.6]]
            self.kick = max(self.kick, .28 * f)
            self.spawn(mid + self.aim * random.random() * L, self.aim * 1.5, col2, .018 * S, .5, 3, .9, grav=grav)
        return pts

    def _hand(self, dt, s, c, body, curl, alive, busy, col, col2, grav, S, t):
        v = (c - self.prev.get(s, c)) / max(dt, 1e-3)
        self.prev[s] = c
        if not self.on or self.kame > .05 or self.beam > 0 or busy:
            self.charge[s] = 0.
            return []
        pts, rnd = [], random.random
        if alive and curl > .62:
            self.charge[s] = min(1.6 if self.aura > .5 else 1., self.charge[s] + dt / 1.1 * (1 + self.aura))
            if rnd() < dt * 60:
                self.suck(c, .22, col * .7, .012, S)
        elif self.charge[s] > .45 and curl < .42 and alive:
            pw = self.charge[s]
            aim = body.R[body.ix["fore" + s]] @ np.array([SIDE[s], 0, 0]) * .8 + np.array([0, .05, .75])
            self.shots.append([c.copy(), unit(aim) * 3.2, 0., pw])
            self.spawn(c, (0, 0, 0), col, .016 * S, .7, int(50 * pw), 1.1, grav=grav)
            self.charge[s], self.flash = 0., pw
            self.snd("shoot", min(1., .4 + .4 * pw))
        else:
            self.charge[s] = max(0., self.charge[s] - dt * 1.6)
        g = self.charge[s]
        if g > .03:
            f = 1 + .12 * math.sin(t * 30)
            pts += [[*c, .10 * S * g * f, *(col * .9), g], [*c, .16 * S * g * f, *(col2 * .7), -g * .7]]
        if alive and curl < .42 and self.shield < .3:  # mano abierta: el elemento vive en la palma
            if self.element == "Fuego" and rnd() < dt * 75:
                self.spawn(c + np.random.normal(size=3) * .02 * S, (0, .60, 0), col * 1.3 if rnd() < .7 else col2 * 1.3, .062 * S, .46, 2, .12, grav=1.4)
            elif self.element == "Hielo" and rnd() < dt * 34:
                self.spawn(c + np.random.normal(size=3) * .05 * S, (0, -.1, 0), col2, .012 * S, 1.0, 1, .16, STAR if rnd() < .4 else 0., -.25)
        if float(np.linalg.norm(v)) > 2.2 and alive:
            self.spawn(c, v * .12, col2 * .8, .010 * S, .45, 1, .15, grav=grav)
        return pts
