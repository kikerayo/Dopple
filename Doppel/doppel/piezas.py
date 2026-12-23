"""Catálogo del creador de personajes: caras, pelos, ropa y complementos que encajan entre sí.

Cada pieza es una función que devuelve pz(...). Las que vienen de un personaje de Doppel se sacan de él con saca().
No hay piezas de Sona, Katie ni Oliver: son personajes con dueño.
"""
import copy
from functools import lru_cache

import numpy as np

from . import rig
from .rig import HC, J, P, both, chain, girl_face, limb_prims, part, slim_torso
from .sculpt import Prim, box, cap, ell, rot, torus

PIEL, PIEL2 = "ffdcc8", "f7b9a4"
TONOS = ("ffeadb", "ffdcc8", "f3c6a5", "dba27c", "b97c56", "8d5a3c", "5f3a28", "9fd8b0", "9fb8f0", "cdb4f2")   # tonos de piel; los tres últimos, de fantasía
RANURAS = (  # clave, nombre de la pestaña
    ("cuerpo", "Cuerpo"), ("cara", "Cara"), ("pelo", "Pelo"), ("orejas", "Orejas"), ("gorro", "Gorros"), ("gafas", "Gafas"), ("barba", "Barba"), ("ropa", "Ropa"),
    ("abajo", "Abajo"), ("zapatos", "Zapatos"), ("manos", "Manos"), ("cuello", "Cuello"), ("espalda", "Espalda"), ("cola", "Cola"))
ORDEN = ("Piel", "Pelo", "Puntas", "Barba", "Orejas", "Cola", "Gorro", "Adorno", "Gafas", "Cristal", "Ropa", "Detalles", "Abajo", "Medias", "Zapatos", "Suelas", "Manos", "Cuello", "Espalda")   # orden en que se pinta: lo último manda


def pz(parts=(), extra=None, spring=(), zonas=None, **mas):
    return dict(parts=list(parts), extra=extra or {}, spring=list(spring), zonas=zonas or {}, **mas)


@lru_cache(None)
def _hecho(n):
    rig.SHIFT.quieto = True
    try:
        return rig.PRESTAN[n]() if n in rig.PRESTAN else rig.BUILDERS[rig.NAMES.index(n)]()
    finally:
        rig.SHIFT.quieto = False


def saca(n, piezas, huesos=None):
    """Copia piezas de un personaje. huesos: se queda solo con lo que mueven esos huesos."""
    a, out = _hecho(n), []
    for name in piezas.split():
        p = next(p for p in a["parts"] if p["name"] == name)
        p = dict(p, mat=copy.deepcopy(p["mat"]), prims=list(p["prims"]))
        if huesos:
            p["prims"] = [q for q in p["prims"] if q.bone.startswith(huesos)]
        out.append(p)
    usa = {q.bone for p in out for q in p["prims"]}
    for b in list(usa):   # y los huesos de los que cuelgan
        while b in a["extra"] and a["extra"][b][0] not in usa:
            b = a["extra"][b][0]
            usa.add(b)
    return out, {k: v for k, v in a["extra"].items() if k in usa}, [s for s in a["spring"] if s[0] in usa]


def de(n, piezas, zonas, huesos=None, **mas):
    return lambda: pz(*saca(n, piezas, huesos), zonas=zonas, **mas)


Z = lambda *n: [(x, "ab") for x in n]
nada = lambda: pz()


# ---------------------------------------------------------------- cuerpos: solo proporciones, no hay que volver a esculpir
CUERPOS = {
    "Normal": dict(), "Bajito": dict(scale=.84, head=1.50, forma=dict(largo=.88)), "Cabezón": dict(scale=.74, head=1.86, gap=.05, forma=dict(largo=.74, brazos=1.12, piernas=1.12, manos=1.12)),
    "Alto": dict(scale=1.12, head=1.12, gap=.35, forma=dict(largo=1.08)), "Adulto": dict(scale=1.10, head=.90, gap=.55, forma=dict(hombros=1.06, largo=1.05), ojos=(.86, .66)),
    "Fino": dict(scale=1.03, head=1.24, forma=dict(torso=.88, cintura=.88, brazos=.82, piernas=.84)), "Fuerte": dict(scale=1.08, head=1.08, gap=.35, forma=dict(hombros=1.16, torso=1.18, cintura=1.02, brazos=1.36, manos=1.12, piernas=1.16)),
    "Redondo": dict(scale=.96, head=1.28, forma=dict(torso=1.26, cintura=1.38, brazos=1.24, piernas=1.22)), "Gigante": dict(scale=1.42, head=.86, gap=.55, forma=dict(hombros=1.22, torso=1.24, cintura=1.08, brazos=1.45, manos=1.30, piernas=1.22), ojos=(.90, .74)),
}


# ---------------------------------------------------------------- caras
def cara_suave():
    return pz([girl_face(PIEL, PIEL2)], zonas={"Piel": Z("face")}, face=dict(style=1, eye=(.050, -.012), size=(.0280, .0335)))


def cara_muneca():
    return pz([rig.anime_face(PIEL, PIEL2)], zonas={"Piel": Z("face")}, face=dict(style=6, eye=(.0450, -.028), size=(.0290, .0390)))


def cara_zorro():
    d = pz(*saca("Kitsu", "face nose"), zonas={"Piel": Z("face")}, face=dict(style=2, eye=(.054, .012), size=(.0245, .0300)), raro=True)
    d["parts"][0]["prims"] = d["parts"][0]["prims"] + [cap((0, 1.22, -.005), (0, 1.38, 0), .050, .053, "neck", .03)]
    d["parts"][0]["lo"] = (-.21, 1.17, -.15)
    return d


def cara_robot():
    p, e, s = saca("R-07", "shell face ear glow frame", ("head", "ant", "neck"))
    p[0]["lo"], p[3]["lo"], p[4]["lo"], p[4]["hi"] = (-.17, 1.32, -.17), (-.20, 1.40, -.12), (-.07, 1.15, -.07), (.07, 1.45, .07)
    p[2]["prims"], e, s = [q for q in p[2]["prims"] if q.bone != "ant"], {}, []
    p[3]["prims"] = [q for q in p[3]["prims"] if q.bone != "ant"]
    for q in (0, 2, 3, 4):
        p[q]["name"] = "robot_" + p[q]["name"]
    p[0]["mat"]["color"] = p[0]["mat"]["color2"] = rig.pal("eef2fb")
    return pz(p, e, s, {"Piel": Z("robot_shell"), "Cristal": Z("robot_glow")}, face=dict(style=3, eye=(.045, .004), size=(.020, .028)), raro=True, metal=True)


# ---------------------------------------------------------------- pelos
def pelo(n, piezas="hair", dos=True, **mas):
    z = {"Pelo": [("hair", "a")], "Puntas": [("hair", "b")]} if dos else {"Pelo": Z("hair")}
    return de(n, piezas, {**z, **({"Adorno": Z("ties")} if "ties" in piezas else {})}, **mas)


def _pelo(prims, lo, hi, extra=None, spring=(), c=("6b4630", "8a5c3c"), grad=(1.20, 1.55), vox=.0078):
    return pz([part("hair", prims, lo, hi, vox, *c, grad, gloss=.32, deco=4)], extra, spring, {"Pelo": [("hair", "a")], "Puntas": [("hair", "b")]})


def pelo_rapado():
    return _pelo([ell(HC + (0, .024, -.016), (.124, .131, .127), "head", .02), box(HC + (0, -.050, .13), (.112, .118, .125), .04, "head", .012, "-"), box(HC + (0, -.19, 0), (.2, .10, .2), .02, "head", .02, "-")],
                 (-.17, 1.34, -.18), (.17, 1.68, .17), grad=(1.70, 1.40))


