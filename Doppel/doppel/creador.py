"""Creador de personajes: guarda, carga y registra los tuyos junto a los de Doppel.

Cada personaje es un archivo de texto en personajes/, que se puede pasar a otra persona: basta con soltarlo en la ventana.
Miniaturas de las piezas:  python -m doppel.creador --miniaturas
"""
import colorsys
import copy
import json
import random
import re
import shutil
import sys
from pathlib import Path

from . import editor, piezas, rig, taller
from .editor import CREADOS, NO_BROWS, NO_EYES, ZONES, Editor

CARPETA, MINI = editor.CARPETA, Path(__file__).with_name("miniaturas")
MALOS = {"con", "prn", "aux", "nul", *(f"{a}{i}" for a in ("com", "lpt") for i in range(10))}   # nombres que Windows no deja usar


def nombre_libre(n, menos=None):
    """Un nombre que sirve de archivo y que no está cogido."""
    n = re.sub(r"[^\w \-]", "", str(n)).strip()[:18].strip() or "Personaje"
    if n.lower() in MALOS:
        n += "_"
    usados, base, i = {x.lower() for x in [*rig.NAMES, *rig.PRESTAN] if x != menos}, n, 2
    while n.lower() in usados:
        n, i = f"{base[:15]} {i}", i + 1
    return n


def zonas(n):
    a = piezas.monta(n, CREADOS[n]["piezas"])
    ZONES[n] = a["zonas"]
    for lista in (NO_EYES, NO_BROWS):
        while n in lista:
            lista.remove(n)
    if a["raro"]:   # caras que no son humanas: conservan sus ojos
        NO_EYES.append(n)
    if CREADOS[n]["piezas"]["cara"] == "Robot":
        NO_BROWS.append(n)


def registra(d):
    """Añade un personaje a la lista. Devuelve su número."""
    n = nombre_libre(d.get("nombre", ""))
    taller.recibe(d)
    genio = d.get("genio")
    CREADOS[n] = dict(doppel=1, nombre=n, genio=genio if genio in piezas.GENIOS else "Alegre", piezas=piezas.limpia(d.get("piezas")),
                      **{k: copy.deepcopy(d[k]) if isinstance(d.get(k), dict) else {} for k in ("forma", "rasgos", "color")})
    rig.NAMES.append(n)
    rig.NO_ADULT.append(n)
    rig.BUILDERS.append(lambda: _hacer(n))
    zonas(n)
    CREADOS[n].update({k: v for k, v in Editor._clean(n, CREADOS[n]).items() if k in CREADOS[n]})
    return len(rig.NAMES) - 1


FUENTE = Path(piezas.__file__).read_bytes()


def _hacer(n):
    a = piezas.monta(n, CREADOS[n]["piezas"])
    a["fuente"] += FUENTE
    return a


def cambia(n, ranura, pieza):
    CREADOS[n]["piezas"][ranura] = pieza
    zonas(n)


def quita(n, guardar=True):
    """Lo saca de la lista. guardar: aparta su archivo en personajes/borrados, por si fue sin querer."""
    i = rig.NAMES.index(n)
    del rig.NAMES[i], rig.BUILDERS[i], ZONES[n], CREADOS[n]
    for lista in (NO_EYES, NO_BROWS, rig.NO_ADULT):
        while n in lista:
            lista.remove(n)
    f, d = CARPETA / f"{n}.json", CARPETA / "borrados"
    if f.exists() and not guardar:
        f.unlink()
    elif f.exists():
        d.mkdir(exist_ok=True)
        (d / f.name).unlink(missing_ok=True)
        shutil.move(str(f), str(d / f.name))
    for x in rig.CACHE.glob(f"{n}-*.npz"):
        if re.fullmatch(re.escape(n) + r"-[0-9a-f]{10}", x.stem):
            x.unlink()


def lee(f):
    """Lee el archivo de un personaje. None si no lo es."""
    try:
        if Path(f).stat().st_size > 8_000_000:
            return None
        d = json.loads(Path(f).read_text(encoding="utf-8-sig"))
        return d if isinstance(d, dict) and d.get("doppel") and isinstance(d.get("piezas"), dict) else None
    except (OSError, ValueError):
        return None


