"""Editor en vivo: proporciones y colores de cada personaje, guardados en ajustes.json."""
import colorsys
import copy
import json
import os
import random

import numpy as np

from .rig import CACHE, NO_ADULT
from .solve import SIDE, axis, mul, turn

CARPETA = CACHE.parent / "personajes"   # los creados por ti
SHAPE = (  # clave, nombre, mínimo, máximo
    ("alto", "Altura", .55, 1.60), ("cabeza", "Cabeza", .60, 1.60), ("hombros", "Ancho de hombros", .80, 1.30), ("torso", "Torso", .75, 1.45), ("cintura", "Cintura", .75, 1.45),
    ("brazos", "Grosor de brazos", .65, 1.70), ("manos", "Manos", .70, 1.80), ("piernas", "Grosor de piernas", .70, 1.50), ("largo", "Largo de piernas", .75, 1.35),
    ("figura", "Figura: delgada o con curvas", .70, 1.30))
ONLY = {"figura": ("Alma",)}  # controles que solo tiene algún personaje
CHILD = dict.fromkeys(("Sona", "Katie"), ("alto", "cabeza", "brazos", "manos"))  # son menores: sin controles de figura ni versión adulta


def shapes(name):
    return [(i, x) for i, x in enumerate(SHAPE) if name in ONLY.get(x[0], (name,)) and x[0] in CHILD.get(name, (x[0],))]


FACE = (  # clave, nombre, mínimo, máximo, valor normal
    ("ojos", "Tamaño de ojos", .70, 1.30, 1.), ("redondos", "Ojos rasgados o redondos", .60, 1.25, 1.), ("separa", "Separación de ojos", .86, 1.16, 1.), ("giro", "Inclinación de ojos", -1., 1., 0.),
    ("ceja_y", "Altura de cejas", -1., 1., 0.), ("ceja_a", "Ángulo de cejas", -1., 1., 0.), ("ceja_g", "Grosor de cejas", .5, 2.6, 1.), ("gesto_k", "Fuerza de la expresión", .3, 1.5, 1.),
    ("pose_k", "Fuerza de la postura", .3, 1.6, 1.))
NO_BROWS = ["R-07", "OMEGA"]
CREADOS = {}   # personajes hechos con el creador: nombre -> lo que guarda su archivo (lo llena creador.py)
# Se suman a tu cara y a tu postura reales: tus gestos se siguen viendo.
MOODS = {  # (párpados, mirada y, cejas arriba, enfado, boca abierta, sonrisa, morritos)
    "Natural": (0, 0, 0, 0, 0, 0, 0), "Alegre": (0, 0, .35, 0, .10, .75, 0), "Chulo": (.32, 0, .10, .30, 0, .55, 0), "Serio": (.10, 0, 0, .40, 0, -.35, 0),
    "Enfadado": (.12, 0, 0, .95, 0, -.80, 0), "Triste": (.22, -.45, .85, 0, 0, -.80, 0), "Dormido": (.52, -.30, .10, 0, 0, 0, 0), "Asombro": (0, .10, 1., 0, .40, 0, .35),
    "Nervioso": (0, .20, .70, 0, .12, -.45, 0)}
POSES = {  # (columna, pecho, cabeza delante, cabeza de lado, brazos hacia fuera, cadera de lado)
    "Natural": (0, 0, 0, 0, 0, 0), "Heroico": (-.03, -.13, -.02, 0, .24, 0), "Chulo": (-.04, -.08, -.13, .13, .14, .07), "Tímido": (.05, .13, .14, .12, -.07, 0),
    "Cansado": (.12, .16, .20, .04, -.02, 0), "Elegante": (-.02, -.07, -.04, .06, -.04, .05), "Malote": (.10, .12, -.14, 0, .34, 0)}