def pelo_cresta():
    d = pelo_rapado()["parts"][0]["prims"]
    ex, sp = {"cresta": ("head", tuple(HC + (0, .12, -.01)))}, [("cresta", HC + (0, .25, -.02), .70, 16)]
    for i, (z, y) in enumerate(((.085, .185), (.045, .235), (-.005, .262), (-.060, .250), (-.110, .200))):
        d = d + [cap(HC + (0, .085, z * .86), HC + (0, y, z - .028), .032, .004, "cresta", .012, flat=(0, .6))]
    return _pelo(d, (-.17, 1.34, -.21), (.17, 1.78, .17), ex, sp, ("e8344e", "ff9a3c"), (1.60, 1.72), .0070)


def pelo_cola():
    d = rig.scalp() + rig.fringe([(-.050, -.106, -.040), (-.040, -.080, .006), (-.024, -.050, .026), (-.006, -.018, .030), (.014, .020, .012), (.030, .054, .022), (.044, .086, .002), (.052, .108, -.045)])
    p = [HC + (0, .115, -.125), HC + (0, .100, -.215), HC + (0, -.070, -.270), HC + (0, -.290, -.235)]
    ex, sp = chain(["coleta0", "coleta1", "coleta2"], "head", p, .34, 8.5)
    d += [cap(p[0], p[1], .026, .050, "coleta0", .015), cap(p[1], p[2], .052, .058, "coleta1", .02), cap(p[2], p[3], .058, .004, "coleta2", .02)]
    d += both(lambda s, m: [cap(HC + (.104 * m, .04, .030), HC + (.114 * m, -.125, .055), .022, .003, "head", .010)])
    z = _pelo(d, (-.18, 1.14, -.35), (.18, 1.70, .19), ex, sp, ("3b2a22", "6e4a34"), (1.20, 1.50))
    z["parts"].append(part("ties", [torus(HC + (0, .114, -.150), .026, .010, "coleta0", .004, axis=2)], (-.06, 1.53, -.20), (.06, 1.65, -.09), .0050, "ff5fb0", gloss=.4))
    z["zonas"]["Adorno"] = Z("ties")
    return z


def pelo_monos():
    d = rig.scalp() + rig.fringe([(-.048, -.104, -.020), (-.036, -.074, -.004), (-.020, -.042, -.002), (-.004, -.010, -.002), (.012, .022, -.002), (.028, .054, -.004), (.044, .092, -.018)])
    d += both(lambda s, m: [ell(HC + (.105 * m, .150, -.030), (.058, .056, .056), "head", .006), cap(HC + (.106 * m, .03, .035), HC + (.120 * m, -.170, .060), .020, .003, "head", .010)])
    z = _pelo(d, (-.19, 1.27, -.17), (.19, 1.70, .19), c=("2a2233", "5a3f7a"), grad=(1.50, 1.70))
    z["parts"].append(part("ties", both(lambda s, m: [torus(HC + (.088 * m, .112, -.026), .036, .009, "head", .003)]), (-.15, 1.56, -.09), (.15, 1.61, .04), .0055, "ff3b4e", gloss=.4))
    z["zonas"]["Adorno"] = Z("ties")
    return z


def pelo_rizado():
    rng, d = np.random.default_rng(4), [ell(HC + (0, .050, -.022), (.158, .150, .152), "head", .02)]
    for _ in range(84):
        v = rng.normal(size=3)
        v /= np.linalg.norm(v)
        if v[2] > .30 and v[1] < .42 or v[1] < -.62:
            continue
        d.append(ell(HC + (0, .050, -.022) + v * (.168, .158, .162), (float(rng.uniform(.036, .050)),) * 3, "head", .010))
    d.append(box(HC + (0, -.078, .135), (.104, .118, .125), .05, "head", .02, "-"))
    return _pelo(d, (-.24, 1.32, -.24), (.24, 1.76, .20), c=("33221c", "5c3b2a"), grad=(1.35, 1.70), vox=.0085)


# ---------------------------------------------------------------- orejas y cuernos
def _oreja(prims, lo, hi, color, tip, inner=None, zona="Pelo", vox=.007, **kw):
    """tip: punta de la oreja izquierda, para que se mueva. Siguen al color del pelo hasta que les eliges uno."""
    ps = [part("orejas", prims, lo, hi, vox, color, gloss=.08, **kw)]
    if inner:
        ps.append(part("orejas_in", inner, lo, hi, .006, "ff9ec0", line=0))
    ex, sp = {}, []
    if tip:
        for s, m in (("L", 1), ("R", -1)):
            ex["ear" + s] = ("head", tuple(HC + np.array(tip[0]) * (m, 1, 1)))
            sp.append(("ear" + s, HC + np.array(tip[1]) * (m, 1, 1), .55, 14))
    return pz(ps, ex, sp, {zona: Z("orejas"), "Orejas": Z("orejas")})


def orejas_gato():
    p, e, s = saca("Luna", "ears inner", ("ear",))
    p[0]["name"], p[1]["name"] = "orejas", "orejas_in"
    return pz(p, e, s, {"Pelo": Z("orejas"), "Orejas": Z("orejas")})


def orejas_zorro():
    p, e, s = saca("Kitsu", "ears inner", ("ear",))
    p[0]["name"], p[1]["name"] = "orejas", "orejas_in"
    return pz(p, e, s, {"Pelo": [("orejas", "a")], "Orejas": [("orejas", "a")]})


def orejas_conejo():
    f = lambda r0, r1, z, a, b: both(lambda s, m: [cap(HC + (.048 * m, a, z), HC + (.074 * m, .270, z - .010), r0, r1, "ear" + s, .02, flat=(2, .45)), cap(HC + (.074 * m, .270, z - .010), HC + (.100 * m, b, z - .030), r1, r0 * .45, "ear" + s, .02, flat=(2, .45))])
    return _oreja(f(.034, .042, -.012, .115, .405), (-.17, 1.54, -.09), (.17, 1.93, .05), "fff6f2", ((.050, .125, -.012), (.100, .405, -.042)), f(.017, .025, .003, .150, .375))


def orejas_oso():
    return _oreja(both(lambda s, m: [ell(HC + (.098 * m, .142, -.012), (.050, .050, .026), "ear" + s, .01)]), (-.17, 1.54, -.06), (.17, 1.69, .04), "8a5c3c", ((.085, .110, -.012), (.115, .185, -.012)),
                  both(lambda s, m: [ell(HC + (.099 * m, .142, .010), (.030, .030, .012), "ear" + s)]))


def orejas_elfo():
    return _oreja(both(lambda s, m: [cap(HC + (.108 * m, -.014, -.004), HC + (.160 * m, .010, -.022), .024, .020, "head", .01, flat=(2, .55)), cap(HC + (.160 * m, .010, -.022), HC + (.222 * m, .056, -.050), .020, .003, "head", .01, flat=(2, .55))]),
                  (-.24, 1.42, -.08), (.24, 1.56, .04), PIEL, None, zona="Piel", vox=.0055)


def orejas_humanas():
    return _oreja(both(lambda s, m: [ell(HC + (.128 * m, -.016, .000), (.018, .032, .022), "head", .008)]), (-.17, 1.40, -.05), (.17, 1.52, .05), PIEL, None, zona="Piel", vox=.0050)


def cuernos():
    f = lambda s, m: [cap(HC + (.072 * m, .115, .030), HC + (.112 * m, .175, .038), .027, .021, "head", .004), cap(HC + (.112 * m, .175, .038), HC + (.128 * m, .235, .020), .021, .013, "head", .006), cap(HC + (.128 * m, .235, .020), HC + (.112 * m, .290, -.010), .013, .001, "head", .006)]
    d = _oreja(both(f), (-.16, 1.56, -.04), (.16, 1.79, .09), "4a2436", None, zona="Orejas", vox=.0055, color2="c0304e", grad=(1.60, 1.76))
    d["zonas"] = {"Orejas": Z("orejas")}
    return d


