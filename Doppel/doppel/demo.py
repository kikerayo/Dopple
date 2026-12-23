"""Coreografía sintética: fabrica las mismas lecturas que daría la cámara."""
import math

import numpy as np

from .solve import HAND_BIND, axis, cross, frame, mats, mul, unit
from .track import Packet

BPM = 112


def _hand(side, fwd, palm, curls):
    """21 puntos de una mano con la orientación y la flexión indicadas."""
    m = 1. if side == "L" else -1.
    F = frame(fwd, cross(palm, fwd) * m)
    # columnas de F: hacia los dedos, hacia el índice y normal
    f, s = F[:, 0], F[:, 1]
    n = cross(f, s) * m   # palma
    pts = np.zeros((21, 3))
    base = [(.022, .030), (.088, .033), (.090, .011), (.087, -.012), (.080, -.033)]
    for i in range(5):
        p = f * base[i][0] + s * base[i][1]
        a = 0.
        for k in range(4):
            pts[1 + i * 4 + k] = p
            a += curls[i] * (1.45 if i else .7) * (1 if k else .8)
            L = (.036, .026, .022)[min(k, 2)]
            d = (f * math.cos(a) + n * math.sin(a)) if i else unit(f * .6 + s * (.75 - curls[0]) + n * (.1 + curls[0] * .8))
            p = p + d * L
    return pts


def packet(t):
    k = Packet()
    k.t_pose = k.t_face = t
    b = t * BPM / 60
    beat, bar = b * math.pi, int(b // 8) % 4
    sw = math.sin(beat / 2)
    bounce = abs(math.sin(beat)) * .045
    yaw = .30 * math.sin(beat / 4)
    R = mats(mul(axis((0, 1, 0), yaw), axis((0, 0, 1), .09 * sw))[None])[0]
    Rh = mats(axis((0, 1, 0), yaw * .6)[None])[0]
    hip = np.array([.07 * sw, .86 - bounce, 0])
    P = np.zeros((33, 4))
    P[:, 3] = 1
    chest = hip + R @ (0, .40, 0)
    P[23, :3], P[24, :3] = hip + Rh @ (.10, 0, 0), hip + Rh @ (-.10, 0, 0)
    P[11, :3], P[12, :3] = chest + R @ (.17, 0, 0), chest + R @ (-.17, 0, 0)
    for i, x in ((0, 0), (7, .075), (8, -.075)):
        P[i, :3] = chest + R @ (x, .22, .10 if i == 0 else 0)
    for m, h, kn, an, he, to in ((1, 23, 25, 27, 29, 31), (-1, 24, 26, 28, 30, 32)):
        foot = np.array([.13 * m, .08 + (max(0, m * math.sin(beat / 2)) ** 3) * .10 * (bar % 2), 0])
        v = P[h, :3] - foot
        d = min(.775, float(np.linalg.norm(v)))
        mid = (P[h, :3] + foot) / 2
        out = unit(np.array([.25 * m, 0, 1.]))
        P[kn, :3] = mid + out * math.sqrt(max(0, .39 ** 2 - (d / 2) ** 2))
        P[an, :3], P[he, :3], P[to, :3] = foot, foot + (0, -.05, -.04), foot + (.04 * m, -.065, .14)
    for s, m, sh, el, wr in (("L", 1, 11, 13, 15), ("R", -1, 12, 14, 16)):
        w = math.sin(beat / 2 * 1 + (0 if bar < 2 else math.pi * (m < 0)))
        if bar == 0:      # olas laterales
            u, f = (m * .95, -.25 + .45 * w, .25), (m * .45, .75 + .35 * w, .55)
            curl = [.1] * 5
        elif bar == 1:    # puños al ritmo
            u, f = (m * .55, -.75, .35 + .2 * w * m), (-m * .15, .45 + .4 * w, .9)
            curl = [.85] * 5
        elif bar == 2:    # manos arriba, señal de paz
            u, f = (m * .75, .45 + .25 * w, .25), (-m * .05 + .25 * w, 1, .15)
            curl = [.8, .02, .02, .9, .9]
        else:             # cargar y soltar energía
            go = (b % 4) > 2
            u, f = (m * .45, -.45 + .25 * go, .55), (-m * (.35 - .3 * go), .35, 1.)
            curl = [.05] * 5 if go else [.95] * 5
        u, f = unit(np.array(u, float)), unit(np.array(f, float))
        P[el, :3] = P[sh, :3] + R @ u * .27
        P[wr, :3] = P[el, :3] + R @ f * .25
        palm = np.array([0, 0, 1.]) if bar in (0, 2) else (np.array([-m, -.2, 0.]) if bar == 1 else np.array([0, -.5, 1.]))
        hd = unit(f + (0, .5, 0)) if bar == 3 else f
        k.hands[s], k.t_hand[s] = _hand(s, R @ hd, R @ palm, curl), t
    k.pose = P.astype(np.float32)
    k.pose[:, :3] -= hip
    k.aspect = 16 / 9
    k.pose_img = np.stack([.5 + P[:, 0] * .42 / k.aspect, .93 - P[:, 1] * .42], 1).astype(np.float32)
    k.face_R = mats(mul(axis((0, 1, 0), yaw * .5 + .15 * math.sin(beat / 8)), axis((0, 0, 1), .10 * sw))[None])[0]
    bl = max(0., 1 - abs(t % 2.9 - .1) / .1)
    sing = max(0, math.sin(beat * 1.0)) * (.55 if bar in (1, 3) else .15)
    k.blend = {"eyeBlinkLeft": bl, "eyeBlinkRight": bl if bar != 2 else max(bl, float((b % 8) > 5)),
               "jawOpen": sing, "mouthSmileLeft": .85, "mouthSmileRight": .85, "browInnerUp": .5 * (bar == 3) + .2}
    return k