EYE_TYPES = {"Original": None, "Boy": "boy", "Girl": "girl", "Sona": "sona"}  # idea de @NosiaDelia
NO_EYES = ["Kitsu", "R-07", "OMEGA", "Oliver"]  # no humanos: conservan los suyos
OPTIONS = {"gesto": MOODS, "pose": POSES, "tipo": EYE_TYPES}
TABS = ("Cuerpo", "Cara", "Color")
PARTS = {"Cuerpo": "forma", "Cara": "rasgos", "Color": "color"}
SKIN = [("face", "ab"), ("handL", "ab"), ("handR", "ab")]
SHOES = [("shoeL", "ab"), ("shoeR", "ab")]
SOLES = [("soleL", "ab"), ("soleR", "ab")]
HANDS = [("handL", "ab"), ("handR", "ab")]
ZONES = {  # zona -> [(pieza, colores que cambia: a principal, b del degradado)]; None marca los colores especiales
    "Nova": {"Pelo": [("hair", "a")], "Puntas": [("hair", "b")], "Piel": SKIN, "Sudadera": [("hoodie", "ab"), ("pocket", "ab")], "Pantalón": [("pants", "ab")], "Zapatos": SHOES},
    "Kitsu": {"Pelaje": [("fur", "ab"), ("face", "ab"), ("ears", "a"), ("tail", "a")], "Cola": [("tail", "b")], "Patas": HANDS, "Bufanda": [("scarf", "ab")], "Pantalón": [("shorts", "ab")]},
    "R-07": {"Carcasa": [("shell", "ab")] + SHOES, "Chasis": [("frame", "ab"), ("ear", "ab")] + SOLES, "Manos": HANDS, "Luces": [("glow", "ab")]},
    "Luna": {"Pelo": [("hair", "a"), ("ears", "ab"), ("tail", "a")], "Puntas": [("hair", "b"), ("tail", "b")], "Piel": SKIN, "Vestido": [("dress", "ab"), ("skirt", "ab"), ("trousers", "ab")],
             "Lazo": [("bow", "ab")] + SOLES, "Medias": [("legs", "ab")]},
    "Akari": {"Pelo": [("hair", "a")], "Puntas": [("hair", "b")], "Piel": SKIN + [("legs", "a")], "Chaqueta": [("jacket", "ab")], "Falda": [("skirt", "ab"), ("hips", "ab"), ("trousers", "ab")],
              "Medias": [("legs", "b")], "Zapatos": SHOES},
    "Vera": {"Pelo": [("hair", "a")], "Puntas": [("hair", "b")], "Piel": [("face", "ab"), ("handR", "ab")], "Chaqueta": [("jacket", "ab")], "Pantalón": [("pants", "ab"), ("top", "ab")],
             "Cromo": [("handL", "ab")], "Luces": [("glow", "ab")]},
    "Violeta": {"Pelo": [("hair", "a")], "Puntas": [("hair", "b")], "Piel": SKIN + [("legs", "a")], "Chaleco": [("vest", "ab"), ("peplum", "ab")], "Mangas": [("sleeves", "ab")],
                "Falda": [("skirt", "ab"), ("hips", "ab"), ("trousers", "ab")], "Medias": [("legs", "b")], "Broche": [("clover", "ab"), ("gem", "ab"), ("band", "ab")], "Zapatos": SHOES},
    "Crush": {"Pelo": [("hair", "ab"), ("beard", "ab")], "Piel": SKIN + [("arms", "ab")], "Gafas": [("glasses", "ab")], "Camiseta": [("shirt", "ab")], "Ribetes": [("collar", "ab")],
              "Pantalón": [("pants", "ab")], "Zapatos": SHOES},
    "Sona": {"Pelo": [("hair", "ab"), ("bangL", "ab"), ("bangR", "ab")], "Piel": SKIN + [("arms", "ab"), ("legs", "a")], "Gorro": [("hat", "a"), ("brim", "a")], "Anillo": [("ring", "ab")], "Vestido": [("dress", "ab"), ("straps", "ab"), ("skirt", "ab")],
             "Flor": [("flower", "ab")], "Lazo": [("tie", "ab")], "Zapatos": SHOES},
    "Oliver": {"Pelaje": [("fur", "ab"), ("face", "ab"), ("tail", "ab"), ("ears", "ab")], "Orejas": [("inner", "ab")], "Patas": HANDS, "Nariz": [("nose", "ab")], "Collar": [("band", "ab")], "Cascabel": [("bell", "ab")]},
    "Katie": {"Pelo": [("hair", "a")], "Puntas": [("hair", "b")], "Piel": SKIN, "Orejitas": [("orejas", "ab"), ("diadema", "ab")], "Lazo": [("lazo", "ab"), ("colas", "ab"), ("nudo", "ab")], "Camiseta": [("camiseta", "ab")], "Chaqueta": [("chaqueta", "ab"), ("mangas", "ab"), ("cuello", "ab"), ("punos", "ab")],
              "Falda": [("skirt", "ab")], "Botas": [("medias", "ab")] + SHOES},
    "OMEGA": {"Armadura": [("armor", "ab"), ("face", "ab")] + SHOES, "Chasis": [("frame", "ab")] + SOLES, "Garras": HANDS, "Luces": [("glow", "ab")]},
}
SWATCH = ("ff3b4e", "ff8a2e", "ffd23c", "5fd068", "28d7c8", "3f7bff", "9a4dff", "ff5fb0", "f4f1ff", "23263a")