# ---------------------------------------------------------------- gorros. corta: a qué altura de la cabeza se esconde el pelo
def _gorro(prims, lo, hi, color, corta=None, otro=(), color2=None, vox=.0068, gloss=.08, **kw):
    ps = [part("gorro", prims, lo, hi, vox, color, color2, gloss=gloss, **kw)] + [part(f"gorro_{i}", *a, **k) for i, (a, k) in enumerate(otro)]
    return pz(ps, zonas={"Gorro": Z("gorro"), **({"Adorno": Z(*[f"gorro_{i}" for i in range(len(otro))])} if otro else {})}, corta=corta)


def _copa(y=.050, r=(.152, .138, .154)):
    return [ell(HC + (0, .040, -.014), r, "head", .02), box(HC + (0, y - .30, 0), (.4, .30, .4), .001, "head", .010, "-")]


def gorra():
    vis = [ell(HC + (0, .052, .130), (.108, .012, .112), "head", .01, R=rot(x=9)), ell(HC + (0, .040, -.014), (.146, .130, .148), "head", .001, "-")]
    return _gorro(_copa(), (-.18, 1.50, -.19), (.18, 1.67, .16), "e8344e", .055, [((vis, (-.13, 1.47, .02), (.13, 1.57, .27), .0058, "23263a"), dict(gloss=.1)), (([ell(HC + (0, .178, -.014), (.016, .010, .016), "head")], (-.03, 1.63, -.05), (.03, 1.68, .02), .0045, "23263a"), {})])


def gorro_lana():
    puno = [torus(HC + (0, .062, -.012), .144, .026, "head", .004)]
    pom = [ell(HC + (0, .222, -.020), (.046, .044, .046), "head")] + [ell(HC + np.array((0, .222, -.020)) + v * .036, (.017,) * 3, "head", .006) for v in np.random.default_rng(2).normal(size=(34, 3)) / 1.6]
    return _gorro(_copa(.060, (.154, .166, .156)), (-.18, 1.50, -.19), (.18, 1.70, .17), "3f7bff", .060, [((puno, (-.20, 1.49, -.21), (.20, 1.59, .19), .0068, "f4f1ff"), {}), ((pom, (-.12, 1.60, -.14), (.12, 1.80, .10), .0060, "f4f1ff"), {})])


def gorro_bruja():
    ala = [ell(HC + (0, .070, -.010), (.275, .013, .270), "head", .01, R=rot(x=4))]
    cono = [cap(HC + (0, .070, -.012), HC + (.006, .230, -.028), .146, .072, "head", .02), cap(HC + (.006, .230, -.028), HC + (.055, .335, -.050), .072, .034, "head", .02), cap(HC + (.055, .335, -.050), HC + (.125, .355, -.060), .034, .006, "head", .02), box(HC + (0, -.235, 0), (.4, .30, .4), .001, "head", .010, "-")]
    cinta = [torus(HC + (0, .096, -.014), .140, .017, "head", .003), box(HC + (0, .098, .132), (.024, .022, .012), .005, "head", .002)]
    return _gorro(cono + ala, (-.30, 1.50, -.31), (.30, 1.88, .29), "3a2166", .075, [((cinta, (-.18, 1.54, -.19), (.18, 1.61, .16), .0060, "ffb02e"), dict(gloss=.3))], vox=.0080)


def corona():
    pr = [torus(HC + (0, .118, -.012), .104, .013, "head", .004)]
    for t in np.arange(8) * np.pi / 4:
        d = np.array([np.sin(t), 0, np.cos(t)])
        pr += [cap(HC + (0, .118, -.012) + d * .104, HC + (0, .188 if round(t / (np.pi / 4)) % 2 == 0 else .165, -.012) + d * .122, .017, .003, "head", .006)]
    gem = [ell(HC + (0, .120, -.012) + np.array([np.sin(t), 0, np.cos(t)]) * .118, (.010, .012, .010), "head") for t in np.arange(8) * np.pi / 4]
    return _gorro(pr, (-.16, 1.56, -.17), (.16, 1.69, .15), "ffc83a", None, [((gem, (-.15, 1.57, -.16), (.15, 1.62, .14), .0045, "ff3b6e"), dict(gloss=1., line=.6))], color2="ff9a2e", grad=(1.57, 1.66), vox=.0052, gloss=.9)


def boina():
    return _gorro([ell(HC + (.022, .112, -.020), (.172, .062, .168), "head", .02, R=rot(z=-9)), ell(HC + (0, .055, -.012), (.146, .040, .148), "head", .02), cap(HC + (.030, .165, -.020), HC + (.034, .192, -.022), .010, .007, "head", .01), box(HC + (0, -.262, 0), (.4, .30, .4), .001, "head", .010, "-")],
                  (-.19, 1.50, -.22), (.22, 1.70, .18), "a8324a", .055)


def chistera():
    tapa = [cap(HC + (0, .05, -.012), HC + (0, .36, -.012), .112, .130, "head"), box(HC + (0, -.235, 0), (.4, .30, .4), .001, "head", .006, "-"), box(HC + (0, .62, 0), (.4, .33, .4), .001, "head", .010, "-")]
    ala = [ell(HC + (0, .072, -.012), (.200, .013, .198), "head", .008)]
    cinta = [cap(HC + (0, .05, -.012), HC + (0, .36, -.012), .116, .134, "head"), box(HC + (0, -.215, 0), (.4, .30, .4), .001, "head", .003, "-"), box(HC + (0, .450, 0), (.4, .33, .4), .001, "head", .003, "-")]
    return _gorro(tapa + ala, (-.23, 1.50, -.24), (.23, 1.80, .22), "23202e", .070, [((cinta, (-.15, 1.54, -.17), (.15, 1.62, .15), .0060, "c0265e"), {})], gloss=.3)


def lazo_grande():
    c = HC + (0, .160, .020)
    pr = both(lambda s, m: [cap(c + (.018 * m, 0, 0), c + (.110 * m, .034, -.006), .018, .058, "lazo" + s, .012, flat=(2, .42)), cap(c + (.012 * m, -.006, -.012), c + (.075 * m, -.052, -.022), .012, .024, "lazo" + s, .010, flat=(2, .42))])
    d = _gorro(pr, (-.19, 1.53, -.05), (.19, 1.78, .08), "ff3b6e", None, [(([ell(c + (0, .002, .006), (.027, .027, .022), "head")], (-.05, 1.59, -.02), (.05, 1.69, .07), .0050, "ff3b6e"), {})], vox=.0060)
    for s, m in (("L", 1), ("R", -1)):
        d["extra"]["lazo" + s] = ("head", tuple(c + (.015 * m, 0, 0)))
        d["spring"].append(("lazo" + s, c + (.14 * m, .03, 0), .60, 14))
    return d


def halo():
    d = _gorro([torus(HC + (0, .300, -.02), .108, .012, "halo", .001)], (-.14, 1.74, -.16), (.14, 1.82, .12), "ffe27a", None, glow=1.6, line=0, vox=.0056)
    d["extra"], d["spring"] = {"halo": ("head", tuple(HC + (0, .14, -.02)))}, [("halo", HC + (0, .30, -.02), .60, 9)]
    return d


def cascos():
    p, e, s = saca("Vera", "phones glow", ("head",))
    p[1]["lo"] = (-.20, 1.40, -.08)
    p[0]["name"], p[1]["name"] = "gorro", "gorro_0"
    return pz(p, e, s, {"Gorro": Z("gorro"), "Adorno": Z("gorro_0")})


def trebol():
    p, e, s = saca("Violeta", "band clover")
    p[0]["name"], p[1]["name"] = "gorro", "gorro_0"
    return pz(p, e, s, {"Gorro": Z("gorro"), "Adorno": Z("gorro_0")})


