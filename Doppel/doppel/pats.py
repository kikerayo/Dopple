"""Caricias en la cabeza, con tu mano o con el ratón. Cada personaje reacciona a su manera."""
import math
import random

import numpy as np

from .powers import CLOVER, HEART, SMOKE, STAR, VEIN
from .solve import HAND_BIND, SIDE, axis, frame, from_mat, mix, mul, reach

LINES = {  # frases al empezar, y cuando la caricia dura
    "Nova": (("¡Jejeje!", "¡Qué gustito!", "¡Otra vez, otra vez!"), ("Me quedo aquí a vivir…", "¡Eres lo más!")),
    "Kitsu": (("Rrrrr…", "¡Detrás de la oreja!", "¡Yip!"), ("Rrrrrrrrr… zzz", "Cola fuera de control")),
    "R-07": (("BIP. CARIÑO DETECTADO", "TEMPERATURA +2 GRADOS", "BIP BIP BIP"), ("SOBRECARGA DE AMOR", "GUARDANDO RECUERDO…")),
    "Luna": (("¡¿Q-qué haces?!", "¡N-no soy un gato!", "¡Hmpf!"), ("…vale, un poquito más", "…purrr. ¡No has oído nada!")),
    "Akari": (("¡YAAAY!", "¡Subidón!", "¡Más, más, más!"), ("¡¡PODER AL MÁXIMO!!", "¡Podría volar!")),
    "Vera": (("Eh… no hacía falta.", "Mi firewall… falla.", "Que nadie grabe esto."), ("Vale. Me rindo.", "…gracias, choom")),
    "Violeta": (("¡Ay! ¡Qué suerte!", "¡Ji, ji! Gracias.", "¿T-tengo algo en el pelo?"), ("¡Hoy es mi día de suerte!", "Un trébol para ti.")),
    "Crush": (("Je. Lo sé.", "Cuidado con el tupé.", "Normal. Soy irresistible."), ("Vale… me derrito.", "No pares, crack.")),
    "Alma": (("Ja. Qué detalle.", "Vaya, gracias.", "Cuidado, me despeinas."), ("Lo necesitaba, de verdad.", "Qué día tan largo…")),
    "Sona": (("¡Pleh! :P", "¡Cuidado con mi gorro!", "¡Ji, ji, ji!"), ("¡Soy un planeta feliz!", "¡Otra vez, otra vez!")),
    "Oliver": (("Hmmm… déjame pensarlo.", "SHHHH. Secretito.", "¿Miau? XDXDXD"), ("Rrrrr… vale, me has convencido", "Dame créditos. Y más mimos.")),
    "Katie": (("¡Ay, qué mimo!", "¡Cuidado con mis orejitas!", "¿Sona te ha dado permiso?"), ("Mmm… no pares.", "Esto se lo cuento a Sona.")),
    "OMEGA": (("QUITA ESA MANO.", "TE VOY A DESINTEGRAR.", "ERROR: ¿QUÉ ES ESTO?"), ("…CONTINÚA.", "NO SE LO DIGAS A NADIE.")),
}
PROUD = ("Luna", "Vera", "OMEGA")  # se resisten hasta que la caricia dura