def carga():
    if not CREADOS:
        taller.carga()
    if not CREADOS and CARPETA.exists():
        for f in sorted(CARPETA.glob("*.json")):
            d = lee(f)
            if d:
                registra({**d, "nombre": f.stem})


def azar(n=None):
    """Receta y colores al azar, con más peso para lo discreto: no todo el mundo lleva alas."""
    p = {k: random.choice(list(o)) for k, o in piezas.PIEZAS.items()}
    for k, prob in dict(orejas=.45, gorro=.35, gafas=.30, barba=.12, cuello=.40, espalda=.22, cola=.35).items():
        if random.random() > prob:
            p[k] = "Nada"
    if random.random() < .75:
        p["manos"] = "Piel"
    if random.random() < .85 and p["cara"] in ("Zorro", "Robot"):
        p["cara"] = random.choice(("Suave", "Muñeca", "Adulta", "Marcada"))
    if p["pelo"] == "Calvo" and random.random() < .8:
        p["pelo"] = "Corto"
    if p["orejas"] in ("Gato", "Zorro", "Conejo") and random.random() < .7:
        p["cola"] = {"Gato": "Gato", "Zorro": "Zorro", "Conejo": "Conejo"}[p["orejas"]]
    hsv = lambda c: list(colorsys.rgb_to_hsv(*rig.pal(c)))
    h, c = random.random(), {}
    if p["cara"] not in ("Robot", "Zorro"):
        c["Piel"] = hsv(random.choice(piezas.TONOS[:7] if random.random() < .9 else piezas.TONOS))
    c["Pelo"] = hsv(random.choice(piezas.PELOS))
    c["Puntas"] = hsv(random.choice(piezas.PELOS)) if random.random() < .5 else [c["Pelo"][0], c["Pelo"][1], min(1., c["Pelo"][2] * 1.35 + .08)]
    for z, d in dict(Ropa=0, Detalles=.5, Abajo=.55, Gorro=.03, Adorno=.5, Zapatos=.08, Cuello=.5, Espalda=.02, Ojos=.33, Aura=.33).items():
        gris = z not in ("Ojos", "Aura") and random.random() < .35
        c[z] = [(h + d + random.uniform(-.04, .04)) % 1, random.uniform(.0, .22) if gris else random.uniform(.45, .85), random.choice((.20, .35, .92)) if gris else random.uniform(.55, .95)]
    return p, c


def fija(a):
    """Para exportar: mete en el propio personaje los colores y proporciones que en Doppel pone el editor."""
    n = a["name"]
    if n not in CREADOS:
        return a

    class Nadie:
        acc0 = (0, 0, 0)

        def show(self, *_):
            pass

        shape = show
    ed, r = Editor(rig.CACHE.parent / "ajustes.json"), Nadie()
    ed.apply(n, a, r, r)
    f = ed.data[n]["forma"]
    a["forma"] = {k: a["forma"].get(k, 1.) * f.get(k, 1.) for k in {*a["forma"], *f}}
    a["accent"] = "%02x%02x%02x" % tuple(round(255 * x) for x in r.acc0)
    return a


# ---------------------------------------------------------------- miniaturas
VISTA = {  # ranura: (altura a la que mira, alto que se ve, giro)
    "cuerpo": (1.18, 2.55, .35), "cara": (1.50, .62, .25), "pelo": (1.47, .98, .55), "orejas": (1.66, .86, .30), "gorro": (1.64, .92, .35), "gafas": (1.49, .56, .30), "barba": (1.44, .56, .30), "ropa": (1.03, .92, .35),
    "abajo": (.52, 1.12, .35), "zapatos": (.17, .50, .60), "manos": (.80, .46, .35), "cuello": (1.12, .58, .25), "espalda": (1.02, 1.32, 2.65), "cola": (.86, 1.02, 2.45)}