# ---------------------------------------------------------------- gafas y máscaras
def _patillas(z=.108, r=.0044, y=.006):
    return both(lambda s, m: [cap(HC + (.096 * m, y, z), HC + (.126 * m, y + .004, .010), r, r, "head", .003)])


def _gafas(marco, cristal=None, color="23263a", vidrio="23263a", glow=0., gloss=1., vox=.0042):
    ps = [part("gafas", marco, (-.18, 1.40, -.16), (.18, 1.55, .17), vox, color, gloss=.8, line=.5)]
    if cristal:
        ps.append(part("cristal", cristal, (-.18, 1.40, -.05), (.18, 1.55, .18), .0048, vidrio, gloss=gloss, glow=glow, line=.4 if not glow else 0))
    return pz(ps, zonas={"Gafas": Z("gafas"), **({"Cristal": Z("cristal")} if cristal else {})})


def gafas_redondas():
    return _gafas(both(lambda s, m: [torus(HC + (.054 * m, -.014, .124), .040, .0046, "head", .002, axis=2)]) + [cap(HC + (-.014, -.004, .126), HC + (.014, -.004, .126), .0044, .0044, "head", .003)] + _patillas(.120, y=-.004), color="d9a441")


def gafas_sol():
    lente = lambda g, d: both(lambda s, m: [box(HC + (.054 * m, -.012, .124 + d), (.044 + g, .031 + g, .006), .005, "head", .001, R=rot(y=9 * m, z=-4 * m))])
    return _gafas(lente(.004, -.001) + [box(HC + (0, .004, .128), (.014, .006, .004), .002, "head", .003)] + _patillas(.112), lente(-.002, .004), "17161e", "2b2440")


def visor():
    c = HC + (0, -.006, .000)
    ban = lambda r, h: [Prim(lambda p: np.maximum(np.maximum(np.abs(np.hypot(p[:, 0] - c[0], (p[:, 2] - c[2])) - r) - .005, np.abs(p[:, 1] - c[1]) - h), .012 - p[:, 2] + np.abs(p[:, 0]) * .1) - .002, "head", .001)]
    return _gafas([q for y in (.034, -.034) for q in [Prim(lambda p, y=y: np.maximum(np.maximum(np.abs(np.hypot(p[:, 0], p[:, 2] - c[2]) - .137) - .007, np.abs(p[:, 1] - c[1] - y) - .005), .006 - p[:, 2]) - .001, "head", .001)]] + both(lambda s, m: [cap(HC + (.128 * m, -.006, .004), HC + (.146 * m, -.006, .004), .030, .026, "head", .004)]), ban(.137, .029), "3a3f58", "ff3ea5", glow=.9)


def parche():
    tira = [torus(HC + (0, .010, -.004), .140, .0045, "head", .001, squash=.98)]
    R = rot(z=-20)
    c = np.array(HC, np.float32)
    f = tira[0].fn
    return _gafas([Prim(lambda p: f((p - c) @ R + c), "head", .001), box(HC + (.050, -.012, .122), (.034, .036, .008), .007, "head", .004, R=rot(y=14))], color="1c1826")


def mascarilla():
    pr = [ell(HC + (0, -.040, .023), (.096, .092, .096), "head", .01), box(HC + (0, .165, 0), (.3, .200, .3), .001, "head", .006, "-"), box(HC + (0, 0, -.19), (.3, .3, .200), .001, "head", .006, "-")]
    pr += both(lambda s, m: [torus(HC + (.104 * m, -.030, .000), .026, .0030, "head", .003, axis=0)])
    d = _gafas(pr, color="9fc4f0", vox=.0052)
    d["parts"][0]["lo"], d["parts"][0]["mat"]["gloss"] = (-.16, 1.32, -.06), .05
    return d


# ---------------------------------------------------------------- barbas: se recortan alrededor de la boca, que va pintada en la cara
def _barba(prims, lo=(-.13, 1.28, -.02), hi=(.13, 1.50, .16), vox=.0050):
    return pz([part("barba", prims, lo, hi, vox, "5a3420", gloss=.12, line=.6)], zonas={"Pelo": Z("barba"), "Barba": Z("barba")})


def perilla():
    p, e, s = saca("Crush", "beard")
    p[0]["name"] = "barba"
    return pz(p, e, s, {"Pelo": Z("barba"), "Barba": Z("barba")})


def bigote():
    return _barba(both(lambda s, m: [cap(HC + (.005 * m, -.050, .117), HC + (.030 * m, -.054, .111), .0085, .0075, "head", .004), cap(HC + (.030 * m, -.054, .111), HC + (.052 * m, -.040, .100), .0075, .0015, "head", .005)]))


def barba_larga():
    pr = [ell(HC + (0, -.058, .016), (.099, .086, .094), "head", .02), cap(HC + (0, -.115, .050), HC + (0, -.185, .062), .058, .010, "head", .030),
          box(HC + (0, .150, 0), (.3, .180, .3), .001, "head", .012, "-"), ell(HC + (0, -.036, .125), (.060, .044, .060), "head", .010, "-"), box(HC + (0, 0, -.215), (.3, .4, .200), .001, "head", .012, "-")]
    pr += both(lambda s, m: [cap(HC + (.004 * m, -.050, .117), HC + (.036 * m, -.058, .108), .009, .008, "head", .004), cap(HC + (.036 * m, -.058, .108), HC + (.054 * m, -.088, .092), .009, .008, "head", .006)])
    return _barba(pr, (-.13, 1.26, -.03), (.13, 1.50, .17), .0056)


# ---------------------------------------------------------------- ropa de arriba
def ropa(n, base, det=None, **mas):
    return de(n, base + (" " + det if det else ""), {"Ropa": Z(*base.split()), **({"Detalles": Z(*det.split())} if det else {})}, **mas)


def camiseta():
    d = ropa("Crush", "shirt", "collar")()
    d["parts"].append(saca("Crush", "arms")[0][0])
    d["zonas"]["Piel"] = Z("arms")
    return d


def jersey():
    p, _, _ = saca("Alma", "knit")
    p[0]["prims"] = [q for q in p[0]["prims"] if q.bone != "figura"]
    return pz(p, zonas={"Ropa": Z("knit")})


def _brazos():
    return part("arms", both(lambda s, m: [cap((.105 * m, 1.225, 0), (.345 * m, 1.225, 0), .042, .036, "arm" + s, .004), cap((.345 * m, 1.225, 0), (.415 * m, 1.225, 0), .036, .034, "fore" + s, .010), cap((.415 * m, 1.225, 0), (.515 * m, 1.225, 0), .034, .0225, "fore" + s, .010)]) + [cap((-.105, 1.222, -.002), (.105, 1.222, -.002), .047, .047, "chest", .03), ell((0, 1.17, -.002), (.106, .090, .076), "chest", .05)],
                (-.60, 1.05, -.11), (.60, 1.32, .11), .0068, PIEL, spread=.0068)


def tirantes():
    bust = [ell((0, 1.145, 0), (.122, .118, .091), "chest", .05), ell((0, 1.00, 0), (.104, .13, .086), "spine", .06), ell((0, .880, 0), (.128, .075, .102), "hips", .05)]
    bajo = [cap((-.105, 1.222, -.002), (.105, 1.222, -.002), .047, .047, "chest", .03), ell((0, 1.17, -.002), (.106, .090, .076), "chest", .05)]
    top = bust + [box((0, 1.40, 0), (.4, .220, .4), .001, "chest", .012, "-")]
    return pz([_brazos(), part("top", top, (-.16, .77, -.13), (.16, 1.24, .13), .0082, "ff5fb0", "ff8a5c", (.85, 1.18), gloss=.05), part("asas", rig.straps(bajo, .066, .0170, .0080, 1.150), (-.11, 1.13, -.12), (.11, 1.31, .12), .0046, "ff8a5c")],
              zonas={"Piel": Z("arms"), "Ropa": Z("top", "asas")})


