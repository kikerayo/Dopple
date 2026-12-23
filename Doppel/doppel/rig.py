"""Esqueleto común y los tres personajes, esculpidos con fórmulas."""
import hashlib
from pathlib import Path

import numpy as np

from .sculpt import Prim, box, cap, ell, mesh, rot, torus

CACHE = Path(__file__).resolve().parent.parent / "cache"
FINGERS = ("thumb", "index", "middle", "ring", "pinky")

# nombre -> (padre, posición en T, en metros). "L" es la izquierda real del personaje (+x).
J = {
    "hips": (None, (0, .86, 0)), "spine": ("hips", (0, .97, 0)), "chest": ("spine", (0, 1.09, 0)),
    "neck": ("chest", (0, 1.275, -.005)), "head": ("neck", (0, 1.345, 0)),
}
TIPS = {}
for s, m in (("L", 1), ("R", -1)):
    J["arm" + s] = ("chest", (.135 * m, 1.225, 0))
    J["fore" + s] = ("arm" + s, (.345 * m, 1.225, 0))
    J["hand" + s] = ("fore" + s, (.545 * m, 1.225, 0))
    J["leg" + s] = ("hips", (.078 * m, .83, 0))
    J["shin" + s] = ("leg" + s, (.082 * m, .46, .004))
    J["foot" + s] = ("shin" + s, (.084 * m, .085, -.006))
    for i, f in enumerate(FINGERS):
        if f == "thumb":
            p, d, L = np.array([.022, -.008, .028]), np.array([.62, -.12, .72]), (.036, .030, .026)
        else:
            z = (.034, .011, -.012, -.034)[i - 1]
            p = np.array([.088 - abs(z - .008) * .16, .002, z])
            d = np.array([1, 0, z * 3.2])
            L = ((.036, .025, .021), (.040, .028, .022), (.036, .026, .021), (.029, .020, .018))[i - 1]
        d = d / np.linalg.norm(d)
        q = np.array([.545, 1.225, 0]) + p
        par = "hand" + s
        for k in range(3):
            n = f"{f}{k}{s}"
            J[n] = (par, tuple(q * (m, 1, 1)))
            par, q = n, q + d * L[k]
        TIPS[par] = tuple(q * (m, 1, 1))

HC = np.array([0, 1.475, .004])  # centro de la cabeza