def options(name):
    return {k: o for k, o in OPTIONS.items() if k != "tipo" or name not in NO_EYES}


def zones(name):
    z = dict(ZONES[name])
    if name != "OMEGA" and name != "R-07":
        z["Ojos"] = None
    z["Aura"] = None
    return z


COLORES = ("Piel", "Pelo", "Puntas", "Barba", "Orejas", "Cola", "Gorro", "Adorno", "Gafas", "Cristal", "Ropa", "Detalles", "Abajo", "Medias", "Zapatos", "Suelas", "Manos", "Cuello", "Espalda", "Ojos", "Aura")


def guarda(n):
    """Escribe el archivo de un personaje creado."""
    from .taller import lleva
    d = CREADOS[n]
    d["propias"] = lleva(d["piezas"])
    f, txt = CARPETA / f"{n}.json", json.dumps(d, ensure_ascii=False, indent=1)
    try:
        if f.exists() and f.read_text(encoding="utf8") == txt:
            return True
        CARPETA.mkdir(exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(txt, encoding="utf8")
        os.replace(tmp, f)
        return True
    except OSError:
        return False


class Editor:
    def __init__(self, path):
        self.path, self.open, self.data = path, False, {}
        self.zone = None
        self.tab = "Cuerpo"
        try:
            d = json.loads(path.read_text(encoding="utf8"))
            for n in ZONES:
                if n not in CREADOS:
                    self.data[n] = self._clean(n, d.get(n))
        except (OSError, ValueError, AttributeError):
            pass
        for n in ZONES:
            self.data.setdefault(n, self._clean(n, CREADOS.get(n)))

    @staticmethod
    def _clean(name, d):
        """Solo acepta claves conocidas y números dentro de su rango: el archivo se puede editar a mano."""
        out = {"forma": {}, "rasgos": {}, "color": {}}
        if not isinstance(d, dict):
            return out
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and v == v
        f, c = d.get("forma"), d.get("color")
        if d.get("adulto") is True and name not in NO_ADULT:
            out["adulto"] = True
        for _, (k, _, lo, hi) in shapes(name):
            if isinstance(f, dict) and num(f.get(k)):
                out["forma"][k] = min(hi, max(lo, float(f[k])))
        r = d.get("rasgos")
        if isinstance(r, dict):
            for k, _, lo, hi, _ in FACE:
                if num(r.get(k)):
                    out["rasgos"][k] = min(hi, max(lo, float(r[k])))
            for k, o in options(name).items():
                if isinstance(r.get(k), str) and r[k] in o:
                    out["rasgos"][k] = r[k]
        for z in COLORES if name in CREADOS else zones(name):
            v = c.get(z) if isinstance(c, dict) else None
            if isinstance(v, list) and len(v) == 3 and all(map(num, v)):
                out["color"][z] = [min(1., max(0., float(x))) for x in v]
        return out

    def save(self):
        tmp, own = self.path.with_suffix(".tmp"), {n: d for n, d in self.data.items() if n not in CREADOS}
        for n in CREADOS:   # cada personaje creado va en su propio archivo, para poder pasárselo a alguien
            CREADOS[n].update({k: self.data[n][k] for k in ("forma", "rasgos", "color")})
            if not guarda(n):
                return False
        if own == getattr(self, "saved", None):
            return True
        try:
            tmp.write_text(json.dumps(own, ensure_ascii=False, indent=1), encoding="utf8")
            os.replace(tmp, self.path)
            self.saved = copy.deepcopy(own)
            return True
        except OSError:
            return False

    # ------------------------------------------------ aplicar al personaje
    def apply(self, name, avatar, body, renderer):
        form, old = dict(self.data[name]["forma"]), self.data[name].get("adulto", False)
        if old:  # versión adulta: más alta, cabeza más pequeña, cuello y piernas más largos, ojos menos grandes
            for k, v in (("alto", 1.12), ("cabeza", .76), ("largo", 1.12), ("hombros", 1.10)):
                form[k] = form.get(k, 1.) * v
            form["cuello"] = .55
        body.shape(form)
        renderer.show("adulta" if old else "joven")
        parts = {}
        for p in avatar["parts"]:
            m = p["mat"]
            m.setdefault("orig", (m["color"], m["color2"]))
            m["color"], m["color2"] = m["orig"]
            parts[p["name"]] = m
        f = avatar["face"]
        f.setdefault("orig", (f["iris"], f["iris2"]))
        f["iris"], f["iris2"] = f["orig"]
        t = {k: self.data[name]["rasgos"].get(k, std) for k, _, _, _, std in FACE}
        f.setdefault("orig2", (f["eye"], f["size"]))
        (ex, ey), (w, h) = f["orig2"]
        kind = None if name in NO_EYES else EYE_TYPES[self.data[name]["rasgos"].get("tipo", "Original")]
        f["eyes"] = kind
        if kind and f["style"] != 6:  # los dibujados son más altos: ocupan un poco más y bajan
            ex, ey, w, h = ex * .94, ey - .012, w * 1.0, w * 1.32
        f["eye"], f["size"] = (ex * t["separa"], ey), (w * t["ojos"] * (.90 if old else 1), h * t["ojos"] * t["redondos"] * (.72 if old else 1))
        f["ek"], f["tr"] = (t["ojos"], t["ojos"] * t["redondos"]), (t["giro"] * .32, t["ceja_y"] * .010, t["ceja_a"] * .42, t["ceja_g"])
        a = avatar["accent"]
        renderer.acc0 = tuple(int(a[i:i + 2], 16) / 255 for i in (0, 2, 4))
        self.parts, self.face0, self.acc0 = parts, f["orig"], renderer.acc0
        for z in zones(name):   # en este orden: las orejas siguen al pelo, salvo que tengan color propio
            hsv = self.data[name]["color"].get(z)
            if hsv is None:
                continue
            rgb = colorsys.hsv_to_rgb(*hsv)
            if z == "Ojos":
                f["iris"], f["iris2"] = rgb, self._shift(f["orig"][0], hsv, f["orig"][1])
            elif z == "Aura":
                renderer.acc0 = rgb
            else:
                for part, slots in ZONES[name][z]:
                    m = parts.get(part)
                    if m is None:   # en el taller faltan las piezas de la ranura que se esculpe
                        continue
                    if slots == "ab":  # el segundo tono acompaña al primero para conservar el degradado
                        m["color"], m["color2"] = rgb, self._shift(m["orig"][0], hsv, m["orig"][1])
                    elif slots == "a":
                        m["color"] = rgb
                    else:
                        m["color2"] = rgb

    @staticmethod
    def _shift(base, hsv, other):
        b, o = colorsys.rgb_to_hsv(*base), colorsys.rgb_to_hsv(*other)
        s = hsv[1] * (o[1] / b[1] if b[1] > .05 else 1.)
        return colorsys.hsv_to_rgb((hsv[0] + o[0] - b[0]) % 1 if b[1] > .05 else hsv[0], min(1., s), min(1., hsv[2] * o[2] / max(b[2], .05)))

    def current(self, name, z):
        """Color de la zona, editado u original."""
        v = self.data[name]["color"].get(z)
        if v:
            return list(v)
        if z == "Ojos":
            c = self.face0[0]
        elif z == "Aura":
            c = self.acc0
        else:
            part, slots = ZONES[name][z][0]
            m = self.parts.get(part)   # recién elegida, la pieza aún puede estar dentro del humo
            c = m["color2" if slots == "b" else "color"] if m else (.6, .6, .6)
        return list(colorsys.rgb_to_hsv(*c))

    def act(self, name, q, f):
        """Suma la expresión y la postura elegidas a las tuyas."""
        r = self.data[name]["rasgos"]
        k = r.get("gesto_k", 1.)
        lid, gy, up, ang, op, sm, pu = (v * k for v in MOODS[r.get("gesto", "Natural")])
        if r.get("gesto", "Natural") != "Natural":
            for i in (0, 1):
                f[i] = 1 - (1 - f[i]) * (1 - min(.7, lid))
            for i, v, lo in ((3, gy, -1), (4, up, -1), (5, ang, 0), (6, op, 0), (7, sm, -1), (8, pu, 0)):
                f[i] = min(1., max(lo, f[i] + v))
        if r.get("pose", "Natural") == "Natural" or "hips" not in q:
            return
        k = r.get("pose_k", 1.)
        spine, chest, head, side, out, hip = (v * k for v in POSES[r["pose"]])
        X, Z = turn(q["hips"], np.array([1., 0, 0])), turn(q["hips"], np.array([0, 0, 1.]))
        low = ("hips", "leg", "shin", "foot")

        def lean(e, names):
            for n in names:
                q[n] = mul(e, q[n])
        for s in "LR":  # los brazos solo se abren mientras cuelgan
            if "arm" + s in q and "fore" + s in q:
                m = SIDE[s]
                hang = min(1., max(0., -turn(q["arm" + s], np.array([m, 0, 0]))[1])) * min(1., max(0., -turn(q["fore" + s], np.array([m, 0, 0]))[1]))
                lean(axis(Z, m * out * hang), [n for n in q if n[-1] == s and not n.startswith(low)])
        upper = [n for n in q if not n.startswith(low)]
        lean(axis(X, spine), upper)
        lean(axis(X, chest), [n for n in upper if n != "spine"])
        if hip:
            q["hips"] = mul(axis(Z, hip), q["hips"])
        if "head" in q:  # la cabeza compensa para seguir mirando al frente
            q["head"] = mul(axis(X, head - (spine + chest) * .85), mul(axis(Z, side), q["head"]))

    # ------------------------------------------------ acciones
    def reset(self, name):
        self.data[name][PARTS[self.tab]] = {}
        if self.tab == "Cuerpo":
            self.data[name].pop("adulto", None)

    def shuffle(self, name):
        if self.tab == "Cuerpo":
            self.data[name]["forma"] = {k: round(min(hi, max(lo, random.gauss(1, .13))), 3) for _, (k, _, lo, hi) in shapes(name)}
            return
        if self.tab == "Cara":
            d = {k: round(min(hi, max(lo, random.gauss(std, (hi - lo) * .20))), 3) for k, _, lo, hi, std in FACE if k[-2:] != "_k"}
            self.data[name]["rasgos"] = {**d, **{k: random.choice(list(o)) for k, o in options(name).items()}}
            return
        h = random.random()
        for i, z in enumerate(zones(name)):
            if z == "Piel":
                continue
            old = self.current(name, z)
            self.data[name]["color"][z] = [(h + random.choice((0, .08, .5, .58, .33))) % 1, random.uniform(.45, .9) if old[1] > .12 or z in ("Ojos", "Aura") else random.uniform(0, .3),
                                           min(1., max(.18, old[2] * random.uniform(.85, 1.15)))]

    def swatch(self, name, c, zone=None):
        self.data[name]["color"][zone or self.zone] = list(colorsys.rgb_to_hsv(*(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))))

    def put(self, name, kind, val, t):
        """Mueve un control a la posición t, de 0 a 1."""
        t = min(1., max(0., t))
        if kind == "forma":
            k, _, lo, hi = SHAPE[val]
            v = lo + t * (hi - lo)
            self.data[name]["forma"][k] = 1. if abs(v - 1) < .02 else round(v, 3)
        elif kind == "rasgos":
            k, _, lo, hi, std = FACE[val]
            v = lo + t * (hi - lo)
            self.data[name]["rasgos"][k] = std if abs(v - std) < (hi - lo) * .025 else round(v, 3)
        else:
            c = self.current(name, self.zone)
            c[val] = t
            self.data[name]["color"][self.zone] = c

    @staticmethod
    def _rgb(hsv):
        return tuple(int(255 * c) for c in colorsys.hsv_to_rgb(*hsv))