def camisa():
    arms = limb_prims((.050, .049, .050))[0]
    torso = [ell((0, 1.145, 0), (.126, .120, .094), "chest", .05), ell((0, 1.00, 0), (.108, .13, .090), "spine", .06), ell((0, .880, 0), (.132, .080, .106), "hips", .05)]
    cuello = [rig.lapel(1), rig.lapel(-1), rig.collar_back(), torus((0, 1.258, -.004), .042, .010, "chest", .001)]
    puno = both(lambda s, m: [cap((.475 * m, 1.225, 0), (.510 * m, 1.225, 0), .053, .053, "fore" + s, .003)])
    bot = [ell((0, y, z), (.008, .008, .005), b) for y, z, b in ((1.165, .096, "chest"), (1.105, .096, "chest"), (1.045, .091, "spine"), (.985, .090, "spine"), (.925, .096, "hips"))]
    return pz([part("camisa", torso + arms, (-.60, .77, -.14), (.60, 1.31, .14), .0100, "f4f6ff", "dfe4fa", (.85, 1.2), gloss=.05), part("cuello_c", cuello, (-.11, 1.17, -.11), (.11, 1.31, .13), .0042, "ffffff", line=.8),
               part("punos", puno, (-.58, 1.16, -.07), (.58, 1.29, .07), .0060, "ffffff"), part("botones", bot, (-.02, .90, .07), (.02, 1.19, .12), .0036, "3a3f58", gloss=.5, line=.5)], zonas={"Ropa": Z("camisa"), "Detalles": Z("cuello_c", "punos", "botones")})


def abrigo():
    arms = limb_prims((.058, .056, .060))[0]
    alto = [ell((0, 1.145, 0), (.142, .122, .106), "chest", .05), ell((0, 1.00, 0), (.124, .13, .106), "spine", .06), ell((0, .880, 0), (.140, .080, .118), "hips", .05)]
    bajo = both(lambda s, m: [cap((.052 * m, .86, 0), (.082 * m, .48, 0), .104, .132, "leg" + s, .05)])
    raja = [Prim(lambda p: np.maximum(np.abs(p[:, 0]) - .010 - np.clip(.90 - p[:, 1], 0, 1) * .16, -p[:, 2]), "hips", .006, "-"), box((0, .22, 0), (.5, .20, .5), .001, "hips", .006, "-")]
    sol = [torus((0, 1.262, -.010), .072, .024, "chest", .02, squash=.92)] + both(lambda s, m: [box((.046 * m, 1.150, .104), (.026, .070, .008), .006, "chest", .004, R=rot(z=-16 * m, x=-6))])
    bot = [ell((x, y, .112 + .004 * (y < 1)), (.011, .011, .006), b) for x in (-.040, .040) for y, b in ((1.035, "spine"), (.965, "spine"))]
    return pz([part("abrigo", alto + arms + bajo + raja, (-.60, .40, -.20), (.60, 1.33, .20), .0104, "3a4a6e", "2c3854", (.45, 1.0), gloss=.08), part("solapas", sol, (-.12, 1.05, -.11), (.12, 1.32, .14), .0060, "26304a"), part("botones", bot, (-.06, .94, .08), (.06, 1.06, .14), .0044, "ffc83a", gloss=.9, line=.6)],
              zonas={"Ropa": Z("abrigo"), "Detalles": Z("solapas", "botones")})


def armadura():
    k = .004
    pec = [box((0, 1.155, .006), (.140, .092, .108), .045, "chest", k), box((0, 1.150, .100), (.080, .055, .024), .018, "chest", .02), box((0, .885, 0), (.136, .050, .112), .035, "hips", k)]
    pec += both(lambda s, m: [ell(P("arm" + s) + (.014 * m, .022, 0), (.084, .068, .084), "arm" + s, .01), ell(P("arm" + s) + (.040 * m, .006, 0), (.076, .060, .078), "arm" + s, .01), cap(P("fore" + s) + (.040 * m, 0, 0), P("hand" + s) - (.030 * m, 0, 0), .054, .050, "fore" + s, k)])
    malla = limb_prims((.046, .044, .044))[0] + [ell((0, 1.10, 0), (.112, .14, .090), "chest", .05), ell((0, .98, 0), (.108, .12, .092), "spine", .06)]
    luz = [ell((0, 1.150, .124), (.026, .026, .012), "chest")]
    return pz([part("placas", pec, (-.60, .82, -.15), (.60, 1.34, .16), .0092, "cfd6ea", "8d97b8", (.85, 1.3), gloss=.85, spread=.003), part("malla", malla, (-.60, .84, -.13), (.60, 1.30, .13), .0100, "3a3f58", gloss=.4), part("luz", luz, (-.04, 1.11, .09), (.04, 1.19, .15), .0044, "38c8ff", glow=1.8, line=0)],
              zonas={"Ropa": Z("placas"), "Detalles": Z("malla"), "Cristal": Z("luz")})


def chaleco():
    d = ropa("Violeta", "vest", "sleeves collar")()
    return d


# ---------------------------------------------------------------- ropa de abajo
def _piernas(c1=PIEL, c2=None, corte=(0, 0), deco=0, leg=(.066, .053, .046)):
    return part("legs", limb_prims(leg=leg)[1], (-.2, .09, -.12), (.2, .95, .12), .0100, c1, c2, corte, deco=deco)


def _cadera(c):
    return part("cadera", [ell((0, .86, 0), (.114, .074, .092), "hips")], (-.14, .76, -.12), (.14, .95, .12), .010, c)


def pantalon(n, extra=""):
    return de(n, "pants" + extra, {"Abajo": Z("pants"), **({"Detalles": Z("belt")} if extra else {})})


def pantalon_ancho():
    legs = both(lambda s, m: [cap(P("leg" + s) + (.004 * m, .01, 0), P("shin" + s) + (.008 * m, 0, 0), .076, .074, "leg" + s, .008), cap(P("shin" + s) + (.008 * m, 0, 0), P("foot" + s) + (.016 * m, .050, .004), .074, .088, "shin" + s, .008), box(P("foot" + s) + (0, -.150, 0), (.13, .160, .2), .001, "shin" + s, .006, "-")])
    # cada pierna se recorta por su lado para que no se peguen
    return pz([part("ancho", [ell((0, .850, 0), (.130, .086, .100), "hips", .03)] + legs, (-.24, .08, -.14), (.24, .96, .14), .0100, "5a6e9e", "465684", (.1, .85), spread=.012, gloss=.04)], zonas={"Abajo": Z("ancho")})


def pantalon_corto():
    p, _, _ = saca("Kitsu", "shorts")
    return pz([p[0], _piernas()], zonas={"Abajo": Z("shorts"), "Piel": Z("legs")})


def falda(n, piezas, media):
    return de(n, piezas, {"Abajo": Z(*[p for p in piezas.split() if p != "legs"]), "Medias": [("legs", media)], **({"Piel": [("legs", "a")]} if media == "b" else {})})