class Pat:
    def __init__(self, snd, power):
        self.snd, self.pw = snd, power
        self.k = self.t = self.own = self.hold = self.stroke = self.buzz = self.next = 0.
        self.side, self.said, self.line, self.stage = "R", -9., "", 0

    def step(self, dt, name, body, sense, mouse, hands_ok):
        """mouse: None, o cuánto se movió el ratón sobre la cabeza."""
        h = sense["head"]
        one = hands_ok and h["L"] != h["R"]
        self.hold = min(1., self.hold + dt) if one else max(0., self.hold - dt * 3)
        mine = self.hold > .35
        if one:
            self.side = "L" if h["L"] else "R"
        self.own += ((1. if mine else 0.) - self.own) * min(1, dt * 7)
        on = mine or mouse is not None
        goal = math.sin(self.t * 5.5) * .7 if mine else 0. if mouse is None else float(np.clip(mouse / 14, -1, 1))
        self.stroke += (goal - self.stroke) * min(1, dt * 10)
        self.k += ((1. if on else 0.) - self.k) * min(1, dt * (5 if on else 1.6))
        self.t = self.t + dt if on else max(0., min(self.t, 4.) - dt * 2.5)
        stage = 0 if self.t < .15 else 1 if self.t < 3.6 else 2
        self.said -= dt
        if stage > self.stage:
            self.line, self.said = random.choice(LINES[name][stage - 1]), 2.6
        self.stage = stage
        self._effects(dt, name, body, on)
        return on

    def _effects(self, dt, name, body, on):
        k, S = self.k, body.scale
        soft = self.stage == 2 or name not in PROUD + ("Crush",)
        body.ear = (.75 if soft else .35) * k if name in ("Kitsu", "Luna", "Oliver") else 0.
        body.wag = {"Kitsu": .75, "Luna": .30, "R-07": .45, "Oliver": .60}.get(name, 0.) * k
        self.next -= dt
        self.buzz -= dt
        if not on:
            return
        sp = self.pw.spawn
        at = body.at("head", (0, .27, .03)) + np.random.normal(size=3) * (.13 * S, .03, .05)
        rise = (random.uniform(-.12, .12), .42 * S, .10)
        if self.next <= 0:
            self.next = random.uniform(.10, .24)
            if name == "Nova":
                sp(at, rise, (1., .30, .52), .034, 1.3, 1, .06, HEART)
            elif name == "Kitsu":
                sp(at, rise, (1., .42, .30), .032, 1.3, 1, .06, HEART)
            elif name == "R-07":
                sp(at, rise, (.20, .85, 1.), .030, 1.2, 1, .05, HEART)
            elif name == "Akari":
                sp(at, (rise[0] * 5, .9, .2), random.choice(((1., .80, .15), (1., .45, .20), (1., .95, .6))), .034, 1.1, 2, .35, STAR, -1.2)
            elif name == "Luna":
                sp(at, rise, (.80, .30, .95) if soft else (1., .16, .22), .032 if soft else .040, 1.1, 1, .05, HEART if soft else VEIN)
                self.next *= 1 if soft else 3
            elif name == "Vera":
                sp(at, rise, (1., .25, .65) if soft else (.92, .92, 1.), .030 if soft else .055, 1.1, 1, .10, HEART if soft else SMOKE)
            elif name == "Violeta":
                sp(at, rise, (.45, .85, .35) if random.random() < (.6 if self.stage == 2 else .25) else (.68, .34, 1.), .036, 1.4, 1, .07, CLOVER)
            elif name == "Crush":
                if soft:
                    sp(at, rise, (1., .32, .36), .038, 1.4, 1, .07, HEART)
                else:
                    sp(body.at("head", (random.choice((-.06, .06)), .14, .16)), (0, .25 * S, .05), (.92, .96, 1.), .045, .9, 1, .06, SMOKE)
            elif name == "Alma":
                sp(at, (rise[0], .30, .08), (1., .72, .38), .026, 1.6, 1, .05, HEART if soft else STAR)
                self.next *= 1.6
            elif name == "Sona":
                sp(at, (rise[0] * 4, .6, .1), random.choice(((.80, .60, 1.), (1., .85, .40), (.95, .55, .85))), .030, 1.3, 1, .2, STAR, -.5)
            elif name == "Katie":
                sp(at, rise, random.choice(((1., .45, .70), (.72, .62, 1.))), .032, 1.4, 1, .06, HEART)
            elif name == "Oliver":
                sp(at, rise, (1., .34, .38), .030, 1.4, 1, .06, HEART)
            elif soft:
                sp(at, rise, (1., .12, .10), .050, 1.5, 1, .04, HEART)
                self.next = 1.1  # OMEGA suelta un solo corazón de vez en cuando, y de mala gana
            else:
                for m in (-1, 1):
                    sp(body.at("head", (.11 * m, .12, 0)), (m * 1.3, .35, 0), (.75, .72, .72), .085, .8, 2, .15, SMOKE)
                sp(at, rise, (1., .20, .08), .060, .9, 1, .05, VEIN)
                self.next = .28
        if self.buzz <= 0:
            n, v, self.buzz = {
                "Nova": ("giggle", .45, 1.6), "Kitsu": ("purr", .55, 1.), "R-07": ("beep", .30, .9), "Akari": ("spark", .40, .8), "Vera": ("beep", .16, 1.7),
                "Violeta": ("spark", .28, 1.5), "Crush": ("giggle", .25, 2.2), "Alma": ("giggle", .18, 2.8), "Sona": ("giggle", .40, 1.7),
                "Oliver": ("purr", .60, 1.), "Katie": ("giggle", .32, 1.9),
                "Luna": ("purr", .45, 1.) if soft else ("hmpf", .4, 1.8), "OMEGA": ("engine", .55, 1.3) if soft else ("growl", .8, 1.2)}[name]
            self.snd(n, v)

    def pose(self, q, f, name, body, now):
        """Cambia cara, cabeza y la mano que acaricia. Devuelve cuánto salta el personaje."""
        k = self.k
        if k < .01:
            return 0.
        soft, hop, yaw, pit, lean = self.stage == 2, 0., 0., .10, self.stroke * .16

        def to(**kw):
            for n, v in kw.items():
                for i in {"eyes": (0, 1), "x": (2,), "y": (3,), "up": (4,), "angry": (5,), "open": (6,), "smile": (7,), "pucker": (8,), "love": (9,)}[n]:
                    f[i] += (v - f[i]) * k
        if name in ("Nova", "Kitsu"):
            to(eyes=1, smile=1, love=1, up=.5, open=.35 if name == "Nova" else .12)
        elif name == "R-07":
            to(love=1, smile=1, open=.15 + .15 * math.sin(now * 12))
            lean += .10 * math.sin(now * 7)
        elif name == "Akari":
            to(eyes=0, up=1, open=.85, smile=1, love=.45)
            hop, pit = abs(math.sin(now * 8)) * .09 * k, -.08
        elif name == "Violeta":
            to(eyes=1. if soft else .15, love=1, smile=1, up=.9, open=.20 if soft else .75, angry=0)
            lean += .12 + .05 * math.sin(now * 3)
        elif name == "Crush":
            to(eyes=1. if soft else .25, love=1. if soft else .55, smile=1, up=.8, open=.30 if soft else 0., angry=0)
            yaw, pit = (0., .10) if soft else (.20, -.10)
        elif name == "Alma":
            to(eyes=1. if soft else .30, love=.45, smile=.75, up=.35, open=0., angry=0)
            lean += .06
        elif name == "Sona":
            to(eyes=1. if soft else 0., smile=1, up=.8, open=.6, angry=0)
            f[0] += (1 - f[0]) * k  # guiño, como en su dibujo
            lean += .14
        elif name == "Katie":  # se deja querer: ojos cerrados y cabeza hacia la mano
            to(eyes=1, love=1, smile=1, up=.6, open=.45 if soft else 0., angry=0)
            lean += .16 + .05 * math.sin(now * 2.5)
        elif name == "Oliver":  # primero se lo piensa mirando arriba; luego ronronea
            to(eyes=1. if soft else 0., love=1, smile=1. if soft else .3, up=.7, open=.10 if soft else 0., angry=0, **({} if soft else dict(x=.7, y=.9)))
            lean, pit = lean + .13, .12 if soft else -.10
        elif name == "Luna" and soft:
            to(eyes=1, love=1, smile=.7, angry=0)
        elif name == "Luna":
            yaw = .50 if self.side == "R" else -.50
            to(angry=1, smile=-.7, love=.8, x=-math.copysign(.8, yaw), eyes=.15)
        elif name == "Vera" and soft:
            to(eyes=1, love=1, smile=.8, angry=0, up=.6)
        elif name == "Vera":
            yaw, pit = .28, .20
            to(eyes=.30, love=1, y=-.8, x=.7, smile=.15, pucker=.6, up=.6, angry=0)
        elif soft:
            pit = .18
            to(love=1, angry=0, eyes=.45, smile=.6, open=.05)
        else:
            yaw, lean = .38 * math.sin(now * 13), .05 * math.sin(now * 41)
            to(angry=1, open=.7 + .3 * math.sin(now * 31), smile=-1, up=1)
        e = mul(axis((0, 1, 0), yaw * k), mul(axis((0, 0, 1), -lean * k), axis((1, 0, 0), pit * k)))
        q["head"] = mul(q["head"], e)
        q["neck"] = mix(q["neck"], mul(q["neck"], e), .4)
        if self.own > .02:  # la mano del avatar llega a su cabeza aunque la tenga enorme
            m, R = SIDE[self.side], body.R[body.ix["head"]]
            tip = body.at("head", ((.140 + .025 * self.stroke) * m, .275 + .010 * math.cos(self.t * 11), .020 + .040 * math.sin(self.t * 5.5)))
            F = frame(R @ np.array([-m * .90, -.10, 0.]), R @ np.array([0, 0, -1.]))
            reach(body, q, self.side, tip, from_mat(F @ HAND_BIND[self.side].T), self.own)
        return hop