def bone_scale(names, form):
    """Escala (n,3) de cada hueso en sus propios ejes; 1 es el tamaño original."""
    g = lambda k: float(form.get(k, 1.))
    K = np.ones((len(names), 3))
    t, c, b, m, p, l, fig = (g(k) for k in ("torso", "cintura", "brazos", "manos", "piernas", "largo", "figura"))
    soft = lambda v: 1 + (v - 1) * .65  # el fondo crece menos que el ancho
    for i, n in enumerate(names):
        r = n[:-1]
        if n == "chest":
            K[i] = t, 1, soft(t)
        elif n == "spine":
            w = (t + c) / 2 * .5 + c * .5
            K[i] = w, 1, soft(w)
        elif n == "hips":
            K[i] = c * (1 + (fig - 1) * .40), 1, soft(c) * (1 + (fig - 1) * .30)
        elif n == "figura":
            K[i] = t * (1 + (fig - 1) * .25), 1 + (fig - 1) * .35, soft(t) * fig
        elif r in ("arm", "fore"):
            K[i] = 1, b, b
        elif r == "hand" or r[:-1] in ("thumb", "index", "middle", "ring", "pinky"):
            K[i] = m
        elif r in ("leg", "shin"):
            K[i] = p, l, p
        elif r == "foot":
            K[i] = 1 + (p - 1) * .5, 1, 1 + (p - 1) * .3
    return K