def falda_larga():
    y0, pr = .28, [cap((0, .945, 0), (0, .86, 0), .096, .130, "hips", .04)]
    pr += both(lambda s, m: [cap((.050 * m, .86, 0), (.066 * m, .56, 0), .096, .126, "leg" + s, .06), cap((.066 * m, .56, 0), (.082 * m, y0 + .02, 0), .126, .160, "shin" + s, .06)]) + [box((0, y0 - .20, 0), (.5, .20, .5), .001, "hips", .006, "-")]
    vol = both(lambda s, m: [cap((.080 * m, y0 + .055, 0), (.083 * m, y0 + .010, 0), .160, .172, "shin" + s, .06)]) + [box((0, y0 - .21, 0), (.5, .20, .5), .001, "hips", .004, "-"), box((0, y0 + .27, 0), (.5, .22, .5), .001, "hips", .004, "-")]
    return pz([part("skirt", pr, (-.30, y0 - .03, -.24), (.30, 1.05, .24), .0104, "c94f7c", "a83c74", (.3, .9), spread=.035, gloss=.05), part("vuelo", vol, (-.32, y0 - .04, -.24), (.32, y0 + .10, .24), .0092, "fff1e6", spread=.035), _piernas(), _cadera("a83c74")],
              zonas={"Abajo": Z("skirt", "cadera"), "Medias": Z("vuelo"), "Piel": Z("legs")})


# ---------------------------------------------------------------- zapatos y manos
def _zap(c, s, **mat):
    f = rig.shoes(c, s)
    for p in f:
        p["mat"].update(mat)
    return f


ZAPA = {"Zapatos": Z("shoeL", "shoeR"), "Suelas": Z("soleL", "soleR")}


def zapatillas():
    return pz(_zap("ff5c8a", "ffffff"), zonas=ZAPA)


def botas():
    cana = both(lambda s, m: [cap(P("foot" + s) + (0, .030, -.002), P("shin" + s) + (0, -.120, 0), .058, .070, "shin" + s, .01), torus(P("shin" + s) + (0, -.112, 0), .064, .013, "shin" + s, .008), box(P("shin" + s) + (0, .10, 0), (.14, .205, .2), .001, "shin" + s, .006, "-")])
    return pz(_zap("4a2c1e", "241610") + [part("cana", cana, (-.19, .08, -.10), (.19, .45, .10), .0078, "4a2c1e", gloss=.35)], zonas={**ZAPA, "Zapatos": ZAPA["Zapatos"] + Z("cana")})


def _pie(color, zona, r=.044, largo=.088):
    f = both(lambda s, m: [cap(P("foot" + s) + (0, .06, 0), P("foot" + s) + (0, -.02, 0), .045, r, "foot" + s, .03), ell(P("foot" + s) + (.004 * m, -.050, .040), (r * 1.06, .036, largo), "foot" + s, .03), box(P("foot" + s) + (0, -.135, .04), (.075, .050, .3), .001, "foot" + s, .006, "-")])
    return pz([part("pies", f, (-.18, -.01, -.09), (.18, .20, .17), .0080, color, gloss=.05)], zonas={zona: Z("pies")})


def patitas():
    d = _pie("ffffff", "Zapatos", .054, .092)
    d["parts"].append(part("deditos", both(lambda s, m: [ell(P("foot" + s) + (x, -.058, .128 - abs(x) * .3), (.021, .021, .018), "foot" + s, .004) for x in (-.032, 0, .032)]), (-.16, .0, .07), (.16, .07, .17), .0060, "ffffff"))
    d["zonas"]["Zapatos"] += Z("deditos")
    return d


def manos(estilo, color, zona, puno=False, **mat):
    def f():
        ps = rig.hands(estilo, color=color, **mat)
        z = Z("handL", "handR")
        if puno:
            ps.append(part("guante", both(lambda s, m: [cap((.478 * m, 1.225, 0), (.520 * m, 1.225, 0), .058, .040, "fore" + s, .004)]), (-.58, 1.15, -.07), (.58, 1.30, .07), .0060, color, **mat))
            z += Z("guante")
        return pz(ps, zonas={zona: z})
    return f


# ---------------------------------------------------------------- cuello, espalda y cola
def cuello(n, piezas, huesos=None):
    def f():
        p, e, s = saca(n, piezas, huesos)
        for q in p:
            q["name"] = "c_" + q["name"]
        return pz(p, e, s, {"Cuello": Z(*[q["name"] for q in p])})
    return f


def corbata():
    pr = [box((0, 1.205, .100), (.017, .016, .012), .007, "chest", .004), cap((0, 1.190, .104), (0, 1.045, .110), .012, .027, "corbata", .004, flat=(2, .36)), cap((0, 1.045, .110), (0, 1.000, .106), .027, .003, "corbata", .004, flat=(2, .36))]
    return pz([part("c_corbata", pr, (-.05, .98, .07), (.05, 1.23, .14), .0048, "c0265e", gloss=.2, line=.7)], {"corbata": ("chest", (0, 1.195, .104))}, [("corbata", np.array((0, 1.00, .108)), .62, 9)], {"Cuello": Z("c_corbata")})


def _hoja(z, ancho, y0, y1, huesos, g=.006):
    """Tela colgada de y1 a y0. z(y) y ancho(y) le dan la forma; cada tramo sigue a su hueso."""
    n, out = len(huesos), []
    for i, h in enumerate(huesos):
        a, b = y1 - (y1 - y0) * i / n, y1 - (y1 - y0) * (i + 1) / n

        def fn(p, a=a, b=b):
            x, y, w = p[:, 0], np.clip(p[:, 1], y0, y1), ancho(np.clip(p[:, 1], y0, y1))
            f = z(y) + .55 * x * x + .010 * np.sin(x / w * 11) * (y1 - y) / (y1 - y0)
            return (np.maximum(np.maximum(np.abs(p[:, 2] - f) * .85 - g, np.abs(x) - w), np.maximum(p[:, 1] - a, b - p[:, 1])) - .002) * .9
        out.append(Prim(fn, h, .010))
    return out


def capa():
    n, y1, y0 = ("capa0", "capa1", "capa2"), 1.262, .34
    z, w = lambda y: -.112 - .125 * (y1 - y) / (y1 - y0), lambda y: .118 + .120 * (y1 - y) / (y1 - y0)
    ex, sp = chain(n, "chest", [(0, y, z(y)) for y in (y1, .95, .65, y0)], .42, 7)
    broche = [torus((0, 1.250, -.004), .080, .015, "chest", .01, squash=1.05), ell((0, 1.238, .084), (.018, .018, .010), "chest", .002)]
    return pz([part("e_capa", _hoja(z, w, y0, y1, n), (-.27, .31, -.31), (.27, 1.29, -.03), .0088, "c0265e", "7a1846", (.4, 1.1), spread=.05, gloss=.05), part("e_broche", broche, (-.12, 1.20, -.12), (.12, 1.29, .12), .0058, "ffc83a", gloss=.8)], ex, sp, {"Espalda": Z("e_capa"), "Adorno": Z("e_broche")})


def mochila():
    c = np.array((0, 1.065, -.172))
    pr = [box(c, (.112, .138, .064), .050, "chest", .01), box(c + (0, -.050, -.060), (.080, .062, .026), .022, "chest", .010)]
    tor = [ell((0, 1.145, 0), (.142, .124, .106), "chest", .05), ell((0, 1.00, 0), (.130, .13, .106), "chest", .06), cap((-.115, 1.225, -.002), (.115, 1.225, -.002), .060, .060, "chest", .03)]
    det = [torus(c + (0, .150, .010), .026, .007, "chest", .002, axis=2), box(c + (0, -.030, -.088), (.056, .004, .004), .002, "chest", .001), box(c + (0, .075, -.063), (.090, .004, .004), .002, "chest", .001)]
    return pz([part("e_mochila", pr, (-.14, .90, -.29), (.14, 1.23, -.08), .0080, "ffb02e", "ff8a2e", (.92, 1.2), gloss=.08), part("e_asas", rig.straps(tor, .088, .0165, .0075, .985), (-.13, .96, -.16), (.13, 1.32, .15), .0056, "4a3a62"), part("e_det", det, (-.11, .99, -.28), (.11, 1.27, -.13), .0050, "4a3a62")],
              zonas={"Espalda": Z("e_mochila"), "Adorno": Z("e_asas", "e_det")})