def pal(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def part(name, prims, lo, hi, vox, color, color2=None, grad=(0, 0), spread=.018, deco=0, gloss=.1, glow=0., face=0, line=1.):
    c = pal(color)
    return dict(name=name, prims=prims, lo=lo, hi=hi, vox=vox, spread=spread,
                mat=dict(color=c, color2=pal(color2) if color2 else c, grad=grad, deco=deco,
                         gloss=gloss, glow=glow, face=face, line=line))


class _Shift(dict):
    quieto = False   # el creador usa siempre los hombros normales: el ancho se cambia después con los huesos

    def update(self, **k):
        if not self.quieto:
            super().update(**k)


SHIFT = _Shift(arm=0., leg=0.)  # ensancha hombros o cadera del personaje que se está esculpiendo


def shifted(n, p):
    m = {"L": 1, "R": -1}.get(n[-1], 0)
    k = "leg" if n[:-1] in ("leg", "shin", "foot") else "arm" if n[:-1] in ("arm", "fore", "hand") or n[:-2] in FINGERS else None
    return np.array(p, float) + ((SHIFT[k] * m, 0, 0) if m and k else 0)


def P(n):
    return shifted(n, J[n][1])


def hands(style, **kw):
    """style: 'soft' (piel), 'paw' (peludo) o 'bot' (piezas)."""
    out = []
    fat = {"soft": 1.0, "paw": 1.35, "bot": 1.12, "claw": 1.55}[style]
    for s, m in (("L", 1), ("R", -1)):
        M = np.array([m, 1, 1])
        w = np.array([.545 + SHIFT["arm"], 1.225, 0])
        h = "hand" + s
        pr = [cap((w + (-.03, 0, 0)) * M, (w + (.02, 0, 0)) * M, .021 * fat, .023 * fat, "fore" + s, .01),
              ell((w + (.05, 0, 0)) * M, (.048, .017 * fat, .044), h, .014),
              ell((w + (.03, -.007, .018)) * M, (.030, .016 * fat, .022), h, .012)]
        for f in FINGERS:
            for k in range(3):
                n = f"{f}{k}{s}"
                a = P(n)
                b = P(f"{f}{k + 1}{s}") if k < 2 else shifted(n, TIPS[n])
                r = {"thumb": .0125, "index": .0108, "middle": .0112, "ring": .0106, "pinky": .0094}[f] * fat
                r0, r1 = r * (1 - .07 * k), r * (1 - .07 * (k + 1))
                if style == "claw" and k == 2:
                    pr += [cap(a, b + (b - a) * .55, r0, .001, n, .001), ell(a, (r0 * .8,) * 3, n, .001)]
                elif style in ("bot", "claw"):
                    e = (b - a) * .12
                    pr.append(cap(a + e, b - e, r0, r0 * .92, n, .001))
                    pr.append(ell(a, (r0 * .72,) * 3, n, .001))
                else:
                    pr.append(cap(a, b, r0, r1, n, .006 if k else .012))
        lo, hi = np.array([.49 + SHIFT["arm"], 1.15, -.10]), np.array([.80 + SHIFT["arm"], 1.29, .15])
        if m < 0:
            lo[0], hi[0] = -hi[0], -lo[0]
        out.append(part(h, pr, lo, hi, .0052, spread=.0045, line=.6, **kw))
    return out


def both(fn):
    return [x for s, m in (("L", 1), ("R", -1)) for x in fn(s, m)]


def shoes(color, sole, robot=False):
    def up(s, m):
        a = P("foot" + s)
        return [cap(a + (0, .045, 0), a + (0, -.02, 0), .045, .047, "foot" + s, .02),
                ell(a + (.004 * m, -.040, .050), (.047, .043, .098), "foot" + s, .03),
                box(a + (0, -.085, .04), (.2, .035, .3), .001, "foot" + s, .004, "-")]

    def dn(s, m):
        a = P("foot" + s)
        return [cap(a + (0, -.066, -.022), a + (.004 * m, -.066, .098), .046, .047, "foot" + s, .01, flat=(1, .42))]
    # Cada zapato va en su malla: la resta de un pie no debe cortar el otro.
    out = []
    for s, m in (("L", 1), ("R", -1)):
        x = (.084 + SHIFT["leg"]) * m
        out.append(part("shoe" + s, up(s, m), (x - .08, .0, -.10), (x + .08, .19, .19), .0085, color, gloss=.35))
        out.append(part("sole" + s, dn(s, m), (x - .08, -.02, -.10), (x + .08, .06, .19), .0085, sole, gloss=.2))
    return out


def limb_prims(arm=(.05, .046, .05), leg=(.078, .062, .056), k=.03):
    a = both(lambda s, m: [cap(P("arm" + s) - (.03 * m, 0, 0), P("fore" + s), arm[0], arm[1], "arm" + s, k),
                           cap(P("fore" + s), P("hand" + s) - (.035 * m, 0, 0), arm[1], arm[2], "fore" + s, k)])
    l = both(lambda s, m: [cap(P("leg" + s) + (0, .01, 0), P("shin" + s), leg[0], leg[1], "leg" + s, k),
                           cap(P("shin" + s), P("foot" + s) + (0, .055, 0), leg[1], leg[2], "shin" + s, k)])
    return a, l


def head_shape(chin=1.0):
    return [ell(HC + (0, .018, -.008), (.116, .122, .120), "head", .03),
            ell(HC + (0, -.042, .022), (.088, .084 * chin, .088), "head", .05)]


# ------------------------------------------------------------------ Nova
def nova():
    arms, legs = limb_prims((.054, .055, .062), (.078, .070, .072))
    torso = [ell((0, 1.14, 0), (.138, .135, .098), "chest", .05), ell((0, .99, .002), (.130, .13, .100), "spine", .06),
             ell((0, .875, 0), (.142, .075, .108), "hips", .05)]
    hood = [torus((0, 1.265, -.022), .088, .036, "chest", .03, squash=.88), ell((0, 1.225, -.098), (.095, .085, .050), "chest", .04)]
    bangs = []
    for x0, x, y, r in ((-.050, -.108, -.030, .024), (-.044, -.088, .006, .026), (-.030, -.060, .026, .027), (-.016, -.036, .012, .026),
                        (.002, -.006, .034, .027), (.018, .030, .016, .027), (.030, .062, .034, .027), (.044, .092, .004, .026), (.050, .110, -.034, .024)):
        mid = HC + (x * .92, (y + .100) * .55 + .012, .128 - abs(x) * .50)
        bangs += [cap(HC + (x0, .098, .062), mid, r * .8, r, "head", .006),
                  cap(mid, HC + (x * 1.04 + .006, y, .128 - abs(x) * .62), r, .003, "head", .006)]
    back = both(lambda s, m: [
        cap(HC + (.102 * m, .05, .030), HC + (.120 * m, -.115, .050), .030, .004, "lock" + s, .010),
        cap(HC + (.085 * m, .02, -.085), HC + (.112 * m, -.135, -.060), .052, .005, "hair0", .010)])
    back += [cap(HC + (0, .02, -.10), HC + (0, -.155, -.105), .066, .006, "hair0", .010),
             cap(HC + (.045, .0, -.105), HC + (.055, -.165, -.09), .045, .004, "hair0", .008),
             cap(HC + (-.045, .0, -.105), HC + (-.055, -.160, -.09), .045, .004, "hair0", .008)]
    shell = [ell(HC + (0, .022, -.014), (.137, .140, .138), "head", .02),
             box(HC + (0, -.075, .13), (.106, .118, .125), .05, "head", .02, "-")]
    ahoge = [cap(HC + (0, .150, -.01), HC + (.020, .200, .012), .009, .007, "head", .012),
             cap(HC + (.020, .200, .012), HC + (.066, .186, .030), .007, .002, "head", .008)]
    extra = {"hair0": ("head", tuple(HC + (0, -.02, -.09))), "lockL": ("head", tuple(HC + (.11, .05, .035))),
             "lockR": ("head", tuple(HC + (-.11, .05, .035)))}
    spring = [("hair0", HC + (0, -.16, -.10), .30, 9), ("lockL", HC + (.122, -.10, .045), .42, 8), ("lockR", HC + (-.122, -.10, .045), .42, 8)]
    parts = [
        part("face", head_shape() + [ell(HC + (0, -.034, .112), (.010, .010, .012), "head", .015),
                                     cap((0, 1.23, -.005), (0, 1.40, -.005), .038, .036, "neck", .02)],
             (-.15, 1.2, -.15), (.15, 1.65, .16), .0085, "ffdcc8", "f7b9a4", (1.20, 1.38), face=1, gloss=.05, line=.7),
        part("hair", shell + bangs + back + ahoge, (-.19, 1.24, -.21), (.19, 1.74, .19), .0072, "35e0d0", "5b3df0", (1.31, 1.56), gloss=.30, deco=4),
        part("hoodie", torso + hood + arms, (-.60, .76, -.18), (.60, 1.36, .16), .0105, "f4f1ff", deco=1, gloss=.05),
        part("pocket", [box((0, .945, .098), (.082, .050, .022), .018, "spine", .01)],
             (-.11, .87, .05), (.11, 1.02, .15), .008, "d9d3f5", gloss=.05),
        part("pants", [ell((0, .845, 0), (.125, .085, .096), "hips", .05)] + legs, (-.2, .09, -.13), (.2, .95, .13), .0105, "2a2747", "3b3566", (.1, .85), deco=5),
    ] + hands("soft", color="ffdcc8") + shoes("ff5c8a", "ffffff")
    return dict(name="Nova", parts=parts, extra=extra, spring=spring, accent="35e0d0",
                face=dict(style=1, iris=pal("18b8c8"), iris2=pal("5b3df0"), brow=pal("3a3a9a"), eye=(.050, -.012), size=(.0275, .0335)))


# ------------------------------------------------------------------ Kitsu
def kitsu():
    arms, legs = limb_prims((.046, .042, .044), (.080, .056, .047))
    body = [ell((0, 1.13, 0), (.122, .130, .092), "chest", .05), ell((0, .98, .006), (.122, .13, .100), "spine", .06),
            ell((0, .87, 0), (.132, .085, .104), "hips", .05), cap((0, 1.22, -.005), (0, 1.38, 0), .052, .055, "neck", .03)]
    feet = both(lambda s, m: [cap(P("foot" + s) + (0, .05, 0), P("foot" + s) + (0, -.02, 0), .046, .046, "foot" + s, .03),
                              ell(P("foot" + s) + (.005 * m, -.045, .042), (.056, .042, .092), "foot" + s, .03)])
    head = [ell(HC + (0, .014, -.006), (.128, .118, .118), "head", .03), ell(HC + (0, -.032, .108), (.048, .038, .062), "head", .035)]
    head += both(lambda s, m: [ell(HC + (.085 * m, -.040, .030), (.062, .052, .062), "head", .035),
                               cap(HC + (.12 * m, -.045, .02), HC + (.175 * m, -.070, -.002), .036, .006, "head", .03)])
    ears = both(lambda s, m: [cap(HC + (.070 * m, .085, -.005), HC + (.118 * m, .235, -.012), .050, .010, "ear" + s, .02, flat=(2, .62))])
    inner = both(lambda s, m: [cap(HC + (.074 * m, .100, .022), HC + (.112 * m, .205, .006), .030, .005, "ear" + s, .004, flat=(2, .5))])
    pts = [(0, .88, -.09), (0, .85, -.20), (0, .88, -.31), (0, .97, -.40), (0, 1.09, -.44), (0, 1.22, -.42)]
    rad = [.035, .062, .086, .092, .074, .010]
    extra, spring, tail = {"earL": ("head", tuple(HC + (.07, .085, -.005))), "earR": ("head", tuple(HC + (-.07, .085, -.005)))}, [], []
    spring += [("earL", HC + (.118, .235, -.012), .55, 14), ("earR", HC + (-.118, .235, -.012), .55, 14)]
    for i in range(5):
        extra[f"tail{i}"] = (f"tail{i - 1}" if i else "hips", pts[i])
        spring.append((f"tail{i}", np.array(pts[i + 1]), .35, 7 - i * .6))
        tail.append(cap(pts[i], pts[i + 1], rad[i], rad[i + 1], f"tail{i}", .03))
    parts = [
        part("fur", body + arms + legs + feet, (-.60, .0, -.17), (.60, 1.46, .20), .0110, "ff8a3c", deco=2, gloss=.04),
        part("face", head, (-.21, 1.31, -.15), (.21, 1.64, .20), .0088, "ff8a3c", face=2, gloss=.04),
        part("ears", ears, (-.18, 1.50, -.08), (.18, 1.76, .07), .008, "ff8a3c", "3a2230", (1.72, 1.62), gloss=.04),
        part("inner", inner, (-.16, 1.52, -.05), (.16, 1.74, .07), .007, "ffc9b8", line=0),
        part("nose", [ell(HC + (0, -.018, .166), (.017, .012, .012), "head")], (-.03, 1.42, .14), (.03, 1.49, .20), .004, "2b1a26", gloss=.9, line=.5),
        part("tail", tail, (-.11, .75, -.56), (.11, 1.26, -.03), .0110, "ff8a3c", "fff4e6", (1.17, 1.08), gloss=.04),
        part("scarf", [torus((0, 1.268, .002), .072, .033, "chest", .02, squash=.95),
                       cap((.045, 1.25, .085), (.068, 1.10, .112), .030, .036, "chest", .02, flat=(2, .4))],
             (-.13, 1.04, -.13), (.13, 1.33, .16), .0085, "3ec7a8", "2a8f9c", (1.05, 1.25), gloss=.05),
        part("shorts", [ell((0, .865, 0), (.142, .080, .114), "hips", .04)] + both(lambda s, m: [
            cap(P("leg" + s), P("leg" + s) + (.004 * m, -.17, 0), .090, .084, "leg" + s, .03)]),
             (-.2, .55, -.14), (.2, .97, .14), .0105, "34406b", "46568c", (.6, .9)),
    ] + hands("paw", color="4a2a33")
    return dict(name="Kitsu", parts=parts, extra=extra, spring=spring, accent="ff8a3c",
                face=dict(style=2, iris=pal("ffc23d"), iris2=pal("c4501c"), brow=pal("7a2f1c"), eye=(.054, .012), size=(.0245, .0300)))


# ------------------------------------------------------------------ R-07
def r07():
    k = .002
    white = [box((0, 1.15, .0), (.132, .092, .092), .045, "chest", k), box((0, .865, 0), (.112, .052, .082), .035, "hips", k),
             ell(HC + (0, .012, -.006), (.138, .126, .128), "head", k)]
    white += both(lambda s, m: [
        ell(P("arm" + s) + (.012 * m, .008, 0), (.068, .066, .066), "arm" + s, k),
        cap(P("arm" + s) + (.085 * m, 0, 0), P("fore" + s) - (.045 * m, 0, 0), .041, .037, "arm" + s, k),
        cap(P("fore" + s) + (.050 * m, 0, 0), P("hand" + s) - (.035 * m, 0, 0), .043, .036, "fore" + s, k),
        cap(P("leg" + s) + (.006 * m, -.075, 0), P("shin" + s) + (0, .075, 0), .066, .054, "leg" + s, k),
        cap(P("shin" + s) + (0, -.065, 0), P("foot" + s) + (0, .075, 0), .058, .050, "shin" + s, k)])
    dark = [cap((0, .88, 0), (0, 1.09, 0), .066, .060, "spine", k), cap((0, 1.20, 0), (0, 1.39, 0), .036, .036, "neck", k)]
    dark += both(lambda s, m: [
        cap(P("arm" + s), P("fore" + s), .029, .029, "arm" + s, k), ell(P("fore" + s), (.039,) * 3, "fore" + s, k),
        cap(P("fore" + s), P("hand" + s), .027, .023, "fore" + s, k),
        ell(P("leg" + s), (.062,) * 3, "leg" + s, k), cap(P("leg" + s), P("shin" + s), .036, .036, "leg" + s, k),
        ell(P("shin" + s), (.050,) * 3, "shin" + s, k), cap(P("shin" + s), P("foot" + s), .034, .030, "shin" + s, k)])
    glow = [torus((0, .985, 0), .070, .006, "spine", k), ell((0, 1.165, .090), (.030, .030, .012), "chest", k),
            ell(HC + (.02, .262, -.02), (.016,) * 3, "ant", k)]
    glow += both(lambda s, m: [torus(P("fore" + s) + (.125 * m, 0, 0), .0385, .006, "fore" + s, k, axis=0),
                               torus(P("arm" + s) + (.115 * m, 0, 0), .0400, .005, "arm" + s, k, axis=0),
                               torus(P("shin" + s) + (0, -.17, 0), .0545, .006, "shin" + s, k),
                               torus(HC + (.139 * m, .01, -.005), .030, .007, "head", k, axis=0)])
    ear = both(lambda s, m: [cap(HC + (.120 * m, .01, -.005), HC + (.146 * m, .01, -.005), .042, .038, "head", k)])
    ear.append(cap(HC + (.0, .12, -.02), HC + (.02, .25, -.02), .006, .005, "ant", k))
    parts = [
        part("shell", white, (-.52, .10, -.16), (.52, 1.64, .16), .0100, "eef2fb", spread=.0015, deco=3, gloss=.8),
        part("frame", dark, (-.58, .06, -.12), (.58, 1.42, .12), .0095, "2b3044", spread=.006, gloss=.6),
        part("ear", ear, (-.20, 1.42, -.08), (.20, 1.76, .06), .007, "4a5170", spread=.002, gloss=.7),
        part("face", [ell(HC + (0, .002, .034), (.112, .086, .104), "head", k)], (-.13, 1.36, -.09), (.13, 1.58, .16), .008, "0a0d18", face=3, gloss=1., line=0),
        part("glow", glow, (-.52, .22, -.10), (.52, 1.78, .13), .0062, "38c8ff", spread=.0015, glow=2.2, line=0),
    ] + hands("bot", color="4a5170", gloss=.6) + shoes("eef2fb", "2b3044")
    return dict(name="R-07", parts=parts, extra={"ant": ("head", tuple(HC + (0, .12, -.02)))},
                spring=[("ant", HC + (.02, .25, -.02), .7, 20)], accent="38c8ff",
                face=dict(style=3, iris=pal("38c8ff"), iris2=pal("9ff0ff"), brow=pal("38c8ff"), eye=(.045, .004), size=(.020, .028)))


# ------------------------------------------------------------------ piezas comunes de las chicas
def girl_face(skin, shade):
    return part("face", head_shape() + [ell(HC + (0, -.034, .112), (.010, .010, .012), "head", .015),
                                        cap((0, 1.22, -.005), (0, 1.40, -.005), .036, .034, "neck", .02)],
                (-.15, 1.17, -.15), (.15, 1.65, .16), .0085, skin, shade, (1.20, 1.38), face=1, gloss=.05, line=.7)


def fringe(tips, r=.026, z=.128):
    """Flequillo: lista de (x inicio, x punta, y punta)."""
    out = []
    for x0, x, y in tips:
        mid = HC + (x * .92, (y + .100) * .55 + .012, z - abs(x) * .50)
        out += [cap(HC + (x0, .098, .062), mid, r * .8, r, "head", .006), cap(mid, HC + (x * 1.04, y, z - abs(x) * .62), r, .003, "head", .006)]
    return out


def scalp(cut=-.075):
    return [ell(HC + (0, .022, -.014), (.137, .140, .138), "head", .02), box(HC + (0, cut, .13), (.106, .118, .125), .05, "head", .02, "-")]


def slim_torso():
    return [ell((0, 1.145, 0), (.116, .118, .086), "chest", .05), ell((0, 1.00, 0), (.094, .13, .078), "spine", .06),
            ell((0, .875, 0), (.122, .080, .098), "hips", .05)]


def skirt(length, flare, color, color2, deco, name="skirt", fat=0.):
    y = .90 - length
    pr = [cap((0, .945, 0), (0, .86, 0), .092 + fat, .128 + fat, "hips", .04)]
    pr += both(lambda s, m: [cap((.050 * m, .86, 0), (.070 * m, y + .02, 0), .092 + fat, flare, "leg" + s, .05)])
    pr.append(box((0, y - .20, 0), (.5, .20, .5), .001, "hips", .006, "-"))
    return part(name, pr, (-.28, y - .03, -.24), (.28, 1.05, .24), .0098, color, color2, (y, .92), spread=.03, deco=deco, gloss=.05)


def chain(names, parent, pts, stiff, freq):
    """Cadena con física: huesos nuevos y sus muelles."""
    ex, sp = {}, []
    for i, n in enumerate(names):
        ex[n] = (names[i - 1] if i else parent, tuple(map(float, pts[i])))
        sp.append((n, np.array(pts[i + 1], float), stiff, freq - i * .8))
    return ex, sp


# ------------------------------------------------------------------ Luna: gata gótica
def luna():
    arms, legs = limb_prims((.043, .038, .040), (.068, .052, .044))
    ex, sp = chain(("hairA", "hairB"), "head", [HC + (0, .0, -.09), HC + (0, -.16, -.125), HC + (0, -.36, -.13)], .45, 8)
    hair = scalp() + fringe([(-.050, -.104, -.020), (-.040, -.078, .010), (-.026, -.050, .014), (-.010, -.020, .016), (.010, .012, .016),
                             (.026, .044, .014), (.040, .074, .010), (.050, .104, -.020)])
    for x in (-.085, -.045, 0, .045, .085):
        z = -.095 - .02 * (1 - abs(x) / .085)
        hair += [cap(HC + (x, .02, z + .02), HC + (x * 1.15, -.16, z - .012), .050, .044, "hairA", .02),
                 cap(HC + (x * 1.15, -.16, z - .012), HC + (x * 1.25, -.33 - .03 * (x == 0), z - .010), .044, .006, "hairB", .012)]
    hair += both(lambda s, m: [cap(HC + (.104 * m, .05, .025), HC + (.122 * m, -.20, .050), .028, .005, "lock" + s, .010)])
    for s, m in (("L", 1), ("R", -1)):
        ex["lock" + s] = ("head", tuple(HC + (.105 * m, .05, .03)))
        ex["ear" + s] = ("head", tuple(HC + (.075 * m, .115, -.005)))
        sp += [("lock" + s, HC + (.122 * m, -.20, .05), .45, 8), ("ear" + s, HC + (.105 * m, .215, 0), .55, 15)]
    ears = both(lambda s, m: [cap(HC + (.072 * m, .100, -.005), HC + (.108 * m, .215, 0), .044, .008, "ear" + s, .02, flat=(2, .55))])
    inner = both(lambda s, m: [cap(HC + (.075 * m, .112, .016), HC + (.103 * m, .188, .010), .025, .005, "ear" + s, .004, flat=(2, .5))])
    pts = [(0, .90, -.085), (0, .84, -.17), (.03, .80, -.26), (.05, .86, -.35), (.03, .98, -.39), (-.01, 1.10, -.37)]
    e2, s2 = chain([f"tail{i}" for i in range(5)], "hips", pts, .35, 8)
    ex.update(e2)
    sp += s2
    tail = [cap(pts[i], pts[i + 1], .021, .021 if i < 4 else .017, f"tail{i}", .01) for i in range(5)]
    parts = [
        girl_face("ffe6dc", "f2b3b8"),
        part("hair", hair, (-.20, 1.05, -.24), (.20, 1.70, .19), .0078, "3a2a5e", "8b3fd0", (1.12, 1.45), gloss=.40, deco=4),
        part("ears", ears, (-.17, 1.52, -.07), (.17, 1.74, .07), .007, "3a2a5e", gloss=.1),
        part("inner", inner, (-.15, 1.54, -.03), (.15, 1.70, .06), .006, "ff9ec0", line=0),
        part("tail", tail, (-.06, .74, -.46), (.10, 1.16, -.05), .0080, "3a2a5e", "8b3fd0", (1.02, 1.10)),
        part("dress", slim_torso() + arms, (-.60, .78, -.14), (.60, 1.30, .14), .0100, "2b2038", deco=6, gloss=.15),
        skirt(.25, .118, "2b2038", "4a2a6a", 6),
        part("collar", [torus((0, 1.262, .002), .050, .013, "chest", .01, squash=.95)], (-.08, 1.22, -.08), (.08, 1.30, .08), .006, "ffffff"),
        part("bell", [ell((0, 1.236, .078), (.017, .017, .015), "chest")], (-.03, 1.20, .05), (.03, 1.27, .11), .0045, "ffc83a", gloss=1., line=.6),
        part("bow", both(lambda s, m: [cap((.006 * m, 1.212, .083), (.044 * m, 1.222 , .078), .006, .019, "chest", .004, flat=(2, .5))]),
             (-.08, 1.18, .04), (.08, 1.26, .12), .005, "c0265e", line=.6),
        part("legs", legs, (-.2, .09, -.12), (.2, .95, .12), .0100, "4a3a62", "241a34", (.25, .6), gloss=.2),
    ] + hands("soft", color="ffe6dc") + shoes("2b2038", "c0265e")
    return dict(name="Luna", parts=parts, extra=ex, spring=sp, accent="b45cff",
                face=dict(style=1, iris=pal("ffb52e"), iris2=pal("a0308a"), brow=pal("4a2a6e"), eye=(.050, -.012), size=(.0275, .0325)))


# ------------------------------------------------------------------ Akari: coletas y chispa
def akari():
    arms, legs = limb_prims((.050, .048, .052), (.070, .053, .046))
    hair = scalp() + fringe([(-.050, -.106, -.034), (-.042, -.080, .012), (-.026, -.056, .030), (-.012, -.026, .004), (.004, .008, .036),
                             (.022, .038, .012), (.036, .066, .034), (.050, .104, -.030)])
    ex, sp = {}, []
    ties = []
    for s, m in (("L", 1), ("R", -1)):
        p = [HC + (.125 * m, .075, -.03), HC + (.215 * m, .02, -.045), HC + (.245 * m, -.13, -.045), HC + (.215 * m, -.30, -.02)]
        a, b = chain([f"twin{i}{s}" for i in range(3)], "head", p, .32, 8.5)
        ex.update(a)
        sp += b
        hair += [cap(p[0], p[1], .026, .050, f"twin0{s}", .015), cap(p[1], p[2], .050, .054, f"twin1{s}", .02), cap(p[2], p[3], .054, .004, f"twin2{s}", .02),
                 cap(p[2] + (.02 * m, .02, 0), p[3] + (.05 * m, .05, .01), .035, .003, f"twin2{s}", .008)]
        ties += [cap(p[0] + (.010 * m, .045, 0), p[0] + (.010 * m, -.035, 0), .020, .020, "head", .01), ell(p[0] + (.015 * m, .0, .026), (.022, .022, .018), "head", .01)]
        hair.append(cap(HC + (.104 * m, .04, .030), HC + (.116 * m, -.105, .055), .024, .003, "head", .010))
    torso = [ell((0, 1.14, 0), (.130, .125, .095), "chest", .05), ell((0, 1.02, 0), (.118, .115, .092), "spine", .06), torus((0, 1.245, -.010), .070, .026, "chest", .03, squash=.9)]
    parts = [
        girl_face("ffd2ae", "f7b08f"),
        part("hair", hair, (-.33, 1.14, -.17), (.33, 1.70, .19), .0082, "ffc744", "ff6f3c", (1.20, 1.46), gloss=.35, deco=4),
        part("ties", ties, (-.19, 1.46, -.09), (.19, 1.64, .06), .0065, "ff3355", gloss=.4),
        part("jacket", torso + arms, (-.60, .88, -.15), (.60, 1.32, .15), .0102, "ff4a4a", deco=7, gloss=.15),
        skirt(.21, .122, "2c3f8f", "3b55b8", 8),
        part("legs", legs, (-.2, .09, -.12), (.2, .95, .12), .0100, "ffd2ae", "f8f6ff", (.56, .565), deco=9),
        part("hips", [ell((0, .86, 0), (.115, .075, .092), "hips")], (-.14, .76, -.12), (.14, .95, .12), .010, "2c3f8f"),
    ] + hands("soft", color="ffd2ae") + shoes("ffc936", "ff4a4a")
    return dict(name="Akari", parts=parts, extra=ex, spring=sp, accent="ffb02e",
                face=dict(style=1, iris=pal("ff7a2e"), iris2=pal("b01e3c"), brow=pal("a85a1e"), eye=(.050, -.012), size=(.0290, .0345)))


# ------------------------------------------------------------------ Vera: netrunner con brazo de cromo
def vera():
    arms, legs = limb_prims((.049, .046, .050), (.070, .058, .056))
    hair = scalp() + fringe([(-.030, -.108, -.060), (-.020, -.092, -.020), (-.004, -.066, .000), (.014, -.034, .018), (.030, .004, .030),
                             (.042, .044, .034), (.050, .082, .014), (.052, .110, -.045)])
    hair += [cap(HC + (.05 * i, .02, -.10 + abs(i) * .012), HC + (.056 * i, -.095 + .012 * abs(i), -.108 + abs(i) * .02), .050, .010, "hair0", .012) for i in (-2, -1, 0, 1, 2)]
    hair += [cap(HC + (-.104, .05, .02), HC + (-.120, -.150, .055), .032, .004, "lockR", .010), cap(HC + (.104, .05, .02), HC + (.118, -.075, .05), .028, .005, "lockL", .010)]
    ex = {"hair0": ("head", tuple(HC + (0, -.01, -.09))), "lockL": ("head", tuple(HC + (.105, .05, .03))), "lockR": ("head", tuple(HC + (-.105, .05, .03)))}
    sp = [("hair0", HC + (0, -.12, -.10), .45, 11), ("lockL", HC + (.118, -.075, .05), .5, 11), ("lockR", HC + (-.12, -.15, .055), .45, 9)]
    phones = [torus(HC + (0, .012, -.010), .150, .011, "head", .004, axis=2), box(HC + (0, -.16, -.01), (.2, .16, .1), .002, "head", .004, "-")]
    phones += both(lambda s, m: [cap(HC + (.128 * m, .0, -.010), HC + (.152 * m, .0, -.010), .040, .036, "head", .004)])
    glow = both(lambda s, m: [torus(HC + (.153 * m, .0, -.010), .026, .005, "head", .001, axis=0)])
    glow += [torus((0, .905, 0), .108, .006, "hips", .001, squash=.82)]
    glow += [torus(P("foreL") + (d, 0, 0), .052, .0045, "foreL", .001, axis=0) for d in (.05, .09, .13)]
    jacket = [ell((0, 1.150, 0), (.128, .110, .094), "chest", .05), torus((0, 1.255, -.012), .070, .030, "chest", .03, squash=.9), ell((0, 1.06, 0), (.116, .07, .090), "chest", .04)]
    parts = [
        girl_face("c98a68", "9a5a48"),
        part("hair", hair, (-.19, 1.27, -.20), (.19, 1.70, .19), .0076, "eef0ff", "ff3ea5", (1.33, 1.45), gloss=.35, deco=4),
        part("phones", phones, (-.20, 1.40, -.08), (.20, 1.68, .06), .0075, "262a3c", gloss=.7),
        part("glow", glow, (-.50, .87, -.14), (.50, 1.56, .14), .0062, "ff3ea5", spread=.0015, glow=1.9, line=0),
        part("jacket", jacket + arms, (-.60, .96, -.15), (.60, 1.33, .15), .0102, "23263a", deco=10, gloss=.45),
        part("top", [ell((0, 1.00, 0), (.094, .13, .078), "spine", .06), ell((0, .875, 0), (.120, .072, .096), "hips", .05)], (-.15, .78, -.12), (.15, 1.15, .12), .010, "4b5074", "33364f", (.90, .93)),
        part("pants", [ell((0, .85, 0), (.120, .08, .094), "hips", .05)] + legs, (-.2, .09, -.13), (.2, .95, .13), .0105, "4a4f6e", "343850", (.1, .85), deco=5),
    ] + hands("bot", color="8d95b5", gloss=.9)[:1] + hands("soft", color="c98a68")[1:] + shoes("23263a", "ff3ea5")
    return dict(name="Vera", parts=parts, extra=ex, spring=sp, accent="ff3ea5",
                face=dict(style=1, iris=pal("e83ec8"), iris2=pal("4a1f9e"), brow=pal("6a6a8a"), eye=(.050, -.012), size=(.0275, .0300)))


# ------------------------------------------------------------------ OMEGA: tres metros de mala leche
def omega():
    SHIFT.update(arm=.085, leg=.035)
    k = .002
    A = lambda n: P(n)
    armor = [box((0, 1.165, .010), (.178, .105, .115), .030, "chest", k), box((0, 1.060, .012), (.120, .045, .095), .020, "chest", k), box((0, .875, 0), (.125, .055, .092), .020, "hips", k),
             box((0, .800, .070), (.045, .070, .030), .012, "hips", k, R=rot(x=-8)), cap((0, 1.235, -.045), (0, 1.315, -.055), .085, .062, "chest", .02)]
    armor += both(lambda s, m: [
        box(A("arm" + s) + (.020 * m, .038, 0), (.098, .066, .098), .028, "arm" + s, k, R=rot(z=-14 * m)),
        cap(A("arm" + s) + (.050 * m, .085, 0), A("arm" + s) + (.110 * m, .205, -.010), .026, .001, "arm" + s, k),
        cap(A("arm" + s) + (-.010 * m, .085, 0), A("arm" + s) + (.020 * m, .180, -.010), .021, .001, "arm" + s, k),
        cap(A("fore" + s) + (.045 * m, 0, 0), A("hand" + s) - (.030 * m, 0, 0), .060, .070, "fore" + s, k),
        cap(A("fore" + s) + (.030 * m, .045, -.02), A("fore" + s) + (-.080 * m, .115, -.05), .026, .001, "fore" + s, k),
        box(A("leg" + s) + (.012 * m, -.180, .006), (.076, .120, .082), .028, "leg" + s, k),
        box(A("shin" + s) + (0, .005, .052), (.052, .058, .026), .016, "shin" + s, k), cap(A("shin" + s) + (0, .040, .070), A("shin" + s) + (0, .120, .115), .022, .001, "shin" + s, k),
        box(A("shin" + s) + (0, -.205, .002), (.070, .120, .078), .024, "shin" + s, k)])
    skull = [ell(HC + (0, .020, -.012), (.112, .118, .125), "head", k), box(HC + (0, -.075, .050), (.066, .048, .066), .018, "head", k), box(HC + (0, .062, .080), (.100, .016, .052), .008, "head", k, R=rot(x=18))]
    skull += both(lambda s, m: [cap(HC + (.085 * m, .080, -.01), HC + (.175 * m, .150, .00), .034, .024, "head", .01), cap(HC + (.175 * m, .150, .0), HC + (.190 * m, .300, .035), .024, .001, "head", .01),
                                box(HC + (.098 * m, -.050, .020), (.018, .060, .052), .008, "head", k)])
    dark = [cap((0, .88, 0), (0, 1.09, 0), .075, .080, "spine", k), cap((0, 1.20, 0), (0, 1.39, 0), .046, .046, "neck", k)]
    dark += [torus((0, y, 0), .078, .014, "spine", k) for y in (.945, .985, 1.02)]
    dark += both(lambda s, m: [cap(A("arm" + s) - (.05 * m, 0, 0), A("fore" + s), .045, .042, "arm" + s, k), ell(A("fore" + s), (.054,) * 3, "fore" + s, k), cap(A("fore" + s), A("hand" + s), .036, .034, "fore" + s, k),
                               cap(A("arm" + s) + (.06 * m, -.035, .03), A("fore" + s) + (-.02 * m, -.035, .03), .011, .011, "arm" + s, k),
                               ell(A("leg" + s), (.075,) * 3, "leg" + s, k), cap(A("leg" + s), A("shin" + s), .048, .046, "leg" + s, k), ell(A("shin" + s), (.058,) * 3, "shin" + s, k), cap(A("shin" + s), A("foot" + s), .044, .038, "shin" + s, k)])
    glow = [ell((0, 1.165, .118), (.040, .040, .016), "chest", k)]
    glow += both(lambda s, m: [box((.090 * m, 1.165, .122), (.032, .005, .008), .002, "chest", k, R=rot(z=-28 * m)), box((.098 * m, 1.140, .122), (.026, .005, .008), .002, "chest", k, R=rot(z=-28 * m)),
                               torus(A("hand" + s) - (.055 * m, 0, 0), .068, .006, "fore" + s, k, axis=0), torus(A("shin" + s) + (0, .058, 0), .048, .007, "shin" + s, k),
                               box(A("shin" + s) + (0, -.19, .080), (.006, .070, .006), .002, "shin" + s, k)])
    parts = [
        part("armor", armor, (-.73, .08, -.17), (.73, 1.47, .20), .0105, "6e1f2a", "24161f", (.1, 1.2), spread=.0015, deco=11, gloss=.75),
        part("frame", dark, (-.68, .06, -.13), (.68, 1.42, .13), .0098, "1b1a22", spread=.006, gloss=.6),
        part("face", skull, (-.22, 1.33, -.16), (.22, 1.79, .17), .0076, "6e1f2a", "24161f", (1.36, 1.62), face=4, gloss=.7, spread=.002),
        part("glow", glow, (-.66, .18, -.12), (.66, 1.27, .16), .0062, "ff2418", spread=.0015, glow=2.4, line=0),
    ] + hands("claw", color="1b1a22", gloss=.7) + shoes("4a1c26", "1b1a22")
    return dict(name="OMEGA", parts=parts, extra={}, spring=[], accent="ff3020", scale=1.36, head=.86, gap=.62, sole=1.0,
                face=dict(style=4, iris=pal("ff3020"), iris2=pal("ffb050"), brow=pal("401015"), eye=(.045, .010), size=(.030, .010)))


# ------------------------------------------------------------------ Violeta: la de la buena suerte
def violeta():
    arms, legs = limb_prims((.050, .050, .056), (.070, .053, .046))
    hair = scalp() + fringe([(-.050, -.106, -.045), (-.040, -.082, .002), (-.024, -.056, .012), (-.006, -.026, .000), (.012, .008, .022),
                             (.028, .044, .020), (.042, .080, .010), (.050, .106, -.045)])
    hair += [cap(HC + (.052 * i, .02, -.10 + abs(i) * .012), HC + (.058 * i, -.115 + .010 * abs(i), -.095 + abs(i) * .022), .052, .010, "hair0", .014) for i in (-2, -1, 0, 1, 2)]
    hair += both(lambda s, m: [cap(HC + (.104 * m, .05, .020), HC + (.112 * m, -.120, .050), .034, .004, "lock" + s, .012)])
    ex = {"hair0": ("head", tuple(HC + (0, -.01, -.09)))}
    sp = [("hair0", HC + (0, -.13, -.09), .45, 11)]
    for s, m in (("L", 1), ("R", -1)):
        ex["lock" + s] = ("head", tuple(HC + (.105 * m, .04, .025)))
        sp.append(("lock" + s, HC + (.112 * m, -.12, .05), .45, 10))
    clip = HC + (.098, .062, .092)
    clover = [ell(clip + (x, y, -abs(x) * .4), (.016, .016, .009), "head", .003) for x, y in ((.013, .013), (-.013, .013), (.013, -.013), (-.013, -.013))]
    vest = slim_torso()
    parts = [
        girl_face("ffe0cc", "f5b3a0"),
        part("hair", hair, (-.19, 1.25, -.20), (.19, 1.70, .19), .0076, "2c2250", "5a36a8", (1.30, 1.50), gloss=.45, deco=4),
        part("band", [torus(HC + (0, .010, .012), .146, .009, "head", .004, axis=2), box(HC + (0, -.15, .01), (.2, .16, .1), .002, "head", .004, "-")],
             (-.18, 1.46, -.03), (.18, 1.66, .06), .0065, "c79af0", gloss=.5, line=.6),
        part("clover", clover, (.04, 1.48, .04), (.16, 1.60, .14), .0045, "a45cff", gloss=.9, line=.6),
        part("sleeves", arms, (-.60, 1.12, -.10), (.60, 1.32, .10), .0095, "f4f6ff", deco=14),
        part("collar", [torus((0, 1.255, .002), .054, .017, "chest", .01, squash=.95)], (-.09, 1.21, -.09), (.09, 1.30, .09), .006, "ffffff"),
        part("vest", [ell((0, 1.145, 0), (.128, .118, .095), "chest", .05), ell((0, 1.00, 0), (.104, .13, .088), "spine", .06), ell((0, .885, 0), (.125, .07, .102), "hips", .05)],
             (-.17, .83, -.13), (.17, 1.29, .13), .0090, "7a35c0", "6426a8", (.95, 1.2), deco=12, gloss=.15),
        skirt(.145, .126, "7a35c0", "6426a8", 16, "peplum", .010),
        skirt(.25, .116, "3a2166", "2c1850", 13),
        part("bow", both(lambda s, m: [cap((.006 * m, 1.208, .098), (.052 * m, 1.220, .090), .007, .021, "chest", .004, flat=(2, .5)),
                                       cap((.006 * m, 1.204, .098), (.034 * m, 1.150, .102), .006, .009, "chest", .004, flat=(2, .5))]),
             (-.09, 1.12, .06), (.09, 1.26, .13), .005, "1c1826", line=.6),
        part("gem", [ell((0, 1.208, .106), (.015, .015, .012), "chest")], (-.03, 1.18, .08), (.03, 1.24, .14), .004, "a43cff", gloss=1., line=.6),
        part("legs", legs, (-.2, .09, -.12), (.2, .95, .12), .0100, "ffe0cc", "fafbff", (.60, .605), deco=15),
        part("hips", [ell((0, .86, 0), (.112, .072, .090), "hips")], (-.14, .76, -.12), (.14, .95, .12), .010, "2c1850"),
    ] + hands("soft", color="ffe0cc") + shoes("5a3a2c", "2e1d18")
    return dict(name="Violeta", parts=parts, extra=ex, spring=sp, accent="a45cff",
                face=dict(style=1, iris=pal("a24dff"), iris2=pal("4a1f9e"), brow=pal("3a2a5e"), eye=(.050, -.012), size=(.0285, .0335)))


# ------------------------------------------------------------------ Crush: gafas, perilla y mucha confianza
def crush():
    SHIFT.update(arm=.018, leg=.004)
    arms, legs = limb_prims((.050, .046, .040), (.080, .068, .062))
    torso = [ell((0, 1.14, 0), (.150, .130, .100), "chest", .05), ell((0, 1.00, .002), (.134, .13, .102), "spine", .06), ell((0, .885, 0), (.138, .070, .106), "hips", .05)]
    sleeves = both(lambda s, m: [cap(P("arm" + s) - (.03 * m, 0, 0), P("arm" + s) + (.135 * m, 0, 0), .062, .066, "arm" + s, .035),
                                 box(P("arm" + s) + (.245 * m, 0, 0), (.09, .12, .12), .002, "arm" + s, .006, "-")])
    face = [ell(HC + (0, .018, -.008), (.116, .122, .120), "head", .03), ell(HC + (0, -.052, .016), (.104, .082, .092), "head", .05),
            ell(HC + (0, -.030, .114), (.015, .017, .018), "head", .012), cap((0, 1.23, -.005), (0, 1.40, -.005), .044, .042, "neck", .02)]
    face += both(lambda s, m: [ell(HC + (.119 * m, -.018, -.004), (.014, .026, .018), "head", .008)])
    hair = [ell(HC + (0, .034, -.018), (.134, .130, .134), "head", .02), box(HC + (0, -.055, .13), (.112, .118, .118), .05, "head", .02, "-"),
            box(HC + (0, -.19, 0), (.2, .10, .2), .02, "head", .02, "-")]
    # la raya va a su izquierda y el tupé cae hacia su derecha
    for y0, z0, x, y, z, r in ((.105, .070, -.172, .058, .062, .040), (.128, .050, -.176, .100, .020, .046), (.140, .010, -.160, .142, -.020, .048),
                               (.098, .092, -.128, .040, .098, .034), (.092, .100, -.070, .052, .122, .032)):
        mid = HC + ((.062 + x) * .42, max(y0, y) + .034, (z0 + z) / 2 + .010)
        hair += [cap(HC + (.066, y0 - .012, z0), mid, r * .8, r, "tuft", .012), cap(mid, HC + (x, y, z), r, .004, "tuft", .012)]
    hair += [cap(HC + (.055, .105, .070), HC + (.122, .040, .070), .036, .012, "head", .012), cap(HC + (.060, .12, .0), HC + (.146, .050, -.010), .044, .008, "head", .014),
             cap(HC + (-.02, .155, -.03), HC + (.030, .206, -.045), .026, .003, "tuft", .010), cap(HC + (.075, .03, -.08), HC + (.128, -.070, -.085), .050, .005, "head", .012),
             cap(HC + (-.075, .03, -.08), HC + (-.128, -.070, -.085), .050, .005, "head", .012), cap(HC + (0, .02, -.09), HC + (.01, -.100, -.128), .064, .006, "head", .012)]
    beard = [ell(HC + (0, -.114, .080), (.036, .022, .030), "head", .008)]
    beard += [cap(HC + (x, -.112, .090), HC + (x * 1.25, y, .088), .015, .002, "head", .005) for x, y in ((-.028, -.140), (-.010, -.154), (.010, -.151), (.028, -.138))]
    beard += [cap(HC + (0, -.100, .098), HC + (0, -.122, .098), .009, .014, "head", .006)]

    def rim(s, m):
        a, b, z = .046, .036, .124
        c = HC + (.054 * m, -.012, 0)
        q = [c + (x * a, y * b, z - (.010 if x * m > 0 else 0)) for x, y in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        return [cap(q[i], q[(i + 1) % 4], .0052, .0052, "head", .003) for i in range(4)] + [
            cap(c + (a * m, b * .55, z - .010), HC + (.124 * m, .008, .010), .0048, .0044, "head", .003)]
    rims = both(rim) + [cap(HC + (-.010, -.004, .124), HC + (.010, -.004, .124), .0050, .0050, "head", .003)]
    parts = [
        part("face", face, (-.16, 1.18, -.15), (.16, 1.65, .17), .0085, "ffd9b8", "f0b08c", (1.20, 1.38), face=5, gloss=.05, line=.7),
        part("hair", hair, (-.22, 1.32, -.20), (.21, 1.73, .19), .0078, "7a4a2c", "4c2a1a", (1.62, 1.42), gloss=.30, deco=4),
        part("beard", beard, (-.07, 1.28, .02), (.07, 1.41, .14), .0050, "5a3420", gloss=.1, line=.6),
        part("glasses", rims, (-.15, 1.40, -.02), (.15, 1.53, .15), .0042, "2f3d4c", gloss=.9, line=.5),
        part("arms", arms, (-.60, 1.13, -.10), (.60, 1.32, .10), .0095, "ffd9b8"),
        part("shirt", torso + sleeves, (-.33, .80, -.15), (.33, 1.34, .15), .0102, "ff8a1e", "f27612", (.9, 1.2), deco=17, gloss=.04),
        part("collar", [torus((0, 1.262, .000), .070, .015, "chest", .01, squash=.92)], (-.10, 1.22, -.09), (.10, 1.30, .09), .0065, "ffffff"),
        part("pants", [ell((0, .845, 0), (.128, .082, .098), "hips", .05)] + legs, (-.2, .09, -.13), (.2, .95, .13), .0105, "34507e", "2a3f66", (.1, .85)),
    ] + hands("soft", color="ffd9b8") + shoes("8a4a2a", "f4efe6")
    return dict(name="Crush", parts=parts, extra={"tuft": ("head", tuple(HC + (.03, .11, .01)))}, spring=[("tuft", HC + (-.13, .13, .03), .55, 13)], accent="ff9a3c",
                face=dict(style=1, iris=pal("9a6238"), iris2=pal("4a2a18"), brow=pal("3c2214"), eye=(.050, -.012), size=(.0250, .0285)))


# ------------------------------------------------------------------ Alma: adulta, proporciones realistas
def alma():
    SHIFT.update(arm=.022, leg=.004)
    arms, legs = limb_prims((.045, .039, .036), (.076, .056, .046))
    # raya al lado, ondas hasta los hombros
    hair = scalp(-.070) + fringe([(.030, -.112, -.075), (.034, -.100, -.030), (.040, -.078, .022), (.046, -.048, .058), (.052, .098, -.020), (.056, .114, -.075)], r=.028)
    ex, sp = {}, []
    for n, x, z, end in (("wave0", 0, -.10, -.30), ("wave1", .075, -.085, -.29), ("wave2", -.075, -.085, -.29), ("wave3", .118, -.010, -.25), ("wave4", -.118, -.010, -.25)):
        p = [HC + (x, .03, z), HC + (x * 1.14, -.11, z - .012), HC + (x * 1.04, end * .72, z + .004), HC + (x * 1.18, end, z - .010)]
        ex[n] = ("head", tuple(p[0]))
        sp.append((n, p[3], .50, 9))
        hair += [cap(p[0], p[1], .050, .046, n, .016), cap(p[1], p[2], .046, .036, n, .016), cap(p[2], p[3], .036, .006, n, .012)]
    ex["figura"] = ("chest", (0, 1.150, .030))
    knit = [ell((0, 1.150, -.004), (.128, .118, .084), "chest", .05), ell((0, 1.02, 0), (.102, .12, .080), "spine", .06), ell((0, .885, 0), (.126, .072, .096), "hips", .05),
            cap((0, 1.24, -.004), (0, 1.315, -.004), .050, .044, "neck", .025), ell((0, 1.140, .050), (.098, .056, .052), "figura", .05)]
    parts = [
        part("face", [ell(HC + (0, .018, -.008), (.114, .122, .118), "head", .03), ell(HC + (0, -.052, .020), (.080, .092, .086), "head", .05),
                      ell(HC + (0, -.030, .110), (.010, .016, .015), "head", .013), cap((0, 1.22, -.005), (0, 1.40, -.005), .036, .035, "neck", .02)],
             (-.15, 1.17, -.15), (.15, 1.65, .16), .0085, "f6cdb2", "e0a084", (1.20, 1.38), face=1, gloss=.05, line=.7),
        part("hair", hair, (-.22, 1.13, -.21), (.22, 1.70, .19), .0078, "5a3526", "8a5234", (1.18, 1.42), gloss=.30, deco=4),
        part("knit", knit + arms, (-.60, .79, -.14), (.60, 1.34, .16), .0098, "b5482f", "9c3b28", (.85, 1.2), gloss=.04),
        part("pants", [ell((0, .845, 0), (.124, .080, .096), "hips", .05)] + legs, (-.2, .09, -.13), (.2, .95, .13), .0100, "2b3a5a", "22304c", (.1, .85)),
        part("belt", [torus((0, .868, 0), .122, .010, "hips", .002, squash=.80)], (-.16, .84, -.13), (.16, .90, .13), .0065, "3a2418", gloss=.5, line=.6),
    ] + hands("soft", color="f6cdb2") + shoes("4a2c1e", "241610")
    return dict(name="Alma", parts=parts, extra=ex, spring=sp, accent="ff8a5c", scale=1.10, head=.88, gap=.55,
                face=dict(style=1, iris=pal("5f8f6a"), iris2=pal("2f4a3a"), brow=pal("3e2418"), eye=(.047, -.010), size=(.0225, .0195)))


# ------------------------------------------------------------------ Sona: la chica planeta, personaje de @NosiaDelia. Es menor
def band(c, R0, w, h, bone, tilt, rise):
    """Aro plano inclinado hacia un lado (tilt) y con la parte de delante levantada (rise)."""
    c, (ca, sa), (cb, sb) = np.array(c, float), (np.cos(tilt), np.sin(tilt)), (np.cos(rise), np.sin(rise))

    def fn(p):
        q = p - c
        x, y = q[:, 0] * ca + q[:, 1] * sa, q[:, 1] * ca - q[:, 0] * sa
        y, z = y * cb - q[:, 2] * sb, y * sb + q[:, 2] * cb
        return np.hypot(np.maximum(np.abs(np.hypot(x, z) - R0) - w, 0), y) - h
    return Prim(fn, bone, .001, "+")


def disco(c, r0, r1, bone, tilt, rise, n=144):
    """Rosquilla totalmente plana, como los anillos de Saturno: una hoja mira arriba y otra abajo."""
    (ca, sa), (cb, sb) = (np.cos(tilt), np.sin(tilt)), (np.cos(rise), np.sin(rise))
    M = (np.array([[1, 0, 0], [0, cb, -sb], [0, sb, cb]]) @ np.array([[ca, sa, 0], [-sa, ca, 0], [0, 0, 1]])).T   # lo contrario de band()
    a, r = np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(r0, r1, 5)
    v = np.array([(x * np.cos(t), 0, x * np.sin(t)) for x in r for t in a])
    i, j = np.meshgrid(np.arange(len(r) - 1), np.arange(n), indexing="ij")
    p, q = (i * n + j).ravel(), (i * n + (j + 1) % n).ravel()
    t = np.concatenate([np.stack([p, q, q + n], 1), np.stack([p, q + n, p + n], 1)])
    e = np.array([0, .0006, 0])
    if np.cross(v[t[0, 1]] - v[t[0, 0]], v[t[0, 2]] - v[t[0, 0]])[1] < 0:
        t = t[:, ::-1]
    V = np.concatenate([v + e, v - e]) @ M.T + np.array(c, float)
    N = np.repeat([[0, 1., 0], [0, -1., 0]], len(v), 0) @ M.T
    W = np.zeros((len(V), 4))
    W[:, 0] = 1
    return V.astype(np.float32), N.astype(np.float32), np.full((len(V), 4), bone), W, np.concatenate([t, t[:, ::-1] + len(v)])


def frill(c, r0, r1, drop, waves, amp, h, bone):
    """Volante de tela: un ala fina que cae y ondula cada vez más hacia el borde."""
    c = np.array(c, float)

    def fn(p):
        q = p - c
        r = np.hypot(q[:, 0], q[:, 2])
        t = np.clip((r - r0) / (r1 - r0), 0, 1.3)
        y = q[:, 1] + drop * t ** 1.2 - amp * t * np.sin(np.arctan2(q[:, 0], q[:, 2]) * waves)
        out = np.maximum(np.maximum(r0 - r, r - r1), 0)
        return (np.hypot(y * .72, out) - h) * .8
    return Prim(fn, bone, .006, "+")


def anime_head():
    """Cabeza de dibujo: mofletes redondos que se cierran con suavidad en una barbilla pequeña."""
    return [ell(HC + (0, .018, -.008), (.117, .122, .120), "head", .03), ell(HC + (0, -.044, .020), (.092, .080, .087), "head", .045),
            ell(HC + (0, -.092, .046), (.032, .030, .040), "head", .042)]


def anime_face(skin, shade):
    """Cara completa de estilo Sona. Los ojos se eligen en face=dict(style=6, eyes="boy", "girl" o "sona")."""
    return part("face", anime_head() + [ell(HC + (0, -.044, .106), (.007, .008, .009), "head", .013), cap((0, 1.22, -.005), (0, 1.40, -.005), .034, .032, "neck", .02)],
                (-.15, 1.17, -.15), (.15, 1.65, .16), .0085, skin, shade, (1.20, 1.38), face=6, gloss=.03, line=.7)


def lapel(m):
    """Media solapa de camisa: lámina con forma de polígono que baja desde el cuello hasta el pecho."""
    V = np.array([(.001, 1.256), (.050, 1.288), (.076, 1.252), (.017, 1.200)])

    def fn(p):
        x, y = p[:, 0] * m, p[:, 1]
        q = np.stack([x, y], 1)
        d, inside = np.full(len(p), 9.), np.ones(len(p), bool)
        for i in range(4):
            a, e = V[i], V[(i + 1) % 4] - V[i]
            w = q - a
            d = np.minimum(d, np.linalg.norm(w - np.clip(w @ e / (e @ e), 0, 1)[:, None] * e, axis=1))
            inside &= (e[0] * w[:, 1] - e[1] * w[:, 0]) < 0
        d = np.where(inside, -d, d)
        z = p[:, 2] - (.101 - (y - 1.200) * .62 - x * x * 5.5)
        return (np.hypot(np.maximum(d + .003, 0), np.maximum(np.abs(z) - .0035, 0)) + np.minimum(np.maximum(d + .003, np.abs(z) - .0035), 0) - .003) * .78
    return Prim(fn, "chest", .001)


def collar_back():
    """Vuelta del cuello de camisa por detrás de la nuca, de solapa a solapa."""
    def fn(p):
        r, y = np.hypot(p[:, 0], p[:, 2] + .002), p[:, 1]
        side = np.abs(r - (.054 + (1.290 - y) * .72)) * .81
        return np.maximum(np.hypot(np.maximum(side - .0015, 0), np.maximum(np.abs(y - 1.268) - .020, 0)) - .0034, p[:, 2] - .036)
    return Prim(fn, "chest", .001)


def straps(body, x=.080, w=.0165, h=.0065, low=1.132):
    """Tirantes de verdad: suben por delante, pasan por encima del hombro y bajan por la espalda, como las asas de una bolsa."""
    def fn(p):
        d = body[0].fn(p)
        for b in body[1:]:
            e = b.fn(p)
            t = np.clip(.5 + .5 * (d - e) / b.k, 0, 1)
            d = d + (e - d) * t - b.k * t * (1 - t)
        up = np.clip((p[:, 1] - low) / .030, 0, 1)
        a, b, r = d - h * (2 * up - 1), np.maximum(np.abs(np.abs(p[:, 0]) - x) - w, low - p[:, 1]), .0035
        return np.hypot(np.maximum(a + r, 0), np.maximum(b + r, 0)) + np.minimum(np.maximum(a, b) + r, 0) - r
    return [Prim(fn, "chest", .001)]


# flor y cintas de Sona, calcadas del dibujo de Nosia: contornos en los píxeles de su imagen (centro de la flor en 468, 482)
PETALOS = (((470, 440), (440, 400), (410, 290), (405, 110), (430, 62), (490, 46), (525, 62), (538, 110), (525, 250), (500, 400)),
           ((490, 445), (515, 420), (545, 320), (620, 220), (700, 160), (755, 155), (766, 220), (735, 300), (660, 365), (540, 437)),
           ((500, 480), (530, 455), (660, 442), (760, 460), (818, 510), (790, 545), (730, 552), (640, 538), (530, 532)),
           ((500, 540), (560, 535), (620, 605), (680, 740), (684, 795), (665, 810), (590, 780), (530, 700), (505, 620)),
           ((440, 560), (410, 660), (408, 780), (430, 850), (455, 864), (490, 835), (508, 760), (505, 650), (495, 560)),
           ((440, 510), (410, 520), (330, 570), (250, 665), (233, 730), (255, 770), (300, 772), (360, 735), (415, 640), (438, 560)),
           ((430, 480), (400, 455), (330, 445), (245, 435), (180, 465), (120, 520), (125, 570), (180, 588), (260, 580), (340, 545), (410, 505)),
           ((445, 450), (430, 410), (400, 290), (350, 190), (290, 148), (230, 135), (213, 165), (235, 260), (290, 365), (390, 450)))
CINTAS = (((360, 700), (300, 870), (240, 975), (180, 1120), (140, 1290), (122, 1450), (140, 1600), (175, 1710), (230, 1830), (150, 1740), (97, 1585), (100, 1740), (125, 1885),
           (60, 1720), (25, 1520), (35, 1340), (80, 1200), (150, 1070), (240, 910), (285, 760), (290, 690)),
          ((530, 620), (550, 810), (615, 960), (740, 1140), (810, 1300), (838, 1480), (820, 1650), (780, 1760), (735, 1810), (770, 1650), (767, 1510), (730, 1650), (650, 1785),
           (705, 1650), (730, 1520), (747, 1400), (720, 1310), (610, 1130), (545, 1010), (500, 860), (490, 620)))


def silueta(pts, puntas=()):
    """Función de distancia (en metros) al contorno, con las esquinas suavizadas menos en las puntas."""
    v, fijo = [((x - 468) * 8e-5, 1.212 - (y - 482) * 8e-5) for x, y in pts], [k in puntas for k in range(len(pts))]
    for _ in range(2):
        w, g = [], []
        for k in range(len(v)):
            a, b, c = np.array(v[k - 1]), np.array(v[k]), np.array(v[(k + 1) % len(v)])
            for q, f in (((b, True),) if fijo[k] else ((b + (a - b) * .25, False), (b + (c - b) * .25, False))):
                w.append(q), g.append(f)
        v, fijo = w, g
    v = np.array(v, np.float32)

    def fn(q):
        d, dentro = np.full(len(q), 9., np.float32), np.zeros(len(q), bool)
        for a, b in zip(v, np.roll(v, -1, 0)):
            e, w = b - a, q - a
            d = np.minimum(d, np.linalg.norm(w - np.clip(w @ e / (e @ e), 0, 1)[:, None] * e, axis=1))
            if a[1] != b[1]:
                dentro ^= ((a[1] > q[:, 1]) != (b[1] > q[:, 1])) & (q[:, 0] < e[0] * (q[:, 1] - a[1]) / e[1] + a[0])
        return np.where(dentro, -d, d)
    return fn


def hoja(lado, alto, grueso, r=.0008):
    """Lámina con ese contorno y ese grosor, de cantos redondos."""
    a, b = np.abs(alto) - grueso + r, lado + r
    return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r


def flor():
    """Los ocho pétalos: los de arriba se echan hacia atrás sobre el cuello y los de abajo, hacia el pecho."""
    fs = [silueta(p) for p in PETALOS]

    def fn(p):
        y = p[:, 1] - 1.212
        z = p[:, 2] - (.1052 - 5 * p[:, 0] ** 2 - np.maximum(y, 0) * .50 - np.maximum(-y, 0) * .20)
        return hoja(np.min([f(p[:, :2]) for f in fs], axis=0), z, .0016) * .85
    return [Prim(fn, "chest", .001)]


def cintas(body):
    """Las dos cintas, que nacen bajo la flor y siguen la forma del pecho, y el botón del centro."""
    fs = [silueta(p, (8, 10, 12)) for p in CINTAS]

    def fn(p):
        d = body[0].fn(p)
        for b in body[1:]:
            e = b.fn(p)
            t = np.clip(.5 + .5 * (d - e) / b.k, 0, 1)
            d = d + (e - d) * t - b.k * t * (1 - t)
        alto = .0070 + .0085 * np.clip((p[:, 1] - 1.170) / .025, 0, 1)   # arriba se levanta hasta meterse bajo los pétalos
        return np.maximum(hoja(np.min([f(p[:, :2]) for f in fs], axis=0) - .0007, d - alto, .0016), .04 - p[:, 2]) * .85
    return [Prim(fn, "chest", .001), ell((0, 1.212, .1070), (.0058, .0066, .0042), "chest", .0004)]


def sona():
    arms, legs = limb_prims((.043, .036, .0215), (.056, .047, .043), .006)  # sin bultos en rodillas ni muñecas
    # brazos con el codo marcado y el antebrazo afinándose hacia la muñeca, para que no doblen como una manguera (Nosia)
    arms = both(lambda s, m: [cap((.105 * m, 1.225, 0), (.345 * m, 1.225, 0), .041, .0335, "arm" + s, .004), ell((.345 * m, 1.225, -.003), (.0335, .0335, .0345), "fore" + s, .004),
                              cap((.345 * m, 1.225, 0), (.415 * m, 1.225, 0), .0325, .0315, "fore" + s, .010), cap((.415 * m, 1.225, 0), (.515 * m, 1.225, 0), .0315, .0215, "fore" + s, .010)])
    # fleco: mechones finos y separados que asoman bajo el gorro, el más largo entre los ojos
    hair = scalp(-.082)
    for x0, x, y, r in ((-.054, -.112, -.075, .024), (-.048, -.094, -.034, .020), (-.040, -.074, -.014, .020), (-.028, -.050, -.006, .021), 
                        (.024, .040, -.007, .021), (.036, .064, -.010, .020), (.046, .088, -.028, .020), (.054, .112, -.075, .024)):
        z = .130 - x * x * 5.2
        mid = HC + (x * .96, (y + .100) * .52 + .020, z + .004)
        hair += [cap(HC + (x0, .098, .062), mid, r * .9, r, "head", .004), cap(mid, HC + (x * 1.02, y, z - .002), r, .002, "head", .004)]
    # dos mechones largos de punta recta entre los ojos
    bangs = []
    for n, x0, x, y, r, a in (("bangL", .010, .0125, -.043, .0098, 10), ("bangR", -.010, -.0128, -.052, .0104, -10)):
        pr = [cap(HC + (x0, .098, .070), HC + (x0, .045, .122), .017, .0125, "head", .003, flat=(0, .8)), cap(HC + (x0, .045, .122), HC + (x, y - .012, .117), .0125, r * .86, "head", .003, flat=(2, .55)),
              box(HC + (x, y - .030, .120), (.040, .030, .060), .001, "head", .0015, "-", rot(z=a))]
        bangs.append(part(n, pr, HC + (min(x0, x) - .024, y - .010, .035), HC + (max(x0, x) + .024, .122, .152), .0044, "8c3416", "5a1c0c", (.85, 1.40), gloss=.45, deco=4, face=7, line=.8))
    ex, sp = {}, []
    for j, x in enumerate((-.090, 0, .090)):
        p = [HC + (x, .0, -.085), HC + (x * 1.35, -.20, -.118), HC + (x * 1.70, -.42, -.120), HC + (x * 1.55, -.66, -.095)]
        a, b = chain([f"mane{i}{j}" for i in range(3)], "head", p, .42, 8)
        ex.update(a)
        sp += b
        hair += [cap(p[0], p[1], .062, .068, f"mane0{j}", .03), cap(p[1], p[2], .068, .070, f"mane1{j}", .03), cap(p[2], p[3], .072, .076, f"mane2{j}", .04)]
    hair += [box(HC + (0, -.790, -.10), (.40, .130, .20), .001, "head", .014, "-")]  # puntas rectas, sin huecos
    beads = []
    for m in (1, -1):
        for x, y, z in ((.118, -.150, .058), (.140, -.120, .026)):
            hair.append(cap(HC + (.108 * m, .02, z * .7), HC + (x * m, y + .010, z), .023, .004, "head", .006))
            beads.append(ell(HC + (x * m, y - .003, z), (.0125, .0125, .0125), "head", .001))
    hat = [ell(HC + (0, .118, -.012), (.186, .112, .190), "head", .01), ell(HC + (0, .090, -.008), (.172, .080, .178), "head", .03), box(HC + (0, -.100, 0), (.3, .160, .3), .001, "head", .010, "-")]
    brim = [frill(HC + (0, .066, -.006), .156, .206, .030, 13, .0125, .0088, "head")]
    seam = [torus(HC + (0, .068, -.006), .172, .0070, "head", .002)]
    bust = slim_torso()[:2] + [cap((-.092, 1.222, -.002), (.092, 1.222, -.002), .050, .050, "chest", .03)]  # los hombros son del pecho: no los arrastra el brazo
    torso = bust + slim_torso()[2:] + both(lambda s, m: [cap(P("arm" + s) - (.002 * m, 0, 0), P("arm" + s) + (.060 * m, 0, 0), .054, .072, "arm" + s, .03),
                                              cap(P("arm" + s) + (.060 * m, 0, 0), P("arm" + s) + (.105 * m, 0, 0), .072, .052, "arm" + s, .015),
                                              box(P("arm" + s) + (.205 * m, 0, 0), (.09, .12, .12), .002, "arm" + s, .006, "-")])
    # corpiño y falda son la misma superficie repartida en dos piezas: la cintura baja en curva, sin escalón (Nosia)
    falda = [cap((0, 1.06, 0), (0, .93, 0), .080, .106, "hips", .06), cap((0, .93, 0), (0, .80, 0), .106, .138, "hips", .06)]
    falda += both(lambda s, m: [cap((.050 * m, .84, 0), (.070 * m, .53, 0), .092, .132, "leg" + s, .06)])
    corte = lambda y0, y1, k=.001: box((0, (y0 + y1) / 2, 0), (.5, (y1 - y0) / 2, .5), .001, "hips", k, "-")
    entera = bust + slim_torso()[2:] + falda
    torso = torso[:len(bust) + 1] + falda + torso[len(bust) + 1:] + [corte(.40, .90, .06)]  # el borde se mete hacia dentro, bajo la falda
    tie, petals = cintas(bust + slim_torso()[2:]), flor()   # calcadas del dibujo de Nosia
    collar = [lapel(1), lapel(-1), collar_back(), torus((0, 1.258, -.004), .039, .008, "chest", .001)]  # la banda va por dentro
    ring = (HC + (0, .105, -.01), "head", .12, .36)
    feet = shoes("1c1a22", "0e0d12")
    for f in feet:
        if f["name"].startswith("shoe"):
            f["mat"]["deco"] = 21
    parts = [
anime_face("fff0e2", "fbd4c6"),
        part("hair", hair, (-.25, .74, -.24), (.25, 1.70, .19), .0078, "8c3416", "5a1c0c", (.85, 1.40), spread=.030, gloss=.45, deco=4, face=7),
        part("beads", beads, (-.17, 1.29, .0), (.17, 1.38, .09), .0030, "fffaf4", gloss=.8, line=.6),
        part("hat", hat, (-.22, 1.50, -.24), (.22, 1.73, .22), .0078, "fffdfa", "ecd6ea", (1.52, 1.60), deco=19, gloss=.05),
        part("brim", brim, (-.24, 1.45, -.25), (.24, 1.60, .24), .0040, "fffdfa", "ecd6ea", (1.49, 1.53), gloss=.03, line=.8),
        part("seam", seam, (-.20, 1.51, -.21), (.20, 1.57, .20), .0055, "d9bfe2", line=.4),
        part("ring", [], (-.38, 1.38, -.37), (.38, 1.78, .35), .0060, "bfa0e6", glow=.22, line=0, deco=30),
        part("arms", arms, (-.60, 1.13, -.10), (.60, 1.32, .10), .0060, "fff0e2", spread=.0065),
        part("dress", torso, (-.30, .78, -.14), (.30, 1.32, .14), .0098, "8d42d2", spread=.010, deco=20, gloss=.05),
        part("straps", straps(bust), (-.11, 1.12, -.12), (.11, 1.31, .12), .0031, "8d42d2", "7a34bc", (.9, 1.2), deco=24, gloss=.05),
        part("skirt", entera + [box((0, .31, 0), (.5, .20, .5), .001, "hips", .006, "-"), corte(1.02, 1.60)], (-.28, .48, -.24), (.28, 1.05, .24), .0098,
             "8d42d2", "7a34bc", (.51, .80), spread=.010, deco=18, gloss=.05),
        part("collar", collar, (-.11, 1.17, -.11), (.11, 1.31, .13), .0028, "f0dcf2", line=.8),
        part("tie", tie, (-.045, 1.090, .06), (.040, 1.225, .115), .0013, "ffc936", deco=32, gloss=.05, line=.6),
        part("flower", petals, (-.034, 1.174, .070), (.034, 1.254, .110), .0015, "c48be4", "ecbcfb", deco=31, gloss=.05, line=.6),
        part("shorts", [ell((0, .86, 0), (.112, .072, .090), "hips")] + both(lambda s, m: [cap(P("leg" + s), P("leg" + s) + (.002 * m, -.27, .002), .070, .066, "leg" + s, .03)]),
             (-.18, .48, -.12), (.18, .95, .12), .0105, "5a3a80"),
        part("legs", legs + both(lambda s, m: [torus(P("foot" + s) + (0, .075, 0), .044, .017, "shin" + s, .01), torus(P("foot" + s) + (0, .098, 0), .046, .015, "shin" + s, .01)]),
             (-.2, .09, -.12), (.2, .95, .12), .0088, "fff0e2", "fffdf8", (.200, .205)),
    ] + bangs + hands("soft", color="fff0e2") + feet
    p = next(p for p in parts if p["name"] == "ring")
    p["mat"]["alpha"], p["hacer"] = .98, lambda: disco(ring[0], .268, .352, *ring[1:])
    return dict(name="Sona", parts=parts, extra=ex, spring=sp, accent="c79bf0", scale=.88, head=1.42,
                face=dict(style=6, iris=pal("c79cff"), iris2=pal("5a20b8"), brow=pal("060306"), eye=(.0450, -.028), size=(.0290, .0390)))


def katie():
    """Katie, del dibujo de Nosia: pelo lavanda larguísimo, diadema de orejitas, camiseta de Tetris y chaqueta con las banderas en las mangas."""
    PIEL, PELO, PELO2, CHAQ, MANGA = "fff0de", "dcd4fa", "b3a8e4", "8371c6", "7564b0"
    arms, legs = limb_prims((.052, .054, .056), (.058, .049, .044), .008)
    pelo = scalp(-.078)
    for x0, x, y, r in ((-.054, -.112, -.080, .024), (-.044, -.086, -.030, .023), (-.034, -.062, -.004, .023), (-.018, -.032, -.026, .022), (-.002, .000, -.050, .020),
                        (.016, .026, -.012, .022), (.032, .056, -.004, .023), (.044, .084, -.030, .023), (.054, .112, -.080, .024)):
        z = .130 - x * x * 5.2
        mid = HC + (x * .94, (y + .100) * .52 + .022, z + .003)
        pelo += [cap(HC + (x0, .106, .056), mid, r * .95, r, "head", .010), cap(mid, HC + (x * 1.05, y, z - .002), r, .002, "head", .006)]
    ex, sp = {}, []
    for n, m in (("ladoL", 1), ("ladoR", -1)):  # dos mechones largos por delante de los hombros
        p = [HC + (.112 * m, .02, .040), HC + (.138 * m, -.150, .062), HC + (.146 * m, -.330, .082)]
        a, b = chain([n + "0", n + "1"], "head", p, .5, 9)
        ex.update(a)
        sp += b
        pelo += [cap(p[0], p[1], .028, .024, n + "0", .012), cap(p[1], p[2], .024, .003, n + "1", .010)]
    for j, x in enumerate((-.100, 0, .100)):
        p = [HC + (x, .0, -.080), HC + (x * 1.40, -.22, -.122), HC + (x * 1.80, -.46, -.128), HC + (x * 1.95, -.74, -.118)]
        a, b = chain([f"mane{i}{j}" for i in range(3)], "head", p, .40, 8)
        ex.update(a)
        sp += b
        pelo += [cap(p[0], p[1], .064, .072, f"mane0{j}", .03), cap(p[1], p[2], .072, .070, f"mane1{j}", .03), cap(p[2], p[3], .070, .010, f"mane2{j}", .03)]
        pelo += [cap(p[2] + (.02 * k, 0, 0), p[3] + (.075 * k, .05 + .03 * (j == 1), .01), .050, .006, f"mane2{j}", .02) for k in (-1, 1)]
    c = HC + (.112, .128, .062)
    R = rot(z=-24)
    q = lambda x, y, z=0: c + R @ np.array([x, y, z], float)
    lazo = both(lambda _, m: [cap(q(.008 * m, .002), q(.036 * m, .010), .008, .020, "head", .008, flat=(2, .6))])
    colas = both(lambda _, m: [cap(q(.004 * m, -.008), q(.020 * m, -.050, .006), .007, .013, "head", .003, flat=(2, .55))])
    nudo = [ell(q(0, .002, .008), (.015, .012, .013), "head", .002)]
    orejas = both(lambda _, m: [cap(HC + (.084 * m, .108, .012), HC + (.112 * m, .152, .010), .060, .037, "head", .020, flat=(2, .50)), cap(HC + (.112 * m, .152, .010), HC + (.138 * m, .200, .006), .037, .007, "head", .020, flat=(2, .50))])
    diadema = [torus(HC + (0, .010, .012), .1485, .0062, "head", .001, axis=2, squash=1.0), box(HC + (0, -.12, .012), (.3, .19, .1), .001, "head", .001, "-")]
    torso = slim_torso()
    hombros = both(lambda s, m: [ell(P("arm" + s) - (.020 * m, .004, 0), (.062, .058, .058), "chest", .03)])
    cuerpo = [ell((0, 1.140, -.004), (.132, .122, .100), "chest", .05), ell((0, 1.00, -.004), (.116, .125, .094), "spine", .05), ell((0, .915, -.004), (.128, .050, .106), "hips", .04)]
    # abierta por delante: el corte baja recto y la camiseta asoma
    abierta = [box((0, 1.05, .16), (.064, .40, .165), .010, "chest", .010, "-"), box((0, .800, 0), (.3, .085, .3), .001, "hips", .008, "-")]
    cuello = [torus((0, 1.236, -.030), .074, .021, "chest", .02, squash=.95), box((0, 1.24, .10), (.052, .08, .10), .010, "chest", .010, "-")]
    punos = both(lambda s, m: [torus(P("hand" + s) - ((.048 - .016 * k) * m, 0, 0), .036 - .003 * k, .013, "fore" + s, .006, axis=0) for k in range(3)])
    partes = [
        anime_face(PIEL, "fbd2c6"),
        part("hair", pelo, (-.30, .66, -.25), (.30, 1.70, .19), .0080, PELO, PELO2, (.80, 1.45), spread=.030, gloss=.40, deco=4, face=7),
        part("orejas", orejas, (-.20, 1.52, -.06), (.20, 1.74, .08), .0062, "ff669d", "e85a8e", (1.56, 1.68), deco=28),
        part("diadema", diadema, (-.17, 1.49, -.01), (.17, 1.66, .04), .0042, "813450", line=.7),
        part("lazo", lazo, (.04, 1.54, .02), (.20, 1.67, .12), .0040, "ff72f7", "e45fe0", (1.57, 1.62), gloss=.2, line=.8),
        part("colas", colas, (.04, 1.50, .02), (.20, 1.64, .12), .0040, "a075f7", "8a5fe0", (1.54, 1.60), gloss=.2, line=.8),
        part("nudo", nudo, (.08, 1.57, .04), (.15, 1.64, .11), .0035, "8eb0ff", gloss=.25, line=.7),
        part("camiseta", torso, (-.17, .78, -.13), (.17, 1.32, .13), .0085, "ff669d", "f55c93", (.9, 1.2), spread=.012, deco=25, gloss=.03),
        part("chaqueta", cuerpo + hombros + abierta, (-.26, .84, -.14), (.26, 1.32, .14), .0085, CHAQ, "7a68bd", (.9, 1.2), spread=.014, deco=26, gloss=.05),
        part("mangas", arms, (-.60, 1.13, -.10), (.60, 1.32, .10), .0085, MANGA, "6c5ba6", (1.1, 1.3), deco=26, gloss=.05),
        part("cuello", cuello, (-.13, 1.17, -.14), (.13, 1.31, .10), .0062, "6c5ba6", line=.8),
        part("punos", punos, (-.56, 1.15, -.08), (.56, 1.30, .08), .0062, "564a81", deco=26, line=.8),
        skirt(.35, .140, "cabbfb", "c0b0f4", 27),
        part("medias", legs + [ell((0, .86, 0), (.112, .072, .090), "hips", .03)], (-.20, .06, -.13), (.20, .95, .13), .0100, "50345b", deco=29, gloss=.10),
    ] + hands("soft", color=PIEL) + shoes("422b4b", "33203b")
    return dict(name="Katie", parts=partes, extra=ex, spring=sp, accent="ff72c8", scale=.92, head=1.42,
                face=dict(style=6, eyes="sona", iris=pal("ff9ac6"), iris2=pal("b8327c"), brow=pal("060306"), eye=(.0450, -.028), size=(.0290, .0390)))


def oliver():
    """El gatito atigrado de la foto de Oliver: gris cálido, pecho y patas blancas, collar rojo."""
    arms, legs = limb_prims((.050, .046, .046), (.082, .062, .054))
    body = [ell((0, 1.12, 0), (.124, .130, .098), "chest", .05), ell((0, .98, .010), (.134, .13, .112), "spine", .06),
            ell((0, .87, 0), (.138, .090, .112), "hips", .05), cap((0, 1.22, -.005), (0, 1.38, 0), .054, .058, "neck", .03)]
    feet = both(lambda s, m: [cap(P("foot" + s) + (0, .05, 0), P("foot" + s) + (0, -.02, 0), .050, .050, "foot" + s, .03),
                              ell(P("foot" + s) + (.004 * m, -.043, .036), (.058, .044, .084), "foot" + s, .03)])
    head = [ell(HC + (0, .016, -.006), (.140, .116, .118), "head", .03), ell(HC + (0, -.056, .066), (.050, .030, .046), "head", .03)]
    head += both(lambda s, m: [ell(HC + (.066 * m, -.026, .020), (.070, .058, .068), "head", .04), ell(HC + (.019 * m, -.045, .108), (.026, .020, .022), "head", .012)])
    ears = both(lambda s, m: [cap(HC + (.082 * m, .072, -.006), HC + (.118 * m, .172, -.012), .054, .012, "ear" + s, .02, flat=(2, .55))])
    inner = both(lambda s, m: [cap(HC + (.086 * m, .092, .022), HC + (.114 * m, .150, .008), .032, .008, "ear" + s, .004, flat=(2, .45))])
    whisk = both(lambda s, m: [cap(HC + (.034 * m, -.044 + d * .4, .116), HC + (.158 * m, -.046 + d * 1.3, .084), .0019, .0010, "head", .0003) for d in (.022, 0, -.022)])
    pts = [(0, .88, -.09), (0, .85, -.20), (0, .89, -.31), (0, .99, -.38), (0, 1.11, -.39), (0, 1.22, -.34)]
    rad = [.034, .036, .036, .035, .034, .026]
    extra, spring, tail = {"earL": ("head", tuple(HC + (.074, .075, -.006))), "earR": ("head", tuple(HC + (-.074, .075, -.006)))}, [], []
    spring += [("earL", HC + (.108, .182, -.012), .55, 14), ("earR", HC + (-.108, .182, -.012), .55, 14)]
    for i in range(5):
        extra[f"tail{i}"] = (f"tail{i - 1}" if i else "hips", pts[i])
        spring.append((f"tail{i}", np.array(pts[i + 1]), .35, 7 - i * .6))
        tail.append(cap(pts[i], pts[i + 1], rad[i], rad[i + 1], f"tail{i}", .03))
    grey = "b8a898"
    paws = hands("paw", color="fbf6ef")
    for p in paws:
        p["mat"]["deco"] = 23
    parts = [
        part("fur", body + arms + legs + feet, (-.60, .0, -.17), (.60, 1.46, .20), .0110, grey, deco=22, gloss=.04),
        part("face", head, (-.21, 1.31, -.15), (.21, 1.63, .17), .0080, grey, face=8, gloss=.04),
        part("ears", ears, (-.18, 1.48, -.08), (.18, 1.71, .07), .0075, "8d7d70", grey, (1.55, 1.66), gloss=.04),
        part("inner", inner, (-.16, 1.50, -.05), (.16, 1.69, .07), .0065, "f7bfb6", line=0),
        part("nose", [ell(HC + (0, -.024, .131), (.0125, .0085, .009), "head")], (-.025, 1.43, .11), (.025, 1.475, .16), .0032, "ef8f94", gloss=.7, line=.5),
        part("whiskers", whisk, (-.17, 1.38, .07), (.17, 1.48, .14), .0017, "ffffff", line=.3),
        part("tail", tail, (-.06, .78, -.45), (.06, 1.27, -.03), .0095, grey, deco=22, gloss=.04),
        part("band", [torus((0, 1.292, .004), .066, .013, "neck", .01, squash=.98)], (-.10, 1.26, -.09), (.10, 1.325, .10), .0060, "e0323c", "b81f30", (1.28, 1.30), gloss=.2),
        part("bell", [ell((0, 1.262, .086), (.021, .021, .019), "neck"), torus((0, 1.260, .086), .0205, .0028, "neck", .001)], (-.03, 1.23, .055), (.03, 1.295, .115), .0036, "ffc83c", "d98a1c", (1.24, 1.27), gloss=.9),
    ] + paws
    return dict(name="Oliver", parts=parts, extra=extra, spring=spring, accent="ff4a52", scale=.86, head=1.72, gap=.0, forma=dict(largo=.66, torso=1.10, cintura=1.08, brazos=1.12, manos=1.15, piernas=1.12),
                face=dict(style=2, iris=pal("8fc3cf"), iris2=pal("3f6f7c"), brow=pal("55473e"), eye=(.0535, .006), size=(.0315, .0355)))


BUILDERS = [nova, kitsu, r07, luna, akari, vera, omega, violeta, crush, sona, oliver, katie]
PRESTAN = {"Alma": alma}   # ya no son personajes, pero el creador usa sus piezas
NO_ADULT = ["R-07", "OMEGA", "Sona", "Oliver", "Katie"]
GROWN = {  # ropa de la versión adulta: piezas que se quitan, pantalón y zapatos nuevos
    "Luna": (("skirt", "legs"), ("2b2038", "1d1628"), .05), "Akari": (("skirt", "legs", "hips"), ("2c3f8f", "22306e"), .05), "Violeta": (("skirt", "legs", "hips"), ("3a2166", "2a184c"), .05)}


def grown(a):
    """Añade el pantalón de la versión adulta y marca lo que sustituye."""
    if a["name"] in GROWN:
        off, (c1, c2), _ = GROWN[a["name"]]
        for p in a["parts"]:
            if p["name"] in off:
                p["mat"]["only"] = "joven"
        legs = limb_prims(leg=(.080, .066, .066))[1]
        t = part("trousers", [ell((0, .860, 0), (.130, .085, .102), "hips", .05)] + legs, (-.2, .07, -.14), (.2, .97, .14), .0102, c1, c2, (.1, .85), deco=0)
        t["mat"]["only"] = "adulta"
        a["parts"].append(t)
    return a
NAMES = ["Nova", "Kitsu", "R-07", "Luna", "Akari", "Vera", "OMEGA", "Violeta", "Crush", "Sona", "Oliver", "Katie"]
FIJOS = len(NAMES)   # los que vienen con Doppel; detrás van los creados por ti


MEMORIA = {}   # piezas del creador ya esculpidas en esta sesión: cambiar de una a otra es inmediato


def sculpt(p):
    k = p.get("clave")
    if k in MEMORIA:
        return MEMORIA[k]
    m = p["hacer"]() if "hacer" in p else mesh(p["prims"], p["lo"], p["hi"], p["vox"], p["spread"])
    if k:
        if len(MEMORIA) > 150:
            MEMORIA.clear()
        MEMORIA[k] = m
    return m


def malla(p, ix):
    """Esculpe una pieza y la ata al esqueleto."""
    v, n, b, w, t = sculpt(p)
    p["index"] = t.astype(np.uint32)
    b = np.vectorize(ix.get)(b).astype(np.float32)
    p["data"] = np.concatenate([v, n, b, w], 1).astype(np.float32)


def build(i, progress=lambda *_: None):
    """Esculpe un personaje. La primera vez tarda; luego se lee de cache/."""
    SHIFT.update(arm=0., leg=0.)
    a = grown(BUILDERS[i]())
    src = b"".join(Path(__file__).with_name(f).read_bytes() for f in ("rig.py", "sculpt.py")) + a.get("fuente", b"")
    f = CACHE / f"{a['name']}-{hashlib.sha1(src).hexdigest()[:10]}.npz"
    joints = {n: (p, tuple(shifted(n, x))) for n, (p, x) in J.items()}
    SHIFT.update(arm=0., leg=0.)
    joints.update(a["extra"])
    a["names"] = list(joints)
    ix = a["ix"] = {n: k for k, n in enumerate(a["names"])}
    a["parent"] = [-1 if p is None else ix[p] for p, _ in joints.values()]
    a["bind"] = np.array([p for _, p in joints.values()], np.float32)
    a["spring"] = [(ix[n], np.array(t, np.float32), k, w) for n, t, k, w in a["spring"]]
    cached = None
    if f.exists():
        try:
            with np.load(f) as z:
                cached = [(z[f"v{k}"], z[f"i{k}"]) for k in range(len(a["parts"]))]
        except Exception:
            cached = None
    for k, p in enumerate(a["parts"]):
        if cached:
            p["data"], p["index"] = cached[k]
        else:
            progress(a["name"], k / len(a["parts"]))
            malla(p, ix)
        p.pop("prims", None)
    if not cached:
        CACHE.mkdir(exist_ok=True)
        for old in CACHE.glob(f"{a['name']}-*.npz"):
            old.unlink()
        np.savez(f, **{f"{c}{k}": p[key] for k, p in enumerate(a["parts"]) for c, key in (("v", "data"), ("i", "index"))})
    return a