def miniaturas(solo=None, lado=(68, 60)):
    import cv2
    import numpy as np
    import pygame

    from .a_dopple import pose
    from .render import Renderer
    from .solve import Body, Solver
    pygame.display.init()
    for k, v in ((pygame.GL_CONTEXT_MAJOR_VERSION, 3), (pygame.GL_CONTEXT_MINOR_VERSION, 3), (pygame.GL_CONTEXT_PROFILE_MASK, 1)):
        pygame.display.gl_set_attribute(k, v)
    pygame.display.set_mode((64, 64), pygame.OPENGL | pygame.HIDDEN)
    r = Renderer()
    W, H = lado[0] * 6, lado[1] * 6
    r.resize(W, H)
    r.scene = 3
    MINI.mkdir(exist_ok=True)
    for ran, ops in piezas.PIEZAS.items():
        for op in ops:
            if solo and ran not in solo:
                continue
            rec = {**piezas.BASE, "pelo": "Bob" if ran != "barba" else "Rapado", ran: op}
            if ran in ("orejas", "cola"):
                rec["pelo"] = "Bob"
            if op in ("Zorro", "Robot") and ran == "cara":
                rec["pelo"] = "Calvo"
            if ran in ("ropa", "cuello", "abajo", "zapatos"):
                rec["abajo"] = op if ran == "abajo" else "Pantalón" if ran == "ropa" else "Vaqueros"
            a = piezas.monta("mini", rec)
            CREADOS["mini"] = dict(piezas=rec, forma={}, rasgos={}, color={})
            rig.NAMES.append("mini")
            rig.BUILDERS.append(lambda a=a: a)
            viejo, rig.CACHE = rig.CACHE, MINI / "tmp"
            try:
                a = rig.build(len(rig.NAMES) - 1)
            finally:
                rig.CACHE = viejo
                rig.NAMES.pop()
                rig.BUILDERS.pop()
                CREADOS.pop("mini")
            neutro = np.array((.80, .80, .86))
            for p in a["parts"]:   # lo que no es la pieza, en gris: así se ve qué estás eligiendo
                if p["mat"]["ranura"] != ran and ran != "cuerpo" and not (ran in ("gafas", "barba", "cara", "orejas", "gorro", "cuello") and p["mat"]["ranura"] in ("cara",)):
                    p["mat"].update(color=tuple(neutro), color2=tuple(neutro * .92), deco=0, gloss=.05)
            r.set_avatar(a)
            s, b, k, t = Solver(), Body(a), pose(yaw=VISTA[ran][2] if VISTA[ran][2] > 1 else 0.), 0.
            s.mirror = False
            for _ in range(150):
                t += 1 / 60
                k.t_pose = k.t_face = t
                k.t_hand = dict(L=t, R=t)
                b.step(s(k, t, 1 / 60), s.root * 0, 0., 1 / 60)
            y, alto, g = VISTA[ran]
            g = 0. if g > 1 else g   # de espaldas se gira el personaje, no la cámara: así le da la luz
            hd = b.at("head", (0, 0, 0))[1]
            if y > 1.3:   # la cabeza se agranda desde su base
                y = hd + (y - rig.J["head"][1][1]) * 1.30
            to = np.array([.0 if ran != "manos" else -.27 * np.cos(g), y, 0]) + b.root * 0
            e = to + 6 * np.array([np.sin(g), .10, np.cos(g)])
            cara = np.zeros(10, np.float32)
            cara[7], cara[4] = .6, .1
            r.draw(b.palette(), cara, e, to, 2 * np.degrees(np.arctan(alto / 2 / 6.02)), 0, 1., b.root, big=b.scale)
            im = r.grab().astype(np.float32)
            fondo = im[4, 4]
            c = cv2.resize(np.where(np.abs(im - fondo).max(2, keepdims=True) > 60, im, np.array((226, 220, 220))), lado, interpolation=cv2.INTER_AREA)
            MINI.joinpath(f"{clave(ran, op)}.png").write_bytes(cv2.imencode(".png", c.astype(np.uint8))[1].tobytes())
    shutil.rmtree(MINI / "tmp", ignore_errors=True)


def clave(ran, op):
    """Nombre de archivo sin acentos ni espacios."""
    return ran + "_" + "".join({"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ñ": "n", " ": "-"}.get(c, c) for c in op.lower())


if __name__ == "__main__":
    if "--miniaturas" in sys.argv:
        miniaturas(set(sys.argv[2:]) or None)