def alas_angel():
    ex, sp, pr = {}, [], []
    for s, m in (("L", 1), ("R", -1)):
        b, r = "ala" + s, np.array((.045 * m, 1.150, -.105))
        ex[b], sp = ("chest", tuple(map(float, r))), sp + [("ala" + s, np.array((.42 * m, 1.30, -.20)), .72, 8)]
        codo, punta = r + (.150 * m, .150, -.045), r + (.360 * m, .215, -.075)
        pr += [cap(r, codo, .026, .030, b, .012), cap(codo, punta, .030, .014, b, .012)]
        for i, t in enumerate(np.linspace(0, 1, 9)):
            q = r + (codo - r) * t * 2 if t < .5 else codo + (punta - codo) * (t - .5) * 2
            a = np.radians(8 + 58 * t)
            L = .150 + .150 * np.sin(t * 2.3)
            pr.append(cap(q, q + np.array((np.sin(a) * m, -np.cos(a), -.05)) * L, .034, .026, b, .004, flat=(2, .28)))
    return pz([part("e_alas", pr, (-.74, .82, -.27), (.74, 1.42, -.07), .0072, "ffffff", "dfe6ff", (.95, 1.30), gloss=.05)], ex, sp, {"Espalda": Z("e_alas")})


def alas_demonio():
    ex, sp, pr, hueso = {}, [], [], []
    for s, m in (("L", 1), ("R", -1)):
        b, r = "ala" + s, np.array((.045 * m, 1.150, -.105))
        ex[b], sp = ("chest", tuple(map(float, r))), sp + [("ala" + s, np.array((.42 * m, 1.30, -.20)), .72, 9)]
        codo = r + (.170 * m, .200, -.050)
        dedos = [r + v for v in ((.400 * m, .130, -.080), (.330 * m, -.060, -.075), (.205 * m, -.150, -.055), (.050 * m, -.120, -.015))]
        hueso += [cap(r, codo, .016, .014, b, .008), cap(codo, codo + (.018 * m, .050, 0), .012, .001, b, .006)] + [cap(codo, d, .011, .004, b, .006) for d in dedos[:3]]
        poli = [r] + [codo] + [x for i in range(3) for x in (dedos[i], codo * .30 + (dedos[i] + dedos[i + 1]) * .35)] + [dedos[3]]
        V = np.array([(p[0], p[1]) for p in poli])

        def fn(p, V=V, r=r, m=m):
            q, d, ins = p[:, :2], np.full(len(p), 9.), np.zeros(len(p), bool)
            for i in range(len(V)):
                a, e = V[i], V[(i + 1) % len(V)] - V[i]
                w = q - a
                d = np.minimum(d, np.linalg.norm(w - np.clip(w @ e / (e @ e), 0, 1)[:, None] * e, axis=1))
                c = V[(i + 1) % len(V)]
                ins ^= ((a[1] > q[:, 1]) != (c[1] > q[:, 1])) & (q[:, 0] < (c[0] - a[0]) * (q[:, 1] - a[1]) / (c[1] - a[1] + 1e-12) + a[0])
            z = p[:, 2] - (r[2] - .20 * np.clip((p[:, 0] - r[0]) * m, 0, 1))
            return np.maximum(np.where(ins, -d, d), np.abs(z) - .0045) * .9
        pr.append(Prim(fn, b, .001))
    return pz([part("e_alas", pr, (-.50, .95, -.23), (.50, 1.40, -.08), .0066, "8a1f3c", "4a1430", (1.0, 1.35), gloss=.15), part("e_huesos", hueso, (-.50, .95, -.23), (.50, 1.44, -.07), .0064, "2b1a26", gloss=.3)], ex, sp, {"Espalda": Z("e_alas"), "Adorno": Z("e_huesos")})


def propulsor():
    tubo = both(lambda s, m: [cap((.062 * m, 1.175, -.165), (.062 * m, 1.000, -.165), .050, .050, "chest", .004), cap((.062 * m, 1.220, -.165), (.062 * m, 1.255, -.165), .030, .006, "chest", .010)]) + [box((0, 1.10, -.125), (.060, .070, .030), .012, "chest", .008)]
    boca = both(lambda s, m: [cap((.062 * m, .965, -.165), (.062 * m, .900, -.165), .026, .046, "chest", .004), box((.062 * m, .840, -.165), (.08, .040, .08), .001, "chest", .003, "-")])
    fuego = both(lambda s, m: [cap((.062 * m, .875, -.165), (.062 * m, .775, -.165), .030, .003, "chest", .01), torus((.062 * m, 1.090, -.165), .0510, .005, "chest", .001)])
    return pz([part("e_tubos", tubo, (-.13, .93, -.23), (.13, 1.28, -.07), .0072, "eef2fb", "b8c2de", (1.0, 1.2), gloss=.8), part("e_bocas", boca, (-.13, .86, -.23), (.13, 1.00, -.10), .0066, "3a3f58", gloss=.6), part("e_fuego", fuego, (-.13, .76, -.23), (.13, 1.11, -.10), .0058, "38c8ff", glow=2., line=0)],
              zonas={"Espalda": Z("e_tubos"), "Adorno": Z("e_bocas"), "Cristal": Z("e_fuego")})


def cola_de(n):
    def f():
        p, e, s = saca(n, "tail")
        p[0]["name"] = "cola"
        k = [("cola", "a")]
        return pz(p, e, s, {"Pelo": k, "Puntas": [("cola", "b")], "Cola": k})
    return f


def cola_diablo():
    p = [(0, .90, -.085), (0, .82, -.17), (.04, .78, -.26), (.07, .86, -.35), (.05, 1.00, -.39), (.0, 1.12, -.37)]
    ex, sp = chain([f"tail{i}" for i in range(5)], "hips", p, .35, 8)
    pr = [cap(p[i], p[i + 1], .017 - .001 * i, .016 - .001 * i, f"tail{i}", .01) for i in range(5)]
    q = np.array(p[5], float)
    pr += [cap(q, q + (0, .085, .012), .040, .002, "tail4", .006, flat=(2, .35))] + both(lambda s, m: [cap(q, q + (.045 * m, -.022, 0), .022, .002, "tail4", .008, flat=(2, .5))])
    return pz([part("cola", pr, (-.08, .74, -.45), (.13, 1.24, -.05), .0062, "4a2436", "c0304e", (1.02, 1.14))], ex, sp, {"Cola": Z("cola")})


def cola_conejo():
    c, rng = np.array((0, .885, -.135)), np.random.default_rng(3)
    v = rng.normal(size=(26, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    return pz([part("cola", [ell(c, (.050,) * 3, "tail0")] + [ell(c + u * .040, (.020,) * 3, "tail0", .008) for u in v], (-.08, .80, -.22), (.08, .97, -.05), .0066, "ffffff")], {"tail0": ("hips", (0, .885, -.08))}, [("tail0", np.array((0, .885, -.18)), .6, 14)], {"Pelo": Z("cola"), "Cola": Z("cola")})


PIEZAS = {
    "cuerpo": {n: nada for n in CUERPOS},
    "cara": {"Suave": cara_suave, "Muñeca": cara_muneca, "Adulta": de("Alma", "face", {"Piel": Z("face")}, face=dict(style=1, eye=(.047, -.010), size=(.0245, .0260))),
             "Marcada": de("Crush", "face", {"Piel": Z("face")}, face=dict(style=1, eye=(.050, -.012), size=(.0250, .0285))), "Zorro": cara_zorro, "Robot": cara_robot},
    "pelo": {"Calvo": nada, "Corto": pelo("Nova"), "Bob": pelo("Violeta"), "Lateral": pelo("Vera"), "Largo": pelo("Luna"), "Ondas": pelo("Alma"), "Coletas": pelo("Akari", "hair ties"), "Cola alta": pelo_cola, "Moños": pelo_monos,
             "Tupé": pelo("Crush"), "Rizado": pelo_rizado, "Cresta": pelo_cresta, "Rapado": pelo_rapado},
    "orejas": {"Nada": nada, "Humanas": orejas_humanas, "Elfo": orejas_elfo, "Gato": orejas_gato, "Zorro": orejas_zorro, "Conejo": orejas_conejo, "Oso": orejas_oso, "Cuernos": cuernos},
    "gorro": {"Nada": nada, "Gorra": gorra, "De lana": gorro_lana, "Boina": boina, "Bruja": gorro_bruja, "Chistera": chistera, "Corona": corona, "Lazo": lazo_grande, "Trébol": trebol, "Cascos": cascos, "Halo": halo},
    "gafas": {"Nada": nada, "Cuadradas": de("Crush", "glasses", {"Gafas": Z("glasses")}), "Redondas": gafas_redondas, "De sol": gafas_sol, "Visor": visor, "Parche": parche, "Mascarilla": mascarilla},
    "barba": {"Nada": nada, "Bigote": bigote, "Perilla": perilla, "Larga": barba_larga},
    "ropa": {"Camiseta": camiseta, "Tirantes": tirantes, "Camisa": camisa, "Sudadera": ropa("Nova", "hoodie", "pocket"), "Jersey": jersey, "Deportiva": ropa("Akari", "jacket"), "Chupa": ropa("Vera", "jacket", "top"), "Chaleco": chaleco,
             "Gótica": ropa("Luna", "dress", "collar"), "Abrigo": abrigo, "Armadura": armadura},
    "abajo": {"Pantalón": pantalon("Nova"), "Vaqueros": pantalon("Alma", " belt"), "Cargo": pantalon("Vera"), "Ancho": pantalon_ancho, "Corto": pantalon_corto, "Falda": falda("Akari", "skirt hips legs", "b"), "De cuadros": falda("Violeta", "skirt hips legs", "b"),
              "Gótica": falda("Luna", "skirt legs", "ab"), "Larga": falda_larga},
    "zapatos": {"Zapatillas": zapatillas, "Botas": botas, "Calcetines": lambda: _pie("ffffff", "Zapatos"), "Descalzo": lambda: _pie(PIEL, "Piel"), "Patitas": patitas},
    "manos": {"Piel": manos("soft", PIEL, "Piel"), "Guantes": manos("paw", "f4f1ff", "Manos", True), "Patas": manos("paw", "ffffff", "Manos"), "Robot": manos("bot", "8d95b5", "Manos", gloss=.9), "Garras": manos("claw", "2b1a26", "Manos", gloss=.6)},
    "cuello": {"Nada": nada, "Bufanda": cuello("Kitsu", "scarf"), "Corbata": corbata, "Pajarita": cuello("Luna", "bow"), "Cascabel": cuello("Luna", "collar bell"), "Joya": cuello("Violeta", "gem bow")},
    "espalda": {"Nada": nada, "Mochila": mochila, "Capa": capa, "Ángel": alas_angel, "Demonio": alas_demonio, "Propulsor": propulsor},
    "cola": {"Nada": nada, "Gato": cola_de("Luna"), "Zorro": cola_de("Kitsu"), "Conejo": cola_conejo, "Diablo": cola_diablo},
}
BASE = dict(cuerpo="Normal", cara="Suave", pelo="Corto", orejas="Nada", gorro="Nada", gafas="Nada", barba="Nada", ropa="Camiseta", abajo="Vaqueros", zapatos="Zapatillas", manos="Piel", cuello="Nada", espalda="Nada", cola="Nada")
GENIOS = {"Alegre": "Nova", "Juguetón": "Kitsu", "Robótico": "R-07", "Tsundere": "Luna", "Pura energía": "Akari", "Tipo duro": "Vera", "Dulce": "Violeta", "Chulo": "Crush", "Sereno": "Alma", "Gruñón": "OMEGA"}   # carácter -> de quién saca las frases y reacciones
PELOS = ("35e0d0", "3a2a5e", "ffc744", "eef0ff", "2c2250", "7a4a2c", "e8344e", "23202e", "ff5fb0", "f2d58a", "8c3416", "5fd068", "3f7bff")


def limpia(p):
    """Receta completa y válida: lo que falte o no exista vuelve a lo normal."""
    p = p if isinstance(p, dict) else {}
    return {k: p[k] if isinstance(p.get(k), str) and p[k] in PIEZAS[k] else v for k, v in BASE.items()}


def monta(nombre, receta):
    """Junta las piezas elegidas en un personaje como los de rig.py y dice qué colores se le pueden cambiar."""
    receta = limpia(receta)
    parts, extra, spring, zonas, cara, corta = [], {}, [], {}, {}, None
    piezas = {k: PIEZAS[k][o]() for k, o in receta.items()}
    corta = piezas["gorro"].get("corta")
    for k, d in piezas.items():
        for p in d["parts"]:
            p["mat"]["ranura"] = k
            p["clave"] = (k, receta[k], p["name"], corta if k == "pelo" else None, p.get("sello"))
            if k == "pelo" and corta is not None and p["name"] == "hair":   # el gorro tapa el pelo de arriba
                p["prims"] = p["prims"] + [box(HC + (0, corta + .40, 0), (.6, .40, .6), .001, "head", .008, "-")]
            if any(q["name"] == p["name"] for q in parts):
                raise ValueError(f"pieza repetida: {p['name']}")
            parts.append(p)
        extra.update(d["extra"])
        spring += d["spring"]
        for z, v in d["zonas"].items():
            zonas.setdefault(z, []).extend(v)
        cara.update(d.get("face", {}))
    if corta is not None and receta["pelo"] in ("Coletas", "Cola alta", "Moños"):   # las gomas no asoman por el gorro si quedan por encima
        parts = [p for p in parts if p["name"] != "ties" or receta["pelo"] == "Coletas"]
        if not any(p["name"] == "ties" for p in parts):
            zonas["Adorno"] = [x for x in zonas.get("Adorno", []) if x[0] != "ties"]
    mats = {p["name"]: p["mat"] for p in parts}
    metal = piezas["cara"].get("metal")
    skin, skin2 = rig.pal("eef2fb" if metal else "ff8a3c" if receta["cara"] == "Zorro" else PIEL), rig.pal(PIEL2)
    for n, s in zonas.get("Piel", []):   # toda la piel, del mismo tono
        if "a" in s:
            mats[n]["color"] = skin
        if "b" in s:
            mats[n]["color2"] = skin2 if n == "face" and not metal and receta["cara"] != "Zorro" else skin
    if "hair" in mats:   # orejas, cola y barba nacen del color del pelo
        for z, c in (("Pelo", "color"), ("Puntas", "color2")):
            for n, s in zonas.get(z, []):
                if n != "hair":
                    mats[n]["color"] = mats["hair"]["color"] if z == "Pelo" else mats[n]["color"]
                    if s == "ab" or z == "Puntas":
                        mats[n]["color2"] = mats["hair"][c]
    c = CUERPOS[receta["cuerpo"]]
    if "ojos" in c:
        cara["size"] = tuple(a * b for a, b in zip(cara["size"], c["ojos"]))
    zonas = {z: zonas[z] for z in ORDEN if zonas.get(z)}
    a = dict(name=nombre, parts=parts, extra=extra, spring=spring, accent="5fd0ff", scale=c.get("scale", 1.), head=c.get("head", 1.30), gap=c.get("gap", .25), forma=dict(c.get("forma", {})), zonas=zonas, raro=piezas["cara"].get("raro", False),
             fuente=repr((sorted(receta.items()), [d.get("sello") for d in piezas.values()])).encode(), face=dict(dict(iris=rig.pal("3f7bff"), iris2=rig.pal("2a3a9e"), brow=rig.pal("4a3428")), **cara))
    return a
